# Compiler API: Configuring Encoding, Classpath, and Output Location

## Lesson Objectives

When compiling Java code directly inside an application using the **Java Compiler API**, three configurations must be controlled explicitly:

1. **Encoding**: which charset the compiler uses to decode the bytes of **.java** source files.
2. **Classpath**: where the compiler finds dependent classes, interfaces, and libraries.
3. **Output location**: which directory the compiled **.class** files are written to.

After this lesson, you will know how to configure all three through **javax.tools.JavaCompiler**, **StandardJavaFileManager**, and current **javac** options; distinguish compile-time paths from runtime paths; run a Java 17+ example yourself; and diagnose common errors.

**Scope:** This lesson focuses on the standard Java Compiler API still supported in modern JDKs. Use **JDK 17 or later** to run the examples. Obsolete build mechanisms are not used.

## 1. Why Must All Three Be Configured?

Suppose an application has a Java program that reads source code containing Vietnamese text, calls a method from a separate library, and then produces bytecode to run. The three configurations answer three different questions:

| Configuration | What data does it read/write? | If misconfigured |
| --- | --- | --- |
| **Encoding** | Bytes in **.java** files → source code characters | Garbled characters, source read/compile errors, or corrupted string literals |
| **Classpath** | **.class** directories and JARs containing types referenced by the source | **package ... does not exist**, **cannot find symbol** even though the library file exists on disk |
| **Class output** | Target directory for newly generated **.class** files | Files fail to be created, end up in the wrong place, or the run step cannot find the classes |

A basic diagram:

~~~text
Source .java (UTF-8)
       │
       ▼
JavaCompiler + StandardJavaFileManager
       │                         ▲
       │                         │
       │                  CLASS_PATH: directories/JARs
       │                  containing compiled dependencies
       ▼
CLASS_OUTPUT: directory for .class files
       │
       ▼
java -cp ... command or runtime module path
       │
       ▼
Program runs
~~~

**Core point:** Encoding determines how source is read; classpath determines **inputs for type resolution**; class output determines **where results are written**. They are independent configurations. Successful compilation also **does not automatically configure the runtime classpath** when running in another JVM process.

## 2. Modern APIs to Use

Key components of **javax.tools**:

| API | Role |
| --- | --- |
| **ToolProvider.getSystemJavaCompiler()** | Obtains the standard Java compiler available in the current runtime |
| **JavaCompiler.getStandardFileManager(...)** | Creates a file manager that manages sources, dependencies, and output destinations |
| **StandardJavaFileManager.getJavaFileObjectsFromPaths(Collection<Path>)** | Converts source paths into compilation units |
| **StandardJavaFileManager.setLocationFromPaths(...)** | Assigns a list of paths to **CLASS_PATH**, **CLASS_OUTPUT**, or another location |
| **JavaCompiler.getTask(...).call()** | Creates and then executes a compilation task with options, diagnostics, and sources |
| **DiagnosticCollector<JavaFileObject>** | Collects errors/warnings to explain compilation failures |

**Having the Compiler API does not mean every JVM has a compiler.** The **java.compiler** API may be present while the **jdk.compiler** implementation is absent in a custom runtime image; in that case **ToolProvider.getSystemJavaCompiler()** can return **null**. Run the compilation step on a JDK with a compiler, or package the compiler module when building a custom runtime image.

### Sample Workflow

~~~text
1. Obtain JavaCompiler, check that it is non-null
2. Create DiagnosticCollector
3. Open StandardJavaFileManager with an explicit charset
4. Set CLASS_PATH and CLASS_OUTPUT
5. Convert .java sources into JavaFileObject instances
6. Create CompilationTask, pass compiler options
7. Call call(), check Boolean.TRUE.equals(...)
8. Read diagnostics if failed or warnings occurred
9. Close the file manager using try-with-resources
~~~

Use **getTask(...)** when you need fine-grained control over source files, the file manager, classpath, and diagnostics. The **JavaCompiler.run(...)** method exists and suits simple CLI-like invocations, but does not give you the same degree of file manager control.

## 3. Encoding: Decoding Source Code Accurately

### 3.1. Which Encodings Must Be Distinguished?

- **Source encoding** determines how the compiler converts bytes from **.java** files into characters; configured via **StandardCharsets.UTF_8** on the file manager and/or the **-encoding UTF-8** option.
- **Runtime data file encoding** (CSV, JSON, config files...) is an independent decision of the code reading/writing runtime data.
- **.class** files are a binary bytecode format; specifying **-encoding UTF-8** does not mean the output becomes a "UTF-8 class file".
- **Console/terminal encoding** affects how text is displayed when the program runs and does not replace source encoding.

In new projects, **UTF-8** is the practical choice to preserve Vietnamese characters, Unicode symbols, and consistent behavior across developer machines, CI, and containers. Even if the environment defaults to UTF-8, declaring it explicitly makes verification and reproducibility easier.

### 3.2. Setting Encoding When Creating StandardJavaFileManager

~~~java
// Illustrative snippet; requires JavaCompiler compiler and diagnostics.
try (StandardJavaFileManager fm =
        compiler.getStandardFileManager(
                diagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {
    // fm reads JavaFileObject instances from filesystem files using UTF-8.
}
~~~

- **StandardCharsets.UTF_8** specifies the charset for the file manager.
- **Locale.ROOT** affects the language/locale of diagnostic messages, not the source charset.
- **try-with-resources** closes the file manager at the proper lifecycle boundary, even if compilation fails.

This snippet requires importing **java.nio.charset.StandardCharsets**, **java.util.Locale**, and classes from **javax.tools**; a complete runnable example is in section 6.

### 3.3. Corresponding javac Options

~~~bash
javac -encoding UTF-8 --release 17 -d build/classes src/example/Main.java
~~~

In **JavaCompiler.getTask(...)**, pass compiler options as a list of separate elements:

~~~java
// Illustrative snippet:
List<String> options = List.of(
        "--release", "17",
        "-encoding", "UTF-8");
~~~

**Do not** pass the whole string **"-encoding UTF-8"** as a single element because the API expects option tokens and does not split strings like a shell. If you both pass a charset to the file manager and use **-encoding**, keep them consistent as shown.

**--release 17** specifies the Java 17 language, classfile version, and platform APIs the source is allowed to use. It addresses target version compatibility and **does not replace encoding**. When using **--release**, do not combine it with **-source** and **-target**.

### 3.4. Handling Encoding Errors

If a source is saved as UTF-8 while the compiler decodes it with a different charset, you may see **unmappable character for encoding ...** errors, invalid characters, or unexpected string contents. Check:

1. **Actual bytes** of the source file in the repository/artifact and the encoding the IDE used when saving.
2. The charset passed to the file manager; whether the **-encoding** option is overridden by another configuration.
3. If sources are generated automatically, whether the generating code wrote with the right charset (for example **Files.writeString(path, text, StandardCharsets.UTF_8)**).
4. Verify that the terminal running the program supports Unicode output; do not confuse display issues with compilation errors.

Avoid "fixing" errors by stripping Vietnamese diacritics from source code or implicitly changing the JVM-wide default encoding.

## 4. Classpath: Where to Find Dependent Classes

### 4.1. What Does the Classpath Contain?

When compiling normal sources on the **classpath** (unnamed module), the compiler needs to locate the classes used by the source, which may reside in:

- Directories containing a compiled **package/.../*.class** tree.
- **.jar** files containing dependency bytecode.
- Input locations organized in a layout supported by the compiler.

For example, if the application source imports **example.lib.Message** and that class is located at:

~~~text
build/lib-classes/example/lib/Message.class
~~~

The classpath must contain **build/lib-classes**, i.e., **the root of the package tree**, not **Message.class** or **example/lib/**.

### 4.2. Specifying CLASS_PATH in StandardJavaFileManager

~~~java
// Illustrative snippet; fm is StandardJavaFileManager:
Path compiledLibrary = Path.of("build/lib-classes").toAbsolutePath();
Path thirdPartyJar = Path.of("libs/helper.jar").toAbsolutePath();

fm.setLocationFromPaths(
        StandardLocation.CLASS_PATH,
        List.of(compiledLibrary, thirdPartyJar));
~~~

- Each **Path** is a directory containing classes or a suitable JAR; passing **Collection<Path>** avoids OS-dependent classpath string concatenation.
- Passed locations must exist and be accessible in the way the compiler expects.
- Setting **CLASS_PATH** replaces paths previously assigned to the file manager. For multi-step builds, pass **all dependencies** needed by the current step.
- If a step has no external dependencies, you can pass **List.of()** so that step's classpath is empty; standard JDK classes are still located via the platform mechanism.

The complete program in section 6 compiles a library first, then puts the library's output directory onto **CLASS_PATH** to compile the application.

### 4.3. Corresponding javac Options

~~~bash
# Bash: Linux/macOS
javac -encoding UTF-8 --release 17 \
    -classpath "build/lib-classes:libs/helper.jar" \
    -d build/app-classes src/app/example/app/Main.java
~~~

~~~powershell
# PowerShell: Windows
javac -encoding UTF-8 --release 17 -classpath "build/lib-classes;libs/helper.jar" -d build/app-classes src/app/example/app/Main.java
~~~

- For a **string-formatted** classpath on Windows, use **;** to separate entries; on Linux/macOS use **:**.
- In a Java program building a path string manually, **File.pathSeparator** or **File.pathSeparatorChar** is the platform-appropriate choice. When using **setLocationFromPaths(...)**, you do not need to concatenate separators yourself.
- A directory containing **.java source files** does not automatically substitute for a directory containing compiled **.class** files.
- **Runtime classpath** is determined by the **java -cp** command or runtime environment, and may differ completely from the compile-time classpath.

If the application uses **named modules**, do not mix concepts: module dependencies typically use **module path**, **module-info.java**, and locations like **StandardLocation.MODULE_PATH** in the file manager. The lesson's example intentionally uses the classpath to focus directly on the three requested configurations.

## 5. Output Location: Controlling Where `.class` Files Go

### 5.1. Setting CLASS_OUTPUT via File Manager

~~~java
// Illustrative snippet; directory must exist before setting:
Path outputDir = Path.of("build/classes").toAbsolutePath();
Files.createDirectories(outputDir);

fm.setLocationFromPaths(
        StandardLocation.CLASS_OUTPUT,
        List.of(outputDir));
~~~

**CLASS_OUTPUT** takes **a single directory** as the bytecode output root. With the standard file manager, create that directory beforehand. The compiler organizes classes by package:

~~~text
build/classes/
└── example/
    └── app/
        └── Main.class
~~~

**CLASS_OUTPUT** is not a path to a single **Main.class** file, nor a list of multiple directories. When compiling multiple source groups into different directories, use appropriately configured tasks/file managers for each group.

### 5.2. Corresponding javac Options and Cases to Distinguish

~~~bash
javac -encoding UTF-8 --release 17 \
    -d build/classes src/example/app/Main.java
~~~

**-d** specifies the destination for writing **.class** files. Related options/locations with different functions:

| Option / Location | Function |
| --- | --- |
| **-d** / **StandardLocation.CLASS_OUTPUT** | Destination for emitted **.class** files |
| **-s** / **StandardLocation.SOURCE_OUTPUT** | Destination for **.java** files generated by annotation processors, when the project uses processors |
| **-classpath** / **StandardLocation.CLASS_PATH** | Where to find dependent classes/JARs for the compile step |
| **--module-path** / **StandardLocation.MODULE_PATH** | Where to find modules when compiling modules |
| **--source-path** / **StandardLocation.SOURCE_PATH** | Where to look for additional sources, if the workflow needs the compiler to search a source path |

The file manager does not create **distributable JARs**, copy resources, clean stale **.class** files, or construct the runtime classpath. Those tasks belong to the build/packaging pipeline (such as Gradle, Maven, or a custom packaging tool).

### 5.3. Why Separating Outputs Matters

A clear pipeline can separate directories:

~~~text
build/tools/       -> classes for the program invoking the Compiler API
build/lib-classes/ -> library classes compiled first
build/app-classes/ -> application classes using the library
~~~

Benefits:

- Easy to verify which step produced which files.
- Easy to set the classpath for subsequent dependent steps.
- Avoids cluttering source directories and prevents accidentally picking up stale bytecode.
- Convenient for testing, packaging, and wiping outputs cleanly for reproducible builds.

If a compilation fails, some previous output files may remain. A build system should handle stale output data intentionally, especially when incremental compilation is involved.

## 6. Complete Runnable Java 17+ Example

The following example uses the **Compiler API** to compile two small classpath-based projects:

- **Library**: provides a method returning a UTF-8 Vietnamese string.
- **Application**: imports that library and prints the string.
- **Build driver**: configures **UTF-8**, **CLASS_PATH**, and **CLASS_OUTPUT** in both steps.

The example requires no frameworks or libraries outside the JDK. Run the commands in the **compiler-config/** directory.

### 6.1. Directory Layout Before Compiling

~~~text
compiler-config/
├── CompileProject.java
└── src/
    ├── lib/
    │   └── example/lib/Message.java
    └── app/
        └── example/app/Main.java
~~~

**src/lib/example/lib/Message.java**

~~~java
package example.lib;

public final class Message {
    private Message() {}

    public static String hello() {
        return "Xin chào Java";
    }
}
~~~

**src/app/example/app/Main.java**

~~~java
package example.app;

import example.lib.Message;

public final class Main {
    public static void main(String[] args) {
        System.out.println(Message.hello());
    }
}
~~~

At this point, **Main.java** cannot be compiled standalone if the compiler cannot see **example.lib.Message**.

### 6.2. Program Driving JavaCompiler

**CompileProject.java** in the root directory:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;
import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.StandardLocation;
import javax.tools.ToolProvider;

public final class CompileProject {
    public static void main(String[] args) throws IOException {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException(
                "Compiler unavailable: a JDK with the jdk.compiler module is required");
        }

        Path libOut = Path.of("build/lib-classes").toAbsolutePath();
        Path appOut = Path.of("build/app-classes").toAbsolutePath();
        Files.createDirectories(libOut);
        Files.createDirectories(appOut);

        compile(compiler, Path.of("src/lib/example/lib/Message.java"),
                libOut, List.of());
        compile(compiler, Path.of("src/app/example/app/Main.java"),
                appOut, List.of(libOut));

        System.out.println("COMPILE_OK");
    }

    private static void compile(JavaCompiler compiler, Path source,
                                Path output, List<Path> classpath)
            throws IOException {
        DiagnosticCollector<JavaFileObject> diagnostics =
                new DiagnosticCollector<>();

        try (StandardJavaFileManager fm =
                     compiler.getStandardFileManager(
                         diagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {
            fm.setLocationFromPaths(StandardLocation.CLASS_OUTPUT,
                    List.of(output));
            fm.setLocationFromPaths(StandardLocation.CLASS_PATH, classpath);

            Iterable<? extends JavaFileObject> units =
                    fm.getJavaFileObjectsFromPaths(List.of(source));

            List<String> options = List.of(
                    "--release", "17", "-encoding", "UTF-8");

            Boolean ok = compiler.getTask(
                    null, fm, diagnostics, options, null, units).call();

            if (!Boolean.TRUE.equals(ok)) {
                for (Diagnostic<? extends JavaFileObject> d
                        : diagnostics.getDiagnostics()) {
                    String file = d.getSource() == null
                            ? "<unknown>" : d.getSource().getName();
                    System.err.printf(Locale.ROOT, "%s:%d: %s%n",
                            file, d.getLineNumber(), d.getMessage(Locale.ROOT));
                }
                throw new IllegalStateException("Compile failed: " + source);
            }
        }
    }
}
~~~

### 6.3. Reading the Code by the Three Configurations

**Encoding** is specified in two places with the same value:

~~~java
compiler.getStandardFileManager(
        diagnostics, Locale.ROOT, StandardCharsets.UTF_8);

List<String> options = List.of(
        "--release", "17", "-encoding", "UTF-8");
~~~

**Classpath** for the library compilation is empty; for the application compilation, it contains the output directory created in the previous step:

~~~java
compile(compiler, Path.of("src/lib/example/lib/Message.java"),
        libOut, List.of());

compile(compiler, Path.of("src/app/example/app/Main.java"),
        appOut, List.of(libOut));
~~~

**Output location** for the two compilations is distinct:

~~~java
fm.setLocationFromPaths(StandardLocation.CLASS_OUTPUT,
        List.of(output));
~~~

The snippets in section 6.3 are only for explaining lines inside **CompileProject.java**; do not create extra files from them.

### 6.4. Compile the Driver and Run

On **Bash (Linux/macOS)**:

~~~bash
mkdir -p build/tools
javac -encoding UTF-8 -d build/tools CompileProject.java
java -cp build/tools CompileProject
java -cp "build/app-classes:build/lib-classes" example.app.Main
~~~

On **Windows PowerShell**:

~~~powershell
New-Item -ItemType Directory -Force build/tools | Out-Null
javac -encoding UTF-8 -d build/tools CompileProject.java
java -cp build/tools CompileProject
java -cp "build/app-classes;build/lib-classes" example.app.Main
~~~

On a valid run, **the first java command** (the Compiler API driver) prints to stdout:

~~~text
COMPILE_OK
~~~

**The second java command** (the compiled application) prints to stdout:

~~~text
Xin chào Java
~~~

There is no third output line from the example code. **javac** prints no success message by default.

### 6.5. Inspecting the Structure After Compilation

~~~text
compiler-config/
├── build/
│   ├── tools/CompileProject.class
│   ├── lib-classes/example/lib/Message.class
│   └── app-classes/example/app/Main.class
├── CompileProject.java
└── src/...
~~~

The **CompileProject** program is loaded from **build/tools**. The **Message.class** library and **Main.class** application reside in two independent classpath roots. When running Main, **both roots** must be supplied because the JVM also needs to locate the library class.

**Verified result:** the layout and program above compile and run successfully with OpenJDK 24 using the exact APIs and commands shown.

### 6.6. Experiments to See Each Configuration's Role Clearly

1. **Remove the library from compile classpath:** change the last argument of the application's **compile(...)** call from **List.of(libOut)** to **List.of()**. Compiling Main fails because the compiler cannot resolve **example.lib.Message**; diagnostics typically report package does not exist / cannot find symbol. Restore the argument afterward.
2. **Remove the library from runtime classpath:** keep compilation successful, and run only **java -cp build/app-classes example.app.Main**. The JVM cannot find the **Message** dependency at execution time; it typically throws **NoClassDefFoundError** with an underlying class-loading cause. Add **build/lib-classes** back to the runtime classpath.
3. **Change class output:** replace **build/app-classes** with **build/new-app-classes**, re-run the driver, and pass the new path to **java -cp**. The compiler creates the package layout in the new directory.
4. **Test Unicode source:** verify **Message.java** is saved as UTF-8 and prints **Xin chào Java**. If using a file encoded differently, fix encoding consistently from source generation/saving through compiler reading; do not diagnose solely from how the console renders characters.

## 7. Practical Diagnostic and Error-Handling Rules

### 7.1. When the Compiler Returns `false`

**JavaCompiler.CompilationTask.call()** returns **Boolean**. When it returns **false**, that is a normal compilation failure: read **DiagnosticCollector**. Do not merely print **Compilation failed** while discarding location and cause.

Information to record for each diagnostic:

- **kind**: ERROR, WARNING, or another message kind.
- **source**: the offending source file, if present.
- **line/column**: line and column numbers, which may be unavailable for some diagnostics.
- **message**: error description in the specified locale.
- **compiler options and relevant paths**: log only non-sensitive portions appropriate for diagnostic privileges.

The complete example handled errors using **Boolean.TRUE.equals(ok)** and reported file/line. In production applications, return structured error results instead of only printing to stderr; guard paths/strings that could contain sensitive data.

### 7.2. When Configuration Exceptions Occur

Some mistakes surface **before** calling **call()**:

| Issue | Check point | Resolution |
| --- | --- | --- |
| **ToolProvider.getSystemJavaCompiler() == null** | Runtime does not provide a Java compiler | Use an appropriate JDK or include the compiler module in the runtime image |
| **setLocationFromPaths(CLASS_OUTPUT, ...)** fails | Destination does not exist, is not a directory, or is inaccessible | Create the directory first; check permissions and path |
| **IOException** reading source/writing output | Missing file, permission/disk issue | Log cause with path, handle I/O errors clearly |
| **IllegalArgumentException** on options/location | Unsupported option, invalid parameter, or invalid path form | Check options list, API, and running JDK |
| **call() == false** | Compiler found errors in source or references | Read diagnostics; check encoding, classpath, source |
| **Runtime ClassNotFoundException / NoClassDefFoundError** | JVM cannot see required classes at runtime | Check runtime classpath/module path, not only compile time |

Do not use **catch (Throwable)** to hide all compiler failures. Separating file manager configuration errors, I/O errors, and Java source errors lets the system report accurately.

### 7.3. Quick Decision Table

| Symptom | Primary cause | Action needed |
| --- | --- | --- |
| Garbled Vietnamese text or character errors | Source encoding and compiler encoding mismatch | Check source bytes, editor, **-encoding**, file manager charset |
| **package x does not exist** | Missing class/JAR on the task's **CLASS_PATH** | Verify dependency output and package-root classpath |
| **cannot find symbol** for an already-built class | Wrong package/class name, missing or wrong dependency | Check imports, dependency version, and actual artifacts |
| Compiles OK yet **NoClassDefFoundError** at runtime | Runtime classpath missing dependency | Supply all required directories/JARs in **java -cp** |
| **.class** appears next to source instead of build dir | Output destination not configured properly | Use **CLASS_OUTPUT** or **-d** |
| Output file cannot be created | Directory, file permission, or disk space issue | Create output directory and handle IOException |
| Using Java APIs newer than target level | **--release** is lower than the APIs used by the code | Only use APIs in the target release, or raise target per product requirements |
| Compilation passes on local machine and fails intermittently in CI | Relying on default classpath/charset, or stale output left behind | Explicitly declare charset, dependencies, output, and clean artifacts per build lifecycle |

### 7.4. Keeping Configuration Reproducible and Safe

- Derive paths from an explicit **workspace/base directory** rather than arbitrarily depending on the hosting process's working directory.
- Normalize paths with **Path.toAbsolutePath().normalize()** when logging, comparing, or configuring the file manager; verify existence and read/write permissions before heavy steps.
- Only allow directories/JARs from an approved dependency set; do not automatically download or compile untrusted source code with the main application's privileges.
- Each compilation task should have explicit sources, classpath, output, and options; create a new task per compilation. Do not reuse the same **CompilationTask** to call **call()** multiple times.
- Close **StandardJavaFileManager** when finished. Sharing a file manager across a designed lifecycle is possible, but resources, caches, and concurrency must be managed carefully.
- When annotation processors are needed, configure processor paths and **SOURCE_OUTPUT** explicitly for the target; do not confuse **application classpath** with where processors are discovered. Processor settings must align with the project's security and build policies.
- Test using the **JDK/--release** and packaging used in the target environment; a single run on a developer machine does not prove all dependencies or JDK versions are compatible.

## 8. Adoption Checklist

Before integrating `JavaCompiler` into a tool or custom build system, verify:

- **Sources:** which **.java** files are compiled; what encoding do they actually use?
- **Charset:** is the file manager created with **UTF-8** (or the data's true charset) and are options consistent?
- **Dependencies:** does the classpath contain the exact package-root directories and all JARs required for compilation?
- **Modules:** are sources classpath-based or named modules; are the right classpath/module path options used?
- **Output:** is **CLASS_OUTPUT** a writable directory; are sources separated from generated bytecode?
- **Compatibility:** is **--release** specified to match the target runtime?
- **Diagnostics:** is **call()** checked, and do error reports include file/line and error kind with appropriate detail?
- **Runtime:** after compiling, does the execution command's classpath/module path include all required classes and dependencies?
- **Build hygiene:** is there a strategy to clean old outputs so stale classes are never accidentally used?

## 9. Practice Exercises

1. Add a valid JAR to the application compilation step's **CLASS_PATH** and call an API from that JAR. Ensure the JAR is also present on the runtime classpath.
2. Change the library's class output to **build/common-classes** and update only the dependent locations. Explain why **import example.lib.Message** does not need to change.
3. Replace **--release 17** with a release level appropriate for your current JDK and target runtime. Try calling an API that does not exist in the target release and observe the compiler diagnostics.
4. Use **Files.writeString(..., StandardCharsets.UTF_8)** to programmatically generate source containing Vietnamese text; compile via the Compiler API and verify stdout does not lose diacritics.
5. Write tests for two cases: compiling with a missing dependency must fail with diagnostics, and compiling properly must create **Main.class** in the designated **CLASS_OUTPUT**.

## Conclusion

In the Java Compiler API, configure the three elements under a clear contract:

**UTF-8 on both the file manager and compiler options → CLASS_PATH containing the exact dependencies for each task → CLASS_OUTPUT as an explicit bytecode directory.**

After compilation, the **runtime classpath or module path** is an independent configuration that must be set for the running program. When errors occur, inspect the right layer: source bytes, dependency paths, output permissions/location, and diagnostics. Explicitly defining these parameters keeps builds reproducible, testable, and easy to diagnose on modern JDKs.

**Official references:**

- [JavaCompiler — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaCompiler.html)
- [StandardJavaFileManager — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/StandardJavaFileManager.html)
- [StandardLocation — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/StandardLocation.html)
- [javac: -encoding, -classpath, -d, --release — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html)