# Stack Memory and the Ability to Process Nested Structures

Why can a program verify that **( [ { } ] )** is valid, yet must reject **( [ ) ]**? Why does a parser understand an expression with multiple layers of parentheses, or a data file containing lists inside lists? These problems require the system to remember **structures that have been opened but not yet closed**, and then check them in the **reverse order of how they were opened**.

A model very well suited for this task is a **stack**. In computation theory, combining a finite-state machine with a stack gives a **pushdown automaton (PDA)**. It can recognize nested structures that an ordinary finite automaton cannot recognize at unbounded depth.

This lesson belongs to the **Models of Computation** chapter in **COMPUTER_SCIENCE_FUNDAMENTALS**, helping build computer science foundations across information representation, logic, algorithms, data structures, and complexity. We will connect the mathematical model to string-processing code, parsers, memory during function calls, operating systems, networks, and structured data.

## 1. Learning Objectives

After this lesson, the reader can:

1. Describe the **last-in, first-out (LIFO)** mechanism of a stack and the push, pop, and peek operations.
2. Explain why nested structures require remembering the **opening order** rather than merely counting elements.
3. Distinguish the recognition power of **finite-state machines** and **stack-based machines**, along with the meaning of memory limits in theoretical models.
4. Trace step by step how a PDA recognizes balanced bracket strings and relate it to context-free grammars.
5. Write an algorithm to validate multiple types of matching brackets; evaluate time and space with respect to input length and depth.
6. Explain how the **call stack** preserves function-call state, how recursion handles nested structures, and the limits of recursion in real systems.
7. Recognize situations where checking brackets alone is insufficient to validate a program, JSON document, XML document, or data sent over a network.

## 2. Core Problem: What to Remember When Structures Are Nested?

Consider two strings:

~~~text
Valid:   ( [ { } ] )
Invalid: ( [ ) ]
~~~

Both have two opening and two closing brackets matching in **count** for each type. However, the second string is wrong because the round parenthesis closes while the square bracket is still open. The exact rule is:

> A closing bracket must match the **most recently opened unclosed bracket**.

This is a rule of **nesting**. We not only need to know the total number of brackets, we must also remember the **type and order** of those currently open.

Another example is the expression:

~~~text
2 * (3 + (4 * 5))
~~~

When reading the first closing parenthesis, we need to know it belongs to the most recent opening parenthesis right before **4 * 5**. The next closing parenthesis belongs to the opening parenthesis wrapping **3 + (...)**.

Similar structures appear in:

- Statement blocks, expressions, function calls, and syntax trees of programming languages.
- Nested lists in JSON and tree-shaped structured data.
- Nested elements in XML, HTML, and markup formats (with their own syntactic rules).
- Nested function calls and recursion while a program runs.
- Depth-first tree traversal, parsing, and backtracking operations.

## 3. What Is a Stack?

### 3.1. The LIFO Principle

A stack is a data structure that allows inserting and removing elements at **one end**, called the **top**. The element inserted last is the first element removed: **Last In, First Out — LIFO**.

Basic operations:

| Operation | Meaning | Example |
| --- | --- | --- |
| **push(x)** | Place x on top | Already A, B; push(C) → A, B, C |
| **pop()** | Remove and return the top element | A, B, C → returns C, leaves A, B |
| **peek()/top()** | Inspect the top element without removing it | A, B → returns B, still A, B |
| **is_empty()** | Check if the stack is empty | No elements → True |

Convention in illustrations: **the top is on the right**.

~~~text
Initially:    []
push("("):    ["("]
push("["):    ["(", "["]
push("{"):    ["(", "[", "{"]
pop():        ["(", "["]       popped "{"
peek():       "["              stack unchanged
pop():        ["("]            popped "["
pop():        []               popped "("
~~~

A stack can be built with a dynamic array, a linked list, or a dedicated memory region. With a **dynamic array** such as Python's list, appending/removing at the end typically has **O(1) amortized** cost for push and **O(1)** for pop; occasional array resizing can cost more than O(1). One should not claim every operation across every implementation always has the exact same worst-case cost.

### 3.2. How Does a Stack Differ from a Queue?

| Structure | Element retrieval order | Suitable use cases |
| --- | --- | --- |
| **Stack** | Last in, first out (LIFO) | Nested brackets, backtracking, function calls |
| **Queue** | First in, first out (FIFO) | Processing tasks in arrival order, breadth-first traversal |
| **Counter** | Stores only a single count | Counting unclosed openers when there is only one bracket type |
| **Set / Hash map** | Stores membership or key–value mappings | Visited checks, lookups, per-type counting |

A counter can suffice for checking **one bracket type** if we always ensure it stays non-negative and ends at 0. With multiple bracket types, however, separate counters still fail to preserve **nesting order**.

For example, **([)]** has one opening and one closing bracket of each type, yet is still invalid. A stack remembers that the opener **[** sits above **(**, so when encountering **)**, it detects the mismatch.

### 3.3. Stack Invariant in the Bracket Problem

An **invariant** is a property that must always hold true at designated points while an algorithm executes.

After processing a valid prefix of the string:

> The stack stores precisely the **unclosed** opening brackets, in the order they appeared, from bottom to top.

When encountering an opening bracket, push it onto the top. When encountering a closing bracket, pop only when the top is **an opening bracket of the same type**. A closing bracket with no matching opener or mismatching the top is proof that the prefix is already invalid, and cannot be fixed by characters appearing later.

## 4. From Finite-State Machines to Stack-Based Machines

### 4.1. What Can a Finite-State Machine Remember?

A **finite automaton (FA)** has a finite number of states. Reading each input symbol, it transitions to the next state according to a defined rule.

For example, a simple machine can recognize strings ending in **01**: it only needs to remember a finite amount of information about the last few symbols.

However, to check balanced round parentheses with **unbounded depth**, the machine must distinguish arbitrarily many depths:

~~~text
()
(())
((()))
(((())))
...
~~~

A machine with **finitely many states and no extra memory** cannot accurately remember every arbitrary depth.

### 4.2. The Balanced Parentheses Language Is Non-Regular

Let \(D_1\) be the set of all strings consisting solely of **(** and **)** with valid balanced parentheses, including the empty string.

Examples:

~~~text
In D1:       ""    ()    (())    ()()    (()())
Not in D1:   (     )(    ())     (() 
~~~

This is a **non-regular** language. Therefore, no ordinary finite automaton recognizes the **entire** language at unbounded depth.

Intuition: a finite machine cannot distinguish forever among 1, 2, 3, ... pending open brackets. If two different depths are merged into one state, a subsequent sequence of closing brackets could be valid for one depth yet invalid for the other.

A formal proof uses the pumping lemma:

1. Suppose \(D_1\) is regular.
2. Intersecting \(D_1\) with the regular language **all opening brackets precede all closing brackets** must still be regular.
3. The intersection is the set **L** of strings with exactly n consecutive **(** followed by exactly n consecutive **)**, for \(n\ge0\).
4. For pumping length p, choose the string of p openers followed by p closers. The pumpable segment near the start consists solely of openers. Pumping that segment produces more openers than closers, leaving L.
5. This contradicts the pumping lemma for regular languages. Hence L, and therefore \(D_1\), is not regular.

This is an argument about **unbounded depth in the theoretical model**. In a real product where depth is capped, say at most 10, we **can** build a finite automaton with enough states to track cases within that cap.

### 4.3. What Power Does Adding a Stack Create?

A **pushdown automaton (PDA)** adds a stack to a finite machine to store a variable-length string of symbols. When reading an input character, the machine can decide to:

- Change the current state.
- Read/inspect the top stack symbol.
- Push one or more symbols, or pop the top symbol from the stack.
- In some models, make a transition without consuming input, called an \(\varepsilon\)-step.

With a stack, the machine can remember the depth and type of open structures, then match them in reverse order upon closing.

## 5. Formal Model of a Pushdown Automaton

A PDA is not simply "a program using a list." It is a **mathematical model** with well-defined components and transition rules.

A common definition is the tuple:

\[
M=(Q,\Sigma,\Gamma,\delta,q_0,Z_0,F).
\]

Where:

| Component | Meaning |
| --- | --- |
| \(Q\) | Finite set of control states |
| \(\Sigma\) | Input alphabet |
| \(\Gamma\) | Stack alphabet |
| \(\delta\) | Transition relation / function |
| \(q_0\) | Start state |
| \(Z_0\) | Initial bottom-of-stack symbol |
| \(F\) | Set of accepting states |

In a **nondeterministic** PDA definition, transitions have the form:

\[
\delta: Q\times(\Sigma\cup\{\varepsilon\})\times\Gamma
\longrightarrow\mathcal{P}(Q\times\Gamma^*).
\]

\(\mathcal{P}\) is the power set: from one situation, there can be **multiple transition choices**. Each step can replace the top symbol with a string of stack symbols. Texts may use different top conventions and acceptance criteria; when simulating, conventions must be consistent.

An **instantaneous description (configuration)** of the machine can be written as a triple:

\[
(\text{current state},\text{unread input},\text{stack contents}).
\]

One common acceptance rule: **read all input and end in an accepting state**. Another accepts by **empty stack** (under corresponding conventions). In a concrete design, the acceptance condition must be stated explicitly because merely matching a prefix is not enough to confirm the whole string is valid.

### 5.1. Deterministic vs. Nondeterministic

- **DPDA (deterministic pushdown automaton):** Given the same situation under the defined model, there are no competing transition choices.
- **NPDA (nondeterministic pushdown automaton):** Multiple transition paths may exist; a string is accepted when an accepting processing path exists according to model rules.

Nondeterministic PDAs recognize exactly the **context-free languages**. Deterministic PDAs recognize a **strictly smaller** class called deterministic context-free languages. Ordinary balanced-bracket checkers can be built **deterministically**, because at each character we know whether to push, pop, or reject.

**Nondeterminism in theory** is a way to define computational capability; it does not mean a real program automatically tries all paths in one step at zero cost.

## 6. Designing a Machine to Recognize Nested Brackets

Consider the alphabet:

\[
\Sigma=\{(,),[,],\{,\}\}.
\]

We want to recognize all bracket strings closed with the right type and order.

### 6.1. Machine Rules

In the reading state:

1. Start with bottom symbol \(Z_0\) on the stack.
2. On opener **(**, **[**, **{**, **push** that opener itself.
3. On closer **)**, **]**, **}**, **pop** only if the stack top is the matching opener.
4. If mismatched or only the bottom symbol remains when seeing a closer, **reject**.
5. When input ends, **accept** only if no openers remain on the stack, i.e., only the bottom symbol remains.

A single active processing state suffices for the main control; **the stack remembers the openers**, and the machine moves to an error state on mismatch.

### 6.2. Tracing a Valid String

Example **([]){}**. The table below shows stack contents after each character, omitting the bottom symbol for clarity.

| Step | Character | Operation | Stack after step |
| ---: | :---: | --- | --- |
| 0 | — | Initialize | [] |
| 1 | **(** | push "(" | ["("] |
| 2 | **[** | push "[" | ["(", "["] |
| 3 | **]** | pop "[" as it matches | ["("] |
| 4 | **)** | pop "(" as it matches | [] |
| 5 | **{** | push "{" | ["{"] |
| 6 | **}** | pop "{" as it matches | [] |

End of string reached and stack empty: **accept**.

### 6.3. Tracing an Invalid String

Example **([)]**:

| Step | Character | Stack before step | Result |
| ---: | :---: | --- | --- |
| 1 | **(** | [] | push "(" |
| 2 | **[** | ["("] | push "[" |
| 3 | **)** | ["(", "["] | Top "[" does not match ")" → **reject** |

This error cannot be repaired by the **]** appearing later. At the moment **)** is seen, nesting order has already been violated.

### 6.4. Prefix Conditions and Termination Conditions

There are **two error types** to distinguish:

- **Closed too early:** String **)(()** starts with a closing bracket while the stack is empty.
- **Unclosed opener:** String **(([]** ends with openers still on the stack.

If we only check "do not pop an empty stack," strings with unclosed openers would be accepted mistakenly. Therefore, checking **empty stack after reading all input** is mandatory.

## 7. Describing the Same Problem with a Context-Free Grammar

A **context-free grammar (CFG)** describes how valid strings are built via symbol substitution rules. It gives the "how structures are generated" view, complementing the "how a machine reads and checks" view.

For one bracket type, we can use:

\[
S\rightarrow\varepsilon\mid(S)S.
\]

Here:

- \(S\) is a nonterminal symbol.
- \(\varepsilon\) is the empty string.
- \((S)\) creates a bracket pair wrapping a valid inner string.
- The trailing \(S\) allows **concatenating** multiple valid bracket groups.

For example, **(())()** is generated by applying the wrapping rule, which can repeat for both the inside and the continuation.

With three bracket types:

\[
S\rightarrow\varepsilon
\mid(S)S
\mid[S]S
\mid\{S\}S.
\]

This rule generates strings like **()**, **[{}]**, **([]){}**, but never generates **([)]**.

### 7.1. Why Is It Called "Context-Free"?

A CFG rule has **a single nonterminal on its left-hand side**, e.g., \(S\rightarrow(S)S\). Replacing S does not depend directly on surrounding symbols in the production rule. Yet the generated structures can nest arbitrarily deeply.

This does not mean all programming languages are completely checked by CFGs alone. Checking **declared variable names, compatible data types, references to existing identifiers, and many semantic constraints** usually requires symbol tables and semantic passes beyond recognizing syntactic shape.

### 7.2. Parse Tree

A valid bracket string can be depicted as a tree: each bracketed group contains one or more child groups.

~~~mermaid
flowchart TD
    R["Root group: ( ... )"] --> A["Child group: [ ... ]"]
    A --> B["Child group: { }"]
    R --> C["Following part: ( )"]
~~~

A tree structure is a useful output of **parsing**. A stack or recursion can help construct the tree, and subsequent stages interpret each node's meaning.

## 8. Bracket-Checking Algorithm Using a Stack

The goal is to validate a string **containing only the six bracket characters**. Rule: any character outside those six is rejected; the empty string is valid by the balanced-brackets language definition.

### 8.1. Python Code

~~~python
def kiem_tra_ngoac(chuoi: str):
    mo_sang_dong = {"(": ")", "[": "]", "{": "}"}
    dong_sang_mo = {dong: mo for mo, dong in mo_sang_dong.items()}
    stack = []  # Each entry is (opening bracket, index).
    do_sau_lon_nhat = 0

    for vi_tri, ky_tu in enumerate(chuoi):
        if ky_tu in mo_sang_dong:
            stack.append((ky_tu, vi_tri))
            do_sau_lon_nhat = max(do_sau_lon_nhat, len(stack))
        elif ky_tu in dong_sang_mo:
            if not stack:
                return False, do_sau_lon_nhat, f"Extra closing bracket at {vi_tri}"

            dau_mo, vi_tri_mo = stack.pop()
            if dau_mo != dong_sang_mo[ky_tu]:
                return (
                    False,
                    do_sau_lon_nhat,
                    f"Mismatch: opened {dau_mo} at {vi_tri_mo}, "
                    f"closed {ky_tu} at {vi_tri}",
                )
        else:
            return False, do_sau_lon_nhat, f"Invalid character at {vi_tri}"

    if stack:
        dau_mo, vi_tri_mo = stack[-1]
        return False, do_sau_lon_nhat, f"Unclosed {dau_mo} at {vi_tri_mo}"

    return True, do_sau_lon_nhat, "Valid"


for chuoi in ["", "()", "([]){}", "([)]", "(((", ")(", "(a)"]:
    hop_le, do_sau, thong_bao = kiem_tra_ngoac(chuoi)
    print(repr(chuoi), hop_le, do_sau, thong_bao)
~~~

Expected results:

| String | Valid? | Max depth | Reason if invalid |
| --- | --- | ---: | --- |
| Empty string | Yes | 0 | — |
| **()** | Yes | 1 | — |
| **([]){}** | Yes | 2 | — |
| **([)]** | No | 2 | Closed wrong type |
| **(((** | No | 3 | Unclosed openers remain |
| **)(** | No | 0 | Closed when stack empty |
| **(a)** | No | 1 | Character `a` outside alphabet |

The function returns **three pieces of information**: validity conclusion, observed maximum depth, and explanation. In a real system, it could also return an error code or character index per a well-defined API contract.

### 8.2. Correctness Proof via Invariant

We can argue by induction on the number of characters read:

- **Initially:** Nothing read, no unclosed openers, stack empty. Invariant holds.
- **Upon opening bracket:** Pushed onto top; it is now the newest unclosed opener. Invariant continues to hold.
- **Upon matching closing bracket:** Top opener is popped; newest pair is closed, remaining openers preserve their order. Invariant continues to hold.
- **Upon non-matching closing bracket:** No valid way exists to close the structure according to currently open order, so rejecting is accurate.
- **End of input:** If stack is empty, every opener was closed in proper order. If non-empty, unclosed openers remain so it must reject.

This is a **sound argument for the specified bracket rules**, though it does not prove the algorithm suffices to check all syntactic forms of a programming language.

### 8.3. Complexity

Let:

- \(n\): number of input characters;
- \(d\): **maximum nesting depth** (maximum simultaneous unclosed openers).

The algorithm reads at most n characters once. With hash-table lookups and end-of-list stack operations typically having average constant cost:

\[
T(n)=O(n).
\]

The stack stores at most d elements:

\[
S(n)=O(d)\subseteq O(n).
\]

If every character is an opener then \(d=n\), using up to O(n) memory. If depth is always bounded by a small constant, auxiliary stack space is O(1) in n; time remains O(n) to read a valid string completely.

The cost of building error messages is treated as small in the example; in systems with long strings or frequent messages, corresponding data-processing costs must be included.

## 9. From Brackets to Nested Data: Counting Delimiters Is Not Enough

Many datasets are tree-structured. Example:

~~~json
{
  "user": {
    "id": 17,
    "roles": ["reader", "editor"]
  },
  "active": true
}
~~~

Properly paired braces and square brackets are a **necessary structural wrapper condition**, yet **insufficient** to prove an entire JSON document is valid.

### 9.1. Why Is a Simple Bracket Checker Not a JSON Parser?

Consider:

~~~json
{"text": "]", "items": [1, 2]}
~~~

The **]** inside the string literal **"]"** is just data, not an array terminator. If a bracket checker does not recognize string literals, it will misprocess it.

A JSON parser must also understand:

- Quotes, escape characters such as \\", and string encoding rules.
- Colons between property names and values.
- Commas between elements or key–value pairs.
- Number syntax, and literals true, false, null.
- Structural boundaries, missing or extra trailing tokens.

Steps are commonly separated into **lexical analysis (lexing/tokenization)** and **syntactic analysis (parsing)**. The lexer recognizes contextual tokens like string literals; the parser checks whether tokens follow the grammar.

A string with **properly paired brackets** can still be syntactically invalid:

~~~text
{ , }      balanced brackets but not a valid JSON object
[ 1 2 ]    missing comma per JSON syntax
~~~

### 9.2. Stack Storing Structural Context

When parsing JSON, the parser may need to remember it is inside:

- An **object** expecting a key, colon, value, or closing brace.
- An **array** expecting an element, comma, or closing bracket.
- A nested substructure inside a parent object or array.

The stack holds nested context frames. Each frame can store the **structure type** and **expected state**, which is richer than just storing a single bracket character.

### 9.3. XML and Tag Names

Example:

~~~xml
<course>
  <lesson>
    <title>Logic</title>
  </lesson>
</course>
~~~

In XML syntax, closing tags must correspond to the opening tag at the current level. A stack can remember unclosed tag names. A parser must also handle attributes, string literals, and other XML rules.

**A stack helps manage nesting, but does not automatically enforce an entire format standard.** In real applications, use well-tested parsers for JSON, XML, and untrusted input formats.

## 10. Recursion: Nested Structures Inside Programs

**Recursion** occurs when a function calls itself directly or indirectly. It is very natural for tree structures: process a node, then recursively process child nodes of the same shape.

Example summing numbers in a nested list:

~~~text
[1, [2, 3], [4, [5]], 6]
~~~

Expected result is \(1+2+3+4+5+6=21\).

### 10.1. Recursive Code

~~~python
def tong_so_long_nhau(du_lieu):
    if type(du_lieu) is int:
        return du_lieu

    if type(du_lieu) is not list:
        raise ValueError("Only int or list allowed")

    tong = 0
    for phan_tu in du_lieu:
        tong += tong_so_long_nhau(phan_tu)
    return tong


print(tong_so_long_nhau([1, [2, 3], [4, [5]], 6]))  # 21
~~~

The function has two cases:

1. **Base case:** If input is an integer, return that integer.
2. **Recursive case:** If input is a list, call the function on each element and accumulate the result.

Every call must make progress toward the base case. For finite inputs of pure lists without reference cycles, the process terminates. If the structure is a cyclic graph or overly deep, a different mechanism is needed.

### 10.2. What Does the Call Stack Hold?

Suppose we call:

~~~text
tong_so_long_nhau([1, [2, 3]])
~~~

When the program reaches the sublist **[2, 3]**, the outer call has not finished yet. The system must keep information to **return to the exact suspended point** after processing the sublist. In many program execution models, that is the job of the **call stack**.

A **stack frame** can represent:

- Information for returning to the call site.
- Arguments or references to arguments.
- Local variables and intermediate computation state.
- Additional bookkeeping dictated by the compiler or interpreter.

~~~mermaid
flowchart TD
    A["Outer frame: process [1, [2, 3]]"] --> B["Child frame: process [2, 3]"]
    B --> C["Leaf frame: process number 2"]
    C --> D["Return 2, resume child frame"]
    D --> E["Process number 3, return sum 5"]
    E --> F["Resume outer frame, return sum 6"]
~~~

Programs can implement the call stack in different ways. One should not assume **every Python object lives directly on the CPU's stack memory**; Python objects are typically allocated and managed by the runtime. The **call frame** concept is useful for understanding execution order, though physical allocation details depend on the language and runtime.

### 10.3. Why Does Recursion Use Memory?

Let \(N\) be the total number of elements/nodes visited and \(d\) be the maximum nesting depth.

- Visiting each node once, if each node takes constant work, gives **O(N)** time.
- The maximum call-chain depth is **O(d)**; memory for call frames can be **O(d)** when each frame uses bounded auxiliary memory.
- Beyond the call stack, the original data structure still occupies its own memory.

In Python, the **recursion limit** can cause the program to raise **RecursionError** when a nested list is too deep. That is not proof the structure is mathematically invalid; it is a limit of the implementation and execution environment.

## 11. Call Stack vs. Stack Data Structure: Similarities and Differences

Both follow last-in, first-out, yet we should distinguish:

| Concept | Purpose | Who uses/manages it? |
| --- | --- | --- |
| **Stack as an ADT** | Stores elements via push/pop rules | Algorithm or application code |
| **Call stack** | Stores state of active function calls | Language, compiler, runtime, execution environment |
| **Thread stack memory** | Memory region dedicated to execution stack per system design | OS/runtime and execution engine |
| **Heap memory** | Allocates data with flexible lifetimes | Memory allocator and runtime |

An **ADT (abstract data type)** specifies data structure behavior without mandating a specific allocation scheme. A thread's stack memory is an implementation detail typically tied to calling conventions, registers, and memory management.

In many systems, each **thread** has its own call stack; multiple threads can share objects on the heap. These details depend on the OS and runtime.

### 11.1. Stack Pointer and Stack Frame

At the machine level, an architecture may use a **stack pointer** to mark the position related to the top of the execution stack region. Call and return instructions manage return addresses and state per a **calling convention**.

Not every language or architecture uses the same layout. Compilers can inline a call, keep variables in registers, or eliminate intermediate frames. Thus the **call stack model** helps understand general behavior, while hardware specifics must refer to the target architecture and runtime.

### 11.2. Stack Overflow and Practical Limits

If recursion is infinite or too deep, a program can exhaust memory reserved for call frames or exceed runtime limits.

Example:

~~~python
def dem_ma_khong_dung(n):
    return dem_ma_khong_dung(n + 1)
~~~

The function has no base case, so it keeps calling until hitting the runtime limit rather than producing a result.

To avoid risks in applications:

- Ensure a **proper base case** and prove input progresses toward it.
- Enforce **depth limits** on user-controlled data.
- For very deep structures, consider an **explicit stack** instead of recursion.
- Test deepest cases, empty cases, and malformed inputs.
- Never assume a runtime automatically optimizes **tail recursion**: Python does not guarantee tail-call optimization that eliminates frames.

## 12. Converting Recursion to an Explicit Stack

We can use a list as a stack to traverse nested data without recursive function calls at each level.

### 12.1. Iterative Version of the Summation Problem

~~~python
def tong_so_bang_stack(du_lieu):
    stack = [du_lieu]
    tong = 0

    while stack:
        hien_tai = stack.pop()

        if type(hien_tai) is int:
            tong += hien_tai
        elif type(hien_tai) is list:
            for phan_tu in hien_tai:
                stack.append(phan_tu)
        else:
            raise ValueError("Only int or list allowed")

    return tong


print(tong_so_bang_stack([1, [2, 3], [4, [5]], 6]))  # 21
~~~

The algorithm processes each number or list once on finite acyclic structures, so time is **O(N)** in the number of elements/nodes. The explicit stack can hold multiple items awaiting processing; memory is not necessarily bounded just by **depth d**. On a flat list of N elements, pushing all elements onto the stack can use **O(N)** auxiliary memory.

This is an important distinction between:

- Bracket-checking algorithm: stack stores **unclosed nesting depth**, at most O(d).
- List traversal above: stack stores **pending work items**, which can exceed d.

If left-to-right traversal order must be preserved, the code can push elements in reverse order before popping. For **integer addition**, order does not alter the mathematical result; for operations with side effects or floating-point rounding, order can matter.

### 12.2. Depth-First Tree Traversal

A stack also supports **DFS (depth-first search)**:

~~~text
push(root)
while stack is not empty:
    node = pop()
    process node
    push child nodes to visit
~~~

In a tree, every node has a unique path to the root, making DFS a natural fit. For **graphs with cycles**, a visited set or equivalent mechanism is needed to avoid infinite loops.

Compared to BFS using a **queue**, DFS using a **stack** explores one branch deeply before returning to pending branches. Both strategies have different traversal orders and memory footprints depending on the data structure.

## 13. Parsing: From Flat Strings to Syntax Trees

Program source code is usually a flat character string. To understand structure, a compiler or interpreter turns it into an **abstract syntax tree (AST)**.

Example:

~~~text
2 * (3 + 4)
~~~

An AST can be depicted as:

~~~mermaid
flowchart TD
    M["Multiply (*)"] --> N2["Number 2"]
    M --> P["Add (+)"]
    P --> N3["Number 3"]
    P --> N4["Number 4"]
~~~

Parentheses in the input string ensure the group **3 + 4** is processed together. In the AST, **parent–child relationships** already capture precedence structure, so parentheses need not remain as separate nodes.

### 13.1. Recursive Descent Parser

A **recursive descent parser** can have one function for each grammar construct. When encountering a sub-construct, it calls the function handling that sub-construct; when the sub-construct finishes, it returns to the parent construct.

Example simple grammar for nested lists:

~~~text
value    := integer | list
list     := "[" elements? "]"
elements := value ("," value)*
~~~

Token sequences that can be parsed:

~~~text
[1, 2]
[1, [2, 3]]
[[1], [], [2, [3]]]
~~~

While parsing **[1, [2, 3]]**:

1. The parser sees the outer list's opening bracket.
2. Reads value 1.
3. Reads comma and sees the sublist starting.
4. Starts a call to handle the sublist, reading 2 and 3.
5. Closes the sublist, returning to the outer list's position.
6. Closes the outer list, finishing.

### 13.2. Mini Parser Example with Pre-Tokenized Input

The example below is **not a JSON parser**. It assumes input has already been tokenized into non-negative integers, square brackets, and commas.

~~~python
def parse_value(tokens, vi_tri):
    if vi_tri >= len(tokens):
        raise ValueError("Missing value")

    token = tokens[vi_tri]

    if token != "[":
        if not token.isdecimal():
            raise ValueError(f"Expected integer at {vi_tri}")
        return int(token), vi_tri + 1

    ket_qua = []
    vi_tri += 1

    if vi_tri < len(tokens) and tokens[vi_tri] == "]":
        return ket_qua, vi_tri + 1

    while True:
        gia_tri, vi_tri = parse_value(tokens, vi_tri)
        ket_qua.append(gia_tri)

        if vi_tri >= len(tokens):
            raise ValueError("Missing closing ]")

        if tokens[vi_tri] == "]":
            return ket_qua, vi_tri + 1

        if tokens[vi_tri] != ",":
            raise ValueError("Expected comma between values")

        vi_tri += 1


def parse_document(tokens):
    gia_tri, vi_tri = parse_value(tokens, 0)
    if vi_tri != len(tokens):
        raise ValueError("Trailing tokens remain")
    return gia_tri


tokens = ["[", "1", ",", "[", "2", ",", "3", "]", "]"]
print(parse_document(tokens))  # [1, [2, 3]]
~~~

Missing closing brackets, extra commas, or trailing tokens after completion must all be caught. Each recursive call handles one nested list level, so nesting levels increase call-stack depth.

This example intentionally scopes down to illustrate the idea. In real software, parsers must handle **tokenizers, resource bounds, error reporting, data types, and the full syntax** of the supported format.

## 14. Not All of a Problem Is Just Nesting

A PDA is strong at recognizing **nesting patterns**, yet applications have many requirements beyond bracket checking.

| Task | How does a stack help? | What else is needed? |
| --- | --- | --- |
| Multi-type bracket checking | Remembers nearest open bracket type | Rules for other characters and error reporting |
| Expression parsing | Remembers grouping and active context | Operator precedence, operand syntax |
| JSON parsing | Remembers open object/array | Lexer, string rules, numbers, commas, colons |
| XML parsing | Tracks unclosed open tags | Tag names, attributes, entities, XML rules |
| Source code parsing | Tracks nested blocks and calls | Type checking, variable scope, symbol table, semantics |
| Directory/tree traversal | Remembers pending nodes and tasks | Permissions, symlink cycles, I/O errors |
| Function calls | Remembers return address and execution frame | Memory, exceptions, scheduling, state interactions |

**Balanced brackets are a narrow problem.** A string with valid bracket pairs may still not be valid JSON, and a syntactically valid statement may still fail type checks or violate business rules.

A parser pipeline needs to distinguish different classes of issues:

~~~mermaid
flowchart TD
    C["Input string"] --> L["Lexing: recognize tokens"]
    L --> P["Parsing: build nested structure"]
    P --> S["Semantic check: names, types, scopes"]
    S --> E["Execution or transformation"]
    L --> X["Lexical error"]
    P --> Y["Syntax error"]
    S --> Z["Semantic error"]
~~~

Real steps may be combined or designed in various ways; the diagram illustrates **roles**, not a mandatory single architecture.

## 15. When Stacks Meet Real Memory Limits

In theory, PDAs are often assumed to use stacks of **unbounded** length. Physical computers, however, have finite RAM, operating systems impose memory quotas, and each process or thread has execution limits.

### 15.1. Depth Limits Are an Engineering Decision

A recursive parser processing externally supplied data can receive deeply nested input:

~~~text
[[[[[[[[ ... very many openers ... ]]]]]]]]
~~~

Even if the string is formally balanced, reading it still consumes time and memory; deep recursion can hit runtime limits. Thus one should consider:

- Limiting **input length**.
- Limiting **structural depth**.
- Limiting **element or node count**.
- Maximum time and cancellation behavior.
- Clear error reporting when limits are exceeded.

From an operational safety standpoint, rejecting overly deep structures **does not alter the mathematical truth** that they belong to the nested language; it is a contract limit proactively enforced by the service.

### 15.2. Applying a Limit to the Bracket Checker

We can add a depth bound to the algorithm:

~~~python
def ngoac_hop_le_co_gioi_han(chuoi, gioi_han):
    if type(gioi_han) is not int or gioi_han < 0:
        raise ValueError("Limit must be a non-negative integer")

    cap = {"(": ")", "[": "]", "{": "}"}
    dong = {v: k for k, v in cap.items()}
    stack = []

    for ky_tu in chuoi:
        if ky_tu in cap:
            if len(stack) >= gioi_han:
                return False
            stack.append(ky_tu)
        elif ky_tu in dong:
            if not stack or stack.pop() != dong[ky_tu]:
                return False
        else:
            return False

    return not stack


print(ngoac_hop_le_co_gioi_han("([{}])", 3))  # True
print(ngoac_hop_le_co_gioi_han("([{}])", 2))  # False
~~~

In the bounded version, `False` can mean either **syntax error** or **policy limit exceeded**. If an API needs precise reporting instead of just a Boolean, return a result with an error code distinguishing the two causes.

### 15.3. Data and Resource Risks

JSON or XML sent over a network may come from untrusted sources. One must not assume that simply saying **"valid brackets"** suffices for safe parsing. Data size, character encoding, element counts, processing limits, data types, and parser features capable of exhausting resources must also be evaluated.

This is where models of computation connect to **memory management**, **throughput**, and **latency** in real systems.

## 16. Comparing Models of Computation by Memory Capability

| Model | Abstract memory | Typical capabilities | Limits to remember |
| --- | --- | --- | --- |
| **Finite automaton (FA)** | Finite number of states | Recognizing regular patterns, finite conditions | Cannot recognize balanced brackets of arbitrary depth |
| **PDA** | Finite states + one unbounded stack in the model | Recognizing context-free nested structures | Cannot recognize every computable language |
| **Turing machine** | Unbounded read/write tape in the model | Describing general computable problems | Does not mean every problem has an algorithm or runs finitely |

The expressive power hierarchy can be visualized as:

~~~mermaid
flowchart TD
    R["Regular languages"] --> C["Context-free languages"]
    C --> T["Turing-recognizable languages"]
~~~

Arrows in the diagram indicate **inclusion relationships**, not an arbitrary algorithm converting one program to another. These inclusions are **strict**: there exist context-free languages that are not regular, and Turing-recognizable languages that are not context-free.

To distinguish more finely, **nondeterministic PDAs** recognize all context-free languages, whereas **deterministic PDAs** do not recognize the entire class.

### 16.1. When Is a Stack Not Enough?

The language:

\[
L=\{a^n b^n c^n\mid n\ge0\}
\]

requires three blocks of characters with **the same count**. This is a classic example of a **non-context-free** language, so an ordinary PDA cannot recognize all of L.

Intuition: using one stack to count and match the `a` block against `b` loses the count information needed to simultaneously check the `c` block. That is the intuition; a formal proof requires tools like the pumping lemma for context-free languages or an equivalent argument.

Do not conclude from this example that "real computers only have one stack." General-purpose computers have versatile memory and can simulate many different structures; **PDA is an abstract model** used to classify computational power.

## 17. Process for Designing a Nested-Structure Checker

When facing a new problem, follow this sequence:

1. **Define the input language:** Brackets only, or also letters, numbers, strings, comments, escape characters?
2. **Define nesting rules:** Which symbols open, which close, and what are the matching pairs?
3. **Define validity conditions:** Is the empty string accepted? Are multiple consecutive groups allowed?
4. **Choose what information to store:** Just opener type, or also state, position, tag name, structure kind?
5. **Choose a model:** Stack, recursive parser, or grammar-based parser as appropriate.
6. **State the invariant:** After every valid prefix, the stack accurately represents structures awaiting closure.
7. **Design error cases:** Extra closer, mismatched pair, unclosed opener, unexpected symbol, limit exceeded.
8. **Analyze complexity:** Determine n, depth d, and cost per operation.
9. **Check correctness scope:** Distinguish nesting validation from full syntactic and semantic checks.
10. **Set operational bounds:** Define depth, size, timeout, and error-reporting policies for untrusted data.

### 17.1. Basic Test Case Table

| Input | Expected | What is tested |
| --- | --- | --- |
| Empty string | Valid | Rule permitting \(\varepsilon\) |
| **()** | Valid | Single pair |
| **()[]{}** | Valid | Multiple sequential groups |
| **([{}])** | Valid | Multiple nested bracket types |
| **([)]** | Invalid | Matching counts alone are insufficient |
| **())** | Invalid | Extra closing bracket |
| **((** | Invalid | Unclosed opening brackets |
| **][** | Invalid | Fails immediately on first prefix |
| **(x)** | Invalid per checker in Section 8 | Out-of-alphabet character |
| Valid string deeper than limit | Rejected by policy | Resource limit enforcement |

This table clarifies the **language the program accepts**. Another checker might ignore non-bracket characters, but that is **a different specification** and must be stated explicitly.

## 18. Practice Exercises

### Exercise 1 — Tracing the Stack

For the string **{[()]}**, write the stack contents after each character from left to right. What is the maximum depth?

### Exercise 2 — Early Error Detection

For **{[(])}**, identify the first character causing the bracket-checking algorithm to reject. Explain why based on the top of the stack.

### Exercise 3 — Stack vs. Counter

Explain why a counter incremented on opening brackets and decremented on closing brackets can validate one bracket type, yet fails when multiple bracket types exist. Give a counterexample.

### Exercise 4 — FA or PDA?

Consider the requirements:

1. Recognize binary strings ending in **101**.
2. Recognize all balanced round-parentheses strings of unbounded depth.
3. Recognize balanced round-parentheses strings with maximum depth **3**.

For each requirement, state whether a finite-state machine can do it, and how a stack helps.

### Exercise 5 — Grammars

Given the grammar:

\[
S\rightarrow\varepsilon\mid(S)S.
\]

State whether **()()**, **(())**, **(()**, and **)(** belong to the language generated by this grammar.

### Exercise 6 — Distinguishing Bracket Checking from Parsing

Why is a program that only counts **{, }, [, ]** insufficient to confirm the following text is valid JSON?

~~~json
{"message": "]", "list": [1, 2]}
~~~

Name at least three additional things a JSON parser must handle beyond counting delimiters.

### Exercise 7 — Complexity

A bracket string has n characters and maximum nesting depth d.

1. What is the time complexity of the algorithm in Section 8?
2. What is the auxiliary space of the stack?
3. If n is very large yet d never exceeds 4, what can we conclude about auxiliary space in terms of n?
4. If all n characters are opening brackets, what is d?

### Exercise 8 — Recursion

For the nested sum function in Section 10, explain:

1. What is the base case?
2. When encountering a sublist, what does the program need to remember to resume the parent list?
3. Why can overly deep nested data fail even if the structure is mathematically valid?

### Exercise 9 — Explicit Stack

Does the iterative code in Section 12 use **O(d)** space in all cases? Consider a flat list of 10,000 numbers and describe how many elements can be waiting on the stack.

### Exercise 10 — Model Capabilities

Explain the difference between the languages:

\[
L_1=\{a^n b^n\mid n\ge0\}
\]

and:

\[
L_2=\{a^n b^n c^n\mid n\ge0\}.
\]

Why can a PDA recognize L1, whereas no ordinary PDA recognizes all of L2?

### Exercise 11 — Designing a Mini Parser

Design the processing steps for tokens of a nested list:

~~~text
[ 1 , [ 2 , 3 ] , [ ] ]
~~~

State what information must be remembered at each list level, and when a sublist's result is added to its parent list.

### Exercise 12 — Real-World System Scenario

An API receives JSON submitted by users. Data may contain very deeply nested arrays. Propose:

1. Two resource limits.
2. One way to distinguish "syntax error" from "limit exceeded."
3. Why one should not write a custom bracket checker and treat it as a complete JSON parser.
4. When converting a recursive parser to an explicit-stack parser, which problem is solved and which problems remain?

## 19. Solution Hints

**Exercise 1.** Stack progression: **{**, **{[**, **{[(**, **{[**, **{**, **empty**. Maximum depth is **3**.

**Exercise 2.** After the three openers **{[(**, the top is **(**. The next character **]** requires opener **[**, so it rejects immediately there.

**Exercise 3.** With one bracket type, a counter must stay non-negative at every prefix and reach 0 at the end. With multiple types, **([)]** has balanced counts for each type yet wrong order; a counter alone cannot keep track of the most recent opener.

**Exercise 4.** (1) FA suffices since only finitely many trailing characters need remembering. (2) No FA recognizes all depths; a PDA with a stack handles it. (3) FA still works because depth has only finitely many cases; a stack also works though not theoretically required.

**Exercise 5.** **()()** and **(())** belong to the language. **(()** lacks a closer, **)(** starts with a closer, so neither belongs.

**Exercise 6.** The **]** inside string **"]"** is not an array closer. A parser must at minimum understand strings and quotes/escapes, commas and colons, value types, and structure termination positions.

**Exercise 7.** (1) O(n). (2) O(d). (3) If d ≤ 4 and per-level metadata has bounded size, auxiliary space is O(1) in n. (4) d = n, stack can use O(n).

**Exercise 8.** (1) Input is an integer, return that integer. (2) The call frame retains state to continue summing and iterating remaining elements. (3) Call stack limits or runtime recursion limits can be exceeded even for valid data.

**Exercise 9.** **No**. On a flat list of 10,000 numbers, the algorithm pushes all 10,000 items onto the stack awaiting processing, so auxiliary space can be O(N) while nesting depth is small.

**Exercise 10.** L1 requires matching the count of `a`s with `b`s: a stack can push for each `a` and pop for each `b`. L2 adds a third block `c` of the exact same count; L2 is not context-free, so a standard one-stack PDA cannot recognize all of it.

**Exercise 11.** Each level can hold the list being built, state awaiting element/comma/closer, and input position. Upon seeing a valid **]**, finalize the current list and return it to be appended as an element to the parent list.

**Exercise 12.** One can limit input byte length and nesting depth; return distinct error codes for malformed syntax vs. limit exceeded. A bracket checker misses strings, escapes, commas, number syntax, and many other rules. Switching to an explicit stack avoids dependence on recursive call-stack depth, but **does not remove total memory bounds, processing time limits, or the need for a syntactically accurate parser**.

## 20. Self-Check List

Before building a nested-structure checker, ask yourself:

- [ ] Have alphabet, tokens, and syntactic scope been precisely defined?
- [ ] Has **which opener matches which closer** been specified?
- [ ] Does the stack need to store bracket types, positions, or parser state?
- [ ] Have **early close**, **mismatched type**, and **unclosed opener** errors been checked?
- [ ] Is there a condition ensuring **all input is read** before accepting?
- [ ] Have **bracket checking** and **full syntax checking** been distinguished?
- [ ] If using recursion, are there a base case and depth limit?
- [ ] If using an explicit stack, has the number of pending items been properly estimated?
- [ ] Have O(n) time and space in terms of depth or pending tasks been evaluated?
- [ ] Have size and depth limits been enforced for untrusted data?
- [ ] Have data types, strings, escapes, and timeouts been checked when integrating the parser into a real system?
- [ ] Is it clear how the theoretical unbounded-stack model differs from finite physical computer resources?

## 21. Summary

A **stack** provides a **last-in, first-out** mechanism suited for remembering which structure was opened most recently and must be closed first. Finite-state machines cannot recognize balanced brackets at unbounded depth, whereas a **pushdown automaton** does so by coordinating finite control states with a stack.

Stack-based systems closely connect to **context-free grammars**, **parsing**, **syntax trees**, **recursion**, and the **call stack**. In the bracket-checking algorithm, n characters are processed in O(n) time using O(d) auxiliary space where d is maximum depth. When processing general data, costs also depend on pending items and state management.

In real applications, **valid nested syntax** is only part of the requirement. Operating systems and runtimes limit memory, networks can deliver malformed or oversized data, and databases and programs enforce additional semantic constraints. Understanding computation models helps learners know **which problems stacks solve**, and when to add proper parsers, type checking, resource bounds, and system testing so programs operate reliably.
