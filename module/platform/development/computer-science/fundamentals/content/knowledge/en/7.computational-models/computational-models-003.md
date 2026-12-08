# Finite-State Machines and Memory Limitations

A login system can transition through states **unauthenticated → authenticated → session expired**. A data reader can receive characters one by one and decide whether a string is properly formatted. A network protocol needs to know which message is allowed to arrive next. These problems can be modeled using a **finite-state machine** (FSM): a system with a finite number of states that changes state upon receiving events or symbols.

What is interesting lies in the model's limits. An FSM can read a very long string while only remembering **one state from a fixed set**, yet it cannot exactly remember an amount of information that grows indefinitely with input length. Why can checking "the number of 1 bits is even" be done with two states, whereas checking "the number of `0` characters equals the number of `1` characters in exact order" cannot be done with a fixed number of states? The answer connects **logic, algorithms, formal languages, data structures, complexity, and memory organization**.

## 1. State-Based Thinking: Retaining Only Needed Information

Suppose a program reads a binary string character by character and needs to answer:

> Is the total number of occurrences of the character `1` **even** or **odd**?

We do not necessarily need to remember every character read or count the exact number of `1`s. We only need to know the **parity** of that count:

- State `EVEN`: an even number of `1` characters has been seen.
- State `ODD`: an odd number of `1` characters has been seen.

Seeing `0` does not change the state. Seeing `1` switches from `EVEN` to `ODD` or vice versa. We start at `EVEN` because zero `1` characters have been seen, and 0 is even.

~~~text
                  read 1
              +------------+
              v            |
         [EVEN]          [ODD]
           ^  |            ^ |
           |  +------------+ |
           |      read 1     |
           +-----------------+

Read 0: stay in current state.
Start state: EVEN.
Accept string: when ending in EVEN.
~~~

This illustrates a powerful principle: **a state does not need to store full history; it only needs to hold information from the past that can affect future decisions**.

### 1.1. State Differs from Input Data and Actions

When modeling a system, one should separate:

| Component | Role | Example |
| --- | --- | --- |
| **State** | Summarizes relevant information from prior events | `EVEN` or `ODD`. |
| **Input / event** | Stimulus that can cause the state to change | Characters `0`, `1`; event "login succeeded." |
| **Transition function** | Rule determining the next state | When in `EVEN` and reading `1`, transition to `ODD`. |
| **Start state** | Starting point before any input is processed | `EVEN`. |
| **Accepting condition / output** | How the result is interpreted | Accept if the count of `1`s is even. |

A diagram with boxes and arrows is a convenient representation. The mathematical content lies in the **state set, input set, and transition rules**.

### 1.2. What Is "Finite" About?

The word *finite* refers to the **predefined number of states of the machine**, not that the input string must be short or that the number of processing steps is bounded by a constant. A two-state DFA can read 10, 1,000, or a million characters; after each character it is still in one of two states.

Therefore, we must distinguish:

- **Input length** \(n\): can grow without bound in the theoretical model.
- **Number of states** \(|Q|\): a constant fixed when designing a particular machine.
- **Active state memory**: only needs enough space to represent one of \(|Q|\) states, which does not grow with \(n\).

In a real program, the transition table, input buffer, event logs, or produced outputs may still require memory. The **constant-memory** conclusion applies to the DFA's **control state** when streaming input, not that the entire application uses only a few bits overall.

## 2. Formal Model: Deterministic Finite Automaton (DFA)

A **deterministic finite automaton** (DFA) is described by a 5-tuple:

\[
M=(Q,\Sigma,\delta,q_0,F),
\]

where:

- \(Q\) is a **finite set** of states.
- \(\Sigma\) is a **finite input alphabet**; each element is called a symbol.
- \(\delta:Q\times\Sigma\to Q\) is the **state transition function**.
- \(q_0\in Q\) is the **start state**.
- \(F\subseteq Q\) is the **set of accepting states**.

In a standard DFA, \(\delta\) determines **exactly one** next state for each (state, symbol) pair. If a drawn diagram lacks an edge for some symbol, a **trap/sink/dead state** can be added to make the transition function total.

### 2.1. How Is a String Processed?

For a string \(w=a_1a_2\ldots a_n\), the machine starts at \(q_0\) and applies successively:

\[
q_1=\delta(q_0,a_1),\quad
q_2=\delta(q_1,a_2),\quad\ldots,\quad
q_n=\delta(q_{n-1},a_n).
\]

The string is **accepted** if and only if \(q_n\in F\). For the empty string \(\varepsilon\), the machine reads no symbols; the result depends on whether \(q_0\in F\).

The extended transition function on whole strings, denoted \(\delta^*\), is defined by:

\[
\delta^*(q,\varepsilon)=q,
\]

\[
\delta^*(q,wa)=\delta(\delta^*(q,w),a),
\]

for \(w\in\Sigma^*\), \(a\in\Sigma\). Then the language recognized by the machine is:

\[
L(M)=\{w\in\Sigma^*\mid\delta^*(q_0,w)\in F\}.
\]

The notation \(\Sigma^*\) denotes the set of **all finite strings** formed from the alphabet \(\Sigma\), including the empty string. This connects state machines to a **formal language**: a set of strings satisfying a clear condition.

### 2.2. Two-State DFA Checking Parity

We choose:

\[
Q=\{E,O\},\quad \Sigma=\{0,1\},\quad q_0=E,\quad F=\{E\}.
\]

Transition table:

| Current state | Read `0` | Read `1` | Accept if ending here? |
| --- | --- | --- | --- |
| `E` (even) | `E` | `O` | Yes |
| `O` (odd) | `O` | `E` | No |

Reading the string `10110`:

~~~text
Initially    E  (0 '1' characters)
read 1       O  (1 '1' character)
read 0       O  (1 '1' character)
read 1       E  (2 '1' characters)
read 1       O  (3 '1' characters)
read 0       O  (3 '1' characters)

Ends at O => reject.
~~~

Conversely, the string `1010` has exactly two `1` characters, so it ends at `E` and is accepted.

### 2.3. Implementing a DFA in Python

~~~python
TRANSITIONS = {
    "E": {"0": "E", "1": "O"},
    "O": {"0": "O", "1": "E"},
}


def has_even_ones(bits: str) -> bool:
    state = "E"
    for char in bits:
        if char not in ("0", "1"):
            raise ValueError("Input must only contain 0 or 1")
        state = TRANSITIONS[state][char]
    return state == "E"


assert has_even_ones("") is True
assert has_even_ones("0") is True
assert has_even_ones("1") is False
assert has_even_ones("1010") is True
assert has_even_ones("10110") is False
~~~

The function keeps only one `state` variable and reads each character once. For \(n\) characters, time is \(O(n)\) in a model with \(O(1)\) transition-table lookup; **auxiliary memory to track state** is \(O(1)\). The transition table has fixed size for this machine. If storage for the pre-existing `bits` string is included, total program memory depends on how input is supplied.

## 3. Proving Correctness: States Must Have Exact Meaning

Let \(P(k)\) be the statement: *After reading the first \(k\) characters, the machine's state is `E` if and only if the number of `1` characters seen is even; and `O` if and only if that number is odd.*

We prove \(P(k)\) for all \(k\ge0\) by **mathematical induction**.

**Base case:** \(k=0\). No characters have been read, so the count of `1`s is 0, an even number. The machine starts at `E`. Hence \(P(0)\) holds.

**Inductive step:** assume \(P(k)\) holds. The next character has two possibilities:

- If it is `0`, the number of `1` characters does not change, and the machine stays in the same state. Parity is preserved.
- If it is `1`, the number of `1` characters increases by one, flipping parity. The machine transitions `E↔O` matching that change.

In both cases, \(P(k+1)\) holds. Thus \(P(k)\) holds for every prefix of the string. Upon completion, the machine is at `E` precisely when the number of `1` characters is even; the accepting state set `F={E}` implements the specification faithfully.

This proof illustrates how **state semantics** connect to a **loop invariant**. Naming states `EVEN` and `ODD` does not by itself prove anything; one must prove that transitions preserve those meanings.

## 4. Designing a Pattern-Recognizing Machine: "String Contains 101"

In a data stream reader, sometimes we only care whether **a substring pattern has been seen**. For example: checking whether `101` appears anywhere inside a binary string.

We can build a four-state DFA:

- `S0`: `101` not found yet, and the suffix read so far matches no non-empty prefix of `101`.
- `S1`: not found yet, longest suffix matching a prefix is `1`.
- `S2`: not found yet, longest suffix matching a prefix is `10`.
- `FOUND`: `101` has been found; accepting state, reading anything further keeps it here.

Transition table:

| State | Read `0` | Read `1` | Accept? |
| --- | --- | --- | --- |
| `S0` | `S0` | `S1` | No |
| `S1` | `S2` | `S1` | No |
| `S2` | `S0` | `FOUND` | No |
| `FOUND` | `FOUND` | `FOUND` | Yes |

Why does reading another `1` from `S1` stay in `S1`? Because the string just read ends in `11`, whose **longest suffix** that is also a prefix of the pattern `101` is still `1`. The transition table must remember **future matching potential**, even when prefixes and suffixes of the pattern overlap.

~~~python
CONTAINS_101 = {
    "S0": {"0": "S0", "1": "S1"},
    "S1": {"0": "S2", "1": "S1"},
    "S2": {"0": "S0", "1": "FOUND"},
    "FOUND": {"0": "FOUND", "1": "FOUND"},
}


def contains_101(bits: str) -> bool:
    state = "S0"
    for char in bits:
        if char not in ("0", "1"):
            raise ValueError("String must consist only of bits 0 and 1")
        state = CONTAINS_101[state][char]
    return state == "FOUND"


assert contains_101("101") is True
assert contains_101("11011") is True
assert contains_101("1010") is True
assert contains_101("111000") is False
assert contains_101("") is False
~~~

The number of states depends on the **pattern to recognize**, yet once the pattern is fixed, the machine still uses a fixed amount of state memory when reading arbitrarily long inputs.

### 4.1. Practicing State Selection from a Question

Instead of immediately enumerating every character seen, ask yourself:

> "When can two input histories be merged into one state?"

They can share a state if **every possible continuation** leads to the same acceptance or rejection outcome. For finding pattern `101`, we do not need the full history; only the suffix capable of continuing to match the pattern and a "found" flag.

This idea is also the basis for **DFA minimization**: merging states that cannot be distinguished by any additional symbol sequence.

## 5. State Machines in Protocols and Workflows

Beyond recognizing strings, state machines are design tools for **protocols**, **UI**, and **application logic**. Consider a simple login session:

~~~text
LOGGED_OUT --login_success--> LOGGED_IN
LOGGED_OUT --login_failure--> LOGGED_OUT
LOGGED_IN  --logout---------> LOGGED_OUT
LOGGED_IN  --session_expired-> LOGGED_OUT
~~~

The current state determines which events are accepted and which operations are permitted. For instance, a `view_private_content` request in `LOGGED_OUT` must be denied under authorization rules, whereas in `LOGGED_IN` it can proceed to actual permission checks.

### 5.1. Transition Tables Help Check Completeness

| State | Event | Next state | Illustrated behavior |
| --- | --- | --- | --- |
| Logged out | Login succeeded | Logged in | Establish session per policy. |
| Logged out | Login failed | Logged out | Report appropriate error, grant no access. |
| Logged in | Logout | Logged out | Invalidate session. |
| Logged in | Session expired | Logged out | Require re-authentication. |
| Logged out | Access private content | Logged out | Deny access. |

In real applications, authentication and authorization must be **verified server-side** based on trusted data. A UI state variable in the browser only supports display; it is not enough to prove the user is genuinely authorized.

### 5.2. Language-Recognizing DFAs vs. Action-Producing FSMs Are Not Identical

A standard DFA reads a string and decides **accept/reject**. FSM models used in software may attach **actions and outputs** to states or transitions:

- **Moore machine:** output is attached to the current state.
- **Mealy machine:** output is attached to the pair (current state, input).

For example, the `LOGGED_OUT` state might display a "Log in" button (Moore-style output), whereas the `login_failure` event emits an error message upon transitioning (Mealy-style output).

One should not assume these variants follow the exact same rule set as language-recognizing DFAs; they share **finite states**, yet their output purposes and modeling differ.

### 5.3. Timing Events and Data Outside the Basic DFA Model

The `session_expired` event may come from a **timer** or session management system. A DFA only sees events already converted into input symbols; it **does not measure continuous real time itself**. Protocol models with precise clocks may need **timed automata** or external timing components.

Similarly, `LOGGED_IN` cannot itself store every user ID, token, login history, and permission configuration. Those data live in **other memory or storage**. The FSM describes the **control phase**, while the actual application state can be much larger.

## 6. Nondeterministic Finite Automata (NFA) and Their Relation to DFAs

A **nondeterministic finite automaton** (NFA) allows **multiple** next states or **none** for a given state and symbol. In variants with empty \(\varepsilon\)-transitions, the machine can also change states without consuming an input symbol.

For an NFA without \(\varepsilon\)-transitions, the transition function typically has the form:

\[
\delta:Q\times\Sigma\to\mathcal P(Q),
\]

where \(\mathcal P(Q)\) is the power set of all subsets of \(Q\).

A string is accepted by an NFA if **there exists at least one valid run** from the start state to an accepting state after reading the entire string. "Nondeterministic" here is a **mathematical model for multiple possibilities**, not a claim that a real computer randomly picks a branch and hopes it works.

### 6.1. Example NFA Accepting Strings Ending in 01

Choose \(\Sigma=\{0,1\}\), three states `q0`, `q1`, `q2`:

| State | Read `0` | Read `1` |
| --- | --- | --- |
| `q0` | {`q0`, `q1`} | {`q0`} |
| `q1` | ∅ | {`q2`} |
| `q2` | ∅ | ∅ |

The start state is `q0`, and the accepting state is `q2`. When at `q0` and seeing `0`, the NFA can either **keep waiting** or **guess that this `0` starts the final two characters `01`**. If the next character is `1` and the string ends, the path via `q1→q2` accepts.

Example: `1101` is accepted; `1010` is rejected. Only a run completing right when **all input has been consumed** counts as acceptance.

### 6.2. Is an NFA "More Powerful" Than a DFA?

In terms of **which sets of strings can be recognized**, NFAs and DFAs **have the same expressive power**: both recognize exactly the **regular languages**.

An NFA with \(m\) states can be converted into a DFA by treating **each set of currently active NFA states** as a single DFA state. This method is called **subset construction**.

The number of potential subsets can reach \(2^m\), so an equivalent DFA may need far more states. This creates a trade-off between **compact machine representation** and **state-table size at deployment**.

## 7. Regular Languages and Regular Expressions

The sets of strings recognized by DFAs/NFAs are called **regular languages**. They can also be described by **formal regular expressions** using three basic operations:

- **Union:** strings belonging to either of two languages.
- **Concatenation:** joining a string from the first language with a string from the second.
- **Kleene star:** repeating a string pattern from the language 0 or more times.

Examples over the alphabet \(\{0,1\}\):

| Target | A descriptive expression | Can a DFA be built? |
| --- | --- | --- |
| All binary strings | `(0|1)*` | Yes |
| Strings ending in `01` | `(0|1)*01` | Yes |
| Strings containing `101` | `(0|1)*101(0|1)*` | Yes |
| Strings with an even number of `1`s | Has a regular expression, or a two-state DFA is clearer | Yes |

**Note on practical tools:** "regex" libraries in programming languages may include features beyond classical regular expressions. For example, **backreferences** in some engines require repeating an exact previously captured substring, which exceeds a DFA's capability for arbitrary lengths. Hence, one cannot conclude from "a regex engine can do it" that a pure DFA can do it too.

### 7.1. When Is a State Machine a Good Choice?

FSMs are especially suitable when the condition to check depends only on **finitely many types of history**, such as:

- Detecting a fixed character pattern or set of keywords.
- Checking leading characters, trailing characters, or escape states of a text segment.
- Tracking event counts **modulo** a fixed integer.
- Validating the operation sequence of a protocol with fixed phases.
- Recognizing certain programming language tokens (*lexical analysis*).

Being able to recognize **tokens** does not mean the full syntax of every programming language is regular. Arbitrarily nested bracket structures usually require a model with stack-shaped memory.

## 8. Finite Memory: Quantifiable Limits

If a DFA has \(|Q|=S\) states, encoding a state requires at least:

\[
b=\lceil\log_2 S\rceil
\]

bits to distinguish the states (for \(S\ge1\)). For instance, a two-state machine requires 1 bit information-theoretically; an 8-state machine requires 3 bits. This is the **theoretical minimum number of bits to encode state identity**, not the total RAM a program uses to run the machine.

Because \(S\) is fixed when designing the machine, the amount of information the machine stores about **input history** is always bounded by a constant. Whether it has read one character or a million characters, the machine can distinguish at most \(S\) "kinds of past."

### 8.1. Modular Counting: Achievable with Finite Memory

To check whether the number of `1` characters read is divisible by 3, we use three states:

\[
Q=\{R_0,R_1,R_2\},
\]

where \(R_r\) means the count of `1`s has remainder \(r\) when divided by 3.

- Read `0`: stay in \(R_r\).
- Read `1`: transition \(R_r\to R_{(r+1)\bmod3}\).
- Accept if ending at \(R_0\).

We do not need to know whether the actual count of `1`s is 3, 300, or 3,000,003: if the requirement is simply **divisible by 3**, all three cases are equivalent with respect to information that must be kept.

In general, to track a count modulo \(m\), a machine can use \(m\) states and needs around \(\lceil\log_2m\rceil\) bits of state. However, if \(m\) is **not fixed** and is instead an input parameter that can grow, designing "a fixed DFA with \(m\) states" is no longer a single machine independent of the input.

### 8.2. Unbounded Exact Counting: Impossible with a Fixed DFA

Conversely, wanting to know **exactly how many** `1` characters have been seen with no upper bound cannot be distinguished across all counts \(0,1,2,\ldots\) by a fixed finite state set.

When checking only a **fixed threshold** such as "have at least 5 `1` characters been seen?", states corresponding to 0, 1, 2, 3, 4, and "5 or more" can be used. The problem differs because we **no longer need to remember extra information once past the threshold**.

## 9. A Language No DFA Can Recognize: \(0^n1^n\)

Consider the language:

\[
L=\{0^n1^n\mid n\ge0\}.
\]

It consists of strings with **\(n\) consecutive `0` characters followed by exactly \(n\) `1` characters**, such as the empty string, `01`, `0011`, `000111`. Strings `00111` and `0101` are not in the language.

The machine must remember **the exact number of `0`s seen** in order to verify later that the count of `1`s matches it. With arbitrarily large \(n\), the number of cases to distinguish grows without bound.

### 9.1. Proof via the Pigeonhole Principle

Suppose there exists a DFA \(M\) with exactly \(S\) states recognizing \(L\). Consider the \(S+1\) prefixes:

\[
\varepsilon,\ 0,\ 00,\ \ldots,\ 0^S.
\]

Because there are \(S+1\) prefixes yet only \(S\) states, there must exist two indices \(i,j\) with \(0\le i<j\le S\) such that the machine lands in **the same state** after reading \(0^i\) and \(0^j\):

\[
\delta^*(q_0,0^i)=\delta^*(q_0,0^j).
\]

Now append **the same suffix** \(1^i\) to both prefixes.

- \(0^i1^i\in L\), so the DFA must **accept** this string.
- \(0^j1^i\notin L\), because \(j>i\), so the DFA must **reject** this string.

Yet both prefixes led the machine to the **same state**; reading the same suffix \(1^i\) from the same state forces the machine through identical subsequent states and yields **the same outcome**. This is a contradiction.

Thus, **no finite DFA accurately recognizes \(L\) for all \(n\ge0\)**.

The key point is: two histories \(0^i\) and \(0^j\) **cannot be merged into a single state**, because there exists a suffix distinguishing them. As \(i\) ranges over infinitely many values, there are infinitely many classes of histories to distinguish.

### 9.2. What Changes If There Is a Bound?

If the specification allows only \(0\le n\le K\), for a fixed \(K\), the corresponding language is **finite** and can be recognized by a DFA with enough states. The machine can count `0`s up to \(K\), then count `1`s and check for a match.

Therefore, the conclusion "a DFA cannot recognize \(0^n1^n\)" is tied to **unbounded length**. With a fixed business or engineering limit, an FSM can be constructed, though the number of states may become large and awkward.

## 10. What Kind of Memory Must Be Added to Handle Nesting?

Another example is validating balanced bracket strings:

~~~text
()          valid
(())        valid
()()        valid
(()         invalid
())(        invalid
~~~

With **one bracket type** and unbounded depth, we need to remember the count of unclosed `(`. When reading `(`, increment a counter; when reading `)`, decrement it, never letting the counter go negative; at the end of the string it must equal 0. Because depth can be arbitrarily large, the counter may require bits growing with depth.

With **multiple bracket types** such as `()`, `[]`, `{}`, remembering only the count is insufficient: we must know **the most recently opened unclosed bracket type**, then the next one, etc. The appropriate structure is a **stack**.

### 10.1. Pushdown Automaton (PDA)

A **pushdown automaton** (PDA) adds a **stack** to a finite control unit. A PDA can:

- **Push:** place a symbol onto the top of the stack.
- **Pop:** remove the symbol from the top of the stack.
- Inspect the top of the stack to decide a transition step.

For \(0^n1^n\), a PDA can push a marker onto the stack for each `0`, then pop one marker for each `1`, reject if a `0` appears after entering the `1` phase or if no marker remains to pop, and accept if input finishes while the stack returns to its bottom marker. Stack memory grows with \(n\), so the model is **no longer restricted to a fixed finite set of control states alone**.

### 10.2. Bracket Checking Example in Python

~~~python
PAIRS = {")": "(", "]": "[", "}": "{"}
OPENERS = set(PAIRS.values())


def balanced_brackets(text: str) -> bool:
    stack = []
    for char in text:
        if char in OPENERS:
            stack.append(char)
        elif char in PAIRS:
            if not stack or stack[-1] != PAIRS[char]:
                return False
            stack.pop()
        else:
            raise ValueError("Only bracket characters are accepted")
    return not stack


assert balanced_brackets("({[]})") is True
assert balanced_brackets("([)]") is False
assert balanced_brackets("(()") is False
assert balanced_brackets("") is True
~~~

With \(n\) input characters, the algorithm makes a single pass so time is \(O(n)\); the stack can hold up to \(O(n)\) characters in the worst case. If a system caps maximum bracket depth at \(D\), it can **check and reject inputs exceeding the limit**. That is a different specification and memory-design decision from the unbounded nesting problem.

### 10.3. Expressive Power Ladder of Models

| Model | Abstract memory | Example capabilities | Notable limits |
| --- | --- | --- | --- |
| DFA/NFA | Finite state set | Fixed pattern matching, parity, fixed-phase protocols | Cannot remember unbounded exact counts. |
| PDA | Finite states + arbitrarily long stack | Nested brackets, context-free languages | One stack is insufficient to recognize every algorithmically decidable language. |
| Turing machine (theoretical model) | Arbitrarily extendable work tape | Modeling general computation algorithms | Not every problem is decidable, even with unbounded ideal resources. |

The machines above are **mathematical models**, not claims that real hardware has infinite memory. A real computer has only finite memory at any moment, yet memory-expanding models are useful for analyzing an algorithm's behavior **across all input sizes**.

## 11. State Minimization and State Explosion

A machine with fewer states is usually **easier to understand, easier to test, and uses less control information**. However, too few states can cause genuinely distinct histories to be merged improperly.

### 11.1. When Are Two States Equivalent?

In a DFA, two states \(p,q\) are considered **indistinguishable with respect to acceptance** if for **every** suffix string \(w\):

\[
\delta^*(p,w)\in F\iff\delta^*(q,w)\in F.
\]

Then they can be merged without changing the recognized language. If there exists **at least one** suffix making one state accept and the other reject, the two states **must not be merged**.

This condition is central to state equivalence theory and **DFA minimization**. It also explains the proof in Section 9: the prefixes \(0^i\) can be distinguished by suitable suffixes, so they cannot be represented by finitely many states.

### 11.2. Combining Multiple Independent Features

Suppose a service tracks:

- 4 request processing phases;
- 3 payment statuses;
- 2 notification sent/unsent states.

If **all combinations** are modeled, there are up to:

\[
4\times3\times2=24
\]

combined states. Adding one 2-valued flag can double potential combinations to 48. Not every combination is necessarily **reachable**, yet the number of combinations grows rapidly.

This phenomenon is called **state explosion**. It appears in protocol analysis, model checking, and modeling systems with many concurrent components.

Ways to reduce complexity include:

- Removing unreachable states and merging equivalent states when valid.
- Splitting independent aspects into small FSMs with clear communication.
- Retaining only events or data that affect decisions at the level under study.
- Using hierarchical state models or extended-variable models where appropriate.

An **extended state machine** may add data variables such as `retry_count` or `user_id` to the control phase set. If those variables have infinite value domains in the mathematical model, **the whole system state is no longer a pure finite FSM**. Naming something a "state machine" in code does not remove the theoretical limits of a DFA.

## 12. Memory, Time, and Implementation Trade-Offs

### 12.1. Cost per Character Processed

With a fixed DFA and a transition table accessible in constant time:

\[
T(n)=O(n)
\]

when reading \(n\) characters. The machine performs one transition per character; there is no mechanism to "read the whole string in one step."

**Auxiliary memory complexity relative to string length** is \(O(1)\) for the state variable. However, a DFA transition table with \(|Q|\) states and \(|\Sigma|\) symbols may take about \(O(|Q||\Sigma|)\) cells when stored densely, before pointer representation and memory optimizations.

If the DFA is fixed, \(|Q|\) and \(|\Sigma|\) are constants with respect to \(n\). If the **search pattern or machine is part of the problem input**, one must also analyze the size of the machine itself rather than assuming it is constant.

### 12.2. NFAs and Simulation Strategies

An NFA can be simulated by maintaining the **set of currently reachable states** after each symbol. This differs from a DFA, which keeps only a single state. Because the number of NFA states is finite, the current active set also lies within a finite domain; there is still no need to store unbounded input history.

Simulation cost depends on how state sets are stored, the number of transition edges, and handling \(\varepsilon\)-closure. One can convert an NFA to a DFA before running, at the trade-off of risking exponential blowup in the number of DFA states relative to the NFA size.

In real regex libraries, some engines use **backtracking** and can experience huge runtimes on certain patterns/inputs. That is a characteristic of the **implementation strategy**; one should not conclude that every algorithm recognizing a regular language must be that slow.

### 12.3. When Is \(O(1)\) Memory Truly Enough?

To read a theoretically infinite stream of data and report only **the parity of `1` bits**, an FSM with fixed state memory suffices. But if you want to:

- **Store the entire input** for replay;
- **Output a list of all positions** where a pattern occurred;
- **Count exactly** an unbounded number of events;
- **Check every identifier ever seen** to disallow duplicates;

then the requirement itself demands memory or output growing with the data. One must not label an entire application \(O(1)\) simply because one checking component is expressed as a finite-state machine.

## 13. Connections to Operating Systems, Networks, and Databases

### 13.1. Network Protocols

A connection may pass through phases such as **unestablished**, **establishing**, **established**, **closing**. Drawing an FSM diagram helps detect:

- Messages arriving in the wrong phase.
- Transitions missing handling rules.
- Paths without a terminal state.
- Duplicate actions when the network retransmits messages.

However, a real protocol also has **packet sequence numbers**, buffers, timers, retry counters, session keys, and many data values. These can be stored outside the control state. A finite FSM describes the **coordination skeleton**; the entire network process may need extra memory depending on data volume.

### 13.2. Session State and Managing Multiple Connections

A session might have just a few states like `NEW`, `AUTHENTICATED`, `EXPIRED`. If a server handles tens of thousands of concurrent sessions, it must **store separate state for each session**. The number of states **per session** is fixed, yet total memory can grow with the **number of active sessions**.

This is a classic example showing that a finite model at the **single-object** level does not imply a multi-object system has fixed total memory.

### 13.3. Database Transactions

A transaction can be described by phases `ACTIVE`, `COMMITTED`, `ABORTED`. This model helps constrain allowed transitions—for example, a finished transaction cannot continue writing data under the same context.

Yet an FSM does not by itself solve **concurrency**: two requests simultaneously booking the last seat in a class can still cause an error if relying solely on an application state variable. Protecting data invariants requires transactions, unique constraints, atomic updates, and coordination mechanisms suited to the chosen database.

### 13.4. Language and Data Parsers

**Lexical analysis** (*lexing*) is often well suited to finite automata: recognizing identifier tokens, numbers, keywords, or certain string patterns. **Syntactic analysis** (*parsing*) with nested structures like brackets, blocks, and expressions may require a **stack** or algorithms for stronger grammars.

When processing JSON or source code with unbounded nesting depth, merely recognizing bracket characters with a DFA is **not enough** to check all properly ordered bracket pairs and valid structures.

## 14. Testing a State Machine

For practical FSMs, testing only a few "happy path" flows is not enough. We must test **states, events, transitions, boundary data, and error conditions**.

| Testing goal | Example |
| --- | --- |
| Start state | Is the empty string accepted per the specification? |
| Each state/symbol pair | `E` + `1` must go to `O`; `O` + `1` must go to `E`. |
| Short and boundary strings | `""`, `"0"`, `"1"`, `"01"`. |
| Long strings | One million bits still yields the right answer without control memory growing with length. |
| Out-of-alphabet input | Character `2` or whitespace is rejected or handled by a clear policy. |
| Invalid event in a phase | How is logging out when already logged out handled? |
| Unreachable states | Are there states drawn that no path ever reaches? |
| Final-state transitions | After `FOUND` is reached, does reading more characters still accept? |

### 14.1. Property-Based Testing Instead of Only Listing Examples

For the even-`1`s machine, a true property is:

> Appending exactly one `1` character to the end of any valid binary string must flip the acceptance result.

~~~python
for bits in ("", "0", "1", "101", "001100"):
    assert has_even_ones(bits + "1") != has_even_ones(bits)
    assert has_even_ones(bits + "0") == has_even_ones(bits)
~~~

This is **property testing** on a few representative samples; the induction proof in Section 3 explains why the property holds for **every** valid string. Empirical tests remain useful for catching transition-table bugs, but do not replace a mathematical proof of the model.

### 14.2. Model Verification Differs from Product Testing

In a real login system, the transition table can be right while the product is still broken if tokens can be forged, expiration clocks have bugs, or permissions are not checked server-side. One must distinguish:

- **Does the FSM model match the specification?**
- **Does the program code faithfully implement the model?**
- **Does the entire system protect business requirements under real faults and load?**

Each question has a different verification scope.

## 15. Practice Exercises with Guided Solutions

### Exercise 1 — Build a DFA for Count of `1`s Divisible by 3

**Prompt:** Read a binary string and accept when the number of `1` characters is divisible by 3. How many states are needed, and what are the start and accepting states?

**Solution hint:** use three states \(R_0,R_1,R_2\) representing remainders 0, 1, 2. Start at \(R_0\), accept at \(R_0\). On `0` stay put; on `1` increment the remainder index modulo 3. String `111` accepts, `11` is rejected.

### Exercise 2 — Empty String Behavior

**Prompt:** Why does the "even `1`s" checker accept the empty string, whereas the "contains `101`" checker does not?

**Solution hint:** in the first machine, the count of `1` characters in the empty string is 0, which is even; the start state is also in the accepting set. In the second machine, the pattern has not been found when no characters have been read; start state `S0` is not in the accepting set.

### Exercise 3 — Input Longer Than Number of States

**Prompt:** Can a three-state DFA read a string one million characters long?

**Solution hint:** yes. The machine can revisit states many times. The limit is on the **number of kinds of historical information** it distinguishes, not the number of characters it is allowed to read. A real implementation is still limited by time, data sources, and hardware resources.

### Exercise 4 — Distinguishing Two Histories

**Prompt:** In the language \(L=\{0^n1^n:n\ge0\}\), can two prefixes `00` and `000` share the same state in a DFA that accurately recognizes \(L\)?

**Solution hint:** no. Append the same suffix `11`: `0011` belongs to \(L\), while `00011` does not belong to \(L\). The same state cannot react differently to the same suffix, so the two histories must be kept distinct.

### Exercise 5 — Bounding Bracket Depth

**Prompt:** If strings consist of only one bracket type `()` and maximum depth is 3, does the problem still require memory growing unboundedly with input?

**Solution hint:** no. We can track the count of unclosed opening brackets using 4 states for depths 0, 1, 2, 3 and an error state to reject negative counts or depths exceeding 3. Accept at end if at depth 0. Even with multiple bracket types and bounded depth, it can still be encoded as a finite FSM, though the potential number of states can grow quickly.

### Exercise 6 — Calculating State Bits

**Prompt:** An FSM has 10 control states. What is the minimum number of bits needed to encode state identity? Does that mean the whole application uses only that many bits?

**Solution hint:** \(\lceil\log_2 10\rceil=4\) bits because 3 bits only give 8 codes. This is a lower bound for the **state code**, excluding the transition table, program code, user objects, buffers, or stored data.

### Exercise 7 — Choosing a Model for Each Problem

**Prompt:** Classify the problems: (a) checking whether a string ends in `01`, (b) checking unbounded multi-type nested brackets, (c) looking up a course code in a finite fixed table of codes, (d) remembering every user ID ever seen so duplicate IDs are rejected over an unbounded domain.

**Solution hint:** (a) DFA suffices; (b) PDA/stack fits; (c) theoretically a DFA could be used if the code table is finite and fixed, though software normally uses a lookup table/database; (d) requires a storage structure capable of growing with the number of distinct IDs, and cannot be a pure fixed DFA for inputs of arbitrary length.

### Exercise 8 — Distinguishing NFA and DFA

**Prompt:** Does a three-state NFA recognizing strings ending in `01` mean a DFA cannot recognize this kind of string?

**Solution hint:** no. NFAs and DFAs have the same power to recognize regular languages. An NFA can be converted to a DFA via subset construction; a direct DFA can also remember enough information about the last few characters to check a fixed suffix.

### Exercise 9 — Modeling Login Sessions

**Prompt:** An application has `LOGGED_OUT` and `LOGGED_IN`. Why is storing those two states in the browser insufficient to protect private data?

**Solution hint:** a state variable in the browser can be modified and does not prove a valid session. The server must validate the token/session and check permissions on every protected operation, as well as handle expiration, logout, revocation, and network errors per specification.

## 16. Reusable Mindset Framework When Designing State Machines

~~~text
1. What does the problem actually need to decide or emit?
2. What is the input alphabet / event set?
3. What information from the past affects the future?
4. Into HOW MANY finite classes can history be grouped?
5. What are the start state and accepting states?
6. Does every (state, input) pair have a valid transition?
7. Which invariant should be checked at each step?
8. Do we need to remember unbounded counts, lists, depth, or identifiers?
9. If needed, how should we pick a stack, hash table, DB, or another model?
10. Measure cost: state count, time, memory, errors, and concurrency.
~~~

A **DFA** processes symbol by symbol using one of finitely many states, recognizes exactly the **regular languages**, and can often run with fixed control memory. An **NFA** is another description of the same language class, often more compact yet requiring conversion or branch simulation. When a problem requires remembering an **unbounded** amount of information such as nesting depth or distinct objects, finite models no longer suffice; expandable memory such as stacks, counters, sets, or other storage mechanisms is needed.

The greatest value of finite-state machines lies in **separating the finitely modelable control logic from the data that must be retained**. Thanks to this, we can prove transition rules logically, implement them with simple algorithms, evaluate memory resources, and apply the appropriate model in parsers, network protocols, operating systems, transactions, and real-world applications.
