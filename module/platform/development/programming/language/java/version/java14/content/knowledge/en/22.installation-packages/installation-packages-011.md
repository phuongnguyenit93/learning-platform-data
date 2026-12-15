# Looking Up jpackage Options for the Exact JDK in Use

## 1. Why Look Up Options for the Exact JDK?

`jpackage` is the JDK tool that packages Java applications into an **application image** with a launcher and bundled Java runtime, or into a **native installation package** such as MSI/EXE, DEB/RPM, or DMG/PKG. Its options must be understood along three dimensions:

- **JDK / `jpackage` version**: JDK 17, 21, 24, 25, 26... can differ in options, defaults, or runtime generation behavior.
- **Build operating system**: Windows, Linux, and macOS each have platform-specific options. You cannot package natively for another OS simply by changing `--type`.
- **Output kind**: `--type app-image` creates and tests a runnable launcher; native installers require OS tools and additional options.

**Practical rule:** before copying a command from a blog post, video, project doc, or online answer, run **`jpackage --help` from the exact JDK doing the build**, check **`jpackage --version`**, and consult the **man page for that exact major version**. There is no single option list valid across every JDK, vendor, and OS.

In the context of the Java 14 learning path, distinguish history from current practice. `jpackage` appeared in incubating form in Java 14–15, but became an **official JDK tool in Java 16 (JEP 392)**. The examples below apply **modern Java 17+ usage**, requiring neither the old incubator module nor preview flags.

## 2. Do Not Equate Different Versions

A build machine can hold multiple JDKs. Keep four pieces of version info separate:

| Concept | Example | Meaning |
| --- | --- | --- |
| Java launcher version | `java -version` | Version of the `java` binary currently invoked |
| `jpackage` tool version | `jpackage --version` | Version of the packaging tool currently invoked |
| Bytecode / API target | `javac --release 17` | Application targets Java 17 compatibility at compile time |
| Bundled runtime in app image | Built via `jlink` or `--runtime-image` | Actual Java runtime executing alongside the launcher |

Example: code compiled with `javac --release 17` yet packaged with JDK 24 `jpackage`. `jpackage --version` prints `24.0.2` while class files target Java 17. This is **not a contradiction**: the build tool and bytecode target are two distinct properties.

If `java -version` prints 17 while `jpackage --version` prints 24, the system may be picking **two executables from two different JDK directories**. Never guess errors from version numbers: locate the **actual paths** and the JDK configured for CI/IDE.

If passing an existing **`--runtime-image`**, the runtime inside the app image is an independent choice to be verified with metadata and runtime tests.

## 3. Identifying the Exact Executable on the Build Machine

### 3.1. Windows PowerShell

~~~powershell
Get-Command java
Get-Command javac
Get-Command jlink
Get-Command jpackage

(Get-Command java).Source
(Get-Command jpackage).Source

where.exe java
where.exe jpackage
~~~

`Get-Command` shows where PowerShell resolves each command from. `where.exe` finds matching paths in `PATH`. Write `where.exe` explicitly because in PowerShell, `where` can alias `Where-Object`.

The Windows environment used to test the examples in this lesson had `java.exe`, `jpackage.exe`, and `jlink.exe` together under **Azul OpenJDK 24.0.2**. That is a **test environment detail**, not a learner default.

When targeting a specific JDK, invoke that JDK's executable via an explicit path:

~~~powershell
$jdkBin = Join-Path $env:JAVA_HOME "bin"

& (Join-Path $jdkBin "java.exe") -version
& (Join-Path $jdkBin "jpackage.exe") --version
& (Join-Path $jdkBin "jpackage.exe") --help
~~~

This assumes `JAVA_HOME` points to the **root directory of the intended JDK**. If unset, inspect IDE, Gradle/Maven, or CI configs; never assume `PATH` always matches `JAVA_HOME`.

### 3.2. Linux / macOS

~~~bash
command -v java
command -v javac
command -v jlink
command -v jpackage

java -version
javac -version
jlink --version
jpackage --version
~~~

`command -v` checks which binary the shell invokes. When multiple JDKs are installed, use an explicit path like `$JAVA_HOME/bin/jpackage` after verifying `JAVA_HOME`. Avoid relying casually on `readlink -f` on macOS, as it may not behave uniformly across all macOS versions.

**Run these checks inside the exact CI job/runner building the package.** A personal workstation JDK can differ from a build agent, container, or service account JDK.

## 4. The Two Most Important Lookup Commands

~~~bash
jpackage --version
jpackage --help
~~~

According to current Java documentation:

- `--version`: prints the product version of `jpackage` and exits.
- `--help` or `-h`: prints **usage, descriptions, and valid options for the current platform**, then exits.
- `--help` **does not create an app image**, needs no input JAR, and requires no app install privileges.

Test environment output on Azul OpenJDK 24.0.2:

~~~text
24.0.2
~~~

This is the output of **`jpackage --version`**, not a fixed output across all JDKs. JDK 17, 21, 25, and 26 print their corresponding versions.

### Quick Option Filtering in PowerShell

~~~powershell
jpackage --help | Select-String -Pattern "--type|--main-jar|--module"
jpackage --help | Select-String -Pattern "--runtime-image|--jlink-options"
jpackage --help | Select-String -Pattern "--win-console|--win-dir-chooser"
~~~

`Select-String` only filters displayed lines. It does not produce the full option description and **does not prove an option works for every package type**. After spotting a name, read its section heading and full description in `--help`.

### Quick Filtering in Bash

~~~bash
jpackage --help | grep -E -- '--type|--main-jar|--module'
jpackage --help | grep -E -- '--runtime-image|--jlink-options'
jpackage --help | grep -E -- '--linux|--mac|--win'
~~~

`grep` is a shell utility for text search, not a `jpackage` option. On Linux, `--win-*` options will not appear, which is normal.

### Do Not Confuse Help Output from Other Tools

~~~bash
java --help
jlink --help
jdeps --help
~~~

Those three commands describe **three different tools**. `java --help` does not explain `jpackage`'s `--main-jar`; `jlink --help` explains **runtime creation** options and does not replace `jpackage --help`. When passing `--jlink-options`, read **both** help outputs.

## 5. Online Documentation Must Match the Major Version

Official documentation URLs for commonly used JDK versions:

| Running `jpackage` | Matching Oracle documentation |
| --- | --- |
| JDK 17 | https://docs.oracle.com/en/java/javase/17/docs/specs/man/jpackage.html |
| JDK 21 | https://docs.oracle.com/en/java/javase/21/docs/specs/man/jpackage.html |
| JDK 24 | https://docs.oracle.com/en/java/javase/24/docs/specs/man/jpackage.html |
| JDK 25 | https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html |
| JDK 26 | https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html |

If building with `jpackage 24.0.2`, **consult Java 24 documentation**. Never cite an option documented only in Java 26 as proof that Java 24 supports it.

Versioned documentation clarifies:

1. Which options exist and which changed between releases.
2. Required **values** for options, e.g., `--name NAME`, `--type TYPE`, `--dest PATH`.
3. Which options can be repeated or accept list syntax.
4. Handling of **paths**, module-paths, and runtime images.
5. Options exclusive to **Windows, Linux, or macOS**.
6. Options for **launchers, runtime images, application images, or installers**.
7. **Default** values, compatibility rules, and mutually exclusive options.
8. Native prerequisites: which external tools are needed for MSI, DEB, RPM, DMG, PKG.

**Priority order:** `--help` of the actual binary -> man page of the same major version -> Packaging Tool User's Guide for that version -> release notes if changes are suspected. For non-Oracle JDK vendors, also check vendor notes for differences.

Guides still referencing `jdk.incubator.jpackage` / Java 14's incubating module belong to **historical context**, not modern Java 17+ configuration.

## 6. Grouping `jpackage` Options by Goal

Reading `--help` by structure is far more effective than memorizing every flag name:

| Group | Common options | Purpose |
| --- | --- | --- |
| Info and diagnostics | `--help`, `--version`, `--verbose` | Discovery / diagnostics |
| Output and metadata | `--type`, `--name`, `--dest`, `--app-version`, `--vendor`, `--icon` | Format, naming, location, metadata |
| Non-modular apps | `--input`, `--main-jar`, `--main-class` | Packaging classpath-based JARs |
| Modular apps | `--module-path`, `--module` | Packaging modules and main class |
| Auto-generated runtime | `--add-modules`, `--jlink-options` | Controlling modules and `jlink` |
| Existing runtime | `--runtime-image` | Embedding a pre-built Java runtime image |
| Launcher | `--java-options`, `--arguments`, `--add-launcher` | JVM options, program args, extra launchers |
| Existing image / installer | `--app-image` and platform-specific flags | Building an installer from an app image |
| Resources / debugging | `--resource-dir`, `--temp` | Customizing resources or keeping temp files |
| OS-specific | `--win-*`, `--linux-*`, `--mac-*` | Launcher behavior, native installer packages |

Names in the table reflect groups **typically supported on modern JDKs**; the definitive set is confirmed by **`jpackage --help` of that specific JDK**.

### Values Are Not Option Names

Example:

~~~bash
jpackage --type app-image --name MyApp --dest dist
~~~

- `--type` is the option; `app-image` is the **value** (application image).
- `--name` is the option; `MyApp` is the **value** (app name).
- `--dest` is the option; `dist` is the **value** (destination folder).

Never write `--app-image` in place of `--type app-image`. Those two expressions have **different meanings**: `--type app-image` requests creating an image, whereas `--app-image` takes a **path to a previously created application image**.

## 7. Option Sets and Package Types Depend on the OS

| Building on OS | Valid output types | Example platform options |
| --- | --- | --- |
| Windows | `app-image`, `exe`, `msi` | `--win-console`, `--win-dir-chooser`, other `--win-*` options |
| Linux | `app-image`, `deb`, `rpm` | `--linux-*` options for installer/menu/shortcut |
| macOS | `app-image`, `dmg`, `pkg` | `--mac-*` options for metadata/signing |

`--type app-image` builds a runnable folder/bundle, **not yet an installer**. `.exe/.msi`, `.deb/.rpm`, or `.dmg/.pkg` packages require formats matching the **host OS**.

`jpackage` docs list all `--type` values on one page, yet **you cannot build a Linux package from Windows just by passing `--type deb`**. `jpackage` does not support native cross-platform packaging; use a runner for each OS.

### Launcher-Only vs. Installer-Only

Windows provides a clear example:

- `--win-console`: builds a launcher with a console to display stdout/stderr, suited for CLI tools and **app-image smoke tests**.
- `--win-dir-chooser`: installer option adding an **install directory chooser** when creating a Windows package; not something to add to every `--type app-image` command.

Look under **"Platform dependent option for creating the application launcher"** and **"Platform dependent options for creating the application package"** in `--help` to tell which category a flag belongs to.

### Native Prerequisites

A valid option can still **fail the build** if OS tools are missing: Windows installer builders, Linux DEB/RPM tools, or macOS signing tools. Required tools and versions vary across JDKs and OSes. Therefore:

1. Check **Packaging Prerequisites** for the exact JDK.
2. Verify native tools on the build runner.
3. Build **`--type app-image`** first to confirm the launcher itself works.
4. Only then build the installer and test install/uninstall on a test machine.

Do not hardcode one WiX, RPM tool, or Xcode version for **every** JDK without reading the documentation for the version in use.

## 8. Runnable Java 17+ Demo on Windows

This example was verified with **Azul OpenJDK 24.0.2 on Windows**. We will create a JAR, use `jpackage --help` to confirm `--win-console`, build an app image, and run the launcher.

### 8.1. Complete Java Code

Create **`PackageCheck.java`**:

~~~java
public class PackageCheck {
    public static void main(String[] args) {
        System.out.println("PACKAGE_OK");
        System.out.println("arg-count=" + args.length);
    }
}
~~~

The program prints only two deterministic lines—no timestamps, Java vendor, or paths—making output easy to compare.

### 8.2. Verify Options Really Exist

In PowerShell:

~~~powershell
(Get-Command jpackage).Source
jpackage --version
jpackage --help | Select-String -Pattern "--type|--main-jar|--main-class|--win-console"
~~~

**Do not** proceed if `jpackage` is missing or resolves to the wrong JDK. Fix path/toolchain resolution first.

### 8.3. Compile and Build the JAR

In a fresh practice folder containing `PackageCheck.java`:

~~~powershell
mkdir input
mkdir classes
mkdir dist

javac --release 17 -encoding UTF-8 -d classes PackageCheck.java

jar --create --file input/demo.jar -C classes .
~~~

- `javac --release 17` validates code and emits Java 17 class files.
- `jar --create ...` creates `input/demo.jar` from `classes`.
- Adding `Main-Class` to the manifest is unnecessary here because the example passes `--main-class PackageCheck`.
- When re-running the lab, pick a clean output folder or different app name; never silently overwrite old packages without checking.

### 8.4. Create the Application Image

~~~powershell
jpackage --type app-image --name PackageCheck --input input --main-jar demo.jar --main-class PackageCheck --dest dist --win-console
~~~

Components:

| Option | Value | Meaning |
| --- | --- | --- |
| `--type` | `app-image` | Create an image, not an installer |
| `--name` | `PackageCheck` | App and launcher name |
| `--input` | `input` | Folder containing JARs |
| `--main-jar` | `demo.jar` | JAR name inside input |
| `--main-class` | `PackageCheck` | Main class |
| `--dest` | `dist` | Output directory |
| `--win-console` | No value | Windows console launcher |

Without `--runtime-image`, `jpackage` automatically runs `jlink` to create a runtime per the packaging JDK's rules.

### 8.5. Run the App Image and Inspect Stdout

~~~powershell
.\dist\PackageCheck\PackageCheck.exe
~~~

**Verified output:**

~~~text
PACKAGE_OK
arg-count=0
~~~

Verify runtime metadata exists:

~~~powershell
Test-Path .\dist\PackageCheck\runtime\release
~~~

In the test environment:

~~~text
True
~~~

`True` shows `runtime/release` exists. **It does not replace** launcher smoke tests, module/resource/native-dependency tests, or testing on a clean machine.

### 8.6. Same Example on Linux / macOS

Drop the Windows flag:

~~~bash
jpackage --type app-image --name PackageCheck \
  --input input --main-jar demo.jar \
  --main-class PackageCheck --dest dist
~~~

Typical launcher paths:

~~~bash
# Linux
./dist/PackageCheck/bin/PackageCheck

# macOS
./dist/PackageCheck.app/Contents/MacOS/PackageCheck
~~~

These are **platform layout templates**, not tested outputs on Linux/macOS in this lesson. Exact layout can vary by JDK/vendor; inspect the output folder. `--win-console` does not apply on these two OSes.

## 9. Do Not Confuse `--type app-image`, `--app-image`, and `--runtime-image`

Three similar-looking options:

| Option | Input accepted | When to use |
| --- | --- | --- |
| `--type app-image` | `app-image` value for `--type` | Building a new application image |
| `--app-image existing-image` | Existing app image directory | Building an installer from that app image |
| `--runtime-image custom-runtime` | Pre-linked Java runtime directory | Building a new app image with a custom runtime |

`--runtime-image` **does not accept a `.jar` file** or `java.exe`; it must be a valid runtime image folder. When a custom runtime is supplied, `jpackage` **does not link missing modules into it**. You must prepare modules with `jlink` or a suitable runtime source.

`--app-image` and `--runtime-image` are mutually exclusive per `jpackage` documentation. To use a custom runtime, supply it **when building the app image**, then pass that image to the installer step if needed.

### Runtime Auto-Generated by `jpackage`

~~~bash
jpackage --type app-image --name MyApp \
  --input input --main-jar myapp.jar \
  --main-class com.example.Main
~~~

Omitting `--runtime-image` lets `jpackage` generate a runtime via `jlink`.

### Pre-Built Custom Runtime

~~~bash
jlink --add-modules java.base,java.logging --output custom-runtime

jpackage --type app-image --name MyApp \
  --input input --main-jar myapp.jar \
  --main-class com.example.Main \
  --runtime-image custom-runtime
~~~

This is an **illustrative command fragment**, not a complete build for every app. Never include only `java.logging` out of habit; determine the modules your application actually requires. `jdeps --print-module-deps` is a useful starting point, though reflection, JNI, `ServiceLoader`, provider modules, and resources must still be tested at runtime.

## 10. A Cross-Version Difference: Service Bindings Since JDK 25

Here is a concrete example showing why **the exact same command may not produce the exact same runtime across JDK upgrades**.

Per Oracle Packaging Overview:

- **Before JDK 25**, runtimes auto-generated by `jpackage` could include **service bindings** by default.
- **From JDK 25 onward**, `jpackage`-generated runtimes **do not automatically add service bindings** by default.
- If an app depends on dynamically discovered service provider modules, inspect the module list and consider passing **`--bind-services`** to `jlink` via `--jlink-options`.

Illustrative example (on JDKs supporting the option):

~~~bash
jpackage --type app-image --name MyApp \
  --input input --main-jar myapp.jar \
  --main-class com.example.Main \
  --jlink-options "--strip-native-commands --strip-debug --no-man-pages --no-header-files --bind-services"
~~~

When specifying `--jlink-options` yourself, list all `jlink` options you want applied; **do not assume default options are still appended automatically**. Common defaults when `--jlink-options` is omitted include `--strip-native-commands`, `--strip-debug`, `--no-man-pages`, and `--no-header-files`.

**Do not enable `--bind-services` blindly:** it can pull in extra provider modules and bloat the runtime. Enable intentionally and test features that rely on service providers. For apps using `--runtime-image`, required services/modules must already be inside that image because `jpackage` copies it as-is.

Thus, beyond checking **option names**, you must also verify the **defaults of the exact JDK version**.

## 11. Modular vs. Non-Modular: Choosing the Right Branch of Options

### 11.1. Classpath JAR Application

~~~bash
jpackage --type app-image --name Demo \
  --input input --main-jar demo.jar \
  --main-class com.example.Main
~~~

- `--input` holds JARs/resources to package.
- `--main-jar` points to the JAR relative to input.
- `--main-class` specifies the Java main class.

### 11.2. Modular Application

~~~bash
jpackage --type app-image --name Demo \
  --module-path mods \
  --module com.example.demo/com.example.demo.Main
~~~

The second command is valid only when you have built a **modular JAR/module** with a module descriptor and matching main class. Never take a non-modular JAR and simply swap `--main-jar` for `--module`.

### 11.3. Launcher Options

- `--java-options`: configures JVM flags when launched via the native launcher.
- `--arguments`: configures default program arguments per launcher rules.
- `--add-launcher`: creates an extra launcher configured via its own properties file.

Never embed tokens, passwords, or arguments containing personal data in launcher configs or command lines just for debugging. They can end up in artifacts, logs, or process inspection tools. Supply secrets securely at runtime instead.

## 12. Classifying Errors by Tool Before Fixing

| Symptom | Likely cause | Appropriate action |
| --- | --- | --- |
| `jpackage` command not found | PATH/JDK lacks full binary | Verify full JDK and path; don't add random flags |
| `jpackage --version` differs from expected | Picking tool from another JDK | Compare `Get-Command`/`command -v` with configured JDK |
| "Unrecognized option" | Flag absent on this JDK/OS, typo, or copied from newer JDK | Read `--help` and man page for the same version |
| "Invalid package type" | `--type` invalid for host OS | Use `app-image` or an OS-appropriate installer |
| `--win-console` rejected | Running on Linux/macOS or incompatible version | Remove Windows flag; read platform-dependent help |
| `--win-dir-chooser` has no effect | Building app image rather than installer | Pick right package type and review installer options |
| "Main class not found" | Wrong `--main-jar`, `--main-class`, or input file | Check `jar --list --file input/demo.jar` |
| App image builds but launcher fails | Missing module/runtime/API/native libraries | Inspect runtime modules and run smoke tests |
| Installer fails while app image runs | Missing native packaging prerequisites | Check Windows/Linux/macOS toolchain per version |
| `UnsupportedClassVersionError` | Bytecode newer than bundled runtime | Pick newer runtime or compile with appropriate `--release` |
| Missing service provider after JDK upgrade | Service bindings or module graph changed | Check `--bind-services` and required providers |
| Multiline command fails in PowerShell | Copied Bash `\` line continuations | Write on one line or use proper PowerShell line continuations |
| `--verbose` prints paths/configs | Log holds environment metadata | Protect read access and retention of build logs |
| App image output collides with old name | Output folder not clean | Use fresh dest or safely clean old artifacts |

If an option is unrecognized, **never substitute a similar-sounding flag** just to make the command run. Verify exact documentation and syntax first.

### Inspecting JARs and Modules

~~~bash
jar --list --file input/demo.jar
jdeps --print-module-deps input/demo.jar
~~~

The first lists files inside the JAR to check class names. The second performs static dependency analysis, **not guaranteeing detection of reflection, dynamic loading, native libraries, or service providers**. JDK tools package the app; they do not replace integration testing.

## 13. Recording Versions and Options in CI/CD

A CI/CD job should log:

| Information | Why is it needed? |
| --- | --- |
| JDK vendor, version, patch/build | Tooling reproducibility |
| Paths to `java`, `jpackage`, and `jlink` | Avoid mixing JDKs via `PATH` |
| OS and architecture | Native packaging is platform-dependent |
| `jpackage --version` | Exact identity of invoked tool |
| Full command and options | Reproducing failures |
| Package type and launcher artifacts | Distinguishing image vs. installer |
| Runtime modules/version in image | Catching missing modules/providers |
| Native packaging prerequisite versions | Explaining toolchain failures |
| Launcher smoke/integration test results | Proving the build actually runs |

### PowerShell: Logging Minimum Diagnostics

~~~powershell
Write-Output "JDK tool paths:"
(Get-Command java).Source
(Get-Command jpackage).Source

java -version
javac -version
jlink --version
jpackage --version

jpackage --help | Select-String -Pattern "--type|--runtime-image|--win-console"
~~~

These are **diagnostic commands that create no package**. `java -version` can write to stderr; how CI renders stderr depends on the shell.

### Bash: Same Idea

~~~bash
command -v java
command -v jpackage
java -version
javac -version
jlink --version
jpackage --version
jpackage --help | grep -E -- '--type|--runtime-image|--module'
~~~

When a build fails, capture tool versions **inside the failing job itself**, rather than pointing to manual runs on a different machine as evidence.

**Security note:** `--verbose` and full logs can expose paths, environment details, or command-line arguments. Never pass secrets in options; restrict access to logs, artifacts, and temp directories. `--temp` retains temporary files after build and needs retention cleanup.

## 14. Option-Selection Workflow Before Release

1. **Define output:** do you need an app image for testing or a native installer for distribution?
2. **Identify build host:** OS, architecture, native prerequisites, and JDK vendor/version.
3. **Inspect locally:** run `jpackage --version` and `--help`.
4. **Match online docs:** open the man page for the **exact JDK major version**.
5. **Validate inputs:** JAR/module, main class, dependencies, icons/resources.
6. **Decide runtime strategy:** let `jpackage` link automatically or pass `--runtime-image`?
7. **Control `jlink` options:** read `jlink --help`, confirm module graph and service bindings if any.
8. **Build app image first:** `--type app-image` tests the launcher independently of native installers.
9. **Run the launcher on a clean environment** matching OS/architecture to confirm real features.
10. **Build the installer afterward:** choose the native type and version-appropriate platform options.
11. **Test install/uninstall**, permissions, shortcuts/menus, and signing requirements.
12. **Record build metadata**, runtime version, and reproducible test results.

Aim to build a package that runs cleanly, is secure, updates properly, and includes exact modules—not to cram in as many flags as possible.

## 15. Exercises with Suggested Answers

### Exercise 1 — Which Command to Check?

Four commands:

~~~bash
java -version
jpackage --version
jpackage --help
jlink --help
~~~

**Answer:** `java -version` shows the Java launcher; `jpackage --version` shows the `jpackage` tool; `jpackage --help` lists options for that exact version/platform; `jlink --help` shows runtime-building options when using `--jlink-options`.

### Exercise 2 — Two JDKs in `PATH`

`java -version` prints 17 while `jpackage --version` prints 24.0.2. Can packaging continue?

**Answer:** confirm the toolchain explicitly first. Check exact paths for each executable and intended Java/runtime targets. Building may be valid if intentionally using JDK 24 to package Java 17 bytecode, but never allow this mismatch by accident.

### Exercise 3 — Copying a Windows Option to Linux

A command with `--win-console` works on Windows, yet fails on Ubuntu.

**Answer:** that option is for Windows launchers; remove it on Linux, check `jpackage --help` on the Linux runner, and verify the Linux launcher path.

### Exercise 4 — Why Is There No MSI?

`jpackage --type app-image ...` outputs a `dist/MyApp` folder. Users expected a `.msi` file.

**Answer:** `app-image` is not an installer. To build an MSI on Windows, select `--type msi`, satisfy prerequisites, and test the installer.

### Exercise 5 — Passing a JAR to `--runtime-image`

A command uses `--runtime-image input/demo.jar`.

**Answer:** invalid because that is a JAR path, whereas `--runtime-image` expects a **built runtime image directory**. JARs belong with `--input`/`--main-jar`.

### Exercise 6 — Upgrading from JDK 21 to JDK 26

The newly packaged runtime lacks a service provider discovered via `ServiceLoader`.

**Answer:** check service binding differences introduced in JDK 25, inspect the module list, consider `--bind-services` or explicit provider modules per the matching `jlink` documentation, then re-test the image.

### Exercise 7 — Confirming Real Execution Output

Run `PackageCheck` from Section 8. Why is stdout:

~~~text
PACKAGE_OK
arg-count=0
~~~

**Answer:** the Java code prints two fixed lines and the launcher passes no program arguments, so args length is `0`. `jpackage --version` is build-tool metadata, not application output.

### Exercise 8 — Reading the Wrong Docs Version

The build host runs `jpackage 17.0.x`, yet a `Java 26` man page example shows an extra option.

**Answer:** do not assume the option exists in 17. Run `jpackage --help` on 17, read the JDK 17 docs, and use only supported options. If the feature requires a newer JDK, upgrade the toolchain through proper testing and release steps.

## 16. Current Official Documentation

- [Oracle JDK 26 — The jpackage Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html): option list, help/version, runtimes, app images, launchers, and platform-dependent options.
- [Oracle JDK 25 — The jpackage Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html): reference for version 25.
- [Oracle JDK 24 — The jpackage Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jpackage.html): reference matching JDK 24 used in the test runs.
- [Oracle JDK 21 — The jpackage Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jpackage.html): reference for JDK 21.
- [Oracle JDK 17 — The jpackage Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jpackage.html): version suited for Java 17+.
- [Oracle JDK 25 — Packaging Overview](https://docs.oracle.com/en/java/javase/25/jpackage/packaging-overview.html): native prerequisites, building app images, and service bindings since JDK 25.
- [Oracle JDK 26 — The jlink Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jlink.html): options available when creating runtimes.
- [Oracle JDK 26 — The jdeps Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeps.html): module dependency analysis.
- [OpenJDK JEP 392 — Packaging Tool](https://openjdk.org/jeps/392): `jpackage` official JDK tool since Java 16.