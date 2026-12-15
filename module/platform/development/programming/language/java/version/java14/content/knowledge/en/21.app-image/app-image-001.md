# Creating an Application Image with `jpackage --type app-image` (Java 16+)

> Goal: learn how to **build and test an application image** containing a Java application, an OS-native launcher, and a bundled Java runtime; distinguish an image from a JAR, a `jlink` runtime image, and a native installer; and understand the `--type app-image`, `--input`, `--main-jar`, `--name`, and `--dest` options along with common errors. `jpackage` has been an official tool since **JDK 16** and remains supported in current JDK releases. The hands-on examples use **JDK 17+**; do not use the old incubating module invocation or JDK 14/15 preview flags.

## 1. What is a `jpackage` app image?

`jpackage` is a tool that packages a Java application into a format familiar to the target operating system. With the option:

```bash
jpackage --type app-image [other options]
```

`jpackage` creates an **application image directory/bundle**. Typically it includes: a **native launcher** to start the application, the application's JARs/modules and resources, and a **Java runtime** generated with `jlink` or supplied beforehand. Users run the launcher instead of having to manually set up `java -cp`.

The word "image" here is **not a graphical image** like PNG/JPEG, nor is it an AOT-compiled binary of all Java code. Application bytecode still runs on the bundled JVM, unlike the GraalVM Native Image tool.

### Distinguishing the four packaging outputs

| Output | Typical creation method | Characteristics |
|---|---|---|
| **JAR** | `jar`, Maven, Gradle | Contains Java classes/resources; usually requires a Java runtime to run |
| **Runtime image** | `jlink` | Contains a selected set of Java modules/runtime, **not yet a complete application bundle** |
| **Application image** | `jpackage --type app-image` | Directory containing the application, OS launcher, and runtime |
| **Native installer** | `jpackage --type exe/msi/pkg/dmg/deb/rpm` | OS-specific installer package, which may support shortcuts, menus, and uninstall |

**Important:** A Windows app image has an `AppName.exe` launcher file inside, but that file is **not an installer**. `--type app-image` does not create a `.msi`/`.dmg`/`.deb` installer file. Using the same `.exe` extension for both the launcher and a Windows installer easily causes confusion; you must look at the **requested package type** and the output structure.

An app image is suitable for verifying the launcher, runtime, dependencies, and resources **before** creating an installer, or for distributing the entire archived directory if the release channel accepts this format.

## 2. Prerequisites for running current `jpackage`

1. Use a JDK that includes `javac`, `jar`, `jlink`, and `jpackage`, preferring JDK 17+ or a currently supported newer JDK.
2. The application must be **compiled and packaged into a JAR/module first**, along with all resource files, native libraries, and dependency JARs if any.
3. Build the image **on the operating system where the image is intended to run**: Windows for a Windows image, macOS for a macOS app bundle, Linux for a Linux image. `jpackage` does not provide the ability to cross-build a native image for another OS merely by renaming files.
4. Identify CPU architecture, execute permissions, OS libraries, and native dependencies required on the target machine. The bundled Java runtime does **not** replace the entire operating system.
5. The input and output directories must be kept separate with appropriate read/write permissions; do not include build caches, sensitive information, or leftover test files in the image.
6. Do not use the old `jdk.incubator.jpackage` module: the tool was promoted from incubating (JDK 14–15) to a **production-ready tool in JDK 16**.

Verify the tools:

```bash
java -version
javac -version
jar --version
jpackage --version
jpackage --help
```

If the terminal reports that `jpackage` does not exist, check `PATH` and `JAVA_HOME`. A minimal runtime created by `jlink` does not necessarily contain this build tool. If multiple JDK versions are installed, ensure the commands come from the intended JDK.

## 3. Configuration options for an app image

| Option | Role | Notes |
|---|---|---|
| `--type app-image` or `-t app-image` | Create only an app image | Do not omit it and let `jpackage` pick the OS default package type |
| `--name DemoImage226` | Application and launcher name | Affects the resulting bundle/directory name |
| `--input input` | **Input directory** | Every file in this directory can be included in the payload |
| `--main-jar HelloApp.jar` | Main JAR for a non-modular application | Path is **relative to `--input`** |
| `--main-class HelloApp` | Class containing `public static void main(String[])` | Can be inferred from the JAR manifest if valid; specifying it explicitly improves readability |
| `--dest dist` | **Parent** directory for output | For example, the result is `dist/DemoImage226/` |
| `--app-version 1.0.0` | Application version in metadata | Does not affect the Java runtime version |
| `--java-options "-Ddemo.mode=PACKAGED"` | Flags passed to the JVM when running the launcher | This is a **system property**, not `args[]` |
| `--arguments "Mai"` | Default `main(String[])` arguments | Used when no application arguments are passed by the person running the launcher |
| `--icon path` | Icon for the application | OS-specific format, e.g., `.ico` on Windows, `.icns` on macOS, `.png` on Linux |
| `--win-console` | Enable console for the **Windows** launcher | Useful when testing `System.out.println`; does not apply on Linux/macOS |
| `--runtime-image runtimeDir` | Bundle a pre-built runtime | Must contain the exact modules used by the application |
| `--module-path mods --module module/main` | Input for a modular application | Do not use `--module` and `--main-jar` at the same time |
| `--verbose` | Print detailed build process output | Use when debugging packaging |
 
### `--input` vs. `--dest`

`--input` is where you place the **files to be included in the image**; `--dest` is where `jpackage` **outputs** the image. If `--input` is `input/` containing `HelloApp.jar`, then `--main-jar` is `HelloApp.jar` rather than necessarily an absolute file path. Keep `--dest` separate from `--input` so you do not accidentally bundle an old image into a new image.

The fact that `jpackage` finishes creating the directory **does not by itself prove** that all app dependencies are sufficient or that the launcher works; you need to test running the final artifact.

## 4. Complete example: one Java class into a Windows app image

This example uses **Windows PowerShell** because it makes it easy to verify the difference between a JAR and a native launcher. The example commands were compiled, packaged, and actually run on **OpenJDK 24 on Windows**.

### 4.1. Create the Java source

Create the file **`src/HelloApp.java`** (with no package declaration):

```java
public final class HelloApp {
    public static void main(String[] args) {
        System.out.println("Hello from app-image");
        System.out.println("mode=" +
            System.getProperty("demo.mode", "missing"));
        System.out.println("firstArg=" +
            (args.length == 0 ? "<none>" : args[0]));
    }
}
```

The `HelloApp` class prints three lines to check the program, the value of `-Ddemo.mode`, and the first argument. Its output is deterministic and does not depend on the JDK patch version, system data, or network.

### 4.2. Build the JAR and app image with PowerShell

Run the following snippet in a **new/clean project directory**. The backtick character at the end of a line is **PowerShell line continuation**; do **not** use it verbatim in Bash/Linux/macOS.

```powershell
# In Windows PowerShell in a clean project directory.
New-Item -ItemType Directory -Force -Path src,classes,input,dist |
    Out-Null

# File src\HelloApp.java contains the HelloApp class above.
javac -encoding UTF-8 -d classes src\HelloApp.java
jar --create --file input\HelloApp.jar --main-class HelloApp `
    -C classes .

# Test run before packaging:
java -jar input\HelloApp.jar

# Create app image, DO NOT create an installer:
jpackage --type app-image `
    --name DemoImage226 `
    --input input `
    --main-jar HelloApp.jar `
    --main-class HelloApp `
    --dest dist `
    --app-version 1.0.0 `
    --java-options "-Ddemo.mode=PACKAGED" `
    --arguments "Mai" `
    --win-console

# Run the launcher inside the image:
& .\dist\DemoImage226\DemoImage226.exe
```

The `javac` command compiles the Java code into `HelloApp.class` inside `classes`. The `jar --create ... --main-class HelloApp` command builds a JAR with a main class, reading classes from `classes`. `java -jar` verifies the artifact **before** packaging.

When using `jpackage`, `--type app-image` selects directory output, `--name` names the image/launcher, `--input` contains `HelloApp.jar`, and `--dest` specifies the parent directory `dist`. The `--win-console` option makes the Windows launcher display stdout, while `--java-options` and `--arguments` configure **how the launcher runs**, without modifying the original bytecode.

### 4.3. Verified stdout

Running the original JAR with `java -jar input\HelloApp.jar`:

```text
Hello from app-image
mode=missing
firstArg=<none>
```

Running the generated launcher with `& .\dist\DemoImage226\DemoImage226.exe`:

```text
Hello from app-image
mode=PACKAGED
firstArg=Mai
```

**Why do they differ?** Running `java -jar` directly does not receive `-Ddemo.mode=PACKAGED` or the argument `Mai`, so it prints `missing` and `<none>`. In contrast, the launcher inside the image is configured with these two values. Even so, both still execute **the exact same Java bytecode**.

We also checked on the test machine: after `jpackage`, the image directory exists, `DemoImage226.exe` exists, `app/HelloApp.jar` exists, and the `runtime/` directory exists. The launcher ran successfully with the exact stdout shown above.

## 5. App image contents and directory structure

After running the example command on **Windows**, the typical output is:

```text
dist/
  DemoImage226/
    DemoImage226.exe        <-- native launcher (not an installer)
    app/
      HelloApp.jar          <-- application JAR
      DemoImage226.cfg      <-- launcher metadata
    runtime/
      ...                   <-- Java runtime
```

Auxiliary files and exact subpaths may vary by JDK/OS; do not rely on the location of every internal file as a stable API. However, you should verify that **launcher + payload + runtime** are all present.

To check on Windows PowerShell:

```powershell
Test-Path .\dist\DemoImage226\DemoImage226.exe
Test-Path .\dist\DemoImage226\app\HelloApp.jar
Test-Path .\dist\DemoImage226\runtime
& .\dist\DemoImage226\DemoImage226.exe
```

All three `Test-Path` results will be `True` in the tested example. The launcher output must match the designed program. Do not check only for the existence of the JAR: an app can still miss a configuration file, a Java runtime module, or a native dependency even if packaging reports success.

### Output on other operating systems

- **Linux:** typically has the launcher in `bin/`, the application under `lib/app/`, and the runtime in `lib/runtime/`; the launcher has no `.exe` suffix.
- **macOS:** is a `DemoImage226.app` bundle with contents under `Contents/` such as `Contents/MacOS/`, `Contents/app/`, and `Contents/runtime/`.
- **Windows:** is a `DemoImage226/` directory containing `DemoImage226.exe`, `app/`, and `runtime/`.

These layouts are **common structures illustrated by Oracle documentation**, and do not require every JDK version to have the exact same individual subfiles. Do not move the launcher file **alone** to another machine: you must distribute the **entire image**, preserve relative directories, and test on the matching OS/CPU.

### Why is the runtime bundled?

When `--runtime-image` is not passed, `jpackage` builds a runtime using `jlink`. For non-modular Java applications, the runtime may include more JDK modules than the application actually needs. Therefore, the image can have a noticeable size. Measure the actual size and consider optimizing modules if you have specific distribution targets; do not assume an image is small or large solely from the option name.

## 6. Variants: non-modular, modular, and custom runtime

### 6.1. Classpath/non-modular JAR

```bash
jpackage --type app-image --name SampleApp \
  --input input --main-jar SampleApp.jar \
  --main-class com.example.Main --dest dist
```

This is an **illustrative Bash command snippet**, assuming `SampleApp.jar` is located in the `input` directory and contains the class `com.example.Main`. Dependency JARs, resources, or native libraries need to be staged according to the application's requirements; `jpackage` does not automatically resolve and download Maven dependencies over the network.

### 6.2. Java modules with `module-info.java`

```bash
jpackage --type app-image \
  --name ModularApp \
  --module-path mods \
  --module com.example.app/com.example.app.Main \
  --dest dist
```

Assume `mods` contains the built `com.example.app` module. `--module` specifies the module name and main class (if needed). Do not combine `--module` with `--main-jar` because they are two different ways of selecting the main application.

This command pattern was **not tested** in the `HelloApp` program (because `HelloApp` is intentionally non-modular); it illustrates the syntax supported by `jpackage` according to the documentation.

### 6.3. Runtime using `jlink`

You can build a dedicated runtime to reduce size or control modules:

```bash
jlink --add-modules java.base,java.logging \
  --output my-runtime \
  --strip-debug --no-header-files --no-man-pages

jpackage --type app-image --name SampleApp \
  --input input --main-jar SampleApp.jar \
  --main-class com.example.Main \
  --runtime-image my-runtime --dest dist
```

**This is an illustrative pattern, not a command guaranteeing that a `java.base,java.logging` runtime suffices for every app**. If the app uses Swing/JavaFX/JDBC/JFR, DNS providers, `ServiceLoader`, or native libraries, you must add the appropriate modules. Use `jdeps` and test on a clean machine to confirm. Starting in JDK 25, Oracle changed the default service binding behavior of the runtime generated by `jpackage`; if an app depends on `ServiceLoader`, you may need to configure `--jlink-options --bind-services` and verify the actual providers.

**Distinguishing `--runtime-image` and `--app-image`:** the first option takes a **Java runtime image** to embed into the app image being created. The second option takes an **already-created application image** to perform another packaging step (such as an installer). When converting an existing image into an installer, `--runtime-image` and `--app-image` are mutually exclusive — select the runtime during the initial app image creation step.

## 7. When do you need a native installer instead of an app image?

An app image can be launched directly from its directory if the OS and permissions allow, but it **does not automatically perform operating system installation steps** such as registering an install location, creating an uninstall entry, creating shortcuts, or integrating with deployment policies.

After QA-ing the Windows app image, it can be turned into an installer (for example MSI) in a **separate** step:

```powershell
# Illustrative, NOT a step of the executed demo.
jpackage --type msi `
    --name DemoImage226 `
    --app-image dist\DemoImage226 `
    --dest installers
```

This approach may require a native installer toolchain, such as a WiX version compatible with the JDK on Windows. Only run it if you need to create an installer and have the required tools. **Never** claim that `--type app-image` automatically produces an MSI.

For Linux/macOS, the corresponding native installers use `deb/rpm` and `pkg/dmg` formats and require their own toolchains. Outputs should always be built/tested on the target OS; do not cross-build a macOS image from Windows with a simple flag.

### Release lifecycle

1. Build/test the application and create the JAR/modules.
2. Run `jpackage --type app-image` to create the application image.
3. Run the **image's launcher** and verify configuration, modules, native libs, and resources.
4. When needed, use the QA-verified image itself to build a native installer, then test both installation and uninstallation.
5. For external distribution, consider code signing, notarization on macOS, updating the runtime to receive security patches, and auditing licenses of bundled components.

Do not skip testing the app image just because the installer built successfully: packaging success does not mean every business flow in the application succeeds.

## 8. Common errors and how to fix them

| Symptom | Common cause | Resolution |
|---|---|---|
| `jpackage: command not found` | Terminal is not using a JDK with `jpackage` | Verify JDK/PATH and `jpackage --version` |
| `--main-jar` not found | Wrong path relative to `--input` | Ensure `input/HelloApp.jar` actually exists before building |
| Launcher cannot find main class | Wrong `--main-class` or JAR manifest | Check package/class name and test with `java -jar` |
| Image builds, but running fails with missing class | Missing dependency JAR or resource in `--input` | Stage dependencies properly and smoke test |
| Output is a folder, not `.msi` | `--type app-image` was requested | Use a separate installer command if needed |
| Copying only the `.exe` to another machine fails | Launcher needs `app/` and `runtime/` alongside it | Copy the **entire app image**, do not extract only the launcher |
| Windows launcher does not show stdout | Console mode not enabled | Use `--win-console` for Windows CLI applications |
| `--arguments` confused with JVM options | Arguments for `main` differ from `-D...` for the JVM | Use `--arguments` and `--java-options` for their intended purposes |
| Passing `--main-jar` together with `--module` | Two different input mechanisms | Choose non-modular **or** modular |
| `--runtime-image` causes runtime errors | Runtime is missing Java modules/service providers | Analyze with `jdeps`, add modules, test the launcher |
| Image is too large | Runtime has many modules or unnecessary files were packaged | Trim staging, consider a custom `jlink` runtime |
| Built on Windows and expected to run on macOS | Launcher/runtime are OS-specific | Rebuild on a machine/CI runner for the target OS |
| Path with spaces split into multiple args | Incorrect shell parsing/quoting | Quote `--input`, `--dest`, `--icon`, and paths |
| Target image already exists | Output directory is not clean or lacks permissions | Use a new/clean output directory, avoid unintended overwrites |
| Using `--app-image` and `--runtime-image` in the same installer step | Mutually exclusive options | Specify the runtime when creating the image initially |
| Assuming an app image is a native AOT binary | `jpackage` bundles a JVM and JAR/modules | Distinguish from other AOT/native compilation tools |

**Security note:** do not place `.env`, secrets, private keys, credentials, customer data, or internal build files into `--input`. `jpackage` copies input data into the bundle; anyone who receives the image can read many files inside it. Likewise, values in `--java-options` and `--arguments` are not a secret mechanism for storing tokens because the launcher/config can be inspected.

## 9. QA checklist before shipping an app image

1. **Use the official tool:** `jpackage` belongs to JDK 16+; build with a suitable JDK 17+, do not use `jdk.incubator.jpackage`.
2. **Run the source artifact:** JAR/modules run properly before being passed to `jpackage`.
3. **Specify `--type app-image` explicitly:** do not omit it and let the tool create a default native installer.
4. **Verify staging:** correct `--input` and `--main-jar`, complete dependencies/resources, no sensitive files.
5. **Use explicit `--name` and `--dest`:** keep input and output separate.
6. **Choose the right entrypoint:** `--main-class` for a JAR or `--module` for a modular app.
7. **Verify the launcher:** right platform, proper execute permissions, correct JVM options/application arguments.
8. **Verify the payload:** JAR/modules, resources, native libraries, and runtime are all present.
9. **Actually run the image:** do not just check that the directory was created.
10. **Check runtime module closure:** `jdeps`/`jlink` if using a custom runtime; test provider-based use cases if applicable.
11. **Check cross-platform:** each OS/CPU needs a matching build; do not distribute a Windows image for Linux/macOS.
12. **Confirm the distribution flow:** is an app image sufficient, or is a native installer needed in a subsequent step?
13. **Protect the release:** licenses, code signing, antivirus/notarization considerations, and Java runtime patch updates on new releases.
14. **Test on an equivalent user machine:** especially file paths, write permissions, and native dependencies.

## Official documentation

- Oracle Java SE 25, `The jpackage Command` — `--type app-image` syntax and options: https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html
- Oracle Java SE 25, `Packaging Overview` — bundled Java runtime and Windows/Linux/macOS image layouts: https://docs.oracle.com/en/java/javase/25/jpackage/packaging-overview.html
- Oracle Java SE 25, `Image and Runtime Modifications` — creating an image and then using `--app-image` to build an installer: https://docs.oracle.com/en/java/javase/25/jpackage/image-and-runtime-modifications.html
- OpenJDK JEP 392, `Packaging Tool` — official `jpackage` tool since Java 16: https://openjdk.org/jeps/392
- Oracle Java SE 17, `The jpackage Command` — JDK LTS API/syntax reference: https://docs.oracle.com/en/java/javase/17/docs/specs/man/jpackage.html
