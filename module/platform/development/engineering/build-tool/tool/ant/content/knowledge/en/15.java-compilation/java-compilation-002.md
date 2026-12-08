# Selecting Compilation Sources Using `includes`, `excludes`, and Multiple Source Directories

In a Java project, source code is often divided into multiple groups: main code, generated code, test code, platform-specific code, or product-specific code. Apache Ant lets you control which files are included in the compilation step using the `<javac>` task. The `includes` and `excludes` attributes select files by pattern; the `srcdir` attribute or nested `<src>` elements specify one or more source directories.

Selecting the right sources helps the build compile only the necessary code, exclude experimental or environment-specific code, and combine multiple source directories in a single compiler invocation.

## 1. Basic Structure of the `<javac>` Task

The `<javac>` task invokes the Java compiler to turn `.java` files into `.class` bytecode. A basic configuration looks like:

```xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       includeantruntime="false"
       encoding="UTF-8"/>
```

Main attributes:

- `srcdir`: directory or list of directories containing Java source code.
- `destdir`: directory that receives the compiled `.class` files.
- `includeantruntime`: controls whether Ant's runtime libraries are added to the compilation classpath; typically set to `false` so application dependencies are declared explicitly.
- `encoding`: charset used to read source files.
- `includes` and `excludes`: patterns to select and exclude source files.

If `destdir` does not exist yet, create it beforehand with `<mkdir>`:

```xml
<target name="compile">
    <mkdir dir="build/classes"/>
    <javac srcdir="src/main/java"
           destdir="build/classes"
           includeantruntime="false"
           encoding="UTF-8"/>
</target>
```

Ant preserves the package structure when writing bytecode. For example, `src/main/java/com/example/Main.java` produces `com/example/Main.class` under `build/classes`.

## 2. Selecting Files with `includes`

`includes` specifies filename patterns allowed into the compilation process. Patterns are evaluated relative to each source directory.

Example compiling only classes in the `com.example.service` package:

```xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       includes="com/example/service/**/*.java"
       includeantruntime="false"/>
```

The pattern `com/example/service/**/*.java` selects Java files in the `service` directory and its subdirectories. To compile all Java files beneath the source directory, use:

```xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       includes="**/*.java"
       includeantruntime="false"/>
```

Common wildcards:

| Pattern | Meaning |
|---|---|
| `*.java` | Java files directly at the directory level under consideration |
| `**/*.java` | Java files at the current level and all subdirectory levels |
| `com/example/**/*.java` | Java files within the `com.example` package tree |
| `**/*Service.java` | Files whose names end with `Service.java` at any level |
| `**/Main.java` | Files named `Main.java` at any level |

If no custom include is declared, the `javac` task selects Java source files using its default rules. Declaring `includes` explicitly helps readers clearly see the intended compilation scope.

## 3. Excluding Files with `excludes`

`excludes` specifies patterns that must not be compiled, even if they match an include pattern. For example, a project wants to compile all main code but skip manual experimental classes located in the `sandbox` package:

```xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       includes="**/*.java"
       excludes="**/sandbox/**,**/*Draft.java"
       includeantruntime="false"/>
```

In the example, Ant skips all files under any `sandbox` directory and all files whose names end with `Draft.java`.

You can declare includes/excludes as nested elements for better readability:

```xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       includeantruntime="false">
    <include name="**/*.java"/>
    <exclude name="**/sandbox/**"/>
    <exclude name="**/*Draft.java"/>
</javac>
```

`<include>` and `<exclude>` elements use Ant's pattern syntax. Multiple patterns can be specified to describe the exact group of files to compile. When a file matches both include and exclude, the exclude pattern removes that file from the selected set.

## 4. Combining Multiple Include and Exclude Conditions

A project may need to compile main packages, certain utility packages, and exclude code for other platforms. For example:

```xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       includeantruntime="false">
    <include name="com/example/core/**/*.java"/>
    <include name="com/example/util/**/*.java"/>
    <include name="com/example/platform/common/**/*.java"/>

    <exclude name="**/internal/**"/>
    <exclude name="**/*Experimental.java"/>
</javac>
```

The include patterns define the allowed package trees. The exclude patterns further remove internal and experimental code from the set. This lets the buildfile express the source selection policy right where the compile target is defined.

When the pattern list is long, you can place them in separate include/exclude files using the task's corresponding attributes, or use the `PatternSet` datatype if appropriate for the buildfile structure. In that case, keep the pattern files in the repository and reference them with stable paths so the build runs reliably on other machines.

## 5. Multiple Source Directories with `srcdir`

A project may have multiple source directories that need to be compiled together, for example:

```text
project/
├── src/
│   ├── main/java/
│   └── generated/java/
└── build/
    └── classes/
```

The `javac` task supports multiple source directories via a path in `srcdir`. However, path separator characters are operating-system dependent. To keep the buildfile readable and avoid manually writing separators, use nested `<src>` elements:

```xml
<javac destdir="build/classes"
       includeantruntime="false"
       encoding="UTF-8">
    <src path="src/main/java"/>
    <src path="src/generated/java"/>
</javac>
```

Ant searches for source files in both directories and passes matching files into the same compiler invocation. Each source path remains a separate root; include/exclude patterns are evaluated relative to their respective root.

If using the `srcdir` attribute with a list of multiple paths, use the separator appropriate for the operating system or declare it via the path datatype. Nested `<src>` is usually easier to read when the buildfile needs to support Windows, Linux, and macOS.

## 6. Multiple Source Directories and include/exclude

Include/exclude conditions apply to the sources provided to the same `javac` task. For example, a project has main code, generated code, and a group of legacy compatibility code:

```xml
<javac destdir="build/classes"
       includeantruntime="false"
       encoding="UTF-8">
    <src path="src/main/java"/>
    <src path="src/generated/java"/>

    <include name="**/*.java"/>
    <exclude name="**/legacy/**"/>
    <exclude name="**/*Test.java"/>
</javac>
```

In this configuration, Ant searches for sources from both roots but skips the `legacy` package and classes ending with `Test.java`. If test code needs to be compiled separately, create a separate target for test sources and write the output to a different directory.

Example separating main and test targets:

```xml
<project name="multi-source-build" default="compile" basedir=".">

    <property name="main.classes" location="build/classes"/>
    <property name="test.classes" location="build/test-classes"/>

    <target name="compile">
        <mkdir dir="${main.classes}"/>
        <javac destdir="${main.classes}"
               includeantruntime="false"
               encoding="UTF-8">
            <src path="src/main/java"/>
            <src path="src/generated/java"/>
            <include name="**/*.java"/>
            <exclude name="**/experimental/**"/>
        </javac>
    </target>

    <target name="compile-test" depends="compile">
        <mkdir dir="${test.classes}"/>
        <javac srcdir="src/test/java"
               destdir="${test.classes}"
               includeantruntime="false"
               encoding="UTF-8">
            <include name="**/*.java"/>
            <classpath>
                <pathelement location="${main.classes}"/>
            </classpath>
        </javac>
    </target>

</project>
```

The `compile-test` target depends on `compile`, so main code is compiled first. Test code is written to `build/test-classes` and can reference main classes via the classpath. Test libraries such as JUnit must be added to the test target's classpath if the source code uses them.

## 7. Distinguishing `srcdir` and `sourcepath`

These two concepts are related but not synonymous:

- `srcdir` defines the source directories that the Ant task scans to select files to pass into the compilation invocation.
- `sourcepath` is the source path that the compiler uses to search for additional source code when resolving types or source dependencies.

For example, they can be declared separately:

```xml
<javac srcdir="src/main/java"
       sourcepath="src/shared/java"
       destdir="build/classes"
       includeantruntime="false">
    <include name="**/*.java"/>
</javac>
```

In this case, `src/main/java` is the source scanned by Ant according to patterns. `src/shared/java` is provided as the source path for the compiler. Depending on the compiler, sourcepath configuration, and compilation options, the compiler may locate and compile additional indirectly referenced sources. If you want strict control over the list of compiled files, understand the role of sourcepath clearly and do not treat it simply as another include root.

If `sourcepath` is not declared, Ant usually uses the specified source directories as the default source path for the compiler. Consult the task and compiler documentation if the project relies on indirect source compilation behavior.

## 8. Include/Exclude Patterns and Package Structure

Include/exclude patterns are written as relative paths beneath each source root, not dot-separated Java package names. For example:

```text
src/main/java/
└── com/
    └── example/
        ├── api/
        │   └── InventoryService.java
        ├── internal/
        │   └── CacheStore.java
        └── model/
            └── Item.java
```

To select the `api` and `model` packages while excluding `internal`, you can write:

```xml
<javac srcdir="src/main/java" destdir="build/classes">
    <include name="com/example/api/**/*.java"/>
    <include name="com/example/model/**/*.java"/>
    <exclude name="com/example/internal/**"/>
</javac>
```

Do not write patterns like `com.example.api.*` using Java package syntax; Ant uses path patterns with forward slashes `/`.

When there are multiple source roots, the same relative path can appear across multiple roots. Avoid having two files declare the same fully qualified class name, because the compiler may report duplicate classes or the result may depend on which source is found. Each Java class should have a single authoritative source in the compiled set.

## 9. Using Include/Exclude Pattern Files

When the source list is long, patterns can be stored in separate files and referenced with `includesfile` or `excludesfile`:

`config/java-includes.txt`:

```text
com/example/api/**/*.java
com/example/model/**/*.java
com/example/util/**/*.java
```

`config/java-excludes.txt`:

```text
**/internal/**
**/*Experimental.java
```

Buildfile:

```xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       includesfile="config/java-includes.txt"
       excludesfile="config/java-excludes.txt"
       includeantruntime="false"/>
```

Each line in a pattern file is one pattern. This approach is useful when multiple targets share the same source selection policy or when include/exclude lists are managed separately. Make sure paths to pattern files are resolved from the correct project base directory.

## 10. Example Buildfile with Multiple Source Roots by Module

A project can combine main code, generated code, and platform-specific code. For example:

```xml
<project name="platform-application" default="compile" basedir=".">

    <property name="classes.dir" location="build/classes"/>

    <target name="compile">
        <mkdir dir="${classes.dir}"/>

        <javac destdir="${classes.dir}"
               release="17"
               includeantruntime="false"
               encoding="UTF-8">
            <src path="src/main/java"/>
            <src path="src/generated/java"/>
            <src path="src/platform/common/java"/>

            <include name="**/*.java"/>
            <exclude name="**/experimental/**"/>
            <exclude name="**/platform/android/**"/>
        </javac>
    </target>

</project>
```

This target compiles main sources, generated sources, and shared platform code. Experimental code and Android-specific code are excluded from this compilation. If an Android build is needed, a separate target can be created with the corresponding set of source roots and excludes.

## 11. Incrementality and Source Selection

The `javac` task usually supports incremental compilation based on modification timestamps of source files and their corresponding class files. Selecting sources with include/exclude determines which files are eligible for consideration. It does not automatically delete old `.class` files generated from a file that has been excluded from patterns in a new build.

For example, if a class was previously compiled but later excluded via `excludes`, the old `.class` file may remain in `destdir`. If the build requires clean output that accurately reflects the current source set, consider a `clean` target that deletes the build directory before compiling:

```xml
<target name="clean">
    <delete dir="build/classes"/>
</target>

<target name="compile" depends="clean">
    <mkdir dir="build/classes"/>
    <javac srcdir="src/main/java"
           destdir="build/classes"
           includes="**/*.java"
           excludes="**/experimental/**"
           includeantruntime="false"/>
</target>
```

Not every build needs to delete output before each compilation; cleaning removes the benefit of incremental compilation. Choose a strategy suited to the project's output reproducibility requirements and build time.

## 12. Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| No files compiled | Include pattern does not match relative path or source root is wrong | Check `srcdir`, nested `<src>`, and include patterns using `/` |
| A package is not compiled | Package is excluded by an exclude pattern or not included | Review include/exclude patterns and selection scope order |
| Test files compiled alongside main code | Pattern `**/*.java` covers test sources in the same source root | Separate test source root or exclude using `**/*Test.java` and test directory |
| Generated sources not found | Generated directory not added to `srcdir`/nested `<src>` | Add source root after the code generation task has run |
| Compiler reports duplicate class | Two source roots contain the same fully qualified class or a class is selected multiple times | Remove duplicate sources and designate one authoritative source root |
| Old class still appears after excluding source | Old `.class` remains in `destdir` from a previous build | Clean output when a clean build is needed or specifically remove invalid artifacts |
| Multi-source-root path works on Windows but fails on Linux | Manually concatenated `srcdir` string with incompatible separator | Use nested `<src>` or the `Path` datatype so Ant handles paths |
| Compiler finds sources outside include list | `sourcepath` lets compiler find additional referenced sources | Check and configure `sourcepath` separately if strict source control is needed |

## 13. Source Selection Checklist for `<javac>`

- [ ] Every source root to compile is declared using `srcdir` or nested `<src>`.
- [ ] Include patterns use paths relative to the source root with `/` separators.
- [ ] Exclude patterns properly remove experimental, internal, or unnecessary platform code.
- [ ] Selected files all belong to the target's intended source set.
- [ ] Main code and test code are separated when compilation requirements differ.
- [ ] Generated sources are compiled only after source generation tasks finish.
- [ ] No two sources declare the same fully qualified class name.
- [ ] `sourcepath` is distinguished from the file list selected by `srcdir` and include/exclude.
- [ ] It has been decided whether `destdir` needs cleaning when the source set changes.
- [ ] Multiple source root paths work across target operating systems.

`includes` and `excludes` determine which Java files are selected; `srcdir` and nested `<src>` determine where Ant searches for sources. Combining these mechanisms helps the buildfile compile the exact code needed, support multiple source roots, and maintain clear boundaries between main code, generated code, test code, and platform-specific code.
