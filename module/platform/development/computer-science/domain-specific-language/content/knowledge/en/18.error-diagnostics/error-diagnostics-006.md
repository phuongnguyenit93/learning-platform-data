# Clear Error Messages in a DSL

A DSL (*Domain-Specific Language*) must help users write descriptions for a specific domain, such as data queries, policy declarations, infrastructure configuration, workflows, or business formulas. When input has invalid syntax or violates domain rules, the system must explain the issue clearly. A message stating only "Syntax error" or "Invalid input" signals an error without helping the author locate its cause.

**Clear diagnostics** are information generated when a lexer, parser, semantic analyzer, type checker, validator, or runtime detects an issue. A good diagnostic indicates where the error occurred, what the system expected, what the input actually contained, and what the user can do next.

For example, a task-configuration DSL might contain:

```text
task "build" {
    command = "gradle build"
    timeout = "fast"
}
```

If `timeout` expects a `Duration` type, an "Invalid value" message is insufficient. The user needs to know that `timeout` must be a duration, the current value is a string, and examples like `30s` or `2m` are valid.

Error messages are part of language design and user experience. Clear wording helps users fix bugs faster, reduces back-and-forth with the development team, and makes the DSL more trustworthy.

## 1. What is a diagnostic?

A **diagnostic** is a record describing an issue or informational note detected during DSL processing. A diagnostic can be an error, warning, or informational aid for the user.

Different phases can emit diagnostics:

- **Lexer:** invalid characters, unclosed strings, malformed literals.
- **Parser:** missing block-closing braces, misplaced operators, missing operands.
- **Semantic analyzer:** non-existent property names, invalid references, unsupported operations.
- **Type checker:** incompatible data types, mismatched argument types, inapplicable operators.
- **Domain validator:** values outside business limits, conflicting options.
- **Runtime:** unreachable resources, service rejections, or execution conditions no longer holding.

Diagnostics are not synonymous with exceptions. An exception is typically a mechanism signaling an abnormal condition during program execution. A diagnostic is structured information designed for presentation to DSL authors, tools, or downstream systems. Applications may catch exceptions and turn them into appropriate diagnostics, but should never dump raw internal stack traces as user-facing error messages.

### How do diagnostics differ from logs?

Logs primarily serve operations and system investigation. Diagnostics serve people authoring, validating, or running DSLs.

| Characteristic | Diagnostic | Log |
|---|---|---|
| Target audience | DSL authors, editors, CLI | Developers, operators |
| Goal | Explain issues and remediation | Record events and technical context |
| Source location | Usually crucial | May be absent |
| Phrasing | In domain language | May be heavily technical |
| Format | Structured, user-oriented | Usually conforms to log schema |
| Sensitive data | Show only what is necessary | Follows logging policies |

A diagnostic may be written to logs, yet the two kinds of records should maintain distinct purposes and detail levels.

## 2. Components of a good error message

Not every error needs every field, yet a helpful diagnostic usually contains:

1. **Severity:** level such as error, warning, or info.
2. **Error code:** stable identifier for lookup and reference.
3. **Title or message:** brief description of the issue.
4. **Source location:** where the error occurred in the file or input.
5. **Source excerpt:** relevant source snippet, if safely displayable.
6. **Expected:** what the system expected.
7. **Found:** what the system actually received.
8. **Explanation:** why the construct or value is invalid.
9. **Suggestion:** an actionable repair step.
10. **Related locations:** related sites, such as the original declaration or a conflicting reference.
11. **Documentation link:** detailed docs if the issue is complex.

Example:

```text
error DSL-TYPE-014: timeout must be a Duration value

  --> pipeline.dsl:3:15
   |
 3 |     timeout = "fast"
   |               ^^^^^^
   |
   = expected: Duration, such as 30s or 2m
   = found: String "fast"
   = help: change the value to 30s if you want to wait 30 seconds
```

This message tells the user which property failed, where it failed, which type is required, which type was supplied, and an applicable fix.

### Prioritize critical information

Users usually need to know the issue and location before reading technical details. A logical ordering:

- First line: primary problem.
- Next: location and source excerpt.
- Then: expected vs. actual.
- Finally: suggestions or documentation links.

Avoid opening with parser class names, stack traces, internal production names, or compiler source references if those details do not help the user fix the problem.

## 3. Writing concise, specific, user-oriented messages

An understandable message states directly what is wrong. Avoid vague, passive phrasing or merely repeating internal error names.

| Less helpful message | Clearer message |
|---|---|
| Invalid input | Property `timeout` requires a duration value |
| Parse failed | Missing closing brace for `task` block |
| Type mismatch | `retries` requires an integer; got string `"three"` |
| Unknown symbol | Field `customer.region` was not found on type `Customer` |
| Operation failed | Could not read configuration file at the provided path |
| Unexpected token | Expected a condition after `AND`, found block closing brace |

### Use domain terminology

If DSL users are operations specialists, messages should say "environment name" or "service" instead of "AST node" or "symbol table". If the DSL targets developers, terms like identifier, expression, or type may fit well.

Example:

- Business DSL: "Customer code was not found in the selected list."
- Developer DSL: "Identifier `customerId` is not declared in the current scope."

The same error may warrant different phrasing depending on the user group. Diagnostic vocabulary should align with DSL documentation and UI.

### Avoid blaming the user

Messages should describe the state of the input or language requirements, not judge the author. Write "This value must be between 1 and 10" instead of "You entered a wrong value". Neutral phrasing keeps the user focused on fixing the issue.

## 4. Pinpointing the error location in source code

A message with text alone and no location forces users to search manually. For text-based DSLs, source location is critical.

Location may include:

- File name or input source.
- Line number.
- Column number.
- Start and end offsets.
- *Source span* covering the relevant segment.

Example:

```text
pipeline.dsl:8:12-8:18
```

This indicates the error lies on line 8, from column 12 to column 18 under the tool's display convention.

### Highlight the exact offending snippet

Suppose the user writes:

```text
task "deploy" {
    retries = "many"
}
```

The message should highlight the string `"many"` because that is the value with the incompatible type. Highlighting the entire line or entire file makes it harder for users to spot the exact component to fix.

### Locations can be ranges, not just points

Some errors involve multiple source segments. For example, a duplicate property declaration may need to show both the new declaration and the first declaration:

```text
defaults {
    timeout = 30s
}

task "build" {
    timeout = 60s
    timeout = 90s
}
```

The diagnostic can point to the second declaration and link back to the first declaration to explain the conflict.

### Line and column conventions

Conventions must be consistent:

- Are lines and columns 0-based or 1-based?
- Are columns measured in bytes, code points, UTF-16 code units, or display characters?
- How are tabs displayed?
- How are Unicode combining characters counted?
- Are source spans inclusive of the last character or half-open intervals?

Editors and CLIs may use different presentations, yet internal locations need clear rules for consistent conversion. When source text contains Vietnamese or Unicode characters, counting columns in bytes can cause underlines to shift away from the visible characters.

## 5. Explaining expected vs. actual

One of the most effective ways to explain an error is stating **expected** and **found**.

Example:

```text
error: expected an expression after operator >=
  found: keyword then
```

Or:

```text
error: property retries requires Integer
  expected: an integer from 0 to 5
  found: String "three"
```

This helps the user grasp the violated rule without reading the full grammar specification.

### Expected should not be an overly long technical list

A parser may permit dozens of valid tokens at a given spot. Displaying the entire internal token list makes messages unreadable.

Instead of listing `IDENTIFIER`, `STRING`, `NUMBER`, `TRUE`, `FALSE`, `LPAREN`, `NOT`, `NULL`, and more, group them conceptually:

```text
Expected a value or expression after the comparison operator.
```

If users want more details, tools can reveal the token list in an expandable section or debug mode.

### State value ranges explicitly

"Invalid value" is insufficiently specific. If a constraint exists, state it:

```text
error: retries must be between 0 and 5
  found: 8
  help: choose an integer from 0 to 5
```

For properties with units, state the units as well:

```text
timeout requires a duration value, such as 500ms, 30s, or 2m.
```

## 6. Distinguishing error categories to choose phrasing

Good messages depend on the phase that caught the error. Do not label every problem a syntax error.

### 6.1. Lexical error

The lexer cannot recognize a character sequence as a valid token.

```text
name = "catalog
```

Clear message:

```text
String is missing a closing double quote.
Add a double quote at the end of the name value.
```

### 6.2. Syntax error

Tokens are valid, yet order or structure violates the grammar.

```text
when order.total >=
then shipping.fee = 0
```

Clear message:

```text
Expected a value or expression after operator >=.
Parser encountered keyword then instead.
```

### 6.3. Name resolution error

Syntax is valid, yet the name does not exist or is out of scope.

```text
when order.totla > 100000
```

Message:

```text
Property "totla" was not found on Order.
Did you mean "total"?
```

### 6.4. Type error

Names and structure are valid, yet data types are incompatible.

```text
retries = "three"
```

Message:

```text
retries requires an integer, but the current value is a string.
Valid example: retries = 3
```

### 6.5. Domain validation error

Value has the right type yet violates a business rule.

```text
discount = 150%
```

Message:

```text
discount cannot exceed 100%.
Current value is 150%.
```

### 6.6. Runtime error

The construct passed parsing and validation, yet the operation cannot complete in the execution environment.

```text
Unable to connect to the shipping service.
Check the service status or retry later.
```

Distinguishing error types lets users know whether to fix text, update the domain model, or inspect the runtime environment.

## 7. Fix suggestions must be specific and safe

A diagnostic can include a **help** or **suggestion** section. A good suggestion points to an actionable step instead of generically saying "please check again".

Examples:

- "Add a closing brace to end the `task` block."
- "Change `retries` to an integer between 0 and 5."
- "The intended field name may be `total`."
- "Add a `region` declaration inside the `environment` block."

### Distinguishing suggestions from automatic fixes

Some tools propose quick fixes. Only when the user accepts should the editor modify the text.

For example, with a nearly matching field name:

```text
order.totla
```

the tool can propose replacing `totla` with `total`. This should be a previewable suggestion because the system cannot always be certain which field the user meant.

### Suggest only with sufficient basis

Do not emit fix suggestions based on weak guesses. If multiple similar choices exist, list several candidates or ask the user to inspect the schema.

Example:

```text
Field "status" not found.
Available fields: state, statusCode, paymentStatus.
```

In this case, automatically picking one field could alter business meaning.

### Do not silently modify content when reporting errors

Diagnostic messages serve to explain. If an editor supports auto-fix, edits require a preview or explicit user approval. Never silently modify policies, configurations, or rules being edited.

## 8. Using stable error codes

A *diagnostic code* helps reference an issue category without depending solely on display wording.

Examples:

| Code | Meaning |
|---|---|
| `DSL-PARSE-001` | Missing block closing delimiter |
| `DSL-NAME-004` | Identifier not found |
| `DSL-TYPE-014` | Incompatible value type |
| `DSL-DOMAIN-008` | Value exceeds business limit |
| `DSL-RUNTIME-003` | Service unreachable |

Error codes are valuable for documentation, support lookups, diagnostic filters, error-frequency analytics, automation, and cross-version test stability.

### Codes must remain stable

If wording improves or is translated into another language, the code should stay unchanged as long as the error kind has not changed. Never reuse an old code for a completely different meaning, as external tools may depend on it.

Codes can be grouped by parser, name resolution, type checking, validation, and runtime. Codes should be short enough for users to reference and clear enough to document.

## 9. Severity – levels of seriousness

Diagnostics usually have a severity so users know whether the issue blocks further processing.

- **Error:** defect preventing the specification from being accepted or safely executed.
- **Warning:** construct can still be processed, yet risks unwanted behavior or uses deprecated features.
- **Info:** informational note helping users understand status or outcomes.
- **Hint:** optional improvement suggestion.

| Severity | Meaning | Typical action |
|---|---|---|
| Error | Cannot proceed under current rules | Fix before running or compiling |
| Warning | Can proceed, yet warrants review | Assess risk or modify |
| Info | Supplemental information | Read if needed |
| Hint | Improvement suggestion | Apply or ignore |

Severity must match actual impact. If every message is an Error, users struggle to distinguish critical issues from minor warnings. If an actual error is only a Warning, users may ignore it and get wrong results.

## 10. Showing context and related locations

An error may depend on multiple parts of the DSL. Highlighting only the final detection spot is sometimes insufficient.

For example, two properties declaring the same key:

```text
environment "production" {
    timeout = 30s
}

task "publish" {
    timeout = 90s
    timeout = 120s
}
```

If the DSL forbids duplicate declarations within the same block, the diagnostic should point to the second line and link to the previous declaration line.

A diagnostic can include:

- **Primary location:** main spot the user needs to address.
- **Related location:** another spot helping explain the cause.
- **Context label:** description of each location's role.
- **Origin information:** inherited configuration or declaration source.

Example:

```text
error DSL-CONFIG-006: timeout is declared multiple times

  --> task.dsl:7:5
   |
 7 |     timeout = 120s
   |     ^^^^^^^^ duplicate declaration

  --> task.dsl:6:5
   |
 6 |     timeout = 90s
   |     -------- first declared here

  help: keep only one timeout value inside the task block.
```

With inherited configurations, diagnostics can also point out which parent block or profile supplied the value. This helps users see why the effective value differs from what they see locally.

## 11. Avoiding excessive cascading errors

An initial error can prevent the parser or semantic analyzer from understanding what follows. If the system emits dozens of secondary errors, users struggle to find the root cause.

For instance, a missing closing parenthesis can cause several subsequent lines to misparse. Rather than flagging every token as an independent error, the parser can report the first error and recover at a synchronization point.

### Root cause and cascading errors

- **Root cause:** the original error triggering downstream issues.
- **Cascading error:** an error arising because the parser or analyzer lost valid structure after an earlier error.

A good tool prioritizes high-confidence root errors, avoids reporting the same issue in multiple forms, links secondary errors to root errors where possible, resumes analysis in safely recoverable regions, and caps total diagnostics when input is heavily broken.

### Error recovery

The parser can skip tokens up to a block closing brace or delimiter to continue. After recovering, it must flag unreliable AST regions so the semantic analyzer does not emit floods of bogus errors from damaged nodes.

Recovery notices should clarify which region the parser skipped or could not analyze. Users need to know later results may be affected by the earlier error.

## 12. Structured diagnostics and presentation layers

Do not construct diagnostics solely as a single formatted text string. It is far better to store structured content and let the CLI, IDE, or API render it appropriately.

A general model:

```json
{
  "code": "DSL-TYPE-014",
  "severity": "error",
  "message": "timeout requires a Duration value",
  "primaryLocation": {
    "source": "pipeline.dsl",
    "startOffset": 52,
    "endOffset": 58
  },
  "expected": "Duration",
  "found": "String",
  "suggestions": [
    {
      "description": "Use 30s if you want to wait 30 seconds"
    }
  ]
}
```

This model is just an example. An implementation can use classes, records, protobuf, or a custom schema.

### Why separate data from presentation?

- CLI can print source excerpts and carets.
- IDE can underline source spans and show tooltips.
- API can return JSON for clients to render.
- CI tools can emit formats compatible with reporting systems.
- Web UIs can group errors by file or severity.

If a diagnostic is only a preformatted string, every client must reverse-parse text to extract codes or positions. That breaks easily whenever wording changes or is translated.

The exact same diagnostic can be rendered concisely in an editor, verbosely in a CLI, or as JSON in an API. Core fields such as code, severity, and source span remain consistent.

## 13. Designing diagnostics for CLI and IDE

### CLI

CLIs usually display errors ordered by file and location. Consider:

- Color must not be the only way to indicate severity.
- Keep output readable when terminals do not support color.
- Optionally show source excerpts and carets.
- Support concise or verbose modes.
- Allow JSON or machine-readable output.

Example:

```text
error[DSL-NAME-004]: property "totla" not found
 --> rules.dsl:12:15
  |
12 | when order.totla > 100000
  |             ^^^^^
  |
help: perhaps you meant "total"
```

### IDE or editor

Editors can provide error underlines, message tooltips, filterable diagnostic lists, navigation to related locations, quick fixes, and live diagnostic updates as text changes.

Editors typically need parsers that tolerate incomplete inputs because users are often mid-way through typing a block or expression. Error recovery and incremental parsing are therefore especially valuable.

### APIs and CI tools

APIs should return code, severity, message or message key, source locations, and related locations in structured form. CI tools can convert them into pull-request annotations or build reports.

Do not force clients to match exact message wording. Code and schema form the stable contract.

## 14. Internationalization and display language

A DSL may use English keywords while users write and read diagnostics in Vietnamese or other languages. Thus, message data must be separated from display language.

A diagnostic can store a code and parameters:

```text
code = DSL-TYPE-014
parameters = {
    field: "timeout",
    expectedType: "Duration",
    actualType: "String"
}
```

The presentation layer applies a locale-specific message template:

- Vietnamese: "Thuộc tính `{field}` cần kiểu `{expectedType}`, nhưng nhận được `{actualType}`."
- English: "Property `{field}` expects `{expectedType}`, but received `{actualType}`."

### Key considerations

- Use message catalogs rather than scattering string concatenation across the parser.
- Keep terminology consistent with documentation.
- Handle plurals and word ordering per language.
- Do not assemble sentences by concatenating individually translated fragments.
- Keep error codes stable across locales.
- Display identifiers, literals, and source excerpts verbatim, unless escaping is needed for UI safety.

Translated messages must preserve technical accuracy. Do not translate token names or internal codes in ways that prevent users from searching matching documentation.

## 15. Security and privacy in diagnostics

Error messages may include part of the input or environment data. Show enough for the user to fix the issue without leaking sensitive details.

For example, a configuration might contain:

```text
database {
    username = "app"
    password = "secret-value"
}
```

If an error occurs on `password`, never print the secret value to terminals, logs, or CI reports. The diagnostic can show only the property name and error kind:

```text
The password value does not satisfy the security policy.
Field contents are omitted from this error message.
```

Principles:

- Mask or omit secrets, tokens, passwords, and personal data.
- Keep stack traces and sensitive internal paths out of end-user messages.
- Escape control characters and untrusted text before terminal or HTML rendering.
- Cap source excerpt lengths.
- Prevent DSL input from injecting terminal escape sequences or markup formatting.
- Separate internal diagnostic details from public-facing info.
- Control access to detailed diagnostics and logs.

In development environments, debug mode can supply extra technical details to authorized personnel. End-user mode should show only what is needed to understand and fix the error.

## 16. Suggestions and automatic fixes

A system can support multiple levels of assistance:

1. **Explanation:** explains the violated rule.
2. **Suggestion:** offers possible remedies to consider.
3. **Quick fix:** supplies a concrete edit the user can accept.
4. **Automatic fix:** automatically applies edits in user-approved contexts.

For example, if a comma is missing in a list:

```text
regions = ["north" "south"]
```

the parser or analyzer can propose:

```text
regions = ["north", "south"]
```

Quick fixes need explicit replacement spans and previews. Simple syntactic edits are safer to suggest than business edits like changing a discount rate or renaming a field.

If a field name is misspelled and several fields look similar, the tool can display a ranked candidate list. Sort by relevance and avoid flooding with unrelated matches. If no candidate is confident enough, guide the user to check the schema instead of auto-fixing.

## 17. Grouping, sorting, and capping diagnostics

A large DSL file can yield many errors. Ordering affects how easily users find and resolve issues.

Common grouping strategies:

- By file and source location.
- By severity.
- By error category or error code.
- By root cause vs. secondary errors.
- By block or domain resource.

A useful ordering places parsing blockers first, followed by reference, type, and validation errors. Still, if an error near the top generates many bogus downstream errors, prioritize the root cause rather than sorting purely by category.

When thousands of errors arise, the system can display the top slice and report how many remain, group errors with a shared cause, hide low-confidence cascading errors, allow expanding the full list, or offer filters. Never silently drop errors without noting that output was truncated.

## 18. Maintaining diagnostic quality

Error messages are part of the user API and must be maintained as grammar and semantics evolve.

### Intentional error examples

Each major error group should have sample inputs and expected diagnostics. Examples preserve locations, codes, and intended meaning.

### Source location verification

For inputs with Unicode, tabs, comments, or multiple lines, verify source spans point to exactly what the user sees. Offset and column calculations must match across lexer, parser, and renderer.

### Keep message codes stable

Wording can be refined for clarity, yet avoid arbitrarily changing codes or their meanings. Clients and external docs may rely on those codes.

### Test multiple locales and formats

A diagnostic should render sensibly in CLI, IDE, and JSON. When supporting multiple languages, verify parameters substitute properly without breaking grammar.

### Protect sensitive data

Secret fields or private data must never leak unintentionally into source excerpts, messages, or logs. User-supplied input must be escaped prior to rendering.

## 19. Managing messages across DSL versions

Grammar, type rules, and domain models evolve. Diagnostics must be managed accordingly.

For example, an older DSL version had `timeout` in integer seconds, while a newer version uses a `Duration` with units. A type error must reflect the active version:

- Old version: "`timeout` requires a number of seconds."
- New version: "`timeout` requires a duration value such as `30s` or `2m`."

Guidelines:

- Tie diagnostics to the corresponding grammar or schema version.
- Keep error codes stable when error meaning is unchanged.
- Update messages when rules or domain terminology change.
- Clearly note deprecated features and target removal versions.
- Do not change an existing code's meaning without a compatibility plan.
- Document changes that may impact automation or editors.

If clients inspect error codes programmatically, diagnostic schemas also need clear versioning or compatibility policies.

## 20. Workflow for designing a clear message

When a DSL component catches an error, follow this sequence:

1. Identify the detection phase: lexer, parser, semantic analysis, type checker, validator, or runtime.
2. Pinpoint the nearest cause and separate it from cascading errors.
3. Choose an accurate primary source span and any related locations.
4. Determine what the system expected.
5. Capture actual input, masking sensitive data if needed.
6. Write a concise message using user-appropriate terminology.
7. Add an explanation if the cause is not obvious from the main message.
8. Include a suggestion only when sufficiently justified.
9. Assign a severity and stable error code.
10. Pass the structured diagnostic to CLI, IDE, or API.
11. Render in the client's supported locale and format.
12. Keep messages, codes, and locations consistent across versions.

A message should answer three questions: "What is wrong?", "Where is it?", and "What can I do next?". For complex errors, adding "Why is this invalid?" and "What else does it relate to?" gives users a complete picture.

## 21. Common pitfalls

**Printing only "Syntax error".** Users cannot tell what the parser wanted. State the expected token or construct and the error position.

**Exposing internal class or production names.** Info like `RuleBlockContext` helps parser maintainers, not DSL users. Translate into domain terms.

**Omitting source locations.** Users have to search long files manually. Provide line, column, or source span.

**Mixing syntax errors with semantic errors.** A missing property is not necessarily a parser failure. Calling errors by their true category guides users to the right fix.

**Displaying too many expected tokens.** Long internal token lists impair readability. Group conceptually or move details to an expanded view.

**Making overconfident fix suggestions.** A similarly spelled name is not guaranteed to be what the user meant. Offer grounded suggestions with preview support.

**Emitting floods of cascading errors.** One root error can misparse subsequent lines. Use controlled recovery and prioritize the primary cause.

**Making clients depend on display language.** Clients should never parse Vietnamese or English strings to recognize errors. Use stable diagnostic codes and schemas.

**Leaking secrets in source excerpts.** Show only what is needed, mask sensitive values, and escape untrusted content.

**Using the same severity for every issue.** Users must distinguish execution-blocking errors from warnings or hints.

## 22. Self-check questions

1. What is a diagnostic and how does it differ from logs or exceptions?
2. What components does a clear diagnostic typically include?
3. Why is source span important for text-based DSLs?
4. How do `expected` and `found` help users understand errors?
5. Distinguish lexical, syntax, name resolution, type, domain validation, and runtime errors.
6. When should suggestions or quick fixes be offered?
7. Why should diagnostic codes be stable?
8. How do errors and warnings differ in impact?
9. How can a diagnostic link an error to related source locations?
10. Why should parsers avoid generating excessive cascading errors?
11. Why store structured diagnostics instead of only formatted strings?
12. How might CLI, IDE, and API display the same diagnostic differently?
13. What must be considered when rendering diagnostics in multiple languages?
14. How can secrets be kept out of error messages?
15. Which questions should a good diagnostic answer so users can fix issues themselves?

When clear error messages are designed thoughtfully, a DSL not only detects errors accurately but helps users learn the language's rules, pinpoint what needs repair, and continue their work with minimal disruption.
