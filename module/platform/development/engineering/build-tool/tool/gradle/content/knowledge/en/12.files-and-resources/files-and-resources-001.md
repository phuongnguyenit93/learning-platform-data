# File, Directory, FileCollection, and FileTree in Gradle

When configuring Gradle, you need to specify **a single file**, **a directory**, **a set of multiple paths**, or **an entire file tree with directory structure**. These data types are not equivalent: mistakenly using `files('src')` instead of `fileTree('src')`, calling `.files` too early, or concatenating paths with `new File('...')` can cause tasks to miss inputs, lose directory structure during copying, or behave differently on a local machine versus CI.

This lesson explains and practices four core objects:

- **`File`** (`java.io.File`): represents a single **path**, which may be a file or a directory; the object itself does not guarantee that the path exists.
- **`Directory`** (Gradle API): represents a **directory** location in Gradle's filesystem model; together with `RegularFile`, `DirectoryProperty`, `RegularFileProperty`, and `Provider`, it supports lazy, typed path configuration.
- **`FileCollection`** (Gradle API): a **flat collection of file/directory paths** that does not require a shared parent directory; it can serve as a task's input or output collection.
- **`FileTree`** (Gradle API): a form of **`FileCollection` with a directory tree representation**, suitable for scanning a directory, filtering by patterns, and preserving relative paths when copying or packaging.

The context is **Build Tool Gradle → Files and Resources**. The examples use the Gradle Wrapper and Java 17, with a complete Groovy DSL `build.gradle`; Kotlin DSL equivalents are explicitly noted. The focus is not only on data types, but also on **laziness, relationships between tasks, input/output tracking, and safe usage**.

## 1. Mind Map: “A Single Location” vs. “A Collection of Files”

```mermaid
flowchart TD
    P["Paths in Gradle"] --> One["A single location"]
    P --> Many["Multiple locations"]
    One --> J["java.io.File"]
    One --> D["Directory or RegularFile"]
    D --> Props["DirectoryProperty / RegularFileProperty"]
    Many --> FC["FileCollection: flat collection"]
    FC --> FT["FileTree: has tree structure"]
    FT --> Filters["include / exclude / matching / visit"]
```

Key differences:

| Object | Represents | Preserves directory structure when used as a source tree? | Common creation | Important characteristics |
| --- | --- | --- | --- | --- |
| `java.io.File` | A file **or** directory path | Not a Gradle data tree | `file('docs/intro.md')` | Java API; does not automatically create task dependencies or input/output tracking. |
| `RegularFile` | A **regular file** location | No | `layout.projectDirectory.file('docs/intro.md')` | Gradle file location wrapper, provides `asFile`. |
| `Directory` | A **directory** location | Can serve as root for child paths; does not automatically scan all contents | `layout.projectDirectory.dir('docs')` | Provides `file(...)`, `dir(...)`, `asFile`. |
| `DirectoryProperty` | Lazy property holding a `Directory` value | Depends on how the task consumes it | `layout.buildDirectory`, `objects.directoryProperty()` | Can bind a Provider to vary by configuration. |
| `RegularFileProperty` | Lazy property holding a `RegularFile` value | No | `objects.fileProperty()` | Suitable for `@InputFile` / `@OutputFile`. |
| `FileCollection` | Set of paths, with no required common root | **Does not carry a common relative tree** | `files('a.txt', 'b.txt')` | Provides `files`, `asPath`, union/difference operations, can be lazy. |
| `FileTree` | FileCollection bound to a directory tree / set of trees | **Yes**, when the consuming API supports it | `fileTree('docs')`, `zipTree('x.zip')` | Provides `include`, `exclude`, `matching`, `visit`, and `relativePath`. |

**Type note:** `FileTree` extends `FileCollection` (*is-a*), so it can be used in many places that accept `FileCollection`. The reverse is not true: an arbitrary `FileCollection` does not inherently have a directory tree or relative paths tied to a root.

## 2. `File`: A Java Path, Not File Contents

In a Gradle script written in Groovy, you can use:

```groovy
File config = file('config/banner.txt')
println config.name
```

`Project.file(...)` returns a **`java.io.File`** representing the requested location. If the path is relative, Gradle resolves it **relative to the project directory of the current project**, not whatever directory the user happened to be in when invoking the command.

Example in a multi-project build:

```text
root/
├── settings.gradle
├── config/banner.txt
└── app/
    ├── build.gradle
    └── config/banner.txt
```

- Calling `file('config/banner.txt')` inside the root build script typically targets `root/config/banner.txt`.
- Calling the same expression in `:app/build.gradle` typically targets `root/app/config/banner.txt`.
- To explicitly target a file at the root from a module, use `rootProject.file('config/banner.txt')` or `rootProject.layout.projectDirectory.file('config/banner.txt')`.

**Do not arbitrarily use `new File('config/banner.txt')` in Gradle.** This constructor interprets relative paths based on the **JVM's current working directory**, and Gradle does not guarantee that the CWD always matches the project directory. For shared build code, `file(...)` or `layout.projectDirectory.file(...)` is more reliable.

### `File` Does Not Guarantee That the Path Already Exists

```groovy
def report = file('build/reports/summary.txt')
println report.exists()
```

The last line will return `true` or `false` depending on the filesystem state at the time of checking. Having a `File` does not automatically create the file or directory, does not guarantee it is a regular file, and does not cause Gradle to create a task to generate it.

Methods such as `File.exists()`, `isFile()`, `isDirectory()`, `mkdirs()`, and Java NIO `Files.readString(...)` are filesystem operations. If they perform actual work such as creating, deleting, or copying data, execute them **inside an appropriate task action**, with explicitly declared inputs and outputs, rather than silently writing files while the script is being configured.

## 3. `Directory` and `RegularFile`: Gradle's Typed Paths

Gradle provides **`ProjectLayout`** via `layout` to obtain project-appropriate locations:

```groovy
// build.gradle — illustrative expressions
def projectRoot = layout.projectDirectory
def docsDir = layout.projectDirectory.dir('docs')
def bannerFile = layout.projectDirectory.file('config/banner.txt')
def reportsDir = layout.buildDirectory.dir('reports')
def reportFile = layout.buildDirectory.file('reports/summary.txt')
```

Reading line by line:

- `layout.projectDirectory` is a **`Directory`** representing the project directory.
- `.dir('docs')` returns a **`Directory`** for the subdirectory.
- `.file('config/banner.txt')` returns a **`RegularFile`**.
- `layout.buildDirectory` is a **`DirectoryProperty`**. Therefore, `layout.buildDirectory.dir('reports')` returns a **`Provider<Directory>`**, not necessarily a materialized `Directory`.
- Similarly, `layout.buildDirectory.file('reports/summary.txt')` returns a **`Provider<RegularFile>`**.

This point is easy to confuse when writing code: `Directory` represents **a resolved location**, whereas `DirectoryProperty` is a **lazy configuration property that can hold that location**. In Groovy DSL, you might omit variable types, which hides the difference; in Kotlin DSL, the distinction is more visible.

Kotlin DSL equivalent:

```kotlin
// build.gradle.kts — illustrative configuration snippet
val projectRoot = layout.projectDirectory
val docsDir = layout.projectDirectory.dir("docs")
val bannerFile = layout.projectDirectory.file("config/banner.txt")
val reportsDir = layout.buildDirectory.dir("reports")
val reportFile = layout.buildDirectory.file("reports/summary.txt")
```

### Getting a `java.io.File` Object from a Gradle Location

```groovy
def docsDir = layout.projectDirectory.dir('docs')
File javaDir = docsDir.asFile

def reportFile = layout.buildDirectory.file('reports/summary.txt')
// reportFile is a Provider<RegularFile>.
// Only when the current value is actually needed:
File javaReport = reportFile.get().asFile
```

`asFile` on `Directory` / `RegularFile` yields a `java.io.File`. However, **`.get()` on a provider can force the value to be evaluated immediately**. If the target API accepts a `Provider` or typed location, it is better to pass the provider directly so Gradle preserves laziness.

Do not try to call `.asFile` directly on a `Provider<RegularFile>` as if it were a `RegularFile`. And do not call `.get()` eagerly just to join paths.

### Does `Directory` Create the Directory on Disk?

No. `layout.buildDirectory.dir('generated')` describes where a directory is expected to be; **it does not automatically run `mkdir`** simply because you declared the location. Gradle tasks with properly declared output directories usually have their outputs prepared by Gradle according to task semantics; if you write a `@TaskAction` that creates files manually, you should still ensure the parent directory exists at write time.

## 4. `DirectoryProperty` and `RegularFileProperty`: Where to Place Lazy Inputs and Outputs

A custom task can declare:

```groovy
abstract class ProduceSummary extends DefaultTask {
    @InputFile
    abstract RegularFileProperty getSourceFile()

    @OutputFile
    abstract RegularFileProperty getSummaryFile()
}
```

This is only a **class skeleton**, without a `@TaskAction`; a complete runnable example appears in section 10.

Why are property types recommended?

- Gradle knows `sourceFile` is **an input file** and `summaryFile` is **an output file**.
- Anyone configuring the task can call `sourceFile.set(layout.projectDirectory.file(...))` and `summaryFile.set(layout.buildDirectory.file(...))` without computing absolute paths manually.
- Providers help wire values from one task to another **when needed**, avoiding eager `.get()` calls.
- Gradle has the metadata needed to validate inputs, verify outputs, infer task relationships, and support incremental/up-to-date checks when applicable.

Reference table for commonly used properties in a task class:

| Scenario | Common property type | Appropriate annotation |
| --- | --- | --- |
| A required input file | `RegularFileProperty` | `@InputFile` |
| An input directory | `DirectoryProperty` | `@InputDirectory` |
| Multiple input files | `ConfigurableFileCollection` | `@InputFiles` |
| A single output file | `RegularFileProperty` | `@OutputFile` |
| A single output directory | `DirectoryProperty` | `@OutputDirectory` |

For input files, consider adding **`@PathSensitive(PathSensitivity.RELATIVE)`** or appropriate normalization when relative paths affect logic; do not apply it mechanically if the application truly depends on absolute paths. With `@InputFiles`, `@SkipWhenEmpty` can be used when empty inputs mean no work is needed.

**Using a `FileCollection` does not automatically tell Gradle it is an input.** A task must **declare** `@InputFiles` or `inputs.files(...)`; similarly, for outputs to be managed, the appropriate output annotation/API must be used.

## 5. `FileCollection`: A Flat Collection of Multiple Paths

A `FileCollection` is a set of `java.io.File` instances supporting union/difference, iteration, filtering, and lazily evaluated sources. Elements can be scattered across different directories; **there is no requirement that they share a single root**.

Creating a collection:

```groovy
def selectedFiles = files(
    'docs/intro.md',
    'docs/guide/advanced.md',
    layout.projectDirectory.file('config/banner.txt')
)
```

`layout.files(...)` can be used in supported Gradle versions; `Project.files(...)` is the common syntax and resolves relative paths against the project directory. The function accepts many source forms: strings, `File`, `RegularFile`, lists, providers, tasks with defined outputs, and other objects supported by the API.

Common access patterns:

```groovy
def docs = files('docs/intro.md', 'docs/guide/advanced.md')
Set<File> materialized = docs.files
String classpathLike = docs.asPath
File onlyFile = files('docs/intro.md').singleFile
```

- `.files`: resolves the collection and returns a `Set<File>`; this action may evaluate lazy sources.
- `.asPath`: joins paths using the **operating system's path-list separator** (typically `:` on Unix, `;` on Windows), suitable for APIs expecting a path list; it is not a single directory path.
- `.singleFile`: valid only if the collection contains **exactly one element**; throws an error if empty or if there are multiple files.
- When iterating over a collection, each element is a `File`, without native tree `relativePath` information.

### `files('docs')` Is Not Equivalent to `fileTree('docs')`

This is the most important distinction:

```groovy
def oneDirectoryPath = files('docs')
def allMarkdown = fileTree('docs') {
    include '**/*.md'
}
```

When iterated directly, `oneDirectoryPath` describes a single **directory path element**. It does not automatically expand into all child files simply because the argument is a directory. `allMarkdown` describes a **traversed and filtered file tree** under `docs`.

Some tasks (such as `Copy`) have their own logic: when passed a **directory** via `from(...)`, they can expand the directory's contents into a tree for copying. That is semantics of the **consuming task/API**, not evidence that `FileCollection` inherently has `FileTree` structure.

### Combining Collections with `+` and `-`

```groovy
def first = files('docs/intro.md')
def second = files('docs/guide/advanced.md')

def combined = first + second
def remaining = combined - first
```

Resulting representation:

- `combined`: both files.
- `remaining`: only `docs/guide/advanced.md`.

In Gradle, these combination operations are **live** with respect to their sources: if the source collections are configured further later and the API allows it, the combined collection reflects the current sources when resolved. Do not force `.files` or `.asPath` too early while other plugins or tasks are still adding to the data.

### When You Need a Mutable List of Files: `ConfigurableFileCollection`

```groovy
def inputsToCheck = objects.fileCollection()
inputsToCheck.from('docs/intro.md')
inputsToCheck.from(fileTree('docs/guide') { include '**/*.md' })
```

`objects.fileCollection()` creates a **`ConfigurableFileCollection`** that can accept additional sources via `from(...)`. You can also declare it as an `@InputFiles` property in a custom task. Do not use `new HashSet<File>()` to replace every file collection when you want Gradle to retain task source metadata and lazy evaluation.

**`builtBy(...)`** on `ConfigurableFileCollection` can declare which task produces the collection's files; this helps Gradle know the dependency when the object is used as an input. However, if the source already comes from a task's output property/provider, prefer **wiring the output provider directly**, avoiding unnecessary `builtBy` wiring using task name strings.

## 6. `FileTree`: File Trees and Pattern-Based File Selection

`FileTree` extends `FileCollection`, but is bound to a **file tree** with relative paths under a root. This is the right choice for scanning and selecting files by location, extension, filename pattern, and directory.

```groovy
def markdownTree = fileTree('docs') {
    include '**/*.md'
    exclude '**/draft-*.md'
}
```

Meaning:

- `fileTree('docs')`: creates a tree rooted at the `docs` directory; does not include the root directory itself as a file element.
- `include '**/*.md'`: selects Markdown files in the root directory **and** subdirectories.
- `exclude '**/draft-*.md'`: excludes files whose names start with `draft-` at matching levels.
- The result retains **relative path** information within the tree, making it ideal for copying while preserving hierarchy.

Pattern syntax follows **Ant patterns**:

| Pattern | Typically matches |
| --- | --- |
| `*.md` | `.md` files directly at the directory level where the filter applies. |
| `**/*.md` | Markdown files both at the root and in subdirectories. |
| `guide/**` | Contents under the `guide` subdirectory. |
| `**/draft-*.md` | Markdown files whose names start with `draft-` at any depth. |
| `**/*.java` | Java source files in the scanned tree. |

Do not confuse **`files('docs/**/*.md')`** with globbing. `files()` generally treats the string as **a literal path**, not automatically expanding globs into file matching; to select by pattern, use `fileTree` or an appropriate `SourceDirectorySet`/`CopySpec` API.

### `matching { ... }` Creates a Filtered View of the Tree

```groovy
def allDocs = fileTree('docs')
def selectedDocs = allDocs.matching {
    include '**/*.md'
    exclude '**/draft-*.md'
}
```

You can pass `selectedDocs` into a `Copy` task or use it as `@InputFiles`. This separates the base tree definition from task-specific filtering rules.

### `visit` to Access Relative Path Information

```groovy
selectedDocs.visit { details ->
    if (!details.directory) {
        println details.relativePath.pathString
    }
}
```

This is a **code snippet**, assuming `selectedDocs` is already defined. `FileVisitDetails.relativePath` describes the file's location relative to the tree root. If you only call `selectedDocs.files`, you get back a flat **`Set<File>`** and can no longer interact directly with the `FileVisitDetails` structure.

**Tree traversal order is not a contract you should rely on.** If output or reports need exact comparison, convert relative paths to strings and call `.sort()` before printing; the full runnable example in section 9 applies this approach.

### `zipTree` and `tarTree`: Treating Archives as Trees

```groovy
def zipContents = zipTree('archives/resources.zip')
def tarContents = tarTree('archives/resources.tar')
```

These are `FileTree` instances for archive **contents**. You can use:

```groovy
tasks.register('unpackResources', Copy) {
    from zipTree('archives/resources.zip')
    into layout.buildDirectory.dir('unpacked-resources')
}
```

This configuration snippet requires the archive to exist. It does not create a ZIP file, and it is not suitable for copying the archive **intact**. If you only need to copy `resources.zip` as a single file, pass that file to `Copy.from`, not `zipTree`.

When extracting archives supplied by third parties, consider paths, duplicate filenames, and source trustworthiness; do not assume every path inside an archive is safe for the destination.

## 7. How Do `FileCollection` and `FileTree` Affect `Copy`?

Suppose you have:

```text
docs/
├── intro.md
├── draft-idea.md
└── guide/
    ├── advanced.md
    └── notes.txt
```

With `FileTree`:

```groovy
def markdownTree = fileTree('docs') {
    include '**/*.md'
    exclude '**/draft-*.md'
}

tasks.register('copyMarkdown', Copy) {
    from(markdownTree)
    into(layout.buildDirectory.dir('markdown-copy'))
}
```

After the task runs, the expected structure is:

```text
build/markdown-copy/
├── intro.md
└── guide/
    └── advanced.md
```

Neither `draft-idea.md` (excluded) nor `notes.txt` (not `.md`) is present. The path `guide/advanced.md` is preserved because `FileTree` carries relative structure.

In contrast, with a collection listing only two files:

```groovy
def selectedFiles = files(
    'docs/intro.md',
    'docs/guide/advanced.md'
)

tasks.register('copyFlat', Copy) {
    from(selectedFiles)
    into(layout.buildDirectory.dir('flat-copy'))
}
```

Result:

```text
build/flat-copy/
├── intro.md
└── advanced.md
```

These are two **separate file paths**; there is no `docs` tree root for Gradle to preserve `guide/` when they are used as individual files in this example. If two files from different directories share the same name `README.md`, a flat copy can cause a **filename collision**, depending on `duplicatesStrategy` and task configuration. With a structured file tree, multiple files with the same name can coexist in different relative directories.

**Note:** `Copy.from(directory)` can also preserve child structure due to `CopySpec`'s own behavior. Do not use that to conclude that `FileCollection` and `FileTree` are identical.

## 8. The Lazy Model: Do Not Resolve `.asFile`/`.files` Before Needed

Gradle supports **Provider**-based configuration so file/directory values are determined at the appropriate time, after plugins and tasks have been configured.

Compare:

```groovy
// Good: keep Provider<Directory> in the task declaration.
tasks.register('copyToReportArea', Copy) {
    from(layout.projectDirectory.dir('docs'))
    into(layout.buildDirectory.dir('report-area'))
}
```

With:

```groovy
// Can force early evaluation if placed at the top level of the script.
File fixedOutput = layout.buildDirectory.dir('report-area').get().asFile
```

If a plugin changes `layout.buildDirectory` during the configuration phase, `fixedOutput` may already have locked in the location before the intended time. Where APIs accept them, pass `Provider<Directory>` or `Provider<RegularFile>` directly.

Scanning the filesystem at configuration time can slow down builds or break **configuration cache** benefits; avoid:

```groovy
// Anti-pattern: scanning files eagerly during configuration.
def foundNow = fileTree('docs').files
println foundNow.size()
```

It does not automatically fail every build, but it forces the file list to be resolved early, doing unnecessary work for other tasks. If you only need files for a task to process, register the `FileTree` as an input and let Gradle snapshot it at the appropriate time.

**Do not mix up the two kinds of laziness:**

1. `TaskProvider` lazily creates/configures **task objects**.
2. `Provider<Directory>` / `Provider<RegularFile>` / `FileCollection` lazily evaluate **path/file set values**.

Both often work together, but they are not the same data type.

## 9. Complete Gradle Example: Tree Copy, Flat Copy, and File Listing

Create a standalone project:

```text
gradle-files-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── docs/
│   ├── intro.md
│   ├── draft-idea.md
│   └── guide/
│       ├── advanced.md
│       └── notes.txt
├── config/
│   └── banner.txt
└── src/main/java/demo/Hello.java
```

To reproduce the example, use the project's Gradle Wrapper. If no Wrapper exists yet, on a machine with a compatible Gradle installation you can generate it once with `gradle wrapper --gradle-version 8.5` and commit/keep all Wrapper files. The example uses **JDK 17** for the Java task; if Gradle runs on a different JVM, a Java 17 toolchain must be available or configured via toolchain settings.

**`settings.gradle`:**

```groovy
rootProject.name = 'gradle-files-lab'
```

**`docs/intro.md`:**

```markdown
# Intro

Gradle file models.
```

**`docs/draft-idea.md`:**

```markdown
# Draft

This file is excluded.
```

**`docs/guide/advanced.md`:**

```markdown
# Advanced

Nested path demonstration.
```

**`docs/guide/notes.txt`:**

```text
Plain text, not Markdown.
```

**`config/banner.txt`:**

```text
hello from gradle
```

**`src/main/java/demo/Hello.java`:**

```java
package demo;

public final class Hello {
    private Hello() {
    }

    public static void main(String[] args) {
        System.out.println("Hello from Java 17!");
    }
}
```

**`build.gradle` (full Groovy DSL version of the file operations section):**

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

// FileTree: preserves structure under docs/ and selects by Ant patterns.
def markdownTree = fileTree('docs') {
    include '**/*.md'
    exclude '**/draft-*.md'
}

// FileCollection: lists only two specific files, without a shared root tree.
def selectedFiles = files('docs/intro.md', 'docs/guide/advanced.md')

// Directory representing docs/; used to compute relative paths.
def docsDirectory = layout.projectDirectory.dir('docs')

// Find files; declare input so Gradle tracks changes.
tasks.register('listMarkdown') {
    group = 'learning'
    description = 'List Markdown files under docs'

    inputs.files(markdownTree)
        .withPathSensitivity(PathSensitivity.RELATIVE)

    doLast {
        def root = docsDirectory.asFile.toPath()
        def relativePaths = markdownTree.files.collect { File f ->
            root.relativize(f.toPath())
                .toString()
                .replace('\\', '/')
        }.sort()

        println 'Markdown count=' + relativePaths.size()
        relativePaths.each { println it }
    }
}

// Copy FileTree: preserves guide/ under the target directory.
tasks.register('copyMarkdown', Copy) {
    group = 'learning'
    from(markdownTree)
    into(layout.buildDirectory.dir('markdown-copy'))
}

// Copy FileCollection: two files treated as individual file sources.
tasks.register('copyFlat', Copy) {
    group = 'learning'
    from(selectedFiles)
    into(layout.buildDirectory.dir('flat-copy'))
}

// Zip uses the same FileTree; preserves relative paths inside the archive.
tasks.register('zipMarkdown', Zip) {
    group = 'learning'
    archiveFileName = 'docs.zip'
    destinationDirectory = layout.buildDirectory.dir('archives')
    from(markdownTree)
}
```

Run from the root on Linux/macOS:

```bash
./gradlew -q listMarkdown
```

If you created the exact files in the example tree with no extra Markdown files, the **exact stdout of the task** is:

```text
Markdown count=2
guide/advanced.md
intro.md
```

The order of the paths is sorted via `.sort()`, so it does not depend on the order in which Gradle scans the filesystem. `listMarkdown` illustrates a task that takes file inputs **without declaring outputs**, so Gradle may re-execute it whenever invoked; declaring inputs here mainly helps track relationships with source files and demonstrate the API. Do not treat this as a fully cached artifact-producing task.

Next:

```bash
./gradlew copyMarkdown copyFlat zipMarkdown classes
```

After a successful run:

- `build/markdown-copy/intro.md` exists.
- `build/markdown-copy/guide/advanced.md` exists.
- `build/flat-copy/intro.md` and `build/flat-copy/advanced.md` exist.
- `build/archives/docs.zip` contains the filtered Markdown files, with paths relative to `docs/`.
- `build/classes/java/main/demo/Hello.class` is produced by `JavaCompile` from the Java source.

With Java 17 ready, you can run:

```bash
java -cp build/classes/java/main demo.Hello
```

The stdout of the Java program is:

```text
Hello from Java 17!
```

To test the Java source **independently of Gradle**, from the root on Unix:

```bash
mkdir -p manual-classes
javac -d manual-classes src/main/java/demo/Hello.java
java -cp manual-classes demo.Hello
```

Stdout is still `Hello from Java 17!`. On Windows, use `gradlew.bat` and the directory-creation command appropriate for your shell.

### 9.1. Adding a New File Under `docs/`

If you add `docs/guide/new.md`, `markdownTree` will reflect that file when traversed/resolved again; the next `listMarkdown` run can print `guide/new.md` as well and increase the count to 3. You do not need to edit `selectedFiles`, yet **`copyFlat` will not automatically include** that file because the collection explicitly listed two paths.

This illustrates the difference:

- `FileTree`: suited for **rule-based file selection**.
- Explicitly specified `FileCollection`: suited for **a known set of files or one assembled from multiple sources**.

## 10. Custom Task Example: `RegularFileProperty` as Input/Output and Task Wiring via Provider

The previous example used built-in `Copy` and `Zip` tasks. When you must **write a custom task that produces a file**, declare typed inputs and outputs instead of reading files at the top level and writing outputs unknown to Gradle.

Add the following **task class and task registrations to the end of `build.gradle` in section 9**:

```groovy
abstract class UppercaseBanner extends DefaultTask {

    @InputFile
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract RegularFileProperty getSourceFile()

    @OutputFile
    abstract RegularFileProperty getDestinationFile()

    @TaskAction
    void transform() {
        def inputPath = sourceFile.get().asFile.toPath()
        def outputPath = destinationFile.get().asFile.toPath()

        java.nio.file.Files.createDirectories(outputPath.parent)

        def text = java.nio.file.Files.readString(
            inputPath,
            java.nio.charset.StandardCharsets.UTF_8
        )

        java.nio.file.Files.writeString(
            outputPath,
            text.toUpperCase(java.util.Locale.ROOT),
            java.nio.charset.StandardCharsets.UTF_8
        )
    }
}

def bannerTask = tasks.register('uppercaseBanner', UppercaseBanner) {
    group = 'learning'
    sourceFile.set(layout.projectDirectory.file('config/banner.txt'))
    destinationFile.set(layout.buildDirectory.file('generated/banner-upper.txt'))
}

tasks.register('stageBanner', Copy) {
    group = 'learning'

    // Get the producer task's output Provider without hard-coding the path.
    from(bannerTask.flatMap { it.destinationFile })
    into(layout.buildDirectory.dir('staged'))
}
```

`DefaultTask`, `RegularFileProperty`, `@InputFile`, `@OutputFile`, `@TaskAction`, `@PathSensitive`, and `PathSensitivity` belong to the Gradle API included in Gradle script default imports; you can also write explicit imports if you move the class into a separate plugin source set. This is a Groovy DSL/Gradle task class; do not place this class in the application's `src/main/java` to compile with `javac`.

When running:

```bash
./gradlew stageBanner
```

Gradle needs `uppercaseBanner` to produce the input file for `stageBanner`. Because `from(bannerTask.flatMap { it.destinationFile })` wires the producer task's output `RegularFileProperty`, Gradle can infer the task dependency from the Provider's metadata. You **do not need to call `bannerTask.get()`** just to obtain the path.

After running, you have:

```text
build/
├── generated/
│   └── banner-upper.txt
└── staged/
    └── banner-upper.txt
```

With `config/banner.txt` containing `hello from gradle`, the contents of both files are:

```text
HELLO FROM GRADLE
```

If the source file ends with a newline, the output file also preserves that newline because the code only uppercases characters; do not treat byte/file length as "stdout" here.

Key takeaways:

1. **`sourceFile`** is a `RegularFileProperty` with `@InputFile`; Gradle knows the source file affects the output.
2. **`destinationFile`** is a `RegularFileProperty` with `@OutputFile`; Gradle knows which file is produced.
3. `@TaskAction` is where file reading/writing actually happens.
4. `Files.createDirectories(...)` runs inside the action to ensure the parent directory exists.
5. **A Provider from a producer's output** lets you wire tasks without hard-coding paths and without calling `.get()` eagerly in the build script.

**Limitation of the example:** having proper task inputs/outputs is the foundation for up-to-date checks; **build-cache eligibility**, configuration-cache compatibility, absolute paths, implementation details, and reproducibility still need to be verified against actual plugin/build requirements. Do not claim every custom task is automatically cached just because it has `@OutputFile`.

## 11. `DirectoryProperty` in a Custom Task: An Entire Directory as Output

For work that generates **multiple files** in the same directory, instead of trying to create a `RegularFileProperty` for one file and stuffing other files alongside it, you can declare a `DirectoryProperty` as the output:

```groovy
abstract class GeneratePages extends DefaultTask {

    @OutputDirectory
    abstract DirectoryProperty getOutputDir()

    @TaskAction
    void generate() {
        def root = outputDir.get().asFile.toPath()
        java.nio.file.Files.createDirectories(root)
        java.nio.file.Files.writeString(
            root.resolve('index.txt'),
            'Generated by Gradle',
            java.nio.charset.StandardCharsets.UTF_8
        )
    }
}

tasks.register('generatePages', GeneratePages) {
    outputDir.set(layout.buildDirectory.dir('generated-pages'))
}
```

This is a **standalone snippet** you can add to `build.gradle` in the example above. When invoking `./gradlew generatePages`, the task creates `build/generated-pages/index.txt`. Because the task uses `@OutputDirectory`, Gradle tracks the output directory; however, the task declares no changeable inputs in this example, so you should add the `@Input` or `@InputFiles` properties that actually affect the output before applying this pattern to a production generator.

Do not extract `layout.buildDirectory.dir('generated-pages')` at the top level with `.get().asFile` and pass that value around everywhere. Typed configuration with `DirectoryProperty` keeps tasks and plugins working with outputs within the proper scope.

### When There Are Multiple Input Files in a Custom Task

```groovy
abstract class InspectSources extends DefaultTask {
    @InputFiles
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract ConfigurableFileCollection getSources()
}
```

This snippet is an **illustrative class skeleton**, without an action. How to configure it:

```groovy
tasks.register('inspectSources', InspectSources) {
    sources.from(fileTree('docs') { include '**/*.md' })
}
```

Both snippets only illustrate typed inputs; you need to add a `@TaskAction` to the class to perform actual analysis. **`ConfigurableFileCollection`** is suitable for multi-input collections coming from one or more `FileTree` instances, `Provider`s, and task outputs.

## 12. Comparing Groovy DSL and Kotlin DSL for the Same Operations

Kotlin DSL uses different syntax, but the file model does not change:

| Goal | Groovy DSL | Kotlin DSL |
| --- | --- | --- |
| A Java File | `file('docs/intro.md')` | `file("docs/intro.md")` |
| Gradle Directory | `layout.projectDirectory.dir('docs')` | `layout.projectDirectory.dir("docs")` |
| Gradle RegularFile | `layout.projectDirectory.file('config/banner.txt')` | `layout.projectDirectory.file("config/banner.txt")` |
| Lazy output directory | `layout.buildDirectory.dir('reports')` | `layout.buildDirectory.dir("reports")` |
| Lazy output file | `layout.buildDirectory.file('reports/out.txt')` | `layout.buildDirectory.file("reports/out.txt")` |
| FileCollection | `files('a.txt', 'b.txt')` | `files("a.txt", "b.txt")` |
| FileTree | `fileTree('docs') { include '**/*.md' }` | `fileTree("docs") { include("**/*.md") }` |
| Copy | `tasks.register('copyDocs', Copy) { ... }` | `tasks.register<Copy>("copyDocs") { ... }` |

Kotlin DSL alternative for the two copy tasks, using the same `docs/` from section 9:

```kotlin
// build.gradle.kts — configuration snippet for a Kotlin DSL project
val markdownTree = fileTree("docs") {
    include("**/*.md")
    exclude("**/draft-*.md")
}

val selectedFiles = files(
    "docs/intro.md",
    "docs/guide/advanced.md"
)

tasks.register<Copy>("copyMarkdown") {
    from(markdownTree)
    into(layout.buildDirectory.dir("markdown-copy"))
}

tasks.register<Copy>("copyFlat") {
    from(selectedFiles)
    into(layout.buildDirectory.dir("flat-copy"))
}
```

**Do not keep both `build.gradle` and `build.gradle.kts` at the same time expecting both scripts to configure one project.** When switching DSLs, migrate all relevant configurations completely and re-run tasks to verify.

## 13. Cases Where `FileCollection` and `FileTree` Are Not Interchangeable

### 13.1. Classpath

A Java classpath typically consists of multiple JAR files and classes directories:

```groovy
def runtimeFiles = files('libs/api.jar', 'build/classes/java/main')
```

In this illustrative example, the JAR may or may not exist yet; it is a **path**, not a dependency from Maven Central. In a real application, the Java plugin provides `configurations.runtimeClasspath` as a metadata-rich source for resolved dependencies. Use `FileCollection`/`Configuration` for classpaths; do not turn an entire classpath into a `fileTree` and lose the identity of JAR elements and the required classpath ordering.

**`asPath`** can supply a classpath-formatted string for command lines, though you should prefer `classpath.from(...)`, `classpath = ...`, or task types that accept `FileCollection` directly; avoid manually concatenating non-portable path strings.

### 13.2. Compiler Source Set

```groovy
def javaSources = fileTree('src/main/java') {
    include '**/*.java'
}
```

`FileTree` is suitable when you need to traverse Java source files as a tree. However, with the Java plugin, the `sourceSets.main.java` source set and the `compileJava` task already manage sources, conventions, and file tracking. Configure source sets/tasks through their dedicated APIs when appropriate, rather than building custom compile tasks from manually listed files.

### 13.3. A Single Required Configuration File

If a task reads a single `config/banner.txt`, use `RegularFileProperty` with `@InputFile`, not `FileTree` or `FileCollection` merely because they are more flexible. Using the exact type enables validation to catch a directory passed where a file is expected.

### 13.4. A Single Input Directory

If a task must inspect **an entire directory** (for example, a structured template set), `DirectoryProperty` with `@InputDirectory` expresses the contract more clearly than individual files. If you only want to select `.md` files inside a directory, `FileTree` with `@InputFiles` narrows the input accurately.

### 13.5. Archives vs. Trees Inside Archives

To copy `package.zip` as a single file, use `RegularFile`/`File` or a single-element `FileCollection`. To **unpack** or read individual entries inside it, use `zipTree('package.zip')`. The two operations yield completely different results even though the source path points to the same ZIP file.

## 14. Gradle Inputs/Outputs, Up-to-Date Checks, and Path Preservation

A task that creates files must define **what data affects the result** (inputs) and **which files/directories are produced** (outputs). Gradle uses this information to:

- Validate that input paths are valid when the task needs to run.
- Check input/output changes and mark the task `UP-TO-DATE` when appropriate.
- Support the build cache according to task policies and conditions.
- Infer producer–consumer relationships when task providers/outputs are used.
- Detect certain undeclared input/output relationships.

Ad-hoc configuration example:

```groovy
tasks.register('reportDocCount') {
    def docs = fileTree('docs') {
        include '**/*.md'
    }
    def destination = layout.buildDirectory.file('reports/doc-count.txt')

    inputs.files(docs)
        .withPathSensitivity(PathSensitivity.RELATIVE)
    outputs.file(destination)

    doLast {
        def out = destination.get().asFile.toPath()
        java.nio.file.Files.createDirectories(out.parent)
        java.nio.file.Files.writeString(
            out,
            'Count=' + docs.files.size(),
            java.nio.charset.StandardCharsets.UTF_8
        )
    }
}
```

This is a **runnable extra task** when the project already has the `docs/` directory and you add it to `build.gradle` from section 9. When the directory has the three `.md` files—intro, draft, and advanced—the output content is `Count=3`; this example **does not** exclude `draft-*.md`, because it intentionally uses a different `FileTree` than `markdownTree` in section 9.

Notable points:

- `inputs.files(docs)` tells Gradle the source files; `outputs.file(destination)` declares the output.
- `PathSensitivity.RELATIVE` tells Gradle how to normalize input paths when fingerprinting; appropriate when relative names/paths matter.
- `doLast` is where the file is actually written.
- `destination.get()` is inside the action, not eagerly forcing the output provider at the top level.
- `Count=3` is the **file content**, not task stdout.

**Warning:** in production tasks, write a custom task type with typed properties as in section 10 rather than overusing ad-hoc tasks. To support the configuration cache, avoid capturing `Project`/`Script` or incompatible APIs in actions and follow Gradle's version-specific rules. This example is meant to clarify inputs/outputs and paths, not to claim full production optimization.

### Distinguishing Input Trees from Output Trees

An `@InputFiles` input can be a `FileTree`: Gradle snapshots the files matching the filter.

For **outputs**, however, you should usually declare an `@OutputDirectory` or a well-defined list of output files. Do not use a dynamically scanned `FileTree` as `@OutputFiles` when you want caching, because the output set is not known upfront and full output identification may be limited. Gradle documentation notes that using a file tree for certain output collections can disable task caching.

### Do Not Confuse Task Names with File Names

`tasks.register('generateDocs')` registers a **task**; it does not create `build/docs/` just from its name. `layout.buildDirectory.dir('docs')` only specifies a location; it does not create a task. For Gradle to actually produce files, you need a task with an appropriate action and properly declared outputs.

## 15. Common Pitfalls and How to Fix Them

| Problem | Why does it happen? | How to fix |
| --- | --- | --- |
| `new File('docs')` works only on a personal machine | Relies on the JVM's current working directory | Use `file('docs')` or `layout.projectDirectory.dir('docs')`. |
| `files('docs/**/*.md')` finds no Markdown files | `files` does not apply Ant globbing to strings | Use `fileTree('docs') { include '**/*.md' }`. |
| Copying two files loses subdirectory structure | Source is a flat `FileCollection` of individual files | Use a `FileTree` or a `CopySpec` with the right root directory. |
| `copyMarkdown` includes `draft-idea.md` | Missing `exclude` or filter placed on the wrong `CopySpec` | Apply `include`/`exclude` on the tree or inside the right `from` block. |
| Pattern `*.md` misses files in subdirectories | Pattern applies only to the direct level | Use `**/*.md` when recursive scanning is needed. |
| `.singleFile` throws an error | Collection does not contain exactly one element | Check the source; use `.files` if multiple paths are expected. |
| `Provider<RegularFile>` lacks `.asFile` as expected | Accessing property on the provider instead of its value | Pass the `Provider` directly; only call `.get().asFile` when truly needed. |
| Consumer reads file before producer runs | Passed only a path string, missing dependency metadata | Wire tasks via output provider or declare the proper dependency. |
| Running `./gradlew help` already scans thousands of files | Eager `.files` or `visit` during script configuration | Move scanning into task actions/inputs; avoid top-level filesystem I/O. |
| Task stays `UP-TO-DATE` even though real input changed | Incomplete `@InputFile`/`@InputFiles` or wrong tracking | Declare inputs properly, check path sensitivity and hidden data sources. |
| Task re-runs too frequently | Inputs contain extra files, wrong outputs, or changing fingerprints | Narrow the `FileTree`, declare minimal yet complete inputs/outputs. |
| `Copy` reports filename collision | Flat `FileCollection` or multiple trees produce the same relative path | Review source structure and `duplicatesStrategy`; avoid silent data loss. |
| `FileTree` does not see archive contents | `fileTree` scans only the regular filesystem | Use `zipTree`/`tarTree` for archive contents. |
| Output missing even though `Directory` exists | `Directory` is a **location descriptor**, not a file-creating task | Run the producer task and verify the declared output property/path. |

## 16. Rules for Designing a Reliable Build

1. **Use `ProjectLayout` when possible.** `layout.projectDirectory` and `layout.buildDirectory` are clearer than machine-specific hardcoded paths.
2. **Separate paths from operations.** Creating a location does not create a file; declare inputs/outputs during configuration, and perform I/O in task actions.
3. **Keep Providers lazy.** Avoid `.get()`, `.files`, and `.asPath` at the top level if the consuming API accepts a provider or collection directly.
4. **Choose `FileCollection` for discrete sets; `FileTree` for pattern-based selection over a directory tree.** Do not collapse every case into a manual `Set<File>`.
5. **Prefer typed properties in custom tasks.** One input file → `RegularFileProperty`; multiple inputs → `ConfigurableFileCollection`; directory output → `DirectoryProperty`.
6. **Declare all inputs/outputs that affect the work.** Without accurate metadata, Gradle cannot reliably ensure incremental builds, up-to-date checks, caching, and task ordering.
7. **Wire producer outputs via Provider when possible.** Do not replace this with a hardcoded `build/foo` path string hoping Gradle will infer which task must run.
8. **Preserve relative structure when copying or zipping.** Check `FileTree`/`CopySpec` to avoid flattening identically named files and losing data.
9. **Use globs only in APIs that support them.** `fileTree` supports Ant patterns; `files('*.md')` does not have equivalent semantics.
10. **Do not depend on filesystem traversal order.** Sort lists if you want deterministic logs, reports, or artifacts.
11. **Avoid reading secrets or unrelated files in automated tasks.** Select files with narrow patterns, avoid printing sensitive content, and do not unpack untrusted archives into sensitive locations.
12. **Verify with the Wrapper and a clean build when needed.** A task succeeding thanks to stale outputs does not prove that producer/consumer relationships are correct.

## 17. Self-Check Questions

**Q1.** Do `file('docs/intro.md')` and `layout.projectDirectory.file('docs/intro.md')` return the same type?

**Answer:** No. The first returns `java.io.File`; the second returns Gradle's `RegularFile`. Both values can point to the same location.

**Q2.** Does `layout.buildDirectory.dir('reports')` return a `Directory` directly or a provider?

**Answer:** A `Provider<Directory>`, because `layout.buildDirectory` is a `DirectoryProperty`. Call `.get()` only when you actually need the `Directory` immediately.

**Q3.** Why isn't `files('docs')` interpreted by default as all `.md` files inside `docs/`?

**Answer:** Here, `FileCollection` represents the directory path as a single element. To scan by pattern, use `fileTree('docs') { include '**/*.md' }` or an appropriate directory-traversal API.

**Q4.** How can copying `docs/guide/advanced.md` differ between a `FileTree` and a `FileCollection` listing only that individual file?

**Answer:** `FileTree` preserves the relative path `guide/advanced.md` when consumed by a `Copy` task; the flat `FileCollection` in the example copies the single file as `advanced.md` at the destination root.

**Q5.** Is `FileTree` a kind of `FileCollection`?

**Answer:** Yes, `FileTree` extends `FileCollection`. However, not every `FileCollection` automatically becomes a `FileTree`.

**Q6.** Does `files('docs/**/*.md')` scan all Markdown files like `fileTree`?

**Answer:** No. `files` does not automatically expand glob strings into matching files. You must use an API that supports filtering.

**Q7.** Which annotations/properties should a custom task use if it takes one config file and generates one report file?

**Answer:** `@InputFile RegularFileProperty` for the source and `@OutputFile RegularFileProperty` for the destination; perform I/O inside `@TaskAction`.

**Q8.** After declaring `layout.buildDirectory.file('generated/output.txt')`, does the file appear automatically?

**Answer:** No. That only defines the expected location. A producer task must actually create the file and properly declare its output.

**Q9.** Suppose you have `TaskProvider<Generate>` with a `RegularFileProperty` output. If a `Copy` task needs that file, should you call `.get().asFile` at the top level?

**Answer:** No. Wire the output Provider, such as `producer.flatMap { it.outputFile }`, into `Copy.from(...)` to preserve dependency metadata and laziness when the API supports it.

**Q10.** If a task only prints the count of Markdown files and produces no artifacts, does `inputs.files(fileTree(...))` automatically make the task cacheable?

**Answer:** No. The task lacks tracked outputs and other caching requirements; declaring inputs does not create outputs or enable caching on its own.

**Q11.** When should you choose `zipTree` instead of `fileTree`?

**Answer:** When you need to inspect or extract the **contents of a ZIP/JAR** as a tree, rather than scanning a regular directory.

**Q12.** Why should `new File('src')` be avoided in build scripts?

**Answer:** Because relative paths depend on the JVM's working directory, which is not guaranteed to match the project directory. Using `file`/`layout` APIs makes builds more portable.

## 18. References

- [Gradle User Manual — Working With Files](https://docs.gradle.org/current/userguide/working_with_files.html): `Project.file`, `Project.files`, `FileCollection`, `FileTree`, `zipTree`, `Copy`, directories, and lazy file paths.
- [Gradle User Manual — Incremental Build](https://docs.gradle.org/current/userguide/incremental_build.html): `@InputFile`, `@InputFiles`, `@InputDirectory`, `@OutputFile`, `@OutputDirectory`, task input/output validation.
- [Gradle — ConfigurableFileCollection API](https://docs.gradle.org/current/javadoc/org/gradle/api/file/ConfigurableFileCollection.html): `from`, `builtBy`, file collection sources.
- [Gradle — FileTree API](https://docs.gradle.org/current/javadoc/org/gradle/api/file/FileTree.html): `visit`, `matching`, file tree structure.
- [Gradle — ProjectLayout API](https://docs.gradle.org/current/javadoc/org/gradle/api/file/ProjectLayout.html): `projectDirectory`, `buildDirectory`, and project-relative locations.

**Conclusion:** `File` and `RegularFile` represent a single file's location; `Directory` represents a directory's location; `FileCollection` groups discrete paths; and `FileTree` represents a file tree that can be filtered by patterns. Combining these objects with **typed properties, the Provider API, and task input/output declarations** enables Gradle to know which files are read, which files are produced, which tasks must run, and why builds stay reproducible across environments.