# Default Excludes and `defaultexcludes`

When using Apache Ant to select files, you usually do not want every single file in a directory. A project may contain source code, resources to package, temporary editor files, version control data, and files generated during work. If you scan everything without filtering, a build can accidentally package Git metadata, Subversion directories, or backup files.

Ant supports **default excludes** to automatically skip certain common filenames and directories. The `defaultexcludes` attribute of `fileset` lets you enable or disable this exclusion group for a single scan. The `defaultexcludes` task allows viewing and modifying the default pattern list used by Ant.

This lesson explains how Ant selects files using patterns, common default exclude patterns, the scope of `defaultexcludes`, and how to combine them with `include`/`exclude` when packaging or copying data.

## 1. Why Are Exclude Patterns Needed?

Suppose a project has this layout:

```text
project/
├── src/
│   ├── Main.java
│   ├── config.yml
│   ├── Main.java~
│   └── .gitignore
├── .git/
│   ├── HEAD
│   └── objects/
├── build/
└── README.md
```

If a task copies everything from the root directory into a release directory, files like `Main.java~`, `.gitignore`, or the `.git/` directory are probably not content meant for the end user.

A `fileset` is commonly used to describe the input file collection:

```xml
<copy todir="dist">
    <fileset dir=".">
        <include name="**/*"/>
    </fileset>
</copy>
```

The `**/*` pattern means taking files at all levels beneath the root directory. However, Ant also applies its default exclude patterns to the `fileset` by default. As a result, familiar metadata and temporary files are skipped without having to declare every pattern in the buildfile.

Default patterns reduce repetitive configuration and prevent unwanted data from entering archives, distributions, or reports.

## 2. Patterns in Ant

Ant uses patterns relative to the `fileset` root directory. Common wildcards:

| Symbol | Meaning |
|---|---|
| `*` | Matches zero or more characters within a path component |
| `?` | Matches exactly one character within a path component |
| `**` | Matches zero or more directory levels |

Examples:

| Pattern | Matching Examples |
|---|---|
| `*.java` | `Main.java` directly in the fileset root directory |
| `**/*.java` | `Main.java`, `src/Main.java`, `src/app/Main.java` |
| `src/**` | Files and directories beneath `src` |
| `**/*.tmp` | `.tmp` files in the root directory or subdirectories |
| `**/backup/*` | Items directly inside a directory named `backup` at any level |

`**` is key when filtering directory trees. For example, `*.tmp` only describes filenames within one path level; `**/*.tmp` describes `.tmp` files at any level beneath the base directory.

In Ant, patterns are matched according to Ant `DirectoryScanner` rules, not terminal wildcard rules. Do not assume that `*` or `**` behaves identically to the `dir` command, PowerShell, or a Linux shell.

## 3. What Are Default Excludes?

**Default excludes** are a set of patterns that Ant automatically applies when scanning a `fileset` under the default configuration. They primarily aim to skip version control system metadata, temporary files created by editors, and certain OS or development tool auxiliary files.

Common examples include:

- CVS metadata directories: `CVS/` and their contents.
- Subversion metadata directories: `.svn/` and their contents.
- Git metadata directories: `.git/` and their contents.
- Mercurial or Bazaar metadata directories in Ant versions that support the corresponding patterns.
- Backup files ending with `~`.
- Lock files or temporary files created by certain editors, such as `.#...` or `#...#` patterns.
- Certain OS or tool metadata files such as `.DS_Store`, `Thumbs.db`, or `._...`, depending on the Ant version.

These are example groups, not an exhaustive, fixed list for every version. The exact list may expand across Ant versions. When you need to know exactly which patterns your current environment excludes, use the `defaultexcludes` task with the `echo` attribute.

For example:

```xml
<target name="show-default-excludes">
    <defaultexcludes echo="true"/>
</target>
```

Run:

```bash
ant show-default-excludes
```

Ant prints the active default excludes list to the log. This is more reliable than copying a list from another version's documentation and assuming the running machine has the same list.

### Default Excludes Do Not Exclude All Hidden Files

Do not interpret default excludes as "skip all files starting with a dot." Ant only skips paths matching defined patterns.

For example, `.env`, `.editorconfig`, or `.gitignore` can still be selected if neither a default pattern nor a custom pattern excludes them. Similarly, a configuration file starting with a dot is not automatically skipped simply because its name makes it a hidden file on an operating system.

If a project does not want to package a specific dot-file config, declare an `exclude` explicitly instead of assuming all hidden files are filtered out.

## 4. The `defaultexcludes` Attribute on `fileset`

`fileset` has a `defaultexcludes` attribute to decide whether to apply the default pattern set for that scan.

Common values:

| Value | Meaning |
|---|---|
| `yes` | Applies default excludes; this is the default behavior of `fileset` |
| `no` | Does not apply default exclude patterns for this fileset |

Example explicitly enabling default excludes:

```xml
<copy todir="dist">
    <fileset dir="project" defaultexcludes="yes">
        <include name="**/*"/>
    </fileset>
</copy>
```

In this example, Ant selects content matching `**/*` while skipping paths that match default excludes.

If set to `defaultexcludes="no"`:

```xml
<copy todir="dist/repository-snapshot">
    <fileset dir="project" defaultexcludes="no">
        <include name="**/*"/>
    </fileset>
</copy>
```

Ant does not automatically apply the default excludes set to this fileset. Metadata directories or backup files matching the includes can be included in the result.

This is useful in specialized tasks, such as creating a full snapshot of a directory tree for analysis. However, you should not disable default excludes for regular packaging steps without a clear reason, as the archive could end up containing `.git/`, `.svn/`, backup files, or unrelated data.

### `defaultexcludes="no"` Does Not Disable All Filtering Rules

This attribute only disables the **default excludes** group. `include` and `exclude` patterns you declare inside the `fileset` itself remain active.

For example:

```xml
<fileset dir="project" defaultexcludes="no">
    <include name="**/*"/>
    <exclude name="**/*.tmp"/>
    <exclude name="**/build/**"/>
</fileset>
```

The fileset still excludes `.tmp` files and the contents of `build` directories according to its own configuration, even though default excludes are turned off.

## 5. Combining include, exclude, and Default Excludes

These three mechanisms serve different purposes:

- `include` defines which paths are allowed to join the file set.
- `exclude` removes specific paths from the selected set.
- `defaultexcludes` enables or disables Ant's default pattern set.

For example, when packaging resources:

```xml
<target name="copy-resources">
    <mkdir dir="dist/resources"/>

    <copy todir="dist/resources">
        <fileset dir="src">
            <include name="**/*.yml"/>
            <include name="**/*.properties"/>
            <exclude name="**/local-*.yml"/>
            <exclude name="**/secret.properties"/>
        </fileset>
    </copy>
</target>
```

The fileset only collects YAML and properties files, then removes local configs and files containing sensitive data by name. Default excludes still apply because they were not disabled.

If you want to select everything while omitting a few extra patterns:

```xml
<fileset dir="src">
    <include name="**/*"/>
    <exclude name="**/*.bak"/>
    <exclude name="**/*.tmp"/>
</fileset>
```

You do not need to re-declare default patterns like `.git/**` if default excludes already handle them. Only add rules specific to your project.

## 6. The `defaultexcludes` Task

In addition to the attribute on `fileset`, Ant provides the `defaultexcludes` task to inspect and adjust the default excludes set used by file scanning operations.

The task can be used to:

- Print the current list.
- Add a pattern to the default list.
- Remove a pattern from the default list.

### Viewing the Current List

```xml
<target name="show-default-excludes">
    <defaultexcludes echo="true"/>
</target>
```

### Adding a Default Pattern

Suppose the team wants to ignore all backup files ending in `.bak` across default scans:

```xml
<target name="configure-default-excludes">
    <defaultexcludes add="**/*.bak"/>
    <defaultexcludes echo="true"/>
</target>
```

After the task adds the pattern, `fileset`s using default excludes will apply the new pattern as well. The pattern `**/*.bak` covers `.bak` files in the root directory and subdirectories.

### Removing an Added Pattern

If you no longer want to use that rule, you can remove the exact pattern that was added:

```xml
<target name="remove-custom-default-exclude">
    <defaultexcludes remove="**/*.bak"/>
</target>
```

`remove` must match a pattern currently in the list. If the pattern does not exist or is written differently from the added pattern, the operation will fail to remove the intended rule.

### Scope of Effect

The `defaultexcludes` task modifies the default excludes list of Ant's `DirectoryScanner`, so the effect can span multiple file scanning operations within the same Ant process, not just a single `fileset`. `fileset`s with `defaultexcludes="no"` still do not apply this list.

Because of this broad scope, consider execution order and place the configuration in an easily identifiable location before targets that scan files. Avoid modifying the default list between targets without clear documentation, because file selection results may depend on which target ran first.

If a rule only needs to apply to one directory or one task, an `exclude` inside that `fileset` itself is usually easier to understand and has less impact than changing global default excludes for the process.

## 7. Example: Packaging Sources While Omitting Metadata and Temporary Files

Suppose a project looks like:

```text
sample/
├── src/
│   ├── Main.java
│   ├── Main.java~
│   ├── config/
│   │   └── app.yml
│   └── .git/
├── .git/
└── build.xml
```

To create an archive containing source code and required configuration, you can use:

```xml
<project name="source-package" default="package-source">

    <target name="package-source">
        <mkdir dir="dist"/>

        <zip destfile="dist/source.zip">
            <fileset dir=".">
                <include name="src/**"/>
                <include name="build.xml"/>
                <exclude name="src/**/*.tmp"/>
            </fileset>
        </zip>
    </target>

</project>
```

In this example:

1. `include` restricts content to `src/` and `build.xml`.
2. Default excludes further remove metadata and temporary files matching the default list.
3. `exclude` adds a project-specific rule to omit `.tmp` files in sources.
4. The `zip` task packages only the files belonging to the selected set.

If you change the `fileset` to `defaultexcludes="no"`, metadata directories could slip into the archive if they fall under the include scope. Therefore, only disable default excludes when you genuinely want to collect those paths and have determined what replacement patterns to apply.

## 8. Example: One Fileset Retains Metadata While Another Uses Defaults

Sometimes the same build requires two different policies. For instance, a product packaging target needs to exclude metadata, while a repository analysis target needs to collect the full directory tree.

```xml
<project name="different-scan-policies" default="package">

    <target name="package">
        <zip destfile="dist/application.zip">
            <fileset dir="project" defaultexcludes="yes">
                <include name="src/**"/>
                <include name="README.md"/>
            </fileset>
        </zip>
    </target>

    <target name="snapshot">
        <zip destfile="dist/full-snapshot.zip">
            <fileset dir="project" defaultexcludes="no">
                <include name="**/*"/>
            </fileset>
        </zip>
    </target>

</project>
```

The two targets use different policies:

- `package` uses default excludes to keep the release archive clean.
- `snapshot` disables default excludes to scan all included content.

The `snapshot` target can produce a large archive containing internal data as well. Before using it in CI or sharing the artifact, decide explicitly whether repository metadata and hidden files should be retained.

## 9. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| Default excludes filter out all hidden files | Only patterns present in the list are automatically excluded |
| `defaultexcludes="no"` disables all excludes | It only disables default excludes; custom `include` and `exclude` rules remain active |
| Disabling default excludes only affects one pattern | It allows all paths matching default patterns to participate in scanning, unless another rule excludes them |
| The default excludes list is identical across all Ant versions | The list can change; use `echo` to inspect the active version |
| The `defaultexcludes` task only affects the fileset next to it | The task modifies the list used by `DirectoryScanner`, so its scope is broader than one fileset |
| `.gitignore` is always excluded alongside `.git/` | Directory metadata and config files have separate patterns; do not assume one pattern covers all related files |
| `exclude` and default excludes are the same mechanism | `exclude` is declared by the buildfile; default excludes are Ant's built-in default pattern set |

### Why Should Buildfiles Limit Modifying Default Excludes?

Default excludes represent a shared policy ensuring consistent behavior across file scanning tasks. If targets continually add or remove patterns, it becomes difficult for readers to tell what a `fileset` actually selects. A change in an earlier target can affect later targets.

When you only need to exclude a specific group of files in one step, declare `exclude` directly inside the fileset. Only modify default excludes when the team wants that rule to become a global policy for multiple scans across the build.

## 10. Diagnosing Missing or Unwanted Files

If a file does not appear in an archive or output, check:

1. Is the file located beneath the fileset's `dir`?
2. Does the `include` pattern match the file's relative path?
3. Is the file removed by a custom `exclude` pattern?
4. Does the file or a parent directory match default excludes?
5. Does the fileset have `defaultexcludes="no"` set?
6. Did a `defaultexcludes` task modify the default list earlier in the build?

If metadata or temporary files unexpectedly appear in an archive, check whether the fileset disabled default excludes and whether it uses a broad include pattern such as `**/*`.

Ways to inspect:

```xml
<target name="inspect-default-excludes">
    <defaultexcludes echo="true"/>
</target>
```

You can create a temporary target to list the files selected by a fileset using `pathconvert` or a task suited to the build's purpose, though for routine checks it is better to rely on the scanning task's logs and narrow patterns to identify the exact source of each file.

When verifying a specific pattern, test against a small directory tree containing one matching file, one non-matching file, and one file in a subdirectory. This helps separate pattern mistakes from default exclude behavior.

## 11. Key Takeaways

- Default excludes are patterns Ant automatically applies to skip version control metadata, temporary files, and certain common auxiliary files.
- The exact list depends on the Ant version; use `<defaultexcludes echo="true"/>` to inspect the active list.
- `fileset` applies default excludes by default; `defaultexcludes="no"` turns them off for that fileset.
- Disabling default excludes does not disable custom `include` and `exclude` rules.
- The `defaultexcludes` task can add, remove, or print default patterns; modifying the list has a broad effect on scans within the Ant process.
- Prefer local `exclude` when a rule applies to only one fileset; only alter default excludes when you want a shared global policy.
- Always inspect archive contents when changing file scanning patterns, especially for packaging or artifact-sharing steps.

When designing a `fileset`, clearly specify the content to collect, custom patterns to exclude, and whether default excludes should apply. Properly understanding `defaultexcludes` keeps builds from packaging metadata and temporary files while still letting specialized tasks scan entire directory trees intentionally.
