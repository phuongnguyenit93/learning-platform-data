# PatternSet and Sharing File-Selection Patterns

In Apache Ant, many tasks need to select a group of files to compile, package, copy, or process. `FileSet` describes a set of files under a base directory; `include` and `exclude` patterns determine which paths are kept. When multiple build steps need the same file-selection rules, repeating the patterns in every place is both verbose and prone to drift.

`PatternSet` is an Ant data type used to group inclusion and exclusion patterns into a reusable configuration. You can declare a `PatternSet` with an `id`, then reference it with `refid` from multiple `FileSet`s. As a result, file-selection rules are defined once yet can be applied to multiple directories or multiple build steps.

## 1. What roles do PatternSet and FileSet have?

These two data types have related but distinct responsibilities:

| Data type | Responsibility |
|---|---|
| `FileSet` | Specifies the base directory to scan and the set of files selected within that directory |
| `PatternSet` | Specifies the path patterns to be included or excluded |

A `PatternSet` does not select files on disk by itself because it contains no base directory. It only holds pathname rules. When a `PatternSet` is placed inside a `FileSet`, Ant applies those rules to paths relative to the `FileSet`'s `dir` directory.

For example, a `FileSet` with base directory `src` and a pattern `**/*.java` selects Java files in `src` and its subdirectories. That same pattern can be used with another `FileSet` whose base directory is `module-a/src`; the result is evaluated relative to the new base directory.

## 2. Declaring include and exclude directly

`PatternSet` supports two groups of patterns:

- `include`: specifies paths that may be selected.
- `exclude`: specifies paths that must be excluded from the result, even if they match an include pattern.

Example of selecting Java source code while skipping auto-generated code:

```xml
<fileset dir="src">
    <patternset>
        <include name="**/*.java" />
        <exclude name="**/generated/**" />
    </patternset>
</fileset>
```

Ant scans files under `src`, selects those whose paths match `**/*.java`, and then excludes files located inside a `generated` directory branch at any level.

You can write `include` and `exclude` elements directly inside `fileset`, because `FileSet` supports these patterns:

```xml
<fileset dir="src">
    <include name="**/*.java" />
    <exclude name="**/generated/**" />
</fileset>
```

When rules are used only once, writing them directly can be clear enough. When the same group of patterns needs to be reused, extract them into a `PatternSet` with an `id`.

## 3. Ant path pattern syntax

Ant patterns are *path patterns*, not regular expressions. Commonly used wildcards are:

| Symbol | Meaning | Example |
|---|---|---|
| `*` | Matches zero or more characters within a single path segment, without crossing directory separators | `*.xml` |
| `?` | Matches exactly one character within a single path segment | `Test?.java` |
| `**` | Matches across multiple directory levels | `**/*.java` |

Concrete example:

```xml
<patternset>
    <!-- XML files directly in the FileSet's base directory -->
    <include name="*.xml" />

    <!-- Java files in the base directory or any subdirectory level -->
    <include name="**/*.java" />

    <!-- Files whose names start with Test and end with .java -->
    <include name="**/Test*.java" />

    <!-- Exclude temporary files at all levels -->
    <exclude name="**/*.tmp" />
</patternset>
```

Distinguishing `*` from `**` is particularly important. `*.java` only matches filenames in the `FileSet`'s base directory; it does not descend into subdirectories. `**/*.java` can match Java files at multiple levels, including files directly in the base directory.

Patterns are usually written with `/` to represent directory levels. Ant handles patterns according to its path rules, so this style works well for buildfiles running across multiple operating systems.

For example, if `FileSet` has `dir="project"`, the pattern `src/**/*.java` is matched against relative paths such as `src/App.java` or `src/main/java/App.java`. The pattern `**/test/**` can be used to exclude files located under a `test` directory at any location.

## 4. Rules for combining include and exclude

The file-selection process can be understood in two steps:

1. Determine the candidate set using the include patterns.
2. Remove any files matching one of the exclude patterns.

If no include pattern is declared, Ant defaults to treating all files within the `FileSet` scope as candidates, then applies the exclude patterns and Ant's default excludes.

Example:

```xml
<fileset dir="web">
    <patternset>
        <include name="**/*.html" />
        <include name="**/*.css" />
        <include name="**/*.js" />

        <exclude name="**/node_modules/**" />
        <exclude name="**/*.min.js" />
        <exclude name="**/draft/**" />
    </patternset>
</fileset>
```

The resulting set contains only the selected HTML, CSS, and JavaScript files, excluding files in `node_modules`, minified JavaScript files, and files under the `draft` directory.

Include patterns are combined inclusively so a file matches if it matches any pattern in the group. Exclude has a removal effect: if a file matches an exclude pattern, it is no longer in the result, even if it previously matched an include.

## 5. Sharing PatternSet with id and refid

When multiple `FileSet`s need the same rules, declare the `PatternSet` once at the project level and assign it an `id`:

```xml
<project name="shared-patterns" default="package">

    <patternset id="java.sources">
        <include name="**/*.java" />
        <exclude name="**/generated/**" />
        <exclude name="**/test/**" />
    </patternset>

    <target name="package">
        <zip destfile="build/module-a-sources.zip">
            <fileset dir="module-a/src">
                <patternset refid="java.sources" />
            </fileset>
        </zip>

        <zip destfile="build/module-b-sources.zip">
            <fileset dir="module-b/src">
                <patternset refid="java.sources" />
            </fileset>
        </zip>
    </target>

</project>
```

In this example:

- `<patternset id="java.sources">` creates a `PatternSet` with the reference name `java.sources`.
- Two `<patternset refid="java.sources" />` elements reuse the same configuration.
- `module-a/src` and `module-b/src` are two different base directories.
- The `**/*.java` pattern is evaluated relative to each `FileSet`'s base directory.
- The `generated` and `test` directories are excluded from both ZIP archives.

`id` identifies a data object in the Ant project; `refid` tells Ant to use that identified object. When referencing via `refid`, do not declare additional patterns inside the same referencing element. If you need a different rule, create a separate `PatternSet` or configure the additions on the appropriate `FileSet`.

This sharing allows editing rules in one place. For instance, if the team decides to also exclude a `generated-sources` directory, you only need to add one exclude pattern to `java.sources`; every `FileSet` referencing that configuration receives the shared rule.

## 6. Putting patterns into external configuration files

When the pattern list is long or managed separately by the development team, patterns can be placed in text files and loaded using `includesfile` and `excludesfile`.

Example structure:

```text
project/
├── build.xml
├── config/
│   ├── source-includes.txt
│   └── source-excludes.txt
└── src/
    ├── main/
    └── generated/
```

Contents of `config/source-includes.txt`:

```text
**/*.java
**/*.properties
**/*.xml
```

Contents of `config/source-excludes.txt`:

```text
**/generated/**
**/test/**
**/*.bak
```

The buildfile references the pattern files:

```xml
<patternset id="project.sources">
    <includesfile name="config/source-includes.txt" />
    <excludesfile name="config/source-excludes.txt" />
</patternset>

<target name="archive-sources">
    <zip destfile="build/sources.zip">
        <fileset dir="src">
            <patternset refid="project.sources" />
        </fileset>
    </zip>
</target>
```

Each line in the include or exclude file is a path pattern. This approach is suitable when the pattern list is updated frequently or needs to be read and edited without modifying the buildfile structure.

Pattern files are build inputs. Ensure the paths to those files match the buildfile location and project directory conventions; if Ant cannot find a pattern file, the `PatternSet` configuration cannot be loaded as intended.

## 7. Using PatternSet with FileSet options

Some file-selection behaviors belong to `FileSet`, not `PatternSet` itself.

### Case sensitivity

By default, `FileSet` path matching is case-sensitive. You can set `casesensitive="false"` on `FileSet` if the project needs case-insensitive matching:

```xml
<fileset dir="assets" casesensitive="false">
    <patternset>
        <include name="**/*.png" />
    </patternset>
</fileset>
```

With this option, extension names such as `.png` and `.PNG` can be matched using case-insensitive rules. Choose the matching mode that fits the project's naming conventions and build environment.

### Default excludes

Ant has a set of default exclude patterns to skip common auxiliary files and directories, such as version control metadata or temporary files. `FileSet` enables default excludes by default.

If you genuinely need to include files from that default group in the result, you can disable this mechanism on `FileSet`:

```xml
<fileset dir="repository" defaultexcludes="no">
    <patternset>
        <include name="**/*" />
    </patternset>
</fileset>
```

Disable default excludes only when the packaging or processing goal requires those files. In most cases, keeping the default avoids pulling unnecessary metadata and auxiliary files into artifacts.

## 8. PatternSet does not replace other filters

`PatternSet` focuses on path names and structure. It fits when file-selection rules take the form of "all Java files", "all XML files in config", or "all files except auto-generated directories".

If you need to select by other characteristics such as file size, modification time, or file attributes, consider Ant selectors inside `FileSet`. PatternSet and selectors address two different types of criteria; they can be combined within the same `FileSet` when supported by the task.

For example, `PatternSet` can narrow candidates to log files, while a selector can filter further by size condition. Do not try to express a size condition with a wildcard string, because wildcards only describe path names.

## 9. Common errors when using PatternSet

| Symptom | Common cause | Resolution |
|---|---|---|
| Pattern `*.java` does not select files in subdirectories | `*` does not cross directory separators | Use `**/*.java` if scanning multiple levels is needed |
| File matched include but does not appear | File also matched an exclude pattern or default excludes | Check all exclude patterns and the status of default excludes |
| Same PatternSet gives different results between two FileSets | The two FileSets have different base directories, so relative paths differ | Evaluate patterns relative to each FileSet's `dir` |
| `refid` is not resolved | No PatternSet with the corresponding `id` or misspelled reference name | Compare `id` and `refid` values exactly, and ensure the configuration is declared in the project |
| Ant cannot read patterns from external file | Wrong `includesfile` or `excludesfile` path, or file does not exist | Check the file location, filename, and path used in the buildfile |
| `.JAVA` files are not selected | FileSet is matching case-sensitively | Review filename conventions or set `casesensitive="false"` when appropriate |
| FileSet picks up version control auxiliary files | Default excludes was disabled | Remove `defaultexcludes="no"` unless specifically required |
| Rules are duplicated across targets and gradually diverge | Patterns were copied instead of shared | Move common patterns into a PatternSet with `id` and reference it with `refid` |

When file-selection results are unexpected, inspect in order: the `dir` directory, actual relative paths, include patterns, exclude patterns, default excludes, and the case-sensitivity option. This sequence helps pinpoint the exact configuration layer causing the result.

## 10. Workflow for organizing file-selection patterns in a buildfile

When a project has multiple targets that all process source code or resources, you can organize patterns in the following steps:

1. Identify the groups of files to process, such as source code, runtime resources, documentation, or configuration files.
2. Write include patterns narrow enough to describe the exact file group.
3. Add excludes for auto-generated code, test data, or unreleased files.
4. If targets or modules share the same rules, declare a project-level `PatternSet` with a meaningful `id`.
5. Reference it by `refid` in each `FileSet`, so each location only needs to specify its own base directory.
6. Move pattern lists to `includesfile` or `excludesfile` only when managing them outside the buildfile provides clear benefits.
7. Run targets against a representative directory structure and inspect the output contents, such as the file list inside a ZIP.

`PatternSet` separates file-selection rules from the file location. `FileSet` is responsible for specifying the base directory, while `PatternSet` describes which paths are kept. Combining `id` and `refid` lets a rule be shared consistently across modules and targets without duplicating include/exclude patterns.
