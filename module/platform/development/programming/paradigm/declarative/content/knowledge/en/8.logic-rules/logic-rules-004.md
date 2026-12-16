# Unification, Variable Substitution, and Inference Results

In **Declarative Programming**, logic programming describes facts, relations, and rules so that the engine determines how to prove a query. The core mechanism enabling the engine to connect a query with facts and rules is **unification**. When two expressions share the same structure and can be made identical by substituting variables, the engine produces a **substitution**. These substitutions continue to be applied throughout the inference process to produce query results.

For example, the query `works_in(Person, engineering)` can match the fact `works_in(an, engineering)`. The engine unifies the two expressions and finds the substitution `Person = an`. If there is also a fact `works_in(binh, engineering)`, the same query can find another solution `Person = binh`. Inference results can therefore be a single solution, multiple solutions, or no solution.

~~~mermaid
flowchart TD
    A[Query / goal] --> B[Select matching fact or rule]
    B --> C[Standardize apart rule variables]
    C --> D{Unification succeeds?}
    D -->|No| E[Try another clause / backtrack]
    D -->|Yes| F[Create substitution]
    F --> G[Apply substitution to remaining goals]
    G --> H{More subgoals?}
    H -->|Yes| B
    H -->|No| I[Answer with substitutions for query variables]
    E --> J{More choices?}
    J -->|Yes| B
    J -->|No| K[Query fails]
~~~

Unification explains how the engine matches structures; substitution records the discovered variable bindings; inference combines those substitutions across multiple steps until the goal is proved or choices are exhausted.

## 1. Term: expressions that can be unified

In Prolog, the object of unification is a **term**. A term can take the following main forms:

- **Variable:** an identifier starting with an uppercase letter or underscore, e.g., `Person`, `X`, `_Value`.
- **Atom (symbolic constant):** a name starting with a lowercase letter or enclosed in single quotes, e.g., `an`, `engineering`, `'New York'`.
- **Number:** e.g., `10`, `3.14`.
- **Compound term:** a functor accompanied by a fixed number of arguments, e.g., `works_in(an, engineering)`, `point(3, 5)`.
- **List:** list syntax such as `[an, binh, chi]`, represented using structured terms.

For example:

~~~prolog
employee(an).
works_in(an, engineering).
point(3, 5).
team([an, binh, chi]).
~~~

In `works_in(an, engineering)`, the functor is `works_in`, the arity is 2, and `an` and `engineering` are the two arguments. Two compound terms can unify only if they have the same functor and the same arity, and their corresponding arguments can also unify.

## 2. Unification: finding a way to make two terms identical

**Unification** is the process of finding a variable substitution such that two terms become identical in structure and value after applying the substitution.

Let the two terms be `s` and `t`, and the substitution be `θ`. The unification condition can be written:

\[
s\theta = t\theta
\]

The notation `sθ` denotes applying substitution `θ` to term `s`. If such a substitution exists, the two terms unify; otherwise, unification fails.

For example:

~~~prolog
?- works_in(Person, Department) = works_in(an, engineering).
Person = an,
Department = engineering.
~~~

The two terms share the functor `works_in/2`. The first argument unifies by binding `Person` to `an`; the second argument binds `Department` to `engineering`.

Another example:

~~~prolog
?- pair(X, 2) = pair(an, Y).
X = an,
Y = 2.
~~~

Arguments are compared by position. The outermost structures match, so the engine proceeds to unify each pair of corresponding arguments.

### Unification differs from one-way pattern matching

Unification is symmetric: both terms may contain variables to bind. For example, `pair(X, 2)` can unify with `pair(an, Y)` by binding both `X` and `Y`. Pattern matching in many languages typically uses a pattern with variables to inspect an already-evaluated value; it generally binds variables only in the pattern in one direction. Therefore, unification should not be viewed simply as ordinary pattern matching.

### Cases where unification fails

Unification fails when there is a structural or value conflict:

~~~prolog
?- employee(an) = student(an).
false.

?- point(3, 5) = point(3, 6).
false.

?- pair(an, binh) = pair(an).
false.

?- an = binh.
false.
~~~

The causes are, respectively, different functors, different values in the second argument, different arities, and two different atoms. Once there is a conflict at any position, no substitution can make the two terms identical overall.

### A variable can unify with a complex term

A variable does not unify only with an atom or a number; it can be bound to a compound term:

~~~prolog
?- Result = order(102, customer(an), paid).
Result = order(102, customer(an), paid).
~~~

After unification, `Result` represents the entire structure. If the query continues using `Result`, the engine can match individual components of that structure against other terms.

## 3. Substitution: recording variable replacements

A **substitution** is a mapping from variables to terms. It describes the values or structures the engine has found for variables during unification.

For example, the substitution:

\[
\theta = \{X \mapsto an,\; Y \mapsto engineering\}
\]

means replacing `X` with `an` and `Y` with `engineering`. Applying the substitution to:

~~~prolog
works_in(X, Y)
~~~

yields:

~~~prolog
works_in(an, engineering)
~~~

A substitution can also map a variable to another variable or a term containing variables:

\[
\theta_1 = \{X \mapsto f(Y),\; Z \mapsto Y\}
\]

Then `p(X, Z)` becomes `p(f(Y), Y)` after substitution. The variable `Y` still has no concrete value; it is simply linked within the structure.

### Applying and composing substitutions

In multi-step inference, the engine may discover substitutions at different points. Later substitutions must be applied consistently to earlier results.

For example:

- The first step finds `θ1 = {X ↦ f(Y)}`.
- The next step finds `θ2 = {Y ↦ an}`.
- Applying the new substitution to the previous structure yields `X = f(an)`.

The composed substitution can thus be represented as `{X ↦ f(an), Y ↦ an}`. When presenting normalized substitutions, intermediate variables have been replaced by newly discovered values from later steps.

Algorithmically, substitution composition order must be defined consistently. Conceptually, the key is not to stop at a single step's substitution: apply them throughout the remaining goals so the final answer reflects the entire inference chain.

### Substitution is not imperative assignment

In imperative programming, assignment typically mutates the value of an updatable variable. In Prolog, once a logic variable is unified, it is bound to a term in the current inference branch. Logic variables are not reassigned repeatedly like mutable variables in Java.

For example, after:

~~~prolog
X = an,
X = binh.
~~~

the first goal binds `X` to `an`; the second goal cannot simultaneously bind the same variable to `binh`, so the entire goal fails. The engine can backtrack to a previous choice point and restore the binding state to try another branch.

## 4. Most General Unifier: the most general unifying substitution

When two terms can unify, multiple substitutions may make them identical. The **Most General Unifier (MGU)** is the most general unifier: it adds only the constraints strictly necessary for the two terms to match, without arbitrarily fixing values for variables that do not yet need to be constrained.

Consider:

~~~prolog
?- pair(X, Y) = pair(an, Z).
~~~

An MGU is:

\[
\theta = \{X \mapsto an,\; Y \mapsto Z\}
\]

This substitution suffices to make both terms equal:

~~~prolog
pair(an, Z) = pair(an, Z)
~~~

We do not need to decide whether `Z` is `binh` or some other concrete atom. Those values can be determined by subsequent goals.

A more specific substitution such as `{X ↦ an, Y ↦ binh, Z ↦ binh}` also makes the two terms equal, but it adds an unrequested constraint. Hence, it is not an MGU.

For finite first-order terms, if an MGU exists, it is unique up to variable renaming (renaming apart). This property is important because the engine can use the MGU to continue inference while preserving all possible general solutions.

## 5. Conceptual unification algorithm

A unification algorithm can be understood through these steps:

1. Compare the two terms to unify.
2. If they are identical, continue with the next pair of terms.
3. If one side is a variable, check unification conditions and create a binding from that variable to the other term.
4. If both are compound terms, check functor and arity; if they match, add each pair of corresponding arguments to the worklist.
5. If a conflict in atom, number, functor, or arity is encountered, report failure.
6. If occurs check is enabled, reject binding a variable to a structure containing that variable itself.
7. When all term pairs are processed, return the unifying substitution.

Example unification:

~~~prolog
f(X, g(Y), Y) = f(an, g(binh), binh)
~~~

The engine checks step by step:

- Outermost functor is `f/3` in both.
- `X` unifies with `an`.
- `g(Y)` unifies with `g(binh)`, so `Y` is bound to `binh`.
- The third arguments are `Y` and `binh`; the substitution just found makes them identical.

The result is `{X ↦ an, Y ↦ binh}`.

## 6. Occurs check and cyclic terms

When unifying variable `X` with term `f(X)`, we encounter a situation where a variable appears inside the very term assigned to it:

~~~prolog
?- X = f(X).
~~~

If the term model is ordinary finite trees, it is impossible to construct a finite tree for `X` that both equals `f(X)` and contains itself. The **occurs check** detects this and rejects the unification.

~~~prolog
?- unify_with_occurs_check(X, f(X)).
false.
~~~

In many Prolog implementations, ordinary unification omits the occurs check by default due to checking overhead. In that case, `X = f(X)` may create a cyclic term (rational tree) instead of failing. This behavior is implementation-dependent and can affect term traversal, printing, or serialization operations.

Therefore:

- If the model allows only finite terms, use unification with occurs check or an engine that enforces that rule.
- If the implementation supports rational trees, understand which operations handle cyclic terms safely.
- Do not assume all Prolog engines share the same default behavior for recursive unification.

## 7. Distinguishing related Prolog operators

Several operators look similar but have different semantics:

| Operator | Meaning | Can it bind variables? |
|---|---|---|
| `=/2` | Attempts to unify two terms | Yes |
| `==/2` | Checks whether two terms are already structurally and variably identical | No |
| `\=/2` | Succeeds if two terms cannot unify at the time of the call | Creates no bindings |
| `dif/2` | Establishes a disequality constraint between two terms, potentially delaying the check | May attach a constraint |
| `is/2` | Evaluates the arithmetic expression on the right, then unifies the result with the left | May bind a variable on the left |
| `=:=/2` | Compares the numeric values of two expressions | Not used to bind variables |

For example:

~~~prolog
?- X = an.
X = an.

?- X == an.
false.

?- X = an, X == an.
X = an.

?- X \= an.
false.

?- X is 2 + 3.
X = 5.

?- 2 + 3 =:= 5.
true.
~~~

`X = an` binds the variable. Conversely, `X == an` only checks whether `X` is already the term `an`; if `X` is still unbound, the check fails. `X \= an` also fails when `X` is unbound because the two terms can still unify. To defer a disequality condition, use `dif(X, an)` in systems supporting this constraint.

`is/2` is not a two-way algebraic solver. It evaluates the arithmetic expression on the right-hand side; variables appearing in that expression must have numeric values at evaluation time. `=:=/2` compares two values after arithmetic evaluation, whereas `=/2` compares term structure via unification.

## 8. From unification to resolution

Unification is the mechanism for matching two terms. To derive conclusions, the engine also needs **resolution**: selecting a goal, finding a fact or rule whose head matches the goal, unifying them, and replacing the goal with the conditions in the rule's body.

For definite clauses, Prolog commonly uses **SLD resolution** (Selective Linear Definite-clause resolution). At a simplified level:

1. Take the goal to prove.
2. Select a subgoal from the current goal list.
3. Select a clause whose head can unify with the subgoal.
4. Standardize apart the clause's variable names to avoid colliding with the query or previously used clauses.
5. Compute the MGU and apply the substitution to the remaining goals.
6. Replace the selected goal with the clause's body.
7. Repeat until the goal list is empty or no matching clause remains.

When the goal list is empty, a proof is complete. The accumulated substitutions produce the answers for the variables in the original query.

## 9. Standardizing rule variables before use

Each time a rule is used in an inference step, its variables must be treated as fresh variables, independent of identically named variables in other uses. This is called **standardizing apart** (renaming variables to keep them distinct).

Example rule:

~~~prolog
ancestor(X, Y) :- parent(X, Z), ancestor(Z, Y).
~~~

On first use, the engine may treat the variables as `X1`, `Y1`, `Z1`. On the next use in a recursive step, the engine creates `X2`, `Y2`, `Z2`. These names merely illustrate fresh variables; implementations do not necessarily print them.

Without standardizing apart, the `Z` of a recursive call could be confused with the `Z` of an earlier call, entangling unrelated bindings and altering inference results.

Variable scope in Prolog is per clause or query. Two clauses sharing the variable name `X` do not share the same logical variable.

## 10. Tracing inference: finding someone's ancestors

Consider the data:

~~~prolog
parent(mai, lan).
parent(lan, minh).
parent(minh, nam).

ancestor(X, Y) :- parent(X, Y).
ancestor(X, Y) :- parent(X, Z), ancestor(Z, Y).
~~~

Query:

~~~prolog
?- ancestor(mai, Who).
~~~

The first rule allows deriving direct ancestors. The second rule allows deriving ancestors through an intermediate generation. The engine can find solutions according to clause order and Prolog's search strategy.

### An inference branch finding Who = nam

To see the role of unification and substitution, examine the branch using the recursive rule:

**Step 1 — Initial goal**

~~~prolog
ancestor(mai, Who)
~~~

Select the recursive rule with variables standardized apart:

~~~prolog
ancestor(X1, Y1) :-
    parent(X1, Z1),
    ancestor(Z1, Y1).
~~~

Unification between the head and goal produces the substitution:

\[
\theta_1 = \{X1 \mapsto mai,\; Y1 \mapsto Who\}
\]

Replace the goal with the body after applying the substitution:

~~~prolog
parent(mai, Z1),
ancestor(Z1, Who)
~~~

**Step 2 — Proving parent(mai, Z1)**

Select the fact `parent(mai, lan)`. The two terms unify with:

\[
\theta_2 = \{Z1 \mapsto lan\}
\]

The remaining goal becomes:

~~~prolog
ancestor(lan, Who)
~~~

**Step 3 — Applying the recursive rule again**

Standardize the rule to fresh variables `X2`, `Y2`, `Z2`. Unification with `ancestor(lan, Who)` produces:

\[
\theta_3 = \{X2 \mapsto lan,\; Y2 \mapsto Who\}
\]

New goals:

~~~prolog
parent(lan, Z2),
ancestor(Z2, Who)
~~~

The fact `parent(lan, minh)` unifies with the first goal, yielding `Z2 = minh`. The remaining goal becomes `ancestor(minh, Who)`.

**Step 4 — Using the base rule**

Standardize the base rule to:

~~~prolog
ancestor(X3, Y3) :- parent(X3, Y3).
~~~

Unification with `ancestor(minh, Who)` yields `X3 = minh`, `Y3 = Who`. Remaining body:

~~~prolog
parent(minh, Who)
~~~

The fact `parent(minh, nam)` unifies successfully and yields `Who = nam`. No goals remain to prove, so this branch succeeds.

The final substitution applied to the initial query variable gives the answer:

~~~text
Who = nam
~~~

Internal variables `X1`, `Y1`, `Z1`, `X2`, ... do not need to appear in the final answer. The engine returns only substitutions relevant to the variables the user asked about.

### Other solutions and backtracking

For the query `ancestor(mai, Who)`, there are also the direct solution `Who = lan` and the solution `Who = minh`. When the user requests the next solution, Prolog backtracks to the previous choice point, restores the corresponding bindings, and tries another clause or fact.

An interactive session may display:

~~~text
Who = lan ;
Who = minh ;
Who = nam.
~~~

Answer ordering depends on clause order, fact order, and the engine's search strategy. If the application needs results in a specific business order, sort or normalize at the appropriate layer rather than relying on default inference order.

## 11. Inference outcomes: success, failure, and multiple solutions

A logic query can produce three situations:

- **Success with no variables to return:** the goal is proved, e.g., `?- employee(an).` returns `true`.
- **Success with substitutions:** the engine finds values for query variables, e.g., `Person = an`.
- **Failure:** no clause/fact can prove the goal within the current data and rules.

A query can have multiple solutions. Each solution corresponds to a proof branch and a substitution for the query variables. As the engine continues backtracking, it finds the remaining branches.

When no branches remain, the query ends with failure on the request for the next solution. That does not mean the engine has proved the classical logical negation of the goal; it only means no proof was found given the current data, rules, and execution strategy.

### Returned substitutions contain only query variables

Suppose the query is:

~~~prolog
?- ancestor(mai, Who).
~~~

During inference, the engine creates many internal variables to apply rules. However, the result the user wants is the value of `Who`. Those internal variables are hidden from the answer because they only serve the proof.

If the query has no variables:

~~~prolog
?- ancestor(mai, nam).
~~~

the engine only needs to return success or failure. There are no variables to output, even though many substitutions occur internally.

## 12. Unification differs from constraint solving

Unification seeks to make two terms structurally identical. It does not automatically solve an inequality or arithmetic equation in the general sense.

For example:

~~~prolog
?- X = 2 + 3.
X = 2+3.
~~~

With `=/2`, `X` is bound to the compound term `2+3`; the arithmetic expression is not evaluated to 5.

To evaluate arithmetic:

~~~prolog
?- X is 2 + 3.
X = 5.
~~~

To constrain arithmetic relations in a constraint system like CLP(FD), one can write:

~~~prolog
:- use_module(library(clpfd)).

?- X + Y #= 10, X in 1..9, Y in 1..9, labeling([], [X, Y]).
~~~

The constraint `#=/2` describes an arithmetic relation between variables and can be propagated before concrete values are chosen. `labeling` asks the solver to find values satisfying the domains and constraints. That is the job of a constraint solver, distinct from unifying two terms structurally.

| Mechanism | Question it answers |
|---|---|
| Unification | Can two terms become identical by binding variables? |
| Arithmetic evaluation | What is the numeric value of an expression? |
| Constraint propagation/solving | Which values in the domains can simultaneously satisfy the constraints? |
| Resolution | Which facts and rules can prove the goal? |

These mechanisms can work together in a logic program, but their semantics should not be confused.

## 13. Search strategies and limits of inference

Unification can find valid substitutions, yet that does not guarantee the engine will find every solution in finite time. It also depends on goal selection strategy, clause order, fact order, and recursion structure.

Traditional Prolog commonly uses:

- Leftmost subgoal selection.
- Trying clauses in order of appearance.
- Depth-first search.
- Backtracking when a branch fails or when the user asks for the next solution.

This strategy is simple and effective for many problems, yet an infinite recursive branch can prevent the engine from backtracking to another branch that has a solution. For example, placing a recursive rule before a base rule in certain relation definitions can cause the search to recurse forever.

Several techniques help keep this under control:

- Design rules with a base case and a recursion direction moving toward a stopping condition.
- Order goals so variables are bound before being used in checks or data lookups.
- Avoid creating unnecessary cycles in graph relations, or use a visited set when the model requires traversing finite graphs.
- Use tabling/memoization if supported by the engine and appropriate for the problem, to avoid recomputing the same goal.
- Test solution counts and termination behavior on cyclic data, empty data, and deep branches.

## 14. Reading and debugging unification

When a query produces unexpected results, check in order:

1. **Functor and arity:** are the predicate name and argument count right?
2. **Argument order:** do relations follow the same positional convention?
3. **Where variables were bound:** did a substitution from an earlier goal unexpectedly ground or constrain a variable?
4. **Were rules standardized apart:** do recursive calls use independent variables?
5. **Occurs check:** are there cyclic structures or unexpected recursive terms?
6. **Goal ordering:** is a check running before a variable has been bound?
7. **Backtracking:** is the engine skipping a branch due to search order, cut, or other control flow?
8. **Answer scope:** which variables belong to the original query and which are purely internal?

You can shrink the example down to a few facts and a single rule to observe unification directly. Then add conditions into the body one by one to pinpoint the exact step causing the query to fail.

## 15. Testing unification and inference results

A good test suite should cover:

- Two identical terms: unify with an empty substitution.
- A variable with an atom, number, or compound term: produces the expected binding.
- Compound terms with the same functor/arity differing in one argument: test unification success or failure.
- Different functor or arity: must fail.
- The same variable appearing in multiple positions: verify bindings are consistent.
- Occurs check cases: distinguish finite terms from rational trees depending on the engine.
- Queries with one, multiple, or zero solutions.
- Recursive rules with long paths, isolated nodes, and cycles.
- Changing facts: verify answers update or recompute properly.

Simple test case examples:

~~~prolog
% Success: bind a variable to an atom
?- X = an.
X = an.

% Success: two compound terms can match
?- pair(X, 2) = pair(an, Y).
X = an,
Y = 2.

% Failure: different functors
?- employee(an) = student(an).
false.

% Failure: the same variable cannot simultaneously be two different atoms
?- pair(X, X) = pair(an, binh).
false.
~~~

For systems that must explain decisions, record the rules used, subgoals, and substitutions that produced the conclusion. Such trace/provenance lets operators see which facts and rules led to a result instead of seeing only the final answer.

## 16. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Unification is variable assignment | Unification finds a substitution making two terms identical; logic variables are bound within an inference branch. |
| `X = 2 + 3` automatically computes 5 | `=/2` unifies terms; use `is/2` to evaluate arithmetic expressions. |
| Every unifying substitution is an MGU | An MGU is the most general unifier, adding no unnecessary constraints. |
| The same variable name in two rules is the same variable | Each clause has its own variable scope; when applying a rule, variables are standardized apart. |
| Two compound terms only need the same predicate name | They must also have the same arity and every pair of arguments must unify. |
| Prolog always performs an occurs check | Many implementations omit the occurs check in default unification and may support rational trees. |
| Unification automatically solves any equation | Unification matches term structure; solving arithmetic constraints belongs to a constraint solver. |
| Finding no solution means the goal is definitely false in reality | Results depend on facts, rules, the closed-world assumption, and the engine's search capabilities. |
| Having an MGU guarantees the query terminates | An MGU only resolves a single term-matching step; the overall search can still recurse deeply or fail to terminate. |

## 17. Self-check questions

Given the facts and rules:

~~~prolog
parent(mai, lan).
parent(lan, minh).
parent(minh, nam).

ancestor(X, Y) :- parent(X, Y).
ancestor(X, Y) :- parent(X, Z), ancestor(Z, Y).
~~~

Answer these questions:

- Which substitutions for `Who` can the query `ancestor(mai, Who)` return?
- When unifying `ancestor(mai, Who)` with the head of the recursive rule, which variables are bound and what subgoals are generated?
- Why must a recursive rule's variables be standardized apart on each invocation?
- What substitution is the MGU when unifying `pair(X, Y)` with `pair(an, Z)`?
- Why does `X = f(X)` relate to the occurs check?
- How do `X = 2 + 3`, `X is 2 + 3`, and `2 + 3 =:= 5` differ?
- If an edge creating a cycle is added to graph data, what problem can a depth-first search strategy run into?

By understanding unification as term matching, substitution as a record of variable bindings, and resolution as replacing goals with conditions to prove, we can read how an engine generates answers from facts and rules. This forms the basis for analyzing logic programs, tracing inference bugs, and understanding the boundary between unification, arithmetic evaluation, and constraint solving.
