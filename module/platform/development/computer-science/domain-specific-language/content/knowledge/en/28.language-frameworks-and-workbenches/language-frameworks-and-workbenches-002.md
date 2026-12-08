# Xtext

**Xtext** is an open-source framework in the Eclipse ecosystem used to build textual Domain-Specific Languages (DSLs). Instead of writing a lexer, parser, data model, reference resolver, and editor plugins from scratch, developers describe the language grammar and then configure or extend the services provided by Xtext.

Xtext does more than generate a parser. From the grammar and project configuration, the framework can generate an EMF-based model, parser, serializer, linking mechanism, validation infrastructure, and IDE support components. Developers can add scoping rules, semantic checks, content assist, formatting, quick fixes, code generators, and runtime integration. Consequently, Xtext is well suited when you need a DSL with a clear syntax, a structured data model, and a relatively complete development experience.

## 1. What Problem Does Xtext Solve?

Suppose a team wants to create a DSL describing shipping rules:

```text
entity Order {
    total: Money
    status: OrderStatus
}

rule freeShipping {
    when order.total >= 1000000 and order.status == PAID
    then set order.shippingFee = 0
}
```

To support this language, the team needs to handle many tasks:

- Defining syntax and recognizing tokens.
- Parsing text into a structure accessible in code.
- Modeling entities, rules, expressions, and actions.
- Resolving names like `Order`, `Money`, `order.total`, and `PAID`.
- Checking types and business rules.
- Displaying errors at exact positions in the editor.
- Providing autocomplete, outline, hover, and symbol navigation.
- Serializing the model back to text when needed.
- Generating code or configuration so the program can run.

Xtext provides a unified platform for those parts. Developers focus on describing domain semantics and rules rather than building the entire language infrastructure manually.

### 1.1. Textual DSLs and Graphical DSLs

Xtext primarily targets textual DSLs. Users write structures using characters, keywords, names, and expressions in an editor. The resulting model is typically a graph of EMF objects with links and source information.

Graphical DSLs can use other tools in the Eclipse Modeling ecosystem. However, a model created by Xtext can still be displayed in views, diagrams, or graphical tools built by the development team.

### 1.2. Xtext vs. Parser Generators

A parser generator usually focuses on turning a grammar into a parser. Xtext wraps the parser with an EMF model, linking, validation, serialization, and IDE integration. This is a key difference when building a DSL that must be used and maintained over the long term.

## 2. Architectural Overview

An Xtext project typically contains the following components:

```text
              Grammar (.xtext)
                     |
                     v
             MWE2 Generator
                     |
          +----------+-----------+
          |          |           |
          v          v           v
       Ecore      Parser      Runtime services
       model                  (linking, scope,
                              serializer, ...)
          |          |           |
          +----------+-----------+
                     |
                     v
              Semantic model
                     |
          +----------+-----------+
          |          |           |
          v          v           v
       Validation  IDE/LSP    Code generation
          |          |           |
          +----------+-----------+
                     |
                     v
              DSL Workbench
```

These parts are typically split into a runtime language project, an IDE integration project, and a test project. Some configurations also include a web editor or language server to support environments outside Eclipse desktop.

### 2.1. The Grammar Is the Starting Point

The grammar describes how text is structured into rules and model elements. From the grammar, Xtext generates the parser and can infer an Ecore metamodel if the project does not supply its own metamodel.

### 2.2. EMF as the Model Foundation

EMF (Eclipse Modeling Framework) provides a way to represent models using `EClass`, `EAttribute`, `EReference`, `EObject`, and `Resource`. This model becomes the central data structure shared by validation, generators, and editors.

### 2.3. Language Services

Xtext generates infrastructure to resolve references, compute scopes, validate models, serialize, and power editor features. These services can be replaced or extended using dependency injection.

## 3. Xtext Grammars

An Xtext grammar is written in a `.xtext` file. It describes parser rules, terminal rules, datatype rules, keywords, cross-references, and how text segments map to model elements.

A grammar usually starts with the language name and declares a shared terminal grammar:

```text
grammar org.example.workflow.Workflow
    with org.eclipse.xtext.common.Terminals

generate workflow "https://example.org/workflow"

Model:
    (elements += Element)*;

Element:
    Entity | TypeDecl | Rule;

Entity:
    "entity" name = QualifiedName "{"
        (features += Feature)*
    "}";

Feature:
    name = ID ":" type = [TypeDecl | QualifiedName];

TypeDecl:
    "type" name = QualifiedName;

Rule:
    "rule" name = ID
    "when" condition = Expression
    "then" action = Action;

Action:
    "set" target = [Feature | QualifiedName]
    "=" value = Expression;

QualifiedName:
    ID ("." ID)*;
```

This grammar illustrates the core concepts. A real-world project needs additional rules for expressions, types, imports, comments, delimiters, and syntax checks suited to its language.

### 3.1. Parser Rules

Parser rules start with an uppercase rule name and describe syntactic structure. For example, `Entity`, `Feature`, and `Rule` are parser rules. Assignments like `name = ID` specify that a token or sub-rule result is assigned to a model feature.

Common grammar operators:

| Syntax | Meaning |
|---|---|
| `A B` | A followed by B |
| `A | B` | Choose A or B |
| `A?` | A may appear zero or one time |
| `A*` | A repeats zero or more times |
| `A+` | A repeats one or more times |
| `items += A` | Add result of A to a multi-valued feature |
| `name = ID` | Assign result to the `name` feature |
| `returns Type` | Specify the model type returned by the rule |

### 3.2. Keywords and Terminals

Quoted strings like `"entity"`, `"rule"`, or `"when"` are specific DSL keywords. `ID`, `INT`, and `STRING` usually come from the shared terminal grammar.

Terminal rules define how the lexer recognizes tokens at the character level. Parser rules combine tokens into larger structures. Reuse standard terminals before defining custom terminals to avoid token conflicts and unpredictable behavior.

### 3.3. Hidden Tokens

Whitespace and comments usually do not belong in the business AST, yet they must still be accepted by the parser. Xtext allows declaring hidden tokens at the grammar or rule level so whitespace and comments do not alter the model structure.

For example, a language might allow `WS`, single-line comments, and multi-line comments between syntax elements. Determine whether comments must be retained in the node model for use by formatters or documentation tools.

### 3.4. Datatype Rules

Datatype rules produce simple data values such as qualified names, versions, or converted literals. For example, `QualifiedName` in the grammar above can be converted into a single name string according to Xtext's value converter rules.

### 3.5. Cross-References

The syntax `[TypeDecl | QualifiedName]` denotes a reference to a model object of type `TypeDecl`, written in text as a `QualifiedName`. Xtext parses the reference text first; linking then locates the target object within the appropriate scope.

Crucially, a cross-reference differs from a string attribute. It creates a model link between two `EObject` instances, allowing validators, editors, and generators to access the target object directly once resolved.

## 4. EMF Models Generated from the Grammar

When using Ecore inference, Xtext derives the metamodel from parser rules and assignments. Each parser rule creates or uses an `EClass`; assignments create `EAttribute` or `EReference` features depending on the result type.

Example:

```text
Entity:
    "entity" name = QualifiedName "{"
        (features += Feature)*
    "}";
```

This can generate the conceptual model:

```text
Entity
├── name: EString
└── features: Feature[*]

Feature
├── name: EString
└── type: TypeDecl [reference]
```

### 4.1. EClass

An `EClass` describes a kind of model object, similar to a class in an object-oriented model. For instance, `Entity`, `Feature`, `Rule`, and `TypeDecl` can be `EClass` types.

### 4.2. EAttribute

An `EAttribute` stores simple data such as names, numbers, booleans, or strings. For example, `name: EString` is an attribute holding the declared name.

### 4.3. EReference

An `EReference` represents relationships between `EObject` instances. The `features` feature of `Entity` is a containment reference to `Feature` objects; the `type` feature of `Feature` is a non-containment cross-reference to `TypeDecl`.

### 4.4. Containment

Containment specifies that child objects belong to a parent object in the model. When a container is deleted or serialized, child elements are managed according to the containment relationship. For example, an `Entity` contains a list of `Feature` items.

### 4.5. Cross-References vs. Containment

Containment represents structural ownership. A cross-reference represents a link to an object that may be defined elsewhere. A `Feature` belongs to an `Entity`, whereas the feature's type may reference a `TypeDecl` located in another module.

### 4.6. Custom Ecore vs. Inference

Ecore inference is convenient for new DSLs and simple models. If a project already has a metamodel or needs fine-grained control over inheritance, package URIs, cardinality, and reference types, you can define the Ecore model upfront and map the grammar onto it.

Do not edit generated Ecore files or generated source code directly. Changes should be made in the grammar, the source metamodel, or the generator configuration, followed by re-running the workflow.

## 5. Parser and Node Model

The parser converts DSL text into an EMF model. Alongside the semantic model, Xtext maintains a node model describing the syntactic structure and positions of text segments.

### 5.1. Semantic Model

The semantic model contains the `EObject` instances that the application cares about: entities, fields, rules, expressions, and links. Code generators or validators primarily operate on this model.

### 5.2. Node Model

The node model retains information about how the text was parsed, including tokens, whitespace, comments, and source offsets. It is useful for diagnostics, hover, formatters, serializers, and tools that need original text positions.

### 5.3. Why Both Are Needed

The semantic model is convenient for semantic processing because it avoids working directly with tokens. The node model retains syntactic information that the semantic model might omit, such as comments and whitespace. Xtext combines both models to handle language logic while also supporting editor features.

### 5.4. Partial Parse with Errors

While a user is typing, the text is often incomplete. Xtext supports parse states containing errors so the editor can still display a partial model and emit diagnostics. Custom services should handle `null` values or incomplete `EObject` instances rather than assuming every feature is populated.

## 6. Linking and Scoping

Parsing determines structure and creates cross-reference nodes. Linking finds the target object each cross-reference points to. Scoping defines the set of symbols visible at a given location.

Example:

```text
module sales

type Money

entity Order {
    total: Money
}
```

The parser recognizes `Money` as reference text. The linker uses scoping to find a `TypeDecl` with a matching name. Once resolved, the `type` feature of `Feature` points to the `Money` `EObject`.

### 6.1. Qualified Name Provider

`IQualifiedNameProvider` determines the fully qualified name of an `EObject`. For example, the entity `Order` in module `sales` can have qualified name `sales.Order`; a field could be `sales.Order.total` if the DSL chooses that convention.

Qualified names form the basis for imports, cross-references, indexing, and symbol lookup.

### 6.2. Scope Provider

`IScopeProvider` determines the descriptions/symbols that can be resolved at a reference site. It can provide local scope, module scope, imported scope, or global scope.

For instance, a field access `order.total` should only see fields belonging to the type of `order`, rather than every `total` field in the workspace.

### 6.3. Imports and Namespaces

Multi-module DSLs often need imports. The scope provider can read import declarations, resolve the imported module, and bring valid exports into the current scope. Import aliases must map local names back to original symbols.

### 6.4. Lazy Linking

Xtext supports lazy reference linking across many processing paths. Resolution can be deferred until a model element is accessed. This helps manage large projects, but it also means linking errors may surface during the validation step or when the editor requests symbol information.

### 6.5. Linking Diagnostics

When a target object cannot be found, Xtext can generate a linking error. Validators or editors should display the error with the unresolved name, location, and hints to check imports, scope, or symbol names.

## 7. Semantic Checking and Validation

The grammar only describes syntactic structure. Many domain rules must be checked after the model is built and references are resolved.

Examples:

- Entity names must be unique within a module.
- A rule must reference an existing field.
- The `total` field must have type `Money`.
- Condition expressions must evaluate to `Boolean`.
- Read-only properties cannot be assigned.
- A workflow must not have a transition to a non-existent step.

### 7.1. AbstractDeclarativeValidator

Xtext provides a declarative validation mechanism, typically implemented by extending `AbstractDeclarativeValidator`. Validation methods are bound to an `EClass` or feature and can emit diagnostics.

Illustrative example in Xtend:

```xtend
class WorkflowValidator extends AbstractDeclarativeValidator {

    @Check
    def checkUniqueFeatureNames(Entity entity) {
        val names = entity.features.map[name]
        if (names.size != names.toSet.size) {
            error(
                "Feature names must be unique",
                entity,
                null,
                "duplicate-feature-name"
            )
        }
    }
}
```

This is a conceptual example; API signatures and feature selection must be adapted to your Xtext version and actual metamodel.

### 7.2. Error Categories

Checks can be divided into:

- Syntax errors: text does not conform to the grammar.
- Linking errors: cross-reference cannot find a symbol.
- Semantic errors: model parses cleanly but violates domain rules.
- Warnings: valid structure that may cause issues.
- Infos: helpful informational messages for users.

### 7.3. Diagnostic Location

Validators should attach errors to the relevant feature or `EObject` so the editor highlights the exact text region. Stable error codes can be provided for quick fixes or CI tooling recognition.

### 7.4. Cross-Resource Checks

Validation may need to read multiple resources. Avoid resolving the entire workspace uncontrollably or creating validation loops. Use resource sets and indices appropriately, and clearly distinguish errors belonging to the current file from those originating in dependencies.

## 8. Serialization and Formatting

The serializer converts an EMF model back into DSL text. It is useful for tools that edit the model directly, refactorings, or generators updating part of a file.

### 8.1. Serializer

Xtext can serialize a semantic model into valid syntax according to the grammar. The serializer needs to know how cross-references are represented by name, feature ordering, and how keywords/delimiters are emitted.

### 8.2. Node Model and Round-Trip

In read-and-analyze scenarios, the node model helps preserve original text information. When editing a model and then serializing it, the output can be normalized or formatted depending on configuration.

### 8.3. Formatter

The formatter defines indentation, spacing, blank lines, and line wrapping. A good formatter improves readability without altering semantics.

### 8.4. Partial Serialization

When only part of a model changes, the serializer may need to update the corresponding text segment. This is more complex than full serialization because unrelated regions and comments must be preserved. Behavior regarding comments and whitespace should be thoroughly tested.

## 9. Code Generation

Xtext provides parsed and resolved models so development teams can generate source code, configuration, or other artifacts. Code generation is typically implemented as a separate service running over a `Resource` or DSL model.

DSL example:

```text
rule freeShipping {
    when order.total >= 1000000
    then set order.shippingFee = 0
}
```

A generator can emit Java, Kotlin, SQL, JSON, or a custom IR. Separate DSL semantics from target details so multiple backends can be supported.

### 9.1. IGenerator2

In modern Xtext versions, generators typically implement `IGenerator2`. It receives a resource and file system access, then writes artifacts to locations managed by the build system.

### 9.2. Generating Multiple Files

A single DSL resource can generate multiple files, such as one class per entity, a registry for rules, and metadata for the runtime. The generator must assign stable file names and avoid collisions across modules.

### 9.3. Idempotent Generation

The same source, dependencies, and configuration should produce deterministic output. Generators should not depend on timestamps or nondeterministic map iteration orders if that causes unnecessary output diffs.

### 9.4. Do Not Manually Edit Generated Sources

Generated files should be treated as reproducible artifacts. Manual edits will be overwritten on the next generation run. Logic that needs modification should reside in the generator, templates, or runtime library.

### 9.5. Source Mapping

If output is compiled or debugged, maintain mappings from generated code back to the DSL source. Xtext's node model and source information provide a foundation for tracking artifact provenance.

## 10. MWE2 and Generating Language Infrastructure

Xtext uses MWE2 (Modeling Workflow Engine 2) to configure and execute code generation workflows for language infrastructure.

A project typically includes a workflow file such as `GenerateWorkflow.mwe2`. The workflow configures the Xtext generator, grammar, project layout, and components to be generated.

### 10.1. Role of MWE2

MWE2 describes the chain of components and configuration for the generation process. It is neither the DSL grammar nor the final DSL program. It is a development tool used to produce the language's infrastructure components.

### 10.2. When to Re-run the Workflow?

Whenever the grammar, Ecore model, or generator configuration changes, re-run the workflow to update generated artifacts. Do not manually patch generated source code while ignoring the root cause.

### 10.3. Generated Code vs. Handwritten Code

Xtext typically separates generated directories from developer-managed source directories. Maintain this boundary so the workflow can run repeatedly without deleting custom logic.

### 10.4. Build Reproducibility

Workflows, Xtext versions, EMF, MWE2, and dependencies should be managed in the build. This ensures team members and CI generate the exact same language infrastructure.

## 11. Structure of an Xtext Project

Project layout varies by version and integration choices, but a common project suite may include:

```text
workflow-language/
├── org.example.workflow/
│   ├── src/
│   │   └── ...
│   ├── src-gen/
│   │   └── ...
│   ├── src/main/resources/
│   └── GenerateWorkflow.mwe2
├── org.example.workflow.ide/
│   └── IDE language services
├── org.example.workflow.ui/
│   └── Eclipse UI integration
├── org.example.workflow.tests/
│   └── parser and validation tests
└── build configuration
```

### 11.1. Runtime Project

The runtime project contains the grammar, model, parser, and services needed to load and parse the DSL. It should avoid UI dependencies so it can run in command-line tools, build servers, or standalone applications.

### 11.2. IDE Project

The IDE project integrates language services with development environments. Depending on template and version, it may contain content assist, hover, outline, label providers, quick fixes, and editor bindings.

### 11.3. UI Project

The UI project contains integrations specific to Eclipse desktop, such as editor plugins, preference pages, wizards, or UI-specific behavior. Core semantic logic should not be placed here if the runtime or LSP also needs it.

### 11.4. Test Project

The test project verifies the parser, linking, validation, serializer, and IDE services. Tests ensure grammar changes do not silently break the model or editor experience.

## 12. Dependency Injection and Customization

Xtext uses Google Guice for dependency injection. Services such as the scope provider, validator, generator, and formatter are provided via bindings, allowing default implementations to be replaced with project-specific ones.

### 12.1. Runtime Module

The runtime module configures UI-independent services. For instance, you can bind a custom scope provider, qualified name provider, or validator.

### 12.2. UI/IDE Module

The IDE module configures editor-related services such as content assist, hover, outline, quick fixes, or semantic highlighting.

### 12.3. Do Not Edit Generated Bindings Directly

Generated bindings may be overwritten when the workflow re-runs. The proper way is to declare customizations in extension modules or through Xtext's supported override mechanisms.

### 12.4. Dependency Boundaries

Keeping the runtime independent of Eclipse UI allows the DSL to be used across multiple environments. Semantic logic should reside in a shared layer; the UI is only responsible for presentation and interaction.

## 13. Building the Editor/Workbench Experience

Xtext can provide the editor foundation for a DSL in Eclipse and integrate language services with other environments.

Common features:

- Syntax highlighting: coloring keywords, strings, comments, and tokens.
- Content assist: suggesting valid keywords, symbols, and members.
- Validation markers: displaying errors and warnings at source ranges.
- Hover: showing types, signatures, or documentation.
- Outline: displaying the structure of entities, rules, workflows, and functions.
- Go to Definition: navigating to symbol declarations.
- Find References: locating usages of a symbol.
- Rename: renaming symbols and updating references.
- Quick fixes: suggesting automated repairs.
- Formatting: normalizing whitespace and layout.

### 13.1. Syntax Highlighting

The editor must distinguish keywords, identifiers, strings, comments, and special elements. Semantic highlighting can use symbol/type information to color fields, parameters, functions, or deprecated elements differently.

### 13.2. Content Assist

Content assist should be driven by the grammar and scope. When typing after `entity`, the editor can suggest an identifier; when typing after `:`, it can suggest types visible in scope.

### 13.3. Hover

Hover can display qualified names, types, signatures, documentation, or diagnostics. Data should come from the semantic model rather than merely displaying raw token text.

### 13.4. Outline

The outline allows inspecting file structure and navigating to major declarations. A label provider can display the name, kind, and key details of each node.

### 13.5. Quick Fixes

Quick fixes can add missing imports, insert required fields, or replace symbol names. They should only be applied automatically when the fix is unambiguously justified; changes with multiple interpretations should let the user choose.

## 14. Language Server Protocol and Xtext

Beyond Eclipse desktop, Xtext can expose language services over the Language Server Protocol (LSP) to integrate with editors supporting that protocol.

LSP standardizes requests/responses for features such as:

- `textDocument/completion` for content assist.
- `textDocument/hover` for hover information.
- `textDocument/definition` for Go to Definition.
- `textDocument/references` for Find All References.
- `textDocument/rename` for Rename Symbol.
- `textDocument/formatting` for formatting.
- `textDocument/publishDiagnostics` for diagnostics.

### 14.1. Shared Runtime

A key advantage is that the parser, linker, scope provider, and validator can be shared between the Eclipse UI and LSP. As a result, semantics are not duplicated across editors.

### 14.2. Positions and Source Ranges

LSP uses URIs and positions. The language server must accurately convert between internal offsets, line/column numbers, and the position encoding negotiated by the client. Unicode can cause byte offsets and character offsets to differ.

### 14.3. Cancellation and Incremental Document Sync

Editors continuously send document content changes. The language server must update document snapshots, cancel obsolete requests as needed, and avoid returning results from stale document versions.

### 14.4. Choosing an Integration Environment

Eclipse plugins fit when a team uses Eclipse Modeling and needs a deep workbench. LSP fits when supporting multiple editors. Xtext Web fits browser-based DSL editing experiences. The choice depends on user environments and deployment requirements.

## 15. Xtext Web and Browser Editors

Xtext Web provides infrastructure to embed a DSL editor in web applications. It is useful when business users do not work in a desktop IDE but need to edit configurations or rules directly on a portal.

### 15.1. Browser Editor

The web editor can provide syntax highlighting, content assist, and validation by communicating with server-side services.

### 15.2. Server-Side Language Services

The parser and validator can run on the server. The web application sends content and receives analysis results or completion proposals.

### 15.3. Security and Multi-Tenancy

When multiple users access the web editor concurrently, sessions, workspaces, and data must be isolated. Do not let resource sets or state from one user session leak into another.

### 15.4. Choosing Between Web and LSP

Xtext Web fits editors embedded in web apps with custom UIs. LSP fits external editors using a standard protocol. Both approaches can share runtime language services while differing in how they integrate.

## 16. Building a Complete DSL with Xtext

A development workflow may include:

1. Identify users, the domain problem, and the DSL constructs needed.
2. Design the syntax using realistic examples before writing the grammar.
3. Write the Xtext grammar and select an appropriate terminal grammar.
4. Decide between Ecore inference and an existing metamodel.
5. Run MWE2 to generate the parser, model, and language infrastructure.
6. Verify the parse tree and semantic model with fixtures.
7. Implement the qualified name provider, scope provider, and linking rules.
8. Write validators for type and business rules.
9. Customize content assist, formatter, hover, outline, and quick fixes.
10. Write a serializer or code generator if output is needed.
11. Integrate with Eclipse, LSP, or a web editor.
12. Add builds, tests, dependency versioning, and packaging.

### 16.1. Designing Grammars from Examples

Before creating a large grammar, collect sample DSL files: normal cases, nested cases, duplicate names, syntax errors, and boundary structures. Examples help verify whether the grammar is easy to write and read.

### 16.2. Keeping Grammars Maintainable

Do not cram all semantic rules into the grammar. The grammar should describe syntactic structure; rules like "a field must belong to this entity" or "an order cannot have a negative total" typically belong in linking/validation.

### 16.3. Identifying Syntactic Sugar

Convenient syntactic forms can be lowered into a unified core model. This simplifies generators and validators while reducing the number of AST forms to handle.

## 17. Testing an Xtext Project

Xtext includes testing utilities to parse DSLs, retrieve `EObject` instances, inspect diagnostics, and exercise language services.

Test layers should include:

- Grammar/parser tests: valid inputs create the right model; invalid inputs emit syntax diagnostics.
- Linking tests: cross-references resolve to the right symbols and report errors when missing.
- Scope tests: imports, aliases, visibility, and shadowing behave properly.
- Validation tests: errors and warnings attach to the right `EObject`/feature.
- Serialization tests: models serialize into valid text.
- Generator tests: outputs are accurate, deterministic, and can be built/run.
- Content assist tests: proposals fit the cursor position and scope.
- LSP/IDE tests: definition, references, rename, hover, and diagnostics.
- Regression tests: grammar changes do not break existing DSL files.

### 17.1. ParseHelper

The Xtext test framework typically provides `ParseHelper` to parse a DSL string into an `EObject` or `Resource`. Tests can inspect the model, element counts, and cross-references.

Conceptual example:

```xtend
val model = parseHelper.parse("""
    entity Order {
        total: Money
    }
""")

model.elements.head.name.toString shouldBe "Order"
```

Exact test syntax depends on the test framework and version. The goal is to confirm the parser produces the right model according to the grammar.

### 17.2. ValidationTestHelper

`ValidationTestHelper` helps verify diagnostics on a `Resource` or `EObject`. Tests should assert error codes, severities, messages, and features/ranges where applicable.

### 17.3. Testing Multiple Resources

To test linking and imports, load multiple resources in the same `ResourceSet` or workspace fixture. Parsing a single isolated string cannot prove that the scope provider works across modules.

### 17.4. Testing Generated Output

If the DSL generates code, compile or run the output with the target toolchain. Golden tests only check text; execution tests verify actual behavior in relevant scenarios.

## 18. Build, Packaging, and Deployment

Xtext language infrastructure must be built and packaged with matching dependencies.

### 18.1. Version Compatibility

Xtext, EMF, Guice, MWE2, the Eclipse Platform, and related plugins have version interdependencies. Pin and verify compatibility rather than mixing dependencies from different releases.

### 18.2. Maven and Gradle

Projects can integrate Xtext generation and tests into Maven or Gradle. Plugin and task configuration depends on the Xtext version and project template. Follow the configuration recommended for your framework version and ensure CI runs the same generation workflow as local development.

### 18.3. Eclipse Plugin Packaging

If distributing an editor for Eclipse, package the runtime, UI/IDE plugins, and required dependencies. Target platforms and Eclipse versions must be specified so users install consistently.

### 18.4. Language Server Packaging

For LSP, package the server executable or launcher, runtime dependencies, and startup configuration. Editor clients must know the command, arguments, and document sync settings.

### 18.5. Standalone Execution

Command-line tools or servers can use Xtext's injector and `ResourceSet` to parse, validate, and generate without launching the Eclipse UI. This is why the runtime project should stay independent of UI dependencies.

### 18.6. CI

CI should regenerate generated infrastructure, run tests, and verify that generated files do not drift from the grammar/configuration. Do not rely on generated artifacts that only exist on one developer's machine.

## 19. Extending Xtext with Xtend or Java

Xtext is frequently used alongside Xtend, a JVM language with concise syntax and strong Java interoperability. Services such as validators, generators, scope providers, or formatters can be written in Xtend or Java.

### 19.1. Choosing Xtend or Java

Xtend offers concise syntax for model traversal and templates; Java is familiar to many teams and fits well when a project already has a large Java codebase. Both languages interoperate over the JVM.

### 19.2. Template Generation

Xtend supports templates for generating structured text. Even when using templates, separate data from output code, escape literals properly for the target language, and control file naming.

### 19.3. Avoid UI Dependencies in Semantic Services

Validators, resolvers, and generators should use runtime services. If a service must operate in CLI or LSP environments, it must not depend on SWT or Eclipse UI classes.

## 20. Strengths and Limitations of Xtext

### 20.1. Strengths

- Centralized grammar describing syntax and generating the parser.
- EMF model integrates cleanly with the modeling ecosystem.
- Built-in linking, scoping, and validation infrastructure.
- Includes a serializer and supports source-aware tooling.
- Integrated editor, content assist, outline, hover, and quick fixes.
- Extensible via Java/Xtend and dependency injection.
- Supports multiple integration targets such as Eclipse, LSP, and web.
- Well suited for DSLs with multiple files, symbols, and model relationships.

### 20.2. Limitations and Costs

- Requires understanding Xtext, EMF, MWE2, and dependency injection.
- Complex grammars can be difficult to design and debug.
- Generating multiple projects/plugins creates considerable initial setup.
- Grammar changes can affect the metamodel and persisted data.
- Optimizing large workspace performance requires attention to indexing and resource lifecycles.
- Compatibility across IDE, Java, and dependency versions must be managed.
- Very small DSLs may not need the entire framework.

### 20.3. When to Choose Xtext?

Xtext fits when a DSL requires a textual grammar, a structured model, cross-file references, and a relatively complete IDE experience. If you only need a simple configuration file, a small parser or schema validator may suffice. If the focus is graphical syntax, evaluate more suitable modeling tools.

## 21. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Putting all domain rules in the grammar | Complex, hard-to-read grammar | Separate syntax from semantic validation |
| Not designing the Ecore model | Hard-to-extend or hard-to-serialize model | Define `EClass`, containment, and references upfront |
| Confusing attributes with cross-references | Cannot navigate or resolve symbols properly | Use cross-references for links to `EObject` instances |
| Overly broad scope provider | Names resolve to wrong symbols with the same name | Restrict scope by module, type, and imports |
| No qualified name convention | Inconsistent imports and indexing | Define stable qualified names |
| Editing generated files directly | Changes are lost when re-running the workflow | Edit the grammar, metamodel, or customization sources |
| Placing semantic logic in the UI project | CLI/LSP cannot reuse it | Move logic into runtime services |
| Not handling incomplete models | Editor crashes while the user types | Write services resilient to partial parses and nulls |
| Ignoring serialization | Model editors cannot write DSLs back reliably | Test the serializer and round-tripping |
| Only testing single-file parsing | Cross-module linking goes untested | Test multiple `Resource` instances in the same `ResourceSet` |
| Not pinning dependency versions | Builds differ between local machines and CI | Manage Xtext/EMF/MWE2 versions uniformly |

## 22. Xtext Development and Maintenance Workflow

A sustainable workflow can be organized as follows:

1. **Language design:** Identify domain concepts, valid examples, and error cases.
2. **Grammar design:** Write parser rules, datatype rules, terminals, and cross-references.
3. **Metamodel design:** Choose Ecore inference or a custom Ecore model; define containment and references.
4. **Infrastructure generation:** Run MWE2 to generate the parser, model, and project services.
5. **Linking implementation:** Define qualified names, scoping, imports, and visibility.
6. **Validation implementation:** Check types, relationships, and domain invariants.
7. **Editor refinement:** Content assist, hover, outline, formatting, quick fixes, and navigation.
8. **Serialization/generation:** Write models back to text or generate target artifacts as needed.
9. **Testing:** Parser, linking, validation, serializer, generator, and IDE/LSP tests.
10. **Build integration:** Pin dependencies, run workflows, and execute tests in CI.
11. **Version management:** Handle changes to grammars, Ecore models, and stored DSL data.
12. **Runtime monitoring:** Measure performance, indexing, and resource handling in large workspaces.

### 22.1. Grammar Changes Can Be Schema Changes

Because the grammar can generate the Ecore model, modifying assignments or parser rules can alter the metamodel. If models are serialized to XMI or consumed by other tools, consider migration and data compatibility.

### 22.2. Keeping DSL Examples as Living Documentation

Sample DSL files aid onboarding and can also serve in parser/validation tests. When the grammar changes, examples reveal whether syntax written by real users remains valid.

### 22.3. Separating Public APIs from Implementation Details

Qualified names, metamodels, runtime APIs, and public grammars can become contracts that DSL users rely on. Version and evolve them under control; avoid letting generated internal details become unintended public APIs.

## 23. End-to-End Example: From Grammar to Workbench

Suppose you have a simple workflow management DSL. Users write:

```text
workflow fulfillOrder {
    step validateOrder
    step chargePayment
    step dispatchShipment
}
```

Xtext components can handle:

| Component | Role in the Example |
|---|---|
| Grammar | Recognizes `workflow`, the name, and the list of `step` entries |
| Ecore model | Creates `Workflow` and `Step` elements |
| Parser | Converts text into `EObject` instances |
| Scope/linker | Resolves step or action names if they reference other declarations |
| Validator | Detects duplicate steps or missing target steps |
| Content assist | Suggests valid step/action names |
| Outline | Displays the workflow and its steps |
| Formatter | Normalizes indentation and lines |
| Serializer | Converts edited models back to text |
| Generator | Emits workflow definitions for the target runtime |
| LSP/Eclipse integration | Provides diagnostics, navigation, and completion |

When a user types a non-existent step name, the parser can still build a model with an unresolved cross-reference; the linker/validator emits a diagnostic. Content assist can propose permitted steps in scope. During builds, the generator should only emit artifacts after the model passes required checks.

## 24. Guidelines for Choosing and Using Xtext

When deciding whether to use Xtext, consider:

1. **DSL complexity:** Are there multiple declaration types, expressions, and cross-file relationships?
2. **Data model:** Is EMF, serialization, or modeling integration needed?
3. **Editor experience:** Do users need completion, navigation, validation, and quick fixes?
4. **Integration environment:** Eclipse desktop, LSP editors, browser, or command line?
5. **Extensibility:** Can the grammar, metamodel, and services evolve across versions?
6. **Performance:** Does the workspace contain many resources and dependencies?
7. **Build and dependencies:** Can the team manage Xtext/EMF/MWE2 versions in CI?
8. **Runtime semantics:** Can the interpreter or generated target share the model and validation?
9. **Team:** Does the team have experience with the JVM, EMF, Xtend/Java, and the Eclipse ecosystem?
10. **Operational cost:** Is there a need to maintain plugins, a language server, or a web service long-term?

## 25. Conclusion

Xtext is a framework for building textual DSLs with a fuller ecosystem than a standalone parser. The grammar describes syntax; Ecore/EMF represents the model; the parser creates `EObject` instances; the linker and scope provider resolve references; the validator checks semantics; the serializer and generator turn models into text or artifacts; and IDE/LSP/Web integrations expose those services in the working environment.

Xtext's strength lies in connecting language components into a cohesive platform. Nevertheless, developers must deliberately design semantics, metamodels, scoping, validation, and editor experience. Separating runtime logic from UI, managing generated code properly, testing across multiple resources, and pinning dependencies make a DSL project easier to extend and reproduce.

When a DSL involves rich declarations, cross-references, domain rules, and tooling needs, Xtext can substantially reduce infrastructure effort. When syntax is minimal or only simple configuration parsing is required, weigh whether a full workbench is truly necessary. The right choice depends on language scale, user experience, and the DSL's maintenance lifecycle.
