# Characteristics of Domain-Specific Languages (DSLs)

## Learning Objectives

After this lesson, learners can:

- Explain what a Domain-Specific Language (DSL) is and distinguish it from a general-purpose programming language.
- Identify the common characteristics of a DSL through its syntax, semantics, scope of use, and how it models business logic.
- Distinguish external DSLs from embedded DSLs, and understand that a DSL can be declarative or imperative.
- Evaluate the benefits, limitations, and suitability of a DSL for a given problem.

## 1. What Is a DSL?

A Domain-Specific Language is a language designed to describe problems or perform tasks within a relatively specific domain. That domain could be querying data, formatting interfaces, building software, describing business workflows, configuring infrastructure, or testing.

Unlike a General-Purpose Language (GPL) such as Java, Python, or C#, a DSL focuses on a group of concepts and operations of an application domain. DSL writers typically express directly what they want within that domain instead of having to describe every computational step at a low level.

Some familiar examples:

| DSL | Domain of Use | What the Writer Describes |
|---|---|---|
| SQL | Relational databases | Tables, columns, filter conditions, joins, and query results |
| Regular expressions (regex) | String searching and validation | Character patterns to find or match |
| CSS | Web interface presentation | Element selectors and display rules |
| HCL in Terraform | Infrastructure description | Resources, configurations, and relationships among infrastructure components |
| Makefile | Build process automation | Targets, dependencies, and commands to run |

These examples take different forms, but all provide concepts and structures tailored to a specific kind of task. For example, SQL allows describing the data to retrieve and query conditions without forcing the writer to implement an algorithm to scan each record manually.

A data format or configuration file does not automatically become a DSL merely because it has its own syntax. One must examine whether it provides a language, rules, and concepts to express tasks in a domain. For example, YAML is primarily a data serialization format; a system can use YAML to represent a specialized configuration DSL, but YAML itself is not inherently that system's DSL.

## 2. Core Characteristics of a DSL

There is no single formal checklist that every DSL must satisfy. However, the characteristics below are commonly used to identify and evaluate a DSL. A good DSL should make work in its domain clear, meaningful, and controllable.

### 2.1. Focus on a Specific Problem Domain

The most important characteristic is an intentional scope of application. A DSL provides expression for a domain, such as querying data, designing typography and colors, or describing order-processing flows.

A narrow scope allows the language to dedicate its vocabulary and constructs to important domain concepts. SQL has constructs like SELECT, FROM, WHERE, and JOIN; regex has symbols representing character classes, repetition counts, and groups; CSS has selectors, properties, and values.

A limited scope is not necessarily a drawback. A DSL does not need to solve every type of problem. It only needs to express tasks within its defined scope well. When a requirement goes beyond that scope, the system may need a general-purpose language or an extension mechanism.

### 2.2. Use of Domain Concepts and Vocabulary

DSLs typically place concepts already familiar to practitioners in the domain at the center of the language. Command names, structures, and parameters reflect real-world objects or operations.

For example, in SQL, users work with tables, rows, columns, joins, and conditions. In a DSL describing sales workflows, concepts might include orders, customers, statuses, approval conditions, and shipping actions.

Using accurate domain vocabulary helps bridge the gap between how experts describe the work and how the system represents it. However, familiar names are only helpful when their meanings are defined consistently. A natural-sounding keyword with multiple interpretations makes the language harder to use.

### 2.3. Appropriate Abstraction Level for Domain Users

A DSL typically hides part of the implementation details so the writer can focus on the goal of the task. An SQL query writer can specify the dataset to retrieve and filter conditions without managing how each data page is read, how memory is allocated, or how disk access is scheduled.

The level of abstraction must fit the domain. If the abstraction is too low, users still have to deal with many technical details and the DSL provides little value. If the abstraction is too high or hides too many rules, users struggle to predict results, debug, and handle edge cases.

Thus, good abstraction is not simply about making code shorter. It retains the information that matters to the domain while reducing unnecessary details for the task being described.

### 2.4. Concise and Meaningful Expression Within the Domain

A DSL often allows describing a domain operation with a compact construct. That construct can replace many lines of general-purpose code or a sequence of technical operations.

For example, the following query directly describes the set of students with grades of 8 or higher, sorted in descending order by grade:

~~~sql
SELECT ten, diem
FROM sinh_vien
WHERE diem >= 8.0
ORDER BY diem DESC;
~~~

Readers can recognize the goal of the query through familiar keywords and structure. If writing the same functionality in a general-purpose language, the program would likely have to explicitly show how to fetch data, iterate over elements, check conditions, and sort.

Conciseness is only valuable when meaning remains clear. Creating many shorthand symbols or overly dense syntax can make code shorter but harder to read and maintain.

### 2.5. Well-Bounded Syntax and Usage Rules

Syntax governs how to write a valid expression or statement: which keywords are used, which components must appear, their order, and how they are grouped.

Because it focuses on one domain, a DSL usually has a smaller set of constructs than a general-purpose language. For example, regex defines operators for character classes, groups, alternation, and repetition. CSS defines selector structures along with property and value declarations.

Constraining syntax helps parsers detect many invalid forms. However, easy-to-learn syntax does not depend solely on the number of rules. A language with few rules that are hard to predict can still cause confusion.

### 2.6. Well-Defined Semantics

Semantics explains what a valid construct means and what result it produces when executed or interpreted. Two statements with identical syntax but different semantics will lead to different behavior.

A DSL needs to clearly specify issues such as:

- In what order expressions are evaluated.
- How missing values, null values, or errors are handled.
- Which data types are allowed in each position.
- Whether an operation has side effects or only produces a descriptive result.
- What the precedence rules are between operators and conditions.

For example, in a conditional expression, users need to know how AND and OR are grouped. If precedence is unclear, the same expression may be understood differently by the writer and the system.

Clear semantics makes a DSL easier to learn, test, and support with tooling. It also helps users predict outcomes before running a configuration or workflow.

### 2.7. Geared Toward Readability and Target Users' Workflows

DSL users can be programmers, system administrators, data analysts, designers, or business experts. Therefore, a DSL must consider the knowledge and habits of its target user group.

A language for data specialists might prioritize query constructs and data transformations. A language for UI designers might use concepts such as colors, spacing, fonts, and layout.

Readability does not mean a DSL must resemble natural language. A symbol-based DSL can be very readable to those familiar with the domain, such as regex for people who regularly process string patterns. Conversely, English-like statements can still be confusing if their rules lack consistency.

### 2.8. Support for Validation and Error Detection

Because its scope is bounded, a DSL can apply domain-appropriate checks. Tooling can check syntax, data types, resource names, valid attributes, dependency relationships, or business rules.

For example, a UI configuration DSL can report an error when an unsupported property is used. A workflow DSL can detect a step referencing a non-existent state. A query DSL can report an error when a column name is invalid.

Error messages should indicate the location, cause, and possible fix. If a DSL only reports that a configuration is invalid without explaining why, productivity gains drop significantly.

### 2.9. Composability and Reusability of Constructs

Tasks in a domain are often assembled from smaller parts. A DSL can support naming expressions, reusing rules, combining conditions, splitting configurations into modules, or referencing defined components.

For instance, SQL queries can join tables with JOIN, combine conditions with AND and OR, or organize subqueries. CSS allows grouping selectors and reusing rules via classes. Build tools allow one target to depend on other targets.

Composability helps avoid repetition and supports scaling programs. However, reuse mechanisms must be clear enough for readers to trace relationships between components.

### 2.10. Tied to a Domain Execution Environment or Tooling

A DSL usually requires an interpreting or executing component. That component could be an interpreter, compiler, parser, code generator, query engine, or application that understands the DSL format.

For example, a database management system parses and executes SQL queries; a browser processes CSS to render web pages; Terraform reads HCL to plan and manage infrastructure resources.

The accompanying environment directly affects the experience of using a DSL. An editor with syntax highlighting, autocomplete, error checking, and reference documentation helps users work more effectively. A DSL with good syntax but lacking tooling and documentation can still be hard to adopt in practice.

## 3. Summary Table of Characteristics and Value

| Characteristic | Value Delivered | Evaluation Question |
|---|---|---|
| Domain focus | Keeps the language scoped to the right work | What exact class of problems does the DSL solve? |
| Domain vocabulary | Helps users express ideas using familiar concepts | Do the names accurately reflect business concepts? |
| Appropriate abstraction | Reduces unnecessary technical details | Do users retain control over important behavior? |
| Concise expression | Describes tasks with fewer specialized constructs | Is the short code still easy to understand? |
| Clear syntax | Enables consistent writing and parsing of expressions | Are the writing rules predictable and consistent? |
| Defined semantics | Helps predict and test results | Does every construct have well-defined behavior? |
| Readable for target users | Bridges the gap between business logic and technical representation | Who will read and edit the DSL? |
| Domain validation | Detects errors earlier and more accurately | Which rules can tooling validate? |
| Composition and reuse | Reduces duplication and supports scaling | How can constructs be combined and managed? |
| Supporting tooling | Makes writing, checking, and operating convenient | Are there suitable parsers, documentation, debuggers, or IDE support? |

These characteristics are interconnected. For example, domain vocabulary only works when semantics are clear; constrained syntax improves validation when tools understand domain rules; reusability requires structures that remain readable.

## 4. Ways to Classify DSLs

DSLs can be classified by implementation approach or by expressive style. These classifications describe different dimensions and are not mutually exclusive.

### 4.1. External DSL

An external DSL has its own syntax, separate from that of a general-purpose programming language. Typically, it requires a dedicated parser or specialized tool to read and process.

SQL, regex, and CSS are familiar examples. Writers use the syntax of that specific language, and a corresponding tool parses and interprets the content.

The advantage of this approach is that the language can be designed closely around the domain without being completely bound by a host language's syntax. In return, the development team must build or integrate a parser, error reporting, editing tools, documentation, and syntax maintenance mechanisms.

### 4.2. Embedded DSL (or Internal DSL)

An embedded DSL is built inside a host language. It leverages the syntax, data types, functions, objects, or mechanisms of the host language to create specialized expression.

For example, Gradle Kotlin DSL uses Kotlin syntax to describe build configurations. LINQ in C# provides data-query constructs integrated into the C# language and ecosystem.

The advantage of an embedded DSL is that it can reuse the host language's compiler, type system, libraries, debugger, and existing tools. The disadvantage is that syntax and expressiveness can be constrained by the host language; users may also need to know the host language before using the DSL.

| Criterion | External DSL | Embedded DSL |
|---|---|---|
| Syntax | Has its own syntax | Based on host language syntax |
| Parsing | Usually needs a separate parser or tool | Usually leverages the host language's parser and mechanisms |
| Design freedom | Higher; can closely match the domain | Influenced by the host language |
| Tooling | Requires investment to build or integrate | Can leverage existing tooling |
| Users | May only need to learn the DSL | Often need to know the host language as well |

### 4.3. Declarative DSL vs. Imperative DSL

This classification is based on expressive style, not on whether the DSL is external or embedded.

- **Declarative:** the writer states the desired result, conditions, or state; the system decides how to carry it out. SQL is a classic example: a query describes the data to fetch and the conditions to apply.
- **Imperative:** the writer describes the steps or actions to perform. An automation DSL can provide sequential commands, conditionals, and loops to control a process.

A DSL can combine both styles. Choosing which style depends on the nature of the task and the level of control users need.

### 4.4. Textual DSL vs. Visual DSL

Textual DSLs represent models using keywords, expressions, or character structures. Visual DSLs use diagrams, blocks, nodes, or graphical notation. For example, BPMN provides notation for modeling business processes.

Visual DSLs can help users see relationships and processing flows. However, large models easily become cluttered; version comparison, merging changes, and automated processing are sometimes more convenient with textual representations. Some tools support converting between visual and textual representations.

## 5. How Does a DSL Differ from a General-Purpose Programming Language?

A general-purpose language is designed to solve many types of problems. It usually provides variables, data types, functions, control structures, modules, and interoperability with many libraries. A DSL focuses such constructs on a specific domain or provides a specialized way to express that domain.

| Aspect | DSL | General-Purpose Programming Language |
|---|---|---|
| Scope | One defined domain or group of tasks | Many domains and task types |
| Vocabulary | Prioritizes domain concepts | General computational concepts and abstractions |
| Constructs | Optimized for domain operations | Has many constructs for building general programs |
| Expressiveness | Can be very concise in the target domain | Flexible for many forms of algorithms |
| Extensibility | Usually limited by DSL scope and extension mechanisms | Usually broader thanks to ecosystem and libraries |
| Primary users | Domain practitioners and developers supporting the domain | Primarily software developers, depending on the language |

For example, SQL expresses filtering and joining data using query constructs. Java can perform the same job, but writers usually have to use more general constructs and libraries. SQL is convenient when the task belongs to the data-querying domain; Java is more flexible when building broad application logic, coordinating multiple services, or implementing custom algorithms.

The two types of languages can be used together. A Java application can send an SQL query to a database, process the results in Java, and then use another DSL to configure or automate the build process.

## 6. Illustrative Example of How a DSL Models a Domain

Suppose a sales system needs to apply a free-shipping rule for orders with a total amount of 500,000 VND or more. A hypothetical DSL for sales rules could express it as follows:

~~~text
rule "mien_phi_van_chuyen" {
    when order.total >= 500000
    then order.shipping_fee = 0
}
~~~

This is an illustrative syntax invented for this lesson, not the syntax of an existing product or language. It demonstrates several DSL design decisions:

1. **Domain vocabulary:** order, total, and shipping_fee are concepts of an order.
2. **Purpose-driven constructs:** when denotes the condition; then denotes the action when the condition holds.
3. **Abstraction:** the writer describes the business rule without writing loops to iterate over orders or making direct database calls.
4. **Scope limitation:** expressions only need to support conditions and actions permitted in the sales-rule system.
5. **Validatability:** tooling can verify that order.total is a valid field, the comparison value is numeric, and shipping_fee can accept the assigned value.

A simple grammar for the example can be sketched as follows:

~~~text
rule        ::= "rule" STRING "{" condition action "}"
condition   ::= "when" EXPRESSION
action      ::= "then" ASSIGNMENT
ASSIGNMENT  ::= FIELD "=" VALUE
~~~

This grammar only describes the syntactic skeleton. To implement a real DSL, the development team must also define expression semantics, data types, currency units, field modification permissions, behavior on missing data, and error handling. For instance, the system needs to specify clearly whether 500000 is an amount in Vietnamese dong or another currency.

This example shows that DSL design does not stop at picking readable keywords. Every construct must have precise meaning and be capable of being validated, interpreted, or executed by tools.

## 7. Benefits and Limitations of DSLs

### 7.1. Benefits

- **Increased productivity in the target domain:** common operations can be expressed directly, reducing duplicate code.
- **Reduced gap between business and engineering:** vocabulary and constructs reflect how domain experts describe the work.
- **Consistent rules:** users share the same syntax and semantics, reducing arbitrary interpretations.
- **Specialized validation support:** tooling can catch domain-rule errors before execution.
- **Separation of description from execution mechanism:** in many cases, the same description can be processed by different engine versions without requiring users to rewrite all rules.
- **Improved communication:** a well-designed DSL can help business experts and developers collaborate around a shared model.

### 7.2. Limitations and Costs

- **Limited scope:** a DSL may not be able to express requirements outside its designed domain.
- **Build and maintenance cost:** a custom DSL requires a specification, parser or processor, documentation, developer tooling, and versioning processes.
- **Hard to debug without tooling:** when a DSL statement translates into multiple execution steps, users need a way to trace from results back to the source expression.
- **Risk of adding extra complexity:** an inconsistently designed DSL can force users to learn additional rules without commensurate benefit.
- **Platform lock-in:** a DSL may become tightly coupled to a specific runtime, system, or vendor.
- **Risk of misdirected expansion:** adding too many general-purpose features can cause a DSL to lose focus and resemble a general-purpose language without a matching ecosystem.

Therefore, not every problem needs a new DSL. If a library, API, existing configuration format, or general-purpose language already handles the job well, creating an extra DSL can increase costs without delivering clear benefits.

## 8. When Should You Consider Building a DSL?

A DSL is usually worth considering when a group of users must repeat many similarly structured tasks within the same domain, domain concepts are relatively stable, and the current representation is hard to read or error-prone.

Some positive indicators:

- There are many repetitive rules or configurations that all follow a common model.
- Domain experts need to read or edit task descriptions without understanding the entire application codebase.
- Valid constructs and business rules can be clearly defined for automated checking.
- A shared set of tools can process many DSL descriptions and yield long-term benefits.

Conversely, a DSL may not be suitable if requirements appear only once, the domain changes constantly, tasks are too varied, or the current general-purpose language already expresses them clearly. Before building a DSL, prototype with a set of real tasks and compare readability, implementation cost, validatability, and maintenance cost.

## 9. Questions Used to Evaluate a DSL

When assessing whether a DSL is appropriate or well designed, you can use the following questions:

1. **Domain and users:** What field does the DSL serve? Who writes, reads, and maintains it?
2. **Tasks:** Which common tasks are directly supported? Which cases fall out of scope?
3. **Vocabulary:** Do command names and concepts match the terminology domain users actually use?
4. **Syntax:** Are the constructs consistent, predictable, and easy to spot errors in?
5. **Semantics:** Does every expression have deterministic, well-documented, and testable behavior?
6. **Abstraction:** Does the DSL reduce technical details while retaining necessary control?
7. **Validation:** Can tooling detect syntax, data-type, and domain-rule errors at the appropriate time?
8. **Integration:** How does the DSL connect with existing systems and development workflows?
9. **Maintenance:** Are there mechanisms for versioning, backward compatibility, documentation, and configuration migration?
10. **Effectiveness:** Do gains in productivity, accuracy, and communication outweigh build and operational costs?

## 10. Self-Check Exercises

### Exercise 1: Identifying DSLs

For each example below, state its domain of use and explain why it can be considered a DSL:

- An SQL query using SELECT, WHERE, and ORDER BY.
- A regex expression used to validate postal codes.
- A CSS file specifying colors and spacing of UI components.
- A Java program processing a list of orders using loops and conditionals.

Hint: consider the scope, vocabulary, constructs, and purpose of each language. Java is a general-purpose language; using it to solve an order-processing problem does not make it a DSL.

### Exercise 2: Classifying DSLs

Classify SQL and Gradle Kotlin DSL according to the following criteria:

- External or embedded?
- Primarily declarative or imperative?
- Textual or visual?

Explain why these criteria describe different dimensions of a DSL.

### Exercise 3: Designing a Small DSL

Suppose you need to describe discount rules for an online store. Propose:

- Three to five concepts from the sales domain.
- Syntax for a condition to apply a discount.
- Syntax for an action to calculate or assign a discount rate.
- Two valid rules and two cases that should report errors.

Then explain how your DSL helps business staff understand the rules more easily and what rules are still missing for safe execution.

### Exercise 4: Analyzing Options

One team only needs to create a configuration file containing three fixed values. Another team needs to manage hundreds of conditional routing rules edited by multiple business analysts and requiring automated validity checks.

In which case would building a dedicated DSL make more sense? Explain based on frequency of use, domain stability, number of users, validation capability, and maintenance cost.

## Conclusion

A DSL is a language optimized for a problem domain. Its common characteristics include specialized scope, domain vocabulary, appropriate abstraction level, concise expression, clear syntax and semantics, domain validation, composability, and tooling support. A DSL can be implemented as an external language or embedded in a host language; it can also use declarative, imperative, textual, or visual styles. The value of a DSL lies in enabling more effective expression and control of work within a domain, so the decision to use a DSL must weigh both its benefits and its design and maintenance costs.
