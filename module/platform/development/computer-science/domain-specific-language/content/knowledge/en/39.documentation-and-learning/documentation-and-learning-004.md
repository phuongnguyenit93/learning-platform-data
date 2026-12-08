# Grammar Documentation

## 1. What Is Grammar Documentation in a DSL?

A *grammar* describes the syntactic structure accepted by a language. For a DSL (*Domain-Specific Language*), the grammar defines how to write declarations, expressions, statements, types, blocks, literals, operators, and other constructs.

**Grammar documentation** is the specification and explanation of a DSL's syntax so that authors, parser implementers, tooling builders, and language maintainers share the same rules.

Good grammar documentation answers:
- What is the overall structure of a DSL program?
- How are tokens, keywords, identifiers, and literals written?
- Which grammar production defines a given construct?
- Which elements are required, optional, or repeated?
- What are operator precedence and associativity?
- How are whitespace, comments, escapes, and Unicode handled?
- What syntax is valid grammatically yet can still be semantically invalid?
- Where does the parser report errors and how should users fix them?
- How has the syntax changed across versions?

Grammar documentation is not merely a copy of a parser grammar file. Parser grammar files are typically optimized for parser generators; documentation needs to be organized so users can find the syntax they need, understand examples, and see important constraints.

## 2. Goals and Target Audiences

Grammar documentation typically serves multiple reader groups.

| Audience | What They Need |
|---|---|
| DSL author | How to write valid source code |
| Beginner | Concepts, examples, and how to read syntax notation |
| DSL implementer | Grammar rules, lexical conventions, and semantics |
| Tooling developer | Source ranges, error behavior, parser recovery |
| Reviewer | How to determine whether a syntax change is compatible |
| Maintainer | Rule ownership, versioning, and test corpus |

Do not try to use a single page to serve every need. Documentation can be divided into:
- Tutorial: guides writing a first program.
- Syntax guide: explains constructs by group.
- Grammar reference: structured syntax specification.
- Semantic reference: meaning and constraints of constructs.
- Error guide: error diagnostics and fixes.
- Migration guide: changes across versions.

### 2.1. Grammar Reference vs. Tutorial

A tutorial teaches users to accomplish a goal, typically progressing from simple examples to practical applications. A grammar reference answers exact lookup questions: which forms does a given rule recognize?

Tutorials may omit rare details to preserve learning flow. References must thoroughly cover alternatives and edge cases within the language scope.

### 2.2. Grammar Reference vs. Language Specification

A language specification is usually broader than a grammar. It may include:
- Lexical syntax.
- Syntactic grammar.
- Name resolution.
- Type system.
- Evaluation semantics.
- Error behavior.
- Runtime model.
- Compatibility requirements.

Grammar documentation may be part of a language specification or a separate documentation artifact generated from the specification.

## 3. Structure of Grammar Documentation

An easy-to-navigate reference is typically organized into the following sections:

1. Language introduction and grammar scope.
2. Conventions for reading syntax notation.
3. Character set, encoding, and lexical conventions.
4. Identifiers, keywords, literals, and comments.
5. Document/program structure.
6. Declarations and definitions.
7. Statements and blocks.
8. Types and type expressions.
9. Expressions and operators.
10. Collections, patterns, and control constructs.
11. Imports, modules, and namespaces.
12. Contextual/semantic constraints.
13. Valid and invalid examples.
14. Diagnostics and recovery.
15. Versioning and compatibility.

Not every DSL has all of the sections above. The table of contents should reflect the constructs actually present in the language rather than creating empty sections just to match a template.

### 3.1. Overview Before Detailed Reference

Readers need to know where a DSL file starts and what its main components are before reading individual productions.

Example overall structure:

~~~text
program
    = importDeclaration*
      topLevelDeclaration*
      EOF
~~~

Then the reference can link to each component:
- importDeclaration.
- topLevelDeclaration.
- declaration.
- typeDeclaration.
- functionDeclaration.
- ruleDeclaration.

### 3.2. Organizing by User Concepts

If a grammar has many internal rules, do not force users to read in parser-file order. Group by task: declarations, expressions, control flow, types, modules, or configuration.

Internal rule names can appear in an appendix or generated reference, while main pages use user-friendly conceptual names.

## 4. Syntax Notation and How to Read a Grammar

Documentation must publish a consistent notation. Common notations include EBNF, ABNF, PEG, and parser-generator-specific grammars.

### 4.1. EBNF

EBNF (*Extended Backus–Naur Form*) is a family of notations used to describe productions. A common convention:

| Symbol | Meaning |
|---|---|
| `A = B ;` | A is defined by B |
| `A B` | A followed by B |
| `A \| B` | Choose one of the alternatives |
| `[ A ]` | A is optional |
| `{ A }` | A repeated 0 or more times |
| `( A )` | Group expressions |
| `"text"` | Terminal literal |
| `A` | Nonterminal or rule reference |

There are many EBNF variants. Documentation must define the exact variant in use rather than assuming all readers interpret symbols identically.

### 4.2. ABNF

ABNF is commonly used in protocol specifications. It has rules for repetition, concatenation, alternatives, numeric values, and case-insensitive literals according to the notation.

If a DSL uses ABNF, specify:
- How terminals are written.
- Repetition rules.
- Case sensitivity.
- Character ranges.
- Rule definitions and continuations.

Do not mix ABNF and EBNF syntax in the same grammar without explanation.

### 4.3. PEG

PEG (*Parsing Expression Grammar*) describes ordered choice. In PEG, alternatives are tried in order and the first match wins, which differs from unordered OR semantics in some CFG notations.

Common symbols in PEG:
- Sequence.
- Ordered choice.
- Zero-or-more.
- One-or-more.
- Optional.
- Positive/negative lookahead.
- End of input.

If a grammar uses PEG, documentation must explain ordered choice because reordering alternatives can change the recognized language.

### 4.4. ANTLR-Style Grammar

Documentation may present parser rules and lexer rules using ANTLR syntax:

~~~antlr
program
    : declaration* EOF
    ;

declaration
    : 'let' IDENTIFIER '=' expression ';'
    ;

IDENTIFIER
    : [a-zA-Z_] [a-zA-Z_0-9]*
    ;

WS
    : [ \t\r\n]+ -> skip
    ;
~~~

Distinguish between:
- Parser rule: combines tokens into structures.
- Lexer rule: recognizes tokens from characters.
- Fragment: helper lexer rule that does not emit an independent token.
- Channel: classifies tokens such as hidden/comment.
- Mode: switches lexer vocabulary based on context.

### 4.5. Conventions for Presenting Terminals and Nonterminals

You can use:
- Monospace font for terminals.
- Italicized names or links for nonterminals.
- Verbatim keywords.
- Placeholders in angle brackets.
- Separate notes for whitespace and case sensitivity.

Example:

~~~text
assignment = identifier, "=", expression, ";" ;
~~~

In the documentation, clarify that `identifier` is a nonterminal, while `=` and `;` are terminals.

## 5. Lexical Grammar and Character Model

A parser operates on tokens or terminals according to the grammar model. Documentation must explain how the lexer turns characters into tokens.

### 5.1. Character Encoding

State:
- Supported source encodings.
- Unicode version if there are specific requirements.
- How BOM is handled.
- LF/CRLF line endings.
- How invalid byte sequences are reported.
- Whether column/offset is counted in bytes, code points, or UTF-16 code units if needed by tooling.

Especially for editor integration, offset units must be documented or normalized via a protocol adapter.

### 5.2. Whitespace

Define which characters count as whitespace:
- Space.
- Tab.
- Carriage return.
- Line feed.
- Form feed if supported.
- Unicode whitespace if supported.

Distinguish whitespace permitted between tokens from syntactically significant newlines.

### 5.3. Newline Significance

A DSL may:
- Ignore newlines as whitespace.
- Use newlines to terminate statements.
- Use indentation to form blocks.
- Use semicolons as terminators and allow free newlines.

Documentation should include multiline examples and cases where newlines are disallowed.

### 5.4. Comments

Describe:
- Single-line comments.
- Block comments.
- Whether nested block comments are supported.
- Documentation comments.
- Where comments may appear.
- Whether comments affect newline/statement boundaries.

Example:

~~~text
// line comment

/*
   block comment
*/

/// documentation comment
~~~

If comments are preserved in a hidden channel for formatters or documentation tooling, note that this is a tooling detail; do not make it syntax users must worry about if it does not affect semantics.

### 5.5. Identifiers

An identifier reference should describe:
- Starting characters.
- Subsequent characters.
- Case sensitivity.
- Unicode identifier policy.
- Reserved words.
- Escaped identifiers if supported.
- Normalization rules.

Example grammar:

~~~text
identifier = identifierStart, { identifierContinue } ;
identifierStart = letter | "_" ;
identifierContinue = letter | digit | "_" ;
~~~

This is only a simple ASCII example. If the DSL supports Unicode identifiers, specify the exact accepted character profile.

### 5.6. Keywords and Reserved Words

Documentation should list keywords:
- Reserved in all contexts.
- Contextual keywords that only have meaning in specific positions.
- Keywords usable as identifiers when escaped.
- New keywords added across versions.

When a keyword is added, an older identifier may become special syntax. This can be a breaking change.

### 5.7. String Literals

Describe:
- Quote styles.
- Escape sequences.
- Unicode escapes.
- Multiline strings.
- Raw strings.
- Interpolation.
- Termination rules.
- Behavior on invalid escapes.

Example:

~~~text
"hello\nworld"
"Unicode: \u{1F600}"
~~~

If interpolation is supported, distinguish literal text parts from evaluated expressions.

### 5.8. Numeric Literals

Describe:
- Integer bases: decimal, hexadecimal, binary, octal if supported.
- Decimal fractions.
- Exponent notation.
- Digit separators.
- Suffixes for types or units.
- Whether sign is treated as a unary operator or part of the literal.
- Overflow behavior.

Example:

~~~text
42
0x2A
3.1415
6.02e23
1_000_000
~~~

Do not let examples imply a specific data type if type inference or suffix semantics have not yet been explained.

### 5.9. Boolean, Null, and Special Literals

List literals such as true, false, null, none, or undefined if present in the DSL. Distinguish literal syntax from similarly named identifiers.

### 5.10. Operators and Punctuation

Include a complete table:
- Arithmetic operators.
- Comparison operators.
- Logical operators.
- Assignment operators.
- Member access.
- Range operators.
- Delimiters.
- Separators.
- Arrow or pipeline operators.

If the same symbol is used in multiple contexts, explain how the parser determines its meaning.

## 6. Syntactic Grammar and Program Structure

After lexical conventions, the reference describes how tokens combine into declarations and expressions.

### 6.1. Root Production

The root production defines the structure of an entire file:

~~~text
program
    = importDeclaration*,
      declaration*,
      EOF ;
~~~

EOF is the end of input. If a grammar accepts a prefix without requiring EOF, trailing tokens may be silently ignored unintentionally.

### 6.2. Declarations

Declarations typically name or define a component:

~~~text
declaration
    = variableDeclaration
    | functionDeclaration
    | typeDeclaration
    | ruleDeclaration ;
~~~

Each declaration must describe:
- Name.
- Visibility.
- Modifiers.
- Generic parameters if any.
- Body.
- Scope.
- Duplicate-name behavior.

### 6.3. Statements and Blocks

A statement represents an execution unit. A block groups multiple statements:

~~~text
block
    = "{", statement*, "}" ;
~~~

If the DSL uses indentation, the grammar and examples must specify indent levels, tab handling, and empty blocks.

### 6.4. Expressions

An expression produces a value or reference. It may include:
- Literals.
- Identifiers.
- Function calls.
- Member access.
- Unary expressions.
- Binary expressions.
- Conditional expressions.
- Collection literals.
- Lambdas or query expressions.

### 6.5. Type Grammar

If the DSL has static typing, describe:
- Primitive types.
- Named types.
- Generic types.
- Optional/nullable types.
- Unions/intersections.
- Function types.
- Tuple/record types.
- Array/map types.
- Type references.

Example:

~~~text
type
    = primitiveType
    | qualifiedName
    | type "[" typeArguments "]"
    | type "?" ;
~~~

This is an illustrative grammar; the semantics of generics and nullability must be documented separately.

### 6.6. Imports and Qualified Names

Describe:
- Import paths.
- Aliases.
- Selective imports.
- Wildcard imports.
- Namespace qualification.
- Visibility.
- Circular import behavior.

Example:

~~~text
import billing.rules as billing
import common.{Money, Currency}
~~~

If import paths are resolved via the filesystem, a package registry, or URIs, explain the resolution order.

## 7. Expression Precedence and Associativity

Expression grammar is easily misunderstood if alternatives are listed without binding rules.

### 7.1. Precedence

Precedence determines which operator groups first.

Example:

~~~text
a + b * c
~~~

If multiplication has higher precedence than addition, the expression is equivalent to:

~~~text
a + (b * c)
~~~

### 7.2. Associativity

Associativity determines how operators of the same precedence group.

Example of left-associative subtraction:

~~~text
a - b - c
~~~

is grouped as:

~~~text
(a - b) - c
~~~

If the power operator is right-associative, it may be grouped as:

~~~text
a ^ (b ^ c)
~~~

### 7.3. Precedence Table

The reference should include a clear table. Illustrative example:

| Level | Operator | Associativity |
|---:|---|---|
| 1 | Member access, call | Left |
| 2 | Unary `!`, `-`, `+` | Right |
| 3 | `*`, `/`, `%` | Left |
| 4 | `+`, `-` | Left |
| 5 | `<`, `<=`, `>`, `>=` | Non-associative |
| 6 | `==`, `!=` | Non-associative |
| 7 | `and` | Left |
| 8 | `or` | Left |
| 9 | `?:` | Right |
| 10 | Assignment | Right |

The actual table must match the parser implementation and language specification. Do not use a generic table while the parser uses different precedence.

### 7.4. Non-Associative Operators

Some DSLs disallow chaining comparisons such as `a < b < c` because it can be misleading. If so, the grammar or semantic validation must reject it and the documentation should provide an alternative example.

### 7.5. Parentheses

Parentheses allow explicit grouping of expressions. Clarify whether they can override precedence or merely group expressions; typically both in expression grammars.

### 7.6. Short-Circuit Evaluation

Short-circuiting is evaluation semantics, not just grammar. For example, `false and expensive()` may skip calling expensive(). Documentation must state if the language guarantees this behavior.

## 8. Grammar for DSL-Specific Constructs

A DSL may add constructs tailored to its domain.

### 8.1. Configuration Declarations

~~~text
setting "http.timeout" : Duration = 5s
~~~

Documentation must describe key syntax, value types, scope, overrides, and defaulting rules if part of the language.

### 8.2. Rules

~~~text
rule "high-value-order" {
    when order.total > 1000
    then order.reviewRequired = true
}
~~~

Describe when/then structure, multiple actions, priority, and rule metadata if supported by the grammar.

### 8.3. Workflows

~~~text
process "OrderFlow" {
    start
    task "Validate"
    decision "Approved?"
    end
}
~~~

Explain node kinds, edge declarations, guard expressions, nested processes, and loop syntax.

### 8.4. Query Language

~~~text
from orders
where status == "OPEN"
select id, total
order by createdAt desc
limit 100
~~~

Documentation must distinguish query clause order, identifier resolution, aggregation, and pagination.

### 8.5. Templates/Interpolation

~~~text
message = "Hello, ${customer.name}"
~~~

If the DSL has templates, explain escaping interpolation markers, nested expressions, and output encoding.

### 8.6. Embedded Languages

A DSL may embed SQL, regex, expressions, or scripts. State:
- Boundaries between the host DSL and embedded language.
- Lexer modes or delimiters.
- Escaping rules.
- Parser/runtime used.
- Error source mapping.
- Security restrictions.

## 9. Grammar and Semantic Constraints

Grammar defines syntactic structure. Some rules can only be checked after parsing.

Example:

~~~text
let total: Money = "hello"
~~~

The syntax may be valid, yet type String cannot be assigned to Money.

Distinguish between:

| Rule Type | Typical Checking Stage | Example |
|---|---|---|
| Lexical | Lexer | Invalid character |
| Syntactic | Parser | Missing `;` |
| Name resolution | Semantic analysis | Undeclared identifier |
| Type checking | Semantic analysis | Assignment type mismatch |
| Domain validation | Semantic/runtime | Negative amount disallowed |
| Authorization | Runtime | Principal lacks permission |
| Execution constraint | Runtime | Exceeded loop budget |

### 9.1. Context-Sensitive Constraints

Some syntax depends on context:
- A keyword only has meaning inside a block.
- A type name must be declared beforehand or resolved by scope.
- A modifier is only valid on a specific declaration kind.
- A branch must reference an existing target.

If the grammar cannot express this directly, documentation must state that the constraint is checked during the semantic phase.

### 9.2. Static Semantics

Static semantics covers rules checkable before execution, such as name binding, type compatibility, duplicate declarations, and control-flow constraints.

Grammar documentation should link from productions to related semantic rules rather than stuffing every rule into syntax notation.

### 9.3. Dynamic Semantics

Dynamic semantics describes how constructs behave at runtime:
- Evaluation order.
- Side effects.
- Error propagation.
- State transitions.
- Transaction behavior.
- Concurrency.
- Resource limits.

The grammar reference can link to the semantics reference for these details.

## 10. Writing an Easy-to-Look-Up Grammar Production

Each important production should have its own section.

A presentation template:

### `functionDeclaration`

**Purpose:** Declares a function with a name, parameters, and body.

**Syntax:**

~~~text
functionDeclaration
    = "function", identifier,
      "(", parameterList?, ")",
      returnType?,
      block ;
~~~

**Components:**

| Component | Required | Description |
|---|---|---|
| `function` | Yes | Opening keyword |
| identifier | Yes | Function name |
| parameterList | No | Parameter list |
| returnType | No | Return type |
| block | Yes | Function body |

**Valid example:**

~~~text
function add(a: Integer, b: Integer): Integer {
    return a + b
}
~~~

**Invalid example:**

~~~text
function add(a: Integer,): Integer {
    return a + b
}
~~~

If trailing commas are not supported, explain where the parser reports the error or which rule fails to match.

**Semantic notes:**
- Function names must be unique within scope according to overload rules.
- Return expressions must be compatible with the return type.
- Function bodies obey scope rules.

Such an entry lets users see syntax, component meanings, examples, and related constraints in one place.

## 11. Syntax Diagrams

Syntax diagrams (railroad diagrams) represent grammar visually.

A simple diagram for assignment:

~~~text
identifier ---- "=" ---- expression ---- ";"
~~~

More complex diagrams can use branches to show optional and repeated constructs.

### 11.1. When to Use Diagrams

Syntax diagrams are helpful when:
- A grammar has many alternatives.
- Optionality/repetition is hard to read in EBNF.
- Learners are unfamiliar with formal notation.
- There are many expression layers.
- An overview of a construct is needed.

### 11.2. Diagrams Do Not Replace Productions

Visual diagrams can be hard to diff, search, and quote. Keep grammar text as the source of truth, with diagrams as a representation generated or verified from the same model.

### 11.3. Accessibility

Provide text alternatives or corresponding productions for syntax diagrams. Do not let grammar exist solely as images.

### 11.4. Diagram Generation

If automatically generating diagrams, specify:
- Input notation.
- How terminals/nonterminals are rendered.
- How repetition and optionality are displayed.
- Links to rule references.
- Generator version.
- How diagrams are tested to stay synchronized with the grammar.

## 12. Examples in Grammar Documentation

Examples translate formal notation into practical usage.

### 12.1. Minimal Valid Example

Each construct should have a minimal valid example so readers know which parts are required.

### 12.2. Complete Example

A complete example shows how a construct combines with declarations, types, expressions, and scope.

### 12.3. Boundary Examples

Include examples for:
- Empty collections.
- Single element and multiple elements.
- Missing optional fields.
- Nested blocks.
- Unicode identifiers if supported.
- Escape sequences.
- Maximum/minimum literals.
- Comment and newline boundaries.

### 12.4. Negative Examples

Invalid examples clarify grammar boundaries. Explain the reason for the error rather than just marking an X.

~~~text
// Invalid: missing expression after "="
let total =
~~~

### 12.5. Examples Must Be Runnable

If an example is claimed to be executable, parse/validate it with the matching compiler version. If it is pseudocode or illustrative syntax, mark it clearly so readers do not accidentally copy it into a project.

### 12.6. One Example, One Main Idea

Do not cram too many constructs into a small example. Each example should help clarify one specific rule or interaction.

## 13. Error Diagnostics in Grammar Documentation

Grammar documentation should explain common syntax errors and how to read parser diagnostics.

### 13.1. Expected Tokens

The parser may report that at a given position it expected one of several tokens. For example, after the `let` keyword an identifier may be required.

Documentation should explain token names in user terms rather than forcing readers to understand internal class or token enum names.

### 13.2. Missing and Extraneous Input

Distinguish between:
- Missing token: the parser expected a token that was not found.
- Extraneous token: an invalid token appeared at that position.
- Mismatched token: the current token does not match the expected structure.
- No viable alternative: no grammar alternative matches.

### 13.3. Lexer Errors

Lexer errors may result from:
- Invalid characters.
- Unclosed strings.
- Unsupported escape sequences.
- Unterminated comments.
- Malformed number literals.

### 13.4. Source Ranges

Diagnostics should clearly indicate:
- File/URI.
- Line and column.
- Start/end range.
- Offending token.
- Expected construct.
- Error code.
- Related locations if needed.

Keep offset encoding consistent across parser, AST, editor, and language server.

### 13.5. Error Recovery

A parser may continue after an error to show multiple diagnostics in an editor. Documentation must clarify that a tree after recovery is not always a valid program for execution.

### 13.6. Quick Fixes

If safely derivable, tooling may suggest:
- Adding braces/parentheses.
- Adding separators.
- Changing keywords.
- Closing strings.
- Adding branches.
- Fixing identifier names.

Quick fixes must preserve semantics and not silently resolve ambiguity.

## 14. Naming and Cross-Reference Conventions

Grammar references typically have many interconnected productions. Good naming and linking aid navigation.

### 14.1. Rule Names

Use names that describe syntactic roles:
- `expression`.
- `parameterList`.
- `typeReference`.
- `workflowDeclaration`.

Avoid vague names like `part1`, `thing`, `otherRule`.

### 14.2. Stable Anchors

Each rule needs a stable anchor for linking from tutorials, error guides, and migration guides. Unnecessary anchor renames can break existing links.

### 14.3. Cross-References

An entry can link:
- To referenced rules.
- To operator precedence.
- To semantic constraints.
- To examples.
- To error codes.
- To migration notes.

### 14.4. Glossary

Define terms such as terminal, nonterminal, token, production, alternative, nullable, precedence, associativity, and lookahead.

### 14.5. Searchability

Documentation should be indexed by:
- Keywords.
- Operators.
- Rule names.
- Terminal strings.
- Error codes.
- Construct names.
- Type names.

Users often search for syntax by keyword or by the example they are writing.

## 15. Grammar Modules and Modular Documentation

Large grammars can be split into modules or files:
- Core syntax.
- Expression syntax.
- Type syntax.
- Workflow syntax.
- Query syntax.
- Extension syntax.

### 15.1. Shared Lexical Rules

Modules may share identifier, string, number, and comment rules. Documentation should show where shared definitions live and where module-specific syntax is added.

### 15.2. Importing Grammar Fragments

If a grammar supports grammar imports or token vocabulary reuse, describe dependencies and how to build them. Do not let readers assume a standalone grammar file can parse independently if it relies on another token vocabulary.

### 15.3. Extension Points

If users can extend keywords, operators, or declaration kinds, state:
- Where extensions are registered.
- Whether conflicts with existing keywords can occur.
- Ordering/precedence.
- Version compatibility.
- Security boundaries.
- Tooling support.

### 15.4. Grammar Ownership

Each module needs a clear owner or maintainer so everyone knows who is responsible when syntax changes. Ownership is especially important when multiple teams develop a DSL together.

## 16. Versioning and Backward Compatibility

Grammar is part of the public language contract. Grammar changes can prevent old source from parsing or alter how it is interpreted.

### 16.1. Language Version

The version can be specified in project metadata or source:

~~~text
languageVersion: "2"
~~~

The compiler uses that version to select the corresponding grammar/semantics or apply migrations.

### 16.2. Adding Keywords

A previously valid identifier may become a reserved keyword. This can be a breaking change even if no production is removed.

### 16.3. Changing Precedence

Changing precedence can cause the same source to produce a different AST. This is a semantic breaking change even though the parser still accepts the input.

### 16.4. Tightening Grammar

A new version may reject old syntax previously accepted by the parser. Clearly document deprecation periods and migration paths.

### 16.5. Deprecation

Deprecated constructs should include:
- Version marked deprecated.
- Replacement syntax.
- Warning code.
- Planned removal version.
- Migration example.

### 16.6. Compatibility Matrix

Documentation can provide a table:

| Language version | Compiler versions | Status |
|---|---|---|
| 1.x | 1.0–1.9 | Maintenance |
| 2.x | 2.0 and above | Current |

The actual table must reflect the project's support policy.

### 16.7. Grammar Changelog

Each change should record:
- Affected rule or construct.
- Syntax before/after.
- Breaking or compatible.
- AST/semantic impact.
- Diagnostic changes.
- Migration steps.

## 17. Generating Documentation from Grammar Source

To reduce drift, part of the reference can be generated from grammar source or a language metamodel.

Conceptual pipeline:

~~~text
Grammar source
     |
     v
Grammar parser / metadata extractor
     |
     v
Normalized grammar model
     |
     +----> Rule reference
     +----> Syntax diagrams
     +----> Keyword index
     +----> Rule cross-reference
     |
     v
Documentation site
~~~

### 17.1. Generated vs. Authored Content

Generated content is suitable for:
- Production text.
- Rule names.
- Terminal lists.
- Alternative labels.
- Cross-reference skeletons.
- Syntax diagrams.

Authored content is still needed for:
- Purpose and rationale.
- Semantics.
- Realistic examples.
- Common mistakes.
- Migration notes.
- Security implications.

Do not expect a parser grammar to automatically generate complete domain explanations.

### 17.2. Grammar Annotations

Metadata can be attached to the grammar or a sidecar file:
- Display name.
- Description.
- Example.
- Category.
- Visibility.
- Links.
- Since/deprecated version.

Metadata must be validated so it does not reference nonexistent rules.

### 17.3. Avoid Editing Generated Output

Generated references should not be edited directly if the next build will overwrite them. Editorial content should reside in source docs or managed metadata.

### 17.4. Reproducible Generation

Pin:
- Grammar version.
- Documentation generator version.
- Parser tool version.
- Locale.
- Output format.
- Build options.

The same source and toolchain should produce equivalent documentation so diffs are easy to review.

## 18. Documentation Tests and Grammar Conformance

Grammar documentation should be tested like code because wrong examples or productions can lead users to write non-working source.

### 18.1. Example Parsing

Code blocks marked as executable can be extracted and parsed with the corresponding compiler. The build fails if an example is no longer valid.

### 18.2. Production Coverage

Track which rules have:
- Description.
- Example.
- Semantic notes.
- Links to related rules.

Not every internal rule needs its own page, but every public construct must be explained.

### 18.3. Grammar Corpus

Maintain a corpus of:
- Valid programs.
- Invalid programs.
- Edge cases.
- Regression cases.
- Version-specific examples.

The corpus both tests the parser and keeps documentation supplied with realistic examples.

### 18.4. Snapshot Tests

Generated grammar references or syntax diagrams can be snapshot-tested. When output changes, reviewers determine whether the change comes from the grammar or the generator.

### 18.5. Link Checks

Verify cross-references, anchors, and external links to avoid broken links on reference pages.

### 18.6. Version Consistency

Examples must note the language version if syntax is only valid starting from a specific version. Do not use the latest parser to validate all historical examples without considering versions.

## 19. Website Organization and Lookup Experience

A grammar reference should be easy to search and read on desktop, mobile, and inside IDEs.

### 19.1. Navigation

Can be organized as:
- Getting started.
- Language concepts.
- Syntax reference.
- Types and expressions.
- Statements and declarations.
- Diagnostics.
- Version history.

### 19.2. Syntax Highlighting

Code blocks should have accurate highlighting for the DSL. If no highlighter grammar exists yet, use plain text rather than wrong highlighting that misleads readers about tokens.

### 19.3. Copyable Examples

Examples must be copyable without embedding line numbers or annotations inside executable code. If placeholders exist, clearly note that they must be replaced with real values.

### 19.4. Responsive Tables

Precedence tables and grammar tables must remain readable on small screens. Avoid overly wide tables if they can be split into groups.

### 19.5. Search

Search should index:
- Keywords.
- Rule names.
- Terminal strings.
- Operator symbols.
- Error codes.
- Example source.

Symbol search must support characters such as `=>` or `??`, not just text words.

### 19.6. Accessibility

Use proper heading hierarchy, clear link text, table headers, and text equivalents for syntax diagrams. Do not rely on color alone to distinguish terminals/nonterminals.

## 20. Localization and Terminology

A DSL may have fixed English syntax while documentation is translated into multiple languages.

Distinguish between:
- Keywords in source: do not translate.
- Internal rule names: usually kept unchanged.
- Descriptions: may be translated.
- Diagnostic codes: stable, do not translate.
- Diagnostic messages: may be localized.
- Example literals: depends on content and locale.

A consistent glossary ensures translations use the same terms for parser, token, production, expression, and declaration.

### 20.1. Locale-Dependent Examples

Dates, numbers, and decimal separators in source must follow the grammar, not the reader's locale, if the DSL defines a fixed format.

### 20.2. Unicode and Display

Some Unicode characters look identical yet have different code points. Documentation must explain identifier normalization or warn about confusable characters if the language supports Unicode identifiers.

## 21. Security and Safety When Describing Syntax

Grammar documentation can unintentionally encourage unsafe usage if limits are not stated clearly.

Note:
- Whether embedded expressions are allowed to access the filesystem/network.
- Whether string interpolation escapes output.
- Whether regex has limits.
- Whether query syntax supports parameterization.
- Which paths include/import can access.
- Whether macros or plugins can execute code.
- Resource limits and execution permissions.
- How secrets are handled in examples.

Do not place real credentials or production data in sample source.

## 22. Common Mistakes

1. **Publishing only the raw grammar file:** users do not understand the notation or overall structure.
2. **Not defining the EBNF variant:** optional/repetition symbols are misinterpreted.
3. **Mixing lexical and parser rules:** readers do not know how tokens are formed.
4. **Not listing keywords:** old identifiers unexpectedly become reserved words.
5. **Omitting whitespace/comment rules:** multiline examples behave differently than expected.
6. **Not publishing precedence:** expressions are grouped incorrectly.
7. **Confusing syntax with semantics:** parseable source is assumed to be completely valid.
8. **Lacking negative examples:** learners do not understand syntax boundaries.
9. **Unparsed examples:** documentation goes stale.
10. **Editing generated docs directly:** content is lost on regeneration.
11. **Not versioning grammar:** cannot explain legacy source.
12. **Unstable anchors:** links to rules break after renaming.
13. **Only providing syntax diagrams:** cannot easily search or diff productions.
14. **No source mapping for errors:** users struggle to locate mistakes.
15. **Not documenting contextual keywords:** parser behavior surprises users.
16. **Not recording deprecated constructs:** users lack a migration path.
17. **Using locale formatting in syntax examples:** source is not portable.
18. **Not distinguishing parser recovery from valid programs:** recovered trees are mistakenly used for execution.

## 23. Process for Building and Maintaining Grammar Documentation

A practical process:

1. **Identify language version and audience:** know whether documentation serves authors, implementers, or both.
2. **Choose formal notation:** EBNF, ABNF, PEG, or parser-tool grammar; state conventions clearly.
3. **Inventory public constructs:** declarations, statements, expressions, types, literals, operators, and modules.
4. **Separate lexical and syntactic rules:** describe character sets, tokens, keywords, comments, and productions.
5. **Document precedence/associativity:** build an accurately ordered table.
6. **Link semantics:** show boundaries between syntax, name resolution, type checking, and runtime.
7. **Write reference entries using a template:** purpose, syntax, components, examples, constraints, and related rules.
8. **Add positive/negative examples:** include boundaries and version annotations.
9. **Generate syntax diagrams if helpful:** generate from the same grammar model with text alternatives.
10. **Organize navigation/search:** stable anchors, keyword index, and glossary.
11. **Generate automatable parts:** productions, rule lists, diagrams, and cross-references.
12. **Validate examples:** parse with the exact language/compiler version.
13. **Check links and version consistency:** ensure docs do not point to wrong rules.
14. **Review grammar changes:** record breaking changes, deprecations, and migrations.
15. **Publish with releases:** tie documentation to grammar/compiler versions.
16. **Monitor feedback:** add examples and explanations where users frequently make mistakes.

## 24. Conclusion

Grammar documentation is the official reference helping users understand how to write a DSL and helping implementers maintain a consistent parser. It must describe lexical conventions, syntax productions, precedence, associativity, domain-specific constructs, and the boundary between syntax and semantics. Any notation such as EBNF, ABNF, PEG, or ANTLR grammar must be clearly explained before readers use it.

Documentation is valuable when each construct has a description, valid/invalid examples, semantic notes, and links to related rules. Productions, syntax diagrams, and indexes can be auto-generated from grammar source, while explanations and guides still require editorial authoring. Validating examples with the parser, managing language versions, keeping anchors stable, and recording migrations when syntax changes keep documentation synchronized with the actual language.
