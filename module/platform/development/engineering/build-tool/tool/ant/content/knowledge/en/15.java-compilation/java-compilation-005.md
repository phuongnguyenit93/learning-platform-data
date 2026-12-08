# Configuring encoding, debug, deprecation, and compilerarg

In Apache Ant, the `<javac>` task controls the Java source compilation process. In addition to source directories, output directories, and classpath, this task also lets you configure how the compiler reads text, how much debug information is written into bytecode, how usage of deprecated APIs is reported, and specialized compiler options.

The four configuration groups to master are:

- `encoding`: selects the charset for reading `.java` files.
- `debug` and `debuglevel`: instructs the compiler to write debugging information into `.class` files.
- `deprecation`: instructs the compiler to report when code uses deprecated APIs.
- `<compilerarg>`: passes compiler-supported arguments directly, such as `-Xlint`, `--release`, `-parameters`, or annotation processing options.

These options affect different parts of the build. Encoding affects how source is read; debug affects metadata in bytecode; deprecation and lint affect diagnostic messages; compilerarg extends configuration according to the capabilities of the compiler in use.

## 1. Basic Configuration of the `<javac>` Task

A compile target typically defines the source directory, class output location, and classpath:

~~~xml
<property name="src.main" location="src/main/java"/>
<property name="classes.dir" location="build/classes"/>

<target name="compile">
    <mkdir dir="${classes.dir}"/>
    <javac srcdir="${src.main}"
           destdir="${classes.dir}"
           includeantruntime="false"/>
</target>
~~~

Attributes in the example:

- `srcdir`: directory containing Java source code.
- `destdir`: directory receiving `.class` files.
- `includeantruntime="false"`: does not automatically add Ant's runtime libraries to the application classpath.

You can add encoding, debug, deprecation, and compilerarg directly inside the task:

~~~xml
<target name="compile">
    <mkdir dir="${classes.dir}"/>
    <javac srcdir="${src.main}"
           destdir="${classes.dir}"
           includeantruntime="false"
           encoding="UTF-8"
           debug="true"
           debuglevel="source,lines,vars"
           deprecation="true">
        <compilerarg value="-Xlint:unchecked"/>
    </javac>
</target>
~~~

This is an illustrative configuration for a compiler compatible with the passed options. If using another compiler such as the Eclipse compiler, check the adapter and the set of options supported by that compiler.

## 2. Selecting Encoding for Java Source Code

### 2.1. Why Declare Encoding?

`.java` files are text. When reading source, the compiler needs to know which charset was used to encode the bytes in the file so it can convert them into characters. If encoding is unspecified, the compiler usually uses the default charset of the runtime environment. That charset can differ across development machines, CI agents, or operating systems.

Example source containing Vietnamese characters:

~~~java
public class Greeting {
    public static void main(String[] args) {
        System.out.println("Xin chào, lập trình Java!");
    }
}
~~~

If the file is saved as UTF-8 but the compiler reads it with a different charset, accented characters can be decoded incorrectly or cause compilation errors. A local build may succeed in an environment using the same charset as the editor, while CI fails.

### 2.2. Using the `encoding` Attribute

Set `encoding` on the `<javac>` task:

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       encoding="UTF-8"
       includeantruntime="false"/>
~~~

`encoding="UTF-8"` tells the compiler to read the sources compiled by the task as UTF-8. This is a common choice for new projects and helps keep results consistent across operating systems.

If a legacy project saved sources using a different charset, declare the actual charset of those files. You cannot merely change the `encoding` attribute to convert file contents; to change storage charset, convert the files using an editor or encoding conversion tool first.

### 2.3. Source Encoding Differs from Resource Encoding

The `encoding` attribute on `<javac>` only controls how the compiler reads Java source code. It does not automatically configure how `<copy>`, `<filter>`, `<concat>`, or other tools read and write text resources.

For example, if copying `.properties` files with content filtering, configure the resource-processing task's encoding using the attributes supported by that task. Do not assume that `javac encoding="UTF-8"` makes the entire build use UTF-8.

Also distinguish source encoding from the output encoding used by the program at runtime. An application may read UTF-8 source, yet how it writes to the console or reads runtime files still depends on APIs, JVM settings, and data encoding.

## 3. Enabling Debug Information with `debug`

The compiler can write additional metadata into bytecode so a debugger can link running code with source. The `debug` attribute of the `<javac>` task enables or disables generating debug information.

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       encoding="UTF-8"
       debug="true"
       includeantruntime="false"/>
~~~

When `debug="true"`, the compiler is requested to generate debug information according to its capabilities. With `javac`, this information typically includes source filename, line numbers, and local variable information. Ant's default value for `debug` is off; declare it explicitly in the build if consistent results are needed.

Debug information helps:

- Debuggers display source line numbers when stopping at breakpoints.
- Stack traces indicate line numbers in source when the corresponding metadata is available.
- Debuggers display local variable names and values when the compiler has recorded that information.
- IDEs link bytecode to source more easily.

Enabling debug does not mean the program runs noticeably slower in all cases; it is primarily additional metadata in class files. However, local variable information can increase bytecode size and expose internal variable names. For release artifacts, project teams should decide debug policy based on operational and security needs.

### 3.1. Choosing the Level of Detail with `debuglevel`

The `debuglevel` attribute selects which groups of debug metadata the compiler records. With `javac`, common levels are:

| Level | Information Recorded |
|---|---|
| `source` | Name of the source file used for compilation |
| `lines` | Table mapping bytecode positions to source line numbers |
| `vars` | Local variable and parameter information as supported by the compiler |

Multiple levels can be combined with commas:

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       debug="true"
       debuglevel="source,lines,vars"
       includeantruntime="false"/>
~~~

If only line numbers for stack traces are needed, you can choose:

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       debug="true"
       debuglevel="lines,source"
       includeantruntime="false"/>
~~~

`debuglevel` is meaningful when debug is enabled. If `debug="false"`, do not expect specifying `debuglevel` to turn on debug metadata automatically. Supported syntax and levels also depend on the compiler adapter.

### 3.2. Debug Metadata Is Not Source Code

Enabling `debug` does not embed the entire `.java` content inside `.class`. It writes metadata to support debugging tools. If you want to distribute source alongside a library, package a source JAR or separate artifact using an appropriate task.

Similarly, having `debug="true"` does not guarantee a debugger will always show full variable names. Compiler support, generated metadata, and having matching source in the debugger are all required.

## 4. Reporting Usage of Deprecated APIs with `deprecation`

In Java, a class, method, constructor, or field can be annotated with `@Deprecated` to indicate that the API is no longer recommended for use. The API may still work, but it may be replaced or removed in a future version.

Example:

~~~java
class LegacyApi {
    /** @deprecated Use {@link #newMethod()} instead. */
    @Deprecated
    public void oldMethod() {
        // Legacy implementation
    }

    public void newMethod() {
        // Current implementation
    }
}
~~~

If source code calls `oldMethod()`, the compiler can emit notices about the deprecated API. In Ant, the `deprecation` attribute of `<javac>` controls requesting deprecation notices from the compiler:

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       encoding="UTF-8"
       deprecation="true"
       includeantruntime="false"/>
~~~

When enabled, the compiler provides information about using or declaring deprecated APIs in the manner supported by the compiler. This attribute does not automatically fix source code, does not replace old APIs, and does not by default fail the build.

### 4.1. Using Lint for More Detailed Warnings

With `javac`, you can request detailed deprecation warnings via the `-Xlint:deprecation` compiler option:

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       includeantruntime="false">
    <compilerarg value="-Xlint:deprecation"/>
</javac>
~~~

`deprecation="true"` and `-Xlint:deprecation` are related but not the same Ant attribute. The `deprecation` attribute turns on the task's deprecation reporting mode; `-Xlint:deprecation` is a `javac`-specific option requesting more detailed lint warning levels.

If the project wants warnings across multiple issue categories, you can use:

~~~xml
<compilerarg value="-Xlint:unchecked"/>
<compilerarg value="-Xlint:deprecation"/>
~~~

Or:

~~~xml
<compilerarg value="-Xlint:all"/>
~~~

`-Xlint:all` can produce many more warnings, including ones not previously displayed. Enable it in a controlled change, review new warnings, and agree on a handling policy before applying `-Werror`.

## 5. Passing Compiler Options with `<compilerarg>`

Not every `javac` option has a dedicated attribute on Ant `<javac>`. The nested `<compilerarg>` element lets you pass arguments directly to the compiler adapter.

Example:

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       encoding="UTF-8"
       debug="true"
       deprecation="true"
       includeantruntime="false">
    <compilerarg value="-Xlint:unchecked"/>
    <compilerarg value="-Xlint:deprecation"/>
</javac>
~~~

Each `<compilerarg value="..."/>` supplies a single argument. Using multiple separate elements makes each argument's boundary clear, especially for options that take an additional value.

Example passing `--release` and the version number as two arguments:

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       encoding="UTF-8"
       includeantruntime="false">
    <compilerarg value="--release"/>
    <compilerarg value="17"/>
</javac>
~~~

With the `javac` compiler from JDK 9 onward, `--release 17` instructs the compiler to apply the language level, bytecode format, and public Java API set corresponding to Java 17. This is usually preferable to just setting `source` and `target` when compiling on a newer JDK while preserving compatibility with an older Java version.

Do not combine `--release` with `source`/`target` in the same compiler invocation. Choose one consistent configuration approach and ensure the compiler actually supports that option.

### 5.1. Common compilerarg Options

| Argument | Purpose | Notes |
|---|---|---|
| `-Xlint:unchecked` | Warn about unchecked generic operations | Useful when working with raw types or unsafe casts |
| `-Xlint:deprecation` | Detailed warnings when using deprecated APIs | Can be combined with `deprecation="true"` |
| `-Xlint:all` | Enable multiple lint warning categories | May produce many warnings to address |
| `-Werror` | Treat warnings as compiler errors | Only enable when the team has existing warnings under control |
| `-parameters` | Record method/constructor parameter names in class files | Useful for reflection and frameworks reading parameter names; requires Java compiler support |
| `-proc:none` | Disable annotation processing during compilation pass | Use only if the project does not need annotation processors for code generation or checking |
| `--release 17` | Select API, syntax, and bytecode compatible with Java 17 | Requires JDK 9 or later compiler |
| `-Akey=value` | Pass option to annotation processor | Option name depends on processor |

Example combining lint and retaining parameter names:

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       encoding="UTF-8"
       includeantruntime="false">
    <compilerarg value="-Xlint:unchecked"/>
    <compilerarg value="-Xlint:deprecation"/>
    <compilerarg value="-parameters"/>
</javac>
~~~

Example configuring an annotation processor:

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       includeantruntime="false">
    <compilerarg value="-Aconfig=src/main/resources/processor.properties"/>
</javac>
~~~

The compiler forwards `-A` options to annotation processors. A processor must declare and support that option; otherwise, the compiler may report the option as unrecognized or unused.

### 5.2. Passing Multi-Part Options

For options that require a separate value, pass each part as a separate argument:

~~~xml
<compilerarg value="--release"/>
<compilerarg value="17"/>
~~~

Do not combine two parts into a single string if the compiler expects two arguments. The `line` attribute can be used to pass a line of arguments, but separate `value` elements are usually easier to read and avoid mistakes.

Some JVM options starting with `-J`, such as `-J-Xmx2g`, are only meaningful when invoking the `javac` executable in forked mode. They control the JVM running the compiler, not source language or bytecode options. If Ant is compiling in-process, `-J` cannot be used the same way as with an external javac process.

## 6. Combining encoding, debug, deprecation, and compilerarg

A compile target can group common choices into a shared configuration:

~~~xml
<property name="src.main" location="src/main/java"/>
<property name="classes.dir" location="build/classes"/>
<property name="java.release" value="17"/>

<target name="compile">
    <mkdir dir="${classes.dir}"/>
    <javac srcdir="${src.main}"
           destdir="${classes.dir}"
           encoding="UTF-8"
           debug="true"
           debuglevel="source,lines,vars"
           deprecation="true"
           includeantruntime="false">
        <compilerarg value="--release"/>
        <compilerarg value="${java.release}"/>
        <compilerarg value="-Xlint:unchecked"/>
        <compilerarg value="-Xlint:deprecation"/>
    </javac>
</target>
~~~

This configuration means:

1. Sources are read using UTF-8.
2. Bytecode contains debug metadata including source, line numbers, and local variables as supported by the compiler.
3. The compiler reports usage of deprecated APIs.
4. The compiler receives lint warnings for unchecked operations and deprecation.
5. A JDK 9+ compiler generates output for the Java release set in the `java.release` property.

If `-Werror` is used, any warning considered a warning by the compiler may be promoted to an error. Only add this option when the project has resolved existing warnings or has a clear warning-management process.

## 7. Distinguishing Ant Options from javac-Specific Options

Some settings have dedicated attributes on the Ant `<javac>` task, while others must be passed via `<compilerarg>`.

| Goal | Ant Configuration | Related Compiler Option |
|---|---|---|
| Read source as UTF-8 | `encoding="UTF-8"` | `-encoding UTF-8` |
| Generate debug metadata | `debug="true"` | `-g` |
| Choose debug metadata groups | `debuglevel="lines,vars,source"` | `-g:lines,vars,source` |
| Report deprecation | `deprecation="true"` | `-deprecation` or equivalent lint depending on compiler |
| Warn on unchecked | Nested `<compilerarg>` | `-Xlint:unchecked` |
| Restrict target Java API/bytecode | `release` if supported by Ant version, or `<compilerarg>` | `--release 17` |
| Retain parameter names | Nested `<compilerarg>` | `-parameters` |

When an Ant attribute provides direct configuration, use that attribute so the buildfile expresses intent clearly. Use compilerarg for options without a dedicated attribute or when compiler-specific features are needed.

Avoid passing the same option redundantly via both an Ant attribute and `<compilerarg>` unless you understand how the adapter builds the command line. For instance, do not use both `encoding="UTF-8"` and manually pass `-encoding UTF-8`; duplicate configurations make the build harder to read and can cause conflicts if values differ.

## 8. How In-Process and Forked Compiler Execution Affect Options

The `<javac>` task can compile inside Ant's process or invoke the compiler in a separate process.

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       fork="false"
       encoding="UTF-8"
       includeantruntime="false"/>
~~~

With `fork="false"` (the default), Ant typically uses the compiler inside the JVM running Ant via the compiler adapter. Compilerargs supported by the adapter are passed to that compiler.

If you need to invoke a separate `javac` executable:

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       fork="true"
       executable="/opt/jdk-17/bin/javac"
       encoding="UTF-8"
       includeantruntime="false">
    <compilerarg value="--release"/>
    <compilerarg value="17"/>
    <compilerarg value="-Xlint:deprecation"/>
</javac>
~~~

On Windows, `executable` typically points to `bin/javac.exe`. When forked, Ant launches the external compiler; options must match that executable and JDK version. The `fork` setting does not alter the JVM running Ant.

Compilerarg options do not always work with every compiler. For example, `-Xlint` and `--release` are `javac` options; if switching to another compiler adapter, verify the equivalent syntax. `-J...` options require invoking a forked executable and are not interpreted as normal compiler options during in-process compilation.

## 9. Java and Compiler Version Compatibility

Compiler options have their own lifecycles. Older JDKs may not understand options added in newer JDKs; conversely, a newer compiler may accept options yet generate output incompatible with the target runtime if misconfigured.

Several guidelines:

- `encoding`, `debug`, `debuglevel`, and `deprecation` are common configurations on Ant's `<javac>` task.
- `-Xlint` is a `javac`-specific option group; lint categories and warnings can change between JDK versions.
- `--release` has existed since JDK 9. JDK 8 compilers do not support this option.
- `-parameters` has existed since Java 8 and requires compiler support.
- `-Werror` can cause a build to start failing when a newer JDK adds warnings or changes warning levels.
- Compilers other than `javac` may have different option syntax and support levels.

If the project must run on Java 17 while the build agent uses JDK 21, you can use the JDK 21 compiler with `--release 17`. This restricts public Java APIs and bytecode to release 17, but does not automatically guarantee that third-party libraries are also Java 17 compatible. Dependencies and runtime still need verification.

## 10. Example Separate Compile Targets for Main and Test

You can share encoding, debug, and compilerarg across main and test code using properties or appropriate macros/taskdefs. A direct example:

~~~xml
<property name="main.src" location="src/main/java"/>
<property name="test.src" location="src/test/java"/>
<property name="main.classes" location="build/classes"/>
<property name="test.classes" location="build/test-classes"/>

<path id="compile.classpath">
    <fileset dir="lib">
        <include name="*.jar"/>
    </fileset>
</path>

<target name="compile">
    <mkdir dir="${main.classes}"/>
    <javac srcdir="${main.src}"
           destdir="${main.classes}"
           encoding="UTF-8"
           debug="true"
           debuglevel="source,lines,vars"
           deprecation="true"
           includeantruntime="false">
        <classpath refid="compile.classpath"/>
        <compilerarg value="-Xlint:unchecked"/>
    </javac>
</target>

<target name="test-compile" depends="compile">
    <mkdir dir="${test.classes}"/>
    <javac srcdir="${test.src}"
           destdir="${test.classes}"
           encoding="UTF-8"
           debug="true"
           debuglevel="source,lines,vars"
           deprecation="true"
           includeantruntime="false">
        <classpath>
            <pathelement location="${main.classes}"/>
            <path refid="compile.classpath"/>
        </classpath>
        <compilerarg value="-Xlint:unchecked"/>
    </javac>
</target>
~~~

Test code sees main classes via the classpath adding `${main.classes}`. Both compile passes use the same encoding and debug level for consistent results. The project can add test-specific libraries to the `test-compile` target's classpath.

## 11. Diagnosing Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Vietnamese characters corrupted or illegal character reported | Source encoding differs from encoding used by compiler | Check actual file charset and set `encoding` correctly |
| Local compile works but CI fails on characters | Relying on different default charsets across environments | Declare encoding explicitly, usually UTF-8 |
| Debugger does not show line numbers | Debug metadata not generated or missing `lines` | Enable `debug="true"` and check `debuglevel` |
| Debugger does not show local variables | `vars` metadata absent or compiler unsupported | Enable `debuglevel` with `vars`, check compiler and class files |
| Deprecated APIs present but no detailed warnings | Appropriate deprecation/lint not enabled | Enable `deprecation="true"` and/or `-Xlint:deprecation` |
| Build fails after adding `-Werror` | Existing warnings promoted to errors | Resolve warnings first or remove `-Werror` during transition |
| `invalid flag: --release` | Compiler in use is too old or not a compatible javac | Check actual JDK/compiler; `--release` requires JDK 9+ |
| `compilerarg` unrecognized | Option does not belong to current compiler or adapter | Consult compiler docs, check adapter and fork mode |
| `-J-Xmx...` has no effect | Compiler is running in-process | Use `fork="true"` and javac executable if compiler JVM options are needed |
| Parameter names unavailable via reflection | Parameter metadata not generated | Add `-parameters` and recompile |

When investigating, identify the actual compiler first. With `fork="false"`, the compiler usually belongs to the JDK running Ant. With `fork="true"`, check `executable`. Then inspect verbose logs to see whether options were passed.

You can run:

~~~bash
ant -verbose compile
ant -debug compile
javac -version
~~~

If Ant uses a separate executable, run that exact `javac` path with `-version`; running `javac -version` from PATH may point to a different JDK.

## 12. Recommended Project Configuration Conventions

A maintainable build should standardize the following choices:

- Save Java sources using one consistent charset and declare `encoding` explicitly.
- Choose `debug`/`debuglevel` according to development, testing, and operational needs.
- Enable deprecation/lint to catch outdated APIs before upgrading JDKs or libraries.
- Only use `-Werror` once the baseline warning count is controlled.
- Use `<compilerarg>` for options truly needed and supported by the compiler.
- Explicitly specify the target Java version with `--release` when supported by the compiler, rather than relying solely on the JDK running Ant.
- Pin JDK/compiler and Ant versions in CI to avoid differences across machines.
- Avoid passing the same option redundantly through both Ant attributes and compilerarg.
- Log Java/compiler versions when diagnosing build issues.

Configuration can be separated by purpose:

| Goal | Encoding | Debug | Deprecation/lint | Other compilerarg |
|---|---|---|---|---|
| Development compile | UTF-8 | Fully enabled | Warnings enabled | `-Xlint:unchecked` |
| CI quality check | UTF-8 | Per project policy | Lint enabled | Can enable `-Werror` once warnings are clean |
| Release artifact | UTF-8 | Per release policy | Pre-release check enabled | `--release` to pin Java target, if supported |

The configurations above are organizational suggestions. Some teams retain debug metadata in release artifacts to aid production troubleshooting; others disable or reduce metadata. Standardize according to operational needs and product security policies.

## Conclusion

In Ant `<javac>`, `encoding` determines how source is read, `debug` and `debuglevel` determine metadata assisting debuggers, and `deprecation` enables notices about deprecated APIs. Nested `<compilerarg>` extends configuration with compiler options such as `-Xlint`, `-Werror`, `-parameters`, or `--release`. Choose options matching the actual compiler, pin the project's encoding and Java release, and verify the configuration on the same JDK/Ant environment used by CI.
