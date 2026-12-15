# Using Multiple Regions in One Example File While Keeping Full Context in Each Segment

## 1. Goal: One Source File, Multiple Reusable Examples

Since **Java 18**, Javadoc supports the `{@snippet ...}` tag under JEP 413. This feature allows API documentation to display source code from inline content or from external files. The mechanism remains supported in modern JDKs, including JDK 27.

When documentation illustrates multiple aspects of the same topic, you can place the example segments inside **one external snippet file**, mark each segment with a region name, and reference each region at the appropriate place in Javadoc.

For example, a single file can contain:

- Region `normalize`: example of Unicode string normalization.
- Region `group`: example of grouping and counting elements.
- Region `sort`: example of sorting data.

In documentation, each region is invoked by a separate tag:

```java
{@snippet file="TextExamples.java" region="normalize"}
{@snippet file="TextExamples.java" region="group"}
{@snippet file="TextExamples.java" region="sort"}
```

Each tag displays only the code belonging to the selected region. This organization lets multiple pages or multiple sections on the same page share a single example source.

Crucially, each region must retain enough context for readers to understand the extracted code: data types, input variables, API calls, method declarations, and required helpers. If you want examples to be copyable and compilable on their own, design each region as a compilation unit or a code block with clear guidance on placement.

## 2. What Is a Region?

A region is a line range within snippet content. Regions can be named or anonymous.

In an external Java file, use markup comments:

```java
// @start region=normalize
// Code lines belonging to region normalize
// @end region=normalize
```

- `@start region=normalize` marks the start of the region named `normalize`.
- `@end region=normalize` closes that exact region.
- The `region="normalize"` attribute on `{@snippet}` instructs Javadoc to select the matching named region.

Markup comments are processed by Javadoc and do not appear in the final displayed code. Code lines between the two markers are included in the snippet.

Region names are identifiers chosen by the documentation author. Use short, meaningful names reflecting each example's purpose, such as:

- `normalize`
- `group`
- `sort`
- `read-file`
- `validate-input`

Consistent naming helps readers and maintainers see the relationship between where a region is declared and where it is referenced.

## 3. Choosing External Snippets for Multiple Parts of One Example

Inline snippets sit directly inside comments:

```java
/**
 * {@snippet :
 *     var names = java.util.List.of("Ada", "Linus");
 *     System.out.println(names);
 * }
 */
```

Inline snippets fit short examples used in a single place. When content is long or reusable, external snippets are easier to maintain:

- Source code resides in its own file, openable in an IDE.
- Multiple regions can be organized in the same file.
- The source file can be compiled and tested with standard Java tools.
- It can contain multi-line Java comments like `/* ... */`, which are hard to place directly inside traditional Javadoc comments.
- One region can be referenced in multiple places in the documentation.

Javadoc supports two ways to specify an external snippet source:

1. The `class` attribute to reference a Java class.
2. The `file` attribute to reference a relative file path.

This lesson uses `file` to highlight placing multiple regions inside a single file.

## 4. Laying Out the `snippet-files` Directory

Suppose the API source code sits in:

```text
src/
└── com/
    └── example/
        ├── TextApi.java
        └── snippet-files/
            └── TextExamples.java
```

The `snippet-files` directory sits beside the source file containing the `{@snippet}` tag, inside the corresponding package directory.

In `TextApi.java`, you can reference the external snippet file by relative filename:

```java
package com.example;

/**
 * Text processing examples.
 *
 * String normalization:
 * {@snippet file="TextExamples.java" region="normalize"}
 *
 * Counting occurrences:
 * {@snippet file="TextExamples.java" region="group"}
 */
public class TextApi {
}
```

With this layout, the Standard Doclet locates the file inside the corresponding `snippet-files` directory without requiring `--snippet-path`.

If you place external snippets in a standalone directory, pass that root directory via `--snippet-path` when running Javadoc. Then `file` values resolve relative to the configured snippet path.

Example:

```text
project/
├── src/
│   └── com/example/TextApi.java
└── docs-snippets/
    └── TextExamples.java
```

Javadoc command:

```sh
javadoc --snippet-path docs-snippets -d build/docs -sourcepath src src/com/example/TextApi.java
```

In projects using Maven or Gradle, check how the build tool handles `snippet-files`. Some build configurations may mistake this folder for part of package sources. If that happens, place snippets in a separate directory and pass `--snippet-path`.

## 5. Creating One File with Multiple Self-Contained Regions

The `src/com/example/snippet-files/TextExamples.java` file below contains two independent examples.

```java
// @start region=normalize
final class NormalizeExample {
    private static String normalize(String value) {
        return java.text.Normalizer.normalize(
            value,
            java.text.Normalizer.Form.NFC
        );
    }

    public static void main(String[] args) {
        String input = "Cafe\u0301";
        String result = normalize(input);

        System.out.println(result);
    }
}
// @end region=normalize

// @start region=group
final class GroupingExample {
    public static void main(String[] args) {
        var words = java.util.List.of(
            "java",
            "javadoc",
            "java"
        );

        var counts = words.stream().collect(
            java.util.stream.Collectors.groupingBy(
                java.util.function.Function.identity(),
                java.util.TreeMap::new,
                java.util.stream.Collectors.counting()
            )
        );

        System.out.println(counts);
    }
}
// @end region=group
```

This file defines two top-level classes without `public`. Thus they can coexist in one source file without violating the filename rule for public top-level classes.

Each region includes a complete example class:

- `normalize` has the class declaration, normalization method, input, and call site.
- `group` has the class declaration, input list, Stream pipeline, collector, and output print.

API names are fully qualified with package names, such as `java.text.Normalizer` and `java.util.stream.Collectors`. This avoids relying on imports placed outside the region. When Javadoc extracts a single region, the fragment still retains all type names needed for readers to understand and compile independently.

In real projects, if you prefer short imports, place required imports inside the region scope or design each region to contain its full source context. Do not put imports only at the top of the file and assume an individually extracted snippet will inherit them automatically.

## 6. Referencing Multiple Regions in One Javadoc Comment

An external snippet file can be used multiple times within the same documentation comment:

```java
package com.example;

/**
 * Text processing examples.
 *
 * <h2>Unicode Normalization</h2>
 * {@snippet file="TextExamples.java" region="normalize"}
 *
 * <h2>Word Frequency Count</h2>
 * {@snippet file="TextExamples.java" region="group"}
 */
public class TextApi {
}
```

Both tags share the same `file` value, yet each selects a different `region` value.

Javadoc renders two code blocks at the corresponding positions. `@start` and `@end` markers do not appear in the output.

You can also reference the same region across different comments:

```java
/**
 * Normalization example:
 * {@snippet file="TextExamples.java" region="normalize"}
 */
public void normalizeText() {
}

/**
 * Same normalization example, used in another API context:
 * {@snippet file="TextExamples.java" region="normalize"}
 */
public void compareNormalizedText() {
}
```

This reuse helps when the same operation is described in an overview, method details, and tutorials. When the example source changes, every reference to that region receives updated content upon rebuilding docs.

## 7. Full Context Inside Each Region

This is the most important aspect when designing a multi-region file. Javadoc extracts only the selected section. It does not automatically inject imports, variables, helpers, or declarations lying outside the region.

A region that is too small can display code readers cannot understand:

```java
// @start region=too-small
var result = normalize(input);
// @end region=too-small
```

That fragment is missing at least:

- The type or declaration source of `input`.
- The definition of the `normalize` method.
- Context showing how `result` is used.

If the goal is explaining a single API call in isolation, a short snippet may be acceptable provided surrounding prose states assumptions and missing context clearly. If readers should be able to copy and compile the snippet on its own, widen the region:

```java
// @start region=complete-normalize
final class CompleteNormalizeExample {
    private static String normalize(String input) {
        return java.text.Normalizer.normalize(
            input,
            java.text.Normalizer.Form.NFC
        );
    }

    public static void main(String[] args) {
        String input = "Cafe\u0301";
        System.out.println(normalize(input));
    }
}
// @end region=complete-normalize
```

For a self-contained region, consider the following elements:

| Element | When to Include in the Region? |
| --- | --- |
| Imports or fully qualified type names | When the code uses types outside `java.lang`. |
| Class/interface/record declaration | When the extract should be a complete copyable example. |
| Method signature | When the method body cannot be understood without parameters or return type. |
| Input variables | When API calls depend on previously prepared data. |
| Helper methods | When the example calls custom helper functions. |
| Resource initialization | When streams, files, connections, or objects are needed before an operation. |
| Exception handling | When calling APIs with checked exceptions or illustrating error handling. |
| Resource closing | When the example acquires resources that must be released. |
| Entry point or output | When readers need to see how to run and observe the result. |

Not every region needs an entire class. If demonstrating a single expression or statement, clearly describe where the code sits, which variables exist, and any prerequisites.

## 8. Choosing Region Boundaries by Reading Purpose

Do not pick boundaries merely to reduce line counts. Choose boundaries so the extracted segment answers one specific question.

For example, a file-handling guide might contain:

| Region | Content to Include | Purpose |
| --- | --- | --- |
| `create-path` | Constructing a `Path`, checking names, printing output. | Explain how paths are created. |
| `read-utf8` | Reading a file with explicit charset, handling `IOException`. | Explain how text is read. |
| `write-utf8` | Preparing content, writing UTF-8, handling errors. | Explain how text is written. |
| `walk-tree` | Setting root, walking the tree, processing each entry. | Explain directory traversal. |

Each region's boundaries should reflect a coherent task rather than an arbitrary number of lines.

If two code segments depend on the same helper, you have three options:

1. Repeat the needed helper inside each region so each slice is self-contained.
2. Put the helper into each complete example, accepting a little duplication.
3. Create a separate region for the helper and explain that readers must combine it with the main region.

For introductory docs or copy-paste examples, the first option is usually clearest. For advanced documentation, the third reduces duplication when the relationship between segments is clearly explained.

Avoid placing a single shared helper outside all regions and extracting individual methods without noting the dependency. The Javadoc output may look tidy yet lack enough context for readers to use.

## 9. Region Markers and Closing Rules

Basic marker pair:

```java
// @start region=read
var content = java.nio.file.Files.readString(path);
System.out.println(content);
// @end region=read
```

The name in `@end region=read` closes the region named `read`.

You can use an unnamed `@end` to close the most recently opened region without a closing marker:

```java
// @start region=read
var content = java.nio.file.Files.readString(path);
// @end
```

In files with multiple regions, use full names on both start and end. This helps readers identify marker pairs and lowers the risk of closing the wrong region during edits.

Practical guidelines:

- Spell names identically at both `@start` and `@end`.
- Never reuse one name for regions with different meanings.
- Place markers close to the selected code.
- Keep markers inside valid comments for the snippet's language.
- Do not insert explanatory prose inside marker regions if it does not belong to the example.
- After renaming a region, find and update every `{@snippet}` tag referencing it.

Markup comments do not appear in generated documentation. If a marker sits on the same line as source code, the code remains on that line while the markup comment is stripped during rendering.

## 10. Multiple Regions Do Not Have to Nest

Independent sequential regions are usually easiest to maintain:

```java
// @start region=first
class FirstExample {
    public static void main(String[] args) {
        System.out.println("First");
    }
}
// @end region=first

// @start region=second
class SecondExample {
    public static void main(String[] args) {
        System.out.println("Second");
    }
}
// @end region=second
```

Each marker pair has its own span and can be referenced independently.

Javadoc also supports nested and overlapping regions. However, overlapping regions are harder to read because boundaries no longer follow simple open/close nesting. If overlapping regions are truly needed, assign clear names to each region and use named end markers to identify exact pairs.

Example illustrating nested regions:

```java
// @start region=whole
class Example {
    // @start region=method
    void run() {
        System.out.println("Run");
    }
    // @end region=method
}
// @end region=whole
```

- Reference `whole` to display the entire class.
- Reference `method` to display just the method.

When selecting `method`, the enclosing class declaration is not automatically added. Decide whether an isolated method slice provides enough context for the learning goal.

## 11. Combining Regions with Markup Such as Highlight or Replace

Regions can select code segments while other markup tags adjust presentation.

Example:

```java
// @start region=normalize-highlight
final class NormalizeHighlightExample {
    public static void main(String[] args) {
        String input = "Cafe\u0301";
        String result = java.text.Normalizer.normalize(
            input,
            java.text.Normalizer.Form.NFC
        ); // @highlight substring="Normalizer.normalize" type=highlighted

        System.out.println(result);
    }
}
// @end region=normalize-highlight
```

The `@highlight` tag marks the API call to notice. Region markers define the span included in documentation; highlight determines what is emphasized inside that span.

You can use `@replace` to substitute part of the output, such as shortening a long value or swapping a placeholder. However, if the goal is a copyable, compilable example, keep source code valid and apply replacements only when their effect on the displayed example is clear.

Never use highlight or replace to obscure an essential dependency readers need to know. Presentation markup improves readability; it does not supply missing logic to a region.

## 12. Generating Javadoc and Verifying Extracted Regions

With the directory layout from Section 4, run from the project root:

```sh
javadoc -d build/docs -sourcepath src src/com/example/TextApi.java
```

Once the command finishes:

1. Open `build/docs/com/example/TextApi.html`.
2. Locate `TextApi`'s description.
3. Verify the first code block displays class `NormalizeExample`.
4. Verify the second code block displays class `GroupingExample`.
5. Confirm `@start` and `@end` markers do not appear in the code blocks.
6. Confirm the two segments do not bleed into each other or pull the wrong region.

If Javadoc cannot locate the file or region, re-check:

- Filename in the `file` attribute.
- `snippet-files` path under the matching package.
- Region value in the Javadoc tag.
- Marker pair in the external snippet file.
- `--snippet-path` option if using a custom snippet directory.

Javadoc's Standard Doclet processes and renders snippets; it **does not compile or execute snippet code**. Therefore, a successful doc build does not prove Java examples compile.

## 13. Compiling and Verifying Snippet Source Independently

The example file in Section 5 contains two package-private classes. You can compile the entire file:

```sh
mkdir -p build/snippet-classes
javac -d build/snippet-classes src/com/example/snippet-files/TextExamples.java
```

If the command completes without errors, the source file has valid syntax and types on your current JDK.

To verify each extracted region separately, copy each rendered code block into its own file:

```text
NormalizeExample.java
GroupingExample.java
```

Then compile:

```sh
javac NormalizeExample.java GroupingExample.java
```

Because each segment holds a complete class and uses fully qualified type names, no imports need to be copied from another segment.

In larger projects, external snippets can be integrated into automated testing. Steps typically include:

1. Locating the snippet file and region.
2. Extracting region contents.
3. Normalizing indentation if needed.
4. Compiling with `javac` or a build tool.
5. Running the example if runtime behavior needs verification.
6. Regenerating Javadoc and inspecting final output.

The Javadoc specification notes testing snippets with external tools; compiling and running code is not the Standard Doclet's responsibility.

## 14. When to Use `file` Attribute vs. `class` Attribute?

Two ways to reference external Java snippets:

| Reference Style | Example | When Appropriate |
| --- | --- | --- |
| `file` | `{@snippet file="TextExamples.java" region="normalize"}` | Pointing directly to a snippet file in `snippet-files` or `--snippet-path`. |
| `class` | `{@snippet class=ExternalExamples region=normalize}` | Referencing external Java source by class name `ExternalExamples`. |

Both work with regions. Choose one consistent style across a document so maintainers can locate sources easily.

For multi-region examples, `file` makes it clear that several tags share one file. If using `class`, ensure the external source actually declares a class with that name (e.g., `ExternalExamples`) and Javadoc can locate the source file along the source path. Do not use `class=TextExamples` for Section 5's illustration file because that file declares `NormalizeExample` and `GroupingExample`, not a `TextExamples` class.

## 15. Common Region-Organization Mistakes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Javadoc fails to show expected content | Tag selects wrong region name. | Compare `region` attribute carefully with markers. |
| Snippet contains too few lines | Region wraps only the API call. | Widen the region to include declarations, inputs, and needed helpers. |
| Snippet references undeclared variables | Variables lie outside the extracted region. | Move initialization inside the region or explain outer context clearly. |
| Snippet uses unresolved types | Imports sit outside the region. | Use fully qualified names or place imports inside the example's scope. |
| Markers appear inside the code block | Comment is not recognized as valid markup. | Check comment syntax and tag spelling. |
| A region grabs the wrong code | Closing marker has mismatched name or wrong position. | Use `@start region=name` and `@end region=name` pairs. |
| Renaming a region breaks snippets | Javadoc tags still reference the old name. | Update every reference site and regenerate Javadoc. |
| Two snippets mix contents | Region boundaries overlap or sit in the wrong place. | Use independent, uniquely named regions; overlap only when genuinely needed. |
| Javadoc succeeds yet code fails to compile | Standard Doclet does not compile snippets. | Compile snippet sources separately with `javac` or a build tool. |
| Build tool mishandles `snippet-files` | Build tool mistakes the directory for package source. | Place snippets in a separate directory and pass `--snippet-path`. |
| Snippet renders yet lacks helpers | Helpers lie outside the region. | Duplicate helpers, inline them into examples, or document dependencies clearly. |
| Snippet is too long and hard to read | One region serves multiple unrelated goals. | Split into separate regions by task. |

## 16. Workflow for Designing a Maintainable Multi-Region File

When starting a set of API examples:

1. List the operations readers need to understand.
2. Assign one region per operation or tightly coupled group of operations.
3. Write each region with inputs, data types, API calls, and needed output.
4. Check that the region reads independently without seeing outside lines.
5. Name regions by purpose, avoiding generic names like `part1` or `sample2`.
6. Reference the same file via multiple `{@snippet}` tags.
7. Build Javadoc and inspect every extracted code block.
8. Compile examples with `javac` or a build tool.
9. Update both snippet source and referencing tags together when renaming regions.
10. Re-run Javadoc and compilation checks after any change affecting boundaries.

You can use a short review checklist:

- [ ] Every region has a clear, descriptive name.
- [ ] Every start marker has a matching end marker.
- [ ] No region accidentally pulls in the next example.
- [ ] Each slice carries enough context for the learning objective.
- [ ] Required imports or dependent types are provided.
- [ ] Every Javadoc tag references the right filename and region.
- [ ] Javadoc output has been visually inspected.
- [ ] Snippet source has been compiled or tested independently.

## 17. Self-Check Exercises

1. Create an external snippet file with two regions named `first` and `second`.
2. Write two `{@snippet file="..." region="..."}` tags to display each region in the same documentation comment.
3. Put a complete class inside each region and verify each segment can be copied independently.
4. Try placing a helper outside the region. Observe how the snippet loses context.
5. Move the helper inside the region and rebuild Javadoc.
6. Try using fully qualified class names to remove reliance on external imports.
7. Nest one region inside another and compare output when referencing the outer vs. inner region.
8. Rename a region while leaving the old referencing tag unchanged. Observe the diagnostic when building Javadoc.
9. Compile the external snippet file with `javac`. Then try compiling each extracted slice individually.
10. Move the snippet file to a separate directory and build Javadoc with `--snippet-path`.
11. Combine `@highlight` inside a region and check the highlighted code in HTML.
12. Explain why a successful Javadoc build does not imply all snippets compile or run.

**Completion criteria:** you can organize multiple named regions in one external snippet file, reference each from Javadoc, design boundaries that preserve context, distinguish snippet extraction from snippet compilation, and verify output with Javadoc and `javac`.

## 18. References

- [Oracle Java SE 26 — Documentation Comment Specification, snippet](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/doc-comment-spec.html): `{@snippet}` syntax, external snippets, `file`/`class`, `snippet-files` placement, `--snippet-path`, markup comments, and regions.
- [Oracle — Programmer's Guide to Snippets](https://docs.oracle.com/en/java/javase/26/javadoc/snippets.html): guide to inline/external snippets, named regions, multiple regions per file, nested/overlapping regions, and testing snippets.
- [JEP 413 — Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): introduces the snippet feature in Javadoc starting in JDK 18.
- [Oracle Java SE 26 — The javadoc Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javadoc.html): Javadoc tool options, including snippet search paths.
