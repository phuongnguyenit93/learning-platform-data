# Automatic Formatting in DSL Editors

## Learning Objectives

After completing this lesson, you will be able to:

- Explain automatic formatting and its role in a DSL editor.
- Distinguish a formatter from a lexer, parser, validator, linter, and refactoring tool.
- Describe how a formatter uses syntax or an AST to reprint source code consistently.
- Design rules for indentation, whitespace, line breaks, brackets, lists, and expressions.
- Preserve semantics, comments, strings, formatting directives, and source positions during formatting.
- Understand format document, format selection, and format on save modes.
- Handle incomplete code while the user is actively typing.
- Integrate a formatter with an editor, language server, and project configuration.
- Test stability, idempotence, and behavior preservation of a formatter.

## 1. What Is Automatic Formatting?

Automatic formatting is the process of re-laying out source code according to a uniform set of style rules. A formatter can adjust whitespace, indentation, line breaks, brace placement, comma placement, and expression layout so code becomes cleaner and more consistent.

For example, a user might write:

~~~text
rule "bulk_discount"{when order.quantity>=10 then order.discount=5%}
~~~

The formatter can reformat this to:

~~~text
rule "bulk_discount" {
    when order.quantity >= 10
    then order.discount = 5%
}
~~~

The structure and meaning of the rule stay identical; the changes lie strictly in presentation.

In a DSL editor, a formatter lets authors focus on rule logic while keeping source aligned with project conventions. It also simplifies change reviews, diff comparisons, and reading nested structures.

Formatters are variously called pretty printers, code formatters, or source formatters. Those terms emphasize slightly different angles, yet all aim to produce consistent layout from an analyzed program.

## 2. Why Does a DSL Editor Need a Formatter?

DSLs are often designed so business users, analysts, or developers express rules in domain-oriented syntax. As programs grow, layout strongly influences readability and maintainability.

Key benefits of a formatter:

- **Consistency:** every file follows identical indentation and whitespace rules.
- **Readability:** blocks and nested expressions display clear visual structure.
- **Cleaner reviews:** diffs focus on substantive logic changes rather than personal style preferences.
- **Fewer style debates:** teams adopt one shared configuration.
- **Easier DSL onboarding:** code appears in a predictable, recognizable form.
- **Fewer formatting slips:** brackets, commas, and line breaks follow explicit rules.
- **Tooling integration:** formatters can run on save, in CI, or prior to publishing configs.

For instance, two authors might write the same rule in different styles:

~~~text
rule "eligible" {
when customer.age >= 18 then allow()
}
~~~

~~~text
rule "eligible"
{
    when customer.age >= 18
    then allow()
}
~~~

Both may parse cleanly, yet a project formatter unifies them into one canonical style so the codebase stays cohesive.

### 2.1. A Formatter Never Alters Program Meaning

A formatter's primary invariant is preserving program structure and semantics. It must never rewrite business conditions, rename variables, insert processing steps, or optimize logic.

If an expression contains a syntax error, the formatter might lack enough info to lay it out completely. It needs a safe strategy for incomplete code rather than guessing missing syntax.

### 2.2. A Formatter Does Not Replace Authors

A formatter standardizes layout. Authors still decide rule logic, naming, business structure, and modular decomposition.

## 3. Distinguishing a Formatter from Other Tools

Several tools process the same source code with distinct responsibilities.

| Tool | Responsibility | Example |
|---|---|---|
| Lexer | Split characters into tokens | Recognize keywords, identifiers, and operators |
| Parser | Build syntactic structure | Parse a rule with conditions and actions |
| Formatter | Re-layout source text | Indent blocks, insert whitespace |
| Validator | Enforce semantic constraints | Require every rule to have at least one action |
| Linter | Detect style or code-quality issues | Warn on overly short variable names |
| Refactoring tool | Perform intentional structural edits | Rename a symbol across the project |
| Optimizer | Transform execution IR for speed | Constant folding |

A formatter may invoke a parser to understand structure, yet it is not a parser. A linter may flag style violations, yet linting warnings are distinct from automatic reformatting.

### 3.1. Formatting vs. Refactoring

Formatting alters whitespace and layout. Refactoring renames, moves, or restructures program nodes. Both actions coexist in an editor but must be clearly separated so users know which kind of edit is occurring.

### 3.2. Formatting vs. Normalization

Normalization transforms models into a canonical representation for the compiler. Formatting outputs human-readable source with uniform layout. A formatter may consult a canonical AST without modifying underlying semantic models.

### 3.3. Formatting vs. Validation

Valid code can still be poorly formatted. Conversely, a formatter might format partially invalid code without certifying the program passes validation. Validation remains a separate step.

## 4. How Does a Formatter Work?

There are multiple ways to build a formatter. For DSLs with clean grammars, the standard approach parses source and reprints it from the syntax tree.

Conceptual pipeline:

~~~text
Source code
   |
   v
Lexer
   |
   v
Parser
   |
   v
AST or Syntax Tree
   |
   v
Formatter / Pretty Printer
   |
   v
Formatted text
~~~

### 4.1. Token-Stream Formatting

A formatter can operate on tokens directly to align brackets, commas, and keywords. While simpler than full parsing, token-stream formatting struggles with deep nesting and context-dependent tokens.

### 4.2. AST-Based Formatting

An AST captures program structure. The formatter traverses nodes and applies layout rules per node kind.

For example:

~~~text
Rule
  name: "bulk_discount"
  condition:
    GreaterOrEqual
      Property(order, quantity)
      Integer(10)
  action:
    Assign
      Property(order, discount)
      Percentage(5)
~~~

The formatter knows the rule name, condition, and action. It places each clause on its own line, indents nested parts, and spaces operators cleanly.

### 4.3. Concrete Syntax Trees (CST)

ASTs often discard syntactic details like redundant parentheses, comments, or exact raw tokens. A Concrete Syntax Tree (CST) preserves source details. Editor formatters benefit from CSTs because preserving comments, separators, and user-chosen syntax details is crucial.

### 4.4. Tokens and Trivia

Some parsers attach whitespace and comments as trivia on tokens. Formatters use trivia to keep comments near their original anchors or preserve intentional blank lines.

### 4.5. Pretty Printing via a Document Model

A clean design constructs an intermediate document model rather than concatenating raw strings directly. Typical primitives include:

- Text: fixed string slices.
- Line: mandatory or conditional line break.
- Soft line: renders as a space if fitting on one line, or breaks if wrapping.
- Indent: increases indentation for enclosed children.
- Group: attempts to fit contents on a single line if line width permits.

A layout engine then resolves breaks against target print width.

Conceptual example:

~~~text
Group(
  "call(" +
  Indent(
    SoftLine +
    Join("," + SoftLine, arguments)
  ) +
  SoftLine +
  ")"
)
~~~

Short calls stay single-line; long calls wrap and indent arguments cleanly.

## 5. Whitespace Rules

Whitespace is the most visible part of automatic formatting. Every DSL must define where spaces are required, forbidden, or responsive to line length.

### 5.1. Spacing Around Operators

A common style puts a single space around binary operators:

~~~text
total = quantity * unitPrice + shippingFee
active = order.status == "PAID"
~~~

Unary operators typically attach directly to their operand:

~~~text
isInvalid = !valid
negative = -amount
~~~

These are conventions; a DSL can pick alternatives provided they stay consistent and never alter tokenization.

### 5.2. Commas

Commas typically attach to the preceding item followed by one space:

~~~text
sendEmail(customer, subject, body)
~~~

In multiline lists:

~~~text
permissions = [
    Read,
    Write,
    Approve,
]
~~~

Trailing commas make diffs cleaner, provided the DSL grammar permits them.

### 5.3. Colons

In DSLs using colons to open blocks or declare fields, define spacing unambiguously:

~~~text
if order.total > 100:
    approve(order)
~~~

For maps or objects:

~~~text
customer = {
    name: "An",
    active: true,
}
~~~

### 5.4. Brackets and Braces

Define spacing around parentheses, square brackets, and curly braces:

~~~text
calculate(order.total)
items[index]
rule "discount" {
    ...
}
~~~

Avoid adding arbitrary padding inside parentheses unless required by project style.

### 5.5. Dots for Member Access

Usually no spaces surround dots:

~~~text
order.customer.address
~~~

If a DSL uses dots for other special syntax, inspect AST context instead of formatting every dot identically.

### 5.6. Whitespace Inside Strings

Formatters must never modify whitespace inside string literals in ways that alter runtime values.

~~~text
message = "  Please keep this spacing.  "
~~~

Leading and trailing spaces inside quotes are literal data and must remain untouched unless the DSL explicitly defines string normalization.

## 6. Indentation and Block Structure

Indentation visually encodes parent–child nesting. DSLs may define blocks using braces, colons, or significant whitespace.

### 6.1. Brace-Delimited Blocks

~~~text
rule "free_shipping" {
    when order.total >= 500000
    then order.shippingFee = 0
}
~~~

Increase indent after opening braces and decrease before closing braces.

### 6.2. Nested Blocks

~~~text
workflow "approval" {
    if order.total > 1000000 {
        if customer.isVip {
            approve(order)
        } else {
            requestManagerReview(order)
        }
    }
}
~~~

Each nesting level adds one indent unit and unwinds back to the parent level upon closing.

### 6.3. Indentation-Sensitive DSLs

Some DSLs use indentation as syntax:

~~~text
rule "discount":
    when order.total > 100
    then:
        set order.discount = 5
        notify(order.owner)
~~~

Here indentation directly governs parsing. The formatter must obey grammar rules strictly and never change indent levels in ways that re-parent statements.

### 6.4. Tabs vs. Spaces

Projects must choose tabs or spaces and configure indent width. Spaces insert a fixed number of space characters per level; tabs render according to editor/terminal tab stops.

Specify indent kind, indent width, whether existing tabs convert to spaces, and how tabs inside strings or verbatim blocks are preserved.

### 6.5. Continuation Lines

Long expressions can wrap after operators or commas:

~~~text
let eligible =
    customer.isActive
    and order.total >= minimumTotal
    and order.items.count > 0
~~~

Use a clear continuation indent rule so readers recognize wrapped lines belong to the same expression.

## 7. Line Wrapping and Print Width

Formatters usually configure a target print width, such as 80, 100, or 120 characters. This acts as a layout target rather than an absolute hard limit.

### 7.1. Short Expression Groups

~~~text
let total = quantity * unitPrice + shippingFee
~~~

If an expression fits within print width, keep it on a single line.

### 7.2. Long Expressions

~~~text
let eligible =
    customer.isActive
    and order.total >= minimumTotal
    and order.shippingAddress.country == "VN"
~~~

When exceeding print width, break at clean syntactic boundaries.

### 7.3. Multi-Argument Function Calls

~~~text
sendNotification(
    recipient = customer.email,
    subject = "Order confirmed",
    message = buildOrderMessage(order),
)
~~~

Short calls stay inline; long calls expand to one argument per line.

### 7.4. Never Split String Literals Arbitrarily

If a string literal exceeds line width, never inject newlines inside quotes, as that changes its value. If the DSL supports concatenation or multiline strings, transform only when guaranteed semantically identical; otherwise leave long lines intact.

### 7.5. Blank Lines

Blank lines visually separate declaration groups or logical sections. Collapse excessive consecutive blank lines to a configured maximum, preserve meaningful blank lines in multiline text, and never insert blank lines inside single expressions.

### 7.6. Final Newline at End of File

Many tools expect a trailing newline at EOF. Add one when configured by project settings and enforce consistently across CLI and editor.

## 8. Formatting Rules by Construct Type

A good formatter tailors layout rules to each DSL construct.

### 8.1. Declarations

~~~text
let minimumTotal = 500000
constant DEFAULT_TIMEOUT = 30 seconds
type CustomerId = String
~~~

Standardize spacing around assignment operators, type colons, and declaration keywords.

### 8.2. Rules

~~~text
rule "high_value_order" {
    when order.total >= 1000000
    then:
        set order.priority = "HIGH"
        notify(order.owner)
}
~~~

Keep rule headers, conditions, and actions aligned consistently.

### 8.3. Lists

~~~text
allowedRegions = [
    "north",
    "central",
    "south",
]
~~~

Render short lists inline and wrap long lists element-by-element.

### 8.4. Objects and Maps

~~~text
customer = {
    id: 1024,
    name: "Lan",
    active: true,
}
~~~

Preserve field order whenever order carries semantic meaning or author intent. Even for unordered maps, preserve source order by default unless sorting is explicitly configured.

### 8.5. Match or Switch

~~~text
match order.status {
    case "NEW":
        validate(order)
    case "PAID":
        prepareShipment(order)
    default:
        reportUnknownStatus(order)
}
~~~

Indent each case body consistently with DSL syntax.

### 8.6. Pipelines

~~~text
orders
    .filter(order => order.status == "PAID")
    .map(order => order.total)
    .sum()
~~~

Define clear breaking rules around chained dots, pipeline operators, and lambdas.

### 8.7. Query DSLs

~~~text
from orders
where status == "PAID"
select customerId, total
order by total descending
~~~

Clauses typically sit on separate lines to highlight query flow.

### 8.8. Workflows

~~~text
workflow "purchase" {
    step "validate":
        validateOrder(order)

    step "approve":
        waitForApproval(order)

    step "complete":
        createPurchaseOrder(order)
}
~~~

Maintain uniform spacing between blocks and workflow steps.

## 9. Comments and Embedded Documentation

Comments are a vital part of source code. Formatters must keep them anchored sensibly.

### 9.1. Single-Line Comments

~~~text
# Applies only to paid orders
when order.status == "PAID":
    ship(order)
~~~

Align standalone comments with the indentation of the following block or node.

### 9.2. Trailing End-of-Line Comments

~~~text
timeout = 30 seconds  # Processing timeout limit
~~~

Keep trailing comments on the same line with consistent spacing. Avoid aligning all trailing comments across unrelated lines to a fixed column, as editing one line causes noisy diffs elsewhere.

### 9.3. Block Comments

~~~text
/*
 * Priority policy for member customers.
 * Must be reviewed before modifying.
 */
rule "member_priority" {
    ...
}
~~~

Preserve comment text and internal structure, adjusting only outer block indentation if permitted.

### 9.4. Comments Attached to Nodes

A comment immediately preceding a declaration usually documents that node. When reformatting the node, keep its leading comments attached. Pure formatters should not reorder declarations.

### 9.5. Formatting Control Directives

Some formatters recognize comment directives to skip sections:

~~~text
# format: off
legacyBlock =   {   keepOriginalSpacing( )   }
# format: on
~~~

Detect directives cleanly and leave enclosed regions verbatim, handling nested blocks or comments properly.

### 9.6. Documentation Comments

Doc comments often embed Markdown or structured tags. Preserve contents and avoid reflowing prose blindly if line wrapping could break code snippets, tables, or lists.

### 9.7. Embedded Languages

A DSL may embed SQL, JSON, regex, or templates. Separate host syntax from embedded regions: leave embedded text intact, delegate to a specialized formatter, format only outer delimiters, or follow explicit configuration.

Never apply host DSL spacing rules inside SQL strings or regex literals.

## 10. Preserving Strings, Literals, and Verbatim Content

Never alter literal runtime values for aesthetics.

### 10.1. Standard Strings

~~~text
message = "  Keep both leading and trailing spaces.  "
~~~

Leading and trailing spaces are data and must be preserved verbatim.

### 10.2. Escape Sequences

~~~text
message = "Line one\nLine two"
path = "C:\\temp\\orders"
~~~

Normalize escapes only if the DSL defines equivalent representations and style rules require it; never rewrite escapes by guesswork.

### 10.3. Raw Strings

~~~text
pattern = r"\d+\s+items"
~~~

Raw strings do not process escapes. Keep every character verbatim.

### 10.4. Multiline Strings

~~~text
message = """
    Order confirmed.
    Please prepare shipment.
"""
~~~

Indentation inside multiline strings may be literal data. Know whether the DSL strips common leading indentation; if not, shifting lines alters the string value.

### 10.5. Heredocs

Heredoc closing delimiters and indentation rules can affect literal values. Adjust indentation only when heredoc semantics guarantee identical values.

### 10.6. Numeric Literals

Numbers may support forms like `1000`, `1_000`, or `1e3`. Normalize only when the DSL treats them equivalently while preserving type, precision, and units. Store raw lexemes in the CST if original formatting should be retained.

## 11. Format Document and Format Selection

Editors expose formatting through multiple entry points.

### 11.1. Format Document

Formats the entire file, commonly via an explicit command or on save.

Flow:
1. Read current text.
2. Parse into a syntax tree.
3. Build document layout model.
4. Compute line breaks and indentation.
5. Render formatted text.
6. Diff against original text.
7. Apply minimal edits and map cursor/selection.

### 11.2. Format Selection

Formats only the user's selected span—useful when cleaning up a single block without touching legacy code elsewhere.

Challenges:
- Selection boundaries may start or end mid-node.
- Selection may omit opening/closing braces.
- Boundary comments may attach to neighboring nodes.
- Formatter must identify the enclosing syntactic scope.

A clean technique expands the selection to complete enclosing syntax nodes, formats them, and emits edits restricted to the requested span while keeping selection coherent.

### 11.3. Format Range

Some editors supply an exact range. Return edits strictly within that range, while reading surrounding AST context to compute correct base indentation.

### 11.4. Format on Save

When saving, editors can run formatting automatically. Users expect:
- Zero edits if already formatted.
- No lost content.
- Fast execution so saves never hang.
- Clear reporting if formatting fails.
- Preserved encoding and line endings per config.

### 11.5. Format on Type

Editors can reformat locally when typing trigger characters like closing braces, semicolons, or Enter. This must be low-latency and strictly local rather than reprinting the whole file per keystroke.

### 11.6. Format on Paste

When pasting snippets, adjust pasted indentation to fit the destination scope. Keep paste formatting scoped to pasted lines so unrelated sections stay untouched.

## 12. Incomplete Code While Typing

Inside an editor, source code is frequently temporarily invalid—half-typed blocks or missing operands.

For example:

~~~text
rule "discount" {
    when order.total >
~~~

A strict parser rejects this. Refusing to format anything whenever syntax errors exist hurts typing flow.

### 12.1. Error-Tolerant Parsing

An error-tolerant parser emits error nodes while preserving valid subtrees and raw tokens, letting the formatter clean up intact sections and skip broken spans.

### 12.2. Preserving Error Regions

Leave unparseable spans verbatim while formatting recognized regions. Never synthesize closing braces or guess missing tokens that distort author intent.

### 12.3. Formatting Up to Safe Boundaries

Format complete declarations or blocks ahead of the error while leaving the active incomplete tail untouched.

### 12.4. Avoiding Disruptive Edits Mid-Typing

Format on type must produce small, predictable edits. Shifting multiple lines on every keystroke makes the cursor jump unpredictably.

### 12.5. Cursor and Selection Mapping

After applying format edits, map the cursor and selection from old positions to new positions using minimal diff edits or token/node anchors. Replacing the entire file with one giant text replacement often drops the cursor at line 1.

## 13. Formatters and the Language Server Protocol

DSL editors often communicate with formatters through LSP.

Standard LSP formatting requests:
- `textDocument/formatting`: format full document.
- `textDocument/rangeFormatting`: format a range.
- `textDocument/onTypeFormatting`: format after typing specific trigger characters.

The server returns an array of `TextEdit` objects, which the editor applies.

### 13.1. Text Edits

Each `TextEdit` carries a target range and replacement string. Emit non-overlapping, properly ordered edits adhering strictly to the negotiated position encoding.

### 13.2. Document Versions

If text changes while formatting runs, stale edits must not land on newer text. Track document versions and reject or discard stale responses.

### 13.3. Cancellation

On large files, typing or closing tabs can invalidate in-flight formatting. Support request cancellation and discard obsolete work.

### 13.4. Capability Negotiation

Advertise only the formatting capabilities (document, range, on-type) actually implemented by the server.

### 13.5. Protocol Errors

If formatting fails due to syntax errors or bad configuration, return an error or an empty edit list. Never return an empty replacement covering the entire document, which would wipe out the user's file.

## 14. Style Configuration

Teams need shared configuration to control formatting style via project files, workspace settings, or user settings.

For example:

~~~text
format {
    indentStyle = "spaces"
    indentSize = 4
    lineWidth = 100
    endOfLine = "lf"
    insertFinalNewline = true
    trailingComma = "multiline"
    braceStyle = "same-line"
}
~~~

Syntax above is illustrative; actual file formats depend on the tool.

### 14.1. Project Configuration vs. User Configuration

Project configuration sets the repository standard. User settings can customize editor preferences but should not silently override project rules on save when team consistency is desired.

### 14.2. Precedence Order

A typical precedence chain:
1. Project configuration.
2. Workspace configuration.
3. User configuration.
4. Formatter defaults.

Document precedence clearly so users know which settings win.

### 14.3. Invalid Configuration

If `indentSize` is negative or `lineWidth` is `0`, report the invalid config clearly and either fall back explicitly or abort formatting. Never silently invent undocumented defaults.

### 14.4. Configuration Versioning

When formatter defaults evolve across releases, pin formatter versions or version config schemas so formatting does not shift unexpectedly across developer machines.

### 14.5. Per-File or Region Overrides

Projects may exclude generated files, legacy files, or special sections via path globs or file directives. Keep exceptions minimal to avoid fragmented repository styles.

## 15. Line Endings, Encoding, and Special Characters

Because formatters rewrite text, they must respect file conventions.

### 15.1. LF and CRLF

LF uses `\n`; CRLF uses `\r\n`. Flipping line endings across an entire file creates huge noisy diffs. Preserve existing line endings, follow project config / EditorConfig, or normalize per repository policy.

### 15.2. Encoding

Preserve source encoding or enforce the project's declared encoding. Never silently convert files containing Unicode text to incompatible encodings.

### 15.3. BOM (Byte Order Mark)

Preserve or strip BOM consistently according to configuration across both editor and CLI tools.

### 15.4. Tabs in Content

Tabs used for code indentation convert per style rules, whereas tabs inside strings or heredocs are literal data and must be preserved.

### 15.5. Unicode and Display Width

Code point counts can differ from visual column widths. Accented Vietnamese characters, combining marks, and East Asian wide characters affect print-width calculation. Apply a consistent width metric and never split literals based on naive byte or character counts.

## 16. Preserving Comments, Directives, and Source Order

Formatters should not reorder declarations when order affects semantics or author organization.

### 16.1. Which Node Owns a Comment?

Comments before a node act as leading comments; comments on the same line after a node act as trailing comments; inner comments live inside block trivia. The parser/CST must retain trivia positions accurately so the formatter re-attaches them cleanly.

### 16.2. Boundary Comments

~~~text
let total = order.total  # order total
# Process only paid orders
if order.status == "PAID":
    ship(order)
~~~

Keep the trailing comment attached to `total` and the standalone comment attached to the `if` condition.

### 16.3. Comments Inside Blocks

Comments between actions explain step groups. Never hoist them arbitrarily to the top or bottom of a block.

### 16.4. Directives

Distinguish documentation comments from directives controlling formatters, linters, or compilers, preserving exact directive scope.

### 16.5. Declaration Order

Some DSLs treat rules as unordered sets, while many execute in source order. Always preserve source order unless running a dedicated, semantics-aware sorting command.

## 17. Stability and Idempotence

A well-behaved formatter is **idempotent**: running it repeatedly produces no further edits.

~~~text
format(format(source)) = format(source)
~~~

### 17.1. Why Idempotence Matters

- Format on save never oscillates or creates repeated edits.
- CI checks never report fresh diffs after formatting once.
- Different editors yield identical outputs.
- Users never need to run formatting twice to converge.

### 17.2. Causes of Non-Idempotence

- Conflicting line-breaking rules.
- One pass inserting trailing commas while another strips them.
- Comments re-attaching to different AST nodes after re-parsing.
- Line endings flipping back and forth.
- Inconsistent print-width calculation.
- Formatter and parser disagreeing on syntax structure.

### 17.3. Precedence Rules

When multiple layout rules compete, establish explicit precedence—for example, keeping logical expression grouping intact before breaking to fit print width.

### 17.4. Deterministic Output

Identical source, config, and formatter version must always produce byte-for-byte identical output. Never depend on hash-map iteration order, machine locale, or timestamps.

## 18. Formatting Code with Syntax Errors

Mid-edit or malformed files are everyday occurrences in editors.

### 18.1. Formatters Requiring a Complete AST

Simple and suitable for CI or clean-code checks; if parsing fails, emit a diagnostic and return no edits.

### 18.2. Formatters Using Error-Tolerant Syntax Trees

The parser wraps broken spans in error nodes while retaining unparsed tokens. The formatter formats valid subtrees and leaves error spans verbatim.

### 18.3. Bounding the Format Scope

If an error sits inside one block, format all valid sibling blocks safely.

### 18.4. Never Auto-Fix Syntax Errors

Do not insert missing operators, rename identifiers, or invent closing braces just to make parsing pass unless the user invokes an explicit quick fix or completion.

### 18.5. Clear Diagnostics

When formatting cannot proceed, report why and where parsing failed instead of failing silently or showing vague errors.

## 19. Editor Integration

Formatting touches cursors, selections, undo stacks, saves, and performance.

### 19.1. Format Document Command

Expose a clear menu item and shortcut, giving visible feedback if formatting cannot run.

### 19.2. Format Selection Command

Send the selected range and keep the resulting selection covering the formatted logical constructs.

### 19.3. Format on Save

Allow toggling format on save per workspace/user, paired with CI check mode when teams enforce style.

### 19.4. Undo/Redo

Treat an entire format pass as a single undoable transaction so users can revert formatting in one step rather than keystroke by keystroke.

### 19.5. Cursor Preservation

Emit minimal `TextEdit` diffs or cursor mappings so the caret stays near its logical token instead of jumping to the top of the file.

### 19.6. Avoiding Interrupting Active Typing

Keep format on type fast and local; defer expensive whole-file formatting to background tasks or explicit commands.

### 19.7. Previews and Diffs

For large reformatting runs (such as formatter upgrades), offer a diff preview before committing edits.

## 20. Performance and Large Documents

Formatters run on large files and repeatedly during interactive editing.

### 20.1. Parse Once, Reuse the Syntax Tree

If the editor maintains an incremental syntax tree, reuse it rather than re-parsing from scratch—ensuring the tree matches the active document version.

### 20.2. Incremental Formatting

When only a localized edit occurs, format only affected subtrees—keeping in mind that editing one outer brace can shift indentation across an entire block.

### 20.3. Timeouts and Cancellation

Enforce timeouts and cancellation so large documents never hang the UI.

### 20.4. Minimizing Diff Size

Emit targeted minimal edits for changed regions rather than rewriting unchanged lines unnecessarily.

### 20.5. Caching

Cache parsed models or formatted blocks keyed by document version and configuration hash, invalidating whenever text or settings change.

## 21. Project Configuration and Command-Line Tooling

Formatters should also run outside the editor to guarantee identical formatting in CI and code review.

### 21.1. Format Command

Illustrative CLI usage:

~~~text
dsl format src/rules.dsl
~~~

Support single files, multiple files, directories, modified files, and dry-run check mode.

### 21.2. Check Mode

Check mode verifies whether files match configured style, exiting non-zero if changes would be made without modifying files on disk:

~~~text
dsl format --check src/rules.dsl
~~~

### 21.3. CI Integration

Run `--check` in CI pipelines to prevent unformatted code from merging. Pin formatter versions and commit project configs.

### 21.4. EditorConfig and Shared Settings

Read shared settings like indent style, line endings, and final newline from EditorConfig or repository settings, alongside DSL-specific formatting rules for braces, trailing commas, and expression wrapping.

### 21.5. Formatter Versions

Upgrading a formatter can alter layout. Pin versions in build configs or run a dedicated reviewed formatting pass upon upgrades to avoid unrelated diffs in feature PRs.

## 22. Designing Formatters for Embedded Languages

A single DSL file can mix host DSL code, SQL, JSON, regex, templates, or scripts.

### 22.1. Identifying Embedded Regions

The lexer or parser tags boundaries and language IDs for embedded spans so the formatter selects the right rules.

### 22.2. Delegating to Sub-Formatters

For embedded SQL with an available SQL formatter, pass the inner region to that formatter and splice the result back in.

### 22.3. Preserving Unsupported Regions

When no specialized formatter exists, leave embedded content verbatim rather than mangling it with host DSL rules.

### 22.4. Boundary Indentation

Adjust outer indentation of an embedded block to fit the surrounding DSL block while preserving relative internal indentation inside the embedded block.

### 22.5. Sub-Formatter Failures

If an embedded formatter fails, leave that embedded region intact while still formatting the rest of the DSL file, reporting clearly which region was skipped.

## 23. Common Implementation Mistakes

### 23.1. Formatting via Naive String Replacement

Regex or global whitespace replacement corrupts string literals, comments, regexes, and embedded blocks. Always format via tokens or syntax trees.

### 23.2. Confusing Syntactic and Data Whitespace

Whitespace between tokens is layout; whitespace inside strings is data. Check lexer modes and node types before altering whitespace.

### 23.3. Reordering Declarations

Alphabetizing rules changes execution order in sequential DSLs. Preserve source order by default.

### 23.4. Dropping Comments

ASTs often discard comments; printing directly from an AST loses them. Preserve trivia or use a CST.

### 23.5. Ignoring Line Endings and Encoding

Converting CRLF to LF or dropping BOMs creates noisy diffs and breaks tools. Follow explicit policies.

### 23.6. Failing Idempotence

If a second format pass changes output, rules conflict or comment attachment is unstable.

### 23.7. Over-Formatting Incomplete Code

Inserting closing braces or shuffling lines mid-typing disorients authors. Bound formatting and preserve error spans.

### 23.8. Jumping Cursors

Replacing whole-document strings without edit mapping resets cursor and selection state.

### 23.9. Divergent Machine Configurations

Mismatched formatter versions or configs between IDE and CI cause constant style churn. Pin versions and share repo configs.

### 23.10. Returning Empty Text on Failure

Returning `""` as formatted output wipes out files if applied blindly. Return errors or zero edits on failure.

## 24. Testing a Formatter

Test formatters across layout, semantics, and editor integration.

### 24.1. Golden Tests

Pair inputs with expected formatted outputs:

~~~text
Input:
rule "r"{when x>10 then approve()}

Expected:
rule "r" {
    when x > 10
    then approve()
}
~~~

Golden tests catch unintended regressions whenever formatting rules change.

### 24.2. Idempotence Tests

~~~text
once = format(source)
twice = format(once)
assert once == twice
~~~

This is an essential invariant test for every formatter.

### 24.3. Parse-Format-Parse Tests

A vital round-trip check:
1. Parse original source.
2. Format source.
3. Parse formatted output.
4. Compare AST/semantic structures.

If formatted output fails to parse or changes structure, the formatter has a bug.

### 24.4. Semantic Preservation

Execute programs before and after formatting in a reference interpreter and verify identical results and observable side effects.

### 24.5. Comment and Literal Tests

Test leading comments, trailing comments, inline block comments, doc comments, `format: off`/`on` directives, padded strings, escape sequences, raw strings, multiline strings, heredocs, and embedded SQL/JSON.

### 24.6. Range Formatting Tests

Test selections at file start, file end, mid-block, partial expressions, and error spans. Confirm edits stay strictly within allowed bounds.

### 24.7. Error-Tolerant Tests

Supply missing brackets, missing operands, and half-typed lines. Confirm the formatter keeps incomplete code intact without deleting user work.

### 24.8. Cross-Platform Tests

Run across LF and CRLF, supported encodings, tabs, Unicode, and varied path formats to verify strict config adherence.

### 24.9. Performance Tests

Measure timing on small files, huge files, deeply nested blocks, and comment-heavy files, monitoring memory and cancellation.

### 24.10. Fuzz Testing

Generate random or near-valid inputs with nested brackets, comments, strings, and delimiters. Ensure the formatter never crashes, hangs, or drops content, falling back cleanly when parsing fails.

## 25. Design and Implementation Workflow

A practical workflow:

1. Review the grammar and catalog syntax nodes to format.
2. Define style rules: indent, whitespace, braces, line width, commas, blank lines, and EOF newline.
3. Identify comments, trivia, literals, and embedded blocks to preserve.
4. Choose representation: token stream, AST, CST, or document model.
5. Implement pretty-printing rules per node kind.
6. Design safe handling for incomplete code and syntax errors.
7. Add document, range, and on-type formatting modes as needed.
8. Integrate minimal text edits, document versions, cancellation, and cursor mapping.
9. Load project configs and pin formatter versions.
10. Write golden, idempotence, parse-format-parse, and semantic tests.
11. Benchmark on representative documents.
12. Ship CLI/check mode so editors and CI run the exact same formatter.

## 26. Comprehensive Example: Formatting a DSL Rule

Original source:

~~~text
rule "free_shipping"{when order.status=="PAID" and order.total>=500000 then:set order.shippingFee=0;notify(order.owner,"Free shipping")}
~~~

After parsing, the formatter identifies:
- Rule named `free_shipping`.
- Condition combining two comparisons with `and`.
- Action block containing an assignment and a `notify` call.
- String and numeric literals.

Formatted output might be:

~~~text
rule "free_shipping" {
    when order.status == "PAID"
        and order.total >= 500000

    then:
        set order.shippingFee = 0
        notify(
            order.owner,
            "Free shipping",
        )
}
~~~

### 26.1. Why the Formatter Chose This Layout

- Opening and closing block braces sit consistently.
- Block bodies are indented uniformly.
- Operators have surrounding spaces.
- Long conditions break cleanly at logical operators.
- Actions sit on separate lines.
- Multi-argument calls wrap one argument per line.
- String literals retain exact values.

### 26.2. What Must Be Preserved

The formatter must preserve rule names, condition order, action order, literal values, condition grouping structure, comments, and source mappings if present.

### 26.3. Stable Output

Running the formatter a second time on the output yields zero changes—essential for reliable format on save and CI checks.

## 27. Self-Study Exercises

### Exercise 1: Separating Responsibilities

Explain the differences between a lexer, parser, formatter, validator, and linter in a DSL editor. Give an example of an edit a formatter should never make on its own.

### Exercise 2: Whitespace Rules

Design whitespace rules for assignments, comparison operators, function calls, lists, and property access. Write a before-and-after example.

### Exercise 3: Block Indentation

Take a rule containing two nested blocks and a list of actions. Write the formatted result using 4-space indentation and explain how opening and closing delimiters are handled.

### Exercise 4: Print Width

A function call has six arguments and exceeds a line width of 100. Propose rules for wrapping, indentation, and trailing commas.

### Exercise 5: Preserving Literals

A string contains two leading spaces, a tab, and an escaped newline. Explain why a formatter must never alter that content just to satisfy print width.

### Exercise 6: Comments and Directives

A file contains a block-leading comment, a trailing comment, and a `format: off` region. Describe how the formatter preserves positions and boundaries for each.

### Exercise 7: Incomplete Code

A user is typing an expression missing its right operand. Compare how an AST-strict formatter and an error-tolerant formatter handle it.

### Exercise 8: Range Formatting

A selection begins mid-block and ends mid-expression. Propose how to expand to appropriate syntax nodes without altering text outside the user's intended scope.

### Exercise 9: Idempotence

A formatter wraps a short call across multiple lines on the first pass, then collapses it back onto one line on the second pass. Explain likely causes and how precedence rules fix stability.

### Exercise 10: Testing

Design a formatter test suite covering golden tests, parse-format-parse, comments, strings, range formatting, syntax errors, LF/CRLF, and performance, stating expected outcomes for each group.

## Conclusion

Automatic formatting lets DSL editors present source code cleanly, consistently, and in a review-friendly form. Formatters can operate over tokens, ASTs, CSTs, or document layout models to govern whitespace, indentation, line breaks, and per-construct layout. A dependable formatter preserves semantics, comments, literals, and source order; supports document, range, and incomplete-code formatting within explicit boundaries; and integrates cleanly with editors, LSP, project configs, and CI pipelines. Idempotence, deterministic output, and parse-format-parse testing keep formatting rock-solid across machines throughout a DSL's lifecycle.
