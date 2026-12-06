# Invariants and identifying preserved quantities

When a system changes state over multiple steps, not every feature of the state changes. There are properties that always hold after every state transition; we call them **invariants**. Among them, there are quantities that retain the same value across every step, called **preserved quantities** (conserved quantities). Recognizing these properties helps us prove a process cannot reach a certain state, verify algorithms, and detect flaws in models.

In computer science, invariants appear in loops, graph algorithms, data structures, data transformations, and inductive proofs. The key skill is identifying the state, describing the allowed operations, proposing candidate quantities, and then proving that the operations do not destroy that property.

## 1. States and state transitions

To find invariants, one must first describe the system using states and transition rules.

- A **state** contains the information necessary to describe the system at a point in time, such as the positions of elements in an array, the number of items in each bin, or the vertices already visited.
- A **state transition** is an operation that transforms the current state into the next state, such as swapping two elements, moving an item, or incrementing a counter.
- An **initial state** is the state where the process begins.
- A **reachable state** is a state that can appear after finitely many valid state transitions from an initial state.

Denote `S` as the set of states and `T` as the transition relation. If from state `s` one can perform a single step to reach `s'`, we write:

\[
s\;T\;s'.
\]

A process is a sequence:

\[
s_0\;T\;s_1\;T\;s_2\;T\;\cdots\;T\;s_k.
\]

Here `s₀` is the initial state. An invariant is a property maintained across every reachable state, not merely true at a few observed moments.

## 2. What is an invariant?

A predicate `I(s)` is an invariant if:

1. **Initialization:** `I(s₀)` is true for every allowed initial state.
2. **Preservation:** for every valid state transition `s T s'`, if `I(s)` is true then `I(s')` is also true.

From these two conditions, by induction on the number of state-transition steps, we deduce `I` holds at every reachable state.

\[
I(s_0)\land
\forall s,s'\;(I(s)\land sTs'\Rightarrow I(s'))
\Rightarrow
\forall k\ge 0,\ I(s_k).
\]

An invariant does not have to be a number. It can be a relation, a bound, a logical condition, or a data structure property that is always maintained. For example:

- Every index in a processed range lies within array bounds.
- The current collection of elements is always a permutation of the initial collection of elements.
- The total number of tokens in two bins always equals the initial total.
- Every vertex in a graph marked as visited is reachable from the starting vertex along a valid path.

A property that holds at the initial state is not necessarily an invariant. One must also prove that every allowed operation maintains it.

## 3. What is a preserved quantity?

A preserved quantity is a function measuring the state whose value remains unchanged across every valid state transition. Let:

\[
f:S\rightarrow A
\]

be a function from the state set to a value domain `A`. The quantity `f` is preserved if:

\[
\forall s,s'\in S,\quad sTs'\Rightarrow f(s')=f(s).
\]

If the system starts at `s₀`, we have:

\[
f(s_k)=f(s_{k-1})=\cdots=f(s_0).
\]

This indicates that the value of the quantity does not depend on the number of steps performed.

**A preserved quantity is a form of invariant:** the predicate `I(s): f(s)=c`, with `c=f(s₀)`, always holds. However, not every invariant is a constant numeric quantity. For instance, the bound `0 ≤ i ≤ n` of a loop index may remain true while `i` increases after each step.

| Concept | Meaning | Example |
|---|---|---|
| Invariant | A property always true across all reachable states | `0 ≤ i ≤ n` |
| Preserved quantity | The value of a state function always remains constant | Total number of tokens in two bins |
| Regularly changing quantity | Value changes yet can help construct another invariant | Number of processed elements increases each iteration |

This distinction helps select the right proof target. When looking for a preserved quantity, we look for a constant function `f`. When looking for an invariant in general, we can look for any predicate that is initialized properly and preserved.

## 4. Basic example: moving tokens between two bins

Suppose there are two bins `A` and `B` containing `a` and `b` tokens respectively. Each operation moves one token from one bin to the other. The state is the pair `(a,b)`, where `a,b` are non-negative integers.

If one token is moved from `A` to `B`, the state changes:

\[
(a,b)\rightarrow(a-1,b+1),\quad a>0.
\]

If one token is moved from `B` to `A`:

\[
(a,b)\rightarrow(a+1,b-1),\quad b>0.
\]

Consider the quantity:

\[
f(a,b)=a+b.
\]

For the first operation:

\[
f(a-1,b+1)=(a-1)+(b+1)=a+b=f(a,b).
\]

For the second operation:

\[
f(a+1,b-1)=(a+1)+(b-1)=a+b=f(a,b).
\]

Thus the total number of tokens is preserved. If there are initially 12 tokens, every reachable state satisfies `a+b=12`. From that we can conclude the state `(5,6)` cannot be reached because its sum equals 11.

This is how a preserved quantity is used to prove a state cannot occur: identify a necessary condition that every reachable state must satisfy, and then show the target state violates that condition.

## 5. Example: parity when flipping two bits

A bit string can be viewed as a state. Suppose the allowed operation is choosing two distinct positions and flipping the bits at both positions (`0` to `1`, `1` to `0`).

Consider the number of `1` bits in the string. Each operation can:

- Decrease the number of `1` bits by 2 if both chosen bits are `1`.
- Increase the number of `1` bits by 2 if both bits are `0`.
- Keep the number of `1` bits unchanged if one bit is `0` and the other is `1`.

Because the number of `1` bits only changes by adding or subtracting 2, the parity of the number of `1` bits is preserved. If the initial state has an even number of `1` bits, every reachable state also has an even number of `1` bits. Therefore, a target string with exactly one `1` bit is unreachable.

The preserved quantity here is not the exact number of `1` bits, because the count can change. The preserved quantity is the remainder modulo 2:

\[
f(s)=\#1(s)\bmod 2.
\]

This example illustrates a very useful technique for finding invariants: when a value changes by multiples of a number `m`, try inspecting the remainder modulo `m`.

## 6. How to identify preserved quantities

There is no single formula for finding invariants for every problem. However, a systematic procedure can be used.

### Step 1: Identify states and operations

List which components can change and precisely what each operation does. Do not merely describe vaguely that "the system updates data"; write out the specific update.

For example, if an operation moves an element from list `A` to `B`, the state must include the contents of both lists. If you track only `A`, you may miss information moved to `B`.

### Step 2: Look for things neither created nor destroyed

Ask:

- Does the total number of objects remain the same?
- Does each object still appear exactly once?
- Does total weight, total value, or total count change?
- Do operations only move, swap, or redistribute objects?
- Is there an attribute that changes only by a fixed amount or by multiples of `m`?

These questions suggest candidates such as sums, counts, multisets, remainders, counts by type, or an order relation.

### Step 3: Compute the effect of an operation

For a candidate quantity `f`, compute:

\[
\Delta f=f(s')-f(s).
\]

If `Δf = 0` for every valid operation, `f` is a preserved quantity candidate. If `Δf` is not always 0 yet is always a multiple of `m`, try `f mod m`.

For example, if an operation always increases a count by 2 or decreases it by 2, the exact count is not preserved, yet parity is preserved.

### Step 4: Check the initial state

Compute the value of the quantity at the initial state. A preserved quantity has a constant value equal to this value. For a predicate invariant, check that the predicate holds at all valid initial states.

### Step 5: Prove for all operations

Do not test only a few sample operations. One must classify all possible state-transition cases and prove the quantity or predicate is maintained in each case.

### Step 6: Use the invariant to deduce what is needed

After proving the invariant, compare it against the target state condition or algorithm postcondition. If the target state violates the invariant, that state is unreachable. If the invariant combined with the termination condition implies the postcondition, we have part of a correctness proof.

## 7. Common preserved quantity patterns

| Operation pattern | Candidate to check | Reason |
|---|---|---|
| Swapping element positions | Multiset of elements, occurrence count of each value, sum | Swapping changes positions without creating or deleting elements |
| Moving objects between groups | Total number of objects across all groups | One group decreases by the exact amount the other increases |
| Adding or subtracting multiples of `m` | Remainder modulo `m` | The change does not alter the remainder |
| Simultaneously flipping two bits | Parity of the number of `1` bits | The number of `1` bits changes by an even amount |
| Moving on a grid in certain steps | Cell color or coordinates modulo | Each step may change color or remainders according to a pattern |
| Transforming structure while keeping links | Properties of component counts or reachability relation | Need to analyze whether operations add/remove links |

These are suggestions, not assertions that every operation of the same kind preserves the quantities above. For example, swapping elements preserves the multiset, whereas deleting elements does not. One must check the exact rules of the problem.

## 8. Invariants in sorting algorithms

Sorting algorithms change element positions yet must preserve the input content. One way to model this is to view the array as a multiset: for each value `v`, the number of occurrences of `v` before and after sorting must be equal.

Let `count(A,v)` be the number of times value `v` appears in array `A`. The invariant to maintain is:

\[
\forall v,\quad count(A_{current},v)=count(A_{initial},v).
\]

The preserved quantity is the occurrence count of each value, or the entire multiset of elements. The sum of elements is also preserved when only swapping, yet preserving only the sum is not enough to prove no elements are lost or added. For example, arrays `[1,4]` and `[2,3]` have the same sum yet different multisets.

To prove a sorting algorithm is correct, in addition to the element-preservation invariant, one must also prove the result is in non-decreasing order:

\[
\forall i\;(0\le i<n-1\Rightarrow A[i]\le A[i+1]).
\]

The two properties complement each other: one ensures the result is sorted; the other ensures the result contains the exact initial data.

## 9. Loop invariants and induction

A loop invariant is a predicate about program variables that is true before and after each iteration within the execution scope. It is proved by an inductive structure:

- **Base case:** the invariant holds before the first iteration.
- **Inductive step:** assume the invariant holds at the start of an iteration; prove the loop body and update keep it true at the start of the next iteration.
- **Termination:** when the loop condition is false, combine the invariant with the termination condition to deduce the postcondition.

For example, the algorithm summing the first `n` elements of an array:

```java
static long sum(int[] values) {
    long total = 0;
    int i = 0;

    while (i < values.length) {
        total += values[i];
        i++;
    }

    return total;
}
```

A suitable invariant at the start of each iteration is:

\[
0\le i\le n
\quad\land\quad
total=\sum_{j=0}^{i-1}values[j],
\]

where `n = values.length`.

**Initialization:** initially `i = 0`, `total = 0`; the sum over an empty range is defined as 0, so the invariant holds.

**Preservation:** if the invariant holds and `i < n`, the loop body adds `values[i]` to `total` and increments `i` by 1. The new value of `total` equals the sum of elements from `0` to the new index minus 1, so the invariant continues to hold.

**Termination:** the loop stops when `i < n` is false. Combining with `i ≤ n` from the invariant, we have `i = n`. Then `total` equals the sum of all elements of the array.

Here `i` is not a preserved quantity because it increases each iteration. The invariant is the relation between `i` and `total`: the value `total` always matches the processed prefix. This is an example showing invariants are broader than constant quantities.

## 10. Complexity analysis when checking invariants

An invariant can be very useful for proofs, yet checking it directly in a program can be costly. For instance, checking the multiset of two arrays by counting every value can take significant time if repeated after every swap.

When analyzing algorithms, distinguish:

- **Invariant used in proofs:** a mathematical property argued to always hold.
- **Runtime invariant check:** an additional computation to detect invalid states during debugging or testing.
- **How to maintain an invariant:** a data structure or update allowing the property to be preserved without recomputing everything.

If an update changes a small amount of data, one can update an aggregate quantity by the delta instead of recomputing from scratch. For instance, when moving `k` objects from group `A` to group `B`, the total number of objects of both groups does not change; there is no need to traverse all objects if only two counters need to be tracked.

Complexity must be analyzed according to the actual representation and operations. An invariant does not automatically make an algorithm faster; its value lies in providing a property that can be used for proving, checking, or designing updates.

## 11. Common mistakes when finding invariants

**Checking only the initial state.** A property true initially is not necessarily maintained after operations. One must prove the preservation step for every state transition.

**Confusing constant quantities with invariants in general.** An index can increase continuously yet still satisfy `0 ≤ i ≤ n`. This property is an invariant even though the value `i` is not preserved.

**Choosing too weak a quantity.** Preserving the sum of elements does not prove the multiset is preserved. Two different arrays can still have the same sum. Choose a quantity strong enough to rule out the invalid states of interest.

**Overlooking a type of operation.** If the system has both move and delete operations, the total number of objects is only preserved by move operations. All allowed operations must be checked.

**Forgetting boundary conditions.** An empty state, a single element, or an index at the start or end of a domain can falsify an invariant if not defined carefully.

**Using finite observations instead of a proof.** Trying several times and seeing the sum unchanged does not guarantee every sequence of operations preserves the sum. One must prove the state-transition formula.

**Ignoring integer overflow or data types.** A sum preserved in unbounded integer arithmetic may not be represented accurately by a finite integer type if intermediate calculations overflow.

## 12. Procedure for finding and using invariants

When solving a problem, the following sequence can be applied:

1. **Describe the state:** list the values needed to know where the system is.
2. **List state transitions:** write out every valid operation and its execution conditions.
3. **Propose candidates:** try sums, counts, remainders, multisets, order relations, bounds, or reachability.
4. **Compute the change:** compare the candidate before and after each operation; look for a quantity with `Δf = 0` or an unchanged remainder.
5. **Check the base case:** verify the property holds at all initial states.
6. **Prove preservation:** prove every operation maintains the property.
7. **Deduce the conclusion:** use the invariant to rule out unreachable states, prove postconditions, or explain algorithm bounds.
8. **Check implementation scope:** consider data types, overflow, empty data, and the cost of maintaining the invariant.

If a candidate is not preserved, do not force it at all costs. Look for whether the change follows a pattern: the value might change by multiples, keep a remainder unchanged, stay bounded in an interval, or combine with another variable into an invariant.

## 13. Self-check

1. An operation moves one token from bin `A` to bin `B`. Which quantity is preserved if there are no token creation or deletion operations?
2. A bit string allows flipping two bits simultaneously. Why does the parity of the number of `1` bits remain unchanged?
3. In a sorting algorithm using only swaps, why is the sum of elements preserved yet insufficient to prove the result is a permutation of the input?
4. For a loop computing prefix sum, write an invariant relating `i` and `total`.
5. State three conditions that must be proved to establish a loop invariant.
6. If a quantity changes at each step yet always changes by adding or subtracting a multiple of 5, which invariant should we try?
7. Why is testing a few states not enough to prove a quantity is preserved?

**Suggested answers:**

1. The total number of tokens `a+b` in the two bins.
2. Each time two bits are flipped, the number of `1` bits changes by `-2`, `0`, or `+2`, so the remainder modulo 2 does not change.
3. Two different arrays can have the same sum; for example `[1,4]` and `[2,3]`. One must preserve the occurrence count of each value, i.e., the multiset of elements.
4. `0 ≤ i ≤ n` and `total = Σ(j=0 to i-1) a[j]` at the start of each iteration.
5. Initialization, preservation across one iteration step, and combining the invariant with the termination condition to deduce the postcondition.
6. The remainder of that quantity modulo 5.
7. Because there remain other state transitions not yet tested; one must prove the update rule for every valid operation.

## Conclusion

An invariant is a property true at the initial state and maintained across every valid state transition. A preserved quantity is a special case in which a function of the state retains the same value. To find them, describe the states and operations, test quantities such as sums, counts, multisets, or remainders, and then prove initialization and preservation. In algorithms, loop invariants connect the initial state to the postcondition through inductive reasoning. When applying them to programs, one must additionally check data domains, numeric types, and the cost of maintaining the property.
