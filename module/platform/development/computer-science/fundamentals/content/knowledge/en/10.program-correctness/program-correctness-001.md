# Correctness Against Specification and the Difference Between Correct and Plausible

A search function receives the array `[2, 2, 5]`, searches for the number `2`, and returns index `1`. This result **looks plausible** because `a[1] == 2`. However, if the requirement is “return the **first occurrence**”, the answer must be `0`. The program encounters no runtime errors, the data type is right, and the result looks relevant, yet it is still **incorrect against the specification**.

This is the boundary to distinguish when studying computer science: **correctness is not determined by the feeling that a result looks fine, but by whether program behavior satisfies a precisely stated requirement**. Many serious software bugs stem from a handling branch that is “plausible” on common examples but fails boundary conditions, duplicate cases, empty data, or concurrently changing state.

This lesson belongs to the **Program Correctness** chapter in the **COMPUTER_SCIENCE_FUNDAMENTALS** course. Its content lays the foundation for computational thinking, information representation, logic, specification, algorithms, data structures, and complexity; at the same time, it connects concepts to operating systems, networks, databases, and practical problems.

## 1. Learning Objectives

After this lesson, you can:

1. Explain what **correct against specification** means and why a plausible-looking result is not enough.
2. Distinguish **requirement**, **specification**, **implementation**, **test evidence**, and **proof**.
3. Write preconditions, postconditions, and error-handling rules for a small function.
4. Find a **counterexample** to refute a claim that something is “correct for all valid inputs”.
5. Distinguish **partial correctness**, **total correctness**, **termination**, and performance requirements.
6. Use loop invariants, inductive reasoning, and property-based testing to verify algorithms.
7. Recognize mistakes caused by implicit assumptions, floating-point comparisons, data mutation, business constraints, and concurrency.
8. Know how to choose appropriate evidence: unit/integration tests, static analysis, contract checking, or formal proof.

## 2. Correctness Is a Relation Between Program and Specification

### 2.1. Three Components to Distinguish

- **Requirement**: what the user or system needs, usually expressed in natural language. Example: “Find a user's record in a short time”.
- **Specification**: a more precise description of **valid inputs**, **correct outputs/state transitions**, **errors**, and related conditions. Example: “Given a list of records, return the smallest index whose `user_id` equals the requested key; if absent, return `-1`; do not modify the list”.
- **Implementation**: what the algorithm and program actually do.

A program can be **correct according to a specification yet still fail to meet the real need** if the specification was written incorrectly or incompletely. Therefore, we need two complementary lines of checking:

| Question | Focus |
|---|---|
| Did we specify the **right thing to build**? | Validating requirements, needs, and usage context (*validation*) |
| Did we build it **right according to the specification**? | Verifying implementation, correctness, and commitments (*verification*) |

In practice, the two terms may be used with different nuances across standards and organizations, but distinguishing between **right target** and **meeting the contract** is always useful.

### 2.2. Correct for Which Inputs?

Suppose \(D\) is the set of values the program can accept, \(P(x)\) is the valid-input condition, \(C\) is the program, and \(Q(x,y)\) is the correctness relation between input \(x\) and result \(y\).

For a pure computational program, a typical correctness commitment is:

\[
\forall x\in D,\quad
P(x)\Rightarrow\bigl(C(x)\text{ terminates and }Q(x,C(x))\bigr).
\]

This is a **total correctness** commitment for all valid inputs in the execution model under consideration. If we only require “if it terminates, then the result is correct”, that is **partial correctness**, which is weaker.

Note two limitations:

1. **The valid domain must be clear:** “a correct binary search function” does not mean the function is correct on an arbitrary array; it usually requires the precondition that the array is **sorted**.
2. **The relation \(Q\) must be complete:** “returns an integer” only checks the shape of the result, not that it is the problem's answer.

### 2.3. Specifications for Mutable State

Not every program only takes inputs and returns a value. A bank transaction, a scheduler, or a file operation also changes state.

We can describe it as:

\[
(x,s_{\text{before}})\longrightarrow(y,s_{\text{after}}),
\]

where \(x\) is the request, \(s\) is the system state, and \(y\) is the response.

Correctness must consider **both the result and side effects**. For example, transferring 100 units from A to B must satisfy balance rules and conserve total money within the transaction scope, not merely return a “success” message.

A function that returns the right sum while silently deleting the input data is still wrong if the specification requires leaving the data unchanged.

## 3. Why “Looks Plausible” Is Not Enough

### 3.1. Right Type of Result, Wrong Meaning

Consider the requirement: “Find the **first** position of `x` in an integer array; if absent, return `-1`”.

The following snippet looks natural:

~~~python
def tim_vi_tri_bat_ky(a: list[int], x: int) -> int:
    result = -1
    for i, value in enumerate(a):
        if value == x:
            result = i
    return result
~~~

Tested on `[4, 1, 7]` with `x=1`, the program returns `1` and **looks right**. However, with `[2, 2, 5]` and `x=2`, the program returns `1` instead of `0`: it takes the **last** occurrence, not the first.

The problem lies not in syntax, but in **program behavior differing from the specification**. A simple fix:

~~~python
def tim_vi_tri_dau_tien(a: list[int], x: int) -> int:
    for i, value in enumerate(a):
        if value == x:
            return i
    return -1


assert tim_vi_tri_dau_tien([2, 2, 5], 2) == 0
assert tim_vi_tri_dau_tien([], 2) == -1
assert tim_vi_tri_dau_tien([4, 1, 7], 1) == 1
~~~

The `return` statement immediately upon finding a match ensures larger indices are not examined further. Yet to conclude correctness for **all valid finite arrays**, we still need to explain why the first index is chosen and why the algorithm terminates; we will do that later.

### 3.2. Correct Results on Some Examples Do Not Prove General Correctness

A programmer can run 1,000 datasets and observe no errors. This provides **empirical evidence**, but does not mean:

\[
\forall x\in I,\quad Correct(x).
\]

Finding just **one valid input** on which the program fails is enough to refute a universal statement. In the example above, an array containing two occurrences of the target is a counterexample.

Note problems with **multiple valid answers**: sometimes a result cannot be compared directly against a fixed constant. For example, finding a shortest path may have multiple paths of the same length; an algorithm returning a different path from the reference example is still correct if it satisfies the postcondition.

### 3.3. Syntactic or Superficial Validity Does Not Replace Correct Content

A program can:

- Compile successfully.
- Throw no exceptions on tested cases.
- Follow code formatting rules.
- Return data of the right type.
- Run fast.
- Pass a test suite that lacks edge cases.

All of these **have their own value**, but are not sufficient to prove that behavior meets the specification. Conversely, a program can be **correct in result** yet too slow or consume too much memory to meet operational requirements. If performance is part of the specification, it must also be checked.

## 4. From Natural Language Sentences to a Verifiable Contract

A good specification does not merely list a function name, data types, and examples. It needs to answer:

| Component | Question | First-occurrence search example |
|---|---|---|
| Input | What values are accepted? | Finite sequence of integers and integer target |
| Validity condition | What must the data satisfy? | May be empty, contain duplicates, need not be sorted |
| Output | What form is returned? | Non-negative index or `-1` |
| Postcondition | What makes the result right? | Smallest index whose value equals target |
| Special cases | What if there is no result? | Return `-1` |
| Side effects | May data be mutated? | Do not modify the list |
| Errors | How are invalid inputs handled? | Data type error per API contract |
| Resources | Are there limits? | E.g., at most `n` comparisons; constant auxiliary memory |

We can state a concrete postcondition for result \(y\), array \(a\), and target \(x\):

\[
y=-1 \iff \forall i\in\{0,\ldots,n-1\},\, a_i\ne x,
\]

or if \(0\le y<n\):

\[
a_y=x\ \land\ 
\forall j<y,\ a_j\ne x.
\]

These formulas **distinguish** answer `0` from answer `1` on array `[2,2,5]`. The simple proposition “`a[y] == x`” cannot do that.

### 4.1. Preconditions and Postconditions

A **precondition** is a condition guaranteed before a call is executed under the contract; a **postcondition** is a condition the implementation must guarantee if the precondition is met and execution terminates under the applicable model.

Example with integer division with remainder:

~~~text
DIVMOD(a, b)

REQUIRES:
    a is a non-negative integer
    b is a positive integer

ENSURES:
    returns integers (q, r) such that:
        a = b*q + r
        0 <= r < b

SIDE EFFECTS:
    does not modify a, b
~~~

Saying only “returns quotient and remainder” lacks a crucial constraint to rule out wrong pairs. With `a=17`, `b=5`, the result `(2,7)` satisfies `17=5*2+7` but **violates** `0<=r<5`. The right result under this contract is `(3,2)`.

### 4.2. State Assumptions Explicitly Instead of Adding Them Silently

For example, binary search requires a sorted array. If a user supplies an unsorted array, there are three different designs:

1. **Explicit precondition:** the core function is allowed to assume the array is sorted; the caller is responsible.
2. **Validate and reject:** the function checks the array and reports an error if out of order.
3. **Transform input:** the function sorts or creates a sorted copy itself, but must change the specification regarding **index meaning**, stability, memory, and cost.

These three options must not be treated as equivalent. If the result is a position **in the original array**, sorting internally destroys index meaning unless an inverse mapping is kept.

### 4.3. There Is No Single Specification for Every Context

For the same search problem, “return **any position**”, “return the **first** position”, or “return **all positions**” are all valid specifications from a design standpoint. Correctness only has meaning **after choosing a concrete contract**. To solve a real need, the contract must reflect the intent of users and stakeholders, not arbitrary choices made for coding convenience.

## 5. Partial Correctness, Total Correctness, and Termination Conditions

A program may return the right answer **if it halts**, yet never halt on certain inputs. In that case, under a contract requiring completion, the program has not achieved total correctness.

### 5.1. Hoare Triples

One way to describe reasoning about programs is the **Hoare triple**:

\[
\{P\}\ C\ \{Q\}.
\]

- \(P\): precondition.
- \(C\): program or statement block.
- \(Q\): postcondition.

Under the standard interpretation in Hoare logic, this triple typically expresses **partial correctness**: if the pre-state satisfies \(P\) and program \(C\) terminates normally, then the post-state satisfies \(Q\).

To achieve **total correctness**, one must additionally prove that \(C\) **terminates** on all states satisfying \(P\), or explicitly specify what kinds of termination/errors are accepted.

### 5.2. Example of a Non-Terminating Loop

~~~python
def dua_ve_khong(n: int) -> int:
    while n != 0:
        n -= 1
    return n
~~~

If `n=3`, the function returns `0`. However, with `n=-1` in an unbounded integer model, the sequence of values is `-1, -2, -3, ...` and never reaches 0.

The statement “**if the function terminates, the result is 0**” may hold, whereas “**the function returns 0 for every integer**” is false.

Two fixes must start from the specification:

- If valid inputs are only **non-negative** integers, declare/validate that condition and prove `n` decreases to 0.
- If all integers are valid, clarify the desired behavior for negative numbers and fix the algorithm, such as incrementing negative numbers toward 0.

**Do not silently alter the problem by rejecting data that the original specification allowed.** Validity conditions must be confirmed as part of the contract.

### 5.3. A Fast Program Can Still Be Wrong

The function:

~~~python
def tim_kiem_rat_nhanh(a: list[int], x: int) -> int:
    return 0
~~~

always terminates in one step and uses constant memory, yet is wrong for almost all inputs. **Low complexity does not prove correctness**. Conversely, a correct linear search function might fail performance goals if the specification demands strict latency on massive databases.

Correctness of **output values**, **system state**, **termination conditions**, and meeting **resource limits** are separate commitments to be examined individually and then combined as required.

## 6. Proving Correctness of the First-Position Search Algorithm

To see the difference between “running a few examples that look right” and “having an argument valid over the entire domain”, let us prove the linear search algorithm from Section 3.

### 6.1. Loop Invariant

The **loop invariant** right before examining position \(i\) is:

\[
I(i):\quad
0\le i\le n
\quad\land\quad
\forall j\in\{0,\ldots,i-1\},\ a_j\ne x.
\]

In words: “Across the entire portion of the array scanned **before \(i\)**, no element equals \(x\).”

**Initialization:** Before the first iteration, \(i=0\); no position has been examined yet, so the condition on elements before \(i\) holds.

**Maintenance:** If \(a_i=x\), the algorithm returns immediately. If not, we also know \(a_i\ne x\); therefore, before examining \(i+1\), all elements at positions smaller than \(i+1\) differ from \(x\).

**Termination via found branch:** If it returns \(i\), we have \(a_i=x\) and the invariant says no element before \(i\) equals \(x\). Thus \(i\) is the **first position**.

**Termination at end of array:** If all indices \(0\) through \(n-1\) have been scanned without a match, the invariant tells us \(x\) is absent from the array; returning \(-1\) is right.

### 6.2. Proving Termination

When written as a `while` loop, we can define a decreasing quantity:

\[
V=n-i.
\]

While the loop continues, \(i<n\), so \(V\) is a positive integer. After an iteration that does not return, \(i\) increases by 1, so \(V\) decreases by 1. No infinite strictly decreasing sequence of non-negative integers exists. The algorithm therefore terminates after at most \(n\) element checks.

Combining **invariant + postcondition + termination**, we have an argument for total correctness over the domain of finite arrays assuming element access and comparison terminate.

### 6.3. A Binary Search Example: When Is It Correct?

Given an integer array **sorted in non-decreasing order**, the function to find the first position equal to \(x\):

~~~python
def lower_bound_first(a: list[int], x: int) -> int:
    # Precondition: a is sorted in non-decreasing order.
    left, right = 0, len(a)

    while left < right:
        mid = (left + right) // 2
        if a[mid] < x:
            left = mid + 1
        else:
            right = mid

    if left < len(a) and a[left] == x:
        return left
    return -1
~~~

**Invariant for finding lower bound:** every position smaller than `left` holds a value smaller than `x`; every position from `right` to the end of the array has a value not smaller than `x`. The lower-bound position remains between the two boundaries.

**Decreasing quantity:** `right-left` is non-negative and strictly decreases while looping, because `mid` lies in `[left,right)`; the left branch sets `left=mid+1`, and the right branch sets `right=mid`.

**Postcondition:** when `left==right`, that is the first position with an element not smaller than `x`, or position `n`. If that position actually holds `x`, return it; if `x` is absent, return `-1`.

This approach has core time `O(log(n+1))`, but **correctness depends on the sorted precondition**. On array `[2, 1]` with `x=2`, the algorithm may return `-1` even though 2 exists. Thus it cannot be proven correct on arbitrary unsorted arrays.

## 7. Second Example: Correct Sorting Is Not Just “Looking Ordered”

The specification of a sort function does not merely require non-decreasing output. Given input array \(a\), result \(b\) must satisfy **at least two independent properties**:

1. **Order:** \(b_i\le b_{i+1}\) for all valid adjacent positions.
2. **Multiset preservation:** For every value \(v\), the number of times \(v\) appears in \(b\) equals the number of times \(v\) appears in \(a\).

In addition, **stability** (elements with equal keys preserve relative order), not modifying the input, or meeting memory limits may be required.

### 7.1. An “Algorithm” Returning an Increasing Array That Is Wrong

~~~python
def sap_xep_gia(a: list[int]) -> list[int]:
    return list(range(len(a)))
~~~

For `a=[8,3,5]`, the function returns `[0,1,2]`, which at a glance **looks sorted**, yet does not preserve the original values. It only satisfies the order property; it fails multiset preservation.

A subtler example:

~~~python
def sap_xep_mat_trung(a: list[int]) -> list[int]:
    return sorted(set(a))


print(sap_xep_mat_trung([3, 1, 3]))  # [1, 3]
~~~

The result is increasing, but **loses one 3**. If the business logic needs distinct values, the function may fit; if it requires sorting **a list while preserving occurrence counts**, the function is wrong.

### 7.2. Properties to Verify a Sort

One way to write a check, for comparable integer data:

~~~python
from collections import Counter


def ket_qua_sap_xep_hop_le(a: list[int], b: list[int]) -> bool:
    sorted_ok = all(b[i] <= b[i + 1] for i in range(len(b) - 1))
    same_multiset = Counter(a) == Counter(b)
    return sorted_ok and same_multiset


assert ket_qua_sap_xep_hop_le([3, 1, 3], [1, 3, 3])
assert not ket_qua_sap_xep_hop_le([3, 1, 3], [1, 3])
assert not ket_qua_sap_xep_hop_le([3, 1, 3], [1, 3, 4])
~~~

This is a **property checker** for the stated data type and specification, not a proof that any sorting algorithm is correct. Nor does it check stability, input mutation, or handling of incomparable objects.

### 7.3. A Specification Missing One Property Can Legalize a Bug

If documentation only says “return an ascending sequence”, a function returning `[0,1,2]` can satisfy the **loosely written text** while failing the user's intent. Thus we must check both **specification correctness against real needs** and program correctness against written conditions.

Specifications often omit critical words such as “first”, “preserve”, “unique”, “for all”, “at most”, “stable”, or “even when input is empty”. Those words can completely change the pass/fail check.

## 8. Counterexamples: The Fastest Tool to Refute Universal Correctness

A statement such as:

\[
\forall x\in I,\quad Correct(C,x)
\]

is false if we find **one** \(x\in I\) for which `Correct(C,x)` fails. This input is called a **counterexample**.

### 8.1. Where to Pick Counterexamples From?

Do not test only favorable data. Exploit properties that are frequently overlooked:

| Input group | Example | Commonly exposed bug |
|---|---|---|
| Empty | `[]` | Invalid index access, forgetting empty output |
| Single element | `[7]` | Wrong boundary condition or initialization |
| Duplicates | `[2,2,5]` | Confusing first/last, undercounting |
| No answer | Find `9` in `[1,4]` | Returning invalid default index |
| Negative/zero values | `[-3,0,5]` | Implicit assumption of positive numbers |
| Large numeric bounds | Values near integer type limits | Overflow or wrong comparison |
| Special ordering | Increasing, decreasing, all-equal arrays | Ordering assumption, non-advancing loop |
| Multiple valid solutions | Two equal shortest paths | Test suite accepting only one answer |
| Concurrently modified data | Record altered between check and write | Race condition, lost update |
| Special values | `NaN`, `NULL`, different time zones | Comparison with unexpected semantics |

A counterexample **must belong to the domain covered by the commitment**. If the specification requires a sorted array, supplying an unsorted array only shows that the data violates the precondition; it does not refute algorithm correctness on the valid domain. However, it may refute **a different commitment** if the API also promised to handle out-of-order data itself.

### 8.2. Shrinking a Counterexample

Suppose testing discovers a bug on a 10,000-element array where the target appears multiple times. We can gradually shrink it to `[2,2]`, target `2`; the buggy function returns `1` instead of `0`.

A small counterexample typically:

- Is easy to read and verify by hand.
- Clarifies the violated assumption.
- Helps create a **regression test**.
- Isolates the algorithmic bug from irrelevant data details.

**Do not dismiss a counterexample as “rare”.** If that case belongs to the input domain and breaks the commitment, the algorithm is not totally correct on that domain. If a system has statistical requirements, probability of occurrence may influence fix priority, but does not turn a wrong result into a right one.

## 9. Testing Must Be Based on Specifications, Not Intuition

Testing provides **evidence** that a program behaves rightly on examined cases. To be valuable, every test case must have a **test oracle** stating which results are acceptable.

Example:

~~~python
result = tim_vi_tri_dau_tien([2, 2, 5], 2)

# Weak check: right type and points to a matching element.
assert isinstance(result, int)
assert result >= 0
assert [2, 2, 5][result] == 2

# Check against "first" specification: stronger and catches discrepancy.
assert result == 0
~~~

The first three checks all accept `1`, despite violating the “first” requirement. A test suite can **pass all written cases and still let bugs slip through** when checks are too weak.

### 9.1. Example-Based Tests and Property-Based Testing

- **Example-based tests**: pick specific inputs and check specific expected outputs or output conditions.
- **Property-based testing**: generate many valid inputs and check **a general relation** that must hold for all results.
- **Regression testing**: retain cases that exposed bugs to prevent bugs from recurring after fixing or extending code.

Property example for first-occurrence search:

~~~python
def dung_dac_ta_tim_dau_tien(a: list[int], x: int, y: int) -> bool:
    if y == -1:
        return all(value != x for value in a)
    return (
        0 <= y < len(a)
        and a[y] == x
        and all(value != x for value in a[:y])
    )


def kiem_thu_mot_mau(a: list[int], x: int) -> None:
    ban_dau = a.copy()
    y = tim_vi_tri_dau_tien(a, x)
    assert dung_dac_ta_tim_dau_tien(a, x, y)
    assert a == ban_dau


kiem_thu_mot_mau([], 1)
kiem_thu_mot_mau([2, 2, 5], 2)
kiem_thu_mot_mau([-1, 0, 3], 9)
~~~

Here, the **property checker** is also code that could contain bugs. To increase confidence, express the property independently of the tested algorithm and test edge cases within the checker itself.

### 9.2. Metamorphic Testing When Exact Answers Are Hard to Know

For complex computations, it is sometimes not easy to know the exact right result for a large input immediately. One can use **metamorphic relations** across multiple runs.

For example, for a list frequency-counting function:

- Permuting input order **must not** change the occurrence count of each value.
- Appending an element `x` must increase the count of `x` by exactly 1 while leaving other values unchanged.
- Frequencies of all keys sum to the length of the input list.

For a shortest-path algorithm on an unweighted graph, when **adding an edge**, the shortest-path length between two already-connected vertices **cannot increase**, provided graph representation and edge semantics remain unchanged.

Metamorphic relations are very useful when large reference answer sets are unavailable, yet **do not by themselves prove the entire implementation correct**: two wrong results can still accidentally satisfy a relation.

### 9.3. Equivalence Partitioning and Boundary Values

If a function's valid input is a count from 1 to 100, partitions to consider include: valid middle, exact lower bound, exact upper bound, just outside bounds, wrong type, and missing value. For arrays, add partitions: empty, single element, duplicates, unsorted, multiple answers.

**Changing one boundary condition can change the right answer:** `n < 10` and `n <= 10` differ right at `n=10`. Therefore, using cases close to boundaries is often more effective than picking only typical values.

### 9.4. Unit, Integration, and End-to-End Testing

A function can be right in isolation yet wrong when wired into a system:

| Testing level | Example question |
|---|---|
| Unit | Does the search function return the right index per specification? |
| Integration | Is data from the API decoded into the right type and order? |
| End-to-end | Does the user receive the right record, right access permissions, and right state? |
| Non-functional properties | Does the system meet required latency, integrity, and memory bounds? |
| Load and fault testing | Under timeouts, network loss, or contention, is the contract broken? |

Good testing must cover multiple layers because bugs may lie in **communication assumptions between components**, not only inside core algorithms.

## 10. Static Analysis, Proofs, and Limits of Evidence

### 10.1. Different Types of Evidence Answer Different Questions

| Method | What does it show? | Limits to understand |
|---|---|---|
| Running examples and comparing outputs | Program is right on tested cases per check | Does not cover all inputs |
| Property-based testing, fuzzing | Explores diverse data and counterexamples | Can miss cases; depends on generator and oracle |
| Integration testing | Components collaborate rightly in executed scenarios | Test environment may differ from production |
| Static analysis, type checking | Detects certain bug classes without running | Does not fully prove all behaviors |
| Invariants, induction, Hoare triples | Explains why a property holds for a whole input class in the model | Requires accurate assumptions and reasoning |
| Model checking | Explores finite or symbolically represented states and finds counterexamples | Correctness guaranteed only within modeled scope |
| Formal proof | Proves formalized properties from axioms and rules | Does not automatically guarantee specification matches intent |

**No method replaces specifying the right problem.** A program proven to satisfy a contract missing a security condition can still violate real security requirements.

### 10.2. Reading a Proof Requires Checking Assumptions

A binary search proof might use the sentence:

> Because the array is sorted, if `a[mid] < x`, then all positions to the left are also smaller than `x`.

This reasoning is **right when the sorted precondition is guaranteed**. It does not hold for an arbitrary array. A proof does not “work magic”; it applies logical rules to stated assumptions.

When reading or writing a proof, ask yourself:

1. What is the **data model**? Mathematical integers or fixed-width integers that can overflow?
2. Who guarantees the **precondition**?
3. Do **helper calls** terminate and obey their contracts?
4. Is the **environment** stable during computation?
5. Is the proven property **partial correctness** or does it include termination?
6. Are **exceptions**, invalid values, and side effects accounted for as required?

### 10.3. When Specifications Cannot Be Decided Automatically

For arbitrary programs, there exists no general tool that always correctly decides whether a program halts on every input—this is the content of the **halting problem**. Therefore, practical program verification usually chooses **specific scopes, data types, program structures, and properties** that are analyzable.

One should not conclude from this limit that “no algorithm can be proven correct”. Many concrete algorithms have clear enough invariants, induction, decreasing quantities, or structural proofs to reach rigorous conclusions within their defined domains.

## 11. Business Example: Monetary Results That Look Plausible Yet Violate Rounding Rules

A discount calculation service might return a number very close to user expectations, yet right/wrong depends on **the prescribed formula and rounding rule**.

Suppose an illustrative specification states:

- `subtotal_vnd` is a non-negative integer (in VND).
- `discount_percent` is an integer from 0 to 100.
- Discount amount equals the integer floor of `subtotal_vnd * discount_percent / 100`.
- Payable amount equals subtotal minus discount amount; no side effects.

Written mathematically:

\[
D=\left\lfloor\frac{S p}{100}\right\rfloor,
\qquad T=S-D,
\]

where \(S\) is the subtotal before discount and \(p\) is the discount percentage.

~~~python
def tong_tien_sau_giam(subtotal_vnd: int, discount_percent: int) -> int:
    if type(subtotal_vnd) is not int or subtotal_vnd < 0:
        raise ValueError("subtotal_vnd must be a non-negative integer")
    if type(discount_percent) is not int or not 0 <= discount_percent <= 100:
        raise ValueError("discount_percent must be an integer from 0 to 100")

    discount_vnd = subtotal_vnd * discount_percent // 100
    return subtotal_vnd - discount_vnd


assert tong_tien_sau_giam(105, 10) == 95
assert tong_tien_sau_giam(100, 0) == 100
assert tong_tien_sau_giam(100, 100) == 0
~~~

Another implementation:

~~~python
def tinh_kieu_khac(subtotal_vnd: int, discount_percent: int) -> int:
    return subtotal_vnd * (100 - discount_percent) // 100


print(tinh_kieu_khac(105, 10))  # 94
~~~

The second function **looks plausible**, since it takes 90% of 105, yet under the chosen contract it is wrong: it must **round the discount amount first**, not round the post-discount total directly.

**Lesson:** “94 or 95 are both close” is unacceptable when business results require **exactness to the currency unit** and the rounding rule has been defined. If the business chooses another rule, the specification and test cases change; correctness cannot be judged without knowing the rule.

### 11.1. Why Pay Attention to Number Representation?

For monetary calculations requiring exactness in the smallest unit, integers or decimal types with explicit rounding rules are usually more suitable than arbitrary binary floating-point numbers. For example, `0.1+0.2 == 0.3` can be `False` in binary64 due to representation error.

A test suite using `==` on results of approximate floating-point arithmetic can **falsely reject** sufficiently accurate results, yet replacing every comparison with a tolerance can also **falsely accept** business discrepancies. Choose comparison rules according to the domain, units, precision goals, and error bounds in the specification.

### 11.2. When Conditions Are Right in Code Yet Wrong in the System

In a real sales system, prices may be fetched from a database. If a billing API relies on a `unit_price` field sent by the browser without verifying against an authoritative price source, the multiplication can be **mathematically right** yet **wrong in business logic and security**.

Therefore, correctness must examine **whether input data is trustworthy** and **which source is responsible for validation**, not merely arithmetic on received values.

## 12. When Programs Interact with Systems: Right Output Is Not Enough

In operating systems, networks, and databases, the same call can be affected by external state, connection errors, access permissions, and concurrent execution of multiple tasks. Thus, specifications must clarify **under what circumstances it is right, what is observed, and to what extent it is guaranteed**.

### 12.1. Databases: Check-Then-Write Is Not Always Right

Suppose an inventory table has `stock=1`. Two purchase requests arrive closely together:

~~~text
Request A                 Request B
----------------------    ----------------------
Read stock = 1            Read stock = 1
Check "stock >= 1"        Check "stock >= 1"
Approve sale              Approve sale
Write stock = 0           Write stock = 0
Report success            Report success
~~~

Each flow individually may *look plausible*: check availability then sell. Yet after two successful transactions, the system sold **two units** when only one existed. If the business rule is “never oversell inventory”, the system is **wrong regarding integrity**.

One way to express the condition at the update site is a conditional operation, conceptually in SQL:

~~~sql
UPDATE inventory
SET stock = stock - 1
WHERE product_id = :product_id
  AND stock >= 1;
~~~

The application must check the **number of updated rows** within an appropriate transaction. If zero rows are updated, it must not report a successful purchase. A complete design must also account for database constraints, order creation, rollback, isolation levels, and retry rules. The sample statement above **does not automatically solve all transaction issues**.

A **business invariant** might be:

\[
stock\ge0
\]

and for each successfully confirmed order, the corresponding inventory change must be recorded **exactly once** per contract.

A function computing remaining stock accurately in arithmetic can still cause system-wide errors if read–write operations are not executed with necessary atomicity.

### 12.2. Networks: Reporting Success Does Not Mean Executing Exactly Once

Suppose a service receives a “create payment” request. The server processes it successfully, but the response packet is lost. The client times out waiting and resends the request.

If the server executes the request a second time, the user may be charged with **two transactions**. From the perspective of code handling a single request, each execution may be valid; from the **business specification** perspective, creating the payment twice is wrong.

One design commonly uses an **idempotency key** sent by the client, with rules:

- The same key and same request payload execute the corresponding business effect only according to defined policy.
- The processed result is stored or retrieved to return consistently on retries.
- Keys need clear scope, expiration, mismatch-payload handling, error rules, and storage consistency.

**Do not conclude you have “exactly-once” processing merely because you added a parameter named `idempotency_key`.** That is an end-to-end property requiring proper storage and concurrency control mechanisms.

### 12.3. Operating Systems: Right Result Yet Resource Leaks

A file-read operation might return accurate content yet fail to close the file or release a lock in certain error branches. If the specification includes “no resource leaks” or “release resources on failure”, the program is still wrong.

A resource-management construct in Python:

~~~python
def doc_noi_dung(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()
~~~

The `with` block ensures the file is closed upon leaving scope in many cases, including when exceptions arise during reading. Still, the function's correctness depends on external conditions: permissions, file existence, UTF-8 decodability, sufficient resources, and data size contracts.

**An algorithmic-level proof does not rule out environmental failures.** It must state assumptions or specify error-handling paths.

### 12.4. Access Control Also Belongs to Correctness

An API that returns the exact information a user requested, yet returns it to the **wrong person** due to missing authorization checks, is wrong if the specification includes security. Correctness is not simply “returned data matches the record with the sent ID”; it also includes whether **the caller has permission to view that record**.

A precondition or check rule can be:

\[
Authorized(user,resource,action).
\]

If this condition is not met, the right result is typically an appropriate denial branch, not proceeding to compute and return confidential content.

## 13. Plausible When Run, Yet Wrong When Input or Environment Changes

### 13.1. Meaning Cannot Be Inferred from Variable Names or Sample Examples

A function named `is_valid` must not be assumed to have “validated all conditions”. It might only check a few fields. A database table with column `status="PAID"` does not by itself prove all payment side effects have completed.

We must rely on a **verifiable contract**:

- From which source is the value chosen?
- What are the type, domain, and observation point?
- Which state changes accompany a successful result?
- Given missing or inconsistent data, what does the system return?
- Which parts are guaranteed by other components?

### 13.2. Inputs Outside Assumptions

An averaging algorithm:

~~~python
def trung_binh(scores: list[float]) -> float:
    return sum(scores) / len(scores)
~~~

returns rightly for many non-empty lists. However, on `[]`, it raises a division-by-zero error. Is this a bug?

- **If the specification allows empty lists** and requires returning `None`, this is a bug.
- **If the specification requires non-empty lists** and the caller must guarantee that, then empty is outside the valid domain; one must check what the contract says about precondition violations.
- **If a public API promises to reject empty inputs with a clear error**, raising an unhandled exception may fail interface requirements.

There is not enough information to judge right/wrong from just a function name or one run. We need the **valid domain and error rules**.

### 13.3. Special Values Break Comparison Assumptions

A floating-point ranking algorithm might rely on the law “either \(x<y\), \(x=y\), or \(x>y\)”. That law holds for mathematical real numbers in a total order, but does not automatically hold for IEEE 754 floating-point `NaN`: all three comparisons can return false when `NaN` is present.

Therefore, a sorting algorithm proven correct under a **total order** is not automatically correct on arrays containing all representable `float` values. One must explicitly exclude `NaN` from the domain, or define a comparison with a total order consistent with application goals.

### 13.4. Integer Overflow Changes Operation Meaning

Example of computing a midpoint:

~~~text
mid = (left + right) // 2
~~~

In mathematics with unbounded integers, the expression is valid when `left<=right`. Yet in languages using fixed-width integers, `left+right` can overflow. A commonly used variant for non-negative integer bounds is:

~~~text
mid = left + (right - left) // 2
~~~

This variant avoids directly adding two large bounds, yet still requires checking subtraction and other operations against numeric type limits. **Proofs on mathematical integers** must be connected to the **actual representation model** to ensure a right implementation.

## 14. Practical Workflow: Going from Specification to Evidence

A workable verification workflow for a small function or module:

1. **Write the exact goal.** “Search” is not enough; specify first, last, or any position, and whether data may be mutated.
2. **Choose the valid domain.** Data types, bounds, ordering conditions, empty cases, duplicates, environmental availability.
3. **Write postconditions and errors.** What results are allowed, when to return not-found, and when to reject.
4. **List invariant assumptions.** E.g., array must be sorted, no `NaN`, update operation must be atomic.
5. **Choose algorithm and invariant argument.** Describe what always holds after each step, why it holds initially, and how it is preserved.
6. **Prove progress/termination.** Use a decreasing quantity or another finiteness argument, and examine sub-calls that might block.
7. **Write test cases from the specification.** Include normal, empty, duplicate, boundary, not-found, type-error, and state-error cases.
8. **Actively seek counterexamples.** Use small easily verifiable data, property-based testing, fuzzing, and shrink failing inputs.
9. **Check integration boundaries.** Is data passed in the right type/units, are errors handled properly, are there concurrency risks?
10. **Evaluate resources and non-functional guarantees.** Include memory, latency, numerical precision, authorization, and consistency.
11. **Document what has and has not been proven.** E.g., “correct for all sorted finite integer arrays”, do not overclaim “correct for all data”.

We can visualize this as:

~~~text
Real requirement
      |
      v
Specification: input / output / state / errors
      |
      v
Algorithm + invariant + termination condition
      |
      v
Concrete implementation
      |
      +--> Example-based and boundary testing
      |
      +--> Properties, fuzzing, metamorphic testing
      |
      +--> Reasoning or formal proof within scope
      |
      +--> Integration, environment, resource testing
      |
      v
Compare results against specification and needs
      |
      +--> If counterexample found: fix specification or implementation, then re-verify
~~~

**Do not treat a single “PASS” run as permanent proof.** Changes in library versions, data structures, environment, inputs, or business contracts can invalidate reasoning that once held.

## 15. Misconceptions to Avoid

| Misconception | Why dangerous | Right way to evaluate |
|---|---|---|
| Running cleanly means right | Running only confirms some execution conditions | Compare against committed postconditions and state |
| Zero failures in 1,000 cases means right for all inputs | A finite test set does not cover the whole domain in general | Seek counterexamples, analyze invariants and assumptions |
| Right output type is enough | Can be right type yet wrong value or meaning | Check relation between input and output |
| Returning an ascending array means properly sorted | May lose elements or alter occurrence counts | Check ordering **and** multiset preservation |
| A path differing from the sample answer is wrong | Multiple optimal paths may exist | Check optimality criteria, not only exact answer sequence |
| Fastest function is definitely best | May be wrong or violate other constraints | Correctness first, then principled optimization |
| Proving “if it halts, it is right” is enough | May loop infinitely | Add termination proof when needed |
| Having a proof means no testing needed | Proof may use wrong assumptions or incomplete model | Test real implementation and integration cases |
| Passing tests proves specification fits needs | Specification may miss real requirements | Validate with users, check business context |
| Timeout means algorithm finished solving | Timeout may only stop waiting | Distinguish success, error, and cancellation |
| Only arithmetic needs to be right | Side effects and access permissions may be wrong | Check full state and security contract |
| Very rare bug means program is still generally right | One valid counterexample suffices to refute ∀ | Separate correctness from fix priority |

## 16. Practice Exercises with Guided Solutions

Read the requirements carefully before looking at the solutions. For each exercise, try to identify the **valid input domain**, **what a right result must satisfy**, a **counterexample**, and a fix direction.

### Exercise 1 — Right Element or Right First Position?

Specification: Given array `a` and target `x`, return the smallest index `i` with `a[i]==x`; if absent, return `-1`.

~~~python
def search(a, x):
    answer = -1
    for i in range(len(a)):
        if a[i] == x:
            answer = i
    return answer
~~~

**Task:** Give the smallest meaningful counterexample and fix the code.

**Guided solution:** `a=[1,1]`, `x=1` makes the function return `1`, whereas the right answer is `0`. The function currently stores the last occurrence. Fix by `return i` immediately upon finding a match. The invariant is that positions before `i` do not contain `x`; it proves the returned position is the smallest.

### Exercise 2 — Does the Sort Result Preserve Data?

Specification: Return an ascending sequence preserving all values and their occurrence counts.

~~~python
def sort_values(a):
    return sorted(set(a))
~~~

**Task:** Identify the satisfied property, the violated property, and a counterexample.

**Guided solution:** For `a=[3,1,3]`, the function returns `[1,3]`. Ascending order is satisfied, yet one 3 is missing; the **multiset property** fails. If the specification requires keeping duplicates, use `sorted(a)` or another algorithm proven to both sort and preserve occurrence counts.

### Exercise 3 — Division with Remainder

Specification takes `a>=0`, `b>0` and returns `(q,r)` such that `a=b*q+r`, `0<=r<b`.

A program returns `(2,7)` for input `(17,5)`.

**Task:** Why does the result look related yet is wrong?

**Guided solution:** The equation `17=5*2+7` holds, yet `r=7` violates `0<=r<5`. A postcondition is a **conjunction of multiple conditions**; satisfying part of it is not enough. The right pair is `(3,2)`.

### Exercise 4 — Partially Correct but Not Totally Correct Program

Given:

~~~python
def to_zero(n):
    while n != 0:
        n -= 1
    return n
~~~

**Task:** Is the statement “if it halts, it returns 0” true? Is “halts and returns 0 for every integer” true?

**Guided solution:** The first statement is true in the mathematical integer model assuming computation steps complete. The second is false because `n=-1` leads to infinite decrementing. To prove total correctness, one must restrict the domain to `n>=0` or design the algorithm to handle negative numbers as required.

### Exercise 5 — Unsorted Array

A binary search function is specified to accept only non-decreasing arrays. A user calls it with `a=[2,1]`, `x=2`; the function returns `-1`.

**Task:** Is there sufficient basis to conclude the algorithm is wrong on the specified domain? What if the API promised to handle any integer array?

**Guided solution:** Not enough to refute correctness **on the sorted domain**, because the supplied array violates the precondition. If the API instead promised to handle **any array**, this is a contract bug at the API layer: one must use linear search, validate and report an error per rules, or choose another design that preserves index meaning.

### Exercise 6 — Overly Weak Sort Specification

A document requires only “return a non-decreasing sequence of length `n`”. The following function satisfies that condition for `n=3`:

~~~python
def strange_sort(a):
    return [0] * len(a)
~~~

**Task:** Could the claim that the function is “correct per specification” be true? Why is it still a flawed design regarding needs?

**Guided solution:** If there are only the two conditions **non-decreasing** and **length preserved**, this function may satisfy the loosely worded text. Yet it does not sort the input values. One must add the condition **output multiset equals input multiset**, and clarify stability and side effects if needed. The exercise reminds us to check **specification quality**, not just the program.

### Exercise 7 — Average of an Empty List

Specification A: takes a **non-empty sequence** and returns the arithmetic mean. Specification B: takes a sequence that **may be empty**; if empty, returns `None`.

~~~python
def average(a):
    return sum(a) / len(a)
~~~

**Task:** Evaluate the call `average([])` under both specifications.

**Guided solution:** Under A, the input is **outside the precondition**; one must check whether the interface defines an error, rather than using it as a counterexample against the commitment on non-empty sequences. Under B, `[]` is a valid input and the program is wrong because it does not return `None`. When writing public APIs, one should define responses for invalid inputs rather than leaving them unspecified.

### Exercise 8 — Money Calculation and When to Round

Specification: given subtotal `S=105` VND, discount `p=10%`; discount amount is `floor(S*p/100)`, payable amount is `S - discount_amount`.

Two functions return 94 VND and 95 VND.

**Task:** Which value is right? Is checking “both are close to 94.5” valid?

**Guided solution:** The discount must be rounded down from `10.5` to `10`; payable amount must be `95`. Under a contract requiring exactness to each VND, 94 cannot be accepted merely because it is close to 95. If the specification prescribes different rounding, the reference answer must change; do not guess by feel.

### Exercise 9 — Property Testing of a Search Function

A test suite only checks:

~~~python
i = search(a, x)
assert i == -1 or a[i] == x
~~~

**Task:** Find at least two bugs that can slip past this test suite.

**Guided solution:** The function could always return `-1` even when `x` exists; the proposition still holds due to the first branch. The function could also return the **last** position instead of the first; the `a[i]==x` branch still holds. One must add “returns `-1` **if and only if** target is absent” and “if an index is returned, all preceding elements differ from target”. Also check `0<=i<len(a)` before indexing, since negative indices other than `-1` or out-of-bounds indices could cause exceptions or match the wrong element in Python.

### Exercise 10 — Testing and Proof

One team runs one million binary search cases matching reference answers. Another team provides an invariant and proves the search interval length decreases.

**Task:** What value do both types of evidence provide, and what do they lack?

**Guided solution:** Testing gives empirical evidence on examined cases and can find implementation bugs, type errors, or integration assumption errors. A proof based on invariants and decreasing quantities can cover all inputs **within the proven domain, model, and assumptions**. Proof evidence still needs to connect to **compiled/running real code** and user requirements; testing also needs a trustworthy oracle. The two methods complement rather than exclude each other.

### Exercise 11 — Concurrent Inventory Update

A product has 1 unit left; two concurrent purchase requests both read 1 and both report success.

**Task:** Each request may look right, so where is the system wrong? Propose an invariant.

**Guided solution:** Total confirmed units sold can exceed actual inventory. At minimum, invariants are `stock>=0` and “each successful order deducts stock by the exact ordered quantity”. Check/update must execute with an appropriate transaction or atomic operation, while handling out-of-stock results, contention, and rollback. Separate check-then-write is insufficient.

### Exercise 12 — Payment Retry

The server created a payment, but the response was lost. The client resends the same request.

**Task:** Why is “every call to create_payment succeeded” not enough to conclude the system is right?

**Guided solution:** Business requirements typically expect one payment effect for one confirmed action; processing twice creates duplicate transactions, which is wrong regarding **side effects**. A contract is needed for repeated requests, idempotency keys, storing processed results, and controlling concurrent updates. Correctness must examine the interaction sequence, not just isolated calls.

### Exercise 13 — Floating Point and Tolerance

A function adding two floating-point numbers returns `0.30000000000000004` for `0.1+0.2`. A test expects `0.3` and uses `==`.

**Task:** Can we conclude the addition function is wrong? When should tolerance be used, and when not?

**Guided solution:** Not yet: the result may be right addition per binary64 representation and rounding rules. If the specification allows error, check with absolute/relative tolerances chosen for the problem. If the specification requires **exact currency units**, use an appropriate representation and explicit rounding rules rather than allowing error just because `float` was used.

### Exercise 14 — Correctness with Multiple Solutions

An unweighted graph has two paths from A to D, each of length 2 edges. An algorithm returns the second path instead of the first in the sample answer.

**Task:** Is the algorithm wrong?

**Guided solution:** If the specification only asks for **a shortest path**, both are right provided they are valid, connect the right endpoints, and have minimum length. If the specification requires a tie-breaking rule (such as lexicographically smallest path), only one path may be right. Tests must check **solution properties** rather than forcing exact equality with one reference path unnecessarily.

## 17. End-of-Lesson Checklist: Sound Evidence Is Stronger Than Plausible Feeling

When reviewing a program or algorithm, ask yourself:

- [ ] **Right against what?** Has the specification stated all values, states, errors, and side effects?
- [ ] **Right for whom and when?** Which domain do inputs belong to, and what environment and state are guaranteed?
- [ ] **Are any conditions missing?** Have “first”, “unique”, “unmodified”, “for all”, “at most”, “exactly once” been clarified?
- [ ] **Where can a plausible-looking result be wrong?** Are there duplicate, empty, multiple-solution, boundary, or special floating-point cases?
- [ ] **Is there a counterexample?** If a valid input breaks the postcondition, what assumptions are needed to understand the bug properly?
- [ ] **Is there a correctness argument?** Are the invariant and postcondition tightly connected?
- [ ] **Is termination guaranteed?** Can helper calls, loops, recursion, timeouts, and the environment cause indefinite waiting?
- [ ] **Do tests have a right oracle?** Do they check result meaning or only type/presence of data?
- [ ] **How far does evidence reach?** Tested cases, proven model, or the entire domain under assumptions?
- [ ] **Are there state and concurrency?** Can check-then-write, retries, access rights, or resources break the contract?
- [ ] **Are there non-functional requirements?** Do latency, memory, error bounds, security, and consistency belong to correctness criteria?
- [ ] **Does the specification match real needs?** If all tests PASS yet the product still fails to solve the real problem, return to validating requirements.

**Conclusion:** “Looks plausible” is an **impression**, whereas “correct against specification” is a **claim requiring conditions and evidence**. Right-typed outputs, fast execution, or passing a few examples are not enough to conclude general correctness. Clarify domains and postconditions, look for counterexamples, use invariants/proofs where appropriate, test boundaries, and re-validate real needs. That is the foundation for building reliable algorithms and systems.
