# Tail Recursion and Tail-Call Optimization Conditions

## Learning Objectives

Recursion is a way of defining a computation through smaller cases of the same problem. A function summing from `1` to `n`, traversing a linked list, or processing a tree can be written very close to its mathematical definition. However, every ordinary function call can require a **stack frame** to store parameters, local variables, and work remaining after the subcall returns. When depth grows large, the program can suffer a **stack overflow**, even though the algorithm produces the right value.

**Tail recursion** is a form of recursion in which the **recursive call is in tail position**: once that call returns, the current function has no remaining computation to perform. A compiler/runtime can leverage this structure to **eliminate or reuse the call frame**, called **tail-call optimization (TCO)** or **tail-call elimination (TCE)**. However, **writing tail-recursive code does not by itself guarantee TCO**. This is a critical point when applying functional programming in Java, TypeScript/JavaScript, and other platforms.

This lesson belongs to the **Recursion** chapter of the **FUNCTIONAL_PROGRAMMING** module. The principles of **pure functions, immutable data, higher-order functions, composition, recursion, lazy evaluation, and reasoning about effects** all shape how to express safe recursion. The goal is to know **when to convert to tail recursion, what conditions let a compiler optimize it, and when to switch to a loop, trampoline, or different data structure**.

After this lesson, you will be able to:

1. Distinguish **tail call**, **tail recursion**, **TCO/TCE**, and **stack safety**.
2. Determine whether a call is in tail position across `return` expressions, conditional branches, additions, wrapper functions, and `try/finally`.
3. Trace **call frames and pending operations** in ordinary recursion versus tail recursion.
4. Convert sum/factorial problems from non-tail recursion to **accumulator** form and prove the invariant.
5. Distinguish **time complexity** from **stack space**, result memory, and intermediate objects.
6. Understand why different runtimes offer different TCO guarantees; do not infer JVM or V8 behavior from syntax.
7. Recognize cases that are hard or impossible to optimize directly: post-call work, `finally`, mutual recursion, callbacks, `await`, and continuations.
8. Use a **trampoline** to turn the next call into data executed by a loop instead of relying on TCO.
9. Use an **explicit worklist/stack** to traverse deep branching structures.
10. Understand list reversal with an accumulator and the difference between **not mutating input** and **allocating zero memory**.
11. Write a standalone TypeScript ES2020 program illustrating naive recursion, tail recursion, trampolining, lists, and deep trees.
12. Design tests for base cases, depth boundaries, correctness, purity, and performance limits.
13. Explain trade-offs between readable declarative code and implementations that guarantee stack safety.

> **Primary illustrative language:** TypeScript compiled to JavaScript ES2020. Examples in this lesson use `bigint` to avoid precision overflow on certain sums/factorials; this does **not** remove stack limits. Cross-language comparisons cover Java 17+, Kotlin, Scala, Python, and Haskell at the language-model level. Examples that "can stack overflow" are explained rather than **deliberately executed** to crash the stack in the complete program. Performance hypotheses can only be confirmed by actual measurement.

## 1. Review: Recursion Needs a Base Case and a Shrinking Step

A recursive definition needs:

- **Base case:** can return an answer without calling itself again.
- **Recursive step:** transforms the input into a smaller subproblem.
- **Progress measure:** ensures advancement toward the base case, such as `n` decreasing, a list shortening, or a tree descending into a child.

Summing integers from `1` to `n` for `n ≥ 0`:

\[
S(0)=0,\qquad S(n)=n+S(n-1)\quad(n>0).
\]

Corresponding TypeScript code:

```ts
function sumNonTail(n: number): bigint {
  if (n === 0) return 0n;
  return BigInt(n) + sumNonTail(n - 1);
}
```

This is **mathematically valid recursion** on non-negative integers, yet two technical conditions remain:

1. Callers must validate that `n` is a non-negative safe integer.
2. The call `sumNonTail(n - 1)` must complete **before addition can take place**.

The second condition is where **pending work on the call stack** arises.

### 1.1. Why Mathematical Correctness Is Not Enough

If `n` is large, call depth grows linearly. Even when the sum fits in a `bigint`, the runtime stack remains finite. An algorithm can be **correct over its mathematical domain** yet not **safe for every input size accepted by the API**.

### 1.2. Stopping Conditions Must Be Explicitly Enforced

```ts
sumNonTail(-1);
```

Without validation, `-1, -2, -3, ...` never reaches `0`. The bug here is **failing to progress toward the base case**, distinct from tail recursion.

```ts
function validateCount(n: number): void {
  if (!Number.isSafeInteger(n) || n < 0) {
    throw new RangeError(
      "n must be a non-negative safe integer"
    );
  }
}
```

In the complete example, we apply this guard at the entry point before computing.

## 2. Call Stack: What Are Pending Operations?

Imagine calling `sumNonTail(4)`:

```text
sumNonTail(4)
  → 4 + sumNonTail(3)
      → 3 + sumNonTail(2)
          → 2 + sumNonTail(1)
              → 1 + sumNonTail(0)
                  → 0
```

While descending, we accumulate pending additions:

```text
Frame sum(4): waiting to add 4
Frame sum(3): waiting to add 3
Frame sum(2): waiting to add 2
Frame sum(1): waiting to add 1
Frame sum(0): returns 0
```

After hitting the base case, the runtime **unwinds** step by step:

```text
sum(0) = 0
sum(1) = 1 + 0 = 1
sum(2) = 2 + 1 = 3
sum(3) = 3 + 3 = 6
sum(4) = 4 + 6 = 10
```

### 2.1. What Does a Call Frame Store?

Depending on language, ABI, and compiler, a call may require:

- Return address.
- Parameters and local variables.
- Temporaries used for pending operations.
- Metadata for exception handling, stack traces, and debugging.
- Execution state needed to resume after the callee finishes.

Never assume every call consumes **precisely** a fixed byte count; JIT, optimizations, inlining, and stack layout depend on the runtime.

### 2.2. Conceptual Diagram

```mermaid
flowchart TD
    A["sum(4): waiting +4"] --> B["sum(3): waiting +3"]
    B --> C["sum(2): waiting +2"]
    C --> D["sum(1): waiting +1"]
    D --> E["sum(0): returns 0"]
    E -.->|"unwind +1"| D
    D -.->|"unwind +2"| C
    C -.->|"unwind +3"| B
    B -.->|"unwind +4"| A
```

The idea behind tail-call optimization is **not having to retain waiting frames like these** when the subcall already produces the entire remaining result.

## 3. Tail Position: How Is Tail Position Determined?

A call is in **tail position** if **its result is returned directly as the result of the current branch/function**, with no further computation needed in the current activation.

Clear example:

```ts
function forward(x: number): number {
  return compute(x); // Tail call if no mandatory work follows the call.
}
```

`compute` does not have to be `forward`. This is a **tail call**, not yet **tail recursion**.

Self-calling example:

```ts
function countdown(n: number): number {
  if (n === 0) return 0;
  return countdown(n - 1);
}
```

The call `countdown(n - 1)` is in tail position. The function is **tail-recursive** by code structure.

### 3.1. Not Tail: Remaining Addition

```ts
function badForTco(n: number): number {
  if (n === 0) return 0;
  return 1 + badForTco(n - 1);
}
```

Despite `return`, the runtime must still perform `+ 1` **after** the recursive call returns.

### 3.2. Not Tail: Multiplication, Comparison, or Wrapping the Result

```ts
return 2 * recurse(n - 1);          // Not tail.
return recurse(n - 1) + 0;          // Not tail, even though +0 preserves value.
return Number(recurse(n - 1));      // Not tail: must convert type.
return { value: recurse(n - 1) };   // Not tail: must construct object.
return Promise.resolve(recurse(n - 1)); // Must wrap result.
```

A compiler might **optimize some equivalent expressions** depending on context, yet authors should never assume `+0` or wrappers are always eliminated.

### 3.3. Tail Calls in Conditional Branches

```ts
function choose(n: number): number {
  if (n === 0) return 0;

  if (n % 2 === 0) {
    return evenCase(n - 1);
  }

  return oddCase(n - 1);
}
```

Both calls are in tail position within their branches. Conditions and `n - 1` are evaluated **before the call**, leaving no pending work once the callee returns.

### 3.4. Conditional Expression Form

```ts
return n === 0 ? acc : go(n - 1, acc + n);
```

`go(...)` sits in the tail of the conditional branch. Specific syntax must be checked against the evaluation rules of the **target language** when relying on standardized TCO; here the example illustrates algorithmic semantics.

### 3.5. Tail Position Does Not Mean "Last Visible Line"

If a call sits near the end of a function yet its result is assigned and processed further, it is **not** in tail position:

```ts
const result = recurse(n - 1);
audit(result);         // Work after the call.
return result;
```

Conversely, a `return recurse(...)` branch in the middle of a function's text can still be in tail position **within that branch**.

## 4. Tail Call, Tail Recursion, and TCO/TCE Are Three Distinct Concepts

| Term | Question | Example |
| --- | --- | --- |
| **Tail call** | Is a call located in tail position? | `return helper(x)` |
| **Tail recursion** | Does the call in tail position recurse into the same computation? | `return sumTail(n-1, acc+n)` |
| **Tail-call optimization (TCO)** | Does the compiler/runtime avoid growing stack frames for tail calls? | May reuse frame or turn into a jump |
| **Tail-call elimination (TCE)** | Is the tail call transformed so no new call frame is needed? | May use an internal loop |
| **Stack safety** | Can the algorithm withstand required depth on the actual runtime? | Loop, trampoline, or guaranteed TCO |

### 4.1. A Tail-Recursive Function Can Still Overflow the Stack

```ts
function tailCount(n: number, acc = 0): number {
  if (n === 0) return acc;
  return tailCount(n - 1, acc + 1);
}
```

This is **clearly tail recursion**, yet on a JavaScript runtime without guaranteed TCO, each call can still push a frame. For large `n`, `RangeError: Maximum call stack size exceeded` can occur.

### 4.2. A Non-Recursive Function Can Also Have a Tail Call

```ts
function convert(input: string): number {
  return parseCount(input);
}
```

If supported by the compiler, `parseCount` is a candidate for tail-call optimization. This is not tail recursion because `convert` does not call itself.

### 4.3. TCO Is Not an Automatic Algorithm Rewrite

A call **not in tail position** usually still has work left after the callee returns. Only when a compiler applies stronger transformations (such as continuation transforms or algorithmic rewrites) can it eliminate retaining pending context. Do not label all such complex transforms "automatic TCO for any recursion."

## 5. Basic Conditions for a Call to Be Tail-Optimized

At the model level, conditions to examine include:

1. **Callee is the entire remaining result**: no mandatory post-processing work.
2. **Arguments are already evaluated before transferring control**.
3. **No cleanup actions must run after the callee returns** (such as `finally` or resource disposal).
4. **Signature, calling convention, and runtime mechanism** allow frame replacement or jumping accordingly.
5. **The language/compiler/runtime actually provides the optimization or guarantee**.
6. For **multi-function recursion**, the compiler must support tail calls across function boundaries, not merely self-recursion.
7. With **dynamic dispatch, debugging, stack traces, and exception semantics**, the compiler must preserve observable behavior required by the language.

### 5.1. Source-Code Shape Alone Is Insufficient

Two functions both write:

```ts
return loop(next, acc);
```

yet runtime A may compile it into a jump while runtime B still allocates stack frames. **Tail-recursiveness is a property of how code is written; stack depth is a property of how it executes.**

### 5.2. Tail Calls Are Not Necessarily "Free"

Even when eliminating frames, costs remain:

- Computing new arguments.
- Executing each iteration's logic.
- Allocating accumulators/closures/immutable values if needed.
- Checking branches, exceptions, and data.

TCO primarily addresses **reusing the call stack**, without automatically lowering time complexity.

## 6. Converting Summation to Tail Recursion with an Accumulator

Non-tail definition:

```ts
function sumNonTail(n: number): bigint {
  if (n === 0) return 0n;
  return BigInt(n) + sumNonTail(n - 1);
}
```

We move the work "add `n`" **before the call** via an accumulator parameter:

```ts
function sumTail(
  n: number,
  acc: bigint = 0n
): bigint {
  if (n === 0) return acc;

  return sumTail(
    n - 1,
    acc + BigInt(n)
  );
}
```

The `sumTail` call is the final action. It does not wait for the callee's result to perform further addition.

### 6.1. Concrete Execution Trace

```text
sumTail(4, 0)
  → sumTail(3, 4)
  → sumTail(2, 7)
  → sumTail(1, 9)
  → sumTail(0, 10)
  → 10
```

No chain of additions is needed **after reaching the base case**, because each step has already updated the accumulator.

### 6.2. Invariant Proving Correctness

Let `N` be the initial value, and `n` and `acc` be the values at a step. We want:

\[
acc+\sum_{i=1}^{n}i = \sum_{i=1}^{N}i.
\]

At the start: `acc=0`, `n=N`, so both sides are equal.

The recursive step transitions:

\[
(n,acc)\rightarrow(n-1,acc+n).
\]

Then:

\[
(acc+n)+\sum_{i=1}^{n-1}i
=acc+\sum_{i=1}^{n}i.
\]

The invariant is preserved. When `n=0`, `acc` equals the required sum.

### 6.3. Why Prove Instead of Checking Only a Few Tests?

An accumulator conversion is easy to miswrite:

```ts
return sumTail(n - 1, acc + n - 1); // Wrong: drops n.
```

Small tests may catch it, yet an invariant explains the **general rule**, making reviews much more reliable. Property tests and an independent oracle are still needed to verify the code.

## 7. Factorial: Multiplication Can Also Accumulate Before the Call

Factorial definition:

\[
0!=1,\qquad n!=n\cdot(n-1)!\quad(n>0).
\]

Non-tail:

```ts
function factorialNonTail(n: number): bigint {
  if (n <= 1) return 1n;
  return BigInt(n) * factorialNonTail(n - 1);
}
```

Multiplication must wait for the subcall.

Tail-recursive:

```ts
function factorialTail(
  n: number,
  acc: bigint = 1n
): bigint {
  if (n <= 1) return acc;
  return factorialTail(n - 1, acc * BigInt(n));
}
```

### 7.1. Trace `4!`

```text
factorialTail(4,1)
  → factorialTail(3,4)
  → factorialTail(2,12)
  → factorialTail(1,24)
  → 24
```

### 7.2. Accumulator Invariant

\[
acc \times n! = N!.
\]

Initially: `acc=1`, `n=N`. Each step:

\[
(acc\cdot n)\times(n-1)! = acc\times n!.
\]

At `n=1`, returning `acc` matches the result. For `n=0`, it also returns `1` when the entry accumulator starts at `1n`.

### 7.3. When the Accumulator Grows Large, "O(1) Stack" Does Not Mean "O(1) Memory"

`bigint` holds ever more digits as `n!` grows. Even if a runtime optimizes tail calls to constant stack, the **result value** grows in size, and multiplications become more expensive as numbers lengthen. Do not report total memory as O(1) for computations constructing huge integers merely because the call stack is optimized.

### 7.4. Input `n` Still Needs Validation

If `n` is negative, non-integer, or `NaN`, the function above does not enforce a valid contract on its own. Write an entry wrapper checking `Number.isSafeInteger(n) && n >= 0` before invoking the helper. Tail recursion does not replace validation.

## 8. Why Converting to an Accumulator Is Not Always a Syntactic Swap

Factorial multiplication and summation addition are **associative** over their respective exact numeric domains, making it easy to shift work from after the call to before the call.

For a non-associative operation, changing evaluation order can **change the result**.

### 8.1. Subtraction Is Not Associative

```text
(10 - 5) - 2 = 3
10 - (5 - 2) = 7
```

If the original recursion has the structure of a **right fold**, do not replace it with a left fold purely to make it tail-recursive without proving semantics match.

### 8.2. An Error-Prone Example

```ts
function subtractRight(
  values: readonly number[],
  index = 0
): number {
  if (index === values.length) return 0;
  return values[index]! - subtractRight(values, index + 1);
}
```

For `[10,5,2]`, the result is `10-(5-(2-0))=7`. An accumulator updating `acc = acc - values[index]` starting from `0` yields `-17`, **completely different**.

### 8.3. Ways to Preserve Semantics

Depending on structure:

- Traverse data from back to front and apply the matching transformation.
- Use continuations/CPS to represent pending work, then trampoline if stack safety is needed.
- Use an explicit stack storing pending work and process it while unwinding.
- Use a different algorithm proved to yield the same output.
- Keep non-tail recursion if depth is bounded small and the code is clearer.

**The goal is not "make every recursion tail-recursive," but "make the implementation correct and safe for the workload."**

## 9. Linked Lists: `reverse` with an Accumulator

An immutable linked list of shape:

```text
A → B → C → nil
```

To reverse it into:

```text
C → B → A → nil
```

a concise way is to **walk each head and prepend it to an accumulator**.

### 9.1. Immutable Data Model

```ts
type List<T> =
  | Readonly<{ tag: "nil" }>
  | Readonly<{ tag: "cons"; head: T; tail: List<T> }>;
```

### 9.2. Tail-Recursive Reversal

```ts
function reverseTail<T>(
  remaining: List<T>,
  acc: List<T> = { tag: "nil" }
): List<T> {
  if (remaining.tag === "nil") return acc;

  return reverseTail(
    remaining.tail,
    { tag: "cons", head: remaining.head, tail: acc }
  );
}
```

Trace:

```text
remaining = A→B→C, acc = nil
remaining = B→C,   acc = A→nil
remaining = C,     acc = B→A→nil
remaining = nil,   acc = C→B→A→nil
return acc
```

### 9.3. Two Kinds of Memory to Distinguish

- **Result nodes:** requires O(n) new nodes to construct an immutable reversed list.
- **Call stack:** O(n) if unoptimized; potentially O(1) stack if the runtime performs appropriate TCO.

Do not spot an accumulator and conclude "reversing a list uses only O(1) total memory."

### 9.4. Structural Sharing and Ownership

`reverseTail` does not mutate any input nodes. However, the new result mostly consists of newly allocated nodes (because `tail` links must flip direction). If `head` elements are mutable objects, both lists can still **share element references**. For deep immutability, elements need matching ownership/value contracts.

## 10. Tail Recursion on Trees Does Not Collapse into a Single Call

Consider a binary tree:

```ts
type Tree<T> =
  | Readonly<{ tag: "empty" }>
  | Readonly<{
      tag: "node";
      value: T;
      left: Tree<T>;
      right: Tree<T>;
    }>;
```

Height:

```ts
function height<T>(root: Tree<T>): number {
  if (root.tag === "empty") return 0;

  return 1 + Math.max(
    height(root.left),
    height(root.right)
  );
}
```

There are **two recursive calls**, plus `Math.max` and `+1` afterward. This is **non-tail recursion**.

### 10.1. Why Fixing One `return` Is Not Enough

```ts
return height(root.left) + height(root.right);
```

Still not tail-recursive. Furthermore, it now computes **total size/another metric**, not height.

### 10.2. Branching Trees Must Track Remaining Work

To process both left and right branches without using the call stack, use an **explicit worklist**:

```text
worklist = [(root, depth=0)]

while worklist is not empty:
  pop a node
  if node is empty: skip
  update maxDepth
  push left and right children with depth+1
```

This uses explicit memory for **unprocessed branches**. It does not eliminate the branching tree's inherent need to track pending work, yet avoids runtime call-stack limits.

### 10.3. Do Not Equate Stack Safety with Zero Memory

An iterative DFS with a worklist uses O(h) work items in many binary tree models (where `h` is height), and can require more depending on queuing/state layout. It avoids deep call stacks while still using heap memory for the worklist.

## 11. When Does Tail-Call Optimization Actually Happen?

An implementation can algorithmically transform:

```ts
function go(n: number, acc: number): number {
  if (n === 0) return acc;
  return go(n - 1, acc + n);
}
```

into an internal loop:

```ts
function goLoop(n: number, acc: number): number {
  while (n !== 0) {
    acc = acc + n;
    n = n - 1;
  }
  return acc;
}
```

This is an **illustrative model** of self-tail recursion optimization, not a claim that the TypeScript compiler or V8 actually emits this exact code.

### 11.1. Call Frames Can Be Reused

When the transformation is applied, each step merely updates parameters/state variables and jumps back to the start of the function without pushing a new stack frame. Then:

\[
\text{call-stack space} = O(1)
\]

for a linear iterative process, assuming no other source of stack growth per step.

### 11.2. Computational Work Remains O(n)

In `sumTail`, each step still adds and decrements `n`, so step count remains O(n). Tail-call optimization **does not turn O(n) into O(log n)**.

### 11.3. Do Not Confuse TCO with Inlining

Inlining replaces a call with the callee's body where the compiler deems appropriate. It can improve performance, yet does not mean **arbitrarily deep self-calling chains** become stack-safe loops. TCO/TCE specifically targets **not retaining caller frames once in tail position**.

### 11.4. Debugging and Stack Traces

Dropping intermediate frames can make stack traces and debugger frames differ from ordinary recursion. Compilers and runtimes must balance optimization against language/environment stack-trace and observability rules. Some engines prioritize debugging tooling or omit general proper tail calls.

## 12. Runtimes and Language Guarantees: Distinguish Them Clearly

| Environment | What you should know |
| --- | --- |
| **TypeScript → JavaScript** | TypeScript does not promise to turn tail recursion into loops; emitted code remains subject to JS runtime limits |
| **ECMAScript** | Specifies *proper tail calls* under specific syntactic/semantic conditions, notably in strict-mode code; implementation across engines is uneven |
| **Node.js / V8** | Do not rely on general TCO as a portable guarantee for deep recursion |
| **Java 17+ / JVM** | No general guarantee that tail-recursive methods omit stack frames; `StackOverflowError` can still occur |
| **Kotlin/JVM** | `tailrec` applies to eligible self-recursion and the compiler can convert it to a loop; does not automatically optimize mutual recursion |
| **Scala** | `@tailrec` lets the compiler verify and optimize eligible self-recursion; emits a compile diagnostic if requirements aren't met |
| **Python / CPython** | Does not provide general TCO; enforces recursion limit, deep recursion raises `RecursionError` |
| **Haskell** | Lazy/strict evaluation and thunk representations affect stack/heap; tail shape alone does not rule out space leaks |
| **C/C++ / Rust** | Compilers may optimize tail calls in some contexts, yet you should not assume a universal guarantee across all calls |

### 12.1. TypeScript's `"strict"` Is Not ECMAScript's `"strict mode"`

`strict: true` in `tsconfig` enables a bundle of type-checking flags. JavaScript's `"use strict"` is a runtime semantic directive governing many JS rules, including the context for proper tail calls. The two concepts are **not identical**.

Even when JS code runs in strict mode, support for proper tail calls depends on engine and version. Hence **do not rely on it to process deep lists across mixed JS environments**.

### 12.2. Kotlin `tailrec` Has Constraints

Illustration:

```kotlin
tailrec fun sumTo(n: Int, acc: Long = 0L): Long =
    if (n == 0) acc
    else sumTo(n - 1, acc + n)
```

This function is just an example with precondition `n ≥ 0`; it does not guard `Long` overflow. The compiler can transform eligible self-tail recursion into a loop. A recursive call under multiplication or inside `try/finally` does not directly meet the requirement.

### 12.3. Scala `@tailrec` Is Compiler-Checked

```scala
import scala.annotation.tailrec

@tailrec
def sumTo(n: Int, acc: BigInt = BigInt(0)): BigInt =
  if (n == 0) acc
  else sumTo(n - 1, acc + BigInt(n))
```

The benefit is that the **annotation turns an optimization expectation into a compiler-verified requirement** for eligible cases. Input validation is still needed to prevent infinite looping for `n < 0`.

### 12.4. Java Typically Needs Loops or Trampolines at Arbitrary Depth

```java
static long sumTail(int n, long acc) {
    if (n == 0) return acc;
    return sumTail(n - 1, acc + n);
}
```

Even though tail position is obvious, a Java application should not treat this method as stack-safe at arbitrary depth. A safer approach:

```java
static long sumLoop(int n) {
    long acc = 0;
    for (int i = n; i > 0; i--) {
        acc = Math.addExact(acc, i);
    }
    return acc;
}
```

The Java snippet uses `long` with exact addition, whereas the TypeScript example uses `bigint`; **numeric domains and overflow semantics** must be aligned if comparing directly.

## 13. `try/finally`: Post-Call Cleanup Prevents Frame Elimination

Consider:

```ts
function recurseWithFinally(n: number): number {
  try {
    if (n === 0) return 0;
    return recurseWithFinally(n - 1);
  } finally {
    releaseResource();
  }
}
```

Despite `return recurseWithFinally(...)`, the `finally` block **must execute when the call finishes or exits**. The caller retains cleanup obligations, so this cannot generally be assumed to allow **frame elimination** like pure self-tail recursion.

### 13.1. Do Not "Optimize" by Deleting `finally`

If code holds a lock, open file, or transaction, dropping `finally` to achieve tail position compromises safety. **Redesign resource management** so cleanup obligations remain intact—for instance, processing iteratively with a single `try/finally` wrapping the **entire** algorithm when semantics permit.

### 13.2. `try/catch` Also Carries Semantic Requirements

If a caller catches exceptions thrown by the subcall, it still has work to do when the callee fails. Specific optimization eligibility depends on the language, compiler, and exception paths. Writing `return` inside `try` is **insufficient** to conclude TCO will happen.

### 13.3. Resource Safety Matters More Than Saving Frames

When dealing with I/O, transactions, or locks, prioritize **correct resource acquisition/release order, rollback, and cancellation handling**. TCO is only a secondary optimization once semantics are sound.

## 14. Mutual Recursion: Tail Calls Across Multiple Functions

Two functions can call each other:

```ts
function isEven(n: number): boolean {
  if (n === 0) return true;
  return isOdd(n - 1);
}

function isOdd(n: number): boolean {
  if (n === 0) return false;
  return isEven(n - 1);
}
```

In both functions, the call to the other sits in **tail position**. This is **mutual tail recursion**, not direct self-tail recursion.

### 14.1. Why Is Mutual Recursion Harder?

Transforming self-recursion into a loop inside one function is generally simpler than optimizing **across different functions** with separate calling conventions, closure environments, or dispatch mechanisms.

A compiler supporting only self-tail recursion can optimize:

```text
go → go → go
```

without automatically optimizing:

```text
isEven → isOdd → isEven → ...
```

### 14.2. State-Machine Alternative

We can turn "checking even or odd" into explicit state:

```ts
function isEvenIterative(n: number): boolean {
  if (!Number.isSafeInteger(n) || n < 0) {
    throw new RangeError("n must be non-negative");
  }

  let remaining = n;
  let parityEven = true;

  while (remaining > 0) {
    parityEven = !parityEven;
    remaining--;
  }

  return parityEven;
}
```

This avoids call stack growth, yet still takes O(n) steps. Using `n % 2 === 0` is far faster if the problem merely asks for parity; the state machine here only illustrates **turning mutual recursion into a single loop**.

## 15. What TCO Does Not Guarantee About an Algorithm

Before learning trampolines, recognize five limits:

1. **Does not prove termination:** a tail-recursive function can loop forever if it does not progress toward a base case.
2. **Does not fix arithmetic bugs:** overflow, `NaN`, or precision loss still occur if arithmetic is wrong.
3. **Does not guarantee constant heap memory:** accumulators, outputs, closures, or caches can still grow.
4. **Does not reduce step count:** an O(n²) algorithm remains O(n²) even if every call is in tail position.
5. **Does not make side effects safe:** a tail-recursive callback writing to a DB still has side effects; retries and transactions still need design.

### 15.1. Tail Recursion Does Not Imply a Pure Function

```ts
let counter = 0;

function impureTail(n: number): number {
  if (n === 0) return counter;
  counter++;
  return impureTail(n - 1);
}
```

This function is tail-recursive yet mutates global `counter`. Conversely, a pure computation can be **non-tail-recursive**, such as `factorialNonTail` using only its input and returning a deterministic value.

### 15.2. Immutable Data and Tail Recursion Complement Each Other

An accumulator is a **passed-forward value**, not necessarily a shared mutable variable. Transitioning from `acc` to `nextAcc` via a fresh argument yields a pure state transition. Still, in JavaScript engines without TCO, this style retains stack risks on deep inputs.

### 15.3. When Should You Pick a Loop?

If you just need to transform a long linear sequence, the runtime lacks guaranteed TCO, and there is no mandate for recursive syntax, a `for/while` loop with a local accumulator is usually **simpler, stack-safe, and easier to profile**.

**In practice:** never judge a design solely by "does it use recursion?"; evaluate semantics, proofs/invariants, input bounds, and the actual runtime.

## 16. Trampoline: Turning "Next Call" into Data

When the runtime does not guarantee TCO, we can use a **trampoline**. Idea:

1. Each step **does not invoke** the next step directly via deep recursion.
2. Instead, it returns a **description of what to do next** (typically a thunk: a zero-argument function).
3. An outer loop sequentially **executes each step** until reaching the final result.

We convert **recursive control flow** into **step-description data** that a small interpreter can run.

### 16.1. Data Type for a Step

```ts
type Bounce<T> =
  | Readonly<{ kind: "done"; value: T }>
  | Readonly<{ kind: "more"; next: () => Bounce<T> }>;

function done<T>(value: T): Bounce<T> {
  return { kind: "done", value };
}

function more<T>(next: () => Bounce<T>): Bounce<T> {
  return { kind: "more", next };
}
```

This is a **sum type** with two variants:

- `done(value)`: no steps remaining.
- `more(thunk)`: one more step, **not yet called**.

### 16.2. Loop-Based Interpreter

```ts
function runBounce<T>(initial: Bounce<T>): T {
  let step = initial;

  while (step.kind === "more") {
    step = step.next();
  }

  return step.value;
}
```

The `while` loop drives iteration; each `step.next()` call finishes and returns a `Bounce` **before** the next iteration runs. Thus no linear call-stack chain forms.

### 16.3. Writing Sum 1..n with a Trampoline

```ts
function sumWithTrampoline(n: number): bigint {
  validateCount(n);

  function step(
    remaining: number,
    acc: bigint
  ): Bounce<bigint> {
    if (remaining === 0) {
      return done(acc);
    }

    return more(() =>
      step(remaining - 1, acc + BigInt(remaining))
    );
  }

  return runBounce(step(n, 0n));
}
```

Notice the critical distinction:

```ts
// Creates a THUNK without calling step at creation time:
return more(() => step(remaining - 1, nextAcc));

// Calls step IMMEDIATELY: still recurses while constructing the value.
return step(remaining - 1, nextAcc);
```

### 16.4. Execution Trace

```text
runBounce( more(step(4,0)) )
  → invoke thunk: more(step(3,4))
  → invoke thunk: more(step(2,7))
  → invoke thunk: more(step(1,9))
  → invoke thunk: done(10)
  → return 10
```

At every point, the interpreter only holds the current step; it never keeps waiting frames `step(4)`, `step(3)`, `step(2)` stacked up.

### 16.5. Practical Trade-Offs

- **Pros:** stack-safe for linear chains even when the engine lacks TCO, provided each thunk finishes in finite time and returns the next step.
- **Cost:** allocates closures and `Bounce` objects across steps; can increase allocation/GC pressure.
- **Limit:** if a thunk recurses deeply itself before returning a `Bounce`, it **still** overflows.
- **Not magic:** non-terminating inputs keep `while` running forever; outputs/accumulators can still use substantial heap.
- **Performance:** a direct loop usually has less abstraction and fewer allocations for simple linear algorithms, though real workloads should be measured if performance matters.

## 17. Distinguishing Trampolines from CPS and Continuations

A **continuation** represents "what remains to be done with the result" as a function. A non-tail computation can be converted into **continuation-passing style (CPS)**.

Conceptual CPS factorial:

```ts
function factorialCps(
  n: number,
  continuation: (value: bigint) => bigint
): bigint {
  if (n <= 1) return continuation(1n);

  return factorialCps(
    n - 1,
    value => continuation(BigInt(n) * value)
  );
}
```

Structurally, the call to `factorialCps` is in tail position. Yet each step builds a **new continuation enclosing pending work**.

### 17.1. Why Direct CPS Is Not Automatically Stack-Safe

Upon reaching the base case:

```text
continuation_k(... continuation_3(continuation_2(...)))
```

The continuations call each other nestedly. In runtimes without TCO for those calls, unwinding the continuations still risks stack overflow.

### 17.2. CPS + Trampoline

One stack-safe strategy is having continuations also return **`Bounce`**, letting `runBounce` dispatch calls without deep nesting. This is more complex than a simple accumulator, yet valuable for multi-branch control flow, parsers, interpreters, or ordered operators.

### 17.3. Choose the Right Level of Abstraction

- Linear sum/factorial: accumulator or loop suffices.
- Multi-layered continuation pipelines: CPS/trampoline helps standardize control flow.
- Deep branching trees: explicit worklist/stack usually makes costs clearer.
- An FP library offering a tested `Eval`/trampoline can be useful, provided you verify its contract and performance.

Do not build a custom CPS framework just to replace a small `for` loop unless there is a clear academic or architectural reason.

## 18. Explicit Loops: Stack Safety Without TCO

Linear tail recursion can normally be written as a loop preserving a **local accumulator**.

```ts
function sumIterative(n: number): bigint {
  validateCount(n);

  let remaining = n;
  let acc = 0n;

  while (remaining > 0) {
    acc += BigInt(remaining);
    remaining--;
  }

  return acc;
}
```

### 18.1. Why Can a Loop Preserve Pure-Function Semantics?

Even though `acc = ...` reassigns, `acc` exists only inside the current invocation; it never modifies inputs, global state, or shared data. Given the same valid `n`, the function returns the same value with no externally observable effects.

**Local mutation must not be equated with external side effects.**

### 18.2. Equivalence Proof with the Accumulator

Each loop iteration transitions:

\[
(remaining,acc)\rightarrow(remaining-1,acc+remaining).
\]

This is the exact state transition of `sumTail`. Given identical stopping conditions and arithmetic rules, both implementations share the same invariant and produce the same result.

### 18.3. Loops Are Often the Best Production Choice on JS/JVM

When depth can reach hundreds of thousands or millions of steps and you want a **guarantee** against linear call-stack usage, loops are the straightforward option in TypeScript and Java. Trampolines shine when you want step-by-step interfaces as functions/data, or when logic goes beyond simple addition.

### 18.4. Not Every Algorithm Needs `n` Steps

For summing `1..n`, the closed formula:

\[
S(n)=\frac{n(n+1)}{2}
\]

computes faster than both loops and recursion. Using `bigint`:

```ts
function sumByFormula(n: number): bigint {
  validateCount(n);
  const bigN = BigInt(n);
  return bigN * (bigN + 1n) / 2n;
}
```

Studying tail recursion teaches **control structure and stack optimization**, not necessarily the best algorithm for every problem. Always look for algorithms with fewer steps before micro-optimizing calls.

## 19. Tail Recursion Can Pair with Algorithmic Optimization

Consider exponentiation `base^exponent`. Linear multiplication with an accumulator:

```ts
function powerLinearTail(
  base: bigint,
  exponent: number,
  acc: bigint = 1n
): bigint {
  if (exponent === 0) return acc;
  return powerLinearTail(
    base,
    exponent - 1,
    acc * base
  );
}
```

Step count is `O(exponent)`, before counting bigint multiplication cost.

### 19.1. Fast Exponentiation by Squaring

For `e ≥ 0`:

\[
b^{2k}=(b^2)^k,\qquad
b^{2k+1}=b\cdot(b^2)^k.
\]

Tail recursion with state `(base, exponent, acc)`:

```ts
function powerFastTail(
  base: bigint,
  exponent: number,
  acc: bigint = 1n
): bigint {
  if (exponent === 0) return acc;

  const nextAccumulator =
    exponent % 2 === 1 ? acc * base : acc;

  return powerFastTail(
    base * base,
    Math.floor(exponent / 2),
    nextAccumulator
  );
}
```

Step count is **`O(log exponent)`**, far better than linear. However, `bigint` values can grow rapidly in size, making multiplication time depend on digit length.

### 19.2. Invariant for Fast Exponentiation

Maintain:

\[
acc\cdot base^{exponent}
=originalBase^{originalExponent}.
\]

If `exponent` is even, replace `base` with `base²` and `exponent` with `e/2`.

If `exponent` is odd, multiply `acc` by `base` and use `exponent` equal to `floor(e/2)`. Both cases preserve the same product.

### 19.3. Small Depth Sometimes Makes Direct Recursion Acceptable

When `exponent` is a JavaScript safe integer, halving takes very few steps (under a few dozen steps across the safe number range). With a **tight validated bound**, self-tail recursion can be practical even without TCO. That differs from processing a list that might hold millions of items.

### 19.4. The `0^0` Case

The sample returns `1n` when exponent is 0, even if base is 0. This is a common programming convention for the **multiplicative identity**. If an application's mathematical domain disallows `0^0`, validate and raise an error; do not silently assume all domains share one convention.

## 20. Traversing Deep Structures with an Explicit Worklist

A binary tree with a `100,000`-node branch can overflow the stack in non-tail `height(root)`. Never try to "fix" it by calling the function inside a `return` expression that still waits on two results.

### 20.1. Worklist Data Frame

```ts
type Tree<T> =
  | Readonly<{ kind: "empty" }>
  | Readonly<{
      kind: "node";
      value: T;
      left: Tree<T>;
      right: Tree<T>;
    }>;

type WorkItem<T> = Readonly<{
  tree: Tree<T>;
  depth: number;
}>;
```

### 20.2. Explicit-Stack DFS Algorithm

```ts
function heightIterative<T>(root: Tree<T>): number {
  const pending: WorkItem<T>[] = [
    { tree: root, depth: 0 }
  ];

  let maxDepth = 0;

  while (pending.length > 0) {
    const current = pending.pop();

    if (current === undefined
        || current.tree.kind === "empty") {
      continue;
    }

    const nextDepth = current.depth + 1;
    maxDepth = Math.max(maxDepth, nextDepth);

    pending.push({
      tree: current.tree.left,
      depth: nextDepth
    });

    pending.push({
      tree: current.tree.right,
      depth: nextDepth
    });
  }

  return maxDepth;
}
```

### 20.3. Correctness

- A non-empty root has depth 1.
- Children of a node at depth `d` have depth `d+1`.
- Each real node is visited once if the tree does not share branches as a DAG with repeats.
- `maxDepth` tracks the maximum depth encountered.
- When the worklist empties, every node reachable from the root has been visited.

### 20.4. When the Structure Is Not a Pure Tree

If input is a **cyclic graph** or a DAG sharing nodes, unguarded traversal can reprocess nodes or fail to stop. You then need:

- A `visited` set by identity/ID if each node should be visited once.
- Dedicated rules when computing **longest paths** on a DAG or graph.
- Cycle detection if inputs are not guaranteed to be trees.
- Memory bounds on the worklist/visited set.

Never apply a binary-tree height algorithm directly to an arbitrary graph and assume the result is valid.

### 20.5. Tail Recursion on One Branch Does Not Suffice for Multiple Branches

```ts
function visit<T>(tree: Tree<T>): void {
  if (tree.kind === "empty") return;
  visit(tree.left);
  visit(tree.right);
}
```

The call `visit(tree.left)` is **not in tail position** because `visit(tree.right)` follows it. `visit(tree.right)` is at the end, yet that **does not turn the algorithm into a chain of tail calls that eliminates all frames**. An explicit stack accurately models managing pending branches.

## 21. Asynchronous Cases and Lazy Evaluation

Recursion interacts with evaluation timing, Promises, and effects in ways that need separate care.

### 21.1. `async/await` Is Not a TCO Guarantee

```ts
async function loadPages(page: number): Promise<number> {
  const count = await fetchCount(page);
  if (count === 0) return 0;
  return count + await loadPages(page + 1);
}
```

The `+` happens after `await`, so this is not a simple tail call. Even when writing:

```ts
return await loadPages(page + 1);
```

do not infer from syntax that the **entire Promise/microtask chain and memory** will be tail-call optimized. Cancellation, retries, concurrency, network timeouts, and page limits must also be handled.

### 21.2. An Async Loop Is Usually Clearer

```ts
async function loadAllPages(
  firstPage: number
): Promise<number> {
  let page = firstPage;
  let total = 0;

  while (true) {
    const count = await fetchCount(page);

    if (count === 0) return total;

    total += count;
    page++;
  }
}
```

This is an **illustrative skeleton** only; `fetchCount` belongs to the shell and involves I/O, so it is not defined in the pure core of the practice program. Production code must enforce maximum page counts, overflow checks, cancellation, retry/backoff, and idempotency as required by the API.

### 21.3. Lazy Evaluation Can Build Large Thunks

In lazy languages like Haskell, an accumulator update can look tail-recursive yet still accumulate **thunks** on the heap if it builds unevaluated expression chains.

A classic example is lazy `foldl` with addition where the accumulator is not forced strictly. Using a **strict fold** variant like `foldl'` when appropriate prevents thunk buildup for many strict aggregations.

**Tail position and strictness are two orthogonal axes**: avoiding call frames alone is not enough to prevent retaining large heap structures.

### 21.4. Short-Circuiting and Recursion

An `exists` function over a list can stop as soon as a matching element is found. If the predicate callback has side effects, call counts depend on match position and traversal order. In FP design, keeping callbacks pure allows swapping recursion for loops or `some` without changing observable effects.

## 22. Complexity: Total Time, Stack, and Heap

Comparing approaches on linear sum `1..n`, assuming constant cost per `bigint` addition to simplify step counts:

| Implementation | Steps | Call stack | Additional allocations | Notes |
| --- | --- | --- | --- | --- |
| Non-tail recursion | O(n) | O(n) without special optimization | Runtime-dependent frames | Pending additions on unwind |
| Tail recursion, no TCO | O(n) | O(n) | Runtime-dependent frames | Tail syntax alone is insufficient |
| Tail recursion, **with guaranteed TCO** | O(n) | O(1) for call chain | Accumulator and related data | Still executes each step |
| Trampoline | O(n) steps | O(1) stack for step-returning thunks | O(n) total allocations in pattern | GC and allocation worth measuring |
| Loop | O(n) | O(1) | Local variables | Usually simplest |
| Closed-form formula | O(1) high-level bigint ops | O(1) | Large-number result | Bit complexity of bigint is not truly O(1) |

### 22.1. Big-O "O(1) Space" Must Specify What Is Measured

A `bigint` summation produces a result whose bit count grows with `n`. Saying **O(1) call stack** is far more accurate than claiming "O(1) overall memory."

Likewise, reversing an immutable list always constructs a new list of O(n) nodes; a TCO-optimized tail-recursive function cannot turn an **O(n) output** into 0 bytes.

### 22.2. Total Allocations Differ from Peak Retained Heap

In a trampoline, the pattern can allocate O(n) thunks/objects over its run, yet an iterative interpreter may keep only a **small number** of steps live at a time if old closures are unreachable elsewhere and GC reclaims them properly.

Never jump from "O(n) object allocations" to "O(n) objects retained simultaneously." Assessing peak heap requires a profiler.

### 22.3. JIT and Hidden Constants

A `while` loop may allocate less than a trampoline, yet actual speed on a given engine/CPU depends on inlining, escape analysis, GC, and profiling. **Never fabricate `ns/op` numbers or speedup claims**; measure them.

### 22.4. When Strict Stack Safety Is Contractually Required

"Does not overflow the call stack up to depth N=100,000" should be **tested explicitly** on the target runtime, or implemented with directly guaranteed constructs like loops/worklists. A tail-recursive function without guaranteed TCO **does not satisfy that contract by code review alone**.

## 23. Complete TypeScript ES2020 Program

`TailRecursionDemo.ts` illustrates:

- `sumNonTail` and `factorialNonTail` with post-call operations.
- `sumTail` and `factorialTail` using accumulators, **tested only on small `n`** because JS runtimes do not guarantee TCO.
- `sumIterative`, `sumByFormula`, and `sumWithTrampoline` working on large `n` without stack growing with `n`.
- `powerFastTail` reducing step count via exponentiation by squaring.
- Immutable `List<T>` with `reverseTail` and `reverseIterative`, verifying inputs stay unchanged.
- `Tree<T>` with `heightRecursive` for small trees and `heightIterative` for very deep trees.
- Value checks using independent expected oracles and properties across multiple `n`.

Save `TailRecursionDemo.ts`, compile with TypeScript `strict: true` targeting ES2020 or later, and run the emitted JavaScript with Node.js or a compatible JS environment.

```ts
// TailRecursionDemo.ts — TypeScript ES2020, no dependencies.

function check(condition: unknown, message: string): asserts condition {
  if (!condition) {
    throw new Error(message);
  }
}

function validateCount(n: number): void {
  if (!Number.isSafeInteger(n) || n < 0) {
    throw new RangeError(
      "n must be a non-negative safe integer"
    );
  }
}

// A. Non-tail version: pending addition during unwind.
function sumNonTail(n: number): bigint {
  validateCount(n);

  function go(k: number): bigint {
    if (k === 0) return 0n;
    return BigInt(k) + go(k - 1);
  }

  return go(n);
}

// B. Tail recursion with accumulator; JS does not guarantee TCO.
function sumTail(n: number): bigint {
  validateCount(n);

  function go(remaining: number, acc: bigint): bigint {
    if (remaining === 0) return acc;
    return go(remaining - 1, acc + BigInt(remaining));
  }

  return go(n, 0n);
}

// C. Direct loop: no linear call stack.
function sumIterative(n: number): bigint {
  validateCount(n);

  let remaining = n;
  let acc = 0n;

  while (remaining > 0) {
    acc += BigInt(remaining);
    remaining--;
  }

  return acc;
}

// D. Closed-form oracle independent of traversal.
function sumByFormula(n: number): bigint {
  validateCount(n);
  const bigN = BigInt(n);
  return bigN * (bigN + 1n) / 2n;
}

function factorialNonTail(n: number): bigint {
  validateCount(n);

  function go(k: number): bigint {
    if (k <= 1) return 1n;
    return BigInt(k) * go(k - 1);
  }

  return go(n);
}

function factorialTail(n: number): bigint {
  validateCount(n);

  function go(k: number, acc: bigint): bigint {
    if (k <= 1) return acc;
    return go(k - 1, acc * BigInt(k));
  }

  return go(n, 1n);
}

function factorialIterative(n: number): bigint {
  validateCount(n);

  let acc = 1n;

  for (let k = 2; k <= n; k++) {
    acc *= BigInt(k);
  }

  return acc;
}

// Trampoline data modeled as an explicit sum type.
type Bounce<T> =
  | Readonly<{ kind: "done"; value: T }>
  | Readonly<{ kind: "more"; next: () => Bounce<T> }>;

function done<T>(value: T): Bounce<T> {
  return { kind: "done", value };
}

function more<T>(next: () => Bounce<T>): Bounce<T> {
  return { kind: "more", next };
}

function runBounce<T>(initial: Bounce<T>): T {
  let step = initial;

  while (step.kind === "more") {
    step = step.next();
  }

  return step.value;
}

// Do NOT call step recursively IMMEDIATELY when constructing Bounce.
function sumWithTrampoline(n: number): bigint {
  validateCount(n);

  function step(
    remaining: number,
    acc: bigint
  ): Bounce<bigint> {
    if (remaining === 0) {
      return done(acc);
    }

    return more(() =>
      step(remaining - 1, acc + BigInt(remaining))
    );
  }

  return runBounce(step(n, 0n));
}

// Step-count optimization, distinct from stack optimization.
function powerFastTail(
  base: bigint,
  exponent: number
): bigint {
  validateCount(exponent);

  function go(
    currentBase: bigint,
    e: number,
    acc: bigint
  ): bigint {
    if (e === 0) return acc;

    const nextAcc = e % 2 === 1
      ? acc * currentBase
      : acc;

    return go(
      currentBase * currentBase,
      Math.floor(e / 2),
      nextAcc
    );
  }

  return go(base, exponent, 1n);
}

// Structurally immutable list.
type PList<T> =
  | Readonly<{ kind: "nil" }>
  | Readonly<{
      kind: "cons";
      head: T;
      tail: PList<T>;
    }>;

function fromArray<T>(values: readonly T[]): PList<T> {
  let output: PList<T> = { kind: "nil" };

  // reverse mutates only the temporary copy, never the input.
  for (const value of [...values].reverse()) {
    output = {
      kind: "cons",
      head: value,
      tail: output
    };
  }

  return output;
}

function toArray<T>(list: PList<T>): T[] {
  const result: T[] = [];
  let current: PList<T> = list;

  while (current.kind === "cons") {
    result.push(current.head);
    current = current.tail;
  }

  return result;
}

function reverseTail<T>(
  remaining: PList<T>,
  acc: PList<T> = { kind: "nil" }
): PList<T> {
  if (remaining.kind === "nil") return acc;

  return reverseTail(
    remaining.tail,
    { kind: "cons", head: remaining.head, tail: acc }
  );
}

function reverseIterative<T>(
  input: PList<T>
): PList<T> {
  let current: PList<T> = input;
  let result: PList<T> = { kind: "nil" };

  while (current.kind === "cons") {
    result = {
      kind: "cons",
      head: current.head,
      tail: result
    };

    current = current.tail;
  }

  return result;
}

// Branching tree, not tail-recursive when computing height.
type Tree<T> =
  | Readonly<{ kind: "empty" }>
  | Readonly<{
      kind: "node";
      value: T;
      left: Tree<T>;
      right: Tree<T>;
    }>;

function heightRecursive<T>(root: Tree<T>): number {
  if (root.kind === "empty") return 0;

  return 1 + Math.max(
    heightRecursive(root.left),
    heightRecursive(root.right)
  );
}

type WorkItem<T> = Readonly<{
  tree: Tree<T>;
  depth: number;
}>;

function heightIterative<T>(root: Tree<T>): number {
  const pending: WorkItem<T>[] = [
    { tree: root, depth: 0 }
  ];

  let maxDepth = 0;

  while (pending.length > 0) {
    const current = pending.pop();

    if (current === undefined
        || current.tree.kind === "empty") {
      continue;
    }

    const nextDepth = current.depth + 1;
    maxDepth = Math.max(maxDepth, nextDepth);

    pending.push({
      tree: current.tree.left,
      depth: nextDepth
    });

    pending.push({
      tree: current.tree.right,
      depth: nextDepth
    });
  }

  return maxDepth;
}

function runDemo(): void {
  // Do not pass very large n into sumNonTail/sumTail in JS.
  const smallCounts = [0, 1, 2, 3, 4, 10, 50, 100];

  for (const n of smallCounts) {
    const expected = sumByFormula(n);

    check(
      sumNonTail(n) === expected,
      "Non-tail sum failed at n=" + n
    );

    check(
      sumTail(n) === expected,
      "Tail sum failed at n=" + n
    );

    check(
      sumIterative(n) === expected,
      "Loop sum failed at n=" + n
    );

    check(
      sumWithTrampoline(n) === expected,
      "Trampoline sum failed at n=" + n
    );
  }

  // Large n without deep call stack chains.
  const large = 100_000;
  const expectedLarge = 5_000_050_000n;

  check(
    sumByFormula(large) === expectedLarge,
    "Large sum oracle wrong"
  );

  check(
    sumIterative(large) === expectedLarge,
    "Large loop sum wrong"
  );

  check(
    sumWithTrampoline(large) === expectedLarge,
    "Large trampoline sum wrong"
  );

  const smallFactorials = [0, 1, 2, 3, 4, 5, 10, 12];

  for (const n of smallFactorials) {
    const expected = factorialIterative(n);

    check(factorialNonTail(n) === expected,
      "Non-tail factorial wrong at " + n);

    check(factorialTail(n) === expected,
      "Tail factorial wrong at " + n);
  }

  check(factorialTail(12) === 479_001_600n,
    "12! failed precomputed oracle");

  check(powerFastTail(2n, 20) === 1_048_576n,
    "Fast power wrong");
  check(powerFastTail(7n, 0) === 1n,
    "Exponent 0 must be identity");

  // Verify old list stays unchanged on reversal.
  const original = fromArray([1, 2, 3, 4]);
  const tailReversed = reverseTail(original);
  const loopReversed = reverseIterative(original);

  check(
    toArray(original).join(",") === "1,2,3,4",
    "Input list was mutated"
  );

  check(
    toArray(tailReversed).join(",") === "4,3,2,1",
    "Tail-recursive list reverse wrong"
  );

  check(
    toArray(loopReversed).join(",") === "4,3,2,1",
    "Iterative list reverse wrong"
  );

  // Deep list: do not call reverseTail since JS does not promise TCO.
  const largeValues = Array.from(
    { length: 100_000 },
    (_, index) => index
  );

  const largeList = fromArray(largeValues);
  const largeReversed = reverseIterative(largeList);

  check(
    largeReversed.kind === "cons"
      && largeReversed.head === 99_999,
    "Deep list reverse wrong"
  );

  check(
    largeList.kind === "cons"
      && largeList.head === 0,
    "Original deep list was modified"
  );

  // Small tree: compare both height calculations.
  const empty: Tree<number> = { kind: "empty" };
  const tiny: Tree<number> = {
    kind: "node",
    value: 1,
    left: {
      kind: "node",
      value: 2,
      left: empty,
      right: empty
    },
    right: empty
  };

  check(heightRecursive(tiny) === 2,
    "Recursive height wrong");
  check(heightIterative(tiny) === 2,
    "Worklist height wrong");

  // Very deep skewed tree: use iterative algorithm only.
  let deep: Tree<number> = empty;

  for (let i = 0; i < 100_000; i++) {
    deep = {
      kind: "node",
      value: i,
      left: deep,
      right: empty
    };
  }

  check(heightIterative(deep) === 100_000,
    "Worklist failed on deep tree");

  let rejected = false;

  try {
    sumIterative(-1);
  } catch (error: unknown) {
    rejected = error instanceof RangeError;
  }

  check(rejected, "Must reject negative input");

  console.log(
    "PASS: tail recursion, trampoline, list, tree and invariants"
  );
  console.log(
    "sum(100000): " + sumWithTrampoline(large)
  );
  console.log(
    "factorial(12): " + factorialTail(12)
  );
  console.log(
    "reverse small: " + toArray(tailReversed).join(",")
  );
  console.log(
    "height(deep tree): " + heightIterative(deep)
  );
}

runDemo();
```

### 23.1. Running the Program

One way to compile:

```bash
tsc --strict --target ES2020 --lib ES2020,DOM TailRecursionDemo.ts
node TailRecursionDemo.js
```

The command assumes you have the TypeScript compiler (`tsc`) installed and Node.js supporting ES2020/`BigInt`. Including `DOM` in `--lib` gives TypeScript the `console` type when `@types/node` is not declared; in standard Node projects with `@types/node`, `lib` settings may differ.

Expected output:

```text
PASS: tail recursion, trampoline, list, tree and invariants
sum(100000): 5000050000
factorial(12): 479001600
reverse small: 4,3,2,1
height(deep tree): 100000
```

### 23.2. What the Demonstration Verifies

- `sumNonTail` and `sumTail` produce identical values on **small domains** and match the closed-form formula.
- `sumWithTrampoline` handles `n=100,000` **without deep nested call chains**.
- `sumIterative` gives the same result for `n=100,000`.
- Tail and non-tail factorials agree for small `n`; `12!` equals `479001600n`.
- Fast exponentiation takes O(log exponent) steps by squaring.
- `reverseTail` and `reverseIterative` keep the input list immutable.
- `reverseIterative` handles long lists without TCO.
- `heightRecursive` works on small trees; `heightIterative` handles deep skewed trees.
- Guards reject negative `n` before entering a non-terminating loop.

### 23.3. What the Code Does **Not** Prove

- Does not prove V8/Node optimizes or fails to optimize any specific tail call. The demo **avoids** direct recursion for large `n`.
- Does not establish the exact stack limit as 10,000, 100,000, or any other threshold; limits depend on engine and configuration.
- Does not benchmark heap/GC/CPU or trampoline speed versus loops.
- Does not deep-freeze all values inside `PList` or `Tree`; `Readonly` only enforces static type checks.
- Does not handle cyclic graphs, stack cancellation, resource limits, or async I/O.
- `bigint` arithmetic preserves exact integer values, yet its operational cost is not constant in bit width.
- The program demonstrates the alignment of **result types and algorithms**, not a proof of production stack safety for arbitrary structures outside tested domains.

## 24. Targeted Testing for Correctness and Stack Safety

A strong recursion test suite checks **both values and resources**.

### 24.1. Base Cases

| Function | Input | Expected |
| --- | --- | --- |
| Sum | `0` | `0n` |
| Sum | `1` | `1n` |
| Factorial | `0` | `1n` |
| Factorial | `1` | `1n` |
| Power | exponent = `0` | `1n` per lesson convention |
| List reverse | empty list | empty list |
| List reverse | single node | single node with same value |
| Tree height | empty | `0` |
| Tree height | single leaf | `1` |

### 24.2. Inductive Steps

Verify `sum(n) = sum(n - 1) + n` when `n > 0` and input is in domain.

Verify `factorial(n) = n × factorial(n - 1)` when `n > 0`.

Verify `reverse(reverse(xs))` has the same value sequence as `xs`. No reference identity required; compare contents.

### 24.3. Differential Testing and Independent Oracles

```text
expected = n(n+1)/2
sumNonTail(n) == expected  (small n)
sumTail(n) == expected     (small n)
sumIterative(n) == expected
sumTrampoline(n) == expected
```

Comparing `sumTail` solely against `sumNonTail` risks **both implementations sharing the same bug**. An independent formula increases defect detection.

### 24.4. Depth Testing

- For direct recursion, test `n` only within **known safe limits**; do not crash test suites pointlessly.
- For trampolines/loops, test representative depths (e.g., `n=100,000`) while monitoring time and heap.
- For trees, test balanced and deep skewed trees; algorithms must account for shape, not just node count.
- To claim a **compiler guarantees TCO**, rely on compiler documentation/semantics and compiler-checked annotations where available; do not infer it from one test not overflowing.

### 24.5. Negative Cases and Termination

- `n=-1`, `NaN`, `Infinity`, decimals, and numbers above `Number.MAX_SAFE_INTEGER` must be rejected if the entry contract expects non-negative safe integers.
- A cyclic list, if possible under the implementation, must be detected or rejected.
- For async pagination, enforce page limits, timeouts/cancellation, and backoff to prevent infinite looping.

### 24.6. Input Non-Mutation Property

Use frozen objects or save snapshots, invoke the function, and assert the input remains intact. In real applications, check nested mutable values and aliases per ownership boundaries; `readonly` alone is not runtime proof.

### 24.7. Mutation Testing

Mutants worth checking:

- `n - 1` changed to `n + 1`.
- Base case `n === 0` changed to `n === 1`.
- `acc + n` changed to `acc + n - 1`.
- `more(() => step(...))` changed to an immediate recursive call.
- Dropping one child branch during tree traversal.
- Reversing linked-list construction order wrongly in `reverseTail`.

Tests should catch wrong behavior, not merely verify a function has "tail" in its name.

## 25. Common Misconceptions

1. **"Having `return` before a call makes it tail recursion."** False if addition, multiplication, or wrapping happens afterward.
2. **"Tail recursion always uses O(1) stack on every runtime."** False: requires TCO execution.
3. **"TCO and tail recursion are the same thing."** No: one is a program structure, the other is a compiler/runtime optimization.
4. **"Only self-calls can be tail calls."** No: calling another function can also be in tail position.
5. **"Mutual recursion gets optimized just like self-recursion."** Not guaranteed; depends on the compiler.
6. **"TypeScript `strict` guarantees proper tail calls."** No: type checking and the JS runtime are separate.
7. **"JavaScript strict mode gives every engine TCO."** Cannot rely on that as a portable implementation guarantee.
8. **"The JVM always optimizes tail recursion."** Java/JVM provides no general guarantee.
9. **"`@tailrec` in Scala is just a comment."** No: it is a compiler-verified requirement for eligible cases.
10. **"Kotlin `tailrec` optimizes every call chain."** No: self-tail recursion conditions must be satisfied.
11. **"Python turns tail recursion into a loop automatically."** CPython does not support general TCO.
12. **"Tail recursion fixes infinite loops by itself."** No: inputs must still progress to a base case.
13. **"Tail recursion prevents numeric overflow."** No: arithmetic policy still needs checks.
14. **"Accumulators always preserve semantics."** False when reordering non-associative operations.
15. **"Converting factorial to tail form makes huge results use no memory."** False: `bigint` size still grows.
16. **"Tail-recursive list reversal uses O(1) total memory."** False: the immutable output list requires O(n) nodes.
17. **"Local mutation inside a loop makes a function impure."** Not if no external observable effects occur.
18. **"A pure function must be tail-recursive."** False: purity and tail position are independent.
19. **"TCO turns O(n) time into O(1) time."** No: it mainly saves call stack space.
20. **"More accumulator parameters always mean faster code."** No: inspect the generated code, data, and costs.
21. **"Direct CPS is always stack-safe."** No: nested continuations can still blow the stack when invoked.
22. **"Trampolines do not need loops."** They normally require an outer iterative interpreter.
23. **"A thunk in a trampoline can recurse eagerly and still be safe."** No: it must defer the next step and return control to the interpreter.
24. **"Trampolines allocate no objects."** `Bounce`/closure patterns allocate per step.
25. **"O(n) allocations means O(n) objects stay live simultaneously."** Not necessarily; retained heap differs from total allocations.
26. **"Inside `try/finally`, `return recurse()` definitely gets TCO."** No: `finally` still has post-call cleanup work.
27. **"Removing cleanup to enable TCO is a good optimization."** Can leak resources or break semantics.
28. **"`return await recurse()` guarantees tail-call elimination."** No general guarantee can be inferred for Promise chains.
29. **"In a lazy language, tail syntax prevents space leaks."** False: thunks and strictness still affect heap usage.
30. **"Two tree calls in one `return` are both tail calls."** No: combining work and multiple branches remain.
31. **"Keep recursing on deep trees because trees have many nodes."** Check height and runtime; skewed trees are dangerous.
32. **"An explicit worklist uses zero memory."** No: it moves pending work onto the heap.
33. **"Tree traversal and cyclic graph traversal are the same problem."** Graphs require visited/cycle handling.
34. **"TCO guarantees infinite recursion uses no resources."** No: it still burns CPU and can grow heap.
35. **"TCO preserves every stack frame in stack traces."** It can alter how debuggers view frames.
36. **"Benchmarking a recursive loop once is enough."** No: warmup, JIT, GC, and input distribution matter.
37. **"Passing n=1000 proves stack safety for n=10^9."** No: time and resource limits still apply.
38. **"No need to validate `n` because TypeScript typed it `number`."** False: `number` includes negatives, decimals, `NaN`, and `Infinity`.
39. **"A tail-recursive function with side effects becomes pure."** False: globals and I/O remain.
40. **"Using more FP features always yields a better design."** False: compare clarity, correctness, and workload.

## 26. Practice Exercises

**Exercise 1 — Identifying tail position.** Determine which calls are tail: `return f(x)`, `return f(x)+1`, `return 2*f(x)`, `return f(g(x))`. Explain `f` and `g` separately in the last expression.

**Exercise 2 — Tracing the stack.** List the pending operations when computing `sumNonTail(4)`. Why must unwinding happen before obtaining the final result?

**Exercise 3 — Accumulator conversion.** From `sum(n)=n+sum(n-1)`, write `sumTail(n,acc)`. Trace execution for `n=4`.

**Exercise 4 — Proof.** Use invariant `acc + Σ(1..n) = Σ(1..N)` to prove `sumTail` preserves the total sum.

**Exercise 5 — Factorial.** Write `factorialTail(5,1n)`, list every `(n,acc)` pair, and state the expected output.

**Exercise 6 — Arithmetic.** Why doesn't using `bigint` for factorial solve stack overflow risk? Why can't total memory be called O(1)?

**Exercise 7 — Algebraic laws.** On `[10,5,2]`, compute right-fold subtraction and left-fold subtraction starting from 0. Why can switching to a differently ordered accumulator produce wrong results?

**Exercise 8 — Lists.** For `A→B→C`, trace `reverseTail`, state how many new nodes are created, and explain why the input stays untouched.

**Exercise 9 — Trees.** Explain why `return 1+Math.max(height(left),height(right))` is not tail-recursive. Propose a stack-safe algorithm for deep trees.

**Exercise 10 — Tail call vs. tail recursion.** Does `format(x) { return stringify(x); }` have a tail call? Does it have recursion?

**Exercise 11 — TCO conditions.** Name four factors beyond `return recurse(...)` that determine whether a compiler optimizes tail calls.

**Exercise 12 — Runtimes.** Name one environment with an annotation/keyword for self-tail recursion and one without general TCO guarantees. How does that affect coding choices?

**Exercise 13 — `try/finally`.** Why doesn't `return recurse(...)` inside `try` with `finally` cleanup guarantee frame elimination?

**Exercise 14 — Mutual recursion.** Write `isEven`/`isOdd` calling each other in tail position. Convert them into a single loop with explicit state.

**Exercise 15 — Trampoline.** Write union `Bounce<T>` and `runBounce`. Why does `more(() => step(...))` differ from calling `step(...)` immediately?

**Exercise 16 — CPS.** Explain why turning pending multiplication into a continuation does not automatically guarantee stack safety.

**Exercise 17 — Loop equivalence.** Convert `sumTail(n,acc)` to `while`. State the invariant and the scope of local mutation.

**Exercise 18 — Closed formula.** Compute the sum `1..100_000` using `n(n+1)/2`; compare step complexity with loop/trampoline.

**Exercise 19 — Fast exponentiation.** Write state transitions of `powerFastTail` for base 2, exponent 13. Explain why step count scales logarithmically.

**Exercise 20 — Testing.** Propose an independent oracle, base cases, properties, and negative-input cases for sum/factorial functions.

**Exercise 21 — Trampoline memory.** Why doesn't O(n) thunk allocations necessarily mean O(n) peak live objects? What should be measured?

**Exercise 22 — Async.** For a paginated API caller, design an `async` loop with termination, cancellation/timeout, and page limits. Why is `return await recurse(...)` insufficient to conclude stack safety?

**Exercise 23 — Lazy evaluation.** What can a tail-recursive fold in a lazy language still accumulate? When is a strict fold needed?

**Exercise 24 — Defining stack safety.** Write a concrete test requirement for a deep tree-traversal function without relying on TCO guarantees in JavaScript.

**Exercise 25 — Synthesis.** A service processes a log of 2 million events, each transforming an immutable state. Compare direct recursion, unoptimized tail recursion, trampolining, a loop with a local mutable accumulator, and a persistent reducer. Choose a justified design and state its risks.

### Answer Guide

- **Exercise 1:** `f(x)` is tail; `f(x)+1` and `2*f(x)` are not; in `f(g(x))`, `g(x)` is not tail because `f` still runs afterward, whereas `f(...)` can be a tail call.
- **Exercise 2:** Pending additions `4,3,2,1`; base case returns `0` then unwinds `1→3→6→10`.
- **Exercise 3:** `if(n===0)return acc;return sumTail(n-1,acc+BigInt(n))`; `(4,0)→(3,4)→(2,7)→(1,9)→(0,10)`.
- **Exercise 4:** Each step updates `acc` to `acc+n` and `n` to `n-1`, keeping `acc+sum(1..n)`; at `n=0`, returning `acc` yields the original sum.
- **Exercise 5:** `(5,1)→(4,5)→(3,20)→(2,60)→(1,120)`, result `120n`.
- **Exercise 6:** `bigint` only preserves exact integers; call stack still grows if the runtime lacks TCO. Factorial digit size grows with `n`.
- **Exercise 7:** Right fold `10-(5-(2-0))=7`, left fold from 0 is `((0-10)-5)-2=-17`; subtraction is not associative.
- **Exercise 8:** Accumulator progresses `nil`, `A→nil`, `B→A→nil`, `C→B→A→nil`; 3 new nodes created, original nodes untouched.
- **Exercise 9:** `Math.max` and `+1` run after both calls; use an explicit DFS worklist storing node/depth to avoid deep call stacks.
- **Exercise 10:** Has a tail call to `stringify` if returned directly; no recursion because the function does not call itself.
- **Exercise 11:** `finally`/exception cleanup semantics, calling convention, mutual recursion, stack traces/debugging, compiler/runtime support.
- **Exercise 12:** Kotlin `tailrec` or Scala `@tailrec`; Java 17/Node lack general TCO guarantees. For deep inputs, use loops/trampolines.
- **Exercise 13:** `finally` still has cleanup work after the callee completes, so the caller frame cannot be assumed droppable.
- **Exercise 14:** `isEven(n)→isOdd(n-1)`, `isOdd(n)→isEven(n-1)`; loop decrements `remaining` and flips a parity boolean.
- **Exercise 15:** `Bounce=Done(value)|More(thunk)`; the interpreter invokes one thunk per iteration. Eager recursion before returning still grows the stack.
- **Exercise 16:** Nested continuations can form deep call chains upon execution; needs trampolining/looping or suitable runtime TCO.
- **Exercise 17:** `while(n>0){acc+=BigInt(n);n--}`; invariant keeps remaining sum + acc. Mutation stays strictly inside local state.
- **Exercise 18:** `100000×100001/2=5,000,050,000`; formula takes O(1) high-level ops, loop/trampoline takes O(n) steps (bigint bit cost still scales with digit length).
- **Exercise 19:** `(2,13,1)→(4,6,2)→(16,3,2)→(256,1,32)→(65536,0,8192)`; each step roughly halves the exponent.
- **Exercise 20:** Hand-computed sum/factorial formula oracles for small `n`, base 0/1, invariant/pairwise equivalence, and negative/`NaN` rejection.
- **Exercise 21:** Old thunks become unreachable after an interpreter step; measure allocation rate, live/peak heap, GC, and CPU.
- **Exercise 22:** `while` with `await fetchPage(page)`, end-of-data condition, page cap, timeout/cancellation; Promise chains lack guaranteed TCO.
- **Exercise 23:** Can accumulate unevaluated thunks/expressions on the heap; strict folds like `foldl'` help for strict reductions.
- **Exercise 24:** Example: process a 100,000-node single-branch tree on the target runtime, return exact height without throwing stack overflow, within defined memory/time budgets; use a worklist.
- **Exercise 25:** Direct and non-TCO tail recursion risk stack overflow; trampoline is stack-safe yet allocates thunks; a loop with local accumulator is usually simplest, or a persistent reducer if snapshots/rollback are needed. Test correctness, resources, failure/retry, and measure on real workload.

## 27. Selection Guide and Design Decisions

Once you understand the mechanics, choose an implementation via practical questions:

| Question | Direction to choose |
| --- | --- |
| Is depth tightly bounded small and validated? | Direct recursion can be readable and safe enough |
| Single self-call in tail position and compiler guarantees TCO? | Tail recursion fits; use compiler annotation if available |
| JS/JVM processing a very deep linear sequence? | Prefer a loop or tested trampoline |
| Multi-branch tree or graph? | Explicit worklist, with cycle handling if it is a graph |
| Need per-step state for undo/replay? | Pure reducer / persistent versions, with retention policy |
| Need CPS/interpreter/parser with complex control flow? | Trampoline or verified `Eval`/continuation abstraction |
| Resources needing cleanup after calls? | Design resource safety first; never assume `finally` gets TCO |
| Promises/network/cancellation? | Async loop with retry/idempotency policy in the shell |
| Runtime performance issue? | Optimize algorithm first; measure stack/heap/CPU next |

### 27.1. Review Checklist Before Calling a Function Stack-Safe

- [ ] Base cases cover the entire published input domain.
- [ ] Every recursive branch shrinks a progress measure.
- [ ] Identified whether every call is in tail position or has post-call work.
- [ ] If relying on TCO, confirmed the runtime/compiler **guarantees** it for that case.
- [ ] If not relying on TCO, selected the matching loop/trampoline/worklist.
- [ ] Distinguished call-stack space from output/heap/closures.
- [ ] Checked arithmetic, overflow, negative/`NaN` values, and depth.
- [ ] Tested base cases, boundaries, deep data, and non-mutation of inputs.
- [ ] Considered `try/finally`, I/O, async cancellation, and error semantics.
- [ ] If production-critical, measured performance and resources on representative workloads.

### 27.2. Decision Record Template

```text
Problem:
Size/depth limits:
Runtime/compiler:
Is TCO guaranteed?:
Arithmetic and error policy:
Options considered:
Oracles and property tests:
Depth test results:
CPU/GC/heap/latency measurements:
Chosen option:
Conditions to re-evaluate:
```

Keeping evidence for the decision beats any blanket claim that "tail recursion is always optimal."

## Conclusion

**Tail recursion is a property of program shape; tail-call optimization is a capability of a compiler/runtime.** When a recursive call sits in tail position, the current function has no operations left after the callee returns. That **enables** a runtime to reuse or eliminate frames, yet **does not guarantee** O(1) stack on TypeScript/JavaScript, Java, or every other language.

Converting to an **accumulator** turns pending work into forward-passed state. To preserve correctness, prove an invariant and watch operator ordering, especially with non-associative operations. When the runtime lacks reliable TCO, **trampolines** and **explicit loops/worklists** provide practical ways to handle deep inputs, trading off allocations, memory, and readability. For branching trees, lazy evaluation, Promises, or resources needing cleanup, account additionally for worklists, strictness, and infrastructure effects.

In Functional Programming, the goal is not forcing every algorithm into recursion, but **expressing state and transitions cleanly, keeping the core easy to test, picking an execution strategy suited to the language, and proving both correctness and resource bounds**.
