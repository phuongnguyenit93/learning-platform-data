# Runtime Generated via jlink or Pre-Built When Packaging an App Image with jpackage

## 1. Lesson goal

A Java application is typically launched via `java -cp ...` or `java --module-path ... -m ...`, requiring the target machine to have a compatible Java runtime installed. With **`jpackage`**, we can create an **application image (app image)** containing the application, an OS-specific launcher, and a **dedicated Java runtime bundled alongside the application**. Users run the application's launcher without having to install a global JDK/JRE.

Key question: **Where does the Java runtime inside the app image come from?** There are two main approaches, both still supported on current JDKs:

1. **Let `jpackage` create the runtime:** omit `--runtime-image`. The tool automatically invokes **`jlink`** to generate a runtime image matching the specified modules/configuration.
2. **Use a pre-built runtime image:** run `jlink` beforehand yourself, or obtain a **valid pre-built runtime image**, and pass that directory with `--runtime-image`. `jpackage` copies that runtime into the app image and does not re-link to add missing modules.

Abbreviated examples:

~~~bash
# Approach A: jpackage runs jlink automatically.
jpackage --type app-image --name MyApp \
    --input input --main-jar app.jar --main-class AppMain

# Approach B: runtime created beforehand with jlink.
jlink --add-modules java.base,java.logging \
    --output custom-runtime
jpackage --type app-image --name MyApp \
    --input input --main-jar app.jar --main-class AppMain \
    --runtime-image custom-runtime
~~~

These are **illustrative snippets on a shell supporting `\` line continuation**; the directories/JARs/classes must exist, and complete Windows PowerShell commands are in section 6.

**Version note:** `jpackage` appeared as an *incubating tool* in **Java 14**, yet became an official JDK tool in **Java 16** (JEP 392). For new development, use the current syntax and documentation of **Java 17+**, not the `jdk.incubator.jpackage` incubator module or Java 14-era workflows.

## 2. Distinguishing JDK, runtime image, and app image

Three concepts often loosely conflated as "the Java installation":

| Component | Nature | Contents | Role |
| --- | --- | --- | --- |
| **Build JDK** | Java development toolkit | `javac`, `jar`, `jdeps`, `jlink`, `jpackage`, JDK modules, etc. | Compile, analyze dependencies, and build distributions |
| **Runtime image** | A Java runtime linked from selected modules | `java.base` and chosen modules/dependencies, runtime libraries, metadata | Run applications; can be smaller than a full JDK |
| **Application image** | Packaged application bundle | Dedicated launcher + app JARs/resources + runtime image | Application distribution runnable directly on the built platform |

Overview workflow:

~~~text
AppMain.java
     |
 javac + jar
     v
 input/app.jar
     |
     |  jpackage --type app-image
     |             |
     |       +-----+------------------------+
     |       |                              |
     |  No --runtime-image             With --runtime-image
     |       |                              |
     |  jpackage calls jlink           Pre-built runtime image
     |       |                              |
     +-------+------------------------------+
             |
        Application image
        +---------------------+
        | app launcher        |
        | app JAR/resources   |
        | Java runtime        |
        +---------------------+
~~~

**`jlink` does not automatically create an application's native launcher the way `jpackage` does.** `jlink` creates a module-based Java runtime image; `jpackage` combines that runtime with the application and launcher. These are two related but distinct tasks.

**`--type app-image` does not mean an installer.** It creates a runnable directory/bundle. Installer formats like `exe/msi` (Windows), `deb/rpm` (Linux), or `dmg/pkg` (macOS) are different `--type` values, depending on the platform and additional system tools.

## 3. Approach A — Letting jpackage generate the runtime with jlink

When **`--runtime-image` is omitted**, `jpackage` invokes `jlink` automatically. Example for a **non-modular** application running on the classpath:

~~~bash
jpackage --type app-image \
    --name AutoDemo \
    --input input \
    --main-jar app.jar \
    --main-class AppMain \
    --dest dist
~~~

The result is an app image named `AutoDemo` inside `dist`, containing an automatically generated runtime. Options:

- `--type app-image`: create only an app image, not an installer.
- `--name AutoDemo`: application/launcher name.
- `--input input`: directory containing the JAR and resources to package.
- `--main-jar app.jar`: JAR filename **relative to `--input`**, not an arbitrary path anywhere.
- `--main-class AppMain`: main class for the launcher to invoke; needed when the JAR manifest does not declare a main class or when specifying explicitly.
- `--dest dist`: destination directory for the app image.

For non-modular apps using `--main-jar`, modern JDKs select the **default JDK module set for classpath/unnamed-module applications**, **not just `java.base` alone**. This usually lets apps run easily, though the runtime may not be minimal.

For **modular apps** (with `module-info.java` packaged as modular JARs), `jpackage --module-path ... --module name/main-class` can rely on the **main module and transitive module dependencies** to build the runtime. Dependencies declared via `requires` are resolved through the module graph.

### Customizing the auto-generated runtime

Options directly related to `jlink`:

~~~bash
jpackage --type app-image \
    --name AutoDemo \
    --input input --main-jar app.jar --main-class AppMain \
    --add-modules java.logging \
    --jlink-options "--strip-debug --no-man-pages --no-header-files" \
    --dest dist
~~~

This is an example **specifying jlink options**, not a required command for the example in section 6. With a jpackage-generated runtime:

- `--add-modules` adds root modules passed to `jlink`. The modules and their dependencies must be present on the visible module path.
- `--module-path` specifies where to find application/extra modules when packaging a modular app.
- `--jlink-options` passes runtime-linking options to `jlink`.
- **By default if `--jlink-options` is not specified**, jpackage uses `--strip-native-commands --strip-debug --no-man-pages --no-header-files`. When **providing `--jlink-options` yourself**, do not assume all default options are automatically appended; pass every option you want to retain.

**Do not set `--runtime-image` if your goal is to let `jpackage` select/link modules automatically.** That option switches to Approach B.

## 4. Approach B — Building the runtime with jlink first and supplying it to jpackage

This approach lets you explicitly control **which modules exist in the Java runtime**, as well as optimization options.

Example for an application needing `java.base` and `java.logging`:

~~~bash
jlink --add-modules java.base,java.logging \
    --output custom-runtime \
    --strip-debug \
    --no-header-files \
    --no-man-pages
~~~

`jlink` finds JDK modules on the module path (typically `$JAVA_HOME/jmods` of the JDK running the tool), links the root modules with **all transitive dependencies**, and creates the `custom-runtime` directory.

Then:

~~~bash
jpackage --type app-image \
    --name CustomDemo \
    --input input \
    --main-jar app.jar \
    --main-class AppMain \
    --runtime-image custom-runtime \
    --dest dist
~~~

**`--runtime-image` accepts a **valid Java runtime image directory path**, not a `java.exe` path, not a `.jar`, and not a `.jfr`.** The path can be absolute or relative to the current directory.

When choosing Approach B:

1. The runtime must be created before invoking `jpackage`.
2. `jpackage` copies the runtime image contents into the new app image.
3. The packaging tool **does not automatically link extra modules** into the runtime passed via `--runtime-image`; full dependency responsibility belongs to whoever built the runtime.
4. Test the launcher on the target system: having a valid runtime directory does **not** guarantee the application has every needed module or dynamic dependency.

Reasons to choose Approach B:

- Wanting a **minimal runtime** after analyzing module dependencies and testing.
- Wanting **reproducible builds**: pinning the JDK version, modules, and `jlink` options.
- Needing a **custom module set** (such as modules from custom libraries, JavaFX, locales, or crypto providers).
- Building one runtime meeting specific **platform/configuration policies**, then bundling it with multiple apps.
- Requiring a runtime version different from the JDK running `jpackage`, within verifiable compatibility limits.

**Reusing a runtime** does not mean end users share **a single common Java directory**. When `jpackage` copies the runtime into each app image, each app can still carry its own **dedicated copy**.

## 5. Comparison table for the two approaches

| Criterion | jpackage runs jlink automatically | Pre-built runtime via --runtime-image |
| --- | --- | --- |
| Runtime creation effort | Performed automatically by jpackage | Builder runs jlink or supplies a valid image |
| Ease of setup | Fewer steps, good starting point | More steps, deliberate control |
| Module selection | Main module/default module set + `--add-modules` and jlink settings | Modules locked when the runtime was built beforehand |
| Size optimization | Customizable with jlink options, though defaults are not always smallest | Easy to optimize precisely for measured needs |
| Using another JDK to build runtime | Depends on the build process's jpackage/JDK | Can supply a runtime from another compatible JDK |
| Service provider control | Current JDK's jpackage/jlink rules | `jlink --bind-services` or explicitly chosen modules |
| Risk of missing modules | Possible, especially for dynamic dependencies | Possible if too few modules are chosen manually |
| Best suited for | Typical apps, short build pipelines | Exact module requirements, specialized environments, separate runtime management |

**Neither option is right for every project.** If a jpackage-generated runtime and launcher work completely on the target machine, there is no need to switch to a custom runtime just because you can. If dependencies go undetected, add the modules or supply an explicit runtime rather than shipping an untested image.

## 6. Complete example, Java 17+ — building two app images and comparing them

The following example uses a **non-modular** application with one main class, intentionally using `java.util.logging.Logger` to demonstrate that both approaches include the `java.logging` module.

All build steps were **tested on OpenJDK 24/Windows**. To view stdout when running the Windows launcher, the example uses the Windows-only **`--win-console`** option.

### 6.1. Source file AppMain.java

Save the following as **`AppMain.java`** (UTF-8):

~~~java
import java.util.logging.Logger;

public class AppMain {
    public static void main(String[] args) {
        Logger.getLogger(AppMain.class.getName()).fine("runtime OK");

        System.out.println("app-image OK");
        System.out.println(
            "java.logging present=" +
                ModuleLayer.boot()
                    .findModule("java.logging")
                    .isPresent()
        );
    }
}
~~~

Explanation:

- `Logger` resides in `java.logging`.
- `ModuleLayer.boot().findModule("java.logging").isPresent()` verifies that the module is resolved in the boot layer at runtime, rather than relying only on directory names or intended config.
- `fine(...)` may not print to the console under default logging configuration; the two `System.out.println` lines are the output to verify.
- No external libraries or application environment variables are required.

### 6.2. Compile and package the JAR

From the directory containing `AppMain.java`, open **Windows PowerShell**:

~~~powershell
mkdir input
mkdir classes
mkdir dist

javac -encoding UTF-8 -d classes AppMain.java

jar --create --file input/app.jar -C classes .
~~~

These commands assume a clean working directory where `input`, `classes`, and `dist` do not yet exist. If the directories already exist, reuse the right paths while keeping old build artifacts out of fresh directories.

`jar --create` builds a non-modular `app.jar` containing `AppMain.class`. Because this JAR does not need a `Main-Class` manifest entry, we pass `--main-class AppMain` when packaging.

You can analyze static module dependencies:

~~~powershell
jdeps --print-module-deps input/app.jar
~~~

For this example, the expected output is:

~~~text
java.base,java.logging
~~~

`jdeps` is a tool that **suggests dependencies from bytecode**; it does not reliably detect all uses of reflection, dynamic class loading, JNI, or providers loaded via `ServiceLoader`. Do not rely solely on `jdeps` to decide the final image when an application uses those mechanisms.

### 6.3. Approach A: jpackage creates the runtime automatically

~~~powershell
jpackage --type app-image --name AutoDemo --input input --main-jar app.jar --main-class AppMain --dest dist --win-console
~~~

Because `--runtime-image` is **omitted**, the tool invokes `jlink` per jpackage rules. Result on Windows:

~~~text
dist/
  AutoDemo/
    AutoDemo.exe
    app/
      app.jar
      AutoDemo.cfg
    runtime/
      ...
~~~

This is a **general diagram**, not a complete list of every file or subpath on every platform. On Windows, the launcher typically sits at the root of the app image. On Linux and macOS, the layout follows platform conventions.

Run in PowerShell:

~~~powershell
.\dist\AutoDemo\AutoDemo.exe
~~~

Output:

~~~text
app-image OK
java.logging present=true
~~~

### 6.4. Approach B: run jlink first, then pass the image to jpackage

Create a minimal runtime for the sample:

~~~powershell
jlink --add-modules java.base,java.logging --output custom-runtime --strip-debug --no-header-files --no-man-pages
~~~

Here `--strip-native-commands` is **not** used, so the custom runtime can still retain the `bin/java` utility to inspect the module list, unlike the runtime automatically generated by jpackage under its defaults.

You can verify:

~~~powershell
.\custom-runtime\bin\java.exe --list-modules
~~~

The module list includes `java.base` and `java.logging`, with module versions matching the JDK used. **Do not** hard-code module version numbers in tests, because they differ across JDK 17, 21, 24, 25, 26...

Package using the created runtime:

~~~powershell
jpackage --type app-image --name CustomDemo --input input --main-jar app.jar --main-class AppMain --runtime-image custom-runtime --dest dist --win-console
~~~

Run:

~~~powershell
.\dist\CustomDemo\CustomDemo.exe
~~~

Tested output:

~~~text
app-image OK
java.logging present=true
~~~

**Both app images run the exact same program**, differing in the runtime source used for packaging. In the test on **OpenJDK 24/Windows**, both launchers produced these exact two lines.

### 6.5. Verifying the presence of the runtime inside the app image

Do not just look at directory names and assume packaging succeeded. On Windows for the example:

~~~powershell
Test-Path .\dist\AutoDemo\runtime\release
Test-Path .\dist\CustomDemo\runtime\release
~~~

Test output:

~~~text
True
True
~~~

The `runtime/release` file holds runtime metadata of the Java image, which may contain fields like `JAVA_VERSION`, `MODULES`, `OS_NAME`, and `OS_ARCH`. On Windows, you can inspect it with `Get-Content .\dist\CustomDemo\runtime\release`. Do not assume **`runtime/bin/java.exe`** is always present in an auto-generated app image: jpackage's default `--strip-native-commands` may remove that utility.

More important than metadata files is **running the launcher** on a clean machine/VM of the same OS and architecture, with no globally installed Java runtime, and exercising actual application workflows.

### 6.6. Adapting the idea to Linux/macOS

On Linux/macOS, omit **`--win-console`** because it is a Windows-specific option. `javac`, `jar`, `jlink`, and `jpackage --type app-image` remain JDK tools, while the launcher sits at a different path:

| Platform | Example launcher inside app image |
| --- | --- |
| Windows | `dist/AutoDemo/AutoDemo.exe` |
| Linux | `dist/AutoDemo/bin/AutoDemo` |
| macOS | `dist/AutoDemo.app/Contents/MacOS/AutoDemo` |

These paths are **typical layout patterns** for an app image on each OS; check the actual output of your JDK/vendor. On macOS, code signing/notarization rules also apply for external distribution.

**No cross-platform packaging with jpackage:** you must build the distribution on a supported target platform (Windows builds for Windows, Linux builds for Linux, macOS builds for macOS). Any supplied runtime image must also match the app image's **OS, CPU architecture, and native libraries**. A runtime built on Windows cannot simply be copied into a Linux app image and expected to run.

## 7. For modular applications, how does jlink resolve dependencies?

A modular application has a `module-info.java` file declaring required modules. Example:

~~~java
module com.example.demo {
    requires java.logging;
}
~~~

This is a **`module-info.java` fragment**, not a standalone program. Suppose the application has been built into a modular JAR inside `mods`, with main class `com.example.demo.Main`.

To let **jpackage link the runtime automatically**, run:

~~~bash
jpackage --type app-image \
    --name ModularDemo \
    --module-path mods \
    --module com.example.demo/com.example.demo.Main \
    --dest dist
~~~

Or build the runtime proactively:

~~~bash
jlink --module-path mods \
    --add-modules com.example.demo \
    --output modular-runtime
~~~

Then:

~~~bash
jpackage --type app-image \
    --name ModularDemo \
    --module-path mods \
    --module com.example.demo/com.example.demo.Main \
    --runtime-image modular-runtime \
    --dest dist
~~~

These are **illustrative architecture commands**: `mods` must already contain the compiled modular JAR, and the application must declare a valid main class. You cannot take the non-modular `AppMain.java` from section 6 and pass it off as a modular app without a module descriptor.

A modular runtime linked from `com.example.demo` resolves `requires java.logging` and transitive dependencies. However, **dynamic dependencies** such as reflection, service providers, libraries referencing class names as strings, or native components may still need extra modules or resources. Do not treat "`jlink` succeeded" as a guarantee that every app feature works.

## 8. Important case on modern JDKs: service bindings

A **notable change introduced in JDK 25 and continuing in JDK 26**: **runtimes automatically generated by jpackage no longer include service bindings by default**. Prior to JDK 25, jpackage-generated runtimes could include service-providing modules via service binding. This change can make the app image's module set **differ across JDK versions**, even with the exact same packaging command.

`jlink`'s **service binding** mechanism can include **provider modules** for services used by other modules, beyond static `requires`:

~~~bash
jlink --add-modules java.base,java.logging \
    --bind-services \
    --output runtime-with-services
~~~

This is a **command snippet intentionally expanding modules**; re-measure size because service binding can pull in many modules and their dependencies.

When letting jpackage run jlink automatically and the application needs service providers, you can use:

~~~bash
jpackage --type app-image \
    --name ServiceDemo \
    --input input --main-jar app.jar --main-class AppMain \
    --jlink-options "--strip-native-commands --strip-debug --no-man-pages --no-header-files --bind-services" \
    --dest dist
~~~

**Why include all four strip options along with `--bind-services`?** When specifying `--jlink-options`, declare the full set of options you want applied. The four strip options above are jpackage's typical defaults; adding `--bind-services` at the end requests linking provider modules.

If using a **pre-built runtime**, pass `--bind-services` **directly in the jlink command that builds the runtime**, or explicitly list the required provider modules. When `jpackage` receives `--runtime-image`, do not expect it to re-run `jlink` and fill in missing providers.

**Do not blindly enable `--bind-services` for every application.** It can bloat image size; in many cases, selecting the specific provider module with `--add-modules` gives tighter control. Test the features using `ServiceLoader`, charset providers, crypto providers, XML, logging, or related libraries according to your application.

## 9. Module dependencies: use jdeps, yet still test

A useful preparation step before building a custom runtime:

~~~bash
jdeps --print-module-deps input/app.jar
~~~

With the `AppMain.java` example, the tool reports the code's static modules:

~~~text
java.base,java.logging
~~~

Then you can build:

~~~bash
jlink --add-modules java.base,java.logging \
    --output custom-runtime
~~~

However, `jdeps` analyzes bytecode and static metadata, so it is **not guaranteed to see every dynamically loaded dependency**:

- `Class.forName("...")`, reflection, plugin discovery.
- `ServiceLoader` and providers resolved at runtime.
- JNI/native libraries and OS dependencies.
- JavaFX/non-JDK modules, runtime locales, or modules only needed on rarely executed business paths.
- Database drivers/HTTP/TLS features relying on specialized modules/providers.
- Resource files, configs, icons, and library native components.

**Right workflow:** use `jdeps` as a starting point, record the chosen module list, and then run startup tests, functional tests, and integration tests on the **jpackage-generated launcher**.

### What do missing-module errors look like?

If a custom runtime lacks `java.logging` yet the application tries to use `Logger`, the program may fail when loading classes with errors related to `NoClassDefFoundError` or `ClassNotFoundException`. For modular apps, missing a required module can cause **module resolution** errors such as `FindException`.

Do not deduce a missing module from a single message line alone. Inspect the runtime module list, dependency declarations, classpath/module path, stack trace, and JDK version.

### Recognizing builds with an incompatible JDK

An application compiled with a newer JDK than the bundled runtime can fail with `UnsupportedClassVersionError`. For example, if the application requires JDK 25 class-file versions while the runtime is Java 17, the launcher cannot execute those classes.

To enforce a Java 17 target, use appropriate compiler flags, such as:

~~~bash
javac --release 17 -d classes AppMain.java
~~~

`--release 17` is a compatibility setting for **compiled Java code**, and does not mean jlink/jpackage automatically grabs a Java 17 runtime. **Choose the right runtime image version** and test it in practice.

## 10. Verifying the runtime and application after packaging

A straightforward technical checklist:

| Check | Question to answer |
| --- | --- |
| Launcher starts | Does `AutoDemo.exe`/Linux/macOS launcher run on a clean machine? |
| Java version | Which runtime version is actually inside the app image, and does it satisfy class-file versions and APIs? |
| Modules | Are all root modules, transitive deps, and providers present for the features used? |
| App/resources | Were JARs, configs, resources, icons, and native libs copied in the right layout? |
| Network/TLS/locales | Are certificate stores, crypto providers, charsets/locales, and compatible libraries present? |
| Size | How do the auto-generated and custom app images compare? Was any essential module accidentally stripped? |
| Security/patches | Is the runtime patched and sourced from a trusted JDK? |
| Release lifecycle | When a JDK security patch arrives, who rebuilds and redistributes the app image? |

### Inspecting release metadata

On Windows:

~~~powershell
Get-Content .\dist\AutoDemo\runtime\release
Get-Content .\dist\CustomDemo\runtime\release
~~~

The `release` file lets you inspect the runtime's version/modules. Inspecting metadata **does not replace** running the app.

### Inspecting modules of a pre-built runtime

If `bin/java` was not stripped:

~~~powershell
.\custom-runtime\bin\java.exe --list-modules
~~~

In an auto-generated app image with default `--strip-native-commands`, `runtime/bin/java` may be **absent**, so inspect `release` or use JDK build tools to analyze image contents. Do not take the absence of `java.exe` as proof that the app image cannot run: the jpackage launcher can still run the application using the bundled runtime.

### Target-machine testing

For production, test on a clean machine/VM with the **same OS and architecture**, under an appropriately low-privileged account, with no global JDK installed and no reliance on the developer machine's `PATH`.

Test:

- Launching the app and any `--java-options` parameters.
- Features using modules beyond `java.base`, such as logging, HTTP, XML, desktop, database, or security providers.
- Error paths and useful diagnostic logging; check native dependencies.
- Reading/writing configuration in paths where the user has permissions, without assuming files inside the app install directory are writable.
- Update/uninstall flows if building a native installer later.

## 11. Selecting a pre-built runtime from a machine, CI, or build artifact

A runtime supplied via `--runtime-image` **does not have to** be created in the exact same build command; you can reuse an image archived from a trusted pipeline. However, being "pre-built" does not make it **automatically compatible**.

Before packaging, verify:

1. **JDK/runtime source:** built by a trusted vendor or controlled pipeline, with valid checksums/signatures/metadata?
2. **OS/architecture:** was the runtime built for Windows x64, Linux x64, macOS ARM64, etc., matching the build host and target package?
3. **Java version:** does it support the application's bytecode and language/APIs?
4. **Required modules:** does it include all static modules, service providers, and dynamic modules?
5. **Native libraries and resources:** are there dependencies on the filesystem, C libraries, or OS native packages?
6. **Security patches:** is the runtime up to date? Bundling a runtime inside an app image can leave older runtimes sitting on end-user machines.
7. **Licensing and redistribution terms:** have the vendor/library runtime redistribution licenses been reviewed?
8. **Reproducible builds:** record the JDK version, module list, jlink options, and artifact provenance for repeatable releases.

**Important:** a runtime image bundled inside an app does not automatically receive patches from a global JDK installed on the user's machine. When a JDK security patch is released, you normally must **build, test, and distribute a new app image** with the updated runtime.

### Can you use a Java runtime version different from the running jpackage?

Oracle documentation permits supplying a separately built runtime, even one created by a different JDK, provided the configuration and target are compatible. This is not "any code runs on any Java version":

- The app's bytecode must be supported by that runtime.
- The app's Java APIs/modules must exist in that runtime.
- Launchers/native artifacts must match the platform, architecture, and corresponding JDK packaging requirements.
- Re-test whenever changing JDK vendor, major version, or jlink options.

Do not take historical JDK 11/JDK 14 examples as production defaults. For new code, select a **supported, actively patched JDK** per your organization's policy.

## 12. Distinguishing --runtime-image from --app-image

Two similarly named options take **completely different inputs**:

| Option | Accepts | Intent |
| --- | --- | --- |
| `--runtime-image my-runtime` | A previously created **runtime image** directory | Embed a custom runtime into the new app image |
| `--app-image existing-app` | An existing **application image** containing launcher, app, and runtime | Use a pre-built app image to build an installer or perform supporting operations |
| `--type app-image` | Specifies the **output type** as an app image | Build an application directory/bundle, not an installer |

**Do not combine `--runtime-image` with `--app-image`**: jpackage documentation defines these two options as mutually exclusive. If you need to change an application's runtime, pass `--runtime-image` when **creating the app image initially**, rather than expecting to swap the runtime by passing both options during installer creation.

Typical two-stage workflow:

~~~bash
# Stage 1: build the app image with the chosen runtime.
jpackage --type app-image --name MyApp \
    --input input --main-jar app.jar --main-class AppMain \
    --runtime-image custom-runtime

# Stage 2: optionally build an installer from the ready app image,
# using the format and tools for the matching operating system.
jpackage --name MyApp --app-image MyApp --type msi
~~~

The `--type msi` command is a **Windows-only example** and may require corresponding installer tools/software. Do not run it on Linux/macOS. These are **workflow-illustrative command snippets**; the builder must know the actual app image path and signing/installation options.

## 13. Common errors and resolutions

| Misconception or error | Why it is wrong | Resolution |
| --- | --- | --- |
| "jpackage only supports auto-generated runtimes." | When `--runtime-image` is omitted, jpackage runs jlink automatically | Start with Approach A unless you have specific requirements |
| "You must always run jlink manually first." | Not mandatory | Build a custom runtime only when controlling modules/versions |
| "`--runtime-image` takes a JAR path." | It takes a **runtime directory** path | Pass `jlink` output or a valid runtime image |
| "With `--runtime-image`, `--add-modules` adds missing modules automatically." | The runtime is already linked; jpackage does not rebuild it | Update the jlink command to build the runtime, then build a new app image |
| "An app image is the same as an installer." | `--type app-image` creates only a folder/bundle | Use a suitable native `--type` if an installer is needed |
| "jlink packages the entire app itself." | jlink builds a Java runtime, not everything jpackage does | Combine jlink + jpackage |
| "jdeps always finds every dependency." | Reflection/ServiceLoader/JNI may not appear in static analysis | Add the required modules and run integration tests |
| "Every app only needs `java.base`." | HTTP, logging, desktop, XML, DB, crypto, etc. have their own modules | Check imports, runtime features, and dependencies |
| "JDK 24 and JDK 26 pick the same providers automatically." | Starting in JDK 25, jpackage does not bind service providers by default | Check `--bind-services` or explicit provider modules |
| "Just pass new `--jlink-options`; old defaults still apply." | Specifying `--jlink-options` replaces default option selection | Specify all options you want included |
| "A Windows runtime works on Linux." | Native runtimes and launchers depend on OS/architecture | Build/test on each target platform |
| "Old runtimes can still run new Java bytecode." | Triggers `UnsupportedClassVersionError` | Align compile target and runtime version |
| "App images auto-update Java with the system JDK." | They carry their own bundled runtime | Update, rebuild, and release a new version |
| "Every runtime includes `runtime/bin/java`." | jpackage strips native commands by default | Run the launcher; inspect `runtime/release` |
| "Pass `--app-image` and `--runtime-image` together to swap Java." | The two options are mutually exclusive | Select the runtime when creating the app image |
| "Packaging succeeded, so no testing is needed." | Missing dynamic modules/deps may appear only on rare paths | Test on clean machines and key workflows |

## 14. CI/CD testing strategy

A reliable pipeline can be split into:

1. **Compile:** `javac --release 17` or build tool with the right target, run unit tests.
2. **Package JAR/modular artifacts:** clean inputs, valid manifest/main class or module descriptor.
3. **Analyze:** run `jdeps` and audit reflection/provider dependencies beyond static analysis.
4. **Build runtime:** choose jpackage implicit jlink or a custom jlink runtime; pin JDK vendor/version.
5. **Build app image:** `jpackage --type app-image` first, so the launcher and contents can be verified.
6. **Inspect:** check app payload, `runtime/release`, JDK version/modules, and size.
7. **Smoke tests:** run the launcher on a runner/VM matching the target OS and architecture, without relying on a pre-installed JDK.
8. **Integration tests:** database, TLS/HTTP, file I/O, GUI (if any), providers, and dynamic paths.
9. **Native installer (if needed):** build `exe/msi`, `deb/rpm`, or `dmg/pkg` on the matching platform.
10. **Security/distribution:** sign packages, verify licenses, checksums, provenance, and update the runtime when patches arrive.

To compare sizes of two app images, use your build environment's filesystem tools. **Do not treat the smallest runtime as best** if it drops modules needed for features. The true metrics of success are **correctness, ability to run on target machines, security, updatability, and reasonable size**.

### If you need to reduce size

Try in order:

- Confirm modules actually used by the app via `jdeps` and runtime testing.
- For modular apps, declare `requires` explicitly and avoid overly broad root modules.
- For non-modular apps, consider a managed custom runtime instead of the full default module set, with thorough testing.
- Use `jlink` options like `--strip-debug`, `--no-man-pages`, and `--no-header-files` as appropriate.
- When using newer JDKs, check `jlink --help` for **currently supported** compression options (for example `--compress=zip-6` on JDK 26). Avoid copying old `--compress=0/1/2` values marked deprecated in JDK 26 docs.
- Measure size and run smoke/integration tests after each change, especially when dealing with native libraries, resources, and service providers.

## 15. Practice exercises

### Exercise 1 — Identifying the runtime source

Command:

~~~bash
jpackage --type app-image --name Hello \
    --input input --main-jar hello.jar --main-class HelloMain
~~~

**Question:** where does the runtime come from?

**Answer:** `--runtime-image` is omitted, so **jpackage invokes jlink automatically** with the current module set and options.

### Exercise 2 — Pre-built runtime

Command:

~~~bash
jlink --add-modules java.base,java.logging --output my-runtime
jpackage --type app-image --name Hello \
    --input input --main-jar hello.jar --main-class HelloMain \
    --runtime-image my-runtime
~~~

**Question:** if the app later needs `java.desktop` and the image lacks it, where do you fix it?

**Answer:** fix the **jlink** command to add `java.desktop` and its dependencies, rebuild the runtime, and then **repackage the app image**. Do not expect jpackage to add modules to a supplied runtime automatically.

### Exercise 3 — Observing output

Run the `AppMain.java` example in section 6, build both app images, and launch each launcher. Explain why both print:

~~~text
app-image OK
java.logging present=true
~~~

**Answer:** both runtimes contain the `java.logging` module; Approach A picks a default module set sufficient to run a non-modular app, while Approach B explicitly specified this module in `jlink --add-modules`.

### Exercise 4 — Dynamic dependencies

A library uses `ServiceLoader.load(MyService.class)`, yet a minimal runtime contains only the consumer module without the provider module.

**Question:** why does the build pass while the runtime fails to find any provider?

**Answer:** static `requires` does not necessarily pull in dynamically discovered providers. You must add the provider module or use appropriate service binding, then thoroughly test the generated app image.

### Exercise 5 — Version check

An application is compiled with `--release 21`, yet the pre-built runtime passed in `--runtime-image` is Java 17.

**Answer:** a Java 17 runtime cannot execute class files/APIs requiring Java 21; you must supply a sufficiently new runtime or compile the application cleanly for Java 17 and test it.

### Exercise 6 — Building for Linux from Windows?

A team has only a Windows runner, builds a Windows runtime and Windows app image, and renames the directory for Linux.

**Answer:** invalid. `jpackage` does not support this kind of cross-platform packaging; you need a runner and runtime matching the target platform.

### Exercise 7 — JDK 25 and beyond

An app relying on dynamic service providers runs cleanly in an app image built with JDK 21, yet fails with an auto-generated runtime from JDK 26 jpackage.

**Hint:** check **service bindings**; starting in JDK 25, jpackage does not add them by default. Verify the required providers and consider `--jlink-options --bind-services` along with the other default options, or supply a custom runtime properly linked/bound with jlink.

### Exercise 8 — No installer needed

You want to package an app for CI testing without configuring a native installer builder.

**Answer:** prefer `jpackage --type app-image`; only build an installer after testing the launcher if the project actually needs installation.

## 16. Pre-release checklist

1. Is the app **modular** or **non-modular**? Were `--module` or `--main-jar` chosen appropriately?
2. Does `--input` contain all JARs/configs/resources and does `--main-jar` use the right relative path?
3. Do you want **jpackage to run jlink automatically** or use a **self-managed runtime image**?
4. If building a custom runtime, does `--add-modules` cover all features and dynamic dependencies?
5. If passing `--jlink-options`, were the desired strip options retained instead of assuming defaults still apply?
6. On JDK 25+, do the app's service providers require `--bind-services` or explicit modules?
7. Does the runtime image match the intended JDK version/vendor, architecture, OS, and security patch level?
8. Have you distinguished runtime images from app images and avoided combining `--runtime-image` with `--app-image`?
9. Have you run the **launcher** on a clean machine of the target platform instead of only running `java -cp` on the build machine?
10. Have you verified `java.logging`/desktop/HTTP/XML/TLS provider modules per your use cases, not just `java.base`?
11. Can the app image be distributed as a folder/bundle, or are a native installer, code signing, and notarization required?
12. Is there a plan to rebuild the app when the **runtime needs security patches**, with clear provenance recorded?

## 17. Current official documentation

- [Oracle Java 26 — The jpackage Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html): `--type app-image`, `--runtime-image`, `--jlink-options`, `--add-modules`, modular and non-modular packaging.
- [Oracle Java 26 — Packaging Overview](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html): default runtime source, module sets, and the service binding change in JDK 25.
- [Oracle Java 26 — Image and Runtime Modifications](https://docs.oracle.com/en/java/javase/26/jpackage/image-and-runtime-modifications.html): supplying a custom runtime via `--runtime-image` and distinguishing it from `--app-image`.
- [Oracle Java 26 — The jlink Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jlink.html): `--add-modules`, `--module-path`, `--bind-services`, module dependencies, and supported compression options.
- [Oracle Java 26 — The jdeps Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeps.html): static dependency analysis and `--print-module-deps`.
- [Oracle JDK 16 Release Notes](https://www.oracle.com/java/technologies/javase/16-relnote-issues.html): jpackage standardized in JDK 16 following its JDK 14–15 incubation period.
- [OpenJDK JEP 392 — Packaging Tool](https://openjdk.org/jeps/392): foundation for the official jpackage tool.
- [Oracle Java 17 — jpackage Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jpackage.html): confirming `--runtime-image` syntax valid on Java 17+.
