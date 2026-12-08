# Checking for Empty File Sets and Avoiding Accidental Output Directory Selection

In Apache Ant, `FileSet` uses `include` and `exclude` patterns to select a set of files from a root directory. When writing a buildfile, two issues need to be controlled: whether the selected file set actually contains files to process, and whether patterns accidentally include build-generated output directories.

If a file set is empty, some tasks may simply do nothing because they have no inputs. That is sometimes valid, yet it can also mask configuration mistakes such as pointing to the wrong source directory or writing an incorrect pattern. If an output directory is pulled into the input set, the build may recopy stale products, package already-generated artifacts, or duplicate data across consecutive runs.

## 1. How Does FileSet Select Files?

`<fileset>` is a resource collection describing files beneath a root directory. The `dir` attribute specifies the root directory; `<include>` and `<exclude>` elements restrict which paths are selected.

Example:

```xml
<fileset dir="src/main/resources">
    <include name="**/*.properties"/>
    <exclude name="**/local-*.properties"/>
</fileset>
```

Ant finds files with the `.properties` extension beneath `src/main/resources`, then removes files whose names match `**/local-*.properties`.

### 1.1. Root Directory and Relative Paths

Patterns in a FileSet are matched relative to the `dir` directory, not relative to an arbitrary terminal working directory. Example:

```xml
<fileset dir="src/main/java">
    <include name="com/example/**/*.java"/>
</fileset>
```

The pattern starts from `src/main/java`. It selects Java files located in the `com/example` subtree of that directory.

If `dir` is the project root directory, the pattern must include the path segment from the project root:

```xml
<fileset dir="${basedir}">
    <include name="src/main/java/**/*.java"/>
</fileset>
```

Both declarations can select the same set of files, but their scan scopes differ. Picking a more specific root directory is easier to control and generally reduces the risk of scanning unrelated resources.

### 1.2. Meaning of `*`, `?`, and `**`

Ant uses path patterns to match file and directory names:

| Symbol | Meaning | Example |
|---|---|---|
| `*` | Matches zero or more characters in one name segment without crossing directory separators | `*.java` selects Java files directly in the FileSet root directory |
| `?` | Matches one character in one name segment | `Test?.java` matches `Test1.java`, `TestA.java` |
| `**` | Matches zero or more directory levels | `**/*.java` selects Java files across multiple levels beneath the root directory |

Some common patterns:

```xml
<include name="*.xml"/>
<include name="**/*.java"/>
<include name="config/**/*.properties"/>
<exclude name="**/generated/**"/>
```

Patterns should use `/` to separate directories, even when the build runs on Windows. Ant handles patterns according to its path conventions and converts them appropriately for the operating system.

### 1.3. When No Include Is Declared

If a FileSet has no include conditions, by default all files beneath the root directory are eligible for selection, except those filtered out by excludes and default excludes. Therefore, the following snippet has a very broad scope:

```xml
<fileset dir="${basedir}"/>
```

When using the project root directory, avoid leaving a FileSet that broad if the task only needs specific source code or resources. Declare includes matching the file types or source directories to process.

## 2. Checking Whether a File Set Is Empty

A FileSet can be valid yet select zero files. For instance, the source directory exists but has no `.java` files yet, or the include pattern does not match actual filenames.

Ant provides the `<resourcecount>` condition to check the number of resources in a resource collection. You can combine it with the `<condition>` task to set a property when the file count is greater than 0.

Example:

```xml
<condition property="has.java.sources">
    <resourcecount count="0" when="greater">
        <fileset dir="src/main/java">
            <include name="**/*.java"/>
        </fileset>
    </resourcecount>
</condition>
```

When the FileSet contains at least one selected resource, the condition is true and Ant sets the `has.java.sources` property. If there are no resources, this property is not set.

`resourcecount` is a condition, not a standalone task for printing counts to the log. It is used inside constructs that accept conditions, such as `<condition>` or `<waitfor>`.

### 2.1. Failing the Build When Input Files Are Missing

If a compilation step requires source code, check the count beforehand and fail the build with a clear message:

```xml
<project name="source-check" default="compile" basedir=".">

    <property name="src.dir" value="src/main/java"/>
    <property name="classes.dir" value="build/classes"/>

    <target name="check-sources">
        <condition property="has.java.sources">
            <resourcecount count="0" when="greater">
                <fileset dir="${src.dir}">
                    <include name="**/*.java"/>
                </fileset>
            </resourcecount>
        </condition>

        <fail unless="has.java.sources"
              message="No Java source files found under ${src.dir}. Check src.dir and include patterns."/>
    </target>

    <target name="compile" depends="check-sources">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               includes="**/*.java"
               includeantruntime="false"/>
    </target>

</project>
```

The `check-sources` target creates the `has.java.sources` property when at least one Java file is found. If none are found, the `<fail>` task stops the build and displays the path along with diagnostic hints. The `compile` target depends on `check-sources`, so Ant only compiles after the check succeeds.

When using the same selection logic for the counting step and the processing step, keep the include/exclude patterns consistent. If the FileSet checks one group of files while `<javac>` uses different patterns, the check result may not accurately reflect the inputs the compiler receives.

### 2.2. Skipping Processing Steps When There Are No Files

Not every empty file set is an error. For example, a module may lack optional resources or test sources in a given configuration. In that case, the build can skip the corresponding target and continue.

```xml
<project name="optional-sources" default="build" basedir=".">

    <property name="src.dir" value="src/optional/java"/>

    <target name="detect-optional-sources">
        <condition property="has.optional.sources">
            <resourcecount count="0" when="greater">
                <fileset dir="${src.dir}" erroronmissingdir="false">
                    <include name="**/*.java"/>
                </fileset>
            </resourcecount>
        </condition>
    </target>

    <target name="compile-optional"
            depends="detect-optional-sources"
            if="has.optional.sources">
        <javac srcdir="${src.dir}"
               destdir="build/optional-classes"
               includes="**/*.java"
               includeantruntime="false"/>
    </target>

    <target name="skip-optional"
            depends="detect-optional-sources"
            unless="has.optional.sources">
        <echo message="No optional Java sources; skipping this step."/>
    </target>

    <target name="build" depends="compile-optional,skip-optional">
        <echo message="Build flow completed."/>
    </target>

</project>
```

Here the source directory is optional, so the FileSet sets `erroronmissingdir="false"`. If the directory does not exist or has no `.java` files, the condition does not set `has.optional.sources`; the `compile-optional` target is skipped and `skip-optional` prints a message.

A target's `if` and `unless` attributes check whether a property exists, rather than evaluating the string `false` as a boolean expression. Hence the example sets `has.optional.sources` only when the condition is true and leaves the property unset when false.

## 3. Distinguishing an Empty File Set from a Missing Directory

These two cases are often confused:

- Directory exists, but no files match the pattern: the FileSet is valid, and the selected result may be empty.
- Root directory does not exist: could be a path typo or an optional directory not yet created.

FileSet has the `erroronmissingdir` attribute. By default this attribute is `true`, meaning Ant reports an error if the `dir` directory does not exist. Setting `erroronmissingdir="false"` treats a missing directory as an empty set.

Example requiring the source directory to exist:

```xml
<fileset dir="src/main/java" erroronmissingdir="true">
    <include name="**/*.java"/>
</fileset>
```

Example of an optional directory that may not have been created yet:

```xml
<fileset dir="src/generated/java" erroronmissingdir="false">
    <include name="**/*.java"/>
</fileset>
```

Do not set `erroronmissingdir="false"` by default on every FileSet. If `src/main/java` is mistyped as `src/main/jvaa`, treating a non-existent directory as an empty set can mask the error. Only use this option when a missing directory is genuinely a valid state.

## 4. Avoiding Accidental Selection of Output Directories

Output directories contain files generated during the build, such as `.class` files, JARs, reports, processed resources, or auto-generated source code. Common directories include `build/`, `target/`, `dist/`, and `out/`.

If a FileSet scans from the project root with an overly broad pattern, it can pick up previously generated products. This causes problems such as:

- Packaging old JARs inside new JARs or placing artifacts into an unintended bundle.
- Copying the output directory back into another location, growing data across every run.
- Feeding reports, compiled classes, or temporary files into source processing steps.
- When output resides inside the input scope, a recursive copy task may encounter data changing while scanning.

### 4.1. Prefer Selecting Specific Source Directories

The simplest and safest approach is keeping source directories and output directories separate, then pointing the FileSet's `dir` directly to the source directory:

```text
sample-project/
├── src/
│   └── main/
│       ├── java/
│       └── resources/
├── build/
│   ├── classes/
│   └── dist/
└── build.xml
```

Selecting Java sources:

```xml
<fileset dir="src/main/java">
    <include name="**/*.java"/>
</fileset>
```

Because the FileSet only scans under `src/main/java`, the `build/classes` and `build/dist` directories lie outside the selection scope. This is better than scanning the entire project and trying to exclude every unwanted directory.

### 4.2. Excluding Output Directories When Scanning from Project Root

Sometimes a task must scan multiple file groups from the project root. In that case, declare specific includes and exclude generated directories:

```xml
<property name="build.dir" value="build"/>

<fileset dir="${basedir}">
    <include name="**/*.java"/>
    <include name="**/*.properties"/>

    <exclude name="${build.dir}/**"/>
    <exclude name="target/**"/>
    <exclude name="dist/**"/>
    <exclude name="out/**"/>
    <exclude name="**/generated/**"/>
</fileset>
```

In this example, the exclude patterns are evaluated relative to `${basedir}`. `build/**` excludes the build directory at the project root; `target/**`, `dist/**`, and `out/**` exclude the corresponding output directories. The `**/generated/**` pattern excludes `generated` directories at any level.

If the output directory has a different name or location, add the appropriate pattern. Do not assume Ant automatically ignores `build`, `target`, `dist`, or `out`.

### 4.3. Default Excludes Do Not Replace Output Excludes

FileSet enables default excludes by default. Default patterns normally exclude version control data and common auxiliary files such as `.git`, `.svn`, `CVS` directories, or certain backup files.

Default excludes do not mean Ant automatically excludes build directories. Directories such as `build/`, `target/`, `dist/`, and `out/` usually need explicit exclusions if the scan scope can enter them.

The `defaultexcludes="false"` attribute disables default exclude patterns. Only use it when you genuinely need those files; disabling default excludes does not prevent accidentally selecting outputs and can cause the FileSet to pull in version control data.

## 5. Separating Inputs and Outputs in Every Task

For tasks like `<copy>`, `<jar>`, or `<zip>`, clearly designate the FileSet as input and the destination directory or file as output. Do not place the output inside the input scope itself if the task scans recursively.

### 5.1. Copying Resources

Example copying resources from `src/main/resources` to `build/resources`:

```xml
<property name="resources.dir" value="src/main/resources"/>
<property name="build.dir" value="build"/>

<target name="copy-resources">
    <copy todir="${build.dir}/resources">
        <fileset dir="${resources.dir}">
            <include name="**/*"/>
            <exclude name="**/local/**"/>
        </fileset>
    </copy>
</target>
```

The FileSet only reads under `src/main/resources`; the `<copy>` task writes to `build/resources`. If a subsequent run scans `build/resources` again as input, previously copied data could be processed a second time. Keep sources and destinations separate.

If you need to check whether resources exist before copying, you can use `<resourcecount>` on the same FileSet and guard the copy target with a conditional property.

### 5.2. Packaging a JAR

The `<jar>` task typically receives files from a classes directory or a FileSet. The input should be the compiled classes directory, while the JAR file must sit outside the scanned directory:

```xml
<property name="classes.dir" value="build/classes"/>
<property name="dist.dir" value="build/dist"/>

<target name="package">
    <mkdir dir="${dist.dir}"/>
    <jar destfile="${dist.dir}/application.jar">
        <fileset dir="${classes.dir}">
            <include name="**/*.class"/>
            <exclude name="**/test/**"/>
        </fileset>
    </jar>
</target>
```

In this example, the FileSet only selects classes under `build/classes`, while the JAR is created in `build/dist`. Placing the JAR inside the very directory the FileSet is scanning mixes packaged output with inputs and can cause unintended behavior on subsequent runs.

## 6. Checking File Count with `resourcecount`

`resourcecount` supports comparing the number of resources against a value. The `count` attribute sets the target count to compare; `when` specifies the comparison relation.

| `when` | Condition |
|---|---|
| `equal` | Count equals `count` |
| `greater` | Count is greater than `count` |
| `less` | Count is less than `count` |

Example checking whether a FileSet has exactly 0 files:

```xml
<condition property="source.set.empty">
    <resourcecount count="0" when="equal">
        <fileset dir="src/main/java">
            <include name="**/*.java"/>
        </fileset>
    </resourcecount>
</condition>
```

If the resource count is 0, the `source.set.empty` property is set. You can use a greater-than-0 condition to check when inputs exist:

```xml
<condition property="source.set.has-files">
    <resourcecount count="0" when="greater">
        <fileset dir="src/main/java">
            <include name="**/*.java"/>
        </fileset>
    </resourcecount>
</condition>
```

These two properties express opposite states for the same collection, though in real builds you only need to declare the property that drives the next decision. If using multiple conditions, make sure they apply the same FileSet and selection rules.

`resourcecount` counts resources in the supplied collection. When the goal is counting files, use a FileSet with patterns selecting only the files of interest, such as `**/*.java`, to avoid counting other resource types.

## 7. Understanding Task Behavior When a File Set Is Empty

Not all tasks handle an empty set the same way. Some tasks simply perform no action because there are no inputs; some may produce an empty artifact; and some may fail depending on their configuration or requirements.

Therefore, do not rely on a task's implicit behavior to conclude that inputs were properly selected. If input files are mandatory, check first with `resourcecount` and stop with `<fail>` when none exist. If inputs are optional, use a condition to skip the processing step and log clearly.

Example with an optional resource group:

```xml
<target name="detect-resources">
    <condition property="has.resources">
        <resourcecount count="0" when="greater">
            <fileset dir="src/optional/resources" erroronmissingdir="false">
                <include name="**/*"/>
            </fileset>
        </resourcecount>
    </condition>
</target>

<target name="copy-resources"
        depends="detect-resources"
        if="has.resources">
    <copy todir="build/resources">
        <fileset dir="src/optional/resources">
            <include name="**/*"/>
        </fileset>
    </copy>
</target>
```

Here the optional resource directory may not exist. If files exist, the copy target runs; if not, the target is skipped. If an explicit message is needed when skipped, you can add a target with `unless="has.resources"` depending on `detect-resources` to print a message.

For mandatory source directories, keep `erroronmissingdir="true"` and check the file count. That distinguishes an invalid source path from a valid directory lacking matching files.

## 8. Common File Selection Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| FileSet is empty even though directory has files | Include pattern does not match, wrong `dir`, or wrong relative path | Check `dir`, filenames, and patterns; remember patterns are evaluated from the FileSet root |
| FileSet selects too many files | Missing include or overly broad pattern like `**/*` | Pick a specific source directory and declare includes for needed file types |
| Build hides errors from missing source directory | Setting `erroronmissingdir="false"` on a directory that should exist | Use `erroronmissingdir="true"` for mandatory inputs and disable only when truly optional |
| JAR contains old artifacts or unintended resources | FileSet scans an output directory or fails to exclude auto-generated directories | Separate sources/outputs and add corresponding excludes |
| Files are copied repeatedly across runs | Destination directory lies within scanned source scope | Place destination outside source directory or constrain includes/excludes |
| FileSet skips data in `.git` or `.svn` | Default excludes are active | Disable `defaultexcludes` only if you genuinely need those files |
| Condition reports no files even though a later task finds files | FileSet used in `resourcecount` and the processing task's patterns do not match | Align include/exclude rules and root directories between both steps |
| Empty file set yet build reports success | Task does not treat an empty set as an error | Add `resourcecount` and `<fail>` when inputs are mandatory |

## 9. Complete Example: Verifying Sources and Excluding Output

The following example scans Java source code from the project root, excludes output directories, and verifies the source set before compiling:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="safe-file-selection" default="compile" basedir=".">

    <property name="build.dir" value="build"/>
    <property name="classes.dir" value="${build.dir}/classes"/>

    <target name="check-sources">
        <condition property="has.java.sources">
            <resourcecount count="0" when="greater">
                <fileset dir="${basedir}" erroronmissingdir="true">
                    <include name="src/main/java/**/*.java"/>
                    <exclude name="${build.dir}/**"/>
                    <exclude name="target/**"/>
                    <exclude name="dist/**"/>
                    <exclude name="out/**"/>
                    <exclude name="**/generated/**"/>
                </fileset>
            </resourcecount>
        </condition>

        <fail unless="has.java.sources"
              message="No Java source files selected. Check the source path and patterns."/>
    </target>

    <target name="compile" depends="check-sources">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="src/main/java"
               destdir="${classes.dir}"
               includes="**/*.java"
               excludes="**/generated/**"
               includeantruntime="false"/>
    </target>

</project>
```

The FileSet uses the project root as its scope, while the include restricts selection to `src/main/java/**/*.java`. The excludes explicitly mark areas not to select if the include rules are later broadened. The `check-sources` target counts resources; if no matching files exist, the build stops before generating classes.

In this example, `<javac>` uses `srcdir`, `includes`, and `excludes` corresponding to the verified source group: Java files in `src/main/java`, excluding the `generated` subtree. The output excludes on the FileSet also serve as a safeguard if the include scope expands in the future. When changing the source layout, update both the verification FileSet and the compiler configuration so they still describe the same input set. Whenever possible, prefer placing the FileSet directly under a specific source directory rather than scanning from the project root.

## 10. Safe File Selection Checklist

- [ ] `dir` points to the right source directory and exists if it is a mandatory input.
- [ ] Include patterns are evaluated relative to `dir` and select only the file types to process.
- [ ] The differences between `*`, `?`, and `**` are understood.
- [ ] The case where the FileSet matches no files has been checked.
- [ ] `resourcecount` is used if distinguishing an empty set from a populated one is required.
- [ ] `<fail>` is used when empty input is an error, or a target condition when input is optional.
- [ ] `erroronmissingdir` is chosen appropriately so wrong source paths are not masked.
- [ ] Source directories are separated from `build`, `target`, `dist`, or corresponding output directories.
- [ ] Excludes are declared for auto-generated directories that might fall within scan scope.
- [ ] It is understood that default excludes do not automatically exclude all output directories.
- [ ] The FileSet used for checking and the task used for processing share the same file selection rules.
- [ ] Copy or packaging tasks never read back products they just created.

Checking for empty file sets and guarding against output directories helps Ant buildfiles catch source configuration errors early, avoid accidentally processing stale artifacts, and keep build results consistent across repeated runs. Start with a specific source directory, choose accurate file patterns, and add count checks and excludes wherever scan scope might encounter generated data.
