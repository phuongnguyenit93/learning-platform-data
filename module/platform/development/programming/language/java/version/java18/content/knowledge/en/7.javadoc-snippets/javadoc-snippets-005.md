# Comment-Closing Sequence and Unicode Escape Limitations in Snippet Comments

## 1. Context and Objectives

JEP 413 added the `{@snippet ...}` tag to Javadoc in **JDK 18** to display code examples in API documentation. This feature continues to be supported on modern JDKs. When writing a snippet directly inside a traditional `/** ... */` documentation comment, its body is constrained by Java comment syntax and source translation rules.

This lesson focuses on two limitations:

- The character sequence `*/` terminates a traditional comment, even when it appears inside a string literal, regular expression, or example code comment.
- Unicode escapes like `\u002a` are translated during source processing before Java identifies comments. Thus, an escape sequence can turn into the comment-closing character itself before Javadoc reads the content.

After this lesson, you will be able to:

- Explain why `*/` cannot be placed directly inside an inline snippet within a `/** ... */` comment.
- Recognize how Unicode escapes can produce `*` and `/` characters.
- Distinguish Unicode escapes from string literal escape sequences.
- Choose an external snippet or an appropriate documentation comment form when presenting special characters.
- Validate documentation with Javadoc and verify example source code separately.

The main scope is **traditional documentation comments**. Some modern JDKs also support dedicated escape sequences in documentation prose; those have specific applicability rules and do not lift the restriction on literal content inside inline snippets.

## 2. Why Does `*/` Close the Comment Before Javadoc Processes the Snippet?

Traditional documentation comments start with `/**` and end with `*/`. This is a Java comment syntax rule. Javadoc can only parse documentation content after the source file has been lexed into comments.

Valid example:

~~~java
/**
 * API documentation.
 *
 * {@snippet :
 * String message = "ready";
 * System.out.println(message);
 * }
 */
public class StatusPrinter {
}
~~~

However, if the content needs to illustrate the comment-closing sequence itself:

~~~java
/**
 * {@snippet :
 * String terminator = "*/";
 * }
 */
public class CommentExample {
}
~~~

then `*/` inside the string literal still terminates the outer comment. The Java compiler and Javadoc do not wait until string literal parsing to decide where the comment ends. As a result, the rest of the example falls outside the documentation comment, and the source file may fail to compile with syntax errors.

**Rule to remember:** in a traditional documentation comment, you cannot include the `*/` character pair inside inline snippet content. This applies everywhere:

| Occurrence Location | Intended Example | Why Invalid in an Inline Comment |
| --- | --- | --- |
| String literal | `"*/"` | The character pair still terminates the comment. |
| Regex or glob | `".*/reports"` | The string still contains the comment-closing pair. |
| Line comment in snippet | `// sample */` | A line comment does not stop the outer comment from closing. |
| Block comment in snippet | `/* ... */` | Closing the inner block comment also closes the outer doc comment. |
| Adjacent content | `*` followed immediately by `/` | The lexer recognizes the pair after source translation. |

This restriction comes from the **enclosing comment**, not specifically the snippet processor. Switching `{@snippet ...}` to `{@code ...}` or putting that pair inside another inline tag still does not allow a traditional comment to contain `*/`.

## 3. Unicode Escapes Are Processed Before Comment Recognition

A Unicode escape in Java consists of a backslash, the letter `u`, and four hexadecimal digits, such as `\u002a`. Each escape represents a UTF-16 code unit. During source translation, Java recognizes and translates Unicode escapes **before classifying characters into comments, literals, and tokens**.

This is why text that looks like ordinary characters can still produce a comment-closing sequence.

### 3.1. From Escapes to a Comment Terminator

Two important Unicode values:

| Escape | Translated Character | Meaning |
| --- | --- | --- |
| `\u002a` | `*` | Asterisk character |
| `\u002f` | `/` | Forward slash character |

If source code contains `\u002a\u002f` consecutively, after Unicode translation the resulting character pair is `*/`.

Intentionally broken example:

~~~java
/**
 * {@snippet :
 * String terminator = "\u002a\u002f";
 * }
 */
public class UnicodeCommentExample {
}
~~~

The line looks as if it only contains digits and `\u` sequences. Yet Java translates the source before recognizing comments. After translation, the relevant part is equivalent to:

~~~java
/**
 * {@snippet :
 * String terminator = "*/";
 * }
 */
~~~

The newly formed character pair terminates the documentation comment, truncating the snippet right at that spot.

### 3.2. Unicode Escapes Are Not String Literal Escapes

There are two distinct mechanisms:

| Mechanism | Processing Stage | Example |
| --- | --- | --- |
| Java source Unicode escape | Before recognizing tokens, comments, and literals | `\u0041` is translated to the character `A`. |
| String literal escape sequence | When parsing literal contents under Java syntax | `\n` represents a newline character in the string value. |

Because Unicode escapes are translated earlier, placing `\u002a\u002f` inside double quotes does not protect it from becoming `*/`. Double quotes only matter when Java parses string literals at a later stage.

Similarly, do not assume a second backslash will always disable a Unicode escape. The JLS defines **when a backslash is eligible to introduce a Unicode escape**, based on preceding backslashes and character origin. These rules are subtler than string escaping; arbitrarily adding another backslash is not a general-purpose workaround.

### 3.3. You Cannot Ask an Inline Snippet to Preserve `\uNNNN` Verbatim

Suppose the documentation goal is to show learners the exact character sequence `\u0041`, rather than the character `A`. If written directly in Java source, the Unicode escape may be translated before Javadoc extracts the comment text. Hence, the processed content may no longer match the literal characters the author typed.

This affects more than `\u002a\u002f`. Any valid Unicode escape in a source comment can be translated to its corresponding character before Javadoc reads the comment.

When the goal is to **present Unicode escape notation verbatim**, use an external snippet file containing the text to display and inspect the Javadoc output. If that external file is also compiled as Java source, it remains subject to JLS Unicode escape rules; do not confuse separating into a file with disabling Java source translation rules.

## 4. Scope of Escape Sequences in Modern Javadoc

Some modern Standard Doclet versions provide dedicated escape sequences to represent special characters in **ordinary prose** of traditional documentation comments. For example, the JDK 26 specification supports `*@/` to represent a forward slash in contexts where closing the comment must be avoided; `*@/` can thus be used to represent `*/` in documentation prose.

Prose example:

~~~java
/**
 * In the description, the comment terminator is written as *@/.
 */
public class CommentTerminology {
}
~~~

However, distinguish two contexts:

- **Ordinary documentation prose:** Standard Doclet escape sequences apply according to their rules and supported JDK versions.
- **Inline tags containing literal text:** the current specification explicitly states that documentation comment escape sequences are not used inside inline tags such as `code`, `literal`, and `snippet`.

Therefore, `*@/` is not a way to insert `*/` into a `{@snippet ...}` body. Always check the target JDK version when using this escape sequence; do not assume all JDKs support it identically.

Furthermore, Javadoc escape sequences and Java source Unicode escapes operate at **two different processing layers**. Javadoc escapes do not stop Java from translating Unicode escapes beforehand.

## 5. External Snippets Solve the Enclosing Comment Limitation

When you need to show string literals, regexes, or block comments containing `*/`, the proper approach is to put the code in a separate file and reference it as an external snippet. The external file's contents do not sit inside the `/** ... */` comment holding the tag.

Example directory layout:

~~~text
src/main/java/
└── example/
    ├── PatternExamples.java
    └── snippet-files/
        ├── PatternSnippet.java
        └── UnicodeEscapeText.txt
~~~

File `src/main/java/example/snippet-files/PatternSnippet.java`:

~~~java
package example;

import java.util.regex.Pattern;

public final class PatternSnippet {
    private PatternSnippet() {
    }

    public static void main(String[] args) {
        // @start region=pattern
        /* This is a block comment inside a separate Java file. */
        String regex = "a.*/reports";
        boolean matched = Pattern.compile(regex)
                .matcher("abc/reports")
                .matches();
        if (!matched) {
            throw new AssertionError(regex);
        }
        // @end region=pattern
    }
}
~~~

File `src/main/java/example/snippet-files/UnicodeEscapeText.txt` holds text to be displayed verbatim:

~~~text
Unicode escape written in documentation: \u002a\u002f
The corresponding characters after translation are an asterisk followed by a forward slash.
~~~

In the Javadoc of class `PatternExamples`, reference each file:

~~~java
/**
 * Regex pattern containing a comment-closing sequence:
 *
 * {@snippet file="PatternSnippet.java" region=pattern}
 *
 * Writing a Unicode escape as plain text:
 *
 * {@snippet file="UnicodeEscapeText.txt"}
 */
public class PatternExamples {
}
~~~

The external Java file allows block comments and strings containing `*/` because it is outside the enclosing comment. The separate text file is ideal for showing Unicode escape notation verbatim without treating it as Java code to compile.

External snippet files can be placed in the `snippet-files` folder of the package containing the tag, or in additional paths configured via the Javadoc `--snippet-path` option. A single file can define multiple `@start region=...` and `@end region=...` regions for reuse across locations.

**Testing note:** Javadoc extracts content and builds documentation; it does not verify that Java code in an external snippet runs properly. If the external Java file serves as an executable example, compile and run it separately. If a text file is only for display, do not include it in Java compilation.

## 6. When to Use Traditional Comments, Markdown Documentation Comments, and External Snippets

On modern JDKs, the Standard Doclet supports both traditional `/** ... */` documentation comments and Markdown documentation comments using `///` lines. The two forms frame comments differently.

| Need | Suitable Choice | Limitation to Remember |
| --- | --- | --- |
| Ordinary API docs, short examples | Traditional comment and inline snippet | Cannot contain `*/` in comment content; Unicode escapes are translated beforehand. |
| Examples with block comments or strings containing `*/` | External snippet | Code is separated from the enclosing comment; still test separately if compiling a Java file. |
| Documentation written in Markdown in source | Markdown documentation comment `///` on supported JDKs | No `*/` closing marker; Java source Unicode escapes are still processed beforehand. |
| Displaying `\uNNNN` text verbatim | External snippet from a text file | Prevents the text to display from being parsed as a Java source Unicode escape. |

Markdown documentation comments use `///` at the start of each line, so they do not wrap content in `/** ... */`. This is a modern documentation comment form useful when docs need examples with block comments or `*/` strings. However, Unicode escapes still belong to Java source translation; switching to `///` does not make escape sequences immutable text.

Example of a Markdown documentation comment:

~~~java
/// Example of a string with a comment-closing marker:
///
///     String marker = "*/";
///
/// Documentation written using a Markdown documentation comment.
public class MarkdownCommentExample {
}
~~~

In this example, `*/` appears on a `///` line and therefore does not terminate a traditional block comment. Markdown documentation comments work only on JDKs that support that syntax; if your project needs compatibility with JDK 18, use external snippets for examples containing special characters.

## 7. Pre-Publishing Checklist

When an example involves special sequences or Unicode escapes, check in order:

1. **Identify the documentation comment style:** does the source use `/** ... */` or `///`?
2. **Search for `*/` across all content:** check string literals, regexes, line comments, block comments, and sample data; do not check only Java statements.
3. **Search for Unicode escapes:** inspect `\uNNNN` patterns in source comments, especially escapes producing `*`, `/`, or line terminators.
4. **Check JLS eligible backslash rules:** do not rely on doubling backslashes without verifying the post-translation result.
5. **Move suitable content to external snippets:** use separate Java files for runnable code and separate text files for strings shown verbatim.
6. **Generate documentation:** run Javadoc on the target JDK to detect prematurely closed comments, broken tags, or invalid snippet paths.
7. **Test behavior:** compile and run the Java example, or put it into unit tests if the output is meaningful to the API contract.
8. **Inspect generated HTML:** verify strings, slashes, Unicode characters, and snippet regions render as expected.

### Common Errors

| Symptom | Cause | Fix |
| --- | --- | --- |
| Javadoc or compiler reports an error right after a string literal. | String contains `*/` and closes the outer comment. | Move the example to an external snippet. |
| Snippet line is truncated when using `\u002a\u002f`. | Unicode escape was translated to `*/` before comment recognition. | Use an external text snippet to show the escape verbatim. |
| Increasing the number of backslashes still gives unexpected results. | JLS eligible backslash rules differ from string escaping. | Verify translated source rather than guessing. |
| Using `*@/` in a snippet does not render as intended. | Doc comment escape sequences do not apply inside inline tags containing literal text. | Use that escape only in supported prose; use external snippets for code. |
| External snippet renders properly, but program does not compile. | Javadoc only extracts content; it does not run examples. | Compile and run the Java file separately. |
| Switching to `///` still alters Unicode escape strings. | Unicode escapes are translated before Java classifies comments. | Use an external text file when preserving literal notation. |

## 8. Hands-On Practice

### Exercise 1: Identify Where the Comment Ends

Given the code:

~~~java
/**
 * {@snippet :
 * String glob = "reports/*.csv";
 * String regex = "a.*/b";
 * }
 */
public class PatternDoc {
}
~~~

Identify which line contains consecutive `*/`. Explain why double quotes do not protect that pair from terminating the comment. Rewrite it using an external snippet.

### Exercise 2: Trace Unicode Translation

Given the source:

~~~java
/**
 * {@snippet :
 * String end = "\u002a\u002f";
 * }
 */
~~~

Write down the result after Unicode translation before the parser recognizes comments. Explain why Unicode escapes are not string escapes and why double quotes do not keep the comment open.

### Exercise 3: Choose How to Store Examples

You need documentation showing all three items:

- A Java block comment `/* ... */`.
- A regex containing `*/`.
- The literal text `\u002a\u002f` to explain Unicode escapes.

Decide what belongs in `PatternSnippet.java` and what belongs in `UnicodeEscapeText.txt`, and write external snippet tags referencing them. Then generate Javadoc, open the HTML, and confirm all three items appear correctly.

**Self-check:** understand traditional comment boundaries; distinguish Unicode translation from string escapes; avoid Javadoc escapes inside snippet literals; know when external files are needed; inspect Javadoc output and test executable code separately.

## 9. Key Takeaways

- **`*/` terminates traditional documentation comments**, even inside string literals, regexes, or comments within a snippet.
- **Unicode escapes are translated before comment recognition.** `\u002a\u002f` can turn into `*/` and close a comment prematurely.
- **Unicode escapes and string escape sequences are two separate mechanisms.** JLS eligible backslash rules mean doubling backslashes is not a general workaround.
- **Javadoc escape sequences have their own scope.** `*@/` in modern comment prose is not a way to embed `*/` inside `{@snippet}` literal content.
- **External snippets separate examples from the enclosing comment.** Use Java files for runnable code and text files for content that must be kept verbatim; test separately as appropriate.

## Official References

- [OpenJDK – JEP 413: Code Snippets in Java API Documentation](https://openjdk.org/jeps/413).
- [Oracle – JDK 26 Snippets Guide](https://docs.oracle.com/en/java/javase/26/javadoc/snippets.html).
- [Oracle – JDK 26 Documentation Comment Specification, Inline Snippets and Escape Sequences](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/doc-comment-spec.html).
- [Oracle – Java Language Specification, JDK 26, sections 3.2–3.3 Lexical Translations and Unicode Escapes](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-3.html).
