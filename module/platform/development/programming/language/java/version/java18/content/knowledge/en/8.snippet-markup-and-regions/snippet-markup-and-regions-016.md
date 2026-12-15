# Diagnosing Missing Regions, Misnamed Regions, Missing `@end`, and End-of-Line Markup Limitations

> **Chapter:** Markup and Regions  
> **Module:** JAVA_VERSION_JAVA18 — JEP 413 introduced `{@snippet}` and markup comments into the Standard Doclet in JDK 18. Region syntax, snippet validation, and end-of-line markup limitations remain applicable in modern JDKs.  
> **Goal:** Correctly interpret region-not-found, unpaired-region, extra-`@end`, or misnamed-`@end` errors; know how to fix markers and apply markup when a snippet language forbids end-of-line comments.

## 1. What Are Regions Used For?

A snippet can hold an entire file or a code fragment. When you want to include only part of a file in Javadoc, you mark the segment using a region. Regions also define the scope over which markup tags such as `@highlight`, `@replace`, and `@link` apply.

A region can be:

- **Named:** starts with `@start region=regionName` and ends with `@end region=regionName`.
- **Unnamed:** starts with `@start` or a markup tag declaring `region`; ends with `@end`.
- **Nested:** an inner region can sit completely inside an outer region.
- **Overlapping:** regions can intersect; when overlapping, use names to match each start/end pair accurately.

Regions are not Java syntax. They are markup comments read by the Standard Doclet when processing `{@snippet}`. Markup comments are removed from the code block rendered in the generated documentation.

## 2. Distinguishing the Two Places the `region` Attribute Appears

The `region` attribute appears in two locations with related yet distinct purposes.

### 2.1. Selecting Which Region Is Displayed in a Snippet

For external snippets, the `region` attribute on the `{@snippet}` tag selects a named region from the external file:

~~~java
{@snippet file=ServerExamples.java region=startServer}
~~~

Inside `ServerExamples.java`, the region must be declared with a marker pair:

~~~java
public class ServerExamples {
    // @start region=startServer
    HttpServer server = HttpServer.create(address, 0);
    server.createContext("/", handler);
    server.start();
    // @end region=startServer
}
~~~

Javadoc then includes only the lines inside region `startServer` in the snippet. The `@start` and `@end` markers do not appear in the displayed code.

### 2.2. Defining Markup Scope

A markup tag such as `@highlight` can open a region itself via its `region` attribute:

~~~java
{@snippet :
    public void start() { // @highlight region=startFlow substring="server.start()"
        server.start();
    }                     // @end region=startFlow
}
~~~

Here, `@highlight region=startFlow` both starts a region named `startFlow` and requests highlighting content matching `substring` within that scope. `@end region=startFlow` closes the region.

Markup tags that can open regions this way are `@highlight`, `@replace`, and `@link`. Consequently, if a markup tag already declares `region`, do not add a second `@start region` for that same region.

## 3. Syntax for Starting and Ending Regions

Common forms:

| Purpose | Syntax |
| --- | --- |
| Start a named region | `// @start region=main` |
| End a named region | `// @end region=main` |
| Start an unnamed region | `// @start` |
| End the nearest unclosed unnamed region | `// @end` |
| Open a region with highlight | `// @highlight region=main substring="start()"` |
| Open a region with replace | `// @replace region=main substring="TODO" replacement="..."` |
| Open a region with link | `// @link region=main substring="HttpServer" target="HttpServer"` |

With an unnamed `@end`, the Standard Doclet closes the most recently started region lacking a matching `@end`. This is convenient for nested regions. When regions overlap or tracking order becomes hard, put names on both start and end.

Region names must match identically across the reference site, start marker, and end marker. When fixing errors, check casing, underscores, spelling, and attribute values.

## 4. Diagnosing Common Region Errors

The Standard Doclet can emit diagnostics for region markup errors. Common diagnostic labels include:

| Message | Meaning | What to Check |
| --- | --- | --- |
| `region not found: "name"` | The snippet requests a region, yet the read content defines no region with that name. | Name in `{@snippet ... region=name}`, `@start` marker, and the right snippet file. |
| `no region to end` | `@end` appears with no matching open region to close. | Extra `@end`, missing start marker, or misspelled name in `@end region=...`. |
| `unpaired region` | A region was opened without a matching closing marker. | Find the `@start` or markup with `region` that lacks `@end`. |
| `duplicated region` | Duplicate region declaration or marker layout causing duplication. | Check region names and accidentally copied markers. |
| `spurious markup` | Markup has no valid effect in that position or scope. | Check tag name, comment placement, and attribute syntax. |

Exact wording may vary across JDK updates, yet the diagnostic meaning helps isolate the issue. Specifically, `region not found` indicates the **requested region could not be found**; `unpaired region` indicates a **region was opened but never closed**; `no region to end` indicates a **closing marker has no matching open region**.

## 5. `region not found` Error: Referenced Name Does Not Exist

Suppose Javadoc requests region `startServer`:

~~~java
/**
 * Server startup example.
 *
 * {@snippet file=ServerExamples.java region=startServer}
 */
public class ServerGuide {
}
~~~

Yet the snippet file declares `serverStart`:

~~~java
public class ServerExamples {
    // @start region=serverStart
    server.start();
    // @end region=serverStart
}
~~~

The two names differ, so the Standard Doclet cannot locate region `startServer`. The result can be a diagnostic such as `region not found: "startServer"`.

Fix by aligning the names in both places:

~~~java
public class ServerExamples {
    // @start region=startServer
    server.start();
    // @end region=startServer
}
~~~

When encountering `region not found`, check in order:

1. Does the `{@snippet}` tag reference the exact right name?
2. Does the name after `@start region=` match identically?
3. Is the referenced file the exact file being edited?
4. Does the external snippet reside in the package's `snippet-files` directory or on `--snippet-path`?
5. Is the marker truly a markup comment recognized by the Standard Doclet?

If the external file itself is missing, the message reports a missing snippet file; that is a file-path error, distinct from failing to find a region inside a readable file.

## 6. Misnamed Closing Marker Error

For example, opening region `loadConfig` yet closing `loadConfing`:

~~~java
// @start region=loadConfig
Properties properties = new Properties();
properties.load(input);
// @end region=loadConfing
~~~

The closing name does not match the opening name. The Doclet cannot pair `@end region=loadConfing` with `loadConfig`; the opened region also lacks a valid endpoint. Depending on structure and JDK version, you may see diagnostics reporting no region to end or an unpaired region.

Fix:

~~~java
// @start region=loadConfig
Properties properties = new Properties();
properties.load(input);
// @end region=loadConfig
~~~

For named regions, copy and paste the exact same name into both start and end markers instead of retyping it manually.

## 7. Missing `@end` Error: Region Opened Without Closing

Example:

~~~java
// @start region=serverLifecycle
HttpServer server = HttpServer.create(address, 0);
server.createContext("/", handler);
server.start();
~~~

Region `serverLifecycle` was opened without `@end`. The Doclet can report `unpaired region` and flag the problematic snippet.

Fix:

~~~java
// @start region=serverLifecycle
HttpServer server = HttpServer.create(address, 0);
server.createContext("/", handler);
server.start();
// @end region=serverLifecycle
~~~

The reverse case is having `@end` without `@start`:

~~~java
server.start();
// @end region=serverLifecycle
~~~

Then there is no matching region to close and `no region to end` can appear. Do not blindly add a start marker; first determine whether `@end` is stray or the start of the region is missing.

## 8. Distinguishing Unnamed and Named Regions

Unnamed regions fit simple, non-overlapping blocks:

~~~java
{@snippet :
    void run() { // @start
        initialize();
        execute();
    }             // @end
}
~~~

For nested regions, unnamed `@end` works because each close terminates the nearest unclosed region:

~~~java
{@snippet :
    void run() {             // @start
        initialize();        // @start
        execute();           // @end
    }                        // @end
}
~~~

When two regions overlap or do not nest in simple order, use names:

~~~java
// @start region=setup
initialize();
// @start region=execution
execute();
// @end region=setup
cleanup();
// @end region=execution
~~~

Naming makes it unambiguous which region each closing marker belongs to. Do not rely on the ordering of unnamed `@end` markers when regions overlap.

## 9. Regions Opened by Markup: Avoid Duplicate Opening

The two forms below are two separate ways to start a region.

Approach A — dedicated marker:

~~~java
// @start region=important
server.start();
// @end region=important
~~~

Approach B — using markup with a `region` attribute:

~~~java
server.start(); // @highlight region=important substring="start()"
// @end region=important
~~~

Do not combine both approaches for the same region:

~~~java
// @start region=important
server.start(); // @highlight region=important substring="start()"
// @end region=important
~~~

In the broken example, `@start region=important` already opened a region, and then `@highlight region=important` opened another region with the same name. This can cause a duplicate region diagnostic or unintended start/end pairing.

If you need both to select a region and apply highlighting, use Approach B alone. If you only need a region to extract displayed code without highlight/replace/link, use Approach A.

## 10. Which Line Does End-of-Line Markup Affect?

A markup comment is an end-of-line comment in the snippet's declared language. If the comment contains valid markup, it affects the source line holding that comment.

Same-line highlight example:

~~~java
{@snippet :
    server.start(); // @highlight substring="start()"
}
~~~

The markup comment does not appear in the displayed code; only `start()` is highlighted.

If the markup comment ends with a colon `:`, the markup is applied as though it sat at the end of the **immediately following line**:

~~~java
{@snippet :
    // @highlight substring="start()" :
    server.start();
}
~~~

The trailing colon syntax is useful when:

- The markup comment is long and you do not want it trailing a code line.
- The snippet's format forbids comments at the end of data lines.
- You want to apply markup to the next line without modifying that line's content.

Note: the colon must terminate the markup comment. If the comment does not end with `:`, the Doclet applies markup to the comment line itself, not the next line.

## 11. End-of-Line Markup Limitations in Java Text Blocks

In Java source, you cannot insert `// ...` comments inside the body of a text block because those characters are string content, not Java comments.

Example where a markup comment cannot sit inside:

~~~java
String payload = """
    {
      "status": "OK" // @highlight substring="OK"
    }
    """;
~~~

The `// @highlight` text here sits inside the text block contents, so the Java parser does not treat it as a markup comment. It becomes literal string text and alters the example.

### 11.1. Wrapping the Text Block in a Region

Place markers outside the text block:

~~~java
{@snippet :
    // @highlight region=payload substring="OK"
    String payload = """
        {
          "status": "OK"
        }
        """;
    // @end region=payload
}
~~~

Markup starts before the statement and ends after the closing text block delimiter. The Doclet applies highlighting within the region while the string content remains valid Java source.

### 11.2. Using a Comment Ending with a Colon

If you only need to apply markup to the following line, use:

~~~java
{@snippet :
    // @highlight substring="String" :
    String payload = """
        {"status":"OK"}
        """;
}
~~~

Markup applies to the declaration line right after the comment. This keeps the comment out of the text block body and leaves the string untouched.

## 12. Limitations in Properties Files

Properties files use `#` or `!` to open line comments. The comment marker must be the first non-whitespace character on the line. Thus you cannot place markup at the end of a property line as Java permits:

~~~properties
house.street=Main St. # @highlight substring="Main St."
~~~

In the example above, `# @highlight` can become part of the property value rather than a markup comment.

Place the comment on its own line and end it with a colon to target the next line:

~~~properties
# @start region=house
house.number=42
# @highlight substring="Main St." :
house.street=Main St.
house.town=AnyTown
# @end region=house
~~~

Markup comments are recognized via `lang="properties"` or a properties file extension. In JDK 18, the Standard Doclet recognizes `java` and `properties` as supported `lang` values; check the JDK version used to generate docs if choosing another format.

## 13. Other Markup Mistakes Easily Confused with Region Errors

Not every case where markup fails to render is a missing region error:

| Symptom | Cause | What to Check |
| --- | --- | --- |
| `@highligh` appears verbatim in the snippet | Markup tag name is misspelled; unrecognized names can be ignored and the comment kept visible. | Verify tag names against `@highlight`, `@replace`, `@link`. |
| `@highlight` is spelled right yet produces no effect | Wrong attribute, missing required attribute, or invalid value. | Read the recognized markup diagnostic and fix attributes. |
| Snippet fails to find file | Wrong `file`/`class` path or file sits outside search paths. | Check `snippet-files` or `--snippet-path`. |
| Region is found yet displays wrong content | Region spans more lines than intended or markers are misplaced. | Check start/end locations and nested regions. |
| Highlight fails to appear | `substring` or `regex` does not match content in scope. | Check exact text and regex; inspect generated HTML. |
| Markup reports syntax error | Tag is recognized yet subsequent attributes contain an error. | Fix syntax; snippet output is not guaranteed in this state. |

A comment beginning with `@` whose name is unrecognized can be skipped as markup and left visible in output. Conversely, if the tag name is valid yet arguments are malformed, the Doclet reports an error; do not rely on output produced in that state.

## 14. How to Read Javadoc Diagnostics

When generating documentation, the Standard Doclet can report errors and insert diagnostic markers into HTML wherever content cannot be processed cleanly. JDK 18 added this behavior so readers can spot output that does not match author intent; the tool also emits diagnostics and returns an appropriate exit code.

Verification workflow:

1. Run `javadoc` with the exact JDK your project uses.
2. Read every error/warning mentioning `snippet`, `region`, and filenames.
3. Locate the region name inside the `{@snippet}` tag.
4. Locate the `@start`/`@end` pair or `region`-attributed markup in the file.
5. Fix the markers and re-run Javadoc.
6. Open the generated HTML, verifying the displayed code and confirming diagnostic markers are gone.

Example Javadoc command for a package tree:

~~~bash
javadoc -d build/javadoc -sourcepath src/main/java -subpackages com.example
~~~

You can also enable DocLint to check other issues in documentation comments:

~~~bash
javadoc -Xdoclint:all -d build/javadoc \
    -sourcepath src/main/java -subpackages com.example
~~~

DocLint helps with syntax, HTML, and doc references, yet do not treat it as a substitute for reading the Standard Doclet's snippet/region diagnostics. Check both the command exit code and the generated HTML.

## 15. The Standard Doclet Does Not Compile or Run Snippets

Javadoc reads and presents snippets; the Standard Doclet does not compile or execute code fragments to prove they are valid. A snippet can render cleanly yet still contain syntax errors or fail to compile.

For external snippets, use the same source file as input to a separate verification step:

~~~bash
javac -d build/snippet-classes src/main/java/com/example/snippets/ServerExamples.java
~~~

If the file is a code fragment rather than a full compilation unit, wrap the fragment in a test or template before compiling. For inline snippets, you can use the Compiler API / DocTrees or extract fragments in your project's test pipeline.

Therefore, distinguish:

- **Javadoc diagnostics:** check tag syntax, regions, file paths, and markup.
- **`javac`/compiler diagnostics:** check whether code compiles.
- **Runtime tests:** check whether examples behave as expected at runtime.

## 16. Inline Snippet Limitations Related to Regions

Inline snippets are written directly inside documentation comments and thus inherit constraints from the enclosing comment syntax:

- Cannot contain the character sequence `*/`, because it terminates the documentation comment.
- Curly braces `{` and `}` inside the body must balance and nest cleanly so the Doclet can find the tag's closing brace.
- Unicode escape sequences are processed during source parsing; literal characters cannot always be distinguished from their escaped forms.

If an example includes `/* ... */` block comments, strings containing `*/`, or structures awkward to express inline, use an external snippet. External snippets do not suffer from content restrictions imposed by sitting inside documentation comments.

External snippet example:

~~~java
{@snippet file=ServerExamples.java region=serverStart}
~~~

The file goes inside the package's `snippet-files` directory or on a path passed via `--snippet-path`. This also allows sharing the same source file between docs and tests.

## 17. Region Troubleshooting Checklist

When Javadoc reports an error, check in order:

1. **Right file:** `file` or `class` points to the right external snippet.
2. **Right requested region:** `region` on `{@snippet}` matches the marker name.
3. **Opening marker exists:** `@start region=name` or `@highlight/@replace/@link region=name` is present.
4. **Closing marker exists:** a matching `@end region=name` is present.
5. **Exact name:** no casing, spelling, or character mismatches.
6. **No stray closes:** every `@end` has an open region to close.
7. **No duplicate opens:** do not use both `@start region=name` and markup `region=name` for the same region.
8. **Properly nested regions:** when using unnamed `@end`, it closes the nearest unclosed region.
9. **Language-valid comments:** Java text blocks and properties files do not permit all forms of end-of-line comments.
10. **Inspect HTML after fixing:** confirm the code extracts cleanly and diagnostic markers disappeared.

## 18. Self-Check Questions

1. Which markup tags start and end a region?
2. What is the difference between `region` on `{@snippet}` and `region` on `@highlight`?
3. Which mistake does `region not found` usually indicate?
4. How does `unpaired region` differ from `no region to end`?
5. Why must region names match at `@start` and `@end`?
6. When is an unnamed region appropriate?
7. Why should overlapping regions use names?
8. Does `@highlight region=name` open a region on its own?
9. Which line does a markup comment affect by default?
10. How does a trailing colon on a markup comment change the target line?
11. Why can't `// @highlight` be placed inside Java text block contents?
12. How do you apply highlighting to a line inside a text block?
13. Why can't properties files place markup comments at the end of a property line?
14. Does the Standard Doclet compile and run snippets automatically?
15. When should an inline snippet be moved to an external snippet?

**Practice exercise:** create an external snippet with region `serverStart` and reference it via `{@snippet file=... region=serverStart}`. Rename the region in the marker to reproduce `region not found`; fix it back to match. Delete `@end` to observe the unpaired-region error, then restore it. Finally, put a text block in a snippet, try applying markup with an end-of-line comment inside the string, then move the marker outside the text block using a region or a comment ending with `:`.

## Official References

- [Oracle JDK 18 — Programmer's Guide to Snippets](https://docs.oracle.com/en/java/javase/18/code-snippet/index.html): region syntax, external snippets, end-of-line markup limitations, and testing snippets.
- [Oracle JDK 18 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/18/docs/specs/javadoc/doc-comment-spec.html): `{@snippet}` syntax, markup comments, region start/end, and malformed-markup behavior.
- [Oracle JDK 18 — Release Notes](https://www.oracle.com/java/technologies/javase/18-relnote-issues.html): diagnostic markers and exit codes when the Standard Doclet encounters unprocessable content.
- [Oracle JDK 27 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): confirms snippet, region, and markup comment syntax remains supported on modern JDKs.
- [OpenJDK — Standard Doclet diagnostics](https://github.com/openjdk/jdk/blob/master/src/jdk.javadoc/share/classes/jdk/javadoc/internal/doclets/toolkit/resources/doclets.properties): diagnostics for region not found, unpaired region, and no region to end.
