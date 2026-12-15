# Diagnosing Missing Snippet Files by Package, Working Directory, and `--snippet-path`

## 1. When Javadoc Reports an External Snippet Cannot Be Found

Starting in Java 18, Javadoc supports the **`{@snippet}`** tag for embedding code examples in API documentation. With external snippets, content resides in a separate file and the comment references that file or example class. This lets documentation, compilation, and testing share one example.

A common failure occurs when Javadoc reports it cannot find the referenced file, even though the file exists in the repository. The cause usually falls into one of three places:

1. The file was placed in the wrong **package directory** relative to the source containing the comment.
2. The Javadoc command was executed from a different **working directory** than assumed, causing relative paths to resolve to the wrong spot.
3. The file resides in a separate directory tree, yet the command did not declare that root via **`--snippet-path`**.

The key is determining which root Javadoc searches from. The path in the `file` attribute is a relative path inside a snippet search directory; it is not automatically relative to the project root or the current shell directory.

This lesson belongs to the **Documentation Verification** section of the **JAVA_VERSION_JAVA18** module. We will create an API with an external snippet, place the file by package, move it to a separate root, and configure Javadoc using `--snippet-path`. All Javadoc snippet features and CLI options used remain supported on modern JDKs.

### Learning Objectives

After this lesson, you will be able to:

- Determine the `snippet-files` location matching the package of the source containing `{@snippet}`.
- Distinguish a snippet file path from the working directory of the Javadoc process.
- Use `--source-path` when passing package names as input and `--snippet-path` when snippets live in a separate root.
- Choose the appropriate `class` or `file` attribute for external snippets.
- Understand the search order: package-local before `--snippet-path` roots.
- Distinguish a missing-file error from a file found without the requested region.
- Diagnose issues caused by case sensitivity, path separators, build tools, and CI settings.

## 2. How External Snippet Lookup Works

A snippet tag can point to a file in two ways:

```java
/**
 * Example referencing an external Java class.
 * {@snippet class=GreetingExample}
 *
 * Example referencing a file by relative path.
 * {@snippet file="examples/greeting.properties" region=basic}
 */
```

- The `class` attribute designates a Java source file by class name. For example, `class=GreetingExample` references `GreetingExample.java`.
- The `file` attribute takes a filename or short relative path; this fits Java, properties, JSON, XML, or other structured files.

The Standard Doclet searches for external snippets in this order:

1. The `snippet-files` directory inside the package tree containing the source with the snippet tag.
2. Directories listed in `--snippet-path`, following Javadoc's search path list.

`--snippet-path` accepts one or more search roots. The separator between roots depends on the OS: colon (`:`) on Linux/macOS and semicolon (`;`) on Windows.

```mermaid
flowchart TD
    A["Javadoc encounters {@snippet file=...} or class=..."] --> B["Determine package of source"]
    B --> C["Search in package/snippet-files"]
    C --> D{"File found?"}
    D -- "Yes" --> H["Read file and select region"]
    D -- "No" --> E["Scan --snippet-path roots"]
    E --> F{"Any root contains file?"}
    F -- "Yes" --> H
    F -- "No" --> G["Report external snippet not found"]
    H --> I{"Requested region exists?"}
    I -- "Yes" --> J["Insert content into HTML"]
    I -- "No" --> K["Report region / markup error"]
```

If the same relative path exists both package-locally and in an external root, the package-local copy wins because it is searched first. Avoid keeping two files with different content at matching relative paths; such shadowing makes results depend on search location.

## 3. Standard Example: Snippet Inside the Package Directory

### 3.1. Project Structure

Suppose the source package is `com.example.text` and the source root is `src/main/java`:

```text
demo/
└── src/
    └── main/
        └── java/
            └── com/
                └── example/
                    └── text/
                        ├── TextFormatter.java
                        └── snippet-files/
                            └── GreetingExample.java
```

Source containing Javadoc:

```java
package com.example.text;

/**
 * Text processing operations.
 *
 * <p>Usage example:</p>
 * {@snippet class=GreetingExample region=basic}
 */
public final class TextFormatter {
    private TextFormatter() {
    }

    /**
     * Converts a string to uppercase using a locale-independent rule.
     *
     * @param value input string
     * @return uppercased string
     */
    public static String upper(String value) {
        return value.toUpperCase(java.util.Locale.ROOT);
    }
}
```

File `src/main/java/com/example/text/snippet-files/GreetingExample.java`:

```java
package com.example.text;

public class GreetingExample {
    public static void main(String[] args) {
        // @start region=basic
        String actual = TextFormatter.upper("xin chào");
        if (!"XIN CHÀO".equals(actual)) {
            throw new AssertionError("Unexpected value: " + actual);
        }
        System.out.println(actual);
        // @end region=basic
    }
}
```

In this example:

- The package of the commented source is `com.example.text`.
- The package directory on disk is `src/main/java/com/example/text`.
- The local snippet directory is the `snippet-files` subdirectory of that exact package directory.
- `class=GreetingExample` resolves to `GreetingExample.java` inside the local snippet directory.
- `region=basic` selects only the lines between `@start region=basic` and `@end region=basic`.

`snippet-files` **is not part of the Java package name**. Do not declare `package com.example.text.snippet-files` and do not put snippet files into such a hypothetical package directory.

### 3.2. Invoking Javadoc by Package Name

From the project root `demo/`, run:

```bash
javadoc \
  --source-path src/main/java \
  -d build/docs \
  com.example.text
```

`--source-path` tells Javadoc the root containing the package tree. When documenting package `com.example.text`, the tool reads sources in `src/main/java/com/example/text`; the corresponding snippet directory sits right alongside those sources.

### 3.3. Invoking Javadoc with Source File Paths

You can pass source files directly:

```bash
javadoc --source-path src/main/java -d build/docs \
  src/main/java/com/example/text/TextFormatter.java
```

When passing source files directly, still specify `--source-path` so Javadoc has an explicit package root; preserve the package directory tree on disk and place `snippet-files` alongside the source file. Avoid relying on the tool inferring auxiliary directories from a lone file path.

External snippets are only extracted and formatted by Javadoc; the Standard Doclet neither compiles nor runs this file. To verify the Java example as executable code, compile both the API and the example file separately:

```bash
javac --release 18 -d build/classes \
  src/main/java/com/example/text/TextFormatter.java \
  src/main/java/com/example/text/snippet-files/GreetingExample.java

java -cp build/classes com.example.text.GreetingExample
```

Expected output is `XIN CHÀO`. This step confirms the example and API compile and run; it does not alter Javadoc's file lookup rules.

## 4. How Does the Working Directory Affect Paths?

The **working directory** is the directory the process is positioned in when `javadoc` executes. It is not necessarily the directory containing source files, the package directory, or the project root.

Example command:

```bash
javadoc --source-path src/main/java \
  --snippet-path docs/snippets \
  -d build/docs \
  com.example.text
```

If run from project root `demo/`, the relative paths `src/main/java`, `docs/snippets`, and `build/docs` all resolve from `demo/`. If run from `demo/docs/` with the exact same command, Javadoc looks for `docs/snippets` under `demo/docs/docs/snippets` and fails to find the files.

### 4.1. Checking the Current Directory

On Bash:

```bash
pwd
test -d src/main/java && echo "source root exists"
test -d docs/snippets && echo "snippet root exists"
```

On PowerShell:

```powershell
Get-Location
Test-Path .\src\main\java
Test-Path .\docs\snippets
Resolve-Path .\docs\snippets
```

If any path evaluates false or missing, inspect your current location before editing the `file` attribute. The issue may simply be running the command from a subdirectory.

### 4.2. Choosing a Stable Working Directory

Invoke Javadoc from the project root or set an explicit working directory in build scripts/CI. For example:

```bash
cd /workspace/demo
javadoc --source-path src/main/java \
  --snippet-path docs/snippets \
  -d build/docs \
  com.example.text
```

On PowerShell:

```powershell
Set-Location C:\workspace\demo
javadoc --source-path src\main\java --snippet-path docs\snippets -d build\docs com.example.text
```

Never hardcode a relative path calculated from your personal directory layout and assume CI runs from the same folder. In Maven, Gradle, or custom pipelines, verify the Javadoc task's actual working directory and how plugins pass arguments.

## 5. Using `--snippet-path` When Snippets Live Outside the Package

Sometimes snippets cannot or should not reside inside a package-local directory:

- Examples are shared across multiple packages.
- A build tool mishandles `snippet-files` as if it were a Java package directory.
- The project keeps examples in a dedicated documentation or test tree.
- Sources are generated or arranged in a way unsuitable for local snippet folders.

Oracle notes that some build systems may mistakenly treat `snippet-files` as part of the package hierarchy. In such cases, moving snippets to a separate root and passing `--snippet-path` is a supported Javadoc pattern.

### 5.1. Structure with an External Root

Move the example file into `docs/snippets`:

```text
demo/
├── src/
│   └── main/
│       └── java/
│           └── com/
│               └── example/
│                   └── text/
│                       └── TextFormatter.java
├── docs/
│   └── snippets/
│       └── examples/
│           └── GreetingExample.java
└── build/
```

Update Javadoc in `TextFormatter.java` to:

```java
/**
 * Text processing operations.
 *
 * <p>Usage example:</p>
 * {@snippet file="examples/GreetingExample.java" region=basic}
 */
```

The path `examples/GreetingExample.java` resolves relative to the snippet root:

```text
docs/snippets/                  <- --snippet-path
└── examples/
    └── GreetingExample.java    <- file=examples/GreetingExample.java
```

Do not write `file="docs/snippets/examples/GreetingExample.java"` if you already passed `--snippet-path docs/snippets`. Javadoc would concatenate them into `docs/snippets/docs/snippets/examples/GreetingExample.java`, which does not exist.

### 5.2. Command on Linux/macOS

Run from project root:

```bash
javadoc \
  --source-path src/main/java \
  --snippet-path docs/snippets \
  -d build/docs \
  com.example.text
```

`--snippet-path docs/snippets` tells the Standard Doclet the external root. The path in `file` remains solely the relative portion beneath that root.

### 5.3. Commands on Windows PowerShell

```powershell
javadoc --source-path src\main\java --snippet-path docs\snippets -d build\docs com.example.text
```

With multiple roots, Windows uses a semicolon:

```powershell
javadoc --source-path src\main\java --snippet-path "docs\snippets;shared\snippets" -d build\docs com.example.text
```

On Linux/macOS, use a colon:

```bash
javadoc --source-path src/main/java \
  --snippet-path "docs/snippets:shared/snippets" \
  -d build/docs \
  com.example.text
```

Directories in the list are **search roots**. When a snippet is referenced via `file="examples/GreetingExample.java"`, each root is checked for that relative path. Do not embed OS-specific separators inside the `file` attribute itself; always use forward slashes (`/`) for relative paths inside tags.

## 6. Choosing Between `class` and `file`

These two attributes are not arbitrary synonyms for the same value:

| Attribute | Use when | Example |
| --- | --- | --- |
| `class` | File is Java source and you want to identify it by class name. | `{@snippet class=GreetingExample region=basic}` |
| `file` | You want to specify a relative path or non-Java file. | `{@snippet file="examples/GreetingExample.java" region=basic}` |

With `class=GreetingExample`, the Standard Doclet looks for the matching Java file in external snippet locations. With `file`, the path resolves relative to the package-local `snippet-files` directory or a root in `--snippet-path`.

When using `class` on an external snippet path, make sure the Java file and package layout match how Javadoc resolves class names. When explicit path control is needed, `file` is often easier to diagnose because it shows the exact relative path being searched.

## 7. Distinguishing Missing-File Errors from Missing-Region Errors

When Javadoc reports an invalid snippet, identify which step failed:

| Symptom | Causes to check | Fix |
| --- | --- | --- |
| External snippet file not found | Wrong package path, wrong root, or missing `--snippet-path`. | Check source directory, working directory, and search roots. |
| File found, yet region missing | `region` name in tag does not match markers in file. | Compare spelling, casing, and `@start`/`@end` markers. |
| Java file exists, yet class not found | Wrong attribute `class` or class name mismatches filename. | Match `class=...` with Java class/file name. |
| Only some packages fail | Snippet placed under a different package than the commented source. | Move file into the right package's `snippet-files` or use a shared root. |
| Works locally, fails in CI | Different working directory, path separator, or case sensitivity. | Pin working directory and verify paths in CI. |
| File exists, yet stale content renders | Duplicate filename in package-local and external root; local wins. | Remove duplicate or change relative path to stop shadowing. |

### 7.1. Checking Region Names

If the tag is:

```java
{@snippet file="examples/GreetingExample.java" region=basic}
```

then the file must contain matching markers:

```java
// @start region=basic
String actual = TextFormatter.upper("xin chào");
System.out.println(actual);
// @end region=basic
```

Region names must match exactly. `region=Basic` is not `region=basic`. A file that is found yet lacks the region is not a path problem; stop modifying working directories or search roots.

### 7.2. Checking Case Sensitivity and Extensions

On Windows, paths are typically case-insensitive; on Linux, they are case-sensitive. For instance, `GreetingExample.java` and `greetingExample.java` are treated as two distinct files on Linux CI runners.

Verify all of the following:

- Filename in the `file` attribute.
- Class name in the `class` attribute.
- Extension such as `.java` or `.properties`.
- Subdirectory names in relative paths.
- Exact spelling of package names in source files.

Stick to lowercase conventions for directories and match Java filenames to public class names per Java rules.

## 8. Step-by-Step Diagnostic Workflow

When troubleshooting an error, follow this sequence so you do not change multiple settings at once:

1. **Read the snippet attribute carefully.** Check whether the comment uses `class` or `file` and whether `region` is specified.
2. **Determine the source package.** Read the `package` declaration in the commented file, then locate the matching package folder under the source root.
3. **Check package-local lookup.** Verify whether `snippet-files` sits alongside the source in that exact package; check filename and subdirectories.
4. **Check working directory.** Print `pwd` or `Get-Location`; confirm relative paths in the command exist from there.
5. **Check source path.** If invoking Javadoc by package name, ensure `--source-path` points to the package root, not inside the subpackage folder itself.
6. **Check snippet path.** If files live in a separate root, ensure `--snippet-path` points to the root containing the snippet tree.
7. **Check relative path.** Join the search root with the `file` value to confirm the physical file exists.
8. **Check region.** Only after confirming the file was found, match start/end markers.
9. **Re-run Javadoc.** Keep the verified working directory and paths fixed so results stay reproducible.

### Quick Diagnostic Table

| Question | If the answer is "no" |
| --- | --- |
| Does the source declare the right package? | Fix the package declaration or file location to match project layout. |
| Does Javadoc recognize the source root? | Add or fix `--source-path`. |
| Is the file inside `package/snippet-files`? | Move it to the right package or use `--snippet-path`. |
| Does the `--snippet-path` root exist from the working directory? | Change working directory or fix the root path. |
| Does the relative path in `file` match the layout under the root? | Fix `file` or the directory layout. |
| Does the requested region have matching markers? | Fix the region name or markers in the file. |

## 9. Example Path Validation in CI

A script should verify that roots exist before running Javadoc. That gives clearer failure messages than interpreting doclet errors afterward.

### 9.1. Bash

```bash
set -eu

test -d src/main/java
test -d docs/snippets
test -f docs/snippets/examples/GreetingExample.java

javadoc \
  --source-path src/main/java \
  --snippet-path docs/snippets \
  -d build/docs \
  -Xdoclint:all \
  com.example.text
```

If the script is invoked from another directory, change to the project root first or construct absolute paths from that root. Never concatenate arbitrary path strings without checking the working location.

### 9.2. PowerShell

```powershell
$sourceRoot = Resolve-Path .\src\main\java
$snippetRoot = Resolve-Path .\docs\snippets
$snippetFile = Join-Path $snippetRoot 'examples\GreetingExample.java'

if (-not (Test-Path $snippetFile -PathType Leaf)) {
    throw "External snippet not found: $snippetFile"
}

javadoc --source-path $sourceRoot.Path --snippet-path $snippetRoot.Path -d build\docs -Xdoclint:all com.example.text
if ($LASTEXITCODE -ne 0) {
    throw "Javadoc failed"
}
```

In PowerShell, `Resolve-Path` reveals normalized paths; `Test-Path` validates the file before Javadoc runs. When passing multiple roots on Windows, join them with semicolons in `--snippet-path`. Always check `$LASTEXITCODE` right after Javadoc finishes.

## 10. Common Pitfalls to Avoid

- **Putting snippets into a Java package:** `snippet-files` is an auxiliary directory, not a package.
- **Including the `snippet-files/` prefix in `file`:** paths resolve from the snippet root; if the root is already `.../snippet-files`, the tag needs only the relative name beneath it.
- **Using `--source-path` instead of `--snippet-path`:** source path locates package sources; it does not declare external roots for snippets.
- **Using `--snippet-path` instead of `--source-path`:** snippet path does not tell Javadoc where package sources live.
- **Assuming `file` paths resolve from the working directory:** they resolve from a snippet search root; the working directory affects the relative roots passed on the command line.
- **Renaming regions to fix a file-not-found error:** regions are processed only after the file has been located.
- **Testing only on Windows:** Linux CI catches case mismatches and path-separator bugs hidden on local machines.

Some build systems automatically include every folder under the source root as Java sources. If a tool tries to compile `snippet-files` as a Java package, switch to a separate snippet root via `--snippet-path` instead of forcing the auxiliary directory into the source set.

## 11. Official References

- [Snippets — Javadoc Guide (JDK 25)](https://docs.oracle.com/en/java/javase/25/javadoc/snippets.html): external snippets, `snippet-files` layout, `class`/`file`, regions, and build-system caveats.
- [The javadoc Command (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html): `--snippet-path`, search root lists, and platform path separators.
- [JavaDoc Documentation Comment Specification for the Standard Doclet (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html): external snippet syntax and file/class reference attributes.
- [JEP 413 — Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): snippet feature introduced in Java 18.

**Key Takeaway:** When Javadoc cannot locate an external snippet, determine the source's package first, then inspect `snippet-files` next to the package, the working directory, and `--snippet-path` roots. The path in `file` is relative to the snippet root; `--source-path` locates package sources whereas `--snippet-path` locates external example files. Once the file is found yet the region fails, fix the region markers separately instead of altering paths.
