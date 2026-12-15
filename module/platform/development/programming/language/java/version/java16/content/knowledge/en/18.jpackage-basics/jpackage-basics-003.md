# jpackage Inputs and Application Build Responsibilities Before Packaging

`jpackage` takes an **already-built** Java application along with its required resources and produces an application image or native installer. The tool does not replace Maven, Gradle, `javac`, or your project's build pipeline: it does not compile source code, does not resolve dependencies from repositories automatically, and does not decide which business resources must be included in the application.

Before packaging, the development team must produce complete JARs or modules, prepare dependencies, resources, default configuration, and determine the application entry point. For non-modular applications, the `--input` directory serves as a staging area containing the files to be packaged; for modular applications, built modules must be ready on `--module-path`. `jpackage` then uses these inputs to generate the launcher, runtime, and package according to the chosen options.

This lesson belongs to the **jpackage Basics** chapter of the **JAVA_VERSION_JAVA16** module. The content uses the official packaging workflow from Java 16 and options still supported on modern JDKs. The goal is to clearly separate application build responsibilities from packaging responsibilities, avoiding passing source code or an unprepared build directory into `jpackage`.

## 1. What Does jpackage Do and Not Do?

`jpackage` takes a prepared Java application and either a Java runtime image or information to create a runtime. The tool produces an application image with a launcher and required dependencies; from there, it can produce native packages such as MSI, EXE, PKG, DMG, DEB, or RPM.

| Task | Responsible Tool or Party |
| --- | --- |
| Compile `.java` into `.class` | `javac` or build tool |
| Run unit tests, integration tests, static analysis | Maven, Gradle, and testing tools |
| Resolve dependencies from repositories | Maven, Gradle, or build system |
| Package classes and resources into a JAR | `jar` or build tool |
| Generate module output and `module-info.class` | `javac` or build tool |
| Prepare dependencies, resources, configs, and native libraries | Build pipeline and application team |
| Create runtime image from JDK modules | `jlink`; `jpackage` can invoke this tool |
| Create launcher, application image, and installer | `jpackage` |
| Sign, test installation, and publish package | Platform-specific release pipeline |

`jpackage` does not download dependencies from Maven Central on its own, does not run tests in place of a build tool, and does not compile source code. If a JAR is missing libraries or resources, packaging may still produce an artifact, but the application may fail at startup or when executing features that need the missing components.

General workflow:

```mermaid
flowchart TD
    A["Source code and build configuration"] --> B["Maven / Gradle / javac"]
    B --> C["Compile and test"]
    C --> D["Built JAR or module"]
    D --> E["Prepare staging: dependencies, resources, config"]
    E --> F["Verify inputs and entry point"]
    F --> G["jpackage"]
    G --> H["Application image"]
    H --> I["Test launcher and runtime"]
    I --> J["Native installer or distribution artifact"]
```

With the direct installer creation workflow, `jpackage` can perform the application image step within the same command. Regardless of which approach you choose, application preparation must be completed before packaging.

## 2. Identifying Inputs by Application Type

There are two main ways to specify an application:

| Application Type | Primary Input | Entry Point Option |
| --- | --- | --- |
| Non-modular, runs on classpath | Directory of application files via `--input` | `--main-jar` and optional `--main-class` |
| Modular, runs on module path | Built modules via `--module-path` | `--module moduleName/mainClass` |

Do not use `--main-jar` and `--module` together in the same packaging run. These are two distinct ways of specifying the application entry point.

In addition to executable files, inputs may also need:

- Runtime dependency JARs.
- Resources outside the JAR, such as templates, static data files, or public certificates.
- Default configuration that must ship with the application.
- Native libraries matching the target operating system and architecture.
- Icon, license, metadata, and properties files used to configure the launcher or installer.

These components must be produced or collected by the build/release pipeline. `jpackage` only packages what is specified; the tool does not know which files in the repository are needed at runtime.

## 3. Preparing Non-Modular Inputs with --input

For non-modular applications, `--input` points to a directory containing the files to include in the application image. All files in the input directory are packaged into the application payload.

Example staging structure:

```text
build/
  jpackage-input/
    inventory.jar
    jackson-core.jar
    jackson-databind.jar
    config/
      application.properties
    templates/
      invoice.html
```

Packaging:

```powershell
jpackage --type app-image --name Inventory --input build\jpackage-input --main-jar inventory.jar --main-class com.example.inventory.Main --dest build\packages
```

Key points to remember:

- `--input` is a prepared staging directory, not the source code directory.
- `--main-jar` is the name or relative path from the input directory to the JAR containing the entry point.
- Both the main JAR and dependency JARs must be present in input.
- All files in input are packaged, including non-JAR files.
- JARs in input are added to the launcher's default classpath.

`--main-class` is the fully qualified name of the class containing `public static void main(String[] args)`. If the main JAR's manifest already declares `Main-Class`, this option can be omitted; declaring it explicitly makes the packaging command easier to read and keeps the entry point under clear control.

Do not point `--input` to an overly broad directory such as the entire repository or a shared top-level build directory. Test reports, source code, logs, temporary files, or secrets could accidentally be included in the package.

## 4. Role of the Main JAR and Dependency JARs

In a non-modular application:

- The main JAR contains the main class and typically the application's classes and resources.
- Dependency JARs contain libraries that the application needs at runtime.
- `--main-jar` identifies the main JAR.
- The default launcher classpath generated by `jpackage` includes the JARs in the `--input` directory.

Example:

```text
jpackage-input/
  inventory.jar
  jackson-core.jar
  jackson-databind.jar
  slf4j-api.jar
```

With this structure, you can specify:

```powershell
jpackage --name Inventory --input build\jpackage-input --main-jar inventory.jar --main-class com.example.inventory.Main --type app-image
```

Do not place dependencies inside a subdirectory such as `lib` and assume the launcher will automatically add all nested JARs to the classpath. The safe approach for the default classpath is to place runtime JARs directly inside the input directory, or explicitly configure the launcher classpath according to the documentation.

If you use `--java-options` to override the classpath with `-cp`, `-classpath`, or `-Djava.class.path`, the default classpath will be replaced. In that case, you must include every required JAR in the new classpath. Example in a Unix shell:

```bash
jpackage --name Inventory --input build/jpackage-input --main-jar inventory.jar --java-options "-cp \$APPDIR/inventory.jar:\$APPDIR/jackson-core.jar:\$APPDIR/jackson-databind.jar"
```

Only override the classpath when there is a clear reason. If a custom classpath layout is not needed, let `jpackage` generate the default classpath from the JARs in input.

## 5. Resources Inside the JAR vs. External Resource Files

The build pipeline needs to decide which resources are packaged inside the JAR and which are placed as separate files in the application payload.

### Resources Inside the JAR

Resources such as shared templates, default images, or non-sensitive properties files can be placed in the project's resources directory and packaged into the JAR by the build tool.

Example reading a resource from the classpath:

```java
try (var input = Main.class.getResourceAsStream("/templates/invoice.html")) {
    if (input == null) {
        throw new IllegalStateException("Missing invoice template");
    }
    // Read and process the template content.
}
```

When resources reside inside a JAR on the classpath or module path, reading them via Java's resource API makes the application less dependent on disk file locations.

### Files Outside the JAR

Configuration files or data that may need editing after installation should generally stay outside the JAR and be included in the application payload via `--input` or `--app-content`.

Example adding external resource directories:

```powershell
jpackage --type app-image --name Inventory --input build\jpackage-input --main-jar inventory.jar --app-content build\release-assets\templates,build\release-assets\defaults --dest build\packages
```

`--app-content` lets you add additional files or directories to the payload. These files are packaged, though they do not automatically become part of the classpath. The application must know how to locate and read them; paths can be configured through JVM options or appropriate launcher settings.

In the launcher, the `$APPDIR` token can be used to reference the application directory. When passing the token through a shell, escape it according to the shell's syntax so the shell does not expand the variable before `jpackage` receives the value.

## 6. Configuration: Default Files, Environment Files, and Secrets

The build pipeline should distinguish three categories of data:

| Category | Examples | How to Handle |
| --- | --- | --- |
| Non-sensitive default configuration | Theme name, default locale, templates | Can be packaged inside the JAR or application payload |
| Environment configuration | Service URLs, data paths, log levels | Load from external files, environment variables, or deployment parameters |
| Secrets | Passwords, tokens, private keys, production credentials | Supply via a secret manager or environment security mechanism; do not embed in JAR/package |

Do not place secrets into the JAR, the input directory, or properties files used to build the package. Packaged artifacts can be extracted and inspected; placing credentials inside a package provides no security boundary.

If the application needs configuration files outside the JAR, standardize the search paths and environment-override behavior. Do not assume the launcher's working directory is always the application's installation directory.

## 7. Preparing Modular Applications

For modular applications, the build pipeline must produce compiled modules, including `module-info.class`. Modules can be packaged as modular JARs or placed in a module output directory.

Example structure:

```text
build/
  mods/
    com.example.inventory/
      module-info.class
      com/
        example/
          inventory/
            Main.class
```

Packaging:

```powershell
jpackage --type app-image --name Inventory --module-path build\mods --module com.example.inventory/com.example.inventory.Main --dest build\packages
```

Build pipeline responsibilities:

- Compile modules with valid module descriptors.
- Place dependent modules on the module path.
- Ensure the module name and main class are accurate.
- Confirm that required module dependencies are available for packaging.
- Identify extra JDK modules if the application needs modules not pulled in by the dependency graph.

For modular applications, `jpackage` uses the main module and its transitive dependencies to create the runtime. Additional modules can be specified with `--add-modules`. If a module dependency is missing or the module descriptor is declared incorrectly, runtime generation may fail before the application image is created.

Do not use `--main-jar` to specify a modular JAR instead of `--module`. For modular applications, use `--module-path` and `--module` to preserve the module model properly.

## 8. Building the Application Before Calling jpackage

### Manual Build with javac and jar

For small applications without Maven or Gradle, you can compile and create an executable JAR first:

```powershell
New-Item -ItemType Directory -Force build\classes, build\jpackage-input | Out-Null
javac -d build\classes src\com\example\Main.java
jar --create --file build\jpackage-input\demo.jar --main-class com.example.Main -C build\classes .
```

After the JAR is built, package it:

```powershell
jpackage --type app-image --name Demo --input build\jpackage-input --main-jar demo.jar --dest build\packages
```

This example assumes the application has no dependencies outside the JDK and no extra resources. If it has dependencies, you must build or collect the runtime JARs and place them in the input directory.

### Building with Maven

Maven is responsible for compiling, testing, and packaging the application. Example:

```powershell
mvn clean verify
```

After the build succeeds, create a staging directory and copy the main JAR along with runtime dependencies into it. Example using the Maven Dependency Plugin to copy runtime dependencies:

```powershell
New-Item -ItemType Directory -Force target\jpackage-input | Out-Null
Copy-Item target\inventory.jar target\jpackage-input\
mvn dependency:copy-dependencies -DincludeScope=runtime -DoutputDirectory=target\jpackage-input
```

Then:

```powershell
jpackage --type app-image --name Inventory --input target\jpackage-input --main-jar inventory.jar --main-class com.example.inventory.Main --dest target\packages
```

The main JAR name must match the actual artifact Maven produces. You can fix the name using `finalName` configuration or pick up the exact build output file in the pipeline; do not copy an assumed name if the project names its JAR differently.

`mvn clean verify` executes build and test phases up through `verify`. The `dependency:copy-dependencies` goal prepares runtime dependencies in staging. If the project uses a shaded/fat JAR, check whether dependencies are already bundled into the main JAR to avoid duplicating JARs.

### Building with Gradle

With the Gradle Application Plugin, the `installDist` task creates a distribution containing launcher scripts and a runtime library directory. Example:

```powershell
.\gradlew clean test installDist
```

The `build\install\inventory\lib` directory typically contains the application JAR and dependencies. You can use this directory as input for a non-modular application:

```powershell
jpackage --type app-image --name Inventory --input build\install\inventory\lib --main-jar inventory.jar --main-class com.example.inventory.Main --dest build\packages
```

The JAR name and distribution structure depend on the Gradle configuration. Inspect the actual artifacts generated by `installDist` before writing the packaging command. If the application has files outside the JAR, add them to the payload via `--app-content` or an appropriate staging directory.

Maven and Gradle are examples of build tools; `jpackage` does not require any specific framework. Any process that produces complete JARs/modules, dependencies, and resources can serve as input.

## 9. Preparing Native Dependencies and Platform-Specific Resources

Applications may use JNI, Java Native Access, or vendor-supplied native libraries. Files such as `.dll`, `.so`, and `.dylib` depend on the operating system, CPU architecture, and ABI.

The build pipeline must:

- Select the correct native binaries for the target platform.
- Place required binaries into the application payload or a distribution location supported by the application.
- Configure appropriate library loading paths.
- Verify indirect native dependencies of those binaries.
- Test on a machine or runner matching the target platform.

`jpackage` does not compile C/C++ and does not automatically convert a DLL into a Linux library. A JAR may be shared across multiple platforms, but native libraries must be supplied separately for each platform.

## 10. Choosing a Matching JDK and Bytecode Version

`jpackage` is a JDK tool. The build machine needs a JDK containing `jpackage` and the required runtime image tools; having only a JRE or runtime image is not sufficient for packaging.

When building the application, ensure:

- The bytecode version and APIs used by the application are compatible with the runtime to be packaged.
- The JDK used to generate the runtime meets the application's version requirements.
- Compiled dependencies do not require a Java version higher than the target runtime.
- The JDK modules needed by the application are present in the runtime image.

For example, if the application needs to run on Java 17, build the code with `--release 17` or the equivalent Maven/Gradle configuration. The `--release` option controls the target API and bytecode during compilation; it does **not** force `jpackage` to create a Java 17 runtime. If you run `jpackage` from JDK 25 without passing a custom runtime, the bundled runtime will be based on JDK 25. To distribute a Java 17 runtime, use JDK 17 to create the runtime/application image, or build a Java 17 runtime yourself with the corresponding toolset and pass it via `--runtime-image`.

If a custom runtime is required, the build pipeline can invoke `jlink` separately and pass the image into `jpackage` using `--runtime-image`. Otherwise, `jpackage` invokes `jlink` itself based on the provided modules and options.

One detail to check on modern JDKs: starting in JDK 25, runtime images created by `jpackage` do not automatically include service bindings. If the application uses `ServiceLoader` and needs providers discovered via service binding, consider adding `--bind-services` through `--jlink-options`, then test the providers on the packaged runtime. Not every application needs this option.

## 11. jpackage Options Directly Related to Inputs

| Option | Responsibility or Meaning |
| --- | --- |
| `--input` | Staging directory containing non-modular files to package; all files inside are added to the payload |
| `--main-jar` | Main JAR, relative path from the input directory |
| `--main-class` | Main class; can be omitted if the JAR manifest already defines it |
| `--module-path` | Location containing built modules |
| `--module` | Main module and optional main class |
| `--app-content` | Additional files/directories to include in the application payload |
| `--runtime-image` | Pre-built runtime image to use instead of a jpackage-generated runtime |
| `--add-modules` | JDK or additional modules to include in the runtime |
| `--java-options` | JVM options used when the launcher runs |
| `--arguments` | Default arguments passed to the application |

Launcher options do not replace build tasks. For example, `--java-options` does not automatically add dependency JARs to the application; `--arguments` does not create configuration files; `--module-path` does not compile source code into modules.

## 12. Checking the Staging Directory Before Packaging

Before calling `jpackage`, verify inputs against a checklist:

- [ ] Build is complete and required tests have passed.
- [ ] Main JAR or main module exists at the expected path.
- [ ] Main class or main module is specified accurately.
- [ ] Runtime dependencies are complete and at the right versions.
- [ ] Required resources are packaged inside the JAR or application payload.
- [ ] No test reports, logs, source code, temporary files, or secrets exist in staging.
- [ ] Native libraries match the target platform and architecture.
- [ ] Default configuration and release metadata are ready.
- [ ] The JDK used for packaging has a version compatible with the application.

You can manually inspect files in staging with:

```powershell
Get-ChildItem -File build\jpackage-input
```

Then test running the application from the prepared artifacts themselves before packaging. For non-modular apps, test with the appropriate `java -cp` or `java -jar` command; for modular apps, run with the module path and main module. This helps separate build/dependency errors from packaging errors.

## 13. Testing the Application Image After Packaging

After `jpackage --type app-image` finishes:

1. Run the generated launcher; do not just re-run the JAR using a JDK installed on the build machine.
2. Verify the main screen or startup behavior.
3. Verify resources, configuration files, logging, and data write paths.
4. Verify all runtime dependencies and native libraries.
5. Verify default arguments and JVM options.
6. Test in a clean environment configured similarly to a user's machine.

If the launcher runs fine on the development machine but fails on a clean machine, check for missing dependencies, unpackaged files outside the JAR, native libraries built for the wrong platform, or configuration relying on the working directory.

## 14. Common Errors When Preparing Inputs

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `jpackage` cannot find the main JAR | `--main-jar` has the wrong name or is not relative to input | Check staging directory and path |
| Launcher reports `ClassNotFoundException` | Missing dependency JAR or classpath was overridden | Place runtime JARs in input or configure full classpath |
| `NoClassDefFoundError` at runtime | Dependency present in build/test but missing from package | Collect runtime dependencies, not just compile/test dependencies |
| Resource not found | Resource not packaged or code uses wrong file path | Package resource inside JAR or app payload and use appropriate lookup method |
| Module resolution fails | Missing module, wrong module name, or wrong module path | Check module output, descriptor, and dependency graph |
| Native library error | Missing or mismatched binary for OS/CPU | Build/copy native dependencies separately for the target platform |
| Configuration not found after install | Application depends on build machine working directory | Use explicit config paths and separate user data from payload |
| Package contains unnecessary files | Overly broad input directory used | Create a dedicated staging directory containing only required runtime files |

## 15. Sample Workflow for a Release Pipeline

A release pipeline can be divided into stages:

| Stage | Expected Output | Verification |
| --- | --- | --- |
| Build | JAR or modules | Compile, test, static analysis |
| Assemble | Runtime dependencies and resources | Check dependency graph, resources, native files |
| Stage | Input directory or module path | No missing files, no secrets or extra files |
| Package | Application image or installer | `jpackage` succeeds |
| Verify | Runnable artifact | Test launcher, runtime, config, and native dependencies |
| Release | Verified package | Version, checksum, sign, and store artifact |

For multiple platforms, each job needs separate staging and packaging per OS/CPU. Do not reuse a Windows runtime or native library for macOS/Linux. Bytecode JARs can be reused if they contain no platform-dependent components, but runtime images and native packages must match the target system.

## Key Takeaways

**Build tools produce the compiled application; `jpackage` packages that application.** Before running `jpackage`, you must prepare JARs or modules, runtime dependencies, resources, configuration, and any required native libraries. For non-modular apps, `--input` is the staging directory and `--main-jar` points relatively to the main JAR; JARs in input are placed on the default classpath. For modular apps, use built modules on `--module-path` and specify the entry point with `--module`. Inspect the staging directory and test-run the application image before releasing an installer.

## References

- [Oracle Java SE 26 — Packaging Overview](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html)
- [Oracle Java SE 26 — The jpackage Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html)
- [Oracle Java SE 25 — Support Application Requirements](https://docs.oracle.com/en/java/javase/25/jpackage/support-application-features.html)
- [Oracle Java SE 26 — The javac Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html)
- [Oracle Java SE 26 — The jar Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jar.html)
- [JEP 392 — Packaging Tool](https://openjdk.org/jeps/392)
