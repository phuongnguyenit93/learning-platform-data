# Queries as Questions Seeking Satisfying Assignments

In logic programming, a query is usually written as a question: what values for the variables make all declared relations and rules simultaneously true? The execution engine searches for assignments that satisfy the question and returns them. The author states the conditions that must hold; the engine handles inference and search.

This perspective differs from writing a procedure instructing the machine how to traverse data step by step. A query such as `grandparent(alex, Who)` does not specify which intermediate person to look up first, which table to scan, or which data structure to use. It asks: which values of `Who` make the relation `grandparent(alex, Who)` hold given the declared facts and rules?

The idea of finding satisfying assignments appears in Prolog, Datalog, logic languages, and constraint programming. SQL can also be understood as querying for tuples of values satisfying conditions over relations. Each system has its own semantics and execution strategy, yet all help separate the question to answer from many search details.

## 1. Variables and assignments are central to queries

Consider a `parent(Parent, Child)` relation representing that one person is a parent of another. We can declare the facts:

```prolog
parent(alex, bea).
parent(alex, chris).
parent(bea, dana).
parent(chris, eli).
```

In Prolog, lowercase names like `alex` and `bea` are atoms (logical constants). Names starting with an uppercase letter or underscore like `Who`, `X`, and `_Child` are variables. A variable represents an unknown value to find.

The query:

```prolog
?- parent(alex, Who).
```

asks: who are the children of `alex`? The engine can return the assignments:

```text
Who = bea ;
Who = chris.
```

Each line is a substitution, i.e., a mapping from variables to values. Here, `Who` is bound to `bea` and `chris` in turn. When the user asks for the next answer, Prolog continues searching for another assignment if one exists.

If a query has no variables, it simply asks true/false:

```prolog
?- parent(alex, bea).
true.

?- parent(dana, alex).
false.
```

Queries with variables typically return assignments; queries with all arguments specified typically check whether a proposition can be derived. These are two uses of the same inference mechanism.

## 2. Facts, rules, and queries form a logic model

A basic logic program has three components:

- **Facts:** assertions declared as true, for example `parent(alex, bea).`
- **Rules:** relations derived from other relations, for example a person is a grandparent of another if they are a parent of that person's parent.
- **Query:** a question asking the engine to find assignments or verify a relation.

We can define the grandparent relation:

```prolog
grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).
```

Read the rule as: `X` is a grandparent of `Z` if there exists a person `Y` such that `X` is a parent of `Y` and `Y` is a parent of `Z`. The symbol `:-` means "holds if"; commas between goals represent conjunction (AND).

The query:

```prolog
?- grandparent(alex, Who).
```

can return:

```text
Who = dana ;
Who = eli.
```

The author does not have to manually iterate over each `parent` relation, hold an intermediate variable `Y`, and merge results in a loop. The rule describes the relation that must hold; the engine finds the assignments that make the entire rule body true.

## 3. Unification: finding assignments that make two expressions match

Unification is a central mechanism in many logic languages. The engine finds variable assignments so that two expressions become identical in structure and value.

For example:

```text
parent(alex, Who)
parent(alex, bea)
```

The two expressions match when assigning `Who = bea`. However, comparing:

```text
parent(alex, Who)
parent(chris, bea)
```

cannot unify because the first arguments differ (`alex` and `chris`).

Unification applies not only to atoms. It can unify multi-component structures:

```prolog
owns(alex, car(toyota, camry)).

?- owns(alex, car(Brand, Model)).
```

The result is `Brand = toyota`, `Model = camry`. The `car(...)` structure is matched by functor and arity, and the inner variables are bound accordingly.

When two variables are unified with each other, the engine can record that they must share the same value. When a variable is unified with a constant, the variable receives that value. If constraints cannot hold simultaneously, unification fails and the current search branch produces no answer.

## 4. Queries can contain multiple conditions

A question often requires multiple relations to hold simultaneously. In Prolog, commas express conjunction:

```prolog
employee(ann).
employee(binh).
knows(ann, sql).
knows(binh, sql).
schedule(ann, monday).
schedule(binh, monday).
on_leave(binh).

?- employee(Person),
   knows(Person, sql),
   schedule(Person, monday).
```

The query asks who is an employee, knows SQL, and is scheduled on Monday. Both `Person = ann` and `Person = binh` satisfy these three conditions. In the negation section below, we will add a rule to exclude people on leave from those available for work.

Semicolons express disjunction (OR):

```prolog
?- schedule(Person, monday) ; schedule(Person, friday).
```

The query finds people scheduled on Monday or Friday. A variable can receive multiple assignments; the same value can be derived through multiple branches. If a deduplicated result set is desired, appropriate collection and deduplication mechanisms such as `setof/3` in Prolog can be used.

In logic, the order of conditions in a conjunction does not change the mathematical meaning of AND. However, in traditional Prolog, goals are typically executed from left to right. Therefore, ordering can affect performance, termination, and sometimes observable behavior when a program uses negation or recursion. This is the difference between logical semantics and concrete execution strategy.

## 5. Unbound variables carry existential meaning

In a query, a variable can be understood as a value to find. For example:

```prolog
?- parent(alex, Child), parent(Child, Grandchild).
```

This query finds assignments for `Child` and `Grandchild` such that `alex` is a parent of `Child` and `Child` is a parent of `Grandchild`.

If we only care whether a grandchild exists, we can ask:

```prolog
?- parent(alex, Child), parent(Child, _).
```

In Prolog, each occurrence of the anonymous variable `_` is a fresh variable whose value does not need to be returned. Here, `_` simply indicates that a child of `Child` must exist. This notation illustrates existential meaning: there is some value satisfying the condition, even if the caller does not need to know what that value is. A variable whose name starts with an underscore, like `_Grandchild`, is still a named variable and can appear in results; it merely signals low interest or suppresses singleton warnings.

In predicate logic, a variable is existentially quantified when we say "there exists at least one value". Query variables in Prolog are commonly used to retrieve assignments satisfying the goal; variables appearing only inside a rule body can act as existential intermediate variables when defining a relation.

## 6. Recursive rules: querying transitive relations

Many relations span more than one step. For example, a person can be an ancestor of another across multiple generations. The ancestor relation can be defined using recursive rules:

```prolog
ancestor(X, Y) :- parent(X, Y).

ancestor(X, Y) :-
    parent(X, Z),
    ancestor(Z, Y).
```

The first rule is the base case: a direct parent is also an ancestor. The second rule says `X` is an ancestor of `Y` if `X` is a parent of `Z` and `Z` is an ancestor of `Y`.

Now, the query:

```prolog
?- ancestor(alex, Descendant).
```

can find descendants across one or more generations. The author describes the recursive definition; the engine applies the rules to find assignments.

Recursion requires a base case and termination analysis. Cyclic data or unsuitable goal ordering can cause a specific search strategy to loop infinitely or fail to return answers even when answers exist. Therefore, do not assume that writing logically valid rules ensures every engine will automatically find results efficiently in all configurations.

## 7. Datalog and fixed-point computation

Datalog is a relational logic language commonly using facts, rules, and queries. Unlike traditional Prolog, Datalog usually has set semantics and syntactic restrictions to better support finite inference, analysis, and optimization.

For example, graph edge facts:

```prolog
edge(a, b).
edge(b, c).
edge(c, d).
```

Reachability is defined by rules:

```prolog
reachable(X, Y) :- edge(X, Y).

reachable(X, Z) :-
    reachable(X, Y),
    edge(Y, Z).
```

The query `reachable(a, Node)` asks for nodes reachable from `a`. A Datalog engine can infer the `reachable` relation iteratively until no new facts are generated. The state where no new facts emerge is called the fixed point.

With a finite data domain and positive function-free Datalog rules, inference can terminate because the number of producible facts is finite. Once the fixed point is reached, the derived relation set is the result according to the program's semantics. The engine may choose top-down evaluation, bottom-up evaluation, or optimization techniques like semi-naive evaluation; strategies differ while preserving logical results.

## 8. Logic queries and SQL both find satisfying tuples

A logic question can take a form similar to an SQL query. With order data, suppose we have the relations `purchase_order(order_id, customer_id, status)` and `customer(customer_id, name)`. Finding names of customers with paid orders can be written in SQL:

```sql
SELECT DISTINCT c.name
FROM customer c
JOIN purchase_order o ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
```

In SQL, `SELECT` specifies values to return, `JOIN` combines relations, and `WHERE` specifies conditions. The database finds row tuples satisfying the conditions and returns the projection. In logic, we can express the same intent via relations:

```prolog
paid_customer(Name) :-
    customer(CustomerId, Name),
    purchase_order(_, CustomerId, paid).

?- paid_customer(Name).
```

The logic query asks for assignments of `Name` that make both the customer relation and the purchase order relation hold. The `_` ignores the order ID because the question does not need to return that field.

SQL typically uses bag (multiset) semantics, so duplicate rows can appear multiple times without `DISTINCT`. Basic Datalog typically uses set semantics, where each fact appears only once. Thus, two queries with identical conditions may differ in result multiplicity. When translating between models, determine whether the business cares about a set of unique values or occurrence counts.

## 9. Constraint programming: finding assignments that also satisfy domain constraints

In pure logic programming, unification mainly matches structure and values. Constraint programming extends this idea by allowing constraints on variable domains, such as requiring an integer variable to lie within a range, two variables to be distinct, or a sum to equal a given value.

For example, assigning three jobs to three machines, with each machine taking exactly one job:

```text
Variables:
  MachineA, MachineB, MachineC

Domains:
  each variable in {1, 2, 3}

Constraints:
  MachineA != MachineB
  MachineA != MachineC
  MachineB != MachineC
```

One solution could be `(MachineA=1, MachineB=2, MachineC=3)`. Other permutations are also solutions if no additional preference conditions exist. The query does not dictate which machine is assigned first; it asks for assignments satisfying the domains and constraints.

In Prolog with the CLP(FD) library, a concise example is:

```prolog
:- use_module(library(clpfd)).

assign(A, B, C) :-
    [A, B, C] ins 1..3,
    all_different([A, B, C]).

?- assign(A, B, C), labeling([], [A, B, C]).
```

`ins 1..3` declares the integer domain. `all_different` constrains the variables to take distinct values. `labeling` asks to find concrete values via a search strategy; prior to this step, the engine can keep domains partially unbound and propagate consequences of constraints.

This is an important distinction: constraints define valid solutions, whereas `labeling` and heuristics decide how solutions are explored. If an optimal solution is needed, an objective function or optimization mechanism must be added; stating constraints alone does not determine which solution is best.

## 10. Arithmetic constraints are not always immediate assignments

In standard Prolog, `is` evaluates an arithmetic expression when the right-hand side is already ground:

```prolog
?- X is 2 + 3.
X = 5.
```

However, `is` is not a general equation solver:

```prolog
?- 5 is X + 2.
```

This query raises an error if `X` is unbound when the right-hand expression is evaluated. Unification also does not automatically solve arithmetic: `X = 2 + 3` binds `X` to an expression structure rather than necessarily evaluating to `5`.

With CLP(FD), arithmetic relations can be expressed as constraints:

```prolog
?- X in 0..10, X #= Y + 2, Y in 1..5,
   labeling([], [X, Y]).
```

Here, the engine maintains constraints over integer domains and propagates them to narrow choices. When `labeling` is called, the solver finds concrete assignments. Expressing the relation with `#=` is more flexible than requiring immediate evaluation of one side in a fixed order.

## 11. Negation and non-existence conditions must follow proper semantics

In classical logic, negation is a logical operator. However, in executable logic languages like Prolog, `\+ Goal` usually represents negation as failure: `Goal` is considered untrue if the engine fails when attempting to prove it.

For example:

```prolog
on_leave(binh).

available(P, monday) :-
    employee(P),
    schedule(P, monday),
    \+ on_leave(P).

?- available(Person, monday).
Person = ann.
```

The rule states that an employee is considered available on Monday if they have a matching schedule and the engine cannot prove they are on leave. This uses negation as failure, not a proof that the negated proposition holds in every possible logical model.

Goal ordering and variable instantiation can affect the outcome of negation as failure. For instance, checking `\+ on_leave(P)` when `P` is unbound may not mean "find everyone not on leave" as beginners expect. Usually, variables should be bound by positive conditions before applying negation. Datalog may support stratified negation with variable safety conditions and evaluation strata; follow the specific system's rules.

If the business needs to assert "no record satisfies the condition", clearly define the domain under consideration and the meaning of missing data. The absence of a fact in the knowledge base may mean unknown rather than that the opposite has been confirmed.

## 12. How does the engine search?

A logic query can generate many inference branches. The engine must choose which rule to apply, which goal to prove first, which value to try, and when to backtrack.

In traditional Prolog, a common strategy is:

- Select the leftmost goal first.
- Try matching clauses in program order.
- Unify the goal's arguments with the clause head.
- Continue proving goals in the body.
- If a branch fails, backtrack to try another clause or assignment.

This strategy is commonly described as SLD resolution with depth-first search and clause ordering. It is the concrete execution mechanism of many Prolog systems, not the entirety of the mathematical meaning of logic relations.

In constraint solvers, the engine may propagate constraints before branching. When selecting values, the solver uses heuristics such as choosing the variable with the smallest domain, choosing the least constraining value for other variables, or splitting domains into intervals. These decisions affect speed and the order in which solutions are found.

In Datalog, the engine may evaluate bottom-up and iterate to a fixed point. In SQL, the query planner selects join order, indexes, and data access algorithms. Each engine has a different strategy; what matters is that the final result obeys query semantics and the guarantees the application requires.

## 13. Solution sets differ from discovery order

If a query has multiple valid assignments, the solution set is the core logical content. The order in which the engine finds them is usually an implementation detail, unless the language or application commits to a specific order.

For example, with three interchangeable machines, a solver may find `(1,2,3)` first or `(3,1,2)` first depending on heuristics and domain ordering. If the application only needs any valid assignment, this may not matter. If it needs to prefer the lowest-cost machine, add cost data and an optimization objective. If reproducible results are required, define tie-breaking rules instead of relying on whichever solution happens to be found first.

Some logic systems return results in search-strategy order; some engines may parallelize or optimize in ways that alter ordering. Do not treat the display order from a test run as a contract unless the system documentation guarantees it.

## 14. When do logic queries fail to terminate or become too costly?

Declarativity does not automatically guarantee that queries terminate quickly. A recursive rule can create cycles, a search branch can go on indefinitely, overly large value domains can create an enormous solution space, or unsafe negation can make results hard to interpret.

For example, the rule:

```prolog
loop :- loop.
```

lacks a base case, creating an infinite recursive call. A query trying to prove `loop` may never fail or succeed under a standard depth-first strategy.

Control measures include:

- Designing rules with clear data domains and base cases.
- Bounding variable domains in constraint programming when business rules allow.
- Using evaluation strategies suited to recursion and cyclic graphs.
- Monitoring limits on time, memory, or search nodes.
- Reading solver termination status to distinguish satisfiable, unsatisfiable, and inconclusive results.
- Measuring on representative data instead of extrapolating performance solely from small examples.

With finite Datalog and suitable semantics, fixed-point evaluation generally guarantees termination when the set of producible facts is finite. With general Prolog or constraint solvers with unbounded domains, do not assume that guarantee by default.

## 15. Testing questions and logic models

Testing should verify both facts/rules and query semantics:

| Case | What to verify |
|---|---|
| Exactly one assignment | Query returns the correct substitution |
| Multiple assignments | No solutions missed and no unintended duplicates outside desired semantics |
| No solutions | Engine reports failure/unsatisfiability according to the API |
| Fully bound variables | Query behaves as a true/false check |
| Multi-condition rules | All conditions must hold, not just a single branch |
| Recursive data | Results include both direct and transitive relations as defined |
| Cycles | No unintended infinite loops; handled properly by the engine |
| Negation | Variable domains and missing-data assumptions are explicitly stated |
| Constraints | Every returned solution satisfies domains and constraints; optimal status is distinguished from feasible |

For small problems, all assignments can be enumerated manually as an oracle and compared against the engine output. For large problems, verify that every returned solution satisfies all constraints, and verify completeness or proof status according to the solver's capabilities. Do not check only the first solution if the requirement is to list all solutions.

## 16. How to formulate a good query

Before writing a query, answer these questions:

1. **Which variables need to be found?** Which values must appear in the answer?
2. **Which facts are known?** What base data is assumed true?
3. **Which rules define the relations?** From what conditions are compound relations derived?
4. **How do conditions combine?** Must goals hold simultaneously, or does only one branch need to hold?
5. **Are domain constraints needed?** Do variables belong to a finite set, need to be distinct, or satisfy arithmetic relations?
6. **Are all solutions needed or just one?** If multiple solutions exist, is there an objective or tie-breaking rule?
7. **What guarantees does the engine provide?** Is the result a feasible solution, proven optimal, unsatisfiable, or inconclusive?

Viewing a query as a question seeking satisfying assignments helps authors focus on the relations that must hold and the values to find. Facts provide base data, rules define inference logic, constraints bound the solution space, and queries specify what the user wants to know. The engine can choose how to unify, propagate, branch, and search within the system's semantics. Separating valid conditions from search strategies makes programs easier to explain, test, and evolve in execution.
