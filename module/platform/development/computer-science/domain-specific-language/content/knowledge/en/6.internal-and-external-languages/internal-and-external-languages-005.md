# Hybrid DSL

A Domain-Specific Language (DSL) is designed to express work in a specific domain using concepts close to the domain's users. Some DSLs are embedded inside a host language, leveraging that language's syntax and tooling; others are independent with their own syntax and parser. A **hybrid DSL** combines these two approaches within the same solution: part of the description is written in an independent DSL syntax, while another part is expressed via an API or code in the host language, or users can choose either form depending on the task.

The goal of this combination is to balance the readability, declarativeness, and domain proximity of an independent DSL with the flexibility, extensibility, and programming power of an embedded DSL. A configuration can describe common structures and policies in readable syntax, while special-case logic is written in the host language or invokes existing libraries.

A hybrid DSL does not have a single syntax or a mandatory architecture. The term describes how a system coordinates multiple forms of expression. What matters is that those forms adhere to a well-defined domain model and semantics, so that the same intent does not produce different outcomes merely because it was written in two different places.

## 1. Reviewing Embedded DSLs and Independent DSLs

To understand hybrid DSLs, it helps to distinguish the two forms that are commonly combined.

### 1.1. Embedded DSL (Internal or Embedded DSL)

An embedded DSL is built inside a host language, typically through functions, objects, operators, lambdas, or fluent-style APIs. Host language syntax still governs how code is written, while the library provides domain concepts and operations.

Illustrative example in Kotlin:

```kotlin
workflow {
    task("compile") {
        dependsOn("generate")
    }
    task("test") {
        dependsOn("compile")
    }
}
```

The `workflow` block and calls to `task` and `dependsOn` can be library APIs. Kotlin handles syntax, data types, lambdas, and name checking; the library interprets the calls according to the workflow model.

The advantage of an embedded DSL is that it can reuse the compiler, type system, libraries, IDE, and debugging tools of the host language. Authors can use loops, functions, and abstractions when needed. The limitation is that domain syntax is constrained by the host language; users usually have to understand at least part of that programming language.

### 1.2. Independent DSL (External DSL)

An independent DSL has its own grammar and syntax, usually written in configuration files or documents separate from the application's source code. The system needs a lexer/parser or a format reader to analyze it.

Example of a declarative workflow DSL:

```text
workflow "release" {
    task "generate" {}
    task "compile" {
        depends_on = ["generate"]
    }
    task "test" {
        depends_on = ["compile"]
    }
}
```

The syntax can be designed close to the domain's language and does not depend directly on Java, Kotlin, or Python. Non-programmer users can read declarative structures more easily. In return, the development team must maintain a custom grammar, parser, type system or semantic checks, error messages, and editing tools.

| Aspect | Embedded DSL | Independent DSL |
|---|---|---|
| Syntax | Based on host language | Has its own grammar |
| Tooling | Leverages host language's compiler and IDE | Needs dedicated tooling or custom DSL support |
| Flexibility | Can use functions, loops, and libraries of the host language | Constrained by the constructs the DSL provides |
| Approachability | Usually requires knowing the host language | Can be closer to domain experts |
| Control over expression | Hard to restrict completely because users can escape into host code | Can restrict syntax and execution capabilities more clearly |

## 2. What Does a Hybrid DSL Combine?

A hybrid DSL combines independent syntax with one or more capabilities of a host language. The combination can take place in several ways:

- **External configuration, internal logic:** the DSL file describes structure, data, and common rules; host-language code provides custom functions or handles special cases.
- **Internal calls external DSL:** an embedded API loads, parses, or generates independent DSL documents and then integrates the result into the program.
- **Host expressions inside DSL documents:** certain places in a DSL file allow embedding expressions or function calls from the host language.
- **Multiple syntactic surfaces for the same model:** users can write the same concept using declarative files or an embedded API; both are transformed into the same domain model.
- **Declarative core and programmatic extensions:** most tasks use readable declarative constructs, while plugins or extensions use host code to extend behavior.

For example, a deployment system might allow users to declare services, ports, and resources in a configuration file. If a team needs complex resource-naming rules, they can write an extension function in Kotlin or Java and register it with the executor. Both the configuration file and the extension function operate on a shared deployment model.

The core of a hybrid design is clearly defining which part belongs to the DSL syntax, which belongs to the host language, and how the two parts exchange data. If the boundary is unclear, users have to guess which environment an expression is evaluated in, which variables are accessible, and where errors will appear.

## 3. Hybrid DSL Architectural Patterns

### 3.1. Declarative Files Combined with Custom Functions

This is a common pattern: external files keep configuration readable, while host code supplies behaviors that cannot or should not be described in the core DSL.

Hypothetical DSL file:

```text
pipeline "daily-import" {
    source = "orders"
    destination = "warehouse"
    transform = custom("normalize-order")
}
```

Kotlin code registering the handler function:

```kotlin
registry.registerTransform("normalize-order") { row ->
    row.with("customerName", row["customerName"].trim())
}
```

When loading the pipeline, the executor resolves the name `normalize-order` in the registry and attaches the function to the corresponding transform step. The declarative file still shows the data flow structure, while specialized processing is written in a full programming language.

### 3.2. Embedded API Creating or Extending External DSL Models

An application can use a host-language API to load a DSL file, add environment-specific configuration, or generate repetitive components.

```kotlin
val model = loadWorkflow("release.workflow")

model.configure {
    variable("targetRegion", environment.region)
    addTask("publish-metrics") {
        dependsOn("test")
    }
}

engine.run(model)
```

Here, the external file stores shared configuration; Kotlin code adjusts the model for the runtime environment. The API should modify the validated model through supported domain operations rather than editing arbitrary raw text strings.

### 3.3. Embedding Host-Language Expressions

A DSL can allow using host-language expressions or callbacks in certain places. For example, a UI configuration might declare layout in the DSL and attach events using JavaScript or Kotlin functions.

```text
screen "profile" {
    title = "Personal Information"
    button "save" {
        label = "Save"
        on_click = host("saveProfile")
    }
}
```

In this example, `host("saveProfile")` is a binding point to a function registered by the application. The DSL does not necessarily allow writing arbitrary full JavaScript code inside the file. It may only allow referencing registered functions with concrete input/output contracts.

### 3.4. Multiple Interfaces for the Same Domain Model

A platform can provide both file syntax and an embedded API. Both front ends transform content into the same intermediate representation or domain model:

```mermaid
flowchart TD
    A[External DSL file] --> C[Shared Domain Model or IR]
    B[Embedded Host API] --> C
    C --> D[Validation]
    D --> E[Execution Engine]
    E --> F[Host Application or Platform]
```

This pattern is useful when one team wants to store configurations in version control while another wants to generate configurations dynamically with code. Because both forms share the same semantics, the backend does not need to know whether the model was produced from a file or an API.

## 4. Example: Hybrid Pipeline Configuration

Suppose a data platform has a DSL for describing pipelines. The declarative file defines steps and dependency relationships:

```yaml
pipeline:
  name: daily-orders
  steps:
    - id: load
      type: read
      source: orders
    - id: normalize
      type: transform
      handler: normalize-order
      depends_on: [load]
    - id: store
      type: write
      target: warehouse
      depends_on: [normalize]
```

The Java application registers the handler:

```java
registry.register("normalize-order", input -> {
    Order order = (Order) input;
    return order.withNormalizedCustomerName();
});

Pipeline pipeline = dslLoader.load("daily-orders.yml", registry);
pipelineRunner.run(pipeline);
```

In this example, YAML only describes structure and the handler name. Java defines how the data is transformed. The loader reads the file, validates steps, resolves handlers, and builds the pipeline model. The runtime executes steps according to dependency relationships.

There must be a clear contract for handlers: input types, output types, possible exceptions, data access permissions, and retry behavior. If a handler can modify external data, the runtime also needs to specify transactions and how to avoid applying an effect twice when a step is retried.

## 5. Why Choose a Hybrid Approach?

A hybrid DSL is useful when a single form of expression does not serve all users or all kinds of requirements well.

**Keep common configurations readable.** Information with stable structure such as service names, step order, limits, field mappings, or simple policies can live in DSL files. Readers can review changes without diving deep into application code.

**Allow extension in a full language.** Cases requiring algorithms, specialized libraries, complex calculations, or special integrations can use host-language functions. The team does not have to add every programming capability to the DSL grammar.

**Suit multiple user groups.** Domain experts can edit declarative configurations; programmers can build extensions and integrations. Each group works at the level of abstraction appropriate for their task.

**Reuse existing ecosystems.** The embedded part can use the host language's type system, libraries, testing, and tooling. The external part can be stored, reviewed, and deployed like configuration data.

**Support environment-specific variations.** A shared declarative model can be adjusted with host code based on environment, permissions, or information only available at runtime.

## 6. Costs and Risks of Hybrid DSLs

Combining two forms also increases the number of concepts users and the development team must understand.

### 6.1. Two Syntactic and Error Contexts

Users may encounter DSL parser errors, host-language compile errors, or runtime errors when invoking extensions. Messages must indicate which part the error belongs to and link back to the corresponding file location or function.

### 6.2. Inconsistent Semantics

If the same rule is implemented separately in the parser, embedded API, and extensions, the versions may yield different results. Core semantics must reside in a shared domain model or library, and front ends should translate into that model.

### 6.3. Dependency on the Host Language

Part of a hybrid DSL may require users to know Java, Kotlin, Python, or another language. This reduces approachability for those who only want to edit configuration. Restrict the parts requiring programming and provide built-in operations for common needs.

### 6.4. Reproducibility

If results depend on environment variables, locally installed libraries, or extension code that changes over time, the same DSL file may produce different results in two environments. Versions of extensions, configurations, dependencies, and the environment needed to reproduce results should be recorded.

### 6.5. Security and Reliability

Allowing host-language code to run is equivalent to granting permissions to that code. A configuration file treated as data can become a code-execution entry point if the DSL allows arbitrary expressions. For files supplied by users or external sources, verify provenance, restrict permissions, sandbox or allowlist permitted functions, and enforce time and resource limits. Do not treat a declarative file as safe if it can invoke arbitrary code.

### 6.6. Versioning and Compatibility

File syntax, embedded APIs, domain models, and extensions can evolve at different rates. DSL versions, API versions, compatibility policies, and how to handle outdated extensions must be defined. Old configurations should be parsed with published version semantics or migrated under control.

## 7. Principles for Designing the Hybrid Boundary

A good hybrid DSL must clarify the responsibility of each form of expression.

- **Put declarative parts in the external DSL:** common structures, parameters, relationships, and policies should be easy to read, compare, and validate in files.
- **Put specialized algorithms in the host language:** use extensions only when programming capabilities or external libraries are truly needed.
- **Use a shared domain model:** both the external parser and the embedded API should produce the same model or IR type.
- **Define clear extension points:** handler names, data types, error contracts, permissions, and extension lifecycles must be published.
- **Avoid unnecessary embedding of arbitrary code:** provide callbacks or registered functions when only a limited set of behaviors is needed.
- **Keep diagnostics end-to-end:** errors must pinpoint whether the source is a DSL file, an API call, or extension code.
- **Manage versions:** bind schema, runtime, and extension versions so outcomes are reproducible.
- **Control side effects:** specify who is allowed to read, write, or call external services and how retries are handled.

The boundary should be determined from real work. If users frequently have to write host code just to declare common constructs, the external DSL may be missing domain concepts. If a DSL file contains many complex embedded code snippets, the declarative part may be insufficient or logic should move back to an application library.

## 8. Process for Designing and Implementing a Hybrid DSL

Implementation can follow these steps:

1. **Identify users and tasks:** classify which work is frequent configuration and which requires programming logic or integration.
2. **Design the domain model:** define objects, properties, relationships, rules, and valid operations.
3. **Choose external expressions:** build syntax for common structures and policies that can be parsed and validated independently.
4. **Design the embedded API:** provide functions or extensions for specialized behaviors, with clear types and contracts.
5. **Build a shared intermediate model:** translate DSL files and API calls into the same model to avoid two differing execution paths.
6. **Define runtime policies:** specify processing order, input data, side effects, permissions, resource limits, and error handling.
7. **Build tooling:** support parser, static checks, autocomplete, documentation, formatting, and error messages with source locations.
8. **Test in both directions:** verify that external files and the embedded API produce the same results for the same model, while also testing extensions and integrations.
9. **Manage versioning:** specify schema, API, runtime, and migration paths when changes occur.

Bidirectional testing is particularly important. If a pipeline created from a file and an equivalent pipeline created from the embedded API are compared, they should produce the same normalized model and behavior. This verifies that both interfaces are truly two expressions of the same DSL.

## 9. When Should You Use a Hybrid DSL?

A hybrid DSL is appropriate when multiple user groups have differing needs, when most work is structured yet some cases require extension in code, or when a platform must support both stored configuration and dynamic model creation.

| Situation | Potentially Suitable Approach |
|---|---|
| Users primarily declare fixed structures | Independent DSL |
| Users are all programmers and need small abstractions | Embedded DSL |
| Common configuration must be readable, yet special logic exists | Hybrid DSL |
| Multiple systems need to build the same model in different ways | Hybrid DSL with a shared domain model |
| Files are supplied by untrusted users and need no arbitrary logic | Independent DSL with restricted expressiveness |
| Almost all configurations turn into complex host code | Re-evaluate the boundary or use standard libraries/APIs |

Do not choose a hybrid DSL just because combining multiple syntaxes is possible. Every added form incurs costs in documentation, testing, versioning, security, and support. If an independent DSL already solves the job well or an embedded API is already natural enough, adding a second form can make the system harder to learn.

## 10. Real-World Examples of Combination Patterns

Software tools and ecosystems often combine declarative configuration with host-language code to varying degrees:

- **Build systems:** build configuration may be written in an embedded DSL in Groovy or Kotlin, while also using property files, plugins, and host-language code for project customization.
- **Data querying:** applications may use SQL written in strings or query files, combined with Java/Python APIs to pass parameters, map results, and coordinate transactions.
- **Data pipelines:** YAML/JSON files describe sources, targets, and step order; Python or Java functions handle specialized transformations.
- **Templates and UI:** template documents describe display structure, while application functions supply data and event behaviors.

These are common combination patterns; it does not mean every tool in these groups labels itself a hybrid DSL under the same definition. When analyzing a concrete system, examine its actual grammar, API, and runtime to identify which part is DSL, which is configuration, and which is application code.

## 11. Evaluating a Hybrid DSL Design

When reviewing a design, check the following questions:

- Can readers tell which part is domain declaration and which is host-language code?
- Can the program's outcome be understood without running extensions?
- Do both writing styles share the same semantics and validation rules?
- Do extension APIs have clear data types, permissions, and error contracts?
- Can DSL files be validated independently before execution?
- Do error messages point to the location and origin of the failure?
- Can results be reproduced given the same DSL, runtime, and extension versions?
- Is custom code appropriately restricted in permissions and resources?

A successful design keeps declarative parts readable and provides just enough extension points for special cases. A shared domain model is the foundation for syntactic forms to coordinate consistently. When the boundaries between DSL files, host APIs, and the runtime are clearly defined, a hybrid DSL can serve both understandable configuration needs and flexible programming needs while remaining controllable, testable, and maintainable long-term.
