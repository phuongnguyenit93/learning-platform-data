# Lexicon and Grammar

A DSL (*Domain-Specific Language*) needs a consistent representation so users can describe concepts and operations in its domain. Two foundational components shaping the form of a language are its **lexicon** and **grammar**.

- **Lexicon** defines the symbolic units recognized by the language: keywords, names, numbers, strings, operators, delimiters, and other tokens.
- **Grammar** defines how those units combine into valid expressions, declarations, statements, and programs.

Lexicon and grammar form the syntactic layer of a DSL. They should be designed around domain concepts, target users, and how tools process programs. Good syntax helps writers express intent clearly, readers understand structure, and tools report errors at the right location.

## 1. Lexicon of a DSL

The lexicon is the set of syntactically meaningful units that a lexer (*lexical analyzer*) recognizes in source text. When reading a DSL file, the lexer typically groups characters into tokens and attaches position information for downstream processing steps.

For example, given a hypothetical statement:

```text
select name, salary from employees where salary > 50000
```

The lexer might produce the token stream:

```text
KEYWORD("select")
IDENTIFIER("name")
COMMA(",")
IDENTIFIER("salary")
KEYWORD("from")
IDENTIFIER("employees")
KEYWORD("where")
IDENTIFIER("salary")
OPERATOR(">")
NUMBER("50000")
```

Token names here are illustrative. A real lexer may use dedicated token types, storing converted literal values and source positions.

### 1.1. Characters and Character Rules

Before defining tokens, a language must specify which characters are allowed and how they are handled. Common decisions include:

- Are Unicode letters permitted in identifiers, or only unaccented ASCII Latin letters?
- Are names case-sensitive?
- Can underscores or digits appear in names?
- Are spaces, tabs, and newlines significant, or merely separators?
- What symbols start and end comments?
- Do strings support escapes like `\n`, `\t`, `\\`, or escaped quotes?

These rules directly affect readability and consistency of the DSL. If left unspecified, two tools may interpret the same file differently.

### 1.2. Keywords

Keywords are reserved words used to denote language constructs or operations. For example:

```text
from
where
select
sort
pipeline
source
transform
```

Keywords help readers recognize the role of each part of a program. When choosing keywords, prefer short words familiar to the domain with consistent meanings.

An important decision is whether keywords may also be used as identifiers. If `select` is a reserved keyword, users cannot name a variable or field `select` without an escape mechanism. Some languages reserve keywords only in specific contexts, reducing name collisions at the cost of a more complex parser.

### 1.3. Identifiers

An identifier is a name chosen by the author to reference an object in the program, such as a variable, field, table, function, resource, or rule.

For example:

```text
employeeName
monthly_salary
customer
normalizeDate
```

An identifier rule needs to define:

- Allowed starting characters.
- Allowed subsequent characters.
- Whether identifiers are case-sensitive.
- Whether Unicode, hyphens, or dots are permitted.
- Whether names can collide with keywords.
- Whether scope and duplicate-name rules are handled at syntax or semantic level.

Do not pack too much meaning into name formatting. For example, whether a name starting with `tmp_` indicates a temporary variable can be a naming convention rather than a grammar rule.

### 1.4. Literals and Constant Values

A literal is a way of writing a value directly in a program. Common types include:

| Literal Type | Example | Meaning |
|---|---|---|
| Integer | `42`, `-7` | Whole number value |
| Decimal | `3.14`, `0.25` | Value with a fractional part |
| String | `"hello"` | Text data |
| Boolean | `true`, `false` | True or false value |
| Null/empty | `null` | Absence of value, if supported by the DSL |
| Date | `2026-11-15` | Date in a domain-specified format |

A DSL can define domain-specific literals, such as currencies, measurement units, durations, or resource addresses. When doing so, define how values are parsed, normalized, and validated.

For example, `10 USD` and `10 VND` should not be treated as the same amount of money. The unit is part of the domain value, so grammar and semantic analysis must cooperate to represent it properly.

### 1.5. Operators and Delimiters

Operators represent computations or relationships, such as:

```text
+  -  *  /       // arithmetic
==  !=  <  >     // comparison
and  or  not     // logical
->               // transition or mapping
```

Delimiters define boundaries between components:

```text
( )   { }   [ ]   ,   :   ;   .
```

A declarative DSL might use curly braces to group resource properties. A query DSL might use commas to separate fields. A workflow DSL might use arrows to represent sequencing or dependencies.

Operators and delimiters should be chosen consistently. If the same symbol serves multiple purposes, the grammar must provide sufficient context to disambiguate them.

### 1.6. Comments and Whitespace

Comments allow writers to explain intent or leave notes in a DSL file. A language may use single-line comments like `# note` or `// note`, multi-line comments like `/* ... */`, or no comments at all.

Whitespace can be handled in two ways:

- **Structurally insignificant:** whitespace only separates tokens; a newline acts like a space.
- **Structurally significant:** indentation or newlines determine block scope, as in indentation-sensitive languages.

If indentation defines blocks, the lexer must track indentation levels and emit corresponding tokens such as `INDENT` and `DEDENT`. Rules for tabs versus spaces must be clearly defined to prevent discrepancies across editors.

## 2. Tokens and the Lexical Analysis Process

A token is the output unit of a lexer. A token usually contains at least a token type and its text or parsed value. To support diagnostics, tokens also commonly store start and end positions in source.

An illustrative data structure:

```java
record SourcePosition(int line, int column, int offset) {}

record Token(
    TokenType type,
    String lexeme,
    Object literalValue,
    SourcePosition start,
    SourcePosition end
) {}
```

`lexeme` is the original source slice producing the token; `literalValue` can hold the converted value, such as an unescaped string or parsed number. The exact representation depends on the language and implementation.

### 2.1. How Does a Lexer Work?

A lexer typically reads source left-to-right, recognizing tokens according to defined rules. The basic flow:

1. Skip whitespace and comments if they are syntactically insignificant.
2. Inspect the leading character to select token categories that can start at that position.
3. Consume further characters until the token is complete.
4. Classify the token and convert the literal if needed.
5. Attach source location and pass the token to the parser.
6. Report a lexical error if an unclassifiable character sequence is encountered.

For example, when a lexer sees `>=`, it must recognize it as a single operator rather than two tokens `>` and `=`. Thus, many lexers use the **maximal munch** (longest match) rule: choose the longest valid token at the current position.

### 2.2. Regular Expressions in a Lexer

Some token categories can be described with regular expressions. For example, a simple identifier can use:

```regex
[A-Za-z_][A-Za-z0-9_]*
```

An unsigned integer:

```regex
[0-9]+
```

A double-quoted string, at a simple illustrative level:

```regex
"([^"\\]|\\.)*"
```

These expressions are only rules for token recognition. They do not replace the full DSL grammar. Regex fits local patterns like names, numbers, and strings; nested structures such as parenthesized expressions or declaration blocks generally require a parser.

### 2.3. Token Conflicts

A character sequence can match multiple token rules. For example, `where` matches the identifier rule and is also a keyword. Lexers typically resolve this by rule priority or by scanning an identifier first and looking it up in a keyword table.

Operators can also share prefixes: `=`, `==`, `=>`. The maximal munch rule generally ensures `==` or `=>` is recognized properly.

If a language has *contextual keywords*, the lexer can emit an identifier token and let the parser determine its role based on position. This is flexible but increases parser and error-message complexity.

## 3. Grammar of a DSL

Grammar defines how tokens combine into valid constructs. A grammar typically consists of:

- **Terminals:** concrete tokens produced by the lexer, such as `SELECT`, `IDENTIFIER`, `NUMBER`, `LBRACE`.
- **Nonterminals:** names representing larger constructs, such as `Expression`, `Statement`, `Declaration`.
- **Production rules:** rules specifying which terminals or nonterminals a nonterminal can expand into.
- **Start symbol:** the starting symbol representing a complete program.

For example, a grammar might state that a program consists of multiple statements, a statement can be a declaration or an expression, and an expression can contain operators.

### 3.1. EBNF and Writing Rules

EBNF (*Extended Backus–Naur Form*) is a common notation for describing grammars. Some common symbols:

| Symbol | Common Meaning |
|---|---|
| `=` or `::=` | Is defined as |
| `|` | Choice among alternatives |
| `[ ... ]` | Optional component |
| `{ ... }` | Zero or more repetitions |
| `( ... )` | Grouping of components |
| `"..."` | Literal text terminal |
| `;` | Ends a rule in some EBNF variants |

EBNF notation has multiple variants across documents and tools. When using it in a project, specify the exact conventions so readers understand brackets, repetition, and terminal notation accurately.

### 3.2. Example Grammar for a Small Query DSL

Suppose a DSL lets users write queries structured as:

```text
from employees
where salary > 50000
select name, salary
```

A simple EBNF grammar might be:

```ebnf
Program        = Query, { Query } ;
Query          = "from", Identifier,
                 [ "where", Expression ],
                 "select", FieldList ;
FieldList      = Identifier, { ",", Identifier } ;
Expression     = Comparison ;
Comparison     = Operand, [ CompareOperator, Operand ] ;
Operand        = Identifier | Number | String ;
CompareOperator = "==" | "!=" | ">" | ">=" | "<" | "<=" ;
Identifier     = Letter, { Letter | Digit | "_" } ;
Number         = Digit, { Digit } ;
String         = '"', { StringCharacter }, '"' ;
```

This grammar only illustrates high-level structure. A real implementation must fully specify string escapes, negative numbers, decimals, comments, keyword collisions, statement terminators, and multi-condition expressions.

### 3.3. Grammar Describes Structure, Not All Meaning

A grammar can specify that `from` must be followed by an identifier. However, it cannot by itself know whether that table name exists in the schema. A grammar might accept `salary > "high"` if operands are broadly defined, whereas semantic analysis detects that numeric and string types are incompatible.

Therefore, distinguish between:

- **Syntax:** does the token stream form a valid structure?
- **Semantics:** does that structure have valid meaning under domain rules?

Do not try to force every business rule into the grammar. Conditions depending on schemas, system state, permissions, or runtime data usually belong in semantic checking or execution steps.

## 4. Expression Structure and Operator Precedence

A DSL with expressions typically needs explicit rules for operator grouping. For example:

```text
price + quantity * tax
```

If multiplication has higher precedence than addition, the expression is interpreted as:

```text
price + (quantity * tax)
```

Without precedence rules or parentheses, expressions can be ambiguous or interpreted inconsistently across tools.

### 4.1. Stratifying Grammar by Precedence

A common approach is creating a separate nonterminal for each precedence level:

```ebnf
Expression = Additive ;
Additive   = Multiplicative, { ("+" | "-"), Multiplicative } ;
Multiplicative = Unary, { ("*" | "/"), Unary } ;
Unary      = [ "-" | "not" ], Primary ;
Primary    = Number
           | Identifier
           | "(", Expression, ")" ;
```

In this example, `Multiplicative` sits inside `Additive`, so multiplication and division are parsed before addition and subtraction. `Primary` permits parenthesized sub-expressions.

### 4.2. Associativity

Precedence determines which operator groups first; associativity determines how operators at the same level group.

For example, subtraction is typically left-associative:

```text
a - b - c
```

is interpreted as:

```text
(a - b) - c
```

Assignment in many languages is right-associative:

```text
a = b = c
```

is interpreted as:

```text
a = (b = c)
```

Do not rely on intuition to guess. The grammar or language specification must explicitly document precedence and associativity for every operator.

### 4.3. Unary, Binary Operators, and Function Calls

Unary operators take one operand, such as `-x` or `not enabled`. Binary operators take two operands, such as `a + b` or `x > 10`. A DSL can also support function calls, property access, array indexing, and ternary operators.

Each form needs syntax and precedence rules. If a DSL has many expression kinds, describe them with clear grammar rules instead of writing one overly broad rule and handling every case via obscure conditions inside the parser.

## 5. Recursion and Nested Structures

Grammars for expressions and nested constructs are often recursive. For example, a parenthesized expression can contain another expression; a block can contain declarations or nested blocks.

A simple grammar for blocks:

```ebnf
Block       = "{", { Statement }, "}" ;
Statement   = Declaration | Assignment | IfStatement ;
IfStatement = "if", Expression, Block,
              [ "else", Block ] ;
```

The `Block` rule contains `Statement`, and `IfStatement` contains `Block`. This recursive structure allows nested blocks to be represented.

Recursion lets a grammar describe flexible constructs, but the parser must properly handle brackets, terminators, and missing components. For large languages, consider depth limits or safeguards against overly large inputs causing excessive resource consumption.

## 6. Grammar Classes and Choosing a Parser

Not every grammar suits every parsing algorithm. Common families include:

### 6.1. LL Grammars and Recursive Descent

Recursive descent parsers usually have functions corresponding to nonterminals. This approach is easy to understand and control when the grammar is not overly complex. Many handwritten parsers use a fixed number of lookahead tokens to pick a branch.

LL is a family of parsing techniques that reads input left-to-right and builds a leftmost derivation. An LL(k) grammar requires a finite lookahead of `k` tokens to choose a branch. If a grammar has left recursion or hard-to-distinguish alternatives, transform the grammar or use a different technique.

### 6.2. LR Grammars and Generated Parsers

LR parsers read input left-to-right and build a rightmost derivation in reverse. LR parsers handle many natural expression grammars more directly than simple recursive descent, though they usually require a parser generator tool and familiarity with how it reports errors.

Parser generators take a grammar and generate a parser. They reduce handwritten parsing boilerplate, though the team still needs to understand grammar conflicts, operator precedence, error recovery strategies, and AST construction.

### 6.3. PEG and Parsing Expression Grammars

PEG (*Parsing Expression Grammar*) describes syntax via prioritized parsing expressions. In PEG, choice order is significant: the parser tries the first branch, and if it succeeds, it does not backtrack to try subsequent branches.

PEG can be convenient when building parsers for small or medium DSLs, but designers must understand how ordered choice affects recognition. A PEG grammar can yield different results than a similar CFG grammar if branch order changes.

### 6.4. Context-Free Grammars (CFG)

Context-Free Grammars (*CFG*) describe structure using production rules where the left-hand side is typically a single nonterminal. CFG is the theoretical foundation for many parsers and grammar notations.

Not all constraints of a DSL can be expressed cleanly in a CFG. For instance, checking that a variable is declared, validating field types, or ensuring a resource appears only once typically requires semantic checks and state outside the grammar.

## 7. Ambiguity and Conflicts in Grammars

A grammar is *ambiguous* if the same token sequence can have more than one parse tree under that grammar.

For example:

```text
a + b * c
```

If the grammar does not specify precedence, two groupings are possible:

```text
(a + b) * c
a + (b * c)
```

The two trees can produce different results. A DSL must specify clear precedence or require parentheses to prevent ambiguity.

### 7.1. Shift/Reduce and Reduce/Reduce Conflicts

In some LR parsers, a grammar can cause conflicts:

- **Shift/reduce:** the parser cannot decide whether to consume the next token or complete the current production.
- **Reduce/reduce:** the parser cannot decide which production to reduce among multiple choices.

Some conflicts can be resolved via precedence or associativity declarations. Other conflicts indicate the grammar needs redesigning for clarity.

### 7.2. Dangling Else

A classic example is nested `if` statements:

```text
if conditionA
    if conditionB
        action1
    else
        action2
```

Which `if` does `else` belong to? Many languages stipulate that `else` attaches to the nearest unmatched `if`. A DSL needs a similar rule or must require braces to group blocks explicitly.

### 7.3. Reducing Ambiguity Through Syntax Design

Common techniques include:

- Defining clear precedence and associativity.
- Using keywords or delimiters to distinguish constructs.
- Requiring parentheses in hard-to-read cases.
- Avoiding productions with long shared prefixes if the parser does not handle them well.
- Using explicit syntax for important declarations.
- Writing examples and tests for edge cases.

## 8. From Grammar to AST

A grammar describes valid token sequences; a parser transforms token sequences into a data structure. An AST is a common representation because it captures relationships between components without needing to retain every punctuation mark.

Example grammar:

```ebnf
Expression = Number, ("+" | "*"), Number ;
```

A parser can build the corresponding AST:

```text
BinaryExpression
├── operator: "+"
├── left: NumberLiteral(2)
└── right: NumberLiteral(3)
```

ASTs usually include node types such as:

- `Program`: the entire program.
- `Declaration`: declarations of resources, variables, or functions.
- `Statement`: statements or operations.
- `Expression`: computational or conditional expressions.
- `Identifier`: references to names.
- `Literal`: constant values.

Each node should have a clear structure, appropriate data types, and source position info. When the grammar changes, the AST may change accordingly; thus, consider whether the AST serves as a stable internal interface for downstream stages.

## 9. Example: Building a Service Configuration DSL

Suppose we need a small DSL to declare services:

```text
service "catalog" {
    replicas = 3
    image = "catalog:1.2"
    port = 8080
    enabled = true
}
```

### 9.1. Lexicon

Key tokens might include:

| Token | Example | Role |
|---|---|---|
| `SERVICE` | `service` | Keyword opening a service declaration |
| `STRING` | `"catalog"` | Service name or string literal |
| `LBRACE`, `RBRACE` | `{`, `}` | Open and close block |
| `IDENTIFIER` | `replicas`, `image` | Property name |
| `EQUALS` | `=` | Value assignment |
| `NUMBER` | `3`, `8080` | Numeric value |
| `BOOLEAN` | `true` | Logical value |

### 9.2. Grammar

An EBNF grammar might be:

```ebnf
Program       = { ServiceDeclaration } ;
ServiceDeclaration = "service", String, Block ;
Block         = "{", { Property }, "}" ;
Property      = Identifier, "=", Value ;
Value         = String | Number | Boolean ;
String        = QuotedString ;
Number        = Integer ;
Boolean       = "true" | "false" ;
Identifier    = Letter, { Letter | Digit | "_" } ;
```

### 9.3. Semantic Checking

After the parser creates the AST, a validator can check:

- `replicas` must be a positive integer.
- `image` must be a non-empty string.
- `port` must fall within the range allowed by the domain.
- `enabled` must be a boolean.
- Property names must not repeat if the DSL forbids duplicate declarations.
- A service must include all required fields.

Conditions such as literal types can be partially expressed in the grammar, while numeric bounds, requiredness, and uniqueness typically belong to the semantic phase. Separating the two keeps the grammar understandable and lets domain rules evolve independently.

## 10. Designing a Lexicon and Grammar Fit for the Domain

A good DSL is not merely technically correct—it also helps users express intent naturally. When designing syntax, start from common concepts and operations in the domain.

### 10.1. Choose Keywords from Business Language

Names like `service`, `replicas`, `source`, `transform`, `approve`, or `ship` are intuitive if they mirror vocabulary domain users already speak. Avoid introducing multiple synonymous keywords for the same action because they increase documentation and parser complexity.

### 10.2. Keep Syntax Consistent

If one declaration uses `name = value`, similar declarations should follow the same rule. If one block opens with `{`, blocks of the same kind should have a consistent closing rule. Consistency helps users predict new syntax from what they already learned.

### 10.3. Balance Conciseness and Explicitness

Terse syntax reduces typing, but dropping too many structural cues can make programs hard to read or ambiguous. Explicit syntax generally fits critical configurations where readability and error detection carry high value.

### 10.4. Consider Extensibility

If the DSL will add new resource types, operators, or statements, the grammar should have a sensible extension structure. However, avoid over-generalizing syntax before the domain needs it. Every added construct increases parser, documentation, testing, and compatibility costs.

### 10.5. Define Formatting Conventions

A formatter and style guide should standardize indentation, newlines, spacing, commas, and terminators. Having a canonical formatter prevents teams from debating layout and reduces noisy diffs in version control.

## 11. Error Messages and Syntax Recovery

No grammar can completely prevent user input errors. A DSL tool must report errors clearly enough for authors to know what is wrong and where to fix it.

Example error:

```text
service "catalog" {
    replicas = "three"
    port = 8080
```

The parser can detect the missing `}` at the end of the file. The semantic analyzer can detect that `replicas` expects an integer but received a string.

A good error message should state:

- File, line, and column where the error occurred.
- The offending token or value.
- The expected construct or value type.
- A fix suggestion if one can be determined reliably.

For example:

```text
config.dsl:2:16: expected an integer for property "replicas", found string "three"
```

### 11.1. Error Recovery

A parser can stop at the first error or attempt recovery to keep parsing and report multiple errors in one pass.

A common strategy is skipping tokens until reaching a *synchronization point* such as a semicolon, block closing brace, or keyword starting a new declaration. This allows the parser to resume and catch additional errors later in the file.

Recovery requires care: if the parser mispredicts the structure, it can cascade false errors. For configuration DSLs, stopping at the first syntax error is sometimes clearer; for IDEs, partial recovery helps keep autocomplete and diagnostics working.

## 12. Testing the Lexicon and Grammar

The grammar and lexer are part of the language specification, so they must be tested with representative inputs.

### 12.1. Token Tests

Test valid names, numbers, strings, escapes, comments, shared-prefix operators, Unicode, and whitespace. Include edge cases like unclosed strings, unexpected characters, or malformed numbers.

### 12.2. Grammar Tests

For each major production, prepare at least one valid example and invalid examples. Test nested constructs, declaration order, optional elements, and multi-operator expressions.

### 12.3. Precedence and Associativity Tests

Examples to verify:

```text
a + b * c
(a + b) * c
a - b - c
not active and enabled
```

Do not just verify the parser accepts the string; verify that the resulting AST groups expressions strictly as specified.

### 12.4. Error and Source Location Tests

Invalid inputs should emit proper diagnostics without hanging the tool or dumping raw stack traces. Verify accurate line/column positions, especially around Unicode, tabs, multi-line comments, and escaped strings.

### 12.5. Grammar Compatibility Tests

When modifying the grammar, run existing DSL programs to catch unexpected regressions. If old syntax is deprecated or removed, define versioning, deprecation notices, and a migration path.

## 13. Versioning Lexicon and Grammar

A DSL can evolve over time: adding keywords, operators, literals, or constructs; changing how a statement is interpreted; or removing legacy syntax. Each change can affect stored programs.

Key principles:

- **Add syntax backward-compatibly:** avoid turning a previously valid string into a different construct without warning.
- **Leave headroom for new keywords:** if any name can collide with keywords, adding new keywords can break existing code.
- **Version the language:** DSL files or runtimes can explicitly specify which grammar version applies.
- **Provide deprecation and migration:** warn before dropping legacy syntax and supply an upgrade path.
- **Test legacy programs:** maintain a corpus of real DSL samples to detect parser and AST regressions.

Changing a grammar is not just changing the parser. It also affects formatters, syntax highlighting, documentation, validators, IDEs, and code generators.

## 14. Common Mistakes

**Confusing lexicon with grammar.** Keywords and tokens belong to the lexicon; how tokens combine into statements belongs to the grammar. The two are related but have distinct responsibilities.

**Using regex to parse the whole language.** Regex can match tokens, but nested structures and complex expressions generally require a stateful parser and an explicit grammar.

**Packing all business rules into the grammar.** Grammar should describe structure. Rules depending on schemas, types, permissions, or runtime state usually belong in semantic analysis or runtime.

**Omitting operator precedence.** Expressions can be interpreted in multiple ways. Define precedence, associativity, or require parentheses.

**Discarding source locations.** When ASTs omit source positions, post-parse error messages struggle to point to the exact snippet users need to fix.

**Adding keywords without checking existing names.** A previously valid name can accidentally become a keyword and break parsing of legacy programs.

**Overly terse syntax or too many exceptions.** A language becomes hard to learn if the same construct has many ways to be written or one symbol carries unclear overloaded meanings.

## 15. Key Takeaways

- The lexicon defines tokens such as keywords, identifiers, literals, operators, and delimiters.
- The lexer reads characters, recognizes tokens, and attaches source positions.
- The grammar specifies how tokens combine into expressions, statements, and programs.
- EBNF is a common notation for expressing production rules, alternatives, optional elements, and repetitions.
- Precedence and associativity determine how expressions are grouped.
- The parser builds the AST; semantic analysis checks names, types, and domain rules that grammar cannot determine from syntax alone.
- A DSL needs position-aware error messages, grammar tests, and compatibility management when lexicon or grammar changes.

## 16. Self-Check Questions

1. How do lexicon and grammar differ in their responsibilities within a DSL?
2. What tokens does a lexer produce when scanning `select name from employees`?
3. Why is the maximal munch rule useful when recognizing operators `=`, `==`, and `=>`?
4. In EBNF, what do square brackets and curly braces typically denote?
5. Why might a grammar accept a statement that semantic analysis still rejects?
6. How do precedence and associativity differ? Illustrate using addition and subtraction.
7. What structures does a recursive grammar help express? Give an example of nested blocks.
8. What problems can an ambiguous grammar cause for ASTs and execution?
9. Why is it important to preserve source locations in tokens or AST nodes?
10. How can adding a new keyword affect legacy DSL programs?
