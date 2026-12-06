# Distinguishing a mathematical function from an algorithm computing it

In mathematics, a function describes a mapping that determines a unique output for each input in its domain. In programming, we write programs to accept data, perform computational steps, and produce results. The two concepts are closely related, yet not identical: a mathematical function is a specification of an input–output relation, whereas a program is an execution procedure on a computer.

Distinguishing the two concepts helps us specify requirements accurately, check whether a program is correct, identify overflow or rounding errors, and analyze computational cost. A program is considered a correct implementation of a mathematical function only when it realizes the specified mapping across the stipulated input domain, with an appropriate representation and execution conditions.

## 1. What is a mathematical function?

A mathematical function \(f:A\rightarrow B\) is a mapping that assigns to each element \(x\in A\) exactly one element \(f(x)\in B\). Three components must be specified:

- **Domain** \(A\): the set of valid inputs.
- **Codomain** \(B\): the set containing allowed outputs.
- **Mapping rule** \(f\): specifies the output corresponding to each input.

Example:

\[
f:\mathbb Z\rightarrow\mathbb Z,\qquad f(x)=x^2.
\]

For each integer \(x\), the function returns exactly one integer \(x^2\). We have \(f(3)=9\), \(f(-3)=9\), \(f(0)=0\).

A mathematical function is determined by its input–output mapping. We do not need to know whether the calculation is performed by how many additions, using a loop, or using a lookup table. If two methods of computation yield the same output on every input in the domain, they represent the same mathematical function.

### 1.1. Total functions and partial functions

A function \(f:A\rightarrow B\) by standard definition must have a value for every element \(x\in A\). Then \(f\) is a **total** function on \(A\).

For example, addition:

\[
add:\mathbb Z\times\mathbb Z\rightarrow\mathbb Z,\qquad
add(a,b)=a+b
\]

is a total function because the sum of two integers is always an integer.

A rule may be undefined on some inputs. For instance, division:

\[
q(a,b)=\frac ab
\]

is undefined when \(b=0\). If the intended domain is \(\mathbb Z\times\mathbb Z\), this is not a total function on that domain. It can be modeled as a partial function, or the domain can be restricted to:

\[
q:(\mathbb Z\times(\mathbb Z\setminus\{0\}))\rightarrow\mathbb Q.
\]

Stating the domain helps distinguish an invalid input case from a bug in the program.

### 1.2. One input must have exactly one output

An arbitrary relation can associate one input with multiple outputs or no output. A mathematical function does not allow that on its domain: each input must have exactly one result.

For example, the rule "for \(x\), choose a number \(y\) such that \(y^2=x\)" does not uniquely determine \(y\) when \(x>0\), because there are two roots \(\sqrt{x}\) and \(-\sqrt{x}\). To have a function, we must add a convention, such as choosing the non-negative square root:

\[
sqrt:[0,\infty)\rightarrow[0,\infty),\qquad
sqrt(x)=\text{non-negative square root of }x.
\]

A program also needs clear handling rules so that each execution with the same valid input produces a result consistent with the specification.

## 2. A program is an execution procedure

A program is a finite description of instructions that a computer executes. When running, a program can:

- Read and validate inputs.
- Store data in variables or data structures.
- Perform operations, branching, and looping.
- Call functions or interact with external systems.
- Write results, mutate state, or raise errors.

For example, a program computing the square of an integer can be written:

~~~java
static long square(long x) {
    return x * x;
}
~~~

The snippet describes how to perform multiplication on the long type. Meanwhile, the mathematical function \(f(x)=x^2\) on \(\mathbb Z\) uses mathematical integers not bounded by bit width. The two descriptions coincide only on those inputs where multiplication in the long type accurately represents the mathematical result.

A program can be viewed as an implementation of a function if it satisfies appropriate conditions on inputs, outputs, termination, and correctness. Yet not every program is solely the computation of a pure function: a program can mutate state, write files, send network requests, or depend on external data.

## 3. Mathematical specification and implementation

When saying program \(P\) computes function \(f:A\rightarrow B\), we need to relate the machine's data representation to mathematical objects.

Suppose:

- \(encode_A\) converts mathematical input \(x\in A\) into a machine representation.
- \(P\) runs on that representation and produces machine result \(r\).
- \(decode_B\) interprets the machine result as a value in \(B\).

The correctness condition on outputs can be written:

\[
decode_B(P(encode_A(x)))=f(x)
\]

for every valid input \(x\in A\), while the program must also terminate successfully according to the established contract.

In practice, it is not always necessary to separately define the two functions encode/decode. However, this viewpoint helps us recognize that data inside a machine is a representation of mathematical objects, and operations on the representation must correspond to the specified operations.

### 3.1. Comparison table

| Aspect | Mathematical function | Program computing the function |
|---|---|---|
| Nature | Mapping between sets | Procedure consisting of executable instructions |
| Input | Element of the domain | Value encoded via a data type |
| Output | An element of the codomain | Return value, result, or error state |
| Time | Not part of the definition | Has runtime and resource consumption |
| Termination | A total function already has a value for every domain input | A program may fail to terminate |
| Precision | According to mathematical rules | Depends on data types and implementation |
| Side effects | Not described by a mere mapping | May mutate state or environment |
| Verification | Proving properties of the mapping | Proving the program matches the specification and testing the implementation |

## 4. Example: the same mathematical function, multiple programs

Consider the function:

\[
f:\mathbb N\rightarrow\mathbb N,\qquad f(n)=1+2+\cdots+n
\]

with the convention \(\mathbb N=\{0,1,2,\ldots\}\). We have the formula:

\[
f(n)=\frac{n(n+1)}2.
\]

The function can be computed with a loop:

~~~java
static long sumLoop(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be non-negative");
    }
    long sum = 0;
    for (long i = 1; i <= n; i++) {
        sum += i;
    }
    return sum;
}
~~~

Or using the closed-form formula:

~~~java
static long sumFormula(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be non-negative");
    }
    long value = n;
    return value * (value + 1) / 2;
}
~~~

In these two examples, the input domain is restricted to integers from 0 up to the maximum value of int. The loop variable uses type long to avoid overflow on the increment step after \(i\) reaches the maximum int value; the intermediate variable in the formula also uses long. On this domain, the largest sum still fits within the long domain.

At the mathematical level, both approaches aim to compute the same function \(f\). Yet to conclude the two programs are equivalent, one must examine:

- Whether they accept the same input domain.
- Whether both terminate on every allowed input.
- Whether intermediate operations overflow.
- Whether the returned result equals \(f(n)\).

The loop performs \(n\) additions, whereas the closed-form formula uses a fixed number of operations. However, the closed-form formula can still be wrong if the multiplication \(n(n+1)\) overflows the numeric type before dividing by 2. An algorithm with fewer steps does not automatically imply a correct implementation across all representable values.

## 5. Mathematical domains can be larger than data type domains

In mathematics, \(\mathbb Z\) contains infinitely many integers. A standard computer integer type represents only a finite domain.

For example, a 64-bit signed integer typically has the domain:

\[
-2^{63}\le x\le 2^{63}-1.
\]

Therefore, the mathematical function:

\[
f:\mathbb Z\rightarrow\mathbb Z,\qquad f(x)=x+1
\]

is defined for every integer. Yet a program using a 64-bit integer type cannot represent the result \(2^{63}\) when the input is \(2^{63}-1\).

Depending on the language and data type, an out-of-range operation may wrap around according to the type's rules, throw an exception, or exhibit other behavior. Hence, one cannot assume by default that a program computes addition accurately across all of \(\mathbb Z\).

There are three common ways to handle this:

1. Restrict the input domain with a precondition so that every result fits within the representable domain.
2. Use a numeric type with a larger range or arbitrary-precision integers.
3. Explicitly define the behavior when the result goes out of range, such as reporting an error or returning a failure status.

Each choice yields a different program contract. One must state the contract explicitly instead of implicitly assuming machine data types share the same domain as mathematical objects.

## 6. Mathematical real numbers and floating-point numbers

The set of real numbers \(\mathbb R\) contains infinitely many values, many of which cannot be represented exactly by a finite bit sequence in a fixed floating-point format. Programs usually use floating-point types to store approximate values.

For example, the decimal \(0.1\) has no finite binary representation. Therefore, the stored value may be close to \(0.1\), yet not equal to the exact real number \(1/10\).

If the mathematical function is:

\[
f(x)=x^2,
\]

a floating-point program typically computes a value \(\widehat f(x)\) close to \(f(x)\), affected by representation error and rounding in intermediate operations.

In that case, an appropriate requirement may be an error bound:

\[
|\widehat f(x)-f(x)|\le\varepsilon
\]

on the specified input domain, with \(\varepsilon\) as the allowed error tolerance. This is an approximation specification, distinct from an exact equality requirement.

Therefore, when testing numerical programs, one should not compare floating-point values using exact equality by default. One needs to choose an absolute error criterion, a relative error criterion, or a standard appropriate to the problem.

## 7. Programs may fail to terminate

A total function \(f:A\rightarrow B\) assigns a value to every \(x\in A\). For a program to realize that total function properly, the program must terminate and produce the corresponding result on every valid input.

For example, the following code does not terminate for any input:

~~~text
compute(n):
    while true:
        doSomething()
~~~

It cannot implement a total function from input \(n\) to a finite result, because it never returns.

A program may:

- **Terminate successfully:** return a result.
- **Report an error:** reject the input or detect an unsupported situation.
- **Fail to terminate:** run infinitely or get stuck in a loop.
- **Be stopped externally:** e.g., timeout or cancellation.

These cases must be distinguished in the specification. If the mathematical function is defined only on a subdomain, the program may reject out-of-domain inputs, yet must validate and report errors in the specified manner.

### 7.1. Partial correctness and total correctness

In program logic, the Hoare triple:

\[
\{P\}\ C\ \{Q\}
\]

is read as: if precondition \(P\) holds before running program \(C\), and \(C\) terminates, then postcondition \(Q\) holds afterward.

This is typically how **partial correctness** is stated: when the program terminates, the result satisfies the postcondition. It does not by itself prove that the program will terminate.

**Total correctness** requires both:

1. Partial correctness: if it terminates, the result is correct.
2. Termination: the program terminates for every input satisfying the precondition.

If we want to prove a program computes function \(f\), we can set:

\[
P:\ x\in A,\qquad Q:\ result=f(x).
\]

Then prove that the program terminates and the postcondition holds. With finite data types, one must add the condition that the result is represented accurately or satisfies the stipulated approximation standard.

## 8. Side effects and program state

A mathematical function describes only inputs and outputs. The same input always has the same output according to the defined mapping. A program can also alter external state:

- Writing data to a file.
- Updating a database.
- Mutating global variables.
- Sending messages over a network.
- Reading the system clock or random data.

For example, a procedure that takes an account balance and updates the new balance does not merely return a value; it also mutates the account state. A more suitable mathematical model can be a function on state:

\[
T:S\times I\rightarrow S\times O,
\]

where \(S\) is the set of states, \(I\) is the set of inputs, and \(O\) is the set of outputs. The state transition function \(T\) describes both the new state and the result.

If a program reads random data or depends on the environment, the same explicit input can produce multiple results. In that case, a simple mathematical function \(f:A\rightarrow B\) may not suffice to describe it; we need to include state, environment parameters, or a probabilistic model.

### 8.1. Pure functions in programming

A pure function usually has two characteristics:

- Its result depends only on its input arguments.
- Calling the function creates no observable side effects.

Pure functions are closer to the mathematical function model, making them easier to reason about, test, and replace calls with computed results. However, a pure function in a program is still subject to data type limits, exceptions, and termination.

## 9. Efficiency is not part of a function's definition

Two programs can compute the same mathematical function yet have very different costs. For example, computing the sum \(1+\cdots+n\) with a loop takes \(O(n)\) additions; using the closed-form formula takes a fixed number of operations, i.e., \(O(1)\) arithmetic operations in a simple cost model.

A mathematical function does not dictate:

- How much time the program needs.
- How much memory the program uses.
- Whether the program uses recursion or iteration.
- Whether the program leverages caching or parallel computation.

Those are properties of the algorithm and implementation. When evaluating a program, we must consider simultaneously:

1. **Correctness:** does the output conform to the specification?
2. **Termination:** does the program stop on every promised input?
3. **Efficiency:** do time and memory meet requirements?
4. **Operational behavior:** does the program handle errors, resources, and state according to the contract?

A slow program can still compute a function correctly. A very fast program can still be wrong if it returns an incorrect result or fails to handle the full input domain.

## 10. Procedure to determine whether a program correctly computes a function

When reviewing an implementation, follow these steps:

1. **Write the function specification:** clearly state \(f:A\rightarrow B\), the formula, or the mapping rule.
2. **Identify the actual input domain:** which values does the data type allow, and what preconditions or bounds exist?
3. **Identify the representation:** how inputs are encoded and outputs are interpreted as mathematical values.
4. **Read the execution flow:** examine branches, loops, recursion, exceptions, and side effects.
5. **Check termination:** prove or determine the conditions under which the program stops.
6. **Check the postcondition:** prove that the returned result equals \(f(x)\), or satisfies the stipulated error bound.
7. **Check boundaries:** test minimum, maximum, empty, out-of-domain inputs, and cases prone to overflow or division by 0.
8. **Analyze efficiency:** evaluate time and memory on the expected input domain.

These steps separate the question "does the program compute the right function?" from the question "does the program run efficiently?".

## 11. Analysis example: the absolute value function

Consider the mathematical function:

\[
abs:\mathbb Z\rightarrow\mathbb N,\qquad
abs(x)=
\begin{cases}
x,&x\ge0,\\
-x,&x<0.
\end{cases}
\]

An implementation using signed integers:

~~~java
static long abs(long x) {
    return x >= 0 ? x : -x;
}
~~~

For most long values, the program returns the desired absolute value. However, the minimum value of a 64-bit signed integer is \(-2^{63}\), whereas \(2^{63}\) cannot be represented in the long type. Therefore, negating the minimum value cannot yield the exact mathematical result within the same type.

To implement it correctly over the entire long domain, a different contract must be chosen, for example:

- Reject the minimum value and report overflow.
- Return the result using a type with a wider domain.
- Use arbitrary-precision integers.

The mathematical function abs on \(\mathbb Z\) remains fully defined. The issue lies in the representation limits of the program.

## 12. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Treating a mathematical formula as an algorithm | A formula does not describe instruction order or cost | Separate function specification from computation method |
| Assuming a program always terminates | Loops or recursion may run infinitely | Prove termination conditions |
| Assuming integer types are identical to \(\mathbb Z\) | Machine types have finite domains | Identify representable domains and handle overflow |
| Treating floating-point numbers as exact reals | Values are usually stored approximately | Set error tolerances |
| Testing only a few examples | Testing does not replace a proof over the full domain | Combine testing with correctness reasoning |
| Ignoring preconditions | A program may receive inputs outside the function's domain | Specify and validate inputs |
| Ignoring side effects | A program may mutate state beyond its return value | Model state and effects explicitly |
| Equating speed with correctness | A fast program can still be wrong | Verify postconditions before evaluating performance |

## 13. Self-check exercises

**Question 1.** State the three components that need to be specified when defining a mathematical function \(f:A\rightarrow B\).

**Question 2.** Why cannot a program using 64-bit integers be considered an implementation of addition across all of \(\mathbb Z\)?

**Question 3.** A program has a Hoare triple \(\{P\}\ C\ \{Q\}\) true in the sense of partial correctness. Can we conclude the program always terminates? Explain.

**Question 4.** Distinguish the requirement that a program return exact \(f(x)\) from the requirement that it return an approximation \(\widehat f(x)\) such that \(|\widehat f(x)-f(x)|\le\varepsilon\).

**Question 5.** Why does an account balance update program need a state model instead of being described solely by a function from transaction amount to amount?

**Question 6.** Can two programs differ in running time yet still compute the same mathematical function? Give an example.

### Suggested answers

1. Domain \(A\), codomain \(B\), and mapping rule \(f\).
2. Because \(\mathbb Z\) is infinite, while 64-bit types represent only a finite domain; some additions have results exceeding the domain.
3. No. Partial correctness only guarantees the postcondition if the program terminates; termination must be proved separately to achieve total correctness.
4. Exactness requires the result to equal the mathematical value exactly; approximation allows a discrepancy as long as it lies within the bound \(\varepsilon\).
5. Because the updated result depends on the prior balance and the program mutates account state. It can be modeled with a state transition function.
6. Yes. Computing the sum \(1+\cdots+n\) using a loop and using the closed-form formula both compute the same function, yet the number of operations differs.

## Conclusion

A mathematical function is the specification of a mapping between a domain and a codomain; a program is an execution procedure that realizes that mapping on finite representations. To conclude that a program correctly computes a function, one must identify the input domain, ensure the program terminates, verify that outputs match the specification, and handle representation limits. Factors such as running time, memory, side effects, and arithmetic error belong to the algorithm and implementation. Distinguishing these two levels of description clearly helps us design, prove, and test software more accurately.
