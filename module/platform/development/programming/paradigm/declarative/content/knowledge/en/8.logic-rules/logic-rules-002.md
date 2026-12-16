# Declaring Truth Conditions with Propositions and Logic Variables

Logic programming expresses knowledge using propositions, relations, and rules. The author states known facts, describes conditions for deriving new facts, and then asks questions. The inference engine finds variable assignments and conclusions that make the question true according to the declared knowledge base.

Instead of writing step-by-step procedural code to check whether a person has access rights, we can describe membership relations, management relations, and permission inheritance rules. The engine infers whether a person satisfies the conditions. This approach is useful when the problem centers on relationships, conditions, dependencies, and derivable conclusions.

This article builds the foundation from propositions and truth values to predicates, variables, quantifiers, Horn clauses, facts, rules, and queries. The examples use Datalog/Prolog-like syntax to illustrate ideas; actual syntax and some semantic rules may vary across engines.

## 1. From statements to logic propositions

A **logic proposition** is a statement that can be assigned a truth value: true or false under a specific interpretation.

For example:

- "Order 5001 is paid" can be true or false according to current data.
- "The quantity in the order is greater than 0" can be verified.
- "An is an employee of the Engineering department" can be true or false according to HR relations.

Conversely, the question "Which orders are paid?" is not yet a complete proposition because no specific order is identified. We need a variable or a concrete value to express a general condition.

### 1.1. Atomic propositions and compound propositions

An **atomic proposition** is a simple statement not broken down further using logical connectives in the model under consideration.

For example:

~~~text
paid(order_5001)
active(employee_an)
member(employee_an, engineering)
~~~

A **compound proposition** is formed by combining other propositions via logical operators:

- AND (conjunction): both conditions are true.
- OR (disjunction): at least one condition is true.
- NOT (negation): the condition is not true.
- IMPLIES (implication): if the antecedent condition is true, the consequent condition must be true.

For example:

~~~text
paid(order_5001) AND amount(order_5001) > 1000000
~~~

This statement is true when order 5001 is paid and its amount is greater than one million.

### 1.2. Logical connectives

| Symbol | Name | Meaning | Example |
|---|---|---|---|
| ¬P | NOT P | P is not true | Order is not paid |
| P ∧ Q | P AND Q | Both P and Q are true | Paid and meets minimum value |
| P ∨ Q | P OR Q | P or Q is true, possibly both | VIP customer or has promo code |
| P → Q | P IMPLIES Q | If P is true then Q must be true | Manager role implies permission to view reports |
| P ↔ Q | P IFF Q | P and Q have the same truth value | Two equivalent conditions |

With AND and OR, note that logical meaning differs from how programming languages might evaluate expressions. In classical logic, connectives are defined by truth tables; an engine may use different evaluation strategies while respecting the semantics it specifies.

Truth table example:

| P | Q | P AND Q | P OR Q | P → Q |
|---|---|---|---|---|
| True | True | True | True | True |
| True | False | False | True | False |
| False | True | False | True | True |
| False | False | False | False | True |

Implication P → Q is false only when P is true and Q is false. When P is false, the implication is considered true in classical logic. This is a logical convention and does not mean that P being false "caused" Q.

## 2. Predicate: describing parameterized relations

Atomic propositions often need to speak about one or more objects. A **predicate** is an expression that takes arguments and expresses a property or relation.

For example:

~~~text
paid(order_5001)
employee(an)
works_in(an, engineering)
manages(minh, an)
~~~

Where:

- paid is a one-argument predicate expressing an order's payment status.
- employee is a one-argument predicate expressing that a person is an employee.
- works_in is a two-argument predicate expressing an employee-department relation.
- manages is a two-argument predicate expressing a management relation.

The number of arguments of a predicate is called its **arity**. For example, works_in/2 has arity 2; employee/1 has arity 1. The same name may be used for different arities in some logic languages, but in a data model it should be defined clearly to avoid ambiguity.

### 2.1. Predicates differ from ordinary function names

In procedural programming, we typically call a function and receive a return value. In logic programming, a predicate expresses a relation that can hold for certain combinations of arguments.

For example:

~~~prolog
parent(mai, an).
parent(an, binh).
~~~

The two clauses state that Mai is a parent of An and An is a parent of Binh. We can ask:

~~~prolog
?- parent(mai, Who).
~~~

The engine finds values of Who such that parent(mai, Who) holds. The result is a variable binding, such as Who = an.

Because predicates describe relations, variables can appear in multiple positions and be constrained simultaneously. This forms the basis for matching and unification.

## 3. Constants, variables, and expression structure

A logic expression typically has the following components:

- **Constant:** the name of a specific object or value, e.g., an, engineering, 5001.
- **Variable:** a placeholder for an unknown value, e.g., X, Employee, OrderId.
- **Predicate:** a relation name along with its arguments, e.g., works_in(X, engineering).
- **Term:** a constant, variable, or structure used as an argument.

In common Prolog/Datalog syntax, variables usually begin with an uppercase letter or an underscore; atom constants usually begin with a lowercase letter. This rule depends on the specific language. Some DSLs use different symbols or conventions.

For example:

~~~prolog
employee(an).
employee(binh).
works_in(an, engineering).

works_in(Employee, engineering).
~~~

In the first three lines, an, binh, and engineering are constants. In the last line, Employee is a variable. The last expression is a relation pattern: it can match works_in facts whose second argument is engineering.

### 3.1. A variable can appear multiple times

Consider the query:

~~~prolog
works_with(X, X).
~~~

The variable X appears in both positions. This query requires both arguments of the relation to be the same value. It differs from:

~~~prolog
works_with(X, Y).
~~~

In the second expression, X and Y can take different values. Repeating the same variable expresses an equality constraint between positions.

### 3.2. Anonymous variables

In Prolog and many logic syntaxes, the underscore is usually an anonymous variable: the engine needs a value in that position, but the author does not need to reuse that value.

For example:

~~~prolog
has_any_order(Customer) :-
    order(_, Customer, _).
~~~

The rule only needs to know whether there is at least one order associated with Customer; the order ID and amount are not used elsewhere. Each occurrence of the underscore is typically a fresh anonymous variable, not a shared variable name. If two positions must share the same value, use an explicit variable name.

## 4. Facts: declaring what is already known

A **fact** is an atomic proposition entered directly into the knowledge base. A fact does not require conditions to be derived from other facts.

For example:

~~~prolog
employee(an).
employee(binh).
employee(chi).

works_in(an, engineering).
works_in(binh, engineering).
works_in(chi, sales).

manager(minh).
manages(minh, an).
manages(minh, binh).
~~~

The facts above describe three employees, their departments, and management relations. They serve as the input data for the logic engine.

A fact is usually a ground fact, meaning it contains no variables. works_in(an, engineering) is a ground fact. works_in(X, engineering) is a pattern with a variable, typically used in rules or queries rather than stored as a concrete fact.

### 4.1. Knowledge base

The set of facts together with rules forms the **knowledge base**. The engine uses the knowledge base to answer queries.

~~~mermaid
flowchart TD
    F["Facts: known events"] --> K["Knowledge base"]
    R["Rules: inference conditions"] --> K
    Q["Query: question"] --> I["Inference engine"]
    K --> I
    I --> A["Conclusions or variable bindings"]
~~~

Adding or removing facts can change the set of conclusions. Changing rules changes the semantics of the knowledge. Therefore, facts and rules should be managed, tested, and versioned like critical data and source code.

## 5. Rules: declaring conditions to derive new knowledge

A **rule** states that a conclusion is true when one or more conditions hold simultaneously. A common syntax in Prolog/Datalog is:

~~~prolog
head :- condition_1, condition_2, condition_3.
~~~

You can read :- as "is true when" or "is derived if". Commas typically express AND in the rule body.

For example:

~~~prolog
colleague(X, Y) :-
    works_in(X, Department),
    works_in(Y, Department),
    dif(X, Y).
~~~

The rule states that X and Y are colleagues if both work in the same department and X differs from Y. dif/2 is a way to express a disequality constraint between two terms in many Prolog systems. Some Datalog dialects use the != operator instead of dif/2; use the syntax supported by your engine. From the previous facts, the engine can derive colleague(an, binh) and colleague(binh, an).

### 5.1. Head and body

A rule has two parts:

- **Head:** the relation concluded if the body is satisfied.
- **Body:** the set of conditions to prove or check.

For example:

~~~prolog
senior_employee(X) :-
    employee(X),
    years_of_service(X, Years),
    Years >= 5.
~~~

The head is senior_employee(X). The body has three conditions: X is an employee, X's years of service is determined, and the number of years is at least 5.

A rule can contain multiple conditions. When separated by commas, all conditions in the body must be satisfied according to the language's semantics.

### 5.2. Rules correspond to logical implication

The rule:

~~~prolog
eligible(X) :-
    employee(X),
    active(X),
    training_complete(X).
~~~

can be understood equivalently as:

\[
\forall X,\; employee(X) \land active(X) \land training\_complete(X)
\rightarrow eligible(X)
\]

Variables in Horn-style rules are generally understood as universally quantified within the scope of the rule. That means the rule applies to every value X satisfying the body.

This does not assert the converse. From eligible(X), one cannot automatically deduce employee(X), active(X), and training_complete(X) unless another rule defines that direction. A rule only provides the written direction of implication.

### 5.3. One conclusion can be supported by multiple rules

A person may have permission to view a report through multiple paths:

~~~prolog
can_view_report(User) :-
    role(User, analyst).

can_view_report(User) :-
    manages(User, _).
~~~

The first rule allows analysts to view reports; the second allows managers to view reports. The conclusion can_view_report(User) holds if at least one rule can prove it. Rules sharing the same head generally combine as OR, while conditions within a body generally combine as AND.

## 6. Horn clauses and standard rule form

A **Horn clause** is a logical clause with at most one positive literal. A rule of the form:

\[
A \land B \land C \rightarrow D
\]

can be written as:

\[
\neg A \lor \neg B \lor \neg C \lor D
\]

This is a Horn clause because it has only one positive literal, D. Facts can also be viewed as Horn clauses with a single positive literal, such as employee(an).

In many logic languages, a knowledge base can be represented using Horn facts and rules. This form is convenient for automated inference and underpins Prolog, Datalog, and many rule systems.

### 6.1. Facts, rules, and queries differ

| Component | Role | Example |
|---|---|---|
| Fact | Records a known relation | employee(an). |
| Rule | Defines a derivable relation | active_employee(X) :- employee(X), active(X). |
| Query | Asks the engine to find a conclusion or binding | ?- active_employee(Who). |

Do not confuse a query with a rule. A query asks whether a condition can be proved; a rule adds a way to derive a new relation in the knowledge base.

### 6.2. Safe rules in Datalog

In Datalog, a rule typically must satisfy the safety condition (range-restricted): variables appearing in the head and comparison conditions must be bound by positive predicates in the body. This keeps the search domain bounded by known data.

For example:

~~~prolog
eligible(X) :-
    employee(X),
    active(X).
~~~

Variable X is bound by employee(X). Conversely, a rule such as:

~~~prolog
eligible(X) :-
    active(Y).
~~~

has no condition defining the domain of X; in many Datalog engines, this rule is unsafe or invalid.

Exact safety rules vary across systems. When learning a dialect, check the rules regarding variables in the head, negation, comparisons, and functions.

## 7. Query: asking questions using variables

A query is a logic goal that the engine must check. Variables in a query represent values to be found.

With the facts:

~~~prolog
works_in(an, engineering).
works_in(binh, engineering).
works_in(chi, sales).
~~~

The queries:

~~~prolog
?- works_in(an, engineering).
?- works_in(Who, engineering).
?- works_in(Who, Department).
~~~

Meanings:

- The first query asks whether a specific proposition can be proved.
- The second query finds people working in Engineering.
- The third query finds declared person-department pairs.

An engine may return true/false for ground queries or return multiple variable bindings. When multiple solutions exist, how the engine enumerates and orders results depends on the system.

### 7.1. Variables in queries vs. variables in rules

In a rule, variables are used to describe general relations. In a query, variables are placeholders for which the engine finds matching values.

~~~prolog
same_department(X, Y) :-
    works_in(X, Department),
    works_in(Y, Department),
    dif(X, Y).
~~~

Query:

~~~prolog
?- same_department(an, Who).
~~~

The engine finds bindings for Who such that there is a Department making both works_in conditions true and an distinct from Who.

Starting queries with ?- is the familiar notation in interactive Prolog interfaces. Datalog and other rule engines may use their own query syntax or API; the important part is the goal being asked and the variables to find.

### 7.2. Distinguishing existence from finding all solutions

Sometimes it is enough to know whether at least one person is in a department:

~~~prolog
?- works_in(_, engineering).
~~~

This is an existential question: does any binding make the query true? If a concrete list of people is needed, use a variable:

~~~prolog
?- works_in(Person, engineering).
~~~

The engine can find one solution and then continue finding other solutions when requested. How next solutions are requested differs among Prolog, Datalog, and rule engine APIs.

## 8. Quantifiers: speaking about all objects or at least one object

In predicate logic, the two basic quantifiers are:

- **∀ (for all):** for every object in the domain of discourse, the proposition holds.
- **∃ (there exists):** there exists at least one object in the domain of discourse making the proposition true.

For example:

\[
\forall x,\; employee(x) \rightarrow has\_id(x)
\]

Read as: every employee has an identifier.

\[
\exists x,\; employee(x) \land manager(x)
\]

Read as: there exists at least one person who is both an employee and a manager.

### 8.1. Negation and quantifiers

Negating quantifiers follows two rules:

\[
\neg \forall x\; P(x) \equiv \exists x\; \neg P(x)
\]

\[
\neg \exists x\; P(x) \equiv \forall x\; \neg P(x)
\]

In other words:

- "Not every employee has completed training" is equivalent to "There is at least one employee who has not completed training".
- "There is no employee missing an identifier" is equivalent to "Every employee has an identifier".

"Not all are true" and "all are false" are not the same. This distinction is critical when writing rules to check business conditions.

### 8.2. Free variables and bound variables

A variable within the scope of a corresponding quantifier is called a bound variable. A variable not bound by a quantifier or rule structure may be a free variable.

For example:

\[
\forall x,\; employee(x) \rightarrow has\_id(x)
\]

Variable x is bound by the ∀ quantifier.

In:

\[
employee(x) \land works\_in(x, y)
\]

without quantifiers or a binding context, x and y are free variables. A proposition with free variables is usually considered an open formula; its truth value depends on how variables are assigned.

In logic programming languages, variable scoping rules are usually expressed implicitly via clause structure. Understand the language's conventions rather than mechanically applying formal logic quantifier syntax.

## 9. Unification: finding assignments to make two expressions match

**Unification** is the process of finding a substitution for variables so that two terms or expressions become identical.

For example:

~~~text
parent(X, an)
parent(mai, Y)
~~~

The two expressions can unify with the substitution:

~~~text
X = mai
Y = an
~~~

After substitution, both become parent(mai, an).

Another example:

~~~text
works_in(Employee, engineering)
works_in(an, Department)
~~~

The unifying substitution is:

~~~text
Employee = an
Department = engineering
~~~

If two expressions conflict on constants:

~~~text
works_in(an, engineering)
works_in(an, sales)
~~~

then they cannot unify in ordinary predicate logic because engineering and sales are different constants.

### 9.1. Why does unification matter?

When the engine applies a rule, it must match the head of the rule with the goal to prove, or match predicates in the body with facts. Each match produces variable bindings. Those bindings are propagated to subsequent conditions.

For example:

~~~prolog
works_in(an, engineering).
works_in(binh, engineering).

colleague(X, Y) :-
    works_in(X, Department),
    works_in(Y, Department),
    X != Y.
~~~

To prove colleague(an, Who), the engine can:

1. Match the goal with the head colleague(X, Y).
2. Bind X = an and Y = Who.
3. Find Department such that works_in(an, Department) holds.
4. Find Who such that works_in(Who, Department) holds.
5. Check that Who differs from an.
6. Return the binding Who = binh.

This is a conceptual description; evaluation order and solution handling depend on the engine's strategy.

## 10. Forward chaining and backward chaining

Facts and rules can be exploited using several strategies.

### 10.1. Forward chaining

Forward chaining starts from known facts, applies rules whose bodies are satisfied to generate new facts, and continues until no new conclusions remain or a stopping condition is reached.

~~~mermaid
flowchart TD
    A["Initial facts"] --> B["Find rule with satisfied body"]
    B --> C["Generate new conclusions"]
    C --> D["Add to fact set"]
    D --> E{"More new conclusions?"}
    E -->|Yes| B
    E -->|No| F["Stable conclusion set"]
~~~

This fits scenarios where event data continuously changes and the system wants to keep related conclusions updated, such as computing effective permissions or compliance status.

### 10.2. Backward chaining

Backward chaining starts from the goal to prove. The engine finds a rule whose head matches the goal, then turns the conditions in the body into subgoals to prove.

Example query:

~~~prolog
?- colleague(an, Who).
~~~

The engine finds the rule with head colleague(X, Y), then needs to prove the goals works_in(an, Department), works_in(Who, Department), and an != Who.

Backward chaining works well when there is a specific question and we want to explore only the relations needed to answer it.

### 10.3. Comparison

| Criterion | Forward chaining | Backward chaining |
|---|---|---|
| Starts from | Known facts | Query or goal |
| Processing direction | From data to conclusions | From conclusion to prove back to conditions |
| Output | Can generate many conclusions | Focuses on the queried goal |
| Suitable for | Updating knowledge as facts change | Answering specific questions |
| Risk | Generates many unused conclusions | Can loop or search deeply if rules are poorly designed |

An engine may combine strategies or use different indexing and scheduling techniques. Do not infer the algorithm solely from the language syntax.

## 11. Recursion and transitive relations

A rule can invoke the same predicate it defines. This is how recursive relations are expressed.

Example ancestor relation:

~~~prolog
parent(mai, an).
parent(an, binh).
parent(binh, chi).

ancestor(X, Y) :-
    parent(X, Y).

ancestor(X, Z) :-
    parent(X, Y),
    ancestor(Y, Z).
~~~

The first rule defines a direct ancestor as a parent. The second rule defines X as an ancestor of Z if X is a parent of Y and Y is an ancestor of Z.

Query:

~~~prolog
?- ancestor(mai, Who).
~~~

The engine can infer An, Binh, and Chi are descendants of Mai. Recursion lets us describe transitive relations without writing a separate rule for each depth.

### 11.1. Termination conditions and cycles

A recursive rule needs a base case, such as ancestor(X, Y) :- parent(X, Y). If there is only a self-referencing rule with no base way to produce conclusions, the engine cannot derive useful relations.

A relation graph with cycles can cause search strategies to repeat. Some engines provide tabling/memoization mechanisms to cache evaluated goals and avoid infinite recomputation in supported cases. Datalog over finite domains with positive rules can reach a fixed point; general Prolog does not automatically guarantee that every recursive program terminates.

## 12. Negation and the closed-world assumption

Negation in logic systems must be understood according to the engine's semantics. In classical logic, ¬P is the negation of P. In Prolog, the syntax \+ Goal usually expresses **negation as failure**: if Goal cannot be proved after searching, the negation is considered successful.

For example:

~~~prolog
has_access(User) :-
    employee(User),
    \+ suspended(User).
~~~

This can be read as: User has access if User is an employee and the engine cannot prove that User is suspended.

This often relies on the **closed-world assumption**: what is absent from the knowledge base is treated as false within the data domain under consideration. This is an operational assumption of some systems, not a universal truth.

In domains where data may be missing or unsynchronized, "no fact found" does not equal "fact is definitely false". For example, the absence of suspended(an) might mean An is not suspended, or that suspension data has not been loaded yet. Clearly define data sources and policies for missing information.

### 12.1. Negation in Datalog and Prolog

Some Datalog systems support conditional negation and require variables in negated literals to be bound by preceding positive literals. Some systems use stratified negation to avoid cyclic negation dependencies that cause ambiguous semantics.

Do not treat \+ in Prolog as classical negation applicable to arbitrary formulas. It is a proof-failure mechanism within a specific execution model. When writing rules with negation, verify safety conditions and variable ordering/binding rules according to the engine.

## 13. End-to-end example: inferring report access permissions

Suppose the system has the facts:

~~~prolog
employee(an).
employee(binh).
employee(chi).

role(an, analyst).
role(binh, staff).
role(chi, staff).

manages(binh, an).
active(an).
active(binh).
active(chi).
~~~

Policy:

- Active analysts have permission to view reports.
- Active managers have permission to view reports of employees they manage.
- Suspended users are not allowed to view reports.

Illustrative rules:

~~~prolog
can_view_report(User) :-
    employee(User),
    role(User, analyst),
    active(User),
    \+ suspended(User).

can_view_report(User) :-
    employee(User),
    manages(User, _),
    active(User),
    \+ suspended(User).
~~~

Query:

~~~prolog
?- can_view_report(Who).
~~~

The engine can find An via the analyst rule and Binh via the manager rule. Chi has neither the analyst role nor a manages relation, so Chi does not satisfy either rule.

This example only illustrates the logic. A real authorization system needs to specify report scope, inherited permissions, effective timestamps, suspension data sources, revocation methods, and handling when active status cannot be verified. Do not turn a simple rule example into a complete security policy without checking edge cases.

## 14. Translating natural-language requirements into rules

When receiving a business requirement, you can follow these steps:

1. **Identify objects:** users, orders, accounts, departments, or resources?
2. **Identify relations:** who belongs to which group, who manages whom, which customer owns an order?
3. **Extract atomic conditions:** active status, role, threshold values, validity window.
4. **Combine conditions:** which conditions must hold together, and which are alternative paths?
5. **Define the conclusion:** which predicate will be derived?
6. **Define variable domains:** what does a variable represent and which fact binds it?
7. **Define missing-data handling:** does a missing fact mean false, unknown, or require an error?
8. **Write verification queries:** create queries for true, false, and boundary cases.

Example sentence: "Active employees in the Engineering department who have completed training are allowed to deploy":

~~~prolog
can_deploy(User) :-
    employee(User),
    active(User),
    works_in(User, engineering),
    training_complete(User).
~~~

Conditions in the body combine via AND. If the business allows employees in Engineering or Platform to deploy, two rules with the same head can be used:

~~~prolog
can_deploy(User) :-
    employee(User),
    active(User),
    works_in(User, engineering),
    training_complete(User).

can_deploy(User) :-
    employee(User),
    active(User),
    works_in(User, platform),
    training_complete(User).
~~~

Two rules express two alternative paths, meaning OR at the conclusion level.

## 15. Testing facts and rules

Testing logic involves more than confirming a query returns the right answer. Input facts, inference paths, variable bindings, and disallowed conclusions must all be tested.

| Test type | Question | Example |
|---|---|---|
| Fact | Are facts loaded correctly? | works_in(an, engineering) |
| Positive rule | Do valid conditions derive the conclusion? | Active and trained employee is granted permission |
| Missing condition | Does missing one AND condition exclude the conclusion? | Training not completed |
| Alternative rule | Is one valid rule among multiple enough to derive the conclusion? | Analyst or manager |
| Unification | Do bindings match positions and values properly? | works_in(X, engineering) |
| Recursion | Are multi-level relations derived? | ancestor |
| Cycles | Does the engine loop uncontrollably? | Management relation forms a cycle |
| Negation | How is an unprovable fact interpreted? | Missing suspended fact |
| Variable range | Are variables safely bound? | Range-restricted Datalog rule |
| Provenance | Which facts and rules support a conclusion? | Explanation/proof trace |

### 15.1. Positive and negative testing

For each permission-granting rule, include at least:

- A case where all conditions are true.
- A case failing each condition one by one.
- A case with a missing fact.
- A case where two rules can both derive the conclusion.
- A case where negation is affected by incomplete data.

For example, if can_deploy(User) requires active and training_complete, test an inactive user who completed training and an active user who has not completed training. Neither should derive permission.

### 15.2. Explaining conclusions

For critical systems, maintain traceability:

- Which facts were used?
- Which rules were activated?
- What values were bound to variables?
- Which conditions could not be proved?
- Are there multiple different proofs for the same conclusion?

An explanation trace aids debugging and policy auditing. If the engine does not provide traces, tests or auxiliary tools can be designed to reproduce the inference chain on sample data.

## 16. Distinguishing logic programming from ordinary conditional expressions

A conditional expression in a procedural language typically checks a concrete value:

~~~java
boolean canDeploy =
    employee.isActive()
    && employee.department().equals("Engineering")
    && employee.isTrainingComplete();
~~~

The Java snippet takes a specific Employee and returns a boolean. It describes conditions for that object.

In logic programming:

~~~prolog
can_deploy(User) :-
    employee(User),
    active(User),
    works_in(User, engineering),
    training_complete(User).
~~~

The rule describes a general relation. The engine can use the rule to check a specific User or find all Users satisfying the conditions. Logic variables are bound by facts and other conditions during inference.

Both approaches can express the same business rule, but they differ in computational model:

| Aspect | Conditional expression | Logic rule |
|---|---|---|
| Subject evaluated | Usually an existing value | Can be a variable to solve for |
| Computation direction | Program calls a function with specific data | Engine finds bindings and proves goals |
| Relations | Often encoded in object structure or functions | Expressed directly via predicates |
| Output | Return value | Conclusions, bindings, or multiple solutions |
| Extensibility | Typically adds conditional branches or functions | Can add facts and rules within the same model |

Not every problem needs a logic engine. If only checking a few conditions on a single object, an ordinary expression can be simpler. Logic programming shines when relations and inference are core to the problem.

## 17. Limitations to understand before using

A knowledge base can only infer what facts, rules, and engine semantics permit. Common limitations include:

- **Incomplete data:** the absence of a fact does not necessarily mean the opposite is true.
- **Contradictions:** facts or rules may exist that lead to conflicting conclusions; handling depends on the logic and engine.
- **Non-terminating recursion:** self-referencing rules can create search loops or generate infinite results.
- **Large search spaces:** many variables and relations can produce vast numbers of candidate assignments.
- **Evaluation order:** in Prolog, goal and clause ordering can strongly affect performance and termination.
- **Side effects:** some business rule engines allow rules to execute actions; separate inference from state-mutating parts whenever possible.
- **Knowledge versioning:** changing facts or rules can alter conclusions; manage data sources and effective timestamps.

With positive Datalog over a finite domain, the conclusion set can be computed to a fixed point. With general Prolog featuring functions, negation, and recursion, do not assume a program always terminates or always has a single intended model.

## 18. Self-check exercises

### Exercise 1: Write facts and queries

Declare three employees and their corresponding departments. Write a query to find all employees belonging to a specific department. Then write a query asking whether a specific employee belongs to that department.

### Exercise 2: Create a rule with AND

Write a rule eligible_for_bonus(User) requiring User to be an employee, active, and have sales meeting a threshold. Identify which predicate corresponds to each condition.

### Exercise 3: Create rules with OR

An employee is allowed to view reports if they are an analyst or a manager. Write two rules with the same head and explain the OR relationship between them.

### Exercise 4: Use a variable multiple times

Write a rule to find two employees in the same department who are different people. Explain why the same Department variable must be used in both works_in predicates.

### Exercise 5: Recursion

From a parent relation, write ancestor rules covering direct and indirect cases. Verify that a person can have descendants across multiple generations.

### Exercise 6: Negation and missing data

Write a rule granting access if a user is active and there is no suspended fact. Give a scenario where missing a suspended fact is not enough to conclude the user is safe.

### Exercise 7: Trace inference

For an authorization query, list the facts and rules needed to prove the result. Create a case missing one fact and predict whether the query still succeeds.

## 19. Takeaways

Propositions express statements that can be true or false; predicates extend propositions into parameterized relations; variables represent unknown values; facts record events; rules describe inference conditions; queries ask the engine to prove a goal or find bindings.

When writing rules, break out atomic conditions, clarify AND vs. OR, bind variables with appropriate predicates, and make negation handling explicit. Then test true cases, false cases, missing data, and recursion. This is the foundation for using logic programming to describe knowledge and relations instead of manually coding step-by-step search logic.
