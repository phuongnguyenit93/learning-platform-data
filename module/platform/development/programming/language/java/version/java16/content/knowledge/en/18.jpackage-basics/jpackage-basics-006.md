# Packaging Classpath Applications with --input, --main-jar, and --main-class

For Java applications that do not use module descriptors, jpackage can package an application running on the classpath using three core options: --input specifies the directory containing files to package, --main-jar selects the main JAR, and --main-class identifies the class with the main method. From these inputs, jpackage creates an application image or native installer together with a Java runtime.

Classpath applications typically consist of an executable JAR and dependency JARs. jpackage does not compile source code or download dependencies; you must build the application and prepare the files beforehand. During packaging, all files in input are placed into the application payload. The JARs in input form the launcher's default classpath.

This lesson belongs to the jpackage Basics chapter of the JAVA_VERSION_JAVA16 module. jpackage became an official tool in Java 16 and the principles below still apply on modern JDKs. The focus is on non-modular applications using the classpath; modular applications have their own workflow using --module-path and --module.

## 1. What Is a Classpath Application?

A classpath application loads and runs Java classes from the classpath rather than launching a named module. A simple application can be packaged into a JAR:

```java
package com.example.catalog;

public class Main {
    public static void main(String[] args) {
        System.out.println("Catalog application started");
        for (String arg : args) {
            System.out.println("Argument: " + arg);
        }
    }
}
```

After compilation, classes and resources are packaged into catalog.jar. If the application uses libraries outside the JDK, the runtime dependency JARs must also be ready for the launcher to load.

## 2. Role of --input

--input accepts the path to the directory containing the files to be packaged. The path can be absolute or relative to the current working directory of the command:

```powershell
jpackage --type app-image --name Catalog --input build\jpackage-input --main-jar catalog.jar
```

Rules to remember:

- All files in the input directory are placed into the application image.
- --main-jar is resolved as a relative path from the input directory.
- Dependency JARs in input are added to the launcher's default classpath.
- Non-JAR resource files are also packaged, though the application must locate and read them itself.
- jpackage does not automatically resolve dependencies from Maven or Gradle.

Use a dedicated staging directory containing only files needed at runtime. Do not point --input to the entire repository or a shared build directory containing sources, test reports, logs, temporary files, and secrets.

## 3. Role of --main-jar

--main-jar identifies the application's main JAR. Its value is the filename or relative path from the --input directory to the JAR containing the main class.

For example, with:

```text
build/
  jpackage-input/
    catalog.jar
    jackson-core.jar
    jackson-databind.jar
```

an appropriate value is:

```powershell
jpackage --input build\jpackage-input --main-jar catalog.jar
```

If the main JAR sits inside a subdirectory, you can specify the relative path:

```powershell
jpackage --input build\jpackage-input --main-jar app\catalog.jar
```

However, dependency JARs must be added to the classpath properly. The simplest, easiest-to-verify layout is placing the main JAR and dependency JARs directly in the input directory and letting jpackage generate the default classpath.

--main-jar only selects the JAR containing the entry point; it does not mean other dependency JARs are downloaded automatically. Place runtime dependencies into input before running the command.

## 4. Role of --main-class

--main-class is the fully qualified name of the class containing the method:

```java
public static void main(String[] args)
```

Example:

```powershell
jpackage --input build\jpackage-input --main-jar catalog.jar --main-class com.example.catalog.Main
```

This option is only used when --main-jar is specified. If the main JAR's manifest has a valid Main-Class attribute, you can omit --main-class:

```text
Manifest-Version: 1.0
Main-Class: com.example.catalog.Main
```

If the manifest does not declare Main-Class, pass --main-class when packaging. If the class name is wrong or the class lacks a matching main method, the generated launcher may fail to start the application.

To inspect a JAR's manifest, you can list the archive contents:

```powershell
jar --list --file build\jpackage-input\catalog.jar
```

Then inspect META-INF/MANIFEST.MF from the JAR to verify Main-Class. jar --describe-module is useful for viewing module metadata, but is not the command for checking the main class attribute in an executable JAR's manifest.

## 5. Default Launcher Classpath

By default, jpackage builds a classpath containing paths to each JAR supplied in the --input directory. Both the main JAR and dependencies in input can be loaded without manually writing -cp. Other files such as properties or templates are still packaged, but do not automatically become part of the classpath.

If a resource is inside the JAR, you can read it via the resource API:

```java
try (var input = Main.class.getResourceAsStream("/config/defaults.properties")) {
    if (input == null) {
        throw new IllegalStateException("Missing default configuration");
    }
    // Read properties from the input stream.
}
```

If a resource is outside the JAR, the application needs to use an appropriate file path. The launcher's $APPDIR token can be used to reference the directory containing the application payload; when passing the token through a shell, keep the $ character intact so the launcher expands the token at runtime.

## 6. Packaging a Minimal Application Image

Suppose the staging directory already has catalog.jar and runtime dependencies. In Windows PowerShell:

```powershell
jpackage --type app-image --name Catalog --input build\jpackage-input --main-jar catalog.jar --main-class com.example.catalog.Main --dest build\packages
```

Explanation:

| Option | Meaning |
| --- | --- |
| --type app-image | Create an application image to test the launcher and runtime |
| --name Catalog | Application and launcher name |
| --input build\jpackage-input | Directory containing JARs and resources |
| --main-jar catalog.jar | Main JAR, relative path from input |
| --main-class com.example.catalog.Main | Main class of the application |
| --dest build\packages | Directory to receive the application image |

If the JAR already has Main-Class in its manifest, the command can be shortened by omitting --main-class:

```powershell
jpackage --type app-image --name Catalog --input build\jpackage-input --main-jar catalog.jar --dest build\packages
```

The generated application image includes its own launcher and runtime. Run the image's launcher to test instead of only running java -jar catalog.jar on the build machine.

## 7. Building the JAR Before Packaging

jpackage requires a built JAR. For small examples with no dependencies outside the JDK, you can use javac and jar:

```powershell
New-Item -ItemType Directory -Force build\classes, build\jpackage-input | Out-Null
javac -d build\classes src\com\example\catalog\Main.java
jar --create --file build\jpackage-input\catalog.jar --main-class com.example.catalog.Main -C build\classes .
```

The jar --main-class option writes the main class attribute into the manifest. Then jpackage can infer the entry point from the JAR without repeating --main-class:

```powershell
jpackage --type app-image --name Catalog --input build\jpackage-input --main-jar catalog.jar --dest build\packages
```

For Maven or Gradle projects, run the appropriate build task and prepare a staging directory containing only the main JAR, runtime dependencies, and resources. jpackage does not replace the compile, test, or dependency resolution steps.

## 8. Adding Dependencies to Input

Suppose the application uses external libraries:

```text
build\jpackage-input\
  catalog.jar
  jackson-core.jar
  jackson-databind.jar
  slf4j-api.jar
```

Package using the same command:

```powershell
jpackage --type app-image --name Catalog --input build\jpackage-input --main-jar catalog.jar --main-class com.example.catalog.Main --dest build\packages
```

The default classpath includes the JARs from input. Only include dependencies needed at runtime; do not put JUnit, test fixtures, source JARs, Javadoc JARs, or build plugins into the package.

Do not leave multiple versions of the same library in input. If both jackson-databind-2.15.jar and jackson-databind-2.17.jar are present, the same class may appear in multiple locations and cause unpredictable class loading errors. Use the dependency graph resolved by Maven/Gradle to pick a single version.

## 9. When Do You Need to Configure Classpath Manually?

Most simple classpath applications can use the default classpath generated by jpackage. Only configure it manually when the application needs an extra classes directory, JARs in a separate location, or a specific classpath structure.

You can pass -cp, -classpath, or -Djava.class.path via --java-options. When you do, the classpath you specify **overrides jpackage's default classpath**. You must list all required JARs again in the new classpath.

Example on Windows, to load the main JAR and loose classes in a classes directory:

```powershell
jpackage --type app-image --name Catalog --input build\jpackage-input --main-jar catalog.jar --main-class com.example.catalog.Main --java-options '-cp $APPDIR\catalog.jar;$APPDIR\classes' --dest build\packages
```

In this example:

- $APPDIR is expanded by the launcher to the application payload directory at runtime.
- A semicolon is the classpath separator on Windows.
- PowerShell uses single quotes to preserve $APPDIR literally when passing to jpackage.
- Because the default classpath was overridden, both the main JAR and any other required directories/JARs must be listed.

On Linux and macOS, the classpath separator is a colon. Adjust paths and token escaping according to the respective shell. Do not copy a Windows example verbatim to Unix.

## 10. Distinguishing --java-options and --arguments

These two options serve two different layers:

| Option | Data Passed To | Examples |
| --- | --- | --- |
| --java-options | JVM | -Xms128m, -Xmx512m, -Dapp.mode=desktop |
| --arguments | Application's main(String[] args) method | --mode offline, config defaults.properties |

Example:

```powershell
jpackage --type app-image --name Catalog --input build\jpackage-input --main-jar catalog.jar --main-class com.example.catalog.Main --java-options "-Xms128m" --java-options "-Xmx512m" --arguments "--mode offline" --dest build\packages
```

--arguments sets default arguments for the application when the user launches it without passing custom arguments. Users can pass arguments at runtime to replace the default values. --java-options configures the JVM used by the launcher.

Do not use --arguments to pass -Xmx or -D... to the JVM; those options belong in --java-options.

## 11. Creating a Native Installer After Testing the Image

Once the application image runs properly, you can build an installer on the target operating system. Example creating an MSI on Windows:

```powershell
jpackage --type msi --name Catalog --app-image build\packages\Catalog --dest build\installers --app-version 1.0.0
```

The two-step workflow helps verify the launcher and runtime before creating the installer. If you want to create an installer directly from the JAR, you can use --type msi together with --input, --main-jar, and --main-class in a single command. Native installers must be created on the exact target platform.

## 12. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Main JAR not found | --main-jar has wrong name or path is not relative to input | Inspect files in input and fix the path |
| Launcher cannot find main class | Manifest lacks Main-Class and --main-class not passed, or class name is wrong | Check manifest and fully qualified class name |
| ClassNotFoundException | Missing dependency JAR or classpath overridden | Add runtime JARs and check --java-options |
| NoClassDefFoundError | Dependency present during tests but missing from input | Collect runtime dependencies into staging |
| Cannot read properties/template | File is packaged but app searches classpath or wrong working directory | Place resource inside JAR or use an explicit $APPDIR path |
| Error after setting -cp manually | Custom classpath omitted default JARs | List all required JARs and directories again |
| Runs with java -jar but launcher fails | Application image's runtime, classpath, or JVM options differ from dev environment | Run the image launcher and inspect actual dependencies |

## 13. Distinguishing Classpath and Modular Applications

--main-jar and --main-class are for non-modular applications running on the classpath. For modular applications, specify the module path and main module:

```powershell
jpackage --type app-image --name ModularCatalog --module-path build\mods --module com.example.catalog/com.example.catalog.Main --dest build\packages
```

Do not pass --main-jar and --module at the same time. Choose one launch model that matches how the application was built. Merely having a JAR file does not automatically make an application modular; a modular JAR must contain module-info.class and be processed on the module path.

## 14. Self-Check Exercise

Given the directory:

```text
release-input/
  orders.jar
  postgresql.jar
  slf4j-api.jar
  config/
    app.properties
```

The orders.jar has main class com.example.orders.Main and its manifest does not declare Main-Class.

Answer the following:

1. Where should --input point?
2. What should --main-jar be?
3. What should --main-class be?
4. Which two dependency JARs are added to the default classpath?
5. Does config/app.properties automatically become part of the classpath?
6. If --java-options "-cp $APPDIR/orders.jar" is passed, what happens to the default classpath?

**Answers:**

1. release-input.
2. orders.jar, because it sits directly in the input directory.
3. com.example.orders.Main.
4. postgresql.jar and slf4j-api.jar; the main JAR is also on the default classpath.
5. No. The file is packaged into the payload, but the application must read it via a file path or place the resource inside the JAR.
6. The default classpath is replaced. You must list both orders.jar and every required dependency JAR in the new classpath.

## Key Takeaways

**Packaging a classpath application with jpackage starts from a prepared input directory: --input selects the directory, --main-jar selects the application JAR, and --main-class specifies the main class when the manifest does not declare it.** The default classpath includes the JARs placed in input; other resource files are still packaged but do not automatically become part of the classpath. If you pass -cp/-classpath via --java-options, you replace the default classpath and must re-list every required JAR. Create an app-image and run the actual launcher before creating an installer.

## References

- [Oracle Java SE 26 — The jpackage Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html)
- [Oracle Java SE 26 — Packaging Tool User's Guide: Basic Packaging](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-tool-user-guide.pdf)
- [Oracle Java SE 26 — Set Class and Module Paths](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-tool-user-guide.pdf)
- [Oracle Java SE 16 — The jpackage Command](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jpackage.html)
- [JEP 392 — Packaging Tool](https://openjdk.org/jeps/392)
