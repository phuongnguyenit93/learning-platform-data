# Why Do We Need Domain-Specific Languages?

## The Problem: General-Purpose Programming Languages Are Not Always the Best Way to Express Intent

A general-purpose language (often abbreviated as GPL) such as Java, Python, or C# can be used to build many kinds of software. That generality provides broad power and reusability, but it also comes with a consequence: when solving a problem in a narrow domain, the writer often has to express the domain's concepts through lower-level constructs.

For example, a data analyst wants to describe filtering, grouping, and aggregating data. If they use ordinary loops and data structures, they have to manually write how to iterate over records, group items, handle missing values, and compute sums. Most of the source code then describes how to perform the computation rather than the meaning of the request. With SQL, the same intent can be expressed directly using `SELECT`, `WHERE`, `GROUP BY`, and `HAVING`.

The distance between how a domain specialist thinks about a problem and how a programming language forces them to express it is called the *abstraction gap* (or *semantic gap*). When this gap is large, source code tends to contain a lot of auxiliary technical details, making it hard for business stakeholders to read and hard to verify whether the program follows the domain's rules.

Domain-specific languages (DSLs) were created to narrow that gap. A DSL provides vocabulary, constructs, and rules tailored to a specific problem domain, such as data querying, UI description, infrastructure configuration, text processing, or business workflow modeling.

## DSLs Help Express Domain Concepts Directly

Every domain has concepts and relationships familiar to practitioners in that field. A good DSL makes these concepts first-class elements of the language.

- In relational databases, users think in terms of tables, rows, projections, selections, and joins. SQL expresses these operations with query constructs.
- In web UI styling, developers think in terms of selectors, properties, states, and display rules. CSS provides syntax to describe styling rules.
- In text pattern matching, users think in terms of characters, groups, alternations, quantifiers, and positions. Regular expressions provide a concise language for these patterns.
- In infrastructure management, operators think in terms of servers, networks, access permissions, and desired state. Configuration languages like Terraform's HCL describe resources and the relationships between them.

By using the right domain concepts, readers can focus on *what needs to be achieved* instead of tracing every implementation step. This is why DSLs are often declarative: the writer states the desired state, rules, or result, and the execution engine decides how to achieve it. Not every DSL is purely declarative; some domain-specific languages still include sequential or procedural constructs when the problem domain requires them.

### Example: Querying Data

Suppose we need to find the total paid revenue per customer, including only customers whose total revenue exceeds 10 million VND. SQL allows describing this requirement directly:

```sql
SELECT customer_id, SUM(total) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING SUM(total) > 10000000;
```

If written in a general-purpose language, the developer typically has to also describe how to read the data, filter each order, build groups by customer, accumulate revenue, and discard groups that do not meet the condition. Those steps can certainly be written correctly and are useful in a general-purpose program; however, SQL makes the query structure stand out and lets the database management system choose an appropriate execution plan.

## Reducing Boilerplate and Non-Core Details

Within a business domain, many different tasks often repeat the same structural patterns. If each team builds its own expression in a general-purpose language, the code may duplicate transformation, validation, parsing, and error-handling logic.

A DSL can encapsulate common patterns into shared syntax or constructs. For instance, a software build system can use a Makefile to declare targets, dependencies, and commands to run. Developers describe the relationships between targets; the build tool determines the execution order based on those relationships. Similarly, a testing DSL might provide `given`, `when`, `then` constructs to represent initial conditions, actions, and expected outcomes.

When repetitive operations are moved into the language or tool, users can focus on the parts that differ for each problem. This often reduces boilerplate code, documents intent better, and creates opportunities to standardize practices across teams.

However, fewer lines of code do not automatically mean a simpler system. A DSL with overly terse syntax, many implicit rules, or cryptic error messages can take users longer to learn and debug. The goal is to reduce the complexity users have to manage, not merely to reduce character count.

## Enabling Early and Consistent Validation of Domain Rules

A DSL can restrict valid expressions according to the rules of the domain. If the problem domain requires a resource to have a unique name, a field to belong to an allowed set of values, or a workflow step to have specific input preconditions, the DSL tool can check those conditions before execution.

Common layers of validation include:

1. **Syntax checking:** does the input structure follow the DSL grammar? For example, is a statement missing a delimiter or placing a keyword in the wrong position?
2. **Semantic checking:** are the components valid in context? Does a referenced resource exist? Can an operation be applied to that data type?
3. **Domain rule checking:** does the configuration violate domain policies? For example, is a role allowed to grant administrative privileges, or is a workflow step allowed to be skipped?

When these rules are enforced centrally, teams rely less on remembering and reimplementing them in multiple places. A DSL can also help catch errors before running the program or before modifying a live system. However, the level of assurance depends on the quality of the parser, validator, and implemented rules; using a DSL does not automatically make a system safe.

## Creating a Shared Language Between Domain Experts and Developers

Software is usually built by people in multiple roles: business experts, analysts, developers, testers, and operators. Each group has its own way of describing problems. If requirements are only translated into technical source code, business meaning can gradually be lost across handoffs.

A DSL designed with vocabulary close to the field can serve as a shared language. Domain experts can recognize the rules they requested; developers can turn those rules into executable behavior; testers can use the same terminology to create test cases. Thus, a DSL can act as a specification that is readable, verifiable, and in many cases executable.

Illustrative example of a promotional-rules DSL:

```text
RULE "VIP discount"
WHEN customer.segment IS "VIP"
  AND order.total >= 2000000
THEN discount.rate = 10%
```

This is only a hypothetical syntax for illustration. A real system needs to clearly define data types, currency units, precedence among rules, how to handle multiple matching rules, and error reporting. The value of the example lies in expressing conditions and outcomes using terms close to the business domain, rather than hiding them inside nested `if` branches and assignments.

A DSL does not eliminate the need for communication between roles. It simply creates a more unified representation for all parties to review together. Vocabulary must also be agreed upon; if names in the DSL differ from how experts actually speak, the language can increase confusion rather than reduce it.

## Automating and Reusing Domain Knowledge

When a rule is represented in a clear structure, tools can analyze and process it in multiple ways. Depending on its design, a DSL can be:

- directly executed by an interpreter;
- compiled into code in another language;
- transformed into configuration for an existing system;
- statically checked before deployment;
- used to generate documentation, diagrams, or test suites;
- stored as data for diffing, version tracking, and auditing.

For example, infrastructure configuration written in a DSL can be analyzed by a tool to determine which resources need to be created, updated, or deleted. A workflow DSL can be used to render workflow diagrams and orchestrate steps. A testing DSL can generate automated test runs.

This reusability prevents domain knowledge from being completely scattered across individual application codebases. Rules defined once can be consumed by multiple tools or components, provided they adhere to the agreed-upon semantics.

## DSLs and General-Purpose Languages Complement Each Other

DSLs and GPLs address different scopes:

| Aspect | General-Purpose Language (GPL) | Domain-Specific Language (DSL) |
|---|---|---|
| Scope | Many kinds of problems | One domain or a narrow group of tasks |
| Core concepts | General computational constructs such as variables, functions, types, and control flow | Domain concepts such as queries, resources, styles, or business rules |
| Expressiveness | Broad; can build many kinds of solutions | Focused; often concise and clear within the designed scope |
| Users | Typically programmers or software engineers | Can include developers and domain experts, depending on DSL complexity |
| Limitations | May require extensive boilerplate to express specialized tasks | Unsuitable when the problem falls outside the language's scope |

The two types of languages are often used together. A Java application can use SQL to query data, regular expressions to match text patterns, and a configuration DSL to describe rules. Java orchestrates the overall application; each DSL expresses the part of the work it is best suited for.

There are two common ways to implement a DSL:

- **External DSL:** has its own syntax and grammar, typically requiring a dedicated parser or syntax-reading tool. SQL, CSS, and Terraform configuration files are familiar examples of languages with their own domain-specific syntax.
- **Internal (or embedded) DSL:** leverages the syntax and ecosystem of a host language to create an API that reads close to a domain language. For example, a Java library can provide a fluent API to describe queries or rules using chained method calls.

An external DSL can allow syntax closer to business language and separate the representation from the implementation language, but it usually requires investing in a parser, tooling, and error messages. An embedded DSL can reuse the host language's compiler, IDE, libraries, and tools, though its syntax is somewhat constrained by that language and users often need to know the host language.

## When Does Building a DSL Make Sense?

A DSL is useful when a domain has repetitive tasks, relatively stable concepts, and the current way of expressing them incurs high overhead. Signs that a DSL may be worth considering include:

- Multiple teams are rewriting the same kind of code or configuration.
- Source code contains extensive repetitive technical details that obscure business rules.
- Domain experts struggle to read or verify the correctness of implementation code.
- Validity rules need to be checked consistently before execution.
- Non-programmer users need to describe part of a configuration or workflow within safe boundaries.
- The same domain model needs to be used by multiple tools, environments, or applications.

You should not create a DSL merely because you can invent a new syntax. If tasks are rare, rules change constantly, a general-purpose language is already clear enough, or tooling costs exceed the benefits, a regular library, API, or configuration format may be more appropriate.

## Costs and Limitations to Weigh

A DSL solves certain problems by introducing an additional layer of language and tooling. That layer comes with its own costs:

- **Design and maintenance:** the development team must define syntax, semantics, data types, error messages, and backward compatibility across versions.
- **Learning and adoption:** users must learn additional vocabulary and rules. The more a DSL differs from familiar languages, the more critical documentation and tooling become.
- **Debugging:** when results are wrong, the cause could lie in the DSL document, parser, validator, code generator, or target system. Tooling must point out the error location and cause clearly enough.
- **Extensibility:** a DSL designed too narrowly may struggle to meet new needs; uncontrolled expansion can make the language as complex as a GPL.
- **Integration and dependencies:** the DSL needs to connect with existing data, libraries, and tools. If only one tool understands a proprietary format, migrating systems can be difficult.
- **Performance and security:** the DSL runtime must enforce proper resource and access controls. One should never assume that user-supplied configuration or expressions are always safe to execute.

Therefore, the decision to build a DSL should be based on the long-term benefits of standardizing expression and execution in the domain, while accounting for the total cost of owning the language.

## Steps to Shape a Useful DSL

A practical design process usually starts from a recurring problem, not from inventing a clever syntax.

1. **Identify the domain and users:** clarify who will write the DSL, who will read it, and which tasks are in scope.
2. **Collect real examples:** gather existing requirements, configurations, or code snippets to identify recurring concepts and patterns.
3. **Build the domain model:** identify entities, attributes, relationships, operations, and validity rules. This forms the foundation for the DSL's semantics.
4. **Write examples before finalizing syntax:** try expressing typical cases, edge cases, and invalid cases. This helps reveal which syntax is readable and what remains ambiguous.
5. **Choose the implementation form:** decide between an external DSL or an embedded DSL, then determine whether it will be interpreted, compiled, or transformed into another configuration.
6. **Design validation and error messages:** distinguish syntax errors, semantic errors, and domain-rule errors; indicate the location and how to fix them when possible.
7. **Integrate tooling:** consider syntax highlighting, autocomplete, formatting, pre-execution validation, documentation, and workflow integration.
8. **Manage change:** test across versions, define compatibility policies, and provide upgrade paths when semantics change.

A successful DSL usually has a scope narrow enough for users to understand, yet expressive enough to completely solve the chosen problem set. It enables users to talk about the work in the domain's own concepts while letting tools validate and automate common rules.
