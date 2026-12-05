# Loop invariants and correctness proofs

In the **Computer Science Mathematical Foundations** module, a loop invariant is a tool used to prove that an iterative algorithm maintains necessary properties throughout its execution. Instead of merely testing a few inputs, we describe a statement that always holds at each check of the loop condition, and then prove that this statement is established initially, preserved after each iteration, and sufficient to deduce the result when the loop terminates.

## 1. What is a loop invariant?

A **loop invariant** is a statement about the program state that is required to hold at a designated point in the loop, usually right before checking the loop condition or right at the start of the loop body.

A good invariant should express the relationship among:

- The data already processed.
- The data remaining to be processed.
- The state variables updated by the loop.
- The final result that the algorithm needs to achieve.

An invariant does not mean every variable keeps the same value. Variables can change across iterations; what stays constant is **the statement describing the relationship among them**.

For example, when computing the sum of numbers from `1` to `n`, the variable `i` increases and the variable `sum` also changes. The statement `sum = i(i + 1)/2` still holds at the start of each iteration if we update the two variables properly.

## 2. Three obligations when proving an invariant

For a loop `while (B) { C }`, where `B` is the loop condition, `C` is the loop body, and `I` is the invariant, we usually prove three things:

1. **Initialization:** the invariant holds before the first condition check.
2. **Maintenance:** if the invariant holds and the loop condition holds, after executing the loop body the invariant still holds.
3. **Exit condition implies postcondition:** when the loop stops, the invariant combined with the stopping condition suffices to deduce the desired postcondition.

The first two obligations can be expressed as:

```text
P ⇒ I
(I ∧ B) ⇒ I_sau
```

Here `P` is the initial precondition and `I_sau` is the same invariant statement evaluated on the state after running the loop body. The final obligation is:

```text
I ∧ ¬B ⇒ Q
```

Where `Q` is the postcondition to be proved. These three parts answer three different questions: does the invariant start out true, does it stay true, and when the loop stops, what conclusion does it give us?

### 2.1. Initialization

We check the state right before the first iteration. If the invariant does not hold there, it cannot serve as the base for reasoning about subsequent iterations.

For example, if `i = 0` and `sum = 0` are initialized, the invariant `sum = i(i + 1)/2` holds because both sides equal `0`.

### 2.2. Maintenance

We assume the invariant holds at the start of an iteration and assume condition `B` allows the loop body to run. From the updates in the loop body, we must deduce that the invariant holds at the start of the next check.

This is the most important step for catching wrong updates. If a branch of the loop body can break the invariant, the maintenance proof is incomplete.

### 2.3. Exit condition implies postcondition

When the loop terminates normally, the loop condition `B` is false. We combine `I` with `¬B` to deduce `Q`. An invariant that is too weak may fail to prove the postcondition, even if it is properly maintained.

For example, knowing only `0 ≤ i ≤ n` and that the loop ends with `i = n` is not enough to conclude the sum was computed correctly. We need to include the relation `sum = i(i + 1)/2` in the invariant.

## 3. Connection to Hoare triples

In program logic, a code segment is often described by a **Hoare triple**:

```text
{P} C {Q}
```

Meaning: if the precondition `P` holds before running code segment `C`, and `C` terminates, then the postcondition `Q` holds after running.

For a loop, the invariant rule can be written in the form:

```text
{I ∧ B} C {I}
-------------------------
{I} while B do C {I ∧ ¬B}
```

The horizontal line denotes inference from the maintenance obligation above. This rule proves partial correctness: if the loop terminates then the postcondition is guaranteed. To prove the program is totally correct, one must also prove the loop certainly terminates.

If a program has precondition `P` instead of starting directly with `I`, one must prove `P ⇒ I` before applying the loop rule.

## 4. Complete example: computing the sum from 1 to n

Consider the algorithm computing:

```text
sum = 1 + 2 + ... + n
```

Suppose `n` is an integer and `n ≥ 0`. We use the loop:

```text
i = 0
sum = 0

while i < n:
    i = i + 1
    sum = sum + i
```

We want to prove after the loop terminates:

```text
sum = n(n + 1) / 2
```

### Choosing the invariant

At the start of each condition check, choose the invariant:

```text
I: 0 ≤ i ≤ n  và  sum = i(i + 1) / 2
```

Meaning: `sum` is the sum of numbers from `1` to `i`; the numbers from `i + 1` to `n` have not yet been added.

### Initialization

Initially `i = 0` and `sum = 0`. Since `n ≥ 0`, we have `0 ≤ i ≤ n`. At the same time:

```text
i(i + 1) / 2 = 0(0 + 1) / 2 = 0 = sum
```

Thus the invariant holds before the first iteration.

### Maintenance

Assume the invariant holds at the start of an iteration and the condition `i < n` holds. After the two statements in the loop body, denote the new state by `i'` and `sum'`:

```text
i' = i + 1
sum' = sum + i'
```

By the invariant assumption:

```text
sum' = i(i + 1) / 2 + (i + 1)
     = (i + 1)(i + 2) / 2
     = i'(i' + 1) / 2
```

Since `i < n`, we have `i' = i + 1 ≤ n`; also `i' ≥ 0`. Thus `0 ≤ i' ≤ n` and the relation for `sum'` still holds. The invariant is maintained.

### Termination and deducing the result

When the loop terminates, the condition `i < n` is false, so `i ≥ n`. The invariant gives `i ≤ n`. Combining both conditions:

```text
i = n
```

Substituting into the remaining part of the invariant:

```text
sum = i(i + 1) / 2
    = n(n + 1) / 2
```

This is precisely the postcondition to be proved.

### Proving the loop terminates

Let the loop variant be:

```text
V = n - i
```

While the loop is still running, `i < n` so `V` is a non-negative integer. On each iteration, `i` increases by `1`, so `V` decreases by exactly `1`. One cannot decrease a non-negative integer forever; therefore the loop must terminate.

We have proved both partial correctness and termination, so the summation algorithm is correct for every integer `n ≥ 0` in an overflow-free arithmetic model.

## 5. Binary search example

Binary search is used on an array sorted in non-decreasing order. The algorithm maintains a half-open interval `[low, high)` that may contain the target value `x`.

```text
binarySearch(A, x):
    low = 0
    high = length(A)

    while low < high:
        mid = low + (high - low) // 2

        if A[mid] < x:
            low = mid + 1
        else if A[mid] > x:
            high = mid
        else:
            return mid

    return -1
```

Assume `A` is sorted in non-decreasing order. The invariant at the start of each check is:

```text
0 ≤ low ≤ high ≤ length(A)
Nếu x xuất hiện trong A tại chỉ số j, thì low ≤ j < high.
```

**Initialization:** `low = 0` and `high = length(A)`, so the interval `[low, high)` contains all valid indices. The invariant holds.

**Maintenance:** note that `mid` lies within the interval under consideration.

- If `A[mid] < x`, because the array is sorted, every element at index `j ≤ mid` is smaller than `x`. If there is a position containing `x`, that position must be greater than `mid`; updating `low = mid + 1` still keeps that position in the new interval.
- If `A[mid] > x`, every element at index `j ≥ mid` is greater than `x`. If there is a position containing `x`, that position must be less than `mid`; updating `high = mid` still keeps that position in the new interval.
- If `A[mid] = x`, the algorithm returns `mid`, which is an index containing the target value.

Therefore, every non-returning branch maintains the invariant.

**Termination:** the loop stops when `low < high` is false, meaning `low = high`. The interval `[low, high)` is empty. By the invariant, if `x` appears then there must be an index inside this empty interval, which cannot happen. Therefore `x` is not in the array and returning `-1` is correct.

**Loop variant:** choose `V = high - low`. While the loop runs, `V` is a positive integer. If the first branch runs, `low` increases; if the second branch runs, `high` decreases. In both cases, the length of the interval strictly decreases and remains non-negative. Thus the loop terminates.

This example shows that an invariant need not be an arithmetic formula. It can describe a search region that still contains every candidate that could be the answer.

## 6. Designing a good invariant

Choosing an invariant is often the hardest part. A practical approach is to look at the postcondition and ask: "After `k` iterations, what information must hold so that when the remaining part is processed, we can deduce the result?"

A useful invariant usually has the following characteristics:

- **True from the start:** consistent with variable initialization.
- **Strong enough:** combined with the stopping condition, it implies the postcondition.
- **Maintained:** every update branch preserves the statement.
- **General enough:** true at every check, not just at the final state.
- **Expressible clearly:** uses the defined state variables and input data.

For example, in the summation loop, using only `0 ≤ i ≤ n` is not strong enough to prove the value of `sum`. Adding the relation `sum = i(i + 1)/2` makes the invariant sufficient to deduce the result.

For array-processing algorithms, a common pattern is splitting the array into a processed part and an unprocessed part. The invariant describes a property of the processed part, such as "all elements to the left of index `i` have been scanned and `maxSoFar` is the maximum value in that part".

## 7. Partial correctness and total correctness

Two concepts must be distinguished:

| Concept | What is guaranteed |
|---|---|
| Partial correctness | If the program terminates then the result satisfies the postcondition |
| Total correctness | The program terminates and the result satisfies the postcondition |

A loop invariant together with the three obligations of initialization, maintenance, and exit condition implying the postcondition proves partial correctness. They do not by themselves prove the loop will stop.

To prove termination, a **variant** is usually used: a quantity satisfying:

1. Having values in a well-ordered set, usually non-negative integers.
2. Strictly decreasing on every iteration.
3. Unable to decrease infinitely in that set.

For example, in the summation loop, `n - i` is a variant. In binary search, `high - low` is a variant. Without proving a decreasing quantity that is bounded below, we have not proved the loop terminates.

## 8. Common mistakes

1. **Confusing an invariant with an unchanged variable:** variables can change; the described relationship is what must stay true.
2. **Checking only the final state:** the invariant must hold at the start of every iteration, not just right before exiting.
3. **Skipping initialization:** if the invariant is false before the first iteration, the maintenance argument cannot start.
4. **Proving maintenance while missing a branch:** every executable branch of the loop body must preserve the invariant.
5. **Invariant too weak:** it is maintained yet cannot combine with the stopping condition to deduce the postcondition.
6. **Invariant too strong:** the statement is false even at the initial state or is broken by a valid update.
7. **Assuming the loop surely stops:** partial correctness does not mean total correctness; a separate variant or termination argument is needed.
8. **Using the stopping condition alone:** one must combine `¬B` with the invariant to deduce the result.
9. **Ignoring input assumptions:** for example, binary search requires a sorted array; without that assumption, discarding half the interval is invalid.

## 9. Procedure for proving a loop

For a concrete loop, the following sequence can be used:

1. Write the precondition `P` and postcondition `Q`.
2. Identify the point where the invariant is evaluated, usually at the start of each condition check.
3. Propose a statement `I` describing the processed part and unprocessed part.
4. Prove `P ⇒ I` to verify initialization.
5. Assume `I ∧ B`, analyze each branch of the loop body, and prove `I` still holds after updates.
6. Prove `I ∧ ¬B ⇒ Q`.
7. If total correctness is needed, choose a variant and prove it strictly decreases while remaining in a domain that cannot decrease infinitely.

In written proofs, clearly record the state before the loop, the state after one iteration, and how each variable changes. This helps avoid confusing old values and new values.

## 10. Self-check

1. When must a loop invariant hold? Answer: at the chosen point, usually at the start of each check of the loop condition.
2. What are the three basic obligations when proving an invariant? Answer: initialization, maintenance, and using the invariant together with the stopping condition to deduce the postcondition.
3. Why is the invariant `0 ≤ i ≤ n` insufficient to prove the summation loop is correct? Because it does not describe the relationship between `sum` and the numbers added so far.
4. In the summation loop above, which invariant describes the intermediate result? Answer: `sum = i(i + 1)/2` together with the condition `0 ≤ i ≤ n`.
5. How does partial correctness differ from total correctness? Total correctness additionally requires proving that the program terminates.
6. For binary search, why is the sorted-array assumption needed? Because only through that ordering can we discard half the interval while keeping every position that could contain `x`.
7. What does the variant `high - low` tell us? Answer: the length of the search interval strictly decreases after each non-returning iteration.

Loop invariants turn the intuition "the algorithm is still doing the right thing" into a provable statement. When an appropriate invariant is chosen and the obligations of initialization, maintenance, exit implication, and termination when needed are completed, we have a rigorous basis to verify the correctness of the loop.
