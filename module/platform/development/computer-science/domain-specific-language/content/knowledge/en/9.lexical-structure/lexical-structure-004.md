# Literals

## 1. What Is a Literal?

In a Domain-Specific Language (DSL), a **literal** is a value written directly in the source text. When reading a DSL program, the parser recognizes that piece of text as a concrete value rather than treating it as a variable name, property name, or an expression requiring lookup.

Example:

~~~text
promotion "Gold member"
  discount 10
  minimum_order 2000000
  enabled true
  expires_on 2026-12-31
~~~

In this illustrative example:

- `Gold member` is a string literal.
- `10` and `2000000` are numeric literals.
- `true` is a Boolean literal.
- `2026-12-31` may be defined as a date literal.

Values written directly make DSL descriptions readable and self-contained. However, a character sequence that looks like a number or date does not necessarily carry a numeric or date type. The meaning of a literal depends on the grammar, data types, and semantic rules defined by the DSL.

For example, `2026-12-31` can be recognized by the lexer as a single date literal, or parsed as subtraction between three numbers if the grammar does not reserve date syntax. Therefore, the DSL must explicitly specify how each literal form is recognized and interpreted.

## 2. Distinguishing Literals, Identifiers, and Expressions

Three concepts frequently appear side by side:

| Element | Meaning | Example |
|---|---|---|
| Literal | Value written directly | `100`, `"ACTIVE"`, `true` |
| Identifier | Name referencing a declared or defined element | `customer`, `order_total`, `GOLD` |
| Expression | Structure combining literals, identifiers, operators, or function calls to produce a value | `order_total >= 1000000` |

Consider the expression:

~~~text
order_total >= 1000000
~~~

`order_total` is an identifier referencing a property in the current context; `>=` is an operator; `1000000` is a numeric literal. The entire expression produces a Boolean value.

A name like `GOLD` can be an identifier referencing a declared constant or enum, or it can be defined by the DSL as an enum literal requiring no separate declaration. Decide clearly so users know when to quote names and when to use identifiers.

Literals typically do not have independent identity. Two occurrences of the literal `10` normally represent the same numeric value. Conversely, two identical identifiers can refer to the same variable, property, or element defined in scope.

## 3. Role of Literals in the DSL Lexicon

Literals are an important part of the vocabulary because they appear in conditions, configurations, policies, and actions. A good design needs to specify:

- Which kinds of values users can write directly.
- Which notation is used to recognize each kind.
- The data type of the value after parsing.
- Limits and validity rules for each type.
- How special values like null, date-time, or units of measure are represented.
- How errors are reported when a literal is syntactically malformed or invalid in context.

Do not add many literal forms simply because the parser can recognize them. Each form needs a clear business meaning and processing behavior. For example, if the domain only works with calendar dates, there is no need to support every platform timestamp and timezone format.

## 4. Common Literal Categories

### 4.1 Integer literals

Integer literals represent values with no fractional part:

~~~text
0
12
2000000
-5
~~~

The DSL needs to decide:

- Is a negative sign allowed?
- Is a leading plus sign allowed?
- Are thousands separators allowed?
- Are underscores allowed for readability?
- What are the value bounds?
- Which integer type stores the value?

If separators are supported, specify exact valid positions. For instance, `2_000_000` may be accepted in technical DSLs, whereas `2,000,000` can easily be confused with a decimal separator in some locales.

Leading zeros also need rules. `0012` might be interpreted as the number `12`, a code with leading zeros, or an invalid literal form. If the value is a postal code, account code, or product code, use a string instead of an integer to preserve leading zeros and prevent arithmetic operations.

### 4.2 Decimal literals

Decimal literals represent values with a fractional part:

~~~text
0.5
12.75
1000000.00
-0.25
~~~

The DSL must define the decimal mark and spelling. For configuration languages or files exchanged across systems, a dot is usually easier to standardize than a comma. Do not let syntax depend on the regional settings of the machine running the parser.

Not all numeric types share the same precision. Floating-point numbers cannot represent many decimal fractions accurately. For example, monetary calculations using binary floating point can introduce rounding errors.

If literals are used for money, rates, or quantities requiring exactness, define a `Decimal` type or corresponding domain type. The parser should retain the exact decimal representation until converting to the target type, rather than converting early to `double`.

### 4.3 Scientific notation literals

Some technical DSLs may support scientific notation:

~~~text
1.5e3
2E-4
~~~

This notation is useful for very large or very small numbers. However, in a DSL for business users, it can be hard to read and unnecessary. If supported, define uppercase or lowercase `E`, exponent signs, exponent limits, and the resulting data type.

### 4.4 Boolean literals

Booleans represent two logical values:

~~~text
true
false
~~~

Choose one consistent spelling. If the DSL is case-sensitive, `TRUE` or `True` may be invalid. If case-insensitive, the lexer needs to normalize recognition.

Do not use strings like `yes`, `no`, `on`, `off`, `1`, or `0` in place of Booleans unless there is a clear business reason. Accepting too many variants makes the grammar unpredictable and introduces discrepancies across tools.

### 4.5 String literals

Strings represent text:

~~~text
"Gold member"
'Gold member'
"Customer's order"
~~~

The DSL needs to choose single quotes, double quotes, or both. If both are supported, specify how inner quotes are escaped and normalized.

Example with double quotes:

~~~text
message "Customer said: \"Approved\""
path "C:\\policies\\gold.dsl"
~~~

Common escape sequences:

| Escape | Meaning |
|---|---|
| `\"` | Double quote |
| `\'` | Single quote if specified by the DSL |
| `\\` | Backslash |
| `\n` | Newline |
| `\r` | Carriage return |
| `\t` | Tab |
| `\uXXXX` | Unicode character in the specified encoding form |

Do not assume every escape from Java, JSON, or the host language is supported in the DSL. The grammar and documentation must state the valid escape set. Invalid escapes must produce a diagnostic at the appropriate position.

### 4.6 Multiline string literals

Some DSLs allow multiline strings for writing long content:

~~~text
description """
  Discount applies to eligible members.
  It cannot be combined with other offers.
"""
~~~

If supported, specify:

- Opening and closing delimiters.
- How to represent the closing delimiter inside the content.
- Whether newlines are preserved verbatim or normalized to LF.
- Whether leading indentation is stripped.
- Whether expression interpolation is permitted.

Do not strip whitespace automatically if formatting matters in the content, such as email templates, forms, or code snippets.

### 4.7 Null or absent-value literals

`null` usually represents the absence of a value or an undetermined value:

~~~text
middle_name = null
~~~

However, `null` is not necessarily synonymous with:

- An attribute omitted from the document.
- An empty string.
- The number `0`.
- `false`.
- A value not yet entered by the user.
- Not applicable in the current context.

The DSL must define whether `null` is a distinct literal, which types allow null, and how operations handle null.

In particular, distinguish a missing property from a property set to `null` if the DSL is used for configuration or JSON-like data. A config omitting `timeout` may request the default value; `timeout: null` may mean disabling the timeout or leaving it unspecified. The two cases match only when the contract explicitly says so.

### 4.8 Date, time, and instant literals

Calendar dates can be written in ISO 8601 format:

~~~text
2026-12-31
~~~

Instants with timezone:

~~~text
2026-12-31T23:59:59Z
2026-12-31T23:59:59+07:00
~~~

Calendar dates (`LocalDate`), local times (`LocalTime`), local date-times (`LocalDateTime`), and absolute instants (`Instant`) are different types. Do not lump all of them into a string and let the backend guess.

When designing temporal literals, determine:

- Accepted formats.
- Whether timezone is mandatory.
- Sub-second precision.
- How nonexistent dates are handled, e.g., February 30.
- Rules for converting between local time and instant.
- Default timezone if omission is allowed.

For business schedules like expiration dates, a date literal alone may suffice. For distributed event timestamps, require a timezone or offset to avoid environment dependence.

### 4.9 Duration literals

Durations can be written with units:

~~~text
30 seconds
15 minutes
2 hours
7 days
~~~

Units help readers understand meaning and avoid confusing whether `30` means seconds, minutes, or days. The DSL must define the unit list, plural spellings, conversion rules, and rounding.

Do not treat `month` and `year` as fixed numbers of days if the domain deals with calendars. Calendar months vary in length; calendar years can have 365 or 366 days. Distinguish `Duration` (a measured span of time) from `Period` (a calendar-based span) if the business requires it.

### 4.10 Currency and percentage literals

In commercial domains, literals with units are usually clearer than bare numbers:

~~~text
2000000 VND
19.99 USD
10 percent
0.15%
~~~

The DSL needs to define:

- Currency codes and the valid code list.
- Decimal-digit rules per currency unit.
- Whether currency symbols are permitted or only ISO codes.
- Whether percentages are stored as `10` or `0.10`.
- Rounding rules during calculations.
- Whether adding or comparing values in different units is allowed.

Do not automatically compare `100 USD` with `2,000,000 VND` without exchange-rate and conversion-time rules. A `Money` type should retain both amount and currency.

### 4.11 Enum and status literals

A domain may use a finite set of values:

~~~text
status = ACTIVE
member_tier = GOLD
~~~

`ACTIVE` and `GOLD` may be enum literals or declared identifiers. Determine:

- The list of valid values.
- Whether it is case-sensitive.
- Whether aliases are allowed.
- How deprecated values are handled.
- How to extend enums without breaking old files.

If a value is an arbitrary text label, use a string literal. If it belongs to a controlled set of domain values, enums catch typos and enable better auto-completion.

### 4.12 Collection and object literals

Some DSLs allow writing lists or objects directly:

~~~text
supported_currencies = ["VND", "USD", "EUR"]
limits = {
  daily: 5,
  monthly: 20
}
~~~

The grammar must define delimiters, trailing commas, duplicate keys, element ordering, and element types. If an object has its own schema, the semantic analyzer must validate required keys, unsupported keys, and value types.

Do not allow arbitrarily deep nested collections or objects if the DSL does not need them. Bounding size and depth avoids resource exhaustion and keeps structures readable.

## 5. Literal Syntax and Lexical Rules

The lexer typically recognizes literals via token patterns. The parser then uses those tokens to build the AST.

A simplified grammar might look like:

~~~text
literal
    : integerLiteral
    | decimalLiteral
    | stringLiteral
    | booleanLiteral
    | nullLiteral
    | dateLiteral
    | durationLiteral
    ;

booleanLiteral
    : "true"
    | "false"
    ;

nullLiteral
    : "null"
    ;

integerLiteral
    : DIGIT+
    ;

decimalLiteral
    : DIGIT+ "." DIGIT+
    ;
~~~

This is only an illustrative grammar. Real grammars must handle token conflicts, negative signs, exponents, escapes, and unit-suffixed literals.

### 5.1 Longest-token priority

The lexer typically needs to apply the longest-match rule to recognize the longest valid token. For example, if the DSL has operators `>=` and `>`, the characters `>=` must be scanned as one token instead of two tokens `>` and `=`.

Similarly, if there is a date literal starting with digits and hyphens, the lexer or parser must distinguish date syntax from subtraction according to grammar rules.

### 5.2 Is a negative sign part of the literal or an operator?

In many languages, `-5` is parsed as a unary minus operator applied to literal `5`, rather than a single negative-number token. Both approaches work, provided they are consistent.

If the minus sign is an operator, the grammar can express:

~~~text
unaryExpression
    : "-" unaryExpression
    | primaryExpression
    ;
~~~

This handles `-a` or `-(x + 1)` uniformly. If the DSL only allows negative numbers as literals, a signed-number token can be used, though it restricts expressions.

### 5.3 Distinguishing literals from delimiters

In numeric syntax, dots or commas can carry multiple meanings. The DSL must pick a stable rule:

- Dot as decimal separator.
- Comma to separate collection elements or arguments.
- Underscore optionally separating digit groups if supported.
- Independent of the user's machine locale.

For example, `1,234` could be misread as one thousand two hundred thirty-four or two values `1` and `234`. Avoid ambiguous syntax by using dots for decimals and commas as delimiters under a clear grammar.

## 6. From Literal Text to Typed Value

A literal typically passes through these stages:

1. The lexer recognizes the character sequence and emits a token.
2. The parser builds a literal node in the AST.
3. A converter reads the text representation and constructs the corresponding value.
4. The semantic analyzer validates the type and usage context.
5. The IR or domain model stores the normalized value.
6. The interpreter or backend uses that value.

Example with a monetary literal:

~~~text
minimum_order >= 2000000 VND
~~~

The lexer may scan `2000000` as `NUMBER` and `VND` as an identifier or `UNIT` token. The parser builds an expression containing the numeric literal with its unit. The semantic analyzer verifies that `VND` is a valid currency code and the left-hand operand has a compatible `Money` type. Then the domain model constructs `Money(2000000, VND)`.

Do not let every backend re-parse the raw text `2000000 VND`. If a Java backend and a SQL backend interpret it separately, they may use different numeric types or conversion rules. Normalize values before handing them off to backends.

### 6.1 Preserving precision when parsing

If decimal literals represent money or rates, avoid converting through binary floating point too early. Retain digits or construct a `BigDecimal` from the source string:

~~~java
BigDecimal amount = new BigDecimal("1234.56");
~~~

Do not construct a `BigDecimal` from a `double` that already has representation error:

~~~java
BigDecimal amount = new BigDecimal(1234.56);
~~~

The two approaches can produce different results due to binary representation of `double`. This rule is especially important when literals appear in threshold conditions, billing, or rates.

### 6.2 Context-based type checking

A literal can be syntactically valid yet inappropriate for its usage site:

~~~text
minimum_order = "two million"
~~~

If `minimum_order` requires `Money`, a string literal is invalid even though the string itself is properly formed. The semantic analyzer must report a type error instead of letting the failure surface late in the backend.

Common checks needed:

- Is the literal's type compatible with the property or parameter?
- Is the value within the allowed range?
- Is the unit compatible?
- Does the value require explicit conversion?
- Can the type be inferred unambiguously?

### 6.3 Distinguishing syntax errors from value errors

Examples:

- `12..5` may be a numeric syntax error.
- `999999999999999999999999` may exceed target type bounds.
- `2026-02-30` matches a date shape but is a nonexistent date.
- `10 XYZ` may match the number-plus-unit structure, yet `XYZ` is unsupported.

Use distinct error codes for each category. Users need to know whether to fix their spelling, pick another value, or use a valid unit.

## 7. Literals and Domain Data Types

A DSL should use data types that reflect domain meaning instead of relying only on primitives.

Examples:

| Source literal | Common primitive type | Appropriate domain type |
|---|---|---|
| `2000000 VND` | Decimal or integer | `Money` |
| `10 percent` | Decimal | `Percentage` or `Rate` |
| `2026-12-31` | String | `LocalDate` |
| `30 minutes` | Integer | `Duration` |
| `GOLD` | String or enum name | `CustomerTier` |
| `ACTIVE` | String | `AccountStatus` |
| `null` | null reference | Optional/nullable type per semantics |

Domain types restrict valid operations. For example, adding two `Money` values of the same currency is valid; adding `Money` and `Duration` makes no sense. Comparing two `LocalDate` values is valid; adding two dates may be invalid unless the DSL defines an operation.

### 7.1 Explicit conversions

If users need type conversions, provide explicit syntax:

~~~text
parse_date("2026-12-31")
to_money(2000000, VND)
percent(10)
~~~

Do not automatically convert every string into a number or date based on content. Implicit conversions can turn a code string like `"0012"` into number `12`, or interpret a date under a different locale.

### 7.2 Literals with units

A value with a unit can be viewed as a compound literal:

~~~text
distance = 5 km
timeout = 30 seconds
discount = 10 percent
price = 100 USD
~~~

The DSL must specify:

- Supported unit list.
- Internal canonical unit.
- Conversion rules and precision.
- Cases where units can be omitted.
- Whether adding or comparing across different units is allowed.

Units should be handled at the semantic or domain-type layer, rather than simply stripping suffixes and working with bare numbers.

## 8. Canonicalization and Serialization of Literals

One value can have multiple equivalent spellings:

~~~text
1000
1_000
1000.0
~~~

Depending on types and rules, those spellings may represent the exact same value or differ in scale. The DSL needs to decide when they are equivalent.

A **canonical form** is the standard representation used for storage, comparison, or output generation. For example, a date may always be emitted as `YYYY-MM-DD`; an instant may be normalized to UTC; an enum code may be emitted in uppercase.

Normalization must preserve meaning:

- Do not strip leading zeros if the value is an identifier code.
- Do not change currency without conversion rules.
- Do not round decimals if business rules require preserving scale.
- Do not change timezone without preserving the exact instant.
- Do not normalize strings in ways that drop meaningful characters.

If the DSL supports serialization and deserialization, test round-trip behavior: parse source, serialize the model, re-parse, and verify that both values and semantics remain unchanged.

## 9. Literals in Different Contexts

The same spelling can carry different meanings depending on location, though unnecessary ambiguity should be avoided.

Example:

~~~text
retry_count = 3
timeout = 3 seconds
discount = 3 percent
status = 3
~~~

The first three values may have types integer, duration, and percentage; the last may be invalid if `status` requires an enum. If the DSL uses bare numbers only, readers cannot tell which unit `3` denotes.

A string literal could also be a display name, code, pattern, or template content. Avoid letting the same string type carry too many implicit meanings.

If context determines type, the documentation must state it explicitly. For instance, in the `minimum_order` field, a numeric literal might default to `VND`. However, context-based defaults can surprise users when the same literal appears elsewhere. For critical values, explicit unit syntax is usually safer.

## 10. Locale, Unicode, and Special Characters

Literals can contain natural language, accented characters, emoji, or non-ASCII characters. The lexer and parser must handle Unicode consistently.

Decisions required:

- Source file encoding, usually UTF-8.
- Whether Unicode NFC normalization applies.
- Whether identifiers allow Unicode characters.
- Whether string literals preserve raw Unicode or escapes.
- How string length is measured: bytes, code points, or UTF-16 code units.
- Whether control characters or invisible characters are forbidden.

Do not automatically lowercase or normalize every string. Display names and text content may be case-sensitive or require preserving exact spelling.

For identifiers and enums, normalization rules can be stricter than for string literals. Prevent two visually identical names with different code points from slipping past users unnoticed.

## 11. Literals in Grammar and Parser

When defining a grammar, determine where literals can appear:

- Right-hand side of an assignment.
- Function arguments.
- List elements.
- Object property values.
- Comparison conditions.
- Default values.
- Labels or metadata.

A simple grammar:

~~~text
expression
    : literal
    | identifier
    | functionCall
    | expression operator expression
    ;

literal
    : NUMBER
    | STRING
    | BOOLEAN
    | NULL
    | DATE
    | DURATION
    ;
~~~

Real grammars must address precedence, associativity, and overlapping token forms. For example, a minus sign is both a unary and binary operator; quotes open strings; the keyword `true` may not be allowed as an identifier.

### 11.1 Source locations and diagnostics

The AST should retain the start and end positions of a literal in the source file. When a value exceeds bounds or mismatches types, messages can pinpoint the exact literal to fix.

Example:

~~~text
minimum_order = 999999999999999999999999999999 VND
~~~

A good diagnostic can state that the value exceeds supported bounds and highlight the number's location, rather than emitting a generic parse error.

### 11.2 Avoid content-guessing parsers

Avoid reading every token as a string and trying to parse it sequentially as integer, decimal, date, or enum. Guessing produces unstable results when a value matches multiple types.

Let the grammar identify the literal's form, then let the semantic analyzer verify type and contextual validity.

## 12. Testing Literals

Each literal category needs tests for valid syntax, invalid syntax, data types, and boundary values.

### 12.1 Testing numbers

Cases to consider:

- Zero and negative numbers.
- Maximum integer and out-of-bounds values.
- Decimals with many digits.
- Exponents if supported.
- Misplaced separators.
- Numbers with a decimal point missing the integer or fractional part.
- Values with scale exceeding limits.

### 12.2 Testing strings

- Empty strings.
- Quotes inside strings.
- Valid and invalid escapes.
- Unicode and accented characters.
- Multiline strings.
- Control characters.
- Strings exceeding length limits.

### 12.3 Testing dates, times, and units

- Valid dates and nonexistent dates.
- Timestamps with `Z` or offsets.
- Missing timezone when timezone is mandatory.
- Zero or negative durations.
- Unsupported units.
- Unit conversions with fractional parts.
- Start-date and end-date boundaries.

### 12.4 Testing null and enums

- `null` in allowed and disallowed positions.
- Missing property versus property set to `null`.
- Correct and misspelled enums.
- Case differences.
- Deprecated enum values.

### 12.5 Round-trip testing

If the DSL has a formatter or serializer:

1. Parse the literal into a typed value.
2. Serialize the value into canonical form.
3. Re-parse the canonical form.
4. Compare types and values.
5. Verify semantics remain unchanged.

The source string does not have to remain character-for-character identical after a round trip, because the formatter may normalize whitespace or quotes. What must be preserved are the value and meaning.

## 13. Common Design Mistakes

### Using strings for everything

If every literal becomes a `String`, type errors surface late and backends must perform conversions themselves.

**Solution:** define explicit literal types and run type checking before execution.

### Using floating-point numbers for money

Binary floating point can introduce errors in calculations and threshold comparisons.

**Solution:** use `Decimal` or `Money` with well-defined precision and rounding rules.

### Depending on machine locale

A file can parse differently on a machine using decimal commas versus decimal dots.

**Solution:** mandate a fixed, locale-independent format, converting only at input/output UI boundaries if needed.

### Failing to distinguish null and missing

The two states can carry different meanings in configuration and data.

**Solution:** define separate representations for an absent property and the `null` literal.

### Allowing too many equivalent spellings

Multiple quote styles, Boolean spellings, numbers, and units inflate parser and documentation complexity.

**Solution:** pick one default form and support aliases only when genuinely needed.

### Inferring types by guessing content

The string `"0012"` might turn into number `12`; `"2026-01-01"` might be treated as a date even when the user wanted plain text.

**Solution:** use quotes, unit suffixes, or explicit typed-literal syntax.

### Leaving backends to interpret literals

Java and SQL can handle numbers, nulls, and dates/times differently.

**Solution:** parse and normalize into typed values before passing to backends.

## 14. Process for Designing Literals in a DSL

Follow these steps:

1. **Collect domain examples:** find values users regularly declare, compare, or pass into operations.
2. **Group by meaning:** distinguish numbers, text, Booleans, temporals, units, enums, and data structures.
3. **Choose domain types:** pick types reflecting meaning, such as `Money`, `Percentage`, `LocalDate`, or `Duration`.
4. **Design syntax:** specify quotes, separators, unit suffixes, and date-time formats.
5. **Define bounds:** maximum values, precision, length, depth, and valid value sets.
6. **Define semantics:** `null`, conversions, rounding, timezones, and permitted operations.
7. **Design diagnostics:** clearly distinguish syntax, type, and value errors.
8. **Test parser and types:** use valid, invalid, and edge-case examples.
9. **Canonicalize output:** specify canonical forms if the DSL needs serialization or version comparison.
10. **Document:** provide clear examples so users know how to write literals and their limits.

There is no need to support every literal kind from day one. Start with the types the domain genuinely needs and expand when concrete examples prove the need.

## 15. Comprehensive Example

Suppose a DSL describes promotion policies:

~~~text
promotion "Gold member"
  enabled true
  member_tier GOLD
  minimum_order 2000000 VND
  discount 10 percent
  starts_on 2026-12-01
  ends_on 2026-12-31
  max_uses 1000
  description "Applies to verified gold members"
~~~

A possible analysis:

| Source | Literal kind | Expected domain type | Checks |
|---|---|---|---|
| `"Gold member"` | String | `PromotionName` | Non-empty, length limit |
| `true` | Boolean | `Boolean` | Only `true` or `false` |
| `GOLD` | Enum literal | `CustomerTier` | Must belong to supported tier set |
| `2000000 VND` | Number + unit | `Money` | Non-negative value, valid currency |
| `10 percent` | Number + unit | `Percentage` | Within allowed range |
| `2026-12-01` | Date | `LocalDate` | Valid calendar date |
| `2026-12-31` | Date | `LocalDate` | Not before start date |
| `1000` | Integer | `PositiveCount` | Must be greater than `0` |
| `"Applies to..."` | String | `Description` | Length and character rules |

After parsing, the semantic analyzer also checks relationships across values:

- End date is not before start date.
- Discount percentage falls within policy limits.
- Member tier is defined.
- Currency matches the campaign.
- Maximum uses makes sense for the promotion kind.

Thus, a literal is not merely a token. It is an input to the type system and domain rules.

## 16. Self-Check Questions

1. Distinguish between a literal, an identifier, and an expression.
2. Why might a character sequence resembling a date not be a date literal?
3. List common literal categories in DSLs.
4. Why is it important to distinguish `null` from a missing property?
5. What issues need specification when supporting string escapes?
6. Why should `double` not be used for monetary literals?
7. When should an enum literal be used instead of a string?
8. How do literals with units help prevent confusion?
9. Distinguish syntax errors, type errors, and value errors.
10. Why should literals be normalized before handing them to multiple backends?
11. What does a round-trip test verify?
12. How do you design date-time literals that do not depend on the machine's default timezone?

When designing a DSL lexicon, choose literals according to domain meaning, define types and limits upfront, and validate them across the parser, semantic analyzer, and backend. A well-defined literal keeps specifications readable, minimizes implicit conversions, and preserves a single meaning across the entire system.
