# Preparing a Clean Input Directory Containing Only Required JARs, Dependencies, and Resources

For non-modular Java applications, `jpackage` receives its input directory via `--input`. The tool copies the contents of this directory into the application image and uses the JARs in input to construct the launcher's classpath. Therefore, the input directory should be a **dedicated staging directory** containing only the application JARs, dependencies needed at runtime, and resources the application truly needs when running.

Do not point `--input` to the entire repository or a shared `target` or `build` directory. Those directories may contain source code, test files, logs, reports, old artifacts, secrets, and temporary files. A clean staging directory keeps packages smaller, avoids leaking data, and makes packaging results reproducible.

This lesson belongs to the **jpackage Basics** chapter of the **JAVA_VERSION_JAVA16** module. The content focuses on preparing inputs for non-modular applications according to the official packaging behavior from Java 16 and still applies on modern JDKs. For modular applications, prepare the module path and entry point using `--module-path`/`--module`; `--input` in this lesson applies to the classpath workflow.

## 1. What Role Does the Input Directory Play?

`--input` accepts the path to a directory containing the files to be packaged for the application. Files in this directory are placed into the application image payload. In the non-modular workflow:

- `--main-jar` specifies the main JAR, as a relative path from the input directory.
- Runtime dependency JARs placed directly inside input are added to the launcher's default classpath.
- Other files such as default configuration, templates, or static data are packaged with the application, but do not automatically become part of the classpath.
- `--main-class` specifies the class with the `main` method if the main JAR's manifest does not declare it or if you want to make the entry point explicit.

Example:

```powershell
jpackage --type app-image --name Inventory --input build\jpackage-input --main-jar inventory.jar --main-class com.example.inventory.Main --dest build\packages
```

In this command, `build\jpackage-input` is the staging directory. The main JAR and dependencies must be present there before running `jpackage`.

## 2. How Should the Staging Directory Be Structured?

A clean structure for a non-modular application might look like:

```text
build/
  jpackage-input/
    inventory.jar
    jackson-core.jar
    jackson-databind.jar
    slf4j-api.jar
    config/
      application-defaults.properties
    templates/
      invoice.html
  packages/
```

Where:

| Component | Included Because |
| --- | --- |
| `inventory.jar` | Contains application classes and entry point |
| `jackson-core.jar`, `jackson-databind.jar`, `slf4j-api.jar` | Dependencies needed at runtime |
| `config/application-defaults.properties` | Non-sensitive default configuration, if the app reads files outside the JAR |
| `templates/invoice.html` | Template read by the app as a file outside the JAR |

Dependency JARs are placed directly in the root of input so they match the launcher's default classpath. Subdirectories can be used to hold resources outside the JAR; the application must locate and read those files using appropriate paths.

Not every application must have all of the directories above. Only create the components the application actually uses. If templates and properties are already packaged inside the JAR, there is no need to copy extra copies outside the JAR.

## 3. Include Only Dependencies Needed at Runtime

Not every dependency present during the build needs to be distributed to users. The staging directory should contain dependencies required when the application runs:

| Dependency Type | Include in Input? | Reason |
| --- | :---: | --- |
| Runtime dependency | Yes | Needed by the application during execution |
| Compile-only dependency | Usually no | Needed only to compile, not present at runtime |
| Test dependency | No | Only serves testing |
| Annotation processor | No | Only runs during compilation |
| Build tools, Maven/Gradle plugins | No | Not an application dependency |
| Main application JAR | Yes | Contains application code and entry point |

For example, if the application uses JUnit for testing, JUnit should not appear in the runtime package just because it exists in the project's dependency cache. Use the build tool's dependency scope configuration to collect runtime dependencies.

With Maven, `dependency:copy-dependencies` with `includeScope=runtime` can copy compile and runtime dependencies into staging. With Gradle, collect dependencies from `runtimeClasspath`. Do not copy the entire Maven or Gradle cache directory because caches contain many versions and unrelated libraries.

## 4. Avoiding Duplicate JARs and Wrong Dependency Versions

A common mistake is having multiple versions of the same library in staging:

```text
jpackage-input/
  jackson-databind-2.15.jar
  jackson-databind-2.17.jar
  inventory.jar
```

If multiple JARs contain the same classes, class loading results can depend on classpath ordering and cause hard-to-reproduce errors. Before packaging:

- Choose a single dependency version according to the dependency graph resolved by the build tool.
- Do not copy both old and new JARs of the same artifact.
- Do not include regular JARs, a shaded JAR, and dependency JARs already inside the shaded JAR if doing so causes duplicate classes.
- Do not copy source JARs, Javadoc JARs, or test JARs.
- Check filenames and checksums if the pipeline gathers artifacts from multiple sources.

The staging directory should reflect the exact dependency graph of one specific build. Do not leave files from previous packaging runs behind.

## 5. Distinguishing Resources Inside the JAR and External Resources

There are two common ways to distribute resources:

### Resources Inside the JAR

Templates, default images, or properties files that do not need editing after installation can be placed in the project's resources directory and packaged into the JAR.

Reading a resource via the class loader:

```java
try (var input = Main.class.getResourceAsStream("/templates/invoice.html")) {
    if (input == null) {
        throw new IllegalStateException("Missing invoice template");
    }
    // Read and process the template content.
}
```

This approach depends minimally on the installation directory structure. Resources are read from the classpath or corresponding module without needing separate copies in the input directory.

### Resources Outside the JAR

Default configuration files, replaceable templates, or static data can be placed separately in staging:

```text
jpackage-input/
  inventory.jar
  jackson-databind.jar
  config/
    application-defaults.properties
  templates/
    invoice.html
```

Files outside the JAR are packaged into the payload but are not automatically placed on the classpath. The application needs to know the path to read them. You can configure paths relative to the application directory using the `$APPDIR` token in `jpackage`-supported launcher options; escaping syntax must match the shell and operating system in use.

Do not assume the working directory when a user opens the launcher is the installation directory. Use explicitly resolved paths or appropriate resource APIs.

## 6. Do Not Put Secrets in the Staging Directory

The input directory and final package can be unpacked, copied, and inspected. Therefore, do not place the following data into staging:

- Passwords or API tokens.
- Private keys and production credentials.
- `.env` files containing authentication details.
- Real environment configuration files containing internal endpoints or sensitive details.
- Logs, dumps, or user data from the build machine.

You can package non-sensitive default configuration, such as a default locale or theme name. Environment-specific configuration should be supplied at deployment time or stored in a user data location. Secrets should be obtained from a secret manager or the runtime environment's security mechanism.

Separate data written at runtime from the application installation directory. The installation directory may be read-only for normal users; logs, caches, and mutable data should be written to an application data location appropriate for the operating system.

## 7. Creating a Clean Staging Directory on Windows

The following example uses PowerShell. Suppose Maven has created the main JAR at `target\inventory.jar`:

```powershell
$stage = "target\jpackage-input"

if (Test-Path -LiteralPath $stage) {
    Remove-Item -LiteralPath $stage -Recurse -Force
}

New-Item -ItemType Directory -Force -Path $stage | Out-Null
Copy-Item -LiteralPath "target\inventory.jar" -Destination "$stage\inventory.jar"

mvn dependency:copy-dependencies -DincludeScope=runtime "-DoutputDirectory=$stage"

New-Item -ItemType Directory -Force -Path "$stage\config", "$stage\templates" | Out-Null
Copy-Item -LiteralPath "src\packaging\config\application-defaults.properties" -Destination "$stage\config\application-defaults.properties"
Copy-Item -LiteralPath "src\packaging\templates\invoice.html" -Destination "$stage\templates\invoice.html"
```

Expected result:

```text
target/
  jpackage-input/
    inventory.jar
    <runtime-dependency>.jar
    config/
      application-defaults.properties
    templates/
      invoice.html
```

Dependency names are determined by Maven based on resolved versions. Inspect the directory after the copy commands to confirm both the main JAR and dependencies are present. If resources are already inside the JAR, omit the corresponding resource copy commands.

Once staging is ready, create the application image:

```powershell
jpackage --type app-image --name Inventory --input target\jpackage-input --main-jar inventory.jar --main-class com.example.inventory.Main --dest target\packages
```

Do not run the staging deletion command on a directory containing user-managed data. This example is meant strictly for a build directory created exclusively for the pipeline.

## 8. Example: Preparing Staging with Maven

You can run the build and collect runtime dependencies in sequence:

```powershell
mvn clean package dependency:copy-dependencies -DincludeScope=runtime -DoutputDirectory=target/jpackage-input
```

After the command finishes, copy the main JAR into input if the plugin only copied dependencies:

```powershell
Copy-Item -LiteralPath "target\inventory.jar" -Destination "target\jpackage-input\inventory.jar"
```

The main JAR name must match the actual artifact. If Maven creates a file named `inventory-1.0.0.jar`, you can use that name in `--main-jar` or normalize the filename when copying to staging.

If the project uses a shaded/fat JAR, check whether dependencies are already inside the main JAR. Do not copy extra JARs containing the same libraries if unnecessary.

For multi-module Maven projects, run the command in the module that builds the application or use an appropriate reactor configuration to ensure internal dependencies are built. Do not assume internal dependencies already exist in the local repository if the pipeline has not installed or built those modules.

## 9. Example: Preparing Staging with Gradle

The Gradle Application Plugin can create a distribution via `installDist`. The `build\install\<application-name>\lib` directory typically contains the application JAR and runtime dependencies:

```powershell
.\gradlew clean test installDist
Get-ChildItem -File "build\install\inventory\lib"
```

If the distribution layout meets the launcher's requirements and all required JARs sit directly inside the `lib` directory, you can use that directory as input:

```powershell
jpackage --type app-image --name Inventory --input build\install\inventory\lib --main-jar inventory.jar --main-class com.example.inventory.Main --dest build\packages
```

The JAR name and application directory name depend on the Gradle configuration. Check the actual output before using it. Resources outside the JAR need to be added to staging separately or configured in the distribution; do not assume `installDist` already contains every business file.

## 10. Inspecting Contents Before Calling jpackage

You can list staging recursively:

```powershell
Get-ChildItem -LiteralPath "target\jpackage-input" -Recurse -File | Select-Object FullName, Length
```

Quickly check for file types that should not appear:

```powershell
Get-ChildItem -LiteralPath "target\jpackage-input" -Recurse -File | Where-Object { $_.Name -match '\.(java|log|tmp|dump|env)$' -or $_.Name -match '(-sources|-javadoc|-tests)\.jar$' } | Select-Object FullName
```

The check command only lists files worth reviewing; the pipeline should handle the results according to project policy before packaging. Not every properties file or text file is invalid; inspect its contents and intended purpose.

Pre-packaging checklist:

- [ ] Staging directory is freshly created for the current build.
- [ ] There is exactly one main JAR or the correct set of input modules.
- [ ] Main class or main module is specified accurately.
- [ ] Only necessary runtime dependencies are present, with no test/compile-only dependencies.
- [ ] There are no multiple versions of the same library.
- [ ] Resources outside the JAR are placed in the right location and the application knows how to read them.
- [ ] No source code, logs, temporary files, secrets, or user data are present.
- [ ] Native libraries match the target operating system and architecture.
- [ ] Staging size and file list match the expected package.

## 11. Notes on Modular Applications and Native Libraries

The `--input` workflow in this lesson is for non-modular applications running on the classpath. For modular applications, build the modules and specify `--module-path` along with `--module`. Do not pass a module output directory to `--input` and treat it as equivalent to a module path.

If the application uses JNI or native libraries, staging must contain the right binaries for the target platform and architecture. For example:

| Platform | Common Native Library Format |
| --- | --- |
| Windows | `.dll` |
| Linux | `.so` |
| macOS | `.dylib` |

A JAR may be shared across multiple platforms, but native libraries usually must be built or downloaded separately for each OS/CPU. Create a separate staging directory for each target platform; do not share a single directory containing DLLs, SOs, and dylibs from multiple environments unless the application is explicitly designed to select among them cleanly.

## 12. Creating the Application Image and Testing

After inspecting staging, run `jpackage`:

```powershell
jpackage --type app-image --name Inventory --input target\jpackage-input --main-jar inventory.jar --main-class com.example.inventory.Main --dest target\packages
```

Then run the launcher inside the application image on the build machine:

```powershell
& "target\packages\Inventory\Inventory.exe"
```

The launcher path varies by platform. Run the actual launcher created by `jpackage`, not just the JAR using the JDK installed on the build machine. Test features requiring resources, dependencies, configuration files, and native libraries to catch missing files.

Finally, test the application image in a clean environment close to a user's machine. If the application runs only on the build machine, check whether staging omitted a dependency or configuration file that the development machine happened to supply via the working directory, classpath, or environment variables.

## 13. Common Errors When Preparing Input

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `ClassNotFoundException` | Missing dependency JAR in input or classpath overridden | Collect runtime dependencies and check launcher classpath |
| `NoClassDefFoundError` | Dependency present during tests but missing from staging | Use runtime dependencies, not test classpath |
| Main JAR not found | `--main-jar` has wrong name or is not relative to input | Check file and relative path |
| Template/config not found | External resource not copied or runtime path is wrong | Add resource to payload and configure explicit path |
| Wrong library version loaded | Staging contains multiple JARs for the same artifact | Keep only the resolved version |
| Package too large | Input contains logs, test reports, caches, or dev files | Create a new staging directory and copy only required files |
| Credential leak | Secret file copied from build machine configuration | Remove secrets and provide them at runtime |
| Native library load failure | Binary does not match OS/CPU or missing native dependency | Create platform-specific staging and verify native dependencies |

## Key Takeaways

**`--input` should point to a staging directory created specifically for a single packaging run and containing only the application JARs, runtime dependencies, and genuinely required resources.** Place dependency JARs directly in the root directory so the default launcher classpath picks them up; resources outside the JAR are packaged but must be located separately by the application. Collect runtime dependencies with Maven or Gradle, exclude tests/sources/logs/secrets, avoid multiple versions of the same library, and inspect the file list before calling `jpackage`. For modular applications or native dependencies, prepare inputs separately per module setup and target platform.

## References

- [Oracle Java SE 26 — The jpackage Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html)
- [Oracle Java SE 26 — Packaging Overview](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html)
- [Oracle Java SE 26 — Support Application Requirements](https://docs.oracle.com/en/java/javase/26/jpackage/support-application-features.html)
- [Apache Maven Dependency Plugin — copy-dependencies](https://maven.apache.org/plugins/maven-dependency-plugin/copy-dependencies-mojo.html)
- [Gradle Application Plugin — Creating distributions](https://docs.gradle.org/current/userguide/application_plugin.html)
- [JEP 392 — Packaging Tool](https://openjdk.org/jeps/392)
