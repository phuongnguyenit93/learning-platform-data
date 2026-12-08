# Delimiters and Blocks

## 1. Role of Delimiters and Blocks in DSL Syntax

A Domain-Specific Language (DSL) needs an unambiguous representation so writers and tools alike can identify names, values, expressions, statements, and groups of statements. Keywords and identifiers indicate what elements mean; **delimiters** mark boundaries between them; **blocks** group related elements into a single syntactic unit.

For example, in a hypothetical DSL used to describe pipelines:

~~~text
pipeline "daily-revenue" {
    source "orders.csv"
    filter status == "PAID"
    group_by customer_id
    aggregate total = sum(amount)
    output "daily-revenue.csv"
}
~~~

Curly braces `{` and `}` mark the body belonging to the pipeline. Double quotes establish string boundaries. Parentheses in `sum(amount)` delimit the argument list of the function call. Newlines separate declarations under the convention of this example.

These cues let the parser determine structure without guessing intent from freeform text. If a closing delimiter is missing, a delimiter is misplaced, or blocks are nested invalidly, tools can catch the error and point to the location to fix.

In DSL design, delimiters and blocks affect:

- Readability and structural recognition for users.
- How the grammar is written and parser complexity.
- Nesting rules, name scoping, and relationships between statements.
- Auto-formatting, syntax highlighting, and IDE support.
- How incomplete structures are detected, recovered from, and reported.
- Extensibility of syntax without altering how legacy files are parsed.

A good design picks consistent delimiters with clear roles suited to domain users. Adding more symbol types or block styles does not inherently make a language stronger; each construct should address a concrete expressive need.

## 2. What Is a Delimiter?

A delimiter is a symbol or sequence of symbols used by a language to mark boundaries, separate items, or enclose a construct. A delimiter can be a single character such as a comma, semicolon, or colon, or a paired symbol such as parentheses, square brackets, or curly braces.

Not every special symbol is a delimiter. For instance, `+` is typically an addition operator, `==` is an equality comparison operator, while `{` and `}` may open and close blocks. The exact role depends on the DSL grammar.

### 2.1. Common Categories of Delimiters

| Symbol or Pair | Common Role | Example |
|---|---|---|
| `{` and `}` | Open and close a block | `pipeline { ... }` |
| `(` and `)` | Group expressions or arguments | `sum(amount)` |
| `[` and `]` | Lists, indexing, or optional items | `fields[0]`, `[a, b, c]` |
| `,` | Separate items in a list | `group_by region, customer_id` |
| `;` | Terminate statements or separate entries | `set x = 1;` |
| `:` | Separate key and value or open an indented block | `timeout: 30` |
| `.` | Member access or hierarchical naming | `order.customer.id` |
| `->` | Indicate relationship or transition | `Draft -> Approved` |
| `"` or `'` | Enclose character strings | `"orders.csv"` |

The table above describes common conventions, not mandatory rules for every DSL. The same symbol can play different roles across different languages. For example, a colon may open an indented block, separate a key from a value, or introduce a data type.

### 2.2. Opening and Closing Delimiters

Some delimiters appear in pairs:

- An opening delimiter begins a structural region.
- A closing delimiter ends the corresponding region.

For example:

~~~text
pipeline {
    filter (amount > 100 and status == "PAID")
}
~~~

Here, curly braces enclose the pipeline block, while parentheses enclose the condition expression. Every closing delimiter must match the right opening delimiter according to grammar rules.

Parsers commonly use a stack to track unclosed opening delimiters. Upon encountering an opening delimiter, the parser records its kind and position. Upon encountering a closing delimiter, it checks whether it matches the most recent unclosed opening delimiter.

For example:

~~~text
call([1, 2, 3)
~~~

This expression has `(` and `[`, yet their closing order mismatches. `)` cannot close the still-open `[`. A helpful error message should pinpoint the `)` and optionally mention the `[` that needed to be closed first.

### 2.3. Delimiters Are Not Data Content

In many syntaxes, delimiters serve a structural role and do not become data values. For instance, commas between items in `[10, 20, 30]` separate elements; they are not part of the numbers `10` or `20`.

Conversely, delimiter-like characters can appear inside strings or comments without playing a structural role:

~~~text
message = "Use { and } in the template"
# Example of commas: a, b, c
~~~

The lexer must recognize string and comment contexts so braces or commas inside them are not mistaken for structural delimiters. This is why a parser should never merely count bracket characters in raw text.

## 3. What Is a Block?

A **block** is a group of declarations, statements, or expressions treated as a syntactic unit. A block typically has an opening construct, a body, and an ending boundary. Depending on the DSL, boundaries can be marked by braces, indentation, closing keywords, or statement termination rules.

Example of a brace-delimited block:

~~~text
service "billing" {
    replicas 3
    image "billing:1.2"
    health_check {
        path "/health"
        interval 10s
    }
}
~~~

The `service` block contains properties `replicas`, `image`, and a child block `health_check`. The child block holds its own declarations. Nesting expresses containment between the service and its health-check configuration.

### 3.1. Syntactic Blocks vs. Semantic Scope

A syntactic block defines which span of text belongs to a construct. Semantic **scope** defines which names, variables, or declarations can be referenced at a given location. The two concepts are related yet distinct.

For example:

~~~text
pipeline "report" {
    let region = "north"

    step "summary" {
        use region
    }
}
~~~

If the DSL specifies that `region` is scoped to the entire pipeline, the `step` block can reference it. If the DSL specifies each block has an isolated scope without inheriting names from parent blocks, `use region` may be invalid. Curly braces define structure alone; name-resolution rules must be specified separately.

Do not assume every pair of brackets creates a new scope. In many languages, parentheses merely group expressions and create no name scope. A list in square brackets also typically creates no scope.

### 3.2. Common Block Types

| Block Type | Purpose | Domain Example |
|---|---|---|
| Declaration block | Group settings belonging to an entity | `service` block containing image and replicas |
| Conditional block | Group operations executed only when a condition holds | `if`, `when`, `otherwise` |
| Loop block | Group repeated operations | `for each customer { ... }` |
| Flow block | Group steps in a pipeline or workflow | `pipeline { ... }` |
| Definition block | Group named, reusable components | `rule`, `template`, `module` |
| Transaction block | Group operations with commit or rollback rules | `transaction { ... }` |

A configuration DSL may need only declaration blocks. A workflow DSL may need conditional, loop, and flow blocks. Support only block kinds that carry meaning in the domain.

## 4. Ways to Represent Block Boundaries

There are multiple strategies for marking the start and end of a block, each with distinct benefits and trade-offs.

### 4.1. Using Curly Braces

~~~text
pipeline "daily" {
    source "orders.csv"
    filter status == "PAID"
}
~~~

Advantages:

- Opening and closing boundaries are explicit.
- Blocks can nest to arbitrary levels.
- Parsers can easily determine block ends when braces are balanced.
- Formatting and moving code snippets depend less on whitespace.

Limitations:

- Users must write matching closing braces.
- Deep nesting can clutter code with braces.
- Missing or misplaced braces can trigger syntax errors and complicate parser recovery.

### 4.2. Using Opening and Closing Keywords

A DSL can use keywords to mark blocks:

~~~text
PIPELINE daily
    SOURCE orders.csv
    FILTER status == "PAID"
END PIPELINE
~~~

Or:

~~~text
begin pipeline "daily"
    source "orders.csv"
    filter status == "PAID"
end pipeline
~~~

Closing keywords help blocks stand out in long documents. However, authors must type the matching closing keyword; deep nesting creates stacked `begin/end` pairs. The parser also must verify that the block type at the end matches the opening header.

### 4.3. Using Indentation

Some DSLs or configuration formats use indentation depth to represent structure:

~~~yaml
pipeline:
  name: daily
  source:
    path: orders.csv
  filter:
    field: status
    equals: PAID
~~~

Here, indentation depth indicates which elements belong to a parent key or structure. YAML syntax is an example of a structured data format; when using YAML as a DSL surface, pipeline semantics are still defined by the application.

Advantages:

- Nested structures can be visually clean.
- No repetitive closing braces are needed.
- Well-suited for property-heavy configuration files.

Limitations:

- Leading whitespace becomes a critical part of syntax.
- Tabs vs. spaces can cause mismatches if rules are unclear.
- Copy-pasting or moving blocks can accidentally alter structure.
- The parser must enforce indentation rules and report invalid indentation levels.

### 4.4. Using Statement-Ending Delimiters

A DSL can require semicolons to terminate each statement:

~~~text
pipeline "daily" {
    source "orders.csv";
    filter status == "PAID";
    output "paid.csv";
}
~~~

Semicolons separate statement boundaries even when multiple statements sit on a single line. If the DSL allows omitting trailing semicolons at line ends, clearly specify when a newline terminates a statement.

### 4.5. Combining Multiple Strategies

A DSL can use curly braces for blocks, parentheses for expression grouping, square brackets for lists, and semicolons to terminate statements:

~~~text
workflow "monthly-report" {
    let regions = ["north", "south", "west"];

    for each region in regions {
        run_report(
            region,
            period("2026-11")
        );
    }
}
~~~

Combining strategies works smoothly when each delimiter has a distinct, consistent role and clear nesting rules.

## 5. Brackets and Their Functions

### 5.1. Curly Braces: `{ }`

Curly braces typically enclose declaration or control blocks:

~~~text
rule "eligible-customer" {
    when customer.total >= 1000
    then customer.setTier("GOLD")
}
~~~

Statements between `{` and `}` belong to the `rule` block. When nesting is permitted, the parser must match pairs properly and enforce which statement types are allowed inside each block kind.

A block may be empty if the grammar allows it:

~~~text
on_success {}
~~~

If empty blocks have no meaning in the domain, the grammar can require at least one statement. Keep this decision consistent with clear error messages.

### 5.2. Parentheses: `( )`

Parentheses are commonly used to:

- Group expressions.
- Enclose function arguments.
- Delimit conditions.
- Make precedence explicit.

For example:

~~~text
filter (amount > 100 and status == "PAID")
aggregate total = sum(amount)
~~~

Parentheses do not necessarily denote a block. In the two examples above, they group an expression or argument list. Expression semantics still depend on the operators and functions inside.

### 5.3. Square Brackets: `[ ]`

Square brackets typically enclose lists or element indexing:

~~~text
columns = ["order_id", "customer_id", "amount"]
first_column = columns[0]
~~~

The DSL must specify whether empty lists are allowed, whether elements share one type, whether trailing commas are valid, and whether indexing is 0-based or 1-based if positional access exists.

### 5.4. Angle Brackets: `< >`

Symbols `<` and `>` are commonly used as comparison operators. Some languages also use them for generics or type parameters:

~~~text
filter amount < 100
list<Customer>
~~~

Using the same symbols for comparisons and types can introduce ambiguity unless the grammar clearly separates them. For instance, the parser must distinguish `a < b` as a comparison expression from `Map<String, Integer>` as a parameterized type. Small DSLs can avoid angle brackets for generics if that feature is unneeded.

## 6. Separators Between Elements

### 6.1. Commas

Commas commonly separate list items, parameters, or attributes:

~~~text
group_by region, customer_id, month
call("report", "csv", true)
~~~

The grammar must specify whether commas are mandatory, whether trailing commas are allowed, and whether empty slots can be skipped.

Example list with a trailing comma:

~~~text
columns = [
    "order_id",
    "customer_id",
    "amount",
]
~~~

Allowing trailing commas makes adding or removing items cleaner in code reviews. Still, the lexer/parser and formatter must adhere to the same rule.

### 6.2. Semicolons

Semicolons can terminate statements:

~~~text
let limit = 100;
let status = "PAID";
filter amount >= limit;
~~~

A DSL may require semicolons on every statement, require them only when multiple statements share a line, or omit semicolons altogether. Never vary behavior arbitrarily across statement types.

### 6.3. Colons

Colons commonly separate keys and values in configuration:

~~~text
service:
  name: billing
  replicas: 3
~~~

They can also separate labels from content or open an indented block. When colons serve multiple purposes, the grammar must disambiguate roles by position and context.

### 6.4. Dots

Dots can denote property access or hierarchical naming:

~~~text
customer.address.city
module.submodule.operation
~~~

Define how names containing dots are handled, how property-access dots are distinguished from decimal points in numbers, and whether chained access is allowed.

## 7. Whitespace and Newline Rules

Whitespace can be purely cosmetic or syntactically meaningful. This is a foundational DSL design choice.

### 7.1. Structurally Insignificant Whitespace

In a language that ignores whitespace between tokens, these forms are equivalent:

~~~text
filter status=="PAID"
filter    status ==    "PAID"
filter
    status == "PAID"
~~~

This lets formatters adjust line wrapping and alignment without altering structure. However, whitespace can still be necessary to separate adjacent tokens. For example, `filterstatus` is a single identifier rather than the two tokens `filter` and `status`.

### 7.2. Newlines as Statement Terminators

A DSL may treat each line as a statement:

~~~text
source "orders.csv"
filter status == "PAID"
output "paid.csv"
~~~

When choosing this rule, define how multi-line expressions are written:

~~~text
filter
    amount > 100
    and status == "PAID"
~~~

The parser must know whether an expression continues across the next line or whether a newline has ended the statement. Unclosed brackets, trailing operators at line end, or explicit continuation rules can disambiguate this.

### 7.3. Structurally Significant Indentation

In layout-sensitive DSLs, changing indentation opens or closes blocks:

~~~text
pipeline daily:
    source orders.csv
    filter status == "PAID"
    output paid.csv
~~~

The parser can generate virtual tokens such as `INDENT` and `DEDENT` when indentation increases or decreases. This lets the parser handle block structure just as it would with explicit braces.

If using this approach, the specification must state:

- Whether tabs are permitted, or spaces only.
- What multiple indentation levels must follow.
- Whether blank lines are permitted between statements.
- Whether comments affect indentation tracking.
- What happens if indentation dedents to a column not previously opened.

### 7.4. Avoid Arbitrary Mixing of Rules

A DSL might ignore whitespace in most expressions while using indentation for blocks. That remains reasonable if specified clearly. Problems arise when the same position sometimes depends on brackets, sometimes on newlines, and sometimes on indentation with no clear precedence.

Users must be able to predict whether adding a blank line or re-aligning code alters program meaning.

## 8. Nested Blocks

Nested blocks arise when a block contains one or more child blocks. This is a common pattern for hierarchical configs, conditionals, loops, and multi-step workflows.

For example:

~~~text
workflow "monthly-close" {
    source "transactions.csv"

    if period == "MONTH_END" {
        validate {
            require field("account_id")
            require field("amount")
        }

        for each account in accounts {
            summarize account
        }
    }
}
~~~

There are three block levels in this example: `workflow`, `if`, and `validate` or `for each`. During parsing, the parser must track which block is currently open and which level the next statement belongs to.

### 8.1. Nesting Rules

The grammar must define:

- Which block kinds can contain which child block kinds.
- Whether empty blocks are permitted.
- Whether a maximum nesting depth exists.
- Whether a block can contain multiple statements of the same kind.
- Which statements are valid only at top level.
- Whether a block must close before the next declaration begins.

For example, `output` may be valid only at the `pipeline` level, not inside a `filter` block. If the DSL fails to enforce this constraint, a construct might parse yet hold no domain meaning.

### 8.2. Depth Limits

Deep nesting hurts readability and can increase processing cost. For DSLs accepting untrusted user files, consider capping accepted parser depth to prevent excessive resource consumption.

Limits should reflect real needs. Avoid picking an arbitrary limit if the domain legitimately uses deep hierarchies.

## 9. Designing Grammar for Delimiters and Blocks

The grammar defines where opening delimiters, closing delimiters, separators, and enclosed content may appear. Part of a grammar can be written in EBNF:

~~~ebnf
program       = { declaration } ;
declaration   = pipeline | rule ;
pipeline      = "pipeline", string, block ;
rule          = "rule", string, block ;
block         = "{", { statement }, "}" ;
statement     = source
              | filter
              | group_by
              | aggregate
              | output ;
source        = "source", string, [ "format", identifier ], terminator ;
filter        = "filter", expression, terminator ;
group_by      = "group_by", identifier, { ",", identifier }, terminator ;
aggregate     = "aggregate", identifier, "=", expression, terminator ;
output        = "output", string, terminator ;
terminator    = ";" | newline ;
~~~

The grammar above illustrates a few design choices. If the DSL does not require statement terminators, `terminator` can be omitted from the rules. If the DSL uses indentation, `block` is defined using `INDENT` and `DEDENT` tokens instead of `{` and `}`.

### 9.1. Lists and Nested Elements

A list grammar can be written as:

~~~ebnf
list          = "[", [ expression, { ",", expression } ], "]" ;
~~~

This rule allows an empty list or one or more expressions. To allow a trailing comma, adjust the grammar to accept an optional comma before the closing bracket. Test every choice with concrete examples.

### 9.2. Distinguishing Delimiters from Operators

One symbol can take multiple roles if context permits. `<` can be a comparison operator or part of generic type syntax. `:` can separate key-value pairs or denote types. The grammar must eliminate ambiguity or define an unambiguous resolution rule.

Several strategies include:

- Pick distinct symbols for distinct roles when possible.
- Use keywords or syntactic context to disambiguate.
- Define precedence and associativity for operators.
- Use parentheses so writers can state intent clearly.
- Design the grammar so the parser can distinguish without guessing.

### 9.3. Grammar Does Not Replace Semantic Checking

A grammar can permit a block containing `source`, `filter`, and `output` statements, yet that alone does not enforce that `source` must precede `filter` or limit how many `output` statements a pipeline may have. Such constraints can be checked at the semantic layer.

Separating syntax from semantics keeps the grammar focused on structural shape while letting the semantic analyzer enforce domain rules.

## 10. Handling Delimiters in the Lexer and Parser

### 10.1. Lexer Recognizes Delimiter Tokens

The lexer typically tokenizes symbols such as `{`, `}`, `(`, `)`, `[`, `]`, `,`, `:`, `;` into dedicated token types. The parser uses token types to validate structure.

For example:

~~~text
filter (amount >= 100)
~~~

Produces tokens:

~~~text
FILTER
LPAREN
IDENTIFIER("amount")
GREATER_EQUAL
NUMBER(100)
RPAREN
~~~

Clean token classification keeps the parser from handling raw characters ad-hoc across every rule.

### 10.2. Tracking Opening and Closing Delimiters

For paired delimiters, a parser can maintain a stack. Each opening delimiter is pushed onto the stack; on encountering a closing delimiter, the parser compares it against the top of the stack.

~~~text
Read token:
    opening delimiter -> push delimiter kind and position
    closing delimiter:
        if stack is empty -> report closing delimiter without opener
        if delimiter kind mismatches -> report mismatched pair
        if matches -> pop
End of input:
    if stack is non-empty -> report missing matching closer
~~~

This is a conceptual description. Real parsers often handle brackets directly inside grammar rules rather than in a separate pass. Either way, tools must retain source position info for diagnostics.

### 10.3. Strings and Comments

The lexer must track string and comment states. For example:

~~~text
template = "A brace } is just text"
# A brace } in a comment does not close the block
pipeline "demo" {
    output template
}
~~~

A `}` inside strings or comments must never count as closing a block. Similarly, an escaped double quote inside a string does not terminate the string.

If the DSL supports multi-line strings, define how closing delimiters and newline characters are handled. If raw strings or template strings are supported, the lexer must distinguish each mode.

## 11. Error Messages and Syntax Recovery

Delimiter and block errors are among the most common mistakes users make when writing DSLs. Error messages must pinpoint the exact problem instead of merely reporting "syntax error."

### 11.1. Common Error Cases

| Error | Example | Helpful Message |
|---|---|---|
| Missing closer | `pipeline { source "a.csv"` | Missing `}` to close `pipeline` block opened on line 1 |
| Extra closer | `filter status == "PAID" }` | Found `}` with no corresponding open block |
| Mismatched pair | `call([1, 2)` | Expected `]` before `)` to close list |
| Missing separator | `call(a b)` | Missing comma between arguments |
| Bad block nesting | `if ready { output "a" } }` | Final `}` does not close any open block |
| Invalid indentation | Indentation returns to an unopened column | Indentation level does not match block structure |

### 11.2. Reporting Errors with Source Positions

Diagnostics should include:

- File name or input source.
- Line and column numbers.
- The offending token or delimiter.
- The construct the parser expected.
- Position of the matching opener if available.
- A brief fix hint without over-guessing.

For example:

~~~text
daily.pipe:8:1: error: expected '}' to close block 'pipeline'
Block opened at daily.pipe:1:24
~~~

### 11.3. Recovering to Report Multiple Errors

If the parser halts on the very first error, users may have to fix and re-run repeatedly. The parser can attempt recovery by skipping tokens until a synchronization point such as a semicolon, block closer, or keyword starting a new statement.

For example, if one statement inside a block fails, the parser can skip to the next `;` and resume parsing the following statement. Still, recovery needs care: skipping past the wrong boundary can cause subsequent errors that are merely cascade noise from losing sync.

Avoid emitting speculative error floods from a single missing bracket. Diagnostics should prioritize root causes so users know which error to fix first.

## 12. Formatting and Block Layout Conventions

An automated formatter can standardize delimiters, indentation, and line breaks without changing DSL meaning. For consistent formatter behavior, the language needs explicit layout rules.

Example before formatting:

~~~text
pipeline "daily"{source "orders.csv";filter status=="PAID";group_by customer_id;output "paid.csv";}
~~~

After formatting:

~~~text
pipeline "daily" {
    source "orders.csv";
    filter status == "PAID";
    group_by customer_id;
    output "paid.csv";
}
~~~

Formatter conventions can define:

- Whether opening braces sit on the declaration line or the next line.
- Alignment of closing braces with the opening keyword.
- Number of spaces per nesting level.
- Whether spaces surround operators.
- Whether a space follows commas.
- Whether long lists wrap one item per line.
- Whether semicolons are preserved, inserted, or stripped.
- How blank lines separate logical groups.

A formatter must alter presentation only. If formatting changes structure or meaning, revisit the grammar design or formatter logic.

## 13. Design Principles for Delimiters and Blocks

When designing overall syntax, apply these principles:

1. **Every delimiter should have an easily explained role.** Avoid overloading one symbol with too many purposes if it causes ambiguity.
2. **Pairs must balance consistently.** Opening and closing markers must be unambiguous, including when nested.
3. **Blocks should mirror domain relationships.** Block nesting should reflect real containment, not mere visual convenience.
4. **Do not equate blocks with scopes.** If a block creates a name scope, specify it explicitly; if not, do not leave users guessing.
5. **Whitespace rules must be predictable.** State clearly whether spaces, newlines, and indentation affect syntax.
6. **Maintain consistent statement termination.** If using semicolons or newlines, define any exceptions clearly.
7. **Limit unnecessary nesting.** Deep structure hurts readability and can raise parsing cost.
8. **Mind delimiters inside strings and comments.** The lexer must separate text content from structural symbols.
9. **Design diagnostics from the start.** Store opener positions, closer positions, and tokens for helpful errors.
10. **Validate against real examples.** Test valid, invalid, nested, and multi-line cases before freezing syntax.

## 14. Common Mistakes

### 14.1. Inconsistent Delimiters

If lists sometimes use commas and sometimes semicolons without reason, users must memorize too many exceptions. Pick one convention per construct category and apply it consistently.

### 14.2. Reusing One Bracket Type Across Unrelated Constructs

If `{}` simultaneously opens blocks, encloses map literals, and denotes sets without sharp disambiguation rules, both parsers and readers get confused. Use distinct delimiters or strict syntactic context.

### 14.3. Unclear Newline Semantics

If newlines sometimes terminate statements and sometimes act as whitespace, structure becomes unpredictable. Specify precisely when expressions may continue across lines.

### 14.4. Allowing Arbitrary Block Nesting

Not every block should permit every kind of statement or sub-block. The grammar and semantic analyzer should constrain nesting according to the domain model.

### 14.5. Reporting Errors Only at the Closing Position

When a closer is missing, the actual failure point may be end-of-file, yet users need to know which earlier block was left open. Retain opening locations to point back to the origin.

### 14.6. Treating Formatting as Semantics

Indentation can be purely cosmetic or structurally significant. The spec must state which applies. If the DSL uses explicit braces and ignores indentation, the formatter must never alter structure when re-indenting.

## 15. Design and Verification Workflow

A practical workflow for designing delimiters and blocks:

1. **List domain constructs.** Identify entities, workflows, conditions, and lists that need representation.
2. **Choose required block kinds.** E.g., declaration, conditional, loop, or workflow blocks.
3. **Choose a boundary strategy.** Braces, closing keywords, or indentation based on target users and tooling.
4. **Define delimiters.** Specify each delimiter's role, pairing rules, and valid contexts.
5. **Define whitespace and newline rules.** Specify how statements and multi-line expressions are separated.
6. **Write the grammar.** Express blocks, lists, arguments, expressions, and statements in EBNF or equivalent notation.
7. **Specify semantic rules.** Clarify which statements belong in each block, name scoping, and operation ordering.
8. **Create valid and invalid examples.** Include empty blocks, nested blocks, extra closers, missing closers, and delimiters inside strings.
9. **Test the parser and error messages.** Verify AST structure, error locations, and recovery behavior.
10. **Test the formatter and user comprehension.** Ensure formatted code preserves meaning and users read it easily.

Iterate as new scenarios emerge. If a delimiter continually introduces ambiguity or a block kind feels awkward, revisit the syntax choice instead of piling exceptions into the parser.

## 16. Self-Check Questions

1. What roles do delimiters and blocks play in DSL syntax? Give an example containing both.
2. Distinguish structural delimiters from delimiter-like characters inside strings or comments.
3. Compare defining blocks via curly braces, closing keywords, and indentation.
4. Why should you not assume every syntactic block creates a new name scope?
5. Explain the roles of curly braces, parentheses, and square brackets with examples.
6. When a DSL permits multi-line expressions, what newline and whitespace rules must be defined?
7. How can a parser detect mismatched bracket pairs? Why is retaining opener positions important?
8. How can a block be syntactically valid yet semantically invalid? Give an example of a statement placed in the wrong block type.
9. Write a DSL snippet with at least two nested block levels, then list the delimiter and scoping rules that apply.
10. Propose a helpful error message for a missing block closer at the end of a file.
