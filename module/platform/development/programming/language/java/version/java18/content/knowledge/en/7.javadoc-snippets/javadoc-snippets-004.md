# Curly Brace Balancing Rules in Inline Snippet Content

## 1. Objectives and Scope

**JEP 413 – Code Snippets in Java API Documentation** adds the `{@snippet ...}` tag to Javadoc starting in **JDK 18**. This feature continues to be supported in modern JDKs and helps display code examples in API documentation. When using the inline form, snippet content resides directly inside the source file's `/** ... */` comment. Consequently, Javadoc must determine which braces belong to the code example and which brace closes the inline tag.

This lesson focuses on the rule that **curly braces `{` and `}` must be balanced and properly nested** inside inline snippet content. After this lesson, you will be able to:

- Explain how Javadoc determines the `}` that closes a `{@snippet ...}` tag.
- Recognize curly braces inside Java blocks, strings, characters, comments, and text blocks.
- Understand why braces in string literals are still counted, even though Java treats them as data characters.
- Fix examples with unbalanced braces or switch to external snippets when content must be preserved verbatim.
- Validate documentation syntax and separately verify the behavior of example code.

This is a parsing rule for **inline tags in documentation comments**, not a Java compilation rule. Javadoc does not perform Java semantic analysis to tell whether a brace is inside a string or comment; it counts braces according to inline tag syntax.

## 2. How Javadoc Finds the Closing Brace of an Inline Snippet

An inline snippet has the structure:

~~~java
/**
 * Example:
 *
 * {@snippet :
 * if (ready) {
 *     System.out.println("Ready");
 * }
 * }
 */
~~~

Two syntactic layers appear together:

1. **The Javadoc inline tag** opens with `{@snippet` and closes with its matching `}`.
2. **The Java code inside** may have its own blocks, each opening with `{` and closing with `}`.

The first `}` that Javadoc determines matches the `{` opening the inline tag terminates the snippet. Braces of inner Java blocks must balance before reaching the tag's closing brace.

The general inline tag rule requires curly braces appearing in free-form content to have **equal counts and proper nesting**. Javadoc does not perform Java lexical analysis like a compiler to ignore braces inside single quotes, double quotes, or after backslashes. Therefore, the parser still sees braces inside string literals, character literals, comments, and text blocks.

You can model the counting process as:

- Start at the `{` that opens the `{@snippet` tag.
- Each `{` encountered in the body adds one nesting level.
- Each `}` encountered closes the innermost open level.
- When a `}` matches the outermost tag opener, the inline snippet ends.

This is a syntax-explanation model, not Java code for the learner to execute. The key point is that **the parser only cares about brace characters and nesting order**, not their Java meaning.

## 3. Ordinary Java Blocks: The Simplest Case

Java constructs with blocks normally produce balanced brace pairs naturally. For example:

~~~java
/**
 * {@snippet :
 * if (quantity > 0) {
 *     System.out.println(quantity);
 * }
 * }
 */
~~~

In the example:

- `if (...) {` opens the conditional block.
- The `}` right after the print statement closes the `if` block.
- The final `}` closes the snippet tag.

With multiple nested blocks, each block must close in the reverse order it was opened:

~~~java
/**
 * {@snippet :
 * if (order != null) {
 *     for (Item item : order.items()) {
 *         if (item.isAvailable()) {
 *             process(item);
 *         }
 *     }
 * }
 * }
 */
~~~

Read the braces from inside out:

1. The `if (item.isAvailable())` block closes first.
2. Next is the `for` block.
3. Then the `if (order != null)` block.
4. Finally comes the `}` closing the snippet.

You can check this by pairing each opening brace with its corresponding closing brace. If an inner closing brace is omitted, the final `}` may be consumed to close a Java block instead of the inline tag, causing Javadoc to report an error or misparse the rest of the comment.

## 4. Braces in String Literals and Character Literals Are Still Counted

This is the most common source of confusion. The Java compiler treats content inside quotes as data. Javadoc's inline tag parser **has no special rules for quotes**. It does not know `}` is a character inside a string and does not skip it.

### 4.1. A Closing Brace Inside a String

The following example is unsafe:

~~~java
/**
 * {@snippet :
 * String closingBrace = "}";
 * System.out.println(closingBrace);
 * }
 */
~~~

In Java, `"}"` is a valid string literal. However, when parsing the inline tag, the `}` inside the string is still a closing brace. It can be treated as ending the snippet before Javadoc reaches the last line. As a result, the tag closes prematurely and the remainder is no longer part of the snippet as intended.

### 4.2. An Opening Brace Inside a String

The reverse case is also problematic:

~~~java
/**
 * {@snippet :
 * String openingBrace = "{";
 * System.out.println(openingBrace);
 * }
 */
~~~

The `{` inside the string adds an extra nesting level according to inline tag counting. The final `}` that the author intended to close the snippet may only close the `{` inside the string, leaving the outermost tag opener unclosed. Javadoc therefore fails to find the expected end of the tag.

### 4.3. Two Balanced Braces in the Same String

Example:

~~~java
/**
 * {@snippet :
 * String braces = "{}";
 * System.out.println(braces);
 * }
 */
~~~

The two brace characters in the string form a balanced pair character-wise. The parser still counts them, even though Java treats both as string data. This case satisfies character-level balance, yet makes it harder for readers to tell code braces from data braces. For examples illustrating brace-containing data, **external snippets are usually clearer and easier to maintain**.

### 4.4. Character Literals Follow the Same Rule

There is no exception for single quotes:

~~~java
/**
 * {@snippet :
 * char closing = '}';
 * }
 */
~~~

The `}` inside the character literal still participates in determining where the inline tag ends. Likewise, `'{'` adds an opening brace. Do not rely on Java escaping rules thinking Javadoc's parser will ignore these characters.

## 5. Braces in Comments, Text Blocks, and Markup Comments

The inline tag parser does not parse Java syntax. Therefore, curly braces appearing anywhere in the content must be counted.

### 5.1. Single-Line Comments

~~~java
/**
 * {@snippet :
 * // Example value: }
 * System.out.println("done");
 * }
 */
~~~

Even though the first `}` is only inside a Java comment, the inline tag parser still sees it. Single-line comments do not make braces invisible.

### 5.2. Multi-Line Comments

~~~java
/**
 * {@snippet :
 * /*
 *  * Sample data with brace {
 *  */
 * System.out.println("done");
 * }
 */
~~~

The `{` in the comment is still counted. Moreover, inline snippet content has an additional restriction: **it must not contain the character sequence `*/`** because that terminates the outer Java documentation comment. Thus, a block comment like the one above cannot be embedded verbatim in an inline snippet.

### 5.3. Text Blocks

~~~java
/**
 * {@snippet :
 * String json = """
 *     {
 *       "status": "ready"
 *     }
 *     """;
 * System.out.println(json);
 * }
 */
~~~

A text block is a form of string literal in Java, yet `{` and `}` inside it remain raw characters to the inline tag parser. In the JSON example, the two braces form a balanced pair; however, complex data structures or partial fragments may contain unbalanced braces, making inline embedding hard to manage.

### 5.4. Snippet Markup Comments

Directives such as `// @highlight`, `// @start region=...`, and `// @end region=...` are also inside the snippet content. If a comment contains curly braces, those characters are still counted when Javadoc parses the inline tag. Do not assume that because it is a markup comment, its braces will be stripped before locating the tag's closing brace.

## 6. Backslashes Cannot Escape Curly Braces

In Java string literals, backslashes can form escape sequences. For instance, `"\\}"` might be used to represent a `}` in string data. However, **the inline tag parser does not interpret Java escape sequences**. It does not treat `\\}` as an escaped closing brace.

Example not to rely on:

~~~java
/**
 * {@snippet :
 * String closingBrace = "\\}";
 * }
 */
~~~

When reading the inline tag content, Javadoc still sees the `}` character after the backslash. The backslash does not change inline tag brace-matching rules.

Unicode escapes also require caution. Unicode escapes in source code are processed during source translation before Javadoc reads comments. Thus, writing `\u007d` hoping the closing brace will go unrecognized is not a safe escape; after Unicode translation, it can become the `}` character itself.

**There is no special escape sequence allowing arbitrary unbalanced curly braces inside inline snippet content.** When you need to present such code verbatim, switch to an external snippet.

## 7. How to Handle Examples That Cannot Be Balanced

If the illustrative content has unbalanced curly braces under character counting, there are two practical options:

1. **Adjust the example if content permits:** rewrite the example to avoid the confusing character, but only when the new version remains faithful to what needs explaining.
2. **Use an external snippet:** place the code in a separate file and reference it using the `file` or `class` attribute. This is appropriate when preserving string literals, character literals, regexes, JSON, comments, or text blocks containing special characters.

Do not insert a dummy brace into an example just to satisfy the parser if doing so alters the data or meaning of the code. API documentation must accurately show the behavior users need to learn.

### External Snippet Example Preserving Curly Braces

Directory structure:

~~~text
src/main/java/
└── example/
    ├── BraceExamples.java
    └── snippet-files/
        └── BraceDataExamples.java
~~~

File `src/main/java/example/snippet-files/BraceDataExamples.java`:

~~~java
package example;

public final class BraceDataExamples {
    private BraceDataExamples() {
    }

    public static void main(String[] args) {
        // @start region=brace-data
        String closingBrace = "}";
        String openingBrace = "{";
        String json = """
                {
                  "status": "ready"
                }
                """;
        System.out.println(closingBrace);
        System.out.println(openingBrace);
        System.out.println(json);
        // @end region=brace-data
    }
}
~~~

In the Javadoc of class `BraceExamples`, reference the region to display:

~~~java
/**
 * Example data containing curly braces:
 *
 * {@snippet file="BraceDataExamples.java" region=brace-data}
 */
public class BraceExamples {
}
~~~

Because external snippets read content from a separate file, they are not bound by the brace-balancing constraint of inline tags. External files can also contain `/* ... */` block comments without closing the Javadoc comment holding the reference tag.

The example file remains normal Java source code: it can be compiled and run with JDK tools. However, **Javadoc only extracts and displays the content**; perform a separate compile/run step or unit test if you want to verify the example is correct.

## 8. How to Check Brace Pairing Before Generating Documentation

For an inline snippet, you can review it in sequence:

1. Locate the `{@snippet` tag opener and identify the line with `:`.
2. Start reading from the first newline after `:`.
3. Scan every `{` and `}` character throughout the entire content. **Do not skip** braces just because they are inside strings, comments, text blocks, or after backslashes.
4. Every `{` must pair with a subsequent `}` in proper nesting order.
5. Ensure no `}` closes the outermost tag before the end of the content meant to be displayed.
6. Ensure the final `}` is the closing brace of the inline snippet tag.
7. Also check that the content contains no `*/` sequence; this is a traditional documentation comment limit independent of brace rules.
8. Generate Javadoc to confirm the parser accepts the tag and inspect the resulting HTML to make sure the exact intended code appears.

A helpful tip is to temporarily annotate open/close pairs next to the example while reviewing. Do not leave such annotations in source code if they make the example harder to read.

### Common Errors Table

| Symptom | Cause | Fix |
| --- | --- | --- |
| Snippet ends right in the middle of a string literal. | A `}` inside the string was counted as the tag's closing brace. | Use an external snippet or rewrite illustrative data if meaning stays unchanged. |
| Javadoc reports a missing inline tag closing brace. | A `{` in a string/comment added a nesting level without a matching `}`. | Check all content, including strings and comments; switch to external if needed. |
| Snippet with nested Java blocks fails. | Missing a closing `}` for a block or wrong closing order. | Pair braces from the innermost block outward. |
| Adding `\\` before `}` still fails. | Backslash is not an escape for the inline tag parser. | Do not use Java escapes to control Javadoc syntax. |
| Code with `*/` terminates the comment unexpectedly. | That sequence ends the outer Java comment. | Move the example to an external file. |
| Documentation builds, but the example produces wrong output. | Javadoc renders snippets; it does not execute Java logic. | Compile and run the example or add a unit test. |

## 9. Hands-On Practice

### Exercise 1: Count Braces in Nested Blocks

Consider:

~~~java
{@snippet :
    if (account != null) {
        for (Order order : account.orders()) {
            if (order.isValid()) {
                submit(order);
            }
        }
    }
}
~~~

Identify which `}` closes each block and which `}` closes the snippet. Then try removing the closing brace of `for` and predict how the parser will pair the remaining braces.

### Exercise 2: String Literals with Braces

Consider three separate lines:

~~~java
String a = "}";
String b = "{";
String c = "{}";
~~~

- Which line creates a closing brace with no matching opening brace?
- Which line creates an opening brace with no matching closing brace?
- Which line has a character-balanced pair of braces?
- Why does the parser still count the braces even though they are inside string literals?

Answer: line `a` has an unmatched closing brace; line `b` has an unmatched opening brace; line `c` has a balanced pair. The parser does not analyze string literal semantics and does not ignore characters inside quotes.

### Exercise 3: Move an Example to an External Snippet

Create a file `BraceDataExamples.java` containing:

- A string containing the character `}`.
- A character literal containing the character `{`.
- A text block containing a JSON object with brace pairs.
- A comment explaining the data format.

Mark `region=brace-data`, then reference it from Javadoc with `{@snippet file="BraceDataExamples.java" region=brace-data}`. Compile the example file with `javac` and generate documentation with `javadoc` to verify the path and extracted region.

**Self-check:** no unbalanced inline content; clear understanding that braces in strings/comments are still counted; external example preserves data intact; API descriptions are not altered just to appease the parser.

## 10. Key Takeaways

- **Inline snippets require balanced and properly nested curly braces.** The first closing brace matching the tag's opening brace ends the inline snippet.
- **Javadoc does not ignore braces in strings, character literals, comments, or text blocks.** The parser does not perform Java lexical analysis on free-form inline tag content.
- **Backslashes do not escape curly braces** in inline tags; Unicode escapes may also be translated before Javadoc reads the comment.
- **The sequence `*/` cannot appear in inline content** because it closes the outer documentation comment.
- **External snippets are the right choice when preserving data or syntax that cannot be safely represented inline.** External code can be compiled/run separately for verification.

## Official References

- [OpenJDK – JEP 413: Code Snippets in Java API Documentation](https://openjdk.org/jeps/413).
- [Oracle – JDK 26 Javadoc Snippets Guide](https://docs.oracle.com/en/java/javase/26/javadoc/snippets.html).
- [Oracle – JDK 26 Documentation Comment Specification, Inline Tags and snippet sections](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/doc-comment-spec.html).
