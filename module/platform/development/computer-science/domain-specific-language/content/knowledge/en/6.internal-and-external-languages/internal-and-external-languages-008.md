# Comparing Tooling Costs

When choosing an implementation approach for a DSL (*Domain-Specific Language*), tooling costs are a major part of the decision. A DSL can be embedded into a host programming language (*internal/embedded DSL*) or built as an independent language (*external DSL*). These two approaches create different needs for parsers, compilers, IDEs, error checking, documentation, integration, and maintenance.

You should not compare only the cost of writing the initial syntax. You must account for the cost for users to create, read, validate, run, debug, upgrade, and maintain DSL programs across the system's entire lifecycle.

## 1. Two DSL Forms and Their Accompanying Toolsets

### 1.1. Embedded DSL (Internal or Embedded DSL)

An embedded DSL is expressed inside a host language (*host language*) such as Kotlin, Java, Scala, Ruby, or Python. It leverages the syntax, functions, objects, data types, and development tools of the host language to create expressions suited to the domain.

For example, Gradle Kotlin DSL allows declaring build tasks in Kotlin:

```kotlin
tasks.register("compileApp") {
    doLast {
        println("Compiling application")
    }
}
```

Users write a construct oriented toward the build domain, yet still use Kotlin syntax. The parser, compiler, type system, and most IDE support come from the Kotlin and Gradle ecosystem.

A toolset for an embedded DSL typically includes:

- The host language, its compiler, or its runtime.
- A library/API providing domain vocabulary and behavior.
- The host language's IDE, formatter, debugger, and checking tools.
- A test suite for business rules implemented in the DSL library.
- Build, dependency management, and version release tools.

DSL developers still must design APIs, guard domain rules, write documentation, and maintain compatibility. However, they typically do not need to build a complete parser from scratch for a new syntax.

### 1.2. External DSL

An external DSL has syntax independent of a host programming language. Users write programs in a dedicated language, usually saved in files with a custom extension or loaded into a specialized tool.

For example, a hypothetical deployment configuration DSL might be written as:

```text
service "catalog" {
    replicas = 3
    region = "asia-southeast1"
    expose port 8080
}
```

This is illustrative syntax, not the syntax of any specific product. The DSL's tooling must read the file, parse the structure, check fields and domain rules, and then generate a plan or configuration for the target platform.

A toolset for an external DSL typically includes:

- A grammar specification and lexer/parser or parsing framework.
- An AST, semantic analyzer, type checker, or validator.
- An interpreter, runtime, compiler, or code generator.
- Error messages, formatter, syntax highlighting, and IDE support.
- Testing tools, documentation, version management, and compatibility mechanisms.
- Integration paths with host languages, build systems, and deployment environments if needed.

Not every external DSL needs a large compiler. A simple configuration file can use an existing parser for JSON, YAML, or TOML and add a schema validation step. Cost depends on the degree of customization and language complexity.

## 2. Cost Categories to Compare

Tooling costs can be broken down into several categories. An option that appears cheap early on can create larger costs as the number of users, programs, and deployment environments grows.

### 2.1. Initial Design and Build Cost

With an embedded DSL, the main effort is usually designing an API with clear vocabulary, organizing abstractions, handling types, and protecting domain rules. The development team must avoid creating a fragmented set of hard-to-read functions or an API overly tied to host-language internals.

With an external DSL, the team must define the grammar, syntax rules, AST, name resolution, semantic checks, and path to the runtime or backend. If the syntax is complex, building the parser, error reporting, and supporting tools can take a substantial share of effort.

| Initial Item | Embedded DSL | External DSL |
|---|---|---|
| Syntax | Leverages host language; designs API and call structure | Specifies and maintains a custom grammar |
| Parser | Usually uses the host language's parser | Needs a custom parser or a parser for the underlying format |
| Data types | Can leverage the host language's type system | Must define and check types per DSL capabilities |
| Domain semantics | Implemented in the library/API | Implemented in semantic analyzer, validator, or runtime |
| Execution | Usually runs via host language runtime and DSL library | Needs an interpreter, code generator, or suitable engine |
| Initial IDE support | Can use the host language's IDE | Must configure or build dedicated support |

Embedded DSLs typically have an advantage when the team already knows the host language and existing tools. External DSLs may require larger upfront investment, especially when a full development experience is desired. However, if an external DSL is merely a small schema built on a standard format, the initial cost can be very low.

### 2.2. Tooling Cost for DSL Authors

Authors need an environment to create, format, check, and debug programs.

With an embedded DSL, they usually need to install the host language, SDK, libraries, IDE plugins, and build tools. When that environment is already available in the organization, incremental cost can be low. If users are solely business experts unfamiliar with programming, the requirement to learn the host language can raise training costs.

With an external DSL, authors might only need a text editor if the syntax is simple. However, for a good experience, teams typically must provide syntax highlighting, suggestions, live error checking, a formatter, syntax documentation, and a test-run tool. Without those tools, errors only surface at execution time and diagnosing root causes can be time-consuming.

### 2.3. Cost of Parsing, Checking, and Error Diagnostics

Embedded DSLs usually receive syntax and type errors from the host language's compiler. For instance, the IDE can catch mismatched argument types or non-existent function names. Still, business rules must be checked inside the DSL library; the compiler does not inherently know that a resource is only permitted a single deployment region.

External DSLs must explicitly define error categories:

- Lexical errors, such as invalid characters or strings.
- Syntax errors, such as missing closing delimiters or out-of-order declarations.
- Semantic errors, such as referencing a non-existent resource.
- Type or domain rule errors, such as passing the wrong value kind or violating a business condition.
- Execution errors, such as the target service rejecting a configuration.

Parser generators and frameworks can reduce the effort of building a parser, yet they do not automatically solve all semantic checks, friendly error messages, or IDE integration. You must account for the cost of maintaining the entire checking and diagnostics experience.

### 2.4. Cost of IDE and Developer Experience

An IDE can provide syntax highlighting, autocompletion, go-to-declaration, error checking, formatting, and code refactoring.

Embedded DSLs benefit from host-language support, though DSL structure is sometimes constrained by host syntax. Code suggestions may be good at the function and type level, yet may not always understand business context.

External DSLs can create an experience closer to domain experts, yet require plugins or a Language Server Protocol (LSP) implementation to provide features such as completion, diagnostics, hover, and go-to-definition. Building a high-quality language server can be a substantial investment.

It is not necessary to build every IDE feature from day one. A formatter, command-line validator, and error messages with accurate source locations are sometimes enough for a small DSL.

### 2.5. Integration and Deployment Cost

Embedded DSLs usually integrate directly with host-language programs. They can call libraries, use domain types, and access existing logging, testing, and dependency management systems. In return, the application must keep host-language and DSL library versions compatible.

External DSLs require an integration path: the application reads DSL files, invokes the processor, receives an IR or results, and forwards them to target systems. If the DSL generates code, generated code and the target toolchain must be managed. If the DSL has its own runtime, that runtime must be packaged, deployed, and monitored.

Integration costs can include:

- Connecting with build systems, CI/CD, and configuration management.
- Distributing the compiler, CLI, runtime, or plugins.
- Managing credentials, access permissions, and runtime environments.
- Compatibility with external APIs and services.
- Observability, logging, tracing, and runtime error handling.

### 2.6. Maintenance and Upgrade Cost

Embedded DSLs are affected by the lifecycle of the host language, compiler, libraries, and frameworks. When the host language changes syntax or type rules, the DSL may need API and example updates. When domain libraries change, existing DSL programs may need dependency upgrades.

External DSLs have control over their own grammar and semantics, yet the team must maintain compatibility themselves. Changing syntax, types, or statement meaning can break configuration files deployed across many places. Versioning, deprecation, migration policies, and compatibility tests are required.

In both forms, maintenance costs also include bug fixes, updating documentation, user training, supporting new environments, and maintaining real-world examples.

## 3. Overall Comparison Table

| Criterion | Embedded DSL | External DSL |
|---|---|---|
| Leveraging existing tools | High if the host language is already used by the organization | Depends on format, parser framework, and custom tooling |
| Parser build cost | Usually low because it uses the host parser | Usually higher if it has a custom grammar |
| Type checking | Can leverage the host type system | Must design custom type checking or use a schema |
| IDE and refactoring | Usually has a strong foundation from the host IDE | Requires investing in plugins/LSP or accepting limited support |
| Freedom of syntax design | Constrained by the host language | Higher; can be designed close to domain language |
| Target users | Convenient for programmers familiar with the host language | Can better suit domain experts if syntax is well designed |
| Application integration | Usually direct within the same runtime | Usually needs a parser/runtime/CLI or integration interface |
| Platform dependency | Depends on host language and libraries | Depends on its own parser, runtime, and tools |
| Language version control | Shares many compatibility rules with the host | Proactively defines DSL versions and migrations |
| Long-term cost | Grows with host dependencies and API complexity | Grows with number of custom tools and compatibility commitments |

These are general trends, not fixed conclusions. An external DSL based on YAML and JSON Schema can be cheaper than an embedded DSL with a complex API. Conversely, an external DSL with a custom grammar, multiple backends, and dedicated IDE support may require a substantial maintenance team.

## 4. Example Comparing the Same Problem

Suppose a development team needs to describe a build task with two steps: compiling the application and packaging the product. This can be expressed in two ways.

### 4.1. Using an Embedded DSL

Kotlin DSL example:

```kotlin
tasks.register("packageApp") {
    dependsOn("compileApp")
    doLast {
        println("Packaging application")
    }
}
```

The team can leverage the Kotlin compiler, Gradle, IDE, and dependency mechanisms. Dedicated effort focuses on designing tasks, plugins, and project build rules. Authors need to understand Kotlin DSL and Gradle's model.

### 4.2. Using an External DSL

Hypothetical syntax example:

```text
task "packageApp" {
    depends_on "compileApp"
    run "package-command"
}
```

To execute this, the team must have a tool that reads files, parses declarations, checks task names, builds a dependency graph, and runs corresponding commands. A small CLI may suffice for the first version. Supporting completion, live diagnostics, and interactive documentation requires further tooling investment.

### 4.3. Looking at Cost in This Scenario

If all users are programmers already using Gradle and Kotlin, an embedded DSL leverages existing tools well. If users are an operations team or build specialists who only need to describe tasks with a tiny syntax, an external DSL can reduce how much host-language knowledge they must learn, though the organization bears the cost of building and operating dedicated tooling.

The decision point is not just the number of syntax lines. You must total the time of the DSL builders, configuration authors, debuggers, and the team responsible for maintaining the tools.

## 5. Total Cost of Ownership (TCO) of DSL Tooling

For a realistic comparison, you can use a Total Cost of Ownership (*TCO*) model over a defined timeframe.

A simple representation:

```text
TCO = C_build
    + C_tooling
    + C_training
    + C_integration
    + C_operations
    + C_maintenance
    + C_migration
```

Where:

- `C_build`: cost of designing and building the DSL, library, parser, or runtime.
- `C_tooling`: cost of IDE, formatter, validator, debugger, CLI, and tool documentation.
- `C_training`: cost of training and user onboarding time.
- `C_integration`: cost of connecting with applications, CI/CD, systems, and target platforms.
- `C_operations`: cost of packaging, deploying, monitoring, and runtime support.
- `C_maintenance`: cost of bug fixes, dependency updates, tool maintenance, and user support.
- `C_migration`: cost of version changes, syntax conversion, and maintaining compatibility.

This is an estimation model, not a mandatory accounting formula. A team can add licensing, infrastructure, vendor support, or disruption risk costs if they are material to the project.

### 5.1. Estimating by Time and Resources

For internal projects, each cost category can be estimated in labor hours multiplied by average cost per role. For example, the cost of designing a parser, building a language server, and training users should be estimated separately because they require different skills and time.

Do not count only the hours of the tool-building team. If a DSL helps users write configurations faster, that benefit should also be measured; conversely, if users have to learn a new language or wait on tool bug fixes, daily operational cost must be included.

### 5.2. Comparing by Usage Scale

A DSL with only three users and a few dozen configuration files may not need a custom IDE. With hundreds of users and thousands of configurations, the cost of lacking a formatter, validator, and migration tools can escalate sharply.

Therefore, TCO must be tied to projected scale:

- Number of DSL authors and readers.
- Number of programs or configuration files maintained.
- Number of projects and environments to support.
- Number of target backends or platforms.
- Frequency of syntax and domain rule changes.
- Time spent on support and incident resolution.

## 6. Factors That Shift the Cost Choice

### 6.1. Familiarity with the Host Language

If the organization already has compilers, IDEs, build pipelines, and teams proficient in a language, an embedded DSL can capitalize on existing investments. If users do not know the host language, training and support costs can erase that advantage.

### 6.2. Specialization of Syntax

If the domain only needs a few simple constructs, an embedded DSL or a schema over a standard format may suffice. If the domain needs expressions very different from the host language, an external DSL can deliver a better experience despite tooling costs.

### 6.3. Number of Backends

If it runs inside a single application using the host language, an embedded DSL is usually easy to integrate. If the same description must run on multiple platforms, an external DSL's independent IR and backends can decouple descriptions from execution environments. However, supporting multiple backends also incurs testing and compatibility costs.

### 6.4. Control and Safety Requirements

An external DSL can restrict allowed commands and operations, fitting configurations or rules supplied by many teams. Yet if the DSL allows calling arbitrary code or untrusted plugins, the runtime still must enforce permissions, resource limits, and sandboxing.

An embedded DSL running in a host language can access many host capabilities. That is convenient for programmers, yet requires careful API and access design if DSL authors are not permitted to perform every application operation.

### 6.5. Lifecycle and Compatibility Requirements

If configurations are stored long-term, shared across organizations, or need reproducibility years later, versioning costs become critical. External DSLs need migrations for grammars and schemas; embedded DSLs need library and host-language version management. Both must test old programs on upgrades.

## 7. Strategies for Reducing Tooling Costs

It is not necessary to build a complete toolset from the beginning. You can roll out capabilities based on actual need.

### 7.1. Leverage Existing Formats and Tools

If the primary need is configuration, consider JSON, YAML, or TOML with a schema validator. If the need is querying, you might use SQL or an existing query library. If an embedded DSL already has a good IDE, leverage the host language's formatter, debugger, and checking system.

### 7.2. Build a Minimum Viable Toolset

For an external DSL, the first version might only need a parser, validator, CLI, and error messages with source locations. Add a formatter, LSP, debugger, or visual tools only when real demand arises.

For an embedded DSL, start with a small, clearly typed API and solid documentation. Avoid building a large abstraction layer before knowing which constructs users truly need.

### 7.3. Reuse Parser Generators or Frameworks

If a custom grammar is needed, a parser generator or parsing framework can reduce token and syntax handling work. Account for framework learning time, version dependencies, error message quality, and tool integration capabilities.

### 7.4. Use Schemas and Metadata to Automate

From a DSL schema, the system can generate documentation, completion, field validation, and configuration templates. This reduces duplication across grammar, validator, documentation, and IDE. However, the schema must be expressive enough for real rules; complex rules still require custom logic.

### 7.5. Manage Versioning from Day One

Define versioning, deprecation, migration, and error messages when old syntax is encountered. This lowers bulk upgrade costs and helps teams avoid uncontrolled breaking changes.

### 7.6. Measure Actual Usage Costs

Track how long users take to write a configuration, errors caught before running, time to find root causes, support requests, and upgrade time. This data shows which tooling investments deliver the clearest return.

## 8. Choosing an Embedded or External DSL by Scenario

| Scenario | Typically Suitable Direction | Reason |
|---|---|---|
| DSL used solely by programmers of one application | Embedded DSL | Leverages existing host language, types, and IDE |
| Need to describe business rules with dedicated syntax | External DSL | Can design vocabulary close to domain experts |
| Only need resource configuration with a few fields | Standard format + schema | Reduces cost of building a custom parser and tools |
| Need multiple backends for the same description | External DSL with IR or decoupled backend architecture | Reduces coupling of descriptions to one runtime |
| Users already familiar with a language and framework | Embedded DSL | Lower training and deployment costs |
| Need strong restriction of allowed operations | External DSL or restricted embedded API | Can define a small, clearly controlled operation surface |

The choices above are initial suggestions. Confirm them against user scale, domain complexity, team skills, and projected maintenance costs.

## 9. Cost Evaluation Process for a Project

A practical process can include these steps:

1. **Identify users and tasks:** who will write the DSL, which rules must they describe, and how frequently will they use it?
2. **Determine language specialization:** can existing APIs, schemas, or formats work, or is a custom grammar needed?
3. **List required tools:** parser, validator, IDE, formatter, debugger, CLI, runtime, backends, and documentation.
4. **Assess existing assets:** how much of the host language, IDE, frameworks, parser generators, CI/CD, and team skills can be reused?
5. **Estimate lifecycle TCO:** include build, training, integration, operations, maintenance, and migration over the same timeframe.
6. **Prototype a thin slice:** implement a representative use case in both directions if the choice is unclear.
7. **Measure results:** compare authoring time, error counts, debugging time, upgrade effort, and user satisfaction.
8. **Select approach and define roadmap:** start with the necessary tooling level, assign maintenance ownership, and set criteria for reviewing expansion.

A small trial can uncover hidden costs that paper estimates miss—such as IDE completion failing on embedded syntax, or an external DSL requiring too much effort to produce understandable error messages.

## 10. Common Misconceptions

**Embedded DSLs do not have zero tooling cost.** They leverage the host language's parser, compiler, and IDE, yet still require domain APIs, documentation, testing, versioning, and maintenance.

**External DSLs are not always more expensive.** If built on common formats and simple schemas, costs can be low. Costs rise when custom syntax, multiple backends, and full IDE experiences are needed.

**Having a parser does not mean having complete DSL tooling.** Users also need semantic checking, error messages, documentation, a formatter, dry-run capabilities, and an upgrade path.

**Low initial cost does not guarantee low TCO.** An API that is easy to write yet hard to read, or a configuration file lacking a validator, can inflate support and troubleshooting time.

**Not every DSL needs a dedicated IDE.** Tooling should be invested according to need and scale. A CLI with a good validator may suffice for a small DSL.

**Do not compare solely by lines of code.** Account for the time of builders, users, and maintainers, along with integration costs and compatibility risks.

## 11. Key Takeaways

- Embedded DSLs leverage host language syntax and tools; external DSLs have dedicated syntax and usually dedicated parsing tools.
- Embedded DSLs typically reduce parser and IDE costs if the host language is already used by the organization, yet create host dependencies and require users to know that language.
- External DSLs allow syntax close to the domain and decoupling from a host language, yet may require dedicated parsers, validators, runtimes, formatters, and IDE support.
- Tooling costs include build, usage, training, integration, operations, maintenance, and migration.
- Total cost of ownership must account for the time of DSL authors, users, and the tool-maintaining team.
- Leverage existing tools, start with a minimal feature set, and expand based on measured demand.

## 12. Self-Check Questions

1. Which host-language tools can an embedded DSL leverage?
2. Why does an external DSL usually require investment in a parser and error messages?
3. Under what circumstances can an external DSL based on YAML and a schema be cheaper than an embedded DSL?
4. Name at least five components that must be included in the TCO of a DSL.
5. Why can user training costs shift the decision between an embedded DSL and an external DSL?
6. An organization already uses Kotlin and Gradle widely, and all DSL users are programmers. Which approach leverages existing assets better? Why?
7. An operations team needs to declare simple rules in a language close to business terminology. What tooling costs should be weighed if building an external DSL?
8. Propose a small experiment to compare the costs of both implementation approaches for the same problem.
