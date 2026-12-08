# Code Generation Templates

In a Domain-Specific Language (DSL), **code generation** is the process of transforming a DSL program or model into another output form for compilation, execution, deployment, or integration with other systems. The output may be Java, Kotlin, TypeScript, SQL, YAML, JSON, infrastructure configuration, API definitions, or an intermediate language.

A common implementation approach is using a **code generation template**. A template describes the text structure of the output and the locations to be populated with data from the DSL model. It may contain placeholders, expressions, loops, conditionals, and sub-template calls. The code generator provides a context consisting of classes, attributes, relationships, resolved names, and configuration information; the template reads that context to produce the target content.

For example, a DSL describing a service might declare:

```text
service DonHang {
    id: OrderId
    tongTien: Money
    trangThai: TrangThaiDonHang
}
```

A Java template can transform this declaration into a `DonHang` class with corresponding fields, constructors, getters, or annotations. Another TypeScript template can generate an interface for frontend use. The same source model can generate multiple kinds of output if each template clearly defines its transformation contract.

Code generation templates help decouple output structure from DSL analysis logic. However, templates do not automatically guarantee that the generated code is correct. Good design requires clearly defining input data, naming rules, escaping, type handling, file organization, output formatting, and how generated artifacts are verified.

## 1. What Is a Code Generation Template?

A template is a document or declarative structure containing fixed text together with dynamic parts. During rendering, the engine replaces placeholders with values, iterates over lists, selects conditional branches, and combines output fragments into the final text.

A simple template example:

```text
public class {{ className }} {
{{#each fields}}
    private {{ type }} {{ name }};
{{/each}}
}
```

If the context has `className = DonHang` and two fields `id: OrderId`, `tongTien: Money`, the output might be:

```java
public class DonHang {
    private OrderId id;
    private Money tongTien;
}
```

The `{{...}}` and `{{#each ...}}` symbols are merely illustrative syntax. Each template engine has its own rules for placeholders, loops, conditionals, includes, and escaping.

### 1.1. Components of a Template System

A code generation template system typically has the following components:

- **Template source:** The template content defining the shape of the output.
- **Template engine:** The component that reads the template and evaluates dynamic expressions.
- **Context/model:** The data that the template is permitted to access.
- **Helper/function:** Helper functions for renaming, formatting types, escaping, or computing derived values.
- **Renderer:** The component that coordinates the engine, context, and template to produce text.
- **Output writer:** Writes the result to a file, stream, or memory buffer.
- **Generation configuration:** Configuration for target language, package, namespace, directories, and code generation options.

### 1.2. Templates and DSL Programs

A DSL program is the source data that users write to describe the domain. Templates are transformation rules defined by the DSL development team or integrators. DSL users typically do not need to edit templates on each run; they provide the model, and the generator applies the appropriate templates.

### 1.3. Templates and Generated Source Code

Generated source code is the rendered result from a specific run. Templates can be reused across many models; one model can be rendered with many templates. When a template changes, the same model may produce different output, so templates and the generator version are part of the build process.

## 2. Role of Templates in Code Generation Architecture

A code generation pipeline typically starts from DSL text, goes through parsing and semantic analysis, and then passes the validated model to the template engine.

```mermaid
flowchart TD
    A[Source DSL] --> B[Lexer and Parser]
    B --> C[AST / Domain Model]
    C --> D[Semantic Analysis]
    D --> E[Validated Generation Model]
    E --> F[Template Engine]
    G[Templates] --> F
    H[Generation Configuration] --> F
    F --> I[Generated Files]
    I --> J[Compiler / Runtime / Deployment]
```

### 2.1. Parsing and Semantic Analysis

The parser creates an AST or model from the DSL program. Semantic analysis resolves names, checks types, relationships, and domain constraints. The generator should receive data verified to the required extent to avoid generating code from invalid references.

### 2.2. Generation Model

Templates do not necessarily have to access the raw AST directly. An intermediate layer can normalize data into a generation model, for example:

- Normalized class and package names.
- Target types mapped from domain types.
- Required import lists.
- Resolved parent/child relationships.
- Output file names.
- Annotations or metadata to emit.

A generation model keeps templates simpler and reduces duplication of transformation logic across multiple templates.

### 2.3. Rendering and Writing Files

The template engine produces the output string. The output writer is responsible for determining files, character encoding, creating directories, handling filename collisions, and writing content. Rendering should be separated from file writing so that output can be inspected or previewed before modifying the filesystem.

### 2.4. Compiling or Executing the Output

Successfully generating text does not prove the output is valid. Java code still needs to compile; SQL needs to be checked against the dialect and schema; YAML needs to be parsed; deployment configuration needs to be verified against the target tool. This is a separate output verification step in the pipeline.

## 3. Types of Templates

Templates can be organized by different scopes and purposes.

### 3.1. File Templates

A file template produces a complete output file, such as a Java class, a configuration file, or a SQL migration. Each template is typically responsible for one kind of artifact.

### 3.2. Template Fragments

A fragment is a small snippet reused inside other templates, such as a field declaration, a method, an annotation, or an import block. Fragments help avoid structural duplication and keep formatting consistent.

### 3.3. Template Groups

A template group bundles related templates to generate a consistent set of files. For example, a `java-service` group has templates for entity, repository, service, controller, and test.

### 3.4. Templates by Target Platform

One model can generate multiple targets:

| Target | Possible Output |
|---|---|
| Java | Class, enum, interface, annotation |
| TypeScript | Type, interface, client, validator |
| SQL | DDL, index, migration, query |
| JSON/YAML | Configuration, manifest, metadata |
| OpenAPI | Endpoint and schema definitions |
| Terraform/HCL | Infrastructure resource declarations |
| C/C++ | Header and source files |

### 3.5. Static Templates and Logic-Bearing Templates

Static templates mainly substitute placeholders. Logic-bearing templates support conditionals, loops, fragment calls, and expression evaluation. The more logic a template has, the more flexible it is, but it also becomes harder to read, harder to test, and prone to containing business rules that do not belong in the presentation layer.

## 4. Placeholders and Data Binding

A placeholder is a location in a template replaced by a value from the context.

### 4.1. Simple Placeholders

Example:

```text
package {{ packageName }};

public class {{ className }} {
}
```

The engine looks up `packageName` and `className` in the context and replaces them with the corresponding values.

### 4.2. Nested Property Access

The context may contain nested objects:

```text
model.name
model.package.name
model.metadata.version
```

Specific access capabilities and syntax depend on the engine. Behavior when an element does not exist or is null must be defined.

### 4.3. Default Values

A placeholder may support a default value:

```text
{{ classDescription | default("Generated model") }}
```

Default values are suitable for optional metadata. Defaults should not be used to mask a missing required property in the generation model.

### 4.4. Typed Binding

The context can be defined with explicit types rather than an arbitrary map. For example:

```java
record ClassContext(
    String packageName,
    String className,
    List<FieldContext> fields
) {}

record FieldContext(
    String typeName,
    String fieldName
) {}
```

A typed context helps the compiler or generator detect missing data and reduces errors caused by misspelled placeholder names.

### 4.5. Variable Scope

Inside loops, template engines typically create a scope for the current item. It is important to know whether a placeholder refers to the loop item or the parent context. Syntax such as `this`, `item`, `parent`, or `../name` varies by engine.

### 4.6. Null and Missing Values

Templates need to distinguish between a missing property, a null property, an empty string, and an empty list. If the engine silently replaces all cases with an empty string, missing-data bugs can be hard to detect. For required fields, the context should be validated before rendering.

## 5. Conditionals in Templates

Conditionals allow generating different output snippets based on model characteristics or configuration.

Example:

```text
public class {{ className }} {
{{#if hasIdentifier}}
    private String id;
{{/if}}
}
```

### 5.1. Boolean Conditionals

Simple conditionals check flags such as `isAbstract`, `isDeprecated`, `hasDefaultValue`, or `isNullable`. Booleans should be normalized in the generation model so templates do not have to infer them from strings.

### 5.2. Multi-Branch Conditionals

Templates may support `if/else` or `switch`:

```text
{{#if isEnum}}
    // render enum
{{else if isInterface}}
    // render interface
{{else}}
    // render class
{{/if}}
```

The syntax above is illustrative only. If multiple branches represent different model kinds, they can be split into separate templates rather than cramming many branches into one file.

### 5.3. Target-Based Conditionals

A template group can generate differently depending on the Java version, SQL dialect, or runtime target. For example, a type might be mapped to a `record` in newer Java versions, while older versions require a regular class.

Determined target capabilities should be passed via configuration rather than letting the template probe the environment ambiguously.

### 5.4. Nested Conditionals

Nested conditionals may be necessary, but if too deep they become hard to read. Decision logic can be moved into the generation model as clear flags such as `needsNullCheck` or `supportsBuilder`.

## 6. Loops and Model Traversal

Loops allow templates to generate multiple elements from a collection in the model.

Example:

```text
public class {{ className }} {
{{#each attributes}}
    private {{ targetType }} {{ targetName }};
{{/each}}
}
```

### 6.1. Traversing Attributes

A DSL class may have many attributes. Templates iterate through the list to generate fields, getters, setters, constructor parameters, or schema properties.

### 6.2. Traversing Relationships

Templates can traverse relationships to generate imports, association fields, foreign keys, or navigation methods. Relationships should be resolved and their direction determined before rendering.

### 6.3. Nested Traversal

A model may have packages containing many classes, classes containing many attributes, and attributes having annotations. Templates can use nested loops, but nesting depth should be limited and loop variable names kept clear.

### 6.4. Separators and First/Last Elements

Generating lists often requires commas, trailing commas, or line breaks. Engines may provide `join`, `separator`, or status variables like `isLast`. Built-in mechanisms should be used instead of adding separators with complex conditionals.

Example generating a parameter list:

```text
({{#each parameters as p}}{{p.type}} {{p.name}}{{#unless p.last}}, {{/unless}}{{/each}})
```

### 6.5. Deterministic Traversal Order

If a collection comes from a map or an unordered structure, output may vary across builds. Ordering should be normalized according to a published rule, such as declaration order, name, or dependency order.

### 6.6. Graphs and Dependency Cycles

Not every model is a tree. Classes may reference one another. If the generator must emit in dependency order, it must detect cycles and decide how to handle them: forward declarations, name references, splitting into multiple phases, or reporting an error if cycles are disallowed.

## 7. Includes, Imports, and Template Fragments

Large templates should be decomposed into reusable parts.

### 7.1. Including Templates

A template can include fragments:

```text
{{> common/header}}

public class {{ className }} {
    {{> common/fields}}
}
```

Fragments can contain shared headers, fields, or annotations. Include syntax depends on the engine.

### 7.2. Passing Context to Fragments

A fragment may receive the entire parent context or a specific object. Passing minimal context keeps fragments loosely coupled and easy to test.

For example, `fieldDeclaration` only needs `FieldContext`, not access to the entire project.

### 7.3. Macros and Helpers

Macros can accept parameters and produce template snippets callable multiple times. Helpers are typically data-processing functions, such as `camelCase`, `escapeJavaString`, `toJavaType`, or `formatComment`.

### 7.4. Avoiding Circular Dependencies Between Templates

If template A includes B and B includes A, the engine may recurse infinitely or throw an error. The include graph should be determined and checked for cycles when loading templates.

### 7.5. Directory Organization

An illustrative structure:

```text
templates/
  java/
    class.tpl
    enum.tpl
    interface.tpl
    fragments/
      header.tpl
      imports.tpl
      fields.tpl
      accessors.tpl
  typescript/
    interface.tpl
    client.tpl
  sql/
    schema.tpl
    migration.tpl
```

Organizing by target and role helps developers locate the right templates, constrain includes, and manage versions.

## 8. Context and Data Models for Templates

Templates are only maintainable when the context has a stable structure and meaningful names.

### 8.1. Minimal Context

Example context for a class generator:

```json
{
  "packageName": "com.example.orders",
  "className": "DonHang",
  "visibility": "public",
  "fields": [
    { "name": "id", "type": "OrderId", "nullable": false },
    { "name": "tongTien", "type": "Money", "nullable": false }
  ]
}
```

This is illustrative data. In a real implementation, the context should have a corresponding schema or type.

### 8.2. Separating Source Model and Generation Context

The source model reflects DSL concepts. The generation context reflects the data needed for a specific target. For example, the source model has the domain type `Money`, while the Java context has mapped it to `Money` and added the import `com.example.money.Money`.

Separating these two layers allows changing the target language without distorting the domain model.

### 8.3. Name Normalization

A name in the DSL might be `tong_tien`, while the Java name needs `tongTien` and the SQL name needs `tong_tien`. Helpers or the normalization step must clearly define:

- camelCase for variables and properties.
- PascalCase for classes and types.
- UPPER_SNAKE_CASE for constants if required by the target.
- Rules for handling reserved keywords.
- Rules for preserving or stripping Unicode characters.
- Rules for avoiding collisions after normalization.

Two different DSL names can turn into the same target name. The generator must detect collisions instead of overwriting or producing code that fails to compile.

### 8.4. Target Types

Type mapping should be performed centrally. For example:

| DSL Type | Illustrative Java | Illustrative TypeScript |
|---|---|---|
| `Integer` | `int` or `Integer` | `number` |
| `Decimal` | `BigDecimal` | `number` or decimal type |
| `Boolean` | `boolean` | `boolean` |
| `String` | `String` | `string` |
| `Date` | `LocalDate` | `string` or date abstraction |
| `Money` | `Money` | `Money` |
| `List<T>` | `List<T>` | `T[]` |

The exact mapping depends on the runtime and domain contract. Floating-point types should not be used by default for currency when decimal precision is required.

### 8.5. Immutable Context

If the template engine only reads the context, immutable objects or snapshots should be provided. This prevents a helper from accidentally mutating the model during rendering and making results depend on template execution order.

## 9. Escaping and Safety in Code Generation

Templates often insert user-provided data into output. Without proper context-aware escaping, the output may be syntactically invalid or introduce injection vulnerabilities.

### 9.1. Escaping by Target Language

HTML escaping differs from escaping Java strings, SQL literals, JSON strings, or YAML scalars. There is no single escape function safe for all targets.

For example, a name or description containing double quotes must be escaped if placed inside a Java string:

```text
description = "Người dùng nói: \"Xin chào\""
```

Templates should invoke a specialized helper such as `escapeJavaString` instead of manually replacing quotes with a simple string substitution.

### 9.2. SQL Injection

If the generator produces SQL from user data, identifiers, literals, and parameters must be distinguished. For runtime queries, prefer prepared statements and bind parameters. For DDL that must emit identifiers, validate against dialect rules and quote identifiers properly.

### 9.3. Identifier Injection

A class or column name may contain invalid characters or reserved keywords of the target. The generator needs to validate and normalize identifiers while checking for collisions.

### 9.4. Path Traversal

If a model name is used to construct a file path, values like `../../outside` must not be allowed to arbitrarily determine the write location. The output path must be constructed from a configured root, normalized, and verified to reside within the target directory.

### 9.5. Template Injection

If DSL users are allowed to supply templates, the engine might accidentally expose filesystem, network, or arbitrary code execution to the template. Sandboxing, helper restrictions, timeouts, and data access limits are necessary. Do not pass entire application objects into the context if the template only needs a few fields.

### 9.6. Template Trust and Data Trust

Templates controlled by the development team can still receive untrusted data from the model. Conversely, user-supplied templates must be treated as executable code within the capabilities of the engine. These two risk sources must be handled separately.

## 10. Whitespace and Output Formatting

Code generation templates must control line breaks, indentation, and whitespace so the output is readable and stable.

### 10.1. Whitespace Control

Some engines support trimming whitespace before or after directives. This mechanism can be useful when loops or conditionals produce unnecessary blank lines.

Whitespace should not be trimmed blindly everywhere, as doing so can break literals, multiline strings, or whitespace-sensitive content.

### 10.2. Newline Convention

A consistent line-ending convention should be chosen, such as LF, or follow the project configuration. If the same generator produces CRLF on one machine and LF on another, diffs may show entire files changed even when logical content has not changed.

### 10.3. Encoding

Output must specify an encoding, typically UTF-8. If the DSL supports Vietnamese or Unicode, ensure the template engine, writer, and target compiler handle it consistently.

### 10.4. Post-Generation Formatter

A target-language formatter can be run after rendering, such as a Java formatter or Prettier. Formatters standardize formatting but cannot fix structural or type errors. Source mappings should be preserved if post-format diagnostics need to point back to the template or source model.

### 10.5. Significant Whitespace

In some targets such as YAML, Python, or Makefile, indentation can affect syntax. Templates must express indentation accurately and be tested with the target parser.

## 11. Generating Multiple Files from One Model

One model often produces multiple artifacts. The generator must specify how the model maps to the file set and avoid unintended overwrites.

### 11.1. One Model, Many Files

For example, a service DSL might generate:

```text
generated/
  DonHang.java
  DonHangRepository.java
  DonHangService.java
  DonHangController.java
  DonHangTest.java
```

Each file can be produced from a dedicated template or a template group coordinating multiple fragments.

### 11.2. File Naming Rules

File names can be derived from class, package, or module names. Separators, letter casing, and extensions must be normalized per target. On case-insensitive filesystems, two names differing only in case can collide.

### 11.3. Package Directories

A Java package can map to a path `com/example/orders`. The generator must ensure paths reflect packages and contain no dangerous segments.

### 11.4. Handling Existing Files

The generator needs a clear policy:

- Overwrite files managed by the generator.
- Refuse to overwrite files not owned by the generator.
- Update files only if content has changed.
- Write to a temporary directory and replace atomically.
- Mark generated files so users know not to edit them directly.

User-managed files should not be overwritten without an ownership mechanism and clear policy.

### 11.5. Output Manifest

The generator can produce a manifest recording which files were generated, from which templates, which generator version, and the content checksum. A manifest helps identify stale files no longer generated in a new run.

### 11.6. Deleting Stale Files

If a model removes a class, the corresponding file may no longer be generated. The generator needs to know which files it owns before deleting them. All files in the output directory should not be deleted merely because they did not appear in the current render pass.

## 12. Determinism and Reproducibility

A deterministic generator produces identical output given the same model, templates, configuration, and dependency versions.

### 12.1. Sources of Non-Determinism

Output may vary due to:

- Unstable collection iteration order.
- Current timestamps inserted into headers.
- Machine-dependent absolute paths.
- Different locales or timezones.
- Unrecorded changes in template/helper versions.
- Random values or IDs generated at render time.

### 12.2. Input Normalization

Before rendering, normalize ordering, names, types, units, locale, and environment-dependent values. If a timestamp is required, pass it through generation configuration so it can be fixed during testing.

### 12.3. Stable Output

When content does not change, the generator should emit identical output bytes. This keeps Git diffs clean, caches effective, and builds reproducible.

### 12.4. Idempotence

A code generation operation is idempotent when running it again with the same inputs does not alter state or generated content after the first run. New timestamp comments or random import ordering should not be introduced on every run.

## 13. Template Engines and Selection

Many engines exist. Choice depends on implementation language, template complexity, sandboxing capabilities, performance, and template authors' needs.

| Engine / Technology | General Characteristics | Common Use Cases |
|---|---|---|
| Mustache | Logic-light, simple placeholders and sections | Templates needing high readability and minimal logic |
| Handlebars | Extends Mustache with helpers and blocks | Generating text with conditionals and helpers |
| FreeMarker | Java template engine with rich expressions and directives | Java applications, generating config files or code |
| Velocity | Java template engine with references and directives | Java systems using text templates |
| StringTemplate | Focused on code generation templates, separates logic from formatting | Compilers and code generators |
| Jinja | Popular Python template engine | Python tools, configs, and source code |
| Xtend templates | Templates in the Eclipse/Xtext ecosystem | Xtext/EMF-based DSLs |

### 13.1. Logic-Light Templates

Logic-light engines restrict expressions and control flow inside templates. Complex decisions are made in code or the generation model. This keeps templates focused on output shape and is often easier for non-programmers to read.

### 13.2. Expression-Rich Engines

Engines with conditionals, loops, macros, and helpers are more flexible. They fit well when generating many artifact kinds, but can easily turn templates into a second programming language.

### 13.3. Selection Criteria

Consider:

- Does the engine integrate well with the implementation language?
- Do templates need to be edited by domain experts?
- Does it support target-appropriate escaping?
- Does it offer sandboxing and resource limits?
- Does it support template fragments, includes, and inheritance?
- Can it control whitespace and source locations?
- Do render errors report clear template line numbers?
- Can compiled templates be cached?
- Is the engine version maintained and compatible?

### 13.4. Do Not Let the Engine Dictate Architecture

A template engine is a rendering tool. It does not replace a parser, type checker, or semantic model. Do not choose an engine and put all language logic into templates just because the engine supports complex expressions.

## 14. Example: Generating Java Code from a DSL

Suppose a DSL defines:

```text
package don_hang

class DonHang {
    id: OrderId
    tong_tien: Money
    trang_thai: TrangThaiDonHang
}
```

Normalized generation model:

```json
{
  "packageName": "com.example.order",
  "className": "DonHang",
  "imports": [
    "com.example.types.OrderId",
    "com.example.money.Money",
    "com.example.order.TrangThaiDonHang"
  ],
  "fields": [
    { "type": "OrderId", "name": "id" },
    { "type": "Money", "name": "tongTien" },
    { "type": "TrangThaiDonHang", "name": "trangThai" }
  ]
}
```

Illustrative template:

```text
package {{ packageName }};

{{#each imports}}
import {{ this }};
{{/each}}

public class {{ className }} {
{{#each fields}}
    private {{ type }} {{ name }};
{{/each}}
}
```

Output:

```java
package com.example.order;

import com.example.types.OrderId;
import com.example.money.Money;
import com.example.order.TrangThaiDonHang;

public class DonHang {
    private OrderId id;
    private Money tongTien;
    private TrangThaiDonHang trangThai;
}
```

This example illustrates binding and iteration. A real-world generator must handle duplicate imports, same-package imports, constructors, visibility, nullability, annotations, and target naming conventions.

### 14.1. Splitting Templates by Responsibility

Instead of creating one very long template, it can be split into `classHeader`, `imports`, `fieldDeclarations`, `constructors`, and `accessors`. The main template only orchestrates the fragments.

### 14.2. Do Not Build Imports Directly from Unchecked Strings

Type and package names must come from validated type mappings. If a template concatenates an arbitrary string into an import line, the output may be syntactically invalid or contain unwanted content.

## 15. Example: Generating SQL and Configuration

Templates do not only generate programming code. They can also generate schemas, migrations, or configuration files.

### 15.1. Generating DDL

A model:

```text
entity DonHang {
    id: UUID primary
    tong_tien: Decimal(18, 2) required
    trang_thai: String(30) required
}
```

Conceptual SQL template:

```text
CREATE TABLE {{ tableName }} (
{{#each columns}}
    {{ quoteIdentifier(name) }} {{ sqlType }}{{ constraints }}{{#unless last}},{{/unless}}
{{/each}}
);
```

Illustrative output:

```sql
CREATE TABLE don_hang (
    id UUID PRIMARY KEY,
    tong_tien DECIMAL(18, 2) NOT NULL,
    trang_thai VARCHAR(30) NOT NULL
);
```

`quoteIdentifier` and `sqlType` must be dialect-dependent. SQL Server, PostgreSQL, and MySQL have different identifier and data type rules.

### 15.2. Generating YAML

YAML templates can generate manifests or deployment configs. Because YAML is sensitive to indentation and scalar types, a safe serializer should be used for complex data instead of manual string concatenation everywhere.

### 15.3. Generating JSON

JSON requires precise string and control-character escaping. If the output is pure JSON, a serializer is usually safer and easier to maintain than a text template manually assembling braces.

### 15.4. Generating OpenAPI

An endpoint DSL can generate OpenAPI schemas, paths, operations, request bodies, and responses. Templates should receive a model with resolved types and references rather than guessing schemas from field names.

## 16. Template Inheritance and Extending the Generator

Some engines support template inheritance or fragment overrides. This is useful when a generator has default templates but a project needs to customize part of the output.

### 16.1. Base Templates

A base template defines common structure, such as header, package, imports, and content regions. Child templates can override specific blocks.

### 16.2. Controlled Overrides

Allowing projects to replace templates enables customization, but risks diverging output from the default generator. Stable extension APIs and versioning should be defined for overridable blocks.

### 16.3. Generator Plugins

A plugin can register new targets, template groups, or additional helpers. Plugins must declare version compatibility, context access permissions, and allowed output files.

### 16.4. Template Customization and Forking

Copying entire default templates to edit can create maintenance burdens on version upgrades. Prefer overriding small extension points if the generator provides them. If forking is unavoidable, document the origin and how to sync changes.

### 16.5. Do Not Let Customization Break the Contract

A customized template must still produce output conforming to the target contract. The generator can validate schemas, compile, or verify artifacts after rendering to detect incompatible customizations.

## 17. Errors During Template Rendering

Rendering errors differ from DSL syntax errors. They can stem from malformed templates, missing context, failing helpers, or unwritable outputs.

### 17.1. Template Syntax Errors

A template may miss a closing block tag, misuse include syntax, or have an invalid expression. The engine usually reports errors when loading or compiling the template.

### 17.2. Missing Variables

A template references `classNmae` instead of `className`. If the engine returns an empty string, output can be wrong without a clear error. For critical placeholders, enable strict mode to report undefined variables.

### 17.3. Helper Failures

Type conversion or escaping helpers may fail on invalid values. Errors should state the helper name and its location in the template.

### 17.4. Include Not Found

A sub-template may be missing or the include path wrong. The engine needs to report the template name and the calling include site.

### 17.5. Output Failures

Rendering may succeed, yet file writing fails due to permissions, paths, disk space, or file locks. Render errors should be distinguished from filesystem errors.

### 17.6. Error Context

A useful render error should include template name, template line/column, related variable or helper name, model being processed, and target. Do not expose only raw internal stack traces to DSL users.

## 18. Error Control and Validation Before Generation

Templates should not be the first place every model problem is discovered. Many conditions should be checked before rendering.

### 18.1. Validating the Generation Model

Before invoking the engine, check required fields, file names, packages, target types, and relationships. If data is missing, emit a diagnostic originating from the model rather than letting a template fail at an arbitrary placeholder.

### 18.2. Distinguishing Semantic Errors from Template Errors

If the model references a non-existent type, that is a semantic error. If a template calls a non-existent helper, that is a template error. Error codes and remediation paths differ.

### 18.3. Strict Mode

In strict mode, missing placeholders, broken includes, or invalid conversions should fail rendering. Permissive mode can be helpful for previews or editors, but should not silently produce incomplete production artifacts.

### 18.4. Transactional Rendering

For multiple files, render everything into a temporary area first. If one template fails, incomplete file sets are not published. Once all outputs are validated, the writer replaces target files according to safety policies.

### 18.5. Do Not Execute Unverified Code

If the output is a script or impactful configuration, a review/validation step is needed before applying it. Successful rendering only proves the template generated text, not that the target actions are safe or correct.

## 19. Source Mapping and Tracing Generated Code

When target code produces compilation errors, users often need to know which DSL declaration or template caused the error.

### 19.1. Source Maps

A source map maps positions in the output back to source positions, templates, or model elements. It can store source file, source span, template name, and node ID.

### 19.2. Source Marker Comments

A simple approach is inserting comments:

```java
// Generated from DSL element: DonHang.tongTien
private Money tongTien;
```

Comments aid traceability but increase output size and may not suit every target. Separate source maps are more flexible when clean output is needed.

### 19.3. Reverse Diagnostics

If the target compiler reports an error at line 42 of a generated file, the generator can use the mapping to point back to the template fragment or DSL property that produced that line. This is especially helpful when users are discouraged from editing generated files directly.

### 19.4. Mapping After Formatting

A formatter may alter line numbers and positions. If reverse diagnostics are needed post-formatting, update the source map or use a formatter that supports mapping. Otherwise, messages should state the location in the generated file and guide users to the related template/model.

## 20. Testing Templates and Generators

Templates are part of the code generation program and should be tested with representative inputs and expected outputs.

### 20.1. Unit Tests for Fragments

Test individual fragments with minimal contexts. For instance, a field fragment must produce the right type, name, visibility, and annotations.

### 20.2. Golden File Tests

Golden tests render a sample model and compare the output against stored reference files. When output changes, diffs show reviewers exactly what changed.

### 20.3. Boundary Testing

Include empty models, single attributes, many attributes, Unicode names, name collisions after normalization, null values, empty lists, and nested relationships.

### 20.4. Target Compiler/Parser Testing

Java output should be compiled; JSON/YAML should be parsed; SQL should be checked against the dialect or run against an appropriate test schema. Testing string rendering alone does not catch all target syntax errors.

### 20.5. Security Testing

Test data containing quotes, control characters, separators, names with path segments, and potential injection payloads. Verify target-specific escaping and validation.

### 20.6. Determinism Testing

Render the same context multiple times and compare output bytes. If collection order or timestamps alter output, determine whether that is intended behavior or a bug.

### 20.7. Compatibility Testing

When changing engines or templates, test legacy outputs, plugins, and template overrides. Fixtures can be stored by target version to catch unintended changes.

### 20.8. Performance Testing

With large models, measure render time, file count, output size, and memory usage. Deeply nested templates or helpers making repeated queries can incur high overhead.

## 21. Template Versioning

Templates determine output shape, so template changes can alter artifact APIs, schemas, or behavior.

### 21.1. Generator Versions

Record the generator or template bundle version in the manifest. This helps identify which rules produced the output.

### 21.2. Compatible Changes

Renaming target fields, changing packages, changing data types, or altering JSON structures can break consumers. Classify breaking and non-breaking changes.

### 21.3. Template Migrations

For major changes, provide migration guides, compatibility templates, or model migration tools. Do not expect users to guess why the new output differs.

### 21.4. Pinning Dependency Versions

If templates depend on external helpers or libraries, pin their versions. A helper changing behavior can alter output even when templates remain unchanged.

### 21.5. Template Provenance

Manifests can record template name, version, checksum, target language, and configuration. Provenance supports auditing, debugging, and reproducing outputs.

## 22. Workflow for Building Code Generation Templates

A workflow can be implemented through the following steps:

1. **Define outputs:** Choose target languages, formats, runtimes, and artifacts to generate.
2. **Define the model contract:** List data, types, relationships, and metadata needed by templates.
3. **Design the generation model:** Normalize names, target types, imports, ordering, and paths.
4. **Select a template engine:** Consider syntax, helpers, sandboxing, integration, and maintainability.
5. **Create small templates:** Start with files or fragments having clear responsibilities.
6. **Define helpers:** Centralize type mapping, escaping, naming, and formatting.
7. **Validate the context:** Check required data before rendering.
8. **Render to a staging area:** Produce output without overwriting target files yet.
9. **Verify output:** Parse, compile, or validate according to the target.
10. **Write files safely:** Apply overwrite policies, manifests, and cleanup.
11. **Test and document:** Store fixtures, golden outputs, and document extension points.
12. **Manage versions:** Record template changes and compatibility.

This workflow can iterate as targets or the DSL model expand.

## 23. Common Pitfalls

### 23.1. Putting Too Much Business Logic into Templates

Templates should describe output shape. Decisions about types, permissions, relationships, and domain rules should be handled in semantic analysis or the generation model.

### 23.2. Accessing Raw AST Everywhere

If every template traverses the AST and maps types independently, logic duplicates and drifts out of sync. Required data should be normalized before rendering.

### 23.3. Not Checking for Missing Placeholders

Undefined variables may become empty strings and produce invalid code. Enable strict mode or validate the context.

### 23.4. Using One Escape Function for All Targets

Escaping for Java, SQL, JSON, YAML, and HTML follows different rules. Context-specific helpers are required.

### 23.5. Generating Names and Paths Directly from Data

Names can contain keywords, invalid characters, or path traversal sequences. Normalize, validate, and check for collisions.

### 23.6. Unstable Output Ordering

Unordered collections can cause files to change on every build. Consistent sorting rules are required.

### 23.7. Writing Partial Files When Rendering Fails

If one file is written before another template fails, the output directory can be left in a half-old, half-new state. Render and validate into a staging area before publishing.

### 23.8. Editing Generated Files Directly

The next generation pass may overwrite manual edits. Use extension points, template overrides, or user-managed code regions.

### 23.9. Not Checking with the Target Compiler or Parser

Successful template rendering does not mean valid target code. Verify with the appropriate target tooling in the generator's test pipeline.

### 23.10. Not Versioning Templates

Template changes can cause major output shifts. Record versions and describe impact so users can reproduce and migrate.

## 24. Key Terms

| Term | Meaning |
|---|---|
| Code Generation | Process of transforming a model or DSL program into another output |
| Template | Text pattern containing fixed and dynamic parts |
| Template Engine | Component that evaluates templates with a context to produce output |
| Placeholder | Slot receiving a value from the context |
| Context | Data provided to a template |
| Helper | Utility function for data processing or formatting inside templates |
| Fragment / Partial | Small reusable template snippet |
| Template Group | Group of templates coordinating to produce multiple artifacts |
| Generation Model | Normalized intermediate model for a target |
| Target Language | Output language or format |
| Escaping | Transforming characters according to target context rules |
| Strict Mode | Mode reporting errors when placeholders or required data do not exist |
| Golden File Test | Testing by comparing output against a reference file |
| Deterministic Generation | Same inputs and configuration produce the same output |
| Idempotence | Re-running the same operation does not alter an already stabilized result |
| Source Map | Mapping from output positions back to source, template, or model |
| Template Provenance | Origin and version information of the template that produced the output |
| Code Action | Fix or refactoring action proposed by tooling |

Code generation templates serve as the bridge between DSL models and artifacts usable by compilers, runtimes, or other systems. Templates define output shape; the context supplies resolved data; the engine handles placeholders, conditionals, and loops; the writer manages files and provenance. When domain logic is normalized before rendering, escaping matches the target, and output is stable and testable, templates become a maintainable part of the DSL toolchain rather than an unruly set of text strings.
