# Problem Statement and Goals

## 1. Why Define the Problem Before Building a DSL?

In computer science, many recurring tasks share a relatively stable set of concepts, rules, and operations. For example, relational data querying centers around tables, columns, filters, and joins; regular expressions describe character patterns; build tools describe tasks, dependencies, and outputs; orchestration systems describe resources, services, and deployment states.

Those tasks can be performed using a general-purpose programming language such as Java, Python, or C. However, expressing them in a general-purpose language sometimes forces the author to write many technical details that do not directly reflect the problem's intent. Domain rules can end up scattered across source code, configuration, API calls, and documentation. Readers must understand both implementation mechanics and technical domain concepts just to verify whether a declaration is correct.

A **Domain-Specific Language (DSL)** is designed to express a class of problems within a defined domain using concepts and constructs suited to that domain. A DSL guides authors to focus on what needs to be described while providing rules so the system can validate and process that description.

Before designing syntax or writing a parser, three questions must be answered clearly:

- What specific problem is currently hard to express, hard to validate, or hard to automate?
- Who will write, read, maintain, and execute the descriptions?
- What outcomes must the DSL achieve, and where do its limits lie?

Without establishing these points, a DSL easily becomes a new syntactic layer that fails to solve real difficulties. A language with many keywords or appealing syntax is not necessarily useful if users still have to write the same amount of code, still make the same kinds of mistakes, or have to learn yet another complex model.

## 2. Problems That DSLs Commonly Solve

A problem well suited for a DSL typically exhibits several of the following traits:

1. **The problem domain has recognizable boundaries.** Frequently occurring objects, attributes, operations, and rules can be identified. For instance, the data querying domain has tables, fields, conditions, and joins.
2. **The work is repetitive or structurally stable.** Many people must describe different cases while still sharing a common set of concepts and rules.
3. **Current ways of expressing it carry significant cost.** General-purpose code or generic configuration may contain substantial duplication, be hard to read, be hard to review, or easily allow invalid combinations.
4. **Intent can be modeled with a bounded set of expressions.** Important requirements can be represented with clear syntax and semantics instead of needing to support every capability of a general-purpose language.
5. **There is value in validating or automatically processing descriptions.** The system can parse syntax, check types and constraints, build an execution plan, generate code, or translate descriptions into actions.

These characteristics are evaluation indicators, not mandatory prerequisites in every case. A one-off task with no stable rules or constant churn may not warrant creating a dedicated DSL.

### 2.1. Common Difficulties Without a Suitable DSL

**Gap between intent and execution code.** Users want to describe "fetch paid orders, group by customer, and calculate total amount," yet must write numerous statements for data handling, stream configuration, and library details. Readers have to reverse-engineer the code to grasp the original intent.

**Scattered domain rules.** Some rules live in application code, some in configuration, and others only in documentation. Two development teams may interpret the same concept in different ways.

**Errors appear only at runtime.** Configurations may contain misspelled property names, missing parameters, or incompatible combinations of operations. Without a dedicated model and validation step, errors may only be caught when the job starts executing.

**Difficulty restricting what users are allowed to do.** An API or general-purpose language often permits far more operations than necessary. In a domain with safety, control, or predictability requirements, a bounded set of expressions can be an advantage.

**Difficulty communicating between authors and operators.** A description overly focused on implementation details makes it hard for domain owners to review, approve, or diagnose incidents.

A DSL can reduce these difficulties by bringing domain concepts into a unified model. However, a DSL is effective only when its model, rules, and supporting tools accurately reflect real work.

## 3. Examples of Problems Across Computer Science Domains

| Domain | Content to describe | Familiar DSL or specialized language | Core value |
|---|---|---|---|
| Relational database querying | Data selection, filtering, joining, grouping, and aggregation | SQL | Expresses data operations using constructs close to the relational model |
| Text pattern matching | Character patterns, groups, alternation, and repetition counts | Regular expressions | Concisely describes patterns for searching or validating strings |
| Build automation | Tasks, dependencies, inputs, and outputs | Gradle DSL or build tool DSLs | Declares structured build workflows that can be automated |
| UI description | Components, properties, and layout relationships | HTML and CSS | Declares interface structure and presentation |
| System orchestration | Resources, services, configurations, and desired state | Kubernetes manifests | Declares system state for controllers to reconcile and maintain |

The examples above differ in form and execution mechanism. Some DSLs are embedded in a host language, some use standalone syntax, some are declared in configuration files, and some are processed by dedicated engines. What they share is a deliberate focus on one domain with a purposeful set of concepts and rules.

### 3.1. Illustrative Example: Describing a Data Processing Pipeline

Suppose a team regularly generates revenue reports. A typical requirement is to read order data, keep only paid orders, group by customer, sum the amounts, and write the output to a file. Using a hypothetical DSL, the description might look like this:

```text
pipeline "customer-revenue" {
    source "orders.csv"
    filter status == "PAID"
    group_by customer_id
    aggregate total = sum(amount)
    output "customer-revenue.csv"
}
```

The snippet above is not the syntax of an existing tool; it is an example to clarify DSL thinking. The author describes the steps in data processing domain terms. A tool can parse the description into an intermediate structure, verify that `status`, `customer_id`, and `amount` exist in the data source, confirm that `sum` applies to the corresponding data type, and then generate and execute the processing plan.

If written in a general-purpose language, a programmer might have to manually initialize file readers, filter records, create grouping structures, update sums, and write the file. That approach is more flexible, yet can obscure workflow intent when this is a common operation with stable rules.

The example also shows that a DSL must define exact semantics. How does `filter` handle null values? Does `sum` accept decimals? In what order is output data sorted? Without specifying these details, the same DSL snippet could yield different results across versions or environments.

## 4. Goals of a DSL

The overarching goal is to help users accurately describe intent within a domain using expressions that are easy to understand, rule-governed, and automatically processable. Depending on the problem, specific goals may include:

### 4.1. Expressing Domain Concepts Directly

A DSL should provide names and structures that reflect the objects, attributes, relationships, and operations commonly used by practitioners in the domain. When reading an expression, a reader should recognize what it describes without tracing through layers of function calls or infrastructure details.

This goal does not mean turning every domain term into a keyword. A good design selects concepts with stable meaning, clearly distinguishes easily confused concepts, and avoids exposing internal library details in the language when users do not need to know them.

### 4.2. Reducing Complexity in Repetitive Work

A DSL can package common processing patterns into reusable constructs, reducing boilerplate code and the number of technical decisions users must make themselves. Authors focus on data, rules, or desired outcomes; the tool handles standardized implementation steps.

Effectiveness should be judged by actual work: steps required to write, completion time, readability, and maintenance cost. Shorter syntax that is harder to understand or requires hidden knowledge is not an improvement.

### 4.3. Clarifying and Validating Domain Rules

A DSL needs to express the conditions that make a description valid. Depending on the domain, this can include data types, value ranges, relationships between components, operation ordering, or dependency conditions.

For example, an aggregation step may only reference fields present in the input data; a build task must declare valid dependencies; a resource configuration must follow specified types and limits. If the tool catches errors prior to execution, users can fix problems early and receive diagnostics tied to domain concepts.

### 4.4. Enabling Automation and Consistent Execution

When descriptions follow defined structure and semantics, tooling can process them through a consistent pipeline: parsing, model building, validation, planning, and execution or code generation. This reduces discrepancies caused by different people implementing the same rule in their own ways.

Depending on the goal, the processing output can be a query, source code, configuration, task graph, execution plan, or action on a system. A DSL does not require a standalone compiler; an interpreter, embedded library, or translator can also process a DSL.

### 4.5. Limiting Expressive Power to Increase Control

A DSL typically supports only the operations needed for its domain. A bounded scope helps enforce permissions, prevent inappropriate expressions, predict behavior, and simplify verification. This is an important goal in infrastructure configuration, querying, testing, or automation tools.

Limits must be chosen based on real needs. If a DSL is too restrictive, users will constantly have to escape into a host language or write complex extensions. If a DSL is too broad, it may lose its clarity and controllability benefits.

### 4.6. Supporting Long-Term Maintenance and Evolution

A well-designed DSL needs consistent rules, helpful error messages, automated validation capabilities, and a way to manage version changes. Others should be able to read a description later, understand its effect, and predict impacts when domain structures or rules evolve.

Maintenance goals also cover integration with existing systems, observability during execution, and handling legacy descriptions as the DSL evolves. Ease of writing syntax is only one part of the user experience.

## 5. Defining Scope: How Far Will the DSL Go?

Domain scope is the boundary of concepts and tasks the DSL commits to supporting. This scope must be described clearly enough to avoid two extremes: a language too small to solve the primary task, or a language too broad that turns into an unruly general-purpose language.

When defining scope, clarify:

- **Target users:** programmers, operations engineers, data specialists, testers, or other technically knowledgeable users.
- **Supported tasks:** which tasks are central and how frequently they occur.
- **Core concepts:** entities, attributes, relationships, operations, and states of the domain.
- **Inputs and outputs:** data or resources referenced by descriptions, and the outputs the tool must produce.
- **Constraints:** validity conditions, security limits, performance, environment, and execution permissions.
- **Out-of-scope parts:** rare or overly generic cases that should be handled by a host language, API, or other tools.

For example, a reporting DSL might support reading data sources, filtering, grouping, aggregating, and exporting results. It might not support writing arbitrary algorithms, managing transactions, or controlling UI rendering. Stating limits clearly helps users know when to use the DSL and when to switch to another tool.

## 6. Distinguishing Goals from Implementation Solutions

At the beginning, it is easy to equate the problem with a technical choice, such as "need to write a parser," "need to use ANTLR," "need a JSON-like syntax," or "need to embed the DSL in Java." These are implementation decisions. They should be made only after understanding the problem and goals.

| Questions about problem and goals | Questions about implementation solutions |
|---|---|
| What tasks do users need to describe? | Will syntax use braces, keywords, or function calls? |
| Which concepts belong to the domain and need expression? | Use a hand-written parser or a parser generator? |
| Which descriptions are valid or invalid? | Check via type checker, validator, or compile step? |
| What output needs to be produced? | Interpret directly, generate code, or translate to an intermediate model? |
| By what criteria is success measured? | Which libraries, runtime, and project structure to choose? |

Multiple implementation options can satisfy the same goal. For instance, a DSL can be an **external DSL** with its own syntax and parser, or an **internal/embedded DSL** using a host language's syntax. The choice depends on users, syntactic complexity, tooling integration, validation capabilities, and maintenance cost.

## 7. Criteria for Evaluating Goal Achievement

Goals need to be translated into observable or measurable criteria. Not every project requires all criteria below; pick those tied directly to the problem.

| Criterion group | Evaluation question | Indicator of meeting requirements |
|---|---|---|
| Domain fit | Does the DSL use the right concepts and rules of the domain? | People with domain knowledge understand descriptions and recognize familiar operations |
| Expressiveness | Can core use cases be described completely? | Users do not frequently have to write workarounds or bypass the DSL |
| Readability | Can others understand intent when reading a description? | Naming, structure, and expression ordering are consistent |
| Correctness | Are invalid descriptions caught? | Syntax errors and domain rule errors are reported clearly before execution whenever possible |
| Efficiency | Does the DSL reduce effort compared to the current approach? | Time, boilerplate code, or maintenance cost decreases in representative scenarios |
| Controllability | Can behavior and execution permissions be restricted? | Only permitted operations are accepted and executed |
| Maintainability | Can the language evolve without unexpected breakage? | Appropriate versioning rules, tests, and migration guides exist |
| Integration | Does the DSL work with existing systems? | Inputs, outputs, and errors connect cleanly with current workflows |

Evaluation should use a representative set of scenarios, including normal cases, boundary cases, and invalid cases. Comparing against current practice helps determine whether the DSL delivers real value or simply shifts complexity from one place to another.

## 8. Process for Stating the Problem and Goals

The following process can turn an initial need into a problem description clear enough for the DSL design phase:

1. **Collect real-world scenarios.** Record examples users are handling, how they do them, and points that commonly cause confusion or extra effort.
2. **Identify recurring patterns and shared concepts.** Group scenarios by frequently appearing objects, operations, relationships, and rules.
3. **Describe the current problem.** State who faces difficulties, at which step difficulties occur, their causes, and their consequences.
4. **Define users and scope.** Specify who writes or reads the DSL, supported cases, and out-of-scope cases.
5. **State goals.** Describe desired outcomes using concrete verbs such as express, validate, standardize, automate, or restrict.
6. **Set success criteria.** Choose observable or measurable ways to compare results with the current workflow.
7. **Verify with examples.** Draft several representative descriptions and ask domain users whether they convey intent accurately. At this stage, examples serve to verify the problem model; final syntax need not be locked down yet.

A problem statement can follow this template:

> The **[users]** group needs to describe **[domain task]**. The current approach suffers from **[specific difficulty]**, leading to **[consequence]**. The proposed DSL provides the concepts **[core concepts]** so that users can **[desired outcome]**. The DSL will support **[scope]**, adhere to **[key constraints]**, and be evaluated by **[success criteria]**.

Example filled in for a data reporting problem:

> Data analysts need to describe steps for creating periodic revenue reports. The current approach requires repeating substantial code to read, filter, group, and export data; rules across reports are easily implemented inconsistently. The proposed DSL provides the concepts of data source, filter condition, grouping key, aggregation operation, and output destination so users can describe workflows in a unified structure. The DSL supports defined tabular data transformations, validates field names and data types before running, and is evaluated by accuracy, report creation time, and configuration readability.

## 9. Mistakes to Avoid When Defining Goals

- **Starting from a favorite syntax.** Choosing braces, keywords, or file formats before understanding what users need to do can let aesthetics dominate design.
- **Setting scope too broad.** Trying to support every case increases the number of concepts, rules, and exceptions, making the DSL hard to learn and control.
- **Optimizing only for brevity.** Fewer characters do not guarantee understandability; overly terse syntax can make meaning ambiguous.
- **Ignoring semantics.** Valid syntax is not enough. It is necessary to define what expressions mean, which conditions apply, and how outputs are produced.
- **Failing to identify users.** A language for domain experts may differ from one for programmers or operators; without a clear audience, it is hard to pick the right abstraction level.
- **Omission of success criteria.** Relying solely on a feeling that the DSL is "clean" or "modern" makes it hard for the team to know whether it actually improves the workflow.
- **Ignoring lifecycle costs.** Documentation, tooling support, error messages, testing, version compatibility, and training are all part of the cost of owning a DSL.

## 10. Guiding Conclusion

A DSL problem begins with the need to express and process a group of tasks sharing common traits within a defined domain. The goal of a DSL is to bring domain concepts into expression, reduce unnecessary complexity, clarify rules, support validation, and enable tools to process descriptions consistently.

A DSL proposal is well grounded when its users, real-world scenarios, current difficulties, supported scope, and evaluation criteria are established. Only once those factors are clear does the development team have a sound basis for choosing the appropriate model, syntax, semantics, and implementation approach.

## Self-Check Questions

1. Why should defining the problem be performed before selecting DSL syntax or parsing tools?
2. State three difficulties that can arise when using a general-purpose programming language to describe a specialized domain task.
3. In the data processing pipeline example, point out the domain concepts and state two semantic rules that the DSL needs to define.
4. Distinguish a DSL's goals from implementation decisions such as using a custom parser or embedding the DSL in Java.
5. State a DSL problem in a computer science domain you know, including users, current difficulties, scope, and success criteria.
