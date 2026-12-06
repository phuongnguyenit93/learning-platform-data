# Tail recursion and conditions for actual memory reduction

Tail recursion is often introduced as a way of writing recursive functions that can use constant stack memory. However, simply placing a recursive call at the end of a function is not enough to guarantee memory reduction. Two things must be distinguished: whether the call is actually in tail position, and whether the language, compiler, or runtime environment performs tail-call optimization.

A recursive function can be completely tail-structured yet still create a new stack frame on each call if the runtime does not eliminate the old call. Conversely, when the environment properly supports tail-call optimization, subsequent calls can reuse the current frame instead of accumulating multiple frames. In that case, recursion depth can grow with the input while stack memory remains constant.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, we analyze time, memory, and resource allocation relative to input size. This lesson belongs to the **Space and Allocation** chapter and focuses on tail recursion, tail position, tail-call optimization, converting computations into accumulator form, and the conditions required to actually reduce memory. We also distinguish stack memory from heap memory, output data, and the representation size of accumulated values.

After this lesson, you will be able to:

- Identify a recursive call in tail position and distinguish it from a call that still has operations to perform after returning.
- Convert certain non-tail-recursive functions into tail-recursive form using an accumulator variable.
- Explain why tail recursion only reduces stack memory when the runtime or compiler eliminates the old call frame.
- Analyze recursion depth and stack memory when tail-call optimization is absent.
- Distinguish stack memory, heap memory, input data, output data, and accumulated state.
- Recognize constraints that can prevent tail-call optimization.
- Accurately evaluate memory claims of a recursive algorithm according to the chosen language model and cost model.

## 1. What is tail recursion?

A function call is in **tail position** if, after that call returns, the calling function has no further computation to perform before returning the result to its caller.

For a recursive function, if the recursive call is the final operation on every execution path that continues recursion, we call it **tail recursion**.

Example:

    function countdown(n):
        if n == 0:
            return
        print(n)
        return countdown(n - 1)

After countdown(n - 1) finishes, the current function simply passes the return result upward. There is no multiplication, addition, string concatenation, or pending processing left to do. The call countdown(n - 1) is in tail position.

Conversely:

    function factorial(n):
        if n == 0:
            return 1
        return n * factorial(n - 1)

The call factorial(n - 1) is not in tail position. After the child call returns, the current function still has to multiply the result by n. That multiplication is pending work on each recursive frame.

### 1.1. Tail position is a property of control flow

Not only the final statement in the source code text can be in tail position. What matters is every operation along the execution path after the call.

Example:

    function sign_process(n):
        if n == 0:
            return 0
        if n > 0:
            return sign_process(n - 1)
        else:
            return sign_process(n + 1)

Both recursive calls are in tail position because each branch directly returns the result of the call.

A function with multiple branches can still be tail-recursive if all recursive branches are in tail position. Conversely, even a single branch with operations after the call is enough to make the function non-tail-recursive across all execution paths.

### 1.2. Direct return versus wrapping the result

The following two forms differ:

    return recurse(next_state)

    return transform(recurse(next_state))

The first form directly returns the result of the call. The second form must wait for recurse to finish before calling transform, so the call to recurse is not in tail position.

Similarly, the following expressions are usually not tail calls:

    return 1 + recurse(n - 1)
    return n * recurse(n - 1)
    return [head] + recurse(tail)
    result = recurse(next_state)
    return result + extra

In each case, the current function still has to add, multiply, construct a list, or process a value after the child call ends.

## 2. Why does ordinary recursion use stack memory?

When a function calls another function, the program usually needs to save state to resume after the call completes. This state is organized in a **stack frame**, which may contain:

- The return address.
- Parameters and local variables.
- Temporary values.
- Call-management information and data needed to resume execution.

With recursion, multiple calls to the same function can coexist simultaneously. If each call requires a constant-size frame and the recursion depth is \(D(n)\), stack memory is typically:

\[
S_{\text{stack}}(n)=\Theta(D(n))
\]

For example, a function counting down from n to 0 creates roughly n pending calls if the runtime does not optimize tail calls. The depth is \(\Theta(n)\), so stack memory is \(\Theta(n)\) frames.

For a recursive algorithm that halves the size on each call, the depth can be \(\Theta(\log n)\). In that case, if each frame has constant size, stack memory is \(\Theta(\log n)\).

### 2.1. Pending frames can hold data

In the non-tail factorial function:

    function factorial(n):
        if n <= 1:
            return 1
        return n * factorial(n - 1)

When calling factorial(n - 1), the current frame must keep n for multiplying later. The child call in turn keeps n - 1, then n - 2, continuing down to the base case.

When the deepest call returns, the frames are unwound in reverse order and perform the pending multiplications one by one. This is why the stack depth is proportional to n.

Without tail-call optimization, writing a recursive call at the end of an expression can still create new frames. Tail position describes a structure that is eligible for optimization; it does not by itself change how the runtime manages the stack.

## 3. Converting computations to tail-recursive form

To convert a non-tail-recursive function into tail form, we usually move the pending work into an **accumulator** parameter. Instead of keeping computations in old frames, the function updates the state and passes that state to the next call.

### 3.1. Factorial example

Non-tail form:

    function factorial(n):
        if n <= 1:
            return 1
        return n * factorial(n - 1)

Tail-recursive form:

    function factorial_tail(n, acc):
        if n <= 1:
            return acc
        return factorial_tail(n - 1, acc * n)

Wrapper function initializing the accumulator:

    function factorial(n):
        return factorial_tail(n, 1)

Assume the input n is a non-negative integer. At each step, acc holds the product of the factors already processed. When n reaches 1 or 0, acc is the result; the case n = 0 returns acc = 1, matching the convention 0! = 1.

The state invariant can be written as:

\[
acc\cdot n! = N!
\]

where \(N\) is the initial input value and n is the remaining part to process. Upon updating:

\[
(n,acc)\longrightarrow(n-1,acc\cdot n)
\]

we have:

\[
(acc\cdot n)\cdot(n-1)!
=acc\cdot n!
\]

Therefore the invariant is maintained. When n = 1, acc equals \(N!\). This is how to prove correctness of the transformation; tail-ness and stack optimization are a separate matter.

### 3.2. Comparing the two forms

| Property | Non-tail factorial | Tail factorial |
|---|---|---|
| Work after child call | Multiply by n | None left |
| Accumulated state | Held in pending frames | Passed via parameter acc |
| Call depth without optimization | \(\Theta(n)\) | \(\Theta(n)\) |
| Stack depth with tail optimization | Not applicable to this form | Can be \(\Theta(1)\) |
| Operation count time | \(\Theta(n)\) | \(\Theta(n)\) |

Converting to tail recursion does not automatically reduce the number of computation steps. The main benefit is enabling the runtime to eliminate call frames that are no longer needed.

### 3.3. Example: sum from 1 to n

Non-tail form:

    function sum(n):
        if n == 0:
            return 0
        return n + sum(n - 1)

Tail form:

    function sum_tail(n, acc):
        if n == 0:
            return acc
        return sum_tail(n - 1, acc + n)

Wrapper function:

    function sum(n):
        return sum_tail(n, 0)

The invariant is:

\[
acc+\frac{n(n+1)}2=\frac{N(N+1)}2
\]

with N as the initial input. When n decreases by one and acc increases by n, the sum on the left side is preserved. When n = 0, acc equals the desired sum.

Both versions perform \(\Theta(n)\) additions under the unit-cost model. If acc is an arbitrary-precision integer, the bit cost of each addition also depends on the number of bits of the accumulated value. The tail version has constant stack memory only if the environment performs tail-call optimization.

## 4. Conditions for tail recursion to actually reduce memory

Two levels of conditions must be distinguished.

**Program-level condition:** the recursive call must be in tail position. The current function has no work left to do after the call returns.

**Execution-level condition:** the compiler or runtime must perform **tail-call elimination** or guarantee **proper tail recursion**. Otherwise, each call can still create a new frame.

Only when both conditions align can we conclude that stack depth does not grow with the number of tail calls.

### 4.1. How does tail-call optimization work?

If the current call is in tail position, the current frame is no longer needed once control is transferred to the called function. The runtime can:

1. Evaluate the arguments for the next call.
2. Free or reuse the current frame.
3. Transfer control to the target function without keeping a new return frame for the old call.

For self-tail recursion, the compiler can transform the structure into a loop. For a tail call to another function, the runtime can forward control via a tail-call mechanism.

As a result, tail calls do not need to accumulate stack frames. In a model where each frame has constant size, the stack portion used for that call chain can drop from \(\Theta(D(n))\) to \(\Theta(1)\).

### 4.2. Tail recursion is not synonymous with tail optimization

Consider again:

    function countdown(n):
        if n == 0:
            return
        return countdown(n - 1)

This is structurally tail-recursive. However, if the environment does not eliminate the old frame, the program still uses \(\Theta(n)\) stack memory and may overflow the stack for large n.

Therefore, an accurate statement must be:

- The function has a tail-recursive structure.
- The runtime or compiler supports and actually applies tail-call optimization.
- Under that model, the tail-call chain uses constant stack memory.

One should not merely look at source code and definitively claim that stack memory is \(O(1)\).

### 4.3. Language guarantees and optional optimizations

Some languages or runtime specifications guarantee proper tail recursion; in those, a program can execute long chains of tail calls without accumulating corresponding stack frames.

In other environments, the compiler may optimize certain cases if calling conditions, calling conventions, and cleanup operations allow. This may be an optional optimization, depending on version, optimization level, or architecture.

Some environments do not commit to tail-call optimization in general. In that case, analysis must follow the guaranteed behavior of the runtime rather than relying on the code looking tail-recursive.

If memory limits are an important requirement, check language documentation, compiler documentation, and machine code or execution traces when necessary. Do not infer guarantees from a small test run because the depth is not large enough to expose accumulating stack frames.

## 5. Structural conditions and things that can prevent optimization

A call that appears to be at the end of a function may still not be optimized if program semantics require retaining state or performing cleanup work after the call.

### 5.1. Operations after the call

Example:

    function f(n):
        if n == 0:
            return 0
        value = f(n - 1)
        return value + 1

The call f(n - 1) is not in tail position because 1 still has to be added after returning.

It can be converted to accumulator form:

    function f_tail(n, acc):
        if n == 0:
            return acc
        return f_tail(n - 1, acc + 1)

The addition is performed before the next call, so the call is in tail position.

### 5.2. Cleanup after the call

A construct with finally, destructors, locks to release, or cleanup operations after the call may need to retain the current frame's state.

Conceptual example:

    function process(n):
        acquire_resource()
        try:
            return process(n - 1)
        finally:
            release_resource()

Even though the return statement contains the recursive call, the finally block still has to run after the child call finishes. Therefore, the current frame or equivalent cleanup information must be retained. One cannot assume this call is optimized like a simple tail call.

Similarly, if the function must close a file, free a resource, release a lock, or update a counter after the call, that work makes the call no longer a tail call in the required sense.

### 5.3. Exceptions and result handling

If a function wraps a call in an exception-handling mechanism, logs after the call returns, or converts errors into another result, the runtime may have to keep the handling context. Whether optimization is possible depends on the language's semantics and rules.

One should not conclude that every try/catch construct prevents optimization; one must examine the actual placement and handling. The principle is: if any behavior must still occur in the current frame after the call ends, eliminating the frame may be invalid.

### 5.4. Result-wrapping operations

The following forms are not direct tail calls:

    return wrap(recurse(state))
    return [item] + recurse(rest)
    return compare(recurse(left), other)

The current function needs to process the result of the child call to produce the final result. Sometimes the algorithm can be transformed to move that work into an accumulator parameter, but not every computation can be converted simply or without increasing data costs.

## 6. Direct tail recursion and mutual tail recursion

Tail recursion is not limited to a function calling itself.

### 6.1. Direct tail recursion

Examples like countdown or sum_tail call the currently running function itself. This case is usually easy to recognize and can be turned into a loop by a compiler.

### 6.2. Mutual tail recursion

Two functions can call each other in tail position:

    function is_even(n):
        if n == 0:
            return true
        return is_odd(n - 1)

    function is_odd(n):
        if n == 0:
            return false
        return is_even(n - 1)

Each call directly passes along the result of the other function. If the runtime supports general tail-call optimization, a chain of mutual calls can also use constant stack memory.

If only self-tail-recursion optimization exists without tail-call optimization to another function, this conclusion does not automatically apply. One must check the scope of the runtime's guarantees.

### 6.3. Multi-branch recursion is not necessarily tail recursion

Consider Fibonacci:

    function fib(n):
        if n <= 1:
            return n
        return fib(n - 1) + fib(n - 2)

There are two recursive calls, and after computing fib(n - 1), the function still has to compute fib(n - 2) and add the two results. The calls do not form a simple tail chain.

Although Fibonacci can be replaced by an iterative algorithm or an accumulator-state form, merely changing the syntax of individual calls is not enough. One must redesign the computation flow and analyze both operation count and memory.

## 7. Converting tail recursion into a loop

A more reliable way to implement this in environments without guaranteed tail optimization is to write the accumulated state as an explicit loop.

Example:

    function factorial_iterative(n):
        acc = 1
        while n > 1:
            acc = acc * n
            n = n - 1
        return acc

The loop maintains two state variables, n and acc. Each iteration performs the same update as the tail-recursive version. Control memory does not grow with the number of iterations.

### 7.1. Correspondence between tail recursion and a loop

| Tail recursion | Loop |
|---|---|
| Parameter n | State variable n |
| Parameter acc | Accumulator variable acc |
| Call with n-1 | Update n = n-1 |
| Pass acc*n | Update acc = acc*n |
| Base case | Exit condition |
| Return acc | Return variable acc |

A correct conversion needs to preserve the update order and stopping condition. If there are multiple branches, each branch must be translated into the corresponding state update.

### 7.2. Proving the two versions equivalent

A loop invariant can be used. For factorial, the invariant:

\[
acc\cdot n! = N!
\]

holds at the start. After each iteration, the state update preserves the left-hand side. When the stopping condition n ≤ 1 holds, acc equals the result to return.

For the tail-recursive version, the same invariant is passed through parameters. Therefore, the two implementations compute the same result if the input domain and edge-case handling are identical.

Converting to a loop removes dependence on the runtime's recursion optimization, but does not change the number of multiplications in the operation-counting model: there are still \(\Theta(n)\) multiplications. For arbitrary-precision integers, the bit cost of each multiplication also depends on operand length.

## 8. Which memory can tail recursion reduce?

When saying tail recursion reduces memory, one must specify which type of memory.

### 8.1. Stack memory

This is the direct benefit. If each tail call is optimized and does not need to keep the old frame, a call chain of depth \(D(n)\) can use only \(O(1)\) stack frames.

Without optimization, the number of frames remains proportional to the depth:

\[
S_{\text{stack}}(n)=\Theta(D(n))
\]

### 8.2. Heap memory

An accumulator variable may hold a data structure allocated on the heap. Tail-call optimization does not automatically free objects that are still referenced.

For example, if each step creates a new node in an immutable linked list and passes that list through the accumulator parameter, the stack may be constant while the heap still grows linearly with the number of created nodes.

### 8.3. Input and output memory

An algorithm can use \(O(1)\) stack memory yet still require \(O(n)\) memory to store the input or the result.

If the problem requires producing a list of n elements, the output alone requires \(\Omega(n)\) storage cells in a model where each element occupies one cell. One cannot claim total memory is \(O(1)\) solely because recursive calls are optimized.

### 8.4. Accumulated state memory

The size of parameter acc can also grow with the input. For arbitrary-precision integers, the factorial value has a bit count growing as \(\Theta(n\log n)\). In a fixed machine-word model, acc may be viewed as an integer whose word count grows with size; in the bit model, the actual bit count must be accounted for.

Therefore, the statement "tail recursion uses \(O(1)\) memory" is usually true only for the number of stack frames in a unit-cost model and when the accumulated state has fixed size. The scope of memory being measured must be stated clearly.

## 9. Time and space complexity analysis

Consider the function countdown(n) decrementing n by one until 0.

- The number of calls or iterations is \(\Theta(n)\).
- Time is \(\Theta(n)\), if each step has constant cost.
- Without tail-call optimization, stack memory is \(\Theta(n)\).
- With tail-call optimization, stack memory is \(\Theta(1)\).
- When converted to an explicit loop, control memory is also \(\Theta(1)\).

Tail-call optimization does not reduce the step count from n to log n. It changes how execution state is stored, not how many updates the algorithm performs.

### 9.1. Comparison with halving recursion

Consider recursive binary search:

    function binary_search(A, left, right, target):
        if left > right:
            return NOT_FOUND
        mid = floor((left + right) / 2)
        if A[mid] == target:
            return mid
        if target < A[mid]:
            return binary_search(A, left, mid - 1, target)
        return binary_search(A, mid + 1, right, target)

The recursive calls are in tail position because the result is returned directly. The depth is \(O(\log n)\) since the search interval is halved.

- Without tail-call optimization: stack is \(O(\log n)\).
- With tail-call optimization: the stack portion for the call chain can be \(O(1)\).
- Time remains \(O(\log n)\).

In this example, even without optimization, stack memory is already logarithmic rather than linear. Tail optimization further reduces the number of stack frames, but does not change the search time.

### 9.2. When depth is not n

Do not infer that recursion depth equals input size if each call reduces size in a different way.

- Decreasing by one: depth can be \(\Theta(n)\).
- Halving: depth is usually \(\Theta(\log n)\).
- Decreasing by another fixed step: usually still \(\Theta(n)\).
- Multiple recursive branches: depth and total number of calls are two different quantities.

Stack memory usually depends on the maximum depth of the active call chain, not the total number of calls ever executed. An algorithm can make many sequential calls while having a small maximum depth.

## 10. Termination conditions and correctness of tail recursion

Tail-call optimization does not prove that a function terminates. A function can recurse tail-wise infinitely without overflowing the stack if the runtime reuses frames, yet still fail to complete its task.

Example:

    function loop_forever(n):
        return loop_forever(n + 1)

This is a tail call, but no base case is reached. If the runtime supports proper tail recursion, the program can run indefinitely without increasing stack frames; that does not turn the algorithm into a terminating one.

To prove a tail-recursive function is correct and terminates, two separate arguments are needed:

1. **Correctness:** identify an invariant of the parameters or prove by induction that the returned result matches the specification.
2. **Termination:** choose a variant function over a well-ordered set, such as the natural numbers, and prove it strictly decreases on every continuing call.

For factorial_tail(n, acc), one can choose the variant function V(n)=n when n is a non-negative integer. Each subsequent call decreases n by one. When n reaches the base case, the process stops.

## 11. Tail recursion and intermediate data allocation

Some conversions to tail form can change how data is allocated. One must examine whether the accumulated state is updated in place or creates new objects.

### 11.1. Creating a new list at each step

Suppose an algorithm builds a result list by prepending elements to an immutable list:

    function reverse_tail(items, acc):
        if items is empty:
            return acc
        return reverse_tail(items.tail, cons(items.head, acc))

The call is a tail call. If the runtime optimizes the call, stack memory can be \(O(1)\). However, each step creates a new cons node, so the heap requires \(O(n)\) nodes for the result list.

If the input list is preserved and the result must be a new list, linear allocation is reasonable. Tail optimization does not eliminate the need to store the result.

### 11.2. Updating structures in place

If the data structure permits safe in-place updates, the algorithm can reduce intermediate allocations. However, in-place updates may mutate input data or affect other references. One must consider immutability requirements, ownership, and data aliasing before concluding that memory decreases.

### 11.3. The accumulator can grow over time

A parameter acc does not necessarily occupy a fixed size. For example, if acc is a string with characters appended at each step, some languages may create a new string and copy the old contents. In that case:

- The number of stack frames can be \(O(1)\) with tail optimization.
- Total allocated data can exceed \(O(n)\), depending on how string concatenation works.
- Concurrent live memory may differ from total bytes allocated across the entire execution.

One must distinguish **peak live memory** from **total allocated bytes**. These two quantities are not the same.

## 12. Languages, compilers, and runtimes

The ability to optimize tail calls depends on the execution environment.

### 12.1. Language-level guarantees

A language may specify proper tail recursion as part of its semantics. In that case, executing a chain of calls in tail position must not increase stack space with the number of calls.

This is a stronger guarantee than an optimization that a compiler performs only in certain cases. When designing algorithms that rely on constant stack memory, a language guarantee is a reliable foundation.

### 12.2. Optional compiler optimizations

A compiler may recognize a tail call and turn it into a jump or loop. This capability can depend on:

- Compilation optimization level.
- Calling convention and target architecture.
- Return type and parameter-passing mechanism.
- Whether cleanup code must run after the call.
- Whether stack information must be kept for debugging or state inspection.
- Whether the call is self-recursive or targets another function.

If optimization is not guaranteed, a different build or a small code change can produce different results.

### 12.3. Verification in a real environment

When stack memory is a requirement:

1. Read official documentation on proper tail recursion or tail-call optimization.
2. Check compiler options and optimization conditions.
3. Inspect machine code or intermediate representation if needed to verify the compiler eliminated frames.
4. Measure stack usage with increasing input sizes.
5. Compare against an explicit loop version.
6. Record the runtime version, compiler version, and measurement configuration.

Empirical measurement can confirm the behavior of a specific build, but does not replace a semantic guarantee across all versions or all platforms.

## 13. Common mistakes

**Assuming the textually last call is always a tail call.** One must check the remaining work on the execution path, not just source line placement.

**Assuming tail recursion automatically uses constant stack.** That is only true when the runtime or compiler performs the appropriate optimization or the language guarantees proper tail recursion.

**Confusing tail optimization with time reduction.** The number of computation steps can remain the same. The primary benefit is reducing stack frames.

**Failing to move pending work into state.** Multiplication, addition, or processing the result after the call makes the call no longer in tail position.

**Forgetting the stopping condition.** An infinite tail call may not grow the stack yet still fail to terminate.

**Counting only the stack while ignoring the heap.** Accumulator parameters, lists, strings, and intermediate results can still consume memory growing with n.

**Calling memory O(1) without stating the model.** A large integer can take more bits as its value grows. One must clarify whether measuring machine words, bits, stack frames, or total memory.

**Relying on a small measurement.** Small depths may not reveal stack limits or the runtime's lack of tail-call optimization.

## 14. Process for evaluating a tail-recursive function

When reading or designing a recursive function, follow this process:

1. **Identify the base case.** State the stopping condition and return value.
2. **Trace every recursive branch.** Check whether the call returns its result directly or still has operations after returning.
3. **Define the accumulated state.** If converting to tail recursion, describe the meaning of each new parameter.
4. **Write the invariant.** Prove that parameter updates preserve the relationship to the desired result.
5. **Prove termination.** Choose a strictly decreasing variant function on the natural numbers or a well-ordered set.
6. **Compute depth.** Determine the maximum number of active calls as a function of input size.
7. **Check runtime guarantees.** Verify whether tail-call optimization or proper tail recursion is present.
8. **Account for memory types separately.** Analyze stack, heap, input, output, and accumulated state.
9. **Evaluate time cost.** Count steps and operation costs, including when accumulated state changes size.
10. **Compare with a loop.** If tail optimization is not guaranteed, consider translating the state into an explicit loop.

This process helps separate properties of the algorithm from specific behaviors of the compiler and runtime.

## 15. Self-check exercises

### Exercise 1: Identifying tail position

Is the following function tail-recursive?

    function f(n):
        if n == 0:
            return 0
        return f(n - 1) + 1

**Reference answer:** No. After f(n-1) returns, the current function still adds 1. It can be converted to tail form using an acc parameter and updating acc+1 before the next call.

### Exercise 2: Converting factorial

Write the tail-recursive form of factorial and state the meaning of the accumulator parameter.

**Reference answer:**

    function fact_tail(n, acc):
        if n <= 1:
            return acc
        return fact_tail(n - 1, acc * n)

The parameter acc stores the product of the factors already processed. The invariant is that acc times n factorial equals the factorial of the initial input.

### Exercise 3: Stack complexity

A function counting down from n to 0 is tail-recursive. If the runtime does not optimize tail calls, what order is the stack memory?

**Reference answer:** There are \(\Theta(n)\) active calls, each frame having constant size, so stack memory is \(\Theta(n)\).

### Exercise 4: Memory reduction condition

A function has a recursive call in tail position. Can we conclude the stack uses \(O(1)\)?

**Reference answer:** Not yet. We need to know whether the runtime or compiler performs tail-call optimization or whether the language guarantees proper tail recursion. Without optimization, call frames can still accumulate.

### Exercise 5: Distinguishing stack and heap

A tail-recursive function creates a new list node at each step and passes the accumulated list to the next call. If tail calls are optimized, which memory can still grow with n?

**Reference answer:** Heap memory used for the list nodes can still be \(\Theta(n)\). Tail-call optimization only eliminates stack frame accumulation; it does not delete objects that are still referenced.

### Exercise 6: Checking correctness and termination

For the tail-recursive factorial function, state an invariant and a variant function.

**Reference answer:** The invariant is \(acc\cdot n!=N!\), where N is the initial input. A variant function can be chosen as \(V(n)=n\) over non-negative integers; each subsequent call decreases n by one until reaching the base case.

### Exercise 7: Mutual tail recursion

Two functions is_even and is_odd call each other in tail position. What is required for the call chain to use constant stack memory?

**Reference answer:** The runtime must support general tail-call optimization or the language must guarantee proper tail recursion for calls to other functions as well. Self-tail-recursion optimization alone is not sufficient to infer this.

## 16. Key takeaways

Tail recursion is a structure in which the recursive call is the final work of the function on the corresponding execution path. To reduce stack memory, an execution-level condition is also required: the runtime or compiler must eliminate the old call frame, or the language must guarantee proper tail recursion.

An accumulator variable can move pending computation into state passed between calls, as in factorial and the sum from 1 to n. However, tail optimization does not by itself reduce step counts, does not prove the algorithm terminates, and does not eliminate heap memory or output data. During analysis, separate call depth, stack memory, heap memory, accumulated state size, and time cost; conclude \(O(1)\) only for the portion of memory actually reused by the runtime.
