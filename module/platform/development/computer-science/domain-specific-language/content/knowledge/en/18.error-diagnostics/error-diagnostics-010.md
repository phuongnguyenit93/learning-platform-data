# Message Localization

In a Domain-Specific Language (DSL), the parser, semantic checker, and runtime routinely detect many kinds of issues: invalid tokens, missing delimiters, undeclared names, type mismatches, constraint violations, or disallowed actions. Users need to understand the issue, locate where it happened, and know how to fix it. **Message localization (localization of diagnostics/messages)** is the process of presenting those diagnostics in the language and conventions appropriate to the user's locale.

Message localization goes beyond translating an English sentence into Vietnamese. A well-designed system separates diagnostic data from display wording, manages stable error codes, passes typed arguments, handles singular and plural forms, formats dates, times, and numbers per locale, supports CLI and editor presentation, and preserves clear data for automated tools.

For example, the exact same error can be displayed in two languages:

~~~text
English:
Unexpected token ')'; expected an expression.

Tiếng Việt:
Token ')' không được mong đợi; cần một biểu thức.
~~~

The two sentences differ in word order and phrasing, yet originate from the exact same diagnostic: the parser encountered a closing parenthesis where an expression was expected. The system must never invent two distinct error kinds solely because there are two display languages.

This lesson explains how to design localizable diagnostics in a DSL, covering data models, message catalogs, locale selection, pluralization, formatting, editor integration, testing, and translation management.

## 1. What is message localization in error diagnostics?

A **diagnostic** is a structured record describing an issue or informational note detected while analyzing or executing a DSL. Diagnostics can include:

- Syntax errors: tokens or structures violating the grammar.
- Semantic errors: missing names, wrong symbol kinds, or invalid references.
- Type errors: incompatible value or expression types.
- Warnings: constructs that may be valid yet warrant attention, such as deprecated syntax.
- Information: hints or helpful guidance for users.
- Runtime errors: live data or execution state failing defined conditions.

Localization is the step that turns a diagnostic into user-facing prose tailored to the chosen locale. It can affect language, number/date formatting, separators, parameter order, and quantity phrasing.

### 1.1. Distinguishing diagnostics from messages

A diagnostic should store the **meaning of the issue** as structured data. A message is the phrasing of that meaning for a specific reader.

Example data:

~~~json
{
  "code": "DSL-PARSE-001",
  "severity": "error",
  "messageKey": "parser.unexpected-token",
  "arguments": {
    "actual": ")",
    "expected": "expression"
  }
}
~~~

English message:

~~~text
Unexpected token ')'; expected an expression.
~~~

Vietnamese message:

~~~text
Token ')' không được mong đợi; cần một biểu thức.
~~~

The diagnostic retains identical error codes and data. Only the presentation layer selects the message matching the locale.

### 1.2. Localization vs. internationalization

Two concepts commonly work together:

- **Internationalization (i18n):** designing the system so it can support multiple languages and regional conventions without rewriting core logic.
- **Localization (l10n):** supplying content and rules specific to a locale, such as Vietnamese in Vietnam or English in the United States.

A DSL aiming to support multiple languages needs an i18n architecture first, followed by adding translations and locale rules during l10n. If the parser hardcodes English sentences in every error branch, adding new languages later becomes difficult and prone to inconsistency.

## 2. Why should error messages be localized?

Error messages are part of the DSL user interface. Authors need to understand errors right where they write configurations, models, or workflows. If messages only appear in a language the user is unfamiliar with, investigating and fixing errors takes longer.

Localization provides several benefits:

- **Clarity:** users read messages in their familiar language.
- **Faster debugging:** causes and fix hints are clearer.
- **Training alignment:** docs, editors, and messages share consistent terminology.
- **Regional fit:** dates, times, decimals, and layouts match local conventions.
- **Accessibility:** users across countries can adopt the same DSL.

However, translation must never alter technical meaning. A Vietnamese sentence may phrase things more naturally than English, yet error codes, source locations, token kinds, and machine-readable fields must stay invariant.

### 2.1. Different readers require different presentations

A diagnostic may be consumed by several audiences:

| Audience | Priority information |
| --- | --- |
| DSL author | Clear cause, error location, remediation |
| DSL developer | Error code, error kind, reproducible internal data |
| Editor or Language Server | Code, severity, source range, related information |
| CI/CD and automation | Stable code, path, location, structured data |
| Translation team | Message key, context, placeholders, display rules |

A single plain sentence cannot satisfy all needs equally. Keep diagnostics structured, then render tailored presentations.

## 3. Core principle: separating logic from wording

The parser and semantic analyzer should emit diagnostics via codes and arguments rather than constructing message sentences themselves.

Extensible design:

~~~text
Parser / Semantic Analyzer
          |
          v
Structured Diagnostic
  - code
  - severity
  - message key
  - arguments
  - source location
          |
          v
Localization / Message Resolver
          |
          v
Localized Message
          |
          v
CLI / IDE / API / Log Renderer
~~~

With this architecture, the parser does not care whether the user selected Vietnamese or English. The localization layer resolves the appropriate message.

### 3.1. Do not use message sentences as error codes

Never use the English sentence itself as an error identifier. If grammar fixes change the phrasing or it is translated into Vietnamese, downstream systems may fail to recognize it as the same error.

Use stable codes such as **DSL-PARSE-001** and message keys such as **parser.unexpected-token**.

Error codes categorize issues and link to documentation; message keys look up translations. They may map one-to-one, though they do not have to be identical.

### 3.2. Do not reverse-parse displayed sentences

An anti-pattern is building an English sentence in the parser and having another layer run substring searches or regexes to extract arguments. That breaks easily when wording changes or is translated.

Instead, the parser passes data directly:

~~~text
code = DSL-PARSE-001
actualToken = RIGHT_PAREN
expectedCategory = EXPRESSION
sourceRange = line 8, column 14..15
~~~

The renderer decides how to express these fields.

### 3.3. Keep machine-readable metadata

Even when messages are localized, diagnostics must preserve stable data for IDEs, CI, and analysis tools. Never force tools to scrape error codes or locations out of localized prose.

## 4. Diagnostic data model

A diagnostic model can include these fields:

~~~text
Diagnostic
  code: DiagnosticCode
  severity: Severity
  source: DiagnosticSource
  messageKey: MessageKey
  arguments: Map<String, Value>
  primaryLocation: SourceLocation?
  relatedLocations: List<RelatedLocation>
  tags: Set<DiagnosticTag>
  fixes: List<CodeAction>
~~~

Field meanings:

| Field | Purpose |
| --- | --- |
| `code` | Stable error or warning code |
| `severity` | Error, warning, information, or hint |
| `source` | Component detecting the issue, e.g., parser or type checker |
| `messageKey` | Lookup key for localized content |
| `arguments` | Values inserted or formatted in the message |
| `primaryLocation` | Primary location of the issue |
| `relatedLocations` | Related positions, such as original declaration |
| `tags` | Labels such as deprecated or unnecessary |
| `fixes` | Applicable repair actions |

Not every diagnostic needs every field. A file-level notice might lack a source range, whereas a syntax error typically requires a source location.

### 4.1. Language-independent severity

Severity should be stored as an enum or machine-readable constant:

~~~text
ERROR
WARNING
INFORMATION
HINT
~~~

The renderer may translate display labels, yet automated tools must inspect severity via standard values. Never detect serious errors by scanning for the word "Error" in messages.

### 4.2. Presentation-independent source locations

Source locations should follow clear structural conventions:

~~~text
SourceLocation
  documentUri
  startLine
  startColumn
  endLine
  endColumn
~~~

Define whether lines and columns are 0-based or 1-based, whether columns count bytes, code points, or UTF-16 code units, and whether ranges are inclusive or exclusive of the end character. These are protocol details; localization must never alter raw coordinates.

The renderer may format locations as `file.dsl:8:14` or in friendlier prose, while the API preserves canonical ranges.

## 5. Message keys and message catalogs

A **message catalog** is a collection of translations organized by key. Each locale can have its own catalog.

Example layout:

~~~text
messages/
  en/
    diagnostics.properties
  vi/
    diagnostics.properties
  ja/
    diagnostics.properties
~~~

English catalog:

~~~properties
parser.unexpected-token=Unexpected token {actual}; expected {expected}.
parser.missing-token=Expected {expected} before {actual}.
semantic.unknown-name=Unknown name {name}.
type.mismatch=Expected a value of type {expected}, but found {actual}.
~~~

Vietnamese catalog:

~~~properties
parser.unexpected-token=Token {actual} không được mong đợi; cần {expected}.
parser.missing-token=Cần {expected} trước {actual}.
semantic.unknown-name=Không tìm thấy tên {name}.
type.mismatch=Cần giá trị có kiểu {expected}, nhưng nhận được {actual}.
~~~

Message keys must be stable and meaningful. Never use translated sentences as keys because editing translations would force updating every reference site.

### 5.1. Message key naming conventions

Name keys by functional group and error kind:

- `lexer.invalid-character`
- `parser.unexpected-token`
- `parser.missing-token`
- `semantic.unknown-name`
- `semantic.duplicate-declaration`
- `type.mismatch`
- `constraint.out-of-range`
- `runtime.action-not-available`

Keys should be short, structured, and language-agnostic. Avoid overly generic keys like `error1` or keys containing entire message sentences.

### 5.2. Distinct keys for distinct contexts

Do not reuse one key when the same word has different meanings or contexts requiring different wording in another language.

For instance, "type" might mean data type or category of object. When contexts differ, use separate keys and descriptions so translators pick accurate terms.

### 5.3. Context notes for translators

Catalogs should document context for each key:

~~~text
Key: type.mismatch
Meaning: A value or expression has a type incompatible with the expected type.
Arguments:
  expected: human-readable type name
  actual: human-readable type name
Context: Shown next to the expression in the DSL editor.
English example: Expected Integer, but found String.
~~~

Notes help translators understand that "type" refers to a data type, not a generic kind. They also clarify placeholders, length constraints, and display context.

## 6. Placeholders and typed arguments

Messages routinely insert names, data types, tokens, counts, or values. These slots are represented by placeholders.

Example:

~~~text
semantic.unknown-name=Unknown name {name}.
~~~

When emitting the diagnostic:

~~~text
messageKey = semantic.unknown-name
arguments.name = customerAdress
~~~

The renderer produces:

~~~text
Unknown name customerAdress.
~~~

or:

~~~text
Không tìm thấy tên customerAdress.
~~~

### 6.1. Prefer named placeholders over positional ones

Named placeholders like `{expected}` and `{actual}` improve readability and reduce coupling to parameter order.

With positional placeholders `{0}`, `{1}`, translators who need to reorder arguments in a sentence must remember which index holds which value. Some libraries support named arguments directly; if not, wrap them in a formatting layer.

### 6.2. Arguments must carry clear types and roles

Avoid passing everything as untyped arbitrary strings. Arguments can be:

- `Identifier`: user-declared name.
- `TokenDisplay`: human-friendly token label.
- `TypeDisplay`: formatted type name.
- `Integer` or `Decimal`: count or limit.
- `DateTime`: timestamp formatted per locale.
- `Path`: file path.
- `List`: collection requiring pluralization or list formatting.

Type metadata enables the renderer to format appropriately and avoids mistakes like misformatting numbers or translating user identifiers.

### 6.3. Do not translate user-defined names

Suppose a user declares:

~~~text
entity CustomerOrder {
  property deliveryDate: Date
}
~~~

Names `CustomerOrder` and `deliveryDate` must remain verbatim in messages. They are source identifiers, not natural language to translate.

Localized phrasing wraps around those identifiers:

~~~text
Không tìm thấy thuộc tính deliveryDate trong thực thể CustomerOrder.
~~~

Never rename `CustomerOrder` into `ĐơnHàngKháchHàng` inside messages when that name does not exist in the DSL.

## 7. Pluralization and count-based messages

Sentences containing counts cannot be localized simply by appending a number to a static word. Different languages have distinct rules for singular, plural, and other count categories.

For example, a summary message:

~~~text
Found 1 error.
Found 4 errors.
~~~

Vietnamese generally does not inflect nouns for plurality like English:

~~~text
Tìm thấy 1 lỗi.
Tìm thấy 4 lỗi.
~~~

Using a shared template across languages requires natural phrasing and support for locale plural categories.

### 7.1. Plural categories

Formatting systems commonly support categories such as:

- `zero`
- `one`
- `two`
- `few`
- `many`
- `other`

Not every locale uses every category. Renderers should rely on i18n libraries supporting locale plural rules rather than hardcoding `count == 1` checks.

Illustrative ICU MessageFormat example:

~~~text
{count, plural,
  =0 {No errors found.}
  one {Found # error.}
  other {Found # errors.}
}
~~~

Vietnamese translation:

~~~text
{count, plural,
  other {Tìm thấy # lỗi.}
}
~~~

This illustrates how one locale uses a single phrasing across counts. Exact syntax depends on the chosen formatting library.

### 7.2. Avoid string concatenation to build sentences

The following easily breaks grammar in other languages:

~~~java
"Found " + count + " error" + (count == 1 ? "" : "s")
~~~

It bakes English grammar rules into code. Let the message catalog and pluralization library govern the entire sentence template.

### 7.3. Lists and counts across multiple error types

If a diagnostic summary reports multiple categories, use one template per category or one composite message with proper pluralization. Never glue independently translated sentence fragments together if word order and inflection vary across languages.

## 8. Locale-specific formatting of numbers, dates, and units

Locale affects how users read numbers, dates, times, currencies, and certain units. Diagnostics should format display values per the chosen locale, while internal values retain original types and precision.

### 8.1. Decimals and thousands separators

The same numeric value can display differently:

| Locale | Illustrative formatting |
| --- | --- |
| `en-US` | `1,234.56` |
| `de-DE` | `1.234,56` |
| `vi-VN` | `1.234,56` |

Never swap periods and commas via naive string replacement. Use locale-aware formatters because rules also govern digit count, negative signs, and grouping.

### 8.2. Dates and times

The same instant can be formatted differently. Examples:

- `en-US`: `11/15/2026`
- `vi-VN`: `15/11/2026`

Date formatting does not alter the underlying instant or timestamp stored in the diagnostic. Define which time zone applies: machine, project, user, or UTC. For execution-time errors, displaying the time zone may be vital to avoid confusion.

### 8.3. Units and precision

Messages can contain durations, sizes, percentages, or currencies:

~~~text
Timeout must be at least 250 ms.
~~~

Localization may change decimal marks or spacing, yet units must stay explicit. Never silently convert units if conversion loses precision or shifts the meaning of a threshold.

For currency, include the currency code rather than a bare number. `100` alone does not indicate `100 VND`, `USD`, or `EUR`.

### 8.4. Reproducible date formats

Logs and CI reports often need consistent formatting for machine comparison. Keep ISO 8601 timestamps in machine-readable payloads and localize only in user interfaces.

## 9. Locales and display language selection

A **locale** is a language and region configuration, commonly expressed as a BCP 47 tag such as `vi-VN`, `en-US`, or `ja-JP`.

The system must decide which locale applies when displaying diagnostics.

Illustrative precedence order:

1. Locale passed explicitly in the request or editor setting.
2. Locale declared in project configuration.
3. Environment variable or process setting.
4. OS or user locale.
5. Application default locale, e.g., `en`.

Document the exact precedence. A CLI running in CI may prefer explicit project config for consistent logs; an editor may prioritize UI locale.

### 9.1. Locale is more than just language

`en-US` and `en-GB` are both English yet differ in dates, numbers, and some terminology. `pt-BR` and `pt-PT` may require separate translations.

If only language-level catalogs exist, the application can fall back to the base language. When regional catalogs exist, pick the most specific match.

### 9.2. Fallback when translations are missing

A common fallback chain:

~~~text
vi-VN
  |
  | missing key
  v
vi
  |
  | missing key
  v
en
  |
  | missing key
  v
message key or fallback notice
~~~

Fallback must apply at both catalog level and key level. A `vi-VN` catalog may hold partial overrides while missing keys resolve from `vi` or `en`.

In development builds, missing keys should emit a warning so maintainers know translations are incomplete. For end users, render the default-language message alongside the diagnostic code.

### 9.3. Invalid locales

If the user configures an unsupported locale, pick a deterministic fallback and optionally warn that the locale is unavailable. Never fail parsing simply because a message catalog could not load.

### 9.4. Machine locale vs. project locale

A team may want identical DSL files to yield consistent CI logs regardless of which country's build server runs them. Project or CI config can pin a fixed locale. Meanwhile, inside an editor, each user can choose their own locale for reading diagnostics.

Distinguish display locale from data-parsing locale. DSL literal syntax should remain locale-independent—for example, decimal points in source numbers must not switch to commas based on OS settings unless the grammar specifies otherwise.

## 10. Translating syntax messages while preserving DSL syntax

Parser messages have a special trait: they describe the syntax of a programming language or DSL. Some words are translatable terms; others must stay intact so users can match them to source text.

Example:

~~~text
Unexpected token '}'.
Expected one of: IDENTIFIER, STRING, NUMBER.
~~~

The explanation can be localized:

~~~text
Token '}' không được mong đợi.
Cần một trong các loại token: tên định danh, chuỗi hoặc số.
~~~

Internal token names like `IDENTIFIER` can map to display labels, while the parser retains canonical token kinds.

### 10.1. Internal token names vs. user labels

A label table can be defined:

| Token kind | English label | Vietnamese label |
| --- | --- | --- |
| `IDENTIFIER` | identifier | tên định danh |
| `STRING` | string literal | chuỗi ký tự |
| `NUMBER` | number literal | giá trị số |
| `RIGHT_BRACE` | closing brace | dấu ngoặc nhọn đóng |
| `SEMICOLON` | semicolon | dấu chấm phẩy |
| `EOF` | end of file | cuối tệp |

Never translate token kinds in machine logs or APIs if external tools expect canonical values. Localized labels belong strictly in the message renderer.

### 10.2. Preserve lexemes and identifiers

If the parser hits a misspelled token `custmerName`, the message can display the raw lexeme:

~~~text
Không tìm thấy tên custmerName.
Có phải bạn muốn dùng customerName không?
~~~

Do not translate or normalize the name into another word. If suggesting a name fix, the candidate must refer to an actual symbol and never be auto-applied without confirmation.

### 10.3. Do not translate syntax in fix examples

A suggestion may include a DSL snippet:

~~~text
Expected:
property name: String
~~~

Keywords `property`, the colon, and type names are DSL syntax. If the DSL has one fixed syntax, snippets remain identical across locales while surrounding prose is translated.

## 11. Localizing expected tokens and choice lists

Parsers often list multiple valid tokens at a position. Lists must read naturally.

Internal data:

~~~text
expected = [IDENTIFIER, STRING, NUMBER]
~~~

An English renderer produces:

~~~text
Expected one of: identifier, string literal, or number.
~~~

Vietnamese:

~~~text
Cần một trong các loại sau: tên định danh, chuỗi ký tự hoặc số.
~~~

Do not join lists with hardcoded commas and conjunctions. Languages differ in conjunctions, punctuation, and grouping. Use locale-aware list formatters when supported by the library.

### 11.1. Avoid listing too many tokens

A parse error might have dozens of valid next tokens. Listing all makes the message long and hard to read.

Group tokens into user concepts:

- Values: strings, numbers, booleans.
- Names: identifiers.
- Structure: opening brace, closing brace.
- Keywords: `if`, `else`, `from`.

When lists are long, show common choices plus "and other options", while retaining full diagnostic metadata for editors and tools.

### 11.2. Expected tokens are not always fix suggestions

"Expected `)`" describes what the parser needs to proceed. It does not necessarily mean the user should blindly insert `)` right there; the real bug may be earlier in the expression. Distinguish expected syntax from actionable code fixes.

## 12. Localizing semantic and type messages

Semantic messages frequently reference domain names, types, relations, and specialized concepts. Translations must keep terminology consistent and identifiers untouched.

Example data:

~~~text
code = DSL-SEM-004
messageKey = semantic.unknown-property
arguments:
  property = deliveryDate
  entity = Order
~~~

English:

~~~text
Property deliveryDate does not exist on entity Order.
~~~

Vietnamese:

~~~text
Thực thể Order không có thuộc tính deliveryDate.
~~~

### 12.1. Type terminology

Choose whether to translate or retain certain terms:

| Term | Possible options |
| --- | --- |
| `Integer` | `số nguyên` |
| `Decimal` | `số thập phân` |
| `Boolean` | `kiểu Boolean` or `kiểu logic` |
| `String` | `chuỗi` |
| `Nullable` | `cho phép null` |
| `Collection` | `tập hợp` or `collection` |
| `Type mismatch` | `không tương thích kiểu` |

Consistency across docs, editors, and messages is essential. If an English term is standard in technical docs, either keep it verbatim or provide bilingual phrasing.

### 12.2. Localizing messages with multiple names

A diagnostic may include type names, property names, actual values, and expected values. Track which arguments are identifiers and which are display labels.

Example:

~~~text
Expected value of type Decimal for property total, but found String.
~~~

Translations can reorder clauses for natural flow while preserving `total`, `Decimal`, and `String` verbatim if they are documented DSL or built-in type names.

### 12.3. Near-match name suggestions

If the system finds a similar name, supply the suggestion as a structured argument:

~~~text
unknownName = custmerName
suggestion = customerName
~~~

The renderer translates the framing sentence while keeping both identifiers untouched. Never embed "Did you mean…" prose directly inside the name-resolution algorithm.

## 13. Multiline messages and related information

A diagnostic may need to explain multiple related positions.

For example, duplicate declarations:

~~~text
entity Customer {
  property id: CustomerId
  property id: Integer
}
~~~

The primary diagnostic can point to the second declaration while related info points to the first.

Vietnamese:

~~~text
Thuộc tính id đã được khai báo trong thực thể Customer.
Khai báo đầu tiên nằm tại dòng 2.
~~~

Data should be separated into:

- Primary message.
- Related location.
- Message for the related location.
- Source range of each location.

Do not merge everything into a single multiline string when the editor needs to highlight each site individually or jump to the original declaration.

### 13.1. Ordering of information

Different languages prefer different clause orders. Let each translation control the entire message template instead of concatenating small translated chunks in fixed code order.

### 13.2. Long messages and detailed help

Keep the diagnostic message concise at the error site. Longer explanations belong in documentation, help text, or related info.

Example:

- Message: `Unknown name customerAdress.`
- Detail: `This name is not declared in the current query scope.`
- Suggestion: `Did you mean customerAddress?`

Separating content tiers lets editors show a one-line message inline and expand details on demand.

## 14. APIs and localization implementation

An architecture typically comprises three components:

1. Diagnostic producer creating structured diagnostics.
2. Message catalog providing per-locale message templates.
3. Renderer formatting arguments and generating output.

### 14.1. Diagnostic producer

Pseudocode example:

~~~java
Diagnostic diagnostic = Diagnostic.builder()
    .code("DSL-PARSE-001")
    .severity(Severity.ERROR)
    .messageKey("parser.unexpected-token")
    .argument("actual", token.displayText())
    .argument("expected", TokenCategory.EXPRESSION)
    .location(token.location())
    .build();
~~~

The parser picks neither Vietnamese nor English; it records the error kind and required data.

### 14.2. Message resolver

An interface might look like:

~~~java
interface MessageResolver {
    String resolve(
        String messageKey,
        Map<String, Object> arguments,
        Locale locale
    );
}
~~~

The implementation will:

- Locate the catalog for the locale.
- Look up the message key.
- Select a fallback if the key is missing.
- Format typed placeholders.
- Return the localized string.

If formatting fails due to missing placeholders or wrong types, fall back safely and log a catalog bug for maintainers. Never drop the original diagnostic simply because a template had a formatting bug.

### 14.3. Example using Java ResourceBundle and MessageFormat

Java can use `ResourceBundle` to load per-locale catalogs and `MessageFormat` for positional placeholders.

Catalogs:

~~~properties
# messages_en.properties
parser.unexpected-token=Unexpected token {0}; expected {1}.
semantic.unknown-name=Unknown name {0}.
~~~

~~~properties
# messages_vi.properties
parser.unexpected-token=Token {0} không được mong đợi; cần {1}.
semantic.unknown-name=Không tìm thấy tên {0}.
~~~

Illustrative code:

~~~java
Locale locale = Locale.forLanguageTag("vi-VN");

ResourceBundle bundle =
    ResourceBundle.getBundle("messages", locale);

String pattern = bundle.getString("parser.unexpected-token");

MessageFormat formatter = new MessageFormat(pattern, locale);

String message = formatter.format(
    new Object[] {")", "một biểu thức"}
);
~~~

Output:

~~~text
Token ) không được mong đợi; cần một biểu thức.
~~~

This is a simple example. `MessageFormat` uses positional placeholders; for named placeholders or complex plural/select rules, build a custom formatter or use a library supporting ICU MessageFormat.

### 14.4. Using ICU MessageFormat for complex rules

Messages with plural, select, or gender/context branches need a library aware of locale grammar rules. ICU MessageFormat is a common choice for these templates.

Example:

~~~text
{count, plural,
  one {Found # diagnostic.}
  other {Found # diagnostics.}
}
~~~

Each locale has distinct plural categories. Never scatter manual singular/plural conditionals through application code.

## 15. Localization in CLI, IDE, and API

A DSL may run across multiple interfaces. Each interface presents differently while sharing the same diagnostic model.

### 15.1. CLI

CLIs commonly output:

~~~text
config.dsl:8:14: error DSL-PARSE-001
Token ')' không được mong đợi; cần một biểu thức.
~~~

The CLI can offer a locale option:

~~~text
dsl check --locale vi-VN config.dsl
~~~

Define precedence among CLI flags, environment variables, and project configs. In CI, pin a fixed locale for consistent logs.

### 15.2. IDE and Language Server

Editors can display:

- Short inline message next to code.
- Severity via icons or colors.
- Detailed explanation on hover.
- Related information linking to declarations.
- Quick fixes or code actions.
- Localized error names and docs.

Under the Language Server Protocol, diagnostics carry range, severity, code, source, message, and related info. The message may be localized, while code and range keep canonical formatting.

Some editors let users pick their UI language. Language Servers should accept client-supplied locales or explicit configuration rather than blindly inheriting server host locale.

### 15.3. APIs and machine-readable formats

An API might return:

~~~json
{
  "code": "DSL-SEM-004",
  "severity": "error",
  "messageKey": "semantic.unknown-property",
  "arguments": {
    "property": "deliveryDate",
    "entity": "Order"
  },
  "message": "Thực thể Order không có thuộc tính deliveryDate.",
  "range": {
    "startLine": 4,
    "startColumn": 8,
    "endLine": 4,
    "endColumn": 20
  }
}
~~~

`message` can be localized on demand, while `code`, `messageKey`, `arguments`, and `range` stay structured.

For multi-client APIs, accept locale headers or query parameters. Never expect clients to parse `message` to determine error categories.

### 15.4. Logs and telemetry

Operational logs often require invariant messages for searching and aggregation. Log:

- Diagnostic code.
- Message key.
- Locale.
- Sanitized arguments.
- Source location.
- Rendered message if needed.

Never log only translated text, as phrasing can shift across catalog versions. Codes and keys enable cross-locale trend analysis.

## 16. Text directionality and accessibility

Some languages read right-to-left (RTL), such as Arabic and Hebrew. When messages embed left-to-right identifiers, paths, or DSL snippets, interfaces must handle bidirectional text cleanly.

For example, an RTL sentence embedding:

~~~text
Unknown property customerId in Order.dsl
~~~

Without proper directional isolation, punctuation like parentheses, colons, or paths can render in confusing visual order.

Interfaces should:

- Apply platform bidi controls or attributes properly.
- Isolate identifier, path, and code spans with appropriate directionality.
- Never reorder raw source strings.
- Keep source ranges aligned with original text.

### 16.1. Translation length

Translations may be noticeably longer or shorter than source strings. Never assume every message fits on one line or shares the same width across locales.

Editors should wrap text, expand tooltips, and allow multiline messages. CLIs should avoid truncating messages mid-placeholder or mid-code.

### 16.2. Assistive technology readability

Messages must read clearly without relying solely on color. Severities need text labels or ARIA semantics for screen readers. Locations and suggestions should follow a logical reading order.

## 17. Security and privacy in localized messages

Error messages can include user input, internal paths, account names, queries, or sensitive values. Localization must not accidentally expose sensitive data.

### 17.1. Avoid unsafe string concatenation

Never inject untrusted values into HTML or rich UIs without contextual escaping. A DSL identifier might contain characters allowed by the language that require escaping in web views.

### 17.2. Keep secrets out of messages

Never print passwords, access tokens, API keys, or confidential config values inside diagnostics. Show field names or masked excerpts when needed to guide users.

### 17.3. Separate user input from message templates

Message templates belong strictly to the application. User-supplied text is passed only as arguments. Never evaluate user input as a message pattern capable of triggering placeholders or format specifiers.

### 17.4. Keep logs safe

When shipping logs to central collectors, scrub arguments that might carry PII or secrets. Log error codes and data types rather than raw secret values.

## 18. Catalog management and translation workflow

Localization is part of the DSL development lifecycle. Every new diagnostic requires a message key, default text, and translator metadata.

A workflow might look like:

1. Developer defines diagnostic code and message key.
2. Default catalog is updated.
3. Context notes and placeholder definitions are added.
4. Translators supply or update translations.
5. Build checks validate missing keys, mismatched placeholders, and catalog syntax.
6. Translations ship alongside the DSL release.
7. Runtime selects locale and falls back if a catalog is incomplete.

### 18.1. Tracking translation status

Track statuses such as:

- `New`: new key, untranslated.
- `Translated`: translation provided.
- `Reviewed`: verified by a domain reviewer.
- `Deprecated`: no longer emitted, yet retained during transition.

Store statuses in translation management tools or external metadata—never inside message prose.

### 18.2. Placeholders must match across locales

If the source pattern uses `{expected}` and `{actual}`, translations must reference those exact arguments. Build checks can flag missing placeholders, typos, or non-existent argument names.

### 18.3. Renaming message keys

When renaming a key, update all producer sites and catalogs. If external plugins or tools rely on keys, consider aliases or a deprecation period.

Message keys and diagnostic codes form an interface consumed by external tooling; treat changes to them as API changes.

### 18.4. Avoid splitting sentences into tiny fragments

Splitting one sentence into fragments like `"Expected"`, type name, `"but found"`, and actual type assembled in code causes broken grammar in other languages. Each message must be a complete sentence template with clear placeholders so translators control word order and punctuation.

## 19. Testing localized diagnostics

Testing localization requires more than verifying catalogs exist. Verify formatting, placeholder alignment, and invariant technical metadata.

### 19.1. Catalog checks

Verify:

- Every referenced message key exists in the default catalog.
- Placeholders in translations match declared placeholders.
- No duplicate or malformed keys.
- Valid plural/select syntax.
- Catalogs load cleanly per locale.
- Fallbacks work when a locale or key is absent.

### 19.2. Formatting checks

Test representative data:

- Identifiers with underscores or Unicode.
- Long type names.
- Negative numbers and decimals.
- Counts of 0, 1, 2, and many.
- Dates/times near day or time-zone boundaries.
- Long token lists.
- Paths with spaces or Unicode characters.

Verify messages suffer no broken placeholders, dropped characters, or readability issues.

### 19.3. Per-locale tests

Test the same diagnostic across supported locales:

~~~text
Diagnostic:
  code = DSL-PARSE-001
  actual = RIGHT_PAREN
  expected = EXPRESSION

Locale en:
  Unexpected token ')'; expected an expression.

Locale vi:
  Token ')' không được mong đợi; cần một biểu thức.
~~~

Verify that code, severity, and source range stay identical across locales.

### 19.4. Snapshot tests

Snapshot tests capture rendered output per locale to detect unintended regressions. When translations are intentionally refined, update snapshots alongside the change.

Never rely on snapshots alone in place of structural assertions. Text might look fine while ranges or error codes broke; assert diagnostic fields explicitly.

### 19.5. Fallback and incomplete catalog tests

Simulate `vi-VN` missing a key present in `vi` or `en`. Verify the app picks the right fallback and logs missing translations appropriately.

## 20. Common design mistakes

**Translating error prose inside the parser.** Couples syntax logic to human language and hinders extensibility. Emit structured diagnostics and localize at presentation.

**Using message prose as error codes.** Wording changes across locales and releases. Use stable diagnostic codes.

**Concatenating strings to form sentences.** Word order and plural rules differ across languages. Use complete message templates and locale-aware formatters.

**Translating identifiers or source tokens.** Users need exact DSL names to locate mistakes. Keep lexemes intact and translate only surrounding explanation.

**Applying one plural rule to every language.** Locales have distinct plural categories. Use CLDR/ICU-capable libraries.

**Letting the parser format numbers/dates using host locale.** Source syntax needs stable rules. Locale governs presentation unless the DSL explicitly specifies otherwise.

**Omitting fallbacks.** A single missing key can blank out diagnostics or crash analysis. Provide a default catalog and deterministic fallback chain.

**Dropping source ranges.** Well-translated prose without a source pointer still frustrates debugging. Store ranges independently of messages.

**Testing only one language.** Placeholders or plurals can break in other locales. Test catalogs and formatters across every supported locale.

**Letting translations alter machine-readable data.** Codes, severities, token kinds, and ranges must remain invariant so tooling never relies on prose.

## 21. Workflow for designing localizable messages

When introducing a new DSL diagnostic, follow these steps:

### Step 1: Identify the event and error kind

Record the detecting component, trigger condition, and source locations. Distinguish syntax, semantic, type, warning, and runtime errors.

### Step 2: Define a stable diagnostic code

Pick a code independent of prose and locale. Document how docs, CLI, IDE, and API expose it.

### Step 3: Design typed arguments

Identify data needed to explain the error. Distinguish identifiers, token displays, type displays, numbers, timestamps, and paths.

### Step 4: Write the message key and source template

Author a complete, concise, contextual template. Avoid assembling fragments in code.

### Step 5: Add translator notes

Explain technical meaning, placeholders, audience, display limits, and terms to keep untranslated.

### Step 6: Populate locale catalogs

Translate messages into natural grammar for each language. Use formatters supporting plural, select, and locale-aware numbers/dates.

### Step 7: Configure locale selection and fallback

Define locale sources, precedence, language-tag normalization, and behavior when catalogs or keys are missing.

### Step 8: Build renderers per interface

CLI, editor, API, and logs present differently yet share one diagnostic model. Preserve codes and source ranges in machine-readable form.

### Step 9: Test translations and metadata

Verify placeholders, plurals, locale fallbacks, Unicode, identifiers, source ranges, and code stability.

### Step 10: Version changes carefully

When adding or editing message keys, update catalogs, docs, and dependent clients. Assess compatibility impact if codes or argument schemas change.

## 22. Comprehensive example: localizing errors in an order-model DSL

Suppose a DSL declares:

~~~text
entity Order {
  property id: OrderId
  property total: Decimal
}

query expensiveOrders {
  from Order
  where total > "100"
}
~~~

The parser parses syntax cleanly. Type checking finds `total` is `Decimal` while literal `"100"` is `String`.

Structured diagnostic:

~~~json
{
  "code": "DSL-TYPE-012",
  "severity": "error",
  "messageKey": "type.incompatible-operands",
  "arguments": {
    "operator": ">",
    "leftType": "Decimal",
    "rightType": "String"
  },
  "location": {
    "startLine": 6,
    "startColumn": 18,
    "endLine": 6,
    "endColumn": 23
  }
}
~~~

English catalog:

~~~properties
type.incompatible-operands=Operator {operator} cannot compare {leftType} with {rightType}.
~~~

Vietnamese catalog:

~~~properties
type.incompatible-operands=Toán tử {operator} không thể so sánh kiểu {leftType} với kiểu {rightType}.
~~~

English message:

~~~text
Operator > cannot compare Decimal with String.
~~~

Vietnamese message:

~~~text
Toán tử > không thể so sánh kiểu Decimal với kiểu String.
~~~

The editor displays the message next to `"100"`, while the API still emits `DSL-TYPE-012`, `arguments`, and the source range. The user fixes the literal to a number:

~~~text
where total > 100
~~~

The diagnostic clears upon re-analysis. Switching locale from `en-US` to `vi-VN` before fixing re-renders the exact same issue in the new language, with code and location unchanged.

This example illustrates the boundary between parsing, type checking, diagnostic data, and the localization layer.

## 23. Conclusion

Message localization in a DSL transforms structured diagnostics into clear prose tailored to the user's locale. Diagnostics should preserve error codes, severity, message keys, typed arguments, and source ranges independently of wording. Parsers and semantic analyzers detect issues and emit structured data; message resolvers pick catalogs, apply fallbacks, and format messages for CLIs, IDEs, APIs, or logs.

In design, use stable message keys, leave source identifiers and syntax untranslated, avoid concatenating phrases under single-language rules, and support pluralization, date/number formatting, locale fallback, and multiline related info. Catalogs require context notes, placeholder validation, and versioned translation governance.

A well-localized diagnostic system helps users understand and resolve mistakes in their preferred language while preserving consistent technical metadata for parsers, editors, CI, and automation tools.
