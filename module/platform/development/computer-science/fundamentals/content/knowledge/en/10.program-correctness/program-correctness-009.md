# Testing, Proofs, and Static Analysis Provide Different Evidence

## 1. “The Program Works Right” Is a Claim That Needs Evidence

A feature in a learning platform takes a list of scores, computes the average, and decides whether a learner passes. Running it on three lists yields reasonable results. Can we conclude the feature is **always right**?

Not yet. The program might fail on an empty list, negative scores, very large values, or concurrent modification of data during calculation. To evaluate **program correctness**, we must state clearly:

- **Requirement:** which outcomes count as right for valid inputs?
- **Assumptions:** what are data types, value bounds, environmental state, and error handling?
- **Evidence:** what supports confidence that the source code meets the requirement?
- **Scope:** does evidence cover one run, several input classes, all inputs in a model, or a specific deployment configuration?

Three major technique groups are **testing**, **proof / formal verification**, and **static analysis**. They complement each other yet **do not yield the same kind of conclusion**.

| Approach | Typical activity | Core type of evidence |
| --- | --- | --- |
| **Testing** | Run the program on input cases and compare outputs | Program behaved rightly or wrongly in **the tested scenarios** |
| **Formal proof** | Reason from specifications, assumptions, and deduction rules | A **property guaranteed inside the model**, if proof and assumptions hold |
| **Static analysis** | Analyze code or intermediate representation without running on every real input | Conclusions or warnings **per analyzer rules and model** |

Do not conclude “many tests passed so every input is proven right”, nor “passed static analyzer so the program is bug-free”. Conversely, a proof right on a model does not guarantee a deployed application faces no infrastructure, configuration, or specification errors.

Within the **Program Correctness** chapter of computer science fundamentals, this lesson links logic, invariants, algorithms, and complexity to how real software is developed, checked, and operated.

### Learning Objectives

1. Distinguish **specification**, **execution**, **observation**, and **reasoning over all inputs**.
2. Interpret unit testing, integration testing, property-based testing, fuzzing, coverage, and mutation testing accurately.
3. Understand preconditions, postconditions, invariants, and partial/total correctness proofs.
4. Explain static analysis, type systems, data flow, abstract interpretation, false positives, and false negatives.
5. Recognize limitations of each tool, especially since general programs cannot be decided completely.
6. Combine all three approaches to build an evidence suite matching system risks.

## 2. Correctness Depends on Specification, Not Just “Plausible” Output

A program is **correct against specification** when its behavior meets stated conditions within the scope under consideration.

Suppose we need the first index of a number `x` in a sorted array. The sentences below are **different specifications**:

- “Return any index whose element equals `x`.”
- “Return the **first index** whose element equals `x`.”
- “Return the first index whose element is **greater than or equal to `x`**.”
- “Return `−1` if no element equals `x`.”
- “Return array length if no element is greater than or equal to `x`.”

An implementation can be completely right for the third specification yet **wrong** for the first if it returns an element greater than `x`. Before testing or proving, choose the right **input–output contract**.

### 2.1. Functional and Non-Functional Requirements

**Functional correctness** concerns values, states, and permitted behaviors: finding the right learner, not deducting inventory twice, not returning wrong indices.

Non-functional requirements include:

- Responding within a deadline.
- Staying within memory limits.
- Not leaking personal data.
- Handling many concurrent requests.
- Continuing operation when network or disk fails.

These requirements can be written as **checkable properties**, yet require appropriate measurement models: a proof of accurate arithmetic does not prove a network endpoint always responds within 100 ms.

### 2.2. Four Layers to Distinguish

~~~text
BUSINESS REQUIREMENT
  "Issue certificate only if all required lessons are passed"
        |
        v
TESTABLE SPECIFICATION
  Complete(s) => ForAll(required lessons, Passed(s, lesson))
        |
        v
DESIGN + SOURCE CODE
  Algorithms, data, error handling, transactions
        |
        v
DEPLOYED PROGRAM
  Runtime, config, network, DB, concurrent tasks
~~~

Evidence can be solid at one layer without covering others. For example, proving a function with precondition “sorted list” **does not help** if callers routinely pass unsorted lists.

## 3. Reasoning Framework: Preconditions, Postconditions, Invariants

In Hoare logic, a contract of the form:

\[
\{P\}\ C\ \{Q\}
\]

consists of:

- `P`: **precondition**.
- `C`: program or operation.
- `Q`: **postcondition**.

Under the standard **partial correctness** interpretation: if `P` holds before running, and `C` **terminates normally**, then `Q` holds afterward. It **does not yet prove `C` will terminate**.

**Total correctness** requires both partial correctness and **termination**, within the defined model and scope.

For programs that can throw exceptions, cancel tasks, or modify external state, one must additionally define **error-path postconditions**, or explicitly scope the contract to normal paths.

### 3.1. Example: Cumulative Sum

~~~python
def tong(a: list[int]) -> int:
    i = 0
    result = 0

    while i < len(a):
        result += a[i]
        i += 1

    return result
~~~

Assume `a` is a finite list of integers, not mutated concurrently while running; additions use Python integer semantics.

Desired **postcondition**:

\[
result=\sum_{k=0}^{n-1}a[k],
\quad n=len(a).
\]

A suitable **loop invariant** at the start of each condition check is:

\[
0\le i\le n
\quad\land\quad
result=\sum_{k=0}^{i-1}a[k].
\]

By convention, the sum over an empty segment equals 0.

- **Initialization:** `i=0`, `result=0`, so invariant holds.
- **Maintenance:** when `i<n`, adding `a[i]` to `result` and incrementing `i` by one preserves the invariant for the new index.
- **At termination:** `i<n` is false and `i≤n`, so `i=n`; the invariant implies the exact sum.
- **Progress:** `n−i` is a non-negative integer decreasing by exactly 1 each iteration, so the loop halts.

That is a **general argument** over every valid list in the model, unlike running `a=[2,3,5]` and seeing 10.

### 3.2. Invariants Need Not Hold Between Individual Statements

In the example above, between `result += a[i]` and `i += 1`, the sum relation against the **current `i`** temporarily stops holding. The invariant is required at the **top of the loop after body completion**, not at every intermediate point.

If another thread can inspect variables during updates, or callbacks/exceptions can happen between two statements, one must also specify **observation boundaries** and atomicity. A sequential proof does not automatically become a proof for multithreaded programs.

## 4. Testing: Evidence from Observed Executions

**Software testing** runs code under specific conditions, then compares actual behavior against **expected outcomes (test oracle)**.

A test case typically includes:

1. **Initial inputs and state**.
2. **Executed action**.
3. **Expected result or property**.
4. **Actual observation**: output, exception, data change, timing, logs...
5. **Pass/Fail verdict** based on comparison criteria.

Example for `tong`:

~~~python
def test_tong():
    assert tong([]) == 0
    assert tong([7]) == 7
    assert tong([2, -5, 3]) == 0
    assert tong([0, 0, 0]) == 0
~~~

These cases catch common bug classes: missing initialization, skipping last element, wrong assumptions about negatives, empty-array handling.

**Evidence provided:** the function returned expected results **in the executed cases**, under the used environment and code version. If a test fails, we obtain a **concrete counterexample** to the hypothesis that the program works for all inputs.

**What remains unproven:** that the function works for all integer lists of arbitrary length.

### 4.1. Why Testing Is Very Powerful at Finding Bugs

Suppose we claim:

\[
\forall x\in D:\ Program(x)=Specification(x).
\]

To **refute** a universal statement, we need find only **one** `x∈D` where both sides differ.

An accurately checked failing test is precisely such a counterexample. Yet a million passing tests only confirm the million tested inputs, unless those inputs actually cover the **entire examined domain** and all observation conditions.

Hence testing excels at **finding bugs**, rather than automatically proving **absence of all bugs**.

### 4.2. Testing Can Prove Exhaustively on a Finite Domain

One should not claim absolutely that “testing never proves anything”. If the input domain is **finite and small enough**, every valid input is tested exhaustively with a trustworthy oracle and deterministic environment/execution, we can conclude accurately for **that finite domain**.

For example, a pure Boolean function taking **three bits** has exactly `2^3=8` inputs; testing all eight inputs verifies the entire truth table within the considered model.

Yet if hidden state, concurrent schedules, configs, exceptions, or external data exist, “testing all parameter values” **does not necessarily** mean testing every execution scenario.

## 5. Testing Layers Answer Different Questions

| Layer or type | Focus | Example in learning platform |
| --- | --- | --- |
| **Unit test** | Small function or module, dependencies usually controlled | Computing average score |
| **Integration test** | Interaction across multiple components | Writing results to database and reading back |
| **Contract/API test** | Contract between caller and server | Error codes, JSON schemas, API versions |
| **End-to-end test** | Business flow across multiple system layers | Learner completes lessons then gets certificate |
| **Regression test** | Prior behavior stays unbroken after changes | Ensuring negative-score fix does not break total |
| **Property-based test** | Laws holding across many generated inputs | Sorted result must be ordered and preserve multiset |
| **Fuzzing** | Auto-generate/mutate diverse inputs, often unusual data | Malformed submission files, parser boundary inputs |
| **Performance/load test** | Time and resources under specified load | 1,000 learners submitting near-simultaneously |
| **Security test** | Behavior on untrusted inputs or access control | Learner cannot view another learner's grades |

All of these are **testing**, yet measure different properties and system layers. A flawless unit-test suite for grade calculation does not prove database transactions are never lost on disconnect.

### 5.1. Test Oracle: How Do We Know the Right Result?

A test is only as useful as the trustworthiness of its expected condition. If code uses the same wrong formula in both the program and the oracle, tests can “Pass” while missing the bug.

For example, to test binary search, we can use a **simpler, independent** method: linear scan to find the first qualifying position. A slower oracle does not matter when testing small inputs.

**Question to ask:** if the program is wrong, how does the test know it is wrong? Is the oracle copying the exact logic under test?

## 6. Choosing Test Data: Partitioning and Boundary Values

One cannot pick a few convenient examples and expect to catch all bugs. A systematic method divides the input domain into **equivalence partitions** likely to trigger similar behavior and checks **boundaries** between partitions.

For a function accepting scores from 0 to 10:

| Data partition | Example | Test goal |
| --- | --- | --- |
| Minimum valid value | 0 | Lower boundary |
| Maximum valid value | 10 | Upper boundary |
| In-range values | 5, 7 | Normal flow |
| Below lower bound | −1 | Reject invalid data |
| Above upper bound | 11 | Reject invalid data |
| Wrong type | `None` or string | Type contract / error handling |
| Missing data | No `score` field | Input data policy |
| Extreme values | Huge numbers or special floats | Overflow, domain checks, comparisons |

Boundaries `<` and `≤` easily cause **off-by-one** bugs. For arrays, `n=0`, `n=1`, first/last positions, duplicates, and not-found should be prioritized.

### 6.1. Difference Between Input Validation and Internal Assertions

Inputs from users, networks, or files need **explicit validation and error handling**. Do not rely solely on Python's `assert` statement to guard untrusted data, since assertions can be disabled when running Python in optimization mode.

~~~python
def chuan_hoa_diem(score):
    if type(score) not in (int, float):
        raise TypeError("Score must be a number")
    if not (0 <= score <= 10):
        raise ValueError("Score must be in [0, 10]")
    return score
~~~

The check above also needs clear policies for numeric types and floating-point precision per business rules; e.g., `NaN` fails the range check and will be rejected by the written test. Production code must decide whether to accept `Decimal`, `bool`, or numeric strings, and avoid rounding bugs when scores carry financial or legal weight.

## 7. Coverage: Where Execution Went, Not How Right It Is

**Test coverage** measures which parts of code or program structure were executed by a test suite.

Common metrics:

- **Statement/line coverage:** fraction of executable statements or lines run.
- **Branch coverage:** fraction of decision branches taken.
- **Condition coverage:** whether Boolean sub-expressions each evaluated true and false.
- **Path coverage:** distinct execution paths; potentially huge or infinite due to loops.
- **MC/DC:** a stronger criterion in certain domains requiring each atomic condition to independently affect decision outcomes under specific rules.

### 7.1. 100% Line Coverage Can Still Miss Bugs

~~~python
def chia(a: int, b: int) -> float:
    return a / b
~~~

A single test `chia(8,2)==4` executes **every line of code**, achieving 100% line coverage. Yet `chia(8,0)` raises an exception. If the specification requires handling `b=0` explicitly, the suite has not verified that requirement.

Another example: running all lines of a tax function with small numbers does not prove correctness for large numbers, rounding ties, or policy changes.

**Coverage shows executed scope, not percentage of bugs eliminated.**

### 7.2. Coverage Still Has Value

If an exception-handling branch has never executed, that signals the test suite lacks evidence for that branch. Coverage guides additional tests and exposes untested code regions.

Do not optimize coverage numbers by writing tests lacking assertions or reliable oracles. A test that “ran through” did not necessarily “verify correctness”.

## 8. Property-Based Testing, Metamorphic Testing, and Fuzzing

### 8.1. Replacing Individual Examples with General Properties

Suppose `sort` returns a non-decreasingly sorted list. Properties that must hold:

1. **Ordered**:

\[
\forall i\in\{0,\ldots,n-2\}:\ result[i]\le result[i+1].
\]

2. **Preserves value multiset**: each value appears the exact same number of times as in input.
3. **Unchanged length**: `len(result)=len(input)`.
4. **Input unmodified**, if the contract requires a pure function returning a copy.

Checking ordering alone is **insufficient**: a function always returning an empty list produces “sorted” output.

~~~python
from collections import Counter

def check_sort_properties(original, result):
    assert len(result) == len(original)
    assert all(result[i] <= result[i+1] for i in range(len(result)-1))
    assert Counter(result) == Counter(original)
~~~

For ordinary integers, the first three properties suffice to verify `result` is a valid sorting of the input. With special values like `NaN`, comparison and counting rules must be redefined.

**Property-based testing** can generate diverse lists (empty, duplicates, negatives, long...) and check these properties. Some tools also **shrink counterexamples** to produce shorter, easier-to-understand failing cases.

### 8.2. Metamorphic Testing Without Direct Oracles

Sometimes it is very hard to know the exact answer for a large input immediately. We check **relations across multiple runs**.

Example for summation:

\[
sum(a+b)=sum(a)+sum(b),
\]

where `a+b` is list concatenation.

Or for maximum on non-empty lists:

\[
max(a+[x])=\max(max(a),x).
\]

If these relations break, a bug exists. However, a buggy function can still satisfy certain metamorphic relations; such relations are **not by themselves enough** to prove all requirements.

### 8.3. Fuzzing and Differential Testing

**Fuzzing** automatically generates or mutates many inputs to uncover crashes, memory errors, timeouts, invariant violations, or abnormal outputs. It is especially effective on parsers, decoders, and components accepting external data.

**Differential testing** runs the same input through two independent implementations and compares outputs. Disagreement reveals at least one component or assumption is inconsistent, though a specification is still needed to tell which is right.

Never conclude two matching implementations are definitely right: they may share the same bug or misread the specification identically.

## 9. Mutation Testing: Is the Test Suite Sensitive Enough to Catch Bugs?

**Mutation testing** deliberately injects small code changes, such as swapping `<` for `<=`, `+` for `−`, or deleting a check, then reruns the test suite.

If tests catch the faulty variant, the **mutation is killed**. If the variant still passes all tests, it may indicate missing test cases or weak oracles.

Example:

~~~python
def thuoc_khoang(x: int) -> bool:
    return 0 <= x <= 10
~~~

A mutation might alter it to:

~~~python
def thuoc_khoang_mutant(x: int) -> bool:
    return 0 < x <= 10
~~~

If the test suite omits `x=0`, the mutant survives. Adding a lower-boundary test catches it.

### 9.1. Not Every Surviving Mutant Proves Tests Are Weak

Some mutants are **semantically equivalent** on the valid input domain; they cannot be distinguished by tests observing only contract outputs. Other mutants may sit in unreachable code or not alter meaningful business behavior.

Thus mutation score is useful yet is not a **program correctness proof**, and must be interpreted within the mutation tool's scope.

## 10. Formal Proof: Conclusions Grounded in Logic and Models

**Formal proof** differs from testing by building a deductive chain from **axioms, logical rules, and stated assumptions**, establishing a property across **the entire modeled input domain**.

Common styles:

- Hand proofs from pre/postconditions and invariants.
- Using a rule system like **Hoare logic**.
- Using a **proof assistant** so a machine checks proof steps.
- Using an **SMT solver** or verifier to find proofs, counterexamples, or verdicts in supported theories.
- Using **model checking** to explore state spaces and verify properties on a declared model.

The critical point is **stating precisely** what is proven: right outputs, no out-of-bounds array access, deadlock freedom, every request eventually served, or an invariant always maintained.

### 10.1. A Proof Is Conditional

If we prove:

\[
\{Sorted(a)\}\ BinarySearch(a,x)\ \{CorrectIndex\},
\]

the conclusion relies on `Sorted(a)`. It does not mean the function works when passed an unsorted array.

Likewise, if an arithmetic model assumes unbounded integers, the proof does not automatically apply to bounded 32-bit integers with different overflow rules.

**Trustworthiness of a proof** depends on specification accuracy, environmental assumptions, language models, and correspondence between proven code and deployed code.

### 10.2. What Value Does a Hand Proof Have?

A structured proof helps:

1. Clarify **boundary cases**.
2. Surface hidden assumptions.
3. Show **why** the algorithm is right, rather than just seeing it pass runs.
4. Guide designing tests for error paths and preconditions.
5. Spot places where code edits could break invariants.

A proof assistant is not strictly required to reason formally, though on large systems mechanized checking helps prevent reasoning slips or missed proof obligations.

## 11. Running Example: Finding the First Position Not Smaller Than x

To compare the three methods on one concrete problem, consider **lower bound** on a non-decreasingly sorted integer list.

### 11.1. Clear Specification

Inputs:

- Finite list `a` of integers, sorted **non-decreasingly**.
- Target value `x` is an integer.
- List is not mutated concurrently while running.

Output: first index `p` such that `a[p]≥x`. If no element satisfies this, return `p=len(a)`.

Postconditions can be written:

\[
0\le p\le n,
\]

\[
\forall k<p:\ a[k]<x,
\]

\[
\forall k\ (p\le k<n):\ a[k]\ge x.
\]

Where `n=len(a)`. This specification is stronger than “return a position with element ≥x”, because it forces the returned position to be the **first**.

### 11.2. Implementation

~~~python
def lower_bound(a: list[int], x: int) -> int:
    lo, hi = 0, len(a)

    while lo < hi:
        mid = lo + (hi - lo) // 2

        if a[mid] < x:
            lo = mid + 1
        else:
            hi = mid

    return lo
~~~

The algorithm maintains unclassified interval `[lo,hi)` and shrinks it at each step. In Python, `mid` computation does not overflow ordinary integers; in bounded-integer languages, midpoint calculation is an implementation detail requiring attention.

### 11.3. Example-Based Tests

~~~python
def test_lower_bound_examples():
    assert lower_bound([], 5) == 0
    assert lower_bound([2], 2) == 0
    assert lower_bound([2], 3) == 1
    assert lower_bound([1, 3, 3, 3, 8], 3) == 1
    assert lower_bound([1, 3, 3, 3, 8], 4) == 4
    assert lower_bound([1, 3, 3, 3, 8], 0) == 0
    assert lower_bound([1, 3, 3, 3, 8], 9) == 5
~~~

These test empty list, single element, duplicates, absent value, smaller than all, and larger than all.

They are useful, yet do not prove every sorted list of arbitrary length gives the right answer.

### 11.4. Property Testing with an Independent Oracle

A simple oracle scans left to right:

~~~python
def oracle_lower_bound(a: list[int], x: int) -> int:
    for i, value in enumerate(a):
        if value >= x:
            return i
    return len(a)


def test_lower_bound_small_domain():
    from itertools import combinations_with_replacement

    values = [-2, 0, 2]
    for n in range(6):
        for values_tuple in combinations_with_replacement(values, n):
            a = list(values_tuple)
            for x in range(-3, 4):
                assert lower_bound(a, x) == oracle_lower_bound(a, x)
~~~

This suite tests **all non-decreasing lists of length 0 to 5 over `{-2,0,2}`**, for `x` from −3 to 3. Thus it exhaustively checks **the defined finite domain**, not all integer lists.

The linear-scan oracle uses simpler logic than binary search, reducing the chance of duplicating the same boundary bug.

### 11.5. Formal Proof via Invariant

At the start of each loop condition check, preserve:

\[
I:\quad 0\le lo\le hi\le n,
\]

\[
\forall k<lo:\ a[k]<x,
\]

\[
\forall k\ (hi\le k<n):\ a[k]\ge x.
\]

Meaning every position left of `lo` is confirmed smaller than `x`; every position from `hi` to the end is confirmed ≥`x`. Interval `[lo,hi)` contains unclassified positions.

**Initialization:** `lo=0`, `hi=n`. Both classified regions are empty; propositions about them hold. Index invariant also holds.

**Maintenance — branch `a[mid]<x`:** since the list is non-decreasing, all elements from `lo` to `mid` are smaller than `x`. Combining with the region before `lo`, we can set `lo=mid+1`. The region from `hi` onward stays unchanged.

**Maintenance — branch `a[mid]≥x`:** since the list is non-decreasing, all elements from `mid` to `hi−1` are ≥`x`. Combining with the region from `hi` onward, we set `hi=mid`. The region before `lo` stays unchanged.

**Termination:** when `lo<hi` is false while invariant still gives `lo≤hi`, we deduce `lo=hi`. Both classified regions cover the entire array: before `lo` all elements are smaller than `x`, from `lo` onward all elements are ≥`x`. Thus `p=lo` satisfies the exact postcondition.

**Termination proof:** when `lo<hi`, we have:

\[
lo\le mid<hi.
\]

If updating `lo=mid+1`, length `hi−lo` decreases by at least 1; if updating `hi=mid`, length also decreases by at least 1. Quantity `hi−lo` is a non-negative integer and cannot strictly decrease forever. The loop halts.

On the same problem, **testing** supplies evidence from observed cases, while **proof** yields a general conclusion **under the sorted-list condition and stated integer model**.

### 11.6. What Does Static Analysis See?

A type checker can verify certain type relations: `a` is a list of integers and `x` is used as an integer in comparisons and arithmetic.

A value-range analyzer may deduce from `lo<hi`, `mid=lo+(hi−lo)//2` that:

\[
0\le lo\le mid<hi\le n
\]

if it is capable enough to handle loop invariants and arithmetic. From that, it can **prove no out-of-bounds access at `a[mid]`** in the appropriate model.

However, **not every automatic static analyzer can discover or fully prove ordering invariants over all elements**. A tool might need annotations, manual proofs, or a stronger model to conclude the returned index is the **first**.

This distinction matters greatly:

- **Successful type checking** does not mean the algorithm finds the right answer.
- **No out-of-bounds warning** does not prove postcondition correctness.
- **A proven formal invariant** can cover stronger properties than what a specific static analyzer checks.

## 12. One Small Bug and Three Ways to Catch It

Suppose someone edits the `else` branch to:

~~~python
def lower_bound_loi(a: list[int], x: int) -> int:
    lo, hi = 0, len(a)

    while lo < hi:
        mid = lo + (hi - lo) // 2
        if a[mid] < x:
            lo = mid + 1
        else:
            hi = mid - 1  # WRONG for [lo, hi) convention

    return lo
~~~

For `a=[3]` and `x=3`:

- Initially `lo=0`, `hi=1`, `mid=0`.
- `a[mid]≥x` so `hi=−1`.
- Loop condition is false and function returns `lo=0`; this case is **right by coincidence**.
  
Yet for `a=[1,3]` and `x=3`:

- Initially `lo=0`, `hi=2`, `mid=1`, `a[1]=3`.
- Wrong branch sets `hi=0`, discarding index 1.
- Loop ends with `lo=0`, returning 0 even though the first element ≥3 is at index 1.

### 12.1. Testing Catches a Counterexample

~~~python
assert lower_bound_loi([1, 3], 3) == 1
# AssertionError: function returns 0
~~~

A single failing test **refutes** general correctness of the buggy function. No need to run millions of cases.

### 12.2. Proof Pinpoints the Violated Obligation

When `a[mid]≥x`, position `mid` may **itself be the first valid position**. Setting `hi=mid−1` discards `mid` without evidence that `mid` cannot be the answer. The update breaks the **invariant that all positions from `hi` onward are ≥`x`**, because the new region may contain an element smaller than `x`.

Hence the maintenance proof cannot be completed under the chosen invariant.

### 12.3. Must Static Analysis Catch It?

No. The buggy function can remain **type-valid**, never read out of bounds, and always halt. An analyzer checking only types and memory bounds may emit **no warning**.

A stronger analyzer aware of the lower-bound postcondition and equipped with invariant checking or automated proving **might** find a counterexample or report inability to prove the desired condition. Yet one must not assume every static analyzer understands a function's **business semantics**.

Lesson: the three methods do not replace each other. They check **different propositions**, and evidence can only be compared once questions are stated clearly enough.

## 13. Static Analysis: Reasoning About Code Without Running Every Real Input

**Static analysis** is a family of methods checking program properties from **source code, intermediate code, bytecode, or program models**, without executing the entire program on real inputs like dynamic testing does.

Tools differ widely in goals:

| Analysis type | Common output | Example |
| --- | --- | --- |
| **Lint / code rules** | Warnings on error-prone syntax or style patterns | Unused variables, suspicious condition branches |
| **Static type checking** | Confirms or warns on type relations in the model | Passing a string where a number is expected |
| **Data-flow** | Properties propagating across program points | Uninitialized variables, possibly null values |
| **Range / value analysis** | Bounds on variables or indices | Index may be negative or exceed length |
| **Taint analysis** | Data flow from untrusted sources to sensitive sinks | User string reaching SQL statement |
| **Control-flow analysis** | Branches, execution paths, unreachable code | Code unreachable under the model |
| **Resource-leak analysis** | Paths that may forget cleanup | File opened yet not closed |
| **Concurrency analysis** | Shared data accesses and synchronization constraints | Potential data race |
| **Abstract interpretation** | Structured approximation of many runtime states | Proving a variable always stays in valid range |

One tool can combine several analyses above. Calling something a “static analyzer” **does not say enough** about what it proves.

### 13.1. Distinguishing Linters, Type Checkers, and Verifiers

A **linter** detects error-prone patterns or style violations; many warnings are **heuristics**, not theorems.

A **type checker** proves certain type relations on programs it accepts, under the active type system. This can eliminate **a class of type bugs**, yet usually does not ensure algorithmic correctness or business constraints.

A **formal verifier** can take specifications and check/require proofs for concrete properties. Some verifiers also use static analysis. These labels **overlap technically**, rather than being three completely isolated toolboxes.

## 14. Data-Flow Analysis and Abstract Approximation

### 14.1. Control-Flow Graph (CFG)

A program can be represented as a **control-flow graph**:

~~~text
      Function entry
            |
            v
       Condition?
       /        \
    True        False
     |            |
  Branch A    Branch B
     \            /
      \          /
       v        v
       Merge point
            |
            v
           Exit
~~~

An analyzer tracks abstract state at each point and propagates information along edges according to assignments and conditions.

For example, after checking `if x is None: return`, a type checker can deduce `x` is no longer `None` along the continuing path, making method access on `x` type-safe.

### 14.2. Interval Analysis

Suppose we have:

~~~python
def read_at(a: list[int], index: int) -> int:
    if index < 0 or index >= len(a):
        raise IndexError("index out of bounds")
    return a[index]
~~~

Along the path reaching `return`, branch conditions allow deducing:

\[
0\le index<len(a).
\]

An analyzer **capable of tracking this constraint** can conclude the index is safe.

Conversely:

~~~python
def read_at_unsafe(a: list[int], index: int) -> int:
    if index > len(a):
        raise IndexError("index too large")
    return a[index]
~~~

The condition misses `index==len(a)` and `index<0`. An interval analyzer can point out that paths with `index=len(a)` or `index=−1` still reach the read. In Python, negative indices have special semantics and do not always raise exceptions, yet if the **specification** requires non-negative indices, it remains a contract bug.

### 14.3. Abstract Interpretation: Tracking State Sets with a Small Model

Instead of tracking every exact concrete state, **abstract interpretation** maintains a representation **covering** many states.

For instance, a variable might hold any of infinitely many integers, yet we record only:

\[
x\in[0,100].
\]

Upon `y=x+1`, an abstract transfer step can deduce:

\[
y\in[1,101].
\]

After `if y < 50`, along the True branch it can narrow to:

\[
y\in[1,49].
\]

This is not a run with a concrete value of `y`, but **reasoning over all values represented by the abstract interval**.

A sound **over-approximation** never misses real reachable states, yet sometimes admits **impossible states**. If an abstract state can violate a condition, the tool may warn even when no real failing execution exists.

For example, knowing `x∈[0,10]` and `y∈[0,10]` without tracking `x=y` lets the tool assume `x−y` lies in `[−10,10]`, even if in the real program `x==y` always holds so the difference is always 0. Losing **relational information** causes conservative warnings.

### 14.4. Merging Branches and Fixed Points

When two control branches meet, the analyzer must **join information** from both branches. For loops, information may propagate around the loop repeatedly until reaching an analysis **fixed point**.

To guarantee termination on complex programs, some analyses use techniques like **widening** to speed up convergence, which can make results **less precise**.

Thus “unprovable” may mean the tool lacked a strong enough abstract domain or hit analysis budget, **not that the program is actually buggy**.

## 15. Soundness, Completeness, and Warning Semantics

Two terms easily misunderstood in program analysis are **soundness** and **completeness**. One must specify whether the tool tries to prove **safety** or detect **bugs**.

### 15.1. Example of a Safety Analyzer

Suppose a tool checks the property:

> “Every valid execution path never reads out-of-bounds memory.”

An analyzer **sound for safety verification** may return `SAFE` only if the property **truly holds** in the given model.

Using over-approximation, it may see a **potential** bug in the abstract model and return `POSSIBLE_ERROR`, even when no real buggy path exists.

- **False positive:** tool warns of a possible bug, yet no real bug exists in scope.
- **False negative:** tool passes/marks safe even though a real buggy path exists.

A sound tool declaring `SAFE` **must have no false negatives in this sense**, though it may have false positives. This depends on accurately modeling code, external data, aliasing, exceptions, and environment.

### 15.2. Bug-Finding Tools May Use Different Terminology

Some tools are designed to **report bugs only when bug evidence exists**, accepting missed bugs. People then sometimes describe “soundness of bug reports” as every confirmed warning corresponding to a real bug.

Because phrasing varies, saying “the tool is sound” is **not enough** without specifying what it guarantees:

- **Never falsely reports `SAFE`**?
- Or **never emits false bug warnings**?
- Or guarantees a proposition within a specific abstract analysis?

Read tool documentation and identify the **meaning of each status verdict** and language/version assumptions.

### 15.3. Three States Are Better Than Two

A rigorous analyzer usually needs to distinguish:

| Result | Right interpretation |
| --- | --- |
| **PROVED / SAFE** | Property proven within model and assumptions |
| **COUNTEREXAMPLE / BUG** | Execution path or counterexample model found; verify correspondence to real program |
| **UNKNOWN / INCONCLUSIVE** | Tool lacked enough evidence to conclude right or wrong |

For an exact model checker, a counterexample must be a real path in the model. Yet **abstract models** can yield *spurious counterexamples* needing refinement or inspection.

**UNKNOWN does not mean UNSAFE**, nor does it mean SAFE.

## 16. Why Is There No Perfect Analyzer for All Programs?

In general programming models powerful enough to simulate Turing machines, the **halting problem** has no algorithm that always halts and always answers rightly for every program/input.

Therefore, if an analyzer could read **any program**, always halt, and decide accurately whether it halts or runs forever, it would decide the halting problem — proven impossible.

Many **non-trivial semantic properties** of functions computed by general programs carry corresponding undecidability results, commonly tied to **Rice's theorem**. This does not mean every question about code is undecidable.

Examples:

- Checking whether **source code contains the `while` keyword** is a syntactic question on finite strings, decidable.
- Checking whether **all runs halt** for a Turing-complete program in general leads to an undecidable problem.
- Checking whether a **finite-state system** reaches an error state is typically decidable by state-graph traversal, though state sets can be huge.
- Checking whether a **step-bounded** program reaches an error state within that bound is another problem, decidable by finite simulation.

Undecidability limits explain why real analyzers use **approximations, assumptions, language subsets, or `UNKNOWN` verdicts**, not a reason to abandon analysis tools.

### 16.1. Complexity Differs from Decidability

A question may be **decidable** yet require exploring `2^n` states, `n!` combinations, or more. A model checker may run out of RAM, time out, or stop at `UNKNOWN` even though the property is **theoretically decidable** on finite models.

Do not interpret a tool timeout as proof that “the problem is mathematically unsolvable”.

## 17. Model Checking, SMT, Automated Proving, and Bounded Verification

The methods below closely relate to static analysis or formal proof, yet **cannot all be lumped into one “whole-system correctness prover”**.

### 17.1. Model Checking on Finite-State Systems

**Model checking** models a system as **states** and **transitions**, then checks stated properties.

For instance, a certificate-issuance workflow has states:

~~~text
START
  |
  v
LESSONS_DONE
  |
  v
EXAM_PASSED
  |
  v
CERTIFICATE_ISSUED
~~~

We may want to check the invariant:

\[
status=CERTIFICATE\_ISSUED
\Rightarrow lessonsDone\land examPassed.
\]

A model checker can explore reachable model states and determine **whether any state issues a certificate without meeting conditions**.

If it finds a path:

~~~text
START -> CERTIFICATE_ISSUED
~~~

in the model, that is a **counterexample** to the property. It also helps developers pinpoint which transition lacked constraints.

Yet conclusions apply only to the **supplied model**, not automatically to real application code. If the model omits an admin endpoint capable of issuing certificates directly, we might prove correctness on a model missing a crucial operation path.

### 17.2. State-Space Explosion

If one component has 10 states and there are 20 independent components, the product state space can reach:

\[
10^{20}
\]

combinations. Huge state spaces remain challenging even when every component is finite and verification is theoretically decidable.

Tools may use abstraction, partial-order reduction, symbolic representation, directed search, or other techniques to avoid explicitly enumerating all combinations.

### 17.3. Bounded Model Checking

**Bounded model checking (BMC)** searches for counterexample paths of length **at most `k`** in the model, often by encoding into a SAT/SMT problem.

If the tool finds a 12-step counterexample, we have concrete evidence to investigate. If the tool reports **no counterexamples within 12 steps**, do not assume **none exist at step 13, 100, or 1 million**.

Only with an extra argument proving **bound `k` suffices to cover** all relevant behavior (e.g., a proven completeness threshold) can one generalize to a full conclusion.

### 17.4. SMT Solvers and Proof Obligations

**SMT (Satisfiability Modulo Theories)** solves logic formulas combined with theories such as integers, reals, arrays, bit-vectors, or other structures.

For instance, an index-safety proof obligation might be:

\[
0\le lo<hi\le n
\quad\land\quad
mid=lo+\left\lfloor\frac{hi-lo}{2}\right\rfloor
\quad\Rightarrow\quad
0\le mid<n.
\]

An SMT solver supporting suitable theories can check validity of the proposition by seeking a counterexample model for its negation.

However, theory support, resource limits, and solver strategies differ. A tool can return **SAT**, **UNSAT**, or **UNKNOWN** on satisfiability queries, and encoding direction must be read rightly:

- **UNSAT of the negated obligation** means no counterexample exists in the model, so the obligation is proven.
- **SAT of the negation** yields an assignment violating the obligation in the model.
- **UNKNOWN** does not allow concluding the obligation is true or false.

### 17.5. Proof Assistants and the Gap Between Code and Production

A **proof assistant** lets us express theorems, programs, or deductive systems and mechanically verify valid proof steps.

Even with formal proof, still check:

- Does the specification **express real business requirements**?
- Does actually running code **match the proven code** or come from a trustworthy translation pipeline?
- What assumptions hold on libraries, compilers, runtimes, and external components?
- Is actual arithmetic ideal integers, floating-point, or overflowing bit-vectors?

This is often called the **model–implementation gap**. A valid proof cannot fix a poorly written specification.

## 18. Concurrent Programs: Evidence Depends on Schedules

A sequential function can pass every unit test yet fail when two requests run in parallel.

Suppose `count` is shared and each request increments it once:

~~~text
Initially count = 0

Thread A reads count -> 0
Thread B reads count -> 0
Thread A writes count = 1
Thread B writes count = 1

Two increments executed, yet count is only 1.
~~~

If the specification requires `count` to equal total completed increments, this is a **lost update**.

### 18.1. Concurrency Testing Has Limits

A test running two concurrent requests may expose a bug on a particular interleaving. Yet many “Pass” runs do not prove all interleavings are safe:

- The scheduler may almost always pick the same ordering.
- Bugs may appear only under high load or different CPU architectures.
- Race conditions can vanish when adding logging or debuggers.

To improve detection, use stress testing, race detectors, controlled schedulers, or model critical interleavings.

### 18.2. Static Analysis and Concurrency Proofs

An analyzer can spot unsynchronized accesses to shared variables; a type system can require shared data to hold proper ownership or locks.

Concurrency proofs may require **resource invariants**, **atomicity** rules, or **linearizability** of operations. These concepts are harder than sequential proofs because intermediate steps can be observed or interleaved.

### 18.3. Database Transactions: Where Are Guarantees Enforced?

In a learning platform, two tasks might concurrently record progress, issue certificates, or adjust exam attempts. Maintaining an invariant such as:

\[
Issued(s)\Rightarrow
CompletedRequired(s)\land PassedExam(s)
\]

requires inspecting **all update paths**, isolation levels, and observable states.

An atomic transaction can guarantee a local group of updates **succeeds together or aborts together**, yet business bugs, race conditions, or multi-service updates still need dedicated design.

Integration tests check some real scenarios; static analysis checks some code flows; modeling/proofs articulate invariants needed across all state transitions **within the modeled scope**.

## 19. Security: Testing, Taint Analysis, and Access-Control Proofs

Security clearly illustrates how each form of evidence has a scope.

### 19.1. Security Testing of an API

Requirement: a learner can view only their own scores.

Tests may check:

- Account A views A's scores: succeeds.
- Account A accesses B's submission ID: rejected.
- Unauthenticated user: rejected.
- Alternate API routes or older versions: still enforce the rule.
- Concurrent requests or caches: do not leak unauthorized data.

These cases provide behavioral evidence for **tested contexts**, yet do not automatically cover every access path.

### 19.2. Taint Analysis

Taint analysis tracks data from **untrusted sources** to **sensitive sinks**.

For example, user-supplied parameters concatenated directly into a SQL query string:

~~~python
# Illustrating unsafe design pattern; do not use in production.
query = "SELECT * FROM students WHERE student_id = " + user_input
~~~

A taint analyzer can warn of data flowing from `user_input` to a SQL statement unprotected by policy.

Instead of string concatenation, use **parameterized queries** supported by the DB driver, combined with authorization and type checks:

~~~python
# Placeholder syntax depends on database driver.
cursor.execute(
    "SELECT * FROM students WHERE student_id = ?",
    (student_id,),
)
~~~

Parameterization separates **data** from **query structure** as supported by the driver, yet does not by itself prove the API checks **record ownership**. A parameterized query can still return someone else's data if authorization predicates are wrong.

### 19.3. Multiple Independent Properties Are Needed

A secure system may need to prove or test simultaneously:

- No injection on sensitive data paths.
- Every protected query checks the exact owner.
- No data leaks in logs and caches.
- Authentication and authorization enforced at every entry point.
- Environment configurations do not expose improper permissions.

**One passing check class does not cover the others.**

## 20. Deep Comparison Table: Evidence, Limits, and Interpretation

| Question | Dynamic testing | Formal proof | Static analysis |
| --- | --- | --- | --- |
| Executes code? | Yes, on test cases | Not necessarily | Typically does not run on real input cases |
| Can find a specific bug? | Yes, via failing test | Yes, via counterexample or failed proof obligation | Yes, via path analysis and warnings |
| Can confirm all inputs? | Yes if exhausting finite domain with reliable oracle; usually no | Yes, within proven model/spec and assumptions | Yes for **certain properties**, if tool is sound and strong enough |
| Depends on specification? | Yes, via test oracle | Very directly, as the proposition to prove | Depends on analysis; many need rules or specs |
| Can miss bugs? | Yes, due to missing cases or weak oracles | Proof may exclude bug classes, assumptions, or deployed code | Yes, depending on tool goals and guarantees |
| Can emit false alarms? | A wrong oracle can fail when no real bug exists | Counterexample from abstract model may be spurious at runtime | Yes, especially under conservative approximations |
| Notable cost | Writing/running tests, data, environments | Writing specs, invariants, proof obligations | Flow/precision analysis, running solvers |
| Best suited for | Real runtime behavior and regressions | Properties demanding universal guarantees | Early pattern bug detection or specific property guarantees |

This table is not a ranking of “which method is best”. **The right method depends on risk type and what must be proven.**

### 20.1. Three Conclusion Statements with Different Strengths

**Test-based conclusion:**

> “Version 1.2 passed 2,000 test cases on Python 3.x in the test environment; no failures were recorded against implemented oracles.”

**Proof-based conclusion:**

> “Under the precondition of a finite non-decreasing list, the lower-bound algorithm returns the first position ≥`x` and halts under the assumed Python integer model.”

**Static-analysis conclusion:**

> “Analyzer version X found no out-of-bounds accesses along modeled code paths” or “proved absence of out-of-bounds access within checked scope”, **depending precisely on tool guarantees**.

All three are useful, yet **must not be replaced by a blanket claim “the system is proven 100% safe”**.

## 21. Combining Evidence in a Real Development Workflow

An effective workflow does not pick only “tests”, “proofs”, or “static analysis”. It picks a **complementary set of techniques** tailored to property criticality.

### 21.1. Start with Risk and Specifications

Suppose we build a certificate-issuance service. First define:

- **Functional property:** certificates issue only upon completing required lessons and passing the exam.
- **Data property:** a single issuance is recorded consistently, never duplicated on retried requests.
- **Permission property:** learners cannot issue certificates for other accounts.
- **Operational property:** API returns clear statuses upon connection loss, contention, or timeout.

Each requirement has its **own evidence scope**. For instance, proving `eligible(student)` returns the right Boolean does not prove the issuance transaction prevents two concurrent requests.

### 21.2. Build an Evidence Matrix

| Requirement | Appropriate testing | Proof / reasoning | Appropriate static analysis |
| --- | --- | --- | --- |
| Score must be 0 to 10 | Boundaries −1, 0, 10, 11; wrong types | Contract `0≤score≤10` | Type checks, range analysis on handling paths |
| Return right lower bound | Empty, duplicates, not-found; linear oracle | Partition invariant, variant `hi−lo` | Type/index checks; postcondition obligations if spec exists |
| Never issue wrong certificate | Scenarios missing lessons or failed exam | State invariant `Issued⇒Eligible` | Issuance-flow analysis, paths missing checks |
| Never duplicate transactions | Retried and concurrent request tests | Transaction, idempotency, constraint arguments | Shared-region analysis, inconsistent update paths |
| Never leak others' scores | API tests across two distinct accounts | Access-control invariant across paths | Taint/path analysis if supported; API usage checks |
| Meet expected load | Load tests, profiling, latency monitoring | Complexity and resource-bound analysis | Suspicious loops, resource leaks on some paths |

No single “Pass” test row automatically proves all the remaining rows.

### 21.3. A Practical Working Cycle

1. **Write requirements and pre/postconditions** concretely enough to know what right outcomes are.
2. **Select boundary examples, failure examples, and properties** to form the test suite.
3. **Design algorithms** with invariants or correctness arguments; for high-risk components, consider deeper formal evidence.
4. **Run static analysis early**, catching type bugs, data-flow issues, untrusted sources, and provable conditions.
5. **Write unit tests** for standalone business rules and algorithms.
6. **Write integration tests** for databases, APIs, queues, and real error paths.
7. **Use property-based testing/fuzzing** when input domains are diverse or parsers/complex formats exist.
8. **Compare tool findings against specs**, fix real bugs, and inspect false positives; never suppress warnings merely for clean reports.
9. **Run regressions when code changes**; track code versions, environments, and assumptions.
10. **Document evidence limits** in delivery docs and monitor once deployed.

### 21.4. Integrate into CI Without Confusing Automation with Absolute Proof

A continuous integration (CI) pipeline can look like:

~~~text
Code change / Pull Request
          |
          v
Syntax, formatting, type checks
          |
          v
Static analysis per selected ruleset
          |
          v
Unit tests + property tests
          |
          v
Integration tests with mock or test DB/API
          |
          v
Selective security and performance checks
          |
          v
Report results, release decision
~~~

CI **re-runs the same checks consistently**, catches regressions early, and logs traces, yet does not automatically turn finite-scope checks into a general proof.

## 22. Managing Evidence Quality: Questions to Record in Reports

A `PASS` result is only helpful if readers know **what PASS means**.

For testing, record:

- Code version/commit.
- Test list and oracle or expected-standard version.
- Generated data and random seeds if used.
- Runtime version, configuration, OS, and key dependencies.
- Run count, failure count, and skipped tests.
- Environmental conditions for tests requiring network, DB, timing, or background tasks.

For static analysis, record:

- Tool name and version.
- Rule configuration and scanned file scope.
- Assumptions, library summaries, and language settings.
- Addressed warnings, suppressed warnings, and rationales.
- Exact meaning of verdicts such as `SAFE`, `UNKNOWN`, `NOT_CHECKED`.

For formal proofs, record:

- Theorem statements, pre/postconditions, and modeled environment.
- Assumptions on numeric types, timing, memory, concurrency, and external components.
- Trusted theorems or libraries.
- Correspondence between proven code and deployed artifact.
- Unproven obligations, if any.

### 22.1. Living Systems Change After Verification

Specifications, code, libraries, compilers, database configs, and runtime environments can change. A proof, static-analysis report, or test run from yesterday does not necessarily cover today's deployed version.

When changes occur, check **which assumptions are affected** and re-run corresponding evidence. Logging inputs and versions is required to **reproduce results**.

## 23. Practice Exercises with Answers and Explanations

### Exercise 1. One Million Tests All Passed

**Prompt:** An integer-list summation function passes one million random tests. Can we claim the function is right for all integer lists?

**Answer:** No. Lists of arbitrary length are infinitely many; one million runs only checked observed inputs and execution states. That is **stronger empirical evidence than a few samples**, yet not universal proof. Prefix-sum invariants can prove it in an appropriate model.

### Exercise 2. 100% Line Coverage

**Prompt:** Unit tests for `a/b` execute every line of code yet only pass `b=2`. What does a 100% line-coverage report say?

**Answer:** Code lines executed in test runs, proving nothing about behavior when `b=0` or other values. Inspect the division-by-zero specification and add appropriate tests.

### Exercise 3. Invariant and Termination Condition

**Prompt:** For loop:

~~~python
i = 0
while i < len(a):
    i += 1
~~~

propose an invariant and a quantity proving termination.

**Answer:** Invariant `0≤i≤len(a)`, assuming list length does not change. Variant `V=len(a)−i` is a non-negative integer at loop top, decreasing by one unit per step. At exit, `i=len(a)`.

This invariant proves **index bounds** and with the variant proves termination; it does not prove any aggregate computation if the loop also computes something else.

### Exercise 4. Conclusions from Lower-Bound Bug

**Prompt:** A mutation replaces `hi=mid` with `hi=mid−1`. Testing `[1,3]`, `x=3` fails. What conclusion is justified?

**Answer:** We have a **concrete counterexample** against general correctness of the mutant. We can also inspect the broken invariant “all positions from `hi` onward ≥`x`”. One cannot conclude from this failure that **every well-typed program is wrong** or that a type checker should have caught it.

### Exercise 5. Static Analyzer Reports Possible Error

**Prompt:** A static analyzer sound for out-of-bounds absence reports `POSSIBLE_ERROR`. Can we conclude with certainty a real bug exists?

**Answer:** Not yet. It could be a **false positive** from abstract over-approximation losing variable relations. Inspect the reported path, try reproducing, or refine specs/proofs. If the tool reports `SAFE` under guaranteed assumptions, the safety conclusion carries stronger weight.

### Exercise 6. SMT Returns UNKNOWN

**Prompt:** An SMT-based tool fails to prove an obligation and returns `UNKNOWN`. Is the proposition false?

**Answer:** Cannot infer that. `UNKNOWN` merely means the solver could not determine the outcome within supported theories, resources, or configuration. Refutation requires a valid counterexample model or another argument.

### Exercise 7. Model Checker Finds No Bugs in 20 Steps

**Prompt:** A bounded model checker finds no counterexamples up to 20 steps. Can we say the system never reaches an error state?

**Answer:** Not yet. The result only rules out counterexamples within the **20-step bound** of the model. A bug might occur at step 21 or later. Only with a proof that 20 steps cover all reachable behaviors can full safety be concluded.

### Exercise 8. Proven Function Yet Application Still Fails

**Prompt:** A binary search function was proven right for sorted arrays, yet a service frequently calls it with unsorted arrays. What went wrong?

**Answer:** **Precondition unmet.** The proof remains valid in its model, yet does not apply to calls violating preconditions. Ensure data is sorted or switch to a suitable algorithm.

### Exercise 9. Two Threads Update a Counter

**Prompt:** `count += 1` passes sequential unit tests. When two threads run, one increment is lost. What evidence was missing?

**Answer:** Evidence covering **all concurrent interleavings**. Need synchronization constraints, atomic operations, or shared-access modeling; add concurrency tests and analysis tools where applicable.

### Exercise 10. Parameterized SQL Queries

**Prompt:** String-concatenated SQL was replaced with parameterized statements. Can we conclude the API leaks no data of other accounts?

**Answer:** No. Parameterization addresses one class of injection risk, whereas **record authorization** is a separate property. User authentication and ownership checks are needed on every access path.

### Exercise 11. Three Verifier Verdicts

**Prompt:** For a safety property, a tool returns `SAFE`, `BUG`, or `UNKNOWN`. Why should `UNKNOWN` not simply be relabeled as `BUG` to “stay safer”?

**Answer:** `UNKNOWN` means **insufficient evidence**. When prioritizing safety, a release gate may **block deployment** on `UNKNOWN`, yet should not falsely claim a real bug was found. Distinguish **release-policy decisions** from **scientific conclusions about the program**.

### Exercise 12. Exhaustive Testing of a Three-Bit Function

**Prompt:** A pure deterministic function takes exactly three bits, reading no clock, files, network, or global state. If all eight values are tested against a right truth table, what can be concluded?

**Answer:** Assuming purity, determinism, consistent environment, and a right truth table, testing all `2^3=8` inputs is **exhaustive verification over that finite domain**. Conclusions do not extend automatically to unexamined data types, versions, or hidden states.

## 24. Checklist for Selecting and Interpreting Evidence

When about to declare “the program is right”, ask:

1. **Right about what?** Output values, invariants, security, termination, performance, or data state?
2. **Right over which input domain?** Are empty, invalid, boundary, and concurrent cases included?
3. **Does the specification state every assumption?**
4. **What source backs the test oracle?** Is it independent of the code under test?
5. **Which lines/branches does coverage measure?** Do we recognize coverage does not measure correctness?
6. **Do property tests check both necessary and sufficient conditions?**
7. **Which counterexamples do failing tests reveal?** Are they reproducible?
8. **Does the invariant hold initially, stay maintained, and imply the postcondition?**
9. **Was termination proven, or only partial correctness?**
10. **Does the static analyzer guarantee soundness for the examined property?**
11. **Is a warning a real bug, potential warning, or unknown state?**
12. **Does the model checker bound step counts or state spaces?**
13. **Does proven code match the deployed version?**
14. **How are integers, floats, overflow, exceptions, concurrency, and external data modeled?**
15. **Am I using weak evidence to claim a stronger conclusion?**

A trustworthy claim takes the form:

> “Given [input domain], [code version], and [assumptions/model], [method] confirmed [specific property], while [other aspects] remain uncovered.”

This phrasing does not diminish evidence value; it helps others **apply the evidence within its exact valid scope**.

## 25. Summary: Three Methods Build Three Complementary Layers of Confidence

**Testing** shows **how the program actually behaved** on concrete inputs and states. A failing test can be a powerful counterexample; a large passing test suite must still be interpreted within its executed scope.

**Proof** shows **why a property holds** across an entire input domain under an explicit specification and model. Invariants, deductive rules, and termination proofs provide strong guarantees, yet only when assumptions and correspondence to deployed code are respected.

**Static analysis** reasons about or detects potential bugs without running every input. It can prove certain properties and catch many bug patterns early, yet outcomes depend on scope, precision, and tool guarantees; `UNKNOWN` is neither `SAFE` nor `BUG`.

In computer science practice, **correctness comes not from a tool's name**, but from a clear chain of reasoning: *right specification → met assumptions → appropriate evidence → claims never exceeding evidence*. Combining testing, proofs, and static analysis helps developers understand algorithms deeply, protect data invariants, catch regressions, and build more reliable systems.
