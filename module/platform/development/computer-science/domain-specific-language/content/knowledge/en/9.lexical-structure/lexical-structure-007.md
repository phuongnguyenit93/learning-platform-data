# Comments

## 1. What Are Comments in a DSL?

A comment is text placed in source code to explain intent, provide context, or record information for human readers. The DSL analyzer typically recognizes comment-opening markers and ignores their contents when constructing executable structures. Therefore, comments normally do not alter program output.

For example, a rule DSL might describe a discount condition:

~~~text
# Applies only to loyal customers
rule loyal-customer-discount {
    when customer.membership == "GOLD"
    then discount.percent = 10
}
~~~

The line starting with a hash mark explains the rule's purpose. During processing, the DSL engine needs to understand the rule declaration, condition, and action; the comment line is neither a condition nor an action.

Comments are part of the lexical vocabulary because the lexer or parser must recognize where a comment begins and ends. Depending on language design, comments can be discarded immediately during lexical analysis, retained as trivia attached to tokens, or included in the AST if tools need to display and process them.

## 2. Why Does a DSL Need Comments?

A good DSL helps authors express tasks using business domain concepts. However, syntax cannot explain every decision on its own. Comments supply information that program structure cannot fully convey:

- **Explain why:** why a rule exists or why a specific threshold was chosen.
- **Record context:** link to requirements, business decisions, or related workflows.
- **Clarify exceptions:** explain edge cases readers might otherwise misunderstand.
- **Support maintenance:** warn about limits, assumptions, or preconditions to review before editing.
- **Generate documentation:** provide descriptions for rules, modules, functions, or configurations.
- **Support tooling:** mark `TODO`, `FIXME`, issue IDs, or project-convention metadata.

Comments are most valuable when answering *why*. Merely repeating what syntax already states clearly quickly goes stale as code evolves.

Example:

~~~sql
-- Keep a half-open interval so the first day of next month is not double-counted.
SELECT *
FROM invoices
WHERE issued_at >= DATE '2026-01-01'
  AND issued_at <  DATE '2026-02-01';
~~~

The comment explains why a strict less-than condition against the next month's first day is used. It supplies design context the query itself cannot express.

## 3. Common Comment Styles

Each DSL can define one or more comment styles. Common forms include:

| Style | Common delimiters | Scope |
|---|---|---|
| End-of-line comment | `#` or `//` | From opening marker to end of line |
| SQL line comment | `--` | From opening marker to end of line |
| Block comment | `/* ... */` | Can span multiple lines |
| Documentation comment | `/** ... */` or custom syntax | Attached to documented elements |
| Structured comment | Comment syntax combined with tags or metadata | Extracted by tools per convention |

Do not assume a given comment style exists in every DSL. Syntax depends on the grammar, lexer, and language conventions.

### 3.1. End-of-line comments

End-of-line comments start with a symbol and end when the current line ends:

~~~text
# Higher priority is processed first
priority = 100

timeout = 30  # Unit: seconds
~~~

Some DSLs use a hash mark, others use double slashes. Note that comment symbols can collide with valid data. For example, a hash mark can appear in strings or color syntax; the lexer must distinguish string contexts from comment contexts.

### 3.2. Block comments

Block comments open and close with a pair of delimiters:

~~~text
/*
 * This rule applies only to domestic orders.
 * International orders are handled in a separate policy.
 */
rule domestic-shipping {
    when order.destination.region == "DOMESTIC"
    then shipping.method = "STANDARD"
}
~~~

Block comments suit multiline explanations or temporarily disabling text in some languages. However, not every DSL allows nested block comments. If an opening delimiter appears inside an unclosed comment, the grammar must define how it is handled.

### 3.3. Documentation comments

Some languages distinguish ordinary comments from documentation-generation comments. For example, Java uses Javadoc style:

~~~java
/**
 * Calculates shipping fee by region and weight.
 *
 * @param region destination region
 * @param weightKg weight in kilograms
 * @return shipping cost in the price table's currency
 */
public Money calculateShippingCost(Region region, BigDecimal weightKg) {
    // Implementation
}
~~~

Structured documentation helps IDEs or doc generators extract descriptions, parameters, and return values. In a custom DSL, similar syntax can be designed for modules, rules, schemas, or functions. Clearly distinguish doc comments from regular comments so authors know which parts get published by tools.

## 4. Comment Syntax in Familiar DSLs and Formats

The examples below illustrate common conventions. In real projects, always follow the exact specification of the language or dialect in use.

### 4.1. SQL

SQL commonly has two comment forms:

~~~sql
-- Single-line comment
SELECT id, total
FROM orders;

/*
  Multiline comment.
  Can explain the purpose of the query.
*/
SELECT COUNT(*)
FROM orders
WHERE status = 'PAID';
~~~

SQL comments are not evaluated as part of query expressions, though some tools preserve comments in logs or use database-specific hint comment syntax. Hint syntax must not be confused with ordinary comments because hints can alter query optimization.

### 4.2. YAML

YAML uses the hash mark to start comments:

~~~yaml
# Reporting service connection configuration
report:
  format: pdf
  retries: 3  # Retry count when service is temporarily unavailable
~~~

YAML has no dedicated block-comment syntax. For multiline comments, authors place a hash mark at the start of each line. Comments are not part of the YAML data model after parsing into objects, so reading YAML and writing it back typically drops comments and original formatting.

### 4.3. JSON and JSONC

Standard JSON does not support comments. The following file is not valid JSON:

~~~json
{
  // Invalid in standard JSON
  "retries": 3
}
~~~

Some tools support JSONC or JSON5, which are extended variants allowing comments or extra syntax. Do not put comments into files consumed by standard JSON parsers unless certain the system supports that variant. If notes are needed in standard JSON, use a schema-permitted description field, recognizing that the field is real data rather than a comment.

### 4.4. HCL and Terraform

HCL typically permits comments via hash marks, double slashes, and block comments:

~~~hcl
# Use staging environment network
variable "vpc_id" {
  type = string
}

// Open only the HTTPS port for the web service
resource "example_firewall_rule" "https" {
  port = 443
}

/*
 * Resource descriptions must stay in sync
 * with the team's deployment configuration.
 */
~~~

Comments clarify infrastructure intent. They do not replace clear resource names, metadata, or operational docs.

### 4.5. CSS

CSS uses block comments:

~~~css
/* Product list layout */
.product-list {
    display: grid;
    gap: 1rem;
}
~~~

CSS does not use `//` to open comments. Using the wrong syntax can cause text to be interpreted as invalid tokens or values.

### 4.6. Regular expressions

Regex lacks a single universal comment syntax across all engines. Some engines support extended or verbose mode, where hash marks introduce comments and whitespace is ignored:

~~~regex
(?x)
^
  ORD-       # Order code prefix
  \d{4}      # Four digits
  -
  [A-Z]{2}   # Two uppercase letters
$
~~~

This example relies on the engine supporting the inline `x` flag. If unsupported, `#` may be treated as a literal character to match or render the pattern invalid.

## 5. How Are Comments Processed?

In a textual DSL, comments are usually handled during lexical analysis:

~~~mermaid
flowchart TD
    A["DSL Source Code"] --> B["Lexer"]
    B --> C["Recognize Tokens"]
    B --> D["Recognize Comments"]
    C --> E["Parser"]
    E --> F["AST"]
    D -.-> G["Discard or Store as Trivia"]
    G -.-> H["Formatter / Documentation Tool"]
~~~

The lexer reads input characters and classifies them into tokens such as identifiers, keywords, literals, operators, and delimiters. Upon encountering a comment-opening delimiter, the lexer consumes content per defined rules. There are two common strategies:

1. **Discard comments:** the lexer emits no comment tokens to the parser. The AST contains only syntactically significant structures.
2. **Preserve comments as trivia:** the lexer stores comments with positions and links them to adjacent tokens or nodes. The parser can still ignore comments during semantic construction, while formatters and editors reuse them.

If tooling only executes the DSL, discarding comments is simple and efficient. If tooling needs to format code, refactor, display documentation, preserve comments on rewrite, or power an IDE, retain comment text and source locations.

### 5.1. Distinguishing comments from string literals

The lexer must handle string contexts accurately. Example:

~~~text
message = "This // value is text, not a comment"
url = "https://example.com/rules"
~~~

If a lexer naively searches for `//` without knowing it is inside a string literal, it can chop off the rest of the value. Likewise, `/*` inside a string must not open a block comment.

A lexer typically needs states such as normal, string, escape, and block comment to distinguish accurately. Escape rules must also be clear: whether a comment delimiter after an escape character counts as data depends on the DSL's string syntax.

### 5.2. Block comments and nested comments

For block comments, the language must decide whether nesting is permitted. If nesting is unsupported, inner delimiters cannot open a nested comment scope. If supported, the lexer must count nesting depth or use an equivalent mechanism.

Example nested syntax:

~~~text
/*
  Outer explanation
  /*
    Inner note
  */
  Explanation continues
*/
~~~

Supporting nested comments can be convenient when temporarily disabling code that already contains comments, though it complicates the lexer. A small DSL can choose not to support nesting and document that rule explicitly.

### 5.3. Source locations and error messages

When the parser reports errors, line and column numbers must stay consistent even after multiline comments. If the lexer discards comments, it still must update offsets and line counts so error messages point to the exact spot in the original file.

For editor tooling, you can store start and end spans of comments. Those spans support highlighting, text selection, and associating comments with corresponding nodes.

## 6. Comments Do Not Replace DSL Structure

Comments are text for humans or documentation tools. If information must be used by the parser, runtime, or another system to determine behavior, that information should normally be expressed with structured data or formal syntax.

For example, instead of writing:

~~~text
# Retry up to 5 times
call payment-service
~~~

express the retry limit with meaningful structure:

~~~yaml
action:
  name: payment-service
  retry:
    maxAttempts: 5
~~~

A comment can explain *why* five attempts were chosen, while `maxAttempts` is the actual data read by the runtime. If programs need to search, validate, authorize, or report on that information, do not hide it inside free-form comments.

Some DSLs have directives or annotations that look like comments yet actually affect tooling:

~~~text
@deprecated("Use calculateFeeV2")
function calculateFee(order) { ... }
~~~

An annotation is structured syntax recognized by the parser. It differs from ordinary comments even when providing metadata. Similarly, some systems use special comments as compiler or linter directives; document those precisely because they are no longer pure comments.

## 7. Structured Comments and Team Conventions

Free-form comments are easy to write but hard to search and analyze automatically. A team can establish conventions for common tags:

| Tag | Purpose | Usage |
|---|---|---|
| `TODO` | Work remaining to be completed | State what is missing and completion criteria |
| `FIXME` | Known issue requiring a fix | Describe bug and impact |
| `NOTE` | Information worth noting | Explain decisions or constraints |
| `DEPRECATED` | Construct no longer recommended | Specify replacement option |
| `SECURITY` | Security-related notice | State risks and mitigations |

Example:

~~~text
# TODO(TEAM-421): Add rule for partial-refund orders.
# NOTE: Threshold taken from approved credit policy.
rule credit-review {
    when order.total > 50000000
    then require_manual_review()
}
~~~

If automated tools scan these tags, conventions must be stable and consistently formatted. A `TODO` without an owner, issue link, or completion condition can linger indefinitely without aiding maintenance.

Do not turn comments into the sole storage for operational state. For example, a `DONE` tag in a comment can fall out of sync with the issue tracker or actual system state.

## 8. Comments in DSL Documentation

A DSL can provide documentation comments to generate reference pages automatically. Example:

~~~text
/**
 * Determines whether a customer is eligible for a promotion.
 *
 * @param customer the customer to evaluate
 * @return true if the customer is eligible
 * @since 2.0
 */
function isEligible(customer) {
    return customer.status == "ACTIVE"
}
~~~

Documentation tools can extract descriptions and tags to produce reference pages. For quality docs, specify:

- Which elements require doc comments: modules, public functions, rules, or schemas.
- Which tags are supported and their meanings.
- How to document parameters, return types, examples, and versions.
- How to link to other elements.
- How unrecognized or duplicate tags are handled.
- How documentation renders when comments are missing or malformed.

Doc comments should describe public behavior, including preconditions, outputs, and potential errors. Do not merely rephrase the function name into a sentence without adding explanation.

## 9. Preserving Comments During Editing and Formatting

A compiler may not need comments after parsing, whereas an editor or formatter does. If a tool reads a file, builds an AST, and writes it back purely from the AST, comments can be lost because ASTs typically omit trivia.

To preserve content, tools can:

- Keep the source text and track comment positions.
- Attach comments to preceding or following nodes using clear rules.
- Store comments separately from the AST while maintaining source spans.
- Use a concrete syntax tree (CST) or syntax model preserving tokens and trivia.
- Reformat text while preserving comment content and order.

Example:

~~~text
# Rule requested in ticket TEAM-421
rule refund-review {
    when refund.amount > 1000000
    then require_approval()
}
~~~

If a formatter deletes the comment or moves it elsewhere, its association with the rule can be lost. Tools must therefore define whether a comment preceding a node belongs to that node or stands independently between statements.

During refactoring, also consider comments attached to moved expressions. A comment explaining a rule's condition must not accidentally remain stranded above a different rule after reordering code.

## 10. Comment Quality and Style

Comments should add information source code cannot easily express. Useful principles:

1. **Explain why:** state business rationale, technical constraints, or design decisions.
2. **Write close to relevant content:** place comments where readers need the context.
3. **Update alongside changes:** when modifying a rule, verify comments still hold.
4. **Avoid repeating syntax:** do not write comments that merely read out field names or comparisons.
5. **Cite sources for magic numbers:** note the policy, ticket, or document justifying non-obvious thresholds.
6. **Keep comments short and specific:** split lengthy explanations into titled sections or separate docs.
7. **Exclude sensitive info:** avoid tokens, passwords, personal data, or confidential operational details.

Example of an unhelpful comment:

~~~text
# Check if amount is greater than 10000000
when order.total > 10000000
~~~

This comment repeats the expression. Replace it with:

~~~text
# Manual review threshold per corporate credit policy.
when order.total > 10000000
~~~

The second comment provides business rationale and origin. If the threshold changes, maintainers know which policy to consult.

## 11. Security and Limitations of Comments

Comments remain inside source files that are stored, reviewed, packaged, or distributed. Thus, anyone with access to the repository or artifacts can read comments. Never put passwords, API keys, tokens, private keys, customer data, or unpatched vulnerability details into comments.

Comments are also not a safe disabling mechanism. Commenting out an authorization check in one place does not guarantee other call paths are protected. Security controls must be enforced through runtime logic, policies, and permissions at proper boundaries.

If a DSL lets special comments act as directives, tools must validate directives as untrusted input. Do not execute arbitrary comment content simply because it has a special prefix. Only published tags with explicit schemas and permissions should be processed.

## 12. Designing Comment Support in a New DSL

When designing a DSL grammar and tooling, decide upfront:

1. Are comments supported, and what is their purpose?
2. Which delimiters are used for end-of-line and block comments?
3. Can comments appear inside expressions, between tokens, or after values?
4. How are comment markers inside strings handled?
5. Can block comments nest?
6. Are comments dropped from the AST or preserved as trivia?
7. Are there documentation comments or structured tags?
8. How must formatters and editors preserve comments?
9. Can comments contain directives affecting the compiler?
10. Are there lint rules for `TODO`, `FIXME`, or stale comments?

Example simplified grammar for end-of-line comments:

~~~text
COMMENT      : '#' ~[\r\n]* -> channel(HIDDEN);
IDENTIFIER   : [a-zA-Z_] [a-zA-Z0-9_]*;
INTEGER      : [0-9]+;
NEWLINE      : '\r'? '\n';
WHITESPACE   : [ \t]+ -> skip;
~~~

This is an illustrative ANTLR-style snippet. `COMMENT` is routed to a hidden channel so the parser ignores it as ordinary syntax, while tools can still access the token when comments must be preserved. Using `skip` drops the token from the parser stream altogether; that is simpler, though it makes preserving comments when rewriting files harder.

For block comments, the grammar must clearly define opening and closing delimiters, newline handling, EOF inside an unclosed comment, and nesting policy. The lexer must also prioritize context-aware comment scanning to avoid colliding with strings.

## 13. Common Mistakes

### Using comment syntax from another language

Authors may type `//` in YAML or `#` in CSS out of habit. If unsupported by the grammar, the text causes parse errors or gets interpreted as data. Follow the exact DSL's syntax and publish conventions clearly.

### Putting comment markers inside strings

A naive lexer might mistake comment markers inside URLs or text values. Handle string and escape states before scanning comments.

### Assuming standard JSON allows comments

Some editors accept JSONC while service parsers still require standard JSON. Align dialects across editors, validators, and runtimes.

### Losing comments when formatting or serializing

An AST without trivia can drop comments when rewriting files. If tooling must preserve comments, retain source text, tokens, or a suitable CST.

### Stale comments

A comment saying one thing while code does another erodes trust. Update or remove comments when changing logic and rely on tests for actual behavior.

### Using comments in place of configuration data

Information needed by the runtime must live in formal syntax or schemas. Free-form comments are hard to validate, query, and keep consistent.

### Putting secrets into comments

Comments persist in Git history and build artifacts. Never store credentials or sensitive data in comments.

## 14. Process for Using Comments Effectively

In a DSL project, follow a simple workflow:

1. Write comments to explain rationale, assumptions, exceptions, or requirement links.
2. Place comments near the rule, expression, or field they describe.
3. Use standardized tags for remaining work or known issues.
4. During code reviews, inspect both comments and DSL logic.
5. After formatting or refactoring, verify comments remain attached to the intended element.
6. Use linters or scanners to flag overdue `TODO`s and invalid directive comments.
7. Never store secrets or sensitive data in comments.

## 15. Conclusion

Comments are lexical elements enabling DSL authors to convey rationale, context, exceptions, and maintenance notes that executable syntax cannot fully express. A DSL may support end-of-line comments, block comments, doc comments, or structured tags, provided syntax and semantics are clearly defined so the lexer, parser, editor, and formatter handle them consistently.

For execution-only tools, comments can be discarded after scanning. For tools that edit, format, or generate documentation, comments and their source locations should be retained as trivia or in an appropriate syntax model. Behavioral information must be expressed through formal DSL constructs, never hidden in free-form comments.

Use comments to explain why a rule exists, update them with source changes, and keep them concise and accurate. When designing a new DSL, defining delimiters, scope, string interaction, nesting, and comment preservation early makes the language readable and tooling easier to build.
