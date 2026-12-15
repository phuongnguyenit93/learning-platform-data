# The lang Attribute: Identifying Java, Properties, and Language-Specific Markup Support Limits

## 1. Objectives and Context

JEP 413 added the `{@snippet ...}` tag to Javadoc starting in **JDK 18**, and this feature continues to be supported on modern JDKs. Snippets are not limited to Java code. API documentation can also present `.properties` configuration files, JSON, XML, HTML, or other structured text.

The `lang` attribute helps the Standard Doclet identify the type of snippet content. This information has two roles that must be distinguished:

1. Helps Javadoc determine the comment syntax capable of holding **markup comments** such as `@highlight`, `@link`, `@replace`, and region directives.
2. Is passed through to the generated HTML so other tools can consume it; when syntax highlighting is enabled, this value also helps pick the right highlighter.

These two roles are not equivalent. A language may receive syntax highlighting without having a markup comment syntax recognized by the Standard Doclet.

After this lesson, you will be able to:

- Choose `lang="java"` for Java code and `lang="properties"` for Java Properties configurations.
- Understand default `lang` values in inline, external, and hybrid snippets.
- Write markup comments properly using Java's `//` and Properties' `#` syntax.
- Understand why end-of-line markup comments do not work in Properties files.
- Distinguish markup comment recognition from syntax highlighting for JSON, HTML, and XML.
- Know when to use regions or markup-free snippets when a language lacks a suitable comment style.

## 2. What Does the lang Attribute Mean?

`lang` is an attribute of the snippet tag written in `name=value` form:

~~~java
/**
 * Java example:
 *
 * {@snippet lang="java" :
 * String greeting = "Hello";
 * System.out.println(greeting);
 * }
 */
~~~

The value of `lang` identifies the kind of content. For the Standard Doclet:

- `java` is the default value for **inline snippets**.
- For **external snippets** or **hybrid snippets**, the default value is inferred from the file extension of the source file, such as `.java` or `.properties`.
- `lang` can be declared explicitly so both human readers and processing tools know the exact content type.
- The attribute value is also forwarded into the generated HTML; external tools can inspect it to analyze or format the snippet.

An inline Java snippet omitting `lang` is still understood as Java:

~~~java
/**
 * {@snippet :
 * int count = 3;
 * System.out.println(count);
 * }
 */
~~~

However, when documentation includes multiple kinds of snippets, declaring `lang` explicitly is good practice. It lets readers immediately recognize whether a block is Java code or Properties configuration.

### Attribute Value Syntax

Values can be enclosed in single or double quotes; simple identifier values do not require quotes:

~~~java
{@snippet lang="java" :
    System.out.println("Java");
}

{@snippet lang='properties' :
    app.name=inventory
}

{@snippet lang=java :
    System.out.println("Java");
}
~~~

Snippet attributes **do not support escape sequences inside values**. Therefore, use short, clear values like `java`, `properties`, or `json`; avoid trying to embed quotes via escaping.

## 3. Java: Markup Comments Use //

With `lang="java"`, the Standard Doclet recognizes Java single-line comments as the place for markup comments. These directives start with `@`, such as `@highlight`, `@link`, `@replace`, `@start`, and `@end`.

A markup comment can sit at the end of a code line to apply to that line:

~~~java
/**
 * {@snippet lang="java" :
 * String status = "READY"; // @highlight substring="READY"
 * System.out.println(status);
 * }
 */
~~~

The `// @highlight` comment does not appear in the generated code block. Javadoc keeps the statement and applies the highlighting effect to the selected text.

If a markup comment ends with a colon, it applies to the **next line**:

~~~java
/**
 * {@snippet lang="java" :
 * // @highlight substring="create" :
 * String key = EventKeys.create("order", 42);
 * System.out.println(key);
 * }
 */
~~~

This style is useful when a code line is inconvenient for trailing comments or when a markup directive has many parameters. Multiple markup tags can be placed in the same comment if needed.

### Example Using a Region in Java

~~~java
/**
 * {@snippet lang="java" :
 * // @start region=validation
 * if (quantity <= 0) {
 *     throw new IllegalArgumentException("quantity must be positive");
 * }
 * // @end region=validation
 * }
 */
~~~

`@start region=validation` and `@end region=validation` define a code region. Markup comments are stripped from the displayed content; statements inside the region are preserved.

Regions can be used to scope a directive, such as highlighting a word across multiple lines instead of repeating comments on every line.

### Limitation with Java Text Blocks

`//` comments cannot be placed inside the body of a text block as markup comments. Inside a text block, `//` characters are literal text data, not Java comments.

If you need to mark an entire text block, place region directives outside it:

~~~java
/**
 * {@snippet lang="java" :
 * // @start region=json-example
 * String json = """
 *     {
 *       "status": "ready"
 *     }
 *     """;
 * // @end region=json-example
 * }
 */
~~~

Using regions avoids injecting comments into text block data. When you need to highlight a specific part inside a text block, consider splitting the example into smaller pieces or choosing another suitable presentation; do not put `// @highlight` inside a JSON string expecting Javadoc to treat it as a comment.

## 4. Properties: Markup Comments Must Start at the Beginning of a Line

Java Properties files have a different comment syntax from Java. Comment lines begin with `#` or `!` as the first non-whitespace character on the line. There is no end-of-line comment syntax like `key=value # comment`.

The Standard Doclet recognizes `properties` to interpret markup comments using that format's line comment syntax. The convention shown in Javadoc documentation is `#`:

~~~text
{@snippet lang="properties" :
# @highlight substring="server.port" :
server.port=8080
server.host=localhost
}
~~~

The markup comment sits on its own line starting with `#`. The trailing colon makes the directive apply to the line immediately following it. When generating HTML, the comment line is omitted from the snippet.

### Why Not Place Markup at the End of a Configuration Line?

The following is **not** valid Properties markup comment syntax:

~~~properties
server.port=8080 # @highlight substring="8080"
~~~

In the Properties format, `#` starts a comment only when it is the first non-whitespace character on the line. At the end of `server.port=8080 # ...`, `#` is part of the property value, not a comment opener. Consequently, Javadoc does not treat that text as a markup comment; it may appear verbatim in the output or corrupt the configuration value.

Write it on two lines instead:

~~~properties
# @highlight substring="8080" :
server.port=8080
~~~

Also note that `!` is a valid comment marker in a Properties file, but markup examples should use `# @...` as clearly illustrated in Standard Doclet documentation. Do not assume every comment marker in a format is handled identically by all markup tools.

### Region Example for a Group of Properties

~~~properties
{@snippet lang="properties" :
# @start region=server
server.port=8080
server.host=localhost
server.timeout=5000
# @end region=server
}
~~~

Here `@start` and `@end` are also inside Properties comments. They must appear at the start of the line after optional whitespace, just like other markup comments.

## 5. External Snippets for .properties Files

For real configuration files, store snippets in external files so they can be reused and kept close to the project's actual configuration structure.

Example layout:

~~~text
src/main/java/
└── example/
    ├── ServerConfig.java
    └── snippet-files/
        └── application.properties
~~~

File `src/main/java/example/snippet-files/application.properties`:

~~~properties
# @start region=server
server.port=8080
server.host=localhost
server.timeout=5000
# @end region=server
~~~

In the Javadoc of class `ServerConfig`:

~~~java
/**
 * Sample server configuration:
 *
 * {@snippet file="application.properties" lang="properties" region=server}
 */
public class ServerConfig {
}
~~~

Because the file extension is `.properties`, the Standard Doclet can infer the language for the external snippet. Adding `lang="properties"` explicitly clarifies intent and ensures markup comments are interpreted under Properties syntax.

You may omit `lang` in the example above if you want to rely on extension inference:

~~~java
/**
 * {@snippet file="application.properties" region=server}
 */
~~~

However, if the file has a custom extension or its format is not obvious from the filename, declare `lang` explicitly.

External snippet files can live in the package's `snippet-files` directory or in additional paths passed via `--snippet-path`. The `file` path is resolved relative to one of those locations.

## 6. Other Languages: Syntax Highlighting Does Not Imply Markup Comments

Snippets can contain content other than Java and Properties. The `lang` attribute can also be passed through to HTML for other tools to handle. In JDK 27, the `--syntax-highlight` option supports syntax highlighting for these formats:

- Java
- Properties
- JSON
- HTML
- XML

Example declaring a JSON snippet:

~~~java
/**
 * Sample response:
 *
 * {@snippet lang="json" :
 * {
 *   "status": "ready",
 *   "count": 3
 * }
 * }
 */
~~~

With `lang="json"`, Javadoc can attach the language identifier to the code block so syntax highlighting handles it when enabled. However, standard JSON has no comment syntax; you cannot put `// @highlight` or `# @highlight` into JSON while keeping the JSON valid.

Similarly:

| lang Value | Possible Role | Notes on Markup Comments |
| --- | --- | --- |
| `java` | Identifies Java and `//` comment syntax. | Supports end-of-line or standalone-line markup comments. |
| `properties` | Identifies Properties configuration and `#` line comments. | Comments must begin at the first non-whitespace character; no end-of-line comments. |
| `json` | Identifies the language for syntax highlighters. | JSON has no comments; do not inject markup comments into the data. |
| `html` | Identifies HTML format for syntax highlighting. | HTML comments `<!-- ... -->` are not the Java/Properties end-of-line comments recognized by Standard Doclet for markup. |
| `xml` | Identifies XML format for syntax highlighting. | Do not assume XML comments will be parsed as snippet markup comments. |
| `text` | Displays plain text; can be used to disable syntax highlighting. | No built-in markup comment syntax recognized. |

**Key distinction:** the Standard Doclet documents `java` and `properties` as the supported values for inferring line-comment markup syntax. `--syntax-highlight` additionally supports JSON, HTML, and XML for coloring. This does not mean `@highlight` markup comments work in every highlighted language.

When content is in a language without a Standard Doclet–recognized line-comment syntax, display the snippet without inserting fake comments. If you need region selection or content emphasis, consider splitting the data, preparing a better-suited example file, or checking support in external doclets/tools.

### Enabling Syntax Highlighting

On JDK 27, you can enable syntax highlighting in Javadoc with:

~~~sh
javadoc --syntax-highlight -d build/docs src/main/java/example/ServerConfig.java
~~~

`lang` specifies the snippet's language; for external snippets, the file extension can supply a default value. If you want to disable highlighting for a text block, Javadoc command documentation allows using language `text`.

This option only affects visual rendering. It does not validate JSON, XML, or Properties syntax, execute examples, or add markup comment parsing for other languages.

## 7. Choosing lang and Markup in Practice

Decide based on the actual content you need to present:

1. **Java code:** use `lang="java"`. Place `@highlight`, `@link`, or `@replace` in `//` comments.
2. **Java Properties files:** use `lang="properties"`. Place markup in `#` comments at the start of a line; use a colon to apply to the next line.
3. **JSON, XML, HTML:** declare the right language to support syntax highlighting, without adding Java or Properties comments into the content.
4. **Plain text with no specific language:** use `lang="text"` if you want verbatim display without highlighting.
5. **External files with unclear extensions:** specify `lang` explicitly instead of relying on filename inference.

An example can be displayed in documentation without being an executable file. If a snippet illustrates an API contract or deployment configuration, verify it with the right tool: compile/run Java code, load Properties via the corresponding API, or validate JSON/XML with a parser. Javadoc only renders snippets; it does not perform those validations.

### Common Errors

| Symptom | Cause | Fix |
| --- | --- | --- |
| Markup comment appears literally in a Java snippet. | Wrong `//` comment syntax or invalid markup tag name. | Check comment syntax and tag names like `@highlight`, `@link`. |
| `@highlight` is not applied in Properties. | Comment placed at the end of a `key=value` line. | Move `# @highlight ... :` onto its own line before the target line. |
| Markup comment breaks JSON. | Inserted a `//` comment into JSON content. | Keep JSON valid and do not embed markup comments. |
| HTML/XML comments are not processed as markup. | Confused syntax highlighting with markup comment recognition. | Use markup-free snippets or check dedicated doclet/tool support. |
| External file displays as Java despite being Properties. | Extension does not reflect content or `lang` was declared wrong. | Set `lang="properties"` explicitly. |
| Code is syntax-highlighted, yet the example is wrong. | Syntax highlighting only formats display; it does not validate or run code. | Use the appropriate parser, compiler, or tests. |

## 8. Hands-On Practice

### Exercise 1: Choose lang

Pick the appropriate `lang` value for each item:

1. A Java method calling `Files.readString(path)`.
2. A configuration file containing `server.port=8080` and `server.host=localhost`.
3. A JSON API response with `status` and `count`.
4. A plain text block to be shown verbatim.

**Answers:** (1) `java`; (2) `properties`; (3) `json`; (4) `text`. This choice determines how the language is identified or rendered; it does not validate the content itself.

### Exercise 2: Fix Properties Markup

The following fails to highlight the configuration line as desired:

~~~properties
server.port=8080 # @highlight substring="8080"
~~~

Move the markup comment onto its own line, place `#` at the start of the line, and add a colon to apply to the next line. Then generate Javadoc and confirm the comment does not appear in the code block.

### Exercise 3: Create an External Configuration Snippet

Create `application.properties` with `region=database` containing `database.url`, `database.username`, and `database.pool-size`. Add a `# @highlight ... :` markup comment to highlight the URL line. Reference the region via:

~~~java
/**
 * {@snippet file="application.properties" lang="properties" region=database}
 */
~~~

Verify that the region renders properly, the markup comment is hidden, and configuration values remain unaltered.

### Exercise 4: Distinguish Markup from Syntax Highlighting

Create a JSON snippet with `lang="json"` and enable `--syntax-highlight`. Try adding a `// @highlight` comment to the body. Explain why this is not valid JSON and why syntax highlighting does not turn that comment into a markup comment.

**Self-check:** declare `lang` properly; Java uses `//`; Properties uses `#` at line start; JSON contains no comments; distinguish highlighting capability from markup parsing capability; inspect generated HTML.

## 9. Key Takeaways

- **`lang` identifies the snippet content type.** Inline snippets default to `java`; external/hybrid snippets default to inference from file extensions.
- **Standard Doclet recognizes `java` and `properties` for markup comments.** Java uses `//`; Properties uses `#` line comments at the beginning of a line.
- **Properties does not support end-of-line comments.** Markup must stand on its own line and can use a colon to apply to the following line.
- **Syntax highlighting and markup comments are separate features.** JDK 27 supports highlighting Java, Properties, JSON, HTML, and XML; that does not mean all formats have recognized markup comment syntax.
- **Javadoc only displays snippets.** Use the appropriate compiler, parser, or tests to verify content when it matters to real APIs or configurations.

## Official References

- [Oracle – JDK 26 Javadoc Snippets Guide, Attributes, Markup Comments, and Limitations of End-of-Line Comments](https://docs.oracle.com/en/java/javase/26/javadoc/snippets.html).
- [Oracle – JDK 26 Documentation Comment Specification for the Standard Doclet](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/doc-comment-spec.html).
- [Oracle – JDK 27 The javadoc Command, --syntax-highlight option](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html).
- [OpenJDK – JEP 413: Code Snippets in Java API Documentation](https://openjdk.org/jeps/413).
