# App Image: Application Arguments and JVM Options for the Launcher with jpackage (Java 16+)

## 1. Goal: configuring startup parameters of a packaged application

A Java application is commonly started from the command line:

```bash
java -Xmx128m -Ddemo.profile=packaged -jar LauncherArgsDemo.jar --mode=default limit=5
```

This line illustrates **two distinct groups of parameters**:

1. **JVM options** such as `-Xmx128m` and `-Ddemo.profile=packaged` are processed by the JVM *before running `main`*. `-Xmx128m` configures the heap limit, while `-D...` sets a Java system property.
2. **Application arguments** such as `--mode=default` and `limit=5` are passed to the program via `String[] args` of `public static void main(String[] args)`. The JVM does not interpret their business meaning itself: the application itself must parse and handle them.

When packaged into an **application image** using `jpackage`, end users can open a **platform-specific launcher**, such as `LaunchDemo.exe` on Windows, instead of typing `java -jar` manually. Developers must decide:

- Which **arguments should the launcher pass to `main(String[] args)` by default** when the user supplies none?
- Which **JVM options** (system properties, heap size, runtime options) does the launcher configure itself?
- Can users **replace the application arguments** on the command line?
- If the application has multiple run modes, is a **second launcher** with separate configuration needed?
- How do we **verify that the generated app-image actually contains the intended configuration**?

Two `jpackage` options directly solve this:

```text
--arguments     default arguments for main(String[] args)
--java-options  options for the packaged launcher's JVM
```

**This is the topic of this lesson:** configuring and testing application arguments and JVM launcher options in an **app image** created with current `jpackage`.

### Applicable versions

`jpackage` appeared as an **incubating tool in Java 14** (JEP 343), continued incubating in Java 15, and became **production-ready in Java 16** (JEP 392). In modern JDKs, use the official **`jpackage`** tool rather than incubating guides or the obsolete `jdk.incubator.jpackage` module name. The hands-on examples use Java 17 code and the current JDK's `jpackage` command.

## 2. What is an application image, and how does it differ from an installer?

An **app image** is an output directory containing:

- A launcher for the operating system, such as `LaunchDemo.exe` on Windows.
- The application's JARs/modules, resources, and launcher configuration files.
- The Java runtime image required by the application (by default `jpackage` can generate this via `jlink`), saving users from having to install a separate Java runtime for each app.
- Other auxiliary files depending on the OS, JDK, and packaging configuration.

To create an app image:

```bash
jpackage --type app-image --name LaunchDemo --input app-input --main-jar LauncherArgsDemo.jar --main-class LauncherArgsDemo --dest out
```

This is an **illustrative command assuming the JAR and `app-input` directory already exist**. Without the JAR, the command will fail. `--type app-image` requests creating an **application image directory**, **not an installer file** (`.msi`, `.exe` installer, `.deb`, or `.dmg`).

**Many programs have an ".exe file" inside a Windows app image, yet that is a launcher file; it does not mean you have an EXE installer.** To create an installer, choose the corresponding package type and potentially prepare platform installation/signing tools.

`jpackage` builds output **for the operating system running the tool**; there is no automatic cross-packaging from Windows to macOS/Linux in one command. Accordingly, the `.exe` paths in this lesson target Windows. Linux/macOS have different layouts, executables, and bundle rules. Flags like `--win-console` are **Windows-only**.

## 3. Two groups of parameters: do not confuse `--arguments` with `--java-options`

| Criterion | `--arguments` | `--java-options` |
| --- | --- | --- |
| Target recipient | `String[] args` in `main` | JVM started by the launcher |
| Examples | `--mode=default`, `limit=5` | `-Ddemo.profile=packaged`, `-Xmx128m` |
| Effect | Selects app mode, data file, business flags, etc. | Configures heap, system properties, module access, and JVM options |
| When user runs launcher with new args | **New args replace the default arguments list** | Configured JVM options still apply per the launcher |
| Can repeat option when packaging? | Yes, `--arguments` multiple times | Yes, `--java-options` multiple times |
| Where is it stored? | `[ArgOptions]` section of `app-name.cfg` | `[JavaOptions]` section of `app-name.cfg` |
| Parsed by Java app itself? | Yes | No; JVM processes them before calling `main` |

### Application arguments example

```bash
jpackage ... --arguments "--mode=default" --arguments "limit=5"
```

The ellipsis here is only a **placeholder for other packaging options**, not a standalone runnable command. Passing `--arguments` twice makes `main` receive two elements by default:

```text
args[0] = --mode=default
args[1] = limit=5
```

When the user runs the launcher **without command-line arguments**, the two default values are passed to `main`. If the user runs the launcher with `--mode=cli limit=9`, those new command-line arguments **replace the default arguments list** rather than automatically appending after the defaults.

**Do not assume flags like `--mode=...` have special meaning to `jpackage` or the JVM.** They are simply strings that the author of `main` can parse.

### JVM options example

```bash
jpackage ... --java-options "-Ddemo.profile=packaged" --java-options "-Xmx128m"
```

These two JVM options are stored in the launcher and used when the launcher starts the Java runtime:

- `-Ddemo.profile=packaged`: accessed in code via `System.getProperty("demo.profile")`.
- `-Xmx128m`: sets the maximum heap managed by the JVM. This is not a guarantee that the process uses at most 128 MiB of total RAM; the JVM also uses native memory, thread stacks, code cache, and other regions.

**Do not pass a JVM option after the executable name expecting it to behave like `java -Xmx...`.** Parameters appended after a packaged launcher are normally **application arguments**, not JVM startup options. If you need a different JVM configuration, prepare a different launcher/config and test it.

## 4. Complete example: what parameters does Java `main` see?

Create the file **`LauncherArgsDemo.java`** with a standalone program:

```java
import java.lang.management.ManagementFactory;
import java.util.Arrays;

public class LauncherArgsDemo {
    public static void main(String[] args) {
        System.out.println("profile=" +
                System.getProperty("demo.profile", "unset"));

        System.out.println("args=" + Arrays.toString(args));

        System.out.println("heapOption=" +
                ManagementFactory.getRuntimeMXBean()
                        .getInputArguments().contains("-Xmx128m"));
    }
}
```

This is the complete source compilable with Java 17+. Both the public class name and filename are `LauncherArgsDemo`.

**The program directly verifies three aspects:**

1. Whether the `demo.profile` system property is passed to the JVM by the launcher.
2. Whether the `args` array contains the expected default application arguments or user-supplied runtime arguments.
3. Whether the JVM input arguments list reported by `RuntimeMXBean` contains exact `-Xmx128m`.

`ManagementFactory.getRuntimeMXBean().getInputArguments()` is suitable for **demos/diagnostics** because it reflects the set of JVM options known to the management API. It is **not a general-purpose way to confirm every JVM setting took effect in all scenarios**; options can be affected by how the launcher/runtime applies them or dynamically generated values. In this example, checking the specific target `-Xmx128m` is sufficient and has been run in practice.

### Compile and create the JAR

Run the following PowerShell commands in the directory containing `LauncherArgsDemo.java`:

```powershell
New-Item -ItemType Directory -Force -Path classes, app-input, out | Out-Null

javac --release 17 -encoding UTF-8 -d classes LauncherArgsDemo.java

jar --create --file app-input/LauncherArgsDemo.jar --main-class LauncherArgsDemo -C classes .
```

Where:

- `javac --release 17` compiles the program targeting Java 17, without needing preview flags.
- `-d classes` outputs `.class` files into a separate directory.
- `jar --create` creates a JAR with the specified main class; no manual manifest writing is needed.
- `app-input` is the source directory whose contents `jpackage --input` will copy into the app image.
- `out` receives the output directory from `jpackage`.

**Note:** these commands are Windows PowerShell; when using Bash on Linux/macOS, replace the directory creation command with `mkdir -p classes app-input out` and adjust post-packaging paths per platform. `javac` and `jar` are JDK tools, not features of `jpackage`.

## 5. Creating an app image with both application arguments and JVM options

On **Windows PowerShell**, once `app-input/LauncherArgsDemo.jar` exists, run a single command:

```powershell
jpackage --type app-image --name LaunchDemo --input app-input --main-jar LauncherArgsDemo.jar --main-class LauncherArgsDemo --dest out --arguments "--mode=default" --arguments "limit=5" --java-options "-Ddemo.profile=packaged" --java-options "-Xmx128m" --win-console
```

This command is a **tested** example with modern JDK `jpackage`. Notable parts:

- `--type app-image`: output an application image instead of an installer.
- `--name LaunchDemo`: name of the bundle and primary launcher.
- `--input app-input`: pick up the JAR/resource payload in this directory.
- `--main-jar LauncherArgsDemo.jar`: main JAR of the app, resolved relative to `--input`.
- `--main-class LauncherArgsDemo`: Java entry point in the JAR.
- `--dest out`: place output under `out`.
- Two `--arguments`: configure **two** default application args.
- Two `--java-options`: pass two JVM options for the launcher.
- `--win-console`: on Windows, create a **console launcher**, needed to observe `System.out.println` when running from the CLI.

**No Windows installer toolchain (WiX) is needed just to build `--type app-image`** for this example. If choosing `--type exe`/`msi` to build an installer, platform tool requirements may differ. The `--win-console` parameter must also not be copied verbatim to Linux/macOS.

Once built, on Windows you can run:

```powershell
.\out\LaunchDemo\LaunchDemo.exe
```

**Standard output (launched without new arguments):**

```text
profile=packaged
args=[--mode=default, limit=5]
heapOption=true
```

Meaning:

- `profile=packaged` proves the JVM read the system property from `--java-options "-Ddemo.profile=packaged"`.
- `args=[--mode=default, limit=5]` proves the two `--arguments` values were passed to `main`.
- `heapOption=true` confirms the JVM startup included `-Xmx128m` in its input arguments list.

### When the user passes arguments when launching

Next, run:

```powershell
.\out\LaunchDemo\LaunchDemo.exe --mode=cli limit=9
```

**Standard output:**

```text
profile=packaged
args=[--mode=cli, limit=9]
heapOption=true
```

Compared to the first run, **only application args changed**: `--mode=cli` and `limit=9` completely replaced `--mode=default` and `limit=5`. Both JVM options still apply because the launcher still uses its packaged JVM configuration.

Understand that "being able to pass arguments at runtime" means **the launcher's ability to accept command-line arguments**, not that the application necessarily understands a new flag. If the program does not parse or ignores an argument, the corresponding feature will not appear on its own.

## 6. Creating a secondary launcher with different config via `--add-launcher`

An app image may need multiple entry points or **multiple profiles running the same application**: the primary launcher using default mode, and a secondary launcher using "safe" or "diagnostics" mode.

`jpackage` supports:

```text
--add-launcher launcher-name=properties-file
```

`properties-file` is a Java properties-style file describing additional/overriding options for the secondary launcher. For example, create **`safe-launcher.properties`** next to the `app-input` directory containing exactly:

```properties
arguments=--mode=safe
java-options=-Ddemo.profile=safe
win-console=true
```

These keys are supported in current JDK releases:

- `arguments`: list of default arguments for the secondary launcher.
- `java-options`: JVM options for the secondary launcher.
- `win-console`: Windows option to provide a console when running.
- Other keys can include `main-jar`, `main-class`, `module`, `icon`, `description` depending on purpose; there is no need to specify them when the secondary launcher still uses the primary launcher's main JAR/class.

Run a **new** app image creation command from scratch, this time adding `--add-launcher`:

```powershell
jpackage --type app-image --name LaunchDemo --input app-input --main-jar LauncherArgsDemo.jar --main-class LauncherArgsDemo --dest out --arguments "--mode=default" --arguments "limit=5" --java-options "-Ddemo.profile=packaged" --java-options "-Xmx128m" --win-console --add-launcher "LaunchDemoSafe=safe-launcher.properties"
```

**Important:** The image creation commands in section 5 and section 6 are **two alternatives**. `jpackage` will not overwrite an existing `out/LaunchDemo` output the way you might expect. To practice section 6 after section 5, use a **new `--dest` directory**, or run **only the section 6 command from the start** when `out/LaunchDemo` does not yet exist. Do not treat `--add-launcher` as a command to patch an already-built image.

The following example was actually tested on a **fresh app image**, containing both the primary launcher `LaunchDemo.exe` and the secondary launcher `LaunchDemoSafe.exe` on Windows.

Run the secondary launcher:

```powershell
.\out\LaunchDemo\LaunchDemoSafe.exe
```

**Standard output of the tested example:**

```text
profile=safe
args=[--mode=safe]
heapOption=false
```

This shows:

- The secondary launcher used **its own application args**: `--mode=safe`.
- The secondary launcher's JVM received the **`demo.profile=safe`** system property.
- `heapOption=false` because in the example the secondary launcher had only the JVM option `-Ddemo.profile=safe`: the JVM options list **overrode** the primary launcher's choices, so `-Xmx128m` was no longer present.

**Design consequence:** If the secondary launcher still needs the primary launcher's heap limit, **declare it explicitly** in the secondary launcher's `java-options`, e.g., an appropriate line containing both `-Ddemo.profile=safe` and `-Xmx128m`. Do not assume all previous settings are accumulated. When multiple launchers have separate default JVM options, **test each launcher individually** instead of running only the primary launcher.

### When are secondary launchers useful?

- Launching the app with different **default app args**, such as data-reading mode, batch execution, or GUI mode.
- Launching the same app with different **system properties/heap sizes** for special environments, such as memory-limit diagnostics.
- Providing an extra **Windows console launcher** to inspect stdout/logs when the primary launcher is a GUI app.
- Hosting multiple main classes/modules in one image when main-jar/main-class/module and runtime configurations truly fit.

**Do not** bundle modes containing secrets into an app-image assuming those values are hidden. Default options can sit in configuration files and are easy to inspect.

## 7. Inspecting the launcher configuration file inside the app image

`jpackage` generates configuration files named after each launcher. On Windows for the example app image, the main layout is:

```text
out/
  LaunchDemo/
    LaunchDemo.exe
    LaunchDemoSafe.exe     (if --add-launcher was used)
    app/
      LaunchDemo.cfg
      LaunchDemoSafe.cfg   (if there is a secondary launcher)
      LauncherArgsDemo.jar
    runtime/
      ...
```

This is a **general Windows diagram**, not a guaranteed identical directory layout on Linux/macOS or every JDK. When inspecting, check the actual files inside the generated image.

In `app/LaunchDemo.cfg`, the two relevant sections are:

```ini
[JavaOptions]
java-options=-Djpackage.app-version=1.0
java-options=-Ddemo.profile=packaged
java-options=-Xmx128m

[ArgOptions]
arguments=--mode=default
arguments=limit=5
```

This snippet is an **excerpt of the relevant parts from a tested output**, not the entire config file and not a line-for-line format guaranteed across all JDKs. `-Djpackage.app-version=1.0` was generated by the tool according to the default version configuration in this run. The values you specified that matter most are:

- `java-options=-Ddemo.profile=packaged`.
- `java-options=-Xmx128m`.
- `arguments=--mode=default`.
- `arguments=limit=5`.

Why inspect the `cfg` file as well as run the `.exe`?

1. **Checking the `cfg` file** proves the options were **written into the image**.
2. **Running the actual launcher** proves they are **received by the JVM/`main` at runtime**.
3. **Running with different app args** proves the default-args override semantics.
4. **Running the secondary launcher** proves independent configuration rather than assuming it inherits every JVM option.

If the `cfg` looks right yet the program misbehaves, continue checking how the **application parses `args`**, the bundled runtime, quoting, resource permissions, and invalid JVM options. Do not automatically conclude `jpackage` set things wrong just because a business flag had no effect.

## 8. Handling arguments with spaces and quoting

Arguments containing spaces are a common source of errors. For instance, you want `main` to receive **one** element `"customer data"` instead of **two** elements `"customer"` and `"data"`.

According to the `jpackage` guide, when passing an argument containing spaces via `--arguments`, **two layers of quoting** are needed: one layer so the shell passes the value intact to `jpackage`, and another layer so the launcher's default argument parser understands the whole spaced part as **one argument**.

In official documentation, the general forms look like:

```text
--arguments "\"String 1\" \"String 2\""
--arguments "\"String 1\"" --arguments "\"String 2\""
```

These are illustrative examples **using shell guide escaping syntax**, not two complete commands. They show **inner quotes** to preserve spaces inside a value. **PowerShell, cmd, Bash, and Gradle/Maven build systems each have their own quoting rules.** Do not paste escapes assuming every shell processes them identically.

Ways to reduce errors:

- If possible, use a **single argument without spaces** or change it to a key-value pair that the app can parse.
- When spaces are unavoidable, inspect `Arrays.toString(args)` in the actual app and assert `args.length`/values.
- For secondary launchers, you can use a clearly quoted property line, e.g. `arguments=--file "customer data.csv"`, then test running `LaunchDemoSafe` to confirm two elements.
- Watch out for Windows paths containing spaces, shell quoting, and properties file escaping; **each layer has different rules**.
- If using `jpackage`'s `@options-file` to group packaging options, that is a **config file for the jpackage tool at build time**, not automatically `main` arguments when the launcher runs.

**Do not use `String.split(" ")` to re-split `args`**. The Java launcher has already split arguments into `String[]` elements. An argument containing spaces is already **one element**, not a string needing further splitting.

## 9. JVM options containing values and paths

### 9.1. System properties with `-D`

Common format:

```text
-Dname=value
```

Example:

```powershell
jpackage --type app-image --name LaunchDemo --input app-input --main-jar LauncherArgsDemo.jar --dest out --java-options "-Ddemo.profile=prod"
```

This is an **alternative command choice**; do not run it against an existing output with the same name. It illustrates passing a property into the JVM. `main` code can read it with:

```java
String profile = System.getProperty("demo.profile", "unset");
```

**Do not place secrets** like passwords, API keys, tokens, or credentials directly inside packaged `-D...` options: they can show up in launcher configs, diagnostic tools, or system data.

### 9.2. Heap size

`-Xms` sets the initial heap size and `-Xmx` sets the maximum heap limit. These values are **JVM options**, not application args:

```text
--java-options "-Xms64m"
--java-options "-Xmx128m"
```

The `-Xmx128m` example is only for verification. For real applications, calculate heap based on device memory, container limits, and workload requirements. Do not copy a 128 MiB limit for every workload.

### 9.3. Paths to resources in the app image

`jpackage` supports runtime expansion tokens in `--arguments` and `--java-options`, including **`$APPDIR`, `$BINDIR`, and `$ROOTDIR`**. They allow referencing resources without hardcoding a specific install location.

Illustrative example:

```text
--java-options "-Dapp.config=$APPDIR/config/settings.properties"
```

This is an **option fragment**, not a complete command. The file `config/settings.properties` must actually be included in the image payload at the expected location. When running in PowerShell, the `$` character is also used by the shell for variable expansion, so use proper quoting/escaping so `jpackage` receives the literal token to expand at runtime.

**Do not assume `$APPDIR` is a real environment variable that users must set manually.** It is a special macro expanded by the jpackage launcher. The exact resolved contents of `$APPDIR`/`$BINDIR`/`$ROOTDIR` depend on the bundle layout of the respective platform.

### 9.4. Avoiding erroneous classpath/module path overrides

For non-modular applications, `jpackage` generates a default classpath containing the JARs in `--input`. Manually specifying `-cp`, `-classpath`, or `-Djava.class.path` via `--java-options` can **override the auto-generated classpath**, preventing the launcher from finding the main class or dependencies.

If customizing the classpath is strictly necessary, make sure every required image JAR remains in the specified path, test under the real launcher, and note that Windows classpath separators differ from Linux/macOS.

For modular applications, `jpackage`'s `--module-path` and `--module` are **packaging-stage** options; do not confuse them with an application arg named `--module-path`. When building a modular app, compile modules properly, supply dependencies, and verify the runtime image contains all needed modules.

## 10. Distinguishing packaging tool options from JVM options for running the app

Not every `jpackage` option is passed to the JVM or `main`. Some control **image building**, while others go into **launcher** configuration:

| Option | Stage | Role |
| --- | --- | --- |
| `--type app-image` | Build | Select app image output |
| `--name` | Build | Application/launcher name |
| `--input` | Build | Payload directory |
| `--main-jar` / `--main-class` | Build + launcher metadata | Select non-modular entry point |
| `--module` / `--module-path` | Build + runtime/linking | Select modular entry point and module path |
| `--runtime-image` | Build | Use a pre-built Java runtime image |
| `--jlink-options` | Build | Control how `jlink` builds the runtime |
| `--arguments` | Launcher | Default `String[] args` |
| `--java-options` | Launcher/JVM | Default JVM options |
| `--add-launcher` | Build | Create additional launcher with separate config |
| `--win-console` | Windows launcher | Allow console interaction/visibility |

**Example of a common mix-up:** Wanting a larger heap and writing `--arguments "-Xmx2g"`. Then `main` receives a string `"-Xmx2g"`, **which does not increase JVM heap**. Conversely, wanting application mode `--mode=batch` and writing `--java-options "--mode=batch"`; the JVM may reject it as an invalid option and the launcher fails to start.

## 11. Coordinating build automation and testing

With Maven/Gradle projects, you can automate JAR creation and then run `jpackage` in the build pipeline. However, design tests at **two levels**:

### 11.1. Testing the Java entry point

Run the JAR directly:

```powershell
java -Ddemo.profile=packaged -Xmx128m -jar app-input/LauncherArgsDemo.jar --mode=default limit=5
```

The purpose is to confirm `main` handles `args` and `System.getProperty` properly. Testing at this level **does not verify the jpackage launcher**.

### 11.2. Testing the real packaged launcher

After building the app image, run the executable:

```powershell
.\out\LaunchDemo\LaunchDemo.exe
.\out\LaunchDemo\LaunchDemo.exe --mode=cli limit=9
```

Verify:

1. No runtime args passed → `args` holds the configured default values.
2. Runtime args passed → they replace the default arguments.
3. System properties and JVM options still take effect.
4. If there are secondary launchers, test each launcher individually.
5. Resource files referenced by macros/paths actually exist.
6. The image uses the intended JRE/JDK runtime; another test machine needs no separate Java installation if the image bundles the full runtime.

### 11.3. Testing on the actual target release platform

- **Windows:** `--win-console` for CLI demos; package/file signing may be needed per distribution requirements. For build automation tests, verify the executable and `app/LaunchDemo.cfg`.
- **Linux:** verify executable permissions, system libraries, and path layout; do not use `--win-console`.
- **macOS:** verify the bundle, permissions/signing, and OS policy interactions when distributing; do not assume a macOS app image looks like a Windows folder.

`jpackage` **does not cross-compile installers/images for other platforms**: build on the target OS itself, or configure matching CI runners. The app-image feature lets you test the launcher before creating installers/releasing.

## 12. Common errors

| Error / misconception | Consequence | Fix |
| --- | --- | --- |
| Putting `-Xmx128m` in `--arguments` | `main` receives a string, heap does not change as intended | Use `--java-options` |
| Putting `--mode=default` in `--java-options` | JVM may report an unrecognized option | Put it in `--arguments` |
| Thinking user args are **appended** to default args | `String[] args` differs from expectation | User args replace default args when supplied |
| Thinking typing `-D...` after `LaunchDemo.exe` sets a property | Usually just goes into `args` | Configure JVM options on the launcher at packaging time |
| Testing only `java -jar` | Does not verify the generated launcher config | Run the executable inside the app image |
| Forgetting `--win-console` when needing stdout on Windows | Console output not visible as expected | Use a console launcher for CLI |
| Creating an app image and thinking you have an installer | Confuses image directory with installer package | Choose matching package type and platform tools when needed |
| Re-running `jpackage` with `--dest` pointing at existing output | Tool does not update the image in-place as expected | Use a fresh output or clean build artifacts intentionally |
| Assuming secondary launcher accumulates all JVM options | Can be overridden, like `-Xmx128m` in the example | Declare full JVM options for the secondary launcher |
| Writing an app argument with spaces lacking a quoting layer | One argument split into multiple elements | Quote per shell and launcher parser rules, test `args` |
| Using `$APPDIR` in PowerShell without protecting `$` | Shell expands variable before `jpackage` | Escape/quote properly so launcher expands macro at runtime |
| Putting secrets in `--java-options -D...` | Secret exposed in `cfg` and diagnostic tools | Configure runtime secrets via secure mechanisms |
| Changing classpath via `--java-options` and forgetting image JARs | `ClassNotFoundException`/fails to run | Keep full classpath JARs/module path |
| Following Java 14 `jdk.incubator.jpackage` guides for new JDKs | Relies on changed incubator interface | Use official Java 16+ `jpackage` |
| Assuming `--release 17` determines bundled runtime version | Confuses classfile version with runtime image | Control `jpackage` JDK or `--runtime-image` |
| Not testing on target machine/OS | Packaging differs in paths and launchers | Use OS-specific CI runner and test image |

## 13. Project adoption workflow

1. **Determine app type:** non-modular JAR or modular app, `main` entry point, and dependencies.
2. **Build the application artifact** runnable via `java -jar` or `java -m`; ensure Java build/tests pass.
3. **Select the app to package with jpackage** and runtime to ship; use `--type app-image` to test the launcher early.
4. **List defaults for `main`:** e.g., mode, config path, record limits; put in `--arguments`.
5. **List needed JVM options:** heap, non-sensitive system properties, supported flags; put in `--java-options`.
6. **Decide on secondary launchers:** use `--add-launcher` with separate properties if different entry points or default JVM/args are needed.
7. **Use a reproducible command/CI configuration**, avoiding manual edits to `cfg` files after each build without controlling config sources.
8. **Run the real launcher** both with no args and with args; check output/behavior, not just that the build command exited with 0.
9. **Review `app-name.cfg`** to verify `[ArgOptions]` and `[JavaOptions]` have intended contents.
10. **Check security:** do not embed secrets, do not attach `-D` containing tokens; review resource permissions and data logging.
11. **Verify runtime/platform:** build on target OS, verify dependencies and runtime image on a suitable machine, and proceed to an installer if release needs require it.
12. **Keep regression tests** for primary/secondary launchers so build script edits do not inadvertently break args/JVM startup.

## 14. Self-check questions

**1. Will `--arguments "--mode=default"` be used by the Java runtime as a JVM flag or a `main` parameter?**

It is an **application argument** passed to `main(String[] args)`, not a JVM flag.

**2. When an app-image has `--arguments "--mode=default"`, if a user runs `LaunchDemo.exe --mode=cli`, what does `args` contain?**

Normally only `--mode=cli` is passed. User arguments **override** the entire default arguments list of the launcher rather than appending.

**3. To set `System.getProperty("demo.profile")` to `packaged`, which option do you use?**

Use `--java-options "-Ddemo.profile=packaged"` when building the launcher; the system property is initialized by the JVM before `main` runs.

**4. Does `-Xmx128m` mean the program cannot use more than 128 MiB of RAM across the whole process?**

No. It sets the **max Java heap**; total process memory also includes other memory regions.

**5. Why does `--win-console` appear in the example yet you cannot copy that exact command to build on macOS?**

Because it is a **Windows-only** option, and `jpackage` creates an app image **on the running target OS**, not cross-platform.

**6. Does a secondary launcher with `java-options=-Ddemo.profile=safe` always inherit `-Xmx128m` from the primary launcher?**

You cannot assume that by default. In the tested demo, the secondary launcher was configured separately and `heapOption=false`. If you want the heap limit, declare it explicitly on the secondary launcher and test.

**7. Where can you inspect the `--arguments` and `--java-options` parameters of an image?**

On Windows, locate `app/LaunchDemo.cfg` and check `[ArgOptions]` and `[JavaOptions]` respectively. Then run the executable to verify actual runtime behavior.

**8. What issue can adding `--java-options "-cp ..."` cause?**

It can **override the default classpath** generated by `jpackage` for a non-modular app. Without all needed JARs included, the application may fail to find classes.

**9. Why should you not package a password inside `-Dapp.secret=...`?**

Because the value can appear in launcher configuration and diagnostic/deployment data sources. Use secret management provided by the runtime environment.

## 15. Official references still applicable today

- [Oracle Java 25 — The jpackage Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html): `--type app-image`, `--arguments`, `--java-options`, `--add-launcher`, and platform-specific options.
- [Oracle Java 25 — Support Application Requirements](https://docs.oracle.com/en/java/javase/25/jpackage/support-application-features.html): configuring default arguments, JVM options, quoting, and multiple launchers.
- [Oracle Java 25 — Packaging Overview](https://docs.oracle.com/en/java/javase/25/jpackage/packaging-overview.html): application image and Java runtime image.
- [Oracle Java 25 — Basic Packaging](https://docs.oracle.com/en/java/javase/25/jpackage/basic-packaging.html): JAR/module packaging modes and default behavior.
- [Oracle Java 16 — Significant Changes](https://docs.oracle.com/en/java/javase/16/migrate/significant-changes-jdk-release.html): `jpackage` transitioning from incubating in Java 14/15 to an official feature in Java 16 (JEP 392).
- [Java SE 25 — `java` Tool](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): background on `-D`, `-Xmx`, and how the Java launcher parses options.

**Remember:** With an app-image built by `jpackage`, **`--arguments` configures default parameters for `main(String[] args)`**, while **`--java-options` configures the JVM when the launcher starts**. Users passing new application args can replace default arguments, without turning them into JVM options. Verify both **`.cfg`** and the **actual executable**, especially when secondary launchers, quoting rules, or different platforms are involved.
