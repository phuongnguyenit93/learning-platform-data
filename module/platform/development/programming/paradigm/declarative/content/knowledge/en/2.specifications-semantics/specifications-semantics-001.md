# Specifications and Contracts for Valid Results

In declarative programming, we describe **the desired result and the conditions that the result must satisfy**. The engine or runtime is responsible for finding how to execute that description. Therefore, before writing a SQL query, a Java Stream pipeline, a set of constraints, or a desired-state configuration file, we need to clearly define what constitutes a valid result.

A **specification** is a verifiable description of the desired behavior of a system or a component. A **contract** concretizes the specification into the conditions the caller must guarantee and the guarantees the implementer must provide. The clearer the specification, the less room the engine has to guess, the easier it is for the author to test, and the more opportunities the system has to optimize execution while preserving the intended meaning.

## 1. What Questions Does a Specification Answer?

Consider the requirement: "Get the total revenue from paid orders for each customer." This requirement states the goal, but it is not yet sufficient for two independent development teams to produce the same result. We still need to clarify:

- Which status defines "paid"? How are missing or unknown values handled?
- Is revenue calculated before or after discounts, and does it include shipping fees and taxes?
- Are orders canceled after payment counted?
- Are two orders with the same ID treated as one record or two?
- Do customers with no orders appear in the result with a total of 0?
- Does the result need to be sorted by total revenue?
- Which currency is used for the amount, and at which step is rounding performed?

If these points are not specified, two implementations may both look reasonable yet produce different results. A specification turns a natural-language requirement into conditions that can be discussed, executed, or verified.

A specification typically needs to answer five questions:

1. **Goal:** What result or state does the system need to produce?
2. **Data domain:** What inputs are accepted, and what are their data types and bounds?
3. **Validity conditions:** Which properties must hold for every result?
4. **Semantics:** How are cases such as null values, duplicate data, ordering, errors, and concurrency interpreted?
5. **Operational guarantees:** Are there requirements on timing, resources, consistency, recoverability, or side effects?

Not every specification needs mathematical formalism. A short document with input/output examples and edge cases is sometimes the most appropriate form of expression. However, critical conditions must be precise enough for others to evaluate whether a result passes or fails.

## 2. Contracts: Preconditions, Postconditions, and Invariants

A software contract describes responsibilities at the boundary between the consumer and the provider of a functionality.

- **Precondition:** a condition that must hold before the operation is called. The caller is responsible for providing inputs that satisfy this condition.
- **Postcondition:** a condition that the result must satisfy when the operation completes successfully. The implementer is responsible for guaranteeing this condition.
- **Invariant:** a property that must always hold within a defined scope, such as throughout the lifetime of an object or after every committed transaction.

A familiar representation in Hoare logic is:

~~~text
{ P }  C  { Q }
~~~

Where **P** is the precondition, **C** is the operation, and **Q** is the postcondition. It can be read as: if **P** holds before executing **C** and **C** terminates, then **Q** holds after execution. This expresses partial correctness; if the requirement also includes that the operation must terminate, the specification needs to add a termination condition.

For example, a money transfer operation might have the contract:

~~~text
Preconditions:
  - Both source and destination accounts exist.
  - The transfer amount is greater than 0.
  - The source account has sufficient available balance.

Postconditions on success:
  - The source account balance decreases by the exact transfer amount.
  - The destination account balance increases by the exact transfer amount.
  - The sum of the two account balances remains unchanged.
  - The transaction is recorded exactly once.

Invariant:
  - Balances cannot be negative, if the account policy disallows overdrafts.
~~~

The contract must also describe failure cases. If the destination account does not exist, does the system reject the entire transaction? If an error occurs after deducting money from the source account, how does the system roll back? A specification that describes only the happy path is not sufficient to protect system correctness.

In declarative programming, contracts are often expressed directly via filter predicates, constraints, schemas, data types, or configurations. Even so, conditions regarding errors, consistency, and side effects still need to be clarified if the language or engine does not express them completely.

## 3. Result Specifications in SQL

SQL is a classic example of the declarative approach: the query states the data to retrieve and the conditions to satisfy; the database management system decides the execution plan.

~~~sql
SELECT department, COUNT(*) AS headcount
FROM employees
WHERE active = TRUE
GROUP BY department
HAVING COUNT(*) >= 3;
~~~

The specification expressed by the query above can be interpreted as:

- Consider only employee rows where **active = TRUE**.
- Group rows by **department**.
- Count the number of rows in each group.
- Keep only groups with at least three rows.
- Return the department and the corresponding employee count.

The query does not prescribe the order in which the table must be read, which index to use, or which algorithm to perform grouping with. The query optimizer may choose different plans, as long as the observable result conforms to SQL semantics.

However, **SQL's default semantics are also part of the contract**:

- SQL generally treats results as a bag (multiset): duplicate rows can still appear unless **DISTINCT** or another rule eliminates them.
- Conditions in **WHERE** keep only rows whose expression evaluates to **TRUE**. Rows evaluating to **FALSE** or **UNKNOWN** are excluded. **UNKNOWN** typically arises when comparisons involve **NULL**.
- In **GROUP BY**, **NULL** values of the same grouping expression are grouped together into the same group.
- **COUNT(*)** counts rows; **COUNT(column)** counts only rows where the column expression is not **NULL**.
- Without **ORDER BY**, there is no guarantee on the order of returned rows, even if multiple runs happen to return the same order.

If the contract requires results in descending order of employee count, it must be stated explicitly:

~~~sql
ORDER BY headcount DESC, department ASC;
~~~

Adding the secondary criterion **department ASC** determines the order when multiple departments have the same headcount. Without the secondary criterion, the order among tied rows remains underspecified.

Data constraints can also enforce part of the contract directly in the database:

~~~sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    name       VARCHAR(200) NOT NULL,
    price      DECIMAL(12, 2) NOT NULL CHECK (price >= 0)
);
~~~

Here, the primary key requires product IDs to be unique and non-null; **NOT NULL** mandates a name and price; **CHECK** restricts the price to be non-negative. These constraints ensure invalid data is rejected at the storage layer, rather than relying solely on conventions in each application.

## 4. Specifications in Java Stream

Java Stream lets us describe a chain of transformations on data. For example:

~~~java
long totalCents = orders.stream()
    .filter(Order::isPaid)
    .mapToLong(Order::totalCents)
    .sum();
~~~

This snippet describes the result as the sum in cents of orders for which **isPaid()** returns **true**. The pipeline can be read in three parts:

1. **filter** specifies the condition for selecting elements.
2. **mapToLong** specifies how each selected element is converted into a numeric value.
3. **sum** specifies the aggregation operation.

The corresponding business specification still needs to clarify whether **isPaid()** properly handles refunded, partially paid, or disputed statuses; which items **totalCents()** includes; and whether the input list can contain duplicate orders. A Stream only expresses the operations written in the pipeline; it does not automatically resolve undefined business rules.

Stream separates transformation descriptions from many execution details:

- Intermediate operations such as **filter** and **mapToLong** are typically evaluated lazily; terminal operations such as **sum** trigger processing.
- With parallel streams, the runtime can partition data and process across multiple threads. This is more appropriate when transformations have no shared mutable state, do not interfere with the data source, and the reduction operation has properties suitable for combining results.
- One should not rely on the execution order of side-effecting operations in a parallel pipeline. **forEach** does not guarantee encounter order; if that order must be preserved, **forEachOrdered** can be used when appropriate.

Therefore, a good pipeline contract should state clearly the result to compute, element processing rules, whether ordering is significant, and whether operations are allowed to cause side effects. Whenever possible, keep transformations pure so the runtime has greater freedom to optimize and results are more predictable.

## 5. Specifications Using Logic and Constraints

In logic programming or constraint programming, we describe predicates that must hold. The engine searches for a solution that satisfies them. The specification author does not necessarily have to state the order in which values are tried or the search strategy.

For example, a scheduling problem has a set of tasks, meeting rooms, and time slots. We can require:

- Each task is assigned to exactly one room and one time slot.
- Two tasks requiring the same room must not overlap in time slots.
- A task may only be scheduled in a room with sufficient capacity.
- Certain tasks must take place before other tasks.

These conditions can be written in a logic-like form:

~~~text
For every task t:
  there exists exactly one pair (room, time slot) assigned to t.

For any two distinct tasks t1, t2:
  if they use the same room,
  then their time slots must not overlap.

For every task t:
  capacity of the room assigned to t >= number of attendees of t.
~~~

A solution is an assignment that satisfies all conditions. Multiple solutions may exist. If the business requires the plan with the lowest total cost or minimal changes to the existing schedule, an **objective function** must be added. "Find a valid solution" and "find an optimal solution" are two different requirements.

When no solution exists, the engine needs to provide a way to represent the unsatisfiable state or sufficient diagnostic information. In some systems, identifying the conflicting set of constraints (unsatisfiable core) helps operators understand why the requirements cannot be satisfied simultaneously.

## 6. Desired State Specifications and Convergence

In the desired-state model, operators declare a target state—for example, a service needing three running replicas and using a specific application version:

~~~yaml
service:
  replicas: 3
  image: registry.example/app:v2
~~~

This configuration illustrates the desired-state concept, not a schema usable verbatim on every platform. A controller can read the desired state, observe the actual state, and then perform actions to move the system closer to the target state.

The process typically follows this flow:

~~~text
Read desired state
        |
        v
Observe actual state
        |
        v
Compute difference
        |
        v
Perform adjustment actions
        |
        v
Re-observe and continue converging
~~~

The specification focuses on the state to achieve; the controller decides the steps to create, update, or remove resources. Because reconciliation can repeat, control operations should be designed so they can run multiple times without causing unintended divergent changes. This is the requirement for idempotency at the action or workflow level.

"Declared desired state" should not be interpreted as "actual state has changed immediately." Convergence also depends on the controller, access permissions, resources, network, dependency states, and error policies. An operational specification must state which condition counts as complete, the expected convergence deadline, how errors are reported, and how partial resource updates are handled.

## 7. Specifications vs. Engine Execution

Specifications and execution algorithms are related, but they are not the same thing.

| Aspect | Specification | Execution |
|---|---|---|
| Question | What results are acceptable? | How are the results produced? |
| Focus | Conditions, relations, constraints, invariants | Algorithms, operation order, data structures |
| SQL example | Filtering, grouping, conditions, columns to return | Index selection, join order, table scan method |
| Stream example | Filtering elements and aggregating values | Sequential traversal vs. parallel work partitioning |
| Constraint example | Conditions of a valid schedule | Search strategy and branch pruning |
| Desired-state example | Required replica count and version | Creating, updating, or deleting resources |

An engine typically parses the description, performs syntax and type checks, builds a plan, executes, and returns a result or status. Each type of engine has its own pipeline, but the general principle is that optimization steps must not alter the properties guaranteed by the specification.

For instance, a SQL optimizer can change join order if the result remains equivalent under query semantics. A constraint solver can try variables in different orders but must still return an answer satisfying all constraints. A controller can choose different ways to update resources, but the final observed state must satisfy the declared target.

This creates a major benefit: authors can change implementations or let the engine optimize automatically without changing the contract with consumers. However, the engine's freedom only exists within the boundaries of defined semantics. If the specification omits ordering, uniqueness, **NULL** handling, or side effects, results can differ without violating the existing description.

## 8. How to Write a Clear Specification

The following template can be used when describing a query, pipeline, rule set, or configuration:

~~~text
Goal:
  Result or state to achieve.

Inputs:
  Data types, value domains, validity conditions, and data sources.

Preconditions:
  Conditions that must hold before processing.

Postconditions:
  Mandatory properties of the result upon success.

Invariants and constraints:
  Conditions that must always hold or must hold for every element/result.

Edge-case semantics:
  NULL/missing data, duplicates, empty sets, ordering, precision.

Errors and side effects:
  How to reject, roll back, retry, record, or mutate state.

Operational requirements:
  Timing, resources, consistency, and completion criteria.

Acceptance examples:
  Sample inputs and expected results, including edge cases.
~~~

Not every section applies to every problem. Include a section when it affects correctness or how the result is used. For requirements with multiple possible interpretations, explicitly record the agreed decision and its rationale.

One way to check specification quality is to give it to two independent implementers. If they can produce two different results and both have reasonable grounds to claim compliance with the requirement, the specification still has ambiguities. This can be resolved by adding a rule, an example, or a verification condition.

## 9. Testing Specifications and Contracts

Tests should verify the committed conditions rather than merely mirroring the structure of a specific implementation.

**Example-based testing** defines inputs and expected outputs. For SQL queries, test data should include duplicate rows, **NULL** values, groups below a threshold, and groups exactly at the threshold. For Stream pipelines, include paid orders, unpaid orders, empty lists, and boundary values. These examples expose inconsistent interpretations.

**Property-based testing** verifies an assertion across many automatically generated inputs. For example, the total amount of a list of paid orders must not change merely because the order of input orders changes, if the contract does not state that ordering is significant.

**Metamorphic testing** checks relationships across multiple runs when knowing the exact answer for an individual input in advance is difficult. For example, adding an unpaid order to the input must not change the total revenue of paid orders.

**Invariant and constraint testing** verifies that every result obeys conditions such as unique IDs, non-negative balances, or no two overlapping meetings in the same room. For desired state, verify that the actual state converges and remains stable after the controller runs again.

Beyond the happy path, test errors, timeouts, missing data, concurrent updates, and retry behavior if these scenarios fall within the contract scope. For systems with side effects, verify both post-success state and post-failure state.

Some signs that a specification is incomplete:

- Results change across runs despite unchanged inputs when determinism is required.
- Tests must rely on incidental row ordering or parallel processing order.
- Multiple places in the application invent their own rules for **NULL**, duplicates, or default values.
- Users cannot tell whether an operation is complete, converging, or partially failed.
- Testing is only possible by inspecting internal details of a specific algorithm.

## 10. Common Misconceptions

**Assuming declarative means no algorithm.** The engine still needs algorithms to plan, search for solutions, and execute. The difference is that the author describes conditions and results, while the engine decides how to execute within the guaranteed semantics.

**Assuming a specification is just an output description.** A complete contract may include input conditions, errors, consistency, time limits, ordering, uniqueness, and side effects.

**Assuming a valid result means an optimal result.** A solution that satisfies constraints is not necessarily the lowest-cost one. To optimize, an objective function and priority criteria must be stated explicitly.

**Assuming the engine automatically knows business rules.** SQL does not inherently know whether revenue includes shipping fees; Stream does not inherently know whether refunded orders count; a controller does not inherently know whether a partial update counts as complete. These rules must live in the specification or contract of the relevant component.

**Assuming declarative means no side effects.** Read queries, update statements, pipelines calling external services, and controllers modifying infrastructure have different impact levels. It is necessary to specify clearly which actions can mutate state, can be repeated, or need rollback.

## 11. Conclusion

A specification defines the domain of acceptable results; a contract divides conditions and responsibilities between caller and implementer. This is the foundation for properly understanding declarative programming: SQL describes the data to retrieve, Java Stream describes transformations, logic and constraints describe predicates to satisfy, and desired state describes the state toward which the system must converge.

When a specification clarifies inputs, outputs, invariants, edge cases, errors, and side effects, the engine is free to choose an appropriate execution strategy while upholding its commitments. Developers also gain a solid basis to test results independently of algorithmic details, uncover ambiguous requirements, and change implementations without breaking the contract with consumers.
