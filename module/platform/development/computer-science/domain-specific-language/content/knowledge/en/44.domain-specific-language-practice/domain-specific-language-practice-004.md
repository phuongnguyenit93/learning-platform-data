# Designing Syntax for a DSL

Syntax is the part users see and write directly when using a DSL (*Domain-Specific Language*). It determines how expressions, statements, declarations, data, and business structures are represented. Good syntax helps users express intent accurately, read programs back easily, and spot errors quickly.

**Syntax design** is the process of choosing symbols, keywords, statement structures, combination rules, and program organization to represent domain concepts. This work includes both lexical syntax such as identifiers, literals, and comments, and grammar syntax such as expressions, statements, blocks, and declarations.

For example, the same discount rule can be represented in several ways:

```text
if order.total >= 1000000 then order.discount = 0.1
```

Or:

```text
rule "large-order-discount" {
    when order.total >= 1000000
    then order.discount = 0.1
}
```

Or in declarative form:

```text
discount "large-order" {
    threshold: 1000000
    rate: 10%
}
```

Each approach has different strengths. The first syntax is concise, the second clearly shows condition and action, and the third is close to business configuration. The choice should be based on goals, users, complexity, and how the DSL will be extended.

## 1. Goals of syntax design

A DSL usually has a specific user group and domain. Syntax should help them express their work naturally, yet remain precise enough for the parser and runtime to interpret unambiguously.

Key goals:

- **Readability:** programs are easy to read and review.
- **Writability:** users can write without memorizing too many symbols.
- **Consistency:** the same concept is written following the same rule.
- **Unambiguity:** a valid program has a clear parse.
- **Error locality:** errors are detected close to the causing location.
- **Extensibility:** features can be added without breaking old structures.
- **Toolability:** supports formatters, editors, completion, and source mapping.
- **Domain fit:** vocabulary and structure reflect business concepts.
- **Compatibility:** syntax changes can be versioned and migrated.

Not all goals can be maximized simultaneously. For instance, very terse syntax can be hard to read; very explicit syntax can be verbose. Design must balance according to users and program types.

## 2. Starting from the domain and users

Before choosing symbols, identify who will write the DSL and what tasks they are solving.

Users may be:

- Developers integrating the DSL into an application.
- Domain experts writing rules.
- Data analysts creating queries.
- Operators configuring workflows.
- Administrators managing policies.
- End users editing simple templates.

Each group has a different familiarity with programming. A DSL for developers may use expressions, generic types, and function calls. A DSL for domain experts may favor declarative blocks, domain vocabulary, and form-based editing.

### Task analysis

Collect common tasks:

- Writing a condition.
- Combining multiple conditions.
- Declaring variables.
- Calling functions.
- Defining rules.
- Handling exceptions.
- Importing modules.
- Configuring outputs.
- Reading errors and fixing source.

From each task, create short examples. Frequently occurring constructs should have convenient, consistent syntax.

## 3. Choosing a syntax style

Some common styles.

### Expression-oriented syntax

Fits when the DSL mainly describes formulas or calculations:

```text
price * quantity * (1 - discountRate)
```

The advantage is brevity and ease of composition with the host language. The limitation is difficulty representing workflows or multi-step stateful logic.

### Statement-oriented syntax

Fits when there are sequences, assignments, and control flow:

```text
let total = price * quantity
if total > limit {
    approve()
}
```

### Declarative block syntax

Fits rules, policies, and configurations:

```text
policy "refund" {
    condition: order.status == "delivered"
    within: 30 days
    result: "eligible"
}
```

### Tabular syntax

Fits when users need to see many combinations of conditions and results:

```text
decision-table "discount" {
    columns: [customerTier, orderTotal]
    rows:
      ["gold", 1000000] => 0.10
      ["silver", 2000000] => 0.05
}
```

### Pipeline syntax

Fits transformations or chained data processing:

```text
orders
    |> filter(order.total > 100000)
    |> groupBy(order.region)
    |> sum(order.total)
```

A DSL can combine multiple styles, yet needs consistent rules so users do not have to learn multiple ways to express the same concept.

## 4. Vocabulary and naming conventions

Syntax starts from tokens: keywords, identifiers, operators, literals, delimiters, and comments.

### Keywords

Keywords are words reserved for language constructs like if, rule, function, match, or import.

Decide whether keywords are:

- **Reserved:** cannot be used as identifiers.
- **Contextual:** carry special meaning only in a specific grammar position.

Reserved keywords keep the parser simple but shrink the user's namespace. Contextual keywords are more flexible but can complicate the grammar.

### Identifiers

Identifiers need rules for:

- Starting characters.
- Subsequent characters.
- Unicode.
- Case sensitivity.
- Normalization rules.
- Reserved words.
- Naming conventions.

For example, the DSL might use camelCase for variables and PascalCase for types, or let users choose while the formatter normalizes.

### Naming consistency

If one construct uses when/then, do not use condition/action for the same meaning elsewhere without good reason. Keywords need stable, predictable semantics.

## 5. Literals and value representation

Literals are values written directly in source.

Common types:

```text
42
3.1415
true
false
"hello"
'text'
null
[1, 2, 3]
{ name: "Ada", active: true }
```

Determine:

- Do integer literals support decimal, hexadecimal, or binary?
- Are numeric separators allowed?
- Do decimals have suffixes or scales?
- Do strings use single quotes, double quotes, or both?
- Which escape sequences are supported?
- How are multiline strings written?
- What formats do date/time literals use?
- How do collection literals distinguish lists and sets?
- Do object literals allow unquoted keys?

### Numeric literals

Examples:

```text
1000
1_000
0xFF
12.50
1.25e3
```

If multiple forms are supported, the parser and formatter must agree on display conventions. For financial DSLs, Decimal literals need clear semantics for precision and rounding.

### String literals

String syntax needs to define escapes for quotes, newlines, tabs, Unicode, and backslashes. If raw strings or template strings are supported, avoid ambiguity with other delimiters.

## 6. Operators and symbols

Operators express computations or relationships.

Common groups:

- Arithmetic: +, -, *, /, %.
- Comparison: ==, !=, <, <=, >, >=.
- Logical: and, or, not.
- Assignment: =, +=.
- Membership: in.
- Null handling: ??, ?.
- Pipeline: |>.
- Range: .. or ..=.

Do not pick symbols merely for brevity. Operators must be readable, avoid conflicting with other tokens, and fit the domain.

### Word operators and symbolic operators

Compare:

```text
isActive and hasPermission
```

with:

```text
isActive && hasPermission
```

The keyword and is easy to read for business users. The symbol && is familiar to developers. A DSL can support one or both, though if both are supported they must be precisely defined and the formatter should choose one canonical form.

## 7. Precedence and associativity

When an expression has multiple operators, the parser must know which operator groups first.

Example:

```text
2 + 3 * 4
```

If multiplication has higher precedence than addition, the result is 14.

Associativity determines how operators of equal precedence group:

```text
20 - 5 - 2
```

If subtraction is left-associative, the expression is (20 - 5) - 2 and evaluates to 13. If right-associative, the result differs.

A precedence table might be:

| Level | Operator | Associativity |
|---:|---|---|
| High | Function call, member access | Left |
|  | Unary +, -, not | Right |
|  | *, /, % | Left |
|  | +, - | Left |
|  | <, <=, >, >= | Non-associative or per policy |
|  | ==, != | Non-associative or per policy |
|  | and | Left |
| Low | or | Left |

The actual table must match the DSL grammar. Do not let the same operator have different precedence in unclear contexts.

### Parentheses

Parentheses allow users to express explicit grouping:

```text
(2 + 3) * 4
```

Support parentheses consistently in expressions and avoid giving them unrelated meanings in other constructs.

## 8. Grammar and statement structure

Grammar defines how tokens combine into programs.

A small grammar might start from:

```text
Program     ::= Statement*
Statement   ::= LetStatement | IfStatement | ExpressionStatement
LetStatement ::= "let" Identifier "=" Expression
IfStatement ::= "if" Expression Block ("else" Block)?
Block       ::= "{" Statement* "}"
```

The grammar should reflect decided syntax and should not cram all semantics into the parser. Rules about name existence, type compatibility, or permissions normally belong to semantic analysis.

### Expression grammar

Expression grammar must handle precedence and associativity. Precedence climbing, Pratt parsers, or stratified operator-level grammars can be used.

### Statement grammar

Statements typically have side effects or control flow. Distinguish expressions that return values from statements that only perform actions if that distinction matters to the type system.

## 9. Delimiters and block structure

A DSL can use braces, indentation, or closing keywords for blocks.

### Braces

```text
if condition {
    approve()
} else {
    reject()
}
```

The advantage is clear structure and low whitespace sensitivity. The drawback is that many braces can make code verbose.

### Indentation-sensitive syntax

```text
if condition:
    approve()
else:
    reject()
```

The advantage is closeness to natural layout and fewer braces. The drawback is that the lexer must handle INDENT/DEDENT, tabs, and spaces.

### Keyword delimiters

```text
if condition then
    approve()
else
    reject()
end
```

This approach is explicit yet can become verbose with deep nesting.

Choose one primary block model and define rules for newlines, semicolons, indentation, and empty blocks clearly. Mixing multiple models without consistent rules makes the parser hard for users to predict.

## 10. Whitespace, newlines, and semicolons

Decide whether whitespace is significant or merely separates tokens.

Questions:

- Do newlines terminate statements?
- Are semicolons required?
- Are multiple statements allowed on one line?
- How are continuation lines recognized?
- Are tabs and spaces equivalent?
- Do blank lines carry meaning?
- Do comments affect newline handling?

Example:

```text
let total = price * quantity
let tax = total * 0.1
```

If newlines terminate statements, the parser needs continuation rules when an expression spans multiple lines.

Never let an arbitrary newline change semantics if users might reformat code without realizing it.

## 11. Comments and documentation syntax

Comments explain intent without affecting execution.

Common styles:

```text
// Single-line comment

# Shell-style comment

/*
   Multi-line comment
*/
```

Supporting every style is unnecessary. Choose one consistent convention and determine whether comments can nest.

Documentation comments can attach to declarations:

```text
/// Calculates shipping fee by region.
function shippingFee(order: Order): Money {
    ...
}
```

If documentation comments are supported, define how comments bind to declarations and how API references are generated.

## 12. Syntax for declarations, functions, and modules

A DSL may need declarations for variables, functions, types, modules, or rules.

Example:

```text
let taxRate: Decimal = 0.1

function finalPrice(base: Decimal): Decimal {
    return base * (1 + taxRate)
}

module pricing {
    export function quote(order: Order): Money {
        ...
    }
}
```

Maintain consistency on:

- Order of names, types, and parameters.
- Parameter separators.
- Required/default arguments.
- Return types.
- Visibility.
- Export/import.
- Generic parameters.
- Annotations or metadata.
- Expression bodies vs. block bodies.

If the DSL is purely for configuration, full functions or modules may not be needed. Avoid adding constructs merely because general-purpose programming languages have them.

## 13. Syntax for domain constructs

A DSL can have specialized constructs such as rules, workflows, queries, or policies.

Rule example:

```text
rule "high-risk-order" {
    when order.riskScore >= 80
    then requireManualReview()
}
```

Workflow example:

```text
workflow "refund" {
    start
    validate request
    approve by role("supervisor")
    execute refund
}
```

Query example:

```text
from orders
where total >= 1000000
select customerId, total
order by total desc
```

Domain constructs should highlight important concepts and reduce boilerplate. Yet semantics must stay clear: execution order, default behavior, error paths, permissions, and output types.

## 14. Syntax for types and schemas

If the DSL has a type system, syntax must describe types clearly without introducing excessive noise.

Example:

```text
type Customer {
    id: UUID
    name: String
    creditLimit: Decimal?
}
```

Specify how to write:

- Primitive types.
- Optional and nullable types.
- Generic types.
- Unions and intersections.
- Records and tuples.
- Enums.
- Function types.
- Type aliases.
- Constraints like min/max or patterns.

Do not let the same `?` symbol carry multiple hard-to-distinguish meanings, such as both optional field and nullable type without clear rules.

## 15. Syntax for pattern matching and destructuring

Pattern matching helps handle multiple data shapes structurally.

Example:

```text
match result {
    case Success(value) => process(value)
    case Failure(error) => report(error)
}
```

Determine:

- Must patterns be exhaustive?
- In what order are cases evaluated?
- Are guard conditions supported?
- How are wildcard patterns written?
- Does destructuring introduce new bindings?
- Can patterns call functions?
- Are duplicate or unreachable patterns allowed?

Syntax should clarify the difference between pattern binding and expression comparison.

## 16. Annotations and metadata

Annotations can supply metadata without altering the core structure.

Example:

```text
@Deprecated(replacement = "dateFromParts")
function legacyDate(year, month, day)

@RequiresRole("finance-manager")
rule "approve-expense" {
    ...
}
```

Specify which declarations annotations apply to, annotation ordering, argument passing, and which annotations the compiler validates.

Do not use annotations to hide major semantics. If behavior is important, express it via clear, documented constructs or metadata.

## 17. Error recovery and diagnostics

Syntax design must account for incomplete or erroneous user input.

Example:

```text
rule "discount" {
    when order.total >=
    then outcome "discount"
}
```

The parser should emit diagnostics near the error location and continue analyzing subsequent parts if possible.

A good diagnostic usually includes:

- Stable error code.
- Severity.
- Source range.
- Expected token or construct.
- Actual token if helpful.
- Fix suggestions when well-founded.
- Enough context for the editor to display.

Error recovery must avoid producing a cascade of errors from a single root mistake. If a closing block delimiter is missing, the parser can synchronize at the next keyword or delimiter according to designed rules.

## 18. Syntax and tooling

Syntax is used not only by the parser. It is also used by:

- Syntax highlighting.
- Auto-completion.
- Formatters.
- Language servers.
- Go to definition.
- Symbol renaming.
- Refactoring.
- Debuggers.
- Source maps.
- Documentation generators.

Overly context-dependent syntax can be hard to highlight or complete. Constructs with many equivalent forms can make it hard for a formatter to produce canonical output.

### Formatter

A formatter should produce a standard layout:

- Indentation.
- Spaces around operators.
- Line breaks.
- Quote style.
- Trailing commas.
- Ordering if semantics permit.
- Necessary parentheses.

A formatter must never alter semantics. When multiple valid forms exist, a formatter reduces unnecessary diffs in code reviews.

## 19. Unicode and identifiers

A DSL may allow Unicode identifiers to support domains or natural languages. Specify:

- Which characters are valid at the start and middle of an identifier.
- Whether Unicode is normalized.
- Whether identifiers are case-sensitive.
- Whether accented characters are allowed.
- How confusable characters are handled.
- Whether source offsets are measured in bytes, code points, or UTF-16 units.
- Whether the formatter and language server follow the same convention.

Example:

```text
let kháchHàng = customer
let giáTrị = 100
```

Unicode identifiers can improve experience for some groups, yet introduce risks of visually similar characters. For high-security DSLs, consider warning on confusable identifiers or restricting script mixing.

## 20. Syntax evolution and compatibility

Once released, syntax becomes a contract that existing programs depend on.

When making changes, consider:

- Does a new keyword collide with old identifiers?
- Does a new operator alter precedence?
- Does the new grammar parse old source differently?
- Does the formatter rewrite output en masse?
- Is a new language version needed?
- Is there a migration tool?
- Is there a deprecation window?

### Contextual keywords

One way to reduce breaking changes is using contextual keywords instead of reserved keywords where appropriate. However, this increases parser complexity and can make error messages harder to understand.

### Language version

Source can be tagged with a language version:

```text
language "2.5"

rule "discount" {
    ...
}
```

The compiler can select the matching grammar and semantics. Define a default version for new source and how source missing version metadata is handled.

## 21. Syntax and security

Syntax can enable or restrict program capabilities.

Questions:

- Is dynamic evaluation permitted?
- Can arbitrary functions be called?
- Are there constructs accessing the filesystem or network?
- Can identifiers point to arbitrary classes or modules?
- Can string interpolation execute expressions?
- Are macro expansions bounded?
- Does the parser limit input depth and size?

A safe DSL typically exposes only necessary constructs and lets the host control capabilities. Syntax should not inadvertently open reflection or arbitrary code execution.

The parser must also guard against oversized or deeply nested inputs causing stack overflows and denial of service.

## 22. Comparing syntax design alternatives

When multiple options exist, document trade-offs clearly.

Example of choosing block syntax:

| Criterion | Braces | Indentation | End keyword |
|---|---|---|---|
| Ease of parsing | Usually easy | Needs lexer indent handling | Relatively easy |
| Visual nesting | Clear via braces | Clear via indentation | Clear via end |
| Whitespace sensitivity | Low | High | Low |
| Multi-line writing | Good | Good | Can be verbose |
| Editor support | Widespread | Needs indent logic | Widespread |
| Missing delimiter error | Missing brace | Wrong indent | Missing end |

No single choice fits every DSL. Test with real examples, a parser prototype, and editor workflows.

## 23. Prototyping syntax before building a full compiler

A small prototype helps evaluate syntax quickly.

Process:

1. Pick 5–10 representative scenarios.
2. Write 2–3 syntax alternatives for each scenario.
3. Have users read them and explain the meaning back.
4. Identify ambiguous interpretations.
5. Write a prototype grammar.
6. Parse into a simple AST.
7. Run a formatter or pretty printer.
8. Gather feedback and update syntax.

The prototype does not need a full optimizer or runtime. The goal is testing expressiveness, readability, and parser feasibility before heavy investment.

## 24. Syntax design example for a rule engine

Suppose the domain requires describing free-shipping conditions.

### Option A: if statement

```text
if customer.segment == "gold" and order.total >= 500000 {
    shipping.fee = 0
}
```

Fits people familiar with programming. However, if priority, metadata, and multiple outcomes are needed, blocks can quickly become complex.

### Option B: rule block

```text
rule "gold-free-shipping" priority 100 {
    when customer.segment == "gold"
         and order.total >= 500000

    then {
        shipping.fee = 0
        outcome "eligible"
    }
}
```

The structure clearly highlights rule identity, priority, condition, and action.

### Option C: declarative policy

```text
shippingPolicy "gold-customer" {
    appliesTo: customer.segment == "gold"
    minimumOrder: 500000
    fee: 0
}
```

This syntax resembles configuration languages and may be easier for non-developers. However, condition expressions and extensibility need clear design.

Evaluate options via scenarios, parser prototypes, readability tests, diagnostics, and extensibility before locking down.

## 25. Common mistakes in syntax design

**Choosing syntax before understanding the domain.** The language may not fit the job. Collect scenarios and vocabulary first.

**Too many keywords.** Users struggle to memorize them and identifiers become restricted. Favor identifiers, schemas, and functions for domain concepts.

**Inconsistent operators.** The same symbol carries multiple unclear meanings. Define precedence and context explicitly.

**Unspecified associativity.** Expressions may parse differently. Publish a precedence table and test the AST.

**Implicit whitespace semantics.** A formatter could accidentally alter programs. Define newline, indentation, and continuation rules clearly.

**Arbitrarily mixing expressions and statements.** Users do not know whether a construct returns a value or causes side effects. Define types and execution semantics clearly.

**Not designing diagnostics.** The parser only emits generic syntax errors. Use source ranges, error codes, and recovery strategies.

**Not testing in an editor.** Syntax parses cleanly yet is awkward for completion and formatting. Prototype language tooling early.

**Adding reserved keywords causing breaking changes.** Old identifiers may become invalid. Consider contextual keywords and language versions.

**Overly flexible syntax.** Many equivalent ways to write the same thing complicate formatters and documentation. Define a canonical style.

**Ignoring Unicode.** Identifiers and source ranges may break. Define normalization and offset conventions.

**Not versioning syntax.** Newer compilers may interpret old source differently. Attach language versions and migration policies.

## 26. Syntax design workflow

Can be carried out in sequence:

1. Identify users, domain, and primary tasks.
2. Collect real examples and scenarios.
3. Determine common vocabulary and constructs.
4. Choose suitable expression, statement, block, table, or pipeline styles.
5. Specify identifiers, keywords, literals, and operators.
6. Design precedence, associativity, and grouping.
7. Define grammar for declarations, statements, and expressions.
8. Specify delimiters, whitespace, comments, and newlines.
9. Design type syntax and domain-specific constructs.
10. Build a parser prototype and check for ambiguity.
11. Design diagnostics and error recovery.
12. Test formatter, completion, and editor experience.
13. Verify Unicode, security, and resource limits.
14. Define language version and compatibility strategy.
15. Document examples, manuals, and migration rules.

## 27. Self-check questions

1. What is DSL syntax design and what decisions does it entail?
2. How can readability, writability, unambiguity, and extensibility conflict?
3. How do reserved keywords and contextual keywords differ?
4. Which Unicode characteristics need to be specified for identifiers?
5. What rules do numeric and string literals require?
6. When should word operators be used instead of symbolic operators?
7. How do precedence and associativity govern expression parsing?
8. What are the trade-offs between braces, indentation, and end keywords?
9. How should a grammar separate expressions, statements, and declarations?
10. Why must whitespace and newline semantics be explicitly defined?
11. How should comments and documentation syntax attach to declarations?
12. How should domain-specific constructs express metadata and execution order?
13. How should optional, nullable, and generic types be represented?
14. How does error recovery help editors and users?
15. Under what circumstances can a formatter alter semantics?
16. What security and source-mapping issues do Unicode identifiers introduce?
17. When should the language version be bumped for new syntax?
18. How do you prototype syntax before building a full compiler?
19. Why test syntax in an editor rather than only in a parser?
20. Design syntax for a free-shipping rule, propose two alternatives, and analyze trade-offs.

Syntax design is the process of turning domain concepts into notation that can be read, parsed, and evolved long-term. When vocabulary, literals, operators, grammar, block structure, diagnostics, and versioning are defined consistently, the DSL enables users to express intent clearly and enables the toolchain to process programs predictably.
