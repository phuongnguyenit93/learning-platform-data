# Avoiding Syntactic Ambiguity

When designing a Domain-Specific Language (DSL), syntax should let writers express intent clearly and allow tools to determine program structure consistently. **Syntactic ambiguity** occurs when a single input string can be parsed into multiple distinct syntactic structures under the same grammar. If the DSL fails to specify a unique interpretation, readers, parsers, formatters, and runtimes may interpret the same snippet differently.

Avoiding ambiguity is more than writing a parser that does not throw errors. A DSL needs clear rules for lexicon, statement structure, operator precedence and associativity, block scope, keywords, and edge cases. When those rules are well-defined, programs are easy to read, parse, debug, and process consistently across tools.

## 1. What Is Syntactic Ambiguity?

A grammar is considered ambiguous if there exists at least one valid string that has more than one distinct parse tree. In other words, the same sequence of tokens can be structured into multiple interpretations that the grammar fails to distinguish.

For example, consider the expression:

```text
2 + 3 * 4
```

If the grammar does not specify precedence, the expression can be grouped in two ways:

```text
(2 + 3) * 4
2 + (3 * 4)
```

The two groupings yield different results. Standard mathematical convention gives multiplication higher precedence than addition, so the intended interpretation is `2 + (3 * 4)`. The DSL must encode this rule explicitly in its grammar or parsing rules.

Ambiguity can arise at multiple levels:

- **Lexical:** a character string can be split into tokens in different ways.
- **Syntactic:** a token sequence can produce multiple parse trees.
- **Semantic:** syntactic structure is clear, yet business meaning remains underspecified or depends on undescribed context.

These three issues are related but distinct. The lexer handles token boundaries; the parser handles structure; semantic analysis handles meaning and domain rules.

## 2. Distinguishing Lexical, Syntactic, and Semantic Ambiguity

### 2.1. Lexical Ambiguity

Lexical ambiguity occurs when splitting a character stream into tokens is unclear. For example, a DSL has operators `>` and `>=`. When the lexer reads `>=`, it must recognize it as one token rather than two tokens `>` and `=`.

A common rule is *longest match* (maximal munch): the lexer prioritizes the longest valid token at the current position. For operators such as `=`, `==`, `!=`, `<`, `<=`, `>`, `>=`, this rule keeps tokenization consistent.

Identifiers and keywords can also cause confusion. If `order` is a keyword, the DSL must decide whether users may name a variable or field `order`. Some languages reserve keywords globally; others use contextual keywords that carry special meaning only in specific positions.

### 2.2. Syntactic Ambiguity

Syntactic ambiguity arises after tokens are recognized. For example, the string:

```text
if ready then if paid then ship else wait
```

The `else` keyword could attach to the inner `if` or the outer `if` if the grammar leaves pairing unspecified. This classic problem is known as *dangling else*.

### 2.3. Semantic Ambiguity

A program can have a single parse tree while its meaning remains insufficiently clear. For example:

```text
apply discount 10
```

Syntax may be unambiguous, yet does `10` mean 10 percent, 10 VND, or 10 currency units? Does the policy apply before or after tax? These questions belong to domain semantics and data types, not pure syntactic ambiguity.

A well-designed DSL addresses all three layers: specifying tokens, specifying structure, and defining the meaning of every construct.

## 3. Grammars and Parse Trees

A grammar specifies which token sequences are permitted and how they combine. Grammars can be written in EBNF (Extended Backus–Naur Form), a standard notation for describing syntax.

Example grammar for a simple expression language:

```ebnf
expression  = term, { ("+" | "-"), term } ;
term        = factor, { ("*" | "/"), factor } ;
factor      = number | "(", expression, ")" ;
number      = digit, { digit } ;
digit       = "0" | "1" | "2" | "3" | "4"
            | "5" | "6" | "7" | "8" | "9" ;
```

In this grammar, `expression` combines `term`s, and `term` combines `factor`s. Because multiplication and division reside in `term`, they parse before addition and subtraction. Repetition `{ ... }` indicates zero or more following elements.

For `2 + 3 * 4`, the generated structure can be visualized as:

```mermaid
flowchart TD
    A[expression] --> B[term: 2]
    A --> C[+]
    A --> D[term]
    D --> E[factor: 3]
    D --> F[*]
    D --> G[factor: 4]
```

The parse tree reflects syntactic structure; later stages can simplify it into a leaner AST, discarding nodes that serve only grammar bookkeeping.

### 3.1. Ambiguous vs. Unambiguous Grammars

An ambiguous grammar allows at least one string to have multiple parse trees. An unambiguous grammar guarantees every valid string has a unique structure under that grammar.

Not every parser conflict proves a grammar is ambiguous. A specific parsing algorithm may fail to handle an otherwise unambiguous grammar, or require additional lookahead. Conversely, a parser might apply a default priority rule to pick one parse from an ambiguous grammar. That makes the program run, yet does not make the underlying grammar clear.

Therefore, when designing a DSL, distinguish making the grammar unambiguous from configuring a parser to resolve conflicts. Both may be useful, but language documentation must publish the exact interpretation users can rely on.

## 4. Specifying Operator Precedence

Precedence determines which operator groups first when parentheses are absent. If a DSL supports multiple operators, publish a clear ordering.

An illustrative table:

| Precedence Level | Operator Group | Example |
|---|---|---|
| Highest | Parentheses and member access | `(a + b)`, `order.total` |
| High | Unary | `!active`, `-amount` |
| Medium-high | Multiplication, division, modulo | `a * b`, `a / b` |
| Medium | Addition, subtraction | `a + b`, `a - b` |
| Low | Comparison | `a > b`, `a == b` |
| Lower | AND | `a and b` |
| Even lower | OR | `a or b` |
| Lowest | Assignment or conditional expression if present | `x = value` |

Actual tables should match the operators the DSL supports. Never add operators merely because another programming language has them; every operator needs a clear domain meaning.

For example, if `and` has higher precedence than `or`, the expression:

```text
isMember and total >= 1000 or isAdmin
```

is interpreted as:

```text
(isMember and (total >= 1000)) or isAdmin
```

If the intent is that everyone must be a member and at least one of the other two conditions holds, the writer must add parentheses:

```text
isMember and ((total >= 1000) or isAdmin)
```

Parentheses help readers state logical grouping explicitly, even when precedence tables are already defined.

## 5. Specifying Operator Associativity

Associativity determines how operators of equal precedence are grouped.

### 5.1. Left-Associative

Left-associative operators group from left to right. Subtraction is typically left-associative in arithmetic expressions:

```text
10 - 3 - 2
```

is interpreted as:

```text
(10 - 3) - 2
```

The result is 5. Grouping as `10 - (3 - 2)` would yield 9.

### 5.2. Right-Associative

Right-associative operators group from right to left. Assignment in many languages is right-associative:

```text
x = y = 10
```

is interpreted as `x = (y = 10)`, provided semantics allow assignment to yield a value.

### 5.3. Non-Associative

Some operators should not be chained consecutively if grouping lacks clear meaning. For example, a DSL may require parentheses for:

```text
a < b < c
```

Instead of guessing, the language can reject that string and require writing:

```text
a < b and b < c
```

This prevents confusion between chained comparison syntax and mathematical notation for chained inequalities.

### 5.4. Precedence and Associativity Must Be Published Together

Publishing precedence alone is insufficient. For operators at the same level, users still need to know whether they group left, group right, or are non-associative. The parser, formatter, and documentation must share the exact same rules table.

## 6. Resolving the Dangling Else Case

Consider the syntax:

```text
if conditionA then
    if conditionB then approve
else reject
```

Without an `else`-pairing rule, readers cannot tell whether `reject` belongs to `if conditionA` or `if conditionB`.

A common convention pairs `else` with the nearest unmatched `if`. Under that convention, the snippet parses as:

```text
if conditionA then
    (if conditionB then approve else reject)
```

However, a DSL can pick an alternative or require block delimiters to eliminate ambiguity altogether. For example, using `end`:

```text
if conditionA then
    if conditionB then
        approve
    else
        reject
    end
end
```

Or using curly braces:

```text
if conditionA {
    if conditionB {
        approve
    } else {
        reject
    }
}
```

Closing block markers clarify boundaries, especially when statements nest multiple levels deep. If the DSL uses indentation to define blocks, specify how tabs, spaces, and blank lines are handled.

## 7. Designing Keywords and Identifiers

Identifiers name variables, entities, fields, functions, or resources. Keywords are tokens with special syntactic roles, such as `service`, `rule`, `when`, `then`, or `end`.

Several design options include:

- **Reserved keywords:** keywords cannot be used as identifiers. This is easy to parse and explain.
- **Contextual keywords:** a word has special meaning only at a specific position or construct. This reduces reserved words, though it can make parsers and readers work harder to predict behavior.
- **Escaped identifiers:** allows keywords as names when quoted or marked with an escape symbol.
- **Clear namespaces:** distinguishes keywords, domain names, and user-declared names through structure or prefixes.

For example, if `order` can both open a construct and serve as a variable name, the DSL must define how to distinguish them. You can reserve keywords outright, or require quoting variable names:

```text
let "order" = currentOrder
```

Never let the parser guess based on whether a name looks familiar. Naming rules must be stable so autocompletion, syntax highlighting, and formatting operate consistently.

## 8. Clarifying Statement and Expression Structure

A common source of ambiguity is reusing the same syntactic form for multiple purposes. For example, curly braces might open statement blocks, construct objects, or build sets. If the grammar fails to distinguish positions, the parser can face multiple interpretations.

### 8.1. Distinguishing Statements from Expressions

Statements typically perform actions; expressions produce values. A DSL can specify cleanly which positions accept each:

```text
let total = order.items.sum(item -> item.price)

if total > 1000 then
    applyDiscount(order)
end
```

In this example, the right-hand side of `=` expects a value-producing expression; the body of `if` contains statements. If the DSL permits statements in expression positions, specify how values are returned and how control flows.

### 8.2. Delimiters and Statement Termination

The DSL must decide whether statements end with semicolons, newlines, block closers, or automatic insertion rules. Automatic line-termination rules can cause surprises when an expression spans multiple lines.

For example:

```text
let result = firstCondition
    and secondCondition
```

If newlines always end statements, the second line would parse as a separate statement. The DSL must specify whether newlines continue expressions—for instance, based on trailing operators or unclosed parentheses.

### 8.3. Lists and Trailing Commas

A DSL may allow or disallow trailing commas in lists:

```text
fields = ["id", "name", "status"]
```

If multi-line lists are permitted, standardize whether trailing commas are valid. A consistent rule helps formatters emit uniform code and cuts down diff noise across files.

## 9. Handling Context-Sensitive Syntax

Some constructs can only be disambiguated using surrounding information. For instance, a field name may be valid on one object type and nonexistent on another; `timeout` may act as a configuration field inside one block without being a global keyword.

Distinguish two tasks:

- **Context-sensitive syntax:** the parser needs declaration or scope information to decide which structure is valid.
- **Semantic checking:** the parser builds the structure, and semantic analysis verifies names and types against the domain model.

When possible, keep the grammar relatively independent of domain data and delegate name, type, and reference validation to semantic analysis. This keeps the parser simpler and lets diagnostics distinguish "invalid syntax" from "nonexistent field."

Still, some DSLs genuinely need context to disambiguate syntax. In those cases, specify clearly which information the parser may access and avoid letting parse outcomes depend on unstable runtime state.

## 10. Choosing an Appropriate Parser Strategy

Different parsing algorithms handle different grammar classes. Choose a parser based on grammar needs, maintainability, and error-reporting requirements.

### 10.1. Recursive Descent and LL

Recursive descent parsers usually consist of functions corresponding to grammar rules. They are straightforward to write and customize for error messages. However, the grammar must suit predictive parsing; direct left recursion causes infinite loops unless rewritten.

For example, the expression grammar:

```ebnf
expression = term, { ("+" | "-"), term } ;
term       = factor, { ("*" | "/"), factor } ;
factor     = number | "(", expression, ")" ;
```

fits recursive descent cleanly because each level calls the child rule and loops over operators at the same precedence level.

### 10.2. LR and Parser Generators

LR parsers handle a broad class of grammars and are commonly paired with parser generators. Generators can report shift/reduce or reduce/reduce conflicts when a grammar leaves parsing underspecified.

Shift/reduce conflicts arise in cases like dangling else or operator expressions. Some tools let you declare precedence and associativity to resolve them. Understand the rules your tool applies and document them in the DSL specification.

### 10.3. PEG and Ordered Choice

Parsing Expression Grammars (PEG) use ordered choice. Given two alternatives, the parser tries the first branch; once it succeeds, subsequent branches are not tried in the traditional non-deterministic sense. Therefore, alternative ordering affects outcomes.

PEG avoids the multi-parse-tree ambiguity of traditional CFGs through ordered choice, yet does not automatically make every grammar intuitive. Designers must still ensure branch order reflects intent and prevent broad branches from shadowing narrower ones.

### 10.4. Handwritten Parser vs. Parser Generator

| Criterion | Handwritten Parser | Parser Generator |
|---|---|---|
| Control | Flexible handling and error messages | Follows the tool's model and capabilities |
| Grammar maintenance | Can get harder as grammar grows | Centralized inside a grammar file |
| Complex syntax support | Requires more code and expertise | Often supports broader grammar classes |
| Integration | Easy to customize for small DSLs | Requires learning the tool and build pipeline |
| Diagnostics | Designed by the team | Depends on tool defaults and custom hooks |

No single choice fits every DSL. Small configuration DSLs often suit handwritten parsers; languages with nested expressions and rich constructs may benefit from parser generators.

## 11. Syntax Error Recovery Rules

When hitting an error, a parser can abort immediately or attempt recovery to report multiple errors in one pass. Error recovery typically skips tokens up to a synchronization point such as a semicolon, block closer, or keyword starting the next statement.

For instance, if a `service` block lacks a closing `}`, the parser can report an error at the block end and scan forward to the next `service` keyword to resume parsing. This lets users fix multiple mistakes in one cycle.

Recovery requires care. If the parser picks the wrong sync point, subsequent errors may merely be side effects of the first failure. Diagnostics should distinguish root errors from recovery-induced cascades. In editors, parsers can produce partial ASTs or error nodes so autocomplete still works across the rest of the file.

## 12. Reducing Ambiguity Through Clear Syntax Design

Several practical techniques make grammars easier to follow:

1. **Stratify precedence:** create dedicated rules for OR, AND, comparison, addition, multiplication, and unary expressions.
2. **Specify associativity:** publish whether operators associate left, right, or are non-associative.
3. **Use block delimiters:** pick `end`, `{}`, or well-specified indentation to prevent confusion when nesting.
4. **Separate statements and expressions:** permit each only in appropriate positions.
5. **Define keywords and identifiers:** decide on reserved keywords, contextual keywords, and escaping rules.
6. **Keep syntax consistent:** similar constructs should share the same written form across the DSL.
7. **Avoid overly terse, overloaded constructs:** never sacrifice readability just to shave characters.
8. **Support parentheses when needed:** let users clarify intent explicitly even when precedence is defined.
9. **Separate syntax from domain validation:** leave type, declaration, and domain-model checks to semantic analysis.
10. **Publish the rules:** include operator tables, EBNF, valid examples, and invalid examples in documentation.

## 13. Combined Example: Business Rule DSL

Suppose a sales DSL lets authors write conditions and actions:

```text
rule "priority-shipping" {
    when customer.isGold
         and (order.total >= 2000000 VND or order.isUrgent)
    then set order.shippingPriority = HIGH
}
```

To parse this snippet consistently, the DSL must define:

- Whether `rule`, `when`, `and`, `or`, `then`, and `set` are reserved keywords or special constructs.
- `customer.isGold`, `order.total`, and `order.isUrgent` as field-access expressions.
- `>=` as a single token with higher precedence than `and`/`or`.
- `and` having higher precedence than `or`, or requiring parentheses for grouping.
- `2000000 VND` as a currency literal of type `Money` with an explicit unit.
- `HIGH` as an enum value or identifier resolved in the appropriate scope.
- That the `rule` block ends at `}`, independent of blank lines or indentation.

If the DSL failed to define precedence, readers could interpret the condition multiple ways. Parentheses in this example make clear that Gold customers must satisfy either the order-value condition or the urgency condition. Semantic analysis proceeds to verify that fields exist, currency types match, and the action is permitted to update that field.

## 14. Testing Grammar Clarity

Grammars must be tested as an integral part of the DSL. Verify not only valid programs, but also potentially confusing inputs to ensure they behave as specified.

### 14.1. Positive and Negative Test Suites

- **Positive cases:** valid programs must be accepted by the parser and yield the expected AST.
- **Negative cases:** invalid programs must be rejected with helpful messages.
- **Boundary cases:** identifier names near keywords, multi-operator expressions, nested blocks, multi-line lists, and comments in unusual positions.

### 14.2. Precedence and Associativity Tests

For every operator, construct expressions exercising different groupings. Inspect the AST or evaluation results to confirm published rules hold.

For example:

```text
10 - 3 - 2
2 + 3 * 4
true or false and false
```

Do not test only final numeric outputs; inspecting AST structure catches parser bugs even when two different groupings happen to evaluate to the same value on a given test input.

### 14.3. Property-Based Testing

Generate random valid expressions from the grammar and verify the parser never hangs, drops tokens, or produces invalid structures. If a formatter exists, test round-trip properties: parsing a program, formatting it, and re-parsing it must yield the exact same semantic structure.

### 14.4. Cross-Tool Compatibility Tests

The parser, formatter, syntax highlighter, IDE, and runtime must share one specification. A program highlighted as valid by an IDE yet rejected by the runtime due to divergent parsing erodes user trust. Sharing a canonical test corpus across all tools prevents drift.

## 15. Documenting Syntax Rules

A syntax specification should cover:

- Token list, reserved keywords, and identifier rules.
- Formal grammar or syntax notation.
- Operator precedence and associativity table.
- Rules for delimiters, newlines, comments, and nested blocks.
- Valid examples and rejected examples.
- Rules for handling context-sensitive syntax.
- Parser error-reporting and recovery behavior.
- Syntax versioning and compatibility policy across changes.

Whenever the grammar changes, check whether a previously valid program could now be interpreted differently. Adding a reserved keyword, shifting precedence, or altering newline rules can break legacy programs or silently change their structure. Document such changes in the DSL version history and provide migration guides.

Avoiding syntactic ambiguity combines careful grammar design, readable conventions, and thorough tool testing. A well-crafted DSL gives every valid input a single unambiguous structure, publishes expression grouping rules, clarifies statement boundaries and keywords, and separates parsing from semantic validation. When rules are written into a clear specification and backed by concrete tests, users can reliably predict how their programs will be interpreted and teams can maintain the language steadily as it grows.
