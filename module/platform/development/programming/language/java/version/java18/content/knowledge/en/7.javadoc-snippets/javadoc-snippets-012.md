# Package-Level snippet-files Directory and Distinguishing It from doc-files

## 1. Objectives and Context

JEP 413 added the `{@snippet ...}` tag to Javadoc starting in **JDK 18**. This feature continues to be supported on modern JDKs, allowing API docs to pull examples from external files, select code regions, and apply markup comments. When using external snippets, where files are stored matters: the Standard Doclet must know which files are snippet sources to process and which are documentation resources to copy into the site.

Two similarly named directories serve different purposes:

- `snippet-files` holds **source content for `{@snippet}` tags**. Javadoc locates and processes files here to build code blocks in HTML.
- `doc-files` holds **auxiliary package documentation and resources**, such as images, HTML/Markdown pages, and files linked from Javadoc content.

After this lesson, you will be able to:

- Place both directories properly alongside package sources.
- Explain how the Standard Doclet locates external snippets in `snippet-files`.
- Distinguish Javadoc's snippet processing from copying `doc-files` resources into the documentation site.
- Use `--snippet-path` when a build tool cannot handle local snippet directories.
- Pick `file`, `class`, and `region` matching the content source.
- Verify links, images, and snippets after running Javadoc.

This lesson belongs to the **Javadoc snippet** chapter of module `JAVA_VERSION_JAVA18`. Its content focuses strictly on documentation source organization still applicable on modern JDKs; both `snippet-files` and `doc-files` are Standard Doclet mechanisms, not application runtime APIs.

## 2. Two Directories Alongside Package Sources

Suppose package `p` has class `Main` with Javadoc comments. Typical directory structure:

~~~text
src/
└── p/
    ├── Main.java
    ├── doc-files/
    │   ├── architecture.png
    │   └── usage.html
    └── snippet-files/
        ├── Snippets.java
        └── application.properties
~~~

Both directories sit under package `p`, at the same level as `Main.java`:

- `doc-files/architecture.png` is an image used in documentation pages.
- `doc-files/usage.html` is an auxiliary document that can be included in the Javadoc website.
- `snippet-files/Snippets.java` is a Java source for snippet tags to reference via `class`.
- `snippet-files/application.properties` is a configuration source for snippet tags to reference via `file`.

Being siblings does not make the two directories interchangeable. The Standard Doclet uses directory names to decide how to handle their contents.

## 3. snippet-files: Source for External Snippets

`snippet-files` is the default search directory for external snippets inside a package. When a Javadoc comment on a class in package `p` uses `{@snippet}`, the Standard Doclet can find external files under `p/snippet-files` without adding `--snippet-path`, provided Javadoc knows the corresponding source path.

Example in `src/p/Main.java`:

~~~java
package p;

/**
 * Data reading example:
 *
 * {@snippet class=Snippets region=read-file}
 *
 * Server configuration:
 *
 * {@snippet file="application.properties" region=server}
 */
public class Main {
}
~~~

Java source at `src/p/snippet-files/Snippets.java`:

~~~java
package p;

import java.nio.file.Files;
import java.nio.file.Path;

public class Snippets {
    public static void main(String[] args) throws Exception {
        // @start region=read-file
        String content = Files.readString(Path.of("input.txt"));
        System.out.println(content);
        // @end region=read-file
    }
}
~~~

Configuration file at `src/p/snippet-files/application.properties`:

~~~properties
# @start region=server
server.port=8080
server.host=localhost
# @end region=server
~~~

In the two tags above:

- `class=Snippets` instructs the Standard Doclet to pull content from the Java source `Snippets.java`.
- `file="application.properties"` specifies the Properties file as a relative path from the snippet root.
- `region` limits which part of the content is displayed.
- `@start` and `@end` comments are processed as markup; they do not appear in the resulting code block.

The Standard Doclet reads and processes these files to construct snippets inside HTML pages. This is not a raw folder copy like auxiliary resources.

### One Package Can Hold Many Snippet Files

You can store multiple Java sources and multiple text formats in the same directory:

~~~text
p/
├── Main.java
└── snippet-files/
    ├── Snippets.java
    ├── ExternalExamples.java
    ├── application.properties
    ├── response.json
    └── sql/
        └── find-orders.sql
~~~

`{@snippet class=...}` is for Java sources identified by class name. For Properties, JSON, SQL, or other text, use `file` with the proper relative path. One file can define multiple regions for reuse across different documentation sections.

## 4. doc-files: Auxiliary Documentation and Resources

`doc-files` is for supplementary resources used in package or class documentation pages. Common examples:

- Images, architecture diagrams, screenshots.
- HTML or Markdown pages providing explanations longer than API comments.
- Text files, downloadable examples, or reference documents linked from Javadoc pages.
- Static assets referenced by Javadoc content.

On modern JDKs, the Standard Doclet supports supplementary package documentation in `doc-files`, including HTML and Markdown files. Resources like images can be referenced from comments using relative paths.

Example `Main.java`:

~~~java
package p;

/**
 * Architecture overview:
 *
 * <img src="doc-files/architecture.png" alt="Package p architecture diagram">
 *
 * See also <a href="doc-files/usage.html">usage guide</a>.
 */
public class Main {
}
~~~

When generating documentation, the path `doc-files/architecture.png` points to the resource placed under the package's corresponding `doc-files` directory. Javadoc keeps the resource at the corresponding location in the output tree so HTML links resolve cleanly.

### doc-files Is Not a Default Snippet Source

Suppose `application.properties` is placed at:

~~~text
src/p/doc-files/application.properties
~~~

The following tag does not automatically make `doc-files` a lookup location for external snippets:

~~~java
{@snippet file="application.properties"}
~~~

The `file` attribute resolves against the snippet root: the package's `snippet-files` directory or a directory configured with `--snippet-path`. `doc-files` has a different role and does not automatically become part of the snippet search path.

If the same content must appear both as a processed snippet and as a downloadable/directly openable resource file, clearly separate the two uses. Put the snippet source in `snippet-files` or a snippet path; put the distributed resource copy in `doc-files` and link to it. You can automate syncing the two copies with your project's build tool.

## 5. Direct Comparison: snippet-files vs. doc-files

| Criterion | `snippet-files` | `doc-files` |
| --- | --- | --- |
| Purpose | Supplies sources for `{@snippet}` tags. | Supplies auxiliary docs and resources for the Javadoc website. |
| How referenced | `file` or `class` inside a snippet tag. | Relative URL in HTML, e.g., `doc-files/architecture.png`. |
| Standard Doclet processing | Reads content, extracts regions, processes markup, builds snippets. | Places resources in output tree; HTML/Markdown can serve as extra docs per Standard Doclet rules. |
| Typical contents | Java, Properties, JSON, XML, SQL, structured text. | Images, diagrams, HTML/Markdown pages, auxiliary files. |
| Supports snippet regions/markup? | Yes, using markup syntax matching the source language. | Not automatically; files are not treated as external snippets merely by being in this folder. |
| Dedicated search option | `--snippet-path` can specify another snippet root. | Follows package `doc-files` structure and Standard Doclet auxiliary doc rules. |
| Output | Snippet content embedded in API pages. | Supplementary resource or page with its own URL in the documentation site. |

A simple mnemonic: **snippet-files is where Javadoc reads examples to build snippets; doc-files is where docs and assets live for the Javadoc website to serve.**

## 6. Configuring Source Path and Snippet Path

To find local `snippet-files`, Javadoc must know where package sources live. Example from the project root:

~~~sh
javadoc -sourcepath src -d build/docs p
~~~

With `src/p/snippet-files`, the Standard Doclet finds snippet files corresponding to the package. No `--snippet-path` is needed in this default layout.

If a build tool mishandles local `snippet-files`, move snippet sources into a separate directory tree:

~~~text
project/
├── src/
│   └── p/
│       └── Main.java
└── snippets/
    ├── Snippets.java
    └── application.properties
~~~

Then specify the search root:

~~~sh
javadoc -sourcepath src --snippet-path snippets -d build/docs p
~~~

In this case, `file` and `class` still reference by filename/class name relative to the snippet root. `--snippet-path` adds a lookup location for external snippets; it does not replace `-sourcepath` used to locate sources of the documented package.

### Why Do Some Build Tools Have Trouble with snippet-files?

The name `snippet-files` contains a hyphen and is therefore not a valid Java identifier. Some build tools may scan this folder as if it were a subpackage directory of the enclosing package. When that happens, the tool can report errors or misprocess the source tree.

Oracle documentation notes this case and recommends using a separate snippet directory with `--snippet-path` if local folders cannot be used. This is an issue with how a build tool classifies source trees; `snippet-files` itself remains the default layout supported by the Standard Doclet.

### Multi-Module Projects

In modular Java projects, source path configuration may require `--module-source-path` instead of `-sourcepath`, depending on source layout. Even so, the distinction stays the same: `doc-files` holds package doc resources, while external snippets are found in the default snippet root or via `--snippet-path`. Check your build's actual Javadoc command.

## 7. Complete Example Using Both Directories

Structure:

~~~text
project/
└── src/
    └── p/
        ├── Main.java
        ├── doc-files/
        │   ├── architecture.png
        │   └── usage.html
        └── snippet-files/
            ├── Snippets.java
            └── application.properties
~~~

File `src/p/Main.java`:

~~~java
package p;

/**
 * Documentation for class Main.
 *
 * <p>Diagram:
 * <img src="doc-files/architecture.png" alt="Architecture diagram">
 *
 * <p>Detailed guide:
 * <a href="doc-files/usage.html">Open usage guide</a>.
 *
 * <p>Java example:
 * {@snippet class=Snippets region=load}
 *
 * <p>Server configuration:
 * {@snippet file="application.properties" region=server}
 */
public class Main {
}
~~~

File `src/p/snippet-files/Snippets.java`:

~~~java
package p;

import java.nio.file.Files;
import java.nio.file.Path;

public class Snippets {
    public static void main(String[] args) throws Exception {
        // @start region=load
        String content = Files.readString(Path.of("input.txt"));
        System.out.println(content);
        // @end region=load
    }
}
~~~

File `src/p/snippet-files/application.properties`:

~~~properties
# @start region=server
server.port=8080
server.host=localhost
# @end region=server
~~~

Generate docs from the project root directory:

~~~sh
javadoc -sourcepath src -d build/docs p
~~~

After running, verify:

- `build/docs/p/Main.html` displays the diagram from `doc-files/architecture.png`.
- The guide link opens `doc-files/usage.html`.
- The Java snippet displays only region `load`.
- The Properties snippet displays only region `server`.
- `@start` and `@end` markup comments do not appear in the snippets.

This example shows both directories coexisting in one package and serving distinct roles on the same documentation page.

## 8. Workflow for Choosing the Right Directory

Before adding a file to the source tree, determine how documentation will use it:

1. **Want content rendered as a processed code block?** Put the source in `snippet-files` or a snippet root configured with `--snippet-path`.
2. **Want an image, guide page, or resource with its own URL?** Put the resource in `doc-files`.
3. **Want to extract part of a source?** Place region markup in an external snippet and reference it via `region`.
4. **Want the same content both as a snippet and as a direct download?** Maintain both a snippet source and a distributed asset; automate synchronization via your build tool.
5. **Build tool misscans `snippet-files` as a package?** Move snippets to a separate tree and use `--snippet-path`.
6. **Multi-module project?** Check sourcepath/module-source-path and snippet path in the build's Javadoc invocation.
7. **Reproducible CI builds:** use relative paths, verify files exist, and keep all required sources in the repository.

## 9. Common Errors

| Symptom | Cause | Fix |
| --- | --- | --- |
| `{@snippet file=...}` fails to find a file in `doc-files`. | `doc-files` is not a default snippet root. | Move the file to `snippet-files` or configure its folder with `--snippet-path`. |
| Image does not appear on the Javadoc page. | URL path does not match the asset in `doc-files` or has wrong letter casing. | Check file location and relative path from the HTML page. |
| Snippet file treated as a package by build tool. | Tool misscans `snippet-files` inside the source tree. | Use a separate snippet root and `--snippet-path`. |
| Snippet displays the entire file. | Missing `region` attribute or mismatched region name. | Add matching `@start`/`@end` markers and `region` attribute. |
| Markup comment appears in displayed code. | Comment syntax invalid for format or unrecognized directive. | Use language-appropriate markup comments and verify tag syntax. |
| HTML page in `doc-files` fails to link properly. | Used a URL assuming the file sits next to the API page instead of under `doc-files`. | Use the proper `doc-files/...` relative path. |
| Javadoc finds sources but not snippets. | Source path is right, but snippet root is unconfigured or in the wrong package. | Check `snippet-files` or `--snippet-path`. |

## 10. Hands-On Practice

### Exercise 1: Classify Files

Choose the right directory for each file and explain why:

- `architecture.png` embedded in an API page.
- `usage.html` as a supplementary setup guide.
- `Snippets.java` containing examples with `region`s.
- `application.properties` displayed with `{@snippet}`.
- `response.json` needing a named region extracted.

**Hint:** the first two resources belong in `doc-files`; the last three sources belong in `snippet-files` or a separate snippet root.

### Exercise 2: Fix a Snippet Path

Place `application.properties` inside `src/p/doc-files` and try referencing it with `{@snippet file="application.properties"}`. Observe the lookup behavior. Then move it to `src/p/snippet-files` or configure its directory via `--snippet-path` and regenerate Javadoc.

### Exercise 3: Use Both Directories

Create package `p` with `Main.java`, an image in `doc-files`, and `Snippets.java` in `snippet-files`. In Javadoc, embed the image with HTML and reference the source with `{@snippet class=Snippets}`. Generate documentation and check both outputs.

### Exercise 4: Handle Build Tool Conflicts

If a build tool misscans `snippet-files` as a package, move files to a `snippets` directory outside the source tree. Run Javadoc with `--snippet-path snippets`. Explain why `-sourcepath` and `--snippet-path` solve two different lookup tasks.

**Self-check:** know where both directories live; do not treat `doc-files` as a default snippet root; distinguish linked assets from processed snippet content; generated Javadoc and verified URLs, images, and code regions.

## 11. Key Takeaways

- **`snippet-files` is for external snippets.** The Standard Doclet reads files, processes markup, and renders code blocks in API pages.
- **`doc-files` is for auxiliary docs and resources.** Images, HTML/Markdown pages, and linked assets are organized under this folder.
- **Both directories typically sit next to sources of the same package**, yet are not interchangeable.
- **`file` and `class` search inside snippet roots**, not automatically inside `doc-files`.
- **`--snippet-path` provides a separate snippet root** when build tools cannot handle package-local folders.
- **`-sourcepath` locates package sources; `--snippet-path` locates external snippets.** Both options serve distinct purposes.
- **Inspect generated HTML.** Asset paths, images, supplementary pages, and snippet content should all be verified after running Javadoc.

## Official References

- [Oracle – JDK 26 Javadoc Snippets Guide, External Snippets section](https://docs.oracle.com/en/java/javase/26/javadoc/snippets.html).
- [Oracle – JDK 26 Documentation Comment Specification, External snippets and package docs in doc-files](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/doc-comment-spec.html).
- [Oracle – JDK 26 JavaDoc Guide, External Snippets chapter](https://docs.oracle.com/en/java/javase/26/javadoc/javadoc-guide.pdf).
- [Oracle – JDK 26 The javadoc Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javadoc.html).
