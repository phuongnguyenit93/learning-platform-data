# Minimal Counterexamples and Shrinking Failing Inputs

> **Chapter:** Program Correctness  
> **Focus:** Finding an input that proves a program violates its specification, then making that input smaller and easier to understand while **still reproducing the exact same buggy behavior**. Connects the method to property-based testing, delta debugging, correctness reasoning, and bugs in real systems.

Imagine a feature checking whether a list of book codes contains duplicates. On `[8, 3, 9, 8, 2]`, the feature returns “no duplicate codes” even though code 8 appears twice. This is a **counterexample**: a valid input whose actual output contradicts the specification.

Yet a five-number list still carries unnecessary detail. Shrinking it to `[8, 3, 8]` still triggers the bug, and the cause becomes clearer: the program checks only **adjacent elements**, whereas duplicates need **not be adjacent**. We can simplify values further to `[0, 1, 0]`. The specific numbers do not matter; **equality relations and positions** expose the bug.

A small counterexample does more than speed up bug fixes. It lets us ask exact questions: **where was the specification violated, which conditions are necessary for the bug to occur, and which test must be kept so the bug never returns?**

## 1. Learning Outcomes

After this lesson, you can:

1. Express a counterexample to a correctness requirement in logical form.
2. Distinguish counterexamples that are **valid**, **reproducible**, **minimal under a metric**, and **genuinely explanatory of the cause**.
3. Define a **test oracle** deciding whether a shrunk input still makes the program fail properly.
4. Shrink inputs manually by deleting elements, reducing size, simplifying values, and preserving structural constraints.
5. Understand the **delta debugging** algorithm and the meaning of **1-minimality**, without confusing it with global optimality.
6. Apply shrinking to strings, syntax trees, graphs, event schedules, database transactions, and concurrency bugs.
7. Handle invalid inputs, flaky tests, shifting bug causes, and resource budgets.
8. Turn shrunk counterexamples into regression tests and verifiable bug-fix arguments.

## 2. What Is a Counterexample?

In logic, a statement of the form:

\[
\forall x\in D:\ P(x)
\]

means “for **every** input \(x\) in domain \(D\), property \(P(x)\) holds”.

To refute this statement, we need only find:

\[
\boxed{\exists x\in D:\ \neg P(x).}
\]

Such an input \(x\) is a **counterexample**.

In programming, \(P(x)\) can mean “the program on input \(x\) produces the right result, terminates as required, and violates no invariants”. If a valid input makes \(P(x)\) false, we have refuted the claim that the program is right for **all** inputs in that domain.

### 2.1. A Counterexample Must Be Tied to a Specification

Consider the requirement:

> “Given a list of integers, the function must return `True` if **there exist at least two distinct positions** holding the same value; otherwise return `False`.”

This specification permits:

- Empty lists.
- Single-element lists.
- Negative numbers, 0, and positive numbers.
- Repeated values not necessarily adjacent.

We can write:

\[
\operatorname{Duplicate}(a)
\iff \exists i,j:\ 0\le i<j<|a|,\ a_i=a_j.
\]

A function returning `False` on `[8,3,8]` violates the specification because \(i=0,j=2\) satisfy \(a_i=a_j=8\).

If the requirement **changed** to “are there two **adjacent** duplicate elements?”, the exact same output `False` on `[8,3,8]` would be **right**. Thus one cannot label a bug without reading the exact question the program was asked to answer.

### 2.2. Easily Confused Terms

| Term | Meaning | Example |
| --- | --- | --- |
| **Test input** | Data fed to the program, pass/fail not yet known. | `[8, 3, 8]`. |
| **Failing test case** | A test case whose result misses expectations. | Test expected `True` yet received `False`. |
| **Counterexample** | Input disproving a correctness claim. | `[8, 3, 8]` refutes “function always detects all duplicates”. |
| **Symptom** | Observable sign when the program breaks. | API returns HTTP 500 or wrong data. |
| **Root cause** | Mechanism in code or system causing the bug. | Comparing only adjacent elements. |
| **Regression test** | Retained test detecting if the bug reappears. | `assert co_trung([0,1,0]) is True`. |

A counterexample **does not automatically** pinpoint the root cause. Bugs can originate across multiple layers: input data, algorithms, permissions, queries, concurrency, or output interpretation.

## 3. “Smallest” Has Multiple Meanings

Calling a counterexample “minimal” makes sense only once we specify **minimal by which metric** and **under which allowed transformations**.

### 3.1. Common Size Metrics

| Input kind | Commonly used metric |
| --- | --- |
| Lists | Element count; then element magnitude if needed. |
| Strings | Character or byte count; character simplicity. |
| Graphs | Vertex count, edge count, weights. |
| Programs | Statement count, branch count, syntax-tree depth. |
| JSON / tree structures | Field count, node count, nesting depth. |
| Event schedules | Event count, process count, context-switch count. |
| Database test data | Involved tables, rows, columns, value lengths. |

For instance, `[1000,2,1000]` and `[0,1,0]` have the **exact same element count**, yet the second is easier to read because values are small and the match/mismatch pattern stands out immediately.

### 3.2. Priority Order When Shrinking

We can define an objective via **lexicographic order**:

\[
\operatorname{cost}(x)=
(\text{element count},\ \text{structure node count},\
\text{total value magnitude}).
\]

First reduce element count. On ties, compare structure nodes, then value magnitude. This is **one design convention**, not the sole definition of “small”.

Another common criterion permits only **deleting elements** while keeping remaining elements in order. Then two inputs may be incomparable if one cannot be derived from the other via allowed deletions.

### 3.3. Local Minimum vs. Global Minimum

Suppose an input still triggers the bug and **no single element can be deleted individually while still triggering the bug**. It is called **1-minimal under single-element deletion**, within the considered operations.

This **does not prove** it is the smallest possible counterexample across all inputs. Another smaller failing input may exist that cannot be reached by single deletions from the current input.

Indeed, if the failure property is non-monotonic under deletion, **multiple** elements may need simultaneous removal to keep failing. For instance, a hypothetical test fails on `[A,B,C]` and `[A]`, yet passes on `[A,B]`, `[A,C]`, and `[B,C]`. The three-element sequence is 1-minimal under **single-element deletion**, even though a one-element sequence also fails.

In practice, the goal is usually a counterexample **small enough, stably reproducible, and easy to explain**, rather than solving an expensive global optimization problem.

## 4. Prerequisite: Defining “Still Failing” Precisely

Shrinking inputs is not just deleting lots of things and seeing if the program reports *some* error. We need a **test oracle** to decide the failure-preservation condition.

Suppose:

- \(D\) is the valid input domain.
- \(E(x)\) is the expected result per specification.
- \(A(x)\) is the program's actual result.

A failure condition can be written:

\[
\operatorname{Fail}(x)
=\operatorname{Valid}(x)\land[A(x)\ne E(x)].
\]

This is a simple model for programs always returning a value. In practice, an oracle may need to distinguish exceptions, timeouts, invariant violations, or corrupt database states.

### 4.1. Three Verdicts to Distinguish

For constrained inputs, an oracle can return:

| Verdict | Meaning | Example |
| --- | --- | --- |
| **FAIL** | Valid input, reproduces the exact discrepancy under study. | Function returns `False` despite two equal positions. |
| **PASS** | Valid input, does not reproduce the discrepancy. | Function succeeds on `[1,2,3]`. |
| **UNRESOLVED** | Inconclusive because input is invalid or run is indeterminate. | Malformed JSON fails parsing; test service disconnected. |

If deleting a brace in JSON makes the program raise `SyntaxError`, that is **not necessarily** the same bug as miscomputing a total on valid JSON. A shrinker should not “succeed” merely because syntax-broken input triggers a **different error**.

### 4.2. Identifying the Bug Specifically Enough

To avoid drifting from the original bug to a new bug while shrinking, use one or more signatures:

- Discrepancy kind: “wrong output”, “negative inventory invariant”, “unauthorized access”.
- Exception type and occurrence site at a suitable level of stability.
- Business error code.
- Violated property, e.g., “two loans created for one book copy”.
- Pre/post-operation data and relation to specification.

**Do not over-constrain** to a stack trace whose line numbers or memory addresses change per build. The signature must be specific enough to preserve the right bug, yet resilient against irrelevant details.

### 4.3. Stabilize Reproduction Before Shrinking

Record:

1. Program version and configuration parameters.
2. Exact input, including order and data types.
3. Expected output and actual output.
4. Environment, library versions, and external state if any.
5. Random seeds and event schedules if they affect results.

If the same input fails sometimes and passes other times, shrinking from a **single run** easily leads to wrong conclusions. The section on flaky bugs near the end explains how to handle this.

## 5. Running Example: Finding Non-Adjacent Duplicates

### 5.1. Specification and Buggy Program

Specification: function must return `True` if **there exist two distinct indices** holding the same value.

A buggy implementation:

```python
def co_trung_sai(a: list[int]) -> bool:
    for i in range(len(a) - 1):
        if a[i] == a[i + 1]:
            return True
    return False
```

The function checks only **adjacent** pairs. It works on `[2,2,3]` yet fails on `[2,3,2]`.

We build a relatively independent oracle:

```python
def co_trung_theo_dac_ta(a: list[int]) -> bool:
    return len(set(a)) < len(a)


def gay_loi(a: list[int]) -> bool:
    return co_trung_sai(a) != co_trung_theo_dac_ta(a)


du_lieu_dau = [8, 3, 9, 8, 2]
assert co_trung_theo_dac_ta(du_lieu_dau) is True
assert co_trung_sai(du_lieu_dau) is False
assert gay_loi(du_lieu_dau)
```

This snippet restricts inputs to `list[int]`; using `set` relies on integers being hashable. For lists of unhashable objects, design a different oracle and clarify “equality” rules.

### 5.2. Manual Shrinking

Start with:

```text
[8, 3, 9, 8, 2]    -> FAIL
```

Delete 2:

```text
[8, 3, 9, 8]       -> FAIL
```

Delete 9 next:

```text
[8, 3, 8]          -> FAIL
```

Try deleting any single element:

| Action | Remaining input | Verdict |
| --- | --- | --- |
| Delete first element | `[3,8]` | PASS — no duplicate values left. |
| Delete middle element | `[8,8]` | PASS — **adjacent** duplicate exists, buggy function returns right. |
| Delete last element | `[8,3]` | PASS — no duplicates left. |

Thus `[8,3,8]` is **1-minimal under single-element deletion** and also has the fewest elements possible for **this specific bug**: to have two **non-adjacent** duplicates, at least three positions are required.

### 5.3. Shrinking Values Too

We can transform:

```text
[8, 3, 8]
   ↓ normalize values by first appearance
[0, 1, 0]
```

This preserves:

- Equal values at first and last positions.
- A distinct value at the middle position.
- Order of appearance.

Because the bug depends only on **equality relations**, the counterexample remains valid:

```python
assert co_trung_theo_dac_ta([0, 1, 0]) is True
assert co_trung_sai([0, 1, 0]) is False
```

This counterexample is tiny and reveals the cause at a glance. A right fix:

```python
def co_trung_dung(a: list[int]) -> bool:
    da_gap: set[int] = set()
    for x in a:
        if x in da_gap:
            return True
        da_gap.add(x)
    return False


assert co_trung_dung([0, 1, 0]) is True
assert co_trung_dung([0, 1, 2]) is False
assert co_trung_dung([0, 0]) is True
assert co_trung_dung([]) is False
```

The fixed function uses a hash table, with expected \(O(n)\) time and \(O(n)\) auxiliary space by distinct value count. If order preservation is required, the input list is left unmodified.

### 5.4. What the Counterexample Reveals

Counterexample `[0,1,0]` exposes the gap between two propositions:

**Proposition the program actually checks:**

\[
\exists i:\ 0\le i<|a|-1,\ a_i=a_{i+1}.
\]

**Proposition the specification requires checking:**

\[
\exists i,j:\ 0\le i<j<|a|,\ a_i=a_j.
\]

A counterexample does more than turn a test red; it lets us state **precisely which check is missing**. That is the highest educational value of a good counterexample.

## 6. Shrinking by Deletion: The Simplest Method

Suppose the input is list \(x=[x_0,\ldots,x_{n-1}]\) and `gay_loi(x)` returns true while the bug persists.

A basic shrinking method:

1. Try deleting one element.
2. If the bug persists, accept the deletion.
3. If the bug disappears, keep that element and try the next position.
4. Repeat until no individual element can be deleted.

### 6.1. Code Illustrating Single-Element Deletion Shrinking

```python
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


def thu_hep_xoa_mot(
    du_lieu: list[T],
    van_gay_loi: Callable[[list[T]], bool],
) -> list[T]:
    ket_qua = list(du_lieu)
    if not van_gay_loi(ket_qua):
        raise ValueError("Initial input does not reproduce bug")

    i = 0
    while i < len(ket_qua):
        thu = ket_qua[:i] + ket_qua[i + 1:]
        if van_gay_loi(thu):
            ket_qua = thu
            i = 0  # Restart from beginning after a successful deletion.
        else:
            i += 1
    return ket_qua


vi_du = thu_hep_xoa_mot([8, 3, 9, 8, 2], gay_loi)
assert gay_loi(vi_du)
assert len(vi_du) == 3
```

The result may be `[8,3,8]` or another three-element counterexample depending on deletion order, still containing a non-adjacent duplicate pair. Never require a shrinker to emit **one exact fixed sequence** when multiple valid minimal counterexamples exist.

### 6.2. Why Restart from the Beginning?

Deleting one element can alter relationships among remaining elements. An element previously undeletable **may become deletable** after later transformations.

Resetting to the start after a deletion guarantees that upon halting, no **single deletion** from the current result still causes the oracle to return FAIL.

Cost can be high because each attempt re-runs the program. If the oracle takes minutes or spins up an entire service, a **group-based** testing strategy is more practical.

## 7. Delta Debugging: Group-Based Shrinking

**Delta debugging** is a family of techniques that automatically finds a small subset of inputs or changes causing unwanted behavior, by **testing subsets or complements of groups** and keeping changes that still fail.

A well-known variant is **`ddmin`**, often used to shrink a set of independent units or a splittable list:

1. Split the current input into roughly equal chunks.
2. Test whether **a single chunk alone** suffices to trigger the bug.
3. If not, test **complements** — i.e., drop one chunk, keep remaining chunks.
4. If a smaller candidate still fails, keep that candidate.
5. Otherwise, split into finer chunks and repeat.
6. Stop when no reduction under the criterion remains.

### 7.1. Strategy Illustration

```text
Input: [A, B, C, D, E, F, G, H]   (FAIL)
           /                   \
       [A,B,C,D]             [E,F,G,H]

If [A,B,C,D] still FAILS:
    Keep left half and continue shrinking.
Else:
    Try right half, then complements / smaller chunks.

Goal: reduce size while keeping FAIL.
```

**Do not confuse** this operation with ordinary binary search. In binary search on sorted arrays, comparing at the midpoint safely rules out one half. In delta debugging, there is **no guarantee** either half alone fails: the bug might appear only when components from **both halves** are present together.

### 7.2. A Readable Python Version of `ddmin`

The snippet below operates on **lists**, preserving element order and only deleting elements. `van_gay_loi` must be a **deterministic** Boolean oracle that does not mutate tested data.

```python
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


def ddmin(
    du_lieu: list[T],
    van_gay_loi: Callable[[list[T]], bool],
) -> list[T]:
    hien_tai = list(du_lieu)
    if not van_gay_loi(hien_tai):
        raise ValueError("Initial input does not trigger bug")

    # Check empty list too so the smallest case is not missed.
    if van_gay_loi([]):
        return []

    do_chia = 2

    while len(hien_tai) >= 2:
        kich_thuoc_nhom = (len(hien_tai) + do_chia - 1) // do_chia
        cac_nhom = [
            hien_tai[i:i + kich_thuoc_nhom]
            for i in range(0, len(hien_tai), kich_thuoc_nhom)
        ]
        thu_hep_duoc = False

        # Try keeping a single small chunk.
        for nhom in cac_nhom:
            if van_gay_loi(nhom):
                hien_tai = nhom
                do_chia = max(do_chia - 1, 2)
                thu_hep_duoc = True
                break

        if thu_hep_duoc:
            continue

        # Try dropping one chunk, keeping the rest.
        for j in range(len(cac_nhom)):
            con_lai = [
                phan_tu
                for i, nhom in enumerate(cac_nhom) if i != j
                for phan_tu in nhom
            ]
            if van_gay_loi(con_lai):
                hien_tai = con_lai
                do_chia = max(do_chia - 1, 2)
                thu_hep_duoc = True
                break

        if thu_hep_duoc:
            continue

        if do_chia >= len(hien_tai):
            break
        do_chia = min(len(hien_tai), do_chia * 2)

    return hien_tai


ket_qua = ddmin([8, 3, 9, 8, 2], gay_loi)
assert gay_loi(ket_qua)
assert len(ket_qua) == 3
```

This is a **teaching version** of the ddmin idea: to focus on chunking logic, it uses a Boolean oracle without `UNRESOLVED` handling, result caching, or time budgets. Before chunking, it also checks the **empty list** so size-0 counterexamples are not skipped. For structured data, extra logic is needed to keep candidates valid.

### 7.3. What Does `ddmin` Guarantee?

If the oracle is deterministic and shrinking only **deletes elements**, the algorithm always retains an input **verified to still fail**. Each accepted change reduces element count, so no infinite reduction chain exists. When unable to shrink, chunk granularity increases until testing individual chunks.

Upon termination, we obtain **local minimality under deletion units**: no single unit can be removed while still failing. In standard terminology, the output is **1-minimal** under the considered transformations and oracle.

That is **not a global minimum guarantee**. A smaller counterexample may exist along another transformation branch, or require altering values rather than merely deleting elements.

### 7.4. Testing Cost

Every smaller candidate must be **re-executed** against the tested program or system. `ddmin` cost depends on:

- Number of input units.
- Chunking strategy.
- How often chunks can be eliminated.
- Oracle execution time.
- Stability and validity constraints of inputs.

In many cases, test runs can grow quadratically in unit count; never assume `ddmin` costs \(O(\log n)\) like binary search. Beyond candidate generation, the cost of **one test run** can dwarf list slicing.

Practical cost reductions include caching already-tested candidates, prioritizing large deletions, running in fast-startup environments, setting time budgets, and avoiding redundant checks on unchanged data.

## 8. Shrinking Size and Values: Two Distinct Operation Classes

Element deletion is usually the first step, yet a counterexample may still contain complex values:

```text
["TKT-2026-000938", "P-000017", "TKT-2026-000938"]
```

If IDs are strings and the bug only depends on **duplicates at two non-adjacent positions**, they can be replaced with:

```text
["a", "b", "a"]
```

Yet if the root bug is “stripping leading zeros from codes”, shrinking `"000127"` to `"a"` **erases the failure-triggering feature**.

### 8.1. Common Shrinking Transformations

| Data type | Shrinking transformation | What to preserve |
| --- | --- | --- |
| Integers | Move toward 0, 1, -1; reduce magnitude; test boundary values. | Sign, ordering, parity, divisibility if relevant. |
| Strings | Delete substrings, shorten, substitute simpler chars. | Syntax, encoding, fault-inducing chars, or exact IDs. |
| Lists | Delete elements, drop halves, shrink nested elements. | Ordering and structural validity. |
| Dicts / JSON | Drop optional fields, delete array items, flatten depth. | Required fields, data types, referential integrity. |
| Graphs | Delete vertices, edges, or reduce weights. | Source/target vertices and tested properties. |
| Events | Drop unneeded events, fewer actors, valid reorderings. | Causality, state rules, same discrepancy type. |

A sensible order is usually **deleting large structures first**, then shrinking smaller structures, and finally simplifying values. Yet for boundary-value bugs, shrinking values early can uncover causes faster.

### 8.2. Normalizing Values While Preserving Equality Relations

For lists of integer codes, we can assign small labels by **first occurrence**:

```python
def chuan_hoa_mau_bang_nhau(a: list[int]) -> list[int]:
    nhan: dict[int, int] = {}
    ket_qua: list[int] = []

    for x in a:
        if x not in nhan:
            nhan[x] = len(nhan)
        ket_qua.append(nhan[x])

    return ket_qua


assert chuan_hoa_mau_bang_nhau([8, 3, 8]) == [0, 1, 0]
assert chuan_hoa_mau_bang_nhau([7, 7, -2]) == [0, 0, 1]
```

This transformation preserves **equality** between every pair of positions, yet **does not preserve magnitude, numeric order, or sign**. Use it only when discarded properties are **irrelevant to the bug under study**.

### 8.3. No Single Shrinking Order Is Best for Every Bug

For example, a program fails when handling an integer right at type limits. “Shrinking toward 0” makes the overflow bug disappear. Then a value smaller **in digits** is not necessarily simpler **in cause**.

A good shrinker typically combines multiple strategies and **re-checks the oracle after every step**, rather than assuming every reduction preserves the bug.

## 9. Shrinking Structured Data Without Breaking Specifications

For tree-shaped inputs, JSON, source code, or SQL queries, deleting characters or elements arbitrarily can render candidates invalid.

### 9.1. Book-Loan JSON Example

Suppose an API accepts a request:

```json
{
  "request_id": "op-42",
  "user_id": "u7",
  "book_code": "000127",
  "quantity": 1,
  "note": "Pick up at counter 2",
  "metadata": {
    "device": "mobile",
    "campaign": "winter"
  }
}
```

A shrinker might try:

1. Dropping `metadata` if optional.
2. Dropping `note` if unrelated to the bug.
3. Shortening optional strings.
4. Reducing `quantity` only if that quantity is unneeded for the bug and stays valid.

Yet it must not drop `request_id` if the bug involves **retrying the same operation**. Nor delete `book_code` if the API requires it. A candidate reduced to `{}` failing with missing-field error is **not** a useful minimization of a duplicate-loan bug.

### 9.2. Shrinking by Syntax Tree Instead of Characters

For source code:

```python
def f(x):
    if x > 0:
        return x + 1
    return 0
```

Deleting random characters can cause syntax errors. A shrinker operating on an **abstract syntax tree (AST)** can try:

- Deleting an unneeded statement.
- Replacing a complex expression with a constant of suitable type.
- Collapsing a conditional branch or nested expression.
- Reducing declarations and calls.

Every transformation must keep the **input compiling or passing appropriate validation**, while preserving the original bug. For typed programs, type constraints must be respected; for multi-file systems, imports, configs, and dependencies also matter.

### 9.3. Shrinking Graphs

Suppose a pathfinding algorithm returns “no path” even though a path exists from `s` to `t`. Input is a 100-vertex graph.

Shrinking can:

- Drop vertices and edges outside relevant regions.
- Keep `s` and `t` identifiers intact.
- Drop edges not affecting the failing scenario.
- Reduce weights if weighted, without breaking valid value domains.

Crucially, the **oracle must continue confirming a true path exists while the program claims none**, not merely check that the program errors arbitrarily.

A minimal graph might have three vertices with two consecutive edges:

```text
s → m → t
```

If the algorithm checks only direct neighbors without continuing traversal, it fails on this graph; whereas on a single edge `s → t` it might pass. The small counterexample exposes the missing **multi-hop expansion**.

## 10. Property-Based Testing and Shrinking Mechanisms

**Property-based testing** goes beyond listing a few concrete examples. The test author specifies:

1. Data domain and input generator.
2. Property that must hold for all valid inputs.
3. How to observe and assert outcomes.

A tool generates many inputs looking for a counterexample. Once found, it tries **shrinking** to report a concise failing case.

### 10.1. Property for the Duplicate Checker

In Python, the idea can be expressed as:

```python
def property_khong_sai(a: list[int]) -> bool:
    mong_doi = len(set(a)) != len(a)
    thuc_te = co_trung_sai(a)
    return mong_doi == thuc_te
```

If `property_khong_sai(a)` returns `False`, `a` is a counterexample. A generator can actively build diverse sequences and a shrinker can converge toward sequences like `[0,1,0]`.

With property-based testing libraries, exact syntax varies by tool and version. The code below illustrates the **declarative style** of Hypothesis:

```python
from hypothesis import given, strategies as st


@given(st.lists(st.integers(min_value=-5, max_value=5), max_size=20))
def test_nhan_ra_moi_trung_lap(a):
    assert co_trung_sai(a) == (len(set(a)) < len(a))
```

When run with the library installed, this test **can find a counterexample** for the buggy function, and the tool typically attempts shrinking afterward. This lesson does not claim a **specific** output or minimal list was produced by the tool; exact results depend on strategy, version, and configuration.

### 10.2. Generating Valid Data Matters as Much as Shrinking

If a program accepts only **sorted lists**, generating unsorted lists arbitrarily makes tests fail meaninglessly. Generators must satisfy preconditions, or the oracle must separate out-of-domain data.

For tree problems, generate **valid trees** rather than arbitrary JSON strings. For APIs, generate values matching schemas and business constraints.

The goal is a counterexample proving **required behavior is wrong**, not proving the system rejects inputs it **never promised to accept**.

### 10.3. Why Shrinking Cannot Replace Proof

A generator and shrinker can produce very compelling counterexamples. Yet running 10,000 cases without finding a bug tells us only that tested cases **did not violate the property**.

One cannot infer correctness for all inputs in an infinite domain from finitely many tests. For stronger guarantees, use **invariants**, **induction**, **model checking**, or suitable formal analysis.

## 11. Differences from Binary Search and from Optimization

On the surface, delta debugging may resemble binary search because both test deleting half the data. Yet their underlying logic differs:

| Aspect | Binary search | Delta debugging |
| --- | --- | --- |
| Goal | Find an element or threshold in an ordered/monotonic domain. | Find a smaller input still triggering a behavior. |
| Basis for discarding half | Comparison or monotonic property. | Discard only if oracle confirms it still FAILS. |
| When both halves PASS | Usually deduces next step per specification. | Must try complements, smaller chunks, or other transforms. |
| Trial count | Usually \(O(\log n)\) for standard binary search. | Can be much larger depending on bug shape. |
| Result guarantee | Right under ordered/monotonic preconditions. | Minimal under considered reductions, not automatically global optimum. |

**Important distinction:** “finding a smaller input” is a **search** problem; “finding the global minimum” is an **optimization** problem that can be very hard. Real tools usually stop when simple reductions run out or when hitting a **test budget**.

Never promise “this is the smallest counterexample in every possible case” after running only a finite shrinking strategy.

## 12. When Bugs Are Flaky: Randomness, Timeouts, and Concurrency

A **flaky** bug is one that may or may not trigger across runs on the same visible input. Causes can include:

- Dependent state not reset between runs.
- Unfixed random source or seed.
- Varying thread/process execution schedules.
- Network latency, external services, or timeouts.
- Different background database state.
- Dependencies on system clock, configuration, or resources.

### 12.1. Identical Input Text Does Not Guarantee Identical Experiment

For pure single-threaded functions, input text usually determines output. Yet for a book-borrowing API, actual “input” may include:

\[
x=(\text{request},\text{DB state},\text{configuration},
\text{event schedule},\text{environment}).
\]

Saving only the request JSON without saving inventory state and concurrent events may fail to reproduce the bug.

**The first step is controlling the environment** as far as possible: pin seeds, set up clean initial test data, tear down state after tests, mock external dependencies, and log observed event orders.

### 12.2. A Single Non-Failure Is Not Enough to Discard a Candidate

If a bug occurs with low probability, a shrunk candidate may **still hold the bug** yet miss it in short runs. The oracle should then consider:

- Running bounded repetitions to estimate reproduction rate.
- Marking `UNRESOLVED` instead of rushing to `PASS`.
- Keeping the same seed or schedule when comparing two candidates, if targeting a schedule-specific bug.
- Avoiding arbitrary timeout tweaks to “force failures” if that creates a different failure mode.

For example, if each independent run fails with probability \(p\), the probability of **missing the bug** across \(k\) runs is \((1-p)^k\). This formula makes sense only assuming independent runs and stable probability. In real systems, bugs often depend on load and state, invalidating those assumptions.

For hard-to-reproduce concurrency bugs, **controlling execution schedules** or simulating step orderings can be far more reliable than endless retries with random sleeps.

### 12.3. Do Not “Shrink” Merely by Increasing Failures

Lowering a timeout from 10 seconds to 1 millisecond makes the program abort faster, yet does not prove it kept the **original logic bug**. It may simply create a new timeout failure.

Similarly, corrupting data syntax to trigger exceptions does not prove a valid-data handling bug. The oracle must stay tied to the **violated property**, not merely “an exception occurred”.

## 13. Shrinking Concurrency and Database Transaction Bugs

Programs running on operating systems, network services, and databases often take inputs consisting of **multiple actions and states**, rather than a single list.

### 13.1. Single-Copy Book-Borrowing Scenario

Suppose:

- Inventory has exactly **one** available book copy.
- Two users A and B submit valid borrow requests concurrently.
- The application reads remaining copies, creates a loan record, and writes back inventory while **lacking proper synchronization**.

An illustrative interleaving:

| Step | Actor | Action | Observation |
| ---: | --- | --- | --- |
| 1 | A | Reads inventory. | Sees 1. |
| 2 | B | Reads inventory. | Also sees 1. |
| 3 | A | Creates loan A; writes inventory as 0. | One loan. |
| 4 | B | Creates loan B; writes inventory as 0 from stale read. | Two loans, inventory still 0. |

If the system **allows two loans to succeed** when only one copy existed initially, a business invariant was violated. Notice final inventory equaling 0 **does not by itself prove the system is right**: check **successful loan count** against allowed copies.

This schedule arises in a buggy implementation with insufficient isolation; it does **not** claim every database or transaction executes this exact interleaving. Locks, isolation levels, conditional updates, and loan-creation rules can prevent it.

### 13.2. A Small Counterexample for Race Conditions

Initial test runs might involve:

- 100 users.
- 50 book titles.
- 1,000 requests.
- Diverse updates and network events.

We want to shrink to:

```text
1 book title; initial stock = 1.
2 authorized users.
2 borrow requests for the same book title.
Interleaving sufficient for both to observe stock = 1.
Wrong result: 2 successful loans exist.
```

The **retention condition** is the invariant “cannot create more successful loans than valid copies”, not just an error message. Unrelated events can be dropped, yet contention between the two requests must not be lost.

### 13.3. Preserving Causality When Deleting Events

In an event schedule, not all items are independent:

- `REQUEST` must precede that request's response.
- `BEGIN_TRANSACTION` must precede operations inside the transaction.
- `COMMIT` makes sense only after executed operations.
- Events within one process must obey **program order**.

Deleting a required event can make the schedule **infeasible**. Shrinkers should operate on **structured events**, grouped related events, or a replayable scheduler rather than deleting raw log lines randomly.

### 13.4. Fixes Must Protect Business Invariants

One way to prevent races is a **conditional** inventory update and loan creation inside an appropriate transaction:

```sql
UPDATE books
SET available_copies = available_copies - 1
WHERE book_code = '000127'
  AND available_copies > 0;
```

The application must check **affected row count**: if 0, do not create a successful loan. Updating and creating the loan must remain consistent within the transaction scope; across multiple services or data stores, dedicated coordination is needed.

After fixing, re-run the **shrunk counterexample** and other contention cases. Do not assume a single SQL statement automatically protects all invariants of a distributed system.

## 14. Shrinking Network and Long-Lived State Bugs

Another example is **request retry** when a response is lost.

### 14.1. Initial Scenario

A client sends a book-order request with `operation_id="op-42"`. The server processes it successfully, yet the response is lost. The client retries the same request; lacking deduplication, the program can create **two loans**.

A minimal schedule:

```text
1. Client sends (op-42, book=000127).
2. Server writes first loan.
3. Response is lost.
4. Client resends same operation_id.
5. Server writes second loan.    <-- Violation: same operation creates two effects.
```

The input to shrink includes not only **request payload**, but also **response loss** and **retry** events. Dropping the retry event can hide the bug; dropping the operation key can change the API contract entirely.

### 14.2. Checking via Postcondition

After simulation, the oracle can check:

\[
\operatorname{countLoans}(\text{operation\_id}=\text{"op-42"})\le1.
\]

If 2 loans exist, the bug persists. A test inspecting only HTTP responses might miss the bug because both calls returned success, whereas **persisted state** holds the violation evidence.

In real systems, deduplication storage and business effects must coordinate consistently. Good shrinking pinpoints exact conditions: **one operation key, two submissions, and one lost response**.

## 15. From Counterexample to Bug Fix: A Repeatable Workflow

A practical workflow:

### Step 1 — Write Down the Violated Property Clearly

Do not start with “program crashes”. State:

> “For every integer list, function returns `True` iff two distinct positions hold the same value.”

Or:

> “One book copy must not yield two concurrent successful loans when only one copy remains.”

The property guides **oracle** selection and strips unrelated failing inputs.

### Step 2 — Pin Down a Reproducible Input

Save minimal data and execution conditions to replay: input, version, config, DB state, seed, and event schedule if needed.

### Step 3 — Identify Shrinking Units

Units may be:

- A list element.
- A character slice.
- An AST node.
- A database row.
- A request or causally linked event group.

Avoid deleting units whose removal definitely renders inputs **invalid**, unless the shrinker repairs structure accordingly.

### Step 4 — Try Large Reductions First

Try dropping halves, dropping groups, removing fields, or fewer processes. Every reduction must be **confirmed by the oracle to still FAIL**.

### Step 5 — Shrink Remaining Values

Try smaller numbers, shorter strings, shallower trees, fewer edges; keep necessary conditions such as boundary distances, orderings, or IDs.

### Step 6 — Explain the Failure Mechanism

Do not merely save a small input. Write:

- **Expected:** what must the program do?
- **Actual:** what did the program do?
- **Minimal conditions:** which elements cannot be dropped while preserving the bug?
- **Cause hypothesis:** which branch, invariant, or condition is wrong?

### Step 7 — Write a Regression Test Before Fixing

A good regression test should:

1. Fail on the buggy version.
2. Pass on the fixed version.
3. Not depend arbitrarily on test order or external services.
4. Test the **specification**, not unnecessary implementation details.

Example:

```python
def test_nhan_ra_trung_lap_khong_ke_nhau():
    assert co_trung_dung([0, 1, 0]) is True


def test_khong_co_trung_lap():
    assert co_trung_dung([0, 1, 2]) is False


def test_trung_lap_ke_nhau():
    assert co_trung_dung([0, 0]) is True
```

In professional environments, `pytest` or equivalent tools manage tests. The example above is illustrative code; the lesson does not claim it was executed on a project.

### Step 8 — Test More Broadly After Fixing

A small counterexample may be only **one** manifestation of a bug. Add equivalence partitions and boundary cases:

- Empty and single-element lists.
- Adjacent duplicates, far-apart duplicates.
- Multiple duplicates, negatives, zeros.
- Large data, sorted and unsorted data.

For concurrency bugs, test additional valid interleavings and cases with one, two, or more contending requests.

## 16. Counterexamples in Formal Verification and Model Checking

In **model checking**, we describe:

- Reachable state set.
- State-transition relation.
- A safety property to satisfy, e.g., “never have two processes holding an exclusive lock simultaneously”.

If the tool finds a path from initial state to a violating state, that path is a **counterexample trace**.

### 16.1. Simple State-Machine Example

Suppose we have:

```text
S0: lock free
S1: process A holds lock
S2: process B holds lock
S3: A and B both hold lock   <-- error state
```

Safety property:

\[
\forall s\in Reachable:\ \neg(AOwns(s)\land BOwns(s)).
\]

A trace leading to \(S3\) refutes this property. To **shrink the trace**, omit irrelevant transitions as long as the trace remains a valid path reaching the violating state.

### 16.2. Shortest Traces in Finite Graphs

If the whole model is a finite graph with equal step costs and we want the **fewest transitions** to an error state, **breadth-first search (BFS)** can find a minimum-edge trace.

This is a case with a **global step-count minimality guarantee** in the defined model. It differs from `ddmin`, which generally only yields counterexamples minimal under chosen reductions.

However, the fewest-step trace is not necessarily the **easiest to understand**: a trace with a few extra events involving only one process may be clearer than a short trace full of complex interactions.

### 16.3. Real Counterexample or Model Limitation?

A counterexample returned by a verifier must also be checked against the **real system**. If the model allows a transition impossible in the real system, the trace can be a **spurious counterexample due to abstraction**.

Conversely, if the model omits critical events, finding no counterexample **does not prove** the real system is completely safe. To use verification results, state model assumptions and implementation correspondence explicitly.

## 17. Shrinking in Performance and Complexity Bugs

Not every bug is a **wrong answer**. A program can be right yet run too slowly or use too much memory.

For example, a duplicate finder with nested loops takes \(O(n^2)\) time. At \(n=10\), results appear almost instantly; at \(n=100{,}000\), runtime can exceed requirements.

### 17.1. “Failing” Must Be Redefined

A performance oracle might state:

> “On fixed test configuration, this input pushes runtime over threshold \(T\).”

Yet this depends on CPU, background load, caches, I/O latency, and external factors. Shrinking based on single-run wall-clock time is very noisy.

Better approaches can include:

- Measuring repeatedly under consistent methodology.
- Tracking structural operation counts, e.g., comparisons.
- Using cost counters in test builds.
- Checking algorithmic complexity analysis.

### 17.2. Small Counterexamples May Not Manifest Performance Bugs

A three-element input can expose a redundant loop branch yet **not be large enough to breach an SLA**. If the oracle is solely “runs longer than 1 second”, shrinking may stop at a large size.

We can separate two goals:

1. **Minimal counterexample for a performance threshold** in a given benchmark environment.
2. **Small example explaining poor algorithmic structure**, such as linear lookup inside a loop causing quadratic comparison growth.

The two outcomes serve different purposes and may not coincide.

## 18. Common Mistakes

| Mistake | Why dangerous | How to avoid |
| --- | --- | --- |
| Shrinking without defining a specification. | Unclear what “still wrong” means. | Write FAIL conditions based on right outputs and postconditions. |
| Checking only “an exception occurred”. | Can turn original bug into syntax or environment error. | Keep same violation kind or suitable error signature. |
| Deleting until input is invalid. | Test no longer represents the problem to solve. | Preserve schemas, types, references, and valid domains. |
| Calling a 1-minimal counterexample globally smallest. | Claims beyond evidence. | State metric and reductions used. |
| Treating `ddmin` chunking like binary search. | Lacks monotonicity to safely discard half. | Test subsets, complements, and finer splits. |
| Reducing values yet losing the bug-inducing property. | Bug vanishes or changes cause. | Re-check oracle after every modification. |
| Running once for flaky bugs. | May wrongly discard a still-failing candidate. | Pin environment and separate PASS/FAIL/UNRESOLVED. |
| Dropping causal events when shrinking concurrent schedules. | Schedule becomes infeasible. | Preserve program order and event dependencies. |
| Using same error code across all layers. | Can accept unrelated new bugs. | Check business invariants and specific error kinds. |
| Fixing just enough to turn one small test green. | Bug may persist on other input classes. | Add boundary, property, and regression tests. |
| Using sensitive production data directly in bug reports. | Risks leaking user data. | Synthesize data, anonymize properly, restrict access. |
| Claiming tests ran when only writing code. | Misrepresents evidence level. | Distinguish illustrative code, executed tests, and real measurements. |

## 19. Practice Exercises with Hints

### Exercise 1 — Shrinking a Duplicate-Detection Bug

Given:

```text
[15, 2, 7, 11, 2, 9, 4]
```

Suppose a function checks only adjacent elements, while the specification requires finding duplicates at any two positions.

1. Find a three-element counterexample by deletion.
2. Replace values with small numbers while keeping equality relations.
3. Prove why two elements cannot expose **this exact bug**.

**Hint:** keep two 2s and one different number between them, e.g., `[2,7,2]`; normalize to `[0,1,0]`. With two elements, any duplicate pair must be adjacent, so the buggy function cannot miss it.

### Exercise 2 — Off-by-One in Binary Search

Consider the buggy function:

```python
def tim_nhi_phan_sai(a: list[int], x: int) -> int | None:
    left = 0
    right = len(a) - 1

    while left < right:
        mid = (left + right) // 2
        if a[mid] == x:
            return mid
        if a[mid] < x:
            left = mid + 1
        else:
            right = mid - 1
    return None
```

**Requirement:** the function must find `x` in a sorted array, or return `None` if absent.

Start with `[2,5,9,12]` and target 12. Then shrink the input.

**Hint:** `([12], 12)` is a tiny counterexample. The function skips the remaining element when `left == right`, because `while left < right` is wrong. A simple fix is `while left <= right` with **inclusive** right bound; or switch to **half-open** `[left,right)` with matching condition and updates. Never mix two boundary conventions.

### Exercise 3 — JSON Input with Required Fields

An API computes cart total. Input has fields:

```json
{
  "user_id": "u1",
  "items": [
    {"product_id": "p1", "qty": 1, "price": 20},
    {"product_id": "p2", "qty": 2, "price": 15}
  ],
  "note": "Urgent order"
}
```

Suppose the bug is that the program **ignores quantity `qty` and adds each unit price only once**.

1. Which field can be tried for removal first?
2. Which line item should be kept to keep exposing the bug?
3. What does a small valid counterexample look like?

**Hint:** `note` and unrelated line items can be dropped; keep an item with `qty>1`. For example, a cart with `items=[{"product_id":"p2","qty":2,"price":15}]`, plus `user_id` if required by schema. Right value is 30, while buggy implementation returns 15.

### Exercise 4 — Graphs and Multi-Edge Paths

A buggy algorithm checks only direct edge `s → t`, whereas the requirement is finding **any path** from `s` to `t`.

1. Build the smallest graph showing an intermediate vertex is needed.
2. Write an oracle using BFS or DFS as reference.
3. Which edge deletions make the bug disappear?

**Hint:** three vertices `s,m,t` and two edges `s→m`, `m→t`. Dropping either edge removes all paths; adding edge `s→t` lets the buggy algorithm pass by coincidence.

### Exercise 5 — Concurrent Borrowing Bug

Initially 10 users and 5 book codes, each with multiple copies. The system occasionally creates two loans for a single remaining copy.

Propose shrinking units:

- User count.
- Book code count.
- Initial available copy count.
- Request count.
- Interleaved event count.

**Hint:** a clear explanatory counterexample needs only **one book, one copy, two users, two requests**, and a schedule showing both reading stock equal to 1 before writing. Check **successful loan count**, not only final stock value.

### Exercise 6 — Meaningful Counterexample for Performance Requirements

An algorithm takes \(O(n^2)\) comparisons and must finish within 100 ms on a specific setup.

1. Why not rely on a single timing measurement when shrinking?
2. Which metric depends less on environment than wall-clock time?
3. Why can a 2-element input explain the bug structure yet not exceed 100 ms?

**Hint:** measure repeatedly and track **comparison counts**. A counterexample for “latency exceeds threshold” differs from a small example explaining “algorithm performs quadratically many comparisons”.

### Exercise 7 — Local vs. Global Minimum

Suppose an oracle returns FAIL for `[A,B,C]` and `[A]`, yet PASS for all three **single-element** deletions from `[A,B,C]`.

1. Is `[A,B,C]` 1-minimal under single-element deletion?
2. Is it the global smallest counterexample?
3. How should the shrinking strategy change?

**Answer:** (1) Yes. (2) No, because `[A]` also FAILS and is smaller. (3) Try deleting multiple elements simultaneously, testing group subsets, or using other transformations; do not stop at single-element deletion trials.

## 20. Practical Checklist

Before publishing a shrunk counterexample, check:

1. **Specification:** Have I stated clearly the right behavior for valid inputs?
2. **Input domain:** Is the current example still valid per requirements?
3. **Oracle:** Am I checking the **same violation type** or just an arbitrary error?
4. **Reproducibility:** Can I replay it with the exact data and state needed?
5. **Smallness metric:** Am I minimizing element count, depth, event count, or value magnitude?
6. **Structure preservation:** Did I keep schemas, types, required ordering, and causal relations?
7. **Minimality level:** Did I prove minimality only under deletion, or truly another guarantee?
8. **Stability:** If tests involve randomness, do I have proper `UNRESOLVED` handling and repeated checks?
9. **Cause:** Does the counterexample explain which branch/condition/invariant is wrong?
10. **Regression:** Have I saved the test case to catch if the bug returns?
11. **Conclusion scope:** Did I distinguish testing a few cases from proving correctness for all cases?
12. **Privacy:** Does bug-report data avoid exposing sensitive info or production data?

## 21. Summary

A **counterexample** is a valid input refuting a claim that a program is always right. **Counterexample shrinking** is the process of finding a simpler input preserving the exact buggy behavior, turning complex symptoms into an observable, explainable cause.

Core principles:

- **Start from the specification** and a clear oracle; never treat all exceptions as the same bug.
- **Preserve FAIL and validity** across every deletion, simplification, or structured transformation.
- **Distinguish local from global minimality**; `ddmin` typically targets 1-minimality under defined reductions, without promising an absolute optimum.
- **Control environment and state** when bugs depend on randomness, networks, databases, or concurrent schedules.
- **Turn small counterexamples into regression tests**, then broaden checks after fixing rather than merely making one test turn green.

In computer science thinking, counterexamples are a powerful tool for refuting **“right for all inputs”** claims. A small, clear, reproducible example often delivers more insight than a thousand-line error log. When facing a hard bug, ask: **“What is definitely wrong per specification? Which parts of the input are unnecessary to expose it? And after stripping all of those away, what failing mechanism remains?”**
