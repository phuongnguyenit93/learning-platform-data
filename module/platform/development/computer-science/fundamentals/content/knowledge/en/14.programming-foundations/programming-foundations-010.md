# Reading Code, Execution Tracing, and Predicting Output Before Running

## 1. Reading Code Means Simulating a Program Accurately, Not Guessing Intent

Consider this Python snippet:

~~~python
x = 2
y = x + 3
x = 10
print(x, y)
~~~

The output is:

~~~text
10 5
~~~

Not `10 13`, because `y = x + 3` was already computed while `x` equaled 2. Changing `x` afterward does not make Python recompute `y`.

This tiny example demonstrates the skill of **code reading and execution tracing**: determining **which statement executes, when, and under what state**, then deducing observable results. This skill matters for:

- Understanding someone else's program before modifying it.
- Catching off-by-one bugs, wrong conditional branches, or missing variable updates.
- Explaining loops, functions, recursion, and data structures.
- Predicting why a test fails, rather than making random edits.
- Understanding how a program acts on files, databases, or networks.
- Analyzing step counts, complexity, and algorithmic invariants.

Within the **COMPUTER_SCIENCE_FUNDAMENTALS** module and **Programming Foundations** chapter, this lesson bridges computational thinking, data representation, logic, algorithms, data structures, and correctness with a very practical method: **before running code, we can simulate a program using deterministic rules**.

### Learning Objectives

You will be able to:

1. Distinguish **source code, state, execution order, return values, printed output, and side effects**.
2. Construct a **trace table** and update it accurately at each step.
3. Evaluate expressions, conditions, and assignments under given Python semantics.
4. Trace `for`, `while`, `break`, `continue`, and nested loops.
5. Track functions, name scopes, parameters, return values, and recursive calls.
6. Recognize the effects of **mutable objects, aliasing, slicing, and copying**.
7. Predict exception paths and cases where execution never reaches `print`.
8. Know when a prediction **cannot yield a single unique output** due to missing data, environment dependencies, or concurrency.
9. Verify predictions using tests, debuggers, and invariants without mistaking a few runs for a general proof.

> **Convention:** Practice examples primarily use **Python 3**, integer arithmetic within small ranges, sequential execution, and explicitly stated inputs. When comparing with C/JavaScript or interacting with systems, the lesson notes key differences. Predictions are derived by **reasoning from the code**, not by executing code to look up the answer.

## 2. Six Questions to Answer Before Predicting Output

When looking at a snippet of code, ask these questions in order.

| Question | What to determine | Example |
| --- | --- | --- |
| **Which language?** | Python, C, JavaScript... and required semantics | `/` in Python 3 differs from `//` |
| **Where does it start?** | First line, a called function, or a continuation point | Defining a function does not run its body |
| **What are the inputs?** | Parameters, read data, initial state | `n=4` differs from `n=0` |
| **What order?** | Branching, loops, calls, exceptions | `if` can skip an entire block |
| **What changes?** | Names, object contents, lists, files... | `a=b` differs from `a.append(x)` |
| **Which result is asked?** | `return` value, `print` text, final state, or error | A function may return a number without printing anything |

### 2.1. Do Not Mix Return Values with Printed Lines

~~~python
def double(n):
    return n * 2

result = double(5)
~~~

This snippet computes `result=10` yet **prints nothing**. If the program consists solely of these lines, **stdout is empty**.

~~~python
def double(n):
    print(n * 2)

result = double(5)
print(result)
~~~

Printed output:

~~~text
10
None
~~~

Because `double(5)` calls `print(10)` and exits without an explicit `return`, it returns `None`. Then `print(result)` prints `None`.

**Rule:** maintain **two separate columns** for *state/return values* and *printed output*. Never treat an expression's value as printed output unless an output action occurs.

### 2.2. Minimal Execution Machine Model

A sequential program can be pictured in four parts:

~~~text
                 SOURCE CODE
                     |
                     v
       Current instruction position (pc)
                     |
        read data / evaluate expression
                     |
                     v
      State: names, values, objects
                     |
                     +----> Side effects: stdout, file, DB...
                     |
                     v
            Next instruction position
~~~

A simple state can be denoted:

\[
S=(pc,\ \sigma,\ H,\ O),
\]

where:

- `pc` is the current control/instruction position.
- `σ` is the mapping of active names to bindings in scope.
- `H` is the state of mutable objects or relevant memory.
- `O` is the output/side effects observed up to that point.

For problems with only a few integers, a table of `pc` and variable values usually suffices. With lists shared across multiple names, also track **which object each name references**.

## 3. Trace Tables: The Core Method

Eye-scanning a 15-line snippet makes it easy to accidentally use future values in past calculations. A **trace table** forces you to record the exact state after each statement.

Consider:

~~~python
a = 4
b = 2
a = a + b
b = a - b
print(a, b)
~~~

Table:

| Step | Statement executed | `a` after | `b` after | New output |
| ---: | --- | ---: | ---: | --- |
| 0 | Start | Undefined | Undefined | — |
| 1 | `a = 4` | 4 | Undefined | — |
| 2 | `b = 2` | 4 | 2 | — |
| 3 | `a = a + b` | 6 | 2 | — |
| 4 | `b = a - b` | 6 | 4 | — |
| 5 | `print(a, b)` | 6 | 4 | `6 4` |

**Output:**

~~~text
6 4
~~~

At step 4, `b = a-b` uses `a=6`, **not a=4**. Every step reads the state **immediately before that step**.

### 3.1. How to Build a Table Quickly Without Missing Anything

1. Add columns for **relevant variables**; include `i`, `condition`, `output` for loops or printing.
2. Record **initial state**, including "undefined."
3. Find the **next statement that actually runs**; do not blindly step down a line across branches, `return`, or exceptions.
4. Evaluate the **right-hand side** using current values.
5. Update only the names or objects **the statement actually modifies**.
6. Record **print, return, or exception** events at the step they occur.
7. Stop when the program/function exits or when you establish non-termination in the model.

### 3.2. Final State and Print Order Are Two Separate Questions

~~~python
x = 1
print(x)
x += 2
print(x)
~~~

Final state is `x=3`. Yet the output is:

~~~text
1
3
~~~

Not just a single line `3`. Each `print` creates an **event at a specific point in time**, which is not recomputed when `x` changes later.

### 3.3. Avoid Overly Huge Tables

For a loop with a million iterations, you do not write a million rows to understand the algorithm. Instead:

- Trace the first few iterations to spot the pattern.
- Identify **invariants**, **update rules**, or **general formulas**.
- Trace the final iteration and verify the stopping condition.
- Expand details only around edges or unusual behavior.

Tables prevent confusion; **generalizing the pattern** scales reasoning to all inputs.

## 4. Reading Expressions: Precedence, Types, and Evaluation Order

Before updating a variable, compute the right-hand side accurately. Never assume expressions evaluate left-to-right like an unstructured string.

### 4.1. Basic Arithmetic Precedence in Python

~~~python
a = 2 + 3 * 4
b = (2 + 3) * 4
c = 17 // 5
d = 17 % 5
e = 17 / 5

print(a, b, c, d, e)
~~~

Output:

~~~text
14 20 3 2 3.4
~~~

- Multiplication `*` has higher precedence than addition `+` without parentheses.
- Parentheses alter operation grouping.
- `//` is integer division using Python's **floor** rule.
- `%` returns the remainder under language rules.
- `/` returns a floating-point quotient in this example.

For negative numbers, `//` **does not round toward 0**:

~~~python
print(-7 // 3)  # -3
print(-7 % 3)   # 2
~~~

Because `-7 = (-3)*3 + 2`. This language detail easily trips up people coming from C or Java, where integer division may use truncation rules.

### 4.2. Evaluation Order: Do Not Generalize One Language's Symbols to All

In Python, expressions and arguments are generally evaluated in language-specified order. In C/C++, expressions containing interleaved mutations follow distinct *sequencing* rules; some forms even trigger undefined behavior.

**Never take one test run in one language as proof of the same order in another language.** When language is unspecified, ask or fix the model before predicting.

### 4.3. Booleans and Comparisons

~~~python
x = 8
a = x >= 5      # True
b = x == 8      # True
c = x != 8      # False
d = 2 < x < 10  # True

print(a, b, c, d)
~~~

Output:

~~~text
True True False True
~~~

In Python, `2 < x < 10` is a **chained comparison**, relationally equivalent to `2 < x and x < 10`, with evaluation rules avoiding evaluating the middle expression twice in standard chained comparisons.

Assignment `=` and equality comparison `==` are different. `if x = 5:` is not valid Python syntax.

### 4.4. Short-Circuit Conditions

~~~python
x = 0
a = (x != 0) and (10 / x > 2)
b = (x == 0) or (10 / x > 2)

print(a, b)
~~~

Output:

~~~text
False True
~~~

No `ZeroDivisionError` occurs here, because:

- For `and`, if the left side is falsy, Python **skips evaluating the right side**.
- For `or`, if the left side is truthy, Python **skips evaluating the right side**.

Remember `and` and `or` in Python return **an operand**, not necessarily a `bool`:

~~~python
print(0 or 7)         # 7
print("" or "guest")   # guest
print([] and 10 / 0)  # []
~~~

The last line is safe because `[]` is falsy and the right side is never evaluated.

### 4.5. Check Types Before Predicting `+`

~~~python
print(2 + 3)       # 5
print("2" + "3")   # 23
# print("2" + 3)   # TypeError
~~~

`23` on the second line is a **string** printed out, not numeric addition producing 23. With `print`, quotes do not appear around a standalone string unless requested via `repr` or another formatter.

## 5. Assignment: Read Old Values First, Then Create New State

Consider:

~~~python
count = 3
count = count + 1
count *= 2
print(count)
~~~

Table:

| Statement | `count` after |
| --- | ---: |
| `count = 3` | 3 |
| `count = count + 1` | 4 |
| `count *= 2` | 8 |

Output:

~~~text
8
~~~

`count = count + 1` **is not a mathematical equation**; it **evaluates the right-hand side and rebinds**.

### 5.1. Chained and Simultaneous Assignment

~~~python
x = y = 5
print(x, y)    # 5 5
~~~

In Python, both names bind to the value/object evaluated from the right-hand side.

More importantly:

~~~python
x, y = 2, 9
x, y = y, x
print(x, y)
~~~

Output:

~~~text
9 2
~~~

In unpacking assignment, the right-hand side is evaluated before targets are assigned under Python rules. Simulating it as `x = y` followed by `y = x` produces the wrong answer.

### 5.2. Rebinding a Name Does Not Necessarily Modify the Old Object

~~~python
a = [1, 2]
b = a
a = [3, 4]
print(b)
~~~

Output:

~~~text
[1, 2]
~~~

`a` points to a new list while `b` retains a reference to the old list. Replacing `a = [3,4]` with `a[0] = 3` changes the outcome. Later sections trace state with **multiple names pointing to one object**.

### 5.3. Never Assume All Variables Are Auto-Initialized

~~~python
def f(flag):
    if flag:
        value = 10
    return value
~~~

Calling `f(False)` reaches `return value` without assigning local name `value`, raising `UnboundLocalError`. In other languages, reading an uninitialized variable may be caught at compile time or cause unguaranteed behavior.

When tracing, record **"undefined"** separately from **`None`**, 0, or empty strings.

## 6. `if/elif/else` Branches: Only the Selected Path Runs

~~~python
score = 75

if score >= 90:
    grade = "A"
elif score >= 70:
    grade = "B"
else:
    grade = "C"

print(grade)
~~~

Condition table:

| Check | Value | Action |
| --- | --- | --- |
| `score >= 90` | False | Skip branch A, test `elif` |
| `score >= 70` | True | Set `grade = "B"` |
| `else` | Not evaluated | Because an earlier branch was taken |

Output:

~~~text
B
~~~

**Do not** keep evaluating `else` just because it sits below `elif`. In an `if/elif/else` chain, only **the first matching branch** executes.

### 6.1. Two Independent `if`s Differ from One `if/elif`

~~~python
x = 8

if x > 5:
    print("A")

if x > 3:
    print("B")
~~~

Output:

~~~text
A
B
~~~

Because these are **two independent `if` statements**, both can run. Turning the second `if` into `elif` in the same chain skips the second branch whenever the first holds.

### 6.2. Effect of Indentation

~~~python
x = 1
if x == 2:
    print("A")
    print("B")
print("C")
~~~

Output contains only:

~~~text
C
~~~

Both statements inside the `if` block are skipped, while `print("C")` lies **outside** the block. In Python, indentation is part of syntax, not decoration.

### 6.3. Conditions Can Change Mid-Execution

~~~python
n = 5
if n > 3:
    n = n - 3
if n > 3:
    print("Large")
else:
    print("Not large")
~~~

After the first `if`, `n=2`, so `n>3` in the second `if` is False. Output:

~~~text
Not large
~~~

Never evaluate later conditions using **initial values**. Every condition check must use **the state at that exact moment**.

## 7. `for` Loops: Counting Iterations and Update Timing

Example:

~~~python
total = 0
for i in range(1, 5):
    total += i
    print(i, total)

print("Done:", total)
~~~

`range(1,5)` yields `1,2,3,4`, **excluding 5**. Table:

| Iteration | `i` | `total` before | Update | `total` after |
| ---: | ---: | ---: | --- | ---: |
| 1 | 1 | 0 | `0+1` | 1 |
| 2 | 2 | 1 | `1+2` | 3 |
| 3 | 3 | 3 | `3+3` | 6 |
| 4 | 4 | 6 | `6+4` | 10 |

Output:

~~~text
1 1
2 3
3 6
4 10
Done: 10
~~~

### 7.1. `range(start, stop, step)`

- `range(5)`: `0,1,2,3,4`.
- `range(2,7)`: `2,3,4,5,6`.
- `range(1,8,3)`: `1,4,7`.
- `range(5,0,-2)`: `5,3,1`.
- `range(3,3)`: empty; loop body **does not run**.
- `range(4,1)`: empty when default `step` is 1.

~~~python
for i in range(5, 0, -2):
    print(i, end=" ")
print("done")
~~~

Output:

~~~text
5 3 1 done
~~~

Notice the space after `1` because `print(i, end=" ")` outputs a space after each number; `print("done")` prints `done` and a newline.

### 7.2. Loop Variables Persist After `for` in Python, Not in All Languages

~~~python
for i in range(3):
    pass
print(i)  # 2
~~~

In Python, `i` remains bound to 2 after `for` finishes normally. If the loop ran **zero iterations** and `i` did not exist earlier in scope, reading `i` afterward raises a name error.

Languages with **block scope** can behave differently. To trace accurately, know the language and name scope.

### 7.3. Complexity Depends on Total Iterations, Not Line Count

If a `for` loop runs `n` iterations doing constant work each, time is `O(n)`. If it calls an `O(n)` algorithm inside, cost can be `O(n^2)`. Tracing early iterations reveals structure, while complexity analysis requires **counting total operations**.

## 8. `while` Loops: Re-Checking Conditions on Updated State

~~~python
x = 10
while x > 1:
    print(x)
    x //= 2

print("stop", x)
~~~

State table:

| Check | `x` before check | `x > 1` | Action |
| ---: | ---: | --- | --- |
| 1 | 10 | True | Print 10, `x=5` |
| 2 | 5 | True | Print 5, `x=2` |
| 3 | 2 | True | Print 2, `x=1` |
| 4 | 1 | False | Skip loop body, continue after loop |

Output:

~~~text
10
5
2
stop 1
~~~

### 8.1. Value After Loop vs. Final Printed Value Can Differ

The example above prints before halving. Reversing the order:

~~~python
x = 10
while x > 1:
    x //= 2
    print(x)
~~~

Output becomes:

~~~text
5
2
1
~~~

This is a common tracing error: noticing the two statements while overlooking **their order**.

### 8.2. Loops Without Progress

~~~python
x = 2
while x > 0:
    print(x)
~~~

Because `x` never changes, the condition stays true; in sequential execution without intervention, the loop **does not terminate** and logically keeps printing `2` indefinitely (unless stopped by the environment).

If asked "what is the final output?", the accurate answer is **there is no finite complete output**; never guess it prints once and exits.

### 8.3. Invariants and Variants: Shortcuts for Long Traces

Given:

~~~python
n = 5
i = 0
total = 0
while i < n:
    i += 1
    total += i
print(total)
~~~

An invariant at the loop head is:

\[
0\le i\le n,\qquad total=\frac{i(i+1)}{2}.
\]

It holds initially at `i=0`; each iteration increments `i` and adds that new `i` to total, preserving the invariant. Upon exit, `i=n=5`, so:

\[
total=\frac{5\cdot6}{2}=15.
\]

The quantity `n-i` is a **non-negative variant decreasing by 1** each iteration, proving the loop terminates. This bridges **tracing a specific input** to **proving correctness for every valid n**.

## 9. `break`, `continue`, and Loop `else`: Pinpointing Exit Points

These two statements alter control flow **within the innermost enclosing loop**:

- `break`: immediately exits the current loop.
- `continue`: skips the rest of the loop body for the current iteration, jumping to the next check/value.

### 9.1. Tracing `continue` and `break`

~~~python
values = [1, 2, 3, 4, 5]
total = 0

for value in values:
    if value % 2 == 0:
        continue
    if value > 3:
        break
    total += value
    print(value, total)

print("total =", total)
~~~

Trace table:

| `value` | Even? | Greater than 3? | Action | `total` after |
| ---: | --- | --- | --- | ---: |
| 1 | No | No | Add 1, print `1 1` | 1 |
| 2 | Yes | Skipped | `continue` | 1 |
| 3 | No | No | Add 3, print `3 4` | 4 |
| 4 | Yes | Skipped | `continue` | 4 |
| 5 | No | Yes | `break` | 4 |

Output:

~~~text
1 1
3 4
total = 4
~~~

Common mistakes include still checking `value > 3` after `continue`, or adding `value=5` before hitting `break`.

### 9.2. Python's `for-else`

In Python, an `else` clause attached to `for`/`while` runs when the loop **terminates normally**, i.e., without exiting via `break`. This differs from an `if`'s `else`.

~~~python
for x in [2, 4, 6]:
    if x % 2 == 1:
        print("Found odd number")
        break
else:
    print("No odd number")
~~~

Output:

~~~text
No odd number
~~~

Because no `break` occurred. Conversely:

~~~python
for x in [2, 3, 4]:
    if x % 2 == 1:
        print("Found odd number")
        break
else:
    print("No odd number")
~~~

Output:

~~~text
Found odd number
~~~

If the loop is empty, `else` still runs because no `break` occurred. `continue` **does not** suppress `else` if the loop eventually finishes normally.

### 9.3. `break` in Nested Loops Exits Only One Level

~~~python
for i in range(2):
    for j in range(3):
        if j == 1:
            break
        print(i, j)
~~~

Output:

~~~text
0 0
1 0
~~~

`break` exits only **the inner loop**; the outer loop continues to the next `i`. Mistakenly thinking `break` exits all loops drops the line `1 0`.

## 10. Nested Loops: Tabulating Two Indices

~~~python
for i in range(2):
    for j in range(3):
        print(i, j)
~~~

Table:

| Iteration | `i` | `j` | Printed line |
| ---: | ---: | ---: | --- |
| 1 | 0 | 0 | `0 0` |
| 2 | 0 | 1 | `0 1` |
| 3 | 0 | 2 | `0 2` |
| 4 | 1 | 0 | `1 0` |
| 5 | 1 | 1 | `1 1` |
| 6 | 1 | 2 | `1 2` |

Each outer iteration **re-runs the entire inner loop**. Total `2×3=6` prints.

### 10.1. Inner Iterations Can Depend on the Outer Variable

~~~python
count = 0
for i in range(4):
    for j in range(i):
        count += 1
print(count)
~~~

Table by `i`:

| `i` | `j` values | Increment count |
| ---: | --- | ---: |
| 0 | None | 0 |
| 1 | 0 | 1 |
| 2 | 0, 1 | 2 |
| 3 | 0, 1, 2 | 3 |
| **Total** | — | **6** |

Output:

~~~text
6
~~~

For `i` from 0 to `n−1`, total steps:

\[
0+1+\cdots+(n-1)=\frac{n(n-1)}{2}.
\]

Complexity is `Θ(n^2)`, even though the inner loop does not run `n` times on **every** outer iteration.

### 10.2. Two Pointers Can Be O(n) Even with an Inner `while`

~~~python
left = 0
for right in range(len(a)):
    while left < right and some_condition(a, left, right):
        left += 1
~~~

Never jump straight to `O(n^2)` just because two loops are nested. If `left` only increments and never decreases, total executions of `left += 1` across **the entire program** never exceed `n`; if the condition check costs O(1), total time can still be O(n).

To analyze accurately, track **total state updates of the pointers**, not indentation structure.

## 11. Functions: Tracking Parameters, Frames, Return, and Return Sites

Consider:

~~~python
def add_bonus(score, bonus):
    updated = score + bonus
    return updated

x = 70
y = add_bonus(x, 5)
print(x, y)
~~~

When defining the function, Python creates a function object and binds `add_bonus`; **the body does not run yet**. When calling `add_bonus(x,5)`:

1. Evaluate arguments, here `70` and `5`.
2. Create an execution environment for the call, binding `score=70`, `bonus=5`.
3. Compute `updated=75`.
4. Hit `return updated`, ending the call and handing 75 back to the calling expression.
5. Caller assigns `y=75` and moves to the next statement.

Table:

| Execution site | Action | Relevant state |
| --- | --- | --- |
| Outside function | `x=70` | `x=70` |
| Outside function | Call `add_bonus(x,5)` | Prepare arguments 70, 5 |
| Inside function | Bind parameters | `score=70`, `bonus=5` |
| Inside function | `updated=score+bonus` | `updated=75` |
| Inside function | `return updated` | Return 75 |
| Outside function | `y=75` | `x=70`, `y=75` |
| Outside function | `print(x,y)` | Print `70 75` |

Output:

~~~text
70 75
~~~

### 11.1. `return` Exits the Current Call

~~~python
def classify(x):
    if x < 0:
        return "negative"
    print("Passed negative check")
    return "nonnegative"

print(classify(-2))
~~~

Output contains only:

~~~text
negative
~~~

When `x<0`, the function returns immediately, skipping `print("Passed negative check")`. Once returned, `print` **at the caller** prints `negative`.

### 11.2. A Function Can Both Print and Return

~~~python
def f(x):
    print("inside", x)
    return x * 2

print("result", f(3))
~~~

Output:

~~~text
inside 3
result 6
~~~

Before `print("result", f(3))` has its arguments ready to print, Python must **call `f(3)`**, printing `inside 3`. Then `f` returns 6 and the outer `print` prints `result 6`.

Never order printed lines by **textual position of `print`** while ignoring call evaluation order.

### 11.3. Local Variables vs. Outer Variables

~~~python
x = 10

def compute():
    x = 2
    return x + 1

y = compute()
print(x, y)
~~~

Output:

~~~text
10 3
~~~

`x` inside `compute` is **local**, leaving module-level `x` unchanged.

### 11.4. Functions Without an Explicit `return`

~~~python
def ping():
    print("ping")

value = ping()
print(value)
~~~

Output:

~~~text
ping
None
~~~

In Python, a function call finishing normally without hitting `return` returns `None`. Record this whenever code assigns a call's result to a variable.

## 12. Aliasing and Mutable Objects: Tracking Names Alone Is Not Enough

This is one of the biggest sources of errors when predicting Python code.

~~~python
a = [1, 2]
b = a
b.append(3)
print(a, b)
~~~

Output:

~~~text
[1, 2, 3] [1, 2, 3]
~~~

Name–object table:

~~~text
Step 1: a ------> L1: [1, 2]
Step 2: b ------> L1: [1, 2]
        a ------> L1
Step 3: b.append(3) mutates L1: [1, 2, 3]
Step 4: both a and b observe L1
~~~

**Prediction error:** inventing a separate copy `[1,2]` for `b` upon `b=a`. That assignment **does not copy the list**.

### 12.1. Rebinding Names vs. Mutating Lists

~~~python
a = [1, 2]
b = a
a = a + [3]
print(a, b)
~~~

Output:

~~~text
[1, 2, 3] [1, 2]
~~~

For Python lists, `a + [3]` creates a **new list**; `a` binds to the new list while `b` still points to the old one.

Yet:

~~~python
a = [1, 2]
b = a
a += [3]
print(a, b)
~~~

Output:

~~~text
[1, 2, 3] [1, 2, 3]
~~~

For lists, `+=` usually extends the object in place, so `b` sees the change too. Similar-looking expressions are not always equivalent when aliases exist.

### 12.2. Functions Mutating Caller Objects

~~~python
def increase_first(items):
    items[0] += 10

numbers = [5, 8]
increase_first(numbers)
print(numbers)
~~~

Output:

~~~text
[15, 8]
~~~

Parameter `items` binds to the list `numbers` points to; `items[0] += 10` updates that list's element. Even without returning a new list, the mutation is observable.

### 12.3. Rebinding a Parameter Does Not Change the Caller's Binding

~~~python
def replace(items):
    items = [99]
    return items

numbers = [5, 8]
new_numbers = replace(numbers)
print(numbers, new_numbers)
~~~

Output:

~~~text
[5, 8] [99]
~~~

`items=[99]` rebinds the **local** parameter inside the function. The `numbers` object is untouched.

**Tracing rule:** draw **names** and **objects with distinct identities** separately, rather than writing lists as copied values inside each variable cell.

## 13. Shallow Copies, Slicing, and Nested Objects

### 13.1. Copying the Outer Layer

~~~python
a = [[1], [2]]
b = a[:]
b.append([3])
b[0].append(9)
print(a)
print(b)
~~~

Output:

~~~text
[[1, 9], [2]]
[[1, 9], [2], [3]]
~~~

Analysis:

1. `b=a[:]` creates a **new outer list**, yet its first two slots reference the same inner lists.
2. `b.append([3])` adds a new inner list **only to b**.
3. `b[0].append(9)` mutates the shared first inner list.
4. Both `a[0]` and `b[0]` see 9.

Diagram:

~~~text
a --> outer list A ----> L1: [1, 9]
                  +----> L2: [2]

b --> outer list B ----> L1: [1, 9]
                  +----> L2: [2]
                  +----> L3: [3]
~~~

### 13.2. Slices Are Not Views in Python Lists

~~~python
a = [10, 20, 30, 40]
b = a[1:3]
b[0] = 99
print(a, b)
~~~

Output:

~~~text
[10, 20, 30, 40] [99, 30]
~~~

`a[1:3]` creates a new list holding two references. Because elements are immutable integers, `b[0]=99` rebinds only that slot inside the new list, leaving `a[1]` untouched.

However, some array libraries provide **views** sharing underlying storage; never generalize Python list slicing semantics to every library.

### 13.3. Shared-Row Bug in Matrices

~~~python
grid = [[0] * 3] * 2
grid[0][1] = 7
print(grid)
~~~

Output:

~~~text
[[0, 7, 0], [0, 7, 0]]
~~~

Because `[[0]*3]*2` repeats **references to the same row list**. Creating two independent rows:

~~~python
grid = [[0] * 3 for _ in range(2)]
grid[0][1] = 7
print(grid)  # [[0, 7, 0], [0, 0, 0]]
~~~

### 13.4. Equality and Identity

~~~python
a = [1]
b = [1]
c = a

print(a == b)
print(a is b)
print(a is c)
~~~

Output:

~~~text
True
False
True
~~~

`==` compares list equality semantically; `is` checks **same object**. Never use `is` to determine whether two integers or strings are equal in value; some runtimes reuse objects in special cases.

## 14. Argument Passing and Scope: Which Names Exist Inside a Function?

Consider:

~~~python
rate = 2

def calculate(x):
    rate = 5
    return x * rate

print(calculate(3))
print(rate)
~~~

Output:

~~~text
15
2
~~~

`rate` inside the function is assigned locally to 5, leaving module-level `rate` untouched.

### 14.1. `global` and `nonlocal` Work Differently

~~~python
total = 0

def add(x):
    global total
    total += x

add(3)
add(4)
print(total)  # 7
~~~

`global` makes assignments inside the function update the module-level name.

With closures:

~~~python
def make_counter():
    count = 0

    def next_value():
        nonlocal count
        count += 1
        return count

    return next_value

f = make_counter()
g = make_counter()

print(f())
print(f())
print(g())
~~~

Output:

~~~text
1
2
1
~~~

Each call to `make_counter` creates its own `count` scope. `nonlocal` updates the binding of `count` in the corresponding enclosing call's scope.

### 14.2. `UnboundLocalError` When Reading a Local Name Before Assignment

~~~python
x = 10

def f():
    print(x)
    x = 5

# f()  # UnboundLocalError
~~~

Because there is an assignment to `x` inside the body, Python classifies `x` as local to the function (absent an appropriate declaration). `print(x)` reads the local name before it has been assigned. Someone looking only at outer `x=10` easily mispredicts it prints 10.

### 14.3. Default Values Are Evaluated When the Function Is Defined

~~~python
def append_item(x, saved=[]):
    saved.append(x)
    return saved

print(append_item(1))
print(append_item(2))
~~~

Output:

~~~text
[1]
[1, 2]
~~~

`saved=[]` creates **one default list** at function definition time, reused across calls omitting that argument. If a fresh list is wanted per call:

~~~python
def append_item(x, saved=None):
    if saved is None:
        saved = []
    saved.append(x)
    return saved
~~~

**Accurate tracing** must also track the state of objects held in **default values**, even though they do not appear as global variables.

## 15. Recursion: Every Call Has Its Own Frame

**Recursion** occurs when a function calls itself directly or indirectly. To predict output, separate:

1. **Descent phase:** which calls are made and with what arguments?
2. **Base case:** the call that stops recursing deeper.
3. **Unwinding phase:** statements after the recursive call resume in **reverse call order**.

### 15.1. Example Before and After the Call

~~~python
def visit(n):
    if n == 0:
        print("base")
        return
    print("in", n)
    visit(n - 1)
    print("out", n)

visit(3)
~~~

Linear call tree:

~~~text
visit(3)
  in 3
  visit(2)
    in 2
    visit(1)
      in 1
      visit(0)
        base
      out 1
    out 2
  out 3
~~~

Output:

~~~text
in 3
in 2
in 1
base
out 1
out 2
out 3
~~~

**Common mistake:** printing `out 3` right after `in 3`, as if `visit(2)` were skipped. In reality, each frame **pauses at the child call** and resumes when the child returns.

### 15.2. Tracing Return Values

~~~python
def factorial(n):
    if n <= 1:
        return 1
    return n * factorial(n - 1)

print(factorial(4))
~~~

Sequence:

~~~text
factorial(4) needs 4 * factorial(3)
factorial(3) needs 3 * factorial(2)
factorial(2) needs 2 * factorial(1)
factorial(1) returns 1
factorial(2) returns 2 * 1 = 2
factorial(3) returns 3 * 2 = 6
factorial(4) returns 4 * 6 = 24
~~~

Output:

~~~text
24
~~~

This function is used for `n≥0`; if factorial is required for all integers, define the contract clearly. For very large inputs, Python enforces a recursion depth limit in typical versions/environments, so the example is not guaranteed to run without error for every `n`.

### 15.3. Branching Recursion: Count Calls, Not Just Distinct Values

~~~python
def f(n):
    if n <= 1:
        return n
    return f(n - 1) + f(n - 2)

print(f(4))
~~~

Call tree:

~~~text
f(4)
├─ f(3)
│  ├─ f(2)
│  │  ├─ f(1) = 1
│  │  └─ f(0) = 0
│  └─ f(1) = 1
└─ f(2)
   ├─ f(1) = 1
   └─ f(0) = 0
~~~

`f(4)=3`. Yet `f(2)` and `f(1)` appear multiple times. For complexity analysis, count **all calls**, not just the number of distinct `n` values.

### 15.4. Spotting Missing Stopping Conditions

~~~python
def bad(n):
    return bad(n + 1)
~~~

In an unbounded recursive call model, this function lacks a base case and **does not terminate**. In real Python, it typically hits `RecursionError` at the recursion limit rather than computing a numeric result.

When predicting, distinguish **no normal return value** from **runtime-imposed limit exceptions**.

## 16. Exceptions: Execution Flow Can Skip Many Statements

In Python, an error like division by zero **raises an exception**. Without an appropriate handler, normal flow stops and statements after the error **do not execute**.

~~~python
print("A")
x = 10 // 0
print("B")
~~~

Ignoring the exact traceback and examining `stdout` before the exception:

~~~text
A
~~~

The program raises `ZeroDivisionError` at the division; `print("B")` never runs. Tracebacks go to the error stream and can depend on the environment, so do not guess verbatim traceback text if a question asks only for program prints.

### 16.1. `try/except/finally`

~~~python
def demo():
    try:
        print("try")
        x = 10 / 0
        print("after")
    except ZeroDivisionError:
        print("except")
    finally:
        print("finally")
    print("end")

demo()
~~~

Output:

~~~text
try
except
finally
end
~~~

Sequence:

1. Enter `try`, print `try`.
2. Hit `ZeroDivisionError`, skip `print("after")`.
3. Run `except ZeroDivisionError`, print `except`.
4. Run `finally`, print `finally`.
5. After handling, run `print("end")`.

`finally` runs when leaving `try` along standard Python control paths, including `return` or exceptions, though never promise it always runs if the process is forcefully killed, power is lost, or the runtime aborts abruptly.

### 16.2. `finally` Runs Before a Call Completes `return`

~~~python
def f():
    try:
        print("A")
        return 5
    finally:
        print("B")

print(f())
~~~

Output:

~~~text
A
B
5
~~~

The return value 5 is prepared, yet `finally` must run before the call finishes. Do not predict `5` printing before `B`.

### 16.3. Do Not Collapse Exceptions into Return Values

~~~python
def get_first(a):
    return a[0]

print(get_first([]))
~~~

This snippet raises `IndexError`—it **neither prints `None`** nor `[]`. When tracing code that may raise an exception, state **the last execution point reached**, the error type, and which remaining statements are skipped.

### 16.4. `stdout` and `stderr` Differ

`print` writes to stdout by default, while tracebacks/diagnostics typically go to stderr. If a question asks for **"exact terminal output,"** environments may interleave the two streams differently. A careful answer specifies whether it predicts **lines from `print`** or also runtime error output and stream order.

## 17. Lists, Dictionaries, Sets, and Comprehensions: Reading the Exact Iterated Values

### 17.1. Iterating Values vs. Iterating Indices

~~~python
a = [4, 7, 4]
for x in a:
    print(x, end=" ")
~~~

Here `x` takes **values** 4, 7, 4, not indices. Output text is `4 7 4 ` with a trailing space due to `end=" "`.

By contrast:

~~~python
for i in range(len(a)):
    print(i, a[i])
~~~

Prints three lines:

~~~text
0 4
1 7
2 4
~~~

### 17.2. Mutating Elements vs. Changing Length Are Different

~~~python
a = [1, 2, 3]
for i in range(len(a)):
    a[i] *= 2
print(a)  # [2, 4, 6]
~~~

The loop only replaces values at fixed indices. Yet deleting elements **while iterating forward over a list** shifts subsequent elements:

~~~python
a = [2, 4, 6]
for x in a:
    if x % 2 == 0:
        a.remove(x)
print(a)  # [4]
~~~

Trace: read 2, remove 2 leaving `[4,6]`; iterator advances to index 1, reads 6, removes 6, leaving `[4]`. Element 4 was **skipped**. For filtering, building a new list is usually easier to reason about:

~~~python
a = [2, 4, 6]
a = [x for x in a if x % 2 != 0]
print(a)  # []
~~~

### 17.3. Dictionaries Use Keys, Not Positional Integer Indices

~~~python
scores = {"An": 7, "Binh": 9}
scores["An"] += 1
scores["Chi"] = 8

print(scores["An"], len(scores))
print(list(scores))
~~~

Output in Python 3.7+:

~~~text
8 3
['An', 'Binh', 'Chi']
~~~

`dict` guarantees insertion order in these versions; updating key `"An"` **does not change its insertion position**. This is Python-specific behavior, not default semantics for every map structure in every language.

### 17.4. Sets Do Not Guarantee Iteration Order

~~~python
s = {3, 1, 3, 2}
print(len(s), 3 in s)  # 3 True
print(sorted(s))       # [1, 2, 3]
~~~

The set holds three distinct values. Do not predict the exact print order of `print(s)`, because Python sets have no insertion-order contract. `sorted(s)` produces an ascending list in this example.

### 17.5. List Comprehensions Are Traversal and Accumulation

~~~python
nums = [1, 2, 3, 4]
squares = [x * x for x in nums if x % 2 == 0]
print(squares)  # [4, 16]
~~~

Read left to right structurally: iterate each `x`; keep even `x`; compute `x*x`; append to new list.

~~~python
pairs = [(i, j) for i in range(2) for j in range(2)]
print(pairs)
~~~

Output:

~~~text
[(0, 0), (0, 1), (1, 0), (1, 1)]
~~~

This represents two nested loops: `i` outer, `j` inner.

### 17.6. Generators Are Deferred Computation

~~~python
def emit(x):
    print("make", x)
    return x * 2

g = (emit(x) for x in [1, 2])
print("created")
print(next(g))
print(next(g))
~~~

Output:

~~~text
created
make 1
2
make 2
4
~~~

Creating a generator **does not immediately call `emit` on every element**. `next(g)` triggers evaluating the next item. Replacing the generator expression with a list comprehension changes the print timing.

## 18. Truthiness, Identity, and Floating-Point Numbers

### 18.1. Conditions Do Not Require Exact `bool` Values

~~~python
print(bool(""))       # False
print(bool("False"))  # True
print(bool([]))       # False
print(bool([0]))      # True
~~~

Empty values are typically falsy; `"False"` is non-empty and thus truthy despite its text saying "False."

~~~python
x = []
if x:
    print("A")
else:
    print("B")
~~~

Output:

~~~text
B
~~~

### 18.2. Equality Differs from Identity

~~~python
a = [1, 2]
b = [1, 2]
c = a

print(a == b)  # True
print(a is b)  # False
print(a is c)  # True
~~~

`==` compares values per object rules; `is` tests **same object**. `is None` is appropriate for the `None` singleton, but avoid `is` for comparing ordinary numbers or strings by value.

### 18.3. Floats Have Representation Error

~~~python
print(0.1 + 0.2 == 0.3)  # False
~~~

In standard binary Python `float`, these decimal fractions cannot be represented with total exactness; the sum and the float representation of 0.3 can differ in low bits. To predict float comparisons, know **numeric types and rounding semantics**, not only ideal real-number math.

### 18.4. Sequence Comparisons Proceed Left to Right

~~~python
print([1, 2] < [1, 3])  # True
print((2, 5) > (2, 4))  # True
~~~

When leading elements match, Python compares the next pair of elements. For element types that do not support ordering, `<` or `>` can raise `TypeError` rather than producing an arbitrary Boolean.

## 19. `print`, `input`, and Predicting Exact Output Strings

### 19.1. Whitespace, Separators, and Newlines

~~~python
print("A", "B")
print("C", end="!")
print("D")
~~~

Output:

~~~text
A B
C!D
~~~

`print` defaults to separating arguments with one space and ending with a newline. `end="!"` changes the ending character so `"D"` appears right after the exclamation mark.

~~~python
print(1, 2, 3, sep="-", end="END\n")
~~~

Output:

~~~text
1-2-3END
~~~

When asked for **exact stdout strings**, count spaces and newlines carefully, not only visible numbers or words.

### 19.2. f-Strings Use Values at Evaluation Time

~~~python
x = 4
print(f"x={x}, double={x * 2}")
x = 10
~~~

Output:

~~~text
x=4, double=8
~~~

`x=10` afterward does not recompute the already printed string.

### 19.3. `input` Typically Returns a String

Suppose `input()` receives the text `"12"`:

~~~python
raw = input()
print(raw + "3")
~~~

Prints `123`, concatenating two strings. If replaced by:

~~~python
raw = input()
number = int(raw)
print(number + 3)
~~~

it prints `15`. If input is `"abc"`, `int(raw)` raises `ValueError`; no number is printed by the final statement.

With `input("Enter: ")`, the program also **writes the prompt** to stdout; terminal echoing of user keystrokes is environment behavior and must be separated from characters printed by the program itself.

### 19.4. Printing One List vs. Printing Multiple Arguments

~~~python
print(["A", "B"])
print("A", "B")
~~~

Output:

~~~text
['A', 'B']
A B
~~~

The first line prints the list representation including brackets and string quotes; the second prints two space-separated arguments.

## 20. Exceptions Alter Iteration Counts and Actual Output

~~~python
def parse_positive(text):
    n = int(text)
    if n <= 0:
        raise ValueError("Expected positive")
    return n

for text in ["2", "0", "5"]:
    print("reading", text)
    n = parse_positive(text)
    print("value", n)
~~~

Trace:

1. `text="2"`: print `reading 2`; convert to 2; print `value 2`.
2. `text="0"`: print `reading 0`; convert to 0; function raises `ValueError`.
3. Without an `except` handler, subsequent statements and `"5"` **never run**.

Stdout prior to the exception:

~~~text
reading 2
value 2
reading 0
~~~

The uncaught exception may emit a traceback on stderr, whose exact formatting depends on runtime and environment.

Similarly:

~~~python
a = [10, 20]
for i in range(3):
    print(a[i])
~~~

Prints 10 and 20, then raises `IndexError` on `a[2]`. **Expecting three loop iterations** does not mean **three successful prints**.

An exception does not automatically undo prior side effects like logging, mutating objects, or writing files. DB transaction rollback requires an explicit transaction scope and handler.

## 21. When Information Is Insufficient for a Unique Prediction

### 21.1. Randomness and Clocks

~~~python
import random
print(random.randint(1, 6))
~~~

Without a seed or RNG state, we know only that the output lies in **1..6**. There is no basis to guess a specific number like 4.

~~~python
from datetime import datetime
print(datetime.now())
~~~

Output depends on run time, timezone, and environment. Never fabricate a timestamp string.

### 21.2. External Data

Commands reading files, databases, or networks depend on **unsupplied state**. If a problem omits file contents or API responses, state conditional conclusions ("If the file contains X, it prints Y") rather than claiming one certain answer.

### 21.3. Sets and Unordered Containers

Do not predict one exact print order for a Python set solely from literal order; use `sorted` if deterministic order is needed.

### 21.4. Concurrency Allows Multiple Interleavings

~~~text
counter = 0

Task A: read counter; add 1; write counter
Task B: read counter; add 1; write counter
~~~

If read–modify–write lacks atomicity and steps can interleave, one schedule gives `counter=1` and another gives `counter=2` under a simple sequentially consistent model. Yet in other languages, such as C/C++ with non-atomic data races, behavior may be **undefined**, so you must not restrict outcomes to {1,2}.

### 21.5. Syntax Errors and Undefined Behavior

Code that fails to compile/parse **never reaches its `print` statements**. In C, out-of-bounds array access can be **undefined behavior**, with no standard-guaranteed outcome.

A right code-reading answer may be **one value**, **a conditional set of outcomes**, **an exception**, **non-termination**, or **undetermined when assumptions are missing**.

## 22. Same Symbols, Different Rules Across Languages

| Situation | Python 3 | C / JavaScript |
| --- | --- | --- |
| `7 / 2` | `3.5` | C with two `int`s gives 3; JavaScript Number gives 3.5 |
| Floor/integer division | `7 // 2` gives 3 | C does not use `//` for division; it starts a comment |
| `a[-1]` | Python list gets last element if non-empty | In C, does not automatically mean last element |
| `"2" + 3` | `TypeError` | JavaScript concatenates into string `"23"` |
| Booleans in conditions | Python truthiness | Different coercion and type rules |
| Out-of-bounds array access | Python list raises `IndexError` | In C can be undefined behavior |
| Equality comparison | `==` under Python semantics | JavaScript has `==` and `===` with different rules |
| Evaluation order | Per Python rules | C/C++ have distinct sequencing rules |

C example:

~~~c
#include <stdio.h>
int main(void) {
    int a = 7, b = 2;
    printf("%d\n", a / b);  /* 3 */
    return 0;
}
~~~

JavaScript example:

~~~javascript
let x = "2";
let y = 3;
console.log(x + y); // prints string "23"
~~~

**Never transfer one operator-precedence table or type rule blindly across languages.** Read the semantic specification of the language in question.

## 23. Case Study: Tracing a Learner's Progress

Suppose a progress-tracking service uses an in-memory dictionary:

~~~python
student = {
    "completed": 2,
    "required": 4,
    "logs": []
}

def finish_lesson(record, lesson_id):
    record["completed"] += 1
    record["logs"].append(lesson_id)
    return record["completed"] >= record["required"]

print(finish_lesson(student, "CS-03"))
print(finish_lesson(student, "CS-04"))
print(student["completed"])
print(student["logs"])
~~~

Initial state: `completed=2`, `required=4`, `logs=[]`.

| Call | Completed before | Completed after | Logs after | Return |
| --- | ---: | ---: | --- | --- |
| `finish_lesson(student,"CS-03")` | 2 | 3 | `["CS-03"]` | False |
| `finish_lesson(student,"CS-04")` | 3 | 4 | `["CS-03","CS-04"]` | True |

Output:

~~~text
False
True
4
['CS-03', 'CS-04']
~~~

**Why did the outer dict change?** `record` inside the function and `student` outside reference the exact same dictionary. The statements update **object contents**, not just rebinding the local parameter.

**Limitations of the example:** it does not guard against duplicate lesson completions, authorization, DB transactions, network faults, or concurrency. Tracing proves **how the snippet executes on the stated state**, not overall system business compliance.

## 24. A 10-Step Workflow for Predicting Output Before Execution

Tracing unfamiliar code gets easier with a uniform procedure.

### Step 1. Identify the Exact Question

Does it ask for **a variable's value**, **printed lines**, **return value**, **exception**, **iteration count**, or **general correctness**? These are distinct targets; one answer format cannot serve all.

### Step 2. Lock Language and Inputs

Specify Python 3 vs. C/JavaScript, parameters, list/dict/file contents, initial state, whether order is guaranteed, and concurrency assumptions. If data is missing, state **conditional cases** rather than guessing.

### Step 3. Mark Control-Flow Boundaries

Highlight `if`, `for`, `while`, `break`, `continue`, `return`, `raise`, `try`, and call sites. Defining a function **is not** running its body.

### Step 4. Set Up the Initial State Table

| Name/entity | Initial state | Notes |
| --- | --- | --- |
| `n` | 4 | Integer |
| `values` | `[2,3,5]` | Mutable list object |
| `i` | Undefined | Will be bound by the loop |
| `total` | 0 | Accumulator variable |
| `stdout` | Empty | Nothing printed yet |

If aliases exist, label objects `L1`, `L2` and draw arrows from names to objects.

### Step 5. Step Through Executed Statements Only

At each step: pick the next statement; evaluate expressions; pick the branch; update names/objects; log print, return, or error events. Never fall through after `return` or an unhandled exception.

### Step 6. Record All Iterations and the Stopping Check

For loops, use columns:

~~~text
Iter | i | Condition | Value before | Operation | Value after | Output
~~~

Do not skip **the final False check**; never invent an extra iteration by misreading `<` as `<=`.

### Step 7. Use a Stack for Function Calls

~~~text
Outer function: x=5
   |
   +--> f(x=5): local=...
           |
           +--> g(...): returns ...
           |
           +--> f resumes and returns ...
   |
   +--> Outer function resumes
~~~

Especially for recursion, separate **descent** and **unwinding** phases.

### Step 8. Track Mutable Objects Separately from Names

~~~text
a ---> L1: [1,2]
b ---/
c ---> L2: [1,2]
~~~

`a==c` may be True, while `a is c` is False. Mutating L1 affects `a` and `b`, not L2.

### Step 9. State the Termination Mode

Does the program **finish normally**, **return a value**, **raise an exception**, **fail to terminate**, or **depend on environment**? If it prints partially before failing, report **the output prior to the error**, without appending unexecuted lines.

### Step 10. Cross-Check with an Independent Argument

Verify against:

- Sum, product, or iteration-count formulas.
- Invariants, variants, and termination conditions.
- Valid array index ranges.
- Types, truthiness, and evaluation order.
- List sizes and aliases after mutation.
- Exception and return propagation paths.
- Assumptions on ordering, timing, and external inputs.

**Good code reading is not just hitting the final number; it is explaining why alternative paths could not occur.**

## 25. Using Tests and Debuggers After Making a Prediction

### 25.1. Tests Compare Predictions Against Observations

~~~python
def accumulate(n: int) -> int:
    total = 0
    for i in range(n):
        total += i
    return total
~~~

Before running, predict:

- `accumulate(0)=0`.
- `accumulate(1)=0`.
- `accumulate(4)=0+1+2+3=6`.
- For `n≥0`, `accumulate(n)=n(n-1)/2`.

Illustrative tests:

~~~python
assert accumulate(0) == 0
assert accumulate(1) == 0
assert accumulate(4) == 6
~~~

A handful of passing tests confirms **only the tested cases**; a closed-form sum or invariant proof establishes general behavior under assumptions.

### 25.2. Debuggers Compare Step by Step

Debuggers typically let you:

- **Breakpoint:** pause before a line.
- **Step into:** enter a function call.
- **Step over:** execute a call as one step in the caller.
- **Watch:** view an expression/variable's value over time.
- **Call stack:** inspect active call frames.
- **Object inspection:** inspect list/dict contents and reference structure.

Write your **prediction table first**, then compare with the debugger. The first step where actual state diverges from your prediction reveals the exact semantic rule you misunderstood.

### 25.3. Independent Oracles and Property Testing

When testing binary search, a linear scan can serve as an **oracle** on small inputs, avoiding repeating the same bug in both implementation and test.

Useful properties: sorting preserves the multiset of elements; summing concatenated arrays equals summing each array; pure functions do not mutate inputs; accessed indices stay in bounds. Property-based testing generates many inputs and shrinks counterexamples.

### 25.4. Tracing, Testing, Static Analysis, and Proofs Are Distinct

- **Tracing** explains a concrete execution path or uncovers a pattern to prove.
- **Testing** observes behavior on executed cases.
- **Static analysis** flags potential type errors, unassigned reads, or unsafe accesses under a model.
- **Formal proof** establishes properties across the entire input domain under stated assumptions.

Never mistake one passing run for universal correctness; never assume a silent static analyzer proves every business requirement is satisfied.

## 26. Table of Misconceptions That Break Traces

| Misconception | Example | Fix |
| --- | --- | --- |
| Using later values in earlier statements | `y=x; x=9` and thinking y=9 | Record state after every statement |
| Confusing `return` with `print` | Function returns 5 without printing | Track return and stdout separately |
| Seeing `print` inside `def` and thinking it prints | Function was never called | Trace call sites |
| Ignoring data types | `"2"+"3"` treated as 5 | Note expression types |
| Forgetting short-circuiting | Evaluating a skipped division by 0 | Evaluate operands in order |
| Thinking `range` includes stop | `range(3)` assumed to include 3 | List generated indices explicitly |
| Forgetting final stopping check | Adding a phantom loop iteration | Record the False check |
| Confusing `continue` and `break` | Thinking `continue` exits the loop | Trace control flow carefully |
| Misreading Python `for-else` | Thinking else runs only on empty loops | Check whether `break` ran |
| Forgetting recursive unwinding | Printing `out` right after `in` | Draw the call stack |
| Treating `b=a` as copying a list | Mutating b thinking a stays unchanged | Track aliases |
| Treating `a[:]` as a deep copy | Mutating inner list thinking a is safe | Separate outer list from inner lists |
| Ignoring exceptions | Assuming prints after `1/0` still run | Stop at the error site |
| Guessing set order | Assuming literal order prints | Do not claim unguaranteed order |
| Inventing missing input | Assuming `n=5` when unstated | State missing assumptions explicitly |
| Transferring Python rules to C | Treating `a[-1]` as last element in C | Lock language semantics |
| Assuming nested loops are always `O(n^2)` | Two pointers totaling O(n) updates | Count actual state updates |
| Missing mutations when a function returns | `dict` mutated via parameter | Track object state |
| Treating a passing test as proof | One input passes | Distinguish empirical runs from general proofs |

## 27. Tracing Exercises with Solutions

For each exercise, try filling out a **state table** and predicting output **before reading the solution**. Examples use Python 3 unless noted otherwise.

### Exercise 1. When Are Values Computed?

**Prompt:**

~~~python
x = 3
y = x * 2
x = x + 4
print(x, y)
~~~

**Solution:** `y=6` is computed when `x=3`; then `x=7`. Output:

~~~text
7 6
~~~

### Exercise 2. Simultaneous Assignment

**Prompt:**

~~~python
a, b = 2, 5
a, b = b, a + b
print(a, b)
~~~

**Solution:** the right-hand side is evaluated using **old state** `a=2,b=5`, yielding `(5,7)` before assigning to `a,b`. Prints:

~~~text
5 7
~~~

Rewriting as `a=b; b=a+b` produces different output and no longer matches the program.

### Exercise 3. Condition Re-Evaluated After Update

**Prompt:**

~~~python
n = 7
if n > 5:
    n -= 5
if n > 5:
    print("A")
else:
    print("B")
~~~

**Solution:** after the first branch `n=2`, the second condition is False, printing:

~~~text
B
~~~

### Exercise 4. Short-Circuiting Prevents Error

**Prompt:**

~~~python
x = 0
result = x != 0 and 10 / x > 2
print(result)
~~~

**Solution:** the left side is False so the right side is skipped; no division by 0 occurs. Prints:

~~~text
False
~~~

### Exercise 5. `range` with Negative Step

**Prompt:**

~~~python
for i in range(6, 0, -2):
    print(i, end="-")
~~~

**Solution:** `range` yields 6,4,2 and stops before 0. Each print outputs `6-4-2-` exactly, **without a trailing newline** due to `end="-"`.

### Exercise 6. `while` and Update Order

**Prompt:**

~~~python
x = 9
while x > 2:
    x //= 2
    print(x)
~~~

**Solution:** Iter 1: 9 becomes 4 then prints 4; Iter 2: 4 becomes 2 then prints 2; `2>2` is False. Prints:

~~~text
4
2
~~~

### Exercise 7. `continue` and `break`

**Prompt:**

~~~python
total = 0
for i in range(1, 7):
    if i == 2:
        continue
    if i == 5:
        break
    total += i
print(total)
~~~

**Solution:** adds 1,3,4; skips 2 via `continue`; on 5 hits `break`, never reaching 6. Sum `1+3+4=8`:

~~~text
8
~~~

### Exercise 8. `for-else`

**Prompt:**

~~~python
for i in range(3):
    if i == 5:
        break
else:
    print("complete")
~~~

**Solution:** `i` takes 0,1,2; no `break` runs; the `else` block attached to `for` executes:

~~~text
complete
~~~

### Exercise 9. Function Call with Both `print` and `return`

**Prompt:**

~~~python
def f(x):
    print("inside", x)
    return x + 1

print("outside", f(4))
~~~

**Solution:** `f(4)` is evaluated before outer `print` runs. Inside prints `inside 4` and returns 5; then outer prints `outside 5`:

~~~text
inside 4
outside 5
~~~

### Exercise 10. Function Without `return`

**Prompt:**

~~~python
def show(x):
    print(x + 1)

y = show(2)
print(y)
~~~

**Solution:** `show` prints 3 yet returns `None` implicitly. Output:

~~~text
3
None
~~~

### Exercise 11. Rebinding a Parameter

**Prompt:**

~~~python
def replace(a):
    a = [9]
    return a

values = [1, 2]
new_values = replace(values)
print(values, new_values)
~~~

**Solution:** `a=[9]` rebinds only the local parameter name without mutating the original list. Prints:

~~~text
[1, 2] [9]
~~~

### Exercise 12. Mutating Through an Alias

**Prompt:**

~~~python
a = [2, 4]
b = a
b[0] = 7
print(a, b)
~~~

**Solution:** both names point to the same list; element 0 becomes 7:

~~~text
[7, 4] [7, 4]
~~~

### Exercise 13. Shallow Copy of Nested Lists

**Prompt:**

~~~python
a = [[1], [2]]
b = a[:]
b[0].append(3)
b.append([4])
print(a)
print(b)
~~~

**Solution:** outer lists are independent, yet the first inner list is shared. Prints:

~~~text
[[1, 3], [2]]
[[1, 3], [2], [4]]
~~~

### Exercise 14. Replicating List Rows

**Prompt:**

~~~python
grid = [[0] * 2] * 3
grid[1][0] = 5
print(grid)
~~~

**Solution:** all three outer slots reference the same inner row list. Prints:

~~~text
[[5, 0], [5, 0], [5, 0]]
~~~

### Exercise 15. Function with Local Name

**Prompt:**

~~~python
x = 10
def f():
    x = 3
    return x * 2
print(f(), x)
~~~

**Solution:** `x` inside the function is local, returning 6; outer `x` stays 10. Prints:

~~~text
6 10
~~~

### Exercise 16. Recursion: Printing on Entry and Exit

**Prompt:**

~~~python
def walk(n):
    if n == 0:
        return
    print("enter", n)
    walk(n - 1)
    print("exit", n)

walk(2)
~~~

**Solution:** descent prints `enter 2`, `enter 1`; after `walk(0)` returns, unwinding prints `exit 1` then `exit 2`:

~~~text
enter 2
enter 1
exit 1
exit 2
~~~

### Exercise 17. Exceptions and `finally`

**Prompt:**

~~~python
def f():
    try:
        print("A")
        return 8
    finally:
        print("B")

print(f())
~~~

**Solution:** `finally` executes before `return` completes. Output:

~~~text
A
B
8
~~~

### Exercise 18. Error Mid-Loop

**Prompt:**

~~~python
a = [10, 20]
for i in range(3):
    print(a[i])
print("done")
~~~

**Solution:** prints 10, then 20. At `i=2`, `a[2]` raises `IndexError`. `done` does not print. Traceback lines are excluded from stdout produced by `print`.

### Exercise 19. Slicing Creates a New List

**Prompt:**

~~~python
a = [10, 20, 30]
b = a[:2]
b[0] = 99
print(a, b)
~~~

**Solution:** `b` is a new outer list containing two integers; assigning `b[0]` does not modify `a[0]`. Prints:

~~~text
[10, 20, 30] [99, 20]
~~~

### Exercise 20. Dictionary Size and Keys

**Prompt:**

~~~python
d = {"a": 1, "b": 2}
d["a"] = 4
d["c"] = 5
print(len(d), d["a"] + d["c"])
~~~

**Solution:** updating key `a` adds no new key; adding `c` brings dict to 3 keys. Sum `4+5=9`. Prints:

~~~text
3 9
~~~

### Exercise 21. Deferred Generator

**Prompt:**

~~~python
def make(x):
    print("eval", x)
    return x + 1

g = (make(x) for x in [1, 2])
print("ready")
print(next(g))
~~~

**Solution:** creating `g` does not call `make`; `next(g)` calls `make(1)`. Prints:

~~~text
ready
eval 1
2
~~~

`eval 2` does not appear because the second item was not requested.

### Exercise 22. Triangular Nested Loops

**Prompt:**

~~~python
count = 0
for i in range(5):
    for j in range(i):
        count += 1
print(count)
~~~

**Solution:** inner iterations for `i` from 0 to 4 are 0,1,2,3,4. Total:

\[
0+1+2+3+4=10.
\]

Prints:

~~~text
10
~~~

For general `n`, iteration count is `n(n-1)/2`, so time grows as `Θ(n^2)` when each iteration takes O(1).

### Exercise 23. Mutable Default

**Prompt:**

~~~python
def store(x, history=[]):
    history.append(x)
    return len(history)

print(store("A"))
print(store("B"))
~~~

**Solution:** both calls omitting `history` share one default list. Lengths are 1 and 2:

~~~text
1
2
~~~

### Exercise 24. String Truthiness

**Prompt:**

~~~python
flag = "False"
if flag:
    print("enabled")
else:
    print("disabled")
~~~

**Solution:** `"False"` is **non-empty**, hence truthy. Prints:

~~~text
enabled
~~~

If interpreting configuration strings as Booleans, use an explicit parsing rule.

### Exercise 25. Unspecified Input

**Prompt:**

~~~python
n = int(input())
print(n * 2)
~~~

Can a single concrete output line be predicted?

**Solution:** **No**, because input is missing. If user enters `"3"`, it prints `6`; if `"10"`, `20`; if `"abc"`, `ValueError` is raised with no output from the final `print`.

### Exercise 26. System State vs. Variable Names

**Prompt:**

~~~python
record = {"completed": 0}

def mark_done(x):
    x["completed"] += 1
    return x["completed"] > 0

status = mark_done(record)
print(status, record["completed"])
~~~

**Solution:** parameter `x` points to `record`'s dict. Field updates from 0 to 1; `1>0` is True. Prints:

~~~text
True 1
~~~

Note this only mutates an in-memory dictionary; no database write occurs.

## 28. 15-Point Checklist Before Submitting a Prediction

1. Are **language and version** clear?
2. Are **inputs and initial state** complete?
3. Is the question asking for **stdout, return, final state, or error**?
4. Have `def` statements been distinguished from **function calls**?
5. Are **the types of important operands** identified?
6. Are **operator precedence and short-circuiting** applied right?
7. Was every assignment's right-hand side read from **prior state**?
8. In `if/elif/else`, did only the right branch execute?
9. In loops, are `range` sequences and **termination checks** accurate?
10. For `break`/`continue`, were trailing statements skipped properly?
11. For functions/recursion, were **frames, returns, and unwinding** tracked?
12. For lists/dicts, were **aliasing, mutation, and shallow copies** tracked?
13. On runtime errors, did tracing stop at the right point with **pre-error output** recorded?
14. For sets/random/DB/network/concurrency, did you avoid **inventing a single output**?
15. After reasoning, did you **cross-check via a table, invariant, or small example**?

## 29. Key Terms to Remember

| Term | Meaning in this lesson |
| --- | --- |
| **Execution trace** | Sequence of steps or states observed when simulating execution |
| **Trace table** | Table recording variables, conditions, actions, and outputs step by step |
| **Program counter** | Next instruction/control position in the execution model |
| **State** | Information needed to describe program status in the model |
| **Expression** | Syntax evaluated to yield a result and possibly side effects |
| **Assignment** | Operation updating a name binding or storage cell |
| **Return value** | Value handed back by a function call |
| **stdout** | Standard output stream where `print` normally writes |
| **stderr** | Standard error stream where tracebacks typically go |
| **Control flow** | Actual order/path of statements executed |
| **Short-circuit** | Skipping unneeded operand evaluation per logical rules |
| **Scope** | Region where a name is resolved/bound |
| **Call frame** | Execution context of a single function call |
| **Recursion** | Function calling itself, directly or indirectly |
| **Aliasing** | Multiple names/paths pointing to one object/storage location |
| **Mutation** | Modifying contents of a mutable object/state |
| **Rebinding** | Binding a name to another value/object |
| **Shallow copy** | Copying the outer container, typically sharing inner objects |
| **Invariant** | Proposition preserved at defined points in an algorithm |
| **Exception** | Event diverting control flow to error handling or abnormal exit |
| **Determinism** | Given fixed state/inputs in the model, a unique outcome is determined |
| **Undefined behavior** | Language provides no behavioral guarantee when rules are violated |
| **Test oracle** | Reference standard/expected outcome used to judge a test case |

## 30. Summary: Simulate Accurately Before Touching the Machine

**Code reading and execution tracing** is the ability to step into the interpreter/runtime's shoes and answer: *which line runs next, which values are read, which names or objects change, and what is observed at that moment?*

Three foundational habits:

- **Track time:** right-hand sides evaluate from current state; already-printed lines do not change when variables update later.
- **Track structure:** control flow has branches, loops, function frames, recursion, and exceptions; objects can be shared across multiple names.
- **Track scope of conclusions:** an output is determined only once language, inputs, environment, and constraints are clear. Tracing one case does not prove correctness for all cases.

From short snippets, learners build a general method to understand **algorithms, data structures, invariants, execution costs, and side effects in real systems**. Instead of running code blindly and guessing why, **make reasoned predictions with state tables**, check every transition, and only then use tests/debuggers to confirm or refine your mental model.
