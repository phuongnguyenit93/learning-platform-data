# From Java 14 Incubating Tool to Official `jpackage` in Java 16

## 1. Key Concepts and Takeaways

`jpackage` is a **JDK** tool for packaging a Java application into an **application image** (a self-contained application directory with a launcher and Java runtime) or an **OS native installer package**. The goal is to distribute a Java application so that end users typically **do not need to install a separate JDK/JRE themselves**.

The tool's history matters when reading older guides:

| Version | Status of `jpackage` | What to Know Today |
| --- | --- | --- |
| Java 14 — JEP 343 | **Incubating tool** | Introductory and experimental step; do not use the incubating module name in modern Java guides |
| Java 15 | Continued incubating for feedback | Still a transitional phase, not the final tool interface |
| **Java 16 — JEP 392** | **Promoted to an official, production-ready feature** | Milestone to use the tool as a stable part of the JDK |
| Java 17, 21, and newer JDKs | `jpackage` continues to be supported and documented | Use the syntax and options of the **JDK being deployed**, and test on the target OS |

In JDK 14/15, the module providing the tool was named `jdk.incubator.jpackage`. When finalized in JDK 16, the name changed to **`jdk.jpackage`**. **The command name `jpackage` remained unchanged.** The status change does not make Java generate installers directly from `.java` source files; you still need to **build the application first**.

**Special Note on current knowledge:** This lesson uses Java 14/15 only to explain the **historical milestone**; it does not require enabling the incubator module, does not use old experimental flags, and does not recommend running the packaging workflow on JDK 14. All practical steps use **JDK 17+** and official APIs/tools.

## 2. Two Output Types: Application Image and Native Installer

`jpackage` can produce **two types of artifacts**, suited to different scenarios.

### 2.1. Application Image: For Testing and Directory Distribution

```text
[Application JAR or module] + [Java runtime image]
                 |
              jpackage
                 |
          application image
        [launcher + app + runtime]
```

With `--type app-image`, the tool creates an application directory/bundle with its own launcher and an appropriate Java runtime. This is **not an installer with an installation wizard**; typically you can run the launcher directly inside the output directory.

Example:

```bash
jpackage --type app-image --name PackDemo --input input --main-jar packaging-demo.jar --main-class PackagingDemo --dest dist
```

Here `input` is the directory containing the **already-built** JAR, and `packaging-demo.jar` must reside inside that directory.

This is a **cross-platform command form**. If the application is a command-line program and is being built on Windows, add `--win-console` so the launcher has a console:

```powershell
jpackage --type app-image --name PackDemo --input input --main-jar packaging-demo.jar --main-class PackagingDemo --dest dist --win-console
```

`--win-console` is **Windows-only**; do not include this option in commands run on Linux or macOS.

### 2.2. Native Installer: OS-Specific Installation Package

`jpackage` can also generate OS-specific installer packages, such as:

| Build OS | Common Installer `--type` | Output |
| --- | --- | --- |
| Windows | `exe` or `msi` | Windows installer |
| Linux | `deb` or `rpm` | Package for the corresponding package management system |
| macOS | `pkg` or `dmg` | macOS installer/distribution package |

**No cross-platform packaging:** According to Oracle documentation, a package for a given platform must be **built on that platform itself**. You cannot natively create a Windows installer on Linux with `--type exe`. To release for three platforms, **three corresponding build environments** are typically used, such as CI runners for Windows/Linux/macOS.

Do not confuse `app-image` with a native installer. Creating an application image first lets you test the launcher and Java runtime independently before building an installer if needed. Installers may require **additional native tools**, code-signing permissions, and OS configurations depending on the JDK version.

## 3. What Remains Stable Since Java 16 and What Still Depends on the Environment?

Ideas that remain true in Java 17+:

1. **Input is a built application**: a JAR or modules, along with required resource/dependency files.
2. **Dedicated launcher**: users can run the application through an executable or app bundle created by `jpackage`.
3. **Bundled Java runtime**: if `--runtime-image` is not passed, `jpackage` typically uses `jlink` to create a suitable runtime image.
4. **Native packaging per OS**: `exe`/`msi`, `deb`/`rpm`, `pkg`/`dmg` are the current options, though they do not replace building on the target OS.
5. **Metadata and customization**: application name, version, vendor, icon, JVM options, additional launchers, file associations, and installation policies as needed.

Things that should **not** be treated as absolute invariants: the directory layout of an application image across all OSes, the exact version of native tools needed to create an installer, signing/notarization procedures, how shortcuts appear, and the exact runtime module set required by a classpath application. Therefore, always consult `jpackage --help` and the documentation for the **active JDK**.

### Do Not Confuse the Tool Module Name with Application Modules

Since Java 16, the **`jdk.jpackage`** module is part of the packaging tool's implementation. However, you **do not need to add**:

```java
// NOT required by an application just to be packaged:
requires jdk.jpackage;
```

The snippet above only illustrates a **misconception to avoid**. An application only needs to declare the modules it **actually uses at runtime**, such as `requires java.sql;` if JDBC is needed. `jpackage` is a tool used **during the build/distribution process**, not a runtime dependency that every Java application must require.

Similarly, **do not write `requires jdk.incubator.jpackage;`** in a modern Java project: that is a **historical** name from the incubating phase, not official usage since Java 16.

## 4. Modern Packaging Workflow

A well-controlled deployment workflow:

1. **Build and test the application** with the target JDK, producing JAR or modular artifacts.
2. **Test-run with `java`** to confirm the program works before packaging.
3. **Invoke `jpackage --type app-image`** to create the launcher and runtime image.
4. **Run the generated launcher**; verify arguments, resources, file permissions, and behavior on the real OS.
5. If an installer is needed, **create the native package on the target OS itself**, testing installation, launch, and uninstallation.
6. **Sign and distribute** the application per platform requirements; manage versions, updates, runtime vulnerabilities, and licenses/dependencies.

In this pipeline, `jpackage` **does not replace `javac`, build systems (Maven/Gradle), or testing**. It consumes the output files of the build process.

## 5. Complete Java 17+ Program: Packaging a JAR Application

This example **does not use JPMS modules for the application**, making it a good starting point since only a single JAR with a `main` class is needed.

### 5.1. Create the Source Code

Create `src/PackagingDemo.java`:

```java
public class PackagingDemo {
    public static void main(String[] args) {
        System.out.println("app=PackDemo");
        System.out.println("args=" + args.length);
    }
}
```

The code runs on Java 17+ and requires no libraries outside the JDK.

Initial structure:

```text
project/
└── src/
    └── PackagingDemo.java
```

### 5.2. Compile, Package the JAR, and Test-Run

In the `project` directory, create `classes`, `input`, and `dist`. On Linux/macOS:

```bash
mkdir -p classes input dist
```

On Windows PowerShell, you can use:

```powershell
New-Item -ItemType Directory -Force classes,input,dist
```

Then run the following JDK commands (`/` in paths is supported by Java/JDK across operating systems):

```bash
javac --release 17 -d classes src/PackagingDemo.java
jar --create --file input/packaging-demo.jar -C classes .
java -cp input/packaging-demo.jar PackagingDemo
```

Output of the JAR test run:

```text
app=PackDemo
args=0
```

Explanation:

- `javac --release 17` sets the Java 17 API and bytecode level, catching usage of APIs incompatible with the target version.
- `-d classes` is the output directory for class files.
- `jar --create --file ... -C classes .` packages all contents of `classes` into the JAR.
- `java -cp ... PackagingDemo` runs directly via the **classpath**, without needing `Main-Class` in the manifest since the command explicitly names `PackagingDemo`.
- For `jpackage` in the next step, we also pass `--main-class PackagingDemo` explicitly.

### 5.3. Create the Application Image

Run the **general cross-platform** command:

```bash
jpackage --type app-image --name PackDemo --input input --main-jar packaging-demo.jar --main-class PackagingDemo --dest dist
```

If building on **Windows for a console application**, use the following variant so stdout is visible:

```powershell
jpackage --type app-image --name PackDemo --input input --main-jar packaging-demo.jar --main-class PackagingDemo --dest dist --win-console
```

Explanation of key parameters:

| Parameter | Meaning |
| --- | --- |
| `--type app-image` | Creates an application image **without** creating an installer |
| `--name PackDemo` | Sets the application and launcher name |
| `--input input` | Directory containing the JAR and application files to include in the image |
| `--main-jar packaging-demo.jar` | Main JAR, specified as a **relative path to `--input`** |
| `--main-class PackagingDemo` | Class containing `public static void main(String[] args)` |
| `--dest dist` | Directory to hold the packaged output |
| `--win-console` | Windows: creates a launcher with a console window for CLI apps |

**Especially important:** `--main-jar` is the **JAR name inside `input`**, not `input/packaging-demo.jar` when `--input input` is already specified. Including the `input/` prefix in `--main-jar` can cause the tool to look up the wrong path.

### 5.4. Run the Packaged Launcher

On Windows PowerShell:

```powershell
.\dist\PackDemo\PackDemo.exe
```

On Linux, the application image launcher location typically looks like:

```bash
./dist/PackDemo/bin/PackDemo
```

On macOS, the app bundle path may look like:

```bash
./dist/PackDemo.app/Contents/MacOS/PackDemo
```

These locations are **platform-specific output conventions** and may differ if tool options or layout are customized. When unsure, inspect the contents of `dist` after packaging.

What about JFR support? **Not relevant here**: this example only uses `java.base`, requiring neither the JFR module nor JFR services. The goal is to demonstrate `jpackage` working with a basic Java application.

**Output when the console launcher runs successfully:**

```text
app=PackDemo
args=0
```

**Actual verification:** The example was compiled with `javac --release 17`, packaged as a JAR, run via JAR, then packaged with `jpackage --type app-image` on Windows (with `--win-console`), and the executable in `dist/PackDemo` was run. Both the JAR run and the launcher printed the exact two lines above. For Linux/macOS, test on build environments running the corresponding OS.

### 5.5. Is `Main-Class` Needed in the Manifest?

Not strictly necessary when `--main-class` is passed explicitly. If the JAR already has `Main-Class` in its manifest, `jpackage` can rely on it when `--main-class` is omitted; however, for reproducible documentation and pipelines, passing `--main-class` explicitly is good practice.

If the application has multiple dependency JARs, **include all runtime dependencies** in `--input` or use an appropriate module/dependency distribution strategy, and verify the classpath and launcher after packaging. A JAR containing only application code without required libraries will not run on its own merely because it was packaged with a runtime.

## 6. Applications with JPMS: `--module` Instead of `--main-jar`

`jpackage` also supports **modular applications** declared with `module-info.java`. Unlike classpath JAR apps, the entry point here uses:

```text
--module module.name/package.Main
```

### 6.1. Project Structure

```text
src/
└── com.example.pkgdemo/
    ├── module-info.java
    └── com/
        └── example/
            └── pkgdemo/
                └── Main.java
```

File `src/com.example.pkgdemo/module-info.java`:

```java
module com.example.pkgdemo {
}
```

File `src/com.example.pkgdemo/com/example/pkgdemo/Main.java`:

```java
package com.example.pkgdemo;

public class Main {
    public static void main(String[] args) {
        System.out.println("modular=true");
    }
}
```

This is a standalone application, requiring only the implicit `java.base`. **Do not require `jdk.jpackage` in `module-info.java`.**

### 6.2. Build and Run via the Module Path

```bash
javac --release 17 -d mods --module-source-path src -m com.example.pkgdemo
java --module-path mods --module com.example.pkgdemo/com.example.pkgdemo.Main
```

Output:

```text
modular=true
```

### 6.3. Package the Modular Application

```bash
jpackage --type app-image --name ModPackDemo --module-path mods --module com.example.pkgdemo/com.example.pkgdemo.Main --dest dist
```

On Windows, to see the console example's output:

```powershell
jpackage --type app-image --name ModPackDemo --module-path mods --module com.example.pkgdemo/com.example.pkgdemo.Main --dest dist --win-console
```

The generated Windows launcher has the typical path `dist/ModPackDemo/ModPackDemo.exe`. When run, it prints:

```text
modular=true
```

The JPMS code and the `jpackage` command with `--module` above were also **compiled, packaged into an application image, and run via the launcher on Windows**, yielding `modular=true`.

**Do not use `--module` and `--main-jar` together**: Oracle specifies these as two **mutually exclusive** ways to define the primary input. Choose:

- **Classpath/JAR application:** `--input`, `--main-jar`, and `--main-class` as needed.
- **JPMS application:** `--module-path`, `--module module/main-class`.

If a project is a classpath application with many non-modular libraries, do not convert it to JPMS just to use `jpackage`; the tool supports packaging classpath apps directly.

## 7. Bundled Java Runtime: The Role of `jlink`

Part of `jpackage`'s value is creating a **Java runtime dedicated to the application**, sparing end users from installing Java and configuring `JAVA_HOME`.

For many applications, when no runtime image is provided, `jpackage` uses `jlink` to construct a runtime based on required modules. An important difference:

- For **JPMS applications**, the tool can rely on the main module and the `requires` dependency graph to compute the runtime module set.
- For **classpath applications**, the default module set may be broader because there is no module descriptor to precisely infer all dependencies.
- If the application loads classes via reflection, `ServiceLoader`, plugins, or dynamic code, some dependencies may not be visible through static analysis. Always **test the actual packaged launcher**.
- `--add-modules`, `--module-path`, and `--jlink-options` can refine the runtime image, but do not omit modules just to save space before verifying functionality.

You can supply a pre-built runtime image:

```bash
jpackage --type app-image --name PackDemo --input input --main-jar packaging-demo.jar --main-class PackagingDemo --runtime-image custom-runtime --dest dist
```

This is an **illustrative command**, assuming `custom-runtime` was validly built with `jlink` or an equivalent process and contains the modules/resources the app needs. When `--runtime-image` is present, `jpackage` uses the runtime you supply instead of generating one via `jlink` for that packaging run.

**Do not confuse an application image with the full JDK.** The bundled runtime is typically a trimmed runtime for **running the application**, not a development toolkit with `javac`, `jpackage`, and every JDK command.

## 8. Building a Native Installer: When and How?

After successfully testing `app-image`, you can create an installer on the **corresponding OS**. Illustrative examples:

Windows (requires native tools meeting the JDK version's requirements):

```powershell
jpackage --type exe --name PackDemo --input input --main-jar packaging-demo.jar --main-class PackagingDemo --dest installers --win-console
```

Debian-based Linux (run on Linux supporting `deb` packages):

```bash
jpackage --type deb --name PackDemo --input input --main-jar packaging-demo.jar --main-class PackagingDemo --dest installers
```

macOS (run on macOS):

```bash
jpackage --type dmg --name PackDemo --input input --main-jar packaging-demo.jar --main-class PackagingDemo --dest installers
```

**These are platform-specific illustrative commands**, not three commands verified on a single machine. Install additional native packaging tools if required by the JDK: Windows installer tools, Linux packaging tools, or macOS signing/packaging tools may vary by JDK version and OS. Do not hardcode a single WiX or Xcode version for all current JDKs; check the documentation for your exact build version.

Another approach is to create an installer **from an already-built and tested application image**:

```bash
jpackage --type exe --name PackDemo --app-image dist/PackDemo --dest installers
```

This final command is **illustrative for Windows only**. `--app-image` points to an existing image. For macOS/Linux, use the corresponding installer type and image path.

### Name, Version, and Metadata for Distribution

Commonly useful current options:

| Option | Purpose |
| --- | --- |
| `--name` | Application name |
| `--app-version` | Distribution version of the application |
| `--vendor` | Publisher name |
| `--description` | Description |
| `--icon` | Icon in an OS-appropriate format |
| `--arguments` | Default arguments for the program |
| `--java-options` | JVM options at runtime |
| `--license-file` | License file bundled with the installer |
| `--install-dir` | Platform-specific installation location |
| `--add-launcher` | Secondary launcher per configuration |
| `--file-associations` | Associate with file extensions |
| `--resource-dir` | Customize package resources using platform-specific templates |

For `--app-version`, platforms have their own formatting and version-ordering rules; use a **version accepted on the target OS** and test upgrading from older versions.

For public distribution, consider **code signing, notarization, installation permissions, configuration file protection, and update processes**. `jpackage` does not automatically provide an auto-update system, nor does it guarantee packages will be trusted by OS security filters if unsigned.

## 9. Common Mistakes When Transitioning from Java 14 Guides to Today

| Mistake / Misconception | Why Is It Wrong? | Current Practice |
| --- | --- | --- |
| Still writing `jdk.incubator.jpackage` as a dependency or build step | Name from the Java 14/15 incubating phase | Use `jpackage` from **JDK 16+**, checking the current JDK docs |
| Thinking the tool is still "experimental" in Java 17+ | JEP 392 standardized it in Java 16 | Treat it as an official JDK tool, while testing on each JDK release |
| Thinking `requires jdk.jpackage;` must be added to `module-info.java` | A build tool is not a runtime business dependency | Declare only modules the application needs at runtime |
| Calling `jpackage` directly on `.java` files | The tool packages compiled artifacts | Run `javac`/build first, then `jpackage` |
| Writing `--main-jar input/app.jar` alongside `--input input` | `--main-jar` is generally relative to the input directory | Use `--main-jar app.jar` |
| Using `--main-jar` and `--module` together | Two mutually exclusive main entry specifications | Choose classpath or JPMS |
| Using `--win-console` on Linux/macOS | This flag is Windows-only | Omit it on other OSes |
| Passing `--type exe` on Linux expecting a Windows installer | `jpackage` does not support cross-platform packaging | Build on the target OS |
| Thinking `--type app-image` produces an installer | App image is a self-contained directory/bundle | Use `exe`, `deb`, `pkg`, etc. when an installer is needed |
| Missing dependency JARs or resources in `--input` | Launcher may start but fail with `ClassNotFoundException`/missing files | Package all resources and test the launcher |
| Runtime image missing required JVM modules | App fails when run even though JAR works with full JDK | Check `jlink`, `--add-modules`, `ServiceLoader`, reflection |
| Packaging a Windows console program without seeing stdout | Default GUI launcher may not show a console | Use `--win-console` when CLI/console output is needed |
| Checking only that installer creation succeeded | Does not prove the app starts or has runtime permissions | Test `app-image` and install/uninstall/upgrade flows |
| Assuming bundling a runtime eliminates update needs | The bundled runtime can still have vulnerabilities | Rebuild and distribute new releases when the JDK is patched |

## 10. Exercises with Answers

**Q1.** In which Java version did `jpackage` start as an incubating tool, and in which version did it become official?  
**Answer:** Incubating in **Java 14** (JEP 343), continuing in 15; official/production-ready starting in **Java 16** (JEP 392).

**Q2.** How did the `jpackage` module name change?  
**Answer:** From `jdk.incubator.jpackage` during the incubator phase to `jdk.jpackage` in Java 16. The CLI command name remained `jpackage`.

**Q3.** Do you need to write `requires jdk.jpackage;` in every modular application before packaging?  
**Answer:** No. `jpackage` is a build tool; `module-info.java` describes the application's actual runtime dependencies.

**Q4.** Is `--type app-image` the same as `--type exe`?  
**Answer:** No. `app-image` creates a self-contained directory/bundle; `exe` creates a Windows installer subject to OS and native tool requirements.

**Q5.** Can `jpackage` on Linux create a Windows `msi` file?  
**Answer:** No, `jpackage` does not support cross-OS package generation. Use a Windows build environment.

**Q6.** If `--input input` is used and the JAR is at `input/packaging-demo.jar`, what should `--main-jar` be?  
**Answer:** `--main-jar packaging-demo.jar`, relative to the `input` directory.

**Q7.** For a JPMS application, which options specify the main class?  
**Answer:** `--module-path mods --module com.example.pkgdemo/com.example.pkgdemo.Main`, without combining `--main-jar`.

**Q8.** If `--runtime-image` is not specified, how does `jpackage` handle the Java runtime?  
**Answer:** The tool typically invokes `jlink` to create a runtime image from selected/resolved modules, then bundles it with the application.

**Q9.** Why should you test-run the app image before creating an installer?  
**Answer:** To catch launcher errors, missing classes/modules, JVM configuration issues, file permissions, and unpackaged resources early.

**Q10.** Does packaging with a bundled runtime mean you no longer need to care about Java security patches?  
**Answer:** No. The bundled runtime still needs updating; the application must be rebuilt/repackaged when patches are needed.

## 11. Takeaways and Official References

**Conclusion:** Starting as an **incubating tool in Java 14**, `jpackage` became an **official JDK tool in Java 16**. In practice today, focus on the stabilized workflow: **build JAR/module → `jpackage --type app-image` → test the launcher → build a native installer on the target OS if needed**.

- Do not use the old incubating module name in new projects.
- Do not confuse the `jpackage` tool with the application's business modules.
- Distinguish `app-image` from an installer and remember cross-platform limits.
- Keep the runtime, libraries, and resources up to date; verify the actual package on each OS.

Official sources:

- [OpenJDK JEP 343 — Packaging Tool (Incubator)](https://openjdk.org/jeps/343): history of the incubating tool introduced in JDK 14.
- [OpenJDK JEP 392 — Packaging Tool](https://openjdk.org/jeps/392): promoting the tool to a production-ready feature in JDK 16.
- [Oracle JDK 16 Release Notes](https://www.oracle.com/java/technologies/javase/16-relnote-issues.html): confirming the move from Java 14/15 incubator to official tool and the module rename.
- [Oracle Java SE 21 — The `jpackage` Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jpackage.html): flags `--type`, `--input`, `--main-jar`, `--module`, `--runtime-image`, `--app-image`, and OS options.
- [Oracle Java SE 21 — Packaging Overview](https://docs.oracle.com/en/java/javase/21/jpackage/packaging-overview.html): building app images, creating installers, and the bundled Java runtime.
