# Case Sensitivity and Symbolic Link Handling

In Apache Ant, file selection is typically described using a **FileSet** element. A file set defines a root directory, path patterns to include, and patterns to exclude. When a build runs across multiple operating systems or works with directories containing symbolic links, two settings need to be clearly understood: **case sensitivity** (**casesensitive**) and **symbolic link traversal** (**followsymlinks**).

These two settings directly affect which files tasks such as **copy**, **delete**, **zip**, or **jar** receive. Without intentional configuration, the same buildfile can select different file sets across Windows, macOS, and Linux machines, or across workspaces with different link layouts.

## 1. Ant Selects Files Using Patterns

A **fileset** defines a collection of files relative to a root directory:

~~~xml
<fileset dir="src">
    <include name="**/*.java"/>
    <exclude name="**/generated/**"/>
</fileset>
~~~

In this example:

- **dir="src"** is the root directory for Ant to scan.
- **include** selects files whose paths match the pattern.
- **exclude** removes unwanted paths from the result set.
- Patterns are matched against paths relative to the fileset's root directory.

Ant supports common wildcards:

| Pattern | Meaning |
|---|---|
| <code>*</code> | Matches zero or more characters within a single path level without crossing directory separators |
| <code>?</code> | Matches exactly one character within a single path level |
| <code>**</code> | Matches zero or more directory levels |
| <code>**/*.java</code> | Matches Java files in the root directory or any subdirectory |
| <code>src/**/test-*.xml</code> | Matches XML files starting with **test-** beneath the **src** directory tree |

For example, with this structure:

~~~text
project/
└── src/
    ├── Main.java
    ├── README.md
    └── test/
        ├── UserTest.java
        └── test-config.xml
~~~

The pattern <code>**/*.java</code> selects **Main.java** and **test/UserTest.java**. The pattern <code>**/test-*.xml</code> selects **test/test-config.xml**.

Patterns can be written directly in the **includes**/**excludes** attributes or declared individually using nested elements. The nested approach is usually easier to read and maintain when there are multiple conditions:

~~~xml
<fileset dir="src">
    <include name="**/*.java"/>
    <include name="**/*.properties"/>
    <exclude name="**/generated/**"/>
    <exclude name="**/*Test.java"/>
</fileset>
~~~

If a path matches both an include and an exclude, the exclude rule removes that path from the result. This lets you select broadly first and then filter out unnecessary groups.

## 2. Case Sensitivity with `casesensitive`

The **casesensitive** attribute of **fileset** determines whether Ant's matching of path names against include/exclude patterns is case-sensitive.

The default value is **true**:

~~~xml
<fileset dir="docs" casesensitive="true">
    <include name="**/*.md"/>
</fileset>
~~~

With this configuration, the pattern <code>**/*.md</code> is matched with exact casing. A file named **guide.md** matches, while **Guide.MD** does not match the pattern above if the scanned name uses different casing.

If you set **casesensitive="false"**, Ant matches case-insensitively:

~~~xml
<fileset dir="docs" casesensitive="false">
    <include name="**/*.md"/>
</fileset>
~~~

In that case, names such as **guide.md**, **Guide.MD**, or **GUIDE.Md** can all match the pattern.

### Impact of Operating Systems and Filesystems

Two layers should be distinguished:

1. **Filesystem** governs how the operating system looks up file and directory names.
2. **Ant pattern matching** governs whether include/exclude patterns match case-sensitively.

Common filesystems do not behave identically:

| Common Environment | Typical Filename Behavior |
|---|---|
| Windows with NTFS (default configuration) | Lookups are typically case-insensitive, while preserving case |
| Linux with ext4 and many Unix filesystems | Case-sensitive |
| macOS with default APFS on many machines | Typically case-insensitive |
| macOS with a case-sensitive formatted volume | Case-sensitive |

These are typical behaviors, not guarantees for every machine: volume configurations, filesystems, and tools can differ.

For example, a repository might contain a file named **Readme.MD**. On a case-sensitive filesystem, the pattern <code>**/*.md</code> with **casesensitive="true"** will not match that name. On another machine, developers might not notice the issue if they always create lowercase filenames.

Setting **casesensitive="false"** makes Ant's matching rules less dependent on casing:

~~~xml
<copy todir="build/docs">
    <fileset dir="docs" casesensitive="false">
        <include name="**/*.md"/>
    </fileset>
</copy>
~~~

However, this setting **does not change the filesystem's capabilities**. It does not allow Windows to store two distinct files differing only by case in the same directory if the filesystem does not support it, nor does it rename the selected files. When copying or packaging, the actual casing is still taken from the source path.

### When to Use true or false?

Use **casesensitive="true"** when project filename conventions require exact matching, or when distinguishing names like **Config.xml** and **config.xml** is meaningful.

Use **casesensitive="false"** when patterns are designed to select by extension or naming rules independent of casing, such as selecting all Markdown documents or all image files regardless of uppercase letters in the extension.

What matters is using the same rule in builds running on local machines and CI. Otherwise, certain files might be packaged on one machine but skipped on another.

## 3. Include, Exclude, and Case Sensitivity

Case sensitivity applies to matching both include and exclude patterns. Therefore, consider both groups when configuring.

~~~xml
<fileset dir="src" casesensitive="false">
    <include name="**/*.JAVA"/>
    <exclude name="**/generated/**"/>
    <exclude name="**/*test.java"/>
</fileset>
~~~

With **casesensitive="false"**:

- Both **Main.java** and **Main.JAVA** can match the include <code>**/*.JAVA</code>.
- **UserTest.java** can match the exclude <code>**/*test.java</code>.
- Files inside a **generated** directory are excluded even if the actual directory name uses different casing.

If **casesensitive="true"** is set, every pattern must match the exact casing of the scanned paths.

You can select by extension case-insensitively while excluding test files:

~~~xml
<fileset dir="src" casesensitive="false">
    <include name="**/*.java"/>
    <exclude name="**/*test.java"/>
    <exclude name="**/generated/**"/>
</fileset>
~~~

When exact naming rules are required, keep **casesensitive="true"** and write patterns strictly matching the repository's naming convention. Do not enable case-insensitive matching mechanically if a project intentionally distinguishes two names solely by case.

## 4. What Is a Symbolic Link?

A symbolic link (symlink) is a filesystem entry pointing to another file or directory. It has a name and location in the directory tree, while the actual content resides at the target referenced by the link.

Example on Linux or macOS:

~~~bash
ln -s ../shared/config config-link
~~~

The layout might look like this:

~~~text
project/
├── build.xml
├── src/
│   └── Main.java
├── shared/
│   └── config/
│       └── app.properties
└── config-link -> ../shared/config
~~~

The **config-link** directory is a link to **shared/config**. When a tool follows the link, it can see **app.properties** via the path **config-link/app.properties**.

Symlinks are useful when multiple projects share a resource directory or when you want a stable name pointing to a location managed elsewhere. However, during a build process, automatically following symlinks can also cause Ant to scan additional data outside the project directory, enter unexpected directory trees, or encounter cyclic structures.

## 5. Controlling Symlink Traversal with `followsymlinks`

The **followsymlinks** attribute of **fileset** determines whether Ant follows symbolic links when scanning directories. The default value is **true**.

~~~xml
<fileset dir="src" followsymlinks="true">
    <include name="**/*.java"/>
</fileset>
~~~

With this default, Ant can follow symbolic links during scanning and select content at the link target if it matches the pattern.

To avoid following symlinks, set **followsymlinks="false"**:

~~~xml
<fileset dir="src" followsymlinks="false">
    <include name="**/*.java"/>
</fileset>
~~~

In that case, Ant does not descend into directories through symbolic links and does not include linked items in the scanned file set per FileSet's follow-link behavior. A real file or directory at the target location can still be selected if it lies within a directory tree scanned directly via a normal path.

### Example with copy

Suppose the **src** directory contains a symlink **shared** pointing to a shared resource directory. If you only want to copy files within the real directory tree of **src**, you can write:

~~~xml
<copy todir="build/resources">
    <fileset dir="src"
             includes="**/*.properties"
             followsymlinks="false"/>
</copy>
~~~

If you want Ant to follow the link to collect shared resources, you can explicitly set:

~~~xml
<copy todir="build/resources">
    <fileset dir="src"
             includes="**/*.properties"
             followsymlinks="true"/>
</copy>
~~~

Explicitly specify the value in the buildfile whenever symlink behavior affects artifact contents. This helps readers recognize the decision rather than relying on Ant's default.

## 6. Symlinks Can Alter the Scope of Build Data

A link inside a source directory can point outside the fileset's root directory:

~~~text
workspace/
├── project/
│   └── src/
│       ├── Main.java
│       └── private-data -> ../../shared-private/
└── shared-private/
    └── credentials.properties
~~~

If a FileSet follows symlinks and a pattern selects all properties files, content at the link target can slip into the data set. This can lead to:

- Accidentally packaging configuration files or private data into a JAR/ZIP.
- Packaging large files outside the project's scope.
- Builds depending on a directory that only exists on a developer's machine.
- Different results between machines with symlinks and checkouts without symlinks.
- Scanning duplicate data or encountering link cycles in complex directory trees.

For packaging or copying release resources, if the project has no requirement to follow symlinks, consider setting **followsymlinks="false"** and declaring explicit includes/excludes.

If symlinks must be followed, control the link targets: verify that target directories lie within allowed boundaries, do not point to confidential data or directories modified outside build control, and avoid cyclic structures. Ant is not a substitute for governing the project's input sources.

## 7. Combining Case Sensitivity and `followsymlinks`

The two attributes control two independent aspects:

- **casesensitive** determines how patterns are matched against path names.
- **followsymlinks** determines whether Ant follows symbolic links during scanning.

You can combine them in the same FileSet:

~~~xml
<fileset dir="assets"
         casesensitive="false"
         followsymlinks="false">
    <include name="**/*.png"/>
    <include name="**/*.jpg"/>
    <exclude name="**/draft/**"/>
</fileset>
~~~

Meaning:

1. Find image files with PNG or JPG extensions case-insensitively.
2. Do not follow symbolic links while scanning.
3. Exclude **draft** directories at all levels, regardless of casing.
4. Only files matching an include and not excluded belong to the result set.

For example, **Logo.PNG** can be selected, **draft/old-logo.jpg** is excluded, and content behind a symlink is not scanned.

The following table summarizes the options:

| **casesensitive** | **followsymlinks** | Behavior |
|---|---|---|
| **true** | **true** | Case-sensitive pattern matching and follows symlinks |
| **false** | **true** | Case-insensitive pattern matching and follows symlinks |
| **true** | **false** | Case-sensitive pattern matching, does not follow symlinks |
| **false** | **false** | Case-insensitive pattern matching, does not follow symlinks |

## 8. Applying in Ant Tasks

FileSet does not perform copying or packaging itself. It provides a resource collection to the consuming task. Common tasks like **copy**, **delete**, **zip**, and **jar** can use FileSet to restrict data.

### Copying Resources

~~~xml
<target name="copy-assets">
    <copy todir="build/assets">
        <fileset dir="src/assets"
                 casesensitive="false"
                 followsymlinks="false">
            <include name="**/*.png"/>
            <include name="**/*.svg"/>
            <exclude name="**/draft/**"/>
        </fileset>
    </copy>
</target>
~~~

The `copy` task receives only resources matching the patterns and not inside excluded directories. Disabling symlink following prevents pulling in extra content through unexpected links.

### Packaging ZIP

~~~xml
<target name="archive-docs">
    <zip destfile="build/docs.zip">
        <fileset dir="docs"
                 casesensitive="false"
                 followsymlinks="false">
            <include name="**/*.md"/>
            <include name="**/*.png"/>
            <exclude name="**/draft/**"/>
        </fileset>
    </zip>
</target>
~~~

Here, the ZIP only contains the selected Markdown documents and PNG images. Not following symlinks keeps the content scope tied to the directly managed **docs** tree.

### Packaging JAR

~~~xml
<target name="package">
    <jar destfile="build/app.jar">
        <fileset dir="build/classes"
                 casesensitive="true"
                 followsymlinks="false">
            <include name="**/*.class"/>
            <exclude name="**/internal-test/**"/>
        </fileset>
    </jar>
</target>
~~~

For compiled classes, it is usually best to preserve exact naming rules and avoid following symlinks unless specially required. Since Java package structures are case-sensitive, selecting files by exact name helps prevent accidentally putting an incorrectly cased path into the artifact.

## 9. Platform Differences and Reproducibility Notes

A build can pass on a developer's Windows machine yet fail on Linux CI due to file selection issues:

- A pattern specifies <code>**/*.xml</code> while the repository has a file named **Config.XML**.
- A symlinked directory exists on a local machine but is not created in CI.
- A symlink points outside the workspace, and the CI machine lacks that target.
- Two files differing only by case coexist on a case-sensitive filesystem, but conflict when checked out or copied onto a case-insensitive filesystem.
- Different tasks use FileSets with inconsistent **casesensitive** or **followsymlinks** settings.

To make builds reproducible:

1. Standardize filename conventions across the repository.
2. Choose **casesensitive** explicitly rather than relying on defaults when case differences can affect outcomes.
3. Choose **followsymlinks** explicitly for copy, archive, and publish steps.
4. Control symlink targets and do not let builds rely on external data outside the workspace not managed by CI.
5. Use purposeful includes/excludes, avoiding overly broad patterns like <code>**/*</code> when only specific file types are needed.
6. Inspect artifacts produced in the CI environment to verify the actual set of files.

Note that **casesensitive="false"** only makes Ant's pattern matching case-insensitive; it does not rename files, alter filesystem behavior, or resolve filename collisions when moving to another OS. Similarly, **followsymlinks="false"** restricts scanning through links; it does not replace verifying files brought into the build via regular paths.

## 10. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| File present on developer machine is not selected on Linux | Pattern and filename differ in casing | Check actual filename; set **casesensitive** according to the desired convention |
| **.JPG** files skipped by pattern <code>**/*.jpg</code> | Pattern is being matched case-sensitively | Use **casesensitive="false"** if case-insensitive selection is desired |
| Resources from a linked directory are not copied | FileSet sets **followsymlinks="false"** | If linked content is genuinely needed, set **true** and control the target |
| Artifact contains external non-project data | FileSet follows a symlink pointing outside the root directory | Restrict symlinks or disable follow-link |
| Windows build hits name collision | Two paths differing only by case cannot coexist on the target filesystem | Standardize names in the repository and check before copying |
| CI lacks the same resources as local machine | Symlink or link target is not created in the CI workspace | Generate resources reproducibly or exclude links from the FileSet |
| Directory scanning is unusually slow | Overly broad pattern or traversing a large/complex symlink tree | Narrow includes/excludes and review **followsymlinks** |

## 11. Selection Guidelines

When configuring an Ant FileSet, answer two separate questions:

- Must patterns match filenames case-sensitively? If exact matching is needed, use **casesensitive="true"**; if file selection rules are independent of casing, use **false**.
- Is the build permitted to follow symbolic links? If content through links is an intentional part of the inputs, use **followsymlinks="true"**; if only the direct directory tree should be scanned, use **false**.

Both choices should be explicitly stated on the FileSets of copy, archive, or packaging tasks. That way, build results depend less on the host machine's filesystem configuration, and maintainers understand the exact scope of data Ant will process.
