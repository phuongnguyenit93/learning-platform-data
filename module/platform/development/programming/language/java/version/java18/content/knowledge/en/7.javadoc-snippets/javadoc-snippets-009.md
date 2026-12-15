# Quoted vs. Unquoted Attributes and Escape Limitations in Attribute Values

## 1. Objectives and Context

JEP 413 added the `{@snippet ...}` tag to Javadoc starting in **JDK 18**. On modern JDKs, snippets remain the standard way to present code examples in API documentation. A snippet tag can carry attributes such as `lang`, `id`, `file`, `class`, and `region`. Attribute values can be written unquoted or enclosed in single or double quotes depending on content.

This lesson focuses on **attribute value syntax and escape limitations**. After studying it, you will be able to:

- Distinguish simple token attribute values from quoted string values.
- Know when quotes are required because a value contains whitespace.
- Choose between single and double quotes appropriately.
- Avoid confusing quotes enclosing an attribute value with Java string literal escape sequences.
- Understand why backslashes cannot be relied upon to escape quotes inside attribute values.
- Write attributes properly for inline, external, and hybrid snippets.

Remember: attribute syntax belongs to **Javadoc**, while Java string syntax belongs to the **Java language**. The two parsers process content at different stages and with different rules.

## 2. Attribute Structure in a Snippet Tag

An attribute has the general form:

~~~text
name=value
~~~

The attribute name and value are separated by an equals sign. Multiple attributes within the same tag are separated by whitespace or newlines.

Example:

~~~java
/**
 * {@snippet lang=java id=basic :
 * System.out.println("Hello");
 * }
 */
~~~

In this example:

- `lang=java` identifies the content as Java code.
- `id=basic` assigns an identifier to the snippet.
- The colon `:` ends the attribute section and begins the inline body.
- The statements after the colon are the code content.

Each attribute can be placed on its own line for readability:

~~~java
/**
 * {@snippet
 *     lang=java
 *     id="snippet-order-validation"
 *     :
 *     if (quantity <= 0) {
 *         throw new IllegalArgumentException("quantity must be positive");
 *     }
 * }
 */
~~~

You do not need to put all attributes on one line. What matters is that the parser recognizes names, equals signs, values, and the body boundary.

## 3. Unquoted Values

For simple values containing no whitespace, quotes can be omitted:

~~~java
{@snippet lang=java id=basic :
    System.out.println("Hello");
}
~~~

Values like `java`, `properties`, or `basic` are good candidates for unquoted form. This style is concise and readable.

The unquoted form fits values that are **simple identifiers or integers** under the attribute grammar. Examples include `lang=java`, `region=basic`, and `id=basic`. A value containing hyphens, dots, slashes, or spaces is not a simple identifier; put it in quotes. Do not assume that any string without spaces can be left unquoted.

External snippet example with simple language and region attributes:

~~~java
/**
 * {@snippet
 *     file="OrderExamples.java"
 *     lang=java
 *     region=basic
 * }
 */
~~~

`file` is quoted because it is a file path/name. `lang` and `region` are simple tokens and do not require quotes.

### Not Every Value Is a Java Identifier

Snippet attribute values are not always Java variable or type names. `lang` can be `properties`, `json`, or `text`; `file` is a path; `id` is an HTML identifier; `region` is a region name. Therefore, do not mechanically apply Java variable naming rules to all attribute values.

## 4. Single-Quoted or Double-Quoted Values

When a value contains spaces or needs to be clearly represented as a string, enclose it in matching single or double quotes:

~~~java
/**
 * {@snippet
 *     file="examples/Order Examples.java"
 *     lang="java"
 *     id="snippet-order-create"
 * }
 */
~~~

Both quote styles work identically to wrap string values. Either style is fine, as long as the opening and closing quotes are of the same kind.

Example using single quotes:

~~~java
{@snippet file='examples/Order Examples.java' lang='java' id='snippet-order-create'}
~~~

Example using double quotes:

~~~java
{@snippet file="examples/Order Examples.java" lang="java" id="snippet-order-create"}
~~~

The enclosing quotes **do not become part of the value**. In the examples above, the `file` attribute's value is the path `examples/Order Examples.java`, without the quotes.

### When Are Quotes Required?

Values containing whitespace must be quoted so the parser treats them as a single value.

~~~java
// Quoted: one single file value.
{@snippet file="examples/Order Examples.java"}

/* Unquoted: path splits at whitespace,
   no longer a single attribute value. */
{@snippet file=examples/Order Examples.java}
~~~

In the invalid example, the part after the space may be parsed as another token/attribute or cause a tag error. Never use unquoted values for paths containing spaces.

## 5. Choosing Quotes to Preserve Inner Quotes

A string value can contain one kind of quote inside it if the outer quotes are the opposite kind. For example, a filename containing a single quote can be wrapped in double quotes:

~~~java
{@snippet file="examples/Order's Examples.java"}
~~~

Conversely, if the value contains double quotes, wrap it in single quotes:

~~~java
{@snippet file='examples/Order "Special" Examples.java'}
~~~

This is delimiter selection, not escaping. The inner quotes belong to the value; the outer quotes merely mark the start and end of the attribute string.

If a value must contain **both single and double quotes**, there is no general backslash-escape mechanism to put the same quote kind inside an attribute string. Rename the resource, reorganize the example, or move complex content into an external file.

Example not to rely on:

~~~java
{@snippet file="examples/Order \"Special\" Examples.java"}
~~~

Do not treat `\"` as a way to escape double quotes in attribute values. Backslashes do not act like Java string literal escape sequences in this context.

## 6. Escape Limitations in Attribute Values

### 6.1. Backslash Is Not a General Escape Character

Snippet attribute values do not use Java string escaping. Writing `\"` does not make a double quote a literal character inside a double-quoted value.

Example to avoid:

~~~java
{@snippet id="snippet-quote-\"order\"" :
    System.out.println("order");
}
~~~

The proper fix is to pick the other delimiter if only one quote kind appears inside, or change the value so it does not need quotes. If the quote belongs to **Java code in the body**, write it using Java syntax:

~~~java
/**
 * {@snippet :
 * String text = "He said \"ready\"";
 * System.out.println(text);
 * }
 */
~~~

In this example, `\"` is an escape sequence of a **Java string literal inside the code body**. It is not an escape sequence for a Javadoc attribute. The difference lies in location:

- Before the colon `:`: the parser is reading Javadoc attribute names and values.
- After the colon and newline: snippet content is extracted for display; Java escape sequences appear as source code, though Javadoc does not compile the inline code.

### 6.2. Do Not Use Java Escape Sequences to Alter Attribute Values

Forms like `\n`, `\t`, or `\u0041` are not general ways to create newlines, tabs, or Unicode characters inside snippet attribute values.

- `\n` does not turn an attribute value into a multiline string.
- `\t` is not a way to insert a tab separator for attributes.
- Unicode escapes in Java source follow separate processing rules and may be translated **before Javadoc parses the comment**.

If an attribute value needs spaces, use quotes. If you need to display complex data, put the data in an external file rather than stuffing escape sequences into attributes.

### 6.3. Unicode Escapes Still Follow Java Source Translation Rules

Snippet attributes sit inside comments in a Java file. Therefore, Java source Unicode escape rules still apply before Javadoc parses the comment content. You cannot use Unicode escape notation to guarantee a character is preserved literally inside an attribute value.

If you need to display `\uNNNN` strings verbatim, place the content in an external text file and inspect the generated HTML. If that external file is also compiled as Java code, it remains subject to JLS Unicode escape rules.

## 7. Multi-Line Attributes and the Colon

Attributes can be split across multiple lines. This is helpful when a snippet specifies a source, ID, region, and language:

~~~java
/**
 * {@snippet
 *     file="examples/Order Examples.java"
 *     lang="java"
 *     id="snippet-order-validation"
 *     region="validation"
 * }
 */
~~~

For inline or hybrid snippets, the colon separates the attribute list from the body:

~~~java
/**
 * {@snippet
 *     lang=java
 *     id="snippet-order-validation"
 *     :
 *     if (quantity <= 0) {
 *         throw new IllegalArgumentException("quantity must be positive");
 *     }
 * }
 */
~~~

For pure external snippets, there is no inline body inside the tag, so no colon is needed. For hybrid snippets, both external source attributes and the inline body after the colon are present:

~~~java
/**
 * {@snippet
 *     file="OrderExamples.java"
 *     region=validation
 *     id="snippet-order-validation"
 *     :
 *     if (quantity <= 0) {
 *         throw new IllegalArgumentException("quantity must be positive");
 *     }
 * }
 */
~~~

Do not place a colon in the attribute list as if it were a separator between two attributes. In inline forms, the colon marks the end of the declaration header and the start of the body. Body content begins on the newline after the colon.

## 8. Distinguishing Snippet Attributes from Markup Comment Attributes

A common source of confusion is seeing similar attribute syntax in both snippet tags and markup comments.

~~~java
/**
 * {@snippet id="snippet-order-create" lang="java" :
 * // @highlight substring="create"
 * String code = OrderCode.create("order", 42);
 * System.out.println(code);
 * }
 */
~~~

Two syntactic layers exist here:

| Position | Component | Role |
| --- | --- | --- |
| Before `:` | `id="snippet-order-create"` | Snippet tag attribute, identifying the block in HTML. |
| Before `:` | `lang="java"` | Snippet tag attribute, specifying language. |
| Inside body | `@highlight substring="create"` | Markup comment controlling how the code is displayed. |
| Inside body | `substring="create"` | Markup attribute value, not a snippet tag attribute. |

Quotes in `substring="create"` belong to markup comment syntax, parsed according to markup rules. Do not confuse them with the attribute list before the colon.

Similarly, `region` can appear as a snippet attribute selecting an external region, or inside markup comments `@start region=...` and `@end region=...` marking regions in a source file. Context determines its meaning.

## 9. Practical Example: External Snippet with a Space-Containing Path

Suppose a library stores an example in `Order Examples.java` under `snippet-files`. In Javadoc:

~~~java
/**
 * Order code creation example:
 *
 * {@snippet
 *     file="Order Examples.java"
 *     lang=java
 *     id="snippet-order-create"
 *     region=basic
 * }
 */
public class OrderCode {
}
~~~

In the external file `Order Examples.java`:

~~~java
package example;

public class OrderExamples {
    public static void main(String[] args) {
        // @start region=basic
        String code = OrderCode.create("order", 42);
        if (!"order:42".equals(code)) {
            throw new AssertionError(code);
        }
        // @end region=basic
    }
}
~~~

The `file` value is quoted because the filename contains a space. `lang=java` and `region=basic` are short values, so quotes are optional. `id` is quoted to hold a hyphenated ID name.

This example shows choosing quote styles per attribute. All attributes do not have to use the same style; each value can pick whatever valid syntax fits best.

Even when a filename has no spaces, keeping quotes can improve consistency:

~~~java
{@snippet file="OrderExamples.java" lang="java" id="snippet-order-create" region=basic}
~~~

This style is easy to read when multiple maintainers share documentation duties.

## 10. Workflow for Choosing and Checking Attribute Values

Before saving a snippet, check in order:

1. **Identify needed attributes:** `lang`, `id`, `file`, `class`, or `region`.
2. **Identify value kind:** simple token or string requiring quotes.
3. **Check for whitespace:** if a value has spaces, wrap it in single or double quotes.
4. **Pick the delimiter:** use whichever quote type does not appear inside the value if one inner quote is needed.
5. **Do not use backslash escapes:** avoid `\"`, `\n`, or `\t` to control the attribute parser.
6. **Check the boundary:** the colon ends attributes in inline/hybrid snippets; the body starts on the next line.
7. **Check source after Unicode translation:** if `\uNNNN` sequences appear in comments, remember Java processes them before Javadoc.
8. **Generate Javadoc:** review warnings/errors and confirm the snippet is parsed properly.
9. **Inspect HTML:** verify the ID, paths, and snippet content display as intended.

### Common Errors

| Symptom | Cause | Fix |
| --- | --- | --- |
| `file` value is split into multiple tokens. | Value contains spaces without quotes. | Wrap the entire value in single or double quotes. |
| Parser ends the attribute value too early. | Outer quote matches an inner quote character. | Pick the opposite quote type as the delimiter. |
| `\"` fails to escape an attribute quote. | Attribute values do not support Java string escape sequences. | Switch delimiters or restructure the value. |
| Using `\n` for a newline in an attribute value. | Backslash does not create a newline escape here. | Split attributes across lines or use an external file. |
| Attributes are read as body content. | Colon placed too early or in the wrong spot. | Place all attributes before `:`. |
| Confusing markup `substring` with snippet attributes. | Both syntactic layers use `name=value` form. | Check whether it is before or after `:`. |
| Unicode escape alters comment content. | Java translates Unicode escapes before Javadoc reads the comment. | Use an external text snippet if literal notation is needed. |

## 11. Hands-On Practice

### Exercise 1: Choose Quoted vs. Unquoted Form

For each value, decide whether quotes are needed:

- `lang=java`
- `id=snippet-order-create`
- `file=Order Examples.java`
- `file="Order Examples.java"`
- `region=validation`

**Suggested answers:** `lang=java` and `region=validation` are simple identifiers and can omit quotes. `id=snippet-order-create` contains hyphens and must be quoted, e.g. `id="snippet-order-create"`. File paths `file` should be quoted, especially when containing whitespace. `file=Order Examples.java` is invalid.

### Exercise 2: Fix an Attribute with Inner Quotes

Suppose you intend to use the filename `examples/Order "Special".java`. Choose single quotes as the delimiter to preserve the inner double quotes. Explain why wrapping in double quotes with `\"` is not valid escaping.

### Exercise 3: Distinguish Two Syntactic Layers

Given the following, classify each attribute:

~~~java
/**
 * {@snippet id="snippet-quote-example" lang=java :
 * // @highlight substring="create"
 * String message = "He said \"ready\"";
 * System.out.println(message);
 * }
 */
~~~

Identify `id` and `lang` as belonging to the tag opener; `substring` as belonging to the markup comment; and `\"` inside the string literal as Java syntax. Explain why identical quote characters follow different parsing rules here.

### Exercise 4: Create an External Snippet

Create a file named `Order Examples.java` and reference it with `file="Order Examples.java"`. Add `lang=java`, `id="snippet-order-create"`, and `region=basic`. Generate Javadoc, verify the snippet extracts properly, and confirm the ID appears in HTML.

**Self-check:** know when quotes are required; choose the right delimiter; never use backslashes to escape attribute values; distinguish snippet attributes from markup comments; understand Unicode escapes still belong to source translation; verified by running Javadoc.

## 12. Key Takeaways

- **Simple values can omit quotes.** Examples include `lang=java` and `region=basic`.
- **Values containing spaces must be quoted.** Use single or double quotes depending on content.
- **Outer quotes are not part of the value.** Pick the alternate delimiter to preserve one kind of quote inside.
- **There is no general backslash escape for snippet attribute values.** `\"` is not equivalent to a Java string escape sequence.
- **Java string escapes only apply inside Java code.** Do not confuse attribute syntax before the colon with snippet content after the colon.
- **Unicode escapes are translated before Javadoc parses comments.** Use external text files when preserving literal escape notation.

## Official References

- [Oracle – JDK 26 Javadoc Snippets Guide, Attributes section](https://docs.oracle.com/en/java/javase/26/javadoc/snippets.html).
- [Oracle – JDK 26 Documentation Comment Specification, snippet syntax and attribute values](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/doc-comment-spec.html).
- [Oracle – Java Language Specification, JDK 26, sections 3.2–3.3 Lexical Translations and Unicode Escapes](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-3.html).
- [OpenJDK – JEP 413: Code Snippets in Java API Documentation](https://openjdk.org/jeps/413).
