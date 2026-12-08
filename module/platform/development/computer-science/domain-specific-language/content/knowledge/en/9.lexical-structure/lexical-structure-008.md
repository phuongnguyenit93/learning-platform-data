# Escape Characters in DSLs

Domain-Specific Languages (DSLs) often need to represent text, symbols, paths, expressions, or data containing characters already used as syntactic delimiters. For example, double quotes open and close strings; a backslash may introduce an escape sequence; a newline may terminate a statement. When users want to include those exact characters inside a value, the language needs rules to separate data characters from syntax-control characters.

An **escape character** is a special character signaling the analyzer that the next character or group of characters should be interpreted differently from its ordinary meaning. Such a combination is called an **escape sequence**. Interpreting these sequences allows a DSL to represent quotes, backslashes, newlines, tabs, and many other characters inside literals.

Escape characters may seem like a minor syntactic detail, yet unclear rules can cause text to parse incorrectly, corrupt data, or create vulnerabilities when a DSL embeds another language such as regex, SQL, or HTML. Therefore, DSL design must explicitly define the escape character, supported escape sequences, handling of invalid sequences, and decoding timing.

## 1. What Are Escape Characters and Escape Sequences?

### 1.1. Characters with special syntactic meaning

Suppose a DSL uses double quotes to enclose strings:

~~~text
message = "Hello"
~~~

The parser treats the first quote as the start of the string and the last quote as the end. If the user wants the string value to contain double quotes, writing it directly causes confusion:

~~~text
message = "He said "Hello""
~~~

The parser may think the string ends right before `Hello`, and then encounter invalid tokens. The DSL needs a convention stating that the inner quotes are data rather than closing delimiters.

With a backslash as the escape character, the user can write:

~~~text
message = "He said \"Hello\""
~~~

Here, the backslash preceding the quote changes how the following quote is interpreted. The decoded string contains:

~~~text
He said "Hello"
~~~

### 1.2. Escape character and escape sequence

Two terms must be distinguished:

| Term | Meaning | Example |
|---|---|---|
| Escape character | Character opening or signaling special interpretation | Backslash (`\`) |
| Escape sequence | Character combination interpreted as a special character or value | `\n`, `\t`, `\"`, `\\` |
| Unescaping | Converting the escaped representation into its corresponding character value | Two characters `\` and `n` into one newline character |

In many languages, the escape character is a backslash. However, this is not mandatory for every DSL. Some languages use doubled quotes, single quotes, slashes, or raw string syntax to avoid heavy escaping.

### 1.3. An escape sequence does not necessarily produce only one kind of character

An escape sequence can represent:

- A control character such as newline or tab.
- A delimiter character such as a quote.
- The escape character itself.
- A Unicode character specified by numeric code.
- A line ending or line continuation per DSL rules.

For example, `\u0041` can represent the letter `A` at Unicode code point `U+0041` in string syntax supporting Unicode escapes.

## 2. Why Does a DSL Need Escape Characters?

### 2.1. Representing delimiters inside data

Escape characters allow placing quotes or delimiters inside strings without terminating the literal prematurely.

~~~text
title = "The \"Domain Language\" guide"
quote = 'It\'s a useful rule'
~~~

The example above assumes the DSL supports both double-quoted and single-quoted strings and allows escaping the matching quote. Another DSL might pick only one quote style or use doubled quotes.

### 2.2. Representing invisible characters

Some characters carry meaning without having a visible glyph, such as:

- Newline characters.
- Tab characters.
- Carriage return characters.
- Control characters.
- Null characters in certain data environments.

Escape sequences let users view them as readable text:

~~~text
report = "Name\tAmount\nLan\t250000\nMinh\t310000"
~~~

The decoded value contains columns separated by tabs and rows separated by newlines.

### 2.3. Representing the escape character itself

If backslash is the escape character, users need a way to put an actual backslash into a value.

~~~text
path = "C:\\data\\orders"
~~~

Each pair of backslashes in source text decodes into a single backslash in the string value. This is why Windows paths often contain doubled backslashes in literals of certain languages.

### 2.4. Passing text across multiple layers

A DSL can contain another expression. For instance, a rule might store a regular expression, query, or template snippet inside a string literal. Characters meaningful to the inner language may also need escaping in the outer language.

Without separating each layer, authors easily under-escape or over-escape. This is a common source of bugs when DSLs embed regex, JSON, SQL, HTML, or template expressions.

## 3. Common Escape Sequences

A DSL can define its own escape sequence set. The table below lists conventions common in C-style languages; not every DSL has to support all of them.

| Escape sequence | Common meaning |
|---|---|
| `\\` | One backslash |
| `\"` | One double quote |
| `\'` | One single quote |
| `\n` | Line feed (newline) |
| `\r` | Carriage return |
| `\t` | Tab |
| `\b` | Backspace |
| `\f` | Form feed |
| `\0` | Null character in some languages |
| `\uXXXX` | Unicode character specified by four hex digits, in languages supporting this form |

Example:

~~~text
text = "First line\nSecond line"
tabbed = "Name\tValue"
quoted = "She said: \"Ready?\""
slash = "A backslash: \\"
~~~

After decoding:

- `text` has two lines.
- `tabbed` has a tab character between `Name` and `Value`.
- `quoted` contains double quotes around `Ready?`.
- `slash` ends with one backslash.

Do not guess the meaning of an escape sequence solely from its character. A DSL must publish its escape sequence table and keep semantics stable across versions.

## 4. Escape Sequences in String Syntax

### 4.1. Double-quoted strings

A common choice is using double quotes to open and close literals:

~~~text
message = "Hello, world"
~~~

In this form, the DSL can specify:

- Double quote terminates the string.
- Backslash introduces an escape sequence.
- Ordinary characters are kept verbatim.
- Raw literal newlines may be forbidden or allowed under dedicated rules.

### 4.2. Single-quoted strings

Some DSLs permit both quote styles:

~~~text
doubleQuoted = "It's a rule"
singleQuoted = 'The word "rule" is quoted'
~~~

This reduces the need for escaping when a string contains the opposite quote style. However, if a string contains both single and double quotes, users still need clear escape rules.

### 4.3. Using doubled quotes instead of an escape character

Some languages double the delimiter to represent a quote inside a string. For example, a SQL-style convention:

~~~sql
SELECT 'It''s a rule';
~~~

Two consecutive single quotes are interpreted as a single quote belonging to the data. This avoids backslashes for that case.

A DSL may choose this rule because it is easy to recognize and avoids colliding with backslashes in paths or regular expressions. Still, avoid supporting multiple equivalent mechanisms simultaneously if they make syntax unpredictable.

### 4.4. Multiline strings

For long content, a DSL can support multiline literals:

~~~text
message = """
This is the first line.
This is the second line.
"""
~~~

When using multiline strings, specify:

- Are newlines in the content kept verbatim or normalized?
- Is indentation stripped?
- Can the closing delimiter appear inside the content?
- Are escape sequences processed inside multiline strings?
- Does the string support variable interpolation?

If multiline literals still process escape sequences, users must know when backslashes carry special meaning. Some DSLs choose raw multiline strings to skip escape decoding.

### 4.5. Raw strings

A raw string is a literal form where escape characters are typically kept verbatim rather than decoded according to standard string rules.

Illustrative example:

~~~text
normalPattern = "\\d{3}-\\d{4}"
rawPattern = r"\d{3}-\d{4}"
~~~

Assuming the DSL supports the `r` prefix, `rawPattern` retains the backslash before `d`. This is convenient when writing regexes or paths.

Raw strings do not bypass all rules. The closing literal delimiter must still be handled, and the inner language (e.g., regex) still interprets its own symbols.

### 4.6. Line continuation and end-of-line escaping

Some languages allow a trailing backslash at the end of a line to join physical lines into one logical statement. This is a different rule from escaping newlines inside string values.

Illustrative example:

~~~text
condition = customer.tier == GOLD \
            and order.total >= 1000000
~~~

In this syntax, the trailing backslash signals that the expression continues on the next line. If supported, specify whether whitespace is preserved or skipped and how backslashes not at line end behave.

Do not confuse line continuation in source code with a string containing a newline character. The two operations have different meanings.

## 5. Rules for Parsing Escape Sequences

### 5.1. Character-by-character scanning

The parser or lexer typically reads the string from left to right. When encountering the escape character, it reads the next character to determine the escape sequence.

Example with source string:

~~~text
"A\nB"
~~~

Decoding steps:

1. Read opening quote.
2. Read `A` and append to value.
3. Encounter backslash, switch to escape-sequence scanning mode.
4. Encounter `n`, map `\n` pair to newline character.
5. Read `B`.
6. Encounter closing quote and terminate literal.

The result has three parts: `A`, newline character, and `B`.

### 5.2. Illustrative grammar

A simple grammar for strings can be written in EBNF:

~~~text
stringLiteral   = '"', { stringCharacter }, '"' ;
stringCharacter = ordinaryCharacter | escapeSequence ;
escapeSequence  = '\', escapeCode ;
escapeCode      = '"' | '\' | 'n' | 'r' | 't' ;
~~~

This is a conceptual description. A complete grammar must specify control characters, Unicode, multiline strings, and errors.

Crucially, escape characters are processed inside string literal context. Do not run string-unescaping rules across the entire DSL source, because backslashes can mean something else in regexes, comments, or other constructs.

### 5.3. Invalid escapes

Suppose a DSL only supports:

~~~text
\n, \r, \t, \", \\
~~~

When encountering:

~~~text
message = "Hello\q"
~~~

The parser needs an explicit policy. Common choices:

- Report an error because `q` is not a supported escape code.
- Preserve both backslash and `q`, if the DSL documents this behavior explicitly.
- Accept an extended escape set based on language version.

For DSLs requiring determinism, reporting an error is usually safer than silently dropping the backslash. If a parser silently strips unrecognized escape characters, data can mutate unexpectedly.

### 5.4. Escape character at the end of a string

A backslash right before a closing quote can make the parser treat that quote as escaped and the string as unclosed.

For instance, a literal seemingly intended to end with a backslash:

~~~text
path = "C:\temp\"
~~~

In a DSL using backslash as the escape character, this syntax can be invalid because the trailing backslash escapes the closing quote. Users must write:

~~~text
path = "C:\\temp\\"
~~~

or use a raw string if the DSL offers a non-conflicting way to close raw literals.

## 6. Unicode and Non-ASCII Characters

### 6.1. Unicode escapes

A DSL may support representing characters by Unicode code:

~~~text
letterA = "\u0041"
heart = "\u2764"
~~~

In some languages, `\uXXXX` requires exactly four hexadecimal digits. Others support variable-length code point escapes, such as:

~~~text
smile = "\u{1F600}"
~~~

The DSL must pick one or more forms and precisely define bounds, valid digits, invalid code point handling, and result storage.

### 6.2. Code points and code units

Unicode distinguishes code points from how they are encoded into bytes or code units. A single code point can require multiple code units in UTF-16. Thus, the parser must not assume every character has a length of one code unit.

If the DSL supports Unicode escapes, specify:

- Does the escape accept only valid scalar values or also lone surrogates?
- Are surrogate pairs accepted?
- How are code points outside the valid Unicode range handled?
- Under what encoding is content stored and transmitted?

In many modern DSLs, explicit code point escapes help prevent confusion between surrogate pairs and actual characters.

### 6.3. Combining characters and display characters

A visible character can consist of multiple code points, such as a base letter plus a combining mark. Two strings can look identical yet have different Unicode representations.

If the DSL compares strings, identifiers, or business keys, decide whether to normalize Unicode. Normalization is a text-processing and semantic concern, not something escape sequences alone can solve.

### 6.4. Escaping is not character encoding

An escape sequence is a syntactic convention for representing characters. An encoding like UTF-8 converts text into bytes for storage or transmission.

For example, the character `A` can be written in a literal as `\u0041`, while when DSL content is saved in UTF-8, the decoded string value is encoded as UTF-8 bytes.

These are two distinct steps:

1. The parser decodes escape sequences into character values.
2. The encoder converts text into bytes when saving or transmitting.

Do not treat these two steps as one.

## 7. Escape Characters in Nested Languages

### 7.1. Multi-layer syntax problem

A DSL can contain another language inside a literal. In that situation, the same backslash can carry meaning at multiple layers:

1. The outer DSL's string layer.
2. The inner language's syntax layer.
3. Possibly another representation layer in the host language implementing the DSL.

For example, the DSL stores a regular expression:

~~~text
pattern = "\\d{3}-\\d{4}"
~~~

At the DSL layer, two backslashes yield one backslash in the string value. The regex engine then receives:

~~~regex
\d{3}-\d{4}
~~~

The regex engine interprets `\d` as a digit. If the author typed only one backslash inside an ordinary DSL string, the DSL parser might report an invalid escape or decode it wrong before the regex engine ever sees it.

### 7.2. Raw strings reduce escape layers

If the DSL supports raw strings:

~~~text
pattern = r"\d{3}-\d{4}"
~~~

then the DSL string layer keeps the backslash verbatim. The regex engine still interprets `\d` per regex syntax.

Raw strings eliminate one escaping layer, but do not turn regex into plain text. Symbols like square brackets, plus signs, or dots still carry meaning in the regex engine.

### 7.3. Strings containing JSON

Suppose a DSL stores JSON in a literal:

~~~text
payload = "{\"name\":\"Lan\",\"active\":true}"
~~~

The DSL decodes the escaped quotes into a JSON string:

~~~json
{"name":"Lan","active":true}
~~~

Then a JSON parser parses the contents. There are two parsers at two different layers: the DSL parser and the JSON parser.

When possible, use native data structures or dedicated block literals instead of nesting JSON inside a long string. Typed structures are easier to validate and less prone to escape bugs.

### 7.4. Strings containing SQL

Do not concatenate user data directly into SQL strings merely by escaping quotes. Escaping under DSL string rules is not equivalent to safe SQL escaping.

For example, a DSL might allow:

~~~text
query = "SELECT * FROM customer WHERE name = 'Lan'"
~~~

If the name value comes from a user, use parameterized queries at the database layer:

~~~java
String sql = "SELECT * FROM customer WHERE name = ?";
PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, customerName);
~~~

Parameterization keeps data separate from SQL syntax. Do not roll a generic escape function and use it across arbitrary database engines or SQL contexts.

### 7.5. Strings containing HTML, JavaScript, or URLs

Each language has its own delimiter and interpretation rules. A string properly decoded by the DSL can still be unsafe when inserted into HTML, JavaScript, CSS, or URLs.

Examples:

- HTML requires escaping or encoding tailored to element content vs. attribute context.
- JavaScript has its own string and literal rules.
- URLs use percent-encoding for each appropriate component.
- CSS has its own escaping rules.

Handle output according to the target context and prefer dedicated APIs. No single escape operation is safe for every output target.

## 8. Escape, Quote, Encode, and Sanitize

These concepts are frequently confused:

| Concept | Goal | Example |
|---|---|---|
| Escape | Represent special characters inside a syntax | `\"` inside a double-quoted string |
| Quote | Wrap data in delimiters to form a construct | `"hello"` |
| Encoding | Convert data into another representation via encoding rules | UTF-8, URL percent-encoding |
| Sanitization | Inspect, strip, or transform data per security policy | Stripping disallowed HTML tags |
| Validation | Verify whether data meets domain requirements | Validating an email address or order ID |

Escaping does not replace validation. A syntactically well-escaped string can still hold a domain-invalid value. Likewise, a validated string is not automatically safe when injected into SQL or HTML.

## 9. Designing an Escape Policy for a DSL

### 9.1. Choosing escape characters and delimiters

Initial decisions include:

- Backslash or doubled-quote mechanism?
- Single quotes, double quotes, or both?
- Are raw strings supported?
- Are multiline literals supported?
- Are escape sequences case-sensitive?

Choose conventions familiar to your user base and suited to common domain data.

### 9.2. Defining the supported escape set

Do not support an ambiguous or environment-dependent escape set. Documentation must list each sequence, resulting value, and allowed context.

For instance, if the DSL supports `\n` in string literals, clarify whether `\N` is supported. If not, the parser must report errors consistently.

### 9.3. Specifying unknown escapes

Three common options:

1. **Strict:** report an error for unrecognized escape sequences. This is usually the most predictable choice.
2. **Preserve:** keep the escape character and following character verbatim. Use only when this rule is explicitly documented and introduces no ambiguity.
3. **Legacy permissive:** accept old spellings for compatibility. Provide warnings and a migration plan if behavior can cause confusion.

Do not silently strip the escape character, as it can alter user data without notice.

### 9.4. Determining decoding timing

Escape sequences are typically decoded when the lexer builds the literal token or when converting tokens into values. Pick one clear point in time.

Decoding multiple times can unintentionally reinterpret already-decoded strings. Failing to decode where expected passes raw source text to the runtime instead of the intended value.

For example, source text containing `\` and `n` represents one newline. After proper decoding, the value holds a single newline character. Running the decoder again on decoded data or user input can yield unexpected outcomes.

### 9.5. Preserving source location information

When decoding strings, maintain a mapping between positions in the decoded value and positions in source text. If an escape sequence is invalid, error messages must point to the exact backslash or escape code.

Example:

~~~text
message = "Hello\q"
                 ^
~~~

The message might say: Escape sequence `\q` is not supported in string literals. Valid codes include `\n`, `\r`, `\t`, `\"`, and `\\`.

## 10. Implementing a String Decoder

### 10.1. Processing principles

A basic string decoder can scan character by character:

1. If the character is not the escape character, append it to the result.
2. When encountering the escape character, verify a next character exists.
3. Read the escape code and map it to its corresponding value.
4. If the code is invalid, return a diagnostic with source location.
5. Continue to the end of the literal.

Do not use multi-pass global string replacements if escape sequences can produce characters that look like escape openers. Multi-pass replacements can accidentally double-decode.

### 10.2. Pseudocode

~~~text
function decodeString(source):
    result = empty buffer
    i = 0

    while i < source.length:
        ch = source[i]

        if ch is not backslash:
            append ch to result
            i = i + 1
            continue

        if i + 1 >= source.length:
            error("Incomplete escape sequence", i)

        code = source[i + 1]

        switch code:
            case "n": append newline
            case "r": append carriage return
            case "t": append tab
            case "\"": append double quote
            case "\": append backslash
            default: error("Unknown escape sequence", i)

        i = i + 2

    return result
~~~

This pseudocode only illustrates single-character escapes. When supporting Unicode, octal, or variable-length escapes, the decoder must read extra digits, validate bounds, and ensure it does not read past the literal.

### 10.3. Concise Java implementation example

~~~java
static String decodeEscapes(String source) {
    StringBuilder result = new StringBuilder();

    for (int i = 0; i < source.length(); i++) {
        char current = source.charAt(i);

        if (current != '\\') {
            result.append(current);
            continue;
        }

        if (i + 1 >= source.length()) {
            throw new IllegalArgumentException(
                "Incomplete escape sequence at index " + i
            );
        }

        char code = source.charAt(++i);
        switch (code) {
            case 'n' -> result.append('\n');
            case 'r' -> result.append('\r');
            case 't' -> result.append('\t');
            case '"' -> result.append('"');
            case '\\' -> result.append('\\');
            default -> throw new IllegalArgumentException(
                "Unknown escape sequence at index " + (i - 1)
            );
        }
    }

    return result.toString();
}
~~~

This example illustrates a minimal escape set. Production parsers need line and column locations, Unicode handling per DSL policy, separation of raw strings vs. ordinary strings, and structured diagnostics rather than throwing generic exceptions.

## 11. Escape Characters and Security

### 11.1. Escaping is not a universal anti-injection defense

A common design mistake is assuming that placing a backslash before special characters makes data safe in every context.

This is false because each target language has its own syntactic rules. Escaping a string under DSL rules does not make it safe when passed into SQL, HTML, shell commands, or JavaScript.

### 11.2. Separate data from syntax

Whenever possible, use parameterization or structured APIs so data is never interpreted as code.

For example, with SQL, use `PreparedStatement` rather than string concatenation. With HTML, use DOM/node-building APIs and set text content rather than assembling arbitrary HTML. With shells, prefer APIs passing separate argument arrays rather than building one command line from user strings.

### 11.3. Validate input against the domain

After decoding escapes, data must still undergo type and domain validation. For instance, name strings may require length limits; paths require permission and scope checks; monetary values require valid units.

### 11.4. Avoid double decoding

Double decoding happens when already-decoded data is processed again as source text containing escape sequences.

For example, a user may enter `\` and `n` as literal data. If the system decodes once under DSL syntax and another component decodes again, the data can unexpectedly turn into a newline.

Define clear boundaries:

- DSL source text.
- Literal value after parser decoding.
- Domain data.
- Output encoded for target contexts.

Each stage performs only the transformation it owns.

### 11.5. Limits on length and complexity

Very long strings or unusual nested Unicode escapes can consume excessive memory and CPU time. The parser should bound literal size, escape digit counts, and processing depth according to realistic needs.

## 12. Testing Escape Characters

A test suite must cover valid cases, invalid cases, and boundary conditions.

### 12.1. Testing valid escapes

| DSL input | Expected value |
|---|---|
| `"A\nB"` | `A`, newline, `B` |
| `"A\tB"` | `A`, tab, `B` |
| `"Say \"Hi\""` | `Say "Hi"` |
| `"C:\\data"` | `C:\data` |
| `"\u0041"` | `A`, if the DSL supports Unicode escapes |

### 12.2. Testing error cases

Verify:

- Escape character at the end of a literal.
- Unsupported escape sequence.
- Missing digits in a Unicode escape.
- Non-hexadecimal digits in a Unicode escape.
- Code points outside the valid range.
- Literal missing a closing quote.
- Disallowed raw control characters appearing directly.

### 12.3. Round-trip testing

If the DSL has a serializer, verify that serializing a value into a literal and parsing it back preserves the exact value.

~~~text
value -> encodeLiteral(value) -> parseLiteral(source) -> decodedValue
~~~

Expected invariant:

~~~text
decodedValue == value
~~~

Round-trip testing is especially valuable for quotes, backslashes, newlines, tabs, Unicode, and empty strings.

### 12.4. Multi-layer testing

For literals containing regex or JSON, test both steps:

1. The DSL parser produces the exact decoded string.
2. The inner language's parser interprets that string correctly.

Visual inspection of source text alone is insufficient to verify behavior across layers.

### 12.5. Cross-platform testing

Test across supported operating systems and runtimes, especially with paths, newlines, and Unicode. Some environments use CRLF while others use LF; DSL data should follow explicit normalization rules rather than implicit platform dependence.

## 13. Common Mistakes When Using Escape Characters

### 13.1. Forgetting to escape quotes inside strings

The string terminates early, causing the parser to treat the remainder as separate tokens and produce confusing syntax errors.

### 13.2. Forgetting to escape the escape character itself

A single backslash in a path can be mistaken for the start of an escape sequence. Authors must double the backslash or use raw strings if available.

### 13.3. Over-escaping

When data passes through multiple layers, users may add more backslashes than needed. The final output may retain extra backslashes or break the intended regex or JSON.

### 13.4. Applying one language's escape rules to another

Escaping in Java, a DSL, JSON, regex, and SQL is not identical. Identify which layer a string belongs to before deciding how to write it.

### 13.5. Silently accepting invalid escapes

Stripping backslashes or substituting unknown codes silently corrupts data without warning. For DSLs requiring determinism, report clear errors.

### 13.6. Confusing escaping with encoding

UTF-8 is an encoding, whereas `\u0041` is an escape notation inside certain literals. One converts text into bytes; the other represents characters in syntax.

### 13.7. Failing to distinguish raw strings from ordinary strings

If a raw string still decodes some escapes, its name and behavior create confusion. Rules must be defined precisely and tested.

## 14. Process for Designing Escape Characters for a DSL

Follow these steps:

1. **Identify data to represent:** ordinary strings, paths, regexes, multiline text, or nested data.
2. **Choose delimiters:** single quotes, double quotes, multi-character delimiters, or raw strings.
3. **Choose escape character:** decide whether to use backslash or another convention.
4. **Catalog escape sequences:** document each code, resulting value, and context.
5. **Define invalid escape behavior:** error, preserve, or legacy compatibility.
6. **Define Unicode:** code point rules, length, invalid characters, and normalization.
7. **Determine decoding timing:** prevent under-decoding or double-decoding.
8. **Preserve source locations:** ensure error messages point to the exact marker or escape code.
9. **Separate language layers:** do not share one escape set across DSL, regex, SQL, and HTML.
10. **Test round-trips and edge cases:** confirm serializing and re-parsing preserves data.

Documentation should show examples for every escape sequence and clearly explain the decoded value. A short reference table is usually more helpful than generic prose.

## 15. Comprehensive Example: Notification Configuration DSL

Suppose a DSL allows declaring notification templates:

~~~text
template OrderNotice {
    subject = "Order \"{order.id}\" confirmed"
    body = """
        Hello {customer.name},
        Your order is ready.
        Contact: support@example.com
    """
}
~~~

Multiple mechanisms must be distinguished in this example:

- Double quotes inside `subject` are escaped so they do not end the string.
- The multiline literal preserves newlines.
- Segments inside curly braces represent variable interpolation under the DSL's hypothetical syntax.
- The email address is plain text data.

To display the literal text **{customer.name}** instead of interpolating a variable, the DSL needs a separate escape rule for the interpolation opener or a raw string form. Illustrative example:

~~~text
body = "Literal text: \{customer.name\}"
~~~

This is just one design choice. Another DSL might use single quotes, different delimiters, or raw block syntax. What matters is that users know when interpolation occurs and how to represent interpolation delimiters as literal data.

## 16. Self-Assessment Questions

1. Distinguish between an escape character and an escape sequence.
2. Why do quotes inside a string literal require a special rule?
3. What values are produced by decoding `\\` and `\n`?
4. How does a raw string differ from an ordinary string?
5. Why can a trailing backslash at the end of a literal cause an error?
6. How do Unicode escapes differ from UTF-8 encoding?
7. Why do strings containing regexes often require attention to multiple escape layers?
8. Why is escaping under DSL rules insufficient to prevent SQL injection?
9. How can double decoding alter data?
10. Which valid and invalid cases should an escape test suite cover?

## Conclusion

Escape characters help a DSL separate characters carrying syntactic meaning from characters belonging to data. Escape sequences can represent quotes, the escape character itself, control characters, or Unicode code points. Design must specify delimiters, supported escape sets, handling of invalid codes, raw strings, Unicode, and decoding timing.

When a DSL embeds another language, each layer must follow its own rules. Escaping does not replace encoding, validation, or safe APIs like parameterized queries. A parser with clear policies, accurate diagnostics, and round-trip tests keeps data faithful from source text to final value.
