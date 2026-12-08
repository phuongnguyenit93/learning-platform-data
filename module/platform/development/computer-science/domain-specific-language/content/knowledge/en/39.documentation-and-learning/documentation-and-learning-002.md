# Reference Documentation

**Reference documentation** is the part of documentation that accurately describes the components, syntax, rules, and behavior that users can look up when working with a system. For a Domain-Specific Language (DSL), reference documentation helps authors know which constructs exist, how to write valid code, which data types are supported, the meaning of each property, applicable constraints, and the results produced by the runtime.

Reference documentation is typically used when readers already know what they want to do and need to determine how to use a specific component. For example, an author who wants to declare an endpoint can look up the endpoint block reference to find valid fields, types, defaults, required conditions, and examples.

A DSL may include a reference section such as:

~~~text
endpoint "catalog" {
    scheme = "https"
    hostname = "catalog.example.com"
    port = 443
    basePath = "/api/v2"
}
~~~

Reference documentation for the endpoint construct needs to explain its purpose, allowed declaration locations, syntax and child structure, valid properties, data types and default values, validation rules, relationships with other constructs, and valid examples as well as common errors.

Good reference documentation must be accurate, easy to look up, consistent with the DSL version in use, and specific enough that readers do not have to guess semantics.

## 1. Role of Reference Documentation

A DSL typically has many components: keywords, blocks, expressions, types, functions, operators, annotations, modules, and configuration options. Users need a structured source of truth to look up each component.

Reference documentation serves the following purposes:

- Identify valid syntax.
- Look up property names, types, and meanings.
- Know default values and required conditions.
- Understand the scope and context where a construct is allowed to appear.
- Understand semantics when executed by the runtime.
- Know limits, constraints, and errors that may arise.
- Look up available APIs, functions, operators, and types.
- Check compatibility across versions.
- Support IDEs, code completion, and diagnostics.
- Serve as a basis for code review and DSL maintenance.

### 1.1. Reference vs. Learning Guides

References and tutorials serve different purposes.

| Documentation Type | Primary Question | Presentation Style |
|---|---|---|
| Tutorial | Where do I start? | Step-by-step guidance |
| How-to guide | How do I accomplish a task? | Problem-solving procedure |
| Explanation | Why was the system designed this way? | Concepts and rationale |
| Reference | How exactly does this construct work? | Structured definitions |

For example, a tutorial might guide creating a first API. A reference describes every field of the api block, the type of each field, defaults, and validation.

### 1.2. Reference vs. Specification

A specification defines the formal contract of a language or system. Reference documentation explains that contract for user lookup.

If the reference differs from the specification, it must be clear which source is authoritative. For a DSL with a compiler, the grammar and semantic rules should be the authoritative source; documentation generated from metadata can reduce drift.

### 1.3. A Reference Is Not a List of Names

Merely listing keywords without explaining types, context, and semantics is insufficient. Users need to know where a construct can be used, what effect it has, and what conditions make it valid.

## 2. Content Groups in a DSL Reference

A reference documentation set typically consists of multiple groups.

~~~text
DSL Reference
├── Language overview
├── Grammar and syntax
├── Statements and blocks
├── Expressions and operators
├── Types and literals
├── Built-in functions
├── Standard library
├── Modules and imports
├── Annotations and metadata
├── Configuration options
├── Runtime semantics
├── Host APIs and extensions
├── Diagnostics and errors
└── Version compatibility
~~~

Not every DSL needs all of these groups. The structure should reflect the actual model of the language.

### 2.1. Language Overview

The overview explains the scope of the DSL, file extensions, how parsing, compilation, or execution works, and foundational concepts.

### 2.2. Grammar

The grammar describes syntactic structure: tokens, expressions, statements, blocks, and nesting rules.

### 2.3. Construct Reference

Each construct has a dedicated page or section describing syntax, fields, semantics, and examples.

### 2.4. Type and Literal Reference

Describes primitive types, collection types, domain types, literal syntax, conversions, and compatibility.

### 2.5. Functions and Standard Library

Covers signatures, parameters, return types, side effects, exceptions, and examples.

### 2.6. Runtime Reference

Explains evaluation order, scope, lifecycle, error handling, concurrency, and resource behavior.

### 2.7. Host Integration Reference

Describes the APIs or bindings that the DSL uses from the host application.

## 3. Describing a Construct

Each construct should follow a consistent structure so readers can quickly locate information.

A reference entry for a service block might use the layout:

1. Name and purpose.
2. Syntax.
3. Valid context.
4. Fields and nested blocks.
5. Types and defaults.
6. Semantics.
7. Validation constraints.
8. Interaction with other constructs.
9. Examples.
10. Version and compatibility.

### 3.1. Construct Name

The name must match the DSL exactly. If keywords are case-sensitive, the documentation must preserve the exact casing.

### 3.2. Purpose

Briefly describe what the construct is used for. Clearly state its effect on the program.

### 3.3. Syntax Summary

~~~text
service <name> {
    endpoint = <Endpoint>
    timeout = <Duration>
    enabled = <Boolean>
}
~~~

The syntax summary should show required fields, optional fields, nested blocks, and expression positions.

### 3.4. Context

A construct may only be allowed at top-level, inside a module, inside another block, or during a specific phase. The reference must state valid contexts explicitly.

### 3.5. Semantics

Explain what the runtime does when the construct is used. Distinguish syntactic acceptance from execution behavior.

### 3.6. Constraints

Describe limits such as port ranges, timeout ranges, uniqueness, cardinality, or dependencies on other fields.

### 3.7. Examples

Examples should be short, complete, and demonstrate one or a few rules being looked up. If multiple variants are needed, separate them into titled examples.

## 4. Syntax and Grammar Reference

Grammar is the foundation of language reference documentation.

### 4.1. EBNF and PEG

EBNF, PEG, or a custom notation may be used to describe grammar. Explain the notation once and use it consistently.

Illustrative EBNF example:

~~~text
ServiceDecl  = "service", Identifier, "{", ServiceBody, "}" ;
ServiceBody  = { ServiceMember } ;
ServiceMember = EndpointDecl | TimeoutDecl | EnabledDecl ;
EndpointDecl = "endpoint", "=", StringLiteral ;
TimeoutDecl  = "timeout", "=", DurationLiteral ;
EnabledDecl  = "enabled", "=", BooleanLiteral ;
~~~

This is only an illustrative grammar. The actual grammar must reflect the implemented parser.

### 4.2. Terminals and Non-Terminals

A terminal is a concrete token such as a keyword, brace, or literal. A non-terminal is a structure defined in terms of other components.

### 4.3. Optionality and Repetition

The notation should indicate which parts are optional, which repeat, and any repetition bounds. For example, a collection might allow zero-or-more or one-or-more items.

### 4.4. Precedence and Associativity

The grammar or operator reference must describe precedence and associativity so readers understand how expressions are parsed.

~~~text
a + b * c
~~~

If multiplication has higher precedence than addition, the expression is interpreted as a plus the result of b multiplied by c.

### 4.5. Whitespace and Comments

Documentation must clarify whether newlines, indentation, whitespace, and comments affect syntax. If indentation is insignificant, examples should not imply that indentation is mandatory.

### 4.6. Reserved Keywords

List keywords that cannot be used as identifiers, or state escaping rules if supported by the DSL.

### 4.7. Grammar Version

Grammar can change across versions. Include the version or link to the grammar matching the compiler release.

## 5. Field Reference

Field reference is a critical part of configuration DSLs.

A field table typically contains:

| Column | Content |
|---|---|
| Field | Property name |
| Type | Data type |
| Required | Whether it is mandatory |
| Default | Default value |
| Description | Meaning |
| Constraints | Limits or conditions |
| Since | Version when support began |
| Deprecated | Version marked deprecated if applicable |

### 5.1. Required Fields

A required field must appear for the construct to be valid. If a field is only required when another field is enabled, document that condition.

Example:

~~~text
tls.enabled = true
~~~

When TLS is enabled, a certificate reference may become mandatory in server-side configuration.

### 5.2. Optional Fields

An optional field may be omitted. The reference must explain the behavior when omitted.

### 5.3. Default Values

Defaults must be stated accurately and distinguish between:

- Defaults specified by the language specification.
- Defaults supplied by the compiler.
- Environment-dependent defaults.
- Defaults resolved at runtime.

Do not describe a value as a default if it actually comes from an environment variable or host application.

### 5.4. Nullable Fields

Nullable means a field can accept null. Optional means a field can be omitted. These two concepts are not the same and must be documented separately.

### 5.5. Field Aliases

If the DSL supports aliases or legacy names, state which aliases are accepted and the precedence rule when multiple names appear together.

### 5.6. Unknown Fields

The reference should clarify how the compiler handles unknown fields: error, warning, ignore, or pass to an extension. For safe configuration, fail-fast behavior usually helps catch typos.

## 6. Type Reference

The type reference describes the kinds of values supported by the DSL and how types interact.

### 6.1. Primitive Types

Common types:

- Boolean.
- Integer.
- Decimal or floating-point.
- String.
- Character if supported by the language.
- Null or Unit/Void.

### 6.2. Collection Types

Arrays, lists, sets, and maps may have different semantics regarding ordering, duplicates, and mutability.

### 6.3. Domain Types

A specialized DSL may define types such as Money, Duration, Endpoint, Path, Date, Timestamp, ResourceId, or RiskLevel.

### 6.4. Generic Types

If the DSL supports generics, the reference must explain type parameters, constraints, and type inference.

### 6.5. Union and Optional Types

A type may allow multiple variants or represent a value that can be absent. State how pattern matching or nullability checks work.

### 6.6. Type Conversion

Describe implicit and explicit conversions, overload resolution precedence, and cases where conversion fails.

### 6.7. Equality and Ordering

The reference must explain comparisons by type. For example, equality for strings, dates, and domain objects may have different semantics.

### 6.8. Serialization

If a type can be persisted or transmitted through a host API, describe its serialized representation, timezone, precision, and format.

## 7. Literal Reference

A literal is a way of writing a value directly in DSL source.

### 7.1. String Literals

~~~text
name = "catalog"
~~~

The reference must describe quote styles, escape sequences, multiline strings, and encoding.

### 7.2. Numeric Literals

~~~text
retryCount = 3
ratio = 0.75
~~~

State range, precision, exponent notation, and overflow handling.

### 7.3. Boolean and Null

~~~text
enabled = true
fallback = null
~~~

Specify casing and valid contexts for literals.

### 7.4. Duration Literals

~~~text
timeout = 250ms
interval = 5s
~~~

List supported units, rounding behavior, and value limits.

### 7.5. Date and Time Literals

Describe format, timezone, calendar system, and how invalid values or daylight saving time are handled.

### 7.6. Path and Endpoint Literals

If the DSL has specialized types, explain path normalization, URL encoding, and relative path resolution.

## 8. Operator Reference

The operator reference explains operations that can be used in expressions.

### 8.1. Arithmetic Operators

| Operator | Meaning |
|---|---|
| + | Addition or string concatenation depending on type |
| - | Subtraction |
| * | Multiplication |
| / | Division |
| % | Modulo if supported |

### 8.2. Comparison Operators

~~~text
==  !=  <  <=  >  >=
~~~

Describe type compatibility and how null or incomparable values are handled.

### 8.3. Logical Operators

~~~text
and
or
not
~~~

State short-circuit semantics, precedence, and evaluation order.

### 8.4. Membership Operators

~~~text
country in allowedCountries
~~~

Explain the collection type, equality semantics, and complexity if dependent on the data structure.

### 8.5. Null-Coalescing and Optional Access

If supported by the DSL, explain fallback behavior or safe access on potentially null fields.

### 8.6. Precedence Table

The reference should include a precedence table from highest to lowest and state associativity. This avoids readers guessing evaluation order.

## 9. Function and Built-in API Reference

Each function should have a clear signature and semantics.

Example:

~~~text
parseDate(value: String, format: String = "ISO") -> Date
~~~

Information to document:

- Function name.
- Signature.
- Parameters and types.
- Required/optional parameters.
- Default arguments.
- Return type.
- Side effects.
- Exceptions or error results.
- Thread safety if relevant.
- Version introduced and deprecation.
- Example.

### 9.1. Overloads

If a function name has multiple overloads, explain how the compiler selects an overload and handles ambiguity.

### 9.2. Named Arguments

If a function supports named arguments, state casing rules, ordering, and how they combine with positional arguments.

### 9.3. Variadic Parameters

Describe functions accepting a variable number of arguments and how types are inferred.

### 9.4. Side Effects

A function may be pure or have side effects. The reference should explicitly note whether the function reads state, writes data, makes network calls, creates files, or mutates the environment.

### 9.5. Error Behavior

State whether the function throws an exception, returns an error value, returns null, or produces a diagnostic. Users need to know how errors propagate to callers.

### 9.6. Complexity Notes

Where helpful, note complexity or important performance characteristics. For example, lookup in a set differs from scanning a list. Do not make absolute performance guarantees unless the implementation ensures them.

## 10. Standard Library Reference

The standard library is the collection of modules, functions, types, and constants available to all or most DSL programs.

### 10.1. Module Organization

~~~text
std
├── collections
├── strings
├── math
├── dates
├── json
├── http
├── files
├── logging
└── security
~~~

### 10.2. Collection Functions

Describe map, filter, reduce, sort, groupBy, distinct, and other collection operations.

### 10.3. String Functions

Describe trim, split, join, replace, match, format, and Unicode rules.

### 10.4. Date/Time Functions

Explain timezones, instants, local date/time, parsing, and formatting.

### 10.5. JSON and Serialization

Describe parsing, serialization, schema validation, and representation of null, numbers, and objects.

### 10.6. I/O Library

If file or network APIs exist, state required permissions, blocking/asynchronous behavior, timeouts, and error semantics.

### 10.7. Security-Sensitive APIs

APIs involving credentials, cryptography, or access control must document trust assumptions and usage limits.

## 11. Modules, Imports, and Namespaces

The reference needs to explain how DSL programs are organized into modules and how components from other modules are used.

### 11.1. Import Syntax

~~~text
import std.collections
import com.example.catalog as catalog
~~~

### 11.2. Namespaces

Namespaces avoid name collisions across modules or libraries. State name resolution and alias rules.

### 11.3. Visibility

A symbol may be public, module-private, or internal. The reference must specify access scope.

### 11.4. Version Constraints

Package imports may pin a version or use a version range. Explain dependency resolution and lockfile behavior.

### 11.5. Cyclic Imports

State whether the DSL allows circular imports and how the compiler handles them.

### 11.6. Module Initialization

If a module has initialization side effects, describe when it runs, in what order, and whether it runs once or per import.

## 12. Annotation and Metadata Reference

Annotations or metadata blocks attach additional information to a construct without necessarily changing its core syntactic structure.

Example:

~~~text
@deprecated(since = "2.3", replacement = "newRoute")
route "/legacy" {
    handler = legacyHandler
}
~~~

### 12.1. Targets

Annotations may apply to declarations, fields, functions, parameters, or modules. The reference must list valid targets.

### 12.2. Parameters

Describe the name, type, required condition, and default of each annotation parameter.

### 12.3. Retention

Metadata may exist in source, compiled artifacts, or runtime. Clearly state the phases in which the annotation remains effective.

### 12.4. Repeatability

State whether an annotation may appear multiple times on the same construct.

### 12.5. Custom Annotations

If extensions are allowed to register new annotations, describe namespaces, validation, and how to avoid conflicts.

## 13. Runtime Semantics Reference

Syntax only shows how a program is written. Semantics explains how the program is interpreted and executed.

### 13.1. Evaluation Order

Describe the evaluation order of operands, arguments, blocks, and expressions. If the order is not guaranteed, state this explicitly so authors do not rely on a specific implementation.

### 13.2. Scope

Explain lexical scope, block scope, module scope, and variable shadowing.

### 13.3. State

Describe mutable state, immutable bindings, state persistence, and lifetime.

### 13.4. Error Propagation

Explain exceptions, error values, try/catch or failure branches, and how errors cross function boundaries.

### 13.5. Transaction Semantics

If the DSL supports transactions, state begin/commit/rollback, isolation levels, nested transactions, and behavior on error.

### 13.6. Concurrency

Describe tasks, threads, async, shared state, cancellation, and ordering guarantees.

### 13.7. Resource Lifetime

State when connections, streams, files, transactions, or execution contexts are opened and closed.

### 13.8. Determinism

If the runtime has randomness, clocks, environment access, or external calls, state the conditions required for reproducible results.

## 14. Configuration Reference

A configuration DSL may have many options affecting the compiler, runtime, or deployment.

### 14.1. Configuration Keys

Each key must describe its type, default, required status, scope, and source precedence.

### 14.2. Configuration Scope

Options may be at global, project, module, task, environment, or request scope. State scope and inheritance.

### 14.3. Precedence

If values come from multiple sources, the reference must document the precedence order.

~~~text
Default
  < Project config
  < Environment profile
  < Runtime override
~~~

The actual order must match the implementation.

### 14.4. Environment Variables

State variable names, format, type conversion, and behavior when missing or invalid.

### 14.5. Secret References

Explain how references are declared, required permissions, rotation, and redaction. Do not include real secrets in examples.

### 14.6. Deprecated Options

Record the deprecated version, replacement, and planned removal timeline if announced.

## 15. Error and Diagnostics Reference

An error reference helps users understand root causes and how to resolve them.

An error entry should include:

- Error code.
- Message or message pattern.
- Phase where it occurs.
- Triggering condition.
- Source location if available.
- Resolution steps.
- Whether it is retryable.

Example:

~~~text
DSL-E1024: Unknown property 'timeOut'

Cause:
The property is not declared by the endpoint block.

Resolution:
Use the documented property 'timeout'.
~~~

### 15.1. Parse Errors

Syntax errors such as missing braces, invalid tokens, or incomplete expressions.

### 15.2. Type Errors

Errors caused by type-incompatible values or unresolvable overloads.

### 15.3. Semantic Errors

Errors caused by constructs used in invalid contexts, duplicate identifiers, or constraint violations.

### 15.4. Runtime Errors

Errors occurring during execution such as timeouts, missing resources, or host API failures.

### 15.5. Warnings

Warnings report risky behavior, deprecated APIs, or suspicious configuration, though they do not necessarily block compilation.

### 15.6. Diagnostic Stability

If error codes are used in IDEs or automation, manage stability and compatibility across versions.

## 16. Structured Reference Example

Example documentation entry for the endpoint construct:

### endpoint

**Purpose:** Declares the connection address to a service.

**Context:** Can appear inside a client or connector block.

**Syntax:**

~~~text
endpoint <name> {
    scheme = <String>
    hostname = <String>
    port = <Integer>
    basePath = <String>
}
~~~

**Fields:**

| Field | Type | Required | Default | Description |
|---|---|---|---|---|
| scheme | String | Yes | — | Protocol scheme |
| hostname | String | Yes | — | DNS name or host literal |
| port | Integer | No | Based on scheme | Connection port |
| basePath | String | No | / | Resource path prefix |

**Constraints:**

- Scheme must belong to the supported protocol set.
- Port must be within the valid range.
- Hostname must not contain user credentials.
- basePath must be a valid path.

**Example:**

~~~text
endpoint "catalog" {
    scheme = "https"
    hostname = "catalog.example.com"
    port = 443
    basePath = "/api/v2"
}
~~~

**Runtime behavior:** The runtime resolves the endpoint into a client target. DNS lookup and connection follow the client's connection policy.

This is an illustrative example of presentation layout, not mandatory syntax for all DSLs.

## 17. Versioning Reference Documentation

DSLs change over time. Reference documentation must let readers know which content applies to which compiler or runtime version.

### 17.1. Version Selector

A documentation website can provide a version selector:

~~~text
Documentation
  ├── Current
  ├── 2.4
  ├── 2.3
  └── 2.2
~~~

### 17.2. Since

Record the first version supporting a construct or field.

### 17.3. Deprecated

Record the version marked deprecated, rationale, replacement, and migration path.

### 17.4. Removed

Record the version removed and migration guidance for users still using the old construct.

### 17.5. Compatibility Matrix

A table can specify compatible compiler, runtime, plugin, and module versions.

### 17.6. Language Version

The compiler version and language version may differ. If users can choose the language version, the reference must clearly state which features belong to which language version.

## 18. Deprecation and Migration Reference

Deprecation signals that an API or syntax still works but should not appear in new code.

### 18.1. Deprecation Notice

A good notice includes:

- Name of the old construct.
- Version when deprecation began.
- Reason.
- Replacement construct.
- Before/after example.
- Planned removal version if determined.

### 18.2. Migration Example

~~~text
Old:
endpointUrl = "https://catalog.example.com/api"

New:
endpoint {
    scheme = "https"
    hostname = "catalog.example.com"
    basePath = "/api"
}
~~~

### 18.3. Automated Migration

If a migration tool exists, the reference must document applicability conditions, automated changes, and cases requiring manual edits.

### 18.4. Compatibility Mode

The compiler may provide a compatibility mode to continue reading legacy syntax during transition. State the scope and timeline of this mode.

## 19. Cross-References and Navigation

Reference documentation contains many interconnected concepts. Good navigation helps readers move from a construct to related types, functions, and semantics.

### 19.1. Conceptual Links

From the timeout field, link to the Duration type and timeout policy.

### 19.2. See Also

Each entry may have a See also section pointing to related constructs, but should only link when genuinely useful.

### 19.3. Breadcrumbs

Breadcrumbs show the position in the documentation hierarchy, for example Language Reference / Networking / Endpoint.

### 19.4. Search

Search should index keywords, aliases, error codes, types, and field names. Search should not rely solely on page titles.

### 19.5. Stable URLs

Reference URLs should remain stable across edits. If a slug changes, add redirects or mappings so old links do not break.

### 19.6. Anchors

Heading and field anchors allow linking directly to a small section of a page. Anchors should be stable and predictable.

## 20. Auto-Generated Reference Documentation

Part of a reference can be generated from source metadata or compiler schemas.

### 20.1. Source of Truth

Metadata can be stored in annotations, schema definitions, or declarative registries:

~~~text
@reference(
    description = "Maximum time to wait for a response",
    since = "2.1",
    default = "5s"
)
property timeout: Duration
~~~

The generator reads metadata to produce field, type, and version tables.

### 20.2. Generated Grammar

If the parser has a machine-readable grammar, syntax reference can be generated from the grammar to reduce drift.

### 20.3. API Documentation Generator

Function signatures, parameter types, and return types can be extracted from symbol metadata or API descriptors.

### 20.4. Generated Reference Is Not Enough

Metadata can describe fields but cannot explain rationale, complex semantics, or real-world examples. Combine authored editorial content with auto-generated sections.

### 20.5. Reviewing Generated Output

Generated documentation still needs checks for links, formatting, version mapping, and readability. A buggy generator can replicate errors across the entire documentation set.

## 21. Documentation as Code

Documentation as code is the practice of managing documentation in the same version control and review workflow as source code.

### 21.1. Source Control

Reference source is committed in the same repository or a documentation repository. Changes to semantics and reference updates can be reviewed in the same pull request.

### 21.2. Review

Reviewers verify syntax, semantics, examples, and compatibility. Someone who understands the compiler/runtime should confirm behavior descriptions.

### 21.3. Building Documentation

A pipeline can render Markdown, check links, validate code samples, and build the site.

### 21.4. Preview

Pull requests can generate previews so reviewers can inspect layout, navigation, and code formatting before publishing.

### 21.5. Release Synchronization

Reference versions should be released alongside the corresponding language/compiler release. Avoid updating current docs before the feature exists in a release.

## 22. Code Examples in References

Code examples are an essential part of a reference because they show syntax in a concrete context.

### 22.1. Minimal Examples

Small examples help readers focus on the construct being looked up.

### 22.2. Complete Examples

Some constructs require full context to understand. In those cases, provide a complete example while still keeping scope bounded.

### 22.3. Expected Output

When runtime output is meaningful, show the corresponding output or result.

~~~text
Input:
calculateTax(100, 0.1)

Output:
10
~~~

### 22.4. Runnable Examples

Examples should be executed automatically when possible. A compiling example does not prove semantics are fully described, but it catches outdated syntax.

### 22.5. Negative Examples

Invalid examples can be shown alongside expected diagnostics to clarify constraints.

### 22.6. Placeholders

Placeholder values should be clearly marked and must not mislead readers into thinking they are real credentials or endpoints.

### 22.7. Example Versions

Examples must match the reference version. If syntax only exists from a newer version onward, attach a version note.

## 23. Accessibility and Readability

References are often long and consulted during coding. A scannable structure reduces lookup time.

### 23.1. Headings

Use descriptive headings for specific topics rather than generic titles like Miscellaneous for unrelated concepts.

### 23.2. Tables

Tables work well for fields, types, defaults, and compatibility. Long explanations or complex semantics should be explained in separate paragraphs rather than crammed into table cells.

### 23.3. Code Formatting

Use code blocks for syntax, signatures, and output. Maintain consistent indentation and distinguish source from output.

### 23.4. Language

Use short sentences, consistent terminology, and define abbreviations on first appearance.

### 23.5. Responsive Layout

Multi-column tables should remain readable on small screens. Avoid using tables for long prose paragraphs.

### 23.6. Screen Readers

Heading hierarchy, link text, and table headers must be meaningful so screen reader users can navigate effectively.

## 24. Localization and Terminology

DSLs often have English keywords while documentation may be translated into multiple languages.

### 24.1. Preserve Keywords

Keywords, identifiers, type names, and API symbols should keep their official spelling. Explanations may be translated.

### 24.2. Glossary

Maintain a glossary for terms such as scope, binding, evaluation, execution plan, host, runtime, and module.

### 24.3. Translation Consistency

A term should be translated consistently. If multiple translations exist, the glossary should document the chosen term.

### 24.4. Locale-Sensitive Behavior

If the DSL processes numbers, dates, or strings according to locale, the reference must clarify which locale is used and where the default comes from.

### 24.5. Localized Examples

Examples can use data appropriate to the language, but syntax and output must remain exact according to the DSL.

## 25. Reference Quality and Maintenance

Reference documentation can become outdated as the compiler, runtime, or standard library evolves.

### 25.1. Accuracy

Information must match the implementation and specification. Do not describe behavior based on guesswork.

### 25.2. Completeness

Public fields, operators, functions, and error codes need appropriate lookup entries.

### 25.3. Consistency

Naming, type notation, default notation, version format, and section structure should be uniform.

### 25.4. Discoverability

Users must be able to find entries by construct name, alias, error message, or concept.

### 25.5. Freshness

Documentation must be updated alongside API and language feature changes.

### 25.6. Broken Links

Check internal links, external links, and anchors. External URLs can change, so assign an owner or run periodic checks.

### 25.7. Feedback

Allow readers to report errors or suggest improvements. Feedback must be routed to where it can be triaged and tracked.

## 26. Reference for Extensions and Plugins

A DSL may allow extensions to add types, functions, blocks, or providers.

### 26.1. Extension Contracts

The reference must describe extension points, interfaces, lifecycle, capabilities, and version compatibility.

### 26.2. Registration

Explain how extensions are registered, namespaces, identifiers, and load order if it matters.

### 26.3. Custom Functions

Describe signatures, type conversions, permissions, exceptions, and side effects.

### 26.4. Custom Types

Explain how custom types are parsed, validated, compared, and serialized.

### 26.5. Capabilities

Extensions may require network, filesystem, or secret access permissions. The reference should document required capabilities and how they are granted.

### 26.6. Compatibility

State supported host runtime versions, DSL language versions, and plugin API versions.

## 27. Integrating References with IDEs and Tooling

References can be consumed directly by IDEs, language servers, and command-line tools.

### 27.1. Hover Documentation

When hovering over a keyword or field, the IDE can display the description, type, default, and a link to the reference page.

### 27.2. Completion

Completion suggests valid constructs in the current context. Metadata can supply labels, types, and descriptions.

### 27.3. Diagnostic Links

Error messages can link to the reference entry explaining how to fix the issue.

### 27.4. Schema-Aware Editors

Configuration DSLs can expose schemas so editors validate fields, types, and completions.

### 27.5. Search Integration

IDE search can look up symbols directly in the reference or open pages by symbol ID.

### 27.6. Offline Reference

Some environments require offline documentation. Versioned references can be packaged with the SDK or development kit.

## 28. Process for Building a Reference Set

A process may include:

1. Identify audience and DSL scope.
2. Inventory public constructs, types, functions, and options.
3. Establish the source of truth for grammar and semantics.
4. Design the information architecture.
5. Standardize templates for each entry type.
6. Write descriptions and examples.
7. Generate appropriate metadata sections.
8. Validate examples and links.
9. Review with compiler/runtime owners.
10. Tag version and publish with the DSL release.
11. Collect feedback and update.

### 28.1. Inventory

An inventory identifies which constructs need documentation. It can come from the grammar, symbol registry, standard library descriptors, and public APIs.

### 28.2. Ownership

Each reference area should have an owner responsible for content and updates.

### 28.3. Change Process

When adding fields or changing semantics, change proposals should indicate which reference sections are affected.

### 28.4. Release Process

Documentation is versioned, built, and published per release. Older versions should remain accessible during their support window.

## 29. Example: Function Reference Entry

An entry for a string normalization function:

### normalizeWhitespace

**Signature:**

~~~text
normalizeWhitespace(value: String) -> String
~~~

**Description:** Replaces consecutive whitespace sequences with a single space and removes leading/trailing whitespace.

**Parameters:**

| Parameter | Type | Description |
|---|---|---|
| value | String | Input string |

**Returns:** Normalized string. The function does not mutate the input value.

**Behavior:**

- Handles whitespace according to Unicode rules supported by the runtime.
- Does not change letter casing.
- Returns an empty string if the input contains only whitespace.

**Example:**

~~~text
normalizeWhitespace("  hello   world  ")
~~~

Result:

~~~text
"hello world"
~~~

**Errors:** Reports a type error if the argument cannot be converted to String according to the DSL's conversion rules.

This is an illustrative example of reference layout; actual semantics must be determined from the function's implementation.

## 30. Example: Operator Reference Entry

### Logical AND

**Syntax:**

~~~text
left && right
~~~

**Operand types:** Boolean and Boolean.

**Result type:** Boolean.

**Evaluation:** Evaluates left first. If left is false, right is not evaluated. If left is true, right is evaluated and the result of right is returned.

**Side effects:** Due to short-circuiting, side effects in right may not occur.

**Example:**

~~~text
account != null && account.enabled
~~~

The expression only accesses enabled when account is not null, provided the semantics of optional values permit this condition.

## 31. Common Mistakes

**Writing references like tutorials.** Step-by-step guides cannot replace fast-lookup syntax and semantics tables.

**Only listing fields.** Without types, defaults, context, and constraints, readers are left guessing.

**Not distinguishing optional and nullable.** A field that can be omitted differs from a field that is present and holds null.

**Inaccurate default descriptions.** Defaults may come from the compiler, environment, or runtime and are not always constants.

**Non-runnable examples.** Outdated code samples erode trust and waste readers' time.

**Omitting evaluation semantics.** Correct syntax is not enough to explain evaluation order and side effects.

**Omitting versions.** Users might apply a field introduced in a newer release to an older compiler.

**Not documenting deprecations.** Legacy APIs continue to be used and complicate upgrades.

**Fully auto-generated documentation.** Metadata alone usually cannot explain semantics and realistic examples.

**Unstable links.** Changing URLs without redirects breaks links from IDEs, issues, and code reviews.

**Inconsistent terminology.** Using multiple names for one concept across pages makes searching difficult.

**No ownership.** When the implementation changes, no one is responsible for updating the reference.

## 32. Takeaways

- Reference documentation is the accurate lookup source for DSL syntax, types, fields, functions, semantics, and behavior.
- References differ from tutorials, how-to guides, and explanations in both goals and organization.
- Each construct should include purpose, syntax, context, fields, defaults, constraints, semantics, and examples.
- Grammar must describe tokens, productions, precedence, associativity, whitespace, and reserved keywords.
- Field references must distinguish required, optional, nullable, default, and unknown fields.
- Types, literals, operators, and functions need clear semantics, conversions, and error behavior.
- Runtime references must explain evaluation order, scope, state, transactions, concurrency, and resource lifetime.
- Configuration references must document scope, precedence, environment variables, and secret references.
- Error references link diagnostics to causes and resolutions.
- Versioning, since, deprecated, removed, and compatibility matrices help users choose accurate information.
- Generated references reduce metadata drift but still require editorial content.
- Documentation as code enables reviews and releases synchronized with source code.
- Code examples should be concise, accurate, runnable, and properly versioned.
- Navigation, search, stable URLs, and anchors improve discoverability.
- References must be maintained alongside the grammar, compiler, runtime, standard library, and plugin APIs.

## 33. Self-Check Questions

1. What is reference documentation and what needs of DSL users does it address?
2. Distinguish between reference documentation, tutorials, how-to guides, and explanations.
3. What components should a reference entry for a construct contain?
4. How should a grammar reference explain terminals, non-terminals, precedence, and associativity?
5. Distinguish between required, optional, and nullable fields.
6. Why is it important to accurately describe default values and their sources?
7. How should a function reference document signatures, parameters, return types, and side effects?
8. How should a runtime semantics reference describe evaluation order, scope, and error propagation?
9. How do versioning, since, deprecated, and removed metadata help users upgrade?
10. What are the advantages and limitations of generated references?
11. How does documentation as code help keep documentation synchronized with implementation?
12. How can you ensure code examples do not become outdated?
13. Why are stable URLs, search, and cross-references important?
14. What contracts must documentation for extensions/plugins describe?
15. How can IDEs use reference metadata for hover, completion, and diagnostics?
16. Design a reference entry structure for a configuration block with multiple fields and nested blocks.
