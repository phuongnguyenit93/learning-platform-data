# Static Analysis, Type Checking, and Combining Multiple Sources of Evidence

A program can pass hundreds of tests yet still contain an unexecuted branch, an arithmetic overflow triggered only on extreme inputs, or a path allowing data access when an authorization check is skipped. Conversely, an analysis tool can flag a potential risk that **cannot actually occur** under real execution conditions. How do we separate genuine defects, unverified assumptions, and false alarms?

Consider an order-management service that receives a request, validates quantity, computes totals, and saves data. Many distinct questions arise:

- **Type checking:** Is `quantity` truly an integer, and could `price` ever be `None`?
- **Static analysis:** Is there any path using `price` before validation, or a branch bypassing validation?
- **Dynamic testing:** When run with a negative quantity, a missing product, or a database timeout, what does the program do?
- **Specification and review:** Does business policy really require positive quantities, non-negative prices, and callers accessing only their own orders?
- **Operational evidence:** Does the live system emit unexpected errors, timeouts, or corrupted updates under concurrent load?

These sources **do not replace each other**. An `int` type does not prove positivity; a passing test does not prove every branch; a static analyzer warning is not automatically a bug; and production logs do not automatically prove root cause. The key skill is **understanding each piece of evidence's scope, connecting them, and testing remaining unverified assumptions**.

~~~text
          Specification / business model
                       |
             What must hold true
                       |
       +---------------+-------------------+
       |               |                   |
       v               v                   v
  Type checking   Static analysis     Review / reasoning
  Type contracts  Control/dataflow   Invariants, threat
       |               |                   |
       +---------------+-------------------+
                       |
                       v
             Hypotheses and warnings
                       |
         +-------------+-------------+
         |             |             |
         v             v             v
      Unit /     Integration /    Runtime logs /
     property     concurrency       telemetry
      tests          tests
         |             |             |
         +-------------+-------------+
                       |
                       v
          Scoped conclusions
     (proven / tested /
       suspect / refuted)
~~~

This lesson, **"Static Analysis, Type Checking, and Combining Multiple Sources of Evidence,"** belongs to the **Testing and Debugging** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. The topic links computational thinking, information representation, logic, algorithms, data structures, complexity, operating systems, networks, and databases to defect discovery in software systems. It targets learners who know basic programming syntax and want to **interpret what tools report, recognize what tools do not know, and decide what to verify next**.

Examples use Python, TypeScript, C, and pseudocode. CLI tool commands serve only as **illustrative usage guides in suitable projects/environments**, not claims that those tools were run while writing this lesson. We separate illustrations, expected outcomes, and verified execution results—never fabricating test reports or CI statuses.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Define **static analysis** and distinguish it from dynamic testing, type checking, linting, formal verification, and runtime monitoring.
2. Understand **specifications, preconditions, postconditions, invariants, and environment assumptions**.
3. Explain how static analyzers verify certain properties **without executing the target program on concrete inputs**.
4. Recognize **control-flow graphs, data-flow analysis, reachability, definite assignment, and liveness** along with practical examples.
5. Explain **path sensitivity, context sensitivity, field sensitivity, alias analysis, and interprocedural analysis**.
6. Understand the intuition behind **abstract interpretation, approximation, over-approximation**, and precision-vs.-cost trade-offs.
7. Distinguish **false positives, false negatives, precision, and recall** given a verified ground truth.
8. Explain principles and limits of type systems: **static, dynamic, nominal, structural, generic, nullable, union, and gradual typing**.
9. Explain why **type safety does not automatically guarantee business correctness, authorization, or data validation**.
10. Use Python type annotations and type-checker examples to understand narrowing, `Optional`, `Protocol`, and return types.
11. Understand the boundary between **TypeScript compile-time types, JavaScript runtime behavior, and network data validation**.
12. Distinguish **SAST, SCA, secret scanning, linting, static type checking, DAST, and fuzzing** by purpose.
13. Interpret warnings about **null dereference, unreachable code, use-before-initialize, resource leaks, unchecked input, and taint flow** without blindly assuming severity.
14. Read **location, rule ID, warning trace, data source, and sink** in a static analysis finding.
15. Build **repros, regression tests, property tests, and integration tests** to evaluate defect hypotheses.
16. Combine evidence from **tests, reviews, static tools, builds, runtime logs, traces, metrics, and specs**.
17. Evaluate **evidence strength and independence**, avoiding counting multiple warnings from the same underlying engine as independent confirmation.
18. Triage findings by **likelihood, impact, confidence, blast radius, and fix cost**.
19. Distinguish **absence of evidence** from **evidence of absence** in quality reports.
20. Integrate **type checking and static analysis into CI**, managing baselines, scoped suppressions, and tool versions/configs soundly.
21. Account for **concurrency, DB transactions, network retries, performance, and security** flaws beyond single checkers' reach.
22. Propose a traceable **investigate → verify → fix root cause → regression test → monitor** workflow.
23. Present honest technical reports stating what was verified, observed outcomes, and remaining gaps.
24. Work through scenarios explaining why **multiple independent evidence sources** beat trusting any single tool.

## 2. What is evidence in software engineering?

### 2.1. Claims and evidence are two different things

**Claim:** "The function never returns a negative number."

**Evidence:** Could be an invariant deduced from code under stated domain assumptions; unit tests across sample inputs; a type checker enforcing unsigned types; or production telemetry showing zero negative outputs so far.

Claim quality depends on **what is genuinely established**. Unsigned types do not stop arithmetic wraparound; passing tests without negative inputs do not cover all inputs; and mathematical proofs hold only when stated premises hold.

### 2.2. Specifications provide the yardstick

Before asking "is this function right?", define **right according to what requirements**.

Example inventory deduction function:

~~~text
reserve(stock, quantity)

Preconditions:
- stock >= 0
- quantity is a positive integer

Postconditions on success:
- quantity <= initial stock
- new stock = initial stock - quantity
- no duplicate reservation exists for the same business key

Postconditions on failure:
- inventory remains unchanged
- error code identifies the reason
~~~

This is a **business specification**, not merely type metadata. An `int` type expresses neither `quantity > 0` nor database uniqueness.

### 2.3. Evidence is always scoped

A unit test on a pure function confirms outputs for tested inputs. It does not prove DB transactions survive crashes. A Python static checker verifies type compatibility across analyzed paths, yet knows nothing about production DB triggers mutating data.

Every result belongs with its **input scope, build version, environment, assumptions, and verification depth**.

### 2.4. Distinguishing three epistemic states

- **Verified within scope:** a specific test passed on a specific commit and environment.
- **Supported conditionally:** a warning identifies a bug path provided certain conditions/aliases can occur.
- **Unknown:** insufficient evidence exists, or the tool failed to analyze that code path.

Never label every warning-free region as "proven correct."

### 2.5. Common sources of evidence

| Source | What it observes | What it does not automatically guarantee |
|---|---|---|
| Specification + review | Whether contracts and assumptions make sense | That real code obeys every branch |
| Static type checker | Type compatibility under the checker's model | That runtime network data matches schemas |
| Static analyzer | Potential faulty paths and patterns | That a finding actually triggers in practice |
| Unit tests | Behavior on executed inputs in isolation | Integrated system and concurrency behavior |
| Integration tests | Interactions across specific real components | All environment versions and failure paths |
| Fuzz / property tests | Diverse input variants and invariants | Correctness across every mathematical input |
| Formal reasoning / proof | Properties under model assumptions | That the model matches production completely |
| Logs / traces / metrics | What the system emitted at runtime | That unlogged events never happened |
| Incident reports | Evidence from failures that already happened | Full root cause from symptoms alone |
| Dependency advisories | Known vulnerabilities across version ranges | Whether the vulnerable function is actually reachable |

### 2.6. Example: checking one function from multiple angles

Suppose `normalize_price(x)` must return a non-negative monetary value with two decimal places.

- Type checker confirms callers declare `x` as `Decimal` instead of `str`.
- Unit tests verify `x=0`, `x=1.23`, and reject negative inputs.
- Contract review reveals the code uses the wrong rounding mode for business rules.
- Integration tests confirm storage as `DECIMAL` at the right scale.
- Runtime metrics catch an unexpected spike in validation errors post-release.

Each source adds a different perspective; "all tools green" never equals absolute proof if the initial specification itself is flawed.

## 3. How does static analysis differ from executing the program?

### 3.1. Definition

**Static analysis** inspects source code, ASTs, IR, bytecode, binaries, or program models **without running the target program on all concrete inputs** to uncover flaws or deduce properties.

A static tool itself executes as a program on a CPU to analyze code; "static" describes **how the target program is examined**, not whether a CPU runs the tool.

### 3.2. Categories of static analysis

- **Linting:** syntax/style conventions, suspicious patterns, error-prone idioms.
- **Static type checking:** infers and verifies type relations, call signatures, and type narrowing.
- **Dataflow analysis:** tracks what values or states can reach each program point.
- **Control-flow analysis:** determines reachable branches and possible returns/breaks/throws.
- **Security-oriented SAST:** tracks untrusted sources, sensitive sinks, and security rule violations.
- **Model-based / formal analysis:** checks logical properties or constraints against formal models.
- **Build-time checks:** dependency graphs, code generation checks, API/ABI compatibility helpers.

Categories overlap: type checkers perform dataflow narrowing; linters leverage type information; SAST tools may incorporate symbolic execution.

### 3.3. Dynamic testing

**Dynamic testing** executes the program with concrete inputs, environments, and conditions, comparing actual outcomes against an oracle or assertions. Example:

~~~python
def discount(price: int, percent: int) -> int:
    if percent < 0 or percent > 100:
        raise ValueError("invalid percent")
    return price * (100 - percent) // 100


assert discount(100, 20) == 80
~~~

This test exercises one point in the input space. It verifies neither `price >= 0`, DB integer bounds, rounding rules, nor all `percent` values from 0 to 100.

### 3.4. What can static analysis catch before tests even run?

If code reads a potentially unassigned variable, misses a return branch, or passes incompatible argument types, a tool can warn **before executing a single test input**. This shines on rare branches, platform-specific paths, or code under review.

### 3.5. Static tools do not understand business rules by default

A checker does not inherently know "max discount is 35%," "customers cannot read others' orders," or "payment retries need idempotency keys" unless those constraints are encoded into **types, annotations, custom rules, models, or explicit specs**.

### 3.6. Two complementary approaches

~~~text
Static analysis:   explores many hypothetical paths
                   -> emits warnings or proves model properties
Dynamic testing:   chooses concrete inputs/environments and executes
                   -> observes real behavior on those cases

Review/spec:       defines what is business-correct
                   -> interprets, prioritizes, and guides fixes
~~~

Strong engineering teams do not choose "static **or** tests"; they **assign each risk to the tool best suited to catch it**.

## 4. Control-flow and data-flow intuition

### 4.1. Control-flow graph (CFG)

A CFG models a program using **operation/basic-block nodes** and **control-transfer edges**. Example:

~~~python
def label_score(score: int) -> str:
    if score >= 50:
        label = "pass"
    else:
        label = "retry"
    return label
~~~

Diagram:

~~~text
             START
               |
          score >= 50?
            /      \
          Yes       No
           |         |
     label=pass   label=retry
           \         /
              RETURN
~~~

Every branch assigns `label` before returning. *Definite assignment* analysis confirms a variable is assigned on every path reaching its use.

### 4.2. Example of a missing-branch assignment bug

~~~python
def suspicious(score: int) -> str:
    if score >= 50:
        label = "pass"
    return label  # If score < 50, label is unassigned.
~~~

A suitable analyzer warns about an unassigned variable on one path. A test passing only `score=80` misses it; `score=10` triggers a runtime failure. Fix **every return path**, rather than merely adding one test.

### 4.3. Reachability

A branch may be unreachable when its condition is always false under facts known to the analyzer—for example, `if x > 0 and x < 0` for the same integer `x`.

*Unreachable code* warnings hint at logic flaws, dead legacy code, or contradictory premises. Still, if an analyzer fails to model overflow, aliasing, or special values accurately, check its assumptions before declaring code dead.

### 4.4. Dataflow analysis

Dataflow tracks **facts about program state** propagating across CFG nodes: uninitialized variables, potential nulls, open resources, or untrusted user inputs.

Example:

~~~text
x = request.value
    |
    v
validate x >= 0 ?
    |           |
   Yes         No
    |           |
  use x       error
~~~

If every path reaching `use x` passes through validation, the analyzer can infer `x >= 0` there under its assumptions. If a bypass path exists, the warning merits investigation.

### 4.5. Join points and merging facts

Where two branches merge, the tool combines facts guaranteed across each incoming branch:

~~~text
Branch A: x is definitely > 0
Branch B: x might be = 0
             |
             v
         Join point
             |
     x is known to be >= 0
~~~

The merged fact is typically **less precise** than either individual branch. That explains why tools sometimes warn about potential null values even when complex correlated conditions guarantee null never occurs.

### 4.6. Def-use chains

Dataflow analysis links where variables are **defined** and where they are **used**—e.g., tracing a request parameter into a query or a buffer allocation lacking a deallocation path.

Def-use chains let static tools show **origin and propagation traces**, not just the final failing line.

### 4.7. Liveness analysis

A variable is *live* at a program point if its current value may still be read before being overwritten. Compilers use liveness for register allocation and optimizations; analyzers use it to flag assigned values that are never read.

Never confuse **variable liveness in dataflow** with **liveness in distributed systems** ("progress eventually completes"); identical term, totally different properties.

### 4.8. Interprocedural flow

Bugs span multiple functions: `parse()` reads input, `normalize()` transforms it, and `save()` persists to DB. Analyzing functions strictly one at a time misses cross-call bugs; interprocedural analysis connects calls and returns, trading higher cost and reliance on accurate external library models.

### 4.9. A path-level example

~~~python
def total_after_discount(price: int, code: str | None) -> int:
    if code is None:
        discount = 0
    elif code == "SAVE10":
        discount = 10
    else:
        discount = 0
    return price - discount
~~~

A type checker verifies `discount` is assigned on every branch, yet **cannot automatically know `price >= discount`**. Business invariants require specs, tests, or refinement/contract checks to prevent negative totals if forbidden.

### 4.10. Why analyzing all paths is hard

With multiple independent branches, theoretical paths grow exponentially: 20 independent binary branches create \(2^{20}\)—over a million—paths in a simple model. Loops, recursion, heap aliasing, and external calls make exact analysis of arbitrary general program properties **undecidable by an algorithm guaranteed both to terminate and to answer accurately for all programs**.

Therefore, tools rely on **approximations, resource budgets, and assumptions**. Read both warnings and "no findings" through that lens.

## 5. Static approximations, abstract interpretation, and conclusion limits

### 5.1. Concrete vs. abstract values

During live execution, integer `x` holds concrete values like 7 or -2. Instead of executing every input, an analyzer represents **sets of possible values** compactly.

An illustrative abstract domain:

~~~text
Concrete values:    x = -5, -4, ..., 0, 1, ..., 10

Abstract domain:    x lies in [-5, 10]

After condition x >= 0:
                    x lies in [0, 10]
~~~

This illustrates **interval analysis**, a form of abstract interpretation. Other domains track signs, nullability, constant sets, relational inequalities, or resource states.

### 5.2. Over-approximation

An analysis that **over-approximates** real behavior encompasses every reachable state in the model, even if extra impossible states slip in:

~~~text
Actual reachable states: {1, 3, 5}
Safe over-approximation: [1, 5]
                           |
               Includes unreal 2 and 4
~~~

If the analyzer flags a defect involving `2`, that warning may be a **false positive** caused by imprecision. Conversely, if the over-approximation genuinely covers all behaviors and deduction is sound, the tool can prove certain *absence-of-bug* properties within the model.

### 5.3. Under-approximation

Some techniques look only for **concrete witnesses of reachable bugs**, such as path-bounded symbolic execution with a constraint solver. That reduces false alarms by producing reproducing inputs, yet **finding no failing path** never proves remaining unexplored paths are safe.

Real tools combine strategies, timeouts, heuristics, and library models; avoid blanket claims like "all static analyzers are sound" or "all static analyzers are unsound."

### 5.4. Soundness relative to a property

An analyzer **sound for property P under assumptions A** misses no violations of P within supported constructs. "Sound" never implies the program is flawless across all dimensions.

For instance, a sound nullability analyzer on a language subset still does not prove:

- Business data validity.
- Proper authorization.
- Absence of data races.
- Adequate DB transaction isolation.
- Absence of memory corruption in unmodeled native libraries.

**Tool names never substitute for stated properties and assumptions.**

### 5.5. Completeness and false alarms

A method catching all real flaws within a model may emit alerts on infeasible paths, raising the **false positive rate**. Alternatively, reporting only proven bugs cuts noise yet misses real defects (**false negatives**).

No general algorithm always halts while deciding every nontrivial semantic property for arbitrary programs. Practical tools trade off scope, resources, precision, and modeling depth.

### 5.6. Lattices and joins intuitively

An analyzer might track nullability over:

~~~text
           UNKNOWN
           /     \
       NONNULL   NULL
           \     /
          IMPOSSIBLE
~~~

This diagram sketches information relationships in a simple nullability domain. Merging `NONNULL` and `NULL` branches yields `UNKNOWN`. Contradictory branch conditions collapse to `IMPOSSIBLE` (unreachable).

With well-defined **transfer functions**, **join** operators, and **fixed-point** iteration, analyzers propagate facts across CFGs including loops. You need not master full lattice theory to grasp why merging branches loses precision.

### 5.7. Fixed points in loops

Loops may iterate 0, 1, or arbitrarily many times. Dataflow analysis updates loop-head estimates until abstract states stabilize.

When approximations keep growing, **widening** forces termination at the cost of precision. Hence a post-loop warning may stem from the analyzer losing exact relational invariants across iterations.

### 5.8. Path sensitivity

**Path-sensitive analysis** tracks branch conditions separately rather than merging prematurely—recognizing `x > 0` and `x <= 0` cannot both hold simultaneously for an unchanged `x`.

Tracking separate paths consumes CPU and RAM, so tools cap path counts, loop unrolling, and solver budgets. A finding lacking a path witness is not guaranteed wrong, yet equally should not be dismissed casually without checking reachability.

### 5.9. Context sensitivity

If `parse_int(value)` is called from two sites with differing preconditions, context-sensitive analysis keeps call-site facts separate. Context-insensitive analysis merges them, potentially emitting broader warnings.

For example, caller A validates digits while caller B does not; context-sensitive modeling separates B's risk. Validating near trust boundaries makes code clearer both for humans and analyzers.

### 5.10. Aliasing and field sensitivity

Two references can point to the exact same object. Without alias tracking, an analyzer may assume an unrelated call **could mutate** a checked value. Field-sensitive analysis tracks individual fields separately; field-insensitive analysis merges fields and loses detail.

~~~python
record = {"count": 3, "name": "A"}
copy_ref = record
copy_ref["count"] = -1
assert record["count"] == -1
~~~

This is a **real alias**, not a false positive. Assuming different variable names are independent objects leads to misjudging warnings.

### 5.11. Library and reflection limits

Dynamic imports, reflection, metaprogramming, monkey patching, code generation, and FFI starve static analyzers of information. Tools compensate with stubs, annotations, heuristics, or skipping deep analysis. Reports should list **excluded directories, external models, and unsupported constructs** whenever they affect conclusions.

### 5.12. Analysis complexity is also a budget

An ultra-precise analysis taking two days per commit cannot gate every pull request. Layer tools pragmatically: fast linters and type checks on every PR, deeper SAST/symbolic checks nightly or on high-risk modules, and longer fuzzing in dedicated environments. Schedules should match team risk policies rather than treating all defect classes as identical.

## 6. False positives, false negatives, and detection quality

### 6.1. Confusion matrix

Given a **verified ground truth**, evaluate a binary detector ("flags bug / stays silent"):

| Ground truth within verified scope | Tool flags issue | Tool stays silent |
|---|---|---|
| Real bug present | **True positive (TP)** | **False negative (FN)** |
| No bug present | **False positive (FP)** | **True negative (TN)** |

In real codebases, **ground truth across every path is usually unknown**, so precision and recall cannot be computed merely from raw warning counts.

### 6.2. Precision

\[
\text{Precision}=\frac{TP}{TP+FP}.
\]

Meaning: among triaged alerts, what fraction are genuine bugs? High precision minimizes reviewer fatigue. Untriaged or biased samples do not represent the entire codebase.

### 6.3. Recall

\[
\text{Recall}=\frac{TP}{TP+FN}.
\]

Meaning: among real bugs in the ground truth, what fraction did the tool catch? Computing recall across an entire real codebase is hard because **undiscovered bugs** cannot be counted accurately. Estimate on controlled benchmarks while never misrepresenting benchmark recall as absolute production recall.

### 6.4. Numerical example

Suppose a ground-truth benchmark contains 20 real bugs and 80 clean spots per rule. A tool raises 16 true alerts, 4 false alerts, and misses 4 real bugs:

- TP = 16.
- FP = 4.
- FN = 4.
- TN = 76.
- Precision = 16/(16+4) = 0.8 = 80%.
- Recall = 16/(16+4) = 0.8 = 80%.

These are **hypothetical illustrative numbers** to clarify formulas, not benchmark scores of any specific static analyzer.

### 6.5. False positives carry real costs

False findings that fail CI waste engineering time, breed alert fatigue, and tempt broad suppressions—burying genuine critical alerts in noise.

Improve signal by refining models, annotating contracts, adding test witnesses, baselining legacy alerts, tuning severities, or swapping rules—**not disabling checks wholesale**.

### 6.6. False negatives breed a dangerous "false sense of security"

A "0 findings" report can still miss bugs because:

- Active production directories were excluded from scan scope.
- Relevant rules were disabled.
- Aliasing, reflection, or FFI obscured paths.
- Analysis hit timeouts or depth caps.
- Buggy paths emerge only during runtime integration.
- Business properties lie outside the ruleset.

Thus, **"no findings in category X within scope Y under config Z"** is far more accurate than "the program is bug-free."

### 6.7. A finding does not prove reachability

If an analyzer flags "possible null dereference" on `T | None`, yet upstream runtime validation guarantees non-null in ways invisible to the tool, the finding may be a **runtime false positive**—or a helpful hint that the contract **is poorly expressed in code**.

Passing one non-null test never refutes the analyzer's null path. Inspect preconditions and the exact path.

### 6.8. Triage severity by risk, not badge color

A null dereference in demo-only code differs drastically from an auth bypass on a public endpoint. Tool severity is only a starting point; triage must weigh **reachability, input trust level, process privileges, reproducibility, impact, affected data, and mitigations**.

### 6.9. Suppressions carry risk

When suppressing a proven non-applicable warning, document:

- Exact rule ID and narrow location.
- Specific justification and protecting preconditions.
- Links to test cases, ADRs, or reviews.
- Owner and review trigger if code changes.
- Avoid broad suppressions masking unrelated call sites.

A module-wide `ignore all` silently hides future bugs.

### 6.10. Never silence checkers by breaking contracts

Inserting `assert x is not None` solely to appease a tool can turn a warning into a runtime crash if `x` actually arrives as `None`. Confirm **whether `x` is legitimately nullable in business logic**, then return an error, fallback, early return, or tighten the type contract properly.

### 6.11. A passing unrelated test never refutes a finding

If an analyzer warns about a path with `quantity=-1`, passing a test with `quantity=5` proves nothing. Refute findings by testing **the exact triggering condition**, proving path unreachability, or observing real upstream guards blocking that input per contract.

### 6.12. Triage workflow needs clear states

A clean triage state machine:

~~~text
NEW
 ├─ CONFIRMED_BUG → fix → regression test → closed
 ├─ FALSE_POSITIVE → evidence/suppression → review
 ├─ ACCEPTED_RISK → owner/expiry/mitigation
 ├─ NEEDS_INVESTIGATION → reproduce/model check
 └─ DUPLICATE → link root finding
~~~

**Accepted risk** is not "fixed"; **false positive** demands evidence rather than annoyance; and **duplicates** must not inflate independent bug metrics.

## 7. Type checking: contracts on values and operations

### 7.1. Types eliminate entire classes of invalid states

Type systems constrain which operations apply to values. Adding numbers vs. concatenating strings mean different things; compilers or type checkers reject type mismatches before execution.

Types **shrink the space of representable invalid states**, though they never define domain business rules on their own.

### 7.2. Static typing vs. dynamic typing

- **Static typing:** type relationships are checked before execution during compilation or static analysis, as in Rust, Java, C#, and TypeScript (at the type-checker layer).
- **Dynamic typing:** types and operation validity are checked at runtime during execution, as in ordinary Python and JavaScript.

This describes **when and how types are checked**, not a quality ranking of languages. Dynamically typed languages can adopt optional static type checkers; statically typed languages can still allow casts and runtime failures.

### 7.3. "Strong/weak typing" has no industry-wide consensus

Labels like **strong** and **weak typing** vary widely across texts—referring variously to implicit coercion, raw memory reinterpretation, or runtime type safety. Avoid basing precise engineering claims on "Python is strong, C is weak" without defining criteria.

When analyzing a bug, ask concrete questions: is there implicit conversion, which types check at compile time vs. runtime, are unsafe casts present, and does runtime code validate external inputs?

### 7.4. Nominal vs. structural typing

- **Nominal typing:** type compatibility depends on explicit declarations/names per language rules.
- **Structural typing:** compatibility depends on having the required attributes/methods structurally.

In Python typing, `Protocol` expresses structural contracts; in TypeScript, compatibility is largely structural. Many languages blend mechanisms, so check exact language semantics.

### 7.5. Generic types

`list[int]`, `dict[str, int]`, `Option<T>`, and `Result<T,E>` express parameterized container contracts, saving callers from guessing and casting element types.

Still, `list[int]` specifies neither element count, non-negativity, nor whether the caller is authorized to view those integers.

### 7.6. Union and nullable types

`find_task(id) -> Task | None` encodes two explicit possibilities: found vs. missing. Callers must check `None` before accessing fields.

Explicit nullability separates **nonexistence** from **valid values**; never return a dummy empty object that tricks callers into thinking a real record exists.

### 7.7. Sum types and error states

APIs can represent outcomes as:

~~~text
Result[Task, TaskError]
  ├─ Ok(task)
  └─ Err(reason)
~~~

This compels callers to handle both success and failure explicitly. It does not prevent backend errors, yet surfaces **error paths directly in the type contract** instead of hiding them.

### 7.8. Type inference

Compilers and checkers infer types from expressions:

~~~python
count = 3
title = "Learning static analysis"
~~~

You need not annotate every local variable to benefit. At public APIs, explicit annotations clarify contracts for integrators and reviewers; untrusted dynamic inputs still require dedicated runtime checks.

### 7.9. `Any` and `unknown` carry very different guarantees

In gradual type systems, `Any` opts out of static checks, opening **gaps in checker guarantees**. By contrast, TypeScript's `unknown` forces callers to **narrow or validate** before use.

Using `Any` is not automatically a bug, yet mark every spot where static guarantees stop and back it with runtime validation and tests.

### 7.10. Type assertions and casts do not validate data

Writing "trust me, treat this as type T" silences the checker while leaving **the underlying runtime value untouched**. If the data came from network JSON, casting never checks schemas—real parsing and validation are mandatory.

### 7.11. Refinement types and business constraints

Constraints like "positive integer" or "string up to 120 characters" can be modeled via **refinement types**, branded types with smart constructors, or validated value objects.

In mainstream type checkers, bare `int` or `str` **cannot enforce** `> 0` or max-length limits on their own.

### 7.12. Type checking does not prove authorization

An `Order` object can have perfect types while belonging to a different tenant. A token can match schema while being expired. A request carrying `user_id: str` never proves the caller may read that user.

Authorization, trust boundaries, transactions, and business invariants still demand runtime/DB enforcement and tests. **Type soundness does not equal product security.**

## 8. Python typing: from annotations to runtime checks

### 8.1. Type hints are static metadata

In standard Python, type annotations do not reject mismatched inputs at runtime:

~~~python
def double(value: int) -> int:
    return value * 2


assert double(3) == 6
assert double("a") == "aa"  # Python runtime still permits string multiplication.
~~~

The hint `value: int` informs human readers and static checkers; it **performs zero runtime validation** during calls.

### 8.2. Errors a static checker can catch

~~~python
def double(value: int) -> int:
    return value * 2


result = double("a")  # Checker can flag incompatible argument type.
~~~

Under tools like mypy or Pyright configured for a project, statically passing a `str` raises a warning. If a caller passes `Any`, checks can be bypassed—making typed coverage and strictness configs vital.

### 8.3. Optional and narrowing

~~~python
from typing import TypedDict


class Task(TypedDict):
    id: int
    title: str


def find_task(tasks: list[Task], task_id: int) -> Task | None:
    for task in tasks:
        if task["id"] == task_id:
            return task
    return None


def title_or_placeholder(tasks: list[Task], task_id: int) -> str:
    task = find_task(tasks, task_id)
    if task is None:
        return "(not found)"
    return task["title"]
~~~

After `if task is None`, the checker **narrows** `Task | None` down to `Task` on the remaining branch, verifying safe access.

### 8.4. An anti-pattern

~~~python
def unsafe_title(tasks: list[Task], task_id: int) -> str:
    task = find_task(tasks, task_id)
    return task["title"]  # task may be None.
~~~

Checkers warn "optional value may not be subscriptable." Silencing it with `# type: ignore` fixes nothing at runtime; handle the missing case explicitly per contract.

### 8.5. `Protocol` for dependency injection

~~~python
from typing import Protocol


class TaskReader(Protocol):
    def get_title(self, task_id: int) -> str | None:
        ...


def label_task(reader: TaskReader, task_id: int) -> str:
    title = reader.get_title(task_id)
    return title if title is not None else "(not found)"
~~~

`Protocol` tells the checker `reader` must expose a method returning `str | None`. It proves neither that a DB reader avoids timeouts, enforces permissions, nor lacks side effects.

### 8.6. Runtime validation at the JSON boundary

~~~python
import json
from typing import Any


def parse_quantity(text: str) -> int:
    raw: Any = json.loads(text)

    if not isinstance(raw, dict):
        raise ValueError("expected a JSON object")

    quantity = raw.get("quantity")
    # bool subclasses int in Python; contract requires a true int.
    if type(quantity) is not int or quantity <= 0:
        raise ValueError("quantity must be a positive integer")

    return quantity


assert parse_quantity('{"quantity": 2}') == 2
~~~

Here **runtime validation** enforces real boundary properties: JSON object with a true positive integer `quantity`. Real parsers also bound input size/JSON depth and handle `JSONDecodeError` cleanly per API error policies.

### 8.7. Never type-cast network data just to satisfy the checker

Anti-pattern:

~~~python
from typing import cast

def pretend_quantity(value: object) -> int:
    return cast(int, value)  # Runtime object is not converted to int.
~~~

`cast` merely instructs the checker to trust an assumption; it neither calls `int(value)`, parses, nor validates. If `value="abc"`, downstream arithmetic fails at runtime. Use real validators or converters with explicit error semantics.

### 8.8. Units and numeric bounds

`timeout: int` specifies neither **seconds vs. milliseconds** nor rejects `-1`. Prefer explicit names like `timeout_ms`, validated value objects/dataclasses enforcing ranges, and boundary tests/monitoring.

### 8.9. Type-safe yet business-wrong

~~~python
def calculate_total(price: int, quantity: int) -> int:
    return price - quantity
~~~

Inputs and output are all `int`, yet subtracting instead of multiplying violates business rules. Type checkers cannot know the domain formula requires multiplication—hence the need for **specs and tests**.

### 8.10. Checker configuration matters

Different checkers and strictness modes catch different subsets of bugs. Zero warnings under default settings **does not guarantee** all modules were checked, `Any` was disallowed, or third-party stubs are accurate.

Always report **checker version, config, covered files, and exit status**, never merely "typecheck passed."

## 9. TypeScript: build-time types vs. JavaScript runtime data

### 9.1. TypeScript does not validate runtime payloads automatically

TypeScript checks types statically at compile time. When emitted to JavaScript, type annotations vanish; they **do not validate** data arriving from networks or files.

~~~typescript
type Task = {
  id: number;
  title: string;
  completed: boolean;
};

function labelTask(task: Task): string {
  return task.title.trim();
}
~~~

If an API returns `title: null` and code assumes it matches `Task`, `.trim()` throws at runtime. A valid type alias proves nothing about external JSON.

### 9.2. Type assertions do not transform values

~~~typescript
const raw: unknown = JSON.parse('{"quantity":"two"}');
const guessed = raw as { quantity: number };
// guessed.quantity is still the string "two" at runtime.
~~~

`as` tells the compiler to trust your label; it converts nothing and checks nothing. To guarantee contract conformance, perform **runtime validation**.

### 9.3. Prefer `unknown` at data boundaries

~~~typescript
type OrderRequest = {
  productId: string;
  quantity: number;
};

function parseOrderRequest(text: string): OrderRequest {
  const raw: unknown = JSON.parse(text);

  if (typeof raw !== "object" || raw === null ||
      Array.isArray(raw)) {
    throw new Error("expected object");
  }

  const record = raw as Record<string, unknown>;
  if (typeof record.productId !== "string" ||
      record.productId.length === 0 ||
      typeof record.quantity !== "number" ||
      !Number.isSafeInteger(record.quantity) ||
      record.quantity <= 0) {
    throw new Error("invalid order request");
  }

  return {
    productId: record.productId,
    quantity: record.quantity,
  };
}
~~~

This checks structural types and basic integer bounds, yet still omits JSON size caps, `productId` max length, buyer permissions, product existence, and inventory checks. **Validation must cover the threat model and business contract**, not just crash prevention.

### 9.4. `unknown` vs. `any`

`unknown` forces developers to narrow or validate before using values. `any` disables checking across operations. Both exist in gradual typing, yet `any` at trust boundaries **erodes static guarantees**.

### 9.5. Optional and nullable fields

JSON can omit a field, set it to `null`, or supply a value. `field?: string` and `field: string | null` carry distinct meanings depending on compiler flags. Validation must distinguish missing vs. `null` vs. defaults—especially in `PATCH` APIs where "leave unchanged" differs from "clear value."

### 9.6. Literal unions and state machines

~~~typescript
type JobStatus = "pending" | "running" | "done" | "failed";

function isTerminal(status: JobStatus): boolean {
  return status === "done" || status === "failed";
}
~~~

Literal unions constrain valid status values in typed code, yet **do not enforce valid transitions**. A stale event can overwrite `done` back to `running` unless code verifies versions and transition rules.

### 9.7. Exhaustive switches and `never`

~~~typescript
type Result =
  | { kind: "ok"; value: number }
  | { kind: "error"; message: string };

function describe(result: Result): string {
  switch (result.kind) {
    case "ok":
      return String(result.value);
    case "error":
      return result.message;
    default: {
      const unreachable: never = result;
      return unreachable;
    }
  }
}
~~~

Adding a new union variant without handling it makes the `never` assignment fail type checking. Even so, an unvalidated external API payload at runtime could still carry an unexpected tag.

### 9.8. Structural typing does not prove semantics

An object with `id: number, title: string` matches `Task` structurally, yet `id` could be `-1`, `title` could be megabytes long, and the caller might lack permission to view it. **Structural shape ≠ business validity.**

### 9.9. Schema validators and type checkers complement each other

- Type checker: verifies type consistency across typed functions.
- Runtime schema validator: validates untrusted boundary payloads.
- Authorization: enforces actor rights on resources.
- Database: enforces uniqueness and transactions.
- Integration tests: verify behavior under bad inputs and retries.

Never bundle all five into a lazy claim: "it's TypeScript, so the API is safe."

### 9.10. Evaluating type-checker reliability

When reporting "typecheck passed," state included modules, compiler options, version, and notable uses of `any`, assertions, or unsafe APIs. Excluded files and untyped runtime inputs remain unverified by the checker.

## 10. Taint analysis: untrusted data and sensitive sinks

### 10.1. Source, propagation, sink

**Taint analysis** tracks data from an **untrusted source** across variables, fields, and functions into a **sensitive sink**:

~~~text
HTTP request parameter (SOURCE)
          |
      normalize()
          |
     service method
          |
      build_query()
          |
   database.execute() (SINK)
~~~

Its goal is flagging paths where untrusted data could control dangerous operations without context-appropriate checks. Warnings are **dataflow hypotheses**, not proof that every input triggers an exploit.

### 10.2. Validators, encoders, and parameterization differ

- **Validator:** confirms input lies within an allowed domain.
- **Output encoding/escaping:** formats data safely for a specific output syntax.
- **Parameterization:** separates data values from statement/query syntax.

HTML-escaped text is not safe for SQL or shell commands. A generic `"sanitize"` helper never guarantees safety across every sink type.

### 10.3. Parameterized query example

Explanatory anti-pattern:

~~~python
# Never concatenate user-supplied input directly into SQL syntax:
# sql = "SELECT ... WHERE owner_id = '" + user_input + "'"
~~~

Proper approach using DB API parameter binding:

~~~python
import sqlite3


def load_titles(conn: sqlite3.Connection, owner_id: str) -> list[str]:
    rows = conn.execute(
        "SELECT title FROM tasks WHERE owner_id = ?",
        (owner_id,),
    ).fetchall()
    return [row[0] for row in rows]
~~~

Parameter binding protects the **SQL syntax-vs.-data boundary** per DB API rules. Still, the function leaks data if the caller lacks permission for `owner_id`—**parameterization never solves authorization**.

### 10.4. Multi-function frameworks complicate tracking

Inputs flow through parsers, DTOs, normalizers, caches, services, and repositories before reaching sinks. Analyzers need models for propagation, aliasing, return values, and third-party frameworks. Missing models create false negatives; overly broad models create false positives.

### 10.5. Source does not mean malicious payload

Request data is untrusted in the threat model, yet most requests are benign. Handle inputs **safely** rather than rejecting everything—for instance, user-supplied titles are perfectly fine once length-bounded, parameterized in SQL, and encoded properly on output.

### 10.6. Path traversal and filesystems

Joining client-supplied paths onto storage directories can escape allowed roots if mishandled. When triaging findings, examine canonicalization, symlinks, permissions, check-vs.-open races, and OS APIs. Scanning merely for `".."` substrings is never sufficient protection.

Operate inside **allowed root directories with least privilege**, using OS-safe containment primitives.

### 10.7. SQL injection warnings differ from authorization bugs

Parameterized queries stop SQL syntax injection yet still return another tenant's records if the backend trusts a client-supplied `owner_id`. Enforce **actor/resource authorization contracts** and write cross-tenant integration tests.

### 10.8. Taint false positives

A helper may validate strictly while the analyzer fails to recognize it as a context-valid sanitizer. Inspect the real path for bypasses, then add custom models or narrow documented suppressions rather than assuming every "unsanitized input" alert is a bug.

### 10.9. Taint false negatives

Static engines can miss custom sources/sinks, reflection, native extensions, or dynamic dispatch. "Zero taint warnings" does not prove all untrusted data is safe—audit rulesets, model coverage, and boundary tests.

### 10.10. Risk requires privilege context

Evaluate every source→sink finding against input reachability, process/user privileges, business impact, and defense-in-depth layers. Never rank severity solely by rule name without tracing data and permissions.

## 11. Distinguishing detection sources: lint, type checkers, SAST, SCA, DAST

### 11.1. Linting

Linters check style, conventions, error-prone idioms, unused imports, unreachable branches, and API misuse. Modern linters incorporate semantic rules, yet rarely model deep types and dataflows.

Linting excels at **fast feedback** and standardizing common traps. Still, a green lint run is never proof of business correctness.

### 11.2. Static type checking

Type checkers verify signatures, generics, nullability, unions, and narrowing across analyzed code. They eliminate many module-wiring bugs yet guarantee neither external data validation, authorization, nor arithmetic bounds.

### 11.3. SAST

**Static Application Security Testing (SAST)** targets security risk patterns in source or intermediate representations: source→sink taint flows, dangerous APIs, insecure configs, and certain access flaws.

Tools assign confidence, severity, path traces, and CWE-style categories. Read those labels **in context**; never treat raw SAST output as confirmed exploitable vulnerabilities.

### 11.4. SCA

**Software Composition Analysis (SCA)** inspects dependencies, versions, and vulnerability/license/provenance advisories. An advisory on a library version is a crucial alert, yet **presence in the dependency graph** does not automatically mean the vulnerable function is reachable in your app.

Risk policies may still mandate upgrading regardless of reachability. Base decisions on severity, exploitability, exposure, patch availability, and product context.

### 11.5. Secret scanning

Secret scanners detect patterns resembling API keys or credentials committed to repositories, configs, or git history. They can flag dummy demo strings while missing secrets leaked into runtime logs or external systems.

When a real credential leaks, **deleting it from the latest commit** is rarely enough: rotate/revoke the secret and audit exposure per incident policy.

### 11.6. DAST

**Dynamic Application Security Testing (DAST)** probes a running application within authorized scope to observe live responses. It uncovers integration issues missed by SAST, though it rarely pinpoints the exact offending source line.

Never run active probing against unauthorized systems or unprotected production environments.

### 11.7. Fuzzing

Fuzzers generate/mutate inputs to hammer parsers/handlers for crashes, broken invariants, or sanitizer alerts. Coverage-guided fuzzers reach deep branches, bounded by seed corpus, harness quality, runtime budget, and oracle strength.

### 11.8. Sanitizers

AddressSanitizer, UndefinedBehaviorSanitizer, and ThreadSanitizer **instrument execution** to detect memory, undefined-behavior, and race errors when faulty paths execute on supported toolchains. Even though compilers insert instrumentation ahead of time, this is dynamic runtime evidence, not **pure static analysis**.

### 11.9. Formal methods

Logic contracts, SMT solvers, model checkers, and theorem provers prove properties over formal models. Evidence strength is high **under model assumptions**, yet does not automatically prove the environment/network/DB model matches real deployment.

### 11.10. Coverage tools

Line/branch coverage records which code executed during tests. High coverage shrinks unexecuted blind spots yet **says nothing about assertion strength**. Calling a function with zero assertions boosts coverage while catching zero regressions.

### 11.11. Mutation testing

Mutation testing injects controlled small changes into expressions/statements and checks whether tests fail. Surviving mutants indicate missing assertions or edge cases. Scores depend on mutant operators, equivalent mutants, and tooling—not an absolute correctness ruler.

### 11.12. Method selection table

| Practical question | Suitable tool | What the tool omits |
|---|---|---|
| Does code have error-prone idioms? | Lint, compiler warnings | Whether all paths behave right |
| Does a function return wrong types? | Static type checker | Whether runtime JSON is valid |
| Does user input reach a sensitive sink? | SAST/taint + review | Whether the path is truly exploitable |
| Does a dependency have known CVEs? | SCA + advisory review | Whether the vulnerable API is invoked |
| Did a credential land in Git? | Secret scanner | Leaks outside repo or runtime logs |
| Does the parser crash on weird bytes? | Fuzzing + sanitizers | Whether remaining untested inputs crash |
| Does the API match schema and error rules? | Contract/integration tests | Distributed race and state safety |
| Must a math invariant hold? | Proof reasoning + property tests | Assumptions outside the model |
| Does DB suffer lost updates under load? | Concurrency tests, transaction review | One clean run proves zero races |
| Why is production slow? | Logs, tracing, profiling | Symptoms alone do not pinpoint root cause |

### 11.13. Alert screens mix multiple engines

IDEs and CI combine compiler errors, lint warnings, type errors, and security findings in one panel. Record **engine, rule, version/config, and severity/confidence** during triage so you do not treat fundamentally different signals identically.

### 11.14. Do not pick tools by raw warning count

A noisy tool emitting 5,000 alerts is rarely better than one emitting 50 traceable, risk-aligned findings. Evaluate tools by **language coverage, risk classes, false-positive cost, actionable remediation, repeatability, and CI runtime cost**.

## 12. Reading and verifying a static finding

### 12.1. Anatomy of a finding report

A good finding includes:

- **Rule ID/category:** which property was checked.
- **Location:** suspected code line, not always the root cause.
- **Severity/confidence:** tool's preliminary estimate.
- **Source/trace:** dataflow path or conditions enabling the warning.
- **Assumptions:** especially external library models.
- **Suggested remediation:** a hint, not a guaranteed right answer.
- **Scope/limits:** excluded files, timeouts, unsupported constructs where applicable.

### 12.2. Possible-null-dereference warning

~~~python
def task_title(repo, task_id: int) -> str:
    task = repo.get(task_id)
    return task.title
~~~

If `repo.get` can return `None`, checkers flag `task.title`. Check the **repository contract** and callers. If missing tasks are valid scenarios, raise not-found or return a fallback per design:

~~~python
def task_title(repo, task_id: int) -> str:
    task = repo.get(task_id)
    if task is None:
        raise LookupError(f"task {task_id} not found")
    return task.title
~~~

This assumes the repo returns an object with `.title` when non-None. Type checkers narrow types here; integration tests confirm the real repo honors the contract.

### 12.3. Unassigned-variable warning

~~~python
def classify(value: int) -> str:
    if value >= 0:
        result = "nonnegative"
    return result  # Negative value -> result unassigned.
~~~

Passing a test at `value=5` does not refute the warning; `value=-3` reproduces the crash. Decide **whether negative values are allowed**, then handle that branch cleanly per spec.

### 12.4. Resource-leak warning

~~~python
from pathlib import Path


def read_text(path: Path) -> str:
    with path.open("r", encoding="utf-8") as stream:
        return stream.read()
~~~

Context managers close files upon exiting scope per runtime rules, even on exceptions. Still, they solve neither **path authorization**, concurrent file edits, nor unexpected encodings.

### 12.5. Unused-result warning

Some APIs return a success/failure boolean or status. Ignoring it lets the system claim "saved" after a failure. Check the API contract for **mandatory return checks**, noting not every return value requires inspection.

### 12.6. Unreachable-code warning

Contradictory branch conditions indicate unreachable code—often typos or dead legacy paths. Verify analyzer assumptions on overflow, aliasing, or feature flags before deleting branches with potential side effects.

### 12.7. Integer-overflow warning

If an untrusted count multiplies element size to allocate buffers, check overflow **before multiplication** and bound resource quotas. Compilers and type checkers catch parts of this yet lack domain bounds and memory budgets unless modeled explicitly.

### 12.8. Input-to-SQL/file-sink warnings

Check whether parameterization separates syntax, or for filesystems check canonicalization, symlinks, and permissions—plus business authorization. Never close a finding just because a helper named `sanitize` sits on the path without reading what it does.

### 12.9. Missing-await warning

Calling an async coroutine without `await` or scheduling only allocates a coroutine object without running it. Checkers/linters flag obvious omissions; verify against async framework lifecycles, error propagation, and cancellation policies.

### 12.10. Lock-discipline warning

If a shared resource is lock-protected yet one path reads/writes unlocked, analyzers flag a race. Inspect **aliasing and lock lifetime**, since locking only for a check and unlocking before use still leaves a TOCTOU window.

### 12.11. Do not insert assertions solely to silence tools

~~~python
assert task is not None
~~~

This satisfies type narrowing yet turns missing rows into unhandled crashes—and disappears under Python `-O` optimization flags. For business error cases, use explicit runtime validation and exceptions.

### 12.12. Triage evidence template

~~~text
Finding: possible-null-dereference
Source: repository.get(task_id) may return None
Sink: return task.title
Claim: execution path exists with task=None reaching attribute access
Assumptions: repo.get contract allows missing IDs
Verification:
  - read contract/stubs of repo.get
  - add unit test where repo returns None
  - check service error policy
Fix:
  - handle not-found explicitly and add regression test
Status:
  CONFIRMED / FALSE_POSITIVE / NEEDS_MORE_EVIDENCE
~~~

This is an **illustrative report template**. Never fabricate line numbers, run IDs, or tool results not observed in an actual project.

### 12.13. Test the exact path of the finding

If the warning requires `task=None`, passing a test with an existing task is irrelevant. If it warns about unvalidated input bypasses, supply input that reaches the bypass. Interpret test outcomes relative to **the finding's exact path and preconditions**.

### 12.14. Root causes often sit upstream

A warning at `save_task()` may stem from a caller passing unvalidated objects or breaking resource lifecycles earlier. Patching only the final line masks symptoms. Trace **source, invariants, and mutations** to fix at the proper boundary.

## 13. Combining multiple sources of evidence: from warnings to conclusions

### 13.1. Start from the claim to verify

Example claim: "The stock-deduction function never makes inventory negative under concurrent requests." Type checking confirms `quantity` is `int`; static analysis hunts for validation bypasses; unit tests verify `stock=5, quantity=2`; yet **concurrency** demands DB transactions/isolation, atomic updates, and concurrency tests. No single green badge covers all of it.

### 13.2. Claim → evidence map

| Claim | Primary evidence | Supporting evidence | Limitations |
|---|---|---|---|
| Function never dereferences `None` | Nullability/flow analysis | Missing-case unit test | Dynamic/FFI outside model |
| JSON holds positive `quantity` | Runtime validation | Boundary/property tests | Unchecked bypass paths |
| Input cannot alter SQL syntax | Parameterization + SAST/review | Integration tests | Custom unmodeled sinks |
| Stock stays non-negative concurrently | DB constraints / atomic transactions | Concurrency tests | Isolation and crash recovery |
| Files always close | Context managers / ownership | Leak analysis/tests | External native handles |
| API honors error contracts | Spec + contract tests | Logs / E2E | Deployment variations |
| Dependencies lack critical CVEs | SCA + policy review | Exposure assessment | Incomplete advisories/versions |

### 13.3. Observation differs from interpretation

A log `"request timeout"` is an **observation**. Concluding "the DB definitely did not commit" is an **interpretation**—wrong if the DB committed right before response loss. Separate observed facts, causal hypotheses, and discriminating checks.

### 13.4. Evidence has explicit scope

- **Verified within scope:** test input X passed at commit/env Y.
- **Supported hypothesis:** static path analysis indicates a bug path if Z occurs.
- **Not established:** no test or analysis addresses the broader claim yet.

Never turn "0 warnings" into "zero bugs in the repo," nor one unit test into proof of crash durability.

### 13.5. Independence of sources

Two static tools sharing the same rule engine are not two independent proofs. Three unit tests mocking the same repository wrongly all pass from the **same shared false assumption**. Method diversity beats warning counts: combine spec reviews, static checks, integration tests, and runtime telemetry.

Never add made-up probabilities or claim "99.99% guaranteed" without a real empirical reliability model.

### 13.6. Evidence chain

~~~text
Claim:
  Caller can access attribute on None.

Static clue:
  repository.get(id) -> Task | None
  caller accesses task.owner_id unguarded.

Contract evidence:
  Missing task is a valid scenario.

Reproduction:
  Fake repository returns None and unit test exercises path.

Fix:
  Handle not-found explicitly per API contract.

Regression:
  Test missing/existing paths and rerun type checker.

Remaining uncertainty:
  Other callers and live production integration.
~~~

This is an **illustrative reasoning chain**, not executed logs or test output.

### 13.7. When sources contradict each other

Suppose a static tool flags a possible use-after-free while a sanitizer stays silent. Either the static warning is a false positive, or the sanitizer never ran that path, skipped instrumenting a module, missed a rare race, or used a different allocator model. Build a **discriminating test** instead of picking whichever answer feels convenient.

### 13.8. Evidence ledger

| ID | Claim | Evidence | State | Limit |
|---|---|---|---|---|
| E1 | Missing task rejected | Unit test with fake repo | Verified within test scope | Real DB not tested |
| E2 | Unique IDs | DB schema unique constraint | Supported by schema | Concurrent inserts untested |
| E3 | No data race | TSan found nothing | Inconclusive | Finite tested interleavings |
| E4 | API rejects malformed JSON | Sandbox integration test | Verified within sandbox | Production config may differ |

This table is an interpretive template. Real projects record exact commits, tool versions/configs, and owners.

### 13.9. Do not count "three green tools" as three proofs

A function with `int -> int` types, clean lint, and passing unit tests may still subtract instead of multiply. All three tools cannot override a bad spec or wrong oracle. Anchor evidence on **the claim and failure model**, not green checkmarks.

### 13.10. Limitations must appear in conclusions

Every summary should note tested code/version/config, tried inputs, mocked dependencies, excluded paths, concurrency/crash/retry gaps, and unverified areas. "No X bugs detected in scope Y" is honest; "bug-free" is not.

### 13.11. Match verification depth to risk

A tiny formatter needs type checking and unit tests; payments and authorization demand strong transaction, retry, role, and provider integration evidence. Aim for **safe decisions at sensible cost**, not collecting tools for show.

## 14. Evidence-driven triage and debugging workflow

### 14.1. Step 1 — State a testable hypothesis

Instead of "SAST says unsafe," write: "When the repository returns None, the service dereferences an attribute instead of returning not-found." That states condition, location, and expected vs. faulty behavior.

### 14.2. Step 2 — Confirm the specification

When a task is missing, what status/error must the service return? Align on contracts before editing rather than inventing defaults that hide missing data.

### 14.3. Step 3 — Read the full path

Inspect sources, guards, transformations, sinks, feature flags, annotations, and tool assumptions. Confirm whether the code runs in production or only test helpers.

### 14.4. Step 4 — Build a minimal reproducer

Craft input hitting the flagged path: fake repo returning None, malformed JSON, missing headers, or barrier-synchronized concurrent threads. Never run destructive experiments against unauthorized systems.

### 14.5. Step 5 — Verify root cause

Check missing validation, broken type contracts, missing checker models, aliasing, TOCTOU races, DB transactions, drifted dependencies, or vague specs. Silencing warnings with casts or ignores never fixes root causes.

### 14.6. Step 6 — Fix at the right boundary

Validate untrusted inputs at API boundaries; enforce business invariants in domain layers; enforce uniqueness in the DB under concurrency; enforce business idempotency across retries. Do not pile everything into ad-hoc `if` checks.

### 14.7. Step 7 — Regression tests

Ensure the failing-path test checks expected fixed behavior. Cover neighboring edges: missing, empty, `None`, 0, negatives, max limits, malformed inputs, and state transitions.

### 14.8. Step 8 — Re-run complementary checks

Re-run type checking, linting, the originally firing SAST rule, unit tests, and integration/concurrency tests as appropriate. Clearly separate **checks actually run** from **planned checks**, never fabricating outcomes.

### 14.9. Step 9 — Audit sibling call sites sharing the contract

A flaw in `get_task() -> Task | None` likely affects other callers. Search owned call sites and enforce consistent contracts/guards—never equate patching one line with eliminating an entire bug class.

### 14.10. Step 10 — Deploy and observe

Monitor error rates, logs/traces, invariants, and user feedback post-release. Rare bugs staying quiet briefly prove nothing permanently; runtime evidence remains bounded by time and load.

### 14.11. Finding triage lifecycle

~~~text
NEW
  |
  v
TRIAGE
  ├─ FALSE_POSITIVE → evidence + scoped suppression
  ├─ NEEDS_MORE_EVIDENCE → path review / reproduction
  ├─ ACCEPTED_RISK → owner / mitigation / review date
  └─ CONFIRMED_BUG → fix → regression → review → release
~~~

**Accepted risk is not fixed; false positives require proof**, never mere inconvenience.

### 14.12. Example of an honest report

~~~text
Title: Missing task may cause unhandled attribute access
Observed: test with repository returning None raises exception
Expected: not-found response under API contract
Static evidence: optional dereference warning
Root cause: caller missing guard
Fix: explicit not-found branch
Verification: targeted test and type check (only when actually run)
Remaining: production integration and all callers not yet assessed
~~~

Never cite commit hashes, test statuses, or line counts unless directly observed in an actual project.

## 15. Case study: multi-layer defects in an order service

Consider a hypothetical example: an API accepts `product_id` and `quantity` from JSON, looks up the product, computes totals, and reserves stock. It demonstrates that **valid types, running code, and business correctness** are distinct properties.

### 15.1. Minimal specification

~~~text
Request:
  product_id: non-empty string
  quantity: integer, 1 <= quantity <= 1000

Product:
  unit_price >= 0 (in minor currency units)
  product exists and is sellable

Business:
  total = unit_price * quantity
  never reserve stock if available < quantity
  one reservation intent never deducts stock twice

Failure:
  invalid input never mutates DB
  missing product returns not-found
  failed transaction never returns business success
~~~

This is an **illustrative spec**, not evidence of an existing deployed API.

### 15.2. Code carrying implicit assumptions

~~~python
def calculate_total(repo, product_id: str, quantity: int) -> int:
    product = repo.find(product_id)
    return product.unit_price - quantity
~~~

Potential flaws:

1. `repo.find` returning `None` triggers an invalid dereference.
2. Negative, boolean, or string `quantity` at runtime lacks boundary validation.
3. Formula **subtracts** instead of **multiplying**, though both are type-valid on `int`.
4. Price units, currency, and rounding lack explicit contracts.
5. Caller authorization for the product is unchecked.
6. Reservations, transactions, and retries are ignored.

Type checkers catch (1) if `repo.find` returns `Product | None`, yet miss (3) because subtraction is valid on `int`.

### 15.3. Separating a validated pricing core

~~~python
def line_total(unit_price: int, quantity: int) -> int:
    if type(unit_price) is not int or unit_price < 0:
        raise ValueError("unit_price must be a nonnegative integer")
    if type(quantity) is not int or not (1 <= quantity <= 1000):
        raise ValueError("quantity out of range")

    return unit_price * quantity
~~~

This uses **integer minor currency units** to avoid binary float bugs. It omits taxes/discounts, currency conversion, and DB integer limits. API runtime validation and authorization remain necessary separately.

### 15.4. Static evidence

- Type checker verifies typed callers pass `int` arguments.
- Flow analysis flags optional dereferences when products are missing.
- Linters catch certain suspicious idioms/branches.
- No generic tool knows the business formula must multiply without domain contracts/rules.

### 15.5. Illustrative unit tests

~~~python
import unittest


class LineTotalTests(unittest.TestCase):
    def test_normal(self):
        self.assertEqual(line_total(25000, 2), 50000)

    def test_zero_price(self):
        self.assertEqual(line_total(0, 3), 0)

    def test_invalid_quantities(self):
        for quantity in (0, -1, True, 1001):
            with self.subTest(quantity=quantity):
                with self.assertRaises(ValueError):
                    line_total(25000, quantity)

    def test_negative_price(self):
        with self.assertRaises(ValueError):
            line_total(-1, 2)
~~~

These are **proposed tests to run**, not execution reports from authoring this lesson. They verify select inputs and boundaries, not DB concurrency.

### 15.6. Specification property

For `price >= 0`, `1 <= quantity <= 1000`, without taxes or discounts:

\[
line\_total(p,q)=p\cdot q.
\]

Property-based tests generate wide valid pairs, asserting non-negativity and the formula. If pricing rules change, update the property; **oracles follow specs**, not arbitrary code.

### 15.7. Database concurrency

Suppose `available=5`, and two concurrent requests both reserve 4. If both read 5 and write 1, they reserve 8 despite stock being 5. Sequential unit tests still pass.

Use conditional updates inside transactions:

~~~sql
UPDATE inventory
SET available = available - 4
WHERE product_id = 'P01'
  AND available >= 4;
~~~

Check affected row counts, commits, and unique reservation keys against retry duplicates. This SQL illustrates part of a design, not a complete inventory workflow.

### 15.8. Evidence matrix by claim

| Claim | Available evidence | Still needed |
|---|---|---|
| Callers pass right types | Checker across typed callers | Runtime boundary / `Any` checks |
| Quantity is positive | Guard inside `line_total` | All callers + API tests |
| Formula computes right total | Spec + unit/property tests | Currency, discounts, rounding |
| Never oversell stock | Proposed atomic SQL/constraints | DB transaction/concurrency tests |
| Retries do not deduct twice | None yet | Idempotency keys + business constraints |
| Access permissions enforced | None yet | Auth policies + integration tests |
| Crash durability | None yet | Transaction/durability evidence |

**Gaps in verified rows drive the next testing plan**, rather than pretending the system is already safe.

### 15.9. Same type, different units

`unit_price: int` could mean VND in module A and cents in module B. Checkers cannot spot unit mismatches when both use bare `int`. Value objects, explicit `currency` fields, explicit conversions, and contract tests prevent these bugs.

### 15.10. Choosing where to fix

API boundaries validate JSON; domain cores enforce business invariants; repositories declare `Product | None`; DBs enforce transactions/uniqueness; auth layers enforce access; tests and metrics monitor outcomes. **Each layer guards a clear boundary**—not layers for ceremony.

## 16. Integrating type checking and static analysis into CI

### 16.1. Value of early checks

Catching a type mismatch or unhandled `None` in a PR is far cheaper than post-deploy. CI ensures repeatable checks tied to exact commits instead of relying on individual laptops.

### 16.2. Typical pipeline

~~~text
Pull request
   |
   +--> formatting / lint
   +--> static type checking
   +--> unit tests
   +--> SAST (selected modules/rules)
   +--> dependency + secret checks
   +--> integration / contract tests (where env available)
   |
   v
Review (claim + evidence + limitations)
   |
   v
Merge / release
   |
   v
Observability + incident feedback
~~~

Not every deep tool must block every commit; balance depth, cost, and feedback speed.

### 16.3. Reference commands

In a Python project **with these tools installed and configured**:

~~~bash
python -m mypy src
python -m unittest discover -s tests
~~~

This does not assert `mypy` is installed, `src/tests` directories exist, or tests use `unittest`. Always inspect project manifests/configs first.

### 16.4. Scan scopes can miss code

A passing tool run means only selected files and rules passed under that config. Inspect excluded paths, generated/vendor code, strictness flags, suppressions, timeouts, and tool versions. A "false green" pipeline might simply be scanning the wrong directory.

### 16.5. Baselines for legacy codebases

Enabling an analyzer on old code may uncover hundreds of warnings. Create a transparent baseline with owners/reviews to block **new defects** while prioritizing severe existing risks—baselines never absolve legacy risk forever.

### 16.6. Narrow suppressions

For proven non-applicable findings, record rule ID, narrow scope, justification, evidence, and review trigger. Ignoring an entire module risks hiding unrelated future defects.

### 16.7. Tiering rules by cost and severity

Fast linters and type checks fit every PR. Heavy deep analysis, long fuzz runs, or full dependency audits can run on dedicated schedules—though critical findings in public-facing paths may block merges immediately per risk policy.

### 16.8. Never optimize metrics by silencing errors

If checkers report spreading `Any`, inserting casts or ignores cleans up dashboards while hollowing out guarantees. Proper fixes repair contracts, validation, or modeling, backed by regression tests.

### 16.9. Metrics worth tracking

Track new findings, triage latency, confirmed TP/FP rates on audited samples, active suppressions, type coverage, escaped production bugs, and test flakiness. Never judge engineers solely by raw warning counts, which incentivizes hiding alerts.

### 16.10. Reviews require matching evidence

A PR fixing null handling needs missing-ID behavior, test results, and API impact notes. A PR changing DB transactions needs concurrency/integration evidence; "typecheck passed" alone is insufficient.

### 16.11. CI executes code and carries risks

Build scripts, dependencies, and integration tests can trigger side effects. Use isolated runners, secret managers, and authorized test accounts; never blindly run destructive or live-service commands copied from Markdown.

### 16.12. "CI passed" is a scoped conclusion

Report "mypy and unit tests passed under config X, commit Y, result Z," rather than "zero bugs remain." If any step was skipped or timed out, report it explicitly rather than marking pass.

## 17. Designing types to eliminate invalid states

### 17.1. Why bare `int` is often insufficient

A function taking three ints `value, rate, scale` lets callers swap `rate` and `scale` invisibly to type checkers. Use keyword-only parameters, value objects, or distinct unit types.

### 17.2. Keyword-only arguments

~~~python
def convert_amount(
    value: int, *, rate: int, scale: int
) -> int:
    if scale <= 0:
        raise ValueError("scale must be positive")
    return value * rate // scale


assert convert_amount(100, rate=3, scale=2) == 150
~~~

Keyword-only arguments prevent positional swaps; runtime checks guard division by zero. Rounding formulas and DB integer limits still need explicit contracts.

### 17.3. Value objects preserving invariants

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class PositiveQuantity:
    value: int

    def __post_init__(self) -> None:
        if type(self.value) is not int or self.value <= 0:
            raise ValueError("quantity must be positive")
~~~

Standard construction guarantees valid values under the model. Deserialization, unsafe manipulation, or bypass paths still need runtime attention.

### 17.4. Type-state design

Pipelines can encode stages as distinct types:

~~~text
RawRequest
    |
validate() -> ValidatedOrder
    |
authorize() -> AuthorizedOrder
    |
persist() -> PersistedOrder
~~~

Types prevent calling stages out of order in typed code, yet naming a type `AuthorizedOrder` cannot replace **actually checking permissions**, nor does `PersistedOrder` create DB transactions automatically.

### 17.5. Sum types for explicit errors

Return type `Ok(Task) | NotFound | Unauthorized | Conflict` nudges callers to handle every error variant exhaustively. This helps catch unhandled variants when new errors are added, though runtime network responses still need schema validation.

### 17.6. Non-null and non-empty are distinct

A non-null `list[int]` can still be empty (`values[0]` fails without a length check); `int` is not automatically positive. Pair types with explicit runtime checks/refinements for value domains.

### 17.7. Ownership is a distinct type-level guarantee

Rust's ownership/borrow checker prevents many use-after-free and data-race bugs at compile time, whereas Python/TypeScript target different guarantees. Even with ownership safety, logic bugs, `unsafe`/FFI, resource exhaustion, and distributed concurrency require separate verification.

### 17.8. Distinct domain IDs sharing one underlying structure

`CustomerId` and `OrderId` may both be UUID strings yet must never be swapped. `NewType`, branded types, or wrapper classes catch mix-ups; DB/API layers still must check object existence and caller permissions.

### 17.9. Type coverage is not test coverage

Fully typed code can be completely untested; unit tests can exercise untyped `Any` paths. Both metrics complement each other and never add up to "100% correct."

### 17.10. Avoid over-engineering trivial wrappers

Do not wrap every trivial variable into heavy boilerplate. Focus wrappers on confusion-prone boundaries: currency, time units, IDs, workflow states, nullable results, and validated inputs, balancing safety with ergonomics.

### 17.11. Types clarify contracts during review

`reserve(quantity: PositiveQuantity) -> ReservationResult` communicates far more than an anonymous `int`. Still, it says nothing about DB transactions, retries, or idempotency keys—design docs and tests remain essential.

### 17.12. Types express part of a specification, not all of it

When requirements involve side effects, permissions, or latency, pair types with **other evidence**. Perfect types never turn a broken algorithm into a right one.

## 18. Concurrency and distributed systems: why static reports fall short

### 18.1. Data races vs. race conditions

A **data race** in memory models like C/C++ involves unsynchronized concurrent accesses to the same memory location where at least one is a write. A **race condition** is broader: outcomes depend on event interleavings, including across processes or networked services.

Static type checkers verify two variables are integers without proving concurrent schedules preserve business rules.

### 18.2. Lost-update example

~~~text
Initial counter = 10

Worker A              Worker B
read 10                read 10
compute 11             compute 11
write 11               write 11

Expected after 2 increments: 12
Observed possibility:         11
~~~

Both functions can type-check cleanly and pass sequential unit tests. The flaw is **missing synchronization and atomicity**, not typing.

### 18.3. Within one process: locks and atomic operations

Locks guard read–modify–write only if **every path** accessing that shared state obeys the locking protocol and scope. Atomic increments handle single counters yet cannot preserve multi-field invariants.

Static race detectors and ThreadSanitizer catch many shared-memory data races in supported languages; zero warnings never prove every schedule safe.

### 18.4. In databases: isolation and atomic updates

When separate processes update the same DB row, in-memory locks inside one process **do not coordinate** with other processes. Rely on DB transaction isolation, row locks, atomic conditional updates, and uniqueness constraints.

Inventory reservation example:

~~~sql
UPDATE inventory
SET available = available - 2
WHERE product_id = 'P01'
  AND available >= 2;
~~~

Verify affected row counts and commits. Multi-table or cross-service workflows still require transactions and compensation/idempotency per contract.

### 18.5. Retries duplicating side effects

When a payment provider call times out, the provider may have committed before the response dropped; retrying with a fresh ID risks double charging. This distributed flaw **cannot be inferred from return types**.

Require provider-side idempotency keys, reconciliation lookups, retry caps, and business-effect monitoring. Unit tests with fakes never prove live provider semantics match.

### 18.6. At-least-once delivery and duplicates

A consumer can commit to the DB and crash before ACKing; the broker redelivers. Static types never stop double-deducting inventory on redelivery. Enforce **business idempotency keys**, transactional inbox markers, or unique constraints.

### 18.7. Out-of-order event versions

An older `OrderConfirmed(version=2)` arriving after `OrderCancelled(version=3)` overwrites newer state unless consumers check versions/state machines. Both events match schemas perfectly while violating **business ordering**.

Enforce version checks, partition ordering policies, buffering/reconciliation, or per-key serialized processing.

### 18.8. Network failures and uncertain outcomes

TCP timeouts, HTTP 502s, lost ACKs, and process restarts leave side-effect commit status unknown. `"client disconnected"` logs never prove DB rollback. Combine traces, request IDs, DB records, provider lookups, and retry logs.

### 18.9. Concurrency tests must assert final state

Never assert merely "handler called twice." Assert invariants: non-negative stock, valid reservation count, and charges per business key. Running a handler multiple times while committing only one side effect may be valid behavior under at-least-once delivery.

### 18.10. Why chaos testing is not exhaustive proof

Killing workers or severing networks in authorized environments exposes failure windows, yet testing once at one moment misses countless interleavings and transitions. Pair **fault models, invariants, static reviews, and repeated controlled runs**.

### 18.11. Evidence matrix for concurrency risks

| Risk | Analytical evidence | Execution evidence |
|---|---|---|
| Shared-memory data race | Ownership / lock discipline review | TSan / stress tests |
| DB lost update | Transaction / isolation review | Concurrent transaction tests |
| Duplicate message effect | Idempotency / unique-key analysis | Redelivery simulation |
| Out-of-order events | Version / state-machine spec | Out-of-order replay tests |
| Ambiguous timeout outcome | Idempotency / provider contract | Timeout + reconciliation tests |
| Resource saturation | Queueing / capacity models | Load tests, telemetry |

### 18.12. Never equate "well-typed" with "correct system"

Types are vital foundations, yet express neither ordering, concurrency, permissions, timing, nor out-of-process side effects. Capture those explicitly in **specs, implementations, and dedicated evidence**.

## 19. Specifications, properties, and formal reasoning for correctness

### 19.1. Where do test oracles come from?

To declare an output right, a check needs an **oracle**: specification, formula, model, verified dataset, or business rule. Copying expected outputs from current code merely perpetuates existing bugs.

### 19.2. Preconditions and postconditions

Binary search on an ascending sorted array:

~~~text
Precondition:
  array is sorted ascending
  left/right within valid bounds

Postcondition:
  returns index i such that array[i] = target
  or returns not-found if target is absent
~~~

Unit tests check select sorted cases. A proof establishes correctness **provided the precondition genuinely holds**; passing an unsorted array invalidates the proof's guarantee.

### 19.3. Loop invariants

Loops maintain an invariant before and after every iteration. For binary search, if `target` exists in the array, it remains inside the active search interval given sorted order and proper bound updates.

Static/formal tools verify invariants only against models of integer bounds, overflows, array limits, and termination; proofs never emerge automatically from basic type annotations.

### 19.4. Hoare-style reasoning

Written as:

\[
\{P\}\ C\ \{Q\}
\]

where \(P\) is the precondition, \(C\) is the program, and \(Q\) is the postcondition. **Partial correctness** states: starting in a state satisfying \(P\), if \(C\) terminates normally under the model, \(Q\) holds.

**Total correctness** additionally requires termination. In distributed systems, network failures and retries also need explicit progress models beyond final state alone.

### 19.5. A simple invariant example

For `clamp(x, lower, upper)` with precondition `lower <= upper`, postcondition:

\[
lower\le clamp(x,lower,upper)\le upper.
\]

Implementation:

~~~python
def clamp(x: int, lower: int, upper: int) -> int:
    if lower > upper:
        raise ValueError("invalid bounds")
    return max(lower, min(x, upper))
~~~

A short proof using min/max properties establishes the postcondition. Unit/property tests with extreme `x` and equal bounds supply execution evidence. Bare `int` types alone never enforce `lower <= upper`.

### 19.6. Metamorphic testing

When exact outputs for huge inputs are hard to precompute, test **relationships across executions**. For example, `clamp` is idempotent:

\[
clamp(clamp(x,a,b),a,b)=clamp(x,a,b)
\]

for `a <= b`. Tests generate many `x, a, b` triples and assert the identity without hand-computing expected answers per triple.

### 19.7. Differential testing

Comparing two independent implementations on identical inputs exposes disagreements. Still, both can share a bug, and disagreements alone do not reveal which side is right. Pair with specs/oracles and separate benign differences in floats, serialization, or runtimes.

### 19.8. Mutation testing audits assertion strength

If a suite runs `return x * 2` without asserting output, mutating it to `return x + 2` still passes—exposing a missing oracle. Mutation testing uncovers weak assertions, bounded by equivalent mutants and tool operators.

### 19.9. Model checking state machines

For `PENDING → CONFIRMED → CANCELLED`, a model checker verifies "never returns to PENDING after CANCELLED." If the model omits retries or concurrent writers, the property holds in the narrow model while real DB/broker code might still violate it.

### 19.10. Termination and complexity

An algorithm may return right answers when halting yet take hours or diverge on edge inputs. Ranking functions and loop invariants prove termination; Big-O models scalability. Static analyzers verify limited patterns, so supplement with benchmarks, load tests, and resource caps.

### 19.11. Document proof assumptions

A proof may assume mathematical unbounded integers, whereas C uses fixed-width integers with overflow. A proof assuming atomic map operations fails across processes. Always state **type models, overflow rules, concurrency, and environment assumptions** instead of projecting proofs onto every runtime.

### 19.12. Right-sizing formal methods

Not every app needs a theorem prover. Clear design-doc invariants, validated constructors, and unit/property tests yield huge value. Safety-critical software, cryptographic protocols, and consensus systems justify deeper formal verification—always validating model assumptions against real code.

## 20. Performance, resources, and observability as distinct evidence

### 20.1. Correctness differs from performance

A function can be type-safe, bounds-safe, and return accurate answers while taking hours on large inputs. A service can work under light load yet collapse into timeouts under traffic spikes. Static complexity analysis and runtime tests complement each other.

### 20.2. Big-O is a model, not a production measurement

\(O(n\log n)\) beats \(O(n^2)\) asymptotically, yet constants, memory locality, I/O, caches, and real input sizes govern live speed. Never claim a refactor is faster purely from Big-O without measuring representative workloads.

### 20.3. Profiling

Profilers reveal where CPU, time, or memory went during sampled runs, locating hotspots invisible to static analyzers. Results depend on workload, sampling, compiler optimizations, and environment—one profile never proves identical bottlenecks everywhere.

### 20.4. Load testing

Load tests verify latency, throughput, and error rates under defined request loads. Check datasets, concurrency, warm-ups, p95/p99, resource utilization, and dependency quotas—not average latency alone.

### 20.5. Memory leaks and resource exhaustion

Type checking passes even when a cache retains references forever. Allocation tracking, heap profiles, soak/endurance tests, and memory metrics provide growth evidence. Never confuse memory leaks with use-after-free or memory corruption.

### 20.6. Queue backlogs and downstream capacity

If producers emit \(\lambda\) jobs/sec and consumers finish \(\mu\) jobs/sec with \(\lambda > \mu\), queue backlog grows roughly as \((\lambda-\mu)\Delta t\), ignoring retries, drops, and variance. Static type checking cannot detect insufficient capacity; rely on telemetry, backpressure, and capacity planning.

### 20.7. Observability and blind spots

An error absent from logs may simply be uninstrumented, sampled out, uncaught, or never triggered yet. Always account for **what is actually instrumented** before drawing conclusions from runtime data.

### 20.8. Environmental variance

Performance depends on OS schedulers, network RTTs, DB locks, GC pauses, filesystems, and hardware. Record versions, configs, trial counts, and distributions—never treat one benchmark as absolute truth.

### 20.9. Matching analytical and empirical evidence

| Claim | Analytical source | Empirical source |
|---|---|---|
| Algorithm is \(O(n^2)\) | Loop complexity analysis | Benchmarks across input sizes \(n\) |
| Memory stays bounded | Ownership / cache eviction review | Heap profiles, endurance tests |
| API meets p99 deadline | Capacity model | Load tests, production telemetry |
| Queues drain without unbounded lag | Arrival/service rate model | Oldest-message age, queue lag |
| Recursion will not overflow stack | Recursion depth bound | Stress/limit tests |
| No file-descriptor leaks | Scoped ownership reasoning | Open-descriptor count under load |

### 20.10. Optimize only after identifying bottlenecks

Never strip validation or insert unsafe casts just to win benchmarks—trading speed for security or data-corruption bugs. Keep invariants and regression tests intact and re-measure on representative workloads.

### 20.11. Quality is multi-dimensional

"Typecheck passed, tests passed" answers nothing about p99 latency, crash recovery, or authorization. Software quality needs **layered evidence matched to real requirements**, with clear boundaries and priorities.

### 20.12. Production telemetry generates new questions

Spikes in error rates, queue lag, anomalous values, and timeouts drive fresh hypotheses for static checks and new tests. This is an **operational feedback loop**, never a substitute for pre-release verification.

## 21. Case study 2: binary parser, machine types, and layered checks

A service receives a message with a 2-byte header followed by `count` 4-byte records. Because bytes arrive from untrusted files/networks, the parser must enforce length and resource limits strictly.

### 21.1. Hypothetical format contract

~~~text
Byte 0: version = 1
Byte 1: count in range 0..16
Following: count records, 4 bytes each
Expected length = 2 + count * 4
No trailing bytes; reject any other version.
~~~

Limits here are chosen for **clear reasoning and testability**, not a real protocol spec.

### 21.2. Python implementation per contract

~~~python
def parse_records(data: bytes) -> list[bytes]:
    if len(data) < 2:
        raise ValueError("truncated header")

    version, count = data[0], data[1]
    if version != 1 or count > 16:
        raise ValueError("invalid header")

    expected = 2 + count * 4
    if len(data) != expected:
        raise ValueError("invalid payload length")

    return [
        data[2 + i * 4 : 2 + (i + 1) * 4]
        for i in range(count)
    ]


assert parse_records(bytes([1, 1, 10, 20, 30, 40])) == [
    bytes([10, 20, 30, 40])
]
assert parse_records(bytes([1, 0])) == []
~~~

In standard Python, `bytes` slicing is bounds-checked and avoids out-of-bounds memory reads; however, **returning business-accurate records** still depends on format math and resource limits.

### 21.3. What does the static type checker guarantee?

Annotations enforce `bytes` input and `list[bytes]` output across typed callers, knowing nothing of `version=1`, `max count=16`, or length equality. Those checks run **at runtime**.

Porting this parser to a low-level language with raw pointers adds bounds, lifetime, and integer-overflow concerns; the same format contract applies while **runtime memory safety differs**.

### 21.4. Boundary tests

~~~python
import unittest


class ParserTests(unittest.TestCase):
    def test_zero_records(self):
        self.assertEqual(parse_records(bytes([1, 0])), [])

    def test_one_record(self):
        self.assertEqual(
            parse_records(bytes([1, 1, 10, 20, 30, 40])),
            [bytes([10, 20, 30, 40])],
        )

    def test_short_header(self):
        with self.assertRaises(ValueError):
            parse_records(bytes([1]))

    def test_short_payload(self):
        with self.assertRaises(ValueError):
            parse_records(bytes([1, 1, 10, 20, 30]))

    def test_extra_byte(self):
        with self.assertRaises(ValueError):
            parse_records(bytes([1, 0, 99]))

    def test_invalid_count(self):
        with self.assertRaises(ValueError):
            parse_records(bytes([1, 17]))
~~~

These tests can live beside the function in a demo project; **never claim they were executed** without an actual test report.

### 21.5. Checkable property

For every valid message:

\[
len(parse\_records(data))=count
\]

and each record has length 4 bytes, concatenating back in order to `data[2:]`. Malformed messages must raise controlled errors rather than returning truncated lists silently.

### 21.6. Complementary fuzzing

Fuzzers supply empty bytes, unexpected versions, max counts, truncated payloads, and trailing garbage. For a C implementation, ASan/UBSan catch OOB/UB paths hit during execution; static analyzers and linters flag issues ahead of time. Still, clean fuzzing proves safety neither for all inputs nor all C paths.

### 21.7. Security boundary

A length-valid packet can still carry forbidden record values, bad checksums, or unauthorized sender identities. The parser guards only the **structural boundary**; semantic validation and authentication belong to protocol/application layers.

### 21.8. What if a tool emits a false positive?

Suppose SAST warns `expected` might overflow even though `count <= 16` was enforced right above. Code review confirms `2 + count * 4 <= 66` for Python integers. Rather than disabling checks broadly, clarify contracts or narrow annotations; in C, also verify `count`'s width and `size_t` overflow rules.

### 21.9. From demo to production

A production parser also needs max request byte caps, memory quotas, timeouts, version compatibility, error taxonomies, sanitized logs, and real protocol fixtures. Type checking plus six unit tests do not certify an entire service.

### 21.10. Synthesis takeaway

Network inputs pass through **type boundaries → length checks → semantic validation → business authorization → persistence**. Every layer demands properly scoped evidence: static typing/flow, boundary tests, fuzzing, transaction reviews, and telemetry.

## 22. Common misconceptions and reasoning errors

| Misconception | Why it is wrong | Better reasoning |
|---|---|---|
| "Static analysis means running the program with no inputs" | It analyzes code/models; the tool runs, not all target paths | State what is analyzed and tool assumptions |
| "Analyzer warnings are guaranteed real bugs" | Approximations cause false positives | Inspect path reachability and contracts |
| "Zero warnings means completely safe" | False negatives, missing rules, excluded paths exist | State scan scope and add tests/reviews |
| "Sound means everything is right" | Soundness holds only per property, model, and assumptions | Name the exact property |
| "False positives mean the tool is useless" | Often stem from missing context/models | Triage, refine models, suppress narrowly |
| "False negatives mean tests disproved the tool" | Static and dynamic tools cover different scopes | Inspect unanalyzed paths |
| "Precision = few warnings" | Requires verified TP/FP ground truth | Measure on triaged samples |
| "Recall can be computed over unknown bugs in whole repos" | Unknown false negatives cannot be counted | Use ground-truth benchmarks and note limits |
| "Two tools flagging the same thing = two independent proofs" | They may share the same engine or ruleset | Check underlying models/sources |
| "Many passing tests = guaranteed right" | Shared wrong oracles or fixtures still pass | Verify specs and independence |
| "100% line coverage = 100% correctness" | Measures execution, not assertion strength | Add properties, mutation testing, reviews |
| "Python type hints validate at runtime" | Hints usually are not enforced at runtime | Parse and validate at boundaries |
| "TypeScript `as T` converts data into T" | Assertions leave runtime objects untouched | Use runtime schema validators |
| "`int` means positive number" | Bare `int` lacks `> 0` refinement | Enforce via checked constructors/validation |
| "`list[int]` is always non-empty" | Lists can be empty | Check lengths or refine types |
| "Having an `Order` type means caller has access" | Types carry no authorization policy | Write authorization tests |
| "A status union blocks invalid state transitions" | Valid values differ from valid transitions | Enforce state machines / versions |
| "Taint = all user input is malicious" | Untrusted simply means requiring checks | Validate/encode/parameterize per sink |
| "HTML escaping protects SQL queries" | Contexts and syntaxes differ | Use sink-specific APIs |
| "Parameterized queries stop cross-tenant leaks" | Protects query syntax, not access rights | Verify actor/resource permissions |
| "SCA advisories prove exploitability" | Reachability and context may differ | Triage risk + enforce patch policies |
| "Passing lint proves security" | Linters miss deep business/trust logic | Use SAST, reviews, layered tests |
| "DAST needs no permission since it's just testing" | Can impact live services | Respect scope and sandboxes |
| "Clean sanitizer runs prove zero UAFs" | Covers only instrumented executed paths | Pair fuzzing, stress tests, ownership reviews |
| "Fuzzing without crashes proves parser handles all inputs" | Corpus, oracle, and budget are finite | Add properties, proofs, coverage checks |
| "Fake DB unit tests prove DB transactions" | Fakes lack isolation and crash recovery | Run real integration/concurrency tests |
| "Timeout = operation did not commit" | Responses drop after server commit | Use idempotency and reconciliation |
| "At-least-once guarantees once-only effects" | Brokers redeliver on lost ACKs | Add business deduplication/transactions |
| "Atomic counters protect whole workflows" | Multi-field invariants and DB/network differ | Review full synchronization scope |
| "One clean concurrency test means zero races" | Explores finite schedules | Enforce invariants + stress/static reviews |
| "Big-O guarantees good p99" | Constants, I/O, and networks dominate live latency | Benchmark and observe |
| "Laptop profiles apply to production" | Workloads and hardware differ | Measure in representative environments |
| "Inserting casts fixes type bugs" | Casts mask broken assumptions | Fix validation and contracts |
| "Suppressing a warning fixes the bug" | Underlying risk may persist | Document scoped reasons and owners |
| "Old baselines never need revisiting" | Legacy risk debt remains | Prioritize fixes by severity |
| "Green CI = bug-free repo" | CI checks only enabled jobs | Audit scan scope and report bounds |
| "Generated code needs zero checks" | Can harbor bugs or dependency risks | Define clear provenance and scan policies |
| "A model proof guarantees all runtime environments" | Models diverge from real runtimes | Validate assumptions and integration |
| "No error logs means errors never happened" | Sampling or missing instrumentation hides errors | Audit observability coverage |
| "High-severity alerts must be fixed blindly without verifying" | May be FPs, though delay carries risk | Triage promptly by impact and reachability |
| "Editing test expectations to pass fixes code" | Can institutionalize regressions | Check specifications first |
| "Type coverage and test coverage are the same" | Measure completely different dimensions | Combine rather than substitute |
| "Static tools make manual reviews obsolete" | Tools miss domain semantics and design flaws | Review failure models and assumptions |
| "Security equals SAST on source code" | Dependencies, runtime, auth, configs, people all matter | Practice defense in depth |
| "More metrics prove causation" | Correlation never proves causation | Form hypotheses and run discriminating tests |
| "No evidence of bugs = evidence of no bugs" | Absence of evidence ≠ evidence of absence | State observation levels and scopes |

## 23. Practice exercises with guided solutions

These scenarios exercise static/dynamic evidence integration. Before reading solutions, identify **claim, scope, assumptions, faulty path, verification method, and conclusion limits**. Never run tools against unauthorized systems.

### Exercise 1 — Static or dynamic?

A tool scans the AST and flags a branch that never assigns a variable before returning. A test runner calls the function with `score=10` and catches an exception.

**Task:** Classify both evidence sources.

**Guided solution:** AST/flow scanning is **static analysis**, deducing an uninitialized path. The test runner is **dynamic execution**, observing a crash on one concrete input. Both support one defect hypothesis yet neither proves every path in the program was checked.

### Exercise 2 — A warning is not a guaranteed bug

A tool warns of a possible null dereference, yet the developer insists the repository always returns an object.

**Task:** What must be checked before closing the finding?

**Guided solution:** Inspect the repository contract and all implementations, checking missing-ID paths, cache/DB errors, callers, and annotations. If real logic/types guarantee non-null across all invoked paths, document the evidence and update the model/typing. Verbal assurance alone cannot justify suppression.

### Exercise 3 — Zero findings

A project runs a type checker with zero warnings. Several API endpoints accept external JSON.

**Task:** Can we conclude runtime inputs always conform to schema?

**Guided solution:** No. Type annotations/checkers rarely validate raw network JSON at runtime. Add boundary schema validation, malformed-input tests, and inspect typed coverage, `Any` usage, and excluded paths.

### Exercise 4 — CFG and definite assignment

~~~python
def label(x: int) -> str:
    if x > 0:
        result = "positive"
    return result
~~~

**Task:** Identify the failing path and fix per contract.

**Guided solution:** When `x <= 0`, `result` is unassigned before `return`. If the contract permits all ints, return a value or raise a defined error for non-positive cases rather than merely running a test at `x=3`.

### Exercise 5 — Join points

Branch A proves `x>=1`; Branch B proves `x>=0`; both merge.

**Task:** What shared fact can simple interval analysis preserve?

**Guided solution:** It can retain `x>=0` at the join (barring other mutations), yet cannot guarantee `x>=1` across all paths. Precision loss at merges explains why tools sometimes emit conservative warnings.

### Exercise 6 — Over-approximation

Real execution only produces `x ∈ {1, 3, 5}`; an analyzer stores interval `[1, 5]` and warns on `x=4`.

**Task:** What kind of alert might this be?

**Guided solution:** Likely a **false positive** due to over-approximation introducing unreal states. Still inspect the path and assumptions; interval warnings are not automatically false. Over-approximation trades precision for model soundness.

### Exercise 7 — Soundness

A tool is sound for nullability over a specified language subset.

**Task:** Does that prove the system lacks SQL injection and data races?

**Guided solution:** No. Soundness holds strictly for the **stated property, model, and assumptions**; SQL injection, authorization, concurrency, and native extensions fall outside scope and need dedicated checks.

### Exercise 8 — Precision and recall

On a ground-truth benchmark, a tool flags 12 true bugs, raises 3 false alarms, and misses 8 real bugs.

**Task:** Calculate precision and recall.

**Guided solution:** TP=12, FP=3, FN=8; precision = 12/(12+3) = 80%; recall = 12/(12+8) = 60%. Do not treat these rates as universal capabilities across all codebases or live production.

### Exercise 9 — Costly false positives

A rule emits hundreds of unreachable warnings because the analyzer misses a custom framework validator.

**Task:** What is better than disabling the rule repo-wide?

**Guided solution:** Audit the real validator for bypasses, add custom source/sanitizer models or annotations, and use narrow documented suppressions with owners—keeping the rule active where guards are genuinely absent.

### Exercise 10 — Where false negatives hide

SAST skips reflection/FFI calls, yet the build reports "0 findings."

**Task:** Write an honest summary.

**Guided solution:** "No findings reported under ruleset X within scanned code under config Y; reflection/FFI paths were not fully analyzed." Supplement with tests and reviews at omitted boundaries rather than declaring zero defects.

### Exercise 11 — Python type hints

~~~python
def double(value: int) -> int:
    return value * 2
~~~

**Task:** Why can `double("a")` run even though a type checker rejects it?

**Guided solution:** Annotations are not runtime checks; Python permits multiplying strings by ints. The checker sees a typed call passing `str` against `int` and warns. To reject at runtime, add validation or restructure the API.

### Exercise 12 — Optional narrowing

A function returns `Task | None`, and the caller immediately reads `task.title`.

**Task:** Write the missing check and supporting verification.

**Guided solution:** `if task is None: raise LookupError(...)` or return an explicit spec-compliant result before reading `.title`. Checkers narrow the type; unit tests with a fake repo returning `None` verify error handling; integration tests verify real DB behavior.

### Exercise 13 — TypeScript type assertions

~~~typescript
const data = JSON.parse(text) as { quantity: number };
~~~

**Task:** Does this guarantee `quantity` is a positive number?

**Guided solution:** No. Type assertions skip runtime checks. Parse as `unknown`, verify object structure, `typeof quantity === "number"`, integer/range constraints, and full schema, then verify permissions and DB state separately.

### Exercise 14 — `any` vs. `unknown`

An API wrapper returns `any`, and callers access `response.user.address.postcode` unguarded.

**Task:** Improve the contract.

**Guided solution:** Return `unknown` at the trust boundary, run runtime schema validation or converters, then return strongly typed objects; test missing fields, nulls, and wrong types. Aliasing raw types with `as` fails to solve the risk.

### Exercise 15 — Type-correct yet logically wrong

~~~python
def total(price: int, quantity: int) -> int:
    return price - quantity
~~~

**Task:** Why is the checker silent, and which evidence catches it?

**Guided solution:** Subtraction is valid on ints; use specs (`total = price * quantity`), unit/property tests across diverse pairs, and currency/rounding reviews. Type checkers verify only type compatibility.

### Exercise 16 — Taint and SQL

An HTTP query parameter is concatenated directly into a SQL string.

**Task:** What can static tools report, and what is the real fix?

**Guided solution:** SAST flags a source→SQL sink taint path into query syntax. Use **parameterized queries**, validate domains, and enforce authorization. Unit/integration tests must verify query behavior; HTML escaping does not protect SQL.

### Exercise 17 — SQL syntax differs from authorization

A developer parameterized every query, yet the API lets clients supply any `owner_id` to read tasks.

**Task:** Where can the system still be broken?

**Guided solution:** Query syntax is safe, yet **authorization** is broken: callers read others' resources unless the backend verifies actor ownership. Enforce auth policies in services and write cross-user/cross-tenant integration tests.

### Exercise 18 — SAST vs. SCA

One tool flags a dangerous function reachable from input; another flags a dependency version listed in an advisory.

**Task:** Distinguish both reports and how to triage.

**Guided solution:** Source-to-sink code flow is SAST; dependency advisory is SCA. Verify source reachability/context alongside dependency version/exposure, then apply patch policies. Neither report automatically proves active exploitability on its own.

### Exercise 19 — Static vs. dynamic security checks

SAST passes, yet API integration tests reveal User A can read User B's orders.

**Task:** Which source should be trusted?

**Guided solution:** Observed runtime behavior is strong evidence of an **authorization breach in the tested flow**—investigate immediately. Passing SAST cannot override it, as rulesets rarely model business authorization; fix code/policies and add regression tests.

### Exercise 20 — Test coverage

A suite achieves 100% line coverage without asserting pricing function outputs.

**Task:** What does coverage prove?

**Guided solution:** Only that measured lines ran per the coverage tool—not that outputs are right. Add spec-grounded assertions, boundary/property tests, and mutation testing to confirm tests catch wrong behavior.

### Exercise 21 — Mutation testing

A mutant changes multiplication to addition in a total-price function, yet tests still pass.

**Task:** What does this signal?

**Guided solution:** Assertions/cases fail to distinguish the behaviors. Add inputs where `p * q != p + q`, e.g. `p=10, q=3`. Note that not every surviving mutant signals a test gap, since equivalent mutants exist.

### Exercise 22 — Independence of evidence

Two static tools sharing one rule engine both emit a finding. Three unit tests sharing one mock repository all return an object and pass.

**Task:** Do these count as five independent pieces of evidence?

**Guided solution:** No. Both tools share assumptions/engines; all three tests share the same mock. Inspect real contracts, integration behavior, and missing scenarios rather than counting repeated assumptions.

### Exercise 23 — Timeout with unknown outcome

Client calls payment API and times out after 3 seconds; logs show `"connection reset"`.

**Task:** Is it certain the payment did not process? What evidence is needed?

**Guided solution:** No. The provider may have committed before the response dropped. Require stable idempotency keys, status reconciliation lookups, provider contracts, and business-keyed DB/log records; timeout alone cannot establish commit state.

### Exercise 24 — DB lost update

Two workers read `stock=5` and each reserves 4; final stock is 1.

**Task:** Why did passing static type checks not prevent this? Propose verification.

**Guided solution:** The flaw is a **transaction/concurrency invariant**, not types. Use atomic conditional DB updates, unique reservation keys/transactions, then run concurrency/fault-injection tests asserting real reservation counts and stock.

### Exercise 25 — Stale event overwrites state

Order is version 3 / `CANCELLED`; consumer receives version 2 / `CONFIRMED`.

**Task:** Does a union type `Status` prevent this?

**Guided solution:** No; both are valid `Status` members. Enforce **version/state-machine checks**, out-of-order replay tests, and gap policies. Type checkers validate value sets, not update ordering.

### Exercise 26 — Fuzzing and sanitizers

A parser survives 1,000 fuzzed inputs without crashing; a static analyzer still warns of an OOB access on a rare branch.

**Task:** What should be done instead of dismissing the warning?

**Guided solution:** Trace branch conditions, build inputs targeting reachability, audit bounds, run sanitizers on suitable builds, and verify tool assumptions. Surviving 1,000 inputs is limited coverage, not disproof of all bug paths.

### Exercise 27 — Proofs under assumptions

A binary search proof guarantees correctness on sorted arrays, yet a caller passes an unsorted array.

**Task:** Was the proof useless?

**Guided solution:** The proof remains valid **under its precondition**, yet does not apply when runtime calls break that assumption. Validate or enforce sortedness at boundaries/callers, reinforced by tests and types.

### Exercise 28 — False green CI

CI runs a type checker whose config excludes the entire new API directory. Dashboard shows pass.

**Task:** Rewrite the conclusion and propose fixes.

**Guided solution:** Only scanned files passed under that config. Audit includes/excludes, artifacts, exit codes, and rulesets; bring the API directory into scope with regression checks instead of claiming repo-wide type safety.

### Exercise 29 — Combining performance and correctness

A type-safe, accurate algorithm takes 30 seconds per request on large `n`, growing queues steadily.

**Task:** Which evidence sources and conclusions apply?

**Guided solution:** Complexity analysis, profiling, load tests, p95/p99, queue lag, and resource metrics on representative workloads. Static type safety never guarantees latency SLOs. Optimizations must preserve correctness tests and constraints.

### Exercise 30 — Synthesis across multiple evidence sources

An order-reading service shows: type checker passes; SAST flags possible null; unit tests have 100% line coverage; integration tests occasionally hit HTTP 500 on not-found requests; production shows timeouts and rare duplicate orders on retry.

**Task:** Outline an investigation/fix plan of at least ten steps, separating known facts from open questions.

**Guided solution:** (1) Split separate claims: null handling, HTTP error contract, retry idempotency, transactions; (2) inspect SAST trace and repo return type; (3) reproduce missing ID with fakes/integration; (4) add explicit not-found guard per spec; (5) add missing-ID regression tests; (6) check JSON boundary validation and authorization; (7) audit idempotency keys/DB uniqueness on retries; (8) inspect DB transactions and inbox/outbox if messaging exists; (9) simulate post-commit timeouts and redeliveries; (10) audit test assertions beyond line coverage; (11) rerun type/SAST/unit/integration suites in authorized environments; (12) reconcile order counts/business effects; (13) monitor post-deploy logs/metrics; (14) report commit, configs, and remaining unverified risks. **Never conclude "typecheck passed so null is impossible" or "integration test is flaky so ignore it"**; each symptom needs matching hypotheses and evidence.

## 24. Summary and checklists for combining multiple evidence sources

### 24.1. Synthesis diagram

~~~text
                   CLAIM TO VERIFY
               (What must software guarantee?)
                              |
                              v
                 SPECIFICATION / INVARIANT
                (Inputs, states, permissions)
                              |
           +------------------+------------------+
           |                  |                  |
           v                  v                  v
      TYPE CHECKING     STATIC ANALYSIS      CODE REVIEW
    type/nullability   CFG/dataflow/SAST    domain/failure
           |                  |                  |
           +------------------+------------------+
                              |
                  FINDINGS / HYPOTHESES
                              |
          +-------------------+-------------------+
          |                   |                   |
          v                   v                   v
     UNIT/PROPERTY      INTEGRATION/FAULT   RUNTIME EVIDENCE
         TESTS            /CONCURRENCY     logs/traces/metrics
          |                   |                   |
          +-------------------+-------------------+
                              |
                              v
                  AUDIT ASSUMPTIONS
                   AND CHECK SCOPE
                              |
                              v
                TRIAGE → FIX → REGRESSION
                              |
                              v
                   SCOPED CONCLUSION
                    AND OPEN ITEMS
~~~

This diagram illustrates a **thinking workflow**, not a rigid tool sequence. Sometimes bugs surface first in logs before turning to static analysis; sometimes formal proofs supply test oracles; sometimes type checkers catch flaws before tests are even written.

### 24.2. Checklist before trusting a static warning

- [ ] Read the rule ID and understood which property the tool checks?
- [ ] Confirmed which files/modules and code version were analyzed?
- [ ] Identified models/assumptions used for external libraries?
- [ ] Traced source→sink paths or conditions triggering the warning?
- [ ] Evaluated path reachability, feature flags, and input domains?
- [ ] Checked warning against real API and business contracts?
- [ ] Built minimal tests/repros matching that path if needed?
- [ ] Documented evidence and narrow suppressions if inapplicable, rather than disabling rules globally?
- [ ] Ensured fixes address root causes rather than masking warnings?
- [ ] Classified conclusions clearly as confirmed, false positive, inconclusive, or accepted risk?

### 24.3. Type-checking checklist

- [ ] Public interfaces have clear parameter/return contracts?
- [ ] Nullable and missing results are modeled explicitly and handled on every branch?
- [ ] JSON/file/network inputs undergo runtime validation at boundaries?
- [ ] Unnecessary `Any`/unsafe casts are minimized in critical code?
- [ ] Type aliases, IDs, and unit objects prevent real mix-ups?
- [ ] Booleans vs. ints, zero/negative values, empty collections, and missing fields are checked?
- [ ] Type compatibility is kept distinct from business semantics?
- [ ] Checker version, strictness flags, and included file scopes are confirmed?
- [ ] FFI, native, and external runtime inputs are guarded appropriately?
- [ ] Invariants **beyond type expression**—permissions, transactions, ordering—are tested separately?

### 24.4. Dynamic evidence and testing checklist

- [ ] Test oracles come from specs rather than copying current outputs?
- [ ] Tests assert postconditions and persisted data rather than merely calling functions?
- [ ] Empty, boundary, invalid, and dependency-failure inputs are tested?
- [ ] Coverage is interpreted as execution path coverage, not correctness proof?
- [ ] Property/metamorphic tests cover large input spaces where helpful?
- [ ] Integration/contract tests exercise real DBs/networks/providers in authorized environments?
- [ ] Concurrency, retries, out-of-order events, and crash windows are tested if required?
- [ ] Fuzzing and sanitizers run with proper corpora, budgets, and environments where applicable?
- [ ] Actual test execution is verified—not skipped, flaky, or ignoring exit codes?
- [ ] Assumptions introduced by fakes/mocks are explicitly documented?

### 24.5. Tool-quality evaluation checklist

- [ ] Is there a verified ground truth to evaluate TP/FP/FN/TN?
- [ ] On which dataset were precision/recall measured, and are there sampling biases?
- [ ] Does tool coverage include all languages, runtimes, external libraries, and generated code?
- [ ] Are there timeouts, depth caps, path pruning, or unsupported constructs?
- [ ] Do suppressions or baselines hide new defects?
- [ ] Do security rules include framework-accurate source/sink models?
- [ ] Does the type checker cover critical modules rather than excluding them?
- [ ] Do multiple findings share the same engine/rules, lacking independence?
- [ ] Are severity and confidence adjusted for real impact and reachability?
- [ ] Does CI/review overhead fit identified project risk?

### 24.6. Evidence-synthesis checklist

- [ ] Is the claim stated in **falsifiable or verifiable** form?
- [ ] Are preconditions, invariants, and failure models documented?
- [ ] Are observations, interpretations, and hypotheses clearly separated?
- [ ] Does a claim → evidence → limitation table exist for major changes?
- [ ] When two sources "agree," are they genuinely independent?
- [ ] When static and dynamic results conflict, is a discriminating test designed?
- [ ] Did we avoid turning "no bugs found" into "zero bugs exist"?
- [ ] Are commit, environment, tool version/config, and test conditions recorded with passes?
- [ ] Do unverified items and accepted risks have assigned owners?
- [ ] Do conclusions reflect actual evidence strength rather than absolute claims?

### 24.7. Production incident checklist

- [ ] Separated what actually happened (logs/traces/records) from speculation?
- [ ] Reproduced safely in environments free of sensitive live data?
- [ ] Distinguished failure symptoms from root causes?
- [ ] Verified runtime contracts, DB state, and network retries beyond static type checks?
- [ ] Checked permission and tenant boundaries when user data is involved?
- [ ] Added regression tests tied to the real failing scenario?
- [ ] Assessed backward compatibility and docs if schemas/APIs changed?
- [ ] Added post-deploy metrics/alerts to catch recurrence?
- [ ] Prepared rollback, compensation, or data reconciliation for corrupted commits?
- [ ] Explicitly noted what remains unproved in the incident report?

### 24.8. Template for summarizing a PR's verification

~~~text
Feature/claim:
  Example: request missing task_id returns validation error without crashing.

Scope:
  Module(s), commit, runtime/tool versions, test environment.

Static evidence:
  Type checking: actual result (if run).
  Lint/SAST: actual rules and findings (if run).

Dynamic evidence:
  Unit tests: cases + expected result + observed result.
  Integration tests: environment, dependencies, result.
  Fault/concurrency tests: if part of failure model.

Design evidence:
  API contract, invariants, and authorization/transaction policies.

Limitations:
  Untested paths, mocked dependencies, open risks.

Decision:
  Merge / fix required / accepted risk with owner / needs evidence.
~~~

**Note:** This is a **report template**, not an executed build/test log. Record exact observed outcomes rather than defaulting to "PASS."

### 24.9. Twelve key takeaways

1. **Software claims are meaningful only when stating the target property:** typing, business logic, security, performance, and durability are distinct properties.
2. **Static analysis reasons without running every target input,** whereas dynamic testing observes concrete executions in specific setups.
3. **CFGs, dataflow, and abstract interpretation** explore many paths, yet approximations and assumptions introduce false positives and false negatives.
4. **Soundness, completeness, precision, and recall depend on properties, models, and ground truth;** never wave them around as generic badges.
5. **Type checking prevents many wiring and nullability errors,** yet never validates runtime JSON, business formulas, or authorization automatically.
6. **Type assertions and `Any` suppress checks,** requiring intentional boundary validation and domain-modeling types.
7. **SAST, SCA, DAST, linting, fuzzing, and sanitizers answer different questions;** never treat them as interchangeable just because they emit alerts.
8. **Every finding is a path/condition hypothesis,** requiring triage by contract, reachability, dataflow, reproduction, and impact.
9. **Passing tests, high line coverage, and clean logs are all scoped,** never proving universal safety across all inputs, environments, or states.
10. **Combining evidence works only when assumptions are audited and sources complement each other;** two tools on one engine never double certainty.
11. **Concurrency, DB transactions, retries, and distributed effects** can fail even when every type checks out—requiring constraints, fault models, and integration/concurrency evidence.
12. **Strong engineering ends with root-cause fixes, regression tests, and scoped conclusions,** not merely an alert-free dashboard.

**Conclusion:** Static analysis and type checking are invaluable for catching invalid states and suspect paths early before tests even reach them. Yet they rest on specific models, assumptions, and scopes; zero warnings never guarantees correctness across every scenario. A conscientious debugging engineer **starts from specifications, understands each warning, traces paths, designs discriminating experiments, checks runtime data, and layers integration or distributed evidence where required**. When every conclusion states what was verified, what remains unknown, and how to close remaining gaps, combining multiple sources of evidence becomes the bedrock of trustworthy software—far more than a checklist of enabled tools.
