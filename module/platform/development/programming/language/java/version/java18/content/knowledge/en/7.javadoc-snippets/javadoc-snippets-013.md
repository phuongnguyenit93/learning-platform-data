# Configuring --snippet-path When Examples Live in a Standalone Source Tree

## 1. Objectives and Context

JEP 413 added the `{@snippet ...}` tag to Javadoc starting in **JDK 18**. This feature continues to be supported by the Standard Doclet on modern JDKs. With external snippets, example content is stored in separate files instead of directly inside documentation comments. By default, these files can sit inside a package's `snippet-files` folder. When project layout or build tools make that inconvenient, move examples to an independent directory tree and declare the search root via `--snippet-path`.

This lesson focuses on a setup with two separate trees:

- A `src` tree containing the API classes to document.
- A `snippet-src` tree containing Java examples, configuration files, or data to display in snippets.

After this lesson, you will be able to:

- Explain why separating the snippet tree from the API source tree is sometimes needed.
- Configure `--snippet-path` so the Standard Doclet locates external files.
- Distinguish `--snippet-path` from `-sourcepath` and `--module-source-path`.
- Use `file` for relative paths and `class` for Java sources by class name.
- Combine multiple search directories, `region`s, and markup comments.
- Diagnose errors caused by paths, search order, or running builds from a different working directory.
- Verify examples with compilers/tests separately from Javadoc generation.

Scope covers only external snippet configuration that still applies on modern JDKs. `--snippet-path` is a Standard Doclet option used when invoking `javadoc`; it does not alter how Java applications resolve classes at runtime.

## 2. When Is an Independent Snippet Source Tree Needed?

The default layout places snippets alongside package sources:

~~~text
src/
└── p/
    ├── Main.java
    └── snippet-files/
        └── Snippets.java
~~~

This works nicely when the build tool recognizes the folder properly. However, some build tools scan `snippet-files` as part of the package tree, even though the folder name is not a valid Java identifier. When that happens, tools may fail, misclassify sources, or feed example files into main package compilation.

An independent snippet tree solves this situation:

~~~text
project/
├── src/
│   └── p/
│       └── Main.java
├── snippet-src/
│   ├── Snippets.java
│   └── config/
│       └── server.properties
└── build/
~~~

In this layout:

- `src/p/Main.java` holds the API and Javadoc comments.
- `snippet-src/Snippets.java` is a Java source used for external snippets.
- `snippet-src/config/server.properties` is a configuration source.
- `build/` is an example output location; Javadoc creates the output directory when run.

The key point is that `snippet-src` does not need to reside inside the API package tree. You only need to declare it as a snippet search root when running Javadoc.

## 3. What Does --snippet-path Do?

The `--snippet-path` option specifies one or more directories to search for files used in external snippets.

Syntax:

~~~sh
javadoc --snippet-path <snippetpathlist> ...
~~~

Example:

~~~sh
javadoc -sourcepath src --snippet-path snippet-src -d build/docs p
~~~

Meaning of each part:

| Component | Role |
| --- | --- |
| `-sourcepath src` | Tells Javadoc where to locate sources for package `p` to document. |
| `--snippet-path snippet-src` | Tells the Standard Doclet where to find external files referenced by snippet tags. |
| `-d build/docs` | Selects the destination directory for generated HTML. |
| `p` | Package to document. |

`--snippet-path` does not replace `-sourcepath`. The two options serve different input trees: one holds the documented API, while the other holds example content embedded into the docs.

If `--snippet-path` is omitted, Javadoc still searches for external snippets in package-local `snippet-files` directories. If files were moved to a standalone tree, the Standard Doclet cannot guess the new location; you must supply the search root.

## 4. Paths in the file Attribute Are Relative to the Snippet Root

When using `file`, the attribute value is a relative path from the searched snippet root directory.

With layout:

~~~text
snippet-src/
├── Snippets.java
└── config/
    └── server.properties
~~~

Corresponding tags:

~~~java
/**
 * Java example:
 *
 * {@snippet file="Snippets.java" region=regex}
 *
 * Server configuration:
 *
 * {@snippet file="config/server.properties" lang="properties" region=server}
 */
public class Main {
}
~~~

The Standard Doclet resolves:

- `Snippets.java` in `snippet-src/Snippets.java`.
- `config/server.properties` in `snippet-src/config/server.properties`.

Do not prepend `snippet-src/` to the `file` value because that folder itself is declared as the snippet root.

If you write `file="snippet-src/config/server.properties"` when the root is `snippet-src`, the path may resolve with a duplicated folder segment. Always think in terms of the rule: **the root is where searches begin; `file` is the relative path inside the root**.

### Use Forward Slashes in the file Attribute

Inside `file` paths, use forward slashes `/` as directory separators:

~~~java
{@snippet file="config/server.properties" lang=properties}
~~~

This style works across Windows, Linux, and macOS. Avoid personal machine absolute paths like `C:\work\project\snippet-src\...`. Relative paths inside the repository let Javadoc commands run cleanly on developer machines and CI.

## 5. Using class When the Standalone Source Is Java

For Java files, you can reference by `class` instead of `file`:

~~~java
/**
 * Regular expression validation example:
 *
 * {@snippet class=Snippets region=regex}
 */
public class Main {
}
~~~

If the snippet root contains `Snippets.java`, the Standard Doclet can find the Java source by class name. The basic example uses class name `HelloWorld` and file `HelloWorld.java`.

Choose `class` when:

- The source is a Java file with a clear class name.
- You prefer referencing by class name rather than file path.
- The example is structured as a standalone Java class.

Choose `file` when:

- The source is Properties, JSON, XML, HTML, or other structured text.
- You need an explicit relative path, including subdirectories.
- You want to reference a Java file by a specific path.

Example:

~~~java
/**
 * Java source by class name:
 * {@snippet class=Snippets}
 *
 * Configuration file by path:
 * {@snippet file="config/server.properties" lang=properties}
 */
~~~

Both `class` and `file` reference external snippets. Both use the snippet search root; do not confuse `class` with Javadoc loading a compiled class from the classpath. The Standard Doclet reads source code to extract content for display.

## 6. Complete Example with a Standalone snippet-src Tree

Project layout:

~~~text
project/
├── src/
│   └── p/
│       └── Main.java
├── snippet-src/
│   ├── Snippets.java
│   └── config/
│       └── server.properties
└── build/
~~~

File `src/p/Main.java`:

~~~java
package p;

/**
 * Regex test example:
 *
 * {@snippet class=Snippets region=regex}
 *
 * Server configuration:
 *
 * {@snippet file="config/server.properties" lang="properties" region=server}
 */
public class Main {
}
~~~

File `snippet-src/Snippets.java`:

~~~java
import java.util.regex.Pattern;

public class Snippets {
    public static void main(String... args) {
        // @start region=regex
        String regex = "a.*/b";
        boolean matches = Pattern.compile(regex)
                .matcher("a123/b")
                .matches();

        if (!matches) {
            throw new AssertionError("The pattern did not match");
        }
        // @end region=regex
    }
}
~~~

File `snippet-src/config/server.properties`:

~~~properties
# @start region=server
server.port=8080
server.host=localhost
server.timeout=5000
# @end region=server
~~~

Generate documentation from the project root directory:

~~~sh
javadoc -sourcepath src --snippet-path snippet-src -d build/docs p
~~~

This command performs two independent lookups:

1. Finds package `p` and class `Main` from `src`.
2. Finds `Snippets.java` and `config/server.properties` from `snippet-src` to process snippet tags.

The expected result is `build/docs/p/Main.html` containing two code blocks: region `regex` from the Java file and region `server` from the Properties file. `@start` and `@end` markup comments do not appear in the displayed content.

### Verifying the Java File Separately

Javadoc does not compile or run snippets. You can test the Java file with the compiler:

~~~sh
javac -d build/classes snippet-src/Snippets.java
java -cp build/classes Snippets
~~~

If the program exits normally, the regex example passed the assertion inside `main`. If Javadoc builds HTML cleanly yet the program fails to compile or run properly, those are two independent outcomes; fix the example source and re-test.

## 7. Multiple Snippet Search Root Directories

`--snippet-path` accepts a list of directories. Paths in the list are separated by the **operating system's path separator**:

| Operating System | Separator | Example |
| --- | --- | --- |
| Windows | Semicolon `;` | `snippets;shared-snippets` |
| Linux/macOS | Colon `:` | `snippets:shared-snippets` |

Windows PowerShell:

~~~powershell
javadoc -sourcepath src --snippet-path "snippet-src;shared-snippets" -d build/docs p
~~~

Linux/macOS:

~~~sh
javadoc -sourcepath src --snippet-path "snippet-src:shared-snippets" -d build/docs p
~~~

Each directory in the list acts as a snippet root. The `file` attribute remains a relative path from whichever root supplies that file.

Example:

~~~text
project/
├── src/
│   └── p/
│       └── Main.java
├── snippet-src/
│   └── examples/
│       └── OrderExamples.java
└── shared-snippets/
    └── common/
        └── retry.properties
~~~

In Javadoc:

~~~java
/**
 * Order processing example:
 * {@snippet file="examples/OrderExamples.java" region=create}
 *
 * Shared retry configuration:
 * {@snippet file="common/retry.properties" lang=properties}
 */
~~~

Command on Windows:

~~~powershell
javadoc -sourcepath src --snippet-path "snippet-src;shared-snippets" -d build/docs p
~~~

Command on Linux/macOS:

~~~sh
javadoc -sourcepath src --snippet-path "snippet-src:shared-snippets" -d build/docs p
~~~

### Search Order and Duplicate Filenames

The Standard Doclet searches the `snippet-files` directory of the package containing the tag first, before searching directories in `--snippet-path`. Therefore:

- If a file with the same relative path exists in both package-local `snippet-files` and a standalone snippet root, the local source is found first.
- If multiple snippet roots share the same relative path, avoid ambiguous duplicate filenames; order your root list intentionally and verify which content is selected.
- Do not rely on accidental filesystem ordering. Keep directory layouts and filenames unambiguous.

To prevent an outdated file from shadowing a newer source, avoid keeping two identically named files across multiple roots without a specific reason. If a shared copy is intentional, place it in a distinct subpath, such as `common/retry.properties`.

## 8. Distinguishing source path, snippet path, and module source path

Three options are often confused when a project has multiple source trees:

| Option | Used to Locate | Example |
| --- | --- | --- |
| `-sourcepath` | Package sources or source files to document. | `-sourcepath src/main/java` |
| `--snippet-path` | External files referenced inside `{@snippet}`. | `--snippet-path docs/snippets` |
| `--module-source-path` | Module source trees when documenting a modular project. | `--module-source-path src/*/java` |

In a modular project, you may need `--module-source-path` instead of `-sourcepath` so Javadoc finds the modules and packages to document. That does not eliminate configuring standalone snippet roots: external snippets are still located via local `snippet-files` or `--snippet-path`.

Illustrative command for a multi-module source tree:

~~~sh
javadoc --module-source-path "modules/*/src/main/java" --snippet-path docs/snippets -d build/docs --module example.api
~~~

Actual module layout and options depend on your project build. Inspect the command your build tool generates rather than copying the sample above without adjustment.

## 9. Integration with Build Tools and CI

In real projects, Javadoc is usually invoked from Maven, Gradle, or a build script. Regardless of the tool, the requirements remain the same:

- API sources must be passed to Javadoc via source path or corresponding module configuration.
- Standalone snippet roots must be passed to `--snippet-path`.
- Paths should be relative to the working directory used by the build task, or normalized into valid paths by the build tool.
- The exact same configuration must apply in both local development and CI.
- When renaming or moving snippets, update paths in tags and build configuration in the same change.

Do not assume that because an IDE displays the `snippet-src` folder, the Standard Doclet will find it automatically. External snippet lookup depends strictly on the arguments passed to the `javadoc` command.

### Putting Options into a Build Script

You can centralize the Javadoc command in a script so different environments do not pass mismatched path lists:

~~~sh
javadoc   -sourcepath src/main/java   --snippet-path docs/snippets:shared/snippets   -d build/javadoc   com.example.api
~~~

This example is for Linux/macOS. On Windows, replace the separator between snippet roots with a semicolon. If your build tool provides an API for configuring option lists, pass each path through the plugin's supported mechanism rather than manually joining separators.

### Testing from Different Working Directories

Relative paths in commands are evaluated relative to the working directory of the process running Javadoc. Consequently, if a script is invoked from a subdirectory, paths like `src` or `snippet-src` may no longer point to the intended folders.

How to handle it:

1. Pick one consistent root directory for build commands.
2. Use paths relative to that directory or let the build tool resolve full paths.
3. Print/inspect the actual command line when Javadoc reports missing snippets.
4. Re-run the exact same command in CI to confirm the setup does not depend on a personal machine.

## 10. Common Errors

| Symptom | Cause | Fix |
| --- | --- | --- |
| Javadoc cannot find external file. | `--snippet-path` not passed or root points to the wrong folder. | Check root directory and relative path in `file`. |
| `file` repeats a directory prefix. | `file` value includes the snippet root name. | Remove the root prefix from `file`. |
| Javadoc picks up an outdated snippet copy. | Same relative path exists in package-local `snippet-files` or multiple roots. | Remove duplicates or move shared sources into a dedicated subpath. |
| `class` cannot find the source. | Class name does not match a Java file in the snippet root. | Verify class name, filename, and search configuration. |
| `-sourcepath` is right, yet snippet is still missing. | Source path locates API code, not snippet paths. | Add `--snippet-path`. |
| Works on developer machine, fails in CI. | Working directory or absolute paths differ. | Standardize paths and the build task's working directory. |
| Multiple snippet roots fail to split properly. | Wrong OS path separator used. | Use `;` on Windows, `:` on Linux/macOS. |
| Snippet displays, yet the Java example does not run. | Javadoc only reads and displays content. | Compile/run snippet sources separately using compiler and runtime. |
| Modular project cannot find API packages. | Sourcepath does not match module source tree layout. | Check `--module-source-path` and Javadoc module settings. |

## 11. Repeatable Implementation Workflow

1. **Separate the two inputs:** identify the API source tree and the external example tree.
2. **Create a snippet root:** place example files under a standalone directory, e.g., `snippet-src`.
3. **Pick reference attributes:** use `class` for Java sources by class name; use `file` for relative paths and other formats.
4. **Mark regions to display:** use `@start region=name` and `@end region=name` in external files.
5. **Configure the command:** supply the API source path and `--snippet-path` for snippet roots.
6. **Check the path list:** if using multiple roots, use the proper separator and avoid path collisions.
7. **Generate docs:** run Javadoc on the target JDK, read warnings, and inspect HTML.
8. **Test example sources:** compile/run Java or validate Properties/JSON with appropriate tools.
9. **Integrate into build/CI:** keep relative paths, working directories, and root lists consistent.
10. **Update in sync:** when moving files or renaming regions, update snippet tags and build config in the same commit.

## 12. Hands-On Practice

### Exercise 1: Move Snippets to a Standalone Tree

Create layout:

~~~text
project/
├── src/p/Main.java
└── snippet-src/Snippets.java
~~~

Add `{@snippet class=Snippets}` to `Main`'s Javadoc. Run Javadoc with `--snippet-path snippet-src` and confirm the source displays.

### Exercise 2: Use file for a Configuration File

Create `snippet-src/config/server.properties` with region `server`. Reference it via:

~~~java
{@snippet file="config/server.properties" lang="properties" region=server}
~~~

Generate Javadoc and confirm only lines inside the region are displayed.

### Exercise 3: Add Multiple Search Roots

Create another directory `shared-snippets` containing `common/retry.properties`. Configure both roots with `--snippet-path`. Try on Windows and Linux/macOS, noting the respective separators.

### Exercise 4: Check Search Precedence

Place two files with the same relative path in package-local `snippet-files` and in a standalone snippet root. Generate Javadoc and observe which source wins. Then remove the duplicate for a clearer layout.

### Exercise 5: Distinguish source path and snippet path

Intentionally omit `--snippet-path` while keeping `-sourcepath src`. Observe the snippet lookup error. Re-add the snippet path and explain why source path does not automatically substitute for it.

### Exercise 6: CI Integration

Put the Javadoc command in a build script, run it from the project root, and run it again from a different working directory. Adjust paths so results stay consistent across both environments.

**Self-check:** API sources and snippet roots configured separately; relative `file` paths valid; `class` resolves Java source properly; regions extracted properly; multiple roots use correct separators; HTML generated; example code tested separately.

## 13. Key Takeaways

- **`--snippet-path` specifies roots for finding external snippets.** It lets you place examples in a directory tree independent of API sources.
- **`-sourcepath` and `--snippet-path` have distinct jobs.** One locates API packages; the other locates snippet files.
- **`file` paths are relative to the snippet root.** Do not repeat the root directory name inside the attribute value.
- **`class` references Java sources by class name; `file` references files by path.** Choose according to source type.
- **The Standard Doclet checks local `snippet-files` first**, then searches roots in `--snippet-path`.
- **Multiple roots use the OS path separator.** Windows uses semicolons; Linux/macOS use colons.
- **Javadoc does not compile or run snippets.** Verify examples using the right compiler, runtime, or parser/tests.
- **Keep build configurations consistent between local dev and CI.** Avoid machine-specific absolute paths and verify actual working directories.

## Official References

- [OpenJDK – JEP 413: Code Snippets in Java API Documentation](https://openjdk.org/jeps/413).
- [Oracle – JDK 26 Javadoc Snippets Guide, External Snippets section](https://docs.oracle.com/en/java/javase/26/javadoc/snippets.html).
- [Oracle – JDK 26 Documentation Comment Specification, External snippets](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/doc-comment-spec.html).
- [Oracle – JDK 26 The javadoc Command, --snippet-path option](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javadoc.html).
