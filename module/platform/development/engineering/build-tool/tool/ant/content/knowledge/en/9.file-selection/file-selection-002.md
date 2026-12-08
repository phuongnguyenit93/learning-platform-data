# Ant Patterns with `*`, `?`, and `**`

In Apache Ant, tasks that operate on file collections commonly use **patterns** to select files by name and path. The three most common wildcards are `*`, `?`, and `**`. They allow a build to select source code, resources, configuration files, tests, or outputs to process without listing each path individually.

Ant patterns have their own syntax, similar to filesystem globs. They are not regular expressions. The most important distinction is between wildcards within a single path component and a wildcard that can span multiple directory levels:

- `*` matches zero or more characters within a single path component.
- `?` matches exactly one character within a single path component.
- `**` matches zero or more directory levels.

For example, `src/*.java` selects Java files directly inside `src`; `src/**/*.java` selects Java files at levels beneath `src`, including files directly inside `src` because `**/` can match zero directory levels.

## 1. Where Are Patterns Used in Ant?

Patterns appear in many tasks and data types whose role is selecting files. The most common is `FileSet`, often used inside `<copy>`, `<delete>`, `<jar>`, `<zip>`, `<javac>`, or other tasks that accept file collections.

For example:

~~~xml
<fileset dir="src/main/java">
    <include name="**/*.java"/>
    <exclude name="**/generated/**"/>
</fileset>
~~~

`dir` is the root directory that Ant scans. The patterns in `include` and `exclude` are matched against the relative path of each file beneath that directory.

You can use the `includes` and `excludes` attributes directly on the FileSet:

~~~xml
<fileset dir="src/main/resources"
         includes="**/*.yml,**/*.properties"
         excludes="**/local/**,**/*.secret.yml"/>
~~~

Or use nested elements:

~~~xml
<fileset dir="src/main/resources">
    <include name="**/*.yml"/>
    <include name="**/*.properties"/>
    <exclude name="**/local/**"/>
    <exclude name="**/*.secret.yml"/>
</fileset>
~~~

Includes are combined with OR logic: a file matching at least one include is eligible for selection. Excludes are also combined with OR logic: matching a single exclude removes the file. If a FileSet declares no includes, Ant defaults to considering all files under the base directory as candidates, then applies excludes and default excludes.

## 2. `*`: Matching Zero or More Characters in a Single Path Component

`*` represents zero or more characters within a single path segment. It does not cross the directory separator `/`.

Consider this directory structure:

~~~text
src/
├── App.java
├── AppTest.java
├── UserService.java
└── service/
    ├── UserService.java
    └── OrderService.java
~~~

The pattern:

~~~text
src/*.java
~~~

only selects Java files located directly inside `src`, such as `App.java`, `AppTest.java`, and `UserService.java`. It does not select `src/service/UserService.java`, because `*` does not cross `/` to enter subdirectories.

Some common patterns:

| Pattern | Meaning |
|---|---|
| `*.java` | Files with the `.java` extension directly under the FileSet root directory |
| `App*.java` | Java files whose names start with `App` in the root directory |
| `*Test.java` | Java files ending with `Test.java` in the root directory |
| `config/*.yml` | YAML files directly inside the `config` directory |
| `**/*Test.java` | Java files whose names end with `Test.java` at all directory levels |

Example selecting configuration files directly in a directory:

~~~xml
<fileset dir="config">
    <include name="*.yml"/>
    <include name="*.properties"/>
</fileset>
~~~

If a configuration file lies in a subdirectory such as `config/database/dev.yml`, the pattern `*.yml` will not select it. You need `**/*.yml` when scanning across multiple levels.

## 3. `?`: Matching Exactly One Character

`?` represents exactly one character within a path component. It is useful when filenames have one varying position and the character count at that position is fixed.

For example:

~~~text
reports/
├── test1.xml
├── test2.xml
├── test10.xml
├── testA.xml
└── tests.xml
~~~

The pattern:

~~~text
test?.xml
~~~

selects `test1.xml`, `test2.xml`, `testA.xml`, and `tests.xml`. It does not select `test10.xml` because there are two characters between `test` and `.xml`; `?` matches only a single character.

Some examples:

| Pattern | Matching Names | Non-Matching Names |
|---|---|---|
| `file?.txt` | `file1.txt`, `fileA.txt` | `file10.txt`, `file.txt` |
| `app-?.jar` | `app-1.jar`, `app-a.jar` | `app-12.jar` |
| `Test?.java` | `Test1.java`, `TestA.java` | `Test10.java` |
| `config-??.yml` | `config-vi.yml`, `config-en.yml` | `config-v.yml`, `config-vie.yml` |

`?` does not mean an optional character. It requires exactly one character at that position. If you want to match zero or more characters, use `*`.

## 4. `**`: Matching Zero or More Directory Levels

`**` is a special path wildcard: it can match zero or more directories. Typically, it is placed as its own path segment, usually flanked by `/`.

For example:

~~~text
src/
├── App.java
├── service/
│   ├── UserService.java
│   └── internal/
│       └── Cache.java
└── web/
    └── controller/
        └── UserController.java
~~~

The pattern:

~~~text
**/*.java
~~~

selects all `.java` files beneath the root directory, including `App.java`, `service/UserService.java`, `service/internal/Cache.java`, and `web/controller/UserController.java`.

The pattern:

~~~text
service/**/*.java
~~~

selects Java files in `service` and its subdirectories. Because `**/` can match zero directory levels, this pattern also selects `service/UserService.java`, in addition to deeper files like `service/internal/Cache.java`.

Some common patterns:

| Pattern | Meaning |
|---|---|
| `**/*.java` | All Java files at all directory levels |
| `src/**/*.xml` | XML files at all levels under `src` |
| `**/test/**` | Content inside a directory named `test` at any level |
| `**/*Test.java` | Java files ending with `Test.java` at all levels |
| `com/example/**` | Content under the `com/example` directory tree |
| `**` | Every file path scanned in the base directory |

When selecting all source code in a project, `**/*.java` is generally more appropriate than `*.java` because Java packages are typically organized into multiple subdirectories.

## 5. Combining `*`, `?`, and `**`

The three wildcards can appear in the same pattern, each covering a different scope.

Example selecting test files whose names consist of `Test`, a single version character, and the `.java` extension in any package:

~~~text
**/Test?.java
~~~

Example selecting configuration files starting with `application-`, followed by one or more characters, ending with `.yml`, in any directory:

~~~text
**/application-*.yml
~~~

Example selecting files with a `-dev` or `-prod`-like suffix in the config directory, using a single-character environment code:

~~~text
config/*-?.yml
~~~

Patterns are not regular expressions. Syntax such as `[0-9]`, groups `(...)`, OR operators `|`, or quantifiers `{2,4}` have no regex meaning in Ant file patterns. If you need to select based on more complex conditions, use an appropriate selector, mapper, or dedicated processing task.

## 6. Paths Are Matched Relative to `dir`

In a FileSet, patterns are compared against relative paths beneath `dir`, not against absolute paths on the machine.

For example:

~~~xml
<fileset dir="project">
    <include name="src/**/*.java"/>
</fileset>
~~~

With the layout:

~~~text
project/
├── src/
│   ├── Main.java
│   └── service/
│       └── UserService.java
└── test/
    └── MainTest.java
~~~

The pattern `src/**/*.java` is matched against the relative paths `src/Main.java` and `src/service/UserService.java`. The file `test/MainTest.java` does not match because it lies outside the `src` branch.

To select tests, you can use another FileSet:

~~~xml
<fileset dir="project">
    <include name="test/**/*.java"/>
</fileset>
~~~

When writing patterns, always determine the base directory first. The exact same pattern string placed on two different `dir` roots can select two completely different sets of files.

Ant uses `/` as the separator in patterns so buildfiles remain portable across Windows, Linux, and macOS. Prefer writing `src/**/*.java`, even when running on Windows; there is no need to replace it with `\\` in patterns.

## 7. Include, Exclude, and Selection Order

A FileSet can have multiple includes and excludes. The typical evaluation model is:

1. Ant scans files beneath `dir`.
2. If include patterns are present, a file must match at least one include.
3. A file matching any exclude pattern is removed.
4. Default excludes are applied unless disabled.

Example selecting only Java sources in `src`, omitting auto-generated sources and test files:

~~~xml
<fileset dir="src">
    <include name="**/*.java"/>
    <exclude name="**/generated/**"/>
    <exclude name="**/*Test.java"/>
</fileset>
~~~

A file must match `**/*.java` first. Then, files inside a `generated` directory or ending with `Test.java` are removed.

If you need to reuse a group of patterns across multiple FileSets, you can define a `patternset`:

~~~xml
<patternset id="production.java.patterns">
    <include name="**/*.java"/>
    <exclude name="**/generated/**"/>
    <exclude name="**/*Test.java"/>
</patternset>

<fileset id="main.sources" dir="src/main/java">
    <patternset refid="production.java.patterns"/>
</fileset>

<fileset id="legacy.sources" dir="legacy/src">
    <patternset refid="production.java.patterns"/>
</fileset>
~~~

Both FileSets share the same file selection rules while having their own root directories. Changing a pattern in one place applies to both.

### 7.1. Default Excludes

Ant includes a group of default excludes to ignore files/directories that typically do not belong in build outputs, such as version control metadata or backup files. By default, FileSet applies these default excludes.

You can control this via the `defaultexcludes` attribute:

~~~xml
<fileset dir="workspace"
         includes="**/*"
         defaultexcludes="no"/>
~~~

Only disable default excludes when you genuinely want to include those files in the processing set. Otherwise, keeping the default prevents unintentionally packaging `.git`, SCM metadata, or temporary files.

### 7.2. Case Sensitivity

FileSet performs case-sensitive pattern matching by default. You can set `casesensitive="false"` when case-insensitive behavior is needed:

~~~xml
<fileset dir="config" casesensitive="false">
    <include name="**/*.YML"/>
</fileset>
~~~

If the build runs across multiple operating systems, choose a consistent rule. Filesystem behavior may vary between machines, while the `casesensitive` attribute controls Ant's pattern matching.

## 8. Using Patterns in Practical Tasks

### 8.1. Selecting Sources to Compile

~~~xml
<target name="compile">
    <mkdir dir="build/classes"/>
    <javac srcdir="src/main/java"
           destdir="build/classes"
           includes="**/*.java"
           excludes="**/generated/**"
           includeantruntime="false">
    </javac>
</target>
~~~

In many builds, `javac`'s `srcdir` attribute integrates with the task's own source-finding mechanism. If complex include/exclude patterns are needed, inspect the `javac` configuration being used and optionally specify the source set via nested `src`/path elements or FileSets supported by your Ant version. Not every task that accepts a Path accepts a FileSet directly; patterns must be placed in the nested element supported by the task.

### 8.2. Copying Resources by Extension

~~~xml
<target name="copy-resources">
    <mkdir dir="build/classes"/>
    <copy todir="build/classes">
        <fileset dir="src/main/resources">
            <include name="**/*.properties"/>
            <include name="**/*.yml"/>
            <exclude name="**/local/**"/>
        </fileset>
    </copy>
</target>
~~~

The `copy` task accepts a FileSet, so the patterns determine exactly which resources are copied. Subdirectories are preserved according to their relative structure under the source directory when copied to the destination.

### 8.3. Packaging a JAR and Excluding Unwanted Files

~~~xml
<target name="package">
    <jar destfile="dist/application.jar">
        <fileset dir="build/classes">
            <include name="**/*.class"/>
            <include name="**/*.properties"/>
            <exclude name="**/*Test.class"/>
        </fileset>
    </jar>
</target>
~~~

Here the JAR only contains the selected classes and property resources. Test classes are excluded from the release artifact. In a real project, add the manifest, resources, and libraries according to the packaging structure required by the application.

## 9. Distinguishing Ant Wildcards from Shell Wildcards and Regex

The same `*` character appears in shells, Ant, and regular expressions, but it is interpreted differently.

| Context | `*` | `?` | `**` |
|---|---|---|---|
| Ant file pattern | Zero or more characters in one path segment | One character in one path segment | Zero or more directory levels |
| Common shell glob | Zero or more characters in a name/path segment | One character | Depends on shell; may require enabling globstar |
| Regular expression | Quantifier repeating the preceding char/group | Optional quantifier for the preceding char/group | Two consecutive `*` quantifiers; has no automatic "any directory level" meaning |

For instance, in Ant `**/*.java` means Java files at all directory levels. In a regular expression, the string `**/*.java` is not a valid expression with the same meaning. If you need regex, choose a task or selector that supports regex and follow its specific syntax.

Also avoid relying on the shell to expand patterns when passing arguments to Ant. Patterns inside `build.xml` are normally processed directly by Ant. When passing a pattern on the command line to a task or script, verify whether the shell expands wildcards before the program receives the arguments.

## 10. Common Pattern Mistakes

| Pattern or Configuration | Unexpected Result | How to Adjust |
|---|---|---|
| `*.java` | Misses sources in subpackages | Use `**/*.java` |
| `src/*.java` | Misses files in `src/service/` | Use `src/**/*.java` |
| `Test?.java` | Does not match `Test10.java` | Use `Test*.java` if the character count can vary |
| `file?.xml` | Does not match `file.xml` or `file12.xml` | Use `file*.xml` if you want 0 or more characters |
| `**/generated/**` | Does not exclude a directory with a similar name that isn't an exact `generated` segment | Check the relative path and segment position |
| Pattern using `\\` | Less portable across OSes or fails to match as expected | Use `/` in Ant patterns |
| Include is right, yet files are missing | Files are filtered out by excludes or default excludes | Check all includes/excludes and `defaultexcludes` |
| Pattern matches on one machine but not another | Case differences | Use consistent filename conventions or explicitly set `casesensitive` |
| Using `[0-9]` syntax like regex | Ant does not interpret character classes as regex | Use `?`/`*` or a selector/task supporting regex |

## 11. Checking the Selected File Set

When patterns become complex, inspect the FileSet result before using it for deletion, copying, or packaging. You can use `<pathconvert>` and `<path>` to print the selected paths:

~~~xml
<path id="selected.sources">
    <fileset dir="src">
        <include name="**/*.java"/>
        <exclude name="**/generated/**"/>
    </fileset>
</path>

<pathconvert property="selected.sources.list"
             refid="selected.sources"
             pathsep="&#10;"/>

<target name="show-selected-sources">
    <echo message="Selected files:${line.separator}${selected.sources.list}"/>
</target>
~~~

`pathconvert` converts the path collection into a string property for logging. For large file sets, the log can be long; you can use a `copy` task to a temporary directory or an appropriate inspection task to verify the set. Before applying a pattern to `<delete>` or a release step, verify the base directory and the list of selected files.

An effective debugging workflow:

1. Print the FileSet's `dir` or the path property used as the base.
2. Start with a simple include such as `**/*` to confirm Ant is scanning the right directory.
3. Add include patterns one by one and check the output.
4. Add excludes after the includes select the right set of files.
5. Check default excludes and `casesensitive`.
6. Only use the file set in `copy`, `delete`, `jar`, or `zip` once it is verified.

## Conclusion

In Ant file patterns, `*` matches zero or more characters in one path segment, `?` matches exactly one character, and `**` matches zero or more directory levels. Patterns are matched against relative paths beneath the FileSet's `dir`; includes select eligible files, excludes remove unwanted files, and default excludes can further filter out common metadata. Use `**/*.java` when scanning sources across all packages, `*` and `?` for filename parts within a directory, and always verify the actual file set before using a pattern in impactful operations such as copying, deleting, or packaging.
