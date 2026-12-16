# Facts, Relations, and Inference Rules

In **Declarative Programming**, logic programming describes knowledge using facts, relations, and rules. The author declares what is true and what conditions allow a conclusion to be derived; the inference engine finds matching conclusions when queried. This approach differs from writing step-by-step sequential code to traverse data and update results manually.

The three foundational concepts can be understood as follows:

- **Fact:** a specific proposition supplied as data, for example "An is an employee" or "An manages Binh".
- **Relation:** a way of organizing facts into named associations with a fixed number of arguments, for example `employee(an)` or `manages(an, binh)`.
- **Rule:** a description of the conditions under which another proposition is considered true, for example "X is a colleague of Y if X and Y work in the same department".

When combined, facts provide base data, relations represent data structure, and rules describe knowledge that can be derived from that data. A query poses a goal to verify or solve. The engine applies inference rules to produce answers.

```mermaid
flowchart TD
    F[Facts: known facts] --> E[Inference engine]
    R[Rules: inference conditions] --> E
    Q[Query: question to answer] --> E
    E --> D[Derived facts: inferred facts]
    E --> A[Answers: query results]
```

## 1. Fact: describing what is known

A **fact** is a specific proposition, usually containing no unbound variables. In Prolog, a fact is written as a clause ending with a period:

```prolog
employee(an).
employee(binh).
employee(chi).

works_in(an, engineering).
works_in(binh, engineering).
works_in(chi, finance).
```

The facts above represent three people who are employees and each person's department. Each fact is an assertion about data. `employee(an)` states that the relation `employee` holds for the argument `an`; `works_in(an, engineering)` states that An works in the engineering department.

Facts are often called base facts or asserted facts. They may come from data files, databases, application events, or be entered directly in the program. In a real system, it is necessary to determine the origin, timestamp, and update permissions of facts to know whether they remain trustworthy.

### A fact is not a rule

`employee(an).` asserts a concrete fact. Meanwhile, a rule can describe how to derive `colleague(an, binh)` from facts about departments. Facts are the input data for inference; rules are the knowledge specifying the relationship between data and conclusions.

Facts can be added, modified, or deleted when the real world changes. If Binh transfers departments, the fact `works_in(binh, engineering)` needs to be updated accordingly. If stale data remains, the engine may derive conclusions that are no longer true. Therefore, result quality depends on both the accuracy and freshness of facts.

## 2. Relation: representing connections between objects

A **relation** is a predicate with a name and a fixed number of arguments. The number of arguments is called its **arity**. For example:

| Expression | Meaning | Arity |
|---|---|---:|
| `employee(an)` | An is an employee | 1 |
| `works_in(an, engineering)` | An works in engineering | 2 |
| `reports_to(binh, an)` | Binh reports to An | 2 |
| `meeting(room_a, monday, 9)` | Meeting in room A on Monday at 9 o'clock | 3 |

The relation name and argument positions together determine the meaning of a fact. For instance, `reports_to(binh, an)` differs from `reports_to(an, binh)` if the convention is that the first argument is the direct report and the second argument is the manager.

In Prolog, predicate names usually start with a lowercase letter; constants (atoms) such as `an` and `engineering` are also written in lowercase. Variables start with an uppercase letter or an underscore, such as `Person`, `Department`, `_Value`.

```prolog
works_in(an, engineering).
works_in(binh, engineering).
works_in(chi, finance).
```

The three facts above all belong to the relation `works_in/2`, meaning the predicate named `works_in` has two arguments. You can think of them like tuples in a relational table, but in logic, relations are also objects for reasoning and combining with rules.

### Unary, binary, and n-ary relations

- A unary relation describes a property of one object: `student(lan)`.
- A binary relation describes a connection between two objects: `enrolled_in(lan, databases)`.
- An n-ary relation describes an event with multiple components: `teaches(mai, databases, semester_1)`.

An n-ary relation can be split into multiple smaller relations if that clarifies the model, while keeping enough information so the meaning of the event is not lost. Conversely, packing unrelated information into an overly broad predicate makes rules hard to read and error-prone.

## 3. Rule: describing conditions to derive new facts

A **rule** states that a conclusion holds when all conditions in the body of the rule are satisfied. In Prolog, a rule has the form:

```prolog
head :- body.
```

You can read `:-` as "if". The left side is the **head** (conclusion); the right side is the **body** (conditions). Goals in the body are separated by commas, representing logical conjunction (AND): all conditions must hold.

For example, two people are colleagues if they work in the same department and are two different people:

```prolog
colleague(X, Y) :-
    works_in(X, Department),
    works_in(Y, Department),
    X \= Y.
```

The rule states that `colleague(X, Y)` holds if there exists a `Department` such that both `X` and `Y` work in that department, and `X` and `Y` cannot unify at the time of evaluation. In this rule, the two preceding `works_in` goals bind concrete values from facts, so `X \= Y` checks two already-bound people. With the declared facts, the engine can derive `colleague(an, binh)` and `colleague(binh, an)`.

In Prolog, `\=/2` is **non-unifiability at call time**, not a deferred inequality constraint. If `X \= Y` is called while both are still unbound variables, the goal fails because they can still unify. When you need to constrain two terms to be different and have that condition checked as variables become bound later, you can use `dif(X, Y)` if the implementation supports it.

Conclusions derived from rules and facts are often called **derived facts**. They do not necessarily have to be stored as new data rows; the engine can compute them at query time.

### A rule can have multiple conditions

```prolog
eligible_for_bonus(Person) :-
    employee(Person),
    completed_training(Person),
    performance_score(Person, Score),
    Score >= 80.
```

A person is eligible for a bonus if they are an employee, have completed training, and have a performance score of at least 80. This rule combines data from multiple relations. If one condition cannot be proved, the engine cannot prove the head via this rule.

### Multiple rules can derive the same relation

In Prolog, a predicate can have multiple clauses. For example, a person can be considered directly related if they are a manager or a teammate:

```prolog
related(Person, Other) :- manages(Person, Other).
related(Person, Other) :- member_of(Person, Team), member_of(Other, Team), Person \= Other.
```

Each clause is a different way to prove `related/2`. When queried, the engine tries the clauses according to the language's execution mechanism and can find multiple solutions.

## 4. Variables and queries: asking questions about data

A query is a goal that the program asks the engine to verify or find matching values for. In Prolog, a query usually starts with `?-`:

```prolog
?- employee(an).
```

If the fact `employee(an).` exists, the query succeeds. If no fact or rule can prove the goal, the query fails according to the system's inference mechanism.

Variables allow asking general questions:

```prolog
?- works_in(Person, engineering).
```

The engine may answer:

```text
Person = an ;
Person = binh.
```

The `;` symbol in an interactive Prolog shell usually requests the next solution. A query may have zero solutions, one solution, or multiple solutions.

### Variables represent unknown values

In the rule:

```prolog
manages(Manager, Employee) :-
    reports_to(Employee, Manager).
```

`Manager` and `Employee` are variables. The rule does not assert that a specific person manages another specific person; it describes the general relation between two objects based on `reports_to/2` data.

The query:

```prolog
?- manages(an, Who).
```

asks "Who does An manage?". The engine finds values of `Who` such that the goal can be proved.

A variable starting with `_` is an anonymous variable when written as `_` alone, or a named variable starting with `_` if it needs to be referenced multiple times. Each separate occurrence of `_` represents a value that does not need to be kept. For example:

```prolog
?- reports_to(Employee, _).
```

The query only asks whether an employee has a manager; it does not need to retrieve the manager's value.

## 5. Unification: matching expressions to find valid bindings

**Unification** is the mechanism of finding a variable substitution that makes two terms identical. This is the foundational operation Prolog uses to match queries with facts and rules.

For example, the goal `works_in(Person, engineering)` can unify with the fact `works_in(an, engineering)` via the substitution:

```text
Person = an
```

The second argument already matches (`engineering`), so no substitution is needed there. If the query is `works_in(Person, finance)`, An's fact does not match on the second argument; Chi's fact can match and produce `Person = chi`.

Unification is not imperative variable assignment. It finds a substitution that satisfies the structure of both terms. For example:

```text
pair(X, 2)  and  pair(an, Y)
```

can unify with `X = an` and `Y = 2`. However, `pair(X, X)` cannot unify with `pair(an, binh)` if `an` and `binh` are two different atoms.

In standard Prolog, unification can apply an **occurs check** to prevent a variable from being bound to a structure containing itself. Many Prolog implementations omit the occurs check by default in ordinary unification for performance reasons; this can produce cyclic terms (rational trees). When a strictly finite data model is required, understand the implementation's behavior or use unification with occurs check.

## 6. Inferring from facts and rules

The engine can combine facts and rules to prove goals. For example, consider the ancestor relation:

```prolog
parent(mai, lan).
parent(lan, minh).
parent(minh, nam).

ancestor(X, Y) :- parent(X, Y).
ancestor(X, Y) :- parent(X, Z), ancestor(Z, Y).
```

Two rules define `ancestor/2`:

- Base case: X is an ancestor of Y if X is a direct parent of Y.
- Recursive case: X is an ancestor of Y if X is a parent of Z and Z is an ancestor of Y.

The query:

```prolog
?- ancestor(mai, nam).
```

can succeed through the inference chain: Mai is a parent of Lan; Lan is a parent of Minh; Minh is a parent of Nam. The ancestor relation is derived across multiple steps even though no fact `ancestor(mai, nam)` was declared directly.

### Forward chaining

Forward chaining starts from known facts, applies rules to generate new facts, and continues until no new conclusions remain or a stopping condition is reached. This approach is useful when many conclusions need to be precomputed, a knowledge set needs to be maintained, or the system reacts to new data.

For example:

1. Fact `parent(mai, lan)` exists.
2. The base rule derives `ancestor(mai, lan)`.
3. Facts `parent(lan, minh)` and `ancestor(mai, lan)` exist.
4. The recursive rule derives `ancestor(mai, minh)`.

In deductive databases, initial facts are often called the **EDB (Extensional Database)**, while relations defined by rules form the **IDB (Intensional Database)**.

### Backward chaining

Backward chaining starts from the question to prove, then finds a rule with a matching head and turns the goal into subgoals. Prolog commonly uses backward chaining combined with SLD resolution (Selective Linear Definite clause resolution).

For the query `ancestor(mai, nam)`, the engine tries matching rules. If it uses the recursive rule, the goal is split into `parent(mai, Z)` and `ancestor(Z, nam)`. The engine finds a value for `Z` from facts, then continues proving the remaining goal.

| Aspect | Forward chaining | Backward chaining |
|---|---|---|
| Starts from | Known facts | Query/goal |
| Processing direction | Facts → new conclusions | Goal → conditions to prove |
| Useful when | Many conclusions must be computed or maintained | A specific set of questions must be answered |
| Main risk | May generate many unused conclusions | May recurse deeply or enter non-terminating search branches |

Both inference approaches can describe the same rule set while producing different execution strategies. The choice depends on query volume, data size, indexing capabilities, and update requirements.

## 7. Recursion in rules

Recursion allows defining relations of arbitrary length or depth. For example, finding paths in a graph:

```prolog
edge(a, b).
edge(b, c).
edge(c, d).
edge(a, e).

reachable(X, Y) :- edge(X, Y).
reachable(X, Y) :- edge(X, Z), reachable(Z, Y).
```

The first rule describes a direct path. The second rule describes a path through an intermediate node. The query `reachable(a, d)` can succeed via `a -> b -> c -> d`.

Recursion needs a base case to provide a logical stopping point. However, having a base case does not guarantee every query terminates: cyclic graphs, rule ordering, and search strategy can cause the engine to enter an infinite branch. Traditional Prolog typically uses depth-first search; a poorly ordered recursive rule can cause an infinite loop before finding a solution in another branch.

In Datalog or engines with set-oriented evaluation and fixed-point processing, recursion is typically executed by repeatedly applying rules until no new facts are generated. With a finite data domain and valid Datalog rules, this process can terminate in a finite number of iterations.

## 8. Distinguishing facts, relations, and rules through a study management example

Suppose a system needs to answer which students are eligible to take the final exam. Initial data:

```prolog
student(an).
student(binh).
student(chi).

enrolled(an, declarative_programming).
enrolled(binh, declarative_programming).
enrolled(chi, declarative_programming).

attendance(an, declarative_programming, 0.92).
attendance(binh, declarative_programming, 0.68).
attendance(chi, declarative_programming, 0.85).

completed_assignments(an, declarative_programming, 8).
completed_assignments(binh, declarative_programming, 9).
completed_assignments(chi, declarative_programming, 7).
```

The facts describe students, course enrollments, attendance rates, and completed assignment counts. The relations have different arities: `student/1`, `enrolled/2`, `attendance/3`, `completed_assignments/3`.

Rule determining eligibility:

```prolog
eligible_for_exam(Student, Course) :-
    student(Student),
    enrolled(Student, Course),
    attendance(Student, Course, Rate),
    Rate >= 0.80,
    completed_assignments(Student, Course, Count),
    Count >= 7.
```

Query:

```prolog
?- eligible_for_exam(Student, declarative_programming).
```

The engine can infer that An and Chi are eligible. Binh has an attendance rate below 80%, so Binh does not satisfy the rule despite completing many assignments.

The key point is that the 80% threshold and the minimum of 7 assignments live in the rule. If the policy changes, the rule or relevant policy parameter needs to be updated rather than editing every student fact. Facts describe concrete data, whereas rules describe policies applied to data.

## 9. Logic relations and SQL tables

A fact can be envisioned as a row in a table, a relation like a named table, and arity like the number of columns. For example:

```sql
CREATE TABLE works_in (
    person TEXT,
    department TEXT
);

INSERT INTO works_in VALUES
    ('an', 'engineering'),
    ('binh', 'engineering'),
    ('chi', 'finance');
```

SQL query:

```sql
SELECT a.person, b.person
FROM works_in AS a
JOIN works_in AS b
  ON a.department = b.department
WHERE a.person <> b.person;
```

can produce colleague pairs in the same department. The logic rule:

```prolog
colleague(X, Y) :-
    works_in(X, Department),
    works_in(Y, Department),
    X \= Y.
```

expresses a similar relation. However, SQL typically queries existing rows under multiset (bag) semantics; logic programming focuses on proving propositions and finding variable substitutions. Some logic systems treat facts as sets, while some engines have their own rules regarding duplicates and solution ordering.

## 10. Negation rules and the closed-world assumption

In databases and logic systems, it is important to distinguish "not known to be true" from "known to be false". A logic system may use the **closed-world assumption (CWA)**: if a fact cannot be proved from existing data and rules, the system treats that goal as false within the model's scope.

Prolog commonly provides `\+ Goal` with **negation as failure** semantics: if `Goal` cannot be proved, `\+ Goal` succeeds. This is not always equivalent to classical logical negation.

In particular, `\+ Goal` should be called when variables in `Goal` are sufficiently bound for the check to be meaningful. If a negated query still has free variables, the result may reflect execution order and search state rather than the intended "no such object exists" statement. In Datalog, safety conditions and stratified negation help clarify the data domain and meaning of negation.

For example:

```prolog
has_access(User) :- active_user(User), \+ suspended(User).
```

The rule states that an active user has access if they cannot be proved to be suspended. If suspension data has not been synchronized yet, the conclusion may be wrong relative to the real world. Therefore, for sensitive decisions such as authorization, ensure data is complete from an authoritative source and understand the engine's negation assumptions.

In Datalog, negation is often restricted by safety conditions and stratified negation to avoid cyclic negation dependencies that create ambiguous semantics. Do not introduce negation into rules without understanding how the system handles missing data and cyclic dependencies.

## 11. Safe rules and variable range

In database rule systems like Datalog, a rule typically must be **range-restricted/safe**: variables appearing in the head or inside negated conditions must be bound by positive relations in the body. This ensures the engine only considers a finite domain of values from known data rather than generating infinitely many ungrounded values.

For example:

```prolog
eligible(Person) :-
    student(Person),
    completed_training(Person).
```

`Person` appears in positive data relations, so it is restricted to known students. A rule with unbound free variables may be unsafe or lack executable meaning in some Datalog engines.

In general Prolog, free variables can be used in various ways, yet value domains and search behavior still need control. An overly general rule can generate vast numbers of solutions or fail to terminate.

## 12. Correctness, data freshness, and side effects

Rules are generally viewed as describing logical relationships between data and conclusions. When facts change, the set of conclusions can change accordingly. Some engines recompute everything; some engines support incremental maintenance to update affected conclusions.

For example, if Binh transfers to finance, updating `works_in(binh, engineering)` to `works_in(binh, finance)` changes the `colleague/2` conclusions. The system must retract old conclusions and compute new conclusions matching current data.

Inference itself can be pure, yet the surrounding application still has side effects: writing results to a database, sending notifications, updating access permissions, or triggering workflows. Separate computing conclusions from executing actions so behavior can be tested, explained, and controlled.

When rules depend on time, external data, or remote services, results also depend on the timing and state of those sources. Define data snapshots, validity windows, and policies for when a data source is unavailable.

## 13. How to test facts, relations, and rules

Testing a logic system should cover base data, individual relations, and inference paths:

1. **Check facts:** verify data is accurate, complete, free of unexpected duplicates, and has a clear source.
2. **Check arity and argument positions:** ensure predicates are used consistently; swapping two argument positions can alter meaning.
3. **Test basic rules:** use a small set of facts to verify each condition and conclusion.
4. **Test combined rules:** verify conclusions are derived only when all required conditions hold.
5. **Test multiple solutions:** verify the engine finds all matching values when a query expects multiple results.
6. **Test negation:** test cases where facts are present, absent, and unsynchronized to understand the closed-world assumption.
7. **Test recursion:** test short paths, long paths, isolated nodes, and cycles to detect infinite loops or missing conclusions.
8. **Test data changes:** add, edit, and delete facts, then verify dependent conclusions update properly.
9. **Evaluate performance:** measure facts inspected, rules fired, solution counts, and inference time on representative data.

For systems that need to explain results, store inference traces or provenance information: which conclusions were derived from which facts and rules. This helps operators diagnose why a decision differed from expectations.

## 14. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Facts and rules are the same | Facts assert specific data; rules describe conditions for deriving other propositions. |
| A relation is just a table name | A relation is a predicate with a name, arity, and semantics; it can be defined by facts or rules. |
| A rule is a function called sequentially | A rule describes logical conditions; the engine decides how to find solutions and in what order to apply them. |
| Every query has only one result | A query can fail, have one solution, or have multiple solutions. |
| Variables in rules can be assigned arbitrarily | Variables are bound through unification and goals in the body. |
| Not finding a fact means the event is definitely false in reality | That depends on the closed-world assumption, data completeness, and data freshness. |
| Recursion always terminates when there is a base rule | Cycles and search strategy can cause a branch not to terminate. |
| Derived conclusions always update automatically when facts change | Only engines with incremental update or recomputation mechanisms guarantee maintained conclusions. |

## 15. Self-check questions

Given the facts:

```prolog
parent(mai, lan).
parent(lan, minh).
parent(minh, nam).
parent(hoa, binh).
```

Define rules to:

- Derive the `ancestor/2` relation for both direct parents and multi-generation ancestors.
- Answer the question "Who is Mai an ancestor of?".
- Answer the question "Who are the ancestors of Nam?".
- Distinguish directly declared data from derived relations.

Then think further:

- If we add the fact `parent(nam, mai)`, the relation graph has a cycle; what can happen when the engine searches recursively?
- If a fact is deleted, which conclusions need to be recomputed?
- If a query uses negation to find people who are "not suspended", how can missing data affect the result?
- When answering a single specific query, what advantage does backward chaining have over generating all conclusions via forward chaining?

By distinguishing facts as known data, relations as connection structures, and rules as inference conditions, we can describe knowledge declaratively. The engine will combine these components to answer questions, find solutions, and produce grounded conclusions from data.
