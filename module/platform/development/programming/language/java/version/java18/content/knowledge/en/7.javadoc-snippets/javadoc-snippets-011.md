# External Snippets with class: Referencing Java Source Files by Class Name

## 1. Objectives and Context

JEP 413 added the `{@snippet ...}` tag to Javadoc starting in **JDK 18**. This feature continues to be supported on modern JDKs, helping API documentation present code examples that can be reused, region-selected, and verified separately. With external snippets, content resides in a Java source file outside the documentation comment. The `class` attribute lets you reference that file by class name.

This lesson focuses on how to use `class` so the Standard Doclet locates the right Java file, how to organize directories, how to select `region`s, and how to test examples. After this lesson, you will be able to:

- Explain how `class` points to an external Java source.
- Write `{@snippet class=HelloWorld}` and identify the corresponding file.
- Organize sources in `snippet-files` in the same package as the class holding the Javadoc comment.
- Use `--snippet-path` when storing snippet sources in a separate directory tree.
- Combine `class` with `region` and markup comments.
- Distinguish referencing by class name from referencing by path with `file`.
- Compile/run examples independently and inspect Javadoc-generated HTML.

This lesson belongs to the **Javadoc snippet** chapter of module `JAVA_VERSION_JAVA18`. The module covers Java 18 changes that remain valuable on modern JDKs; `{@snippet}` is an API documentation feature introduced in JDK 18, not a runtime API used in applications.

## 2. class References a Java Source File

An external snippet can reference its source by class name:

~~~java
/**
 * Illustrative program:
 *
 * {@snippet class=HelloWorld}
 */
public class Main {
}
~~~

The Standard Doclet uses the `class` value to locate the Java file with the matching name. In the example above, the source file is `HelloWorld.java` inside the configured snippet location.

This is a mechanism for **finding a source file to extract text**, not looking up a compiled class on the classpath. Javadoc does not load the class, use reflection, or execute `main` when processing `class=HelloWorld`. The `.java` file can be compiled separately if you want to verify the example.

Example file contents:

~~~java
public class HelloWorld {
    /**
     * Hello World program.
     */
    public static void main(String... args) {
        System.out.println("Hello, World!");
    }
}
~~~

An external snippet tag needs no colon, newline, or inline body. The Standard Doclet reads the source file, processes any markup, and renders the content in HTML.

### Basic Naming Rules

In standard usage illustrated by Javadoc documentation:

- `class` takes a Java class name, such as `HelloWorld`.
- The corresponding source file is named `HelloWorld.java`.
- Do not include the `.java` extension in the `class` value.
- Do not put directory paths inside `class`; file location is resolved via the snippet directory structure.
- The class name should be a clear top-level class name matching the filename.

Examples:

| Attribute | Corresponding Source File |
| --- | --- |
| `class=HelloWorld` | `HelloWorld.java` |
| `class=ExternalSnippets` | `ExternalSnippets.java` |
| `class=OrderExamples` | `OrderExamples.java` |

Use simple class names as shown in the Standard Doclet guide. If you need to specify a path directly or reference a non-Java file, use `file`.

## 3. Placing Files in package-local snippet-files

The default convention creates a `snippet-files` directory inside the package directory containing the source file with the `{@snippet}` comment.

For example, the documented class is `p.Main`:

~~~text
src/
└── p/
    ├── Main.java
    └── snippet-files/
        └── HelloWorld.java
~~~

In `src/p/Main.java`:

~~~java
package p;

/**
 * Example program:
 *
 * {@snippet class=HelloWorld}
 */
public class Main {
}
~~~

In `src/p/snippet-files/HelloWorld.java`:

~~~java
public class HelloWorld {
    public static void main(String... args) {
        System.out.println("Hello, World!");
    }
}
~~~

Here:

- `Main.java` is the source file holding the Javadoc comment.
- `snippet-files` is the directory dedicated to snippet files for package `p`.
- `HelloWorld.java` is the Java file referenced by `class=HelloWorld`.
- The directory name `snippet-files` is a Standard Doclet convention, not a Java package name.

The Standard Doclet finds the source automatically under this layout. With the default structure, no extra snippet search option is needed.

### Different Packages Have Their Own snippet-files

If documentation spans multiple packages, each package can have its own snippet directory next to that package's sources:

~~~text
src/
├── p/
│   ├── Main.java
│   └── snippet-files/
│       └── HelloWorld.java
└── q/
    ├── OrderService.java
    └── snippet-files/
        └── OrderExamples.java
~~~

Comments in `p.Main` can reference `class=HelloWorld`; comments in `q.OrderService` can reference `class=OrderExamples`. Keeping files per package stores example sources right next to the docs that use them and eases maintenance.

## 4. Using --snippet-path When Local Folders Cannot Be Used

Some build systems do not handle `snippet-files` directories inside package source trees well. They may mistakenly scan the folder as part of the package hierarchy. In that case, move snippet files into a separate directory tree and pass the search root via `--snippet-path`.

Example:

~~~text
project/
├── src/
│   └── p/
│       └── Main.java
└── snippet-files/
    └── HelloWorld.java
~~~

The tag in `Main.java` still references by class name:

~~~java
package p;

/**
 * Example:
 *
 * {@snippet class=HelloWorld}
 */
public class Main {
}
~~~

Generate documentation from the project root directory:

~~~sh
javadoc --snippet-path snippet-files -d build/docs -sourcepath src p
~~~

In this command:

- `-sourcepath src` helps Javadoc find sources of package `p`.
- `--snippet-path snippet-files` adds the search directory for external snippets.
- `class=HelloWorld` remains the source class name; it does not turn into a path `snippet-files/HelloWorld.java`.

The `--snippet-path` value is the snippet search root directory. When using this option, organize sources according to the layout expected by the Standard Doclet and verify with your project's actual Javadoc command.

### Do Not Use Personal Machine Paths

Avoid embedding absolute paths like `C:\Users\...\HelloWorld.java` in documentation. `class` does not take a path parameter. Store files in the repository inside `snippet-files` or a configured search directory so both developer machines and CI find the sources.

## 5. class and file Solve Two Different Needs

The Standard Doclet offers two ways to identify an external source:

| Attribute | Reference Style | Scope |
| --- | --- | --- |
| `class` | Java class name, e.g., `class=HelloWorld` | Java source file with the matching name. |
| `file` | Relative path, e.g., `file="samples/response.json"` | Java sources and other structured text such as Properties, JSON, XML, HTML, or plain text. |

Use `class` when:

- The example is organized as a Java file with a clear class name.
- You want to reference the source by class name rather than file path.
- The file can be compiled/run standalone or used in a Java test suite.
- Class names and file names follow consistent project conventions.

Use `file` when:

- Content is not Java, such as `application.properties` or `response.json`.
- You want to specify an explicit relative path.
- The filename does not fit referencing by class name.
- You need to reference a text resource without a class declaration.

Example:

~~~java
/**
 * Java source:
 * {@snippet class=HelloWorld}
 *
 * Configuration data:
 * {@snippet file="application.properties"}
 *
 * JSON response:
 * {@snippet file="samples/response.json"}
 */
~~~

Do not use `class` as a substitute for `file` when content is not a Java file. Conversely, `file` can still reference Java sources whenever you prefer an explicit path.

## 6. Extracting Regions Using class and region

A Java file can contain multiple examples. If you only want to show part of it, combine `region` with `class`.

Tag in Javadoc:

~~~java
/**
 * Request handling:
 *
 * {@snippet class=OrderExamples region=validate-order}
 */
~~~

File `snippet-files/OrderExamples.java`:

~~~java
public class OrderExamples {
    public static void main(String[] args) {
        // @start region=validate-order
        int quantity = 3;
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        // @end region=validate-order
    }
}
~~~

The Standard Doclet puts only the content inside `validate-order` into the snippet. The `@start` and `@end` lines are markup comments and do not appear in the displayed code.

One file can define multiple regions for reuse:

~~~java
public class OrderExamples {
    public static void main(String[] args) {
        // @start region=validate-order
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        // @end region=validate-order

        // @start region=create-order
        String orderId = OrderService.create("customer-42");
        System.out.println(orderId);
        // @end region=create-order
    }
}
~~~

Corresponding tags:

~~~java
/**
 * Data validation:
 * {@snippet class=OrderExamples region=validate-order}
 *
 * Order creation:
 * {@snippet class=OrderExamples region=create-order}
 */
~~~

Use descriptive region names like `validate-order`, `create-order`, or `serialize-response`. Region names must match between the `region` attribute and the `@start`/`@end` markup.

### Nested and Overlapping Regions

The Standard Doclet supports nested regions. Overlapping but non-nested regions must be named to pair the right start and end markers. When multiple snippets share one file, clear region names prevent picking the wrong code block.

Do not reuse the same region name for unrelated blocks if doing so makes it unclear which section a tag extracts. Whenever you rename a region in the source file, update every `region` attribute referencing the old name.

## 7. Markup Comments in Source Files Referenced by class

Markup comments are single-line comments in the snippet's language containing directives such as `@highlight`, `@link`, `@replace`, `@start`, and `@end`. For Java, they are typically written using `//` comments.

Example:

~~~java
public class HelloWorld {
    public static void main(String... args) {
        System.out.println("Hello, World!"); // @highlight substring="Hello"
    }
}
~~~

Tag:

~~~java
{@snippet class=HelloWorld}
~~~

Markup comments are processed by the Standard Doclet and removed from the displayed content. The statement remains, with `Hello` highlighted.

A markup comment can also be placed on its own line ending with a colon so the directive applies to the next line:

~~~java
// @highlight substring="println" :
System.out.println("Hello, World!");
~~~

### Markup Does Not Replace Java Testing

Markup only controls presentation. `@highlight` does not verify that a method exists; `@link` creates a doc link; `@replace` changes displayed text. They do not compile, run, or verify the code's contract.

If an example uses a specific API, ensure imports, class names, method signatures, and expected outputs match the JDK or library version used by your project.

## 8. Complete Example: Referencing HelloWorld with class

Project structure:

~~~text
project/
└── src/
    └── p/
        ├── Main.java
        └── snippet-files/
            └── HelloWorld.java
~~~

File `src/p/Main.java`:

~~~java
package p;

/**
 * Sample program.
 *
 * {@snippet class=HelloWorld}
 */
public class Main {
}
~~~

File `src/p/snippet-files/HelloWorld.java`:

~~~java
public class HelloWorld {
    /**
     * Prints a greeting to standard output.
     */
    public static void main(String... args) {
        System.out.println("Hello, World!");
    }
}
~~~

Generate Javadoc from the project root directory:

~~~sh
javadoc -d build/docs -sourcepath src p
~~~

The Standard Doclet locates `HelloWorld.java` in the corresponding `snippet-files` folder and embeds its content in `p.Main`'s documentation page.

You can compile the snippet file separately:

~~~sh
javac -d build/classes src/p/snippet-files/HelloWorld.java
~~~

Because `HelloWorld` here declares no package, you can run:

~~~sh
java -cp build/classes HelloWorld
~~~

Output:

~~~text
Hello, World!
~~~

This example illustrates a standalone source file. In real projects, if a snippet depends on application classes or packages, configure appropriate packages, imports, and classpaths and compile through your build setup.

## 9. Checklist for Verifying class References

When a snippet cannot be found or displays incorrectly, check in order:

1. **Identify the class holding the Javadoc comment:** e.g., `p.Main`.
2. **Identify the snippet root directory:** defaults to `snippet-files` under the package directory of the source containing the tag.
3. **Check the class name:** `class=HelloWorld` must correspond to `HelloWorld.java`.
4. **Check search scope:** if the file lives in a separate tree, pass `--snippet-path` properly.
5. **Check the region:** if using `region`, the name must match `@start region=...` and `@end region=...`.
6. **Regenerate Javadoc:** use the same sourcepath and snippet path as the real build.
7. **Inspect HTML:** confirm the code block has the right content, region, and processed markup comments.
8. **Compile/run separately:** use `javac` and `java` to verify the Java example if it is meant to be executable.

### Common Errors

| Symptom | Cause | Fix |
| --- | --- | --- |
| Javadoc cannot find the class snippet. | File is not in the right package's `snippet-files` or is outside `--snippet-path`. | Check source location and search root configuration. |
| `class=HelloWorld` cannot find the file. | Class name and filename do not match. | Use the top-level class name matching the Java filename. |
| `class=HelloWorld.java` fails. | The `class` attribute expects a class name, not a filename with extension. | Use `class=HelloWorld`. |
| Path written inside `class` is not found. | `class` is not a path attribute. | Use `file` when specifying a relative path. |
| JSON/Properties file fails when referenced with `class`. | Content is not Java source with a class name. | Use `file`. |
| Wrong code slice displayed. | `region` name mismatch or invalid markup pair. | Check `@start`, `@end`, and the `region` attribute. |
| Snippet renders but fails to compile. | Javadoc only reads and displays source. | Compile/run the file separately with proper dependencies and classpath. |
| Build tool scans the snippet directory by mistake. | Tool treats `snippet-files` as a package source. | Use a separate directory tree and `--snippet-path`. |

## 10. Hands-On Practice

### Exercise 1: Create a Basic class Reference

Create documented class `p.Main` and `snippet-files/HelloWorld.java`. Add `{@snippet class=HelloWorld}` to the Javadoc. Generate documentation and confirm the entire source class is displayed.

### Exercise 2: Extract the main Region

In `HelloWorld.java`, mark a `main` region around the `main` method with `@start region=main` and `@end region=main`. Replace the tag with `{@snippet class=HelloWorld region=main}`. Verify only the region content remains.

### Exercise 3: Switch to --snippet-path

Move the snippet source file outside the package tree. Configure the search root with `--snippet-path` and regenerate Javadoc. Keep the class-name reference and confirm the Standard Doclet still finds the file.

### Exercise 4: Compare class and file

For `HelloWorld.java`, try both `class=HelloWorld` and `file="HelloWorld.java"`. Note the difference in how the source is specified. Then create `response.json` and reference it with `file`; explain why `class` is not used for JSON.

### Exercise 5: Verify Behavior

Add a result check inside the `main` region, such as comparing output or throwing `AssertionError` if the value is wrong. Compile and run the file with `javac`/`java`. Change the expected value to observe the test failure, and explain why the Javadoc build step did not detect that mismatch.

**Self-check:** `class` value is a class name; corresponding file has `.java` extension; snippet location is valid; regions match; Javadoc generates HTML cleanly; examples are compiled/run separately when needed.

## 11. Key Takeaways

- **`class` references Java source by class name.** For example, `class=HelloWorld` looks up `HelloWorld.java` in the configured snippet location.
- **`snippet-files` is the default package-local location.** Place this folder next to the source containing the Javadoc comment.
- **`--snippet-path` adds search roots.** Use it when your build system cannot use local `snippet-files` folders.
- **`region` selects part of a Java file.** Use `@start` and `@end` to mark named regions.
- **`class` differs from `file`.** `class` is for Java sources by class name; `file` takes relative paths and supports non-Java content.
- **Javadoc does not compile or run snippets.** Verify separately with the appropriate compiler, runtime, and tests.
- **Keep example sources in the repository and use relative paths.** A stable layout ensures docs build reliably on other machines and in CI.

## Official References

- [OpenJDK – JEP 413: Code Snippets in Java API Documentation](https://openjdk.org/jeps/413).
- [Oracle – JDK 26 Javadoc Snippets Guide, External Snippets and Basic External Snippet](https://docs.oracle.com/en/java/javase/26/javadoc/snippets.html).
- [Oracle – JDK 26 Documentation Comment Specification, External snippets](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/doc-comment-spec.html).
- [Oracle – JDK 26 The javadoc Command, --snippet-path option](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javadoc.html).
