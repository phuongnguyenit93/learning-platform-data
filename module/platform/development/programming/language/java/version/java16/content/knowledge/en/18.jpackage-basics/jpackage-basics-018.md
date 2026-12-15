# Testing Launch Arguments, Resources, and Dependent Libraries in an Image

An application image is only truly ready when the launcher passes arguments properly, the application can read its resources, and all libraries needed at runtime load from the image. A `jpackage` command succeeding does not prove these conditions. You must test the actual launcher, including cases where users supply arguments, cases using default arguments, resources inside JARs, files outside JARs, and dynamically loaded dependencies.

jpackage has three configuration groups to distinguish: --arguments sets default arguments for the application, --java-options sets options for the JVM, and --input and --app-content place files into the application payload. JARs in --input are also placed on the launcher's default classpath; ordinary resource files in the payload do not automatically become part of the classpath.

This lesson belongs to the **jpackage Basics** chapter of the **JAVA_VERSION_JAVA16** module. The options and testing methods below are based on Oracle Java SE 26 documentation and continue to apply to modern JDKs. The focus is on verifying the behavior of the generated image without depending on a JDK installed on the build machine.

## 1. What to Test in an Application Image

Testing should cover four areas:

| Area | What to Verify |
| --- | --- |
| Launch arguments | Default arguments, user-supplied arguments, strings with spaces, and argument order |
| JVM options | System properties, heap settings, and JVM options are applied properly |
| Resources | Resources in JARs are readable; files outside JARs have valid paths |
| Dependencies | Runtime JARs, service providers, and native libraries load on the target machine |

Run the launcher from the application image. Calling java -jar with a JDK on the development machine tests a different runtime and classpath than the environment users will receive.

## 2. Distinguishing --arguments and --java-options

These two options send data to two different places:

| Option | Passed To | Examples |
| --- | --- | --- |
| --arguments | Application's main(String[] args) | --profile production, --config $APPDIR/config/app.properties |
| --java-options | JVM launching the application | -Xmx512m, -Dapp.mode=desktop, -Dapp.config=... |

Example:

~~~powershell
jpackage --type app-image --name Orders --input build\input --main-jar orders.jar --main-class com.example.orders.Main --arguments "--profile production" --java-options "-Xmx512m" --java-options "-Dapp.mode=desktop" --dest build\image
~~~

In this command:

- The application receives --profile and production in the args array.
- The JVM receives -Xmx512m.
- The application reads the app.mode system property with System.getProperty("app.mode").

Do not pass -Xmx, -D..., or -XX:... via --arguments; those are JVM parameters. Conversely, do not put business parameters like --profile into --java-options.

## 3. Default Arguments Apply Only When Users Do Not Pass Arguments

--arguments sets default launcher arguments. If the user opens the launcher without passing command-line arguments, the launcher forwards those defaults to the main class. If the user passes arguments when opening the launcher, the command-line arguments are used instead of the default set.

Suppose an image was built with:

~~~powershell
jpackage --type app-image --name Orders --input build\input --main-jar orders.jar --main-class com.example.orders.Main --arguments "--profile production" --dest build\image
~~~

The following two runs produce different results:

~~~powershell
# No arguments passed: application receives --profile production
& "build\image\Orders\Orders.exe"

# Custom arguments passed: application receives --profile staging
& "build\image\Orders\Orders.exe" --profile staging
~~~

Do not assume the launcher appends --profile staging after --profile production. When arguments are supplied at runtime, the default group configured via --arguments is not passed. Test both cases to avoid missing default configuration.

## 4. Testing Arguments with Spaces and Multiple Values

The --arguments value can contain multiple arguments and can be used multiple times. When an argument contains spaces, wrap it in quotes so the launcher preserves it as a single element.

Example:

~~~powershell
jpackage --type app-image --name Orders --input build\input --main-jar orders.jar --main-class com.example.orders.Main --arguments '--report "monthly summary.csv"' --dest build\image
~~~

The application expects two elements:

~~~text
args[0] = --report
args[1] = monthly summary.csv
~~~

Log arguments in a way that avoids leaking sensitive details. Do not put passwords, access tokens, private keys, or login credentials in default arguments because users can inspect command lines and launcher configurations.

## 5. Using APPDIR to Pass Resource Paths

Arguments or JVM options can contain tokens expanded by the launcher at runtime:

| Token | Usage Meaning |
| --- | --- |
| $APPDIR | Directory containing the application payload |
| $BINDIR | Directory containing the launcher |
| $ROOTDIR | Root directory of the application image |

These tokens are computed by the launcher. Syntax such as $APPDIR/... or `${APPDIR}`/... can be used. Tokens are case-sensitive on Unix; on Windows, expansion is case-insensitive. If a referenced environment variable does not exist, that string is not expanded. A backslash can be placed before $ to prevent expansion.

Example passing an external config file path via a JVM property:

~~~powershell
jpackage --type app-image --name Orders --input build\input --main-jar orders.jar --main-class com.example.orders.Main --java-options '-Dapp.config=$APPDIR/config/app.properties' --dest build\image
~~~

PowerShell uses single quotes to keep $APPDIR literal during image creation. On Unix shells, also escape or quote $ so the shell does not expand the variable before jpackage receives the value. The token will be expanded by the launcher when the application runs.

## 6. Resources Inside the JAR vs. Files Outside the JAR

The two resource types must be read in two different ways:

| Location | Common Access Pattern |
| --- | --- |
| Resource packaged inside the JAR | Class.getResourceAsStream() or ClassLoader.getResourceAsStream() |
| File packaged outside the JAR | Path/Files with an explicit path, such as from $APPDIR |

Resource inside the JAR:

~~~java
try (var input = Main.class.getResourceAsStream("/defaults.properties")) {
    if (input == null) {
        throw new IllegalStateException("Missing defaults.properties");
    }

    var properties = new java.util.Properties();
    properties.load(input);
}
~~~

Configuration file outside the JAR:

~~~java
String configLocation = System.getProperty("app.config");
if (configLocation == null || configLocation.isBlank()) {
    throw new IllegalStateException("Missing app.config system property");
}

Path configPath = Path.of(configLocation);
if (!Files.isRegularFile(configPath)) {
    throw new IOException("Configuration file not found: " + configPath);
}

String configText = Files.readString(configPath);
~~~

Do not rely on the working directory as an implicit base for configuration files. The launcher may be opened from a shortcut, menu, or terminal currently standing in another directory. Use resource APIs for immutable content inside the JAR and explicit paths for files outside the JAR.

## 7. Adding External Files to the Payload with --app-content

For classpath applications, --input puts all files in the input directory into the application image. If resources live outside the input directory or you need to add another folder, you can use --app-content.

Example structure:

~~~text
build/
  input/
    orders.jar
    jackson-core.jar
    jackson-databind.jar
    config/
      app.properties
  deploy/
    templates/
      invoice.html
~~~

Create image:

~~~powershell
jpackage --type app-image --name Orders --input build\input --main-jar orders.jar --main-class com.example.orders.Main --app-content build\deploy\templates --java-options '-Dapp.config=$APPDIR/config/app.properties' --dest build\image
~~~

--app-content accepts a comma-separated list of file or directory paths and can be specified multiple times. Inspect the actual payload structure after packaging to verify files are placed where the application expects them.

Special note on macOS: the --app-content value should be a directory containing a Resources subdirectory, or another valid directory inside Contents of the application bundle. Invalid layouts can render the bundle invalid and affect code signing or notarization.

--app-content only adds files to the payload. It does not automatically add a JAR included this way to the default classpath.

## 8. Testing Dependency JARs on the Default Classpath

For non-modular applications, the default classpath created by jpackage contains paths to each JAR in the --input directory. Therefore, the staging directory must hold the main JAR and all runtime dependency JARs:

~~~text
input/
  orders.jar
  postgresql.jar
  jackson-core.jar
  jackson-databind.jar
  slf4j-api.jar
~~~

Testing:

1. Confirm each runtime dependency is present in input.
2. Exclude source JARs, Javadoc JARs, test JARs, and build-only libraries.
3. Verify there are no multiple versions of the same library.
4. Run the launcher and invoke features that actually use the dependencies.
5. Test on a clean machine to catch dependencies that happened to exist on the build machine.

Do not pass -cp or -classpath in --java-options unless necessary. A manually specified classpath via --java-options overrides the launcher's default classpath. If you must configure the classpath manually, list the main JAR and every dependency JAR again. The classpath separator is a semicolon on Windows and a colon on Linux/macOS.

## 9. Testing Dynamically Loaded Dependencies

Some dependencies are not referenced with direct `new` calls but are loaded via service providers, JDBC, reflection, or class names in configuration. Therefore, a successful compile is not enough.

Example verifying that a JDBC driver was packaged into the image and discovered via the service provider mechanism:

~~~java
Driver driver = DriverManager.getDriver(
        "jdbc:postgresql://localhost:5432/orders");
System.out.println("JDBC driver: " + driver.getClass().getName());
~~~

This call confirms the driver is registered and recognizes the URL; it does not test a database connection. Also run a smoke test connecting to a test database in an appropriate environment.

For modular applications using ServiceLoader, check uses/provides declarations and the runtime image. Starting in JDK 25, jpackage no longer automatically includes service bindings in the runtime image as in previous releases. If the application needs service binding, consider --bind-services via --jlink-options and test providers in the actual image.

## 10. Testing Native Libraries and System Components

JAR dependencies do not cover every component an application needs. If a library uses JNI or native access, verify:

- Native files match the platform: .dll, .so, or .dylib.
- Compatible CPU architecture and ABI.
- System libraries linked by native binaries are present on the target machine.
- Native library loading paths do not depend on the build machine.
- Features using native libraries run inside the application image.

Application images are created per target platform. Do not copy a Windows image verbatim to Linux or macOS expecting the launcher and native dependencies to work.

## 11. Creating a Secondary Launcher with Separate Arguments

If the same application has multiple run modes, --add-launcher creates an additional launcher from a properties file. Each launcher can use its own arguments or JVM options while sharing the application payload.

Example admin.properties file:

~~~properties
arguments=--profile admin
java-options=-Xmx768m
~~~

Create additional launcher:

~~~powershell
jpackage --type app-image --name Orders --input build\input --main-jar orders.jar --main-class com.example.orders.Main --add-launcher Admin=admin.properties --dest build\image
~~~

Test both the primary launcher and the Admin launcher: confirm each launcher passes the right default arguments, JVM options, and finds the required resources/dependencies. User-supplied command-line arguments should also be tested separately against --arguments fallback behavior.

## 12. Pre-Release Testing Matrix

| Scenario | Expected Result |
| --- | --- |
| Open launcher without arguments | Application receives expected default --arguments |
| Open launcher with custom arguments | Application receives the user-supplied argument set |
| Argument containing spaces | Single value preserved as one element in args |
| Read resource inside JAR | Resource found via resource API |
| Read file outside JAR | File found via path based on application directory |
| Call code using dependency JARs | No ClassNotFoundException or NoClassDefFoundError |
| Load JDBC/service provider | Provider discovered and smoke test succeeds |
| Use native library | Library loads on target OS/CPU |
| Run on clean machine | Does not rely on JDK or libraries accidentally present on build machine |
| Run secondary launcher | Arguments and JVM options match its dedicated properties |

## 13. Troubleshooting Common Errors

| Symptom | Possible Cause | How to Check and Fix |
| --- | --- | --- |
| App does not receive default arguments | User passed arguments when opening launcher | Check fallback rules; log args in test environment |
| String with spaces split into multiple elements | Missing quoting in --arguments or properties | Quote the exact value and inspect the args array |
| System property missing | JVM option placed mistakenly in --arguments | Move to --java-options and read with System.getProperty() |
| Configuration file not found | Path relies on working directory | Use $APPDIR and confirm file exists in payload |
| ClassNotFoundException | Missing dependency or classpath overridden | Add JAR to --input or re-declare full classpath |
| NoClassDefFoundError | Dependency only present in build/test environment | Exercise actual features on image and clean machine |
| JDBC/service provider not found | Provider or service binding missing from runtime | Check dependencies and module/service configuration |
| Native library fails to load | Wrong OS/CPU, ABI mismatch, or missing system library | Build image for right target and check native dependencies |
| macOS image signing/notarization fails | --app-content placed in invalid bundle layout | Place resources in valid directory under Contents, such as Resources |

## 14. Self-Check Exercise

The Orders application is packaged with:

~~~text
input/
  orders.jar
  postgresql.jar
  jackson-databind.jar
  config/
    app.properties
deploy/
  templates/
~~~

The image creation command has --arguments "--profile production", --java-options "-Dapp.config=$APPDIR/config/app.properties", and --app-content deploy\templates. The app.properties file is in input/config; the templates directory is added via --app-content.

Answer the following:

1. When opening the launcher with no arguments, what values does the main class receive?
2. When a user opens the launcher with --profile staging, are the default arguments still passed?
3. Is app.config read from args or a system property?
4. Does app.properties automatically become part of the classpath?
5. What role do postgresql.jar and jackson-databind.jar play on the default classpath?
6. If -cp is added via --java-options, what must be done regarding the default classpath?

**Answers:**

1. args receives --profile and production.
2. No. User-supplied arguments are used instead of the default argument set.
3. It is a system property; the application reads it via System.getProperty("app.config").
4. No. The file is added to the payload by --app-content; the application reads it via a file path.
5. These are dependency JARs located in --input, which are placed on the default classpath.
6. You must re-list orders.jar, postgresql.jar, jackson-databind.jar, and every required JAR in the custom classpath.

## Key Takeaways

**Testing launch arguments, resources, and dependencies must be performed on the application image's launcher.** --arguments only supplies default arguments when users do not pass arguments at runtime; --java-options configures the JVM. Resources inside the JAR are read via resource APIs, while files outside the JAR are packaged with --input or --app-content and accessed via explicit paths such as $APPDIR. Runtime dependency JARs must be present in --input to join the default classpath; if you set a custom classpath, you must re-list all required JARs. Test dependency and resource loading on a clean machine before releasing.

## References

- [Oracle Java SE 26 — The jpackage Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html)
- [Oracle Java SE 26 — Packaging Overview](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html)
- [Oracle Java SE 26 — Packaging Tool User's Guide: Set Class and Module Paths](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-tool-user-guide.pdf)
- [Oracle Java SE 26 — Packaging Tool User's Guide: Add Launchers](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-tool-user-guide.pdf)
- [JEP 392 — Packaging Tool](https://openjdk.org/jeps/392)
