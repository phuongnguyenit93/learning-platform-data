# FileSet, DirSet, and Scan Root Directories

## Objectives

Apache Ant frequently needs to locate a group of files or directories to compile, copy, package, delete, or include on a classpath. Instead of listing individual paths, Ant provides the `FileSet` and `DirSet` data types. Both rely on directory scanning and select entries based on include/exclude patterns.

The most important point when using them is to correctly identify the **scan root directory**:

- The `dir` attribute of a `fileset` or `dirset` specifies the root directory to scan.
- `include` and `exclude` patterns are evaluated relative to that root directory.
- `FileSet` returns matching files.
- `DirSet` returns matching directories.

The root directory of a set is not synonymous with the project `basedir`. `basedir` helps Ant resolve relative paths declared in the buildfile; `dir` identifies the specific directory tree that the set will scan.

## 1. What Are FileSet and DirSet?

### 1.1. FileSet Selects Files

A `FileSet` represents a collection of files located under a root directory that satisfy selection criteria. For example:

~~~xml
<fileset dir="src">
    <include name="**/*.java"/>
    <exclude name="**/generated/**"/>
</fileset>
~~~

This set scans the `src` directory tree, selects Java files at all directory levels, and excludes files inside directories named `generated`.

The result is a collection of files. Directories are traversed to find files, but the directories themselves do not become elements of the FileSet.

### 1.2. DirSet Selects Directories

A `DirSet` has a declaration structure very similar to FileSet, except the result consists of directories matching the pattern.

~~~xml
<dirset dir="modules">
    <include name="*/classes"/>
    <exclude name="legacy/**"/>
</dirset>
~~~

This set scans from the `modules` directory, selects `classes` directories located directly inside each first-level subdirectory, and excludes directories under the `legacy` branch according to the exclude pattern.

DirSet does not return the files inside those directories. If you need a list of files, use FileSet.

### 1.3. Quick Comparison

| Characteristic | FileSet | DirSet |
|---|---|---|
| Purpose | Selects files | Selects directories |
| Root directory | `dir` attribute | `dir` attribute |
| Selection patterns | Evaluated relative to the root directory | Evaluated relative to the root directory |
| Result | Matching files | Matching directories |
| Common use cases | Java sources, resources, configuration files, files to package | Compiled class directories, module directories, directories to add to a classpath |

Both share the same pattern syntax and many scanning options. The core difference is the type of item they include in the result set.

## 2. The Scan Root Directory

### 2.1. The dir Attribute Defines the Root of a FileSet or DirSet

Consider this buildfile:

~~~xml
<project name="scan-demo" default="show" basedir=".">
    <fileset id="java.sources" dir="src">
        <include name="**/*.java"/>
    </fileset>

    <path id="source.path">
        <fileset refid="java.sources"/>
    </path>

    <target name="show">
        <pathconvert property="source.list" refid="source.path"/>
        <echo message="Sources: ${source.list}"/>
    </target>
</project>
~~~

There are two distinct concepts here:

- `basedir="."` is the base directory of the project. The dot represents the current directory of the buildfile according to how Ant resolves the project base.
- `dir="src"` is the FileSet's own root directory. Because it is a relative path, Ant resolves it from the project basedir.

After resolution, the FileSet scans inside the `src` directory. The pattern `**/*.java` is evaluated starting from `src`, not from the project basedir.

If the project is located at `/work/sample`, the FileSet's root directory will be `/work/sample/src`. Therefore, the pattern `**/*.java` can select:

~~~text
src/App.java
src/main/java/org/example/Main.java
src/test/java/org/example/MainTest.java
~~~

Relative paths are represented with respect to the FileSet's root directory. Tasks receiving the set can use these paths to preserve the directory structure when copying or processing.

### 2.2. Patterns Do Not Need to Repeat the Root Directory Name

When declaring:

~~~xml
<fileset dir="src">
    <include name="**/*.java"/>
</fileset>
~~~

The correct pattern is `**/*.java`, because it is evaluated from `src`.

You should not write:

~~~xml
<fileset dir="src">
    <include name="src/**/*.java"/>
</fileset>
~~~

The second form searches for a `src` branch inside a root directory that is already `src`. If the directory tree does not contain `src/src`, the result will be empty.

A similar example applies to DirSet:

~~~xml
<dirset dir="modules">
    <include name="**/classes"/>
</dirset>
~~~

The pattern `**/classes` is evaluated from `modules`; do not write `modules/**/classes`.

### 2.3. Project basedir and Set dir Can Differ

Suppose the buildfile has this layout:

~~~text
workspace/
├── build.xml
├── app/
│   └── src/
└── shared/
    └── config/
~~~

You can declare:

~~~xml
<project name="workspace" default="show" basedir=".">
    <fileset id="app.sources" dir="app/src">
        <include name="**/*.java"/>
    </fileset>

    <fileset id="shared.config" dir="shared/config">
        <include name="**/*.properties"/>
    </fileset>

    <target name="show">
        <echo message="Application sources are selected from app/src"/>
        <echo message="Shared configuration is selected from shared/config"/>
    </target>
</project>
~~~

A project has one `basedir`, but each FileSet can have its own root directory. This allows a single buildfile to scan multiple different areas within the same workspace.

If you want a set to scan from a parent directory or a location outside the project, you can use a relative path with `..` or a property holding an absolute path:

~~~xml
<property name="shared.root" location="../shared"/>
<fileset id="shared.files" dir="${shared.root}">
    <include name="**/*"/>
</fileset>
~~~

Here, `location` ensures the `shared.root` property represents a path resolved by Ant relative to the project basedir. The FileSet then uses that value as the scan root.

### 2.4. The Root Directory Is Not a Selected Item

`dir` only specifies the starting point for traversing the directory tree. With DirSet, patterns select directories located beneath the root; the root directory itself is not treated as a subdirectory to be matched by a pattern.

For example:

~~~xml
<dirset dir="modules">
    <include name="**"/>
</dirset>
~~~

This set selects subdirectories beneath `modules` according to the pattern, rather than treating `modules` itself as a result element. If you need to include the root directory itself in a path, declare it directly using `pathelement` or an appropriate path element:

~~~xml
<path id="module.path">
    <pathelement location="modules"/>
    <dirset dir="modules">
        <include name="**/classes"/>
    </dirset>
</path>
~~~

This combination explicitly adds the root directory to the path while also adding the selected subdirectories.

## 3. Writing Include and Exclude Patterns

FileSet and DirSet use Ant's pattern rules. Patterns are written as paths relative to the root directory of the set.

### 3.1. Wildcards

| Symbol | Meaning | Example |
|---|---|---|
| `*` | Matches zero or more characters within a single path component | `*.xml` |
| `?` | Matches exactly one character within a single path component | `Test?.java` |
| `**` | Matches across multiple directory levels | `**/*.java` |

The forward slash `/` is used in patterns to separate path components, even when the build runs on Windows. Ant handles paths according to the underlying system's rules.

Some examples:

- `*.xml`: XML files directly in the root directory.
- `config/*.properties`: properties files directly inside the `config` subdirectory.
- `**/*.java`: Java files at any level beneath the root directory.
- `**/test/**`: items beneath a directory named `test`.
- `**/Test?.java`: Java files whose names start with `Test`, followed by one character before the extension.

### 3.2. Using include to Select Desired Content

You can place a pattern in the `includes` attribute:

~~~xml
<fileset dir="src" includes="**/*.java"/>
~~~

Or use nested `include` elements:

~~~xml
<fileset dir="src">
    <include name="**/*.java"/>
    <include name="**/*.properties"/>
</fileset>
~~~

Multiple include patterns are combined using a union (OR): a file is selected if it matches at least one include pattern and is not excluded by an exclude pattern.

Using nested elements is generally easier to read when there are many patterns or when you need to comment individual groups.

### 3.3. Using exclude to Filter Out Content

Exclude removes items matching the pattern from the result:

~~~xml
<fileset dir="src">
    <include name="**/*.java"/>
    <exclude name="**/generated/**"/>
    <exclude name="**/temporary/**"/>
</fileset>
~~~

In this example, the FileSet collects Java files, but excludes those located in the `generated` and `temporary` branches.

The resulting selection logic can be understood as follows:

1. Identify items located under the root directory.
2. Select items matching at least one include. If no include is declared, by default all items matching the set type are considered eligible.
3. Remove items matching any exclude.
4. Apply default rules and other scanning options.

Thus, an exclude removes a subset of results even if those items matched an include.

### 3.4. Distinguishing Single-Level and Multi-Level Patterns

Suppose the root directory is `src`:

~~~text
src/
├── Main.java
├── config/
│   └── app.properties
└── modules/
    └── billing/
        └── Billing.java
~~~

With the FileSet:

~~~xml
<fileset dir="src">
    <include name="*.java"/>
</fileset>
~~~

Only `Main.java` directly inside the root directory matches the pattern.

If you use:

~~~xml
<fileset dir="src">
    <include name="**/*.java"/>
</fileset>
~~~

then both `Main.java` and `modules/billing/Billing.java` are selected.

This is an important distinction when a buildfile needs recursive scanning. If you accidentally use a single-level pattern, files nested deeply inside modules can be missed.

## 4. Ways to Declare Patterns

### 4.1. The includes and excludes Attributes

Multiple patterns can be written directly in the attributes:

~~~xml
<fileset
    dir="src"
    includes="**/*.java,**/*.properties"
    excludes="**/generated/**,**/legacy/**"/>
~~~

Patterns can be separated by commas or whitespace. When patterns become complex, using nested elements makes them easier to inspect.

### 4.2. Nested include and exclude Elements

~~~xml
<fileset dir="resources">
    <include name="**/*.xml"/>
    <include name="**/*.properties"/>
    <exclude name="**/examples/**"/>
</fileset>
~~~

This approach puts each condition on its own line. It is also convenient when adding comments to help maintainers understand why a group of files is included or excluded.

### 4.3. Reading Patterns from a File

If the pattern list is long or shared across the build process, you can store patterns in a text file and reference it via `includesfile` or `excludesfile`.

~~~xml
<fileset dir="src">
    <includesfile name="config/source-includes.txt"/>
    <excludesfile name="config/source-excludes.txt"/>
</fileset>
~~~

Each line in the list file contains one pattern. This makes it possible to change scanning rules without editing multiple places in the buildfile.

List files must also be resolved according to the location Ant uses for the `name` attribute; organize them clearly within the project to avoid depending on the terminal's working directory.

### 4.4. Reusing PatternSet

You can declare a `patternset` to reuse selection rules:

~~~xml
<patternset id="production.sources">
    <include name="**/*.java"/>
    <exclude name="**/test/**"/>
    <exclude name="**/generated/**"/>
</patternset>

<fileset id="production.files" dir="src">
    <patternset refid="production.sources"/>
</fileset>

<fileset id="test.files" dir="src">
    <include name="**/test/**/*.java"/>
</fileset>
~~~

PatternSet separates selection rules from the root directory. As a result, the same set of includes/excludes can be applied to different FileSets or DirSets as needed.

The root directory is still determined by each set's `dir` attribute. Reusing a PatternSet does not alter the scan root.

## 5. Common Scanning Options

FileSet and DirSet have options that control how `DirectoryScanner` processes the directory tree.

| Attribute | Effect | Common Value |
|---|---|---|
| `dir` | Root directory to scan | Relative or absolute path |
| `includes` | Patterns to include | Unrestricted by default |
| `excludes` | Patterns to exclude | No user-declared excludes |
| `defaultexcludes` | Whether to apply Ant's default exclude list | `true` |
| `casesensitive` | Whether pattern matching is case-sensitive | `true` |
| `followsymlinks` | Whether to follow symbolic links during scanning | `true` |
| `erroronmissingdir` | Whether to fail with an error if the root directory does not exist | `true` |

### 5.1. Default Excludes

Ant applies a list of default exclude patterns to skip certain auxiliary files and directories from version control systems or other tools. The exact list may vary by Ant version.

By default, `defaultexcludes="true"` prevents accidentally pulling metadata directories such as `.git` or `.svn` into the resource collection.

You can disable this with:

~~~xml
<fileset dir="." defaultexcludes="false">
    <include name="**/*"/>
</fileset>
~~~

Only disable this option when you genuinely need to include items that are normally excluded. Otherwise, the build may unintentionally copy or package unwanted auxiliary data.

### 5.2. Case Sensitivity

By default, pattern matching is case-sensitive. For example:

~~~xml
<fileset dir="src" casesensitive="true">
    <include name="**/*.java"/>
</fileset>
~~~

The pattern `*.java` is not equivalent to `*.JAVA` when matching is case-sensitive.

If you want case-insensitive matching:

~~~xml
<fileset dir="src" casesensitive="false">
    <include name="**/*.java"/>
</fileset>
~~~

Consider cross-operating-system consistency. A build might pass on a case-insensitive filesystem but fail on a case-sensitive filesystem if patterns rely on inconsistent casing.

### 5.3. Symbolic Links

The `followsymlinks` option controls whether the scanner follows symbolic links.

~~~xml
<fileset dir="workspace" followsymlinks="false">
    <include name="**/*.java"/>
</fileset>
~~~

When not following symbolic links, the scanner avoids traversing link targets according to Ant's rules. This is useful when a directory tree contains links to external data areas or cyclic link structures.

If a build needs to retrieve content through symbolic links, verify the configuration and behavior on the actual target operating system.

### 5.4. Missing Root Directory

By default, if the directory specified in `dir` does not exist, Ant reports an error during scanning. This is generally helpful behavior because it catches configuration mistakes or workspace setup issues early.

If an absent directory is considered normal and you want an empty set instead of an error, you can use `erroronmissingdir="false"`:

~~~xml
<fileset dir="optional-resources" erroronmissingdir="false">
    <include name="**/*"/>
</fileset>
~~~

This option does not create the directory. If a later step needs that directory, it must be created using an appropriate task such as `mkdir`.

## 6. FileSet in Ant Tasks

FileSet is commonly nested inside tasks that accept a collection of files. Common cases include `copy`, `delete`, `jar`, and compilation or packaging tasks that support resource collections.

### 6.1. Copying Selected Files

~~~xml
<project name="copy-selected-files" default="copy" basedir=".">
    <property name="source.root" location="src"/>
    <property name="destination.dir" location="build/resources"/>

    <target name="copy">
        <copy todir="${destination.dir}">
            <fileset dir="${source.root}">
                <include name="**/*.properties"/>
                <include name="**/*.xml"/>
                <exclude name="**/examples/**"/>
            </fileset>
        </copy>
    </target>
</project>
~~~

The FileSet selects files from `source.root`. The `copy` task receives that collection and copies them to `destination.dir`.

By default, `copy` preserves the relative path structure of files inside the FileSet. Thus, `config/app.properties` beneath the root directory will remain inside the `config` branch at the destination, rather than flattening everything into a single directory.

If you want to flatten the structure, the `copy` task has its own option such as `flatten`. That is a decision of the consuming task, not a change to the FileSet's root directory.

### 6.2. Deleting a Group of Files

~~~xml
<target name="clean-generated-files">
    <delete>
        <fileset dir="build">
            <include name="**/*.tmp"/>
            <include name="**/*.bak"/>
        </fileset>
    </delete>
</target>
~~~

The FileSet limits the scope of files passed to the `delete` task. Using a specific root directory and clear patterns helps avoid accidentally selecting resources outside the cleanup area.

Do not use overly broad patterns in a delete task before verifying the exact root directory and the items that will be selected.

### 6.3. Packaging Resources

~~~xml
<target name="package-resources">
    <jar destfile="build/app.jar">
        <fileset dir="resources">
            <include name="**/*"/>
            <exclude name="**/*.psd"/>
            <exclude name="**/draft/**"/>
        </fileset>
    </jar>
</target>
~~~

`jar` receives the matching files and adds them to the archive. The relative paths within the FileSet become the internal directory structure inside the archive.

If resources need to be placed under a subdirectory inside the archive, you can use `zipfileset`, an extended set type for archives that supports the `prefix` attribute:

~~~xml
<jar destfile="build/app.jar">
    <zipfileset dir="resources" prefix="app">
        <include name="**/*.xml"/>
    </zipfileset>
</jar>
~~~

Here, `dir` remains the scan root on the filesystem, while `prefix` defines the target directory inside the archive. These two concepts are independent.

## 7. DirSet in Paths and Directory-Based Tasks

DirSet is useful when a task needs directories as standalone items. A typical scenario is building a classpath from multiple compiled class directories.

~~~xml
<project name="dirset-classpath" default="show" basedir=".">
    <property name="module.build.root" location="modules"/>

    <path id="module.classpath">
        <dirset dir="${module.build.root}">
            <include name="*/classes"/>
        </dirset>
    </path>

    <target name="show">
        <property name="module.classpath.text" refid="module.classpath"/>
        <echo message="Module classpath: ${module.classpath.text}"/>
    </target>
</project>
~~~

The DirSet selects `classes` directories located under first-level module directories. The `path` gathers those locations into a path structure that other tasks can reference via `refid`.

For example, if the directory tree is:

~~~text
modules/
├── billing/
│   └── classes/
├── catalog/
│   └── classes/
└── reporting/
    └── source/
~~~

the pattern `*/classes` selects:

~~~text
billing/classes
catalog/classes
~~~

It does not select `reporting/source`, because that directory does not match the pattern. Nor does it select the files inside the two `classes` directories; DirSet only puts the matching directories themselves into the result.

Not every task accepts a DirSet. Before nesting a set inside a task, check whether the task supports DirSet or the corresponding resource collection. `path` is a common place to combine different kinds of path elements.

## 8. Sharing a Single Root Directory Across Multiple Sets

A project can define a root directory once and then create multiple FileSets and DirSets from it:

~~~xml
<project name="shared-scan-root" default="show" basedir=".">
    <property name="workspace.root" location="workspace"/>

    <fileset id="java.files" dir="${workspace.root}">
        <include name="**/*.java"/>
        <exclude name="**/generated/**"/>
    </fileset>

    <fileset id="config.files" dir="${workspace.root}">
        <include name="**/*.properties"/>
        <include name="**/*.xml"/>
    </fileset>

    <dirset id="module.dirs" dir="${workspace.root}">
        <include name="*"/>
    </dirset>

    <path id="java.path">
        <fileset refid="java.files"/>
    </path>
    <path id="config.path">
        <fileset refid="config.files"/>
    </path>
    <path id="module.path">
        <dirset refid="module.dirs"/>
    </path>

    <target name="show">
        <pathconvert property="java.list" refid="java.path"/>
        <pathconvert property="config.list" refid="config.path"/>
        <pathconvert property="module.list" refid="module.path"/>

        <echo message="Java files: ${java.list}"/>
        <echo message="Config files: ${config.list}"/>
        <echo message="Module directories: ${module.list}"/>
    </target>
</project>
~~~

All three sets scan from `workspace.root`, yet each set has its own purpose and patterns. When the root directory changes, you only need to update the shared property.

In the example, the DirSet pattern is written relative to `workspace.root`. If you want to select module directories at multiple levels, you can use a pattern like `**/classes` or one matching the actual structure.

## 9. Diagnosing Unexpected Scan Results

When a FileSet or DirSet returns empty or extra entries, check in the following order.

### 9.1. Verify the Root Directory

Print the property path being used as `dir`:

~~~xml
<echo message="Scan root: ${source.root}"/>
~~~

Ensure that the directory is in the right location and exists. If necessary, use an absolute path to compare against the workspace layout.

A common mistake is assuming patterns are evaluated from the project basedir when they are actually evaluated from the set's root directory. For example, with `dir="src"`, the pattern `**/*.java` is sufficient; do not prepend `src/` to the pattern.

### 9.2. Check Whether the Pattern Targets the Right Depth

If you only receive files in the root directory and miss subdirectories, check whether `*` was used instead of `**`.

~~~xml
<!-- Only matches Java files directly in src -->
<fileset dir="src">
    <include name="*.java"/>
</fileset>

<!-- Matches Java files at all levels under src -->
<fileset dir="src">
    <include name="**/*.java"/>
</fileset>
~~~

### 9.3. Check Excludes and Default Excludes

An item might match an include yet still be filtered out by an exclude or the default excludes list. Temporarily remove exclude conditions in a test environment to pinpoint the cause, then restore the proper configuration.

If you need to scan version control metadata as well, check `defaultexcludes`. Only disable it when you clearly understand the impact.

### 9.4. Distinguish FileSet and DirSet Results

If you expect a list of files but use a DirSet, the result will only contain directories. Conversely, a FileSet does not return directories as result elements.

Choose the data type based on what the task needs to receive:

- Files to copy, package, or process: FileSet.
- Directories to add to a path or process as distinct locations: DirSet.
- Explicitly specified list of paths without pattern scanning: consider FileList or appropriate path elements.

### 9.5. Print the List for Inspection

The `pathconvert` task converts a Path into a readable string for logging. Since FileSet and DirSet are resource collections, place the set inside a Path and reference that Path:

~~~xml
<fileset id="selected.files.id" dir="src">
    <include name="**/*.java"/>
</fileset>

<path id="selected.path">
    <fileset refid="selected.files.id"/>
</path>

<target name="inspect">
    <pathconvert property="selected.files" refid="selected.path"/>
    <echo message="Selected: ${selected.files}"/>
</target>
~~~

The printed list helps verify which items the root directory and patterns produce before using the set in copy, compile, or package steps.

## 10. Quick Selection Table

| Need | Approach |
|---|---|
| Scan Java files in a directory tree | FileSet with `dir` and `**/*.java` |
| Select compiled class directories | DirSet with a pattern like `**/classes` |
| Scan a project subdirectory | Set `dir` relative to the project basedir |
| Scan a location outside the project | Use a relative path with `..` or an absolute property |
| Exclude auto-generated directories | Add an exclude such as `**/generated/**` |
| Share include/exclude rules | Declare a PatternSet and reference it with `refid` |
| Scan all directory levels | Use `**` in the pattern |
| Scan only the root level | Use a pattern without a leading `**/` |
| Want files in the result set | FileSet |
| Want directories in the result set | DirSet |

## 11. Scan Configuration Self-Check

Before using a FileSet or DirSet in a target, answer the following questions:

1. What is the root directory of the set? Is the `dir` value resolved properly relative to the project basedir?
2. Is the pattern written relative to the root directory, or is it accidentally repeating the root directory name?
3. Do you need to select files or directories? Does the chosen set type return the right kind of result?
4. Does the pattern use `*`, `?`, and `**` at the right directory depth?
5. Are any excludes accidentally filtering out needed items?
6. Are default excludes affecting the result?
7. Does the root directory exist and have the expected structure?
8. Does the consuming task support the type of resource collection being passed?
9. Do the relative paths of the results need to be preserved when copying or packaging?

Once you understand the relationship between the project basedir, the `dir` attribute, and relative patterns, file scanning in Ant becomes much more predictable. Treat `dir` as the starting point of each scan, write patterns relative to that point, and choose FileSet or DirSet according to the type of item the task needs to handle.
