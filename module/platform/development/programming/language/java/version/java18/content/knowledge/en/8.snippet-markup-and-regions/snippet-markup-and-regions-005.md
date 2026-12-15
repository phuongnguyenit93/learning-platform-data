# Verifying Regexes When a Variable Name Is Part of Another Identifier

## Lesson Objectives

When using `@highlight` in `{@snippet}`, you often want to highlight a specific variable name. However, if that name also appears inside a longer identifier, simple string matching can erroneously highlight multiple places.

For example, suppose the goal is to highlight the variable `id` on the line:

~~~java
int id = 1, userId = 2, idValue = 3, id2 = 4;
~~~

If you use `substring="id"`, the tool also finds `id` inside `userId`, `idValue`, and `id2`. To narrow matches, you can use a regex with word boundaries or lookarounds. When exact adherence to Java identifier character rules is needed, you can use the `\p{javaJavaIdentifierPart}` character property.

This lesson belongs to the **Markup and Regions** chapter of module `JAVA_VERSION_JAVA18`. After studying it, you will be able to:

- Identify false positives when a variable name lies inside another identifier.
- Use `\b` to separate a string bordered by word and non-word characters in common cases.
- Understand why `\b` does not always coincide with Java identifier boundaries.
- Write regexes based on `Character.isJavaIdentifierPart` to check characters immediately before and after the target name.
- Build a test matrix containing both cases that must match and cases that must not match.
- Know the limitation of regex: it matches text in a snippet rather than parsing syntax to recognize Java tokens.

## 1. The Problem: A Short Name Can Appear Inside a Longer Name

Suppose a code fragment contains these variables:

~~~java
int id = 1;
int userId = 2;
int idValue = 3;
int id2 = 4;
~~~

The target name is `id`. If you write:

~~~java
int id = 1; // @highlight substring="id"
~~~

only that line is processed; however, when applied to a line containing multiple names, `substring` finds every occurrence of the string `id` in the selected scope. It does not know which is a standalone variable name and which is part of a longer name.

For example:

~~~java
int id = 1, userId = 2, idValue = 3, id2 = 4; // @highlight substring="id"
~~~

Every location containing `id` is found:

- `id` is the target variable name.
- `userId` contains `id` at the end.
- `idValue` contains `id` at the start.
- `id2` contains `id` at the start.

This is not a bug in `substring`. It is doing its exact job of finding a **literal character string**. When the requirement adds the condition "must not be part of a longer identifier", we need a regex pattern that inspects surrounding characters.

## 2. First Step: Using Word Boundaries `\b`

In Java regex, `\b` is a *word boundary*: a position between a word character (`\w`) and a non-word character (`\W`), or at the start/end of input when a word character is on the other side.

For ordinary ASCII names, you can write:

~~~java
int id = 1, userId = 2, idValue = 3, id2 = 4; // @highlight regex='\bid\b'
~~~

The pattern `\bid\b` has three parts:

- The first `\b` requires a word boundary immediately before `id`.
- `id` matches the two literal characters.
- The final `\b` requires a word boundary immediately after `id`.

On the example line, standalone `id` is selected. `userId`, `idValue`, and `id2` do not match because at least one side of `id` adjoins a word character.

This is concise and helpful when examples use only standard ASCII names. However, **a regex word boundary is not synonymous with a Java language identifier boundary**.

### 2.1. `\b` Is Based on `\w`, Not on the Java Parser

According to the `java.util.regex.Pattern` API:

- `\w` is a word character.
- `\W` is a character not in `\w`.
- `\b` marks the transition position between those two groups.

By default, `\w` is defined as `[a-zA-Z_0-9]`; when `UNICODE_CHARACTER_CLASS` is enabled, the word character set expands according to Unicode rules. `@highlight regex` uses Java regex syntax, so you need to understand the exact character classes your pattern relies on.

Meanwhile, Java identifiers follow their own rules. The `$` character can appear in identifiers under the language specification, though it is discouraged for ordinary hand-written names. Yet `$` does not belong to the default `\w` class.

Consequently, the regex:

~~~java
int $id = 1, id$ = 2; // @highlight regex='\bid\b'
~~~

can mistakenly highlight `id` inside `$id` and `id$`: `$` is treated as non-word, creating a `\b` boundary adjacent to it. Both names remain valid identifier shapes under Java character rules, even though `$` is typically reserved for generated code or special cases.

### 2.2. `\b` Can Also Differ from Unicode Identifiers

Java permits letters and digits in identifiers from a broad Unicode set. By contrast, `\w` depends on regex rules and whether Unicode flags are enabled.

For instance, if a Unicode character adjacent to `id` is treated by regex as non-word, `\bid\b` can detect a boundary there even though in Java that character is allowed within the same identifier. Therefore, do not treat `\b` as a guarantee that a string is separated according to Java's lexical grammar across all Unicode cases.

Another key point: `\b` checks only text boundaries. It cannot tell whether `id` lies inside a variable name, a string literal, or a comment. For example, `"id"` has word boundaries at both double quotes; the regex can still select `id` inside the string.

## 3. Common Identifier Boundaries for ASCII Names

If an example uses only Latin letters, digits, underscores, and dollar signs, you can describe the set of adjacent characters using an explicit character class:

~~~java
int id = 1, userId = 2, idValue = 3, id2 = 4, _id = 5, id_ = 6, $id = 7, id$ = 8; // @highlight regex='(?<![A-Za-z0-9_$])id(?![A-Za-z0-9_$])'
~~~

The pattern:

~~~regex
(?<![A-Za-z0-9_$])id(?![A-Za-z0-9_$])
~~~

reads as follows:

- `(?<![A-Za-z0-9_$])`: negative lookbehind, requiring the character immediately before `id` **not to belong** to ASCII letters, digits, `_`, or `$`.
- `id`: the target text to select.
- `(?![A-Za-z0-9_$])`: negative lookahead, requiring the character immediately after `id` **not to belong** to that set.

Result:

- Standalone `id` is selected.
- `userId` is skipped because `r` precedes `id`.
- `idValue` is skipped because `V` follows `id`.
- `id2` is skipped because a digit follows `id`.
- `_id` is skipped because `_` precedes `id`.
- `id_` is skipped because `_` follows `id`.
- `$id` and `id$` are skipped because `$` is included in the character class.

This precisely defines which characters count as part of a name in ASCII examples. However, it **does not fully cover all Unicode Java identifiers**. If documentation includes names with non-ASCII letters, combining marks, or other valid characters, use the Java character property instead of listing a narrow set manually.

## 4. Closer to Java Identifiers: `\p{javaJavaIdentifierPart}`

The `Character` API provides `isJavaIdentifierStart` and `isJavaIdentifierPart` to determine whether a character can begin or continue a Java identifier. `java.util.regex.Pattern` also supports the corresponding character properties, including `\p{javaJavaIdentifierPart}`.

To verify that a target string is not attached to identifier characters on either side, you can write:

~~~java
int id = 1, userId = 2, idValue = 3, id2 = 4, _id = 5, id_ = 6, $id = 7, id$ = 8; // @highlight regex='(?<!\p{javaJavaIdentifierPart})id(?!\p{javaJavaIdentifierPart})'
~~~

General pattern:

~~~regex
(?<!\p{javaJavaIdentifierPart})TARGET(?!\p{javaJavaIdentifierPart})
~~~

Where `TARGET` is the name to find. The two neighbor checks mean:

1. Immediately before the target, there is no character allowed as part of a Java identifier.
2. Immediately after the target, there is no character allowed as part of a Java identifier.

For `id`, the pattern excludes matches inside `userId`, `idValue`, `id2`, `_id`, `id_`, `$id`, and `id$`. It also handles Unicode identifier characters recognized by `Character.isJavaIdentifierPart`, including letters, digits, currency symbols, connecting punctuation, combining marks, and ignorable characters per Java rules.

### 4.1. Distinguishing Start Characters from Continuation Characters

Java defines two distinct checks:

| API | Meaning |
| --- | --- |
| `Character.isJavaIdentifierStart(int)` | A character that can appear at the start of a Java identifier. |
| `Character.isJavaIdentifierPart(int)` | A character that can appear in subsequent positions of a Java identifier. |

When checking boundaries around an already-known target name, what matters is whether an adjacent character can **continue** (or precede) the identifier. Thus `javaJavaIdentifierPart` fits both lookbehind and lookahead.

If you need to validate whether an entire string has identifier shape, the rule differs: the first character uses `javaJavaIdentifierStart` and the rest use `javaJavaIdentifierPart`. The basic identifier shape pattern is:

~~~regex
\p{javaJavaIdentifierStart}\p{javaJavaIdentifierPart}*
~~~

This pattern describes only character shape; it does not exclude keywords, boolean literals, or `null`. Validating a complete legal identifier still depends on Java's lexical rules.

### 4.2. Choosing Among the Three Patterns

| Pattern | Suitable When | Limitation |
| --- | --- | --- |
| `substring="id"` | You want every literal `id` regardless of position. | Matches inside longer identifiers too. |
| `regex='\bid\b'` | Ordinary ASCII names without special characters that alter boundaries. | `\b` is based on `\w`, not full Java identifier rules. |
| `regex='(?<!\p{javaJavaIdentifierPart})id(?!\p{javaJavaIdentifierPart})'` | Boundaries should follow Java's allowed identifier character set. | Still text search; does not distinguish tokens from string literals/comments. |

## 5. Verifying with a Test Matrix

Do not rely on just one example that happens to produce the expected output. List both cases that must match and cases that must not match. For target `id`, the following matrix can be used to verify:

| Text Appearing in Code | `substring="id"` | `\bid\b` | Java Identifier Boundary |
| --- | --- | --- | --- |
| `id` | Yes | Yes | Yes |
| `userId` | Yes | No | No |
| `idValue` | Yes | No | No |
| `id2` | Yes | No | No |
| `_id` | Yes | No | No |
| `id_` | Yes | No | No |
| `$id` | Yes | **May falsely match** | No |
| `id$` | Yes | **May falsely match** | No |
| `αid` | Yes | Depends on `\w`/Unicode flag | No |
| `idβ` | Yes | Depends on `\w`/Unicode flag | No |

In the table, "Java identifier boundary" refers to the pattern using `\p{javaJavaIdentifierPart}` on both sides. "Yes" means `id` is selected; "No" means it is excluded because it adjoins a longer identifier.

### 5.1. Single-Line Verification Example

Create a snippet covering all cases:

~~~java
/**
 * Highlight only the standalone id variable name:
 * {@snippet :
 *     int id = 1, userId = 2, idValue = 3, id2 = 4, _id = 5, id_ = 6, $id = 7, id$ = 8; // @highlight regex='(?<!\p{javaJavaIdentifierPart})id(?!\p{javaJavaIdentifierPart})'
 * }
 */
public class IdentifierBoundaryDoc {
}
~~~

In the HTML code block, only the standalone `id` should be marked. Other occurrences of `id` inside longer names must not be selected.

To compare with `\b`, replace the markup comment with:

~~~java
int id = 1, userId = 2, idValue = 3, id2 = 4, $id = 5, id$ = 6; // @highlight regex='\bid\b'
~~~

Check whether `id` inside `$id` and `id$` gets highlighted by mistake. This example shows why a short pattern can work on typical names yet fail to be strict enough for all Java-allowed characters.

### 5.2. Example with Unicode Identifiers

Java allows identifiers to use letters from many Unicode scripts. You can test names like `αid` and `idβ`, where `α` and `β` are Greek letters:

~~~java
int id = 1, αid = 2, idβ = 3; // @highlight regex='(?<!\p{javaJavaIdentifierPart})id(?!\p{javaJavaIdentifierPart})'
~~~

The pattern based on `javaJavaIdentifierPart` properly inspects adjacent character categories according to the Java API. This helps when documentation describes code with Unicode identifiers, though ASCII variable names remain easier to read and maintain in tutorial examples.

## 6. Crucial Limitation: Regex Is Not a Java Lexer

Even a boundary pattern based on `javaJavaIdentifierPart` still matches only text. It does not determine whether the matched span is an **identifier token** in Java syntax.

For example:

~~~java
String message = "id"; // @highlight regex='(?<!\p{javaJavaIdentifierPart})id(?!\p{javaJavaIdentifierPart})'
~~~

Double quotes are not Java identifier parts, so the text `id` inside the literal still satisfies the boundaries and can be marked. Likewise, text inside a comment can match if both sides satisfy the regex.

Therefore, distinguish between:

- **Identifier character boundaries:** checking whether characters immediately before and after a string can belong to the same identifier.
- **Java token recognition:** determining that a span is an identifier token under lexical rules, while separating it from string literals, comments, keywords, and other tokens.

`@highlight regex` operates on the text layer of the snippet. If your goal is to select an identifier token while strictly avoiding string literals and comments, a simple regex cannot guarantee that in arbitrary code. Structure the example so the target name appears unambiguously, or use a Java parser when token-level source processing is required.

## 7. Systematic Regex Verification Workflow

When writing a markup regex for a variable name, proceed step by step:

1. **Identify the target string.** For example, select `id`, not every string containing those two characters.
2. **List false positives.** Include names starting with the target, ending with the target, containing digits, underscores, dollar signs, and Unicode characters.
3. **Choose the boundary rule.** Use `\b` for ordinary words; use `javaJavaIdentifierPart` when you want to follow Java's identifier character set closely.
4. **Check both sides.** Negative lookbehind blocks identifier characters on the left; negative lookahead blocks identifier characters on the right.
5. **Check non-identifier contexts.** Test string literals and comments to observe that regex can still match text there.
6. **Generate Javadoc.** Open the generated HTML and inspect the exact highlighted spans.
7. **Adjust the example if needed.** If syntactic token separation is mandatory, use a cleaner example or a syntax-aware tool instead of growing the regex into something unmaintainable.

For example, for target `id`:

~~~text
Target: id

Must match:
  id

Must NOT match:
  userId
  idValue
  id2
  _id
  id_
  $id
  id$
  αid
  idβ
~~~

This test list confirms that the pattern not only works on favorable cases but also handles misleading names.

## 8. Common Mistakes

| Mistake | Why It Is Wrong | Resolution |
| --- | --- | --- |
| Using `substring="id"` to find only variable `id`. | `id` can appear inside `userId`, `idValue`, or `id2`. | Switch to `regex` with boundary checks on both sides. |
| Using `id\b` without a left boundary. | Can match the end of `userId`. | Add a left boundary, e.g. `\bid\b` for ordinary ASCII cases. |
| Assuming `\b` equals a Java identifier boundary. | `\b` is based on `\w`; that set differs from `Character.isJavaIdentifierPart`. | Use `\p{javaJavaIdentifierPart}` in lookbehind and lookahead when tracking Java rules closely. |
| Forgetting `$` in an ASCII pattern. | `$` can appear in Java identifiers yet is outside default `\w`. | Include `$` in the ASCII character class or use the Java identifier property. |
| Checking only one side. | The target name may be attached on either the left or the right. | Use both negative lookbehind and negative lookahead. |
| Assuming regex skips string literals and comments. | `@highlight regex` searches text, not tokens. | Check context or use a parser if true token identification is required. |
| Using an ASCII character class for Unicode identifiers. | Non-ASCII letters, combining marks, and valid characters are missing from manual lists. | Use `\p{javaJavaIdentifierPart}` for Java character boundaries. |
| Concluding a regex is right after seeing it match one example. | Long names, numeric suffixes, and special characters have not been tested. | Build a test matrix with both positive and negative cases. |

## 9. Self-Check Exercises

### Exercise 1 — Why Does `substring` Over-Match?

~~~java
int key = 1, cacheKey = 2, keyName = 3; // @highlight substring="key"
~~~

**Answer:** The string `key` appears in all three names. `substring` has no awareness of identifier boundaries, so it also matches `cacheKey` and `keyName`.

### Exercise 2 — Are Word Boundaries Enough?

~~~java
int key = 1, $key = 2, key$ = 3; // @highlight regex='\bkey\b'
~~~

**Answer:** `\b` relies on `\w` and `\W`. Because `$` is not in default `\w`, it can create boundaries next to `key` in `$key` and `key$`. Use `\p{javaJavaIdentifierPart}` to test against Java's identifier character set.

### Exercise 3 — Write a Regex Tracking Java Identifiers

Select only `key` among `key`, `cacheKey`, `keyValue`, `key2`, and `$key`.

**Answer:**

~~~java
int key = 1, cacheKey = 2, keyValue = 3, key2 = 4, $key = 5; // @highlight regex='(?<!\p{javaJavaIdentifierPart})key(?!\p{javaJavaIdentifierPart})'
~~~

The pattern checks Java identifier-part characters immediately before and after `key`. Only the standalone name is selected.

### Exercise 4 — Why Can a String Literal Still Match?

~~~java
String value = "key"; // @highlight regex='(?<!\p{javaJavaIdentifierPart})key(?!\p{javaJavaIdentifierPart})'
~~~

**Answer:** Double quotes are not Java identifier parts, so the text `key` inside the literal satisfies the boundary checks. Regex does not parse whether text sits inside a literal or an identifier token.

## Summary

- `substring` searches literal text and can highlight unintended matches when a target name appears inside longer identifiers.
- `\b` is a regex word boundary based on `\w`/`\W`, useful for ordinary ASCII names but not identical to a Java identifier boundary in all cases.
- For ASCII identifiers, you can explicitly list `[A-Za-z0-9_$]` on both sides; for Java's character set, use `\p{javaJavaIdentifierPart}` in negative lookbehind and negative lookahead.
- Java identifiers can contain Unicode letters, combining marks, connecting punctuation, and currency symbols; do not assume only Latin letters and digits.
- Regex in `@highlight` matches text only. It does not distinguish identifiers from string literals or comments.
- Test both must-match and must-not-match cases in the HTML generated by `javadoc`.

## Official References

1. [Oracle — JavaDoc Guide, JDK 26, section Markup Comments / Highlighting / Using Regular Expressions](https://docs.oracle.com/en/java/javase/26/javadoc/javadoc-guide.pdf): using `@highlight` with `substring`, `regex`, word boundaries, and lookarounds; recommendations to inspect generated docs.
2. [Oracle — Class Pattern, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/regex/Pattern.html): definitions of `\w`, `\b`, lookbehind, lookahead, and Java regex character properties.
3. [Oracle — Java Language Specification, Java SE 27, `3.8 Identifiers`](https://docs.oracle.com/javase/specs/jls/se27/html/jls-3.html#jls-3.8): rules for start and part characters of Java identifiers, including Unicode, `$`, and `_`.
4. [Oracle — Class Character, Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Character.html): `isJavaIdentifierStart` and `isJavaIdentifierPart`.
5. [OpenJDK — JEP 413: Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): introduces `{@snippet}` in Java 18.
