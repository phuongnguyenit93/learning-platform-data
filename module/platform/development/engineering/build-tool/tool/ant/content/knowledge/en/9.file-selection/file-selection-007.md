# Selecting Files by Name, Type, Size, and Modification Time

In Apache Ant, many tasks need to operate on a group of files rather than a single file. For instance, the `<javac>` task needs to locate Java source code, `<copy>` needs to select resources to copy, and `<delete>` might need to remove old log files. Listing files one by one makes the buildfile hard to maintain whenever files are added or renamed in the project.

Ant provides `FileSet` and **selectors** to describe the group of files to process. You can filter by name and extension, distinguish files from directories, compare sizes, check modification times, and combine multiple conditions.

After this lesson, you will be able to:

- Use `fileset`, `include`, and `exclude` to select files by path or extension.
- Use the `filename` selector to describe finer-grained name selection rules.
- Select files or directories using the `type` selector.
- Select files by size using the `size` selector.
- Select files by modification time using the `date` selector.
- Combine multiple conditions using `and`, `or`, and `not`.
- Use the same FileSet across tasks such as `copy`, `delete`, and `jar`.

## 1. What Is a FileSet?

`FileSet` is an Ant data type used to describe a collection of files selected from a root directory. A FileSet typically has:

- `dir`: the root directory to scan.
- `includes`: name or path patterns to include.
- `excludes`: name or path patterns to exclude.
- Nested selectors to filter more deeply by each item's attributes.

For example, selecting all Java files in the `src` directory:

```xml
<fileset dir="src">
    <include name="**/*.java" />
</fileset>
```

This FileSet describes files with the `.java` extension in `src` and its subdirectories. It does not perform copying or compiling on its own; the task consuming the FileSet decides what to do with the selected files.

Example using a FileSet with the `<copy>` task:

```xml
<copy todir="build/classes">
    <fileset dir="src">
        <include name="**/*.properties" />
    </fileset>
</copy>
```

The `copy` task copies the files selected by the FileSet to the `build/classes` directory.

## 2. Selecting Files by Name and Extension

### 2.1. Using `include` and `exclude`

Ant uses path patterns to include or exclude files. Patterns can be declared via the `includes` and `excludes` attributes, or via nested `<include>` and `<exclude>` elements.

```xml
<fileset dir="src"
         includes="**/*.java"
         excludes="**/test/**,**/generated/**" />
```

Equivalent to the nested declaration:

```xml
<fileset dir="src">
    <include name="**/*.java" />
    <exclude name="**/test/**" />
    <exclude name="**/generated/**" />
</fileset>
```

In this example, Ant selects `.java` files, then removes files located inside `test` or `generated` directories at any level beneath the root directory.

### 2.2. Wildcards in Ant Patterns

Ant uses three common forms of wildcards:

| Pattern | Meaning | Example |
|---|---|---|
| `*` | Matches zero or more characters in a path component without crossing directory separators. | `*.java` matches `Hello.java`. |
| `?` | Matches exactly one character in a path component. | `Test?.java` matches `Test1.java`, `TestA.java`. |
| `**` | Matches zero or more directory levels. | `**/*.java` matches Java files in the root directory or subdirectories. |

Example with a directory layout:

```text
src/
├── Main.java
├── util/
│   └── StringHelper.java
└── test/
    └── MainTest.java
```

The patterns produce the following results:

| Pattern | Matching Files |
|---|---|
| `*.java` | `Main.java` directly in the root `src` directory. |
| `**/*.java` | `Main.java`, `util/StringHelper.java`, `test/MainTest.java`. |
| `util/*.java` | `util/StringHelper.java`. |
| `**/test/**/*.java` | Java files in any `test` directory tree at any level. |
| `**/*Test.java` | Java files ending with `Test.java` at all levels. |

Patterns are evaluated relative to the FileSet's `dir` directory. Use `/` in path patterns even when the build runs on Windows; Ant processes patterns according to its own path rules.

### 2.3. Selecting Multiple File Types

Multiple extensions can be selected within the same FileSet:

```xml
<fileset dir="resources">
    <include name="**/*.properties" />
    <include name="**/*.xml" />
    <include name="**/*.yml" />
</fileset>
```

Or use the `includes` attribute with a comma- or space-separated list of patterns:

```xml
<fileset dir="resources" includes="**/*.properties,**/*.xml,**/*.yml" />
```

When a project has many files, constrain the scan scope using `dir` and appropriate patterns. This keeps the buildfile readable and prevents accidentally pulling resources into the build output.

### 2.4. Case-Insensitive Matching

By default, FileSet pattern matching is case-sensitive. You can change this with `casesensitive="false"`:

```xml
<fileset dir="resources" casesensitive="false">
    <include name="**/*.JPG" />
</fileset>
```

This declaration can match `.jpg`, `.JPG`, `.Jpg`, and other casing variations. Choose a rule appropriate for your operating system and project naming conventions; do not rely on case-sensitivity differences between filesystems.

### 2.5. Default Exclude Patterns

Ant has a default set of exclude patterns for auxiliary files that typically should not enter a build, such as version control directories or temporary editor files. FileSet enables default excludes by default.

You can explicitly enable or disable them using the `defaultexcludes` attribute:

```xml
<fileset dir="src" defaultexcludes="yes">
    <include name="**/*.java" />
</fileset>
```

Usually you should keep the default. Only use `defaultexcludes="no"` when you truly need to process files Ant normally excludes; inspect the selected file list carefully before using that FileSet for packaging or deletion.

## 3. Using the `filename` Selector

In addition to `include` and `exclude`, Ant provides the `<filename>` selector to select by name or relative path. This selector is useful when you want to place a name rule inside a selector group combined with size, modification date, or item type.

```xml
<fileset dir="src">
    <filename name="**/*Service.java" />
</fileset>
```

The `filename` selector commonly has these attributes:

| Attribute | Meaning |
|---|---|
| `name` | Name or path pattern to match. |
| `casesensitive` | Whether matching is case-sensitive. |
| `negate` | Inverts the match result; `true` selects items that do not match the pattern. |

Example selecting files that do not end with `Test.java`:

```xml
<fileset dir="src">
    <filename name="**/*Test.java" negate="true" />
</fileset>
```

For simple name rules, `include` and `exclude` are usually more concise. The `filename` selector shines when you need to combine a name rule with other selectors inside `<and>` or `<or>`.

## 4. Selecting by Item Type: File or Directory

Extensions often help identify content types, such as `.java`, `.xml`, or `.properties`, but an extension is only part of the name. The `<type>` selector checks whether a selected item is a file or a directory.

Example selecting only files:

```xml
<fileset dir="project">
    <type type="file" />
</fileset>
```

Example selecting directories:

```xml
<fileset dir="project">
    <type type="dir" />
</fileset>
```

`type` accepts `file` or `dir`. When your goal is to work with directories as distinct units, the `<dirset>` data type usually expresses that intent more clearly:

```xml
<dirset dir="project">
    <include name="**/test" />
</dirset>
```

In practice, when selecting resources to copy or package, you usually care about files. If you need to select directory trees to create output layouts or process directories, consider `dirset` and tasks that support it.

## 5. Selecting by Size with the `size` Selector

The `<size>` selector compares a file's size against a value. Syntax:

```xml
<size value="value" units="unit" when="condition" />
```

Attributes:

| Attribute | Meaning |
|---|---|
| `value` | Size value to compare against. |
| `units` | Size unit; can use bytes or units such as `K`, `M`, `G`, `T`, `P`. |
| `when` | Comparison operator: `less`, `more`, or `equal`. |

Example selecting files larger than 1 MB:

```xml
<fileset dir="logs">
    <include name="**/*.log" />
    <size value="1" units="M" when="more" />
</fileset>
```

Example selecting files smaller than 100 KB:

```xml
<fileset dir="resources">
    <size value="100" units="K" when="less" />
</fileset>
```

Example selecting files whose size is exactly 4096 bytes:

```xml
<fileset dir="data">
    <size value="4096" units="B" when="equal" />
</fileset>
```

`when="more"` and `when="less"` are strictly greater-than and less-than comparisons; they do not mean greater-than-or-equal or less-than-or-equal. If you need a size range, combine two selectors using `<and>`:

```xml
<fileset dir="uploads">
    <and>
        <size value="100" units="K" when="more" />
        <size value="5" units="M" when="less" />
    </and>
</fileset>
```

This FileSet selects files larger than 100 KB and smaller than 5 MB. Size units should be written explicitly in the buildfile so readers do not confuse bytes, kilobytes, and megabytes.

## 6. Selecting by Modification Time with the `date` Selector

Every file has a last modified time. The `<date>` selector compares that timestamp against a specified date and time threshold.

General syntax:

```xml
<date datetime="MM/dd/yyyy HH:mm a" when="before|after|equal" granularity="milliseconds" />
```

Key attributes:

| Attribute | Meaning |
|---|---|
| `datetime` | Date-time threshold to compare against. |
| `when` | Selects files with modification time `before`, `after`, or `equal` to the threshold. |
| `granularity` | Timestamp precision tolerance, in milliseconds. |

Example selecting log files modified before midnight on January 1, 2025:

```xml
<fileset dir="logs">
    <include name="**/*.log" />
    <date datetime="01/01/2025 12:00 AM" when="before" />
</fileset>
```

Example selecting files modified after that timestamp:

```xml
<fileset dir="logs">
    <date datetime="01/01/2025 12:00 AM" when="after" />
</fileset>
```

The `date` selector checks each item's modification time; it does not read file contents to determine whether the underlying data changed. Nor does it interpret relative expressions like "within the last 7 days"; you must supply a concrete date-time value. If you want a threshold that changes with build execution time, compute the appropriate timestamp value in an earlier step or configuration tool and pass it into the selector.

### 6.1. Time Precision

Filesystem timestamps can have varying precision depending on the operating system, filesystem, and how files were copied. The `granularity` attribute lets the selector apply a tolerance window in milliseconds when comparing timestamps.

If you are selecting files around a very tight timestamp boundary, consider the timestamp precision of the build environment. Avoid setting `granularity` too large if the goal is to distinguish files modified closely together in time.

### 6.2. Date-Time Format and Timezone

The `datetime` string is parsed according to the date-time format supported by Ant's `DateSelector`; examples in this lesson use the `MM/dd/yyyy HH:mm a` style. How timestamps are interpreted also depends on timezone and runtime environment settings. When building across multiple machines, standardize the time threshold and environment to avoid unexpected differences in file selection results.

## 7. Combining Multiple File Selection Conditions

When a FileSet has multiple selectors nested directly inside it, Ant combines those selectors using implicit AND logic: an item must satisfy all conditions to be selected. When you want to express different logic, use selector containers.

### 7.1. `<and>`: All Conditions Must Be True

Example selecting `.log` files larger than 1 MB and modified before a given timestamp:

```xml
<fileset dir="logs">
    <and>
        <filename name="**/*.log" />
        <type type="file" />
        <size value="1" units="M" when="more" />
        <date datetime="01/01/2025 12:00 AM" when="before" />
    </and>
</fileset>
```

A file is selected only if simultaneously:

1. Its path ends with `.log`.
2. The item is a file.
3. Its size is greater than 1 MB.
4. Its modification time is before the declared date-time threshold.

### 7.2. `<or>`: At Least One Condition Is True

Example selecting Java or XML files:

```xml
<fileset dir="src">
    <or>
        <filename name="**/*.java" />
        <filename name="**/*.xml" />
    </or>
</fileset>
```

A file is selected if it matches at least one of the two patterns.

### 7.3. `<not>`: Negating a Condition

Example selecting all files in `resources`, except files with the `.tmp` extension:

```xml
<fileset dir="resources">
    <not>
        <filename name="**/*.tmp" />
    </not>
</fileset>
```

`<not>` takes one child selector and inverts its result. For simple name exclusions, the `excludes` attribute is usually shorter; `<not>` is helpful when composing complex conditions.

### 7.4. Nesting Selector Containers

You can combine AND, OR, and NOT to express conditions clearly. Example selecting Java or XML files, but only accepting files under 2 MB:

```xml
<fileset dir="src">
    <and>
        <or>
            <filename name="**/*.java" />
            <filename name="**/*.xml" />
        </or>
        <type type="file" />
        <size value="2" units="M" when="less" />
    </and>
</fileset>
```

This structure can be read like an expression:

```text
(name is *.java OR name is *.xml)
AND is a file
AND size is less than 2 MB
```

When selectors are nested multiple levels deep, indent according to the logical structure so readers can easily see which condition groups are combined together.

## 8. Combining Include/Exclude with Selectors

`include` and `exclude` filter by path patterns. Selectors add conditions based on properties of the scanned item. When used together, a selected item must pass both the include/exclude rules and the selectors.

Example selecting `.log` files in `logs/archive`, skipping the `temporary` directory, taking only files larger than 500 KB and older than a timestamp:

```xml
<fileset dir="logs">
    <include name="archive/**/*.log" />
    <exclude name="archive/temporary/**" />
    <and>
        <type type="file" />
        <size value="500" units="K" when="more" />
        <date datetime="01/01/2025 12:00 AM" when="before" />
    </and>
</fileset>
```

The selection flow can be understood as:

1. Scan contents beneath the `logs` directory.
2. Keep paths matching `archive/**/*.log`.
3. Remove paths beneath `archive/temporary/`.
4. Check item type, size, and modification time.
5. Only items passing all conditions belong to the FileSet.

## 9. Using FileSet in Practical Tasks

A FileSet only describes a collection of files. The consuming task determines the action. A FileSet can be nested inside many different tasks if those tasks support this data type.

### 9.1. Copying Selected Files

```xml
<target name="copy-config">
    <copy todir="build/config">
        <fileset dir="config">
            <include name="**/*.properties" />
            <include name="**/*.xml" />
            <exclude name="**/*.local.*" />
        </fileset>
    </copy>
</target>
```

The `<copy>` task copies only the files selected by the FileSet. Relative paths under the root directory are normally preserved in the destination directory; if you want to flatten the structure, the `copy` task has a `flatten` attribute to change that behavior.

### 9.2. Packaging Selected Files

```xml
<target name="package-resources">
    <jar destfile="build/resources.jar">
        <fileset dir="resources">
            <include name="**/*.properties" />
            <include name="**/*.xml" />
            <exclude name="**/private/**" />
        </fileset>
    </jar>
</target>
```

The `<jar>` task creates a JAR file from the selected files. FileSet ensures only distributable resources are packaged.

### 9.3. Deleting Selected Files

```xml
<target name="clean-old-logs">
    <delete>
        <fileset dir="logs">
            <include name="**/*.log" />
            <date datetime="01/01/2025 12:00 AM" when="before" />
        </fileset>
    </delete>
</target>
```

The `<delete>` task deletes the files selected by the FileSet. Before using this filtering in a real build, test with a task that only lists or copies files to a test directory to confirm the resulting collection matches your intent. Only attach the FileSet to a delete operation after verifying it.

## 10. Declaring Reusable FileSets with `id` and `refid`

If multiple targets need the same group of files, you can declare a FileSet once with `id`, then reference it with `refid` where used:

```xml
<project name="resource-demo" default="copy-resources">
    <fileset id="web.resources" dir="web">
        <include name="**/*.html" />
        <include name="**/*.css" />
        <include name="**/*.js" />
        <exclude name="**/*.min.js" />
    </fileset>

    <target name="copy-resources">
        <copy todir="build/web">
            <fileset refid="web.resources" />
        </copy>
    </target>
</project>
```

`id` names the FileSet data type. `refid` tells the task to reuse the declared configuration. When resource selection rules change, you only need to update one place.

## 11. Choosing the Right Selector

| Need | Approach to Consider | Example |
|---|---|---|
| Select by extension or path | `include` / `exclude` | `**/*.java`, `**/generated/**` |
| Select by name pattern inside a condition group | `<filename>` | `<filename name="**/*Test.java" />` |
| Accept only files or directories | `<type>` | `<type type="file" />` |
| Select greater than, less than, or equal to a size | `<size>` | `<size value="1" units="M" when="more" />` |
| Select before or after a modification threshold | `<date>` | `<date datetime="01/01/2025 12:00 AM" when="before" />` |
| All conditions must hold | `<and>` | `.log` name AND larger than 1 MB |
| One of the conditions holds | `<or>` | `.java` OR `.xml` name |
| Invert a condition | `<not>` | Not a `.tmp` file |

There is no need to use complex selectors when `include` and `exclude` already express the requirement. Start with name patterns and only add selectors when you need to filter by other attributes or logical combinations.

## 12. Common Mistakes and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| FileSet selects no files | Wrong `dir`, non-matching path pattern, or confusing `*` with `**`. | Check the root directory, relative paths, and matching patterns. |
| Missing files with uppercase extensions | Patterns are case-sensitive by default. | Use consistent naming rules or `casesensitive="false"`. |
| Files in subdirectories are not selected | Pattern only matches the current level. | Use `**/` when searching across multiple directory levels. |
| Old files are not selected as expected | `datetime` threshold, timezone, or timestamp precision is unsuitable. | Check the date-time format, `when`, and `granularity`. |
| Files near a size threshold are wrongly selected | Wrong unit or confusing `more`/`less` with inclusive comparisons. | Specify `units` explicitly, check the comparison operator, and test with known file sizes. |
| Temporary files still appear in results | Missing `exclude` rule, or default excludes were disabled. | Add an `exclude` and check `defaultexcludes`. |
| Results differ across machines | Filesystems, casing, timestamps, or timezones differ. | Standardize naming rules, time thresholds, and build environment configuration. |
| Task does not handle directories as expected | Using `fileset` for a goal requiring directory operations. | Consider `dirset` and verify task support. |

## 13. Practice Exercise

Create the following directory structure:

```text
ant-files/
├── build.xml
├── resources/
│   ├── app.properties
│   ├── readme.txt
│   ├── old.log
│   ├── image.PNG
│   └── config/
│       ├── app.xml
│       └── local.properties
└── logs/
    ├── app.log
    └── archive/
        └── previous.log
```

Suppose you need to copy resources into `build/resources` according to these requirements:

1. Select only `.properties` and `.xml` files.
2. Do not select files inside the `config` directory.
3. Select only files smaller than 1 MB.
4. Select only files with a modification time after a given date-time threshold.

Write a `copy-selected` target using `<copy>` and `<fileset>`. Suggested structure:

```xml
<target name="copy-selected">
    <copy todir="build/resources">
        <fileset dir="resources">
            <include name="**/*.properties" />
            <include name="**/*.xml" />
            <exclude name="config/**" />
            <and>
                <type type="file" />
                <size value="1" units="M" when="less" />
                <date datetime="01/01/2025 12:00 AM" when="after" />
            </and>
        </fileset>
    </copy>
</target>
```

Continue practicing:

- Change the modification date condition from `after` to `before` and observe the selected group of files.
- Change `casesensitive` to `false` to test matching extensions with inconsistent casing.
- Use `<or>` to select `.xml` or `.txt`.
- Add `<not>` to exclude files containing a `local` suffix using an appropriate filename selector.
- Replace `<copy>` with a task that only displays or inspects the list in a test environment before applying operations that modify files.

### Self-Check Questions

1. How do the roles of `fileset` and the `<copy>` task differ?
2. What is the difference between `*` and `**` in Ant path patterns?
3. When should `<type type="file" />` be used?
4. Does `when="more"` on the `size` selector include the case where size equals `value`?
5. Which file attribute does the `date` selector compare?
6. If multiple selectors are nested directly inside a FileSet, how are the conditions combined?
7. When is it necessary to use `<or>` or `<not>` instead of only `include` and `exclude`?

### Suggested Answers

- `fileset` describes a collection of files; the `<copy>` task performs copying that collection.
- `*` matches within one path component; `**` can span multiple directory levels.
- `<type type="file" />` restricts results to files, which is useful when the scanned structure may also contain directory entries.
- `more` is strictly greater-than, excluding equality.
- `date` compares the item's last modified time against the `datetime` threshold.
- Directly nested selectors are combined with AND; use containers when different logic is needed.
- `<or>` expresses that one of several conditions is true; `<not>` inverts the result of a selector.

## Conclusion

FileSet helps describe groups of files for Ant tasks to process. `include`, `exclude`, and the `filename` selector select by name or path; `type` distinguishes files and directories; `size` filters by size; and `date` compares modification times. When multiple conditions are needed, combine selectors with `and`, `or`, and `not`. Properly scoping the root directory and verifying the file set before copying, packaging, or deleting keeps the buildfile safe and easy to maintain.
