# Selecting Files Using include, exclude, and Patterns in Gradle

## 1. What Problem Does This Lesson Solve?

In a Java/Gradle project, source directories rarely contain only the files you want to compile, copy, or package. They may also contain documentation, drafts, backups, environment-specific configs, images, and developer-only files. Gradle provides **file filtering** via `include`, `exclude`, and **Ant-style patterns**, commonly used with `Copy`, `Sync`, `FileTree`, `ProcessResources`, `Jar`, and several other tasks.

For example, if you have:

~~~text
assets/
├── config/
│   ├── app.json
│   └── test-debug.json
├── docs/
│   ├── guide.md
│   └── draft/
│       └── notes.md
├── images/
│   ├── logo.svg
│   └── old/
│       └── old-logo.svg
├── notes.txt
└── tmp/
    └── cache.tmp
~~~

And the requirement is: "Copy `.md`, `.svg`, and `.json`, but omit the `draft` and `old` directories as well as `test-*.json` files", you can declare:

~~~kotlin
tasks.register<Copy>("copySelectedAssets") {
    from("assets") {
        include("**/*.md", "**/*.svg", "**/*.json")
        exclude("**/draft/**", "**/old/**", "**/test-*.json")
    }
    into(layout.buildDirectory.dir("selected-assets"))
    includeEmptyDirs = false
}
~~~

Running `gradle copySelectedAssets` will copy **the three matching files** to `build/selected-assets`, preserving relative structure:

~~~text
build/selected-assets/
├── config/app.json
├── docs/guide.md
└── images/logo.svg
~~~

This is **file filtering at source selection time**; it does not modify the original files. Do not confuse it with **filtering content inside files** using `filter(...)`, with `exclude` in dependency resolution, or with Git's file ignore rules.

Lesson goals: understand `*`, `?`, and `**` patterns accurately, know what root paths are matched relative to, apply `include`/`exclude` in the right scope, write runnable Gradle Groovy/Kotlin DSL, and verify actual results rather than guessing.

## 2. Which APIs Support File Selection?

### 2.1. `CopySpec` — Copy Specification

When using `Copy` or `Sync`, Gradle builds a **`CopySpec`** consisting of `from(...)` sources, `into(...)` destinations, and filters. Many of these APIs extend `PatternFilterable`, which defines `include(...)` and `exclude(...)`.

~~~kotlin
tasks.register<Copy>("copyDocuments") {
    from("documents")
    include("**/*.md")
    exclude("**/draft/**")
    into(layout.buildDirectory.dir("documents"))
}
~~~

In this example, all patterns are applied to paths **under the `documents` source**. Results are copied into the build directory relative to the source root, unless you configure destination path transformations.

### 2.2. `FileTree` — File Collection with Directory Structure

`fileTree(...)` creates a **`FileTree`** from a directory and supports filtering:

~~~kotlin
val markdownFiles = fileTree("documents") {
    include("**/*.md")
    exclude("**/draft/**")
}
~~~

`markdownFiles` is not a `List<String>` or a single path string. It is a file tree that can be passed to `from(markdownFiles)` or used as a source for other tasks. Selection patterns are applied when Gradle processes the file tree.

### 2.3. Resources, Source Sets, and Archive Tasks

The Java plugin has source sets such as `main` and `test`, along with tasks like `processResources` and `jar`. You can select which resources are copied onto the classpath or packaged into archives.

Tasks like `ProcessResources` and `Jar` use similar file selection principles, yet **they do not operate at the same scope**. Filtering on `sourceSets.main.resources` affects the source resource set; filtering on `processResources` affects the resource-processing copy task; filtering on `jar` affects the entries considered for the JAR. Choose the right layer for your goal and do not assume filtering at one layer permanently alters the source files.

## 3. Include/Exclude Rules — The Must-Know Core

Gradle applies logic equivalent to:

> A file is selected if it matches **at least one include** (when includes are specified) and **does not match any exclude**.

Specifically:

1. **No `include` declared:** By default, all files in the source scope are candidates, subject to any other applicable exclusions (including default excludes of the file tree mechanism, if any).
2. **One or more `include` rules:** Only files matching **at least one** include pattern/spec are candidates. Multiple includes have an **OR** relationship, not AND.
3. **One or more `exclude` rules:** Files matching **any** exclude pattern/spec are dropped. Multiple excludes also follow **OR** logic across exclusion conditions.
4. **Matches both an include and an exclude:** **Exclude wins**. Writing `include` before or after `exclude` is not a "last call wins" rule.

Example:

~~~kotlin
from("assets") {
    include("**/*.json", "**/*.md")
    exclude("**/draft/**", "**/test-*.json")
}
~~~

- `config/app.json`: matches include `**/*.json` and matches no exclude → selected.
- `config/test-debug.json`: matches include, but also matches `**/test-*.json` → **excluded**.
- `docs/guide.md`: matches `**/*.md` and is not excluded → selected.
- `docs/draft/notes.md`: matches include but excluded by `**/draft/**`.
- `images/logo.svg`: matches no include → not selected.

**Reading this as Boolean logic:**

~~~text
selected(file) =
    (no explicit include OR matchesAnyInclude(file))
    AND
    NOT matchesAnyExclude(file)
~~~

Note also: file tree traversal can apply **default excludes** for certain files (such as version-control metadata files per Ant's default exclude list). Therefore, "no `include`/`exclude` declared" should not be taken as a guarantee that every hidden or metadata file will appear in every API or context.

## 4. Ant-Style Patterns: What Do `*`, `?`, and `**` Mean?

Strings passed to `include("...")` and `exclude("...")` are not Java regular expressions (`java.util.regex`). They are **Ant-style path patterns**.

| Symbol | Meaning | Typical example |
| --- | --- | --- |
| `*` | Matches 0 or more characters **within a single path segment**; does not cross directory separators | `*.json` in one folder, `test-*.json` |
| `?` | Matches exactly one character **within a single path segment** | `data?.csv` matches `data1.csv` |
| `**` | Matches zero or more directory/path levels, per Ant syntax | `**/*.md`, `**/private/**` |
| `/` | Separates path segments in patterns | `config/*.json` |
| Directory path ending in `/` | In Ant patterns, a trailing `**` is implied | `docs/` is equivalent to intending to select the whole tree under `docs` |

**Common pitfalls:**

- `*.properties`: matches `.properties` files directly at the matching scope root.
- `**/*.properties`: matches `.properties` at the root **and** in subdirectories.
- `config/*.json`: only JSON files directly under `config`, not `config/nested/file.json`.
- `config/**/*.json`: includes JSON files under `config` at both direct and nested levels.
- `**/private/**`: excludes paths under any directory named `private` at any depth.
- `**/*.tmp`: excludes `.tmp` files at any depth, but **does not** exclude `.tmp.bak` merely because `.tmp` appears in the name.
- `report-?.txt` matches `report-1.txt` but does not match `report-12.txt`.

Do not replace `**/*.md` with `.*\.md$` expecting Gradle to interpret it as regex. If you truly need complex conditions based on filename, size, or content, use `include(Spec<FileTreeElement>)`/`exclude(Spec<FileTreeElement>)` or an appropriate filtering API (section 10).

### 4.1. Separators and Case Sensitivity

In Gradle Ant patterns, use `/` for directories **even on Windows** to keep scripts consistent. The API also supports `\` as a pattern separator, but in Kotlin/Groovy strings backslash interacts with language escaping, so `/` is simpler.

In `Copy`/`CopySpec`, the `caseSensitive` property defaults to `true`. For instance, `README.MD` may not match `**/*.md` when case sensitivity is enabled. When case-insensitive matching is genuinely needed, you can configure it in Kotlin DSL:

~~~kotlin
tasks.register<Copy>("copyMarkdownAnyCase") {
    from("documents")
    include("**/*.md")
    isCaseSensitive = false
    into(layout.buildDirectory.dir("markdown-any-case"))
}
~~~

This is a file selection example for a `Copy` task: to test it, create a `documents` directory with `.md`/`.MD` files. By default, keep file extensions consistent to avoid differing results due to case matching or filesystems.

## 5. What Are Patterns Evaluated Relative To?

This is the single most frequent mistake: writing the right pattern against **the wrong matching root**.

Consider:

~~~text
my-project/
├── build.gradle.kts
└── input/
    ├── config/
    │   └── app.json
    └── docs/
        └── guide.md
~~~

Correct example:

~~~kotlin
tasks.register<Copy>("copyJson") {
    from("input")
    include("config/*.json")
    into(layout.buildDirectory.dir("json-output"))
}
~~~

Gradle uses `input` as the source root, so the file has the **relative path** `config/app.json`. The pattern `config/*.json` matches.

Example that fails its intent:

~~~kotlin
tasks.register<Copy>("copyJsonWrong") {
    from("input")
    include("input/config/*.json")
    into(layout.buildDirectory.dir("json-wrong"))
}
~~~

Once `from("input")` sets the root, the relative path **no longer** has the `input/` prefix. Thus `input/config/*.json` does not match `config/app.json`; with the source layout above, the task copies none of the intended JSON files.

**Change the source root and the pattern must change accordingly:**

~~~kotlin
tasks.register<Copy>("copyJsonFromRoot") {
    from(layout.projectDirectory)
    include("input/config/*.json")
    into(layout.buildDirectory.dir("json-from-root"))
}
~~~

Here the source is the entire project directory, so the pattern must include the `input/` prefix. However, scanning the entire project may accidentally evaluate unrelated files; prefer the narrowest source root that satisfies the requirement.

### 5.1. The Source Directory Name Is Not Automatically Preserved at the Destination

~~~kotlin
tasks.register<Copy>("copyDocs") {
    from("input/docs")
    into(layout.buildDirectory.dir("output"))
}
~~~

`input/docs/guide.md` is placed at `build/output/guide.md`, **not** `build/output/docs/guide.md`, because `docs` is part of the `from` source path. To keep the `docs` directory at the destination:

~~~kotlin
tasks.register<Copy>("copyDocsWithFolder") {
    from("input") {
        include("docs/**")
    }
    into(layout.buildDirectory.dir("output-with-docs"))
}
~~~

Then the relative path `docs/guide.md` is preserved at `build/output-with-docs/docs/guide.md`.

### 5.2. Distinguishing Gradle Relative Paths from CWD

`file("input")` and `from("input")` in a project script are resolved relative to the **project directory**, not necessarily the current shell directory. Avoid calling `new File("input")` or `File("input")` where Gradle does not manage path resolution if code depends on CWD. In modern build logic, prefer `layout.projectDirectory.dir("input")` and `layout.buildDirectory.dir("...")`.

## 6. Selecting Files in a `Copy` Task — Kotlin DSL and Groovy DSL

### 6.1. Kotlin DSL

~~~kotlin
tasks.register<Copy>("copyConfigs") {
    from("src/config") {
        include("**/*.properties", "**/*.yaml")
        exclude("**/local/**", "**/*.bak")
    }
    into(layout.buildDirectory.dir("filtered-config"))
    includeEmptyDirs = false
}
~~~

This is a task configuration snippet; it does not create the source files. If `src/config` exists, only matching properties/YAML files are copied, omitting files inside `local` folders and `.bak` backups. Filenames and depth are preserved relative to `src/config`.

### 6.2. Groovy DSL Equivalent

~~~groovy
tasks.register('copyConfigs', Copy) {
    from('src/config') {
        include '**/*.properties', '**/*.yaml'
        exclude '**/local/**', '**/*.bak'
    }
    into layout.buildDirectory.dir('filtered-config')
    includeEmptyDirs = false
}
~~~

The semantics match the Kotlin DSL version. The differences are mainly Groovy syntax for strings and method calls. Do not paste `include '**/*.properties'` into `build.gradle.kts`: Kotlin DSL requires `include("**/*.properties")`.

### 6.3. Multiple Separate `include`/`exclude` Calls Are Additive

~~~kotlin
tasks.register<Copy>("copyTexts") {
    from("input")
    include("**/*.txt")
    include("**/*.md")
    exclude("**/draft/**")
    exclude("**/private/**")
    into(layout.buildDirectory.dir("texts"))
}
~~~

The two `include` calls form an **OR** selection set, not a requirement that a file end in both `.txt` and `.md`. The two `exclude` calls combine to exclude files matching **either** rule. If you want to **replace** existing patterns instead of appending, `setIncludes(...)`/`setExcludes(...)` have different semantics from additive `include(...)`/`exclude(...)` calls.

### 6.4. Filtering at the `Copy` Task Level vs. Per `from` Source

All sources are filtered:

~~~kotlin
tasks.register<Copy>("copyAllFiltered") {
    from("assets")
    from("documents")
    include("**/*.md")
    into(layout.buildDirectory.dir("all-markdown"))
}
~~~

Only the first source is filtered:

~~~kotlin
tasks.register<Copy>("copyTwoSources") {
    from("assets") {
        include("**/*.md")
    }
    from("documents")
    into(layout.buildDirectory.dir("two-sources"))
}
~~~

In the second example, `from("assets")` has a child `CopySpec` filtering for Markdown, while `from("documents")` does not inherit that sibling child spec's filter. Therefore, **do not infer that all sources are restricted to Markdown**.

Applying `include("**/*.md")` at the **task level** applies the filter across the task's sources. Placing it inside `from(...) { }` scopes the filter to that `CopySpec` branch; shared excludes at the parent level still cascade downward.

## 7. Complete Hands-On Lab: Java 17 + Filtering Assets and Resources

This lab can be built from scratch using **JDK 17** and a compatible Gradle installation (or a prepared Gradle Wrapper). No external libraries are needed: only Gradle's built-in Application plugin and the Java Standard Library.

### 7.1. Create the Exact Directory Tree

~~~text
file-pattern-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── assets/
│   ├── config/
│   │   ├── app.json
│   │   └── test-debug.json
│   ├── docs/
│   │   ├── guide.md
│   │   └── draft/
│   │       └── notes.md
│   ├── images/
│   │   ├── logo.svg
│   │   └── old/
│   │       └── old-logo.svg
│   ├── notes.txt
│   └── tmp/
│       └── cache.tmp
└── src/
    └── main/
        ├── java/
        │   └── demo/
        │       └── Main.java
        └── resources/
            ├── app.properties
            ├── env/
            │   ├── dev.properties
            │   └── prod.properties
            ├── public/
            │   └── help.txt
            └── docs/
                ├── manual.md
                └── private/
                    └── notes.md
~~~

Create the exact directories and files shown above. The asset files (`.json`, `.md`, `.svg`, `.tmp`) can contain short valid text or placeholder content because the `Copy` task only selects and copies them **without parsing JSON/SVG**. Specifically, `src/main/resources/app.properties` needs exact content:

~~~properties
app.name=resource-demo
~~~

`src/main/resources/env/dev.properties`:

~~~properties
environment=dev
~~~

`src/main/resources/env/prod.properties`:

~~~properties
environment=prod
~~~

`src/main/resources/docs/manual.md`:

~~~markdown
# User manual
~~~

`src/main/resources/docs/private/notes.md`:

~~~markdown
# Internal notes
~~~

`src/main/resources/public/help.txt`:

~~~text
Usage information
~~~

### 7.2. `settings.gradle.kts`

~~~kotlin
rootProject.name = "file-pattern-lab"
~~~

### 7.3. `build.gradle.kts` — Complete Code

~~~kotlin
import org.gradle.language.jvm.tasks.ProcessResources

plugins {
    id("application")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.Main")
}

// Package only needed resources onto the runtime classpath.
tasks.named<ProcessResources>("processResources") {
    include("**/*.properties", "public/**/*.txt", "docs/**/*.md")
    exclude("**/private/**", "**/*.tmp", "env/prod.properties")
    includeEmptyDirs = false
}

// Copy a filtered set of assets from a separate source.
tasks.register<Copy>("copySelectedAssets") {
    group = "learning"
    description = "Select .md/.svg/.json, excluding draft, old, and test JSON"

    from("assets") {
        include("**/*.md", "**/*.svg", "**/*.json")
        exclude("**/draft/**", "**/old/**", "**/test-*.json")
    }

    into(layout.buildDirectory.dir("selected-assets"))
    includeEmptyDirs = false
}
~~~

**Explanation:**

1. `plugins { id("application") }` provides Java/Application tasks, including `processResources` and `run`.
2. `tasks.named<ProcessResources>("processResources")` configures the **existing resource processing task** rather than creating another task of the same name.
3. `include("**/*.properties", "public/**/*.txt", "docs/**/*.md")` allows properties files at any level, TXT files under `public`, and Markdown files under `docs`.
4. `exclude("**/private/**", "**/*.tmp", "env/prod.properties")` excludes files inside `private` folders, temporary files, and the production config. **Exclude wins** even though `prod.properties` matched `**/*.properties`.
5. `copySelectedAssets` is a separate `Copy` task that filters `assets` and writes to `build/selected-assets`.
6. `includeEmptyDirs = false` avoids copying empty directories left behind by filtering; by default, a `Copy` task includes empty directories.

### 7.4. `Main.java` — Java 17 Reading Only the Retained Resources

Create `src/main/java/demo/Main.java`:

~~~java
package demo;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws IOException {
        Properties properties = new Properties();

        try (InputStream input =
                 Main.class.getResourceAsStream("/app.properties")) {
            if (input == null) {
                throw new IOException("Missing app.properties");
            }
            properties.load(input);
        }

        System.out.println("App=" + properties.getProperty("app.name"));
        System.out.println("Dev resource=" +
                (Main.class.getResource("/env/dev.properties") != null));
        System.out.println("Manual resource=" +
                (Main.class.getResource("/docs/manual.md") != null));
        System.out.println("Prod resource=" +
                (Main.class.getResource("/env/prod.properties") != null));
        System.out.println("Private resource=" +
                (Main.class.getResource("/docs/private/notes.md") != null));
    }
}
~~~

This is valid **Java 17** code. With the Application plugin, Gradle processes resources via `processResources` before launching the app via `run`; the application checks resources on the **processed runtime classpath**, rather than scanning `src/main/resources` directly.

### 7.5. Running the Asset-Filtering Task

From the `file-pattern-lab` directory:

~~~bash
gradle --console=plain copySelectedAssets
~~~

Expected output files (excluding `draft`, `old`, `test-debug.json`, `cache.tmp`, and `notes.txt`):

~~~text
build/selected-assets/config/app.json
build/selected-assets/docs/guide.md
build/selected-assets/images/logo.svg
~~~

**This is the expected file list, not fixed Gradle stdout.** Gradle logs may show `UP-TO-DATE` or other task states depending on build status. On macOS/Linux you can verify with:

~~~bash
find build/selected-assets -type f | sort
~~~

On Windows PowerShell:

~~~powershell
Get-ChildItem build/selected-assets -Recurse -File |
    ForEach-Object { $_.FullName }
~~~

Absolute paths on Windows differ from the relative path list above; compare the three child paths inside `selected-assets`.

### 7.6. Running Java via Gradle and Predicting Output

~~~bash
gradle --quiet run
~~~

With the source state from section 7.1, the **stdout produced by the Java program** is:

~~~text
App=resource-demo
Dev resource=true
Manual resource=true
Prod resource=false
Private resource=false
~~~

Why?

- `app.properties` matches `**/*.properties`, so it is on the classpath.
- `env/dev.properties` also matches and is not excluded.
- `docs/manual.md` matches `docs/**/*.md`.
- `env/prod.properties` matches include, but is excluded by `exclude("env/prod.properties")`.
- `docs/private/notes.md` matches include, but is excluded by `exclude("**/private/**")`.

`Main.class.getResource(...)` returns a URL if the resource exists on the classpath and `null` otherwise. Do not confuse this with the fact that excluded files **still exist in the source directory**: Gradle simply omits them from the set processed to the destination.

### 7.7. Inspecting the Gradle-Generated Resources Directory

~~~bash
gradle --console=plain processResources
~~~

After the task runs, check:

~~~text
build/resources/main/app.properties
build/resources/main/env/dev.properties
build/resources/main/docs/manual.md
build/resources/main/public/help.txt
~~~

Neither `build/resources/main/env/prod.properties` nor `build/resources/main/docs/private/notes.md` should be produced by this run.

**Note when repeating the experiment:** If you previously ran a build with different filter rules, the destination may still hold old outputs depending on the task/state and cleanup behavior. To test from a clean state without deleting files manually, run `gradle clean processResources` or `gradle clean run` with the Java/Application plugin applied. `clean` deletes the project's **build directory**; never use it on source directories containing data you need to keep.

### 7.8. Using the Gradle Wrapper

If the project already includes `gradlew`/`gradlew.bat`, prefer the Wrapper over `gradle`:

~~~bash
# macOS / Linux
./gradlew clean copySelectedAssets
./gradlew --quiet run

# Windows PowerShell / cmd
gradlew.bat clean copySelectedAssets
gradlew.bat --quiet run
~~~

If no Wrapper exists yet, you can generate it with `gradle wrapper` when a compatible Gradle is installed. To run with Java 17, the machine/CI must provide a matching Java toolchain; setting `languageVersion.set(JavaLanguageVersion.of(17))` does not guarantee JDK 17 is already installed.

## 8. Filtering a `FileTree` Directly

### 8.1. Selecting Markdown Files in a Directory Tree

~~~kotlin
val docs = fileTree("assets") {
    include("docs/**/*.md")
    exclude("**/draft/**")
}

tasks.register<Copy>("copyDocsOnly") {
    from(docs)
    into(layout.buildDirectory.dir("docs-only"))
    includeEmptyDirs = false
}
~~~

Add this snippet to `build.gradle.kts` from the section 7 project. When running `gradle copyDocsOnly`, only `assets/docs/guide.md` is copied under that selection, with relative path `docs/guide.md` inside `build/docs-only`. `assets/docs/draft/notes.md` is excluded.

`fileTree("assets")` lets a file selector be **reused** if multiple tasks need the same set of Markdown files. It is not a single `file("assets")`; `FileTree` holds multiple files with hierarchical structure. To add another filtering layer without modifying the original tree, use `matching { ... }`.

### 8.2. `matching { }` on an Existing `FileTree`

~~~kotlin
val allAssets = fileTree("assets")

val filteredAssets = allAssets.matching {
    include("**/*.md", "**/*.svg")
    exclude("**/old/**", "**/draft/**")
}

tasks.register<Copy>("copyFilteredTree") {
    from(filteredAssets)
    into(layout.buildDirectory.dir("filtered-tree"))
}
~~~

`matching` creates a filtered `FileTree` view that you can pass to other tasks. It does not delete files in `assets`. If multiple filters are layered across levels, a file must satisfy all constraints actually applied; a later `include` does not "resurrect" a file excluded by an earlier source layer.

### 8.3. How Does `FileCollection` Differ from `FileTree`?

| Type | Key point | When to use |
| --- | --- | --- |
| `FileCollection` | Set of files/directories; does not inherently carry a matching path tree like `FileTree` | Classpaths, multi-file inputs, dependency artifacts |
| `FileTree` | Set of files with tree structure supporting `matching`/`include`/`exclude` | Traversing, copying, filtering source trees |
| `CopySpec` | Specification of sources, destination, filters, and transformations for copying | `Copy`, `Sync`, archive/processing tasks |
| `SourceDirectorySet` | Declares source directories and patterns of a source set | Java sources/resources |
| `PatternFilterable` | Common interface for `include`/`exclude` pattern/spec sets | APIs supporting Ant-style filters |

Turning `fileTree(...).files` into a concrete set of `File` objects too early can lose lazy traversal and make source/output tracking harder. Prefer keeping `FileTree`/`Provider` and wiring them directly into tasks.

## 9. Source Sets and `processResources`: Selecting Java Resources

### 9.1. `SourceDirectorySet` Filters the Source Resource Set

Java plugin example in Kotlin DSL:

~~~kotlin
plugins {
    id("java")
}

sourceSets {
    named("main") {
        resources {
            srcDir("src/main/resources")
            include("**/*.properties", "**/*.json")
            exclude("**/private/**")
        }
    }
}
~~~

This is an **alternative configuration**; do not paste it verbatim into the complete example in section 7 if you still want `docs/manual.md` on the classpath: this snippet selects only `.properties` and `.json` files for resources.

Patterns on `resources` in a source set define **the source set** considered to be resources for that source set; the Java plugin uses that set when processing resources. If a file is excluded at the source set level, adding `include` on `processResources` **will not bring the excluded file back**.

### 9.2. `ProcessResources` Filters When Copying to the Classpath

In a project with the Java plugin applied:

~~~kotlin
import org.gradle.language.jvm.tasks.ProcessResources

tasks.named<ProcessResources>("processResources") {
    include("**/*.properties", "**/*.md")
    exclude("**/private/**", "**/*.bak")
}
~~~

This task is backed by `CopySpec`, so it uses the same `include`/`exclude` rules. It copies eligible resources from `main.resources` to the `processResources` destination (by default under `build/resources/main`).

**Study note:** if you want to omit resources from the runtime classpath, filtering at the resource-processing stage may fit well. If you want to define the valid source set upfront for multiple tasks/plugins, consider filtering at the source set level. Avoid creating conflicting filters at both layers "just to be extra sure".

### 9.3. Packages/Classes Do Not Dictate Resource Patterns

In Java, `demo.Main` uses package `demo` and the Java classpath. Meanwhile, resource `docs/manual.md` lives inside `src/main/resources` and does not require a corresponding Java package. When calling `Main.class.getResource("/docs/manual.md")`, the leading `/` is an absolute path within the classpath; it is **different** from the source-relative pattern `docs/**/*.md` in Gradle.

Likewise, do not apply `include("**/*.properties")` to `src/main/java` expecting the Java compiler to treat it as a resource filter. Different tasks and source sets have distinct responsibilities.

## 10. `PatternFilterable` and Complex Filtering Conditions Using `Spec`

### 10.1. When Globs Are Not Enough

Sometimes a requirement cannot be expressed cleanly with `*`, `?`, and `**`—such as excluding files named `draft.md` regardless of location, or selecting files based on `FileTreeElement` metadata.

Kotlin DSL:

~~~kotlin
import org.gradle.api.file.FileTreeElement

tasks.register<Copy>("copyReadableDocs") {
    from("assets/docs") {
        include("**/*.md")
        exclude { details: FileTreeElement ->
            details.name == "draft.md"
        }
    }
    into(layout.buildDirectory.dir("readable-docs"))
}
~~~

`exclude { ... }` accepts a **predicate**: returning `true` means **exclude** the file. This example does not need to read file contents—only the name. With the `assets/docs` layout in section 7, `draft/notes.md` is **not** excluded by checking `details.name == "draft.md"`; if the intent is to omit the entire `draft` directory, use `exclude("**/draft/**")` rather than a filename predicate.

Groovy DSL equivalent:

~~~groovy
import org.gradle.api.file.FileTreeElement

tasks.register('copyReadableDocs', Copy) {
    from('assets/docs') {
        include '**/*.md'
        exclude { FileTreeElement details ->
            details.name == 'draft.md'
        }
    }
    into layout.buildDirectory.dir('readable-docs')
}
~~~

### 10.2. An `include` Predicate Has an OR Relationship with `include` Patterns

Example:

~~~kotlin
tasks.register<Copy>("chooseByRule") {
    from("assets") {
        include("**/*.md")
        include { details: FileTreeElement ->
            details.name == "logo.svg"
        }
        exclude("**/draft/**")
    }
    into(layout.buildDirectory.dir("rule-selection"))
}
~~~

Mechanism: a file matching **either `include`** becomes a candidate; if it is inside `draft`, it is still excluded. Do not interpret `include { ... }` as an "additional AND filter" on top of `include("**/*.md")`; includes at the same level essentially form a union.

If you need two conditions **simultaneously** (such as `.md` and name not starting with `draft`), use **a single `include` Spec** checking both, or combine `include` for the extension with `exclude` for unwanted cases.

### 10.3. Performance and Caching Considerations

A predicate that reads the **entire contents of every file** (e.g. `readText()`) during traversal can be slow and cause heavy I/O during builds. For simple conditions, string patterns are usually clearer and faster.

When a task truly needs to transform file **contents**, consider `CopySpec`'s `filter(...)`/`expand(...)` or a custom task with explicit inputs/outputs. Do not write a `File.walkTopDown()` loop at the top level of the build script to copy and then "clean up" files; that pulls the work outside Gradle's task tracking mechanism.

## 11. `Copy` and `Sync`: Why Do Old Files Sometimes Remain in the Destination?

### 11.1. `Copy` Does Not Synchronize the Destination

Suppose run 1 copies `config/a.json` and `config/b.json`. On run 2, you change `include` to select only `a.json`. A `Copy` task does not necessarily delete every file in the destination directory that is no longer in the source/selection. Thus `b.json` may still remain from the previous run.

That **does not prove** your selection pattern is wrong. To check results from a clean state, use a dedicated destination directory under `layout.buildDirectory`, or run `clean` before verifying.

### 11.2. `Sync` Synchronizes the Destination to Match Selected Sources

~~~kotlin
tasks.register<Sync>("syncSelectedDocs") {
    from("assets/docs") {
        include("**/*.md")
        exclude("**/draft/**")
    }
    into(layout.buildDirectory.dir("synced-docs"))
    includeEmptyDirs = false
}
~~~

In principle, `Sync` copies the selected source files **and removes extra contents at the destination** to synchronize it, subject to preserve settings and task behavior. This can **delete files** inside the destination directory if they are no longer part of the source set. That is why you must use a **dedicated destination directory managed by the build** and never point `Sync` at a source directory or a folder containing important data.

If the source set is empty, destination handling also depends on task/version rules such as `skipWhenSourceIsEmpty`. Do not automatically assume "Sync with empty sources always wipes the destination" across every configuration. When the goal is simply **selecting files to copy** without syncing or deleting stale files, `Copy` is simpler and safer.

### 11.3. `includeEmptyDirs` and `duplicatesStrategy`

- `includeEmptyDirs = false` prevents empty directories from being included in the copy output where applicable. It is **not** an operation that deletes source files or source directories.
- If multiple `from(...)` sources contain files mapping to the same destination path, that is a **duplicate destination**. Patterns do not automatically pick "the newest file". Configure an appropriate `duplicatesStrategy` (`INCLUDE`, `EXCLUDE`, `FAIL`, etc.), or reorganize sources/`into` so paths do not collide. Consider `DuplicatesStrategy.FAIL` when duplicate files represent a logic bug worth catching early.
- `CopySpec.rename(...)` renames files at the destination; it does not change source `include`/`exclude` filters. If you want to filter based on renamed names, understand the step ordering and pick an appropriate approach; by default, match against **source names/relative paths**.

## 12. When Packaging into ZIP or JAR

### 12.1. Filtering Contents of a Custom Archive

~~~kotlin
tasks.register<Zip>("zipGuides") {
    from("assets") {
        include("docs/**/*.md", "images/**/*.svg")
        exclude("**/draft/**", "**/old/**")
    }
    archiveFileName.set("guides.zip")
    destinationDirectory.set(layout.buildDirectory.dir("archives"))
}
~~~

The `Zip` task also accepts `CopySpec`, so selection patterns work similarly. The experiment above is expected to archive `docs/guide.md` and `images/logo.svg` (without `draft`/`old` contents) into `build/archives/guides.zip`.

Do not treat this snippet as a runnable Java JAR: `Zip` merely creates a ZIP of the selected files. If using the Java plugin's `Jar`, note that filtering at the archive level can drop essential classes or resources; apply filters at the right scope and inspect archive contents using an archive listing tool.

### 12.2. `zipTree` to Select a Subset of Files Inside an Archive

~~~kotlin
tasks.register<Copy>("extractDocs") {
    from(zipTree("incoming/docs-bundle.zip")) {
        include("docs/**/*.md")
        exclude("**/draft/**")
    }
    into(layout.buildDirectory.dir("extracted-docs"))
}
~~~

This is an **illustrative snippet** that runs only when a valid `incoming/docs-bundle.zip` file exists. `zipTree(...)` exposes ZIP contents as a file tree so patterns can be applied; it does not download files over the network. Ensure the archive comes from a trusted source and that the destination path is safely managed.

When unpacking with custom path layouts, Gradle can use `eachFile { ... }` or `rename(...)` to transform destination paths; that is a **separate step** from file selection. Do not use `include` expecting it to automatically "strip parent directories" during copying: to change the destination layout, use `CopySpec`/`into`/`eachFile`.

## 13. Avoiding Confusion with Other Filtering Mechanisms

| Mechanism | What is it selecting? | Example |
| --- | --- | --- |
| `CopySpec.include/exclude` | Files/relative paths to copy/process/package | `include("**/*.md")` |
| `FileTree.matching` | Set of files in a file tree | `fileTree("src").matching { exclude("**/*.tmp") }` |
| `SourceDirectorySet.include/exclude` | Source files belonging to a source set | `sourceSets.main.resources` |
| `filter(...)` or `expand(...)` | **Content inside copied files** | Substituting values in template text |
| `dependencies { ... }` and dependency exclusions | **Module/artifact dependencies** in the dependency graph, not file paths | `exclude(group = "...", module = "...")` |
| `.gitignore` | Files Git should ignore when tracking changes | `build/`, `*.log` |
| Task's `onlyIf { ... }` | **Whether the whole task runs** | Conditionally skipping a task |
| Gradle `--exclude-task` | **Tasks** excluded from the execution graph | `gradle build -x test` |

A file ignored by `.gitignore` **can still** be copied by Gradle if it exists and matches the filter. Conversely, a Git-tracked file can still be excluded by Gradle from a package. They solve different problems.

Do not use `-x test` trying to exclude `Test.java`. `-x` excludes a **task**, not a filename. To change which files belong to a task, use the filter on the corresponding source set or task.

## 14. Common Mistakes and How to Fix Them

### Mistake 1. `*.txt` Does Not Pick Up Files in Subdirectories

~~~kotlin
include("*.txt")
~~~

With source `assets`, this pattern is non-recursive. If you want both `assets/a.txt` and `assets/docs/a.txt`, use:

~~~kotlin
include("**/*.txt")
~~~

### Mistake 2. Including the Directory Name Already Specified in `from`

~~~kotlin
from("assets") {
    include("assets/docs/**/*.md")
}
~~~

If the real file is `assets/docs/guide.md`, the relative path to match is `docs/guide.md`. Fix to:

~~~kotlin
from("assets") {
    include("docs/**/*.md")
}
~~~

### Mistake 3. Thinking `include` Can "Override" an `exclude`

~~~kotlin
include("**/*.json")
exclude("**/private/**")
include("private/config.json")
~~~

`private/config.json` is still excluded because `exclude` wins; changing the order does not alter that. If you truly need an exception for one file, redesign the filter or split into child specs with clearly scoped rules; do not expect a trailing `include` to revive an excluded file.

### Mistake 4. Using Regex Instead of an Ant Glob

~~~kotlin
include(".*\\.json$")
~~~

This is a familiar regex, but `include(String)` does not interpret it as regex. Fix to `include("**/*.json")` or use an appropriate predicate.

### Mistake 5. Confusing `?` with an Arbitrary String

`data?.csv` matches exactly **one character** at the question mark's position. It does not match `data.csv` (zero characters) or `data12.csv` (two characters). For any suffix, use `data*.csv`.

### Mistake 6. Overlooking Case Sensitivity

`readme.MD` and `readme.md` may not yield the same match with `include("**/*.md")` due to case sensitivity. Check actual filenames; on `Copy` tasks you can set `isCaseSensitive = false` when explicitly required.

### Mistake 7. Filtering at the Wrong Layer

Filtering `sourceSets.main.resources` can remove resources from `processResources`'s inputs. Adding `include` on `processResources` will not recreate files excluded earlier. Before editing, check whether the filter is on the source set, `Copy`/`ProcessResources`, or `Jar`.

### Mistake 8. Seeing Old Files in the Destination and Drawing the Wrong Conclusion

`Copy` does not sync or delete leftover files at the destination. Try `gradle clean <task>` when the destination is in the build directory, or use a fresh separate destination. Only consider `Sync` if you understand its deletion impact.

### Mistake 9. Failing to Check for Duplicate Destinations

Two sources may both contain `config/app.properties`. If copied to the same destination, a clear policy is required; `include` alone does not resolve conflicts. Check task errors and configure `duplicatesStrategy` or adjust the destination layout.

### Mistake 10. Misidentifying the Output Path

~~~kotlin
from("assets/docs")
into(layout.buildDirectory.dir("output"))
~~~

`guide.md` will be placed directly at `build/output/guide.md`, without a `docs` directory in between. Change to `from("assets") { include("docs/**") }` when you need to keep the `docs` prefix.

### Mistake 11. Files Copied Successfully, Yet Missing from the Runtime Classpath

The lab's `copySelectedAssets` task copies to `build/selected-assets`, which does not automatically add that directory to the Java runtime classpath. If your application needs to load resources as classpath resources, configure source sets, `processResources`, or application distribution appropriately. A file existing under `build/` does not mean `Class.getResource(...)` will find it.

### Mistake 12. Relying on `exclude` as the Sole Security Control

`exclude("**/secrets/**")` helps prevent certain files from being copied, but **does not** guarantee secrets won't be packaged or logged by another build step or plugin. Secrets should stay outside packaged source directories and be supplied via environment/CI or proper credential mechanisms. Inspect final artifacts before publishing.

## 15. How to Verify Results Systematically

For file selection requirements, verify at two levels: **the selected source set** and **the actual artifact/output**.

1. Write down the **source root**: e.g. `assets` or `src/main/resources`.
2. List a few representative **relative paths**: `config/app.json`, `docs/draft/notes.md`.
3. Apply OR logic across includes, then eliminate matches using OR logic across excludes.
4. Run the task targeting a dedicated destination under `build` so stale files don't mislead you.
5. Use `find`, PowerShell `Get-ChildItem`, or a file browser to inspect **actual files**; do not treat Gradle's task log as a list of copied files.
6. For Java resources, check `build/resources/main` and run a program using `getResource`.
7. For ZIP/JAR, inspect **inside the archive**, not merely whether the archive file exists.
8. When changing filters, re-run from a clean state if exact comparison is needed, but never run cleanup commands on non-build directories.

Common commands:

~~~bash
gradle --console=plain tasks --all
gradle --console=plain copySelectedAssets
gradle --console=plain processResources
gradle --quiet run
gradle --console=plain clean copySelectedAssets processResources
~~~

When the Gradle Wrapper is stored in the project, replace `gradle` with `./gradlew` or `gradlew.bat`. `--dry-run` shows scheduled tasks but **does not execute actions**, so it cannot verify which files were copied. `--info` shows task statuses and extra details, but does not replace inspecting the destination directory.

To avoid nondeterministic output, do not assert against `FileTree` traversal order without sorting first. Accurate paths and states matter more than log order.

## 16. Exercises and Answers

### Exercise 1. Distinguishing `*` and `**`

Given files:

~~~text
data/a.csv
data/archive/b.csv
data/archive/old/c.csv
~~~

The source is `from("data")`. How do `include("*.csv")` and `include("**/*.csv")` differ?

**Answer:** `*.csv` selects `a.csv` at the source root level; `**/*.csv` selects `a.csv`, `archive/b.csv`, and `archive/old/c.csv`.

### Exercise 2. Does `exclude` Beat `include`?

~~~kotlin
include("**/*.json")
exclude("**/private/**")
~~~

Is `private/config.json` selected?

**Answer:** No. The file matches `**/*.json` but also matches the exclude, so it is dropped.

### Exercise 3. Are Two `include` Calls an AND Condition?

~~~kotlin
include("**/*.md")
include("**/*.txt")
~~~

Must a file have both extensions to be selected?

**Answer:** No. Added includes have OR semantics. A file matching either one is a candidate (subject to excludes afterward).

### Exercise 4. Spot the Pattern Root Error

Source `from("assets")`, file `assets/docs/guide.md`. Is `include("assets/docs/*.md")` right?

**Answer:** No. The relative path under source `assets` is `docs/guide.md`, so use `include("docs/*.md")`, or `include("docs/**/*.md")` if subdirectories exist.

### Exercise 5. Select All YAML Except `local`

Write a Kotlin DSL `Copy` task that takes all `.yaml` files from `configs`, excludes any `local` directory at any depth, and copies to `build/yaml`.

**Answer:**

~~~kotlin
tasks.register<Copy>("copyYaml") {
    from("configs") {
        include("**/*.yaml")
        exclude("**/local/**")
    }
    into(layout.buildDirectory.dir("yaml"))
    includeEmptyDirs = false
}
~~~

### Exercise 6. Why Is an Excluded File Still Present?

You update the pattern to omit `b.json`, yet `build/output/b.json` still exists after `Copy`. What should you check first?

**Answer:** It may be a stale file in the destination directory; `Copy` does not have sync semantics to delete leftover files. Run against a clean destination, or use `Sync` with a dedicated directory if synchronization is needed (and you understand the deletion risk).

### Exercise 7. Impact on Java Resources

`processResources` has:

~~~kotlin
include("**/*.properties")
exclude("env/prod.properties")
~~~

Given `src/main/resources/env/prod.properties` and `env/dev.properties`, which file remains in the output?

**Answer:** `env/dev.properties` is selected; `env/prod.properties` is excluded despite matching include. Both files **still exist in the source directory**.

### Exercise 8. Complex Condition

You want to select only Markdown files while excluding any file whose name starts with `draft-` in any directory. Write the patterns.

**Answer:**

~~~kotlin
include("**/*.md")
exclude("**/draft-*.md")
~~~

For example, `docs/guide.md` is kept while `docs/draft-v2.md` is excluded. If you also want to exclude any directory named `draft`, add `exclude("**/draft/**")`.

### Exercise 9. Keeping the Parent Directory in Output

With `from("input/docs")` and destination `build/output`, you want the output to be `build/output/docs/guide.md` instead of `build/output/guide.md`. What should you do?

**Answer:** Change the source to `from("input") { include("docs/**") }` or configure `into("docs")` in an appropriate child `CopySpec`. A directory name inside `from` is not automatically preserved at the destination.

### Exercise 10. Content Filtering vs. File Filtering

To replace `@version@` inside `app.properties` with the project version, is `include("**/*.properties")` alone enough?

**Answer:** No. `include` only decides whether the file is selected, not how content is transformed. You need `expand(...)`, `filter(...)`, or an appropriate resource processing mechanism, while also declaring changing inputs such as project version so Gradle tracks them properly.

## 17. Summary

- **`include` and `exclude` are relative-path file filters**, not commands that edit or delete source files.
- **No include → all eligible files by default; multiple includes → OR; multiple excludes → OR; exclude wins on conflict.**
- **`*` and `?` apply within a single path segment; `**` matches multiple levels**; `**/*.ext` is suitable for recursive file selection.
- **Patterns are evaluated from the appropriate root** of `from(...)` or `fileTree(...)`. Avoid repeating the source prefix.
- **Task-level `CopySpec` affects multiple sources; a child `CopySpec` inside `from { }` affects only that source branch.**
- **`FileTree`, `Copy`, `Sync`, `ProcessResources`, source sets, and archive tasks** can all use patterns, but they act at different layers.
- **`Copy` does not guarantee stale files are removed; `Sync` can delete destination data**, so use `Sync` only on dedicated build-managed directories.
- With Java 17, resources must be retained in `processResources`/runtime classpath for `Class.getResource(...)` to load them as classpath resources.
- Before distributing artifacts, **inspect actual output contents**, especially for environment-specific configs and sensitive data.

## Official References

- [Gradle User Manual — Working With Files](https://docs.gradle.org/current/userguide/working_with_files.html) — `Copy`, `FileTree`, `Sync`, and file filtering.
- [Gradle PatternFilterable API](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/util/PatternFilterable.html) — pattern semantics, include/exclude, and predicates.
- [Gradle FileTree API](https://docs.gradle.org/current/javadoc/org/gradle/api/file/FileTree.html) — `matching` and file trees.
- [Gradle Copy DSL](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.Copy.html) — `CopySpec`, case sensitivity, empty directories, and duplicates.
- [Gradle ProcessResources DSL](https://docs.gradle.org/current/dsl/org.gradle.language.jvm.tasks.ProcessResources.html) — resource filtering and copy actions.