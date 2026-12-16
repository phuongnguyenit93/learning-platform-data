# Designing Error Messages That Pinpoint Location and Fix

A DSL (Domain-Specific Language) lets users describe rules, queries, pipelines, or desired states using syntax tailored to the business domain. When a specification is wrong, users need to know precisely **where the error is, what is invalid, why it is invalid, and how to fix it**.

Messages like `Invalid configuration` or `Syntax error` only indicate that the system rejected the input. They do not help users locate the fault or understand the contract the DSL requires. A good diagnostic ties the error to a source location, uses DSL terminology, states the relevant facts, and suggests a grounded fix.

Designing error messages is therefore part of language design—not decorative polish at the end of implementation. The parser, name resolver, type checker, validator, and runtime must work together to emit structured diagnostic data so CLIs, IDEs, and APIs present errors consistently.

## 1. A Good Error Message Answers Four Questions

Users encountering an error typically need to know:

1. **Where?** Which file, line, column, or expression span is involved?
2. **What is wrong?** Which token, field name, data type, value, or relationship is invalid?
3. **Why is it wrong?** Which DSL rule failed, and what did the system expect?
4. **How to fix it?** Should they change a token, add a field, fix a type, update a reference, or inspect source data?

For example, instead of reporting only:

```text
Invalid expression
```

report:

```text
orders.dsl:4:18: error[DSL-TYPE-004]: Cannot compare `amount` with a string.
  4 | where amount > "free"
    |                  ^^^^^^
  `amount` has type Decimal, whereas `"free"` has type String.
  help: Remove the quotes and supply a numeric value, e.g. `amount > 100`.
```

Users receive the location, facts about both types, and a concrete fix direction. They do not have to guess what the parser or type checker was checking.

## 2. Diagnostics Should Be Structured Data

Do not build full error strings directly at the detection site via ad-hoc string concatenation. Represent diagnostics as structured data objects and let each interface format them.

A conceptual model might include:

```json
{
  "code": "DSL-TYPE-004",
  "severity": "error",
  "messageKey": "type.compare.incompatible",
  "arguments": {
    "leftExpression": "amount",
    "leftType": "Decimal",
    "rightExpression": "\"free\"",
    "rightType": "String"
  },
  "primaryLocation": {
    "uri": "orders.dsl",
    "range": {
      "start": { "line": 4, "character": 18 },
      "end": { "line": 4, "character": 24 }
    }
  },
  "helpKey": "type.compare.use.numeric.literal",
  "relatedInformation": [],
  "fixes": []
}
```

This is an illustrative schema, not a mandatory standard. What matters is separating the fields:

- **Code:** stable identifier for docs, tests, IDEs, and users to reference.
- **Severity:** level such as `error`, `warning`, `information`, or `hint`.
- **Message key and arguments:** content that can be localized or formatted per interface.
- **Primary location:** main source location for users to inspect.
- **Related information:** supporting locations, such as where a referenced name was declared.
- **Help or notes:** explanations and remediation guidance.
- **Fixes:** automated source edits when safe to apply.

### 2.1. Why Are Stable Error Codes Needed?

Codes like `DSL-NAME-002` or `DSL-TYPE-004` enable:

- Documentation links targeting a specific error category.
- Users searching for solutions regardless of translated phrasing.
- IDEs recognizing errors and offering corresponding quick fixes.
- Tests asserting exact error types rather than brittle prose comparisons.
- Tracking error-category metrics across releases.

Do not reuse the same code for two distinct root causes. Likewise, do not change a code merely because phrasing or translations were refined. If error semantics shift substantially, consider versioning or documenting the change.

### 2.2. Severity Must Carry Consistent Meaning

A common convention:

| Level | Meaning | Example |
| --- | --- | --- |
| `Error` | Specification cannot be accepted or executed safely | Syntax error, incompatible types, missing required reference. |
| `Warning` | Specification still runs, yet likely unintended or risky | Deprecated field, potentially lossy conversion. |
| `Information` | Helpful context about interpretation or behavior | A default configuration value was applied. |
| `Hint` | Improvement suggestion or minor cleanup | Expression can be simplified or use a canonical name. |

Never downgrade an error that makes results unreliable to a warning just to keep builds green. Conversely, do not turn every stylistic preference into an error unless the DSL requires it.

## 3. Source Locations Must Be Precise Enough to Navigate and Fix

A *source location* lets users jump straight to the problem. At minimum, a diagnostic needs a URI or filename and a start position. Better is a full *range* from start to end.

DSL example:

```text
pipeline monthly_sales {
    source "orders.csv"
    where amount > "free"
    group by region
}
```

If the error is on the literal `"free"`, the range should highlight just that literal—not the whole file or entire pipeline.

### 3.1. Use Source Spans Instead of Storing Only Line Numbers

A source span typically includes:

- File or URI.
- Start position.
- End position.
- Optional origin metadata if code was included, generated, or macro-expanded.

Ranges commonly use an exclusive end position (*half-open range*). This convention simplifies string slicing and applying text edits. Document this convention explicitly in the parser and API.

### 3.2. Distinguish Offsets, Lines, and Columns

Parsers often track character or byte offsets; user interfaces display lines and columns. These measurements can differ:

- UTF-8 byte offsets differ from character counts.
- Java `String` uses UTF-16 code units; some Unicode characters span two code units.
- Tabs can occupy multiple display columns.
- Combining diacritical marks may consist of multiple code points yet render as one grapheme.

If the DSL supports Unicode, define clearly whether columns are measured in bytes, UTF-16 code units, Unicode code points, or display columns. When integrating with Language Server Protocol, match the encoding negotiated with the client. Avoid converting back and forth repeatedly without a single source of truth.

### 3.3. 1-Based Lines and Columns for Users

CLIs typically display 1-based lines and columns for readability:

```text
orders.dsl:3:18
```

In machine APIs or protocols, indices may be 0-based. Keep internal representations separate from formatters and convert in a single place.

### 3.4. Errors at End of File

When the parser expects more tokens and hits EOF, point the location to the end of file or immediately after the final token. Example:

```text
pipeline monthly_sales {
    source "orders.csv"
```

The message should state that the `pipeline` block is unclosed and the parser expected `}`. Highlighting the EOF position is usually clearer than highlighting the last valid token as if it were wrong.

## 4. Primary Locations and Related Locations

An error can involve multiple locations. For example, a DSL references `customer_region`, which is undeclared in the current scope. The primary location is the reference site; related locations might be a similarly named field or a declaration in another scope.

Example:

```text
pipeline report {
    source "orders.csv"
    group by customer_region
}
```

If the source schema only contains `region`, the diagnostic can be:

```text
orders.dsl:3:14: error[DSL-NAME-002]: Field `customer_region` not found.
  3 |     group by customer_region
    |              ^^^^^^^^^^^^^^^
  note: Source `orders.csv` defines field `region`.
  help: If you meant to group by region, change to `group by region`.
```

The primary location guides the fix. Related information explains supporting facts or relevant declarations.

### 4.1. Do Not Mislabel the Declaration as the Fault Site

If an expression fails because it references a variable of an incompatible type, the primary location should be at the offending usage. Attach the declaration location as related info so users can inspect the original type or value.

If a declaration itself is invalid—such as a duplicate variable name—the primary location can be the second declaration, with the first declaration attached as related information.

## 5. Classifying Errors by DSL Stage

A DSL typically executes across multiple processing stages. Classifying errors by stage ensures messages state the real issue instead of calling everything a syntax error.

```mermaid
flowchart TD
    A[Source text] --> B[Lexing]
    B --> C[Parsing]
    C --> D[Name resolution]
    D --> E[Type checking]
    E --> F[Semantic validation]
    F --> G[Execution planning]
    G --> H[Runtime]
```

### 5.1. Lexical Errors

The lexer cannot recognize a character or character sequence under token rules.

Example:

```text
where amount @ 10
```

If `@` is not a valid operator there, report the character and which token kinds are valid. Avoid saying merely `Unexpected character` without location or guidance.

### 5.2. Syntax Errors

The parser receives tokens, yet the token sequence does not match the grammar.

Example:

```text
where amount >
```

After `>`, the parser expected an expression, but hit end-of-line or EOF. Diagnostics should name the expected token kinds and where parsing stalled.

### 5.3. Name Resolution Errors

A field, variable, function, module, or policy name does not exist in the current scope.

Example:

```text
group by custmer_region
```

If the schema defines `customer_region`, the system can suggest the close match. Suggestions must respect scope and valid symbol kinds rather than matching globally by string distance.

### 5.4. Type Errors

Expressions have types incompatible with the operator or function parameter.

Example:

```text
where amount > "100"
```

If `amount` is `Decimal`, comparing against `String` can be rejected. The message should cite both actual and expected types.

### 5.5. Semantic or Constraint Errors

Syntax and types may be valid, yet the specification still violates domain rules.

Example:

```text
retry max_attempts = 0
```

If attempts must exceed 0, this is a value or semantic validation error, not a syntax error.

### 5.6. Environment and Runtime Errors

A specification may be valid, yet at runtime a file is missing, a service is unreachable, or permissions are insufficient. Separate DSL authoring errors from environment errors.

Example:

```text
source "orders.csv"
```

If the file does not exist, report the resolved path, base directory used, and verification steps. Never report `Unknown source syntax` when syntax is completely valid.

## 6. Designing Message Content: Specific, Concise, Actionable

A message should prioritize:

- Concept names in the DSL's own vocabulary.
- Actual values or types encountered.
- Expected conditions or values.
- Actionable remediation steps.

Good example:

```text
error[DSL-CONFIG-006]: `max_attempts` must be between 1 and 10; got 0.
help: Set `max_attempts` to an integer from 1 to 10.
```

Poor example:

```text
Bad value.
```

Messages should not be overly verbose or repeat the entire manual. Use notes or documentation links for deeper explanations.

### 6.1. State What Is Wrong First, Then Explain

Suggested order:

1. Error code/name and location.
2. Violated condition.
3. Actual and expected values if helpful.
4. One viable fix.
5. Additional notes if needed.

Never lead with stack traces, internal class names, or parser jargon unfamiliar to DSL authors.

### 6.2. Avoid Vague or Blaming Messages

Avoid phrases like `You did it wrong`, `Invalid thing`, or `Something failed`. Use neutral descriptions:

- `Field not found...`
- `This expression requires type Decimal...`
- `Missing closing brace...`
- `Value out of range...`
- `Unable to read file...`

Messages should describe the state of the specification without judging the author.

### 6.3. Use Consistent Terminology

If a DSL calls a concept `pipeline`, do not alternate between `workflow` and `job` unless they represent distinct concepts. Consistent terminology aligns documentation, editors, and errors into one learnable system.

## 7. Suggesting Fixes and Quick Fixes

Diagnostics can offer text *suggestions* or automated *quick fixes*. Keep these distinct:

- **Suggestion:** describes how the user can fix the issue; the user decides and edits manually.
- **Quick fix:** contains concrete text edits that an IDE or tool can apply directly.

Suggestion example:

```text
help: Did you mean `customer_region` instead of `custmer_region`?
```

Structured quick fix example:

```json
{
  "title": "Change to `customer_region`",
  "applicability": "safe",
  "edits": [
    {
      "range": {
        "start": { "line": 2, "character": 13 },
        "end": { "line": 2, "character": 26 }
      },
      "newText": "customer_region"
    }
  ]
}
```

### 7.1. Automate Fixes Only When Sufficiently Certain

Mark a quick fix as `safe` only when:

- There is one unambiguous correction.
- The edit scope is small and exact.
- Applying it does not alter intent unexpectedly.
- The text edit will not overwrite newer user changes.

If multiple similar names match, list the candidates instead of picking one automatically. If a fix could alter semantics, offer only a suggestion or require user confirmation.

### 7.2. Never Suggest a Fix That Masks the Root Cause

For example, when `String` cannot be compared with `Decimal`, blindly inserting a type cast might corrupt data semantics or defer the failure to runtime. Suggestions should reflect the domain and DSL contract rather than merely making the expression compile.

### 7.3. Test Quick Fixes Like First-Class Features

For each fix:

- Does the range cover the exact target span?
- Does the replacement text produce valid syntax?
- Does the fix preserve surrounding comments and whitespace?
- Does applying the fix eliminate the target diagnostic?
- If the file changed meanwhile, does the tool reject stale edits?

## 8. Close-Match Detection (Did-You-Mean)

When a symbol cannot be resolved, the DSL can suggest close names using edit distance or similar heuristics.

Example:

```text
group by custmer_region
```

If the scope only contains `customer_region` and `region`, suggest `customer_region`.

To keep suggestions helpful:

- Compare only against symbols accessible in the current scope.
- Prefer symbols of the same kind (e.g., fields with fields).
- Enforce a similarity threshold to avoid noisy lists.
- Account for the DSL's case-sensitivity rules.
- Never include sensitive or unauthorized symbols in suggestions.
- Never auto-apply when multiple candidates score similarly.

Suggestions are hints, not proof that the author definitely intended the proposed name.

## 9. Parser Recovery: Continuing Analysis Without Flooding Fake Errors

Upon hitting a syntax error, a parser can either halt immediately or attempt recovery to find further errors. Halting immediately prevents cascading false diagnostics yet displays only one error per run. Recovery lets users fix multiple errors in one pass, though poorly designed recovery generates dozens of bogus errors.

### 9.1. Synchronization Points

A common technique skips tokens until a synchronization point such as `;`, `}`, or the start of a new declaration, then resumes parsing.

```text
rule first {
    when amount >
}

rule second {
    when region == "NORTH"
}
```

If the parser recovers at `}`, it can still parse `rule second` and report any independent error inside it.

### 9.2. Error Nodes in the AST

The parser can emit error nodes into the Abstract Syntax Tree (AST) instead of returning `null` or corrupting the entire tree.

Conceptual example:

```text
BinaryExpression
  left: Identifier(amount)
  operator: GreaterThan
  right: ErrorExpression
```

The type checker recognizes `ErrorExpression` and suppresses secondary type errors caused solely by an unparsed subexpression.

### 9.3. Suppress Cascading Diagnostics

If a field name fails resolution, downstream stages should not simultaneously report:

- Unknown field type.
- Unable to pick overload.
- Unable to infer expression type.
- Unable to generate execution plan.

All of those may stem from the single root error. Mark the symbol or expression with an unknown/error type and suppress cascading secondary errors.

### 9.4. Do Not Suppress Independent Errors

Cascade suppression does not mean ignoring everything after the first error. If another block has an independent defect, the parser and validator should still report it. Distinguish root errors, cascading errors, and independent errors.

### 9.5. Cap Maximum Diagnostics

A heavily broken file can produce huge output. Cap displayed errors—for instance, the first 50—and state how many remaining errors were omitted if known. Never silently truncate the list without informing the user.

## 10. Errors Spanning Multiple Files, Includes, or Macros

DSLs may support imports, includes, templates, or macros. Errors can originate inside referenced files or inside expanded code.

Example:

```text
include "common-rules.dsl"
```

If a rule inside the included file fails, the diagnostic should point to the file containing that rule, with related information showing where it was included.

### 10.1. Preserve Source Mapping During Macro Expansion

If a macro expands into an invalid expression, users need to know:

- The location inside the macro definition.
- The macro invocation site that produced the expression.
- Whether to fix the invocation or the macro definition.

A diagnostic can place its primary location at the invocation and related location at the macro definition, or vice versa depending on error kind. Keep explicit mappings between generated nodes and original sources.

### 10.2. Never Point Only to Auto-Generated Files

If users cannot edit generated files, pointing solely there gives them no path to fix the issue. Trace source maps back to the authored configuration or DSL source and state clearly which source generated the failing construct.

## 11. Rendering Errors Across CLI, IDE, and API

The same structured diagnostic can be presented across multiple interfaces.

### 11.1. CLI

The CLI should display file, line, column, severity, code, source snippet, and help:

```text
orders.dsl:4:18: error[DSL-TYPE-004]: Cannot compare Decimal with String.
  4 | where amount > "free"
    |                  ^^^^^^
  note: `amount` has type Decimal; literal has type String.
  help: Use a numeric literal, e.g. `amount > 100`.
```

If the terminal supports color, use color to distinguish severities without relying solely on color to convey meaning. Output must remain readable when redirected to files or run without ANSI support.

### 11.2. IDEs and Language Servers

IDEs use source ranges to underline errors, show hover messages, list related information, and offer quick fixes. The Language Server Protocol defines diagnostic and code-action structures for server-editor communication.

With LSP, match range/position conventions and synchronize document versions. Stale diagnostics must never be applied to an edited buffer.

### 11.3. APIs or Web UIs

APIs can return configuration errors in machine-readable formats:

```json
{
  "code": "DSL-CONFIG-006",
  "severity": "error",
  "path": "pipeline.retry.max_attempts",
  "message": "max_attempts must be between 1 and 10.",
  "actual": 0,
  "expected": "integer between 1 and 10"
}
```

For YAML/JSON, a JSON Pointer or path like `pipeline.retry.max_attempts` can be more helpful than bare lines/columns. If the parser tracks source spans, provide both.

## 12. Internationalization and Message Language

A DSL may serve teams using different UI languages. Never use translated message prose as an error identifier.

A solid model separates:

- Stable error codes.
- Message templates or message keys.
- Typed arguments.
- Locale-specific translations.
- Version-aware help/documentation links.

For example, key `type.compare.incompatible` can render in Vietnamese or English without changing `DSL-TYPE-004`.

### 12.1. Do Not Arbitrarily Translate DSL Identifiers and Tokens

Field names, keywords, and literal values must appear verbatim as written in source. Explain them in the user's language, but never translate token names such that users cannot find them in the file.

### 12.2. Message Sentences Need Explicit Placeholders

Avoid building sentences by concatenating fragments in fixed order, since grammar differs across languages. Use message templates with named placeholders and locale-aware formatters.

### 12.3. Locales Must Never Alter Semantics

Displayed numbers in messages may format commas or periods per locale, yet DSL source text must obey the DSL grammar. Never accidentally use UI formatting rules to parse literals under a user's locale.

## 13. Security and Privacy in Diagnostics

Error messages can accidentally leak:

- Absolute server file paths.
- Internal table, schema, or resource names.
- Tokens, passwords, API keys, or secrets.
- Personal data embedded in source lines or payloads.
- Stack traces and internal implementation details.

Separate information meant for DSL authors from information meant for internal logs. Users need enough facts to fix their specification, not secrets or sensitive infrastructure details.

Apply these safeguards:

- Redact secrets before constructing or rendering diagnostics.
- Do not echo entire inputs if they might contain sensitive data.
- Normalize displayed paths to avoid exposing server roots.
- Escape rendered content for HTML or terminals to prevent injection.
- Never interpolate raw user input into shell command examples in help text.
- Cap message lengths, snippet sizes, and diagnostic counts.
- Enforce authorization when serving source context via APIs or IDEs.

Full stack traces can go to protected logs tagged with a correlation ID, while user interfaces show error codes and sanitized details.

## 14. Example: Designing Diagnostics for a Pipeline DSL

Suppose a DSL supports:

```text
pipeline monthly_sales {
    source "orders.csv"
    where amount > 100
    group by region
    aggregate sum(amount) as revenue
}
```

Source schema contains:

```text
amount: Decimal
region: String
status: String
```

We can define several diagnostics:

| Code | Stage | Trigger condition | Core content |
| --- | --- | --- | --- |
| `DSL-PARSE-001` | Parse | Missing `}` | Expected `}` to close pipeline. |
| `DSL-NAME-002` | Name resolution | Nonexistent field | Field not found; suggest close matches. |
| `DSL-TYPE-004` | Type checking | Comparing `Decimal` with `String` | Show actual and expected types. |
| `DSL-CONFIG-006` | Validation | `max_attempts` out of bounds | Show valid range and actual value. |
| `DSL-IO-003` | Runtime/environment | Source file missing | Show resolved path and checked location. |

### 14.1. Syntax Error Example

Source:

```text
pipeline monthly_sales {
    source "orders.csv"
    where amount > 100
```

Diagnostic:

```text
orders.dsl:4:1: error[DSL-PARSE-001]: Pipeline `monthly_sales` is unclosed.
  4 | <end of file>
    | ^
  expected: `}`
  help: Add `}` at the end of the pipeline.
```

### 14.2. Nonexistent Field Example

Source:

```text
group by regoin
```

Diagnostic:

```text
orders.dsl:1:10: error[DSL-NAME-002]: Field `regoin` not found.
  1 | group by regoin
    |          ^^^^^^
  note: Closest field in source is `region`.
  help: Change `regoin` to `region` if that is the field you intended.
```

### 14.3. Incompatible Type Example

Source:

```text
where amount > "100"
```

Diagnostic:

```text
orders.dsl:1:16: error[DSL-TYPE-004]: Cannot compare Decimal with String.
  1 | where amount > "100"
    |                ^^^^^
  help: Use numeric literal `100` if you want a numeric comparison.
```

### 14.4. Environment Error Example

Source:

```text
source "orders.csv"
```

Diagnostic:

```text
orders.dsl:1:8: error[DSL-IO-003]: Source file `orders.csv` not found.
  1 | source "orders.csv"
    |        ^^^^^^^^^^^^
  note: Relative paths resolve from project directory `/workspace/reports`.
  help: Verify the filename, working directory, or update the source path.
```

In production, display the base directory only if the user is authorized to see it; otherwise show a relative path or sanitized context.

## 15. Diagnosing Multiple Errors While Staying Focused

A file may contain several independent errors. Rather than halting on the first error, the DSL can collect a set of diagnostics. Still, users need to see root errors first.

Ordering can prioritize:

1. Fatal parser errors preventing continuation.
2. Independent name-resolution and type errors.
3. Validation errors on valid nodes.
4. Warnings and hints.

This ordering is a UX choice, not a universal requirement across all compilers. What matters is preventing secondary errors from burying root causes.

### 15.1. Consolidating Duplicate Errors

An unresolved symbol may be referenced multiple times. You can report an error at each reference while avoiding repeating generic errors at every downstream stage. A diagnostic can link related locations if doing so clarifies impact.

### 15.2. Do Not Merge Unrelated Errors Just Because They Share a Line

If a single line has two independent mistakes—such as a missing field and a malformed literal—keep both diagnostics if each can be fixed separately. Collapsing them into `Invalid line` discards useful context.

### 15.3. Deterministic Ordering

When analyzing the same file repeatedly, diagnostic order should be deterministic by position, severity, or a published rule. Deterministic output stops IDEs from flickering, reduces flaky tests, and makes comparisons easier.

## 16. Designing Errors for Validation and Runtime

Not every error maps to a bad token. A rule can be syntactically and type-valid yet fail at runtime due to data issues.

Example:

```text
pipeline daily_report {
    source "orders.csv"
    where amount > 100
}
```

If the file is readable yet lacks an `amount` column, that is a schema mismatch. If the column exists yet values fail to parse, that is a data validation failure. If storage is unreachable, that is an environment error.

Diagnostics should distinguish:

| Category | Example | Remediation direction |
| --- | --- | --- |
| Source/parse | Invalid token | Fix DSL source. |
| Schema/type | Missing column or mismatched type | Fix schema, mapping, or expression. |
| Data validation | Specific rows have bad values | Fix data, quarantine, or declare error policy. |
| Environment | File, database, or service unavailable | Check permissions, connectivity, and deployment config. |
| Runtime limit | Timeout or resource budget exceeded | Optimize specification or adjust limits per policy. |

### 16.1. Linking DSL Locations to Runtime Data

If an error occurs while processing a data row, the diagnostic can include two locations:

- The DSL expression position that requested the conversion.
- The record or field location in the data source, if line/record identity exists.

Example:

```text
orders.dsl:3:11: error[DSL-DATA-005]: Cannot convert value `unknown` in column `amount` to Decimal.
  note: Source orders.csv, record 128, column amount.
  help: Fix data at this record or declare an invalid-value handling policy.
```

Never dump entire records into error messages if they contain sensitive data. Display only the field, location, and sanitized or truncated value.

## 17. Testing Diagnostic Quality

Testing errors means more than checking that an exception was thrown. Verify codes, ranges, severities, related locations, help text, and stability.

### 17.1. Golden Tests or Snapshot Tests

For a known DSL input file, store expected diagnostics. Tests can assert:

- Diagnostic code.
- Severity.
- Source range.
- Message arguments.
- Related information.
- Help or quick fixes.
- Display ordering.

CLI text formatter snapshots help validate UX, yet keep separate structural tests to avoid brittle coupling to translated wording.

### 17.2. Source Location Tests

Cover:

- Single-line and multi-line constructs.
- Tabs and spaces.
- Unicode characters and Vietnamese diacritics.
- CRLF and LF line endings.
- Included files.
- Macros or generated code.
- Errors at EOF.
- Half-open end positions.

### 17.3. Parser Recovery and Cascade Tests

- Two independent syntax errors in the same file.
- One syntax error that would otherwise trigger fake type errors.
- One unresolved name referenced multiple times.
- Parser recovering at closing braces and continuing to parse subsequent declarations.
- Diagnostic count caps reported clearly.

### 17.4. Quick Fix Tests

- Applying the fix yields valid source.
- The target diagnostic disappears after applying the fix.
- Unrelated regions remain untouched.
- Stale buffers are not overwritten.
- Fixes do not guess among ambiguous candidates.

### 17.5. Security and Localization Tests

- Secrets never appear in messages or snippets.
- Control characters are escaped.
- Displayed paths conform to security policy.
- Message templates localize without altering codes.
- Source identifiers and tokens remain untranslated.

## 18. Common Anti-Patterns

| Anti-pattern | Problem | Better design |
| --- | --- | --- |
| Returning only `Invalid input` | No location or fix guidance | Provide code, range, message, and concrete help. |
| Reporting only line numbers | Hard to pinpoint the faulty subexpression | Propagate source spans from lexer/parser to diagnostics. |
| Calling every failure a syntax error | Users fix the wrong layer | Classify lexical, parse, name, type, semantic, and runtime errors. |
| Exposing stack traces to DSL authors | Leaks internals and confuses users | Show domain errors; log stack traces securely. |
| Dumping whole files in messages | Noisy and risks data exposure | Use short snippets and exact ranges. |
| Suggesting names from all system symbols | May leak unauthorized symbols | Suggest only within user-accessible scopes. |
| Auto-applying fuzzy fixes | Can silently corrupt intent | Offer quick fixes only when unique and safe. |
| Flooding cascading errors after one root bug | Overwhelms users with false positives | Use error AST nodes and suppress cascades. |
| Changing message codes by language | Breaks search and automation | Keep codes stable; localize messages separately. |
| Showing absolute paths or secrets | Security risk | Redact and apply permission-aware formatters. |
| Relying solely on text snapshots in tests | Couples range/code checks to wording | Test structured diagnostics and formatters separately. |

## 19. Process for Designing Diagnostics in a DSL

When building a parser, validator, or runtime, follow these steps:

1. **Define error categories:** lexical, syntax, name, type, semantic, environment, or runtime.
2. **Define diagnostic codes:** stable and documented.
3. **Design source spans:** propagate locations from tokens/AST through all stages.
4. **Define primary and related locations:** pinpoint the fix site and related context.
5. **Create structured diagnostics:** severity, code, arguments, help, notes, and fixes.
6. **Write DSL-aligned messages:** specific, neutral, and actionable.
7. **Design recovery:** synchronization points, error nodes, and cascade suppression.
8. **Provide grounded suggestions:** auto-fix only when safe.
9. **Separate formatters:** CLI, IDE, API, and localization share one diagnostic model.
10. **Protect sensitive data:** redact secrets, escape output, and bound output size.
11. **Test:** codes, ranges, Unicode, multi-error files, quick fixes, recovery, and security.
12. **Monitor quality:** track error code frequency, quick-fix usage, and user feedback.

## 20. Connection to Declarative Specifications

A DSL lets users describe desired outcomes or rules while the engine handles parsing and execution. Because authors do not write step-by-step procedural instructions, they rely heavily on the engine's ability to explain why a specification is invalid.

Good diagnostics are part of the contract between the DSL and its users:

- Grammar defines valid structures.
- The type system defines how values combine.
- Semantic validation enforces domain constraints.
- Runtime surfaces data and environment failures.
- The diagnostic model explains violations at the right layer and ties them to source.

When all layers emit structured diagnostics, CLIs, IDEs, and APIs present errors uniformly. Users immediately see what to fix, while tooling can support quick fixes, documentation links, and quality metrics without parsing free-form error text.

## Conclusion

DSL error messages must pinpoint location, root cause, and remediation. Achieve this by preserving source spans across every stage, classifying errors at the proper layer, and emitting structured diagnostics with stable codes, severities, message arguments, related locations, and safe quick fixes.

Parser recovery must continue safely without cascading fake errors; formatters must support CLIs, IDEs, and APIs; localization must never alter semantics; and sensitive data must be redacted before rendering. When diagnostics are designed as part of the language contract, a DSL becomes far easier to learn, debug, and trust.
