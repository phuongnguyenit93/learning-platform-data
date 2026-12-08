# Copying with `copy`, `FileSet`, and Resource Collections in Apache Ant

Apache Ant provides the `copy` task to copy files and resources from a source to a destination file or directory. When copying multiple files, buildfiles typically describe the source set using a `FileSet` or another ResourceCollection. This approach lets you select files by directory, filename pattern, include/exclude rules, and combine multiple sources directly in the buildfile.

`copy` performs the copy operation; `FileSet` and ResourceCollections describe which resources are included in that operation. Separating these two responsibilities makes the buildfile easier to read: source selection lives in the collection, while destination and copy options live on the task.

## 1. Two Basic Ways to Use `copy`

### Copying a Specific File

When the source is a single file and you want to specify an exact destination filename, use `file` together with `tofile`:

```xml
<target name="copy-readme">
    <mkdir dir="build/docs"/>
    <copy file="README.md"
          tofile="build/docs/PROJECT-README.md"
          overwrite="true"/>
</target>
```

`file` specifies a single source file, while `tofile` specifies the full destination path and filename. This attribute pair is appropriate when copying just one file. If the source consists of multiple files, use `todir` with a FileSet or ResourceCollection.

### Copying Multiple Files into a Directory

When there are multiple files, use `todir` as the destination directory and place source collections inside the task:

```xml
<target name="copy-config">
    <mkdir dir="build/config"/>
    <copy todir="build/config">
        <fileset dir="src/main/config">
            <include name="**/*.properties"/>
            <include name="**/*.xml"/>
            <exclude name="**/local/**"/>
        </fileset>
    </copy>
</target>
```

Ant scans `src/main/config`, selects `.properties` and `.xml` files, excludes files under any `local` path, and copies them to `build/config`. The relative directory structure beneath the FileSet's root directory is preserved by default.

For example, if the source contains:

```text
src/main/config/
├── app.properties
├── database/
│   └── connection.xml
└── local/
    └── developer.properties
```

then the result looks like:

```text
build/config/
├── app.properties
└── database/
    └── connection.xml
```

The `developer.properties` file is not copied because it matches the exclude rule.

## 2. Selecting Files with `FileSet`

`FileSet` represents files located under a root directory. The `dir` attribute specifies the starting directory; `include` and `exclude` elements restrict the set of selected files.

```xml
<fileset dir="src/main/resources">
    <include name="**/*.yml"/>
    <include name="**/*.yaml"/>
    <exclude name="**/application-local.*"/>
    <exclude name="**/samples/**"/>
</fileset>
```

Patterns are written relative to the FileSet's `dir`:

| Pattern | Meaning |
|---|---|
| `*.properties` | Properties files directly in the FileSet root directory |
| `**/*.properties` | Properties files in the root directory or any subdirectories |
| `config/**` | Contents located under the `config` directory |
| `**/test-*.xml` | XML files whose names start with `test-` at any directory level |
| `**/*.local` | Files with the `.local` extension at any level |

You can write include/exclude directly as attributes on `fileset` when the expressions are short:

```xml
<fileset dir="src/main/resources"
         includes="**/*.properties,**/*.yml"
         excludes="**/application-local.*,**/samples/**"/>
```

With many rules, child elements are usually easier to read and comment. To understand the pattern syntax accurately, remember that `*` matches part of a name within a single path segment, whereas `**` can span multiple directory levels.

### FileSet and Source Directories

`FileSet` selects files inside the specified directory; the root directory itself is not copied as an enclosing folder. When using `copy todir`, Ant constructs destination paths based on each file's relative path inside the FileSet. This places the contents of the source directory directly beneath `todir`.

If you need to copy multiple source directories, declare multiple `fileset` elements within the same `copy` task or combine them using an appropriate ResourceCollection.

## 3. Copying from Multiple FileSets or ResourceCollections

The `copy` task can accept multiple ResourceCollections. For example, you can gather configuration resources and auto-generated resources into the same staging directory:

```xml
<target name="stage-resources">
    <mkdir dir="build/stage"/>
    <copy todir="build/stage">
        <fileset dir="src/main/resources">
            <exclude name="**/*.local"/>
        </fileset>
        <fileset dir="build/generated-resources"/>
    </copy>
</target>
```

Here, the two FileSets are two independent sources. The `copy` task processes resources from both collections. If multiple sources contain files with the same relative path, they may target the same destination path. Design your source structure or renaming rules to avoid unintended overwrites.

### Using `union` to Name a Shared Source Set

When multiple targets need the same set of files, declare a collection with `id` and reference it later:

```xml
<union id="application.resources">
    <fileset dir="src/main/resources">
        <exclude name="**/*.local"/>
    </fileset>
    <fileset dir="build/generated-resources"/>
</union>

<target name="stage-resources">
    <copy todir="build/stage">
        <union refid="application.resources"/>
    </copy>
</target>

<target name="backup-resources">
    <copy todir="build/backup">
        <union refid="application.resources"/>
    </copy>
</target>
```

`id` names the ResourceCollection; `refid` reuses the collection wherever a task supports it. `union` combines source sets into one collection. ResourceCollection operations such as `union`, `intersect`, and `difference` are covered in detail in the lesson on combining resource collections.

## 4. Destination Directory Structure and `flatten`

By default, when copying a FileSet into a directory, Ant preserves relative paths from the FileSet's root directory. This is usually the safest choice because it preserves structure and avoids filename collisions.

For example:

```xml
<copy todir="build/config">
    <fileset dir="src/config"/>
</copy>
```

The source `src/config/database/connection.xml` is placed at `build/config/database/connection.xml`.

If you want to strip the directory structure and keep only filenames, you can use `flatten="true"`:

```xml
<copy todir="build/lib" flatten="true">
    <fileset dir="dependencies">
        <include name="**/*.jar"/>
    </fileset>
</copy>
```

This example places JARs from all subdirectories of `dependencies` directly into `build/lib`. Be careful: two source directories may contain files with the same name, such as `common.jar`. When flattened, they both target `build/lib/common.jar`; the outcome may depend on processing order and overwrite settings. If you need to keep both files, preserve the directory structure or use a mapper to produce unique destination names.

## 5. Renaming Files While Copying with a Mapper

When you need to control destination filenames, you can use a nested `mapper`. For example, changing the `.template` extension to `.properties` during copy:

```xml
<copy todir="build/config">
    <fileset dir="src/config">
        <include name="**/*.template"/>
    </fileset>
    <globmapper from="*.template" to="*.properties"/>
</copy>
```

A mapper maps source path names to destination path names. Verify that the mapper pattern matches the relative paths provided by the collection. If a mapper produces multiple destination names for one source or maps multiple sources to one destination, clearly determine the desired behavior.

`flatten="true"` is a simple way to strip directory paths; a mapper is better suited when intentional renaming rules are needed. Avoid using both together unless you understand how the task applies mappers and flatten in that specific configuration.

## 6. Controlling When and How Files Are Written

The `copy` task has attributes that determine when files are copied and what metadata is preserved.

| Attribute | Effect |
|---|---|
| `overwrite` | When `true`, overwrites the destination file even if it is not older than the source; default is `false` |
| `preserveLastModified` | Preserves the source file's last-modified timestamp on the destination file |
| `flatten` | Strips relative directory structure when constructing destination paths |
| `includeEmptyDirs` | Whether to include empty directories from the FileSet in the destination |
| `failonerror` | Whether to fail the build when a copy error occurs; default is `true` |
| `verbose` | Prints detailed information about processed files in the log |

Example copying only when updates are needed and preserving source timestamps:

```xml
<copy todir="build/resources"
      overwrite="false"
      preserveLastModified="true">
    <fileset dir="src/main/resources"/>
</copy>
```

When `overwrite` is `false`, Ant normally copies only if the destination file does not exist or the source file is newer than the destination file (accounting for filesystem timestamp granularity). When `overwrite` is `true`, Ant copies regardless of timestamp comparison. `preserveLastModified` controls the timestamp on the destination file after copying.

Do not enable `overwrite="true"` out of habit for every task. Choose it based on your goal: updating changed files, rebuilding a staging area, or intentionally replacing output.

## 7. Filtering File Contents

In some builds, configuration files contain tokens that must be replaced with environment- or application-specific values. `copy` supports `filterset` to substitute tokens in file contents during copying.

Example source file `src/config/app.properties`:

```properties
app.name=@app.name@
app.environment=@app.environment@
```

Buildfile:

```xml
<property name="app.name" value="inventory-service"/>
<property name="app.environment" value="staging"/>

<copy file="src/config/app.properties"
      tofile="build/config/app.properties">
    <filterset>
        <filter token="app.name" value="${app.name}"/>
        <filter token="app.environment" value="${app.environment}"/>
    </filterset>
</copy>
```

The resulting destination file is:

```properties
app.name=inventory-service
app.environment=staging
```

Filtering modifies file contents. Only use it on text files with known encoding and tokens. Do not enable filtering on JARs, images, PDFs, or binary data because byte substitution can corrupt the files. If you need to specify encoding when filtering, configure an encoding matching how the source files are encoded and your version of Ant.

## 8. Copying ResourceCollections Beyond FileSet

`FileSet` is the most common source, but the `copy` task can consume other compatible ResourceCollections. For example, `zipfileset` selects resources stored inside a ZIP file:

```xml
<copy todir="build/unpacked-config">
    <zipfileset src="distribution/config-bundle.zip"
                includes="**/*.xml"/>
</copy>
```

This example copies the selected XML resources inside the ZIP into the destination directory. Collections other than regular file sets may have different characteristics regarding names, paths, and timestamps compared to FileSet; check the task documentation and specific resource type.

When a task needs to iterate over resources from multiple formats, ResourceCollection keeps data selection separate from the copy operation. However, the task must still support that collection, and the resources must provide readable content.

## 9. Complete Buildfile Example

Suppose a project has the following structure:

```text
project/
├── build.xml
├── src/main/resources/
│   ├── app.properties
│   ├── logback.xml
│   └── local/
│       └── developer.properties
└── config/generated/
    └── build-info.properties
```

The following buildfile copies configuration resources, excludes local configuration, adds auto-generated files, and substitutes tokens in filtered files:

```xml
<project name="copy-demo" default="copy-resources" basedir=".">

    <property name="resources.dir" location="src/main/resources"/>
    <property name="generated.dir" location="config/generated"/>
    <property name="build.dir" location="build"/>
    <property name="output.dir" location="${build.dir}/resources"/>
    <property name="app.environment" value="development"/>

    <target name="clean">
        <delete dir="${build.dir}"/>
    </target>

    <target name="copy-resources">
        <mkdir dir="${output.dir}"/>

        <copy todir="${output.dir}"
              preserveLastModified="true">
            <fileset dir="${resources.dir}">
                <exclude name="local/**"/>
                <exclude name="app.properties"/>
            </fileset>
            <fileset dir="${generated.dir}"/>
        </copy>

        <copy file="${resources.dir}/app.properties"
              tofile="${output.dir}/app.properties"
              overwrite="true">
            <filterset>
                <filter token="app.environment"
                        value="${app.environment}"/>
            </filterset>
        </copy>
    </target>

</project>
```

In this example, the first copy step preserves relative directory structure, excludes contents under `local/`, and excludes `app.properties` so that it is not copied prior to filtering. The second step copies `app.properties` separately with a filterset to substitute tokens. This separation ensures each file goes through exactly one processing pipeline.

## 10. Common Errors and Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| No files were copied | Include pattern does not match, wrong `dir`, or source does not exist | Check the base directory and patterns relative to `dir` |
| Destination file is in the wrong directory | Confused `tofile` with `todir` or misunderstood relative structure | Use `tofile` for a single file with a specific destination name; use `todir` for collections |
| Subdirectory files collapsed into one place | `flatten="true"` is set | Remove flatten or configure a mapper to preserve desired paths |
| One file overwritten by another with the same name | Multiple sources map to the same destination path | Preserve directory structure, rename via mapper, or stage separately |
| Configuration file tokens not substituted | Filterset does not match tokens or file bypassed the filtering step | Check token delimiters, filterset, and the actual copy path |
| Binary file corrupted | Filtering applied to binary content | Only filter text files; copy binaries without content modification |
| Destination file not updated | Destination file is newer than source and `overwrite` is `false` | Check timestamps or enable `overwrite` if you want unconditional replacement |
| Build continues despite copy error | `failonerror="false"` configured or error handled elsewhere | Keep default `failonerror` or set `true` when copy failures must fail the build |
| File deleted from source still remains at destination | `copy` does not delete extra destination files | Use an appropriate sync/mirror mechanism if surplus files must be removed |

`copy` is an additive or update operation on destination files; it does not make the destination directory an exact mirror of the source. If a file has been removed from the source, the old file at the destination may remain. Choose an appropriate synchronization task when the requirement is to mirror additions, updates, and deletions.

## 11. Buildfile Organization Guidelines

- Use `file` + `tofile` for a single source file with a specific destination name; use `todir` with FileSet/ResourceCollection for multiple files.
- Set the FileSet `dir` explicitly and write include/exclude rules as paths relative to that directory.
- Keep the default directory structure unless there is an explicit requirement to flatten or rename.
- Separate source collections by purpose—such as `main.resources`, `generated.resources`, `release.resources`—for clarity and reuse.
- Check for destination name collisions when copying multiple sources or enabling flatten.
- Use `filterset` only for text content; leave binary content untouched.
- Choose `overwrite` and `preserveLastModified` according to your output update policy.
- Do not treat `copy` as a mirroring tool; handle stale destination files with a separate synchronization step when needed.
- Keep `failonerror` enabled when copying is required for a successful build.

## 12. Self-Check Exercises

**Exercise 1.** How do you write a task to copy all XML files from `src/data` to `build/data` while preserving subdirectory structure?

**Answer:**

```xml
<copy todir="build/data">
    <fileset dir="src/data" includes="**/*.xml"/>
</copy>
```

**Exercise 2.** What does `flatten="true"` do and what is its main risk?

**Answer:** It strips relative directories, placing files directly under the destination directory. Files with the same name from different source directories may overwrite one another.

**Exercise 3.** When do you use `file`/`tofile`, and when do you use `todir`?

**Answer:** Use `file` and `tofile` to copy a single file to a specific destination path/name. Use `todir` when copying one or more ResourceCollections into a destination directory.

**Exercise 4.** Why should you not apply a filterset to JARs or images?

**Answer:** Filters replace tokens within the file's byte content. Binary data does not consist of token text and can be altered in ways that corrupt the format.

**Exercise 5.** After copying, an old file still exists in the destination directory even though it was deleted from the source. Why?

**Answer:** `copy` does not delete destination files that are no longer in the source set. Use a sync/mirror step with a surplus-deletion policy if that is required.

## Conclusion

The `copy` task combined with `FileSet` and ResourceCollection forms a flexible way to copy resources in Apache Ant. FileSet selects sources via a root directory and patterns; ResourceCollections can group multiple sets; `copy` determines where to write, path structure, overwrite behavior, timestamps, and filtering. When you control relative paths, name collisions, content types, and update policies, the copy workflow remains reliable across developer machines and CI.
