# Full Matching, Substring Searching, and Group Extraction

A regular expression (regex) describes a character pattern to recognize. Yet the same pattern can be used for multiple purposes: validating whether an entire string conforms to a format, finding an occurrence inside text, or extracting individual meaningful parts from a matched segment.

In Java, the three common `Matcher` operations are:

- **matches():** requires the entire region under inspection to match the pattern.
- **find():** finds a substring matching the pattern; can be called repeatedly to find subsequent matches.
- **lookingAt():** requires a match starting immediately at the beginning of the region under inspection.

Once there is a match, capturing groups allow extracting individual components such as codes, dates, statuses, or values. Choosing the wrong matching operation is a common reason programs accept invalid strings, miss data, or extract the wrong field.

## 1. Three Matching Methods Have Different Meanings

Suppose the pattern is an order code consisting of the prefix ORD- and six digits:

~~~java
Pattern pattern = Pattern.compile("ORD-\\d{6}");
~~~

With the same pattern and different inputs:

| Input | matches() | find() | lookingAt() |
|---|---:|---:|---:|
| ORD-123456 | true | true | true |
| Order ORD-123456 created | false | true | false |
| ORD-123456-OLD | false | true | true |
| XORD-123456 | false | true | false |
| ORD-123 | false | false | false |

Reasons:

- matches() requires the entire input in the region under inspection to be the order code.
- find() only needs to find a matching substring at any position.
- lookingAt() only searches from the beginning of the region; trailing content after the match may exist.

Java example:

~~~java
String input = "Order ORD-123456 created";
Pattern pattern = Pattern.compile("ORD-\\d{6}");

boolean whole = pattern.matcher(input).matches(); // false
boolean found = pattern.matcher(input).find();     // true
~~~

In practice, create a separate Matcher for each test or call reset() when starting over. Matcher is a stateful object: subsequent calls to find() continue searching from the position after the previous match.

### matches(): Validating the Entire Input

matches() is appropriate when you need to confirm a value contains only content matching the pattern, such as an identifier, postal code, date string in a specific format, or configuration token.

~~~java
Pattern codePattern = Pattern.compile("ORD-\\d{6}");

boolean valid = codePattern.matcher("ORD-123456").matches();
// true

boolean invalid = codePattern.matcher("prefix-ORD-123456").matches();
// false
~~~

matches() does not require adding start and end anchors merely to force a full match. The method itself already requires the entire matcher region to match. Using a pattern with optional parts or repetition operators that allow the empty string can still cause matches() to return true on an empty input; check the pattern's semantics.

### find(): Finding a Substring in Text

find() is appropriate when scanning logs, emails, text, or loosely structured content to pull out segments of a certain shape.

~~~java
Pattern codePattern = Pattern.compile("ORD-\\d{6}");
Matcher matcher = codePattern.matcher(
    "Order ORD-123456 created; order ORD-987654 shipping"
);

while (matcher.find()) {
    System.out.println(matcher.group());
}
~~~

The result includes two order codes. Each time find() succeeds, Matcher updates the current match region; the next call continues searching after that region. When no matching segment remains, find() returns false.

find() finds non-overlapping matches. It does not automatically find every possible overlapping combination. If a problem requires overlapping positions, you must design an appropriate search-position advance.

### lookingAt(): Checking a Prefix

lookingAt() is appropriate when checking whether text starts with a specific token or structure, while allowing other content to follow afterward.

~~~java
Pattern header = Pattern.compile("HTTP/\\d\\.\\d");

boolean startsWithVersion =
    header.matcher("HTTP/1.1 200 OK").lookingAt();
// true
~~~

It differs from find(): if the pattern only appears in the middle of the string, lookingAt() does not search forward to that position. It also differs from matches(): the remainder after the matched segment is not required to match.

## 2. Role of Anchors and Matching Regions

Anchors are components that assert a position in a string rather than consuming characters. Common anchors:

| Anchor | Common Meaning |
|---|---|
| ^ | Start of input; with MULTILINE mode can also match the start of each line. |
| $ | End of input or end of line in MULTILINE mode; has rules related to the final line terminator. |
| \A | Absolute start of input. |
| \z | Absolute end of input. |
| \Z | End of input, with an exception before the final line terminator under Java regex semantics. |
| \b | Word boundary according to the engine's word character definition and active flags. |

For example, when using find() with an unanchored pattern:

~~~java
Pattern p = Pattern.compile("\\d{4}");
Matcher m = p.matcher("year=2026");

boolean found = m.find(); // true
~~~

The pattern finds four digits inside the string. If the entire input must be just four digits, use matches():

~~~java
boolean onlyYear = p.matcher("2026").matches();       // true
boolean notOnlyYear = p.matcher("year=2026").matches(); // false
~~~

You can also write an explicitly anchored pattern:

~~~java
Pattern p = Pattern.compile("\\A\\d{4}\\z");
~~~

Anchors are useful when a pattern is used across multiple APIs or when expressing string boundaries explicitly. However, ^ and $ are affected by MULTILINE; \A and \z express absolute input boundaries more clearly.

### Matcher Regions Can Change the Scope

Matcher allows setting a region with region(start, end). In that case, matches() requires that entire region to match, not necessarily the entire original CharSequence. Anchors can also be affected by anchoring bounds and transparent bounds.

~~~java
Pattern p = Pattern.compile("\\d+");
Matcher m = p.matcher("ID-12345-END");

m.region(3, 8);
boolean regionMatches = m.matches(); // true: region "12345"
~~~

If results are unexpected, check whether a region was set on the matcher, whether reset() was called, and which Pattern flags are enabled.

## 3. Capturing Groups for Extracting Components

Parentheses create a capturing group. Group 0 is the entire match; capturing groups are numbered according to the order of opening parentheses from left to right.

For example, recognizing a log line:

~~~java
Pattern logPattern = Pattern.compile(
    "(INFO|WARN|ERROR)\\s+(\\d{4}-\\d{2}-\\d{2})\\s+(.*)"
);

Matcher matcher = logPattern.matcher(
    "ERROR 2026-12-09 Payment gateway unavailable"
);

if (matcher.matches()) {
    String whole = matcher.group(0);
    String level = matcher.group(1);
    String date = matcher.group(2);
    String message = matcher.group(3);
}
~~~

The groups mean:

- group(0): the entire matched line.
- group(1): the log level INFO, WARN, or ERROR.
- group(2): the date.
- group(3): the remaining message.

groupCount() returns the number of capturing groups, excluding group 0. start(group) and end(group) return the start and end positions of the group in the input; end is the position immediately after the last character of the matched region.

### Non-Capturing Groups: (?:...)

Not every pair of parentheses needs to save a result. If you only want to group alternatives or apply a quantifier to a cluster, use a non-capturing group:

~~~java
Pattern p = Pattern.compile("(?:INFO|WARN|ERROR)\\s+\\d+");
~~~

The group (?:INFO|WARN|ERROR) bundles the alternatives without creating a group index. This keeps group(1) and group(2) stable and easier to understand when a pattern has many auxiliary structures.

### Named Groups

Java supports named groups with the syntax (?<name>...):

~~~java
Pattern logPattern = Pattern.compile(
    "(?<level>INFO|WARN|ERROR)\\s+" +
    "(?<date>\\d{4}-\\d{2}-\\d{2})\\s+" +
    "(?<message>.*)"
);

Matcher matcher = logPattern.matcher(
    "ERROR 2026-12-09 Payment gateway unavailable"
);

if (matcher.matches()) {
    String level = matcher.group("level");
    String date = matcher.group("date");
    String message = matcher.group("message");
}
~~~

Named groups help avoid mixing up index numbers when patterns are long or frequently modified. Group names must follow Java `Pattern` naming rules and must not be duplicated within the same pattern.

## 4. Optional Groups and Unmatched Results

A group can be made optional with ?. If that part does not appear, the overall pattern can still match, but the corresponding group's value will be null.

~~~java
Pattern p = Pattern.compile("([A-Z]{2})-(\\d+)(?:-(\\w+))?");
Matcher m = p.matcher("AB-123");

if (m.matches()) {
    String prefix = m.group(1); // AB
    String number = m.group(2); // 123
    String suffix = m.group(3); // null
}
~~~

The third group is optional. The (?:...) part does not capture, while the group inside it is still capturing group 3. Extraction code must handle null instead of calling methods on the group value without checking.

~~~java
String suffix = m.group(3);
if (suffix != null) {
    // Handle suffix if present
}
~~~

If the overall pattern does not match, calling group() before a successful match throws IllegalStateException. Therefore, only read groups after matches(), find(), or lookingAt() returns true.

## 5. Repeated Groups, Greedy, and Reluctant

Quantifiers control how many times a part is repeated:

| Quantifier | Meaning |
|---|---|
| * | Zero or more times, greedy. |
| + | One or more times, greedy. |
| ? | Zero or one time, greedy. |
| {m,n} | From m to n times, greedy. |
| *? / +? / ?? | Reluctant form, prefers the shortest possible match. |
| *+ / ++ / ?+ | Possessive form, does not give back consumed characters during backtracking. |

Example with text containing two tags:

~~~java
String input = "<b>one</b><b>two</b>";

Matcher greedy = Pattern.compile("<b>.*</b>").matcher(input);
Matcher reluctant = Pattern.compile("<b>.*?</b>").matcher(input);
~~~

greedy prefers the longest segment satisfying the pattern, so it can match from the first opening tag to the last closing tag. reluctant prefers a shorter segment and, when used with find(), can locate each tag separately. Choose quantifiers based on the actual structure, not just the result of one example.

### Capturing Groups Inside Repetitions

In Java `Matcher`, if a capturing group sits inside a repetition and matches multiple times, group() typically returns the value of the last capture, not a list of all captures.

~~~java
Pattern p = Pattern.compile("(\\w+)(?:,(\\w+))*");
Matcher m = p.matcher("red,green,blue");

if (m.matches()) {
    String first = m.group(1); // red
    String lastRepeated = m.group(2); // blue
}
~~~

If you need all repeated elements, use find() with a pattern for each element, or use an appropriate parser/splitting logic. Do not expect group(2) to automatically return an array of green and blue.

## 6. Extracting Multiple Fields with find()

A common scenario is text containing multiple key-value pairs. You can use find() to retrieve each pair:

~~~java
String input = "id=42; status=PAID; region=NORTH";

Pattern pairPattern = Pattern.compile(
    "(?<key>[A-Za-z_][A-Za-z0-9_]*)=(?<value>[^;]+)"
);
Matcher matcher = pairPattern.matcher(input);

while (matcher.find()) {
    String key = matcher.group("key");
    String value = matcher.group("value").trim();
    System.out.println(key + " -> " + value);
}
~~~

The output is id -> 42, status -> PAID, and region -> NORTH. This pattern suits the simple illustrative format; if values can contain escaped semicolons or quotes, a fuller grammar is needed.

### Getting Match Positions

Besides group contents, start() and end() indicate the position of the match. This is useful when highlighting, replacing, or mapping results back to the original text.

~~~java
Pattern p = Pattern.compile("ORD-\\d{6}");
Matcher m = p.matcher("Order ORD-123456 created");

if (m.find()) {
    int from = m.start();
    int to = m.end();
    String code = m.group();
}
~~~

Java String and Matcher indices are in UTF-16 char units. A Unicode character outside the BMP can occupy two chars; if interfacing with systems that use Unicode code point or UTF-8 byte indices, convert explicitly.

## 7. Replacing with Capturing Groups

Capturing groups can also be used in replacements. replaceAll() replaces all matches; replaceFirst() replaces only the first match.

~~~java
String input = "2026-12-09";

String reformatted = Pattern
    .compile("(\\d{4})-(\\d{2})-(\\d{2})")
    .matcher(input)
    .replaceAll("$3/$2/$1");
// 09/12/2026
~~~

In the replacement string, $1, $2, and $3 reference capturing groups in order. For named groups, Java supports replacement syntax referencing group names.

If the replacement contains `$` or backslash characters that must be treated as literal text, use Matcher.quoteReplacement(value). If a pattern is built from user data that must be matched literally as text, use Pattern.quote(value) to prevent input characters from being treated as regex syntax.

## 8. Regex Flags and Unicode Can Change Results

`Pattern` has flags that affect how a pattern is interpreted:

| Flag | Effect |
|---|---|
| CASE_INSENSITIVE | Case-insensitive matching under engine rules. |
| UNICODE_CASE | Combines with CASE_INSENSITIVE to use Unicode casing rules. |
| MULTILINE | Changes the meaning of ^ and $ to operate per line. |
| DOTALL | Allows the dot . to also match line-break characters. |
| COMMENTS | Allows whitespace and comments in the pattern at designated positions. |
| UNICODE_CHARACTER_CLASS | Changes certain predefined character classes like \w, \d, \s to Unicode rules. |

For example, to search for a log line case-insensitively:

~~~java
Pattern p = Pattern.compile(
    "error\\s+\\d+",
    Pattern.CASE_INSENSITIVE
);
~~~

If the pattern uses `.` to capture a message and the message may span multiple lines, consider DOTALL or another character class pattern. Do not enable flags globally without understanding their impact on the entire pattern.

### Escaping in Java Strings vs. in Regex

Regex uses backslashes, and Java Strings also use backslashes for escaping. Therefore, the regex pattern \d+ must be written as the Java string `"\\d+"`.

~~~java
Pattern digits = Pattern.compile("\\d+");
~~~

In configuration files or another regex language, escaping rules may differ. When debugging, distinguish between the Java string after compiler processing and the regex pattern received by `Pattern`.

## 9. Common Mistakes When Choosing an Operation

| Mistake | Consequence | Fix |
|---|---|---|
| Using find() to validate a code that must match in full | Accepts strings with unintended prefixes or suffixes. | Use matches() or appropriate anchors. |
| Using matches() to scan logs | Fails to find tokens located mid-line. | Use find() in a loop. |
| Using lookingAt() when searching anywhere in the string | Misses matches in the middle of the string. | Use find(). |
| Reading group() before a successful match | IllegalStateException. | Check the boolean return value first. |
| Assuming optional groups always have a value | NullPointerException or incorrect processing. | Check for null. |
| Adding capturing parentheses to every cluster | Group numbers grow, group(n) code easily breaks. | Use non-capturing groups when extraction is not needed. |
| Thinking a repeated group returns all captures | Receives only the value of the last capture. | Use find() or an appropriate parser. |
| Forgetting reset or reusing a Matcher at an old position | The next search starts from an unexpected position. | Create a new Matcher or call reset() at the right time. |
| Concatenating input directly into regex | Special characters alter the pattern's meaning. | Use Pattern.quote() for literal text. |

## 10. Regex Performance and Safety

The regex engine in Java can use backtracking to try different ways of splitting a string. Patterns with many nested quantifiers or ambiguous branches can cause the number of attempts to grow very rapidly when input nearly matches but fails at the end.

For example, a pattern with nested quantifiers like `(a+)+$` can trigger massive backtracking on a long string of `a` characters ending with a non-matching character. If the regex processes user-controlled data, this can become a Regular Expression Denial of Service (ReDoS) risk.

Several ways to reduce risk:

- Avoid nested quantifiers or branches with shared prefixes when unnecessary.
- Use explicit character classes and delimiters instead of overly broad patterns like `.*` whenever possible.
- Limit input size before running regex.
- Test matching cases, near-end failures, and unusually long strings.
- Use non-capturing groups to reduce unnecessary state, while remembering this alone does not solve all backtracking problems.
- For regex needs on untrusted data requiring linear time, consider an engine with suitable guarantees such as RE2/J if the required syntax is supported.

`Pattern` represents a compiled pattern and can be reused. `Matcher` holds state for a single matching pass and should not be shared across threads. A common usage pattern is compiling `Pattern` once and creating a new `Matcher` per input.

## 11. How Far Does Regex Fit a Grammar?

Regex is very useful for validating tokens, local formats, extracting fields, and recognizing simply structured patterns. For example:

- Order codes or postal codes.
- Dates in a specific textual form.
- Log lines with clearly separated fields.
- Finding URLs, emails, or identifiers under constrained rules.
- Extracting key-value pairs from a simple format.

However, regex is not a general-purpose parser for every nested language. If you need to process JSON, XML, nested parenthesized expressions, recursive syntax, or context-dependent structures, use a parser or library that understands the corresponding grammar. A regex may recognize certain bounded nesting forms, but it is usually hard to maintain and prone to error when the grammar expands.

In particular, syntax-checking regex does not replace semantic validation. The pattern `\d{4}-\d{2}-\d{2}` accepts strings shaped like four digits, two digits, two digits; it still accepts `2026-19-45`. After checking form, parse into an appropriate date type and verify the date is valid.

## 12. Process for Choosing Operations and Testing

When designing a text-processing step, follow this sequence:

1. **Define the goal:** validate the whole value, check a prefix, or find one or more segments inside text?
2. **Choose the operation:** matches() for the whole region, lookingAt() for the start of the region, find() for substrings.
3. **Design groups:** capture only the components you need; name groups when patterns are long; use non-capturing groups for auxiliary structure.
4. **Handle missing cases:** optional groups can return null; do not read groups without a match.
5. **Determine boundaries:** verify anchors, MULTILINE, DOTALL, and region.
6. **Test real data:** Unicode, newlines, whitespace, empty values, escaped characters, and invalid data.
7. **Measure performance:** test long strings, near-matches, many repetitions, and untrusted data.
8. **Verify semantics:** if regex only validates format, proceed to parse and validate actual values.

A test suite should include at least:

- Valid strings matching in full.
- Valid strings embedded in longer text.
- Strings with unwanted prefixes or suffixes.
- Empty strings and whitespace-only strings.
- Optional groups with and without values.
- Multiple occurrences to test repeated find().
- Unicode strings, newlines, and special characters.
- Long strings that nearly match but fail at the end.

## Key Takeaways

matches() validates the entire region under inspection; find() locates substrings and can be looped to collect multiple results; lookingAt() checks for a match right from the start of the region. Capturing groups allow extracting components from each match, while non-capturing groups organize patterns without creating indices. Check Matcher state, optional groups, anchors, Unicode flags, and pattern complexity; when data has nested structure or requires semantic validation, use an appropriate parser and data-type validation step.
