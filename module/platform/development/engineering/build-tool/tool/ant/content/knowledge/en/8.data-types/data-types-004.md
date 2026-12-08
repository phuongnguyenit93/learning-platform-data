# FileList and File Sets with Explicit Lists and Order

In a build process, sometimes we need to grab all Java files in a directory using a pattern like `**/*.java`. Other times, we only want to process a known list of files in the exact order specified by the buildfile author. These two needs are different: the first fits `FileSet`, while the second is the primary purpose of **FileList** in Apache Ant.

`FileList` is an Ant data type used to represent an explicitly named list of files. This list is tied to a base directory, preserves the declared order of filenames, and can contain files that do not currently exist. As a result, a buildfile can precisely describe the inputs to process, even if some inputs will be generated in a later step or need to be checked by another task.

## 1. What is FileList?

`FileList` is an Ant data type and also a resource collection: it supplies a list of file resources to tasks that support this data type. Instead of scanning a directory and matching files by pattern, the buildfile author explicitly names each file to include in the list.

Example:

```xml
<filelist
    id="document.files"
    dir="${docs.src}"
    files="introduction.xml,architecture.xml,api.xml"/>
```

The list above represents three paths relative to the `${docs.src}` directory:

1. `introduction.xml`
2. `architecture.xml`
3. `api.xml`

The order in the list is the exact order in which FileList provides files to the consuming task. FileList does not search for any additional files in the directory and does not re-sort the list alphabetically.

An important characteristic is that filenames can be declared even if the files do not exist yet. FileList records the requested list of names; it does not create files itself and does not guarantee that the task using the list can handle a missing file. How the consuming task reacts to a nonexistent resource depends on that task.

## 2. Declaring a FileList

FileList is typically declared with the `<filelist>` element using the following attributes:

| Attribute | Meaning | Required |
|---|---|---|
| `dir` | Base directory for resolving the files in the list | Yes |
| `files` | List of filenames, separated by commas or whitespace | Yes, unless `<file>` child elements are used |
| `id` | Identifier name to reference the FileList elsewhere | No |
| `refid` | Reference to a previously declared FileList | No; when used, do not declare other attributes or child elements |

Example declaration using `dir` and `files`:

```xml
<filelist
    id="release.inputs"
    dir="release/metadata"
    files="version.txt,manifest.xml,checksum.sha256"/>
```

`dir` specifies the base directory; the names in `files` are interpreted relative to this directory. For example, `version.txt` represents the file `release/metadata/version.txt` if the project's working directory is structured as shown in the example.

### 2.1. Comma-separated list

Multiple filenames can be declared on a single line, separated by commas:

```xml
<filelist dir="config" files="app.properties,logging.properties,feature.properties"/>
```

Ant receives the list in the order written: `app.properties`, then `logging.properties`, then `feature.properties`.

### 2.2. Whitespace- or newline-separated list

The list can also be formatted across multiple lines:

```xml
<filelist dir="docs" files="
    overview.xml
    installation.xml
    configuration.xml
    troubleshooting.xml"/>
```

Multi-line formatting makes the buildfile easier to read when there are many inputs. Whitespace and commas are separators in the `files` attribute; therefore, this syntax is not suitable for filenames containing spaces or commas.

### 2.3. Using the `<file>` child element

Since Apache Ant 1.6.2, FileList supports the `<file name="..."/>` child element. This allows declaring filenames that contain spaces or commas without being split into multiple entries.

```xml
<filelist dir="release/notes">
    <file name="Release Notes, Q4.txt"/>
    <file name="Migration Guide v2.txt"/>
    <file name="Known Issues.txt"/>
</filelist>
```

The list is constructed in the order the child elements are written. When filenames contain commas or spaces, use `<file>` instead of the `files` attribute.

### 2.4. Referencing a FileList with refid

If the same list is used across multiple tasks, you can declare it once with `id` and then reference it with `refid`:

```xml
<filelist
    id="ordered.docs"
    dir="docs/source"
    files="overview.xml,architecture.xml,reference.xml"/>

<target name="print-docs">
    <concat>
        <filelist refid="ordered.docs"/>
    </concat>
</target>
```

When using `refid`, the FileList element only references the previously defined list. Do not combine `refid` with `dir`, `files`, or other child elements on the same referencing element.

## 3. How does FileList preserve explicit order?

The standout feature of FileList is that the list is defined according to the buildfile author's intent. For example:

```xml
<filelist dir="docs/chapters" files="01-intro.xml,02-install.xml,03-config.xml,04-deploy.xml"/>
```

The list has the order:

```text
docs/chapters/01-intro.xml
        ↓
docs/chapters/02-install.xml
        ↓
docs/chapters/03-config.xml
        ↓
docs/chapters/04-deploy.xml
```

This order matters when a task needs to process content sequentially, such as concatenating chapters into a single document, creating an ordered classpath, or invoking sub-builds according to a chosen list.

FileList does not sort alphabetically. If you want to change the order, change the order in which the filenames are declared. This makes the buildfile's intent directly visible and easy to inspect in code review.

### 3.1. Example: concatenating documentation in order

Suppose the release documentation consists of these parts:

```text
docs/
└── chapters/
    ├── 01-introduction.xml
    ├── 02-architecture.xml
    ├── 03-installation.xml
    └── 04-operations.xml
```

We want to create a `manual.xml` file with content ordered sequentially from introduction, architecture, installation, to operations. We can use the `concat` task combined with FileList:

```xml
<target name="assemble-manual">
    <concat destfile="build/manual.xml" encoding="UTF-8">
        <filelist
            dir="docs/chapters"
            files="01-introduction.xml,02-architecture.xml,03-installation.xml,04-operations.xml"/>
    </concat>
</target>
```

The `concat` task reads the resources in the order provided by FileList and joins them into the destination file. If an input file does not yet exist, FileList can still represent that name, but `concat` needs to read the content so the run may fail. Ensure the files to be read have been created before the `assemble-manual` target runs.

### 3.2. Order in classpaths

Some tasks require a classpath, such as `javac`. When a classpath consists of multiple libraries, order can affect which class is found first if multiple JARs contain the same class name. FileList can be used to declare library order explicitly:

```xml
<path id="compile.classpath">
    <filelist
        dir="lib"
        files="core-api.jar,logging-adapter.jar,legacy-compat.jar"/>
</path>

<target name="compile">
    <javac srcdir="src/main/java" destdir="build/classes">
        <classpath refid="compile.classpath"/>
    </javac>
</target>
```

In this example, FileList provides the JARs in the listed order. The `<path>` element combines the resource list into a path; the `javac` task receives the path via `classpath refid`. When library order matters for how the compiler resolves classes, an explicit list helps readers see and control that order.

## 4. Distinguishing FileList and FileSet

Both `FileList` and `FileSet` can supply a list of files to a task, but how they determine the members of the list differs.

| Criterion | FileList | FileSet |
|---|---|---|
| How files are selected | Explicitly names each file | Scans directory and filters by patterns and selectors |
| Nonexistent files | Can still be listed | Not returned as matching files |
| Wildcards | Does not expand wildcards; names with wildcards are kept literally as declared | Supports patterns like `*.java`, `**/*.xml` |
| Order | Explicit order according to the declared list | Should not rely on a fixed order when scanning a file set |
| When appropriate | Known inputs where processing order matters | Wanting all files matching a filtering rule |

FileList example:

```xml
<filelist dir="src" files="Main.java,Config.java,Launcher.java"/>
```

FileSet example:

```xml
<fileset dir="src">
    <include name="**/*.java"/>
    <exclude name="**/*Test.java"/>
</fileset>
```

FileList represents the exact three named files. FileSet finds existing Java files under `src`, excluding files ending with `Test.java`. If `NewFeature.java` is added tomorrow, FileSet can automatically include the new file without modifying the buildfile; FileList still contains only the three declared names until the author updates the list.

### 4.1. FileList does not support wildcard expansion

A common mistake is writing:

```xml
<filelist dir="src" files="**/*.java"/>
```

and expecting Ant to find every Java file across the entire directory tree. FileList does not do that. The string `**/*.java` is treated as a literal specified filename; it is not expanded into files matching the pattern.

If you want to find all Java files, use FileSet:

```xml
<fileset dir="src" includes="**/*.java"/>
```

If you want to select a few specific Java files in order, use FileList:

```xml
<filelist dir="src" files="com/example/Main.java,com/example/Config.java"/>
```

## 5. FileList can contain nonexistent files

FileList describes a list of filenames rather than the result of scanning the file system. Therefore, it can represent files that have not been created at declaration time.

Example:

```xml
<filelist
    id="generated.inputs"
    dir="build/generated"
    files="version.properties,build-info.xml"/>
```

The two files might be generated by an earlier target. Allowing FileList to declare them before they exist lets the buildfile describe a stable list of inputs.

However, distinguish three things:

1. **Declaration:** FileList records the filenames in the list.
2. **File creation:** another task such as `echo`, `copy`, `javac`, or a code generator must create the files if needed.
3. **File consumption:** the task using FileList reads, copies, checks, or processes the files according to its function.

FileList is only responsible for the first item. It does not create files itself and does not silently ignore errors if the consuming task requires the files to exist.

### 5.1. Using FileList with dependset

A scenario that suits the ability to list nonexistent files is checking inputs and outputs with the `dependset` task. For example, an output HTML document needs to be regenerated if one of the source XML files is newer or missing:

```xml
<target name="check-generated-docs">
    <dependset>
        <srcfiles>
            <filelist
                dir="docs/source"
                files="overview.xml,api.xml,examples.xml"/>
        </srcfiles>
        <targetfiles>
            <filelist
                dir="build/docs"
                files="manual.html"/>
        </targetfiles>
    </dependset>
</target>
```

`dependset` compares source files and target files. If a source file is newer than a target file or a listed source file is missing, the task can delete the target files to signal that the result needs to be regenerated. This example shows how FileList's ability to refer to nonexistent files has practical value in certain dependency checks.

Note: `dependset` only performs checks and deletes stale outputs according to its rules; it does not compile or regenerate documentation itself. A documentation-generation target must run afterward to produce the new output.

## 6. Using FileList as a resource collection

FileList can be declared standalone and then passed to tasks that support resource collections. Usage depends on the specific task; not every Ant task accepts FileList.

Some common usage examples:

- `concat`: joins the contents of the file list in order.
- `path`: adds the file list to a classpath or path-like structure.
- `subant`: uses a list of paths to determine sub-builds in order.
- Certain other file tasks support FileList as a nested resource collection.

Before placing `<filelist>` inside a task, check whether that task supports FileList or resource collections.

### 6.1. Reusing lists with id and refid

Example of declaring a shared list:

```xml
<filelist
    id="ordered.config.files"
    dir="config"
    files="defaults.properties,application.properties,logging.properties"/>

<target name="merge-config-report">
    <concat destfile="build/config-report.txt">
        <filelist refid="ordered.config.files"/>
    </concat>
</target>
```

Assigning an `id` avoids repeating the list of filenames in multiple places. When you want to change the order or add a file, the build author only needs to update the original definition.

### 6.2. Combining multiple resource collections

A task like `concat` can accept multiple resource collections. For example:

```xml
<concat destfile="build/all-docs.xml" encoding="UTF-8">
    <filelist
        dir="docs/required"
        files="overview.xml,architecture.xml"/>

    <fileset dir="docs/generated" includes="*.xml"/>
</concat>
```

FileList supplies the required files as an explicit list; FileSet supplies files found by pattern. Resource collections are fed into the task in the order the elements appear, but the order within a FileSet is not guaranteed like the explicit list of a FileList. If overall input order matters, design the lists and combination so that you do not rely on FileSet scan order.

## 7. FileList in the subant task

When a repository has multiple subprojects, the `subant` task can invoke builds in each subdirectory. If build order matters, FileList is a suitable choice for declaring the list of sub-builds in a clear order.

Illustrative example:

```xml
<target name="build-modules">
    <subant target="jar" genericantfile="build.xml">
        <filelist dir="modules" files="core,api,worker"/>
    </subant>
</target>
```

In this usage, the path list is declared in the order `core`, `api`, `worker`. The `genericantfile` attribute tells `subant` to use the same relative buildfile for the listed directories. Each subdirectory needs an appropriate structure and a corresponding `build.xml` file.

If FileSet or DirSet is used to find subdirectories, the resulting order should not be relied upon as a trustworthy dependency order. When the `api` module requires `core` to be built first, express that order explicitly in a FileList or design proper dependency relationships between builds.

The example above only illustrates the mechanism of listing and invoking sub-builds. For a real repository, configure `genericantfile`, targets, and module paths according to the project's actual layout.

## 8. Common errors when using FileList

| Symptom | Cause | Resolution |
|---|---|---|
| FileList does not find expected files | `dir` or relative filenames are wrong | Check the base directory and each item's path |
| Wildcards do not match multiple files | FileList does not support pattern expansion | Use FileSet if pattern matching is needed |
| Filenames with spaces get split into multiple names | Using the `files` attribute with names containing whitespace | Use `<file name="..."/>` child elements |
| Filenames with commas get split | Comma is a separator in `files` | Use `<file>` child elements |
| Task fails even though FileList declared the file | FileList can contain nonexistent names; the consuming task requires reading an actual file | Check prior file-creating targets and the task's missing-file handling rules |
| List uses the wrong directory | `dir` is interpreted as FileList's base directory | Check basedir and actual paths |
| Input order is unexpected | List was declared in the wrong order or mixed with an unordered collection | Reorder the FileList and review ordering rules of each resource collection |
| Error when using refid | Using `refid` while also declaring other attributes or child elements | When referencing, use only `refid`; do not combine with `dir`, `files`, `id`, or child elements |

### 8.1. Confusing FileList with FileSet

Do not use FileList when the goal is to scan a directory by pattern:

```xml
<!-- Does not expand to all Java files. -->
<filelist dir="src" files="**/*.java"/>
```

Replace with:

```xml
<fileset dir="src" includes="**/*.java"/>
```

Conversely, if you need to concatenate exactly three files in the order dictated by documentation, FileSet may not express the ordering intent clearly. In that case, FileList is more appropriate:

```xml
<filelist dir="docs" files="intro.xml,concepts.xml,reference.xml"/>
```

### 8.2. Not checking input files before a task uses them

Because FileList does not filter by existence, a list can be valid in declaration yet the task still fails when reading a missing file.

If files must be generated first, express the target order:

```xml
<target name="generate-sources">
    <!-- Create the required input files. -->
</target>

<target name="assemble" depends="generate-sources">
    <concat destfile="build/combined.txt">
        <filelist dir="build/generated" files="header.txt,body.txt,footer.txt"/>
    </concat>
</target>
```

The `depends` relationship ensures the source-generating target runs before the list-consuming target. If the files are still not created, the `concat` task reports an error and the build cannot be considered successful.

## 9. How to choose between FileList, FileSet, and Path

These three data types can appear together in the same buildfile, yet they serve different purposes:

| Data type | Primary role | Suitable examples |
|---|---|---|
| `FileList` | Named list of files with explicit order | Concatenating documentation chapters in order, selecting specific libraries |
| `FileSet` | Set of files selected by patterns and selectors | Finding all `.java` files, excluding test or temporary files |
| `Path` | Represents a path consisting of multiple files/directories, commonly used for classpaths | Supplying a classpath to `javac`, `java`, or path-requiring tasks |

FileList can be placed inside Path, and FileSet can also be part of Path. For example:

```xml
<path id="application.classpath">
    <!-- Core libraries in the specified order. -->
    <filelist dir="lib/core" files="api.jar,implementation.jar"/>

    <!-- Plugin libraries matched by pattern. -->
    <fileset dir="lib/plugins" includes="*.jar"/>

    <!-- Compiled classes directory. -->
    <pathelement location="build/classes"/>
</path>
```

Path combines entries in the order declared, but collection elements have their own ordering rules. FileList provides explicit name ordering; FileSet scans by pattern so you should not rely on the order files are discovered. When classpath order matters, control elements whose order is nondeterministic.

## 10. Conclusion

`FileList` is an Apache Ant data type used to describe an explicitly specified list of files. The list is tied to a base directory `dir`, can be declared via the `files` attribute or `<file>` child elements, can be reused via `id` and `refid`, and preserves the order of declared names. FileList does not expand wildcards and can contain nonexistent filenames.

When you need to find files by pattern, use `FileSet`. When you need a fixed list of inputs where processing order matters, use `FileList`. If a task needs a classpath or path-like structure, you can combine FileList inside `Path`. Choosing the right data type helps the buildfile express intent clearly, control ordering, and avoid confusing an explicit list of filenames with file-system scan results.
