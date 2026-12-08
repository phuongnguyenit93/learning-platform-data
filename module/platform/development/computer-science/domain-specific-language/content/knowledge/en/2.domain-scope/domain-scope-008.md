# Variants and Extension Points

A DSL (*Domain-Specific Language*) is designed to express work within a problem domain. However, a DSL does not come in a single form. Some DSLs use custom textual syntax, while others are embedded in a programming language; some describe desired outcomes, while others describe step-by-step execution. Some DSLs have a very narrow scope, whereas others serve a general activity that appears across many fields.

When examining domain scope, a DSL should be viewed along two related dimensions: **variants** indicate how the DSL is structured and used; **extension points** indicate where and how users can add new concepts, rules, or capabilities to the DSL.

## 1. Dimensions for Classifying DSLs

The classifications below describe different design dimensions. They are not mutually exclusive categories. A single DSL can simultaneously be external, textual, declarative, and extensible via plugins.

### 1.1. By Domain Scope: Vertical DSLs and Horizontal DSLs

A **vertical DSL** focuses on a specific industry or business domain. Its vocabulary and rules reflect specialized knowledge in that domain.

Examples:

- A language describing insurance contracts may include concepts for policies, benefits, premiums, and payout conditions.
- A language modeling manufacturing workflows may describe production lines, stages, equipment, and quality standards.
- A language describing financial transactions may express orders, accounts, limits, and settlement rules.

A vertical DSL helps domain experts express rules close to how they understand their work. In return, it requires an accurate domain model and typically has a narrower applicability.

A **horizontal DSL** focuses on a type of activity that can appear across many industries or projects. Examples:

- SQL focuses on querying and manipulating relational data and is used across many fields.
- Regex describes text patterns and is used in many types of applications.
- Build configuration languages describe targets, dependencies, and software build tasks.

Horizontal DSLs are often reusable in many places because they center on a shared task. Even so, users still need to connect the DSL's general concepts to their system's specific model.

The vertical/horizontal distinction depends on how the domain is scoped. A query DSL may be horizontal across industries, yet specialized within the scope of a specific database management system.

### 1.2. By Implementation Approach: External DSLs and Embedded DSLs

An **external DSL** has its own syntax, usually stored in files or entered into a dedicated tool. That tool parses syntax, validates rules, and interprets or translates the DSL content.

For example, SQL has its own query syntax parsed by a database management system. CSS has declarative presentation syntax processed by browsers. Authors do not need to express these statements in Java or Python syntax.

An **embedded DSL** (or *internal DSL*) is built inside a *host language*. The DSL leverages the host language's syntax, functions, objects, operators, or type system to create notation close to the domain language.

For example, a Kotlin library can provide a DSL to declare build tasks:

```kotlin
tasks.register("packageApp") {
    dependsOn("compileApp")
    doLast {
        println("Packaging application")
    }
}
```

The snippet still obeys Kotlin syntax, yet names like `tasks`, `dependsOn`, and `doLast` form a vocabulary oriented toward the build domain. Gradle Kotlin DSL is an example of organizing an embedded DSL.

| Criterion | External DSL | Embedded DSL |
|---|---|---|
| Syntax | Can design custom syntax | Based on the host language's syntax |
| Parsing | Usually requires a custom parser or tool | Usually leverages the host language's parser and compiler |
| Integration | Needs mechanisms to connect with external programs and tools | Can directly call host language types, functions, and libraries |
| Experience | Can be closer to business language | Can benefit from the host language's IDE, type checking, and debugging |
| Limitations | Must build and maintain custom syntax and tooling | Syntax is somewhat constrained by the host language |

Neither choice is universally better. External DSLs fit when independent syntax is needed, easy exchange across multiple tools is desired, or target users do not want to write in a host language. Embedded DSLs fit when users are primarily programmers and integration with existing source code is important.

### 1.3. By Expression Style: Declarative and Imperative

A **declarative DSL** describes desired state, outcomes, or rules. The execution engine is responsible for determining the steps needed to achieve that outcome.

SQL example:

```sql
SELECT name
FROM employees
WHERE department = 'Engineering';
```

The statement specifies the data to retrieve and the filter condition. The author does not have to specify in what order the database engine must scan individual data pages.

An **imperative DSL** describes steps or actions to execute in sequence. For example, an automation DSL might allow declaring sequential steps to load data, validate, transform, and save results.

A DSL can also blend both styles. A configuration file may declare desired state, while extensions allow writing concrete processing steps. Therefore, declarative and imperative should be viewed as a design spectrum rather than a conclusion drawn solely from a language's label.

### 1.4. By Interaction Mode: Textual and Visual

A **textual DSL** represents programs using characters, keywords, expressions, and text structures. SQL, CSS, regex, and HCL are familiar examples. Text is convenient for version control, searching, diffing changes, and automated generation.

A **visual DSL** represents models using diagrams, blocks, nodes, or connections. Users can drag and drop components to describe workflows, business processes, logic circuits, or data flows.

For example, in a workflow automation tool, users might connect `Trigger`, `Filter`, `Transform`, and `Send` blocks to describe a processing flow. Each block represents an operation in the domain.

Visual DSLs help users see relationships and processing flows, yet require careful design to avoid oversized diagrams or hard-to-manage diffs. Some systems allow converting back and forth between visual and textual representations to combine the strengths of both.

## 2. Degree of Openness of a DSL

Besides classification by form, DSLs also differ in how much they allow users to extend them.

A **closed DSL** provides a predefined set of syntax and capabilities. Users can configure input data or select options the DSL already supports, but cannot add new constructs or behaviors to the language themselves.

A **configurable DSL** allows tuning parameters, declaring variables, loading files, reusing modules, or composing existing components. This expands use cases without necessarily changing the DSL's syntax or semantics.

An **extensible DSL** provides interfaces or mechanisms to add new behaviors, such as functions, data types, operators, resource kinds, rules, or plugins. Extensibility may stay at the library and API level, or reach down into the parser, type checker, and runtime.

These three levels are practical design descriptors, not a rigid taxonomy. A DSL may be closed in syntax yet open in extension functions; another DSL may let plugins add resource types while keeping the grammar unchanged.

## 3. What Is an Extension Point?

An **extension point** is a designed place or interface for adding capabilities to a DSL without rewriting the entire processing tool. An **extension mechanism** is how users or developers utilize that point.

For example, a data pipeline DSL might provide an extension point for registering new transformations. Users could add a `normalize_dates` operation to the built-in set of operations. When the pipeline encounters that operation name, the engine invokes the registered implementation.

Extension points need a clear contract: operation name, input types, output types, parameters, error reporting, and execution conditions. If the contract is unclear, extensions easily conflict or behave differently across environments.

## 4. Common Layers of Extension Points

A DSL can support extensibility across several layers. Not every DSL needs all of these layers.

### 4.1. Data and Configuration Extensions

This is usually the simplest level. Users can provide values, variables, parameters, aliases, config files, or reusable modules.

For example, a deployment config DSL might allow declaring environment settings:

```yaml
environment: staging
replicas: 3
region: asia-southeast1
```

Changing values enables reusing the same structure across environments. However, changing configuration does not mean adding new syntax or capabilities to the DSL.

### 4.2. Library, Function, and Domain Rule Extensions

A DSL may allow registering new functions, filters, validators, or business rules. Users still write using existing syntax, yet gain additional operations to invoke.

For instance, SQL supports *user-defined functions (UDFs)* in many database management systems. New functions add computations or operations callable in queries. Some DBMSs also support user-defined data types, operators, or stored procedures.

Library-level extension fits when the language's structure is already expressive enough, while the built-in set of operations does not cover every need.

### 4.3. Module and Template Extensions

Modules allow grouping related declarations into importable, reusable components. Templates or macros can generate recurring structures from parameters.

For example, an infrastructure DSL may allow packaging a group of network resources into a module. Multiple projects invoke the module with different parameters instead of copying the entire declaration.

Modules help organize and share domain models. Versioning, input interfaces, and dependencies must be managed so changing a module does not break its consumers.

### 4.4. Syntax and Semantics Extensions

Some DSLs allow adding new syntactic constructs, operators, expressions, or rules. This is a deep level of extension because it affects how DSL programs are parsed and understood.

For example, a query language might let plugins register new operators; a rule language might allow defining syntax for a specific business condition. The tooling must know how to parse the new construct and check its meaning.

Syntax extensions make a language more flexible, yet also complicate documentation, formatters, IDEs, parsers, and validation tools. If multiple teams invent different syntax, DSL code can become hard to read and hard to share.

### 4.5. Engine, Backend, and Integration Extensions

A DSL may allow adding execution engines, code generators, adapters, or connectors to external systems. The DSL describes intent, while a new backend determines how to turn that intent into actions on a specific platform.

For example, a pipeline DSL can keep the same step descriptions while running on a local engine or a distributed engine. An infrastructure DSL can use providers to add support for a new cloud platform or service.

In Terraform, providers add resource types and data sources that HCL configurations can reference. Providers extend the tool's domain and integration capabilities; it does not mean each provider adds new syntax to the HCL grammar.

### 4.6. Developer Tooling Extensions

A DSL can support plugins for IDEs, formatters, linters, static analyzers, code completion, documentation, or visualization tools. These extensions improve developer experience without necessarily changing the language or runtime behavior.

For example, a configuration DSL can have a linter checking invalid resource names and an IDE plugin offering autocomplete for allowed fields. Such tools help catch errors early, especially when the DSL is used across many projects.

## 5. Comprehensive Example: Data Pipeline Processing DSL

Suppose a team builds a small DSL to describe data processing workflows. The hypothetical syntax below only illustrates the idea, not the syntax of a specific tool:

```text
pipeline "daily-report" {
    source "employees.csv"
    transform filter_department("Engineering")
    transform normalize_dates("yyyy-MM-dd")
    sink "report.parquet"
}
```

The DSL has pipeline-domain vocabulary: `pipeline`, `source`, `transform`, and `sink`. Authors describe sources, transformation steps, and data storage sinks.

Initially, the engine supports only a few built-in transformations. Later, the team can extend it in several ways:

| Need | Extension point | Result |
|---|---|---|
| Change paths per environment | Variables and config parameters | Same pipeline runs against different input data |
| Add employee ID normalization operation | User-registered function or transform | Adds a transformation without changing pipeline structure |
| Reuse a group of data-cleaning steps | Module or template | Multiple pipelines share one standard process |
| Read data from object storage | Data source connector or plugin | DSL supports an additional source type |
| Run on a distributed engine | Execution backend or adapter | Keeps pipeline description while changing runtime environment |
| Autocomplete transform names in IDE | Developer tooling plugin | Authors easily discover available capabilities |

The example shows that extending a DSL does not necessarily mean changing syntax. Many needs can be addressed by adding libraries, modules, connectors, or backends. Only when current expression mechanisms cannot represent a new concept should grammar extension be considered.

## 6. Designing Controlled Extension Points

Extensibility helps a DSL adapt to many scenarios, yet every extension point also introduces another contract the tool must maintain. Good design balances customizability with consistency.

### 6.1. Identify the Right Layer to Extend

First, determine whether the need belongs to data, domain operations, reusable structures, syntax, the engine, or developer tooling. If only a new transformation is needed, a function registration API may suffice; there is no need to add keywords or alter the grammar.

### 6.2. Define a Stable Contract

Each extension should specify rules for:

- Name and namespace to avoid collisions.
- Input and output data types and structures.
- Required parameters, default values, and validation rules.
- Error reporting conventions and diagnostic information.
- API versioning, compatibility, and upgrade paths.
- Resource access permissions if the extension can read files, make network calls, or perform external actions.

A clear contract allows extensions to be developed and tested independently from the DSL core.

### 6.3. Control Safety and Reliability

Extensions may execute code or access system resources. Tooling must consider trust boundaries, permissions, resource limits, and isolation. For configuration DSLs, also prevent a plugin from silently altering the meaning of configuration elsewhere.

Important rules should be checked before execution. If the DSL aims for reproducible results, clearly specify how time, ordering, shared state, and external dependencies are handled.

### 6.4. Preserve Readability and Compatibility

Do not let every extension invent a completely different notation for the same concept. Consistent naming conventions, formatting, documentation, and error messages are needed. When changing APIs or semantics, provide versioning and a migration path so existing projects continue working for an appropriate period.

### 6.5. Extend Only When Needed in Practice

A small DSL with a clear domain is usually easy to learn and control. Extending every layer from the start forces the system to maintain numerous interfaces and rules that nobody may use. Start from real use cases, observe which parts change frequently, and design extension points there.

## 7. Choosing Variants and Extension Strategies

When designing or selecting a DSL, the following questions help determine the right form:

1. **How broad is the domain?** Does the DSL serve one specific industry or a shared activity across many fields?
2. **Who are the authors?** Do business experts need to read and edit directly, or is the audience primarily programmers?
3. **How must it integrate with source code?** Is custom syntax more beneficial, or is an embedded DSL in an existing language more convenient?
4. **What needs to be described?** Do users only declare desired state, or do they need to control execution steps?
5. **Which representation fits best?** Text benefits version control, while visual representations can help with diagrams and workflows.
6. **What needs to change over time?** Parameters, domain operations, resource types, syntax, or backends?
7. **Who maintains extensions?** Are there teams, documentation, tests, and compatibility commitments for extensions?

One DSL can combine multiple choices: for instance, a textual, external, declarative DSL with horizontal scope, extensible via modules and plugins. Choosing variants should be grounded in users, the problem domain, deployment environment, and maintenance cost.

## 8. Misconceptions to Avoid

**Extending capabilities does not mean extending syntax.** Adding functions, providers, or connectors can add behaviors while the grammar remains unchanged.

**Configuration parameters are not always extensions.** Changing input values usually just creates another configuration. It becomes an extension mechanism in a broader sense only when the DSL is designed for users to add reusable components or behaviors.

**An embedded DSL is not just an ordinary library.** An API forms an embedded DSL when it provides deliberate vocabulary, structure, and combinators to express a domain. However, not every function call needs to be labeled a DSL.

**An extensible DSL does not mean allowing everything.** A language can be open at the function and plugin layers while still restricting syntax, access rights, and action types to preserve consistency.

**Multiple variants can coexist.** A single DSL can be vertical, embedded, declarative in style, and plugin-extensible. These labels describe different design dimensions.

## 9. Takeaways

- DSLs can be classified by domain scope, implementation approach, expression style, and interaction mode.
- Vertical DSLs focus on an industry or business domain; horizontal DSLs focus on an activity usable across many fields.
- External DSLs have custom syntax and parsing tools; embedded DSLs leverage a host language's syntax.
- Extension points are interfaces designed to add data, operations, modules, syntax, backends, or tooling.
- Controlled extensibility requires clear contracts, versioning, error checking, permission limits, and documentation.
- Extend only at the layer that solves the actual need; not every DSL needs plugins or customizable syntax.

## 10. Self-Check Questions

1. How do vertical DSLs and horizontal DSLs differ in defining domain scope?
2. State one advantage and one limitation of an embedded DSL compared to an external DSL.
3. In what way is SQL an example of the declarative style?
4. Why does adding a provider for an infrastructure DSL not necessarily mean changing the language's syntax?
5. Distinguish an extension point from an extension mechanism with an example.
6. A pipeline DSL needs to support a new data transformation operation. Under what circumstances should library, syntax, or backend extensions be considered?
7. State three things that must be specified in a plugin contract to avoid integration errors.
