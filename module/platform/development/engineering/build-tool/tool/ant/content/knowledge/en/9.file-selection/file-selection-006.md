# Reusing a PatternSet Across Multiple Apache Ant FileSets

When a buildfile needs to select files using multiple include and exclude rules, repeating the same list of patterns in every FileSet makes the configuration verbose and hard to maintain. Apache Ant provides the `PatternSet` data type to group file selection rules into a named collection that can be referenced repeatedly.

A PatternSet describes **which relative paths are selected or excluded**. A FileSet describes **which root directory is scanned** and which file selection rules it uses. When multiple FileSets share a PatternSet, you can apply the same file selection policy across multiple source or resource directories without duplicating patterns.

## 1. Distinguishing PatternSet and FileSet

The two components are commonly used together but have distinct responsibilities:

| Component | Role | Example |
|---|---|---|
| PatternSet | Stores a collection of include and exclude patterns | Select Java files, exclude test files and auto-generated source code |
| FileSet | Selects files within a specific base directory | Scan src/main/java or src/legacy/java |
| Task consuming FileSet | Performs work with the selected files | copy, delete, zip, or jar |

For instance, one FileSet may scan `src/main/resources` and take only XML files. A PatternSet can store that **take only XML files** rule so another FileSet can apply it to a second resource directory.

A PatternSet does not scan directories on its own, nor does it copy or package files. It only holds rules. Only a FileSet binds rules to a `basedir` to determine an actual set of files.

## 2. Declaring a PatternSet with an id

You can declare a PatternSet at the project level, outside any targets. Use the `id` attribute to name the rule group:

~~~xml
<project name="inventory" default="package" basedir=".">
    <patternset id="production.java">
        <include name="**/*.java" />
        <exclude name="**/*Test.java" />
        <exclude name="**/generated/**" />
    </patternset>

    <!-- targets are declared below -->
</project>
~~~

In this example:

- `include name="**/*.java"` selects files with the `.java` extension at all directory levels.
- `exclude name="**/*Test.java"` excludes files whose names end with `Test.java`.
- `exclude name="**/generated/**"` excludes files located beneath a `generated` directory.

The PatternSet has the id `production.java` so FileSets within the same project can reference it via `refid`.

A PatternSet can contain multiple `include` and `exclude` elements. Include patterns are combined with OR logic: a file matching at least one include pattern is eligible for selection. Then, if a file matches any exclude pattern, it is removed from the result set.

If a PatternSet has no include patterns, every file is treated as matching the include side by default; exclude patterns can still filter files out. Therefore, a PatternSet with only excludes usually means taking all files except those matching the exclusion patterns.

## 3. Referencing a PatternSet via refid in Multiple FileSets

After declaring a PatternSet with an `id`, place a `patternset` element with the `refid` attribute inside each FileSet:

~~~xml
<project name="inventory" default="copy-sources" basedir=".">
    <patternset id="production.java">
        <include name="**/*.java" />
        <exclude name="**/*Test.java" />
        <exclude name="**/generated/**" />
    </patternset>

    <target name="copy-sources">
        <copy todir="build/sources">
            <fileset dir="src/main/java">
                <patternset refid="production.java" />
            </fileset>

            <fileset dir="src/legacy/java">
                <patternset refid="production.java" />
            </fileset>
        </copy>
    </target>
</project>
~~~

The `copy` task receives two FileSets:

1. The first FileSet scans `src/main/java`.
2. The second FileSet scans `src/legacy/java`.
3. Both reference the `production.java` PatternSet.
4. Each FileSet applies the includes and excludes against relative paths of its own root directory.

As a result, regular Java files are selected from both directory trees, while test files and source code under `generated` are excluded under the same policy.

To see the exact scope, suppose we have this structure:

~~~text
project/
├── build.xml
├── src/
│   ├── main/
│   │   └── java/
│   │       ├── com/example/App.java
│   │       ├── com/example/AppTest.java
│   │       └── generated/com/example/Mapper.java
│   └── legacy/
│       └── java/
│           ├── com/example/LegacyAdapter.java
│           └── com/example/LegacyTest.java
└── build/
~~~

When `production.java` is applied:

- `App.java` is selected.
- `AppTest.java` is excluded by the `**/*Test.java` pattern.
- `Mapper.java` is excluded by the `**/generated/**` pattern.
- `LegacyAdapter.java` is selected.
- `LegacyTest.java` is excluded by the test pattern.

The PatternSet does not contain absolute paths for `src/main/java` or `src/legacy/java`. Patterns are applied relative to each FileSet's `basedir`. That is why the same PatternSet can be reused across multiple different directories.

## 4. Understanding Ant Path Pattern Syntax

PatternSet uses Ant's path pattern rules. The key wildcards are:

| Pattern | Meaning |
|---|---|
| * | Matches zero or more characters within a path component without crossing directory separators |
| ? | Matches exactly one character within a path component |
| ** | Matches zero or more directory levels |
| **/*.java | Matches Java files in the root directory or in subdirectories |
| config/*.xml | Matches XML files directly inside the `config` directory |
| **/test/** | Matches files inside a `test` directory at any level |

Example:

~~~xml
<patternset id="resources">
    <include name="**/*.xml" />
    <include name="**/*.properties" />
    <exclude name="**/local/**" />
    <exclude name="**/*.example.properties" />
</patternset>
~~~

The `resources` PatternSet selects XML and Properties files at all levels, then excludes files inside `local` directories and template files ending with `.example.properties`.

In Ant patterns, use forward slashes `/` as path separators, even when the build runs on Windows. Ant processes patterns according to its own path structure and translates them appropriately for the operating system.

A few things to keep in mind:

- **Patterns are evaluated relative to the FileSet's root directory.** If a FileSet has `dir="src/main/resources"`, the pattern `config/*.xml` searches in `src/main/resources/config`.
- **A single `*` does not span multiple directories.** The pattern `*.java` only selects Java files directly in the root directory, not files in subpackages.
- **Double `**` spans multiple levels.** The pattern `**/*.java` covers subdirectories.
- **Include patterns can be repeated.** Multiple includes form the set of allowed choices.
- **Excludes are applied after includes.** A file matching an exclude is removed even if it matched an include.
- **Case sensitivity depends on the FileSet configuration.** FileSets use case-sensitive mode by default; this can be adjusted with the `casesensitive` attribute when truly needed.

## 5. Using a Shared PatternSet Across Different Tasks

A major benefit of PatternSet is that selection rules are not tied to a single specific task. Many tasks accept FileSets, so the same PatternSet can be used when copying, creating JARs, ZIPs, or deleting files.

### 5.1. Copying Resources

~~~xml
<patternset id="runtime.resources">
    <include name="**/*.xml" />
    <include name="**/*.properties" />
    <exclude name="**/local/**" />
    <exclude name="**/*-example.properties" />
</patternset>

<target name="copy-resources">
    <copy todir="build/resources">
        <fileset dir="src/main/resources">
            <patternset refid="runtime.resources" />
        </fileset>
        <fileset dir="src/shared/resources">
            <patternset refid="runtime.resources" />
        </fileset>
    </copy>
</target>
~~~

Two resource directories are filtered by the same rules. If another group of files needs to be excluded later, you only update the `runtime.resources` PatternSet; the referencing FileSets pick up the updated rules.

### 5.2. Packaging a JAR

~~~xml
<patternset id="jar.contents">
    <include name="**/*.class" />
    <include name="**/*.xml" />
    <exclude name="**/*Test.class" />
    <exclude name="**/debug/**" />
</patternset>

<target name="package">
    <jar destfile="dist/inventory.jar">
        <fileset dir="build/classes">
            <patternset refid="jar.contents" />
        </fileset>
    </jar>
</target>
~~~

In this example, the FileSet scans `build/classes` and only includes files matching `jar.contents` in the JAR. The PatternSet manages the selection policy; the `jar` task performs the packaging.

### 5.3. Creating a Distribution ZIP

~~~xml
<patternset id="distribution.files">
    <include name="**/*.jar" />
    <include name="**/*.xml" />
    <include name="README.txt" />
    <exclude name="**/*-sources.jar" />
</patternset>

<target name="distribution">
    <zip destfile="dist/inventory-distribution.zip">
        <fileset dir="build/distribution">
            <patternset refid="distribution.files" />
        </fileset>
    </zip>
</target>
~~~

When the file selection policy changes, edit the `distribution.files` PatternSet instead of finding and updating duplicate patterns in every task.

### 5.4. Deleting a Selected Group of Files

A PatternSet can also limit the scope of a FileSet used by the `delete` task:

~~~xml
<patternset id="temporary.files">
    <include name="**/*.tmp" />
    <include name="**/*.bak" />
</patternset>

<target name="clean-temporary">
    <delete>
        <fileset dir="build">
            <patternset refid="temporary.files" />
        </fileset>
    </delete>
</target>
~~~

The `clean-temporary` target only deletes files matching the patterns inside `build`. When using `delete`, pay close attention to `basedir` and excludes to avoid accidentally selecting data that needs to be kept.

## 6. Combining Multiple PatternSets

You can build a shared base PatternSet and create specialized PatternSets by referencing the base PatternSet and adding specific rules.

For example, an all-Java file group and a production source group:

~~~xml
<patternset id="all.java">
    <include name="**/*.java" />
</patternset>

<patternset id="production.java">
    <patternset refid="all.java" />
    <exclude name="**/*Test.java" />
    <exclude name="**/generated/**" />
</patternset>
~~~

The `production.java` PatternSet inherits the patterns from `all.java` by nesting a reference, then adds exclude patterns. This splits rules into a shared part and a specialized part.

You can also create a filter for test source code:

~~~xml
<patternset id="test.java">
    <patternset refid="all.java" />
    <include name="**/*Test.java" />
</patternset>
~~~

When applying them, each FileSet references the corresponding PatternSet:

~~~xml
<copy todir="build/main-sources">
    <fileset dir="src">
        <patternset refid="production.java" />
    </fileset>
</copy>

<copy todir="build/test-sources">
    <fileset dir="src">
        <patternset refid="test.java" />
    </fileset>
</copy>
~~~

Organizing PatternSets in layers like this is helpful when there is a common pattern base and several selection variants. However, avoid creating too many reference layers that force readers to open multiple definitions just to see which files are selected.

## 7. Loading Includes/Excludes from External Files

When pattern lists are long or shared across multiple buildfiles, a PatternSet can read lists from files using `includesfile` and `excludesfile`.

Example:

~~~xml
<patternset id="release.files">
    <includesfile name="config/release-includes.txt" />
    <excludesfile name="config/release-excludes.txt" />
</patternset>
~~~

File `config/release-includes.txt`:

~~~text
**/*.jar
**/*.xml
README.md
~~~

File `config/release-excludes.txt`:

~~~text
**/*-sources.jar
**/debug/**
**/local/**
~~~

The PatternSet reads patterns from those two files, and then the FileSet references the PatternSet as usual:

~~~xml
<zip destfile="dist/release.zip">
    <fileset dir="build/distribution">
        <patternset refid="release.files" />
    </fileset>
</zip>
~~~

This approach lets the team adjust the list of packaged files without editing XML. Version the two list files alongside the buildfile and clearly document the purpose of each pattern group.

## 8. Key Considerations When Reusing

### 8.1. One PatternSet, Multiple Base Directories

The same PatternSet can be applied to different root directories. However, patterns are always evaluated relative to each FileSet's `basedir`. If the structures of two directories are not parallel, the same pattern may select different sets of files or no files at all.

### 8.2. Do Not Confuse id with refid

- `id` names the PatternSet being defined.
- `refid` references an existing PatternSet.

Example:

~~~xml
<patternset id="web.resources">
    <include name="**/*.css" />
    <include name="**/*.js" />
</patternset>

<fileset dir="src/main/webapp">
    <patternset refid="web.resources" />
</fileset>
~~~

Do not use `refid` as a new name to declare a rule group. The definition must have `id`; the usage site references it with `refid`.

### 8.3. Avoid Editing Rules in Multiple Places

If the same filter is copied into multiple FileSets, a change can easily be missed in one place. Moving shared rules into a PatternSet reduces drift between tasks.

### 8.4. Understand FileSet Default Excludes

FileSet normally applies Ant's default excludes list to skip certain metadata files and version control directories. Consequently, actual scan results might omit a file even though the PatternSet's include pattern appears to match. FileSet's `defaultexcludes` attribute controls this behavior; only disable it when you have a clear reason.

### 8.5. Be Careful When Using PatternSet for Deletion

A PatternSet can be used for both `copy` and `delete`, but the cost of a mistake is very different. With `delete`, strictly constrain `basedir`, test file selection with a non-destructive task, or inspect logs before applying it to important data.

### 8.6. Keep File Selection Policies Easy to Understand

PatternSet names should reflect their purpose, such as `production.java`, `runtime.resources`, `test.java`, or `distribution.files`. Avoid overly generic names like `common` or `filter` if the project has multiple rule groups.

## 9. When Should You Use a Shared PatternSet?

Extract a PatternSet into a definition with an `id` when:

- Multiple FileSets need the same include/exclude list.
- Multiple tasks such as `copy`, `jar`, and `zip` must apply the same file selection policy.
- A project has multiple source directories and wants consistent file filtering.
- The pattern list is long enough to warrant naming and managing separately.
- Filter variants can be built from a common base pattern set.

If there is only one FileSet with one or two simple patterns, declaring `include` and `exclude` directly inside the FileSet can be easier to read. Reuse is beneficial only when it reduces duplication and helps readers understand the file selection policy faster.

## 10. Conclusion

PatternSet groups include and exclude rules into a named collection. FileSet combines that rule group with a base directory to produce a concrete set of files. Defining a PatternSet with `id` at the project level and referencing it via `refid` in multiple FileSets enables applying a consistent file selection policy across multiple directories and tasks.

When designing them, remember that patterns are evaluated relative to each FileSet's `basedir`; includes determine eligible files, and excludes remove unwanted files. Name PatternSets by purpose, organize shared filters cleanly, and double-check `basedir` before running destructive tasks like `delete`.
