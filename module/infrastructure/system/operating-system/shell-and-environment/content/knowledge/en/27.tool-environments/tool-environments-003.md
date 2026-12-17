# Distinguishing Environment Variables from Runtime System Properties

> **Chapter:** Tool Environments  
> **Scope:** How configuration passes from the shell into a process, how Java/JVM and other runtimes receive or manage properties themselves, why these two layers are not identical, and how to verify which configuration a tool actually received. This lesson belongs to the module on shell environments, paths, quoting, `PATH`, processes, automation, and Bash/PowerShell comparison.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how a process **environment variable** differs from a **system property** managed by a runtime such as Java.
2. Distinguish **shell variable**, **exported environment variable**, **CLI argument**, **runtime property**, **application setting**, and **default value**.
3. Describe when a child process inherits the environment, and why a runtime property does not automatically become an environment variable.
4. Use `System.getenv()` and `System.getProperty()` in Java without confusing the two namespaces.
5. Understand the Java launcher's `-Dkey=value`, `System.setProperty()`, and the limitations of "setting properties after the JVM has started."
6. Distinguish `PATH`, `JAVA_HOME`, `CLASSPATH`, the `-cp` option, and the `java.class.path` property.
7. Understand why `user.dir` does not replace `cd`, and why modifying `java.class.path` at runtime does not reload the classpath.
8. Compare Java's model with Python's `os.environ`/`sys.path`, Node.js's `process.env` and `NODE_OPTIONS`, .NET's `AppContext`, and PowerShell's preference variables.
9. Establish clear precedence rules across CLI, environment, config files, runtime properties, and defaults **per application**.
10. Experiment using dummy configuration without overwriting `PATH`, profiles, the Registry, or variables containing secrets.

**Prerequisites:** Familiarity with running commands in a shell, arguments and quoting, environment variables, `PATH`, parent/child processes, stdout/stderr, and exit codes. Examples labeled `bash` use POSIX shell/Bash as noted; `powershell` examples run in Windows PowerShell 5.1 or PowerShell 7 unless stated otherwise.

## 2. Definition: Two Configuration Layers with Two Owners

### 2.1. Environment Variables Belong to the Process

An **environment variable** is a name–value entry in the environment block attached to a process. Example:

~~~text
APP_STAGE=staging
JAVA_HOME=/opt/jdk-21
PATH=/usr/local/bin:/usr/bin
~~~

The shell can prepare these variables before invoking a program; the OS/API passes the environment to the child process upon creation. Inside an application, many languages provide APIs to read and sometimes modify **the process's own** environment.

On Unix, an **unexported** shell variable does not necessarily appear in a child's environment. On Windows, `cmd.exe set` or PowerShell `$env:NAME` typically operates on the shell process's environment, whereas modifying **User/Machine persistent variables** is a separate operation.

### 2.2. Runtime System Properties Are a Namespace Managed by the Runtime

A prominent example is **Java system properties**: a set of string key–value pairs managed by the JVM. Properties such as:

~~~text
java.version
java.home
user.dir
file.separator
java.class.path
lesson.mode
~~~

can be accessed via `System.getProperty("key")`. A custom property can be set at JVM startup via `java -Dlesson.mode=test ...` or in code via `System.setProperty()`.

They are **not** entries that the shell automatically exports into the environment. The OS has no universal namespace named "Java system properties" that gets forwarded automatically to every process.

### 2.3. Diagram Illustrating the Two Namespaces

~~~text
Parent shell:
    environment: LESSON_MODE=from-env
          |
          | launch java -Dlesson.mode=from-property Example
          v
Child JVM process:
    OS environment:
        LESSON_MODE -> "from-env"

    JVM system properties:
        lesson.mode -> "from-property"
        java.version -> runtime version
        user.dir     -> runtime's startup working-directory setting
~~~

These are **two distinct names**, intentionally holding distinct values. If an application maps `LESSON_MODE` to the property `lesson.mode` on its own, that is **application or launcher logic**, not an automatic shell/JVM rule.

### 2.4. Fundamental Comparison Table

| Criterion | Environment variable | Java system property |
|---|---|---|
| Primary owner | OS/process and corresponding runtime APIs. | The JVM inside the Java process. |
| Who provides it at launch? | Parent/launcher or prepared environment block. | JVM defaults, `-D`, and JVM configuration mechanisms. |
| Typical read method | Java `System.getenv("NAME")`. | Java `System.getProperty("key")`. |
| Common write method | Shell `export`/`set` or process environment APIs. | `System.setProperty("key", "value")`. |
| Automatically received by child process? | Usually receives a copy per launcher rules. | Custom properties are **not automatically** inherited. |
| Exists before JVM runs? | Possibly, prepared by shell/parent. | JVM namespace exists only after JVM initialization. |
| Naming conventions | OS/shell dependent, commonly uppercase with underscores. | Java uses string keys, commonly lowercase dotted names. |
| Effective lifetime | Current process and subsequently spawned children. | Inside the JVM; some properties are read only at init. |
| Typical values | Strings; OS handles representation. | Java `String` keys and `String` values. |

**Key takeaway:** Identical string values do not make the two mechanisms equivalent. You must know **who owns it**, **who reads it**, **when it is read**, and **where it takes effect**.

## 3. Four Configuration Paths Often Loosely Called "Variables"

~~~text
1. Shell / OS environment
        APP_MODE=qa
               |
               v
2. Launcher / argv / command-line flags
        java -Dlesson.mode=ci -cp app.jar Main
               |
               v
3. Runtime property table (JVM)
        System.getProperty("lesson.mode")
               |
               v
4. Application config / fallback logic
        cliFlag ?? property ?? getenv ?? configFile ?? default
~~~

| Layer | Example | Who interprets it? |
|---|---|---|
| Shell local variable | `x=123` (Bash, unexported). | Current shell. |
| Environment variable | `export APP_MODE=qa`. | Process receiving the environment. |
| Command-line option | `--mode prod`. | Program's CLI parser. |
| Java launcher option | `-Dlesson.mode=qa`. | Java launcher/JVM. |
| Runtime property | `System.getProperty("lesson.mode")`. | JVM and Java code. |
| Config file | `application.properties` or JSON. | Framework/application reading the file. |
| Runtime default | `java.version`, `file.separator`. | JVM initialized from runtime/system. |
| App default | Use `dev` if unspecified. | App logic defined by the dev team. |

**There is no global precedence** stating that every application picks CLI before property and property before environment. The formula above is just an **illustrative policy**; real applications may use another order or omit certain sources.

### 3.1. Environment and CLI Can Both Feed One Option

A CLI may read `APP_MODE` from the environment when `--mode` is omitted; another framework may prioritize config files or remote config. Read the **application documentation** and test the precedence policy rather than guessing from variable naming style.

### 3.2. Similar Inputs Read at Different Points

`JAVA_HOME` is typically read by launcher scripts or build tools **before the JVM runs** to choose an executable. By contrast, `System.getProperty("java.home")` is read **from inside the running JVM** and reflects the runtime that was launched. They can differ, or one may be absent depending on the toolchain.

### 3.3. Scope Is Not the Same as Persistence

Do not equate "runtime property" with "temporary config" and "environment variable" with "persistent system config." Both usually apply only to a single process:

- `export APP_MODE=qa` changes the environment of the shell and future children; it does not write User/Machine Registry entries or edit profiles.
- `System.setProperty` changes JVM properties of the **running Java process**; it does not create config files.
- **Persistent** environment variables are configuration managed by the launcher/OS to construct environments for future sessions; not every environment variable is persistent.

## 4. In POSIX Shell and Bash: Local Variables vs. Exported Environment

### 4.1. A Shell Variable Is Not Passed to Children by Default

~~~sh
(
    LP_TOOL_LOCAL_DEMO_2026='only-this-shell'
    printf 'parent shell: %s\n' "$LP_TOOL_LOCAL_DEMO_2026"
    sh -c 'printf "child shell: <%s>\n" "${LP_TOOL_LOCAL_DEMO_2026-unset}"'
)
~~~

In a normal test environment where the demo name does not already exist in the parent's environment, the output is:

~~~text
parent shell: only-this-shell
child shell: <unset>
~~~

The variable is created inside a subshell `(...)` so it does not linger in the parent shell after the lab. The child `sh` receives the environment, not every shell variable of the parent.

### 4.2. `export` a Variable to Pass It to Child Processes

~~~sh
(
    LP_TOOL_STAGE_DEMO_2026='from-shell'
    export LP_TOOL_STAGE_DEMO_2026
    sh -c 'printf "child env: <%s>\n" "${LP_TOOL_STAGE_DEMO_2026-unset}"'
)
~~~

Typical output:

~~~text
child env: <from-shell>
~~~

`export` marks the variable name for inclusion in the environment of subsequently created processes. It does **not** create a Java system property `lesson.stage` merely because the variable holds `"from-shell"`.

### 4.3. Passing a Variable for a Single Command

~~~sh
LP_TOOL_STAGE_DEMO_2026='one-command-only' \
    sh -c 'printf "received=%s\n" "$LP_TOOL_STAGE_DEMO_2026"'
~~~

This is the command-scoped environment assignment pattern (POSIX shell), ideal for CI and labs when only one child needs a setting. If the command runs through a complex wrapper, check whether the wrapper overrides the variable.

**Avoid:** `export PATH=...` for testing this lesson, as altering `PATH` can prevent the shell itself from finding subsequent tools. Likewise, do not run full `printenv` into shared logs if the environment holds tokens.

### 4.4. Child Processes Cannot Update the Parent Process's Environment

~~~sh
(
    LP_TOOL_STAGE_DEMO_2026='before'
    export LP_TOOL_STAGE_DEMO_2026
    sh -c 'LP_TOOL_STAGE_DEMO_2026=inside-child; export LP_TOOL_STAGE_DEMO_2026'
    printf 'parent-after=%s\n' "$LP_TOOL_STAGE_DEMO_2026"
)
~~~

Output:

~~~text
parent-after=before
~~~

Each process has its own environment. After `sh -c` exits, the outer shell does not receive `inside-child`. Passing data back to a parent requires an explicit communication channel such as stdout, a pipe, or a file—never rely on `export` inside a child.

## 5. On Windows and PowerShell: Session Environment vs. Persistent Config

### 5.1. Setting and Reading an Environment Variable

In PowerShell:

~~~powershell
$env:LP_TOOL_STAGE_DEMO_2026 = 'from-powershell'
Write-Output $env:LP_TOOL_STAGE_DEMO_2026
~~~

This modifies the environment **of the current PowerShell process**, not a Java property or persistent User/Machine variable. Child processes spawned afterward typically inherit this value.

### 5.2. Important Note on PowerShell Scoping

Unlike regular PowerShell variables, changing `$env:NAME` inside a script block `& { ... }` still changes the **process environment**, and is not automatically reverted when the block exits. This example requires **manual restoration** if run in a real terminal:

~~~powershell
& {
    $name = 'LP_TOOL_STAGE_DEMO_2026'
    $path = 'Env:\LP_TOOL_STAGE_DEMO_2026'
    if (Test-Path -LiteralPath $path) {
        throw 'Demo variable already exists; skip this exercise'
    }

    try {
        $env:LP_TOOL_STAGE_DEMO_2026 = 'from-powershell'
        Write-Output ('env={0}' -f $env:LP_TOOL_STAGE_DEMO_2026)
    }
    finally {
        if (Test-Path -LiteralPath $path) {
            Remove-Item -LiteralPath $path
        }
    }
}
~~~

Here the **collision check** and `finally` block prevent altering any pre-existing user variable.

### 5.3. CMD `set` and `setx` Have Different Scopes

| CMD syntax | Typical effect |
|---|---|
| `set "LP_TOOL_STAGE_DEMO_2026=qa"` | Environment of the current CMD process. |
| `set "LP_TOOL_STAGE_DEMO_2026="` | Removes the variable from the CMD environment. |
| `setlocal` / `endlocal` in batch | Scopes and restores environment changes. |
| `setx NAME value` | Saves persistent configuration for future processes; does not update the running CMD. |

`setx` is **not a standard command for deleting** a persistent variable, and should not be used recklessly to modify `PATH`. This lesson's labs do not touch the User/Machine Registry.

### 5.4. Persistent User/Machine Variables Are Still Not Java Properties

Windows provides User/Machine locations for environment variables. Launchers can build a new process's environment from them. Even so, the JVM only sees the **environment that the Java process actually receives**, and does not take a Registry entry named `lesson.mode` and turn it into `System.getProperty("lesson.mode")`.

### 5.5. Query the Right Process and Scope

When an IDE launched from the Start Menu, a fresh CMD launched from Explorer, and a shell running in CI give three different results, they may have been launched with **different environments**. Do not run `echo %JAVA_HOME%` in one CMD window and conclude that a running daemon, IDE, or Java process must have the exact same `JAVA_HOME`.

## 6. Java System Properties: Reading and Setting with the Right APIs

### 6.1. Three Essential Methods

~~~java
String envValue = System.getenv("LP_TOOL_STAGE_DEMO_2026");
String propertyValue = System.getProperty("lesson.stage");

System.setProperty("lesson.stage", "changed-at-runtime");
~~~

| API | Read / write | Data source |
|---|---|---|
| `System.getenv("NAME")` | Reads the environment supplied to the JVM process. | OS/process environment. |
| `System.getenv()` | Reads the environment map. | OS/process environment; returned map must not be mutated arbitrarily. |
| `System.getProperty("key")` | Reads a Java system property, `null` if absent. | JVM's properties namespace. |
| `System.getProperties()` | Accesses the Java properties table. | May contain sensitive settings or paths. |
| `System.setProperty("key", "value")` | Sets a property in the running JVM. | Current JVM namespace only. |
| `System.clearProperty("key")` | Removes a property in the running JVM. | Does not delete environment variables. |

`System.getenv()` returns an unmodifiable map; to customize the environment of a **child process** launched from Java, use `ProcessBuilder.environment()`, rather than attempting to mutate the `System.getenv()` map.

### 6.2. `-Dkey=value` Is a JVM Option, Not an Environment Variable

~~~text
java -Dlesson.stage=from-property Main
     ^^^^^^^^^^^^^^^^^^^^^^^^^^^
      launcher/JVM option
~~~

Place `-D` **before the main class name or `-jar`** so the Java launcher interprets it as a VM option. Example:

~~~sh
java -Dlesson.stage=dev -cp classes ExampleMain
~~~

Conversely:

~~~sh
java -cp classes ExampleMain -Dlesson.stage=dev
~~~

In the second line, `-Dlesson.stage=dev` is typically an **application argument** passed to `main(String[] args)`; it is no longer a JVM option. An application framework might parse it itself, but that is **app-specific behavior**, not a Java launcher rule.

### 6.3. Custom Properties Do Not Need to Be Pre-Known by the Runtime

Keys like `lesson.stage` or `example.feature` can be defined by the application itself. The JVM does not know what they mean; only code or frameworks actively calling `System.getProperty(...)` use them.

### 6.4. Missing Differs from Empty String

~~~java
String a = System.getProperty("lesson.absent"); // typically null
String b = System.getProperty("lesson.empty");  // "" if -Dlesson.empty=
~~~

`null` means **property absent**; `""` means the property exists with a zero-length string value. For environment variables, how empty variables are created on Windows also depends on the tool/API and version, so do not infer from printing an empty value that the key is guaranteed to be present.

### 6.5. Do Not Dump All Properties or Environment into Logs

`System.getProperties()` may include internal paths, user names, proxy settings, or application-inserted data; `System.getenv()` may hold secrets. When debugging, read only **known non-sensitive keys**, or log `present/missing` and the config source instead of printing raw values.

## 7. Runnable Java Example: One Process, Two Configuration Sources

### 7.1. Program to Inspect Environment and Property

In a **new lab directory you own**, create `LessonConfigDemo.java` (do not overwrite an existing file of the same name):

~~~java
public class LessonConfigDemo {
    private static String display(String value) {
        return value == null ? "(missing)" : "[" + value + "]";
    }

    public static void main(String[] args) {
        String envBefore = System.getenv("LP_TOOL_STAGE_DEMO_2026");
        String propBefore = System.getProperty("lesson.stage");

        System.out.println("env=" + display(envBefore));
        System.out.println("property=" + display(propBefore));

        System.setProperty("lesson.stage", "modified-in-jvm");

        System.out.println("property-after=" +
                display(System.getProperty("lesson.stage")));
        System.out.println("env-after=" +
                display(System.getenv("LP_TOOL_STAGE_DEMO_2026")));
    }
}
~~~

This code prints only **dummy** values of known keys, writes no files, and modifies no standard JVM system properties. `System.setProperty` does not create an environment variable.

### 7.2. Running with Java 11+ in a POSIX Shell

Java 11+ supports **source-file launch mode**:

~~~sh
LP_TOOL_STAGE_DEMO_2026='from-env' \
    java -Dlesson.stage=from-property LessonConfigDemo.java
~~~

Expected output:

~~~text
env=[from-env]
property=[from-property]
property-after=[modified-in-jvm]
env-after=[from-env]
~~~

Here `LP_TOOL_STAGE_DEMO_2026=...` is supplied by the shell to the **Java process**, while `-Dlesson.stage=...` is processed by the JVM as a **system property**. After modifying the property inside the JVM, the environment remains unchanged.

### 7.3. Running in PowerShell

To avoid altering existing terminal settings, the example runs only if the test variable does not already exist:

~~~powershell
& {
    $path = 'Env:\LP_TOOL_STAGE_DEMO_2026'
    if (Test-Path -LiteralPath $path) {
        throw 'Demo variable already exists; skip'
    }

    try {
        $env:LP_TOOL_STAGE_DEMO_2026 = 'from-env'
        & java -Dlesson.stage=from-property .\LessonConfigDemo.java
        if ($LASTEXITCODE -ne 0) {
            throw ('Java exited with code {0}' -f $LASTEXITCODE)
        }
    }
    finally {
        if (Test-Path -LiteralPath $path) {
            Remove-Item -LiteralPath $path
        }
    }
}
~~~

Requires a JDK 11+ `java` executable on `PATH`; if missing, inspect the toolchain first rather than modifying machine-wide `PATH` just to run the lab.

### 7.4. Running on Java 8 or Environments Without Source-File Mode

In a lab directory, if a JDK with `javac` is available:

~~~sh
javac LessonConfigDemo.java
LP_TOOL_STAGE_DEMO_2026='from-env' \
    java -Dlesson.stage=from-property LessonConfigDemo
~~~

`javac` generates `LessonConfigDemo.class` **in the practice directory**. Do not run `javac` inside an unauthorized production project directory, and do not use `rm -rf` recklessly for cleanup. When finished, delete only the lab files you created after verifying the exact path.

### 7.5. What in the Output Proves the Two Namespaces Are Independent?

- Initial `env` and `property` come from **two different inputs**, even within the same Java process.
- `property-after` changes after `System.setProperty`.
- `env-after` stays unchanged because we **did not modify the environment**.
- Once the Java process exits, the set property does not appear in the calling shell or in a new JVM.

## 8. `System.setProperty` Modifies the Property Table, Not Every Runtime Behavior

### 8.1. A Property Can Change at Runtime, Yet Who Is Reading It?

~~~java
String initial = System.getProperty("lesson.stage");
System.setProperty("lesson.stage", "new");
String current = System.getProperty("lesson.stage");
~~~

`current` receives the new value. However, a library may have **already read and cached** the property at initialization time, so the library continues using the old value. Therefore, distinguish:

1. What does the property table currently report?
2. Does a component **re-read the property** on every call?
3. Does a component read the property only in a **static initializer/constructor/startup**?
4. Is that property recognized by the Java runtime as a **startup option**?

### 8.2. Do Not Change the Working Directory by Editing `user.dir`

`System.getProperty("user.dir")` normally reflects the working directory associated with JVM startup. Trying:

~~~java
System.setProperty("user.dir", "/another/directory");
~~~

is **not equivalent** to `cd /another/directory` or calling an OS API to change the current directory. Some relative-path logic or libraries may consult this property while other components use the real OS working directory or cached paths; results can become inconsistent.

If you need to launch a JVM in another directory, configure the **process working directory before launch** (shell `cd` in a subshell or `ProcessBuilder.directory()`), rather than mutating `user.dir` mid-flight.

### 8.3. Do Not Change the JVM Classpath by Editing `java.class.path`

~~~java
System.setProperty("java.class.path", "/another/classes");
~~~

The property value visible in the table may change, yet **it does not update the class loaders or classpath the launcher already configured**. If a different classpath is required:

- Set `-cp`/`--class-path` at launch.
- Use class loader/module loading designed for dynamic loading.
- Start a new Java process with the proper configuration.

### 8.4. `file.encoding` Is a Frequently Misunderstood Property

The `file.encoding` property relates to the default charset in certain JDKs, but it is not a "switch" guaranteed to change every encoder/decoder in a running JVM:

- Many APIs have already read/cached the default charset or use their own encoding.
- Since **Java 18**, JEP 400 makes UTF-8 the standard default charset in most modern JDK environments, with conditional compatibility mechanisms.
- Byte-exact I/O should always specify an **explicit** encoding at I/O boundaries.

Do not use `System.setProperty("file.encoding", "...")` as a runtime fix for mojibake. Specify UTF-8 explicitly on `InputStreamReader`/`OutputStreamWriter` or equivalent APIs.

### 8.5. Do Not Treat Every Standard Property as an Overridable Public API

Some standard properties reflect internal runtime state and are documented as read-only or startup-initialized; other keys are application configuration. **Being able to call `System.setProperty()` does not mean the change has any effect or is supported by the runtime.**

### 8.6. Modifying Properties Concurrently Across Multiple Threads

The system properties table is **shared state across a single JVM**, not thread-local variables. One thread/test changing `lesson.stage` can affect another thread/test reading the same key. Never use `System.setProperty` to store a request ID or per-user state in a multi-threaded server.

For unit tests that genuinely need to modify a property, save **both presence and prior value**, mutate inside `try`, restore inside `finally`, and ensure tests depending on the same property do not run in parallel.

## 9. `PATH`, `JAVA_HOME`, `CLASSPATH`, and `java.class.path` Are Four Different Things

### 9.1. `PATH`: Shell/OS Locates Executables

`PATH` lists directories where the shell/process launcher looks for programs. When typing `java` or `javac` without an absolute path, `PATH` normally participates in locating the executable.

On Unix:

~~~sh
command -v java
command -v javac
~~~

On Windows CMD:

~~~bat
where.exe java
where.exe javac
~~~

In PowerShell:

~~~powershell
Get-Command java -All
Get-Command javac -All
~~~

These commands **query command lookup**; they do not prove which system properties the Java runtime actually has.

### 9.2. `JAVA_HOME`: Toolchain Convention

`JAVA_HOME` is commonly used by build tools, IDE launchers, or scripts to locate a JDK. The Java launcher itself **does not require** `JAVA_HOME` to start when the executable is invoked directly.

Do not assume `JAVA_HOME` always equals `java.home` inside the JVM: they come from **two different sources** and can point to different JDK/runtime images.

### 9.3. `CLASSPATH`: Environment Convention Supported by the Java Launcher

`CLASSPATH` is an environment variable the Java launcher can use as the default classpath when not overridden by a classpath option. It is **not** an environment variable used to locate the `java` executable.

### 9.4. `-cp` / `--class-path`: Launcher Option

~~~sh
java -cp './classes:./lib/*' com.example.Main
~~~

On Unix, the classpath element separator is typically `:`; on Windows it is typically `;`. The `*` in a classpath has **Java launcher wildcard** behavior in supported contexts; shell wildcard expansion and quoting must also be controlled.

Windows example:

~~~powershell
java -cp '.\classes;.\lib\*' com.example.Main
~~~

The Java launcher's `-cp`/`--class-path` typically **overrides the `CLASSPATH` environment variable** for that invocation. The `java.class.path` property reflects the classpath initialized by the JVM, though reassigning the property after startup does not alter active class loaders.

### 9.5. `java.home` Differs from `JAVA_HOME`, `java.class.path` Differs from `CLASSPATH`

| Name | Layer | How it is read | Meaning |
|---|---|---|---|
| `PATH` | Environment | Shell / `System.getenv("PATH")` | Locate executables. |
| `JAVA_HOME` | Environment | `System.getenv("JAVA_HOME")` | JDK/toolchain convention. |
| `CLASSPATH` | Environment | `System.getenv("CLASSPATH")` | Default classpath for the Java launcher where applicable. |
| `-cp` | CLI option | Java launcher | Select classpath when launching the JVM. |
| `java.home` | JVM property | `System.getProperty("java.home")` | Java runtime home reported by the JVM. |
| `java.class.path` | JVM property | `System.getProperty("java.class.path")` | JVM's classpath property value. |
| `user.dir` | JVM property | `System.getProperty("user.dir")` | Runtime's startup working-directory property. |

**Correct mental model:** `PATH` locates the **`java` executable** → the Java launcher processes `-cp`/`CLASSPATH` → the JVM initializes **class-loading state** and system properties → only then does application code run.

## 10. Java Launcher and Build-Tool Environment Variables Are Not Synonymous with `-D`

### 10.1. Commonly Confused Names

| Name | Kind | Who processes it and when? |
|---|---|---|
| `JAVA_TOOL_OPTIONS` | Environment variable | JVM/JNI invocation mechanism can read it to append VM options when the JVM is created. |
| `JDK_JAVA_OPTIONS` | Environment variable | Java launcher in supporting JDKs (from JDK 9) reads it to prepend valid options. |
| `_JAVA_OPTIONS` | Environment variable, not a portable public API | Supported by some JVM/VM implementations; do not rely on it across vendors. |
| `JAVA_OPTS` | Wrapper/script convention | **Not** an environment variable automatically read by every `java` executable. |
| `MAVEN_OPTS` | Maven launcher/script convention | Typically configures the JVM running Maven, not necessarily the JVM running the application itself. |
| `GRADLE_OPTS` | Gradle launcher convention | Must distinguish client VM, daemon VM, and task VM per Gradle version/config. |
| `NODE_OPTIONS` | Node.js environment variable | Used by the Node runtime to configure certain startup options. |

**Trap:** An **environment variable holding text that looks like JVM flags** does not automatically turn into system properties. A **launcher, JVM, or wrapper** must actually read and pass those flags into the JVM at initialization.

### 10.2. `JAVA_TOOL_OPTIONS` Example

~~~sh
JAVA_TOOL_OPTIONS='-Dlesson.source=tool-env' \
    java -version
~~~

In a supporting JVM, the VM can receive the `lesson.source` property even though the command line does not directly contain `-Dlesson.source=...`. A notice such as "Picked up JAVA_TOOL_OPTIONS" may be printed to **stderr**; setting this variable can also affect other JVMs launched from the same parent.

**Do not experiment with secrets**: argument values can appear in diagnostic output, crash reports, or process inspection.

### 10.3. `JDK_JAVA_OPTIONS` and Launcher Restrictions

`JDK_JAVA_OPTIONS` is supported by the Java launcher in modern JDKs; it cannot be used arbitrarily for every kind of command-line element—in particular, options specifying the main class, execution source, or ending option processing may be rejected by the launcher.

Example:

~~~sh
JDK_JAVA_OPTIONS='-Dlesson.source=jdk-launcher' \
    java -version
~~~

Do not infer from this example that it works like `-jar` or lets you replace classpath/main class arbitrarily; consult the Java launcher documentation **for the exact version**.

### 10.4. No Universal Precedence for Every Combination of Launcher Flags

When all of these are present simultaneously:

~~~text
JAVA_TOOL_OPTIONS = -Dlesson.mode=from-tool
JDK_JAVA_OPTIONS  = -Dlesson.mode=from-jdk
command line      = -Dlesson.mode=from-cli
application       = System.setProperty("lesson.mode", "from-code")
~~~

the final value depends on the **launcher/JVM option-processing order**, vendor, and whether the application mutates the property at runtime. Never guess that the order shown above applies universally across every JDK.

To debug, reduce the problem to **one source at a time**, record the command line, Java version, and running JVM, and only then test conflicting combinations.

### 10.5. Build Tools Can Spawn Multiple Separate JVMs

A single Maven or Gradle invocation can spawn a client VM, daemon VM, test worker VM, and application VM. A property set on the **build tool process** will not necessarily appear in the **test/application JVM**.

Example:

~~~text
shell env
    |
    +-- build-tool JVM
             |
             +-- test worker JVM
             |
             +-- application JVM
~~~

To pass `-Dlesson.mode` to a test JVM, use the build tool's API/configuration for forwarding **system properties to the test process**. Do not assume `mvn -D...` or `gradle -D...` always sets that property in every child JVM.

## 11. Child Processes: Environment Is Commonly Inherited, Properties Are Not

### 11.1. Java `ProcessBuilder` Has a Dedicated Environment for the Child

~~~java
import java.util.Map;

class ChildSetupExample {
    void prepare() {
        ProcessBuilder pb = new ProcessBuilder(
            "java",
            "-Dlesson.mode=from-child-argv",
            "-version"
        );

        Map<String, String> env = pb.environment();
        env.put("LP_TOOL_STAGE_DEMO_2026", "from-child-env");
        env.remove("LP_TOOL_UNUSED_DEMO_2026");

        // Do not call pb.start() in this conceptual example.
        // Modifications only prepare the environment for the child.
    }
}
~~~

`pb.environment()` returns the environment that will be supplied to the **child created by this `ProcessBuilder`**. Calling `put` and `remove` does not alter `System.getenv()` of the parent JVM or the shell environment that launched the JVM.

`ProcessBuilder.command(...)` accepts **individual argv elements**, not a shell command string that expands `$VAR`, pipes, wildcards, or quotes. Using this API properly helps reduce shell injection risks.

### 11.2. `System.setProperty` Does Not Create an Environment Variable for Children

~~~java
System.setProperty("lesson.mode", "parent-value");

ProcessBuilder pb = new ProcessBuilder("java", "-version");
// The child JVM does not automatically get lesson.mode=parent-value.
~~~

For the child JVM to receive that property, the parent must pass it through an **explicit channel** such as `-Dlesson.mode=parent-value` on argv, an environment variable understood by the child launcher, or an appropriate config file.

### 11.3. Exception Case: Environment Containing Launcher Options

If a parent JVM inherited `JAVA_TOOL_OPTIONS` and spawns a child JVM with an environment that still contains it, the child JVM **may** read that environment variable and initialize the corresponding properties. That happens because the **JVM launcher reads that environment variable**, not because `System.setProperty` automatically serializes to children.

### 11.4. Changing a Property or Environment After Child Launch Does Not Update the Child

~~~text
JVM A:
  env: APP_MODE=blue
  property: lesson.mode=blue
  |
  +--> start JVM B
             env copy: APP_MODE=blue
             property: configured by B's launcher/defaults

After B has started:
  A changes property to red --> B does not receive it automatically.
  A changes env to red      --> B does not receive it automatically.
~~~

If you need to reconfigure a **running process**, use a dynamic configuration mechanism explicitly provided by that application (API, IPC, reload, signal), rather than expecting parent environment/property edits to propagate.

### 11.5. A Finished Command Cannot Reverse-Mutate the Calling Shell

Running a Java program that calls `System.setProperty` and exits does not create a new variable in the outer shell. Java can print a config suggestion to stdout; the shell must **explicitly** parse and apply it if designed as part of the workflow—never execute untrusted stdout text as shell code.

## 12. Precedence and Read Timing: Application-Defined Policy

### 12.1. A Sample Policy, Not a Universal Standard

Suppose an internal application publishes four sources in precedence order:

~~~text
1. --mode=<value>           (CLI argument)
2. -Dlesson.mode=<value>    (JVM property)
3. LP_TOOL_STAGE_DEMO_2026  (environment variable)
4. "dev"                    (default)
~~~

In Java, the selection logic could be written:

~~~java
static String chooseMode(String cliMode) {
    if (cliMode != null) {
        return cliMode;
    }
    String prop = System.getProperty("lesson.mode");
    if (prop != null) {
        return prop;
    }
    String env = System.getenv("LP_TOOL_STAGE_DEMO_2026");
    if (env != null) {
        return env;
    }
    return "dev";
}
~~~

The value `""` **differs from `null`**: the example intentionally does not skip empty strings. The application should validate the value after choosing the source, e.g., allowing only `dev`, `test`, `prod`. If empty should count as missing, state that rule **explicitly**.

### 12.2. "Which Source Wins?" Can Only Be Answered After Defining the Contract

| Scenario | Result under *sample policy* |
|---|---|
| No CLI, property, or env | `dev`. |
| Only env = `test` | `test`. |
| Env = `test`, property = `prod` | `prod`. |
| Env = `test`, property = `prod`, CLI = `dev` | `dev`. |
| Env = `test`, property = `""` | Selects empty and fails validation. |

This ordering **does not apply by default** to Spring Boot, Gradle, Maven, .NET Configuration, Node frameworks, or other CLIs. Each tool documents its own property sources and precedence.

### 12.3. Report Both Source and Normalized Value

For debugging:

~~~text
effective mode: prod
source: CLI
validation: PASS
~~~

When configuration involves secrets, log only the **source**, `present/missing` status, and validation status—never log actual tokens. Also note that values can be overridden after startup if the application supports dynamic reload.

### 12.4. Read Once or Read on Every Call?

A `ConfigService` might cache the effective mode at startup; subsequent `System.setProperty` calls have no effect until app reload. Conversely, code calling `System.getProperty` on every request sees new values—yet thread synchronization and consistency must then be managed.

Choose an explicit **immutable startup config** or **dynamic config** design; do not let different layers pull from sources at different times and end up with conflicting configuration.

## 13. Python: `os.environ` Differs from `sys.path` and Interpreter Options

### 13.1. Python Has No Java-Style System Properties Table

Python has separate mechanisms: environment via `os.environ`, interpreter startup settings, module search path `sys.path`, and application-specific modules/config objects. **There is no single API directly equivalent to Java's `System.getProperties()` table.**

~~~python
import os
import sys

print("env:", os.environ.get("LP_TOOL_STAGE_DEMO_2026"))
print("python-version:", sys.version_info[:3])
print("module-search-entries:", len(sys.path))
~~~

If the demo env variable is absent, `os.environ.get()` returns `None`. `sys.version_info` is runtime metadata, and `sys.path` is the module search configuration **currently used by the interpreter**; neither is an environment variable.

### 13.2. `PYTHONPATH` Is Input; `sys.path` Is Runtime State

~~~text
Parent shell:
    PYTHONPATH=/some/modules
           |
           v
Python interpreter startup:
    builds sys.path from multiple sources:
    script directory, environment/input, stdlib, site-packages, ...
           |
           v
import foo   --> resolves module via sys.path and import machinery
~~~

Setting `PYTHONPATH` before launching Python can affect `sys.path` at interpreter startup. However, inside an already-running Python process, merely writing:

~~~python
os.environ["PYTHONPATH"] = "/another/modules"
~~~

**does not mean** the interpreter will immediately rebuild all of `sys.path`. If you need to adjust module lookup at runtime, use import-path configuration APIs mindfully of module-shadowing risks; for production applications, proper packaging and virtual environments are preferable.

### 13.3. Startup Environment and Runtime Flags

Variables such as `PYTHONUTF8` and `PYTHONIOENCODING` affect Python's configuration when the interpreter **starts**. The `-X utf8` flag (on supporting Python versions) can configure UTF-8 mode:

~~~sh
PYTHONUTF8=1 python3 -c 'import sys; print(sys.flags.utf8_mode)'
~~~

Do not change `PYTHONUTF8` in `os.environ` and expect already-created encodings or I/O streams to update automatically. Check behavior by **Python version**, since startup flags and default encodings have evolved across Python generations.

### 13.4. `os.environ` Can Modify the Process's Own Environment

~~~python
import os

os.environ["LP_TOOL_STAGE_DEMO_2026"] = "from-python"
print(os.getenv("LP_TOOL_STAGE_DEMO_2026"))
~~~

The value becomes visible through the Python process's environment mapping and is typically inherited by children spawned **afterward**. It does not alter the parent shell's environment. If you only need to supply env to a child, pass an `env=...` dictionary to `subprocess.run` instead of mutating global process state.

### 13.5. `sys.path` Differs from `PATH`

`PATH` (OS environment) locates the `python` executable; `sys.path` (Python runtime) locates modules on `import`. Two uses of the word "path" denote **two different problems**. `PYTHONPATH` is an environment input affecting imports, not a replacement for `PATH` executable lookup.

## 14. Node.js: `process.env` Differs from Startup Flags and Runtime Info

### 14.1. `process.env` Is the Node Process's Environment

~~~javascript
console.log(process.env.LP_TOOL_STAGE_DEMO_2026 ?? "(missing)");
console.log(process.version);
console.log(process.cwd());
~~~

- `process.env` exposes the environment variables seen by the Node process.
- `process.version` is the Node runtime version.
- `process.cwd()` returns the process's actual current working directory, not a Java property.

Node has no standard system-properties table equivalent to Java `System.getProperty`. Flags and settings are expressed via launcher arguments, `process.execArgv`, environment, and dedicated APIs.

### 14.2. `NODE_OPTIONS` Is an Environment Variable Read by Node at Startup

Simple invocation example:

~~~sh
NODE_OPTIONS='--max-old-space-size=512' node -e 'console.log(process.version)'
~~~

`NODE_OPTIONS` is not a string property created after Node starts. The Node launcher/runtime parses **permitted options** at startup. Some flags are restricted, and precedence when colliding with direct CLI flags follows Node's specific rules.

Writing in running Node code:

~~~javascript
process.env.NODE_OPTIONS = "--max-old-space-size=512";
~~~

does **not reset the heap limit of the current runtime**. However, a Node child spawned afterward with inherited environment can read that startup setting if applicable.

### 14.3. Modifying `process.env` Is Process-Scoped

~~~javascript
const oldValue = process.env.LP_TOOL_STAGE_DEMO_2026;
const existed = Object.prototype.hasOwnProperty.call(
  process.env, "LP_TOOL_STAGE_DEMO_2026"
);

try {
  process.env.LP_TOOL_STAGE_DEMO_2026 = "from-node";
  console.log(process.env.LP_TOOL_STAGE_DEMO_2026);
} finally {
  if (existed) {
    process.env.LP_TOOL_STAGE_DEMO_2026 = oldValue;
  } else {
    delete process.env.LP_TOOL_STAGE_DEMO_2026;
  }
}
~~~

This is a restoration demo. Environment values are text; when an application needs typed config (Boolean, integer, durations), parse and validate instead of treating the string `"false"` as Boolean false in arbitrary contexts.

### 14.4. Node `process.cwd()` Can Be Changed via a Dedicated API

`process.chdir(path)` is an API that changes the **process's current working directory** (if supported and the operation succeeds). It is not equivalent to editing some string key in `process.env`. This is a useful contrast with Java's `System.setProperty("user.dir", ...)`.

## 15. .NET and PowerShell: Runtime Settings Are Not Environment Variables

### 15.1. .NET Has Multiple Distinct Configuration Mechanisms

There is no Java `-Dkey=value` applying identically to every .NET application. Common configuration sources include:

| Source | Example | Role |
|---|---|---|
| Process environment | `[Environment]::GetEnvironmentVariable("NAME")` | Reads environment variables. |
| `AppContext` data/switches | `AppContext.GetData(...)`, `AppContext.TryGetSwitch(...)` | Runtime/library settings in certain scenarios. |
| Runtime config file | `.runtimeconfig.json` | Configures the .NET host/runtime at startup. |
| `DOTNET_` / `COMPlus_` environment | Documented `DOTNET_...` keys | Certain runtime/host settings read from environment. |
| CLI arguments | `--mode test` | Processed by application or host parser. |
| Framework configuration | JSON, environment provider, command-line provider, secrets | App config sources using .NET Configuration. |

Do **not** assume every `DOTNET_`-prefixed variable is valid; only keys documented by the runtime/host carry meaning. Likewise, `AppContext` does not share the same contract as Java's system properties table.

### 15.2. C# Example: Environment vs. `AppContext` Switch

~~~csharp
using System;

string? stage = Environment.GetEnvironmentVariable("LP_TOOL_STAGE_DEMO_2026");

AppContext.SetSwitch("Lesson.DemoSwitch", true);
bool found = AppContext.TryGetSwitch("Lesson.DemoSwitch", out bool enabled);

Console.WriteLine(stage is null ? "env=missing" : "env=present");
Console.WriteLine($"switch-present={found}; enabled={enabled}");
~~~

This is conceptual C# for .NET versions supporting nullable reference types. `AppContext.SetSwitch` **does not create an environment variable** `Lesson.DemoSwitch`. Runtime switches consumed by the framework may be read once at initialization, so setting them afterward does not guarantee changing running behavior.

### 15.3. .NET `Process`/`User`/`Machine` Are Three Different Scopes

On Windows, the `Environment` API has overloads for `Process`, `User`, and `Machine`; the last two typically relate to persistent system configuration. Setting User/Machine does not update the environment of all running processes. In this lesson, **do not edit the Registry**.

### 15.4. PowerShell `Env:` Differs from Automatic/Preference Variables

| PowerShell | What is it? |
|---|---|
| `$env:LP_TOOL_STAGE_DEMO_2026` | Environment variable in the shell process. |
| `$PSVersionTable.PSVersion` | PowerShell runtime version metadata. |
| `$ErrorActionPreference` | PowerShell engine preference variable. |
| `$PROFILE` | Profile script path metadata for the current host/context. |
| `$PWD` | Current location of the PowerShell provider; may differ from OS process CWD in some situations. |

Setting `$env:ErrorActionPreference` is not the same as setting `$ErrorActionPreference`. A similar name does not turn an **environment variable** into a **preference variable** read by the PowerShell engine.

### 15.5. Do Not Apply Java `-D` Syntax to Every Runtime

`python -Dname=value`, `node -Dname=value`, or `dotnet -Dname=value` is not a universal runtime convention. Each launcher has its own flag grammar and may reject unknown options. Consult the official documentation for the **exact executable and version**, rather than forcing every runtime into one syntax.

## 16. IDEs, CI, Containers, and Services: Who Actually Supplies Config?

### 16.1. Why Does the Terminal Work While the IDE Runs Wrong?

Example:

~~~text
Terminal A:
    JAVA_HOME=/opt/jdk-21
    PATH=.../jdk-21/bin:...
    java -> JDK 21

IDE launched earlier:
    stale environment snapshot
    project SDK -> JDK 17
    Run configuration -> -Dlesson.mode=ide
~~~

An IDE can select the JDK via internal settings rather than solely from a terminal's `JAVA_HOME` or `PATH`. Inspect the **Run Configuration**, JDK executable, VM options, program arguments, and working directory of the **target Java process**.

### 16.2. CI Must Separate Configuration for Tools vs. Apps

A pipeline may involve:

~~~text
CI job shell environment
  |
  +--> Build tool JVM (JAVA_HOME + build VM flags)
  |
  +--> Test JVM (test JVM args/properties/env)
  |
  +--> Application JVM (app args/properties/env)
~~~

If the pipeline sets `JAVA_TOOL_OPTIONS`, multiple JVMs may receive it. If the pipeline only passes `-Dlesson.mode=ci` to the Maven/Gradle client, there is no universal rule that the test/app JVM inherits that same property.

### 16.3. Container `ENV` Does Not Automatically Change Java Properties

In a Dockerfile:

~~~dockerfile
# Conceptual example; do not build a real image in this lesson.
ENV LP_TOOL_STAGE_DEMO_2026=container
CMD ["java", "-Dlesson.stage=explicit", "-jar", "/app/app.jar"]
~~~

`ENV` creates an environment variable for the container process at runtime, while `-D` is a JVM option in argv. Both exist independently unless the application explicitly merges them.

Never bake secrets into `ENV` in a Dockerfile build, as they persist in image layers and metadata. Use an appropriate orchestrator/runtime secret mechanism and avoid logging sensitive values.

### 16.4. Service Managers and Schedulers

`systemd`, cron, Windows Task Scheduler, and service wrappers do not necessarily read interactive shell profiles or share your development terminal's `PATH`. Explicitly specify:

- Clear executable path or JDK version.
- Accurate working directory.
- Environment provisioned by the service manager/runner.
- Runtime options and application arguments.
- Secret handling and access permissions.

Never use `java -version` in a personal terminal as sole proof of which JVM version a real service runs.

### 16.5. `PATH` in CI Can Change After a Process Has Started

Modifying `PATH` inside a CI step's shell does not automatically update the **running CI agent process**, or a subsequent step if the runner spawns separate processes. Know how your runner persists environment across steps. Likewise, changing a test JVM's property does not change a service JVM in a later stage.

## 17. Safety, Secrets, and Avoiding Unintended Global Configuration

### 17.1. Environment Variables Are Not an Absolute Secret Vault

Environment variables can be:

- Inherited by child processes that do not need the secret.
- Exposed via logs, diagnostic dumps, container metadata, or process management tools depending on OS/permissions.
- Printed by frameworks/programs during debugging.
- Saved in persistent user, runner, or orchestrator configurations if misconfigured.

Therefore **never print the entire environment** into CI logs. Passing tokens via environment is sometimes necessary for integration, yet must be paired with secret stores, least privilege, child scoping, short lifetimes, and rotation policies.

### 17.2. System Properties Do Not Automatically Protect Secrets

Values in `-Dkey=value` can be exposed via command-line inspection, JVM diagnostic utilities, thread/process dumps, or logs. Values in `System.getProperties()` can also be read by debugging tools.

Avoid:

~~~sh
# DO NOT run with real data:
# java -Dapi.token=SUPER_SECRET -jar app.jar
~~~

This example illustrates the risk only. Do not conclude that **environment is safer than system properties on every OS**, or vice versa. Both have exposure surfaces.

### 17.3. Global JVM Properties Are Shared Mutable State

`System.setProperty` modifies a JVM-wide table. If one web request sets `lesson.tenant` and another request reads it immediately, **cross-request contamination** or race conditions can occur.

Instead of global mutable properties, pass validated config via constructors, dependency injection, request context, or thread-safe application-managed state. Reserve system properties for genuinely JVM-wide configuration.

### 17.4. Do Not Trust Environments Received from Untrusted Sources

A program run under `sudo`, a service manager, a shell wrapper, or inside a container may receive an unexpected environment or one altered by an upstream process.

- Do not put untrusted directories at the front of `PATH` when invoking critical tools.
- Do not trust `JAVA_TOOL_OPTIONS` or `NODE_OPTIONS` from uncontrolled sources.
- Validate that application mode values belong to an allowlist.
- Never treat a property like `app.admin=true` as authorization proof; authorization must come from security enforcement.
- Never use `eval` or `Invoke-Expression` to "apply" untrusted env/CLI values.

### 17.5. Establish Logging Rules

A useful diagnostic log with minimal exposure:

~~~text
tool: java
runtime-major: 21
configuration-key: lesson.mode
source: command-line property
present: true
validation: PASS
~~~

There is no need to print the entire raw command line, entire environment, or all Java system properties. If configuration contains internal paths, consider masking details per policy.

### 17.6. Restoring After Labs and Unit Tests

If modifying a property in a test:

~~~java
String key = "lesson.unitTest";
String before = System.getProperty(key);

try {
    System.setProperty(key, "temporary");
    // Use only in controlled single-threaded tests.
} finally {
    if (before == null) {
        System.clearProperty(key);
    } else {
        System.setProperty(key, before);
    }
}
~~~

This **restores the current JVM's property state**. It does not undo side effects that already occurred when a library read the property during the test, nor does it solve races with parallel tests.

### 17.7. Why Avoid Standard Runtime Property Names in Labs?

Modifying `java.home`, `user.dir`, `java.class.path`, or `file.encoding` can cause unpredictable behavior or break libraries. Use only the test namespace `lesson.*` and environment prefix `LP_TOOL_*_DEMO_2026`.

## 18. Common Misconceptions and Diagnostics

### 18.1. "I exported `APP_MODE`, yet `System.getProperty` returns `null`"

**Cause:** `export` creates an environment variable, not a Java property. **Fix:** Use `System.getenv("APP_MODE")`, or pass `-Dapp.mode=...` and read `System.getProperty("app.mode")` as required by application policy.

### 18.2. "I passed `-Dfoo=bar`, yet `System.getenv("foo")` is still `null`"

**Cause:** `-D` sets a Java property, not an environment variable. **Fix:** Call `System.getProperty("foo")`.

### 18.3. "`-D` placed after the `Main` class name has no effect"

**Cause:** It becomes an application argument rather than a JVM option. **Fix:** Put `-D` before the main class or `-jar` in the command.

### 18.4. "`System.setProperty` does not change the parent shell's environment"

**Cause:** Properties belong to the JVM process with no reverse propagation mechanism. **Fix:** Use a designed stdout/IPC/file channel instead of expecting parent environment changes.

### 18.5. "Child process does not receive parent's Java system property"

**Cause:** JVM properties are not copied automatically by the OS. **Fix:** Pass `-D` or another explicit config source to the child JVM.

### 18.6. "Edited `java.class.path`, yet the class still fails to load"

**Cause:** Class loaders/classpath are already initialized; a string property does not reconfigure class loading. **Fix:** Set `-cp` at launch or use an appropriate class-loading API.

### 18.7. "Edited `user.dir`, yet the process stays in the old directory"

**Cause:** The system property differs from the OS's real working directory. **Fix:** Set the working directory before launch or use a runtime-supported CWD change API.

### 18.8. "Edited `file.encoding`, yet output still shows mojibake"

**Cause:** Charsets may be cached or streams already created; the property is not an instant encoding switch. **Fix:** Specify the encoding explicitly on each reader/writer and inspect raw bytes.

### 18.9. "`JAVA_HOME` differs from `java.home`"

**Cause:** `JAVA_HOME` is set by the launcher/toolchain, while `java.home` is reported by the JVM. **Fix:** Inspect the executable launched and the system property of **that exact JVM**.

### 18.10. "`JAVA_HOME` is right, yet typing `java` runs another version"

**Cause:** `PATH`, aliases, wrappers, or launch configs select a different executable. **Fix:** Check `command -v java`/`Get-Command java -All` and the Java version.

### 18.11. "`PATH` contains the JDK, yet importing a class fails"

**Cause:** `PATH` locates executables, not the Java classpath. **Fix:** Check `-cp`, module path, dependencies, and class-loading configuration.

### 18.12. "`CLASSPATH` is set, yet `-cp` selects another directory"

**Cause:** `-cp` normally overrides the `CLASSPATH` environment variable. **Fix:** Inspect the actual launcher argv and check `java.class.path` as needed.

### 18.13. "`JAVA_OPTS` has no effect when invoking `java` directly"

**Cause:** `JAVA_OPTS` is a script/wrapper convention, not a universally recognized Java launcher variable. **Fix:** Pass JVM options explicitly via argv or use a documented wrapper.

### 18.14. "`MAVEN_OPTS` sets a property, yet the test JVM does not see it"

**Cause:** The tool/client VM and test worker VM are separate processes. **Fix:** Configure system properties for the target JVM through the build tool.

### 18.15. "`JAVA_TOOL_OPTIONS` makes Java print an extra line to stderr"

**Cause:** The JVM reports picking up options from the environment. **Fix:** Check the variable in the Java process's environment; do not treat every stderr notice as a failure when exit code and tool contract indicate success.

### 18.16. "`JDK_JAVA_OPTIONS` containing `-jar` causes a launcher error"

**Cause:** The Java launcher restricts which options may appear in this variable. **Fix:** Use `JDK_JAVA_OPTIONS` only for documented options; specify main/jar selection on the primary command line.

### 18.17. "The same `-D` comes from three sources and the final value is hard to predict"

**Cause:** CLI, environment options, and wrappers may each add or reorder VM options. **Fix:** Isolate one source at a time, measure the effective property in the target JVM, and verify launcher/version precedence.

### 18.18. "Setting an environment variable after the program starts does not change the app"

**Cause:** Environment is supplied at process creation; the app may also cache config at startup. **Fix:** Restart the target process or use an official dynamic config API.

### 18.19. "Trying to mutate `System.getenv()` throws `UnsupportedOperationException`"

**Cause:** The environment map returned by the Java API is unmodifiable. **Fix:** Set env in the launcher or use `ProcessBuilder.environment()` for children.

### 18.20. "A property is missing yet code receives an empty string"

**Cause:** Confusing `null` (missing) with `""` (empty), or a launcher creating an empty value. **Fix:** Check presence separately and validate per contract.

### 18.21. "`LESSON_STAGE` and `lesson_stage` produce different results"

**Cause:** Environment names on Unix are case-sensitive; Windows follows different rules. **Fix:** Use consistent casing per target OS. Java property keys are strictly case-sensitive strings.

### 18.22. "Modifying `NODE_OPTIONS` inside Node code does not change the heap limit"

**Cause:** Startup options were read when Node launched. **Fix:** Set the environment variable before launching a new process.

### 18.23. "Modifying `PYTHONPATH` in Python still fails to find the module"

**Cause:** `sys.path` is initialized by import/path configuration; changing environment at runtime does not rebuild it. **Fix:** Choose the right Python interpreter/venv/package or configure import paths intentionally.

### 18.24. "Setting an `AppContext` switch does not add a key to `System.getenv`"

**Cause:** `AppContext` is a .NET runtime/library namespace, not the environment. **Fix:** Query the right API for what you need.

### 18.25. "Setting `$env:ErrorActionPreference` does not change cmdlet error policy"

**Cause:** That is an environment variable, distinct from PowerShell engine's `$ErrorActionPreference`. **Fix:** Use the preference variable or `-ErrorAction` as appropriate.

### 18.26. "A unit test changes a system property and another test fails"

**Cause:** The property table is global JVM state, not thread-local. **Fix:** Restore carefully and avoid running tests that share the same key in parallel.

### 18.27. "Terminal runs the new JDK, IDE still reports the old JDK"

**Cause:** The IDE uses its own Project SDK, run configuration, or earlier environment snapshot. **Fix:** Verify the executable, VM options, and actual runtime of the target process.

### 18.28. "Changed User/Machine variables, yet the service does not see them"

**Cause:** Running service processes retain their earlier environment; launchers/sessions have separate rules. **Fix:** Verify inside a new process in the proper context and follow an approved restart procedure.

### 18.29. "Config logging leaked a password"

**Cause:** Printing `System.getenv()`, `System.getProperties()`, or raw argv. **Fix:** Log only key names, sources, and validation status; redact sensitive data.

### 18.30. "Program reports success even though config was ignored"

**Cause:** Runtime never read that property/env or framework silently fell back. **Fix:** Verify **effective value**, source, validation, and exit status rather than relying on the shell command finishing without error.

## 19. Lab 1: Proving Java Environment and System Properties Are Independent

**Goal:** Reproduce both namespaces with a minimal, observable Java program without modifying profiles, the Registry, `PATH`, or standard runtime properties.

### 19.1. Prepare a Dedicated Lab Directory

Choose **a new directory with no conflicting filenames** that you own. Create `LessonConfigDemo.java` with the full code from **section 7.1**. Do not work inside a real project repository directory or overwrite existing source files.

Check version:

~~~sh
java -version
~~~

With Java 11+, source-file mode lets you run the `.java` file directly. On JDK 8, compile with `javac` first as in section 7.4.

### 19.2. Run in a POSIX Shell

~~~sh
LP_TOOL_STAGE_DEMO_2026='from-env' \
    java -Dlesson.stage=from-property LessonConfigDemo.java
~~~

Expected output:

~~~text
env=[from-env]
property=[from-property]
property-after=[modified-in-jvm]
env-after=[from-env]
~~~

If `java` is missing from `PATH`, do not select an executable from an untrusted source; verify your toolchain. If the JVM is pre-11, use the controlled compile-and-run steps.

### 19.3. Vary One Source at a Time

| Run | Env `LP_TOOL_STAGE_DEMO_2026` | JVM option | Observation |
|---|---|---|---|
| A | `from-env` | `-Dlesson.stage=from-property` | Two independent values. |
| B | `second-env` | `-Dlesson.stage=from-property` | Only initial `env` changes. |
| C | `from-env` | `-Dlesson.stage=second-property` | Only initial `property` changes. |
| D | No env and no `-D` | None | Typically both missing unless injected by another source. |

In run D, if the machine pre-injects environment or launcher options, output may differ. Inspect the actual environment instead of blindly changing global variables.

### 19.4. Questions with Answers

1. **Why did `property-after` change while `env-after` stayed the same?** Because `System.setProperty` modifies only the JVM property table.
2. **After the program exits, if you run again without `-D`, does the property retain `modified-in-jvm`?** No, unless another startup source explicitly sets it again.
3. **Is placing `-Dlesson.stage` after the source filename equivalent to a VM option?** No; it typically becomes an application argument.
4. **If env and property have the same value, do they become one namespace?** No.

**Pass criteria:** Explain both sources, runtime property mutation inside the JVM, and independence from the environment.

## 20. Lab 2: Shell Variables, Exported Environment, and PowerShell Scoping

**Goal:** Show what is required for a child process to receive an environment variable and why PowerShell variable scope differs from `Env:`. Do not alter `PATH`, User/Machine registry, profiles, or external data.

### 20.1. POSIX `sh`: local → `export` → child

~~~sh
(
    if [ "${LP_TOOL_ISOLATION_DEMO_2026+x}" = x ]; then
        printf '%s\n' 'demo name already exists; skip'
    else
        LP_TOOL_ISOLATION_DEMO_2026=local-only
        sh -c 'printf "before-export=<%s>\n" "${LP_TOOL_ISOLATION_DEMO_2026-unset}"'

        export LP_TOOL_ISOLATION_DEMO_2026
        sh -c 'printf "after-export=<%s>\n" "${LP_TOOL_ISOLATION_DEMO_2026-unset}"'
    fi
)
~~~

Expected output if the test variable name did not already exist:

~~~text
before-export=<unset>
after-export=<local-only>
~~~

`(...)` creates a subshell so changes do not leak back to the parent shell. `sh -c` starts a new process that sees **only exported variables**. Once the subshell exits, no profile or persistent variables need cleanup.

### 20.2. PowerShell: Modify `Env:` and Restore with `finally`

~~~powershell
& {
    $path = 'Env:\LP_TOOL_ISOLATION_DEMO_2026'
    if (Test-Path -LiteralPath $path) {
        throw 'Demo variable already exists; skip'
    }

    try {
        $env:LP_TOOL_ISOLATION_DEMO_2026 = 'from-powershell'
        Write-Output ('process-env={0}' -f $env:LP_TOOL_ISOLATION_DEMO_2026)

        $plainVariable = 'inside-scope'
        Write-Output ('plain-variable={0}' -f $plainVariable)
    }
    finally {
        if (Test-Path -LiteralPath $path) {
            Remove-Item -LiteralPath $path
        }
    }
}
~~~

Output:

~~~text
process-env=from-powershell
plain-variable=inside-scope
~~~

Because `$env:` mutates the **PowerShell process** environment, the lab restores it explicitly in `finally`. Do not assume exiting a script block resets environment variables the way it resets ordinary PowerShell variables.

### 20.3. Practice Questions

1. If you omit `export` in the POSIX snippet, what does the second `sh -c` receive? **Still unset**, unless the variable already carried an export attribute from elsewhere (the lab checks to avoid collisions).
2. Why didn't `sh -c` change `LP_TOOL_ISOLATION_DEMO_2026` in the parent? **The child has its own process environment.**
3. If you remove `finally` in the PowerShell lab, what is the risk? **The environment variable remains in the PowerShell session after the script block exits.**
4. If you assign `$plainVariable` inside the script block, does it automatically become an environment variable? **No.**

**Pass criteria:** Accurately distinguish shell-local, exported environment, PowerShell process environment, and cleanup strategy.

## 21. Lab 3: Java `ProcessBuilder` Preparing Environment and Properties for a Child

**Goal:** Prove that a child JVM process receives the environment prepared by its parent, yet does not inherit properties set via `System.setProperty` in the parent JVM. Run on JDK 11+ with source-file mode.

### 21.1. Create the File in a Dedicated Lab Directory

In a fresh practice directory, create `ChildLaunchLab.java`:

~~~java
import java.nio.file.Path;

public class ChildLaunchLab {
    private static String show(String value) {
        return value == null ? "(missing)" : "[" + value + "]";
    }

    public static void main(String[] args) throws Exception {
        if (args.length > 0 && "child".equals(args[0])) {
            System.out.println("child.env=" +
                show(System.getenv("LP_TOOL_CHILD_DEMO_2026")));
            System.out.println("child.prop=" +
                show(System.getProperty("lesson.child.demo.2026")));
            System.out.println("child.parent-prop=" +
                show(System.getProperty("lesson.parent.demo.2026")));
            return;
        }

        System.setProperty("lesson.parent.demo.2026", "parent-only");

        String javaName = System.getProperty("os.name").startsWith("Windows")
            ? "java.exe" : "java";
        String javaExe = Path.of(
            System.getProperty("java.home"), "bin", javaName
        ).toString();

        ProcessBuilder pb = new ProcessBuilder(
            javaExe,
            "-Dlesson.child.demo.2026=child-argv",
            "ChildLaunchLab.java",
            "child"
        );
        pb.environment().put("LP_TOOL_CHILD_DEMO_2026", "child-env");
        pb.inheritIO();

        int exitCode = pb.start().waitFor();
        System.out.println("child.exit=" + exitCode);
        if (exitCode != 0) {
            throw new IllegalStateException("Child failed");
        }
    }
}
~~~

Run from the **directory containing the file**:

~~~sh
java ChildLaunchLab.java
~~~

### 21.2. Expected Output on a JDK Supporting Source-File Mode

~~~text
child.env=[child-env]
child.prop=[child-argv]
child.parent-prop=(missing)
child.exit=0
~~~

`child.env` comes from `pb.environment().put`; `child.prop` comes from `-D` on the **child JVM's** argv; and `System.setProperty("lesson.parent.demo.2026", ...)` in the parent **does not automatically transfer to the child**.

**Caveat:** If the launcher/JVM already had the same key injected upstream via environment options, output may differ. Before blaming a bug, check actual child inputs and launcher flags. The lab also assumes the source file is accessible via relative path from the process working directory.

### 21.3. Why Not Use `java` from `PATH` for the Child?

Constructing `javaExe` from `java.home` selects the executable associated with the **parent JVM** in standard JDK installations, rather than accidentally picking a different `java` from `PATH`. This is still a **specific launcher choice**; production programs must handle OS/runtime layouts that may differ.

### 21.4. Why Does `ProcessBuilder` Not Require Shell-Style Quoting?

Each element of `ProcessBuilder(javaExe, "-D...", "ChildLaunchLab.java", "child")` is a **separate argument**. There is no need to concatenate the command into one shell string and re-parse it; this also avoids errors when paths contain spaces.

### 21.5. Exercises with Answers

1. Omit `pb.environment().put`. Is `child.env` guaranteed to be missing? **Not strictly**: it could be inherited from the parent JVM's environment; check the source.
2. Omit `-Dlesson.child.demo.2026=child-argv`. What is `child.prop` typically? **Missing**, assuming no other source supplies it.
3. Why is `child.parent-prop` typically missing? **Parent JVM system properties are not automatically propagated to child JVMs.**
4. Does modifying `pb.environment()` alter `System.getenv()` of the parent JVM? **No.**
5. What happens if the child lacks the source file in its working directory? **The launcher fails with a non-zero exit code; verify path and source mode.**

**Pass criteria:** Correctly state one environment source, one property source, and child inheritance boundaries.

## 22. Checklist Before Configuring Shells, Runtimes, Build Tools, or Services

| Question | Check / action |
|---|---|
| **Who am I supplying data to?** | Shell, child process, JVM runtime, or application framework? |
| **Is this environment or property?** | Separate `System.getenv` from `System.getProperty`. |
| **Is the shell variable exported?** | POSIX requires `export` for children to inherit. |
| **In PowerShell, which scope did `$env:` modify?** | Remember `Env:` belongs to the process and does not auto-revert when a script block exits. |
| **Do I need persistent User/Machine changes?** | For a single job, **no**; supply env when spawning the child. |
| **Where is the Java `-D` option placed?** | Before main class, source file, or `-jar`. |
| **Is the property key cased accurately?** | Java property string keys are case-sensitive. |
| **Are missing and empty distinguished?** | Check `null` and `""` separately. |
| **Does the app auto-map env to properties?** | Read docs/code; never assume it does. |
| **Does the app read config once or per request?** | Identify startup-only, cached, or dynamic behavior. |
| **Am I modifying standard JVM properties?** | Avoid; use the `lesson.*` namespace for labs. |
| **Does `JAVA_HOME` match the Java executable?** | Check the actual launcher and Java version. |
| **What is `PATH` used to locate?** | Executables; not Python import paths or Java classpaths. |
| **Is `CLASSPATH` overridden by `-cp`?** | Inspect argv and class-loading config. |
| **Are `JAVA_TOOL_OPTIONS`/`JDK_JAVA_OPTIONS` present?** | Check sources, JVM vendor/version; never log secrets. |
| **Which launcher processes `JAVA_OPTS`?** | Check wrappers/build tools; do not treat it as a universal JVM standard. |
| **Are multiple JVMs involved in build/test?** | Configure the right client, daemon, test worker, or app JVM. |
| **Spawning a child via `ProcessBuilder`?** | Set `pb.environment()` and separate argv for the child. |
| **Using Python `PYTHONPATH`?** | Distinguish startup input from runtime `sys.path`. |
| **Using Node `NODE_OPTIONS`?** | Set before startup, using only Node-supported flags. |
| **Using .NET `AppContext`?** | Do not confuse with `Environment.GetEnvironmentVariable`. |
| **Reading PowerShell preferences?** | `$ErrorActionPreference` differs from `$env:ErrorActionPreference`. |
| **Are secrets in `-D`/env/argv?** | Never dump logs; use secret management and least privilege. |
| **Do CI/IDE/containers differ from terminal?** | Inspect the target process's config, not just the dev shell. |
| **Has the app received the effective value?** | Verify value and source after precedence and validation. |
| **Command succeeded yet app did not change?** | Check startup caching, scope, timing, and status. |
| **Am I testing on real `PATH`/`JAVA_HOME`?** | No; use only demo variables, demo properties, and isolated labs. |

### 22.1. Quick Decision Tree

~~~text
             Want to configure an application?
                            |
                            v
                  Who reads the value?
                    /          |         \
               Shell/OS     Runtime     Framework/app
                   |           |              |
             environment   Startup/prop?   App-specific sources
                   |        /        \          |
                   v     JVM -D     Other API   v
             Child proc    |          |    Check precedence
                   |       v          v         |
                   +---> Read effective config <--+
                                  |
                                  v
                       Validate / handle missing
                                  |
                                  v
                      Log source, never leak secrets
~~~

### 22.2. Seven Short Rules

1. **Environment belongs to the process; Java system properties belong to the JVM.**
2. **Matching names do not imply automatic synchronization.**
3. **Parent changes after child startup do not propagate to the child.**
4. **Re-setting a property does not mean the runtime re-read it or reinitialized.**
5. **`PATH`, classpath, and module search paths serve different purposes.**
6. **Every framework and launcher has its own precedence; verify on the actual process.**
7. **Never use global configuration or real secrets as test data.**

## 23. Self-Check Questions

1. What does the OS/runtime attach environment variables to?
2. Who manages the Java system properties namespace?
3. Does an unexported shell variable automatically appear in a child process?
4. What does `export` in a POSIX shell do?
5. Does modifying an environment variable inside a child process update the parent shell's variable?
6. Does modifying `$env:NAME` inside a PowerShell script block auto-revert when leaving the block?
7. How do `set` and `setx` in Windows CMD differ in scope?
8. Which Java API reads an environment variable?
9. Which Java API reads a system property?
10. Does `System.setProperty` create a corresponding environment variable?
11. Does `System.clearProperty` delete an environment variable?
12. Where must Java `-Dlesson.mode=dev` be placed relative to the main class?
13. If `-Dfoo=bar` is placed after the main class, how is it normally interpreted?
14. What does `System.getProperty` return when a property does not exist?
15. How does `-Dlesson.mode=` differ from a missing property?
16. Does a Java property automatically receive a same-named environment variable?
17. Can you directly mutate the map returned by `System.getenv()` to update the environment?
18. Why does `System.setProperty("user.dir", ...)` not replace `cd`?
19. Does changing `java.class.path` at runtime update already-created class loaders?
20. Why is changing `file.encoding` at runtime not a fix for all encoding errors?
21. When can a Java property become cached in a library?
22. Does changing a property in a multi-threaded JVM affect all threads?
23. What is `PATH` primarily used to find?
24. Must `JAVA_HOME` equal `java.home`?
25. How does `CLASSPATH` differ from `PATH`?
26. How does `-cp` affect `CLASSPATH` in the Java launcher?
27. Does `JAVA_TOOL_OPTIONS` belong to environment variables or Java system properties?
28. Does `JDK_JAVA_OPTIONS` allow every kind of Java launcher option?
29. Is `JAVA_OPTS` automatically understood by every `java` executable?
30. Why might `MAVEN_OPTS` not reach the application or test JVM?
31. Which Java `ProcessBuilder` API sets a dedicated environment for a child?
32. Does `System.setProperty` in a parent JVM automatically transfer to a child JVM?
33. If a child inherits `JAVA_TOOL_OPTIONS`, from which source can properties appear in the child?
34. Is precedence among CLI, environment, and config files identical across all frameworks?
35. Should an empty string and missing be treated as the same state?
36. In Python, how does `PYTHONPATH` differ from `sys.path`?
37. Does changing `process.env.NODE_OPTIONS` inside a running Node process immediately alter the heap limit?
38. Is .NET `AppContext.SetSwitch` equivalent to creating an environment variable?
39. In PowerShell, is `$env:ErrorActionPreference` the same as `$ErrorActionPreference`?
40. When config contains secrets, should you log all of `System.getenv()`, `System.getProperties()`, or raw argv?

## 24. Suggested Answers

1. Attached to the **process environment**; children usually receive a copy provided by the parent/launcher at startup.
2. Managed by the **JVM** inside the Java process.
3. No; it must be `export`ed or supplied via another launch mechanism, unless the variable already carried the export attribute.
4. Marks the variable to be placed into the environment of child processes.
5. Not automatically.
6. No; `Env:` is bound to the PowerShell process and requires manual restoration if desired.
7. `set` modifies the current CMD environment; `setx` sets persistent configuration for future processes without immediately updating the current process.
8. `System.getenv("NAME")`.
9. `System.getProperty("key")`.
10. No; it modifies only the property table inside the JVM.
11. No; it clears only the **property**, leaving the OS environment untouched.
12. Before the main class, source file, or `-jar`, in the JVM launcher options position.
13. As an **application argument**, unless the app has its own custom parser.
14. `null` for an absent key.
15. An empty string is a **present property** with a value, not missing.
16. Not by default; a launcher, framework, or app must explicitly map it.
17. No; the map returned by `System.getenv()` cannot be mutated that way.
18. Because the property is text inside the JVM and does not change the OS working directory.
19. No; the string property does not automatically reconfigure class loaders.
20. Because encoders/decoders and the default charset may be selected/cached at startup; specify encoding explicitly at I/O boundaries.
21. When a component reads the property during init/constructor/static initializer and retains the value.
22. Yes; the properties table is JVM-wide shared state, not thread-local.
23. Locating executables for the shell/process launcher.
24. No; `JAVA_HOME` is an env convention, while `java.home` is reported by the JVM.
25. `PATH` finds executables; `CLASSPATH` helps the Java launcher find classes/dependencies where applicable.
26. `-cp` typically overrides the `CLASSPATH` environment variable for that invocation.
27. It is an **environment variable**; the JVM/launcher can read it and turn its contents into VM options.
28. No; there are restrictions on which options the Java launcher accepts there.
29. No; it is a wrapper/script convention, not a JVM standard honored by every `java` command.
30. The build tool, test JVM, and application JVM can be separate processes; config may apply only to the client VM.
31. `ProcessBuilder.environment()` with `put` or `remove`.
32. No; you must pass `-D` or another explicit config source.
33. From the JVM/launcher mechanism reading the inherited environment variable, not from parent `System.setProperty` propagating automatically.
34. No; that is a policy of each launcher, framework, and application.
35. Not by default; check the app contract, as empty may be an explicitly valid or invalid value.
36. `PYTHONPATH` is an environment input; `sys.path` is the module lookup state of an initialized interpreter.
37. No; `NODE_OPTIONS` is typically read by the Node launcher/runtime at startup.
38. No; it is a .NET-specific runtime config/switch API.
39. No; the former belongs to process `Env:`, while the latter is a PowerShell engine preference variable.
40. No; those sources can contain tokens, paths, or internal details. Log filtered sources, presence, and validation status instead.

## 25. References

The following official documentation helps verify behavior for the **exact runtime, launcher, and version**:

- [Java SE — System API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/System.html): `System.getenv()`, `getProperty()`, `setProperty()`, and `clearProperty()`.
- [Java SE — ProcessBuilder API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ProcessBuilder.html): child process environment and working directory.
- [Java launcher — java command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): `-D`, `-cp`, `JDK_JAVA_OPTIONS`, and JVM startup options.
- [OpenJDK JEP 330 — Launch Single-File Source-Code Programs](https://openjdk.org/jeps/330): source-file execution from Java 11.
- [OpenJDK JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset changes from JDK 18 and compatibility limits.
- [Python — os.environ](https://docs.python.org/3/library/os.html#os.environ): Python process environment.
- [Python — The initialization of the sys.path module search path](https://docs.python.org/3/library/sys_path_init.html): rules for building the module search path.
- [Node.js — process.env](https://nodejs.org/api/process.html#processenv): environment in a Node process.
- [Node.js — Command-line API](https://nodejs.org/api/cli.html): `NODE_OPTIONS` and startup options.
- [Microsoft Learn — Environment.GetEnvironmentVariable](https://learn.microsoft.com/en-us/dotnet/api/system.environment.getenvironmentvariable): .NET process environment and overloads.
- [Microsoft Learn — AppContext](https://learn.microsoft.com/en-us/dotnet/api/system.appcontext): runtime data and switches.
- [Microsoft Learn — about_Environment_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_environment_variables): `Env:` provider, Process/User/Machine scopes.
- [Gradle — Build Environment](https://docs.gradle.org/current/userguide/build_environment.html): environment, JVM properties, daemon, and tool configuration.
- [Maven — Configuring Maven](https://maven.apache.org/configure.html): Maven launcher and JVM environment/config.
- [Dockerfile reference — ENV](https://docs.docker.com/reference/dockerfile/#env): environment variables in images/containers.

**Important:** Each framework's documentation (Spring Boot, Gradle Test, Maven Surefire, .NET Configuration, Node frameworks) has its own **property sources, precedence, and process boundaries**. Do not extrapolate a pure Java example into a universal precedence rule for all tools.

## 26. Summary

Remember the short diagram:

~~~text
SHELL / LAUNCHER
    |
    +-- Environment variable    -> child process receives environment
    |                                  |
    |                                  +-- Java System.getenv()
    |                                  +-- Python os.environ
    |                                  +-- Node process.env
    |                                  +-- .NET Environment API
    |
    +-- CLI flags / JVM options -> runtime initializes its own state
                                      |
                                      +-- Java -D -> System.getProperty()
                                      +-- Python startup flags -> sys.flags/config
                                      +-- Node startup flags -> Node runtime behavior
                                      +-- .NET runtime config/AppContext
~~~

| When you want to... | Use... |
|---|---|
| Pass runtime-independent config to a child process | Environment supplied at launch. |
| Set a custom Java property | `-Dkey=value` before the main class or `System.setProperty` inside the JVM, when supported by the app. |
| Read an environment variable in Java | `System.getenv("NAME")`. |
| Read a JVM property | `System.getProperty("key")`. |
| Let the shell find the Java executable | `PATH` / absolute path to `java`. |
| Select a JDK for a toolchain | Tool/IDE configuration and the `JAVA_HOME` convention if supported by the tool. |
| Let Java find classes | `-cp`, module path, or appropriate class-loading mechanisms. |
| Let Python find modules | Packaging/venv and configuring `sys.path`/`PYTHONPATH` at the right time. |
| Have Node use a startup flag | `NODE_OPTIONS` or a valid CLI flag **before starting**. |
| Read effective config reliably | Documented precedence rules, validation, and verification in the target process. |

**Conclusion:** **Environment variables** are a mechanism for supplying data to a **process**, whereas **runtime system properties** are a configuration mechanism owned by a **specific runtime**. They can interact via a launcher or framework, yet they **do not sync automatically**, do not share identical precedence, and do not behave identically when mutated at runtime.

In scripts, CI, IDEs, and containers, verify **which executable is running, which process is reading, whether values were set before or after startup, which source takes precedence, and whether the config actually took effect**. That is how you separate a shell environment problem from a runtime property problem without recklessly editing `PATH`, profiles, or machine-wide settings.
