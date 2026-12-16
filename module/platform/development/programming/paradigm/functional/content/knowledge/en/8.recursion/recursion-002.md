# Base Cases, Recursive Steps, and Termination Conditions

A function that calls itself can be very easy to write and yet **never terminate**. By contrast, a correct recursive function usually has a very clear structure: solve sufficiently simple cases immediately, then reduce remaining cases into **one or more smaller subproblems** while preserving meaning.

Recursion is a technique for defining a computation in terms of that same computation on simpler inputs. In **Functional Programming**, recursion is especially useful when describing lists, trees, expressions, and transformations of immutable data. However, "having a self-call" does not prove correctness. To build a reliable program, three separate questions must be answered:

1. **Base case**: When is the problem simple enough to return a result without recursing?
2. **Recursive step**: For non-base cases, how do we transform the input into subproblems and combine their results?
3. **Termination condition**: Why do **all valid recursive paths** reach a base case in finitely many steps?

These three questions are related, yet **do not substitute for one another**. A function containing `if (n == 0) return ...` may still fail to stop if the recursive step moves away from zero, or if some call path never reaches that condition.

This lesson belongs to the **Recursion** chapter of the **FUNCTIONAL_PROGRAMMING** module. The module aims to develop thinking around pure functions, immutable data, higher-order functions, composition, evaluating side effects, and reasoning models. Here we focus on **reasoning about base cases, recursive steps, progress, and termination proofs**; Java 8 is used to observe the call stack, complexity, and practical limits. A complete Java 8 program with examples for factorial, array sum, binary search, and tree traversal is presented in Section 12.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **direct recursion**, **mutual recursion**, **linear recursion**, and **branching recursion**.
2. Identify the proper **base case** and write a base result matching the problem's meaning.
3. Design a **recursive step** that preserves the relationship between the original problem and its subproblems.
4. Distinguish "having an `if`" from a **valid termination argument**.
5. Choose a non-negative **progress measure** (*variant/ranking function*) that decreases on every relevant call.
6. Prove a recursive algorithm correct using **base cases and an inductive step**.
7. Read and trace the call stack, distinguishing **recursion depth**, **call count**, and **computational cost**.
8. Avoid off-by-one bugs, negative inputs, non-shrinking search intervals, numeric type mistakes, and stack overflow.
9. Know when to use recursion and when a loop, fold, or other algorithm is more practical on the JVM.
10. Write tests for base cases, progress, arithmetic bounds, not-found cases, and empty data structures.

## 1. Recursion Is a Way of Splitting a Problem into Subproblems

Let us start with the sum of non-negative integers from 1 to `n`:

\[
S(n)=1+2+\cdots+n.
\]

We can define:

\[
S(0)=0,
\qquad
S(n)=n+S(n-1)\quad\text{for }n>0.
\]

Key observations:

- `S(0)` returns immediately **without recursing**: the base case.
- `S(n)` for `n>0` returns `n` plus the result of a problem **smaller by one**: the recursive step.
- If `n` is a non-negative integer, the sequence `n,n-1,\ldots,0` has finitely many steps: the **termination argument**.

Java code:

```java
static long sumTo(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be >= 0");
    }
    if (n == 0) {
        return 0L;
    }
    return Math.addExact((long) n, sumTo(n - 1));
}
```

The function illustrates the formula accurately over the domain `n>=0` and uses `Math.addExact` to signal overflow if the sum exceeds `long`. Even so, for very large `n`, the JVM may throw `StackOverflowError` **before reaching the base case** because each call needs a stack frame; later sections discuss why a termination proof does not guarantee freedom from stack overflow.

### 1.1. Recursion Does Not Require a Function Calling Itself by Name

Recursion can occur across multiple functions:

```text
isEven(n) -> isOdd(n - 1)
isOdd(n)  -> isEven(n - 1)
```

This is **mutual recursion**. The termination condition must hold across the **entire call cycle**, not merely inside a single function examined in isolation.

### 1.2. Recursion Can Invoke One or Multiple Subproblems

**Linear recursion**:

```java
return n + sumTo(n - 1);
```

Each step makes one recursive call.

**Branching recursion**:

```java
return fibonacci(n - 1) + fibonacci(n - 2);
```

Each step calls **two subproblems**, which can cause duplicated work and rapid call-count growth. Every branch must still make progress toward a base case.

### 1.3. Recursion Does Not Imply Purity

```java
static int impureCountdown(int n) {
    System.out.println(n); // Side effect.
    if (n <= 0) return 0;
    return impureCountdown(n - 1);
}
```

This recursion terminates, yet is **impure** because it prints to the console. Conversely, a loop using a local accumulator variable can behave deterministically with respect to inputs and produce no externally observable effects. Recursion is a **control/reasoning structure**, not an automatic guarantee of purity.

## 2. Three Irreplaceable Components

A basic recursion diagram:

```text
f(input)
   |
   v
input in valid domain?
   | no
   +----> report input error (do not try to recurse)
   |
   v
is it a base case?
   | yes
   +----> return result directly
   |
   v
choose smaller subproblem
   |
   v
f(smallerInput)
   |
   v
combine results and return
```

### 2.1. The Base Case Is an Answer, Not Just a Check

```java
if (n == 0) return 1L;  // factorial(0) = 1.
```

For factorial, the base case `0! = 1` is the **multiplicative identity**. Returning `0` lets the algorithm terminate, yet yields the **wrong result** for every `n>0` because every product passes through base 0.

### 2.2. The Recursive Step Must Solve the Original Problem from Subproblems

```java
return Math.multiplyExact((long) n, factorial(n - 1));
```

This step reflects:

\[
n!=n\cdot(n-1)!.
\]

Writing `factorial(n-1) + n` may terminate, yet no longer computes factorial. **Progress and result correctness are two separate obligations.**

### 2.3. The Termination Condition Needs an Argument Covering All Call Paths

```java
if (n == 0) return 1L;
return factorial(n + 1); // WRONG: n>0 moves away from 0.
```

For `n=3`, the sequence of inputs is `3,4,5,\ldots` rather than approaching the base case. Having a base case is not enough: **the recursive step must approach it**.

### 2.4. Working on One Input Does Not Mean Working on the Whole Domain

```java
static long brokenFactorial(int n) {
    if (n == 0) return 1L;
    return n * brokenFactorial(n - 1);
}
```

For `n=3`, the computation yields 6. But `n=-1` leads to `-1,-2,-3,\ldots` until a stack error or parameter integer overflow occurs. A termination proof **holds only if the input domain is defined** and that invariant is enforced.

## 3. Designing the Base Case from the Problem's Meaning

There is no single universal base case for all functions. It must be derived from the **structure and operation**:

| Problem | Natural base case | Return value |
|---|---|---|
| Factorial `n!` | `n=0` | `1` |
| Sum `1+\cdots+n` | `n=0` | `0` |
| Power `x^n`, `n>=0` | `n=0` | `1` |
| Array sum from index `i` | `i == length` | `0` |
| Array product from `i` | `i == length` | `1` |
| Count nodes in tree | Node is `null` | `0` |
| Tree height (counting nodes) | Node is `null` | `0` |
| Binary search `[lo,hi)` | `lo>=hi` | `-1` (not found) |
| GCD of two non-negative numbers | `b=0` | `a` |
| Is empty string balanced parens? | Out of chars, balance `0` | `true` |

### 3.1. Base Cases Depend on Conventions

The height of an empty tree can be defined as:

- `0` when **counting nodes** on the longest path.
- `-1` when **counting edges** on the longest path.

Both conventions can be consistent. What matters is that the **convention is stated explicitly**, and the recursive step is compatible with it. Do not assume a single value without checking the problem definition.

### 3.2. Sometimes the Base Case Is a Set of Cases

Fibonacci by definition:

\[
F(0)=0,\quad F(1)=1,\quad
F(n)=F(n-1)+F(n-2)\;(n\ge 2).
\]

**Two base cases** are needed for a version that calls both `n-1` and `n-2`. If only `F(0)` is checked, a branch can pass through `F(1)` into `F(-1)` and fail to terminate properly.

### 3.3. Identity Elements Often Suggest Base Results

When combining with an operation:

- Sum uses `0`.
- Product uses `1`.
- String concatenation uses the empty string.
- List concatenation uses the empty list.

These values are the **identity elements** of their respective combining operations. Choosing the right base case keeps the recursive step consistent with the combination operation.

### 3.4. Invalid Input Is Not an Arbitrary Base Case

A poor design:

```java
if (n <= 0) return 1L; // Silently treats (-10)! as 1.
```

If the contract defines `n!` only for `n>=0`, separate them:

```java
if (n < 0) throw new IllegalArgumentException("n < 0");
if (n == 0) return 1L;
```

**Input validation** decides whether data belongs to the domain. **The base case** decides which valid cases are solved directly. They are two distinct tasks.

### 3.5. The Base Case Must Be Checked Before the Recursive Call

A bug:

```java
long next = factorial(n - 1);
if (n == 0) return 1L;
return n * next;
```

The function already called `factorial(-1)` **before checking `n==0`**. The structure should place the base condition **before** constructing subproblems that could cross the boundary.

## 4. Recursive Step: Preserving the Relationship Between Problem and Subproblem

A recursive step typically has the form:

\[
f(x)=\operatorname{combine}\big(x,f(\operatorname{smaller}(x))\big).
\]

For a branching function:

\[
f(x)=\operatorname{combine}\big(f(x_1),f(x_2),\ldots\big).
\]

In both forms, we must answer:

1. **Does the subproblem have the same meaning as the original problem?**
2. **By what criterion is the input smaller?**
3. **How are subproblem results combined into the original result?**
4. **Are domain invariants preserved, avoiding skipped or duplicated data?**

### 4.1. List Decomposition Example

Sum from index `i` to the end of array `a`:

\[
\operatorname{sumFrom}(a,i)=
\begin{cases}
0,&i=|a|,\\
a_i+\operatorname{sumFrom}(a,i+1),&0\le i<|a|.
\end{cases}
\]

The recursive step shrinks the unprocessed portion from `length-i` down to `length-(i+1)`.

### 4.2. Tree Decomposition Example

Node count of a **finite, acyclic binary tree**:

\[
\operatorname{size}(\varnothing)=0,
\qquad
\operatorname{size}(\operatorname{Node}(l,r))
=1+\operatorname{size}(l)+\operatorname{size}(r).
\]

Each call processes a **strictly smaller subtree** than the root tree if the data is genuinely a finite tree. We must establish whether the structure shares nodes across branches; if it is a graph with cycles or shared references, calling like this may **double-count** or fail to terminate.

### 4.3. It Does Not Have to Decrease by One

Binary search splits an interval:

```text
[lo, hi)
    |
    v
mid = lo + (hi-lo)/2
    |
    +-- x < a[mid] --> [lo, mid)
    |
    +-- x > a[mid] --> [mid+1, hi)
```

The progress measure is the **interval length `hi-lo`**, not `lo` or `hi` individually. Each branch eliminates at least one position whenever the interval is non-empty.

### 4.4. The Recursive Step Must Decrease on All Branches

Example:

```java
if (n % 2 == 0) return f(n / 2);
return f(n); // Wrong: odd branch keeps n unchanged.
```

The function may terminate for many even `n`, yet gets stuck on odd numbers. In a branching algorithm, even **one non-progressing branch** can prevent the root call from terminating.

## 5. Termination Condition: Reasoning About Progress, Not "Hope"

A common way to prove termination is to choose a **ranking function / variant**:

\[
\mu:\mathrm{State}\rightarrow\mathbb N
\]

such that:

1. `\mu(s)` is always a **non-negative** integer on valid states.
2. Every continuing recursive call makes `\mu` **strictly decrease**.
3. When no smaller state exists under the condition, a base case returns a result.

Because there is no infinite strictly decreasing sequence of natural numbers, the calls must reach a base case in finitely many steps **assuming each step executes in finite time and nothing else hangs**.

### 5.1. Measure for `factorial(n)`

Choose:

\[
\mu(n)=n,\qquad n\in\mathbb N.
\]

For `n>0`, the subcall is `n-1` and:

\[
\mu(n-1)=n-1<n=\mu(n).
\]

When `n=0`, return immediately. Thus the algorithm **terminates logically** for `n>=0`, setting aside execution resource limits.

### 5.2. Measure for Array Sum

Choose:

\[
\mu(a,i)=|a|-i
\quad \text{with }0\le i\le |a|.
\]

If `i<length`, call `i+1`, and the measure decreases by exactly 1. When `i==length`, return 0.

### 5.3. Measure for Binary Search

Choose:

\[
\mu(lo,hi)=hi-lo.
\]

When `lo<hi`, `mid` lies in `[lo,hi)`; the next step selects `[lo,mid)` or `[mid+1,hi)`, both shorter than the original interval. If `lo>=hi`, stop as not found.

### 5.4. Measure for Tree Recursion

For a **finite tree**, pick the node count of the current tree or its structural height; each subtree has a smaller measure than the parent tree. Upon reaching `null`, return the base case. The assumption "finite, acyclic tree" is **part of the proof** and cannot be skipped if inputs come from arbitrary object graphs.

### 5.5. It Is Not Always a Single Simple Integer

An algorithm with a two-dimensional state can use **lexicographic order** on pairs of natural numbers `(a,b)`: decrease `a`, or keep `a` fixed and decrease `b`. Any other **well-founded relation** works as well, provided there is no infinite descending chain.

Still, in most introductory problems, a measure like `n`, `length-index`, `hi-lo`, or structure size suffices to verify the base case and recursive step.

### 5.6. Termination Does Not Imply Success

A function can terminate with:

- The right value.
- A wrong value due to a faulty base case or combine step.
- A deterministic exception for invalid input.
- An arithmetic overflow exception.

And a function can be **mathematically well-defined** yet fail to finish within stack/CPU bounds. We must distinguish **termination**, **partial correctness**, **total correctness**, and **resource feasibility**.

## 6. Two Obligations: Correct Result and Termination

For a recursive algorithm over domain `D`:

**Partial correctness**: If the algorithm terminates normally, the result satisfies the specification.

**Termination**: For every input in the promised domain, the algorithm performs finitely many steps.

**Total correctness**: The result is correct **and** the algorithm terminates in the computational model considered.

For a real Java program, we must also require **staying within resource limits** and handling arithmetic errors according to contract.

### 6.1. Induction Proof for the Sum `S(n)`

To prove `sumTo(n)` computes `1+2+...+n` on `n>=0`:

**Base case `n=0`:** The function returns 0, equal to the empty sum.

**Induction hypothesis:** Assume `sumTo(n-1)` returns the correct sum `1+...+(n-1)`.

**Inductive step:** The function returns `n + sumTo(n-1)`, which equals `1+...+(n-1)+n`.

**Termination:** Measure `\mu(n)=n` decreases by 1 down to 0.

This proof structure covers both **values** and **call paths**.

### 6.2. A Terminating Function That Is Wrong: Factorial with a Bad Base Case

```java
static long wrongFactorial(int n) {
    if (n < 0) throw new IllegalArgumentException();
    if (n == 0) return 0L;  // Wrong: should be 1.
    return n * wrongFactorial(n - 1);
}
```

Every non-negative input approaches 0, yet `wrongFactorial(3)` evaluates to 0 instead of 6. A test checking only "does not hang" will miss this bug.

### 6.3. A Function Right on Some Inputs That May Fail to Terminate

```java
static int wrongCountdown(int n) {
    if (n == 0) return 0;
    return wrongCountdown(n + 1);
}
```

For `n=0`, it returns 0. For `n>0`, the sequence grows and never hits the base case over natural numbers, even though Java's `int` can wrap around; the program still lacks a valid decreasing argument. For `n<0`, many inputs can reach 0, yet **there is no clear domain contract** and the increment goes the wrong way for positive numbers.

### 6.4. Checking Termination Independently of Combine Values

A function:

```java
static long brokenSum(int n) {
    if (n == 0) return 0;
    return n + brokenSum(n - 2);
}
```

reaches the base case for even non-negative `n`, yet for odd `n` goes through `1,-1,-3,...` and misses 0. **Decreasing `n` is not enough** if it can **skip past the base case**; we also need a domain invariant and matching base cases.

## 7. Tracing Calls: Descending to the Base and Returning Upward

A common reasoning mistake is imagining that a recursive function "runs bottom-up." In reality, when calling `factorial(4)`, calls **descend** to the base case first, and then **return values back up** in stack-frame order.

### 7.1. Calls and Results

```text
factorial(4)
  needs 4 * factorial(3)
             needs 3 * factorial(2)
                        needs 2 * factorial(1)
                                   needs 1 * factorial(0)
                                              returns 1
                                   returns 1 * 1 = 1
                        returns 2 * 1 = 2
             returns 3 * 2 = 6
  returns 4 * 6 = 24
```

We can picture two phases:

- **Descent:** Each frame waits for the subproblem's result.
- **Unwinding:** The base case returns a value, and frames complete their combination operations one by one.

### 7.2. Execution Table

| Step | Event | Known value |
|---:|---|---|
| 1 | Call `factorial(4)` | No result yet |
| 2 | Call `factorial(3)` | Frame 4 waiting |
| 3 | Call `factorial(2)` | Frame 3 waiting |
| 4 | Call `factorial(1)` | Frame 2 waiting |
| 5 | Call `factorial(0)` | Frame 1 waiting |
| 6 | Base case returns `1` | `0! = 1` |
| 7 | Frame `n=1` returns `1` | `1 × 1` |
| 8 | Frame `n=2` returns `2` | `2 × 1` |
| 9 | Frame `n=3` returns `6` | `3 × 2` |
| 10 | Frame `n=4` returns `24` | `4 × 6` |

### 7.3. What Information Does the Call Stack Keep?

With `return n * factorial(n-1)`, each frame must remember **the value `n`** and where to resume multiplying once the child call returns. The JVM stores this execution state on the **thread's stack** using the call stack mechanism.

```text
Stack before reaching factorial(0):

| factorial(1): needs to multiply 1 by child result |
| factorial(2): needs to multiply 2 by child result |
| factorial(3): needs to multiply 3 by child result |
| factorial(4): needs to multiply 4 by child result |
----------------------------------------------------
```

The number of simultaneous frames grows with depth. **The heap** may hold created objects/collections, yet moving an object onto the heap does not eliminate waiting call frames.

### 7.4. Printing Logs to Learn, Not Using Logs as the Algorithm

```java
static long traceFactorial(int n) {
    System.out.println("enter " + n);
    if (n == 0) {
        System.out.println("base 0");
        return 1L;
    }
    long sub = traceFactorial(n - 1);
    long result = Math.multiplyExact((long) n, sub);
    System.out.println("leave " + n + " = " + result);
    return result;
}
```

This function has **side effects** because it writes to the console and **lacks negative-input validation**; use it only for illustration with `0<=n<=20`. When building a pure core, remove logging from the calculation function, or turn the trace into a typed result data structure managed by the shell.

### 7.5. Multiple Branches and Call Trees

For naive Fibonacci:

```text
F(4)
├── F(3)
│   ├── F(2)
│   │   ├── F(1)
│   │   └── F(0)
│   └── F(1)
└── F(2)
    ├── F(1)
    └── F(0)
```

`F(2)` is computed **twice**, and many branches repeat when `n` is large. Recursion with a correct base case can still be **inefficient** if overlapping subproblems proliferate.

## 8. Factorial Example: From Formula to API Contract

Factorial is defined on non-negative integers:

\[
0!=1,\qquad
n!=n(n-1)!\quad(n\ge 1).
\]

A Java 8 implementation using `long`:

```java
static long factorial(int n) {
    if (n < 0 || n > 20) {
        throw new IllegalArgumentException(
                "factorial supports 0 <= n <= 20");
    }
    if (n == 0) {
        return 1L;
    }
    return Math.multiplyExact((long) n, factorial(n - 1));
}
```

### 8.1. Why Limit `n<=20`?

`20! = 2,432,902,008,176,640,000` fits in signed `long`, whereas `21! = 51,090,942,171,709,440,000` exceeds `Long.MAX_VALUE`.

Checking the input gives the API a **clear domain of definition** and prevents silent numeric overflow. `Math.multiplyExact` serves as an additional guard during actual multiplication.

### 8.2. Inductive Step

Assuming `factorial(n-1)` returns `(n-1)!` accurately, then:

\[
n\cdot \operatorname{factorial}(n-1)=n!,
\]

by definition. The base case is right and `n` decreases to 0.

### 8.3. Common Base Case Mistake

```java
if (n == 1) return 1L;
return n * factorial(n - 1);
```

This definition computes correctly for `n>=1` yet **fails to handle `0!`**. If the API promises to accept 0, an explicit base case for 0 must be included or `n==0` chosen instead.

### 8.4. "Same-Value" Mistake in the Recursive Step

```java
return n * factorial(n); // No progress.
```

A call that does not change its input; for `n>0`, measure `n` does not decrease, so the recursion loops infinitely in logic and will exhaust the stack in practice.

### 8.5. Proving Correctness Does Not Guarantee Large Values Will Run

Restricting `n<=20` keeps the example's maximum depth small and easy to control. If switching to `BigInteger` to compute factorial for `n` in the hundreds of thousands, the arithmetic will not overflow `long`, yet **recursion depth and computational resources** must still be evaluated separately.

## 9. Index-Based Recursion: Array Sum and Boundary Conditions

An array is a linear structure, so we can process the first element and then the rest. Instead of slicing/copying the array at each step, pass the **current index**.

```java
static long sumArray(int[] values) {
    Objects.requireNonNull(values, "values");
    return sumFrom(values, 0);
}

private static long sumFrom(int[] values, int index) {
    if (index == values.length) {
        return 0L;
    }
    return Math.addExact(
            (long) values[index],
            sumFrom(values, index + 1));
}
```

`Objects` must be imported from `java.util.Objects` when using this as a standalone snippet.

### 9.1. Base Case `index == length`

For an array of length `3`:

```text
index = 0 -> add values[0] then call 1
index = 1 -> add values[1] then call 2
index = 2 -> add values[2] then call 3
index = 3 -> return 0
```

`values[3]` is never accessed because the base case is **checked first**.

### 9.2. The Public Function Establishes the Invariant for the Private Helper

Helper `sumFrom` assumes:

\[
0\le index\le values.length.
\]

`sumArray` calls it with `index=0`, and each step increments by one only while less than `length`. Thus every call generated through the public API is valid.

If `sumFrom` were exposed as a public API accepting `index=-1` or `index>length` without validation, it could cause an array error or fail to stop as intended. **The public/private boundary helps preserve recursion invariants.**

### 9.3. Empty Array

When `values.length==0`, `sumFrom(values,0)` matches the base case immediately and returns `0`. This is an important test because it confirms **you do not need at least one element to start**.

### 9.4. Complexity

For `n` elements:

- **Time:** `O(n)`, since each element is processed once.
- **Call depth:** `O(n)`.
- **Auxiliary stack space:** `O(n)`.

An iterative version computes the same sum with **`O(1)` stack**, making it generally more practical for very large arrays.

### 9.5. Early Base Case Bug

```java
if (index == values.length - 1) return 0L;
```

This snippet **skips the last element**; for an empty array, the condition becomes `index == -1` and misses the base case entirely. Do not test only multi-element arrays; test empty, one-element, two-element arrays, and inputs with negative numbers.

## 10. Recursion on an Interval: Binary Search

Suppose an `int[]` array is **sorted in ascending order**. We want to return the index of an element equal to `target`, or `-1` if absent.

We choose a **half-open** interval `[lo,hi)`:

- `lo` is the starting index (**inclusive**).
- `hi` is the index past the end (**exclusive**).
- The interval length equals `hi-lo`.

### 10.1. Java 8 Code

```java
static int binarySearch(int[] sorted, int target) {
    Objects.requireNonNull(sorted, "sorted");
    return find(sorted, target, 0, sorted.length);
}

private static int find(
        int[] a, int target, int lo, int hi) {
    if (lo >= hi) {
        return -1; // Empty interval.
    }
    int mid = lo + (hi - lo) / 2;

    if (a[mid] == target) {
        return mid;
    }
    if (target < a[mid]) {
        return find(a, target, lo, mid);
    }
    return find(a, target, mid + 1, hi);
}
```

### 10.2. Three Correctness Conditions

1. **Precondition:** `sorted` is ascending, not an arbitrary array.
2. **Base:** `lo>=hi` means no elements remain to search.
3. **Progress:** Each branch discards at least one index; the new interval is **strictly smaller** than the previous one.

### 10.3. Why Compute `mid` Like This?

```java
int mid = lo + (hi - lo) / 2;
```

Unlike `(lo+hi)/2`, this expression avoids integer overflow from summing two large indices when `lo` and `hi` are large. Under the Java array invariant `0<=lo<=hi<=a.length`, `hi-lo` is non-negative and `mid` falls within the valid range whenever the interval is non-empty.

### 10.4. Non-Shrinking Interval Bug

A broken implementation:

```java
// Wrong when mid is not excluded:
return find(a, target, mid, hi);
```

For an interval of length `1`, `mid==lo`. If `target>a[mid]` and we recurse on `[mid,hi)`, the interval **does not change** and recursion loops forever. `mid+1` is required once we know the element at `mid` does not match.

### 10.5. Duplicates

If multiple elements equal `target`, the implementation may return **any valid matching position** encountered along the search path. It does **not promise** the first or last occurrence. Finding a **lower bound** or **upper bound** requires redesigning the invariant and termination condition.

### 10.6. Complexity

Each step cuts the interval length roughly in half, so:

\[
T(n)=T(\lfloor n/2\rfloor)+O(1)
=O(\log n).
\]

Additional frame count is `O(\log n)`. The **sorted array** precondition must not be overlooked: otherwise, discarding half of the interval could throw away the target element.

## 11. Structural Recursion: Immutable Binary Trees

Not every problem has a single numeric parameter `n`. Recursion over **self-referential data types** is especially natural:

```text
Tree =
    Empty
  | Node(value, leftTree, rightTree)
```

We can represent an empty tree with `null` in a simple Java example (or use an `Empty/Node` type to forbid `null` at the domain API). For a finite tree, each subtree is again a tree.

### 11.1. Counting Nodes

```java
static int countNodes(Node node) {
    if (node == null) return 0;
    return Math.addExact(
            1,
            Math.addExact(
                    countNodes(node.left()),
                    countNodes(node.right())));
}
```

`Node` is defined in the program in Section 12. The base case is **an empty tree has 0 nodes**; the recursive step is **1 current node + two subtrees**.

### 11.2. Height Measured by Node Count

```java
static int height(Node node) {
    if (node == null) return 0;
    return Math.addExact(
            1,
            Math.max(height(node.left()), height(node.right())));
}
```

An empty tree has height 0, and a leaf has height 1. If height is defined by **edge count**, the formula and base value must be adjusted accordingly.

### 11.3. Proving Termination on Trees

Choose `\mu(node) = number of nodes in the current subtree`. For a non-null node, `left` and `right` contain fewer nodes than the parent tree. Each branch shrinks down to `null`. Crucial assumption: the input is genuinely a **finite acyclic tree**, not an object graph with links back to ancestors.

### 11.4. Cyclic Graphs Are Not Trees

```text
A.left -> B
B.right -> A
```

If a traversal recurses across every link without tracking visited nodes, it can loop `A → B → A → ...`. Traversing a **graph** requires a `visited` set or cycle-detection strategy, along with a specification of whether shared nodes are counted once or multiple times.

### 11.5. Tree Recursion Branches Yet Remains Linear in Node Count

`countNodes` invokes two branches, yet on a tree **without shared nodes** where each node is visited exactly once:

- **Time:** `O(N)` for `N` nodes.
- **Stack:** `O(h)` for tree height `h`.

"Having two recursive calls" does not mean `O(2^N)` time. Naive Fibonacci repeats subproblems; traversing a genuine tree does not repeat nodes that way.

## 12. Complete Java 8 Program: Six Problems, Six Progress Measures

Save the entire listing below in a file named **`RecursionTerminationDemo.java`**. The program uses Java 8, requires no external libraries, and checks base cases, invalid inputs, concrete results, and termination on selected small inputs.

Each function has its own contract:

| Function | Base case | Decreasing measure |
|---|---|---|
| `factorial` | `n=0` | `n` |
| `sumArray` | `index=length` | `length-index` |
| `binarySearch` | interval `[lo,hi)` is empty | `hi-lo` |
| `gcdNonNegative` | `b=0` | `b` in calls with `b>0` |
| `powExact` | `exponent=0` | `exponent` |
| `countNodes`/`height` | null node | subtree size |

```java
import java.util.Arrays;
import java.util.Objects;

public final class RecursionTerminationDemo {
    private RecursionTerminationDemo() {}

    // 1) Factorial: n in [0, 20].
    static long factorial(int n) {
        if (n < 0 || n > 20) {
            throw new IllegalArgumentException(
                    "factorial supports 0..20");
        }
        if (n == 0) {
            return 1L;
        }
        return Math.multiplyExact(
                (long) n, factorial(n - 1));
    }

    // 2) Array sum: null check, traversal via index.
    // Array must remain stable while being traversed.
    static long sumArray(int[] values) {
        Objects.requireNonNull(values, "values");
        return sumFrom(values, 0);
    }

    private static long sumFrom(int[] a, int index) {
        if (index == a.length) {
            return 0L;
        }
        return Math.addExact(
                (long) a[index],
                sumFrom(a, index + 1));
    }

    // 3) Binary search: sorted ascending array, stable during search.
    // Returns a matching position or -1.
    static int binarySearch(int[] sorted, int target) {
        Objects.requireNonNull(sorted, "sorted");
        return find(sorted, target, 0, sorted.length);
    }

    private static int find(
            int[] a, int target, int lo, int hi
    ) {
        if (lo >= hi) {
            return -1;
        }
        int mid = lo + (hi - lo) / 2;
        if (a[mid] == target) {
            return mid;
        }
        if (target < a[mid]) {
            return find(a, target, lo, mid);
        }
        return find(a, target, mid + 1, hi);
    }

    // 4) Euclid: domain a,b >= 0; reject (0,0)
    // because GCD(0,0) is undefined in this API.
    static long gcdNonNegative(long a, long b) {
        if (a < 0L || b < 0L || (a == 0L && b == 0L)) {
            throw new IllegalArgumentException(
                    "gcd requires non-negative, not both zero");
        }
        return gcdStep(a, b);
    }

    private static long gcdStep(long a, long b) {
        if (b == 0L) {
            return a;
        }
        return gcdStep(b, a % b);
    }

    // 5) Exponentiation by squaring:
    // exponent >= 0; fail on long overflow.
    // Programming convention: base^0 = 1, including 0^0.
    static long powExact(long base, int exponent) {
        if (exponent < 0) {
            throw new IllegalArgumentException(
                    "Negative exponent");
        }
        if (exponent == 0) {
            return 1L;
        }

        long half = powExact(base, exponent / 2);
        long squared = Math.multiplyExact(half, half);

        if ((exponent & 1) == 0) {
            return squared;
        }
        return Math.multiplyExact(base, squared);
    }

    // 6) Immutable binary tree.
    static final class Node {
        private final int value;
        private final Node left;
        private final Node right;

        Node(int value, Node left, Node right) {
            this.value = value;
            this.left = left;
            this.right = right;
        }

        int value() { return value; }
        Node left() { return left; }
        Node right() { return right; }
    }

    static int countNodes(Node root) {
        if (root == null) {
            return 0;
        }
        int left = countNodes(root.left());
        int right = countNodes(root.right());
        return Math.addExact(1, Math.addExact(left, right));
    }

    static int height(Node root) {
        if (root == null) {
            return 0;
        }
        return Math.addExact(
                1,
                Math.max(
                        height(root.left()),
                        height(root.right())));
    }

    static long sumTree(Node root) {
        if (root == null) {
            return 0L;
        }
        return Math.addExact(
                (long) root.value(),
                Math.addExact(
                        sumTree(root.left()),
                        sumTree(root.right())));
    }

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static void checkEquals(
            long expected, long actual, String label
    ) {
        if (expected != actual) {
            throw new AssertionError(
                    label + ": expected " + expected
                            + ", actual " + actual);
        }
    }

    public static void main(String[] args) {
        // Factorial base cases and known values.
        checkEquals(1L, factorial(0), "0!");
        checkEquals(1L, factorial(1), "1!");
        checkEquals(120L, factorial(5), "5!");
        checkEquals(2_432_902_008_176_640_000L,
                factorial(20), "20!");

        boolean invalidFactorial = false;
        try {
            factorial(-1);
        } catch (IllegalArgumentException expected) {
            invalidFactorial = true;
        }
        check(invalidFactorial, "Reject negative n");

        boolean factorialOutOfRange = false;
        try {
            factorial(21);
        } catch (IllegalArgumentException expected) {
            factorialOutOfRange = true;
        }
        check(factorialOutOfRange, "Reject 21!");

        // SumArray: empty, singleton, with negatives.
        checkEquals(0L, sumArray(new int[0]), "Empty sum");
        checkEquals(7L, sumArray(new int[] {7}), "Singleton sum");
        int[] values = {3, -8, 12, 5};
        int[] original = values.clone();
        checkEquals(12L, sumArray(values), "Mixed sum");
        check(Arrays.equals(values, original),
                "No input mutation");

        // Binary search: empty interval, present/absent.
        checkEquals(-1L, binarySearch(new int[0], 8),
                "Empty search");
        int[] sorted = {1, 3, 5, 7, 9};
        checkEquals(2L, binarySearch(sorted, 5),
                "Found middle");
        checkEquals(0L, binarySearch(sorted, 1),
                "Found first");
        checkEquals(4L, binarySearch(sorted, 9),
                "Found last");
        checkEquals(-1L, binarySearch(sorted, 6),
                "Missing value");
        int[] duplicates = {1, 2, 2, 2, 3};
        int found = binarySearch(duplicates, 2);
        check(found >= 0 && found < duplicates.length
                        && duplicates[found] == 2,
                "Find one matching duplicate");

        // GCD: base case b=0, Euclidean step.
        checkEquals(6L, gcdNonNegative(54L, 24L),
                "gcd 54,24");
        checkEquals(54L, gcdNonNegative(54L, 0L),
                "gcd 54,0");
        checkEquals(24L, gcdNonNegative(0L, 24L),
                "gcd 0,24");
        boolean invalidGcd = false;
        try {
            gcdNonNegative(0L, 0L);
        } catch (IllegalArgumentException expected) {
            invalidGcd = true;
        }
        check(invalidGcd, "Reject gcd(0,0) policy");

        // Power: even/odd branches, negative base.
        checkEquals(1L, powExact(9L, 0), "Power base case");
        checkEquals(1L, powExact(0L, 0), "0^0 convention");
        checkEquals(1_024L, powExact(2L, 10), "2^10");
        checkEquals(-8L, powExact(-2L, 3), "(-2)^3");
        boolean overflow = false;
        try {
            powExact(Long.MAX_VALUE, 2);
        } catch (ArithmeticException expected) {
            overflow = true;
        }
        check(overflow, "Power overflow");

        // Finite tree:       7
        //                   / \
        //                  3  11
        //                    /
        //                   9
        Node tree = new Node(
                7,
                new Node(3, null, null),
                new Node(11,
                        new Node(9, null, null),
                        null)
        );
        checkEquals(0L, countNodes(null), "Empty tree size");
        checkEquals(0L, height(null), "Empty tree height");
        checkEquals(4L, countNodes(tree), "Tree size");
        checkEquals(3L, height(tree), "Tree height");
        checkEquals(30L, sumTree(tree), "Tree sum");

        // Repeatability with stable input content.
        checkEquals(countNodes(tree), countNodes(tree),
                "Repeatable tree traversal");
        checkEquals(sumArray(values), sumArray(values),
                "Repeatable sum on unchanged input");

        System.out.println(
                "PASS: base cases, recursive steps, termination");
    }
}
```

### 12.1. Compiling and Running

```bash
javac -encoding UTF-8 RecursionTerminationDemo.java
java RecursionTerminationDemo
```

If all checks pass:

```text
PASS: base cases, recursive steps, termination
```

### 12.2. Why Use `private` for Index-Based Helpers?

`sumFrom` and `find` carry invariants **established by the public function**: valid intervals and indices. Callers do not need (and should not be able) to pass `lo=-10` or `index>length` themselves. Structuring the API this way closes off part of the invalid state space.

### 12.3. Do Not Treat Arrays as Immutable

`int[]` is mutable data. The sample **does not mutate the array**, yet requires the caller not to modify it **while traversal is running**. If a stable snapshot against concurrent modifications is required, you must design ownership, synchronization, or copying from a stable source; `clone()` does not automatically produce an atomic snapshot if the source is being mutated unsynchronized.

### 12.4. Why Does `gcdNonNegative` Take Non-Negative Inputs?

`Math.abs(Long.MIN_VALUE)` cannot be represented as a positive `long`; mechanically calling `Math.abs` can produce negative or incorrect results. Explicitly restricting the domain to `a,b>=0` avoids this bug, and `a%b` with `b>0` yields a remainder `0<=r<b`.

### 12.5. The `0^0=1` Convention Here

In many programming contexts and discrete algebra, **`base^0=1` is chosen for all bases, including 0**, preserving the multiplicative identity and exponentiation rules. Analytic contexts may treat `0^0` as indeterminate or examine limits; an API should **declare its convention** rather than assuming all fields agree.

### 12.6. Using `Math.multiplyExact`/`Math.addExact`

These two methods throw `ArithmeticException` when `long`/`int` operations overflow at the call sites where they are used. Termination of recursion does not mean finite-width numeric operations produce exact mathematical results outside their range; this is a **separate arithmetic contract**.

### 12.7. What Do Tests Prove?

The checks verify outputs on **a finite set of concrete examples**, including base cases and several boundaries. They **are not by themselves a mathematical proof** that all valid inputs terminate. Decreasing-measure arguments and induction complement tests; conversely, tests on the JVM uncover execution issues such as overflow or environment limits that an abstract proof might ignore.

## 13. Tail Recursion: Does the Last Call Avoid Stack Overflow?

A function exhibits **tail recursion** when the recursive call is the very last operation along the relevant execution path; after the subproblem returns, **no other computation remains in the current frame**.

Compare:

```java
// Not tail form: still must multiply after subcall returns.
static long factorialRegular(int n) {
    if (n == 0) return 1L;
    return n * factorialRegular(n - 1);
}

// Tail form: product is passed in accumulator.
static long factorialTail(int n, long acc) {
    if (n == 0) return acc;
    return factorialTail(n - 1, acc * n);
}
```

Both snippets **assume domain `n>=0`** and do not handle overflow; they merely illustrate call position. A complete public API must validate inputs and enforce an arithmetic policy like `factorial` in Section 12.

### 13.1. Idea of the Accumulator

For `factorialTail(4,1)`:

```text
factorialTail(4, 1)
 -> factorialTail(3, 4)
 -> factorialTail(2, 12)
 -> factorialTail(1, 24)
 -> factorialTail(0, 24)
 -> 24
```

Instead of holding `n` in each frame to multiply on the way back up, we pass the **accumulated product** in parameter `acc`. This often makes the invariant clear:

> `acc` holds the processed part of the product, while `n` indicates the remaining unprocessed part.

### 13.2. Java 8 **Does Not Guarantee Tail-Call Optimization**

A critical practical point: standard Java/JVM provides no language guarantee that a recursive call in tail position will be replaced by a loop or **reuse the stack frame**. Therefore, on Java 8:

```java
return factorialTail(n - 1, nextAcc);
```

can still grow the call stack linearly with `n` and throw `StackOverflowError` on sufficiently deep inputs. Rewriting as tail recursion **is not a guaranteed fix** for stack overflow in Java.

### 13.3. Converting Tail Recursion to a Loop

```java
static long factorialLoop(int n) {
    if (n < 0 || n > 20) {
        throw new IllegalArgumentException("n out of range");
    }
    long acc = 1L;
    for (int i = n; i > 0; i--) {
        acc = Math.multiplyExact(acc, (long) i);
    }
    return acc;
}
```

The iterative function expresses the exact same accumulator invariant while using **O(1) auxiliary stack**, making it safer if depth could be large.

### 13.4. Tail Recursion Aids Reasoning Even Without Optimization

Making accumulated state an explicit parameter clarifies data flow and invariants. On the JVM, however, **choose the right execution mechanism**: a loop, a data structure with its own stack, a fold, or a properly designed trampoline representation.

### 13.5. What Is a Trampoline?

A *trampoline* turns successive recursive calls into a sequence of **computation steps returned as data**, then runs them in an outer loop. Conceptual example:

```text
Step<A> =
    Done(A)
  | More(() -> Step<A>)

while current is More:
    current = thunk.get()

return Done.value
```

This is a **model**, not directly runnable Java 8 code. It can avoid linear call stack growth if every recursive step is **deferred into a thunk** rather than called eagerly. In return, it incurs allocations, dispatch overhead, and a need for error/cancellation handling; do not assume a trampoline is automatically faster or necessary for every recursive function.

## 14. Fibonacci: Having Enough Base Cases Can Still Be Too Slow

Fibonacci:

\[
F(0)=0,\qquad F(1)=1,\qquad
F(n)=F(n-1)+F(n-2)\ (n\ge2).
\]

A naive version:

```java
static long fibNaive(int n) {
    if (n < 0 || n > 30) {
        throw new IllegalArgumentException("demo n in 0..30");
    }
    if (n == 0) return 0L;
    if (n == 1) return 1L;
    return Math.addExact(
            fibNaive(n - 1), fibNaive(n - 2));
}
```

### 14.1. Base Cases and Measure Are Still Valid

Each branch calls `n-1` or `n-2` when `n>=2`. Both are smaller than `n` and non-negative, so the recursion terminates in the mathematical model.

### 14.2. The Issue Is Overlapping Subproblems

`F(40)` repeatedly recomputes `F(38)`, `F(37)`, and smaller values. The naive version's call count grows exponentially:

\[
T(n)=T(n-1)+T(n-2)+O(1)
=\Theta(\varphi^n),
\]

with `\varphi=(1+\sqrt5)/2`. Meanwhile, the **maximum depth** is only `O(n)`. Distinguish **call count** from **stack depth**.

### 14.3. Memoization Reduces Duplicated Work

```java
static long fibMemo(int n) {
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException("n in 0..92");
    }
    long[] memo = new long[n + 1];
    java.util.Arrays.fill(memo, -1L);
    return fibMemoStep(n, memo);
}

private static long fibMemoStep(int n, long[] memo) {
    if (memo[n] != -1L) {
        return memo[n];
    }
    if (n <= 1) {
        memo[n] = n;
        return memo[n];
    }
    memo[n] = Math.addExact(
            fibMemoStep(n - 1, memo),
            fibMemoStep(n - 2, memo));
    return memo[n];
}
```

This version stores each `F(k)` in a local array to avoid recomputing it:

- **Time:** `O(n)` over the bounded domain.
- **Memory:** `O(n)` for memoization and `O(n)` max stack depth.
- **Range:** `F(92)` fits in signed `long`; `F(93)` overflows `long`.

### 14.4. Does Local Mutation Necessarily Break Purity?

The `memo` array is mutable, yet it is **created privately inside each `fibMemo` call** and never returned or shared; for the same valid `n`, the function returns the same result with no external effects. This is an example of **encapsulated local mutation** used to reduce computational cost.

However, if `memo` becomes a static mutable cache shared across threads, ownership, concurrency, and invalidation policies must be addressed separately. Do not assume that using a mutable `Map`/array inside a helper automatically invalidates all FP reasoning at the API layer.

### 14.5. A Loop Also Eliminates the Stack

```java
static long fibIterative(int n) {
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException("n in 0..92");
    }
    long a = 0L;
    long b = 1L;
    for (int i = 0; i < n; i++) {
        long next = Math.addExact(a, b);
        a = b;
        b = next;
    }
    return a;
}
```

**Caution:** the loop version above has a boundary bug at `n=92` because it computes an extra `F(93)` on the **final update** and can overflow, even though `F(92)` itself fits in `long`. This shows why picking a **correct loop termination condition** alone is not enough: invariants and intermediate values must also remain within the numeric domain. Fixed version:

```java
static long fibIterativeSafe(int n) {
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException("n in 0..92");
    }
    if (n == 0) return 0L;
    long prev = 0L;
    long current = 1L;
    for (int i = 2; i <= n; i++) {
        long next = Math.addExact(prev, current);
        prev = current;
        current = next;
    }
    return current;
}
```

The final function has **`O(n)` time and `O(1)` stack**, computing only up to `F(n)`. Showing the boundary bug reminds us that **termination, result correctness, and overflow must all be checked independently**.

## 15. Mutual Recursion: Termination Condition Across the Whole Cycle

Two functions can call each other:

```java
static boolean isEven(int n) {
    if (n < 0) throw new IllegalArgumentException();
    if (n == 0) return true;
    return isOdd(n - 1);
}

static boolean isOdd(int n) {
    if (n < 0) throw new IllegalArgumentException();
    if (n == 0) return false;
    return isEven(n - 1);
}
```

### 15.1. Shared Measure Argument

Choose `\mu(n)=n` for **both functions**. Each step alternates from `isEven(n)` to `isOdd(n-1)` or vice versa; `n` decreases, and base case 0 exists on **both sides**.

```text
isEven(3)
 -> isOdd(2)
 -> isEven(1)
 -> isOdd(0)
 -> false
```

### 15.2. If One Function Fails to Decrease

```java
static boolean badEven(int n) {
    if (n == 0) return true;
    return badOdd(n);
}

static boolean badOdd(int n) {
    if (n == 0) return false;
    return badEven(n);
}
```

For `n>0`, the call pair returns to its starting state: `badEven(n) → badOdd(n) → badEven(n)`. Even though **each function** has a base case, no measure decreases across the cycle. This is an example of a **termination bug in a multi-function system**.

### 15.3. Should Two Recursive Functions Be Used to Check Parity?

In production Java, `n % 2 == 0` is simpler, has no recursion overhead, and works for negative numbers too under mathematical parity rules. Mutual recursion here teaches **joint reasoning across multiple functions**, not a recommendation to replace arithmetic operators with it.

## 16. Recursion on Immutable Data Structures and Fold

A list can be defined recursively:

```text
List<A> = Empty | Cons(head:A, tail:List<A>)
```

Sum of a list:

\[
\operatorname{sum}(Empty)=0,
\]

\[
\operatorname{sum}(Cons(x,xs))
=x+\operatorname{sum}(xs).
\]

This function has three clear parts:

- **Base:** Empty → 0.
- **Step:** add head to the sum of tail.
- **Measure:** number of elements in the list decreases by 1 through tail.

### 16.1. The Recursive Pattern Becomes a Fold

Replace addition with a general combining operation:

\[
\operatorname{foldRight}(Empty,z,f)=z,
\]

\[
\operatorname{foldRight}(Cons(x,xs),z,f)
=f\big(x,\operatorname{foldRight}(xs,z,f)\big).
\]

`z` is the base value; `f` is the combining function. Many recursive algorithms on lists can be viewed as a form of **fold**. This allows **reusing the traversal skeleton** instead of rewriting base/step logic for every calculation.

### 16.2. Fold Does Not Eliminate All Termination Conditions

A recursive `foldRight` implementation can still consume `O(n)` stack depending on how it is implemented. In Java 8, `Stream.reduce` or a loop over a collection may suit very large lists better. The name `fold` does not guarantee freedom from stack overflow, imply lazy evaluation, or permit non-associative operations in parallel reductions.

### 16.3. Combining with Higher-Order Functions

```java
static <A, R> R foldRight(
        java.util.List<A> list,
        int index,
        R base,
        java.util.function.BiFunction<A, R, R> combine
) {
    if (index == list.size()) return base;
    return combine.apply(
            list.get(index),
            foldRight(list, index + 1, base, combine));
}
```

This is an **instructional skeleton** for a `List` with efficient random access (e.g., `ArrayList`). If called with an invalid index or if the list is modified during traversal, the contract breaks; for `LinkedList`, `get(index)` can cost `O(n)` per step, making total time `O(n^2)`. Stack remains `O(n)`.

Example:

```java
java.util.List<Integer> nums =
        java.util.Arrays.asList(2, 3, 4);

int sum = foldRight(nums, 0, 0, Integer::sum);
int product = foldRight(nums, 0, 1, (x, acc) -> x * acc);
// sum=9, product=24 on these small numbers.
```

**Warning:** generic fold over `Integer` has Java `int` overflow semantics; if exact arithmetic is required, use an appropriate type or `Math.addExact`/`Math.multiplyExact`. An abstract pattern does not choose the domain's arithmetic policy on its own.

### 16.4. Recursion and Immutable Data

An immutable tree/list prevents subproblems from being mutated unexpectedly elsewhere during processing. Even so, a `foldRight` call can still receive a `combine` callback that reads global state or performs I/O. **Immutability of input** and **purity of callbacks** are two separate assumptions.

## 17. Stack Depth Differs from Call Count and Runtime

When analyzing recursion, measure at least three quantities:

1. **Call count:** Total number of times a function or its subcalls are invoked.
2. **Maximum depth:** Number of unreturned calls active simultaneously along one path from root to leaf.
3. **Work per call:** Number of operations, allocations, copies, I/O, or extra traversals.

They do not always grow at the same rate.

### 17.1. Comparison Table

| Algorithm | Call count / time | Stack depth | Notes |
|---|---|---|---|
| Factorial decreasing by 1 | `O(n)` | `O(n)` | One subproblem per step |
| Index-based array sum | `O(n)` | `O(n)` | One element per step |
| Binary search | `O(log n)` | `O(log n)` | Calls only one half of the interval |
| Euclidean GCD | `O(log M)` under normal bounds, `M=max(a,b)` | `O(log M)` | Remainder shrinks fast, not necessarily by one |
| Naive Fibonacci | `\Theta(\varphi^n)` | `O(n)` | Many overlapping subproblems |
| Memoized Fibonacci | `O(n)` | `O(n)` | Uses a memo table for results |
| Unshared tree node count | `O(N)` | `O(h)` | `N` nodes, `h` height |
| Skewed tree traversal | `O(N)` | `O(N)` | One long chain of nodes |
| Exponentiation by squaring | `O(log e)` for `e>0` | `O(log e)` | One call with `e/2` |

For `gcd`, a precise statement is that the number of Euclidean steps has a logarithmic bound in the **magnitude of the positive numbers**; the table uses `M` for simple comparison. For input `(0,0)`, the lesson chooses to reject before recursing.

### 17.2. A Two-Branch Tree Does Not Automatically Mean Exponential Complexity

`countNodes(left)+countNodes(right)` makes two recursive calls, yet if the two subtrees **do not share nodes**, total visited nodes is just `N`. By contrast, naive Fibonacci computes `F(k)` multiple times across different branches, so call count can grow exponentially.

### 17.3. Cost of Constructing Substructures at Every Call

An algorithm:

```java
// Pseudocode, slicing array at each step:
return first(array) + sum(copyOfRange(array, 1, length));
```

can spend `O(n^2)` time **due to copying**, even with only `n` recursive calls. Using an **index** or a structure with an efficient tail operation avoids unnecessary copying. Complexity must include the work to construct subproblems, not just the number of calls.

## 18. StackOverflowError: Resource Limit vs. Non-Termination

A program can have a perfect decreasing measure and still throw `StackOverflowError` on the JVM:

```java
static int countdown(int n) {
    if (n == 0) return 0;
    return countdown(n - 1);
}
```

For `n>=0`, the algorithm mathematically counts down to 0 in finitely many steps. Yet if `n` is large enough, the frame count can exceed the thread's stack limit **before reaching the base case**.

### 18.1. Why Can't We Say "Having a Base Case Makes It Safe"?

Stack limits depend on:

- JVM configuration and per-thread stack size.
- Compiler/JIT optimization level.
- Frame layout/type and the existing call chain.
- Libraries/components invoked inside the recursion.

**There is no single fixed depth threshold** valid across every machine, JDK, platform, or existing call stack.

### 18.2. Do Not Use `StackOverflowError` as a Termination Mechanism

An anti-pattern:

```java
try {
    infiniteRecursion();
} catch (StackOverflowError error) {
    // Treat as having processed all data: WRONG.
}
```

`StackOverflowError` is a serious resource error and does not prove the problem finished processing. It can leave the program in an inconsistent/unreliable state and is not a valid business signal.

### 18.3. Distinguishing Infinite Loops from Stack Overflow

- **Logical non-termination:** No decreasing-measure proof; a state can repeat forever or move away from the base.
- **Logical termination, stack overflow:** Mathematically finitely many calls, yet too deep for the current JVM.
- **Logical termination, too slow:** Naive Fibonacci takes exponential time and will not finish in acceptable time.
- **Terminating, wrong result:** Faulty base case or combination operation.

Each failure requires a different fix.

### 18.4. Choosing an Implementation by Expected Depth

If input length can reach millions of elements:

```java
static long sumLoop(int[] values) {
    Objects.requireNonNull(values, "values");
    long total = 0L;
    for (int value : values) {
        total = Math.addExact(total, (long) value);
    }
    return total;
}
```

A loop takes `O(n)` time and `O(1)` auxiliary stack. It still has an explicit arithmetic policy, performs no I/O, does not mutate the array, and behaves deterministically on a stable array.

### 18.5. Traversing Deep Trees with an Explicit Stack

For very deep binary trees, a `Deque<Node>` on the heap can manage pending nodes. This shifts management responsibility from the **JVM's implicit call stack** to an **explicit data structure**; it does not reduce total memory to zero, yet avoids thread-stack call-depth limits.

A node-counting traversal example:

```java
static int countNodesIterative(Node root) {
    if (root == null) return 0;
    java.util.Deque<Node> stack =
            new java.util.ArrayDeque<>();
    stack.push(root);
    int count = 0;

    while (!stack.isEmpty()) {
        Node node = stack.pop();
        count = Math.addExact(count, 1);
        if (node.right() != null) {
            stack.push(node.right());
        }
        if (node.left() != null) {
            stack.push(node.left());
        }
    }
    return count;
}
```

This example uses `Node` from the program in Section 12. For a genuine tree without shared nodes or cycles, the result matches `countNodes`. For cyclic graphs, even an explicit stack still needs an appropriate `visited` policy.

## 19. Common Termination-Condition Mistakes

| Anti-pattern | Why dangerous? | Fix |
|---|---|---|
| No base case | No branch returns directly | Identify the smallest case per specification |
| Unreachable base case | Recursive step moves the wrong way | Choose a decreasing measure |
| Base case returns wrong value | Stops, yet computes wrong result | Derive from identity element/definition |
| Only handles `n==1` | Misses `n=0` or negative numbers | Clarify input domain and base cases |
| `return f(n)` | Does not decrease measure | Transition to a smaller state |
| `return f(n-2)` with base `n==0` | Odd `n` skips past 0 | Add matching base case or adjust step |
| `index > length` instead of `==length` | Can read out-of-bounds element | Maintain invariant `0<=index<=length` |
| Binary search uses `mid` on right branch | Interval may fail to shrink | Use `mid+1` once `a[mid]` is excluded |
| Two-branch problem, one branch fails to decrease | Root call can hang | Prove decrease for **every branch** |
| Traversing cyclic object graph as a tree | Revisits old nodes infinitely | Check structure / track `visited` |
| Negative input unvalidated | `n>=0` measure does not apply | Define domain and raise error |
| Multiplication overflows | Returns wrong value despite stopping | Use suitable numeric type/overflow policy |
| Assuming tail recursion is optimized | Java can still overflow the stack | Use loop/trampoline when needed |
| Naive Fibonacci on large `n` | Exponential recomputation of subproblems | Memoization / iteration |
| "Catching" `StackOverflowError` as a result | Algorithm did not finish | Choose a suitable algorithm upfront |

### 19.1. When a Bug Occurs, Check the **Measure** First

If a function loops infinitely, do not rush to add a defensive `if`. Write out a concrete call trace:

```text
f(5) -> f(3) -> f(1) -> f(-1) -> ...
```

Then ask:

1. Which measure was supposed to decrease?
2. Is it always non-negative?
3. Which base case should have stopped at `n=1` or before crossing 0?
4. Are out-of-domain inputs failing to be rejected?

A condition that patches **one failing example** is not yet a correctness proof for the entire domain.

### 19.2. Check "Valid Before Calling"

If a recursive call accesses `a[index]`, verify that:

- `index` is within valid bounds when read.
- The base case handles the empty region before any read.
- Index updates do not overflow or move the wrong way.
- Subcalls preserve the invariant.

Boundary bugs typically surface first on empty or single-element inputs.

## 20. Reusable Termination-Proof Procedure

For any new recursive function, walk through these steps.

### Step 1 — Define the Data Domain

For example:

```text
n in N0
0 <= index <= array.length
0 <= lo <= hi <= array.length
Finite, acyclic Tree
```

If inputs might not belong to the domain, decide whether to **validate or return an error** rather than silently assuming validity.

### Step 2 — Write the Base Case and Direct Result

```text
factorial(0) -> 1
sumFrom(a, length) -> 0
search(a, lo, hi) when lo >= hi -> -1
countNodes(null) -> 0
```

Ask: "Is this the exact result per the specification when **nothing remains to process**?"

### Step 3 — Choose Smaller Subproblems

```text
n       -> n - 1
index   -> index + 1
[lo,hi) -> [lo,mid) or [mid+1,hi)
tree    -> tree.left and tree.right
```

"Smaller" needs a **definition**, not just intuition.

### Step 4 — Choose a Ranking Function

```text
mu(n)          = n
mu(array,index)= length - index
mu(lo,hi)      = hi - lo
mu(tree)       = number of nodes in tree
```

State explicitly that `mu>=0` on the valid domain.

### Step 5 — Prove Strict Decrease

For every non-base recursive call, prove:

\[
0\le \mu(child)<\mu(parent).
\]

If there are multiple branches, check **each branch**. If one branch leaves the measure unchanged, find a different meaningful measure or fix the algorithm.

### Step 6 — Prove Result Correctness Unwinding Upward

Assume child calls return correct results. Check whether `combine` produces the right parent result. This is **induction on correctness**, which cannot be replaced by a decreasing-measure proof.

### Step 7 — Check Execution Model Limits

In Java:

- Can depth exceed call stack limits?
- Is the call count too large in time?
- Can `int/long` overflow?
- Is copying collections at each frame wasting memory?
- Can mutable/concurrent data sources destabilize invariants?

If the problem runs on large data, consider a loop or a shallower data structure. **A termination proof is necessary, yet insufficient for practical feasibility.**

## 21. Systematic Testing of Base Cases and Progress

Tests should **categorize cases** rather than trying only "happy-path" inputs.

### 21.1. Test Matrix

| Category | Test case | What to verify |
|---|---|---|
| Direct base case | `factorial(0)` | Returns 1, no further calls |
| Right after base | `factorial(1)` | Multiplication step works |
| Small value | `factorial(5)` | 120 |
| Arithmetic boundary | `factorial(20)`, `factorial(21)` | 20! succeeds, 21 rejected |
| Out of domain | `factorial(-1)` | Input error reported |
| Empty structure | Empty array, empty tree | Base sum/count/height |
| Single element | `sumArray([7])` | Does not drop last item |
| Negative values | `sumArray([3,-8,12,5])` | 12 |
| Empty interval | Binary search on empty array | -1 |
| Single element found | `binarySearch([5],5)` | 0 |
| Single element missing | `binarySearch([5],4)` | -1 |
| First/last element | Find 1 or 9 in `[1,3,5,7,9]` | Exact index |
| Duplicate keys | `[1,2,2,2,3]` | Returned index contains 2 |
| GCD base | `gcd(54,0)` | 54 |
| GCD zero input | `gcd(0,24)` | 24 |
| Undefined GCD | `gcd(0,0)` | Rejection policy |
| Skewed tree | One-sided chain of nodes | Correct count/height |
| Balanced tree | Two branches with many nodes | No branch skipped |

### 21.2. Testing Base Reachability with Symmetric Examples

For index-based array sum, test:

```text
[]        -> 0
[7]       -> 7
[7, 8]    -> 15
[-3, 3]   -> 0
```

If the base case used `index == length-1`, empty/single-element tests will quickly expose the bug. If the step used `index+2`, two/three-element tests will expose skipped elements.

### 21.3. Testing the Measure with Instrumentation in a Test Environment

To inspect a concrete case, you can log the sequence of inputs:

```text
binarySearch:
  [0, 9) length 9
  [5, 9) length 4
  [5, 7) length 2
  [5, 6) length 1
  base / found
```

Verify `length` decreases. However, logging a few inputs **does not prove** every path decreases; an inequality argument over `lo,mid,hi` is still required.

### 21.4. Testing Against an Independent Oracle

The expectation `12` for `sumArray([3,-8,12,5])` must come from manual addition or a simple independent implementation, not from running `sumArray` itself to generate expected outputs. Likewise, `factorial(5)=120`, `gcd(54,24)=6`, and tree node counts should be verified independently.

### 21.5. Property-Based Testing

On bounded, overflow-free domains:

- `factorial(n) = n × factorial(n-1)` for `1<=n<=20`.
- `sumArray(concat(a,b)) = sumArray(a)+sumArray(b)` when arithmetic fits within the domain.
- If `binarySearch(a,x)` returns `i>=0`, then `a[i]==x`.
- If `binarySearch` returns `-1` on a sorted array, no element equals `x`.
- `gcd(a,b)` divides both for `a,b>=0`, not both zero; the "greatest" property is tested further with a suitable oracle.
- `countNodes(new Node(v,l,r)) = 1+countNodes(l)+countNodes(r)` on finite trees.
- `height(root)>=0`, and for non-null nodes `height(root)>height(left/right)` under node-count height.

**Do not assert properties on out-of-domain inputs** without expecting exceptions; with finite arithmetic, tests must account for overflow on the expected side as well as the actual side.

### 21.6. Testing Cannot Prove Stack Safety Across All JVMs

A `sumArray` test passing on 100 elements does not mean the recursive version is safe for 10 million elements. JVM resources, thread stack depths, and call shapes vary. Analyze `O(depth)` and choose a solution with realistic bounds.

## 22. Guided Practice: Palindrome Check

**Problem statement.** Given a string consisting only of ASCII characters, check whether it reads the same left-to-right and right-to-left, such as `"abba"` and `"racecar"`. Accept the empty string as a palindrome; **be case-sensitive** and do not strip whitespace. The first constraint is a simplifying choice to keep focus on termination conditions.

### 22.1. Stage A — Define Domain and Result

Input `text`:

- Must not be `null`.
- Consists only of ASCII characters (each character code from `0` to `127`).
- No case normalization or Unicode handling needed.

Result is a `boolean`:

```text
""         -> true
"a"        -> true
"abba"     -> true
"abcba"    -> true
"abca"     -> false
"Aa"       -> false
"a b a"    -> true (since symmetric positions match)
```

### 22.2. Stage B — Choose State Representation

Instead of creating a new substring at each step, choose two indices:

```text
lo: first character under inspection (inclusive)
hi: position after the last character under inspection (exclusive)
```

The interval being processed is `[lo,hi)`, with the invariant:

\[
0\le lo\le hi\le text.length().
\]

### 22.3. Stage C — Base Case

If the interval has 0 or 1 character left, there are no symmetric pairs left to compare:

```java
if (hi - lo <= 1) {
    return true;
}
```

This is the **right base case per specification**: an empty or single-character string is always a palindrome.

### 22.4. Stage D — Recursive Step

If at least two characters remain:

1. Compare `text.charAt(lo)` and `text.charAt(hi-1)`.
2. If different, return `false` immediately (no recursive call needed).
3. If equal, the remaining subproblem is `[lo+1,hi-1)`.

```java
private static boolean palindromeStep(
        String text, int lo, int hi
) {
    if (hi - lo <= 1) {
        return true;
    }
    if (text.charAt(lo) != text.charAt(hi - 1)) {
        return false;
    }
    return palindromeStep(text, lo + 1, hi - 1);
}
```

### 22.5. Stage E — Termination Proof

Choose:

\[
\mu(lo,hi)=hi-lo.
\]

A recursive call happens only when `hi-lo>=2`. The new interval is:

\[
(hi-1)-(lo+1)=(hi-lo)-2.
\]

Thus the measure decreases by exactly 2, stays non-negative, and reaches length 0 or 1 in finitely many steps. When a mismatched pair is found, the function also **terminates early** with `false`.

### 22.6. Stage F — Complete Java 8 API

```java
public final class AsciiPalindrome {
    private AsciiPalindrome() {}

    public static boolean isPalindrome(String text) {
        java.util.Objects.requireNonNull(text, "text");

        for (int i = 0; i < text.length(); i++) {
            if (text.charAt(i) > 127) {
                throw new IllegalArgumentException(
                        "Only ASCII is supported");
            }
        }
        return check(text, 0, text.length());
    }

    private static boolean check(String text, int lo, int hi) {
        if (hi - lo <= 1) return true;
        if (text.charAt(lo) != text.charAt(hi - 1)) {
            return false;
        }
        return check(text, lo + 1, hi - 1);
    }

    public static void main(String[] args) {
        String[] yes = {"", "a", "abba", "abcba", "a b a"};
        String[] no = {"ab", "abca", "Aa"};

        for (String sample : yes) {
            if (!isPalindrome(sample)) {
                throw new AssertionError(sample);
            }
        }
        for (String sample : no) {
            if (isPalindrome(sample)) {
                throw new AssertionError(sample);
            }
        }
        System.out.println("PASS: ASCII palindrome");
    }
}
```

Save in `AsciiPalindrome.java` if you want to run it separately:

```bash
javac -encoding UTF-8 AsciiPalindrome.java
java AsciiPalindrome
```

### 22.7. Performance Analysis and Limitations

- **Time:** `O(n)` due to validating `n` characters and comparing at most `n/2` pairs.
- **Stack depth:** `O(n)` in string length, roughly `n/2` frames in the worst case.
- **New data memory:** `O(1)` aside from call stack; no intermediate substrings allocated.
- **Practical limit:** Very long strings can still overflow the stack in Java. A two-pointer loop is more efficient when processing long text.
- **Unicode:** `charAt` compares **UTF-16 code units**, not automatically recognizing combining characters, grapheme clusters, or canonical equivalence. The exercise restricts to ASCII so recursion is not confused with natural-language normalization.

### 22.8. Extensions

1. Write a two-pointer loop version and prove equivalence over ASCII.
2. Allow ignoring spaces under an explicit policy (ASCII space only, or all whitespace?).
3. Design a case-insensitive version with tested canonicalization rules.
4. If full Unicode is needed, define the **comparison unit** before coding (code point, grapheme, or normalized string).
5. Write a property: reversing an ASCII string and comparing with itself serves as an oracle for palindromes, while guarding length and string-building costs.

## 23. Evaluating a Recursive Solution Before Shipping to Production

A review should not stop at "there is a base case." Inspect all three layers:

### 23.1. Semantic Layer

- What constitutes valid input?
- Does the base case return the right value per definition?
- Does the recursive step preserve the relation between the original problem and subproblem?
- Is any data skipped or double-counted?
- Does the function depend on hidden state or mutate source data?

### 23.2. Termination Layer

- Can a non-negative measure be chosen?
- Does the measure **strictly** decrease on every subcall?
- Can any branch skip past the base case without stopping?
- With mutually recursive functions, does the entire cycle make progress?
- Can the structure contain cycles or back-references?

### 23.3. Java Execution Layer

- What is the worst-case stack depth?
- Should it be converted to a loop or explicit stack?
- Is there numeric overflow, heavy allocation, structure copying, or subproblem recomputation?
- Is there explicit input validation and an exception policy?
- When using mutable `List`/array/graph inputs, are snapshots/ownership and synchronization handled properly?

### 23.4. Compact Review Template

```text
PROBLEM:
  What must the function compute, on what data domain?

BASE CASE:
  When does it return directly, and what value?

RECURSIVE STEP:
  What is the subproblem?
  How are subproblem results combined?

TERMINATION:
  What is the measure mu(state)?
  Why is 0 <= mu(child) < mu(parent)?

CORRECTNESS:
  If subcalls are right, why is the parent call right?

RESOURCE:
  Time? Stack depth? Overflow? Memory?

TEST:
  Base, right after base, boundaries, invalid input,
  empty structure, single element, special branches.
```

### 23.5. A Good Design May Choose **Not to Recurse**

If real data has millions of linear elements, a loop or non-stack-growing fold is usually safer and faster. Recursive thinking remains valuable: it helps identify the **empty case, single-element processing step, and progress invariant**.

### 23.6. Having Many Base Cases Does Not Guarantee Correctness

An author might add a series of checks:

```java
if (n == 0) return ...
if (n == 1) return ...
if (n < 0) return ...
```

yet without explaining **why each result belongs to the definition** or which call paths reach it, the code can still be wrong. A decreasing measure and specification are what distinguish **principled stopping conditions** from **trial-and-error patches**.

## 24. Self-Check Exercises

Try answering with a **base case, recursive step, and concrete decreasing measure**; do not merely guess the output. Shortened snippets without validation are used so you **spot missing contract pieces**.

**Question 1.** What is recursion? Why is a function calling itself insufficient to conclude the program is correct?

**Question 2.** Distinguish base case, recursive step, and termination condition using the `sumTo(n)` example.

**Question 3.** For `factorial(0)`, why return `1` instead of `0`?

**Question 4.** Analyze:

```java
static int f(int n) {
    if (n == 0) return 0;
    return f(n + 1);
}
```

For `n=3`, what is the termination issue?

**Question 5.** `factorial(n)` has base case `n==0` and calls `factorial(n-1)`. What happens if `n=-1` without input validation?

**Question 6.** State the two separate obligations: **partial correctness** and **termination**.

**Question 7.** Give a decreasing measure for `factorial(n)` on `n>=0`. Why does it lead to the base case?

**Question 8.** Trace `factorial(4)` via a call diagram and unwinding results. How many frames exist from `factorial(4)` down to `factorial(0)`?

**Question 9.** If `factorial(0)` returns `0` while the recursive step still multiplies `n * factorial(n-1)`, does the function stop? Is it right?

**Question 10.** A function uses `return f(n-2)` with base case `n==0` only. Why is `n=5` a counterexample to termination?

**Question 11.** What invariant on `index` must `sumFrom(array,index)` with base case `index==array.length` maintain?

**Question 12.** What is the decreasing measure of `sumFrom`? When calling `index+1`, how does the measure change?

**Question 13.** Why should `sumArray([])` return `0` rather than throwing an error simply because the array has no elements?

**Question 14.** What bug arises when setting the base case to `index==length-1` returning `0` while summing an array?

**Question 15.** Distinguish call count, call stack depth, and runtime. Do they always share the same growth order?

**Question 16.** In `binarySearch` over `[lo,hi)`, what is the meaning of the base case `lo>=hi`?

**Question 17.** Why does the right branch of binary search use `mid+1` instead of `mid` once `a[mid]!=target` is confirmed?

**Question 18.** Choose a decreasing measure for binary search and explain why both branches reduce it.

**Question 19.** Is binary search right on an unsorted array? Is sortedness a termination condition or a correctness precondition?

**Question 20.** For an ascending array with duplicates of `target`, does the sample algorithm guarantee returning the first index or merely one valid index?

**Question 21.** Identify the base case and measure of Euclid's algorithm `gcd(a,b) = gcd(b,a%b)` for `a,b>=0`, `b>0`.

**Question 22.** Hand-trace `gcd(54,24)` across calls. Why is `gcd(0,0)` rejected in the lesson's API?

**Question 23.** What is the base case of `countNodes(node) = 1 + countNodes(left) + countNodes(right)`? Is its runtime always exponential because it calls two branches?

**Question 24.** If an object-graph node points back to an ancestor, what happens with `countNodes` above? How must the algorithm be extended?

**Question 25.** If tree height is defined as the **number of nodes** on the longest path, what are the heights of an empty tree and a one-node tree?

**Question 26.** Which base cases does Fibonacci's recursive definition need? Why can the naive version be very slow even though it terminates?

**Question 27.** Distinguish `O(n)` stack from `O(2^n)` work using a concrete example.

**Question 28.** What does memoization change in Fibonacci? Does a local memo array necessarily give the API external side effects?

**Question 29.** In Java 8, is tail recursion **guaranteed** to be compiled into a loop to save stack?

**Question 30.** Compare:

```java
return n * factorial(n - 1);
return factorialTail(n - 1, acc * n);
```

Which one is in tail position? Why?

**Question 31.** An algorithm decreases `n` down to 0 in one million calls. Can we claim it is resource-safe on every JVM?

**Question 32.** Should `catch (StackOverflowError)` be used to treat recursion as finished or return a default value?

**Question 33.** A recursive function on an array creates `Arrays.copyOfRange` at each step. Why can its complexity be `O(n^2)` instead of `O(n)`?

**Question 34.** Does mutual recursion `isEven(n) → isOdd(n-1) → isEven(n-2)` require proving termination on each function individually or across the entire cycle?

**Question 35.** For `powExact(base,e)`, what are the base case and measure? Why does exponentiation by squaring have logarithmic depth?

**Question 36.** In the palindrome problem, is returning `true` when `hi-lo<=1` reasonable? Pick a measure and explain the decrease step.

**Question 37.** Why does the `charAt`-based palindrome version in Java not automatically handle every notion of a **Unicode/linguistic character**?

**Question 38.** A recursive function calls `System.out.println` on every step. Is it still recursion? Is it a pure function?

**Question 39.** How can `foldRight` on a List express its base case and recursive step? Does it automatically guarantee `O(1)` stack in Java 8?

**Question 40.** Create a **5–7 item** checklist to evaluate a new recursive function before merging, covering input contract, termination, value correctness, and resources.

<details>
<summary>Suggested Answers and Explanations</summary>

1. Recursion is defining/solving a problem via calls to subproblems of the same kind. Calling oneself does not prove the base case is right, subproblems are smaller, calls terminate, or the result is correct.
2. For `sumTo(n)` on `n>=0`: base `sumTo(0)=0`; step `sumTo(n)=n+sumTo(n-1)`; termination because `n` decreases by 1, stays non-negative, and hits 0 in finitely many steps.
3. Factorial is an empty product equal to the multiplicative identity `1`; `0!=1` by definition. Returning 0 makes every product for `n>0` equal 0.
4. For `n=3`, calls go `3→4→5→...` rather than approaching 0 in the natural numbers. There is no decreasing non-negative ranking function; on the JVM with `int` overflow also occurs, though the call stack usually fails first.
5. The sequence `-1,-2,-3,...` moves away from base case 0, with no termination proof for negative inputs. Reject `n<0` at the boundary per factorial's contract.
6. Partial correctness: if the function finishes, the result satisfies the specification. Termination: for domain inputs, the computation takes finitely many steps. Total correctness combines both in the model considered.
7. `\mu(n)=n` on natural numbers. Step `n→n-1` when `n>0` strictly decreases the measure while remaining non-negative; there cannot be an infinite descending chain.
8. `factorial(4)→factorial(3)→factorial(2)→factorial(1)→factorial(0)`, then returns `1,1,2,6,24`. There are **5 frames** on the deepest path counting the `n=0` frame.
9. It still decreases `n` to 0 yet returns the wrong value; for every `n>0`, the result is multiplied by 0 and becomes 0. Termination differs from correctness.
10. `5→3→1→-1→-3→...` never matches `n==0`. Even though `n` decreases, it crosses out of the non-negative domain; appropriate base cases/step and invariant are needed.
11. `0<=index<=length`; the public function starts at 0, the helper increments by 1 only when index is below length, and the base case stops before out-of-bounds reads.
12. `\mu=length-index`. When `index→index+1`, the measure drops by 1, reaching 0 at `index == length`.
13. The sum of an empty set of elements is the additive identity 0. This is the natural base case of summation.
14. It drops the last element because it returns 0 before adding `a[length-1]`; an empty array also misses the base case when starting at index 0.
15. No. Naive Fibonacci has `O(n)` depth yet exponential time; binary search has `O(log n)` for both depth and time; runtime also depends on per-frame work.
16. The search interval is empty with no candidates left; return `-1` per the not-found contract. Interval `[lo,hi)` has length `hi-lo`.
17. `mid` has already been checked and did not match `target`. Keeping it in `[mid,hi)` can cause a length-1 interval to repeat itself; `mid+1` excludes the checked index and shrinks the interval.
18. `\mu=hi-lo`. If `lo<hi`, `mid` lies in the interval; the left branch picks `[lo,mid)` and the right picks `[mid+1,hi)`, both removing at least one element, so it shrinks.
19. Not guaranteed correct because discarding half the array relies on the ascending-sorted assumption. That is a **correctness precondition**; the algorithm may still terminate yet return wrong answers on unsorted arrays.
20. Only guarantees **one index** where `a[index]==target`, or `-1` if absent. Finding first/last occurrences requires separate lower/upper-bound algorithms.
21. Base `b==0` returns `a`. If `b>0`, call `gcd(b,a%b)` with `0<=a%b<b`; the measure is current `b`, which strictly decreases.
22. `gcd(54,24)→gcd(24,6)→gcd(6,0)=6`. The lesson's API treats `gcd(0,0)` as lacking a single uniformly defined value under its domain choice, so it rejects it with an error.
23. Base `node==null` returns 0. On a genuine finite tree without shared nodes, each node is visited once, time is `O(N)` and stack `O(h)`; two child calls do not imply exponential call counts.
24. Traversal can revisit old nodes and fail to stop. You must switch to a graph algorithm with `visited`/cycle detection, and define whether shared nodes are counted once or per path.
25. Empty tree has height 0, one-node tree has height 1. If defined by edge count, conventions differ; document it in the API.
26. Base `F(0)=0` and `F(1)=1`. The naive version recomputes many `F(k)`, leading to exponential time even though every branch decreases and terminates.
27. Naive Fibonacci has `O(n)` depth yet `\Theta(\varphi^n)` work; total branches grow exponentially due to overlapping subproblems.
28. Memoization stores each computed `F(k)` to avoid recomputation, yielding `O(n)` time with `O(n)` memory. If the local memo array does not escape and reads no hidden state, the API still exhibits value-based behavior despite internal mutation.
29. No. Java 8 does not guarantee tail-call elimination; tail calls can still grow the stack and cause `StackOverflowError`. Use a loop or trampoline when appropriate.
30. `return factorialTail(n-1,acc*n)` is a tail call because no further processing occurs after the child call returns; `return n*factorial(n-1)` is non-tail because multiplication by `n` happens afterward.
31. No. One million frames can overflow the call stack on a specific JVM/call path. Proving termination does not guarantee stack/CPU feasibility; use a loop or explicit stack for large depths.
32. No. `StackOverflowError` is a resource error, not a signal that computation finished. Design to bound depth or change the algorithm; never swallow `Error` and treat it as success.
33. Each step copies an array of length roughly `n,n-1,...,1`, totaling `O(n^2)` copying work. Traversing with an index avoids copying structures on every call.
34. Across the **whole cycle**, since `isEven` and `isOdd` call back and forth. A shared measure `n` decreasing along both call edges is a simple argument.
35. Base `exponent==0` returns 1 by convention; measure `\mu=exponent`. Each step calls `exponent/2` so depth is `O(log exponent)` for positive exponents; `Math.multiplyExact` handles overflow separately.
36. Yes. An interval of 0/1 characters is always a palindrome. Measure `hi-lo` drops by 2 whenever outer characters match and recurses on `[lo+1,hi-1)`; on mismatch it returns `false` immediately.
37. `String.charAt` compares UTF-16 code units without normalizing Unicode or segmenting graphemes; one perceived character can span multiple code units/code points. The lesson restricts to ASCII for a clear contract.
38. Still recursion because of the self-call, yet not pure because console printing is a side effect. Recursion and purity are orthogonal axes.
39. `foldRight(Empty,z,f)=z`; `foldRight(Cons(x,xs),z,f)=f(x,foldRight(xs,z,f))`. A recursive Java implementation still uses `O(n)` stack; the name `fold` does not promise tail-call optimization.
40. Example: "(1) Define domain/validation. (2) Base case and right value. (3) Recursive step preserves spec. (4) Choose non-negative measure decreasing on all branches. (5) Prove result by induction. (6) Analyze stack depth, time, and overflow. (7) Test empty, singleton, boundaries, and invalid inputs."

</details>

## 25. Takeaways

- **Base cases** return results directly without continuing recursion; those results must match the problem definition, not merely "stop the call."
- **Recursive steps** solve the larger problem via one or more subproblems **of the same meaning but smaller**, then combine results properly.
- **Termination conditions** require reasoning about **all branches**. A base `if` is insufficient if inputs can move away from the condition or get stuck in the same state.
- **Define the valid domain** first. Negatives, out-of-range indices, unsorted arrays, and cyclic graphs can break invariants even when code looks plausibly recursive.
- **Progress measures** help prove termination: `n`, `length-index`, `hi-lo`, subtree node count, or a suitable well-founded order. It is non-negative and strictly decreases on every continuing call.
- **Result correctness and termination are separate obligations**. Prove values by induction; use a decreasing measure for termination; test boundaries and arithmetic errors.
- **Call stack differs from total call count**. Naive Fibonacci performs many duplicate computations, whereas genuine tree traversal visits each node once; both can use deep stack depending on structure.
- **Java 8 does not guarantee tail-call optimization**. A logically terminating function can still overflow the stack; loops, appropriate folds, memoization, or explicit stacks are often more practical.
- **Immutable data and pure functions** make recursive reasoning easier to verify, yet recursion can still contain I/O or mutable state; manage dependencies and ownership carefully.
- **Do not choose recursion for style.** Choose what expresses the problem clearly, has a provable termination condition, and satisfies the system's resource limits.

Whenever encountering a new recursive function, always ask three consecutive questions: **"What does the smallest case return?", "How does each call advance toward that case?", "If child calls are right, why is the current call's result right?"**. Answering all three thoroughly, alongside analyzing stack and arithmetic on the target runtime, is the foundation for using recursion responsibly in functional programming.
