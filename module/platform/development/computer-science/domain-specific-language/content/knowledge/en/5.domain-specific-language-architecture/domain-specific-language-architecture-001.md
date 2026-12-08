# Layers of a DSL

A Domain-Specific Language (DSL) is built so users can describe a group of tasks within a specific domain. For a DSL description to move from user-written text to meaningful behavior, the system needs multiple coordinating components: recognizing syntax, understanding domain concepts, checking rules, determining how to execute, and connecting with the external environment. Those components can be organized into layers with clear responsibilities and interfaces.

A layered architecture helps separate the questions of "what the user writes", "what that description means", and "how the system carries it out". As a result, the development team can change syntax with minimal impact on domain logic, add a new execution platform without rewriting the entire language, or improve tooling without changing program semantics.

## 1. Overview of DSL Architecture

A DSL can typically be divided into the following main layers:

1. **Surface language layer:** defines how users write programs, including keywords, expressions, and syntactic structures.
2. **Parsing layer:** reads text, checks structure, and converts it into a structured representation such as an abstract syntax tree.
3. **Semantic and domain model layer:** determines the meaning of constructs, binds names to domain concepts, and checks types and business rules.
4. **Intermediate representation layer:** normalizes the program into a more stable model for analysis, optimization, or transformation.
5. **Execution or code generation layer:** interprets the model, compiles it into another language, or generates configuration for a platform.
6. **Integration and environment layer:** connects the DSL with the host application, data, services, operating system, or target platform.
7. **Developer tooling layer:** supports editing, completion, formatting, validation, and error explanation.

Not every DSL implements each layer as a separate module. A small DSL may combine the parser and semantic checks in a single library. A large platform may separate each layer into independent services or packages. What matters is that the responsibility of each part is clearly defined, so a change in one part does not create an uncontrollable ripple effect.

The diagram below illustrates a common processing flow:

```mermaid
flowchart TD
    A[Source DSL] --> B[Lexer and Parser]
    B --> C[AST]
    C --> D[Semantic Analysis]
    D --> E[Domain Model or IR]
    E --> F[Execution or Code Generation]
    F --> G[Host Platform or Runtime]
    G --> H[External Systems and Results]
    D --> I[Diagnostics]
    B --> I
    F --> I
```

The arrows describe the main data flow. Error messages can be produced at multiple stages, not only in the parser. Editing tools can also invoke the parser and partial semantic analysis to provide feedback while the user is writing.

## 2. Surface Language Layer

The surface language layer is the part users see and write directly. It defines the vocabulary, syntactic rules, and expressive style of the DSL. The goal of this layer is to help users describe work using concepts close to the domain while keeping programs consistent and readable.

For example, a service deployment DSL might use the syntax:

```text
service "catalog" {
    image = "catalog:3.1"
    replicas = 3
    port = 8080
}
```

The author focuses on the concepts `service`, `image`, `replicas`, and `port`. They do not need to declare how to create sockets, start processes, or call APIs of the deployment platform. Those details belong to the layers behind it.

When designing the surface layer, it is necessary to decide:

- Which keywords and identifiers belong to the language?
- By what rules are values, expressions, and operations written?
- How are blocks, lists, and nested structures represented?
- Are comments, macros, or syntax extensions allowed?
- To what extent can domain users read and understand the program without knowing implementation details?

A good syntax does not have to look completely like natural language. The syntax needs to be close enough to domain thinking to be easy to understand, yet precise enough for the parser to recognize and for tools to produce clear error messages.

## 3. Parsing Layer

The parsing layer (front end) receives DSL text and determines its structure. Many systems divide this layer into lexical analysis and syntactic parsing.

### 3.1. Lexical Analysis

The lexical analyzer (lexer or tokenizer) reads a character stream and groups characters into tokens, such as keywords, identifiers, numbers, strings, operators, and delimiters.

For the expression:

```text
replicas = 3 + 1
```

The lexer can produce a token stream consisting of `IDENTIFIER(replicas)`, `EQUALS`, `NUMBER(3)`, `PLUS`, and `NUMBER(1)`. The lexer also handles whitespace, comments, and string recognition rules.

### 3.2. Syntactic Parsing

The parser receives tokens and checks whether they conform to the DSL grammar. The result is usually an Abstract Syntax Tree (AST), which represents program structure without retaining every formatting detail.

For example, the snippet `replicas = 3 + 1` can produce an assignment node whose left-hand side is the name `replicas` and whose right-hand side is an addition node containing two numeric values. The AST allows subsequent layers to operate on structure rather than re-reading raw text.

The parser needs to detect errors such as missing closing braces, operators in invalid positions, or declarations placed where the grammar does not allow them. A useful parser should retain source location information on nodes so error messages can point to the exact line and column.

### 3.3. The AST Is Not the Whole Meaning

The AST tells us what syntactic structure a program has, but does not necessarily determine whether the program is valid in the domain. For example, `replicas = -2` can produce a valid AST if the grammar allows negative numbers. Domain rules may require the replica count to be non-negative or greater than zero. That check belongs to the semantic layer.

Separating the AST from semantics lets the parser focus on text structure. The same AST can be analyzed under multiple policies or lowered to different backends, provided that DSL semantics remain consistent.

## 4. Semantic and Domain Model Layer

The semantic layer determines the meaning of syntactic constructs within the domain. It binds identifiers to objects, checks types, applies business rules, and validates relationships between components in the program.

For example, given the declaration:

```text
service "catalog" {
    replicas = 3
    port = 8080
}
```

The semantic layer can check that:

- `service` is an object type supported by the DSL.
- The name `catalog` is not duplicated within the scope where uniqueness is required.
- `replicas` accepts an integer within the allowed range.
- `port` is an integer within the valid port range.
- Other required fields have been declared or have default values.

This layer often needs a domain model representing concepts such as services, resources, policies, states, or rules. The domain model helps transform syntactic structures into meaningful objects, such as `ServiceDefinition` with properties `replicaCount` and `containerImage`.

### 4.1. Name Resolution and Scope

Name resolution determines which declaration a name in the program refers to. A DSL may have global scope, block scope, modules, or namespaces. If a rule references the service `catalog`, the system must find the corresponding declaration and report an error if it does not exist or if multiple ambiguous declarations exist.

### 4.2. Type Checking

The type system specifies which data types may be used in each position and which operations are valid. For example, a monetary value should not be added directly to a point in time. In a business DSL, types may include domain types such as `Money`, `Date`, `Duration`, `EmailAddress`, or `CustomerId`, rather than using only general numbers and strings.

Type checking can detect errors before execution, reducing cases where a program runs partially and then fails because of incompatible data.

### 4.3. Domain Rule Checking

In addition to data types, the semantic layer checks invariants and business conditions. For example, a public service must declare a port, a workflow must not reference an undefined state, or a discount rule must not have a discount rate exceeding policy limits.

It is important to distinguish static semantic errors from conditions that can only be determined at runtime. A reference to a nonexistent name can usually be detected during analysis. Whether an account has sufficient balance at transaction time depends on actual data and usually needs to be checked at runtime.

## 5. Intermediate Representation Layer

An Intermediate Representation (IR) is a structured model created after a program has been parsed and semantically understood. An IR can be simpler than an AST, less dependent on how the user wrote the syntax, and convenient for optimization or transformation.

For example, a user may write a short expression:

```text
replicas = 2 + 1
```

After analysis and type checking, the IR can store the `replicaCount` property with a normalized arithmetic expression. Another DSL might allow either declarative syntax or tabular syntax while lowering both into a single unified IR.

An IR is useful when a DSL has multiple surface syntaxes or multiple target platforms. The front end is responsible for translating each syntax style into the IR; the backend only needs to process the IR. As a result, adding a new syntax does not necessarily require rewriting the entire backend.

A good IR needs to:

- Represent sufficient semantic information required for execution.
- Have a stable structure that does not depend heavily on text formatting.
- Preserve source origin so backend errors can be linked back to lines in the DSL file.
- Have versioning or compatibility rules if stored or exchanged between components.
- Avoid introducing unnecessary implementation details at the domain model level.

Not every small DSL needs a separate IR. If the AST is already clear, stable, and suitable for the runtime, the validated AST can be used directly. An IR becomes useful when multiple backends, optimization, deep analysis, or decoupling the front end from the runtime are needed.

## 6. Execution and Code Generation Layer

Once a program is parsed and validated, the system must turn the model into behavior. The execution layer (or backend layer) can use one of the following approaches.

### 6.1. Interpretation

An interpreter traverses the AST or IR and performs each operation according to the DSL semantics. This approach fits when you want to run programs directly, build quickly, or support an interactive environment.

For example, a pricing DSL can read discount rules from the IR, retrieve order data from the context, and compute the final price. The interpreter needs to manage the execution environment, values, errors, and resource limits.

### 6.2. Compilation to Another Language

A compiler translates the DSL into code of another language or format. For example, a query DSL can be compiled into SQL; a UI DSL can generate HTML/CSS; a deployment DSL can generate configuration for a container orchestration platform.

Compilation makes it possible to leverage existing runtimes and tooling of the target platform. However, the backend must preserve DSL semantics. If two platforms have different capabilities, the compiler must clearly report which features are unsupported or require alternative mappings.

### 6.3. Generating Configuration or Execution Plans

A declarative DSL might not generate program code, but rather a plan or configuration. For example, a data pipeline description can be transformed into a DAG (Directed Acyclic Graph) consisting of steps and dependencies. The platform's scheduler or runtime will execute that plan.

### 6.4. Separating Semantics from Backends

A DSL can support multiple backends: running local simulations, generating SQL for multiple database management systems, or generating configuration for multiple deployment environments. The semantic layer needs to define the common meaning; each backend is responsible for mapping that meaning to the capabilities of the target platform.

If a backend cannot execute a construct, it should emit an error or warning with a clear source location. Constructs should not be silently ignored, because the runtime outcome may differ from what the user expects.

## 7. Integration and Execution Environment Layer

The integration layer connects the DSL with the components it needs to complete its work. Those components may be a host language, libraries, databases, network services, the operating system, or a deployment platform.

For example, a business rules DSL may receive an order object from a Java application, evaluate rules, and return a decision. The host application is responsible for fetching data, invoking the DSL, and performing actions such as saving the order or sending notifications.

The integration contract should clarify:

- What structure do the input data and output results have?
- How are domain data types converted to host-language types?
- How are parsing errors, business errors, and runtime errors represented?
- Which component manages transactions, resources, and access permissions?
- Which side effects are allowed, and how are failures handled?
- Can execution be cancelled, time-bounded, or resource-bounded?

A well-designed integration layer lets the DSL focus on the domain. The DSL can make decisions or produce plans, while the host application handles general tasks such as lifecycle management, network communication, user authentication, or persisting data.

## 8. Developer Tooling and Diagnostics Layer

A DSL consists of more than grammar and runtime. Users also need tools to write, understand, and fix programs. The tooling layer may include an editor, code formatter, static checks, auto-completion, go-to-definition navigation, and reference documentation.

### 8.1. Error Messages

Errors can occur at multiple layers:

| Layer | Example error | Information that should be provided |
|---|---|---|
| Lexer/parser | Missing closing brace | Location, expected token, and relevant code snippet |
| Name resolution | Reference to an undeclared service | Name not found and lookup scope |
| Type/semantics | Assigning a string to a field requiring an integer | Expected type, actual type, and location |
| Backend | Unsupported feature on target platform | Feature, backend, and possible workarounds |
| Runtime | Missing required data during evaluation | Rule, missing data, and execution context |
| Integration | External service not responding | Failing component, error type, and retryability |

An "invalid program" message is usually not enough for users to fix the issue themselves. Messages should clearly state the cause, location, and appropriate hints. If an error occurs in the IR or backend, source information should be preserved from earlier layers to link the error back to the original DSL snippet.

### 8.2. Editor Support

The parser and semantic model can be used to provide syntax highlighting, field name suggestions, keyword completion, and data type display. If the DSL supports partial parsing, tools can provide feedback even when the document is incomplete.

### 8.3. Documentation and Formatting

A formatter helps programs follow a consistent presentation style. Reference documentation should describe the syntax, types, meaning of each construct, and backend limitations. Examples should be runnable or automatically tested to prevent documentation from drifting away from actual behavior.

## 9. Example Flow Through the Layers

Suppose a DSL describes a free-shipping rule:

```text
rule "free-shipping" {
    when order.total >= 2000000 VND
    then set order.shippingFee = 0 VND
}
```

The same snippet is processed through the layers as follows:

1. **Surface language:** the user writes `rule`, `when`, `then`, field names, and monetary values.
2. **Lexer:** recognizes keywords, identifiers, comparison operators, and monetary literals.
3. **Parser:** builds an AST containing the rule declaration, comparison condition, and result assignment.
4. **Semantic analysis:** confirms that `order.total` and `order.shippingFee` exist, both have compatible monetary types, and the currency unit is defined.
5. **IR:** normalizes the rule into a condition on the order total and an action updating the shipping fee.
6. **Backend/runtime:** evaluates the condition against order data and produces a decision result or update command.
7. **Integration:** the application receives the result, saves the shipping fee, and continues the order confirmation workflow.
8. **Tooling and diagnostics:** if the `shippingFee` field does not exist, the system points to the reference location in the DSL file.

If `order.total` has type `Money` but the threshold value lacks a unit, the semantic layer can reject it before execution. If the data service fails to provide the order at runtime evaluation, that is an execution context or integration error. Layering helps identify which stage an error belongs to and which component is responsible for handling it.

## 10. Architectural Styles for Organizing a DSL

The layers can be implemented in several architectural styles, depending on scale and usage environment.

### 10.1. Embedded DSL

An embedded DSL is built inside a host language. It uses the host language's syntax, type system, and tooling to represent domain concepts. For example, a Java library can provide a fluent API to describe queries or rules.

The advantage is easy integration and reuse of the host language's compiler and tools. The limitation is that DSL syntax is constrained by the host syntax and may not feel truly natural to domain experts.

### 10.2. External DSL

An external DSL has its own syntax and parser, typically written in standalone files or configuration documents. It can use syntax closer to the domain and does not force authors to know the host language.

In return, the development team must build and maintain the lexer, parser, semantic checks, editing tools, and integration mechanisms. The architectural layers described above are usually more clearly visible in this style of DSL.

### 10.3. Small vs. Extensible Architecture

A DSL used for a small task may only need a parser, domain model, and interpreter. A DSL platform serving multiple teams may need a stable IR, plugins, multiple backends, a versioning system, editing tools, and permission management.

Layers should not be added just to make the architecture look sophisticated. Each layer must address a concrete need such as reducing coupling, supporting multiple platforms, improving testability, or establishing clear integration contracts.

## 11. Design and Testing Principles for Layered Architecture

For the layers to coordinate reliably, the following principles should be applied:

- **Clear responsibilities:** each layer solves one kind of problem and publishes concrete inputs and outputs.
- **Controlled dependencies:** the surface layer does not need to know database details or backend APIs; the semantic layer works with the domain model.
- **Semantic preservation:** changing syntax or backend must not alter program meaning beyond explicitly published changes.
- **Preserving source information:** the AST and IR should retain source locations for error diagnostics at every stage.
- **Stable data contracts:** layers must agree on types, units, error conventions, and model versions.
- **Replaceability:** it should be possible to replace the parser or backend when needed without rewriting the entire system.
- **Effect control:** the runtime and integration layer must bound permissions, resources, and external actions.

Testing should be organized by layer and end-to-end flow. Lexer/parser tests verify that syntax produces the right AST. Semantic tests verify names, types, and domain rules. IR tests verify normalization. Backend tests verify mapping to the target platform. Integration tests verify that data and errors are passed accurately between the DSL and host application.

In addition, there should be a set of sample DSL programs executed across all layers. These examples help detect cases where the parser and backend interpret the same construct differently. When semantics change, regression test suites must verify that existing programs still produce expected results or emit clear compatibility warnings.

## 12. When to Split or Merge Layers

Layering decisions should be based on complexity and change requirements. If a DSL has only a few constructs, a simple parser can directly construct the domain model and an interpreter can execute that model. Separating out an IR or dedicated backend may not yet provide value.

When a DSL has multiple surface syntaxes, multiple target platforms, or needs independent analysis and optimization, a separate IR and backend help reduce coupling. When multiple applications need to share the same semantics, a stable domain model layer and integration API prevent logic duplication. When non-programming users need to author the DSL, editing tools and diagnostics become a critical part of the architecture.

You can use the following questions to evaluate:

- Which component changes most frequently: syntax, domain rules, or execution platform?
- Is there a need to support multiple input styles or multiple backends?
- Do users need to validate programs without executing them?
- Is there a need to store or exchange an intermediate representation between tools?
- Can errors be traced back to the exact location in the DSL document?
- Can each responsibility be tested without starting the entire system?

A good architecture keeps each layer's job easy to explain and maintains a clear contract with the next layer. The surface layer helps users express intent, the parsing layer builds structure, the semantic layer understands the domain, the IR normalizes meaning, the backend creates behavior, the integration layer connects the environment, and developer tooling helps users work productively. The degree of separation can vary with scale, but defining responsibilities early makes a DSL easier to extend, test, and maintain.
