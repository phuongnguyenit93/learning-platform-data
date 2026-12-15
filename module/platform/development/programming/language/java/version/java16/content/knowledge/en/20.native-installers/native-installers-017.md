# Diagnosing Missing Dependencies, Early Launcher Exit, and Missing Resources

> **Chapter:** Native Installers  
> **Module:** `JAVA_VERSION_JAVA16` — learn how to package the JDK and Java applications with `jpackage`, then diagnose common distribution failures. This lesson focuses on unpackaged or unloaded dependencies, early launcher exits, and missing resources in application images or native installers.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish application image issues from native installer-specific issues.
- Check for missing JARs, modules, native libraries, and service providers.
- Understand the classpath and module path `jpackage` generates for launchers.
- Verify the main JAR, main class, main module, JVM options, and application arguments.
- Diagnose early launcher exits using logs, console output, and launcher configurations.
- Distinguish resources inside a JAR from files residing in the application image.
- Avoid depending on the working directory when reading external files.
- Use `$APPDIR` to reference resources shipped with the application.
- Inspect the runtime image, required modules, and service binding changes in newer JDKs.
- Establish a verification workflow for application images and installers on target OSes.

## 1. Why Does an App Run in the IDE Yet Fail After Installation?

In an IDE, an application typically runs with a classpath or module path configured by the build tool, a full JDK, the project's working directory, and resources available in the development directory tree. When packaged with `jpackage`, the application moves into an application image with its own launcher and runtime.

Differences that can expose bugs include:

- A dependency JAR exists in the IDE but is absent from `jpackage`'s input directory.
- The launcher targets the wrong main class or module.
- The runtime image lacks a JDK module or provider module required by the application.
- A custom `-cp` option overrides the launcher's default classpath.
- The app reads files with relative paths assuming the working directory is the project root.
- Config files or static resources were omitted from the application image.
- The app uses native libraries but lacks files matching the target OS or architecture.
- A GUI app exits early without a console to show the error.
- The installer was built in one environment yet tested on another OS, permission level, or architecture.

Inspect three layers separately: **packaging inputs**, **application image and launcher**, and **installation environment**. Working in this order narrows down root causes faster.

## 2. Distinguishing Application Images from Native Installers

`jpackage` can produce an application image with `--type app-image` or native installer packages such as EXE/MSI, DEB/RPM, and PKG/DMG.

The application image already contains the launcher, application, and runtime image. It serves as an essential checkpoint before investigating the installer.

| Test Result | Likely Area to Investigate |
| --- | --- |
| Application image fails to start | Dependencies, main class/module, runtime image, launcher config, resources, or native libraries |
| Application image runs fine, installer fails | Installation, permissions, shortcuts, package metadata, signing, or OS tool requirements |
| Runs from terminal but fails from menu | Working directory, environment variables, arguments, JVM options, or user permissions |
| Runs on build machine but fails on clean machine | Non-JDK dependencies, native libraries, OS runtimes, or files missing from package |

Create the application image first:

```bash
jpackage --type app-image --input staging --name ReportDesk --main-jar report-desk.jar --main-class com.example.report.Main --dest build/app-image
```

Test running the launcher inside the application image on the exact OS being distributed. If this step fails, hold off on investigating installation mechanisms of EXE, MSI, DEB, RPM, PKG, or DMG.

Only after the application image runs properly should you create the installer from that image:

```bash
jpackage --type <installer-type-for-host> --name ReportDesk --app-image build/app-image/ReportDesk --dest build/installer
```

Replace `<installer-type-for-host>` with a format matching the build host, such as `msi` or `exe` on Windows, `deb` or `rpm` on Linux, or `pkg` or `dmg` on macOS. `jpackage` builds native packages on the target platform; cross-platform packaging is not supported.

## 3. Checking the Input Directory and JAR Dependencies

For non-modular applications, `--input` points to the directory containing files to place into the application image. `--main-jar` identifies the primary JAR containing the main class. By default, `jpackage` builds a classpath containing paths to every JAR inside the `--input` directory.

Example staging directory:

```text
staging/
  report-desk.jar
  reporting-core.jar
  database-driver.jar
  json-codec.jar
  config/
    app.properties
```

Checks to make:

- The filename in `--main-jar` must match an exact file inside `--input`.
- The main class must exist inside the primary JAR.
- All required dependency JARs must reside inside the input directory.
- Do not miss dependencies added dynamically by build profiles or environment rules.
- Check for JARs with the same name but different versions; avoid packaging the wrong version.
- If native files exist, confirm they are packaged and loadable on the target OS.

If the launcher throws `ClassNotFoundException` or `NoClassDefFoundError`, identify the missing class name, which JAR provides it, and the launcher's actual classpath. A file existing in the image does not guarantee the class loader actually loaded it.

## 4. Being Careful When Overriding Classpath with `--java-options`

`jpackage` automatically constructs a default classpath from JARs in `--input`. If you specify `-cp`, `-classpath`, or `-Djava.class.path` via `--java-options`, your custom setting overrides the default classpath.

Error-prone example:

```bash
jpackage --type app-image --input staging --name ReportDesk --main-jar report-desk.jar --java-options "-cp \$APPDIR/report-desk.jar" --dest build/app-image
```

If `staging` also holds `reporting-core.jar` and `database-driver.jar`, the custom classpath above retains only the primary JAR. The other JARs still appear inside the image yet are no longer on the launcher's classpath.

If custom classpath configuration is genuinely required, list every required JAR and directory explicitly and use the platform's path separator. Without a special requirement, retain the default classpath generated by `jpackage`.

When inspecting an application image, you can examine the launcher config file named `<application-name>.cfg` inside the `app` directory to inspect classpath, arguments, and Java options. This is a `jpackage`-generated config file; use it for diagnostics rather than treating its internal format as a stable API for long-term manual editing.

## 5. Diagnosing Dependencies of Modular Applications

For modular applications, the launcher is configured via `--module-path` and `--module`. The main module must exist on the module path; the module graph must include all dependencies the application uses.

Example:

```bash
jpackage --type app-image --module-path mods --module com.example.report/com.example.report.Main --dest build/app-image
```

If a required module or package is missing, verify:

- Is the main module named accurately and present on the module path?
- Are dependent modules present on the module path?
- Do module descriptors declare `requires` for dependencies?
- Do modules `exports` packages that consumers access?
- Are extra modules loaded only via reflection, plugins, or configuration?
- Are provider modules discovered via `ServiceLoader`?

Use `--add-modules` when additional modules must be included in the runtime image:

```bash
jpackage --type app-image --module-path mods --module com.example.report/com.example.report.Main --add-modules java.logging,java.sql --dest build/app-image
```

Add only modules the application genuinely needs. Avoid adding a broad list to mask unanalyzed dependencies.

For complex JARs/modules, `jdeps` on the build JDK can analyze dependencies. Cross-check static analysis against runtime paths, because reflection, plugins, and service loading can introduce dependencies not fully visible from direct bytecode references.

## 6. Service Provider Notes for JDK 25 and Later

An important change in modern `jpackage`: starting in JDK 25, runtime images created by `jpackage` no longer automatically include service bindings as in earlier releases. If a modular application relies on service provider modules discovered via JPMS, a provider might be absent from the runtime image even though the main module is packaged.

In that case, pass `--bind-services` to `jlink` via `--jlink-options`:

```bash
jpackage --type app-image --module-path mods --module com.example.report/com.example.report.Main --jlink-options --bind-services --dest build/app-image
```

To keep default `jlink` options alongside service binding, explicitly specify all needed options:

```bash
jpackage --type app-image --module-path mods --module com.example.report/com.example.report.Main --jlink-options "--strip-native-commands --strip-debug --no-man-pages --no-header-files --bind-services" --dest build/app-image
```

This change concerns runtime module service binding. If the app does not use provider modules or providers sit on the classpath in JARs, check accordingly:

- For classpath applications, ensure JARs containing providers and `META-INF/services/...` files are in the input and on the classpath.
- For modular applications, check `uses` and `provides` declarations in module descriptors, the module path, and service binding.
- Exercise real code paths invoking `ServiceLoader`; do not judge solely by image creation succeeding.

Do not blindly add `--bind-services` to every application. Use it only when a modular application genuinely needs provider modules linked into the runtime image.

## 7. Checking the Runtime Image and Missing JDK Modules

`jpackage` uses `jlink` to create a runtime image if `--runtime-image` is omitted. The generated runtime is tailored to hold modules needed by the application, not a full JDK.

If the application calls APIs from a JDK module absent from the runtime image, the launcher may fail with `NoClassDefFoundError`, `ClassNotFoundException`, or module initialization errors.

Workflow:

1. Identify the missing JDK API or class from the stack trace.
2. Locate the JDK module containing that API.
3. For modular applications, inspect the module graph and `requires`.
4. If the module must be added explicitly, use `--add-modules`.
5. Rebuild the application image and re-run on the target OS.

Example for an app requiring `java.sql`:

```bash
jpackage --type app-image --input staging --main-jar report-desk.jar --main-class com.example.report.Main --module-path "$JAVA_HOME/jmods" --add-modules java.sql --dest build/app-image
```

If you build a custom runtime with `jlink` and pass it via `--runtime-image`, verify the runtime image was built from a JDK matching the target OS/architecture and contains all required modules. A stripped runtime image cannot automatically gain missing modules merely by editing launcher configs.

## 8. Native Dependencies Differ from JAR Dependencies

Some Java libraries call native code via JNI or similar mechanisms. In such cases, the JAR may be packaged, yet the application still fails with `UnsatisfiedLinkError` because a native library is missing or cannot load.

Check:

- Are `.dll`, `.so`, or `.dylib` files included in the application image?
- Do the files match the target machine's OS and CPU architecture?
- Does the library depend on other shared libraries not yet installed on the target machine?
- Is the native library search path configured properly?
- Is the native library ABI compatible with the application and operating system?

To reference a native directory inside the application image, use the `$APPDIR` macro in JVM options:

```bash
jpackage --type app-image --input staging --name ReportDesk --main-jar report-desk.jar --java-options "-Djava.library.path=\$APPDIR/native" --dest build/app-image
```

Ensure the `native` folder and library files are actually packaged. Setting `java.library.path` only tells the JVM where to look; it does not package files or resolve that library's OS dependencies.

On the target machine, inspect native dependencies using OS tools such as `ldd` on Linux, `otool -L` on macOS, or a DLL dependency checker on Windows. Testing on the exact architecture and OS catches issues absent on the build machine.

## 9. Early Launcher Exit: Verifying the Main Entry Point

A launcher may open and exit immediately if it cannot locate the entry point or initialize the application.

For non-modular applications:

- `--main-jar` must point to a JAR inside the input directory.
- `--main-class` must be the fully qualified name of the class containing `public static void main(String[] args)`.
- The main class must exist in the JAR or on the launcher classpath.
- Verify package names and letter casing.
- If using the manifest to identify the main class, confirm the manifest has the exact value.

For modular applications:

- `--module` must specify the exact module name.
- The main class must reside in that module, unless the entry point is defined in the descriptor.
- The module path must contain the main module and dependencies.
- Never pass both `--module` and `--main-jar` together.

Example JAR launcher declaration:

```bash
jpackage --type app-image --input staging --name ReportDesk --main-jar report-desk.jar --main-class com.example.report.Main --dest build/app-image
```

If the generated launcher starts without entering `main`, run the JAR directly with the matching JDK to compare:

```bash
java -cp "staging/*" com.example.report.Main
```

If the standard `java` command also fails, fix the application or dependencies first. If that command works yet the image launcher fails, focus on classpath configuration, runtime image, JVM options, and launcher configuration.

## 10. Early Launcher Exit Without Visible Errors

A GUI application launched from a shortcut or OS menu may have no console window. Initialization errors, exceptions, or `stderr` logs may never appear to the user.

Diagnostic methods:

- On Linux, run the launcher from a terminal to observe `stdout`/`stderr`.
- On macOS, run the application's executable from Terminal to observe output; opening the bundle in Finder may not provide an interactive console.
- On Windows, build a console launcher in debug builds with `--win-console`. This option is Windows-specific.
- Add startup logging to a user-writable location.
- Log full exceptions and root causes rather than just a single line like `"startup failed"`.

Example creating a Windows console application image:

```powershell
jpackage --type app-image --input staging --name ReportDesk --main-jar report-desk.jar --main-class com.example.report.Main --win-console --dest build/app-image-debug
```

You do not need to ship production GUI builds with a console unless design requires it. Maintain a separate debug configuration to aid diagnostics.

## 11. Checking Launcher Arguments and JVM Options

The launcher may start yet exit early due to malformed arguments or JVM options.

`jpackage` supports:

- `--arguments`: default arguments passed to the main class when users provide none.
- `--java-options`: options passed to the JVM when the launcher starts.
- `--add-launcher`: create secondary launchers with different settings.

Example:

```bash
jpackage --type app-image --input staging --name ReportDesk --main-jar report-desk.jar --main-class com.example.report.Main --arguments "--mode desktop" --java-options "-Xms128m" --dest build/app-image
```

If the launcher needs a config file shipped inside the application image, reference it using `$APPDIR` in a JVM property. The file must be placed in the input directory:

```bash
jpackage --type app-image --input staging --name ReportDesk --main-jar report-desk.jar --main-class com.example.report.Main --java-options "-Dapp.config=\$APPDIR/config/app.properties" --dest build/app-image
```

In POSIX shells, escape `$` so the shell does not expand the variable before `jpackage` processes the macro. Check `--help` of the active JDK and quoting rules on Windows/macOS/Linux shells.

If the application exits early after receiving arguments, inspect the contents of `app-name.cfg` and compare with the packaging command. This config file is useful for diagnosing arguments and Java options used by the launcher.

## 12. Missing Resources: Distinguishing JAR Resources from External Files

Two resource categories are commonly confused:

1. **Classpath/module resources:** files packaged inside a JAR or module and accessed via class loader/module.
2. **Filesystem resources:** config files, certificates, data, templates, or user files residing outside the JAR.

Loading approaches differ between the two.

### 12.1. Resources Inside the JAR

If a resource resides inside the JAR, use a class loader or matching class to read it:

```java
try (var input = ReportApplication.class
        .getResourceAsStream("/config/default.properties")) {

    if (input == null) {
        throw new IllegalStateException(
                "Missing classpath resource: /config/default.properties"
        );
    }

    var properties = new java.util.Properties();
    properties.load(input);
}
```

The resource path must exactly match the entry inside the JAR. Verify with `jar tf report-desk.jar` and check case sensitivity. Never use `new File("config/default.properties")` to read a resource packaged inside a JAR.

### 12.2. Files Outside the JAR

If the application needs mutable configuration files, package them with the application image or provide paths via launcher configuration.

Do not rely on the current working directory:

```java
Path config = Path.of("config", "app.properties");
```

Relative paths above may work in an IDE yet fail when users open the app from the Start Menu, desktop shortcut, Finder, or Linux menus. The working directory is not guaranteed by launchers.

Use an absolute path passed into the application:

```java
String configValue = System.getProperty("app.config");

if (configValue == null || configValue.isBlank()) {
    throw new IllegalStateException("Missing app.config system property");
}

Path configPath = Path.of(configValue);

if (!Files.isRegularFile(configPath)) {
    throw new IllegalStateException(
            "Configuration file does not exist: " + configPath
    );
}
```

If the file travels with the image, pass the path using `$APPDIR` as shown earlier. If the file is user-editable data, store it inside user configuration or data directories rather than writing into an installation folder that may be read-only or require admin privileges.

## 13. Distinguishing `--resource-dir` from Application Resources

`--resource-dir` overrides `jpackage`'s own packaging resources, such as icons, launcher properties, or installer templates. It does not automatically add config files or images loaded by application code at runtime.

To add files to the application payload:

- Place JARs and files to package inside `--input`.
- Or use `--app-content` to add files/folders to the application payload.
- For resources inside JARs, confirm entries are packaged into the JAR.
- For files outside JARs, verify exact placement in the image and pass appropriate runtime paths.

Example adding a content directory:

```bash
jpackage --type app-image --input staging --name ReportDesk --main-jar report-desk.jar --app-content extra-data --dest build/app-image
```

After generating the image, confirm actual files exist at the expected paths. Do not infer from `jpackage` succeeding that all runtime resources are accurately referenced by application code.

## 14. Verifying the Application Image Before Installing

The application image lets you verify the launcher, classpath, runtime, and resources without bringing the installer into the investigation.

Checklist:

- [ ] Launcher exists inside the image directory.
- [ ] Main JAR or module exists in the image.
- [ ] Dependency JARs are packaged and on the classpath.
- [ ] Module path and required modules are configured properly.
- [ ] Runtime image contains all necessary JDK modules.
- [ ] Service providers are packaged appropriately for the application type.
- [ ] Native libraries match OS and architecture.
- [ ] JAR resources are readable via class loader.
- [ ] Files outside JAR exist and runtime paths are accurate.
- [ ] Arguments and JVM options are accurate.
- [ ] Launcher starts from terminal or debug console.

Then test the installer on a clean test machine without a development JDK or accidentally pre-installed dependencies. This uncovers reliance on build machine environment state.

## 15. Differences Between Build Machine and Target Machine

A package may run on the build machine yet fail on user machines due to environmental differences:

| Difference | Possible Symptom | How to Verify |
| --- | --- | --- |
| OS or CPU architecture | Native library fails to load | Build and test on exact OS/architecture |
| Native runtime dependency | Missing DLL/shared library | Check native dependencies on a clean machine |
| Directory permissions | Cannot read/write config or logs | Use user data directories and check ACLs/permissions |
| Environment variables | Missing files or executables | Avoid relying on `PATH` and build-machine-only variables |
| Working directory | Relative files not found | Use classpath resources or paths from `APPDIR`/config |
| Build JDK differs from runtime JDK | Different modules or runtime behavior | Document packaging JDK and test the image |
| Service providers | Provider not found | Verify service binding and `jlink` configuration |
| Native installation | Broken shortcuts or package metadata | Test installer on a host of the same platform |

`jpackage` packages the Java runtime and application payload per configuration. It does not automatically bundle every OS library, driver, database server, external executable, or service the app depends on.

For Linux packages, OS package dependencies can be declared with options like `--linux-package-deps`. On Windows and macOS, verify native runtime requirements, signing, and platform system libraries.

## 16. Symptom-Based Diagnostic Workflows

### Missing Class or JAR

1. Read the exception to obtain the class name.
2. Identify the JAR containing that class.
3. Check the JAR is inside `--input`.
4. Check the launcher classpath includes that JAR.
5. If `-cp` was set manually via `--java-options`, check whether it overwrote the default classpath.
6. Rebuild the app image and test on a clean machine.

### Missing Module or Provider

1. Identify the module containing the API or provider.
2. Check the module graph and module path.
3. Add `--add-modules` where needed.
4. If a modular service provider is absent from the runtime image on JDK 25+, check `--jlink-options --bind-services`.
5. Re-run the real feature using that provider.

### Launcher Exits Immediately

1. Run the launcher from terminal or build a Windows console launcher to see errors.
2. Verify main JAR, main class, or main module.
3. Verify arguments and JVM options.
4. Inspect the launcher config file generated by `jpackage`.
5. Check startup logs and the very first exception.
6. Compare with running `java` directly on the same JDK.

### Resource Not Found

1. Determine whether the resource lives in the JAR or on the filesystem.
2. If in the JAR, inspect entries with `jar tf` and use `getResourceAsStream`.
3. If an external file, confirm it is packaged.
4. Never rely on the working directory.
5. Use `$APPDIR` or an absolute configuration path.
6. Check case sensitivity and file read permissions.

### Installer Behaves Differently from Application Image

1. Confirm the application image already runs successfully.
2. Install the package on a clean test machine.
3. Verify install paths, shortcuts, and permissions.
4. Check OS native and package dependencies.
5. Collect launcher and OS logs to distinguish installation bugs from application bugs.

## 17. Common Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `ClassNotFoundException` | Missing JAR or wrong classpath | Check input and launcher classpath |
| `NoClassDefFoundError` | Dependency present at compile time but missing at runtime, or class init failed | Read root cause and inspect runtime dependencies |
| `FindException` or `ModuleNotFoundException` | Module absent from module path/runtime image | Check `--module-path`, `--module`, `--add-modules` |
| `ServiceConfigurationError` or missing provider | Missing provider JAR/module or service binding | Check `META-INF/services`, `uses`/`provides`, `--bind-services` |
| `UnsatisfiedLinkError` | Native library missing, wrong architecture, or missing OS dependency | Check native files and shared-library dependencies |
| Launcher exits silently | GUI launcher lacks console or logging not configured | Run from terminal, use `--win-console` on Windows, write startup logs |
| Main class not found | Wrong `--main-class`, `--main-jar`, or module entry point | Check launcher config |
| `FileNotFoundException` | Relative path or file absent from image | Use resource API or absolute path |
| Resource returns `null` | Wrong resource name, case mismatch, or JAR lacks entry | Check with `jar tf` and class loader |
| Works in IDE yet fails after install | IDE supplies different dependencies, env vars, or working dir | Test app image and clean machine |
| Image runs yet installer fails | Package, permission, shortcut, or native toolchain issue | Investigate installer separately on target OS |

Do not read only the outermost message. Trace the first exception, root cause, and paths or modules cited in the stack trace.

## 18. Self-Practice Exercises

### Exercise 1: Missing Dependency After Installation

An application runs in the IDE yet throws `ClassNotFoundException` after packaging. The dependency JAR exists in the build directory, yet is absent from `--input`. Where must the fix happen?

**Answer:** Place the dependency JAR into `jpackage`'s input directory or update packaging configuration so it gets included in the application image. Then confirm the launcher classpath includes that JAR.

### Exercise 2: Custom Classpath

A `jpackage` command passes `--java-options "-cp $APPDIR/report-desk.jar"` while `input` contains two more dependency JARs. Why might the application fail?

**Answer:** The custom classpath overrides the default classpath generated by `jpackage` from JARs in input. Remove the classpath option if unnecessary, or explicitly list every required JAR and directory.

### Exercise 3: Service Provider Vanished on Newer JDK

A modular app uses `ServiceLoader` and ran fine with an older runtime image, yet the provider module is no longer found after packaging with JDK 25+. What should you check?

**Answer:** Inspect the provider module and service binding inside the runtime image. If the app needs service provider modules linked, pass `--bind-services` via `--jlink-options`, then re-test the `ServiceLoader` feature.

### Exercise 4: Launcher Exits When Opened from Shortcut

An application runs from a terminal yet exits silently when launched from a Windows shortcut. What is the right diagnostic approach?

**Answer:** Build a debug application image with `--win-console` to inspect errors, verify arguments/JVM options, and write startup logs to a user-writable directory. Never assume shortcuts share the terminal's working directory.

### Exercise 5: Configuration File Not Found

An app reads `config/app.properties` using a relative path. In the IDE the file exists, yet after installation it is not found. How should reading be changed?

**Answer:** If the file is an immutable resource in the JAR, use `getResourceAsStream`. If it is an external file shipped with the image, package it and pass a path based on `$APPDIR` or an absolute config path. If user-editable, store it in user data/config directories.

## Key Takeaways

When a `jpackage` application fails after installation, check the application image first before investigating the native installer. For classpath apps, `jpackage` builds a default classpath from JARs in `--input`; setting `-cp` via `--java-options` overrides that configuration. For modular apps, check the module graph, `--add-modules`, and service binding, especially the change in JDK 25. When a launcher exits early, verify the main entry point, arguments, JVM options, and run from terminal or a debug console. For resources, distinguish JAR resources from external files; never rely on the working directory and use `$APPDIR` for files shipped with the application image. Always test application images and installers on OSes, architectures, and environments resembling user machines.

## References

- [JEP 392 — Packaging Tool](https://openjdk.org/jeps/392).
- [The jpackage Command — Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jpackage.html).
- [The jpackage Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html).
- [Packaging Overview — Java SE 26](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html).
- [Support Application Requirements — Java SE 16](https://docs.oracle.com/en/java/javase/16/jpackage/support-application-features.html).
- [Packaging Tool User's Guide — Java SE 26](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-tool-user-guide.pdf).
