# Selecting Files by Content or Change Status

In Apache Ant, `fileset` is commonly used to select files by path and filename using `include` and `exclude`. When deeper filtering is needed, Ant provides **file selectors**: selectors capable of checking file contents, modification times, sizes, or differences between source files and a reference copy.

With selectors, a target can process only the files that truly require attention. For example, you can copy configuration files containing a token that needs review, select files newer than an already released version, or package only files whose contents have changed.

## 1. Fileset and Selectors Working Together

`fileset` defines the root directory and the candidate file set. `include` and `exclude` patterns filter by relative path; selectors further inspect each candidate file against specific criteria.

```xml
<fileset dir="src">
    <include name="**/*.java"/>
    <exclude name="**/generated/**"/>
    <contains text="TODO" casesensitive="true"/>
</fileset>
```

Reading this configuration in semantic order:

1. Start from the `src` directory.
2. Consider only Java files at all directory levels.
3. Exclude files located in the `generated` directory tree.
4. Among the remaining files, select only files whose contents contain the string `TODO`.

Thus, `include` and `exclude` select by name/path, whereas `<contains>` selects by file content. If there are multiple independent selectors inside a fileset, selector conditions are combined with AND; use selector containers such as `<or>` or `<not>` when you want to express different logic.

A selector does not copy, delete, or package files on its own. It only decides which files are included in the resource collection processed by the task. Tasks such as `<copy>`, `<delete>`, `<jar>`, or `<zip>` perform the action.

## 2. Selecting Files by Content with `contains`

`<contains>` selects files containing a text string. This is a good choice when searching for files with markers, TODOs, property names, or a specific configuration snippet.

```xml
<fileset dir="src/main">
    <include name="**/*.java"/>
    <contains text="TODO" casesensitive="true"/>
</fileset>
```

Common attributes:

| Attribute | Meaning |
|---|---|
| `text` | String to search for in file contents |
| `casesensitive` | Whether matching is case-sensitive; defaults to case-sensitive |
| `ignorewhitespace` | Whether to ignore whitespace differences when comparing |

The example above selects files containing `TODO` with exact casing. If you set `casesensitive="false"`, variations like `TODO`, `Todo`, or `todo` can match.

You can use the selector inside a task:

```xml
<target name="collect-todo-files">
    <copy todir="build/review">
        <fileset dir="src/main/java">
            <include name="**/*.java"/>
            <contains text="TODO" casesensitive="false"/>
        </fileset>
    </copy>
</target>
```

When running `ant collect-todo-files`, Ant copies Java files containing the TODO marker into `build/review`, preserving the relative directory structure of the source set.

`contains` reads file contents, so apply it to text files with an appropriate encoding. Do not use it to filter images, JARs, or binary files. With very large files or a large number of files, reading contents to inspect them can be slower than filtering by filename.

## 3. Selecting Files by Modification Time with `date`

`<date>` selects files based on their last modified time. This selector is useful when processing files updated after a given point in time, or scoping a review pass by date.

```xml
<fileset dir="src/main/resources">
    <include name="**/*"/>
    <date datetime="01/01/2025 00:00 AM" when="after"/>
</fileset>
```

The `datetime` attribute specifies the time threshold to compare against. `when` indicates the desired relation, typically `before`, `after`, or `equal`. Ant also supports `granularity` to account for filesystem timestamp precision; this is useful when comparing files across operating systems or environments with different time resolutions.

Example selecting files modified before a threshold:

```xml
<fileset dir="incoming">
    <include name="**/*.csv"/>
    <date datetime="01/01/2025 00:00 AM" when="before"/>
</fileset>
```

`date` only inspects a file's timestamp. It does not read contents to determine whether an actual change occurred. If a file's timestamp is touched while its contents remain unchanged, the selector may still treat it as newer than the threshold. Conversely, if contents change while the timestamp is preserved, the selector may miss it.

The date-time string format must match Ant's parsing rules. In build environments spanning multiple locales, standardize the format and timezone of the threshold so results do not depend on machine settings.

## 4. Selecting Files by Size with `size`

`<size>` selects files based on byte size. This selector is useful when finding large files, skipping empty files, or bounding inputs to a processing step.

```xml
<fileset dir="uploads">
    <include name="**/*"/>
    <size value="10" units="M" when="more"/>
</fileset>
```

This example selects files larger than 10 MB according to the units supported by the selector. Key attributes:

- `value`: size threshold.
- `units`: unit such as bytes, kilobytes, megabytes, or larger units as supported by Ant.
- `when`: selects files whose size is `less`, `equal`, or `more` relative to the threshold.

File size is metadata and does not indicate whether contents have changed. A file can keep the same size while its contents change; conversely, a file can be larger without having been recently edited.

## 5. Selecting Files Newer Than Their Counterparts with `depend`

`<depend>` compares files in a source fileset against corresponding files in a target directory. The selector picks a source file when its counterpart does not exist or when the source file is newer than the target file by timestamp, taking `granularity` into account.

```xml
<fileset dir="src/resources">
    <include name="**/*"/>
    <depend targetdir="build/resources"/>
</fileset>
```

Suppose both directories share the same relative structure:

```text
src/resources/
├── app.properties
└── messages.properties

build/resources/
├── app.properties
└── messages.properties
```

If `app.properties` in source is newer than its counterpart in `build/resources`, the source file is selected. If `messages.properties` has not changed and the target already exists with a newer or equal timestamp within the considered resolution, it is not selected.

`depend` is useful in incremental resource copy steps:

```xml
<target name="copy-changed-resources">
    <copy todir="build/resources">
        <fileset dir="src/resources">
            <include name="**/*"/>
            <depend targetdir="build/resources"/>
        </fileset>
    </copy>
</target>
```

The `copy` task receives only files picked by the selector. New source files or those newer than the target will be copied. Make sure source and target path structures match; if filenames are transformed during the build, configure an appropriate mapper on the task and check the selector's mapping capability.

Because `depend` relies on modification times, it is not a content comparison. If you need to detect content differences even when timestamps do not reflect changes, check the `different` selector.

## 6. Selecting Files Differing in Content from a Reference Copy with `different`

`<different>` selects a file when the corresponding file in another directory is not identical to the source file. It is suitable when synchronizing content or copying only files that differ from a baseline.

```xml
<fileset dir="src/config">
    <include name="**/*.properties"/>
    <different targetdir="release/config" ignoreFileTimes="true"/>
</fileset>
```

`targetdir` is the directory containing the files used as reference copies. `ignoreFileTimes="true"` tells it to ignore timestamp differences and focus on file content. With that, a file having a different timestamp but identical content bytes is not treated as different solely due to modification time.

Example:

```text
src/config/app.properties       Content: mode=prod
release/config/app.properties   Content: mode=dev
```

The source file is selected because its content differs from the corresponding file in `release/config`. If both files have identical contents, the selector does not select the file merely for a timestamp difference when `ignoreFileTimes` is enabled.

You can use this selector with the `copy` task:

```xml
<target name="sync-config">
    <copy todir="release/config">
        <fileset dir="src/config">
            <include name="**/*.properties"/>
            <different targetdir="release/config" ignoreFileTimes="true"/>
        </fileset>
    </copy>
</target>
```

If the corresponding file does not yet exist in target, the source file is considered different and selected for copying. `different` may have to read/compare file contents, so its cost can be higher than timestamp checks. Choose the selector based on the exact requirement of the build step.

## 7. Selecting Files Changed Since the Previous Run with `modified`

`<modified>` is a selector for cases where you need to know whether a file changed compared to a previous check. It uses a cache to store file fingerprints, such as checksum or digest information, and compares against them on subsequent runs.

```xml
<fileset dir="src/main/resources">
    <include name="**/*"/>
    <modified/>
</fileset>
```

On the first run when no cache exists yet, Ant has no baseline to compare against, so new files are recorded as initial data. On later runs, the selector can recognize files that changed relative to the stored information.

In real builds, pay attention to the modified selector's cache configuration. The cache should live in a stable location across runs if the goal is detecting changes across multiple builds. Do not store the cache inside an output directory wiped by `clean` if you want to keep history. Conversely, if the cache is recreated from scratch on every run, the selector loses the ability to compare against the previous run.

Example configuring a dedicated cache file through selector parameters:

```xml
<fileset dir="src/main/resources">
    <include name="**/*"/>
    <modified>
        <param name="cache.cachefile" value="${basedir}/.ant/modified-cache.properties"/>
    </modified>
</fileset>
```

The `.ant` directory needs to exist or be prepared beforehand if the cache configuration expects the parent path to exist. Choose a separate cache per project or dataset, and avoid letting independent builds overwrite the same cache file.

`modified` differs from `different` in its comparison baseline:

- `different` compares the current file with a corresponding file in a reference directory.
- `modified` compares the current file with a fingerprint stored in a cache from the previous check.
- `depend` compares the source file's timestamp with the corresponding file in a target directory.

Because the cache is part of build state, protect it from concurrent writes by multiple processes and consider how to persist the cache in CI if jobs run on ephemeral machines.

## 8. Combining Selectors with `and`, `or`, and `not`

When a file must satisfy multiple conditions or only needs to satisfy one of several conditions, use selector containers to express the logic clearly.

### 8.1. AND: All Conditions Must Be True

Example selecting Java files that both contain `TODO` and were modified after a timestamp:

```xml
<fileset dir="src/main/java">
    <include name="**/*.java"/>
    <and>
        <contains text="TODO" casesensitive="false"/>
        <date datetime="01/01/2025 00:00 AM" when="after"/>
    </and>
</fileset>
```

Only files satisfying both conditions are selected. If a file contains TODO but is older than the date threshold, it is not selected.

### 8.2. OR: Only One Condition Needs to Be True

Example selecting files containing either the `TODO` or `FIXME` marker:

```xml
<fileset dir="src">
    <include name="**/*.java"/>
    <or>
        <contains text="TODO" casesensitive="false"/>
        <contains text="FIXME" casesensitive="false"/>
    </or>
</fileset>
```

A file having either marker is selected. If a file contains both markers, it still appears only once in the resource collection.

### 8.3. NOT: Inverting the Result of a Selector

Example selecting configuration files that do not contain the token `LOCAL_ONLY`:

```xml
<fileset dir="config">
    <include name="**/*.properties"/>
    <not>
        <contains text="LOCAL_ONLY"/>
    </not>
</fileset>
```

`<not>` takes one child selector and inverts its result. Use explicit logical grouping with containers when an expression has multiple conditions, so readers do not have to infer how scattered XML elements combine.

## 9. Distinguishing Selectors by Change Status

The following selectors serve related purposes but use different kinds of information:

| Selector | Comparison Data | Selects File When |
|---|---|---|
| `date` | File timestamp and a time threshold | File is before/after/equal to threshold per `when` |
| `depend` | Source file timestamp and counterpart in `targetdir` | Source file is newer or target file does not exist |
| `different` | Source file and counterpart in `targetdir` | The two files differ according to comparison configuration |
| `modified` | File content/fingerprint and cache from prior run | File changed compared to stored state |
| `size` | File size and a threshold | Size is less than, equal to, or greater than threshold |
| `contains` | File content and search string | File contains the specified string |

Choose the selector according to the question you need to answer:

- "Does the file contain this string?" → `contains`.
- "Was the file modified after what date?" → `date`.
- "Is the source file newer than the destination copy?" → `depend`.
- "Does the file content differ from the release copy?" → `different`.
- "Did the file change since the last build?" → `modified`.
- "Is the file larger than a threshold?" → `size`.

Do not replace every check with `date`. Timestamps can change during copying, checking out from version control, or extracting archives. When the requirement is content comparison, use a selector with content or checksum comparison.

## 10. A Combined Example: Copying Configuration Files That Need Updating

Suppose a project has this layout:

```text
project/
├── build.xml
├── src/main/resources/
│   ├── app.properties
│   ├── database.properties
│   └── local.properties
├── release/config/
└── build/review/
```

We want to copy properties files containing `endpoint=`, omit local files, and copy only when they differ from the release copy:

```xml
<project name="config-sync" default="sync-config" basedir=".">
    <property name="source.config" location="${basedir}/src/main/resources"/>
    <property name="release.config" location="${basedir}/release/config"/>

    <target name="init">
        <mkdir dir="${release.config}"/>
        <mkdir dir="${basedir}/build/review"/>
    </target>

    <target name="sync-config" depends="init">
        <copy todir="${release.config}">
            <fileset dir="${source.config}">
                <include name="**/*.properties"/>
                <exclude name="**/local.properties"/>
                <contains text="endpoint=" casesensitive="false"/>
                <different targetdir="${release.config}" ignoreFileTimes="true"/>
            </fileset>
        </copy>
    </target>
</project>
```

In this example, the fileset restricts inputs by name, excludes the local file, checks contents, and compares against the release copy. Only files that both contain `endpoint=` and differ from the counterpart in `release/config` are copied.

If the config file does not exist in `release/config`, the `different` selector treats it as needing inclusion. If the files have identical contents, the selector skips it even if timestamps differ because `ignoreFileTimes` is enabled.

Note: the `init` target creates the release directory before copying. If the build has another step that deletes the release directory, make sure it does not run after `init` and before the selector compares.

## 11. Performance and Stability Notes

The more data a selector must read or compare, the higher the file selection cost. Filtering by name using `include`/`exclude` is generally cheaper than reading contents with `contains` or comparing contents with `different`.

Some practical guidelines:

1. Narrow the candidate set using `include` and `exclude` before applying content-reading selectors.
2. Choose `depend` when you only need to check whether source files are newer than corresponding outputs by timestamp.
3. Choose `different` when content comparison against a reference directory is required.
4. Choose `modified` when you need to track changes across multiple runs and can maintain a cache.
5. Place the cache in a location with an appropriate lifecycle; do not let `clean` delete the cache if cross-build comparison is needed.
6. Avoid having concurrent builds write to the same cache file if the cache mechanism is not designed for concurrent access.
7. Test selectors against a small set of files and inspect the selected list before using them for deletion or release steps.

For destructive operations like `<delete>`, start by using the same fileset in a task that only prints the file list or copies to a temporary directory to verify scope. Only put the selector into the delete step once you understand the exact set of files it selects.

## 12. Practice Exercises

1. Create a `src/messages` directory containing several `.properties` files, where only a few contain the string `TODO`.
2. Use `contains` to copy only the files with TODO into `build/review`.
3. Add `date` to select only files modified after a given threshold.
4. Create a copy directory `release/messages`, modify the contents of one file, and use `different` to select the differing file.
5. Use `depend` to select only source files newer than destination copies.
6. Use `modified` with a cache across two runs: the first builds the baseline, then edit one file and observe selection results.
7. Combine `contains` and `date` inside `<and>`, then switch to `<or>` and compare the selected sets.
8. Write a target that copies the selected files and explain which selector checks names, which checks content, and which compares state.

Upon completion, learners should be able to choose the right selector for each need and understand that selectors only filter the input file collection. Tasks remain the components that copy, package, delete, or process the selected files.
