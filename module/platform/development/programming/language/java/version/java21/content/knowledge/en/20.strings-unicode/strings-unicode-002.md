# String.splitWithDelimiters and Preserving Delimiters

`String.splitWithDelimiters(String regex, int limit)` is an API added in Java 21 to split a string by a regular expression while preserving both the text segments and the delimiters matching that expression. The result is a `String[]` array containing content segments alternating with delimiters in the exact order they appear in the input string.

Unlike `split(regex, limit)`, which removes delimiters from the result, `splitWithDelimiters` keeps each delimiter as a separate element. This is useful for simple parsing, syntax highlighting, displaying delimiters, log processing, or reconstructing a string from tokens without having to search for delimiters again.

## 1. Syntax and meaning

Syntax in Java 21:

```java
String[] parts = input.splitWithDelimiters(regex, limit);
```

Parameters:

- `input`: the string to split; this is the `String` instance on which the method is called.
- `regex`: the regular expression describing the delimiter to match.
- `limit`: controls how many times the expression is applied and affects the number of result elements.

The returned array contains segments in the following order:

1. The content segment before the first delimiter.
2. The entire substring matching the delimiter.
3. The content segment between the current delimiter and the next delimiter.
4. Continuing to alternate between content and delimiter.
5. The final segment after the last delimiter, if any.

The last element is always the remaining content and has no delimiter following it. If the regex does not match anywhere, the array contains a single element: the original string.

Example:

```java
import java.util.Arrays;

class Main {
    public static void main(String[] args) {
        String input = "red,green;blue";

        String[] parts = input.splitWithDelimiters("[,;]", -1);

        System.out.println(Arrays.toString(parts));
        // [red, ,, green, ;, blue]
    }
}
```

The result has five elements: `"red"`, `","`, `"green"`, `";"`, and `"blue"`. The comma and semicolon are preserved as separate tokens.

## 2. Comparing split and splitWithDelimiters

Both methods split a string using regex, but they differ in whether delimiters are retained in the resulting array.

```java
String input = "one,two;three";

String[] withoutDelimiters = input.split("[,;]", -1);
String[] withDelimiters = input.splitWithDelimiters("[,;]", -1);
```

| Method | Result |
|---|---|
| `split("[,;]", -1)` | `["one", "two", "three"]` |
| `splitWithDelimiters("[,;]", -1)` | `["one", ",", "two", ";", "three"]` |

Use `split` when you only need the data fields. Use `splitWithDelimiters` when the delimiter also carries meaning that must be preserved, such as punctuation, operators, symbols, or separators in a text format.

Do not choose `splitWithDelimiters` merely because it is newer. If the application does not need the delimiters, `split` produces a simpler result and avoids having to skip delimiter elements in subsequent processing.

## 3. Regex determines which delimiters are kept

The `regex` parameter is a regular expression, not a literal delimiter string. The delimiter element in the result is the entire substring matching the regex at that position.

Example using one or more colons as the delimiter:

```java
String input = "name:::value::status";

String[] parts = input.splitWithDelimiters(":+", -1);

// ["name", ":::", "value", "::", "status"]
```

The regex `:+` matches one or more consecutive colons. Therefore, three consecutive colons are kept as a single token `":::"`, rather than being split into three separate tokens.

### 3.1. Multi-character delimiters

You can use a regex describing a delimiter longer than one character:

```java
String input = "A<->B<->C";

String[] parts = input.splitWithDelimiters("<->", -1);

// ["A", "<->", "B", "<->", "C"]
```

The entire string `"<->"` is preserved in each match.

### 3.2. Using literal delimiters safely

Some characters have special meaning in regex, such as the dot `.`, plus `+`, square brackets, and parentheses. If you want to split on the character itself, you must escape or quote it.

Example with a literal dot:

```java
String version = "21.0.2";

String[] parts = version.splitWithDelimiters("\\.", -1);

// ["21", ".", "0", ".", "2"]
```

If the delimiter comes from a variable or user data, you can use `Pattern.quote` to turn that string into a literal regex:

```java
import java.util.regex.Pattern;

String delimiter = ".*";
String input = "left.*middle.*right";

String[] parts = input.splitWithDelimiters(
        Pattern.quote(delimiter),
        -1
);

// ["left", ".*", "middle", ".*", "right"]
```

This prevents regex metacharacters in the input delimiter from being interpreted as operators or special patterns.

### 3.3. Regex with whitespace in the delimiter

The regex determines exactly what counts as the delimiter. If the pattern includes whitespace around a comma, that whitespace is also included in the delimiter token:

```java
String input = "alpha , beta , gamma";

String[] parts = input.splitWithDelimiters("\\s*,\\s*", -1);

// ["alpha", " , ", "beta", " , ", "gamma"]
```

If you want to keep whitespace as part of the content segments, use a regex that matches only the comma:

```java
String[] parts = input.splitWithDelimiters(",", -1);

// ["alpha ", ",", " beta ", ",", " gamma"]
```

Therefore, when designing the regex, you must decide whether the delimiter includes surrounding whitespace or adjacent characters.

## 4. The limit rules

The `limit` parameter controls how many times the regex is applied. This is an important point because `splitWithDelimiters` preserves delimiters, so the number of resulting elements can exceed the number of splits.

| Limit value | Behavior |
|---|---|
| `limit > 0` | The regex is applied at most `limit - 1` times; the array has at most `2 * limit - 1` elements; the last element contains all remaining content |
| `limit == 0` | Splits as many times as possible; trailing empty strings at the end of the result, including empty content tokens or empty delimiters, are discarded |
| `limit < 0` | Splits as many times as possible; trailing empty strings at the end of the result are preserved |

Example with the string:

```java
String input = "boo:::and::foo";
```

And the regex:

```java
String regex = ":+";
```

Typical results:

| Call | Result |
|---|---|
| `input.splitWithDelimiters(regex, 2)` | `["boo", ":::", "and::foo"]` |
| `input.splitWithDelimiters(regex, 5)` | `["boo", ":::", "and", "::", "foo"]` |
| `input.splitWithDelimiters(regex, -1)` | `["boo", ":::", "and", "::", "foo"]` |

With `limit = 2`, the regex is applied at most once. The array can have three elements: the segment before the delimiter, the delimiter, and the remainder. This is why the method's element limit is `2 * limit - 1`, rather than `limit` as in `split`.

### 4.1. limit equal to 0 and trailing empty elements

Suppose the string ends with a delimiter:

```java
String input = "a,b,";
```

Results:

```java
input.splitWithDelimiters(",", 0);
// ["a", ",", "b", ","]

input.splitWithDelimiters(",", -1);
// ["a", ",", "b", ",", ""]
```

With `limit = 0`, the trailing empty element is discarded. With `limit = -1`, that empty element is preserved. The final delimiter token is still kept because it is not an empty string.

If you need to accurately preserve the trailing empty field to distinguish missing data from absent data, use `limit = -1`.

### 4.2. limit equal to 1

With `limit = 1`, the maximum number of regex applications is 0:

```java
String input = "a,b,c";

String[] parts = input.splitWithDelimiters(",", 1);

// ["a,b,c"]
```

The result is the entire input string in a single element. No delimiter is searched for or split.

## 5. Consecutive delimiters and empty content segments

When two delimiters appear adjacent to each other, the content segment between them has length 0. `splitWithDelimiters` preserves this empty segment when `limit` allows.

```java
String input = "a,,b";

String[] parts = input.splitWithDelimiters(",", -1);

// ["a", ",", "", ",", "b"]
```

The empty element in the middle is a meaningful result: it indicates there is no content between the two commas.

If an application strips all empty strings after splitting, be careful because doing so can lose information about blank fields or consecutive delimiters.

### 5.1. Delimiter at the start of the string

If the regex matches a positive-width delimiter right at the beginning of the string, the result has a leading empty element before the delimiter:

```java
String input = ",alpha,beta";

String[] parts = input.splitWithDelimiters(",", -1);

// ["", ",", "alpha", ",", "beta"]
```

The empty element indicates that the string starts with a delimiter, meaning there is no content before it.

A regex matching zero length at the beginning of the string has a different rule: it does not produce a leading empty content element and does not produce an empty delimiter token. This is an important rule when using lookahead, lookbehind, or zero-width regexes.

## 6. Processing the result array in content-and-delimiter pairs

In typical results, elements alternate between content and delimiter. When there is no leading delimiter, even indices are usually content and odd indices are delimiters:

```java
String input = "A+B-C";
String[] parts = input.splitWithDelimiters("[+-]", -1);

for (int i = 0; i < parts.length; i++) {
    if (i % 2 == 0) {
        System.out.println("Content: " + parts[i]);
    } else {
        System.out.println("Delimiter: " + parts[i]);
    }
}
```

Classified output:

- Content: `A`
- Delimiter: `+`
- Content: `B`
- Delimiter: `-`
- Content: `C`

If a delimiter matches right at the start of the string, the first element is empty content and the first delimiter is at index 1. Therefore, the alternating rule still holds: even indices are content segments and odd indices are delimiters, provided the result is produced under the API's positive-width match rule.

Do not assume the array always has an odd number of elements. If the string ends with a delimiter and `limit = -1` is used, the trailing empty element is also kept, so the element count can vary depending on input data.

## 7. Using Pattern when splitting many strings with the same regex

If the same regular expression must be applied to multiple strings, you can compile the regex once into a `Pattern` and then call `Pattern.splitWithDelimiters`:

```java
import java.util.regex.Pattern;

class Main {
    private static final Pattern SEPARATOR =
            Pattern.compile("([,;])");

    static String[] tokenize(String input) {
        return SEPARATOR.splitWithDelimiters(input, -1);
    }
}
```

`Pattern.splitWithDelimiters(CharSequence input, int limit)` has semantics corresponding to `String.splitWithDelimiters`. This approach lets you reuse the `Pattern` object instead of recompiling the regex for each string.

In the example, capturing parentheses around `[,;]` do not turn capturing groups into separate elements in the array. The delimiter token is the entire substring matched by the pattern. If the pattern matches multiple characters, the entire match is preserved as one token.

## 8. Reconstructing the original string from the result

Because the result contains both content segments and delimiters in their exact order, you can join the elements back together to obtain the input string:

```java
String input = "alpha::beta:::gamma";

String[] parts = input.splitWithDelimiters(":+", -1);
String reconstructed = String.join("", parts);

System.out.println(reconstructed.equals(input)); // true
```

Reconstruction succeeds accurately when using a negative `limit` to preserve trailing empty content. With `limit = 0`, trailing empty strings are discarded, so if the original string ended with a delimiter, joining the result may no longer reconstruct the exact original string.

Reconstructability is useful for simple text analyzers, formatters, or tools that need to modify certain tokens while keeping the original delimiters intact. If you modify content tokens, simply keep the remaining delimiter tokens unchanged and join them in order.

## 9. Limitations when using regex to parse text

`splitWithDelimiters` is a regex-based splitting tool, not a general-purpose parser for every format.

For example, splitting CSV by a simple comma can fail when a data field contains a comma inside quotation marks:

```text
id,name,description
1,Alice,"Engineer, Platform"
```

A regex splitting on commas will treat the comma inside `"Engineer, Platform"` as a delimiter, even though in CSV it belongs to the field content. For CSV, JSON, programming languages, or formats with escaping/nesting, use a parser that understands the full grammar of the format.

Additionally:

- A delimiter regex can match multiple characters or be zero-width; understand the exact pattern before processing the result.
- An invalid regex throws `PatternSyntaxException`.
- `splitWithDelimiters` does not normalize Unicode, strip accents, or segment text into grapheme clusters.
- If the delimiter comes from user data, use `Pattern.quote` when literal matching is intended.
- For large inputs or complex regexes, consider regex compilation cost and the number of tokens generated.

## 10. Common mistakes

| Issue | Cause | Solution |
|---|---|---|
| Calling `split` while expecting delimiters in the result | `split` strips delimiters from the array | Use `splitWithDelimiters` |
| Using a literal delimiter as a regex without escaping | Characters have special meaning in regex | Escape the characters or use `Pattern.quote` |
| Assuming `limit` is the maximum number of elements | With `splitWithDelimiters`, delimiters are also elements | Remember the maximum limit is `2 * limit - 1` when `limit` is positive |
| Losing a trailing empty field | Using `limit = 0` | Use `limit = -1` if trailing empty strings must be kept |
| Ignoring empty strings between two delimiters | Not checking empty tokens | Keep and process them according to data rules |
| Treating capturing groups as separate tokens | The API keeps the entire delimiter match | Use a parser or process separately if individual groups are needed |
| Using simple regex to parse CSV/JSON | Format has quotes, escapes, or nested structures | Use a dedicated parser |

## 11. Usage guidelines in Java 21

When you need to keep delimiters while splitting strings, you can apply the following principles:

1. Use `splitWithDelimiters(regex, limit)` when delimiters need to appear in the resulting array.
2. Write the regex so that the entire match equals the exact delimiter the application wants to keep.
3. Use `limit = -1` if trailing empty tokens must be preserved.
4. Use `limit = 0` when you want maximum splitting while discarding trailing empty strings.
5. Use `Pattern.quote` when the delimiter is literal data rather than a regex.
6. Handle empty strings between delimiters and leading delimiters intentionally.
7. Choose a dedicated parser if the format has complex quoting, escaping, or nesting rules.
8. Use `Pattern.splitWithDelimiters` when the same regex needs to be reused across multiple strings.

`String.splitWithDelimiters` is an official API starting in Java 21. It extends regex-based string splitting by preserving delimiters as separate tokens, making structured text processing easier when ordering and separator symbols must be retained. Understanding the `limit` rules, empty strings, and how the regex matches will help avoid data loss or misclassified tokens.

## References

- [Oracle Java SE 21 API — String.splitWithDelimiters](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html#splitWithDelimiters(java.lang.String,int))
- [Oracle Java SE 21 API — Pattern.splitWithDelimiters](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/regex/Pattern.html#splitWithDelimiters(java.lang.CharSequence,int))
