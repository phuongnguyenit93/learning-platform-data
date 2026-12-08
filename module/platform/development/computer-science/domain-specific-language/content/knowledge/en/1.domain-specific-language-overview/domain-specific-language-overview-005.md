# Declarative DSLs and Imperative DSLs

A Domain-Specific Language (DSL) provides syntax and concepts tailored to a specific problem domain, such as querying data, describing user interfaces, configuring infrastructure, or building software. Beyond choosing the domain's vocabulary, a DSL designer must also decide how users will describe their work.

Two common styles are **declarative** and **imperative**. The core difference lies in what the writer must specify: a declarative DSL focuses on the desired outcome or constraints to satisfy; an imperative DSL focuses on the operations and execution order needed to produce that outcome.

These two styles are ways of organizing program meaning, not two fixed kinds of syntax. A DSL can lean toward one style or combine both.

## 1. Distinguishing the Two Styles

| Aspect | Declarative DSL | Imperative DSL |
| --- | --- | --- |
| Primary question | What state or outcome do we want to achieve? | What steps need to be performed? |
| What is described | Desired results, rules, conditions, relationships, or state | Commands, operations, sequences, branches, and loops |
| Writer decides | Meaning and conditions to satisfy | Both meaning and how to proceed step by step |
| Role of the execution engine | Plans and carries out the description | Interprets or runs operations along the described control flow |
| Common strengths | Concise, readable at the goal level, allows engine optimization | Controls sequence, handles multi-step workflows and side effects |
| Common challenges | Hard to express custom algorithms or specialized step sequences | Tends to expose implementation details, hard to change when workflows grow complex |

Everyday example: when asking a service to sort books by author name, we might simply state the sorting criterion. That is declarative expression. If we specify reading each book, extracting the author name, comparing it with the next book, swapping positions when needed, and repeating until finished, we are describing it imperatively.

In programs, the difference is similar. With the declarative style, the writer hands a goal to an execution engine that understands the problem domain. With the imperative style, the writer describes the procedure the execution engine must follow.

## 2. Declarative DSLs

### 2.1. Characteristics

A declarative DSL expresses **what should exist** or **what must hold true**. The writer specifies the data to retrieve, desired structure, rules to apply, or target state. The execution engine is responsible for determining how to fulfill that description.

A declarative DSL typically has the following characteristics:

- Syntax revolves around domain objects and concepts, such as tables, columns, resources, UI components, or dependencies.
- Users focus on outcomes and conditions; algorithmic details are usually handled by the system.
- The execution engine can choose different plans as long as it adheres to the defined semantics.
- Textual order of appearance is not necessarily execution order. However, some DSLs still define order where it carries meaning, such as precedence in CSS rules or step order in a configuration.

Declarative does not mean the system does no work. On the contrary, the system still must parse the description, validate it, plan, and execute. The difference is that the writer does not have to specify all of those internal steps.

### 2.2. SQL Example

SQL is a familiar example of a language with a declarative style when querying data. The following statement describes the rows to receive:

~~~sql
SELECT order_id, customer_id, total
FROM orders
WHERE status = 'PAID'
  AND total >= 1000000
ORDER BY total DESC;
~~~

The writer specifies:

- Retrieve three columns from the orders table.
- Select only orders with status PAID and a total of one million or more.
- Sort the results by total in descending order.

The writer does not tell the database how to scan the table, which index to use, which join algorithm to pick, or how to allocate memory. The database management system's query optimizer can choose an execution plan based on table structure, indexes, statistics, and estimated cost. That plan may change across runs or across database engines while the query's meaning remains unchanged.

SQL still includes ordering and procedural elements in its extensions. For example, ORDER BY specifies the order of returned results; stored procedures can contain variables, conditionals, and loops. Therefore, it is more accurate to say SQL has a prominent declarative style for relational queries rather than claiming every SQL statement is purely declarative.

### 2.3. CSS Example

CSS describes how document elements should be presented:

~~~css
.card {
  display: grid;
  grid-template-columns: 12rem 1fr;
  gap: 1rem;
  align-items: center;
}

.card__title {
  font-size: 1.25rem;
  font-weight: 700;
}
~~~

The writer describes layout rules, spacing, and typography. The browser computes final styles by applying the cascade, inheritance, specificity, and layout rules. The writer does not need to calculate each element's coordinates and invoke drawing operations in sequence.

CSS shows that a declarative DSL can contain many interacting rules. When multiple selectors affect the same element, the browser must resolve priority according to CSS semantics. Thus, declarative languages still have clear evaluation rules; they are not simply an unordered list of properties.

### 2.4. Infrastructure State Description Example

A declarative configuration can describe a server that must exist with a specified size and operating system image:

~~~hcl
resource "example_server" "app" {
  name  = "application-server"
  image = "linux-stable"
  size  = "small"
}
~~~

With an infrastructure management tool that supports this model, the user describes the desired resource. The tool compares the description against the actual state it observes, then creates a plan to provision or update resources toward the target state. Specific implementation details depend on the tool and provider.

This example also illustrates that declarative style is often well suited when a target state can be described and a controller is responsible for bringing the system to that state.

### 2.5. Advantages and Limitations

**Advantages:**

- Readers easily understand the business goal without tracing every technical step.
- The execution engine has room to optimize execution without forcing the writer to modify the description.
- Configurations can be concise and consistent when the problem domain has stable concepts.
- Descriptions can be validated at the rule or desired-state level before execution.

**Limitations:**

- Users have less direct control over algorithms, ordering, and side-effect details.
- Workflows with many dependent steps or custom exception handling can be hard to express.
- Results depend significantly on the semantics and quality of the execution engine.
- A short description can still be misleading if default rules, precedence, or current state are unclear.

## 3. Imperative DSLs

### 3.1. Characteristics

An imperative DSL expresses **how to perform the work**. The writer specifies the operations to carry out and how to control execution flow. An imperative program typically describes state changes across a sequence of steps.

Common constructs include:

- Assigning values to variables or updating state.
- Invoking operations on objects or resources.
- Branching based on conditions.
- Iterating over datasets or looping until a stopping condition is met.
- Handling errors, rolling back, or performing compensating actions when a step fails.

With this style, order has direct meaning. An operation in a later step can depend on the result or side effects of an earlier step.

### 3.2. Procedural Order-Processing Example

Suppose we need to compute the total amount of paid orders. A declarative SQL query can be written so the database computes the sum:

~~~sql
SELECT SUM(total) AS paid_total
FROM orders
WHERE status = 'PAID';
~~~

Alternatively, a PL/SQL procedural block can explicitly describe iterating over each order and accumulating the sum:

~~~sql
DECLARE
  v_paid_total NUMBER := 0;
BEGIN
  FOR rec IN (
    SELECT total
    FROM orders
    WHERE status = 'PAID'
  ) LOOP
    v_paid_total := v_paid_total + rec.total;
  END LOOP;

  DBMS_OUTPUT.PUT_LINE(v_paid_total);
END;
/
~~~

In the procedural example, the writer specifies the accumulator variable, the loop, the addition operation, and the output statement. Execution flow is directly expressed in the program. This is an imperative style within the same database-processing domain.

The two snippets illustrate two ways of expressing intent, though they are not necessarily equivalent in every real-world situation. The procedural example might need to handle NULL values, data types, errors, or transaction requirements. The aggregate query usually lets the database management system handle computation in a way suited to the query engine.

### 3.3. Build DSL Example with Gradle

Gradle provides a DSL to describe software build processes. In the Kotlin DSL, we can declare a task and define the action that will run when the task executes:

~~~kotlin
tasks.register("printBuildMessage") {
    doLast {
        println("Building the application")
    }
}
~~~

Task registration and task configuration use Gradle's DSL model. The `doLast` body contains the action performed when the task runs. When that action expands into multiple commands, conditionals, or file operations, that part clearly exhibits an imperative style.

This example also reminds us that a real-world DSL can combine multiple styles: configuring the task graph and dependencies is declarative, while action contents inside a task can be imperative.

### 3.4. Advantages and Limitations

**Advantages:**

- Clear control over the sequence and timing of each operation.
- Suitable for multi-step workflows with conditionals, loops, or interactions with external systems.
- Easy to express side effects such as writing files, sending network requests, or updating state.
- Can specify error handling and subsequent actions when a step fails.

**Limitations:**

- Readers must trace control flow to understand the final outcome.
- Many operational details can make programs long and hard to maintain.
- Changing how something is executed may require editing multiple steps.
- Automatic optimization is harder when the program tightly prescribes order and side effects.

## 4. Comparing Both Styles on the Same Problem

Consider the requirement: retrieve the names and total amounts of customers who have paid orders, then sort by total amount descending.

With the declarative approach, we state the data relationships, filter condition, aggregation, and result order:

~~~sql
SELECT c.customer_id,
       c.name,
       SUM(o.total) AS paid_total
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
GROUP BY c.customer_id, c.name
ORDER BY paid_total DESC;
~~~

The statement expresses the desired result. The database management system decides how to read tables, choose indexes, join the two tables, and compute sums.

With the imperative approach, a program might perform the following general steps:

1. Create a structure to store totals by customer.
2. Read the paid orders.
3. For each order, identify the corresponding customer.
4. Add the order total to that customer's value.
5. Convert the accumulated values into a result list.
6. Sort the list by total descending.
7. Output the list.

The imperative approach clearly shows the algorithm and order of operations. However, the writer is responsible for storage structures, missing-data handling, performance, sorting, and error cases. The declarative approach is shorter because it delegates those execution decisions to the database management system.

There is no rule that declarative is always better or imperative is always slower. A declarative engine can choose a poor plan if statistics or configurations are inadequate; a carefully designed imperative algorithm may be better suited to a specialized workflow. Each must be evaluated according to real requirements and environment.

## 5. DSLs Combining Declarative and Imperative Styles

Many real-world DSLs do not sit entirely on one side. They use a declarative part to describe structure, goals, or dependencies while allowing an imperative part to handle specialized actions.

Examples:

- **Gradle:** declares plugins, dependencies, and task dependency relationships; actions inside tasks can contain sequential commands.
- **Make:** declares targets and file dependency relationships; each target's recipe contains commands to run.
- **Ansible:** playbooks describe hosts and tasks in a declarative structure; many modules target a desired state, while task ordering, conditionals, and loops control workflow.
- **SQL and PL/SQL:** queries usually declare what data to fetch; procedures can use variables, loops, and conditional branches to orchestrate work.

When a DSL supports both styles, it is important to understand the boundary of each part. The declarative part is usually advantageous for the engine to plan, check dependencies, or manage state. The imperative part is useful when a specific sequence, side-effecting operation, or control logic is needed that the declarative part cannot express cleanly.

Do not classify solely by surface appearance. A configuration file with braces and blocks is not necessarily imperative; a short snippet of code is not necessarily declarative. Examine the DSL's semantics: is the writer stating a state/result or specifying execution steps?

## 6. Choosing the Right Style

You can use the following questions to choose how to design or use a DSL:

| Question | Leans Declarative | Leans Imperative |
| --- | --- | --- |
| Can the desired state or outcome be clearly described? | Yes | Not clearly enough |
| Does the execution engine have enough knowledge to choose how to do it? | Yes | No |
| Does operation order directly affect meaning? | Little, or can be hidden | Yes |
| Does the workflow have many custom branches, loops, and side effects? | Few | Many |
| Do you want to change optimization strategies without editing the description? | Yes | Not a primary priority |
| Do you need step-by-step control to integrate with other systems? | Little | Yes |

**Prefer declarative** when the problem domain can be well described using rules, relationships, queries, or target states. Examples: data filtering, UI definition, dependency description, and resource configuration.

**Prefer imperative** when work depends on operation order, needs specific conditionals and loops, or must coordinate multiple side effects. Examples: multi-step data migration, custom file processing rules, or multi-branch integration workflows.

**Combine both styles** when most requirements can be described at the goal level but a few steps still need direct control. Keep the declarative part where the engine can manage and optimize it, and let the imperative part handle only truly necessary logic.

When designing a new DSL, this choice must be decided alongside semantics and the execution model. A declarative DSL needs clear definitions of rules, conflict resolution, defaults, and how descriptions turn into plans. An imperative DSL needs clear definitions of execution order, state scope, error handling, and the meaning of each operation. If a DSL combines both, documentation must specify which part is evaluated at configuration time and which runs only at execution time.

## 7. Common Misconceptions

**"Declarative means there is no ordering."** Incorrect. A declarative DSL can still specify result order or precedence order. SQL has ORDER BY; CSS has cascade rules. What matters is that the writer does not have to describe the entire internal sequence of operations.

**"Declarative means there are no algorithms."** Incorrect. The execution engine still has to use algorithms to satisfy the description. For example, a database management system plans queries and chooses table join methods. The algorithm lives in the execution engine rather than being specified directly by the DSL user.

**"Imperative is always low-level."** Incorrect. An imperative DSL can still provide high-level abstractions, such as creating resources, sending messages, or deploying services. Imperative refers to how a workflow is expressed, not its abstraction level.

**"A language can belong to only one style."** Incorrect. Many systems combine declarative configuration with imperative action blocks. Classification should follow the semantic part being examined.

**"Declarative and imperative are synonymous with DSL and general-purpose language."** Incorrect. These are two different axes of distinction. A DSL is defined by the domain scope it serves; declarative or imperative describes how a program expresses work. A DSL can be declarative or imperative, and a general-purpose language can also support both styles.

## 8. Conclusion

Declarative DSLs allow users to describe desired results, rules, or states and let the execution engine decide how to fulfill them. Imperative DSLs allow users to specify sequences of operations, conditionals, and loops to produce an outcome. The declarative style generally keeps goal descriptions concise and enables optimization; the imperative style generally provides control over workflows and side effects.

When reading or designing a DSL, examine the semantics of statements and the role of the execution engine. If statements answer "what should be achieved?", the DSL leans declarative. If statements answer "what steps must be taken?", it leans imperative. When a system needs both, define clear boundaries so programs remain easy to understand, verify, and maintain.
