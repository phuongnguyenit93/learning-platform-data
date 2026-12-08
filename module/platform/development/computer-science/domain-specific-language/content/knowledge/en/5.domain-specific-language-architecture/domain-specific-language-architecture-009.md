# Choosing an Architecture

The architecture of a **Domain-Specific Language (DSL)** determines how the language is represented, parsed, validated, executed, and integrated with other systems. A DSL may use custom syntax with an independent parser, leverage an existing programming language's syntax, be interpreted directly, or be compiled into another representation. Each choice introduces trade-offs in user experience, implementation complexity, performance, and long-term maintainability.

There is no single architecture suited to every DSL. Architecture must start from the business domain, the people who will use the language, and the tasks they need to accomplish. A DSL for domain experts may require natural-language-like syntax and visual tools. A DSL for developers may prioritize IDE integration, type checking, and reusing host-language libraries. A DSL describing long-running processes may need a runtime, state persistence, and failure recovery.

## 1. What Does DSL Architecture Consist Of?

When designing a DSL, at least two related architectural layers must be considered:

- **Language and tooling architecture** defines syntax, abstract model, parser, semantic analysis, editor, formatter, and documentation.
- **Execution architecture** defines how a DSL program is interpreted, compiled, planned, or transformed into configuration for another system to process.

Both layers may share the same language model without necessarily living in the same process or product. For example, the editor may run on a developer's machine, while the validator and runtime run on a CI server or deployment platform.

A reference architecture for a text-based external DSL:

```mermaid
flowchart TD
    A[DSL File or Editor] --> B[Lexer and Parser]
    B --> C[AST or Language Model]
    C --> D[Semantic Analysis and Checking]
    D --> E[Intermediate Representation]
    E --> F{Processing Strategy}
    F --> G[Interpreter]
    F --> H[Code Generator]
    F --> I[Model Transformer]
    G --> J[Runtime]
    H --> K[Target Compiler or System]
    I --> K
    L[IDE, Formatter, Validator] --> B
    L --> C
```

This is a conceptual architecture. A simple DSL may omit the intermediate representation or use an existing framework parser. A large DSL may split each component into separate modules or services to support multiple tools and execution environments.

## 2. Choosing Between an Internal DSL and an External DSL

This is usually the first decision because it affects how users write programs and how much tooling needs to be built.

### 2.1. Internal DSL

An **Internal DSL** is built inside a host programming language. The DSL's syntax leverages expressions, functions, data types, generics, lambdas, or extension mechanisms of that language. Users actually write code in the host language, but APIs are structured to express a specific domain.

Example of a fluent-style DSL in Java to describe validation rules:

```java
Rule rule = rule("valid-order")
    .when(order -> !order.items().isEmpty())
    .and(order -> order.total().isPositive())
    .then(order -> order.markReady());
```

In this example, the calls `rule`, `when`, `and`, and `then` form a specialized way of expressing the order-validation domain. The Java compiler still parses syntax and checks types for the program.

Advantages of an Internal DSL:

- Reuses the compiler, type system, debugger, and IDE tooling of the host language.
- Easy to invoke existing libraries, data types, and APIs.
- Can leverage static type checking and IDE refactoring.
- Usually requires less effort than building a custom parser and language infrastructure.

Limitations of an Internal DSL:

- Syntax is constrained by the host language; hard to create a truly distinct notation.
- Users usually need to know the host language and its development environment.
- Some domain rules can only be expressed through relatively verbose APIs or code constructs.
- Technical details of the host language may inadvertently leak into the business model.

An Internal DSL fits when users are developers, the domain needs deep integration with the application, and existing syntax is expressive enough for domain concepts.

### 2.2. External DSL

An **External DSL** has its own syntax, independent of the host programming language. Programs are typically stored in separate files and processed by a dedicated parser or tooling.

Example of a workflow configuration DSL:

```text
pipeline "release" {
    step build {
        run "gradle build"
    }

    step verify {
        run "gradle test"
        after build
    }
}
```

An External DSL can use keywords and structures directly reflecting the business domain. Authors do not have to express everything in Java, Python, or a specific host language's syntax.

Advantages of an External DSL:

- Full control over syntax and expressiveness tailored to domain needs.
- Can target business experts or non-programmer user groups.
- The language can be independent of deployment technology and the language used to build the parser.
- Dedicated tools such as validators, formatters, editors, and model visualizers can be built.

Costs and limitations:

- Requires building or configuring a lexer, parser, and semantic analyzer.
- Requires investing in error messages, formatter, syntax highlighting, and IDE support.
- Must explicitly define data types, libraries, extension mechanisms, and versioning policies.
- Users must learn a new language along with its toolchain.

An External DSL fits when specialized syntax is needed, users should not depend on a host language, or the domain has distinctive structures that justify dedicated tooling.

### 2.3. Comparing the Two Options

| Criterion | Internal DSL | External DSL |
|---|---|---|
| Syntax | Based on host language | Custom-designed |
| Parser | Reuses host language parser/compiler | Needs custom parser or language tools |
| Library integration | Usually direct | Via APIs, bindings, or runtime |
| IDE support | Leverages host language tooling | Requires building or integrating dedicated tools |
| Target users | Typically developers | Can be developers or domain experts |
| Syntax design freedom | Constrained | Higher |
| Initial cost | Usually lower if APIs fit | Usually higher |

The two options are not mutually exclusive. A product can provide an External DSL for users and use an Internal DSL API or object model internally for processing. What matters is defining a unified semantic model so different representations do not yield different behaviors.

## 3. Choosing the Representation: Textual or Graphical

A DSL can be represented as text, graphical diagrams, or a combination of both.

A **textual DSL** fits when structures can be expressed sequentially, managed in Git, reviewed via diffs, or generated programmatically. Text files are also convenient for searching, version comparison, and processing in CI pipelines.

A **graphical DSL** fits when relationships between components matter more than textual order, such as flowcharts, state models, or multi-branch workflows. Users can manipulate them by dragging and dropping nodes and connecting edges.

For example, a workflow can be represented in text:

```text
start -> validateOrder
validateOrder -> reserveInventory
reserveInventory -> authorizePayment
authorizePayment -> confirmOrder
```

Or as a node-and-edge diagram:

```mermaid
flowchart TD
    A[Start] --> B[Validate order]
    B --> C[Reserve inventory]
    C --> D[Authorize payment]
    D --> E[Confirm order]
```

If both forms are supported, maintain a canonical data model in between. Both the graphical editor and textual editor read and update the same model; round-trip conversion must preserve meaning. Otherwise, some properties may be lost when users edit in one view and open in the other.

## 4. Choosing the Program Processing Architecture

After determining the language form, decide how programs will be processed. Common strategies include interpretation, compilation, and model transformation.

### 4.1. Interpretation (Interpreter)

An interpreter reads the DSL program structure and executes the corresponding behavior directly or through a runtime. Typically, source is parsed into an AST, and the interpreter traverses the AST and invokes required services.

```mermaid
flowchart LR
    A[DSL source] --> B[Parser]
    B --> C[AST]
    C --> D[Interpreter]
    D --> E[Domain services]
```

For example, a shipping-fee DSL can build an AST representing conditions and expressions. The interpreter walks the tree, reads input values, and calculates the result.

Advantages:

- Quick to implement and easy to prototype for small languages.
- Program changes usually do not require a separate compilation step.
- Context, permissions, and execution limits can be enforced at runtime.
- Easy to build simulation or step-by-step explanation modes.

Trade-offs:

- A runtime must exist in the execution environment.
- If the interpreter walks the AST and evaluates expressions repeatedly, performance may be lower than compiled code.
- Debugging and optimization can get complex when the language grows large.
- Resource limits and DSL program permissions must be tightly designed.

### 4.2. Compilation or Code Generation (Compiler / Code Generator)

A compiler translates a DSL program into another form of code or representation before execution. Outputs can be bytecode, Java source code, target platform configuration, or an intermediate representation.

```mermaid
flowchart LR
    A[DSL source] --> B[Parser]
    B --> C[AST]
    C --> D[Semantic analysis]
    D --> E[Intermediate representation]
    E --> F[Code generator]
    F --> G[Target code]
    G --> H[Target compiler or runtime]
```

For example, a DSL describing reporting queries can be translated into SQL. A build-workflow DSL can generate configuration files for another CI system.

Advantages:

- Can leverage optimizations and runtimes of the target platform.
- Does not necessarily require a DSL interpreter in the final execution environment.
- Many errors can be caught before deployment.
- Enables generating code for multiple platforms if backends are designed properly.

Trade-offs:

- Must manage code generation, error mapping, and version compatibility between the DSL and target platform.
- Debugging can be difficult if errors only appear in generated code.
- May require a build or redeployment step after every change.
- Generating code for multiple platforms increases backend testing and maintenance costs.

### 4.3. Model Transformation

Some DSLs describe structures or workflows at a high level of abstraction. Instead of interpreting directly or generating source code, tooling transforms the DSL model into a target model. For example, a deployment model can be transformed into Kubernetes resources, infrastructure configuration, or deployment diagrams.

```mermaid
flowchart LR
    A[DSL source] --> B[Parser]
    B --> C[Domain model]
    C --> D[Model transformation]
    D --> E[Target model]
    E --> F[Platform tooling]
```

This option is useful when the DSL describes entities, relationships, and constraints, and the output is a structured model that another platform can process. Mapping rules, handling of unmatched properties, and preserving source info for error diagnostics must be clearly specified.

### 4.4. Comparing Processing Strategies

| Criterion | Interpreter | Compiler / Code generator | Model transformation |
|---|---|---|---|
| Primary output | Executed behavior | Executable code or representation | Target model |
| Processing time | Usually at runtime | Before running or deploying | Before target system consumes it |
| Dedicated DSL runtime | Usually required | May not be needed | Depends on target system |
| Optimization | Possible in interpreter/runtime | Can leverage target compiler | Depends on model processor |
| Best-fit scenarios | Dynamic rules, simulation, scripting | Codegen, queries, executable configs | Architectural, deployment, structural models |

Strategies can be combined. A DSL may use an interpreter for preview mode while generating code or configuration for production deployment. A shared intermediate representation can also feed multiple backends.

## 5. Designing the Parsing Pipeline and Intermediate Model

For text-based External DSLs, a common pipeline includes a lexer, parser, AST, and semantic analysis. However, as the language grows, separating the syntax model from the semantic model can make the architecture easier to maintain.

### 5.1. Lexer and Parser

The lexer turns characters into tokens; the parser checks token structure against the grammar and builds an AST or parse tree. You can use a parser generator such as ANTLR or a hand-written parser. A parser generator helps when the grammar is relatively complex or consistent parser generation is needed. A hand-written parser can fit small, simple syntax with special control requirements.

This decision should weigh grammar complexity, error recovery, diagnostic quality, team skills, and tooling ecosystem. Do not choose a parser technology just because it is popular if it does not fit the grammar and real needs.

### 5.2. AST and Semantic Model

The AST represents program structure after omitting syntactic details unneeded for processing, such as parentheses or delimiters. The semantic model represents domain concepts such as `Order`, `Rule`, `Pipeline`, `Step`, or `Dependency`.

For example, two syntactic forms may be semantically equivalent:

```text
step test { after build }
```

```text
step test {
    after build
}
```

The AST or semantic model should represent the same `test` step depending on `build`, regardless of line breaks.

Separating the AST and semantic model pays off when syntax needs to evolve while domain meaning stays constant. The parser can produce an AST, and a conversion step then builds the domain model. Tools like validators, generators, formatters, or IDEs can use whichever model suits their task.

### 5.3. Intermediate Representation (IR)

For DSLs with multiple backends or execution strategies, an **Intermediate Representation (IR)** decouples the front-end from the back-end. The front-end translates source into the IR; backends convert the IR into bytecode, source code, configurations, or runtime behavior.

```mermaid
flowchart TD
    A[Source DSL A] --> B[Front-end A]
    C[Source DSL B] --> D[Front-end B]
    B --> E[Shared IR]
    D --> E
    E --> F[Interpreter backend]
    E --> G[Java code generator]
    E --> H[Configuration exporter]
```

An IR is useful when multiple syntaxes express the same model, or a single language must support multiple target platforms. However, an IR also adds another layer to design and maintain. For a small DSL with only one processing strategy, a separate intermediate representation may complicate the architecture without commensurate benefits.

## 6. Execution Architecture: Embedded vs. Standalone

Another decision is where DSL programs are processed.

**Embedded execution** runs the DSL processor inside the host application. The application can directly provide domain services, data, and permissions needed by the interpreter. This reduces inter-process communication overhead and is convenient when the DSL is just one part of the application.

**Standalone execution** runs the DSL using a separate tool or service. The tool receives DSL files or content, validates, plans, and then executes or emits outputs. This establishes a clean boundary between language and application, allowing multiple applications to share one DSL.

| Criterion | Embedded in application | Standalone tool/service |
|---|---|---|
| Internal service integration | Direct | Via API or protocol |
| Deployment | Tied to host app lifecycle | Independently deployable |
| Reuse | Usually tied to one app | Can be shared across multiple apps |
| Fault and resource isolation | Depends on host process | Can enforce dedicated limits |
| Operations | Fewer components | Requires managing an extra service or tool |

For DSLs capable of running code or acting on critical systems, define explicit permission boundaries. Never let a DSL program access every API or resource of the application directly. Instead, the runtime should expose an allowlisted set of operations, validate inputs, and enforce limits on time, memory, or operation counts.

## 7. Organizing Architecture into Modules

A common organization separates modules by responsibility. Example:

| Module | Responsibility |
|---|---|
| `dsl-grammar` | Grammar, tokens, and syntax specification |
| `dsl-parser` | Reading source and producing the AST |
| `dsl-model` | Data types and shared semantic model |
| `dsl-validator` | Checking semantic rules and constraints |
| `dsl-runtime` | Interpreter, context, and execution orchestration |
| `dsl-codegen` | Generating target code or configuration |
| `dsl-cli` | Validate, format, compile, or run commands |
| `dsl-ide` | Editor integration, completion, and diagnostics |
| `dsl-docs` | Syntax documentation, examples, and guides |

Every row does not have to become a separate module or repository. For a small project, they can be packages inside the same application. What matters is clear responsibility boundaries, avoiding having the parser depend directly on the runtime or having the editor reimplement semantic rules.

A useful principle is placing the domain model and semantic rules where they can be reused. The CLI, IDE, validator, and runtime should invoke shared analysis logic rather than each tool inventing its own interpretation of the language.

## 8. Criteria for Choosing an Architecture

Before deciding, teams should evaluate criteria in their real-world context.

### 8.1. Users and Authoring Experience

Are users developers or domain experts? Do they need to edit files by hand, generate content from forms, or manipulate diagrams? Are they familiar with a host language? The answers guide Internal vs. External DSL, textual vs. graphical, and level of IDE support.

### 8.2. Domain Complexity

How many concepts, relationships, constraints, and edge cases does the domain have? If the language only describes a few options, standard configuration or an Internal DSL may suffice. If it requires custom grammar, expressions, states, and specialized rules, an External DSL with a clear semantic model may be a better fit.

### 8.3. Performance and Scale

Are programs processed thousands of times per second, run over huge files, or orchestrating workflows spanning hours? Measure parser, interpreter, generator, and runtime performance using realistic workloads. Do not assume compilation is always necessary or interpretation is always slow; outcomes depend on design and usage patterns.

### 8.4. Extensibility

Does the DSL need plugins, domain libraries, custom functions, new backends, or extensible syntax? If so, define extension points and compatibility contracts right in the design. Arbitrary grammar extensions can cause keyword conflicts or make semantics unpredictable.

### 8.5. Integration and Deployment

Which APIs, databases, cloud platforms, CI tools, or legacy systems must the DSL connect to? Does integration occur in-process or over a protocol? Does the deployment environment permit installing a dedicated runtime? These factors shape execution architecture and distribution models.

### 8.6. Security and Governance

If users can upload or edit DSL programs, determine the trust level of the source. The architecture must control permissions, resource limits, file/network access, and operations with side effects. Even if a DSL only describes data, input sizes, structural depth, and cases that could cause excessive resource consumption must still be checked.

### 8.7. Operations and Maintenance

Who owns the language, who supports users, and how are new versions released? Compatibility strategies, error diagnostics, logging, metrics, and execution reproducibility are required. The architecture must match the team's operational capacity.

## 9. An Architectural Decision Process

The following process can be used to reach a grounded decision:

1. **Identify primary use cases**: choose a few representative tasks the DSL must solve.
2. **Identify users**: describe their skills, tools, and working environment.
3. **Model the domain**: identify concepts, relationships, actions, events, and constraints.
4. **Compare expression forms**: Internal vs. External; textual vs. graphical; or hybrid.
5. **Choose processing strategy**: interpretation, code generation, model transformation, or a combination.
6. **Define deployment boundaries**: embedded in app or standalone; which data and services may be accessed.
7. **Build a small prototype**: implement a vertical slice from source to output to test assumptions about syntax, tooling, and runtime.
8. **Evaluate with practical criteria**: understandability, authoring speed, error quality, performance, integration, and maintenance cost.
9. **Record the decision**: document context, choice, alternatives considered, consequences, and conditions that would trigger revisiting the decision.

The prototype should include one happy-path scenario, one syntax error, one semantic error, and at least one important edge case. The goal is to validate the end-to-end path of a DSL program, not to build the entire language upfront.

## 10. Example Architectural Choice for a Pipeline DSL

Suppose a team needs to build a DSL to describe software deployment pipelines. Authors are development and operations engineers; files must be reviewed in Git, run in CI, and potentially deploy across multiple environments.

A sensible choice could be:

- **Text-based External DSL** because pipelines need diff-based reviews and should not force users to write code in a host language.
- **AST-building parser** to check file structure and preserve source locations for diagnostics.
- **Semantic analysis** to validate step names, dependencies, environment variables, and branch protection rules.
- **Shared IR** representing steps and dependency relationships, decoupling syntax from execution platforms.
- **Configuration-generating backends** targeting different CI environments.
- **CLI validator** running on developer machines and in CI to catch errors before deployment.
- **Runtime or target platform** responsible for executing steps, managing logs, and tracking job state.

The processing flow could look like:

```mermaid
flowchart TD
    A[Pipeline DSL in Git] --> B[CLI Parser]
    B --> C[AST]
    C --> D[Semantic validation]
    D --> E[Pipeline IR]
    E --> F[Platform-specific Backend]
    F --> G[CI configuration]
    G --> H[CI runner]
    H --> I[Logs and execution status]
```

If the team uses only one CI platform and does not anticipate supporting others, a separate IR and multiple backends may not yet be needed. In that case, tooling can generate the target configuration directly. Architecture should evolve based on confirmed needs rather than adding abstraction layers without clear payoff.

## 11. Common Pitfalls When Choosing an Architecture

| Pitfall | Consequence | Better approach |
|---|---|---|
| Choosing an External DSL solely for pretty syntax | Increases parser, IDE, and maintenance costs | Identify users and concrete benefits of custom syntax first |
| Using an Internal DSL for users unfamiliar with the host language | Users must learn many technical details | Consider an External DSL or graphical interface |
| Hand-rolling a parser for very simple syntax | Increases code to maintain and error handling burden | Consider standard config formats or suitable parser libraries |
| Generating code directly from the parser without a clear model | Codegen logic couples tightly to syntax details | Separate AST, semantic model, and backend when needed |
| Introducing an IR too early | Adds translation layers and concepts hard to maintain | Add an IR only when multiple front-ends, backends, or optimizations are needed |
| Mixing parser, validation, and runtime into one component | Hard to test, reuse, and diagnose | Separate responsibilities along the processing pipeline |
| Neglecting error diagnostics design | Users struggle to find root causes | Preserve source locations and standardize diagnostic formats |
| Skipping versioning | Legacy programs may silently change meaning | Implement versioning, migration, and compatibility tests |
| Giving the DSL overly broad access | Increases risk when source is untrusted | Restrict APIs, permissions, and resources at runtime |

## 12. Managing Architectural Evolution

DSL architecture must evolve alongside the language and usage demands. When adding syntax, assess impacts on grammar, AST, semantic model, formatter, IDE, and backend. A seemingly small change in source syntax can require updates across many components.

Distinguish:

- **Internal changes**: improving the parser or optimizing the runtime without altering DSL program meaning.
- **Compatible changes**: adding new syntax or capabilities while existing programs preserve behavior.
- **Breaking changes**: changing semantics, removing syntax, or altering outputs such that existing programs no longer behave as before.

For breaking changes, define language versions, deprecation warnings for old syntax, migration tools, and transition windows. If multiple runtime or backend versions exist, publish a compatibility matrix so users know which tools handle their programs.

Important architectural decisions should be documented via Architecture Decision Records (ADRs). An ADR records context, chosen option, alternatives, and consequences. When context changes, the team can revisit decisions based on the original rationale rather than guessing from existing code structure alone.

## 13. Conclusion

Choosing a DSL architecture is a balancing act between how users express the business domain, how tools understand programs, and how systems execute results. Internal DSLs leverage a host language; External DSLs allow custom syntax design. Interpreters execute models directly; compilers or generators produce outputs for other platforms; model transformations convert an abstract model into a target model. These options can be combined when clear needs warrant it.

A suitable architecture preserves clear responsibility boundaries, a consistent semantic model, helpful error diagnostics, clean integrations, and controlled evolution. Start from real use cases, build an end-to-end prototype, and add architectural layers only when they solve a clearly identified requirement.
