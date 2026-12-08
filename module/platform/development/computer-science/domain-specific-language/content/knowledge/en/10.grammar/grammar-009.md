# Modular Grammars

As a Domain-Specific Language (DSL) grows, the number of syntactic constructs typically expands alongside the concepts and tasks the language must express. A grammar that starts with only a few rules can gradually accumulate declarations, expressions, data types, statements, rules, queries, configuration blocks, and extension syntax. Putting all of them in a single specification makes reading, modifying, testing, and reusing the grammar increasingly difficult.

A **modular grammar** is a way of organizing a grammar into parts with clear boundaries and responsibilities, then combining those parts into a complete grammar for the parser. Each module can define a group of syntactic constructs, use shared rules, and expose specific points that other modules are allowed to reference or extend.

In DSL design, this organization helps separate syntax by domain concept or functional group, such as declaration, expression, condition, query, and business-rule modules. As a result, a team can develop one part of the language without having to understand or edit the entire grammar. However, modularization is only beneficial when boundaries, dependencies, rule names, extension points, and conflict-resolution strategies are defined consistently.

## 1. What Is a Modular Grammar?

A grammar describes how tokens or symbols combine into valid syntactic constructs. For a textual DSL, the grammar can be written in EBNF, PEG, ANTLR grammar, or an equivalent formalism. A **modular grammar** divides that specification into smaller, manageable, composable units.

For example, an infrastructure configuration DSL might consist of:

- A lexical module defining identifier, string, number, comment, and keyword.
- An expression module defining literals, operations, and property access.
- A declaration module defining `resource`, `variable`, and `output` constructs.
- A conditional module defining `if`, `else`, and Boolean expressions.
- A reference module defining module-call or resource-reference syntax.

These parts are combined to build the full parser. The expression module can be reused in conditions, property values, and output declarations instead of redefining operations in every place.

### 1.1. Grammar Modules Are Not DSL Program Modules

Two concepts are often confused:

| Concept | Meaning |
|---|---|
| Grammar module | A slice of the syntax specification used to build the parser |
| DSL program module | An organizational unit of DSL code written by users, possibly with import, export, and its own naming scope |

For example, `ExpressionGrammar` can be a module in the parser source code, whereas `shipping-policy.dsl` can be a program module written by a user. The two modules serve different layers.

A DSL that has module-import syntax still needs a grammar to parse the import statement. Conversely, a parser can be split into multiple grammar modules even if the language it parses has no concept of modules.

### 1.2. Goals of Modularization

Organizing a grammar into modules usually aims for:

- **Separation of concerns:** Each part focuses on one group of syntactic constructs.
- **Reusability:** A syntax rule can be used in multiple places.
- **Controlled extensibility:** Domain syntax can be added without cluttering the core.
- **Testability:** Each module can have its own set of valid and invalid examples.
- **Collaboration:** Team members can work on loosely coupled parts.
- **Maintainability:** Changes have a small scope and traceable impact.
- **Variant management:** Different parts can be composed to create tailored language configurations.

Modularization does not automatically make a grammar better. Over-splitting, circular dependencies, or unclear extension points can make a system harder to understand than a well-organized single grammar.

## 2. Components of a Grammar Module

A grammar module usually includes several of the following components. Exact names and declaration syntax depend on the parser tool used.

### 2.1. Module Name and Identifier

Each module should have a stable, unique name within the project or namespace. Names should reflect responsibility, such as `CoreLexical`, `ExpressionGrammar`, `PolicyDeclarations`, or `QuerySyntax`.

Stable module names allow imports, documentation, error logs, and the build system to reference the right grammar fragment. Avoid overly generic names like `Common2`, `NewGrammar`, or `Misc` because they do not convey responsibility.

### 2.2. Defined Syntactic Rules

A module defines one or more production rules. Example:

```ebnf
Expression = AdditiveExpression ;

AdditiveExpression =
    MultiplicativeExpression,
    { ( "+" | "-" ), MultiplicativeExpression } ;
```

These rules describe addition and subtraction expression structures. A module can define internal rules to support a public rule.

### 2.3. Public Rules and Internal Rules

Not every production needs to be referenced by other modules. You can distinguish:

- **Public/exported rules:** Entry points or constructs that other modules are allowed to use.
- **Private/internal rules:** Implementation details used only inside the module.

For example, `Expression` might be exported, while `AdditiveExpression`, `MultiplicativeExpression`, and `PrimaryExpression` remain internal rules. If every rule becomes part of the public API, refactoring internal structure becomes very hard.

### 2.4. Dependencies and Imports

A module can use tokens or productions from another module. Dependencies should be declared explicitly so the build tool and parser know the composition order.

Hypothetical example:

```text
module PolicyGrammar
imports CoreLexical
imports ExpressionGrammar
```

The policy module uses identifiers and literals from the lexical module, as well as `Expression` from the expression module.

### 2.5. Entry Points and Parser Configuration

A module can expose one or more entry points. For example, `ExpressionGrammar` has entry point `Expression`, while `PolicyGrammar` has entry point `PolicyFile`.

Entry points tell the parser which rule to begin parsing from. They are also useful when parsing an isolated expression snippet in an editor or testing part of a grammar.

### 2.6. Metadata and Versioning

A module can carry metadata such as version, description, author, compatibility, and dependency list. For grammars distributed independently or developed by multiple teams, metadata helps govern version composition.

## 3. How to Partition a Grammar into Modules

There is no single partitioning scheme suitable for all DSLs. Good boundaries typically reflect a cohesive group of syntactic concepts that evolve relatively independently.

### 3.1. Partitioning by Syntactic Layer

A common approach partitions by processing layer:

1. **Lexical grammar:** Token rules such as identifier, string, number, comment, and keyword.
2. **Expression grammar:** Literals, variables, property access, function calls, and operators.
3. **Statement grammar:** Statements, blocks, conditionals, and loops.
4. **Declaration grammar:** Resource, type, module, or rule declarations.
5. **Document grammar:** File structure, declaration order, and program entry point.

The advantage is that boundaries align naturally with parser architecture. The expression module can be reused across many statement types. The document module combines declarations into a complete program.

### 3.2. Partitioning by Domain Concept

For DSLs with multiple subdomains, partitioning can follow business concept groups:

- `SchedulingGrammar`: syntax for schedules, timestamps, durations, and recurrence.
- `PricingGrammar`: syntax for price tables, fee tiers, discounts, and taxes.
- `AccessPolicyGrammar`: syntax for roles, permissions, and access conditions.
- `WorkflowGrammar`: syntax for steps, state transitions, and workflow conditions.

This partitioning helps domain teams work on the language slice relevant to them. However, domain modules typically share expressions, data types, and core tokens, so a shared base layer is still needed.

### 3.3. Partitioning by Optional Capabilities

Some DSLs have a core syntax and optional extensions. For example, a basic rule DSL needs only expressions and conditions; advanced extensions might add queries, pattern matching, or macros.

Optional modules make it possible to assemble different language profiles. Clearly specify which profiles are supported and what error a program gets if it uses syntax from an unenabled module.

### 3.4. Partitioning by Development Team

In large projects, module ownership may follow team boundaries. A core language team maintains expressions and lexical rules; a product team manages business syntax; an integration team manages service-connector syntax.

Team boundaries should not be the sole reason to split a grammar. If a rule always has to change simultaneously with several other modules, the current boundary may be misplaced or the interface between them insufficiently clear.

## 4. Principles for Designing Module Boundaries

Good module boundaries reduce coupling and keep grammar structure meaningful.

### 4.1. High Cohesion Within a Module

Rules in the same module should serve a shared purpose and usually change together. For example, numeric token rules, units, and numeric literals can live in a literal module because together they form value representation.

### 4.2. Low Coupling Between Modules

One module should not need to know internal details of many other modules. Reference public rules or stable extension points rather than copying productions or relying on internal names.

### 4.3. Avoid Overly Large or Overly Small Modules

Overly large modules negate the benefits of splitting. Overly small modules burden the project with many files, imports, and dependencies without real conceptual boundaries.

A simple production used in only one place generally does not need its own module. Conversely, a syntactic unit reused widely or maintained by another team may warrant becoming an independent module.

### 4.4. Name by Responsibility

Module names should describe the language slice they provide. Clear names help readers predict dependencies and impact scope.

### 4.5. Publish Clear Contracts

Each module should state clearly:

- Which rules are exported?
- Which tokens or types are used?
- Which modules does it depend on?
- Are there extension points for other modules?
- Are there ordering or syntactic placement constraints?
- Which versions are compatible with this module?

### 4.6. Separate Syntax from Semantics When Appropriate

The grammar describes program form; the domain model and semantic checks decide whether names, types, permissions, and rules are valid. Do not cram every business check into productions if they depend on data or runtime environment.

For instance, the grammar can recognize `resource "server"`, while the semantic step checks whether the `server` resource type is registered in the language configuration.

## 5. Mechanisms for Composing Grammar Modules

Different parser tools and grammar formats support different composition mechanisms. Common mechanisms include import, include, composition, extension, and override.

### 5.1. Import or Include

A module imports public rules from another module. This is the most basic form.

Hypothetical example:

```text
module ResourceGrammar
imports CoreTokens
imports ExpressionGrammar

export ResourceDeclaration
```

`ResourceGrammar` uses existing tokens and expressions. Importing does not necessarily mean copying files verbatim; the tool can link modules into a grammar graph.

### 5.2. Composition

Composition combines multiple modules into a larger grammar without modifying the contents of individual modules.

For example, a product's parser might combine:

```text
ApplicationGrammar =
    CoreGrammar
  + PolicyGrammar
  + QueryGrammar
  + WorkflowGrammar
```

This notation illustrates the concept, not the exact syntax of a specific tool. Real tools must define how start rules, tokens, namespaces, and extension points are merged.

### 5.3. Extension Points

A base module can expose an extension point so other modules can add syntactic alternatives.

Example:

```ebnf
Declaration =
    VariableDeclaration
  | ResourceDeclaration
  | ExtensionDeclaration ;
```

`ExtensionDeclaration` can be an abstract rule populated by extension modules. Concrete realization can use grammar inheritance, a plugin registry, or a grammar-merging step.

Extension points must clearly constrain where additions are permitted. If any module can inject syntax anywhere, the parser easily develops conflicts and becomes unpredictable.

### 5.4. Extending Existing Rules

A module can extend a published production. For example, the core module defines:

```ebnf
PrimaryExpression = Literal | Identifier | ParenthesizedExpression ;
```

A domain module might add a specialized access form:

```ebnf
PrimaryExpression += DomainReference ;
```

The `+=` notation only illustrates the idea of appending alternatives. Not every EBNF or parser generator supports this syntax directly. If the tool lacks extension rules, use a merge mechanism or construct a composite production.

### 5.5. Override

Override replaces a definition or part of a base module's behavior. This mechanism is powerful but easily breaks compatibility.

For example, a product module might want to alter resource declaration syntax. Overriding a core production can affect every dependent module. Prefer extension points with clear contracts; override only when justified and with controlled compatibility scope.

### 5.6. Choosing a Composition Mechanism

| Mechanism | Purpose | Primary Risk |
|---|---|---|
| Import/include | Reuse existing rules | Dependencies and name collisions |
| Composition | Assemble multiple parts into a full grammar | Conflicts among parts |
| Extension | Add constructs at permitted points | Overly broad or incompatible extensions |
| Override | Replace an old definition | Altering behavior of dependent modules |

## 6. Example of Building a Modular Grammar

Suppose we need to design a DSL for declaring shipping policies. Users can declare policies, conditional expressions, fees, and applicable areas.

### 6.1. Core Lexical Module

This module defines the basic building blocks shared by other parts:

```ebnf
Identifier = Letter, { Letter | Digit | "_" } ;
Number     = Digit, { Digit }, [ ".", Digit, { Digit } ] ;
String     = '"', { StringCharacter }, '"' ;
Boolean    = "true" | "false" ;
```

In a real implementation, lexical rules are usually handled by a dedicated lexer. String escapes, Unicode, comments, negative numbers, and keyword recognition must be specified.

### 6.2. Literals and Domain Types Module

```ebnf
Literal = Number
        | String
        | Boolean
        | MoneyLiteral
        | DistanceLiteral ;

MoneyLiteral = Number, CurrencyCode ;
DistanceLiteral = Number, DistanceUnit ;
```

This module depends on the `Number` token and defines literals with units. Semantics will verify whether currency codes and units are supported.

### 6.3. Expression Module

```ebnf
Expression = OrExpression ;

OrExpression = AndExpression,
               { "OR", AndExpression } ;

AndExpression = EqualityExpression,
                { "AND", EqualityExpression } ;

EqualityExpression = RelationalExpression,
                     { ( "==" | "!=" ), RelationalExpression } ;

RelationalExpression = AdditiveExpression,
                       [ ( ">" | "<" | ">=" | "<=" ), AdditiveExpression ] ;

AdditiveExpression = MultiplicativeExpression,
                     { ( "+" | "-" ), MultiplicativeExpression } ;

MultiplicativeExpression = PrimaryExpression,
                           { ( "*" | "/" ), PrimaryExpression } ;

PrimaryExpression = Literal
                  | Identifier
                  | "(", Expression, ")" ;
```

Productions are stratified to express precedence. The expression module can be reused in free-shipping conditions, fee formulas, and area conditions.

### 6.4. Policy Declarations Module

```ebnf
PolicyFile = { PolicyDeclaration } ;

PolicyDeclaration = "policy", Identifier,
                    "{", { PolicyMember }, "}" ;

PolicyMember = BaseFeeDeclaration
             | DistanceFeeDeclaration
             | FreeShippingDeclaration
             | AreaDeclaration ;

BaseFeeDeclaration = "base_fee", "=", MoneyLiteral ;
DistanceFeeDeclaration = "fee_per_km", "=", MoneyLiteral ;
FreeShippingDeclaration = "free_when", Expression ;
AreaDeclaration = "area", "=", Identifier ;
```

This module depends on the literal and expression modules. It defines policy structure without deciding whether an area exists or whether a fee rate is business-valid.

### 6.5. Complete Policy Module

A root module can assemble the parts above:

```text
module ShippingPolicyGrammar
imports CoreLexical
imports DomainLiterals
imports ExpressionGrammar
imports PolicyDeclarations

start PolicyFile
```

This is an illustrative architectural description. Keywords like `module`, `imports`, and `start` must be translated into the syntax supported by the actual parser generator or grammar system.

### 6.6. DSL Program Using the Grammar

Once the parser is built from the modules, users can write:

```text
policy noi_thanh {
    base_fee = 30000 VND
    fee_per_km = 5000 VND
    free_when tong_tien >= 500000 VND
    area = NOI_THANH
}
```

The parser recognizes the structure according to the grammar. Afterward, semantic checks can verify that `NOI_THANH` has been declared, currency `VND` is valid, the expression has Boolean type, and the policy contains all required information.

## 7. Namespaces and Rule Name Management

When multiple modules are combined, token or production names can collide. Namespaces prevent collisions and clarify where a rule originates.

### 7.1. Qualified Names

A rule can be referenced using a qualified name such as:

```text
CoreLexical.Identifier
ExpressionGrammar.Expression
PolicyDeclarations.PolicyFile
```

Qualified names disambiguate colliding rule names. Tools may allow aliases to shorten names used frequently.

### 7.2. Import Aliases

Hypothetical example:

```text
import ExpressionGrammar as Expr
```

The importing module can reference `Expr.Expression`. Aliases are useful when module names are long or when importing multiple versions of a module during a migration.

### 7.3. Handling Name Collisions

If two modules export the same name, the system needs a clear policy:

- Reject the import due to conflict.
- Require referencing by qualified name.
- Allow aliases to rename a module.
- Allow only one module to provide a name within a namespace.

Do not silently pick the last-imported module, as the result would depend on declaration order and be hard to trace.

## 8. Dependency Graphs and Composition Order

Modules form a dependency graph. An edge from A to B means A needs B to complete its grammar.

Example:

```mermaid
flowchart TD
    L[Core Lexical]
    V[Domain Literals]
    E[Expression Grammar]
    D[Policy Declarations]
    S[Shipping Policy Grammar]
    V --> L
    E --> L
    D --> V
    D --> E
    S --> L
    S --> V
    S --> E
    S --> D
```

### 8.1. Load Order

When a module references rules from another module, the system must load and resolve dependencies in a valid order. Topological sort can be used when the graph has no cycles.

### 8.2. Circular Dependencies

A circular dependency occurs when A needs B and B in turn needs A. Some module systems support controlled mutual references, but many parser generators require acyclic ordering or structure.

For instance, an expression module needs domain types while the domain-type module uses expressions to define constraints. Cycles can be broken by moving shared types and tokens into a core module, or using interfaces/forward declarations.

### 8.3. Reducing Circular Dependencies

Common measures:

- Extract shared rules into a small base module.
- Reference via public rules instead of internal details.
- Put syntactic contracts or interfaces into a separate module.
- Invert dependencies via extension points.
- Separate syntax from semantic checks when the dependency exists only at the business layer.

### 8.4. Determinism During Composition

Given the same set of modules and versions, the composition process must yield the exact same grammar. Do not let results depend on operating-system file scan order or unstable collection iteration order.

## 9. Conflicts When Combining Grammars

Combining multiple grammars can produce lexical or syntactic conflicts. Conflicts should be detected at grammar build time rather than surfacing as unexpected runtime errors for users.

### 9.1. Token Name Conflicts

Two modules might define tokens with the same name but different patterns. For example, one module defines `NUMBER` for integers while another defines `NUMBER` for decimals. Consolidate the definition or give them distinct names.

### 9.2. Keyword and Identifier Conflicts

A word like `policy` might act as both a keyword and a possible identifier. The lexer needs precedence rules or a contextual mechanism to distinguish them.

### 9.3. Production Conflicts

Two modules may add alternatives that leave the parser unable to choose a branch. In LL parsers, this can create choice conflicts; in LR parsers, it can create shift/reduce or reduce/reduce conflicts.

### 9.4. Precedence Conflicts

The expression module may define `AND` and `OR` in a certain order, while an extension module adds a new operator without specifying its precedence level. A central policy or extension contract is needed to determine the new operator's position.

### 9.5. Extension Syntax Conflicts

If two plugins both add constructs starting with the same keyword or both extend the same production, the parser can become ambiguous. Constrain extension points, require namespaces, or mandate distinguishing syntax.

### 9.6. Resolution Strategies

- Use namespaces and distinct token names.
- Specify precedence and associativity in one authoritative place.
- Avoid unnecessary overlapping productions.
- Use distinguishing keywords or clear opening tokens for extensions.
- Fail the build when unresolved conflicts are detected.
- Provide diagnostics clearly identifying both conflicting modules and rules.

## 10. Modular Grammars with Parser Tools

The modular idea can be implemented with many tools. Declaration syntax and extensibility vary across tools.

### 10.1. EBNF and Self-Managed Specifications

EBNF is often used to describe grammars in a tool-independent way. Teams can split documents into sections and use imports or references by project convention.

However, EBNF itself does not standardize a module system. File organization, namespaces, and merging are typically added by the project or processing tooling.

### 10.2. ANTLR Grammars

ANTLR supports parser grammars, lexer grammars, and grammar imports. One grammar can import another to reuse or combine rules. Understand precisely how ANTLR handles rule names, token vocabularies, overrides, and priority order during imports.

Illustrative file example:

```antlr
grammar Policy;

policyFile
    : policyDeclaration* EOF
    ;

policyDeclaration
    : POLICY Identifier LBRACE policyMember* RBRACE
    ;
```

A project can separate lexer and parser grammars or split syntax across imported grammars. Exact structure must conform to ANTLR rules and the tool version in use.

### 10.3. PEG and Parser Combinators

PEG (Parsing Expression Grammar) normally uses ordered choice. Branch order matters: the parser tries an earlier branch and only tries a later branch if the earlier one fails under PEG rules.

Parser combinators build parsers by composing small parsers via functions. This is code-level modularization, though performance, error reporting, and recursion still need management.

With PEG, composing modules must pay attention to ordered choice and left recursion. Two branches may not behave equivalently to unordered union in EBNF.

### 10.4. Hand-Written Parsers

A recursive descent parser can be organized into classes or modules such as `Lexer`, `ExpressionParser`, `DeclarationParser`, and `DocumentParser`. Modules share a token stream and AST interfaces.

This approach is flexible, but the team must maintain contracts across sub-parsers, lookahead handling, error handling, and token position synchronization.

### 10.5. Choosing Tools by Need

| Implementation Approach | Strengths | Considerations |
|---|---|---|
| Split EBNF documents | Readable, tool-independent | Requires build and import conventions |
| ANTLR | Generates parsers and supports grammar imports | Composition rules and conflicts depend on ANTLR |
| PEG | Expresses ordered choice, suits many modern parsers | Branch order and left recursion |
| Parser combinators | Composes parsers in code, flexible | Must manage performance and errors |
| Hand-written recursive descent | Complete control | Higher implementation and maintenance cost |

## 11. Lexical Modules and the Lexer-Parser Boundary

Modular grammars typically require a clear decision on splitting the lexical grammar from the parser grammar.

### 11.1. Shared Lexer

A shared lexer can define identifier, string, number, comment, and punctuation tokens for the entire DSL. Syntax modules use those tokens to define productions.

The benefit is consistent lexical rules. The drawback is that the core module can grow too large if every domain adds custom tokens to it.

### 11.2. Domain-Specific Lexers

Some DSLs have domain-specific keywords or literal forms. Lexer extensions or per-module keyword configurations can be used. Avoid letting the same token sequence be recognized differently without clear context.

### 11.3. Contextual Keywords

A contextual keyword is a word treated as a keyword only in a specific syntactic position. For example, `within` might be a variable name in one place yet a geospatial operator in an expression.

This reduces the number of reserved keywords, though the lexer or parser needs extra context. Test cases where keywords appear as identifiers.

### 11.4. Literals with Units

A literal module can define currency, distance, mass, or duration. Other domain modules reuse them instead of writing their own numeric-and-unit syntax.

For example, `500000 VND`, `10 km`, and `30 min` can be parsed into typed literals. Validating unit codes belongs to the semantic step or a unit registry.

## 12. Combining Grammars and the AST Model

The parse output is usually an AST or an equivalent syntactic model. Grammar partitioning should coordinate with AST organization, though it does not have to be a one-to-one mapping.

### 12.1. AST Modules

AST types can be organized by group:

- Core: `Identifier`, `Literal`, `SourceSpan`.
- Expression: `BinaryExpression`, `UnaryExpression`, `CallExpression`.
- Declaration: `PolicyDeclaration`, `VariableDeclaration`.
- Domain: `MoneyValue`, `AreaReference`, `WorkflowRule`.

Shared AST types should reside in a stable module. Extension modules can provide custom nodes or use published general nodes.

### 12.2. Do Not Let the AST Depend Circularly on the Parser

The AST should represent program structure, not contain callbacks into the parser or depend directly on grammar files. Separating the AST lets the compiler, formatter, validator, and IDE share the same model.

### 12.3. Preserve Source Locations

AST nodes should carry source spans or location metadata so error messages and IDE tools highlight the right code segment. When a grammar is assembled from multiple modules, source locations must still point to the DSL file written by the user, not an internal grammar file.

### 12.4. One Module Can Produce Multiple Nodes

A production can produce multiple AST nodes or be normalized into a common node. Conversely, multiple productions can produce the same node type if they are different syntactic forms of the same concept.

## 13. Modular Grammars and Extending DSLs via Plugins

Some systems allow installing additional modules to add domain syntax. Modular grammars then become the foundation for a plugin architecture.

### 13.1. Plugin Grammars

A plugin can provide:

- Grammar fragments.
- New tokens or keywords.
- Exported rules and consumed extension points.
- AST nodes or node factories.
- Version and dependency metadata.
- A conformance test suite.

The host system build verifies plugin compatibility before merging grammar fragments.

### 13.2. Extension Registries

Instead of altering core productions, a registry can register extended declaration types or operators. The core parser recognizes a generic construct, and the registry maps the construct name or kind to an appropriate handler.

This reduces grammar conflicts, though it works only when syntax has clear distinguishing points and does not require arbitrary parser structure changes.

### 13.3. Validating Plugins Before Loading

Before composing, the system should verify:

- Whether the plugin is authorized and from a trusted source or signature under policy.
- Whether grammar and API versions are compatible.
- Whether dependencies are satisfied and free of invalid cycles.
- Whether token names, productions, and extension points conflict.
- Whether the plugin exceeds its granted syntactic scope.

### 13.4. Reproducibility

To ensure the same program always parses identically, lock plugin versions and grammar configuration. Do not automatically load “the latest version” at runtime if doing so can change how saved programs are parsed.

## 14. Versioning and Compatibility

A grammar is part of the language contract. Changing productions can make old programs fail to parse or be interpreted differently.

### 14.1. Module Versioning

Each module can have its own version. Metadata should state compatible dependency versions and the overall DSL version it supports.

### 14.2. Compatible Changes

Changes that typically have low impact:

- Adding a new production that does not make old syntax ambiguous.
- Adding a new keyword that does not collide with valid existing identifiers.
- Adding internal rules that do not alter parsing behavior.

Changes that can break compatibility:

- Renaming or deleting an exported production.
- Changing operator precedence or associativity.
- Changing how tokens are recognized.
- Adding a keyword that turns old variable names into keywords.
- Changing choice order in PEG.
- Overriding a rule that other modules depend on.

### 14.3. Version Pinning

A program or project can pin grammar module versions to ensure reproducible builds. A lockfile can record the exact versions of modules and plugins used.

### 14.4. Grammar Migrations

For major changes, provide DSL code migration tools, deprecation warnings, or compatibility parser modes. Migrations must be tested against real-world programs and standard examples.

## 15. Testing Modular Grammars

Modularization creates multiple testing points: individual parts, composition, and the complete parser.

### 15.1. Isolated Module Tests

For each module, prepare:

- Valid examples for each exported production.
- Invalid examples to verify syntax errors.
- Edge cases around tokens and whitespace.
- Cases with names or keywords that could cause confusion.
- Verification that the generated AST has the expected structure.

### 15.2. Dependency Tests

Verify that modules declare their dependencies properly and do not accidentally rely on internal productions. Test error handling when a module is missing or an incompatible version is used.

### 15.3. Integration Tests

Compose the modules into a full parser and test programs that use constructs from multiple modules together.

For instance, a policy might use currency literals from the literal module, Boolean expressions from the expression module, and area declarations from the shipping module. Integration tests verify that parts compose properly.

### 15.4. Conflict Tests

Create cases where two modules export the same name, declare the same token, or extend the same production. The build must detect them and report clear errors.

### 15.5. Compatibility Tests

Maintain a representative corpus of DSL programs from previous versions. After every grammar change, verify that legacy programs continue to parse and yield equivalent ASTs.

### 15.6. Reproducibility Tests

Given the same module versions and configuration, building the grammar multiple times must yield equivalent results. This catches dependencies on file ordering or unstable global state.

## 16. Documentation and Developer Tooling

A modular grammar is only easy to use when developers know what each module provides and how to compose it.

### 16.1. Module Contract Documentation

Each module should document:

- Purpose and scope.
- Public rules.
- Required tokens or types.
- Required and optional dependencies.
- Extension points.
- Known conflicts.
- Version and compatibility.
- Accepted sample programs.

### 16.2. Generating Syntax Documentation

Railroad diagrams, production tables, or reference manuals can be generated from the grammar. Automated documentation should be supplemented with semantic descriptions and domain examples because a grammar only shows structure, not full meaning.

### 16.3. IDE Support

An IDE can use grammar metadata to provide syntax highlighting, autocomplete, go-to-definition, and error reporting. With modular grammars, tooling needs to know production origins, namespaces, and enabled extensions.

### 16.4. Traceability

There should be links from DSL constructs to the grammar module defining them, and onward to specification documents or domain requirements. When a production changes, the team can identify affected features and examples.

## 17. Common Mistakes

### 17.1. Splitting Modules Only by File

Splitting a grammar into multiple files without clear responsibility boundaries, exports, or dependencies merely increases file count. Modularization needs contracts and purpose.

### 17.2. Duplicating Rules Instead of Reusing

If each module defines its own identifier, number, or expression, syntax variants can drift apart. Put shared rules into a base module and reuse them through public interfaces.

### 17.3. Exporting Too Many Rules

Exporting every production exposes internal details and makes changes difficult. Only expose rules that other modules need to use.

### 17.4. Circular Dependencies

Circular dependencies complicate build order and change management. Extract shared abstractions or use extension points to break cycles.

### 17.5. Uncontrolled Overrides

Overrides can alter how the parser understands programs across many places. Prefer controlled extensions and require compatibility tests.

### 17.6. Ignoring Lexer and Parser Conflicts

One module adding a keyword can invalidate old identifiers. A new production can make the parser ambiguous. Check for conflicts every time the composite grammar is built.

### 17.7. Failing to Pin Versions

If dependent modules auto-update, the same DSL source may parse differently across environments. Pin versions and grammar configuration in builds requiring reproducibility.

### 17.8. Confusing Syntax with Semantics

The grammar can recognize `area = NOI_THANH`, but cannot by itself verify whether that area exists in domain data. Reference checks and business rules normally belong to the semantic step.

## 18. Process for Building a Modular Grammar

A practical workflow can follow these steps:

1. **Enumerate language constructs:** Collect the declarations, expressions, statements, and document forms the DSL must support.
2. **Group by responsibility:** Find constructs that are cohesive and change together.
3. **Define the core:** Put shared tokens, literals, and expression rules into base modules.
4. **Design public APIs:** Select exported productions and entry points for each module.
5. **Declare dependencies:** Draw the module graph and detect cycles.
6. **Choose composition mechanisms:** Decide on import, composition, extension, or override based on tool capabilities.
7. **Define namespaces:** Specify qualified names, aliases, and conflict-handling rules.
8. **Build the composite grammar:** Combine modules into a parser with clear entry points.
9. **Check for conflicts:** Detect token, production, precedence, or parser-choice ambiguities.
10. **Write test suites:** Test in isolation, integration, error cases, and compatibility.
11. **Document:** Publish responsibilities, export rules, dependencies, and versions.
12. **Manage changes:** Assess impact and migrations whenever a module or grammar changes.

These steps can iterate. When a new language feature is added, evaluate whether it belongs in an existing module, forms an independent extension, or exposes a misplaced module boundary.

## 19. Example Project Directory Structure

A DSL project can organize grammar and AST source code as follows:

```text
dsl-project/
  grammar/
    core/
      CoreLexer.g4
      CoreParser.g4
      Literals.ebnf
    expressions/
      Expressions.ebnf
      Operators.ebnf
    declarations/
      Variables.ebnf
      Resources.ebnf
    domains/
      ShippingPolicy.ebnf
      Workflow.ebnf
    root/
      ApplicationGrammar.ebnf
  ast/
    core/
    expressions/
    declarations/
    domains/
  tests/
    grammar/
      core/
      expressions/
      domains/
    integration/
  docs/
    grammar-modules.md
    syntax-reference.md
```

This is only an illustrative layout. Projects using ANTLR may place lexer and parser grammars according to ANTLR conventions; projects using parser combinators may organize by packages and interfaces in source code. What matters is that each part has clear responsibilities, dependencies, and tests.

## 20. Key Terminology

| Term | Meaning |
|---|---|
| Modular Grammar | A grammar split into manageable, composable units |
| Production Rule | A rule describing how to form a syntactic construct |
| Grammar Module | A unit containing a group of syntactic rules |
| Import / Include | Mechanism for reusing rules from another module |
| Composition | Combining multiple modules into a complete grammar |
| Export / Public Rule | A rule exposed for other modules to use |
| Private Rule | A rule used only internally within a module |
| Extension Point | A designated spot for other modules to add syntax |
| Override | Replacing the definition of an existing rule |
| Namespace | A naming scope used to prevent collisions |
| Dependency Graph | A graph describing dependency relationships among modules |
| Grammar Conflict | A conflict making grammar composition or parsing ambiguous |
| Lexer Grammar | Rules for recognizing tokens |
| Parser Grammar | Rules for combining tokens into syntactic constructs |
| Start Rule | The entry-point rule where parsing begins |
| Conformance Test | A test verifying that a grammar adheres to its specification |

Modular grammars allow a DSL to evolve in pieces with clear responsibilities. To realize those benefits, teams must define boundaries around language constructs, expose shared rules cleanly, manage dependencies and namespaces, control extension points, and test composed results. When these contracts are stable, a DSL can add domain syntax in a predictable, reusable, and long-term maintainable way.
