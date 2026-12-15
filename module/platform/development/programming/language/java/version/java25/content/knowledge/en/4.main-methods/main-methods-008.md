# Troubleshooting Entry-Point Errors and Compatibility with Launchers, IDEs, and Packaging Tools

## 1. Objectives and Real-World Scenarios

When learning Java 25, you can write a program in just a few lines in a **compact source file**, using an **instance main** method without declaring an explicit class. The program runs when invoking **java Hello.java**, yet it might not show a Run button in an older IDE, packaging tools might report no main class found, or running the JAR on an older JDK might fail.

The lesson **Troubleshooting Entry-Point Errors and Compatibility with Launchers, IDEs, and Packaging Tools**, part of the **Main Methods** chapter of **JAVA_VERSION_JAVA25**, guides you to locate the true source of errors instead of arbitrarily changing `main` syntax. This knowledge applies to compact source programs, command-line applications, Java 25 exercises, and applications packaged for distribution.

After this lesson, you will be able to:

1. Distinguish **compilation errors**, **entry-point selection errors**, **instance creation errors**, **classpath/module path errors**, **JAR manifest errors**, and **exceptions thrown by the application after `main` starts**.
2. Correctly apply Java 25's `main` selection rules, including **static/instance**, **with or without `String[]`**, accessible methods, and suitable constructors.
3. Run a compact source file with the launcher, then transition to an explicit class so IDEs, Maven/Gradle, and packaging tools have a stable entry-point identifier.
4. Separate exit-status logic from the `main` entry point for consistent testing and command-line error handling.
5. Diagnose compatibility issues when packaging a program into a JAR, `jpackage`, CI, or a runtime image.

**Version scope:** Java 25 is an LTS release; **JEP 512 – Compact Source Files and Instance Main Methods** has been finalized in Java 25. **--enable-preview** is not needed to use these two capabilities. Avoid copying Java 21–24 preview examples verbatim: in Java 25, the **java.lang.IO** class exists and console printing calls should be written **IO.println(...)** (or `System.out.println`), not defaulting to standalone **println(...)** as in some older preview builds.

## 2. Which Forms of main Does Java 25 Have?

In Java 25, the launcher can invoke a `main` method matching one of two shapes: **void main(String[] args)** or **void main()**. The method can be **static** or **instance**, with **public**, **protected**, or **package-private** access; **private main** is not a candidate selected by the launcher. **String... args** has the same array parameter shape as **String[] args**.

| Declaration in a launchable class | Launchable main in Java 25? | Notes |
| --- | --- | --- |
| **public static void main(String[] args)** | Yes | Common form; works smoothly with packaging tools and the ecosystem. |
| **static void main(String[] args)** | Yes | `public` is not mandatory in Java 25. |
| **void main(String[] args)** | Yes | Instance `main`; requires creating an instance of the class before invocation. |
| **public static void main()** | Yes | Does not receive command-line arguments. |
| **void main()** | Yes | Parameterless instance `main`, suitable for compact source files. |
| **protected void main()** | Yes, with suitable constructor | Java 25 permits `protected`. |
| **private static void main(String[] args)** | No | `private` is not considered a candidate by the launcher. |
| **int main(String[] args)** | No | Must return **void**, not an integer as an exit code. |
| **void main(String arg)** | No | A single `String` is not `String[]`. |
| **void main(String[] args, int n)** | No | Two parameters, so wrong shape. |

**Priority rule:** if a candidate **main(String[])** exists, the launcher selects it before **main()**, regardless of whether either is static or instance. Only if no `String[]` candidate exists does the launcher pick the parameterless candidate. Do not infer that static takes priority over instance.

Example saved as **PickMain.java**:

~~~java
class PickMain {
    static void main() {
        System.out.println("KHONG CHON");
    }

    void main(String[] args) {
        System.out.println("CHON: " + String.join(",", args));
    }
}
~~~

Run with JDK 25:

~~~bash
java PickMain.java A B
~~~

Output:

~~~text
CHON: A,B
~~~

**Why?** The candidate with the **String[]** parameter is chosen first, even though it is an instance `main`, while the parameterless static `main` is skipped. A class cannot simultaneously declare both a **static** and an **instance** `main` with the *same signature*, because Java does not distinguish method overloads solely by `static`.

### 2.1. Instance main Needs a Usable Constructor

The launcher must create an instance to invoke an instance `main`. For an explicit class, a **no-argument** and **non-private** (`public`/`protected`/package-private) constructor is needed under Java 25 rules. A parameter-only constructor or a `private` no-argument constructor can cause launch to fail, even when the code compiles.

~~~java
class NeedsConstructor {
    private NeedsConstructor() {} // Unsuitable for instance main.

    void main() {
        System.out.println("Khong the launch theo quy tac Java 25");
    }
}
~~~

**Fix:** use a no-argument constructor with appropriate access, or switch the entry point to a static `main` if instance state is not needed. Do not unnecessarily make every constructor `public`; simply design a clear entry point.

A compact source file has an **implicitly declared** class with a default constructor, so simple **void main()** examples do not encounter this issue. When migrating from a compact source to an explicit class with custom constructors, re-verify this condition.

## 3. Running a Compact Source File with the Java 25 Launcher

Save **Hello.java**:

~~~java
void main(String[] args) {
    String who = args.length == 0 ? "world" : args[0];
    IO.println("Hello, " + who + "!");
}
~~~

Run:

~~~bash
java --version
java Hello.java
java Hello.java Lan
~~~

Output of the last two commands:

~~~text
Hello, world!
Hello, Lan!
~~~

This is **source-file mode**: the launcher compiles the source and runs it directly, without creating a JAR or running **javac** first. Java 25 can use **IO.println** thanks to **java.lang.IO**, and compact source files automatically have in scope public types from packages exported by the **java.base** module. When needed, **System.out.println** can still be used.

**--enable-preview is not needed** for compact source files/instance `main` finalized in Java 25. If old documentation suggests **java --enable-preview --source 22 Hello.java** for this feature, that example belongs to an old preview stage and is not appropriate as current Java 25 guidance.

### 3.1. Distinguishing Launcher Invocation Modes

| Command | What the launcher processes | What must be prepared |
| --- | --- | --- |
| **java Hello.java** | Source-file mode, compiles and launches the source file. | **Hello.java**, JDK 25. |
| **javac Hello.java** | Compiles into class files. | JDK 25 and valid source. |
| **java Hello** | Class launch mode, loads class named `Hello` from classpath. | Compiled class file and matching class name; for compact files, the compiled name is an implementation detail. |
| **java -cp out demo.Main** | Class launch mode by fully qualified class name. | Compiled **demo.Main** into **out**. |
| **java -jar app.jar** | JAR launch mode, reads **Main-Class** from manifest. | JAR containing main class, manifest, and dependencies. |
| **java -m demo.app/demo.Main** | Named-module launch mode. | Module descriptor and appropriate module path. |

For the compact file **Hello.java**, the JDK 25 compiler can emit **Hello.class** when running **javac Hello.java**, and **java Hello** subsequently works. However, **the implicitly declared class name is chosen by the compiler** and cannot be referenced directly from Java source code. Therefore, **do not build a long-term packaging workflow around the implicit class name**; convert to an explicit class before needing a stable entry point for a manifest, plugin, IDE, or other tool.

### 3.2. Source Mode with Multiple Classes

When a source file contains multiple **explicit top-level classes**, source-file mode picks **the first top-level class appearing in the file** to launch. It does not scan through every class until it finds a valid `main`.

Example saved as **TwoClasses.java**:

~~~java
class Helper {
    static String message() {
        return "hello";
    }
}

class Application {
    static void main() {
        System.out.println(Helper.message());
    }
}
~~~

Running **java TwoClasses.java** may report that `main` was not found in **Helper**, because `Helper` is the first top-level class. **Fix:** place the `Application` class with the launchable `main` first, or split into separate source files/classes, then compile and run by class name.

**Note:** this is source-file mode's *class* selection rule; it differs from the priority rule for selecting a *`main` method* within a single class.

## 4. Creating an Explicit Entry-Point Class as the Program Grows

Compact source files are great for lessons, experiments, and small tools. Once a program has **packages**, multiple classes, unit tests, dependencies, installers, or requires a plugin specifying a main class, switching to an explicit class makes builds repeatable and reduces reliance on individual IDE detection behavior.

Example:

~~~java
package demo;

public final class Main {
    public static void main(String[] args) {
        String who = args.length == 0 ? "world" : args[0];
        System.out.println("Hello, " + who + "!");
    }
}
~~~

Assuming it is saved at **src/demo/Main.java**, compile/run from the project directory:

~~~bash
javac --release 25 -d out src/demo/Main.java
java -cp out demo.Main Lan
~~~

Here:

- **demo.Main** is the fully qualified class name including package and class, not **src/demo/Main.java**.
- **--release 25** instructs the compiler to use Java 25 syntax, platform APIs, and bytecode.
- **-d out** outputs **demo/Main.class** into the proper package structure; **-cp out** tells the class launcher the classpath root.
- The Java runtime must be new enough to read Java 25 class files (major **69**).

**The `public static void main(String[] args)` form is not obsolete.** It remains a practical choice for widely distributed applications, especially when older IDEs, plugins, or integration code rely on traditional `main` detection. Java 25 *expands* the valid forms; it does not require migrating every existing application to instance `main`.

### 4.1. Do Not Confuse Compact Source Programs with Named Packages

In Java 25, a compact source file declares an **implicit class** belonging to the **unnamed package** and **unnamed module**. When an application needs a named package, `module-info`, an API callable by other classes, or a stable packaged artifact, switch to an explicit class declaration. Do not merely add **package demo;** above top-level methods and expect the compact source file to remain valid under the same mechanism.

## 5. Entry-Point Errors Differ from In-Application Errors

Not every error appearing immediately at launch is a **`main` method** error. Layer by progression:

~~~mermaid
flowchart TD
    A["java launcher receives command"] --> B{"Source / class / JAR / module found?"}
    B -->|No| E1["Path, classpath, module path, or manifest error"]
    B -->|Yes| C{"Bytecode and main valid?"}
    C -->|No| E2["JDK, signature, constructor, or class selection error"]
    C -->|Yes| D["Create instance if needed; invoke main"]
    D --> F{"Processing logic completes?"}
    F -->|No| E3["Argument, I/O, dependency, initialization, or exception error"]
    F -->|Yes| G["Exit 0 / complete"]
~~~

**First classification to record in an incident report:** did the compiler report an error before running? Did the launcher state the class/method was invalid? Or did `main` start and the application code itself throw an exception?

| Symptom | Error layer | Common cause |
| --- | --- | --- |
| **cannot find symbol: IO** | Compilation | Compiler is not JDK 25 or release configuration is older. |
| **class, interface, enum, or record expected** at top-level method | Compilation | Compiling a compact source with an older release/IDE lacking compact source support. |
| **Main method not found** | Launch | Only private `main`, wrong signature, or source mode picked the wrong class. |
| Could not instantiate main class | Launch | Instance `main` without a suitable no-argument constructor. |
| **Could not find or load main class** | Class loading | Wrong fully qualified class name, classpath, or output directory. |
| **NoClassDefFoundError** | Class loading/linking | Missing dependency or mismatched package/classpath layout. |
| **UnsupportedClassVersionError** | Runtime compatibility | Bytecode built with Java 25, but runtime is too old. |
| **no main manifest attribute** | JAR packaging | **Main-Class** not set in manifest. |
| **Unable to access jarfile** | JAR launch | JAR path/file does not exist or is unreadable. |
| Stack trace after printing **Starting...** | Application | `main` was invoked; error lies in logic, dependencies, or subsequent initialization. |

For `main` errors, include the **full command**, **stderr**, **exit status**, **executing JDK**, and class/JAR name. Reading only the `main` snippet is often insufficient to identify the root cause.

## 6. Designing a CLI with Clear Error Handling and Exit Status

Java `main` still returns **void**, even in Java 25. To return a result to the shell, do not write **int main()**. Instead, structure the application as:

1. **main** acts as the launcher adapter, calling the business method.
2. **run** or **execute** returns a testable result code.
3. **main** calls **System.exit(code)** only when it actually needs to pass a non-zero status code to the outer process.

Explicit class example **src/demo/CountMain.java**:

~~~java
package demo;

public final class CountMain {
    public static void main(String[] args) {
        int exitCode = new CountMain().run(args);
        if (exitCode != 0) {
            System.exit(exitCode);
        }
    }

    int run(String[] args) {
        if (args.length != 1) {
            System.err.println("Usage: java demo.CountMain <non-negative-number>");
            return 2; // Example: CLI usage error.
        }
        try {
            int count = Integer.parseInt(args[0]);
            if (count < 0) {
                System.err.println("Number must be non-negative");
                return 2;
            }
            System.out.println("count=" + count);
            return 0;
        } catch (NumberFormatException ex) {
            System.err.println("Not an integer: " + args[0]);
            return 2;
        }
    }
}
~~~

Run:

~~~bash
javac --release 25 -d out src/demo/CountMain.java
java -cp out demo.CountMain 3
java -cp out demo.CountMain invalid
~~~

A successful business result prints **count=3** and the process exits with code **0**. When the argument is invalid, the program prints a message to **stderr** and exits with code **2** explicitly chosen by the sample code. **0** typically indicates success, while **non-zero** signals failure; maintain a consistent error-code convention between the application and shell scripts.

### 6.1. Do Not Call System.exit Inside Hard-to-Test Code

A common mistake is calling **System.exit(...)** deep inside a service, causing unit tests or IDE Run to terminate the entire JVM. It is better to return a result or throw an exception from logic, and convert it into an exit code at the CLI application boundary.

Example JUnit test testing only **run**:

~~~java
package demo;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class CountMainTest {
    @Test
    void returnsUsageErrorForBadInput() {
        assertEquals(2, new CountMain().run(new String[] {"oops"}));
    }

    @Test
    void returnsSuccessForValidInput() {
        assertEquals(0, new CountMain().run(new String[] {"3"}));
    }
}
~~~

This test does not require intercepting **System.exit** or spawning an extra process. To verify the **actual exit status** of the launcher, write an integration test that launches a child JVM (**ProcessBuilder**) and checks exit status, stdout, and stderr rather than only calling `main` directly in the same JVM.

### 6.2. Exceptions in main Are Not main-Selection Errors

If the launcher finds `main` and the code throws an unhandled exception, the JVM prints a stack trace and the process typically exits with failure. Handle exceptions at the CLI boundary when you can provide helpful messages; let unexpected exceptions show stack traces in development, while avoiding leaking secrets or sensitive information in distributed environments.

Do not use **catch (Throwable)** to swallow all system errors. Distinguish input errors, I/O errors, configuration errors, and programming bugs. In server/framework applications, avoid explicitly calling **System.exit** inside services or listeners.

## 7. Passing Command-Line Arguments in the Right Position

Arguments passed to `main` come **after** the class name, source file, or JAR name; JVM options normally go **before** the entry point.

~~~bash
java -Xmx256m Hello.java Lan
java -Xmx256m -cp out demo.Main Lan
java -Xmx256m -jar dist/demo.jar Lan
~~~

On the first line, the launcher chooses source mode because **Hello.java** is a source file; **Lan** is passed into **args[0]** if `main` takes **String[]**. If `main` is **void main()**, it does not receive the `args` array; the call can still run, but there is no way to access arguments through a `main` parameter.

**Wrong position:** writing **java Hello.java -Xmx256m** makes **-Xmx256m** a program argument rather than a JVM memory setting. With **java -jar**, tokens after the JAR name are also application arguments; placing **-cp** after the JAR does not add dependencies as you might assume.

**Recommendation:** create an explicit parser/validation layer for CLIs with many options and test with realistic argument sets. Do not take `String[] args`, join them into a shell string, and manually re-parse them, as whitespace and escaping bugs happen easily.

## 8. IDEs: Entry-Point Recognition and JDK Configuration

Modern IDEs can run `main` in many forms valid in Java 25, but **whether the Run button appears is determined by the IDE/plugin version**. Even when the JDK 25 launcher runs cleanly in the terminal, an older IDE or build plugin may still search strictly for **public static void main(String[])** using classic rules.

### 8.1. IntelliJ IDEA, Eclipse, and VS Code

Check in order:

1. The IDE, Java language server/JDT, and plugins are **updated to versions supporting Java 25**.
2. **Project SDK**, **compiler language level/release**, or Gradle/Maven toolchain is properly set to **25**.
3. The **Run/Debug Configuration** uses JDK 25, the right **main class** in class mode, or the right **source file** in source mode.
4. For compact source files, try **java Hello.java** in the IDE's integrated terminal to confirm the compiler/launcher before diagnosing why the IDE does not show a Run button.
5. If the runner tool does not yet support the new `main` forms, use an **explicit entry-point class** and **public static void main(String[] args)** at the boundary for compatibility, while business code still uses Java 25 APIs.

| Environment | Common mismatch | Where to look |
| --- | --- | --- |
| **IntelliJ IDEA** | Project SDK differs from Run JRE/Gradle JVM. | Project Structure, Gradle JVM, Run Configuration, and integrated terminal. |
| **Eclipse JDT** | Compiler compliance/JRE differs from Java 25, old Java plugin. | Installed JREs, Java Compiler, Run Configurations. |
| **VS Code Java** | Language server runtime differs from debug runtime or terminal. | `Java: Configure Java Runtime`, Java extension, and launch config. |
| **Maven/Gradle import** | IDE detects `main` via bytecode or old plugin config. | Run via wrapper first; check output and IDE run tasks. |

Do not refactor source code en masse because a Run icon is missing. First verify Java 25 support in the IDE; if the goal is a **distributable artifact**, an explicit entry-point class remains the stable decision.

### 8.2. Identifying Errors Caused by a Different JDK

Inside the program itself you can print:

~~~java
System.out.println(Runtime.version());
System.out.println(System.getProperty("java.home"));
~~~

If the terminal runs Java 25 while the IDE runs Java 21, a compact source file may fail to compile or class file version 69 may fail to load. That is an **environment/JDK** issue, not a Java 25 `main`-selection bug.

## 9. JAR Packaging: Main-Class Is a Class Name, Not a Source Path

To run via **java -jar**, a JAR needs a manifest with **Main-Class** specifying the **fully qualified name** of the class launched by the launcher. When delivering to users, do not force them to know the location of **Hello.java** in the source tree.

Example using the explicit class **demo.Main** from section 4. Run in Bash/Zsh:

~~~bash
mkdir -p out dist
javac --release 25 -d out src/demo/Main.java
jar --create --file dist/demo.jar --main-class demo.Main -C out .
jar --describe-module --file dist/demo.jar
java -jar dist/demo.jar Lan
~~~

**Note on the example:** **jar --describe-module** can describe the JAR as an **automatic module** if no `module-info` is present; it is not a required step to run the JAR on the classpath. You can omit this command if your goal is only to inspect the manifest and run. To view the manifest:

~~~bash
unzip -p dist/demo.jar META-INF/MANIFEST.MF
~~~

**unzip** is commonly available on Linux/macOS and may be missing on Windows. On Windows, use a suitable ZIP tool to inspect **META-INF/MANIFEST.MF**. The manifest should have a line similar to:

~~~text
Main-Class: demo.Main
~~~

With PowerShell, replace the directory creation step with:

~~~powershell
New-Item -ItemType Directory -Force out, dist | Out-Null
~~~

The rest, using **javac**, **jar**, and **java** from JDK 25, can be executed in PowerShell.

**The Java 25 launcher has a new `main` protocol**, but **plugins or main-class detectors outside the JDK** may still recognize `main` by the old signature. Therefore, when releasing JARs via Maven/Gradle, keeping an explicit **public static void main(String[] args)** class is recommended for broad compatibility. That is a design choice, not a claim that Java 25 forbids instance `main` in a JAR.

### 9.1. Common Manifest Errors

| Error | Cause | Fix |
| --- | --- | --- |
| **no main manifest attribute** | JAR has no `Main-Class`. | Configure jar plugin/manifest or **jar --main-class**. |
| **Could not find or load main class** | `Main-Class` value has wrong package name or class is absent from JAR. | Check **demo/Main.class** path and manifest. |
| **NoClassDefFoundError** when `main` starts | Runtime dependency missing from classpath/module path. | Package dependencies properly, check `Class-Path`, or use a valid distribution build. |
| **UnsupportedClassVersionError** | JAR compiled with release 25, yet runtime is older. | Use a Java 25 runtime or build for a lower target if the code supports it. |

**A JAR with a manifest is not automatically a fat/uber JAR.** For example, **jar --create** packages only the classes in **out**; if the application needs external libraries, distribute dependencies via classpath, an executable distribution plugin, or the framework's packaging mechanism. For Spring Boot, an executable Boot JAR has its own launcher/manifest structure; use the compatible Boot plugin rather than manually setting an arbitrary `Main-Class`.

## 10. jpackage: Creating an Application Launcher from a JAR/Module

JDK 25's **jpackage** creates an OS-specific application image or native installer. It does not directly take a compact source file as a stable entry point: you need a **main JAR** or **named module**, then specify the class/module to launch.

Once **dist/demo.jar** exists:

~~~bash
jpackage --type app-image \
  --name DemoMain \
  --input dist \
  --main-jar demo.jar \
  --main-class demo.Main \
  --dest package-out
~~~

The example uses Bash line continuation; in Windows PowerShell it can be written on one line:

~~~powershell
jpackage --type app-image --name DemoMain --input dist --main-jar demo.jar --main-class demo.Main --dest package-out
~~~

The **--type app-image** option creates the application and runtime image, useful for testing the launcher before building an installer. **jpackage** supports different package types depending on the OS; building native installers may require additional OS tools. When the application has external or module dependencies, supply all of them in the input/module path and verify the actual output.

**Do not confuse options:** **--main-class** is the class name, not the `main` signature or a `.java` path. **--main-jar** points to the JAR inside **--input**. When using **--module**, the tool accepts **module[/main-class]** on the module path; do not specify both **--main-jar** and **--module** simultaneously.

### 10.1. Mandatory Smoke Test After Packaging

1. Run **java -jar dist/demo.jar Lan** before creating the application image.
2. Run the generated executable in **package-out** (exact path depends on OS) with argument **Lan**.
3. Inspect stdout/stderr and exit status; confirm output matches the JAR run.
4. Confirm the image includes a Java runtime compatible with Java 25 class files.
5. If packaging for multiple OSes, build and test the image on **each target OS**; do not assume a Windows package runs on Linux.

For command-line apps, verify whether the wrapper displays stdout/stderr as expected on that OS. An application packaged as a GUI launcher might not show a console even when `main` logic executes.

## 11. Maven and Gradle: Configuring an Explicit Entry Point

### 11.1. Gradle Application Plugin

Example **build.gradle.kts**:

~~~kotlin
plugins {
    application
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

application {
    mainClass = "demo.Main"
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(25)
}
~~~

The Gradle Application plugin creates the **run** task and distributions with entry point **demo.Main**. Verify that the toolchain, plugins, and Gradle wrapper all support Java 25. For Gradle on Java 25, use a compatible Gradle version per the **Gradle Compatibility Matrix**; do not merely set Java 25 while leaving Gradle/plugins too old.

Corresponding project verification commands:

~~~bash
./gradlew --version
./gradlew run --args="Lan"
./gradlew installDist
~~~

**mainClass** must point to a class compiled in the appropriate source set; if you only have a compact source file and the plugin does not detect an entry point, switching to an explicit class is the more reliable choice for releasing distributions.

### 11.2. Maven JAR Manifest

For a Maven project configured with a Java 25 compiler, you can configure **maven-jar-plugin**:

~~~xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-jar-plugin</artifactId>
            <configuration>
                <archive>
                    <manifest>
                        <mainClass>demo.Main</mainClass>
                    </manifest>
                </archive>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

This is an **excerpt to add to an existing POM**, not a complete POM. Use a plugin version managed by the parent/BOM or organization. **maven.compiler.release=25** controls the target API/bytecode; **mainClass** controls the manifest. The two settings solve two different problems.

If the program depends on other libraries, the Maven JAR plugin does not bundle all dependencies into a single JAR automatically. Use an appropriate packaging/distribution solution or application/framework plugin for the project. For reproducible builds, pin the versions of the compiler, jar plugin, and JDK instead of relying on machine defaults.

## 12. CI and Runtime: Avoiding "Works on My Machine"

In the pipeline, verify all paths explicitly:

~~~bash
java --version
javac --version
java Hello.java Lan
javac --release 25 -d out src/demo/Main.java
java -cp out demo.Main Lan
java -jar dist/demo.jar Lan
~~~

The last command requires **dist/demo.jar** to have been created in an earlier packaging step. If CI is missing that file, a JAR path error is not a `main` problem. A Java 25 pipeline should have **JDK 25**, toolchain/release 25, tests, artifact build, and then run a smoke test of the **actual artifact** on a compatible JVM.

| Check | How to verify | Goal |
| --- | --- | --- |
| JDK CLI | `java`/`javac --version` | Java 25 is actually selected. |
| Compact source | `java Hello.java Lan` | JEP 512 is supported, no preview needed. |
| Explicit class | `java -cp out demo.Main Lan` | Package name, classpath, and `main` are valid. |
| JAR | `java -jar dist/demo.jar Lan` | Manifest and classes/dependencies are complete. |
| jpackage | Run binary inside app image | Native launcher has the right entry point. |
| IDE | Run same class/source via Run Config | IDE configuration uses Java 25. |
| Runtime compatibility | Print `Runtime.version()` from process | Operating JVM supports class file version 69. |
| Exit status | Test valid and invalid inputs | 0 for success, non-zero per convention. |

Do not check only that **javac** compiled cleanly. Packaging and the launcher can fail later at the **manifest**, **module path**, **classpath**, or **target JVM**.

## 13. Triage Workflow for an Entry-Point Error

When encountering an issue, proceed step by step:

1. **Copy the exact command**: source-file mode, class mode, **-jar**, or **-m**? Are JVM options and args on the right sides?
2. **Verify the executing JDK**: **java --version**, **javac --version**, **java.home** in the IDE/CI/runtime. Java 25 requires a compatible JDK/VM, not just a compiler setting.
3. **Inspect the input class**: compact source file or explicit class? If the source has multiple top-level classes, which class is first?
4. **Check `main` candidates**: **void**; parameter **String[]** or none; non-private access; if instance, a non-private no-argument constructor.
5. **Check class location**: are package/classpath correct? **demo.Main** must correspond to **demo/Main.class** at the classpath root.
6. **Inspect the artifact**: JAR manifest **Main-Class**, classes/dependencies; `module-info` and module path when using **-m**.
7. **Check application errors**: if `main` ran, distinguish missing arguments, bad input, exceptions/I-O, or dependency initialization.
8. **Reproduce outside the IDE**: run **java** directly with the same JDK/args to separate IDE/plugin issues from launcher issues.
9. **Reproduce from the artifact**: smoke-test the JAR/app image using the actual JVM/runtime used in CI/deployment.

### Information Template to Capture When Reporting an Error

~~~text
JDK: <java --version>
OS/architecture: <OS, CPU>
Launch mode: source | class | jar | module | jpackage
Command: <exact command, without secrets>
Selected class/main: <fully-qualified class and signature>
Compiler release: <25 or other>
Artifact: <source file, classes, jar, app image>
Expected: <stdout/stderr, exit code>
Actual: <stderr/stack trace, exit code>
Reproduction: <minimal source and steps>
~~~

Do not include tokens, passwords, or sensitive data in commands/traces/reports. If the error depends on an IDE/build plugin version, state the exact **installed version**, not just "latest."

## 14. Hands-On Exercises

**Exercise 1 – Identifying `main`:** Create a class with **static main()** and **instance main(String[])** like **PickMain**. On JDK 25, predict the selected method and run to verify.

**Exercise 2 – Constructor error:** Create a class with **void main()** but a **private** no-argument constructor; observe the launcher error. Fix constructor accessibility and rerun.

**Exercise 3 – Source-file mode error:** Create a file containing two top-level classes where `main` is only in the second class. Run the source directly, then move the class with `main` first or compile/run by class name.

**Exercise 4 – Preserving error status:** Write a CLI app taking a non-negative integer, returning **0** when valid and **2** on invalid input. Unit-test **run** without terminating the test JVM; smoke-test an external process to verify exit codes.

**Exercise 5 – Turning compact source into an artifact:** Start with **void main()** in a compact source file; convert to an explicit **demo.Main**, compile with **--release 25**, build a JAR with **Main-Class**, and run with **java -jar**.

**Exercise 6 – IDE/build compatibility:** Use the same project on JDK 25 CLI and inside an IDE. If the IDE does not show Run for a compact source file, record the IDE version, JDK, and run mode; test the explicit class version and verify.

**Exercise 7 – jpackage:** Build an application image from the smoke-tested JAR, run the native launcher, and compare arguments/exit status. Record the OS, architecture, and target JVM/runtime image.

### Self-Check

1. In Java 25, why is **void main()** valid, and when must the launcher create an instance?
2. If both **static void main()** and **void main(String[])** exist, which method is selected?
3. Why is **private static void main(String[])** not a valid entry point?
4. When **java TwoClasses.java** picks the wrong class, how does that differ from a `main` overload selection error?
5. Why does a compact source file run with **java Hello.java**, yet you should not rely on the implicit class name when packaging a JAR?
6. What does **--release 25** solve, and what does **Main-Class** in the manifest solve?
7. A JAR with the right `Main-Class` can still throw **NoClassDefFoundError** for what reasons?
8. Why should unit tests not directly invoke a `main` containing **System.exit**?
9. When the IDE Run button fails while the Java 25 terminal works, which configuration layers should be checked?
10. Why is **--enable-preview** not needed for compact source files and instance `main` in Java 25?

## 15. Current References

- **JEP 512 – Compact Source Files and Instance Main Methods (final in Java 25):** https://openjdk.org/jeps/512
- **Oracle Java 25 Language Updates – Compact Source Files and Instance main Methods:** https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html
- **Java 25 Language Changes by Release:** https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html
- **Java Language Specification, Java SE 25 – main selection rules:** https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html
- **Java 25 java launcher:** https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html
- **JAR File Specification, manifest Main-Class:** https://docs.oracle.com/en/java/javase/25/docs/specs/jar/jar.html
- **Java 25 jpackage – Basic Packaging:** https://docs.oracle.com/en/java/javase/25/jpackage/basic-packaging.html
- **Gradle Application Plugin:** https://docs.gradle.org/current/userguide/application_plugin.html

**Note on reading documentation:** some brief descriptions in older manuals/IDEs still state that `main` can only be **public static void main(String[])**. Java 25 rules allow more forms; when discrepancies appear, verify against **JEP 512**, **Java 25 Language Updates**, and the JLS for the exact version. Conversely, when aiming to maximize compatibility with third-party packaging tools, continuing to use an explicit entry point and the traditional static signature is reasonable—not using legacy knowledge.

**Deliverables:** examples running compact source and explicit classes; an entry-point error table with reproduction steps; a tested CLI returning exit status; a JAR with a proper manifest; an application image from `jpackage`; and a launcher/IDE/CI/runtime verification table. These deliverables allow Java 25 applications to take advantage of modern `main` capabilities while running and packaging predictably in real-world environments.
