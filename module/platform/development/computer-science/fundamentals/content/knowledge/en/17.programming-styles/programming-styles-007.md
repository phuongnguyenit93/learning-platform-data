# Logic Programming and Reasoning from Relations and Rules

> **Chapter:** Programming Styles  
> **Module:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting to how programs operate on operating systems, networks, databases, and real-world problems.

Imagine you have a database of family relationships. You know **Lan is the parent of Minh**, and **Minh is the parent of An**, yet you never directly stored a row "Lan is the grandparent of An." When you need to query grandparent–grandchild relationships, what do you do? One way is writing loops to find each pair of parent records and join them. Another way is describing a **rule**:

> If X is a parent of Y, and Y is a parent of Z, then X is a grandparent of Z.

From known **facts** and that **rule**, the computer can deduce relationships that were not stored directly. This is the central idea of **logic programming**: instead of only describing sequentially *which step to run first*, we describe **which relationships hold** and ask the inference engine to **find solutions satisfying those relationships**.

Languages like **Prolog** and **Datalog** realize this idea in different ways. Do not confuse logic programming with a promise that computers can deduce all truths: a system can only reason according to the **facts, rules, mechanisms, and assumptions** provided. Rule evaluation order, recursion, and data volume still affect termination and performance.

After this lesson, you will be able to:

1. Distinguish **facts**, **rules**, **queries**, predicates, and relations.
2. Read, write, and interpret simple Prolog statements using the standard syntax of the lesson's examples.
3. Explain **variables, terms, unification**, substitutions, and equality bindings.
4. Trace how a program finds solutions from **multiple goals combined with AND** and **OR choices**.
5. Trace **backward chaining, search, and backtracking** over family relationships.
6. Write recursive rules for **ancestors, paths, and transitivity** and understand conditions required for termination.
7. Compare **forward chaining and backward chaining**, along with core differences between Prolog and Datalog.
8. Distinguish **not provable** from **proven false**, especially when using *negation as failure*.
9. Recognize the role of logic rules in **data querying, access control, course prerequisites, rule systems, and graphs**.
10. Evaluate limits regarding **complexity, correctness, missing data, safety, and explainability of solutions**.

## 1. Logic Programming Views a Problem as a Set of Relations

In **imperative programming**, we typically describe **a sequence of state changes**:

~~~python
parent = [("lan", "minh"), ("minh", "an")]
answer = []

for ancestor, middle in parent:
    for p, descendant in parent:
        if middle == p:
            answer.append((ancestor, descendant))

assert ("lan", "an") in answer
~~~

This joins two parent steps via loops. It depends on the programmer choosing the **traversal strategy**, storage representation, and output destination.

In logic programming, we can write **relations and rules for deriving new relations**:

~~~prolog
parent(lan, minh).
parent(minh, an).

grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).
~~~

A query:

~~~prolog
?- grandparent(lan, an).
true.
~~~

or:

~~~prolog
?- grandparent(X, an).
X = lan.
~~~

In the Prolog code, **the two `parent` lines are facts**, while `grandparent` is an **inference rule**. The engine was never given a `grandparent(lan,an)` record upfront; it finds it by satisfying **two parent goals**.

### 1.1. The Two Styles Do Not Negate Each Other

Logic programming does not mean imperative programs are wrong or incapable of expressing relations. A Python program can deduce relations by searching and joining data; a Prolog program still uses **execution algorithms, memory, a stack, and search order** underneath.

The difference is the **interface for expressing the problem**:

| Perspective | Question the programmer answers | Example |
|---|---|---|
| Imperative | What steps must manipulate the data? | Nested loops comparing join keys |
| Functional | How are inputs transformed into outputs? | `grandparents(parent_pairs)` returning a set of pairs |
| Logic | Which relations hold, and what conditions make another relation hold? | `grandparent(X,Z) :- parent(X,Y), parent(Y,Z)` |

In real systems, all three can be combined: data fetched from a DB, logic rules inferring results, and an imperative application layer handling HTTP, authentication, and logging.

### 1.2. Describe What Holds and Seek a Proof

A logic program consists of a **knowledge base** (KB) and a query-solving engine. The knowledge base holds facts, rules, and sometimes constraints. Queries ask:

- **Does a solution exist?** `grandparent(lan,an)`.
- **Find unknown values.** `grandparent(X,an)`.
- **Enumerate multiple solutions.** `grandparent(lan,Z)`.
- **Combine conditions.** Find X who is both a parent and has a female child.

Exact semantics depend on the system. In the Prolog sections, examples use **definite Horn clauses** and standard Prolog search; in the Datalog sections, we use **set semantics and fixed points** over finite domains.

## 2. From Predicates to Relations: Understanding What Is Asserted

A **predicate** represents a property or relation. For example:

~~~prolog
student(an).
parent(lan, minh).
enrolled(an, algorithms).
~~~

These predicates respectively have:

- `student/1`: one argument, representing the property "is a student."
- `parent/2`: two arguments, representing the relation "is a parent of."
- `enrolled/2`: two arguments, representing the relation "is enrolled in course."

The **`name/arity`** notation in Prolog distinguishes predicates by **name** and **number of arguments**. For example, `parent/2` and `parent/3` are distinct predicate identifiers, not merely two ways to write the same relation.

### 2.1. Argument Order Is Part of Meaning

With the convention:

~~~prolog
parent(Parent, Child).
~~~

the fact:

~~~prolog
parent(lan, minh).
~~~

means **Lan is the parent of Minh**, not Minh is the parent of Lan. Swapping arguments changes meaning.

| Expression | Reading |
|---|---|
| `parent(lan,minh)` | Lan is parent of Minh |
| `parent(minh,lan)` | Minh is parent of Lan |
| `parent(X,minh)` | Find X who is parent of Minh |
| `parent(lan,Y)` | Find Y who is child of Lan |
| `parent(X,Y)` | Find all parent–child pairs |

To work accurately, authors must **define argument roles** and use them consistently across all rules. Renaming predicates or adding one-line comments often prevents misreading relations.

### 2.2. Relations as Sets of Tuples

Mathematically, `parent/2` can be viewed as **a set of ordered pairs**:

\[
Parent=\{(lan,minh),(lan,mai),(minh,an)\}.
\]

When querying `parent(lan,X)`, we look for values X such that:

\[
(lan,X)\in Parent.
\]

This bridges logic programming with **relational mathematics, predicate logic, and relational databases**. However, standard Prolog can output the **same solution multiple times** if multiple proof paths exist; modeling a relation purely as a **set** does not reflect solution multiplicity generated during backtracking.

## 3. Three Basic Building Blocks: Fact, Rule, and Query

We use the following knowledge base as a running example. Person names are written as **lowercase atoms**, purely illustrative and unrelated to real personal data:

~~~prolog
% Facts:
parent(son, lan).
parent(lan, minh).
parent(lan, mai).
parent(minh, an).
parent(mai, binh).

female(lan).
female(mai).
male(son).
male(minh).
male(an).
male(binh).

% Rules:
child(Child, Parent) :-
    parent(Parent, Child).

grandparent(Grandparent, Grandchild) :-
    parent(Grandparent, Middle),
    parent(Middle, Grandchild).

sibling(A, B) :-
    parent(P, A),
    parent(P, B),
    dif(A, B).
~~~

Examples use syntax compatible with **SWI-Prolog** and Prolog systems supporting `dif/2`. No interpreter was executed while authoring this text; query results shown below are **expected inference outputs** from the given clauses.

### 3.1. Fact — An Asserted Statement

~~~prolog
parent(lan, minh).
~~~

This asserts a **concrete** relation with no variables and ends with a period `.`. We call it a **fact**. In introductory models, a fact is taken as true by the knowledge base; this does not guarantee whoever entered the fact verified real-world truth.

### 3.2. Rule — An Inference Rule

~~~prolog
grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).
~~~

We read **`:-`** as "is true if." The left side is the **head**, and the right side is the **body**. This rule reads:

> For all X, Y, Z, if X is a parent of Y and Y is a parent of Z, then X is a grandparent of Z.

The body has **two goals**, separated by a comma meaning **conjunction** (AND): both must be satisfied by **compatible variable substitutions**.

### 3.3. Query — A Question Sent to the Inference Engine

~~~prolog
?- parent(lan, minh).
true.
~~~

`?-` marks a **query** in an interactive Prolog prompt, not a fact in a file. Queries can use variables:

~~~prolog
?- parent(lan, X).
X = minh ;
X = mai.
~~~

Typing `;` in an interactive session **requests the next solution**. Exact output formatting, prompts, and terminators depend on the Prolog environment. The sequence above assumes the fact ordering in the example.

### 3.4. Multiple Rules for the Same Predicate

~~~prolog
ancestor(A, D) :-
    parent(A, D).

ancestor(A, D) :-
    parent(A, M),
    ancestor(M, D).
~~~

These are **two ways to prove `ancestor(A,D)`**:

1. A is a direct parent of D.
2. A is a parent of some M, and M is an ancestor of D.

Multiple clauses sharing the head `ancestor/2` act as **alternatives** (disjunction, OR) in Horn clause semantics: to prove an ancestor relation, finding **one** successful proof suffices.

## 4. Prolog Syntax: Atoms, Variables, Numbers, and Terms

Logic programming has concrete syntax. For standard Prolog:

| Component | Example | Meaning |
|---|---|---|
| **Atom** | `lan`, `minh`, `algorithms` | Concrete symbol, usually starts with lowercase |
| **Variable** | `X`, `Parent`, `_Tmp` | Unknown quantity, name starts with uppercase or `_` |
| **Anonymous variable** | `_` | A fresh variable whose value need not be tracked across occurrences |
| **Number** | `3`, `42` | Numeric term per system semantics |
| **Compound term** | `person(lan,30)` | Functor name and arguments |
| **List** | `[a,b,c]` | Prolog list syntax |
| **Clause** | `parent(lan,minh).` | Fact or rule ending with a period |

**Case sensitivity matters**:

~~~prolog
parent(lan, minh).   % lan and minh are two atoms
parent(Lan, Minh).   % Lan and Minh are two variables
~~~

The second line in a query **does not ask specifically about Lan and Minh**, instead matching every pair satisfying `parent/2`. In Prolog, capitalizing a name can completely alter program meaning.

### 4.1. Same Variable vs. Different Variables

~~~prolog
parent(X, X).
~~~

Both positions use the **same variable X**, asking for someone who is both parent and child **of themselves**. With the facts in Section 3, there is no solution.

Meanwhile:

~~~prolog
parent(X, Y).
~~~

X and Y are two distinct variables that can match different atoms when solving.

### 4.2. Anonymous Variable `_`

~~~prolog
has_child(Person) :-
    parent(Person, _).
~~~

We only care that `Person` has **at least one** child; the child's identity is not needed later. Each occurrence of `_` is a **fresh anonymous variable**, not shared with any other `_`:

~~~prolog
some_pair :-
    parent(_, _).
~~~

This rule asks whether **any** parent–child pair exists, without requiring the two `_` positions to be equal.

**Note:** a named underscore variable like `_X` is a named variable; repeating it in the same clause **refers to the same variable**, unlike standalone `_`.

### 4.3. Variable Scope

Each clause has its **own variable scope**. Variable X in:

~~~prolog
ancestor(X, Z) :- parent(X, Z).
ancestor(X, Z) :- parent(X, Y), ancestor(Y, Z).
~~~

is not a shared global memory slot across both clauses. Whenever Prolog tries a fresh clause, its variables are **logically renamed** (*standardizing apart*) so they do not collide with other invocations.

### 4.4. Commas, Periods, and Semicolons

- `.`: **terminates a clause**.
- `,`: **AND** between goals.
- `;`: expresses **OR** inside Prolog goal expressions, and is also commonly used interactively to request the next solution.
- `:-`: separates the **head** and **body** of a rule.
- `?- `: marks a **query** in interactive sessions or explanatory notation.

At an introductory stage, writing **each alternative as its own clause** is usually clearer than nesting `;`, because Prolog operator precedence can cause mistakes when mixing AND/OR.

## 5. Horn Clause Logic and Rule Semantics

In predicate logic, a rule such as:

~~~prolog
grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).
~~~

can be read as the formula:

\[
\forall X,Y,Z:
\bigl(parent(X,Y)\land parent(Y,Z)\bigr)
\Rightarrow grandparent(X,Z).
\]

This is a **definite Horn clause**: one positive conclusion in the head, and a conjunction of positive conditions in the body. Programs built solely from facts and such rules possess clean logical semantics, often characterized by the **least Herbrand model** under standard assumptions.

### 5.1. Rules Are One-Way Implications

From:

\[
parent(X,Y)\land parent(Y,Z)\Rightarrow grandparent(X,Z)
\]

we **cannot** invert it into:

\[
grandparent(X,Z)\Rightarrow parent(X,Y)\land parent(Y,Z)
\]

as an independent truth without knowing Y or having matching clauses. A Horn rule is an **implication**, not automatically a bidirectional equivalence.

In a closed logic program using only the supplied clauses to derive consequences, a relation is characterized by the proofs permitted by its rules; yet one must still distinguish the **operational definition of a predicate** from **two-way logical equivalence** in a broader specification.

### 5.2. Head Variables vs. Body-Only Variables

In:

~~~prolog
grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).
~~~

X and Z are the values determined for the conclusion. Y is an **intermediate witness**: there merely needs to exist a Y satisfying both relations.

For query `grandparent(lan,an)`, Y can be chosen as **minh**. We do not return Y to the user unless the query explicitly asks for the intermediate value or the system provides proof explanations.

### 5.3. Initial Facts vs. Derived Consequences

Given:

~~~prolog
parent(lan, minh).
parent(minh, an).
~~~

the `parent` facts are **base facts**. The `grandparent` rule makes `grandparent(lan,an)` a provable **consequence**.

An engine can **compute consequences eagerly** and store them, or **derive consequences on demand** when queried. These two strategies distinguish **forward chaining** from **backward chaining**, analyzed below.

## 6. Unification: Matching Goals with Facts and Rules

In logic programming, **unification** finds a **variable substitution** making two terms **structurally identical**.

Substitution notation:

\[
\theta=\{X\mapsto lan,\ Y\mapsto minh\}.
\]

Applying \(\theta\) to `parent(X,Y)` yields `parent(lan,minh)`. If the program has the fact:

~~~prolog
parent(lan, minh).
~~~

then the goal:

~~~prolog
parent(X, Y)
~~~

unifies with that fact and produces the answer:

~~~text
X = lan
Y = minh
~~~

### 6.1. Unification Examples

| Two terms | Unifiable? | Substitution / reason |
|---|---|---|
| `parent(X,minh)`, `parent(lan,minh)` | Yes | `X=lan` |
| `f(X,2)`, `f(1,Y)` | Yes | `X=1, Y=2` |
| `f(X,X)`, `f(a,a)` | Yes | `X=a` |
| `f(X,X)`, `f(a,b)` | No if a differs from b | X must equal both a and b |
| `f(X)`, `g(X)` | No | Different functor names |
| `f(X)`, `f(X,Y)` | No | Different arities |
| `[H|T]`, `[a,b]` | Yes | `H=a, T=[b]` |

**Unification is not substring matching.** `f(a)` and `f(a,b)` do not unify despite sharing a prefix, because their **structures and arities differ**.

### 6.2. Unification Differs from One-Way Assignment

In Python:

~~~python
x = 3
~~~

is a **state-assignment statement** for variable `x`. In Prolog:

~~~prolog
?- X = 3.
X = 3.
~~~

`=/2` is a **unification goal**, not an imperative "overwrite variable" command. If X is already bound to an incompatible term, unification **fails**:

~~~prolog
?- X = 3, X = 4.
false.
~~~

X cannot be reassigned from 3 to 4 within the same proof branch.

### 6.3. Occurs Check: An Important Detail

In unification theory over **finite terms**, X cannot unify with a structure **containing X itself**, such as:

~~~prolog
X = f(X).
~~~

because expanding X would require an infinite term under standard finite-term definitions. Checking whether a variable occurs inside the term being bound to it is called the **occurs check**.

Many common Prologs **omit full occurs check by default** in standard unification and may allow **cyclic structures** (*rational trees*). Therefore, do not assume `X = f(X)` fails identically to finite-term logic in every Prolog engine.

In SWI-Prolog, `unify_with_occurs_check/2` enforces this check when needed. Introductory lessons first use **finite, acyclic terms** for clear reasoning.

## 7. From a Query to a Proof Tree

Consider the facts and rule:

~~~prolog
parent(lan, minh).
parent(lan, mai).
parent(minh, an).
parent(mai, binh).

grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).
~~~

To prove:

~~~prolog
?- grandparent(lan, an).
~~~

the engine proceeds as follows:

1. Select rule `grandparent(X,Z)`, unify **X=lan**, **Z=an**.
2. The rule body creates two subgoals: **`parent(lan,Y)`** and **`parent(Y,an)`**.
3. Find a fact satisfying `parent(lan,Y)`; try **Y=minh**.
4. With Y=minh, the next goal becomes `parent(minh,an)`.
5. A matching fact exists, so **all body goals succeed**.
6. Query `grandparent(lan,an)` is proved from the program.

Proof tree diagram:

~~~text
grandparent(lan, an)
         |
         +--- parent(lan, Y)    [Y = minh]
         |           |
         |           +--- fact parent(lan, minh)
         |
         +--- parent(Y, an)     [Y = minh]
                     |
                     +--- fact parent(minh, an)

=> Both AND branches are proved
=> grandparent(lan, an) holds under the knowledge base
~~~

### 7.1. Finding Variable Bindings Rather Than Only True/False

If we query:

~~~prolog
?- grandparent(lan, Z).
~~~

we get proof paths:

- `Y=minh` then `Z=an`.
- Backtrack, `Y=mai` then `Z=binh`.

Under the example fact order, Prolog outputs:

~~~text
Z = an ;
Z = binh.
~~~

Crucially, Z is not "pre-assigned" before the call. **Solving a query means finding variable substitutions** satisfying all conditions together.

### 7.2. Shared Variables Act as Relational Joins

In:

~~~prolog
parent(X, Y),
parent(Y, Z)
~~~

**Y is the exact same variable** in both goals. It forces the **child** of the first relation to simultaneously be the **parent** of the second. Accidentally using two distinct variables:

~~~prolog
parent(X, Y),
parent(W, Z)
~~~

leaves the two relations unjoined by a shared intermediate person; they merely require some `parent(X,Y)` and some independent `parent(W,Z)` to exist. This is a common modeling bug when writing multi-step relations.

## 8. AND, OR, Backtracking, and Search Order

Distinguish two levels of combination:

- Inside a **rule body**, `Goal1, Goal2` requires **both goals** to succeed (*AND*).
- When a predicate has **multiple clauses**, the engine can try **any one of several proof paths** (*OR*).

Example:

~~~prolog
related(A, B) :-
    parent(A, B).

related(A, B) :-
    parent(B, A).
~~~

`related/2` holds if A is parent of B **or** B is parent of A. In both cases, `related` here expresses only direct parent–child links **in either direction**, not siblings or other relatives.

### 8.1. What Is Backtracking?

**Backtracking** is how the engine tries one choice; if subsequent goals fail, it **returns to the previous choice point**, undoes variable bindings established along the failed branch, and tries another option.

Suppose:

~~~prolog
parent(lan, minh).
parent(lan, mai).
parent(minh, an).
parent(mai, binh).
~~~

and query:

~~~prolog
?- parent(lan, Y), parent(Y, binh).
~~~

Expected trace:

| Step | Choice | Remaining goal | Result |
|---|---|---|---|
| 1 | `parent(lan,Y)` tries Y=minh | `parent(minh,binh)` | Fails |
| 2 | Backtrack to `parent(lan,Y)` | Try next candidate | Undo binding Y=minh from old branch |
| 3 | Try Y=mai | `parent(mai,binh)` | Succeeds |
| 4 | No more alternatives | Done once user finishes | Solution Y=mai found |

The strength of logic style is that the **programmer states conditions** while the engine searches candidates and backtracks. That does not mean backtracking is always fast: nested choices can create a **huge search space**.

### 8.2. Goal Ordering Can Affect Cost

Two rule bodies:

~~~prolog
answer(X) :-
    large_relation(X, Y),
    restrictive_condition(Y).
~~~

and:

~~~prolog
answer(X) :-
    restrictive_condition(Y),
    large_relation(X, Y).
~~~

may share the same **solutions in an appropriate pure logic model**, yet Prolog typically executes left-to-right; one order generates many Y candidates before filtering, while the other narrows the domain early.

**Never assume any two orders are always interchangeable:** with arithmetic requiring bound variables, negation as failure, cuts, or side-effecting predicates, reordering can alter behavior, raise errors, or cause non-termination.

### 8.3. What Search Strategy Does Prolog Use?

For traditional Prologs like SWI-Prolog on ordinary clauses, the basic execution strategy is:

1. Pick the **leftmost goal**.
2. Try clauses for that predicate in **program order**.
3. Explore the **chosen branch deeply** (*depth-first*).
4. On failure or when seeking more solutions, **backtrack**.

This is a helpful operational model for examples. Features like **tabling, coroutining, constraints, cut**, and alternative Prolog engines can modify search strategy or solution discovery.

### 8.4. Two Rules Can Be Logically Equivalent Yet Operationally Different

Example:

~~~prolog
ancestor(A, D) :-
    parent(A, D).

ancestor(A, D) :-
    parent(A, M),
    ancestor(M, D).
~~~

On finite, **acyclic** parent data with the base clause placed before the recursive clause, queries terminate cleanly. Yet writing:

~~~prolog
ancestor(A, D) :-
    ancestor(A, M),
    parent(M, D).
~~~

with **left recursion first** risks causing left-to-right depth-first search to call `ancestor` endlessly **before consuming any `parent` fact**, resulting in non-termination. Intended logical meaning may look similar, yet Prolog execution order is not equivalent.

**Lesson:** distinguish **declarative semantics** (*what conditions imply what*) from **operational semantics** (*the order in which the engine explores solutions*).

## 9. Relational Recursion: Ancestors as Transitive Closure

Rules:

~~~prolog
ancestor(A, D) :-
    parent(A, D).

ancestor(A, D) :-
    parent(A, M),
    ancestor(M, D).
~~~

describe **ancestor across one or more generations**.

### 9.1. Why Are Two Rules Needed?

The first rule is the **base case**:

\[
parent(A,D)\Rightarrow ancestor(A,D).
\]

The second rule is the **recursive step**:

\[
parent(A,M)\land ancestor(M,D)\Rightarrow ancestor(A,D).
\]

We start with one parent link and follow chains of parent links until reaching the target person. This is an example of **transitive closure** over the directed `parent` relation, **excluding self-ancestry when acyclic**.

### 9.2. Tracing Multi-Generation Relations

Given facts:

~~~prolog
parent(son, lan).
parent(lan, minh).
parent(minh, an).
~~~

to prove `ancestor(son,an)`:

~~~text
ancestor(son, an)
    |
    +-- parent(son, lan)
    |
    +-- ancestor(lan, an)
           |
           +-- parent(lan, minh)
           |
           +-- ancestor(minh, an)
                  |
                  +-- parent(minh, an) [base case]
~~~

The proof path reveals the **witness chain** `son → lan → minh → an`.

### 9.3. Family Trees and Graphs Are Not Identical

The small dataset above looks like a directed tree from older to younger generations. In reality, someone may have multiple recorded parents, lineages may converge on one individual, or bad data may introduce cycles. Overall structure is a **directed graph**, not necessarily a tree.

Relation-based rules still work expressively, yet **solution counts, duplicates, and termination** require careful analysis.

### 9.4. Recursive Rules Must Guarantee Progress

If data truly represents an **acyclic** ancestry graph and each step reduces remaining edges toward the target, a finite path proof terminates. Yet if data contains:

~~~prolog
parent(a, b).
parent(b, a).
~~~

queries finding **all** ancestors under plain Prolog DFS can loop around `a → b → a → ...` forever. **Having a base case does not guarantee every recursive query terminates.**

Solutions include **visited-node sets, tabling, depth bounds, acyclicity checks**, or Datalog engines with fixed-point semantics on finite sets.

## 10. Path Relations on Graphs

Recursion applies beyond family trees. Consider a directed graph:

~~~text
a ──→ b ──→ c ──→ d
│                    ^
└────────────────────┘
~~~

We declare **direct edges**:

~~~prolog
edge(a, b).
edge(b, c).
edge(c, d).
edge(a, d).
~~~

And define **reachability** across **one or more edges**:

~~~prolog
reach(X, Y) :-
    edge(X, Y).

reach(X, Y) :-
    edge(X, Z),
    reach(Z, Y).
~~~

### 10.1. Derived Conclusions

| Query | Result on data | Explanation |
|---|---|---|
| `reach(a,b)` | True | Direct edge a→b |
| `reach(a,c)` | True | Path a→b→c |
| `reach(b,d)` | True | Path b→c→d |
| `reach(a,d)` | True | Direct edge and path a→b→c→d |
| `reach(d,a)` | Not provable in this KB | No path from d back to a |
| `reach(a,a)` | Not provable in this KB | No cycle returning to a |

Querying `reach(a,d)` in Prolog can yield **one proof via the direct edge** and **another via b, c**, depending on search order. **The pair `(a,d)` can appear twice during enumeration** due to multiple paths, even though the set-semantic reachability relation contains it once.

### 10.2. Are Zero-Length Paths Included?

The rules written describe paths of **at least one edge**. Hence `reach(X,X)` does not automatically hold for every vertex X. To include **empty paths**, add a **reflexive rule** restricted to a declared vertex domain, conceptually:

~~~prolog
reach0(X, X) :-
    node(X).

reach0(X, Y) :-
    edge(X, Y).

reach0(X, Y) :-
    edge(X, Z),
    reach0(Z, Y).
~~~

`node/1` needs facts defining the domain, e.g., `node(a).`, `node(b).`, `node(c).`, `node(d).`. Without domain bounds, an unconstrained rule `reach0(X,X).` derives truth for **arbitrary terms**, not just vertices actually in the graph.

### 10.3. Reading Recursion as Decomposition

To find `reach(X,Y)`, ask:

1. Is there a direct edge from X to Y?
2. If not, is there a vertex Z with edge X→Z and a path from Z to Y?

This decomposition resembles recursive algorithms, yet instead of answering "which function to call and add," logic rules answer "**which conditions suffice for the relation to hold.**"

## 11. Backward Chaining

**Backward chaining** starts from **what needs to be proved** and searches for assumptions that make it true.

Given:

~~~prolog
?- grandparent(lan, an).
~~~

we find a rule with head `grandparent`, create subgoals `parent(lan,Y)` and `parent(Y,an)`, and then search for facts proving those subgoals.

~~~text
GOAL: grandparent(lan, an)
        |
        v
Rule: parent(lan, Y) AND parent(Y, an)
        |
        +── Try Y = minh
        |       |
        |       +── parent(lan, minh) : fact holds
        |       +── parent(minh, an)  : fact holds
        |
        v
Initial goal proved
~~~

### 11.1. When Is Backward Chaining Useful?

When answering **a few specific queries** over a large knowledge base, working backward from the goal avoids deriving relations **irrelevant** to the current question.

For example, an expert system checking one specific decision condition works backward from the decision goal to only the conditions requiring verification.

### 11.2. Limitations

Backward chaining is not guaranteed cheap in every case. With many choice branches, recursive loops, or late-placed filters, the engine may explore vast search trees. Returning **all** solutions can also cost much more than checking one true/false instance.

In basic Prolog, backward chaining uses **SLD resolution and depth-first backtracking** over definite clauses. With negation, constraints, or extensions, operational behavior requires separate explanation.

## 12. Forward Chaining

**Forward chaining** starts from existing facts, finds rules whose bodies are satisfied, and **adds new consequences**. It repeats until no further new facts can be derived in the domain.

With graph:

~~~text
edge(a,b)
edge(b,c)
edge(c,d)
edge(a,d)
~~~

and `reach` rules:

~~~datalog
reach(X,Y) :- edge(X,Y).
reach(X,Y) :- edge(X,Z), reach(Z,Y).
~~~

we compute round by round:

| Round | Newly derived `reach` pairs | Reason |
|---|---|---|
| From direct facts | (a,b), (b,c), (c,d), (a,d) | Every edge is a path |
| Applying recursive rule | (a,c), (b,d) | Prepend one edge to an existing path |
| Next round | No new pairs | (a,d) also derives via longer path, already present |

Once no new pairs appear, we reach a **fixed point**: re-applying rules yields the same relation set.

### 12.1. Why Does It Terminate on Finite Domains?

Suppose there are V vertices and we consider binary relations over those vertices. Total possible pairs never exceed:

\[
V^2.
\]

If:

1. We only add newly derived facts and never delete old ones.
2. Relations follow **set semantics**, never repeatedly adding duplicate tuples.
3. The term domain is finite and no infinite new terms are constructed.

then the number of **new pair** additions is finite, so the process reaches a fixed point. This is a key reason why **positive Datalog without structure-generating functors** suits forward chaining over finite datasets.

### 12.2. Base Facts and Derived Consequences Are Distinct Sets

Example:

~~~text
Base fact: edge(a,b)
Derived:   reach(a,b)
~~~

We do not need to store `reach(a,b)` as an input fact; it follows from `reach(X,Y) :- edge(X,Y)`.

A system can **materialize** derived relations for faster querying, yet when base facts change it must manage **updating or retracting consequences that are no longer provable**. That is view maintenance, not solved merely by adding a rule.

### 12.3. Forward vs. Backward Chaining Comparison

| Criterion | Forward chaining | Backward chaining |
|---|---|---|
| Starts from | Known facts | Goal to prove |
| Core question | What follows from these facts? | What must be proved for this goal to hold? |
| Typical uses | Materialized derived relations, materialized views, rule engines | Answering targeted queries, goal verification |
| Potential cost | May derive many unused consequences | May repeat searches or hit deep failing branches |
| Intro mechanism | Iteratively apply rules to a fixed point | Unify goal, solve subgoals |
| Watch out for | Finite domains, storage, fact additions/retractions | Goal ordering, recursion, backtracking |

Neither strategy is universally better. A system can use **both**: precomputing key relations eagerly and backward-chaining over the rest.

## 13. Prolog and Datalog: Shared Spirit, Different Limits

**Prolog** is a family of logic programming languages supporting structured terms, recursion, term construction, unification, and search control. **Datalog** is a declarative relational query/deduction language typically tied to a **finite domain**.

### 13.1. Similarities

Both write rules in the form:

~~~text
head :- body1, body2, ...
~~~

read as "head holds if all goals in body hold together." From base relations, result relations are derived via **joins, selections, and recursion**.

### 13.2. Key Differences to Remember

| Aspect | Standard Prolog | Basic positive Datalog |
|---|---|---|
| Common execution | Backward chaining with backtracking | Forward chaining to a fixed point |
| Data domain | Supports compound terms and recursive lists | Usually restricted to keep term domains finite |
| Duplicate solutions | Can yield duplicate answers from multiple proofs | Relations typically have set semantics |
| Clause/goal order | Strongly impacts termination and speed | Positive output semantics generally order-independent |
| Imperative control | Features like cut, I/O, term builders | Focused on queries and declarative rules |
| Recursion on cycles | Unmemoized DFS can fail to terminate | Fixed point on finite domains still terminates |

This is a **conceptual comparison**. Prolog can use **tabling**, and Datalog dialects vary with negation, arithmetic, aggregation, and evaluation strategies. Do not treat the table as rigid law for every engine.

### 13.3. What Does "Positive Datalog" Mean?

In introductory contexts, **positive Datalog** uses only non-negated relational conditions in rule bodies. Over finite domains with safe rules, adding input facts can never invalidate a previously proved positive consequence — the **monotonicity** property crucial for fixed-point computation.

Introducing **negation, aggregation, or updates** requires dedicated semantic rules; we do not assume those extensions behave identically to positive Datalog.

## 14. Datalog and the Least Fixed Point

Consider an illustrative Datalog example using common syntax:

~~~datalog
edge(a,b).
edge(b,c).
edge(c,d).

reach(X,Y) :- edge(X,Y).
reach(X,Y) :- edge(X,Z), reach(Z,Y).
~~~

Suppose the engine computes **all derivable `reach` tuples** from the given facts.

### 14.1. Defining the Immediate Consequence Operator

Let \(E\) be the set of `edge` facts, and \(R\) be the current set of `reach` pairs found so far. Define one inference step:

\[
T(R)=E\ \cup\
\{(x,y)\mid \exists z:\ (x,z)\in E\land(z,y)\in R\}.
\]

Starting from \(R_0=\varnothing\), iterate:

\[
R_{k+1}=T(R_k).
\]

With edges \(\{(a,b),(b,c),(c,d)\}\):

\[
\begin{aligned}
R_0&=\varnothing,\\
R_1&=\{(a,b),(b,c),(c,d)\},\\
R_2&=R_1\cup\{(a,c),(b,d)\},\\
R_3&=R_2\cup\{(a,d)\},\\
R_4&=R_3.
\end{aligned}
\]

We stop at \(R_3\) because applying the rule adds **no new pairs**. This is the **least fixed point** under set inclusion obtained by starting empty and repeatedly applying positive rules.

### 14.2. Why Is It Called "Least"?

A relation containing **all direct edges** and **closed under path composition** could be larger than the actual paths. For example, adding arbitrary unsupported pairs to R might still leave it closed under the inference step.

The **least** fixed point contains only pairs having a **finite proof from facts and rules**, adding no ungrounded tuples. That is the natural declarative semantics for positive Datalog.

### 14.3. Semi-Naive Evaluation

Re-scanning every known fact in every round repeats many joins that produce nothing new. A standard optimization uses only the **newly derived facts** from the previous round to generate new consequences, then unions them into the total set.

This technique is called **semi-naive evaluation** in Datalog engines. It avoids redundant re-joins, though actual cost still depends on **fact counts, rules, indexing strategies, and graph structure**. One cannot conclude every recursive query runs in linear time merely because semi-naive evaluation is used.

## 15. Soundness and Completeness of Inference

Two key properties when saying "an inference engine produces accurate results":

**Soundness:** every conclusion reported as true actually **follows from the facts and rules** under the chosen semantics.

**Completeness:** every conclusion logically derivable under the system **can be found** by the inference mechanism within its stated scope.

### 15.1. Error from Overly Broad Rules

Suppose we try to define grandparent–grandchild but write:

~~~prolog
grandparent(X, Z) :-
    parent(X, Y),
    parent(W, Z).
~~~

This rule **fails to link Y and W**, so it concludes X is grandparent of Z whenever X has **any child** and Z has **any parent**, without sharing a middle person.

A Prolog engine solves **that buggy rule completely soundly**. The fault lies in the **relation specification**, not the unification algorithm. Hence distinguish:

1. **Does the program express the intended business meaning?**
2. **Does the engine reason soundly from the given program?**

### 15.2. Logical Completeness Does Not Mean Prolog DFS Always Terminates

For definite Horn clauses with a fair selection/search rule, theoretical resolution is complete within its scope. Yet a Prolog using **depth-first search** can enter an infinite recursive branch and **never reach another branch containing a solution**.

Thus in practical Prolog, distinguish **logical existence of consequences** from **the order and ability of the engine to print answers**. Soundness is usually easier to guarantee than operational completeness when recursion or control primitives are present.

### 15.3. True in the Knowledge Base Does Not Mean True in Reality

If `parent(lan,minh)` is entered erroneously, the engine derives many ancestor facts **soundly from bad data**. Systems must verify **data provenance, mutation permissions, trustworthiness, and validity intervals**, not merely prove the logic rules are bug-free.

## 16. Not Provable Differs from Proven False

A critical thinking trap in logic programming is distinguishing:

1. **There is a proof that P is true** from the knowledge base.
2. **There is a proof that P is false** from the knowledge base.
3. **There is insufficient data to prove P true or false**.

In real life and **open-world logic** (*open-world assumption*), failing to find information does not mean that information is false.

Suppose the knowledge base contains:

~~~prolog
parent(lan, minh).
~~~

We do not know whether `parent(son,lan)` holds if no record exists. From **not yet recorded**, we must not conclude **Son is definitely not Lan's parent**.

### 16.1. Closed-World Assumption

Many rule systems and databases apply this convention:

> Within a relation assumed to be complete, tuples not derivable from existing data and rules are treated as absent from the relation.

This is the **closed-world assumption**. It works well when data is completely managed within a defined scope, yet causes wrong conclusions when data is **incomplete or asynchronously lagging**.

### 16.2. Negation as Failure in Prolog

In Prolog, `\+/1` is **negation as failure** (NAF): `\+ Goal` succeeds if trying to solve `Goal` **finitely fails** under the current evaluation strategy.

Example:

~~~prolog
parent(lan, minh).
parent(minh, an).

?- \+ parent(lan, minh).
false.

?- \+ parent(an, lan).
true.
~~~

The `true` output on the second query only indicates the engine **could not find a proof of `parent(an,lan)` in this KB**. It is not independent evidence that the relationship is false **in the real world**.

### 16.3. Negation with Unbound Variables Is Easy to Misuse

Suppose:

~~~prolog
parent(lan, minh).
parent(lan, mai).
~~~

Query:

~~~prolog
?- \+ parent(lan, X).
false.
~~~

This does **not** mean "list X who are not Lan's children." It asks **whether finding ANY child X of Lan fails?** Because `minh` exists, `parent(lan,X)` succeeds, so its negation fails.

To find individuals within a **defined finite domain** who are not Lan's children, generate candidates first then check:

~~~prolog
person(son).
person(lan).
person(minh).
person(mai).
person(an).

not_child_of_lan(X) :-
    person(X),
    \+ parent(lan, X).
~~~

Placing `person(X)` **first** binds X to recorded people, then `\+ parent(lan,X)` checks each concrete value. This is a **domain-bounded query assuming `parent` is complete within that scope**, not a classical proof of negation over all conceivable people.

### 16.4. Classical Negation and Explicit Negative Facts

In classical logic, **\(\neg P\)** means P is false. In most Prologs, `\+ P` operationally means **P is not provable**. Some logic languages also support **explicit/classical negation** or multi-valued logics to represent "known false" distinctly from "unknown."

When building real knowledge systems, clarify:

- Which relations are assumed **complete**?
- Can **unrecorded** data exist?
- Does "missing record" mean **negative**, **unknown**, or **not applicable**?
- If data is out of sync across services, is inferring negation allowed?

## 17. Negation, Recursion, and Stratification in Datalog

In positive Datalog, adding base facts only keeps the consequence set equal or growing; this is **monotonicity**.

If we add negation:

~~~text
eligible(X) if X is a student and NOT banned from registration.
~~~

then adding a fact `banned(X)` can cause a previously true `eligible(X)` to **stop holding**. This is **non-monotonic** behavior for queries containing negation.

### 17.1. The Problem of Recursion Through Negation

Given two conceptual rules:

~~~text
p(X) holds if q(X) does not hold.
q(X) holds if p(X) does not hold.
~~~

trying to determine answers simply by "assuming everything unproved is false" creates an ambiguous cyclic dependency: knowing p requires knowing q, which requires knowing p.

Do not assume every program with negation has one simple, unique meaning. Engines choose **stratified negation**, **well-founded semantics**, **stable model semantics**, or other policies, each with its own contract.

### 17.2. Stratified Negation Conceptually

**Stratification** requires dependencies **through negation** to go from the current stratum down to relations completely determined in **lower strata**, avoiding invalid negative cycles.

Example:

1. Stratum 1: compute `student` and `banned` from facts.
2. Stratum 2: compute `eligible` from `student` and **negated** `banned`.

Then Stratum 2 evaluates negation over a `banned` relation whose meaning is already fixed within scope. However, concrete Datalog syntax for negation **varies across engines**, so this lesson presents the **concept** without claiming any specific negation syntax runs identically across all tools.

## 18. Unification Differs from Arithmetic Evaluation: `=`, `is`, `=:=`

A common point of confusion in Prolog is that an **arithmetic expression term** differs from its **evaluated value**. Consider:

~~~prolog
?- X = 2 + 3.
X = 2+3.
~~~

`=` **unifies X with the structured term `+(2,3)`**. It does **not evaluate** it to 5.

To **evaluate** an arithmetic expression:

~~~prolog
?- X is 2 + 3.
X = 5.
~~~

To **compare numeric values** of two already-instantiated expressions:

~~~prolog
?- 5 =:= 2 + 3.
true.
~~~

### 18.1. Reversing Call Direction May Not Work

~~~prolog
?- X is Y + 1.
~~~

If Y is **not yet bound to a number**, standard Prolog raises an **instantiation error** rather than solving for Y from X. `is/2` evaluates the right-hand side, rather than acting as a general bidirectional arithmetic relation.

Important takeaway:

> A rule that looks "relational" does not necessarily support every **query mode** if it uses primitives requiring already-bound arguments.

### 18.2. Unification `=` vs. Term Identity `==`

In Prolog, `=` attempts **unification**, which can bind variables. `==` tests whether **two terms are already identical in structure and current variable bindings**, without performing new unifications.

Example:

~~~prolog
?- X = 3.
X = 3.

?- X == 3.
false.
~~~

The second query has an **unbound variable X**, so it is not identical to the number 3. In larger programs, `==` outcomes depend on **whether variables were already bound earlier**.

### 18.3. Arithmetic Constraints (*Constraint Logic Programming*)

A more flexible way to express arithmetic relations uses **finite-domain constraint solvers**, such as `clpfd` in SWI-Prolog:

~~~prolog
:- use_module(library(clpfd)).

between_three_and_five(X) :-
    X in 1..5,
    X #> 2.
~~~

Query:

~~~prolog
?- between_three_and_five(X), labeling([], [X]).
X = 3 ;
X = 4 ;
X = 5.
~~~

Here `X in 1..5` and `X #> 2` **constrain the value domain**; `labeling/2` **enumerates concrete values** satisfying constraints. Solution count and order depend on labeling strategies and options.

### 18.4. Two-Variable Constraints

~~~prolog
sum_ten_small_first(X, Y) :-
    X in 0..10,
    Y in 0..10,
    X + Y #= 10,
    X #< Y.
~~~

We want integer pairs in \([0,10]\) summing to 10 with X less than Y. Valid pairs:

~~~text
(0,10), (1,9), (2,8), (3,7), (4,6)
~~~

We don't have to write manual nested loops to pick numbers when a constraint solver manages domains. Yet **stating constraints** does not replace **labeling or searching for a concrete solution**, nor guarantee every constraint problem is fast to solve.

### 18.5. Scope of CLP

**Constraint logic programming** combines logical relations with specialized solvers for constraint domains such as finite-domain integers, reals, or temporal relations. Libraries vary in syntax, support, and limits; `#=/2` and `in/2` above belong to **CLP(FD)**, not generic Datalog or every Prolog.

## 19. Lists and Structural Recursion in Prolog

Besides relations stored as facts, Prolog defines relations on **lists** by splitting **empty lists** and **head–tail** patterns.

In syntax:

~~~prolog
[Head | Tail]
~~~

for list `[a,b,c]`, unification yields `Head=a` and `Tail=[b,c]`.

### 19.1. List Membership Relation

~~~prolog
my_member(X, [X | _]).

my_member(X, [_ | Tail]) :-
    my_member(X, Tail).
~~~

Two clauses mean:

1. X is the **first element** of the list.
2. Or X belongs to the **tail**.

Example:

~~~prolog
?- my_member(b, [a,b,c]).
true.

?- my_member(X, [a,b,c]).
X = a ;
X = b ;
X = c.
~~~

For a known finite acyclic list, each recursive step on `Tail` makes the **list shorter**, so search terminates upon reaching the empty list.

### 19.2. List Append Relation

~~~prolog
my_append([], Ys, Ys).

my_append([X | Xs], Ys, [X | Zs]) :-
    my_append(Xs, Ys, Zs).
~~~

Read as a ternary relation:

> `my_append(A,B,C)` holds if C is the list formed by appending B after A.

Example:

~~~prolog
?- my_append([a,b], [c], Result).
Result = [a,b,c].
~~~

It works not only in the "given A, B, find C" direction. When C is known, we can find prefix/suffix splits:

~~~prolog
?- my_append(Prefix, Suffix, [a,b]).
Prefix = [],     Suffix = [a,b] ;
Prefix = [a],    Suffix = [b] ;
Prefix = [a,b],  Suffix = [].
~~~

This illustrates a **multi-directional relation** when clauses are structured properly. Still, never assume every query mode terminates: `my_append(A,B,C)` with **all three variables unbound** has an unbounded list-solution space and generates infinitely many lists.

### 19.3. Duplicate Solutions and Set Semantics

If we ask:

~~~prolog
?- my_member(X, [a,a]).
X = a ;
X = a.
~~~

Prolog reports **`X=a` twice** because `a` appears in two positions. This differs from treating a relation as a **simple set** containing `a` once.

To obtain distinct results, collect/deduplicate as a set, e.g., using `setof/3` in Prolog under appropriate conditions. Note that collection predicates have specific **semantics for free variables and empty-solution failure**, so always read their contracts before using them just to "deduplicate."

## 20. Recursion, Cycles, Tabling, and Termination

Logic programming makes **recursive relations** easy to define, yet we must understand when queries **terminate**.

### 20.1. Reachability on Graphs with Cycles

~~~prolog
edge(a, b).
edge(b, a).

reach(X, Y) :- edge(X, Y).
reach(X, Y) :- edge(X, Z), reach(Z, Y).
~~~

On this graph:

- `reach(a,b)` holds via edge a→b.
- `reach(a,a)` holds via two-edge path a→b→a.
- Infinitely many **walks** exist if repeating edges is allowed, yet the set of **reachable vertex pairs** is finite.

Standard Prolog DFS can keep finding longer proofs around the cycle, causing queries enumerating all solutions to **never terminate** or repeat pairs endlessly.

### 20.2. Tabling: Memoizing Subgoal Results

In SWI-Prolog, a recursive predicate can declare **tabling**:

~~~prolog
:- table reach/2.

edge(a, b).
edge(b, a).

reach(X, Y) :-
    edge(X, Y).

reach(X, Y) :-
    edge(X, Z),
    reach(Z, Y).
~~~

Tabling records **subgoals and answers** per the Prolog engine's mechanism, avoiding repeated cyclic derivations and evaluating recursive relations with **finitely many states** in fixed-point fashion.

**Do not assume tabling guarantees termination for every Prolog program:** if a program keeps **generating unbounded new terms**, uses infinite-domain constraints, or triggers special effects, state/answer sets can still be infinite.

### 20.3. Visited Sets and Depth Bounds

When checking only for path existence, a standard graph search algorithm can use:

~~~text
visited = {}
queue = [start]

while queue not empty:
    node = remove_next(queue)
    if node == target:
        return true
    for each neighbor of node:
        if neighbor not in visited:
            mark and enqueue neighbor
return false
~~~

This is **BFS pseudocode**, not Prolog syntax. It shows an alternative strategy: tracking visited nodes to avoid revisiting cycles. On finite graphs with adjacency lists, BFS runs in \(O(V+E)\) for a reachability query.

The key distinction is: **logic rules state the path relation**, while the **evaluation strategy** decides between DFS, BFS, tabling, fixed point, or other methods.

### 20.4. Termination Should Be Part of Design

Before deploying recursive rules to production, ask:

- Is there a **base case**?
- Does each step make progress within a finite domain or bounded measure?
- Can data contain **cycles**?
- Does the query ask for **all** solutions or **one** solution?
- Does the engine provide **tabling/memoization**?
- Are resource limits enforced against malicious or malformed inputs?

A logically clean definition can still trigger non-terminating search at runtime.

## 21. Finding All Solutions, One Solution, and the Cut

In Prolog, a query can have **zero, one, or many** satisfying substitutions. Three distinct requirements:

1. **Existence check:** just verify at least one solution exists.
2. **Find one solution:** obtain a single valid substitution.
3. **Find all solutions:** enumerate or collect all substitutions within query scope.

### 21.1. `once/1` and Limiting Solutions

In SWI-Prolog:

~~~prolog
first_child(Parent, Child) :-
    once(parent(Parent, Child)).
~~~

`once/1` keeps only the **first successful solution** found by the search strategy. With `parent(lan,minh)` placed before `parent(lan,mai)`, `first_child(lan,Child)` yields **Child=minh**.

Yet "first" here reflects **clause/fact ordering** in the engine, **not** "oldest child" unless dates or explicit sorting rules exist.

### 21.2. Cut (`!`) Can Change Solutions

Prolog includes the control operator `!`, called **cut**, which prunes backtracking choices within a defined scope. While useful in some implementations, it can make **results heavily dependent on clause and goal order**.

Do not insert cut just to "make the program faster" before proving the pruned choices **contain no needed solutions**. A relational rule can be complete without cut yet lose completeness if a cut is misplaced.

### 21.3. `findall/3` Does Not Deduplicate Solutions

In SWI-Prolog, a query like:

~~~prolog
?- findall(Child, parent(lan, Child), Children).
Children = [minh, mai].
~~~

collects `Child` values across solutions. If a goal yields the same solution multiple times, `findall/3` retains **multiple copies**, because it collects every proof success rather than treating output as a set.

If the problem needs a **unique set**, specify deduplication explicitly. If it needs **proof counts**, deduplicating loses information; choose the result model matching the requirement.

## 22. Complexity of Logic Inference

**Writing a few declarative rules does not mean constant-time execution.** Cost depends on fact counts, indexing structures, recursion, goal ordering, evaluation strategy, and output size.

### 22.1. Joining Two Relations

Rule:

~~~prolog
grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).
~~~

corresponds to **joining** `Parent(X,Y)` with `Parent(Y,Z)` on shared variable Y.

With m `parent` facts, a naive evaluation checking **every pair of facts** inspects up to \(m^2\) pairs. With indexing on the middle person, hash joins, or other join algorithms, checks drop dramatically depending on **data distribution and actual output size**.

Do not label this query \(\Theta(m^2)\) across every engine or dataset. That is an **upper bound for naive nested-pair scanning**, not a universal law of logic programming.

### 22.2. Output Size Sets a Lower Bound

In a graph with V vertices, `reach(X,Y)` can contain up to **\(V^2\) pairs** if every vertex reaches every vertex and cycles allow X=Y.

Thus a request to **output the entire `reach` relation** must emit \(\Theta(V^2)\) records even with optimal inference. You cannot promise \(O(\log V)\) total cost when writing millions of output rows.

### 22.3. Backtracking Can Explode Combinatorially

Suppose a query has k steps, each offering b independent choices in the worst case. Branch space can grow as:

\[
b^k.
\]

Backtracking strategies may explore huge portions of that tree before finding a solution or proving none exists. This **illustrates search explosion**, not a claim that every Prolog program takes \(\Theta(b^k)\) time.

### 22.4. Indexing, Goal Ordering, and Tabling

Systems improve performance by:

- **Indexing** predicates frequently queried on specific arguments.
- **Filtering early** on highly selective conditions when reordering is semantically safe.
- **Tabling/memoizing** repeated recursive subgoals.
- **Semi-naive evaluation** for forward chaining.
- **Bounding query domains** with already-instantiated facts.
- **Measuring** on realistic data distributions, including sparse data and cycles.

These alter the **execution algorithm** without changing the **logical relational meaning** when applied via semantics-preserving transformations.

### 22.5. Resources, Termination, and Untrusted Users

If an API accepts arbitrary user queries against a logic engine, inputs can trigger **deep search, solution explosion, or memory exhaustion**. Enforce **timeouts, solution limits, recursion limits, data access controls, and whitelisted predicates**, rather than trusting queries simply because they are "declarative."

In particular, Prolog includes I/O and meta-call predicates; servers must never execute **arbitrary untrusted Prolog code** with server privileges without strict sandboxing and security policies.

## 23. Practical Example: Inferring Course Enrollment Prerequisites

Suppose a learning platform has courses:

~~~text
fundamentals ───┐
                ├──→ algorithms ───→ systems
logic ──────────┘
~~~

To take `algorithms`, a learner must complete **both fundamentals and logic**. To take `systems`, a learner must complete `algorithms`. We model these relations instead of writing custom `if` chains per student.

### 23.1. Base Facts

~~~prolog
student(anh).
student(binh).

course(fundamentals).
course(logic).
course(algorithms).
course(systems).

prerequisite(fundamentals, algorithms).
prerequisite(logic, algorithms).
prerequisite(algorithms, systems).

completed(anh, fundamentals).
completed(anh, logic).
completed(binh, fundamentals).
~~~

**Argument conventions:**

- `prerequisite(Required, Course)`: `Required` must be completed **before** `Course`.
- `completed(Student, Course)`: `Student` has completed `Course`.

**Important:** this program is a **learning model**; it assumes `completed/2` facts are authoritative and `prerequisite/2` is **complete**. Placement tests, prerequisite waivers, minimum grades, course substitutions, or seat limits require additional rules.

### 23.2. "All Prerequisites Completed" Rule

We can write:

~~~prolog
all_prerequisites_completed(Student, Course) :-
    student(Student),
    course(Course),
    forall(
        prerequisite(Required, Course),
        completed(Student, Required)
    ).
~~~

In SWI-Prolog, `forall(Generator,Test)` checks that **for every** solution produced by `Generator`, `Test` succeeds. For every `prerequisite(Required,Course)`, `completed(Student,Required)` must hold.

**Logical note:** if a course has **no prerequisites**, `Generator` yields zero solutions and `forall` succeeds by **vacuous truth**. That matches domain intent: introductory courses require no prerequisites.

### 23.3. "Eligible to Enroll" Rule

Suppose a student **cannot re-enroll in an already completed course**:

~~~prolog
can_enroll(Student, Course) :-
    student(Student),
    course(Course),
    \+ completed(Student, Course),
    forall(
        prerequisite(Required, Course),
        completed(Student, Required)
    ).
~~~

The rule head states the conclusion; the body requires:

1. `Student` is in the student list.
2. `Course` is in the course list.
3. `Student` does not yet have a `completed(Student,Course)` fact.
4. For **every** prerequisite of `Course`, `Student` has completed that course.

Negation is evaluated **after** `student` and `course` so both variables are bound when checked. The rule applies a closed-world assumption for `completed` within the platform's managed scope.

### 23.4. Queries and Expected Answers

~~~prolog
?- can_enroll(anh, algorithms).
true.

?- can_enroll(binh, algorithms).
false.

?- can_enroll(anh, systems).
false.

?- can_enroll(binh, logic).
true.

?- can_enroll(Student, algorithms).
Student = anh.
~~~

Explanation:

| Query | Result | Reason |
|---|---|---|
| Anh takes algorithms | Allowed | Completed both fundamentals and logic |
| Binh takes algorithms | Not yet | Missing completion fact for logic |
| Anh takes systems | Not yet | Missing completion fact for algorithms |
| Binh takes logic | Allowed | Logic has no prerequisites, Binh hasn't completed it |
| Find student eligible for algorithms | Anh | On the given data, only Anh meets both |

### 23.5. Correctness Depends on Data and Timing

If fact `completed(binh,logic)` is added, `can_enroll(binh,algorithms)` switches to **true** in the model. If entered mistakenly, the system **permits wrongly** despite bug-free rules.

In real applications, you must:

- Authenticate who updates completion records.
- Specify **effective timestamps** of completion results.
- Protect data against concurrent updates or stale replicas.
- Check course open status, seat quotas, and non-prerequisite constraints at enrollment write time.

**Inferring a student is eligible** does not mean **enrollment succeeded**. The application layer still executes writes inside proper transaction boundaries.

### 23.6. From Conclusion to "Why" Explanations

If a user asks "Why can't Binh enroll in algorithms?", returning `false` alone is unhelpful. The system can build a **proof/missing-proof tree**:

~~~text
can_enroll(binh, algorithms)?
    student(binh)                       : fact present
    course(algorithms)                  : fact present
    completed(binh, algorithms)         : absent
    prerequisites:
       fundamentals → completed(binh,fundamentals) : present
       logic        → completed(binh,logic)        : absent

Conclusion per KB: not eligible to enroll in algorithms
Detected reason: missing fact completed(binh,logic)
~~~

When completion data might be out of sync, an accurate system message should say **"completion of logic is not yet recorded"** rather than claiming the student **definitely has not finished it**. Phrasing reflects the **epistemic limits of stored data**.

## 24. Connection to Databases and SQL

Structurally, relational facts resemble **rows** in a table. Multi-goal rules resemble **JOIN**, equality conditions, and **projection** in relational algebra.

Suppose table `parent` has columns `parent_id` and `child_id`. Querying grandparent–grandchild pairs:

~~~sql
SELECT
    p1.parent_id AS grandparent_id,
    p2.child_id AS grandchild_id
FROM parent AS p1
JOIN parent AS p2
    ON p1.child_id = p2.parent_id;
~~~

Compare with the rule:

~~~prolog
grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).
~~~

Notice:

- `p1.child_id = p2.parent_id` acts as the **shared variable Y**.
- `p1.parent_id` and `p2.child_id` correspond to **X and Z**.
- Output consists of grandparent–grandchild pairs derived from **two parent links**.

### 24.1. SQL and Datalog Differ in Output Semantics

Default SQL uses **bag semantics** (*multiset*): duplicate rows can appear multiple times without `DISTINCT` or another mechanism. Basic positive Datalog uses **set semantics**: a tuple belongs to a relation once regardless of how many proof paths derive it.

Hence to match relational set semantics, SQL sometimes uses:

~~~sql
SELECT DISTINCT
    p1.parent_id AS grandparent_id,
    p2.child_id AS grandchild_id
FROM parent AS p1
JOIN parent AS p2
    ON p1.child_id = p2.parent_id;
~~~

This does not mean `DISTINCT` belongs on every SQL query; it carries cost and should match the **semantics the application actually needs**.

### 24.2. Recursive Queries in Relational Databases

To find **all reachable vertex pairs** from table `edge(source,target)`, relational DBMSs support **recursive common table expressions**:

~~~sql
WITH RECURSIVE reach(source, target) AS (
    SELECT source, target FROM edge

    UNION

    SELECT r.source, e.target
    FROM reach AS r
    JOIN edge AS e
        ON r.target = e.source
)
SELECT source, target FROM reach;
~~~

Under relational semantics with deduplicating `UNION`, the base branch takes direct edges; the recursive branch extends known paths by one edge. On finite graphs under compliant recursive CTE implementations, this computes reachability similarly to Datalog `reach`.

**Portability note:** syntax, recursion limits, optimization, and cycle termination vary across DBMSs. `UNION ALL` does not deduplicate like `UNION`, so on cyclic graphs it can generate rows indefinitely unless another stopping condition exists.

### 24.3. Databases Store Facts, Rule Engines Reason

Separate clearly:

- **Facts:** stored in tables, config files, events, or memory.
- **Rules:** written in logic/Datalog/SQL, application code, or a rule engine.
- **Updates:** stateful operations requiring permissions, transactions, and concurrency control.
- **Inference:** deriving consequences from current facts per specification.

A sound logic query does not protect **write atomicity**. When inferred results govern granting permissions or deducting stock, re-verify data freshness within the appropriate business transaction.

## 25. Connection to Operating Systems, Networks, and Access Control

### 25.1. Simple Role-Based Access Rules

Suppose an application has users and roles:

~~~prolog
has_role(alice, editor).
has_role(bob, viewer).

grants(editor, read).
grants(editor, edit).
grants(viewer, read).

can_do(User, Action) :-
    has_role(User, Role),
    grants(Role, Action).
~~~

Under this knowledge base:

~~~prolog
?- can_do(alice, edit).
true.

?- can_do(bob, edit).
false.

?- can_do(bob, read).
true.
~~~

This is a **minimal model of role-based access control** (RBAC). Production systems also typically need:

- **Specific resources:** a user may edit file A but not file B.
- **Context:** permissions depending on organization, project, time, or resource status.
- **Deny/allow precedence:** rules when policies overlap.
- **Authentication:** ensuring `has_role` facts come from an authoritative source.
- **Freshness:** whether a just-revoked permission takes effect immediately.

Never take a toy `can_do` rule and deploy it directly as a **production authorization system** without designing these safeguards.

### 25.2. Access Control at Operating System or Service Boundaries

A program might infer a user is "allowed to read a file" under application rules, yet the operating system also enforces **file permissions** and isolation mechanisms. If the application runs under an overly privileged account, a single buggy rule in application logic could expose restricted files.

Hence **defense in depth** is needed: sound business rules, least-privilege OS accounts, strong authentication, and API-level authorization checks. Logic programming expresses policies **structurally and testably**, without replacing lower-level protections.

### 25.3. Rules Across Multi-Service Data

Suppose service A holds employee lists, service B holds project groups, and service C holds resource permissions. A rule "may read document if member of the project's group" depends on **data from multiple sources**.

Challenges go beyond relational joins:

- One service returns **stale** data while another updated.
- A permission may be revoked between **check** and **execution**.
- Network calls can time out or return partial data.
- An absent fact may reflect **replication lag**, not negation.

Systems must define **consistency boundaries**, caching rules, fallback on missing data, and authoritative sources. Never let a logic query "true on a stale snapshot" drive unchecked security decisions.

### 25.4. Rule Engines and Explainability

For eligibility or authorization rules, beyond **true/false**, systems often need to report:

- Which **specific facts** were used.
- Which **rules** applied.
- The **inference path** from facts to conclusion.
- Which facts were **missing** or which rules failed.
- Data provenance, versions, and validity timestamps.

This is **provenance tracking**. Still, "having a proof tree" does not mean "the conclusion matches real-world truth" if inputs are wrong or rules are incomplete.

## 26. Common Thinking Errors

| Misconception | Why it is wrong or incomplete | Correction |
|---|---|---|
| "A rule is just a Python function written differently." | Rules describe relations and may support multiple query directions | Think in terms of head–body, variables, and solution sets |
| "A fact is verified real-world truth." | A fact is simply what the KB asserts | Check source, reliability, and validity period |
| "Swapping argument order makes no difference." | `parent(A,B)` and `parent(B,A)` differ | Document the role of each argument position |
| "Capitalized names in Prolog are atoms." | Names starting uppercase are usually variables | Use lowercase atoms and uppercase variables deliberately |
| "Two `_` symbols always share one variable." | Each `_` is a distinct anonymous variable | Use a named variable to share constraints |
| "`=` is reassignment like in Python." | `=` unifies terms | Distinguish unification from mutable state updates |
| "`X = 2+3` gives X=5." | `=` does not evaluate arithmetic | Use `is` or appropriate arithmetic constraints |
| "In a rule body, identically named variables are independent." | Same name within one clause denotes the same variable | Use shared variables to join relations |
| "One matching fact makes the whole body true." | Comma-separated goals are ANDed together | Ensure all AND conditions hold |
| "Prolog solutions are always unique." | Multiple proof paths or duplicate facts produce duplicates | Pick set vs. list semantics as required |
| "Backtracking always finds an answer if one exists." | DFS can get stuck in infinite recursive branches | Check termination, tabling, search strategy |
| "Having a base case guarantees recursion terminates." | Cycles or non-progressing calls can still loop | Analyze graph structure and progress measures |
| "No fact means negation is proven." | Data may be missing or out of sync | Distinguish open world, closed world, NAF |
| "`\+ p(X)` lists all X failing p." | With unbound X, NAF tests existential failure | Bound the variable's domain before negating |
| "Prolog and Datalog are identical." | Engines, term structures, and result semantics differ | Specify engine and rule scope |
| "Forward chaining is always faster than backward." | Forward chaining may compute unused consequences | Choose based on queries, data, and algorithms |
| "Every derived relation has a unique proof." | One pair can have multiple derivation paths | Separate result relations from provenance |
| "Rule approval guarantees valid DB writes." | Check and write can interleave concurrently | Enforce protection at write/transaction boundaries |
| "A few lines of logic cost O(1)." | Backtracking, joins, recursion can be expensive | Analyze fact counts, goals, and output sizes |
| "Letting users submit arbitrary logic rules is safe." | Queries can invoke I/O or exhaust resources | Restrict language, permissions, and resource budgets |

## 27. Design Process for Problems Using Relations and Rules

When applying logic programming to a real problem, do not start by immediately writing recursive clauses. Follow a structured workflow:

**Step 1 — State the questions to answer.** E.g., "Who can enroll in algorithms?", "Is there a path from A to B?", "Can this user edit document D?". Clarify whether you need **true/false, one witness, or all solutions**.

**Step 2 — Design base relations.** Specify names, arities, and argument meanings:

~~~text
prerequisite(required_course, target_course)
completed(student_id, course_id)
has_role(user_id, role)
grants(role, action)
~~~

**Step 3 — Define value domains and completeness.** Where do tuples originate? Can records be missing, lagging, time-bounded, or unverified? If using negation, which relations are assumed complete?

**Step 4 — Write example facts.** Pick a small dataset covering true, false, missing-data, and **multi-solution** cases.

**Step 5 — Write rules with clear joining variables.** In every body, verify that variables **linking relations** match where needed. Avoid independent variables creating overly broad conclusions.

**Step 6 — State semantics explicitly.** Rules are one-way implications; state open/closed-world assumptions, arithmetic vs. pure relations, and whether empty sets produce vacuous truth.

**Step 7 — Examine recursion and termination.** Can cycles exist? Is the term domain finite? Do all-solution queries terminate? Should tabling or Datalog be used?

**Step 8 — Choose execution engine.** Use Prolog for targeted goal search, Datalog for derived relations, SQL joins/recursive CTEs on relational tables, or direct graph algorithms as needed.

**Step 9 — Test results and counterexamples.** Check proof paths, unrelated facts, duplicate facts, cycles, and negation cases. Cross-check against an independent implementation when possible.

**Step 10 — Evaluate cost and safety.** Analyze fact counts, output pair counts, indexing, recursion depth limits, timeouts, data source permissions, and write boundaries.

### 27.1. When to Choose the Logic Style

Logic programming fits especially well when:

- Problems are naturally described via **relations and inference rules**.
- Queries run in **multiple directions** among entities.
- **Transitive consequences** or relational closures are needed.
- Rules should remain easy to **read, audit, and update**.
- **Explanations** tracing facts and rules to conclusions are required.

It may **not be optimal** when:

- Work consists mainly of sequential byte processing or intensive numerical computation.
- Fine-grained control over **memory, effect order, and low latency** is critical.
- Complex negation/recursion lacks clear agreed semantics.
- A straightforward SQL query or small loop is simpler and easier to maintain.

A system can use **logic programming for policy/inference** alongside **functional or imperative code** for data processing, transaction coordination, and I/O.

## 28. Practice Exercises

Try answering each exercise before checking the solutions. Prolog snippets use **lowercase atoms**, **uppercase variables**, trailing periods `.`, and standard SWI-Prolog semantics unless Datalog is specified. "True/false" answers mean **according to the supplied knowledge base and rules**, not claims about real-world facts.

**Exercise 1 — Identifying fact, rule, query.**

~~~prolog
likes(an, logic).
likes(binh, algorithms).
interested(X) :- likes(X, logic).
?- interested(an).
~~~

Which are facts, rules, and queries? Does the query succeed?

**Exercise 2 — Arity and argument meaning.** What is the arity of `enrolled(anh,algorithms)`? Does `enrolled(algorithms,anh)` mean the same thing if the convention is `(Student,Course)`?

**Exercise 3 — Atom or variable?** In `parent(Lan, minh)`, is `Lan` a variable or an atom? How must you write the query specifically asking "Is Lan a parent of Minh?"

**Exercise 4 — Anonymous variables.** Explain the difference between `parent(X,_)` and `parent(X,X)`. Must two `_` symbols in the same goal bind to the same value?

**Exercise 5 — Grandparent rule.** Given `parent(lan,minh).` and `parent(minh,an).`, write a `grandparent/2` rule. Give a substitution proving `grandparent(lan,an)`.

**Exercise 6 — Missing join variable bug.** Why can this rule return wrong conclusions?

~~~prolog
grandparent(X,Z) :- parent(X,Y), parent(W,Z).
~~~

Rewrite it correctly.

**Exercise 7 — Simple unification.** Find a substitution unifying `f(X,2)` with `f(a,Y)`. Can `f(X)` unify with `f(X,Y)`?

**Exercise 8 — Same variable in two positions.** Why can `pair(X,X)` not unify with `pair(a,b)` if a and b are distinct atoms?

**Exercise 9 — Unification vs. arithmetic.** How do the conceptual results of `X = 2+3` and `X is 2+3` differ?

**Exercise 10 — AND, OR.** In body `parent(X,Y),parent(Y,Z)`, what does the comma mean? How do two separate clauses defining `ancestor/2` relate?

**Exercise 11 — Backtracking.** Given:

~~~prolog
parent(lan, minh).
parent(lan, mai).
parent(minh, an).
parent(mai, binh).
~~~

Which value of Y does `parent(lan,Y),parent(Y,binh)` try first? Why is backtracking needed?

**Exercise 12 — Multiple generations.** Using facts `parent(son,lan)`, `parent(lan,minh)`, `parent(minh,an)` and `ancestor/2`, trace the proof path for `ancestor(son,an)`.

**Exercise 13 — Recursion and cycles.** Given `edge(a,b)` and `edge(b,a)`, does the one-or-more-edge path relation derive `reach(a,a)`? Why might a Prolog query listing all paths fail to terminate?

**Exercise 14 — Empty paths.** If a graph has only edges a→b and b→c, does `reach(c,c)` hold under rules requiring **at least one edge**? What principle must be added to allow zero-edge self-reachability?

**Exercise 15 — Forward consequence calculation.** With edges a→b, b→c, and c→d, list all `reach` pairs after computing transitive closure. How many distinct pairs are there?

**Exercise 16 — Fixed point.** With finite V vertices and set-stored binary relations, why can positive Datalog not keep adding **new pairs** forever when no new terms are created?

**Exercise 17 — Closed/open world.** A KB contains only `parent(lan,minh)`. Is the absence of `parent(an,lan)` enough to assert **An is definitely not Lan's parent in reality**? Explain both assumptions.

**Exercise 18 — Negation with unbound variables.** Given `parent(lan,minh)`, does `\+ parent(lan,X)` list everyone who is not Lan's child? How should it be designed properly given a finite `person/1` set?

**Exercise 19 — Negated clause and new data.** Suppose `can_enroll(X,C)` relies on **no fact `completed(X,C)`**. When adding `completed(anh,algorithms)`, what happens to `can_enroll(anh,algorithms)`?

**Exercise 20 — CLP(FD).** With `X in 0..10`, `Y in 0..10`, `X+Y #= 10`, `X #< Y`, list all valid integer pairs (X,Y).

**Exercise 21 — Bidirectional lists.** Using `my_append/3` from Section 19, what are all ways to split `[a,b]` into `Prefix` and `Suffix`?

**Exercise 22 — Duplicate answers.** What answers can `my_member(X,[a,a])` produce? Why does set-based Datalog view results differently from Prolog answer lists?

**Exercise 23 — Forward and backward chaining.** To ask only "Is Lan a grandparent of An?", which approach starts from that goal? To precompute all `reach` pairs on a finite graph, which fits better?

**Exercise 24 — Enrollment eligibility.** In Section 23's example, Anh completed `fundamentals` and `logic`, while Binh completed only `fundamentals`. Who can enroll in `algorithms` under the rules? If `completed(binh,logic)` is added, how does the result change?

**Exercise 25 — Missing data.** A student actually finished `logic`, yet the system has not recorded the fact. If an NAF rule rejects enrollment, which message is more accurate: "completion not yet recorded" or "definitely has not completed"? Why?

**Exercise 26 — Access control.** With `has_role(bob,viewer)`, `grants(viewer,read)`, and no `grants(viewer,edit)`, what are `can_do(bob,read)` and `can_do(bob,edit)` per KB? What else must be verified before reading a real file?

**Exercise 27 — SQL JOIN.** In grandparent rule `parent(X,Y),parent(Y,Z)`, what join condition between two aliases of `parent(parent_id,child_id)` corresponds to variable Y?

**Exercise 28 — Complexity.** At most how many pairs can `reach(X,Y)` hold on a V-vertex graph? Why can **outputting all** pairs never be guaranteed in \(O(\log V)\) total work?

**Exercise 29 — Rule correctness.** An engine evaluates this rule completely soundly:

~~~prolog
grandparent(X,Z) :- parent(X,_), parent(_,Z).
~~~

Why can its conclusions still violate the intended "grandparent–grandchild" meaning? How must variables be linked properly?

**Exercise 30 — Tool choice and security.** You need to let users enter simple filter conditions without allowing arbitrary I/O. Should you feed raw user strings directly into Prolog with all predicates enabled? Propose a safer design.

### Solution Hints and Answers

1. Both `likes` lines are **facts**; `interested(X) :- likes(X,logic)` is a **rule**; the `?-` line is a **query**. `interested(an)` succeeds because `likes(an,logic)` exists.
2. `enrolled/2` has **arity 2**. Swapping `Student` and `Course` changes contract meaning, even though syntactically it remains a valid term.
3. `Lan` starts uppercase so it is a **variable**, while `minh` is an atom. The concrete query should be `?- parent(lan,minh).`.
4. `parent(X,_)` finds X with **any child**. `parent(X,X)` asks whether X is parent **of X itself**. Each anonymous `_` is a **separate** variable and need not bind to the same value.
5. `grandparent(X,Z) :- parent(X,Y), parent(Y,Z).` With `X=lan, Y=minh, Z=an`, both body goals match facts, so the query succeeds.
6. Variables Y and W are unlinked, so the two relations can involve **two unrelated middle people**. Fix to `parent(X,Y),parent(Y,Z)`.
7. Unifies `f(X,2)` and `f(a,Y)` with **X=a, Y=2**. `f/1` and `f/2` do not unify because **arities differ**.
8. `pair(X,X)` requires both positions to hold **the same value**. `pair(a,b)` would require X to equal both a and b simultaneously, impossible when a and b differ.
9. `X = 2+3` unifies X with the **addition term** `+(2,3)` without evaluating it. `X is 2+3` evaluates the expression, giving **X=5** when operands are valid.
10. The comma is **AND**: both `parent(X,Y)` and `parent(Y,Z)` must succeed with the same Y. The two `ancestor/2` clauses form **two OR ways** to prove an ancestor relation.
11. By fact order, it tries **Y=minh** first; `parent(minh,binh)` fails. Backtracking tries **Y=mai**, and `parent(mai,binh)` succeeds.
12. Path **son→lan→minh→an**. Applies the recursive rule twice (son→lan, lan→minh), then finishes with base rule `parent(minh,an)`.
13. **True**, via two-edge path a→b→a. Unmemoized Prolog DFS can keep traversing the cycle for **arbitrarily longer proofs**, causing duplicates or non-termination.
14. **No**: there is no non-empty path from c to c in the given graph. For zero-length paths, define `reach0(X,X) :- node(X).` over every vertex X in the domain.
15. Pairs are **(a,b), (b,c), (c,d), (a,c), (b,d), (a,d)**, totaling **6** distinct pairs.
16. There are at most **\(V^2\)** ordered pairs (including self-pairs). With set storage, identical pairs cannot be re-added as "new"; without creating new terms and adding only consequences, the process reaches a fixed point in finitely many additions.
17. **Not enough** to conclude real-world falsity. Under **closed world** for complete relations, unprovability is treated as non-membership; under **open world**, missing facts mean **unknown**.
18. **No.** `\+ parent(lan,X)` with unbound X asks whether **finding any X** fails. Bound the domain first: `person(X), \+ parent(lan,X)`; this still relies on complete data assumptions.
19. `can_enroll(anh,algorithms)` changes from **true to false** because `\+ completed(anh,algorithms)` no longer succeeds. This illustrates **non-monotonicity with negation as failure**.
20. Pairs are **(0,10), (1,9), (2,8), (3,7), (4,6)**.
21. Three splits: **([], [a,b])**, **([a], [b])**, **([a,b], [])**, corresponding to the three cut positions in a list of length 2.
22. Prolog can yield **X=a** twice, once per list position. A relation under **set semantics** contains `a` once; do not equate the result set with **proof multiplicity**.
23. **Backward chaining** starts from the specific goal. **Forward chaining** to a fixed point fits precomputing all recursive consequences over a finite domain, such as all `reach` pairs.
24. Initially **Anh** is eligible and **Binh** is not due to missing completion of `logic`. Adding `completed(binh,logic)` satisfies both prerequisites so Binh becomes eligible per the model.
25. **"Completion not yet recorded"** is more accurate, because data might simply lag. Absence of a fact does not prove a real-world negative.
26. `can_do(bob,read)` is **true**, `can_do(bob,edit)` is **not provable**. Before reading real files, verify user authentication, resource scope, permission validity timing, and OS/API permissions.
27. The join condition is **`p1.child_id = p2.parent_id`**: Y is the child in the first record and parent in the second.
28. Up to **\(V^2\)** pairs. Merely **emitting k pairs** takes \(\Omega(k)\) operations under constant-cost output per pair; when k is on the order of \(V^2\), outputting everything cannot run in \(O(\log V)\).
29. The buggy rule uses **two independent anonymous `_` variables**, requiring only that X has some child and Z has some parent. Use the **same middle variable Y**: `grandparent(X,Z) :- parent(X,Y), parent(Y,Z).`
30. **Never** run arbitrary user-submitted Prolog predicates under server privileges. Define a **restricted filter language**, parse into whitelisted relational structures, validate field names/permissions, bound row counts and timeouts, and execute with least-privilege accounts.

## 29. Self-Assessment Checklist

- [ ] I understand the idea of **describing relations and rules** rather than only command sequences.
- [ ] I can distinguish **facts**, **rules**, and **queries** in Prolog.
- [ ] I can read `predicate/arity` and explain **argument roles and order**.
- [ ] I recognize **lowercase atoms**, **uppercase variables**, and **anonymous `_`**.
- [ ] I use the **same variable** to join two relations in an AND condition.
- [ ] I understand Horn rules as **if body holds then head holds**, without inverting implication blindly.
- [ ] I can explain **unification and variable substitution** with an example.
- [ ] I distinguish **unification `=`** from **arithmetic evaluation `is`** and CLP(FD) constraints.
- [ ] I know **commas mean AND** and **multiple clauses represent OR choices**.
- [ ] I can trace **backtracking**, choice points, and undone bindings on failed branches.
- [ ] I distinguish **logical semantics** from **Prolog execution order**.
- [ ] I can write recursive rules for **ancestors** and **paths**.
- [ ] I know why **cycles can cause Prolog queries not to terminate**.
- [ ] I understand which loops tabling or visited sets solve and their limitations.
- [ ] I distinguish **forward chaining** from **backward chaining** by starting point.
- [ ] I can explain the **least fixed point** for positive Datalog over finite domains.
- [ ] I understand core differences between **Prolog and Datalog**, especially duplicate solutions and search.
- [ ] I know **not provable** does not mean **proven false**.
- [ ] I use negation as failure `\+` carefully with **unbound variables and missing data**.
- [ ] I understand negation with recursion requires **specific semantics** such as stratification.
- [ ] I can express **course prerequisite satisfaction** or **access control** rules relationally.
- [ ] I distinguish **inferred conclusions on current data** from **transactional write decisions**.
- [ ] I recognize SQL **JOIN** corresponds to **shared variables** in relational rules.
- [ ] I can analyze inference costs by **fact counts, branching, cycles, and output size**.
- [ ] I know we must protect **data sources, permissions, and resource budgets** when running an inference engine in real systems.

**Core takeaway:** logic programming focuses on **facts, relations, and rules used to deduce conclusions**. Inference engines use **variable unification** to match goals, combine **AND** conditions, try **OR** proof paths, and apply **backtracking, tabling, or fixed-point evaluation** to find solutions. Yet rule-level validity **does not guarantee real-world data accuracy**, failing to find a proof **is not automatically negation**, and declarative descriptions **do not automatically guarantee performance or termination**. Understanding **logical semantics, evaluation mechanics, and data boundaries** enables using this style responsibly across database queries, business rule engines, access control, graph analysis, and real-world computer science problems.
