# Classpath, Module Path, Working Directory, and Resource Lookup

## 1. Four Concepts to Distinguish

When starting a Java application, the JVM and the application must answer different questions:

- **Classpath:** Where does the JVM look for classpath-based classes and resources?
- **Module path:** How does the module system locate named modules and resolve module dependencies?
- **Working directory:** What is the current directory the Java process uses to resolve relative paths?
- **Resource lookup:** How does Java code retrieve configuration files, templates, images, schemas, or data packaged inside a directory, JAR, or module?

These concepts are related but do not replace one another. A JAR can reside on the classpath for the JVM to load classes, while the application opens a configuration file using a relative path from the working directory. When running from an IDE, the working directory might be the project directory; when running as a service or container, that directory might differ. As a result, an application can find all its classes yet still report a missing configuration file.

| Component | Purpose | Example |
|---|---|---|
| Classpath | Locate classes and resources on the classpath | `-cp "app.jar;lib/*"` |
| Module path | Locate and resolve modules | `--module-path mods` |
| Working directory | Root for resolving process-relative paths | `Path.of("config/app.properties")` |
| Resource lookup | Locate resources inside a class loader/module | `Main.class.getResourceAsStream("/defaults/app.properties")` |

## 2. Classpath: Where the JVM Locates Classpath-Based Classes and Resources

### 2.1. What Is the Classpath?

The classpath is a list of directories, JARs, or ZIPs used by class loaders to locate classes and resources. Each entry can be:

- A directory containing a compiled package hierarchy.
- A JAR containing class files and resources.
- A ZIP containing entries compatible with classpath lookup.

Example application structure:

```text
application/
├── app.jar
├── lib/
│   ├── logging.jar
│   └── database-driver.jar
└── config/
    └── app.properties
```

If the main class is in `app.jar` and libraries are in `lib`, you can run using the classpath.

**Windows (PowerShell or Command Prompt):**

```powershell
java -cp "app.jar;lib/*" com.acme.Main
```

**Linux or macOS:**

```bash
java -cp "app.jar:lib/*" com.acme.Main
```

The separator between classpath entries is platform-dependent:

- Windows uses a semicolon `;`.
- Linux and macOS use a colon `:`.

Use double quotes so the shell does not interpret special characters and preserves the wildcard expression for the Java launcher. The wildcard `lib/*` includes JAR files directly inside the `lib` directory; it does not scan subdirectories recursively. The order in which JARs are expanded from a wildcard is not guaranteed, so do not rely on that order when duplicate class names exist.

### 2.2. Specifying the Classpath

You can use one of these forms:

```bash
java -cp "out:lib/*" com.acme.Main
java --class-path "out:lib/*" com.acme.Main
```

`-cp`, `-classpath`, and `--class-path` are forms of the same option. Relative paths in the classpath are interpreted relative to the process's working directory at launch time.

If no classpath is specified, the Java launcher may use the `CLASSPATH` environment variable if set; otherwise, the current directory is typically the default classpath. In application deployments, pass the classpath explicitly rather than depending on a global environment variable, as that value can differ between developer machines and servers.

When a class name appears in multiple classpath entries, the loaded result can depend on the class loader's search order. This is a common reason an application runs with one library version on one machine yet loads a different version on another.

### 2.3. Running a JAR with `-jar`

If a JAR has a manifest declaring `Main-Class`, it can be run with:

```bash
java -jar app.jar
```

When using `-jar`, the classpath supplied by other classpath options is ignored. If the application requires dependency JARs, you can declare `Class-Path` in the manifest or launch using `-cp` and the main class name.

Example manifest:

```text
Manifest-Version: 1.0
Main-Class: com.acme.Main
Class-Path: lib/logging.jar lib/database-driver.jar
```

Entries in the manifest's `Class-Path` are expressed as URLs relative to the location of the JAR containing the manifest. When releasing an application, ensure those paths point to the right files in the target environment.

### 2.4. The Classpath Is Not the Working Directory

The classpath answers "Where does the JVM look for classes/resources?" It does not change the process's working directory.

Example:

```powershell
java -cp "D:\apps\acme\app.jar;D:\apps\acme\lib/*" com.acme.Main
```

The command above specifies where to find classes and libraries. If Java code opens:

```java
Files.readString(Path.of("config/app.properties"));
```

the relative path is still resolved against the working directory, not automatically against the directory containing `app.jar`.

## 3. Module Path: Where Named Modules Are Located

### 3.1. How Does the Module Path Differ from the Classpath?

Starting in Java 9, the Java Platform Module System (JPMS) introduced the module path. The module path contains modules packaged or compiled as modules:

- **Explicit module:** has a `module-info.class` module descriptor.
- **Automatic module:** a JAR without a descriptor placed on the module path and treated by the module system as an automatic module.
- **Exploded module:** a directory containing a module descriptor and compiled packages.

A module descriptor declares the module name, dependencies, and access boundaries. Example:

```java
module com.acme.app {
    requires java.sql;
    requires com.acme.data;
}
```

Module `com.acme.app` needs to read `java.sql` and `com.acme.data`. The module system resolves the dependency graph before the application executes.

### 3.2. Example Running a Modular Application

Suppose the deployment directory contains modules:

```text
distribution/
└── mods/
    ├── com.acme.app.jar
    └── com.acme.data.jar
```

Launch the main module:

```bash
java --module-path mods --module com.acme.app/com.acme.app.Main
```

You can shorten the options:

```bash
java -p mods -m com.acme.app/com.acme.app.Main
```

In the `-m module/class` syntax:

- `com.acme.app` is the module name.
- `com.acme.app.Main` is the fully qualified main class name.

If a required module is missing from the module path or the module name is wrong, startup can fail with module resolution errors such as `FindException` or `ModuleNotFoundException`.

### 3.3. Classpath and Module Path Can Coexist

Classpath and module path serve two different organizational models:

| Characteristic | Classpath | Module Path |
|---|---|---|
| Model | Unnamed module of the respective class loader | Named module or automatic module |
| Dependency declaration | No `requires` in a module descriptor | Has `requires` |
| Package exposure | Governed by Java access rules and classpath mechanism | Uses `exports` |
| Deep reflection | Less constrained by module boundaries | May require `opens` |
| Dependency resolution | Class lookup via class loader | Module system resolves module graph |

An unnamed module can read named modules under proper configuration. The reverse is not automatically true: a named module does not automatically read an unnamed module on the classpath. Therefore, if a module declares `requires` for a library, that library must be supplied as a resolvable module on the module path; simply placing the JAR on the classpath does not satisfy that relationship.

In modular applications, prefer explicit dependency declarations. Mixing classpath and module path can be useful during migration, but you must understand which module reads which module and which classes belong to the unnamed module.

## 4. Working Directory and Relative Paths

### 4.1. What Is the Working Directory?

The working directory is the current directory of the process. When Java code opens a relative path such as:

```java
Path config = Path.of("config", "app.properties");
```

that path is resolved relative to the process's working directory.

Java provides the system property:

```java
System.out.println(System.getProperty("user.dir"));
```

This property typically indicates the initial working directory when the JVM was launched. You can convert a relative path to an absolute path for logging:

```java
Path config = Path.of("config", "app.properties");
System.out.println(config.toAbsolutePath().normalize());
```

`normalize()` removes redundant components such as `.` and certain `..` pairs; it does not check file existence or permissions.

### 4.2. Why Running from an IDE and Terminal Produces Different Results

IDEs typically allow configuring a separate working directory per Run Configuration. A configuration might set the working directory to the project root. When packaging the application and running it via a service, Docker, or scheduler, the working directory may be a different directory.

Example:

```text
project/
├── config/
│   └── app.properties
└── build/
    └── app.jar
```

Running from the project directory:

```bash
cd project
java -jar build/app.jar
```

The relative path `config/app.properties` can find the file.

However, if the service starts from `/opt/acme` or another directory, the application will look for `config/app.properties` under the new working directory. The configuration file is still in the project, but the process does not look in that location.

Do not solve this problem by assuming the working directory is always the same. Explicitly specify the configuration location or accept the path via arguments, environment variables, or system properties.

### 4.3. Do Not Use `user.dir` to "Change" the Working Directory

`user.dir` is a system property describing the working directory established for the JVM. Reassigning this property at runtime is not a portable way to change the actual current directory of the process or the environment of child processes.

If a program needs to run from a different directory, set the working directory where the application is launched: terminal, IDE, service manager, container runtime, or orchestrator. If you need to access a specific location, use a configured absolute path.

### 4.4. Use `Path` Instead of Manually Concatenating Path Strings

Avoid:

```java
String file = System.getProperty("user.dir") + "\\config\\app.properties";
```

The code above hardcodes Windows path separators. Use the NIO API:

```java
import java.nio.file.Path;

Path config = Path.of(
    System.getProperty("user.dir"),
    "config",
    "app.properties"
).toAbsolutePath().normalize();
```

`Path.of` has been available since Java 11. With a Java 8 baseline, use `Paths.get`:

```java
Path config = Paths.get(
    System.getProperty("user.dir"),
    "config",
    "app.properties"
).toAbsolutePath().normalize();
```

This Java 8 snippet requires `import java.nio.file.Paths;`.

Even when using `Path`, you must handle errors such as `NoSuchFileException`, `AccessDeniedException`, and `IOException`.

## 5. Resource Lookup via the Classpath

### 5.1. What Is a Resource?

A resource is data an application needs to read at runtime that is not a class file. Examples:

- `app.properties`, `messages.properties`.
- JSON, XML, YAML, or schemas.
- Images, fonts, email templates, and HTML files.
- Certificates or default data packaged alongside a library.

Resources can reside in an output directory or be packaged inside a JAR. When packaged, resources are stored by path inside the archive. Therefore, application code should use resource APIs rather than assuming a resource is a standalone file on the filesystem.

Common source layout example:

```text
src/
├── main/
│   ├── java/
│   │   └── com/acme/Main.java
│   └── resources/
│       └── defaults/
│           └── app.properties
```

Common Java build tools typically copy the contents of `src/main/resources` into the output directory or JAR, preserving relative paths. The resource then has the name:

```text
defaults/app.properties
```

### 5.2. Using `Class.getResource`

`Class.getResource` accepts a resource name in two ways:

- A name starting with `/` is an absolute path from the resource root.
- A name not starting with `/` is a path relative to the class's package.

Example:

```java
package com.acme;

public class Main {
    public static void main(String[] args) {
        // From resource root:
        URL rootResource =
            Main.class.getResource("/defaults/app.properties");

        // Relative to package com.acme:
        URL packageResource =
            Main.class.getResource("messages.properties");

        System.out.println(rootResource);
        System.out.println(packageResource);
    }
}
```

In a complete example, add `import java.net.URL;` at the top of the file.

If the resource resides in `com/acme/messages.properties`, the relative name `messages.properties` can find it. If the resource resides at the classpath root, use `/defaults/app.properties`.

You can open a stream directly:

```java
try (InputStream input =
         Main.class.getResourceAsStream("/defaults/app.properties")) {
    if (input == null) {
        throw new IllegalStateException(
            "Missing resource: defaults/app.properties"
        );
    }

    // Read contents from input.
}
```

`getResourceAsStream` returns `null` if the resource is not found. Always check the result before reading and close the stream using try-with-resources.

### 5.3. Using `ClassLoader.getResource`

`ClassLoader.getResource` searches from the resource root, and the passed name has no leading `/`:

```java
ClassLoader loader = Main.class.getClassLoader();

URL url = loader.getResource("defaults/app.properties");
if (url == null) {
    throw new IllegalStateException("Resource not found");
}

System.out.println(url);
```

Common call patterns:

| API | Resource Name | Interpretation |
|---|---|---|
| `Main.class.getResource("/defaults/app.properties")` | Leading `/` | From resource root |
| `Main.class.getResource("messages.properties")` | No leading `/` | Relative to `Main`'s package |
| `loader.getResource("defaults/app.properties")` | No leading `/` | From the class loader's resource root |

Do not convert a resource URL into a `File` by calling `url.getFile()`. When a resource is inside a JAR, the URL may have the form `jar:file:...!/defaults/app.properties`, which is not a standard filesystem path. Read via `InputStream`. If you need to process archive contents, use appropriate APIs such as `JarFile` or NIO `FileSystem` with clear lifecycle management.

### 5.4. Reading Properties with an Explicit Charset

Example reading a properties resource in UTF-8:

```java
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

Properties defaults = new Properties();

try (InputStream input =
         Main.class.getResourceAsStream("/defaults/app.properties")) {
    if (input == null) {
        throw new IllegalStateException("Missing default properties");
    }

    try (InputStreamReader reader =
             new InputStreamReader(input, StandardCharsets.UTF_8)) {
        defaults.load(reader);
    }
}
```

Using `InputStreamReader` with an explicit charset avoids depending on the default encoding. Distinguish `Properties.load(InputStream)` from `Properties.load(Reader)`: the `InputStream` overload uses traditional ISO-8859-1 rules, whereas the `Reader` overload uses the charset chosen when creating the reader.

### 5.5. Listing Multiple Duplicate Resources

If multiple JARs contain the same resource, `getResource` returns one result according to the class loader's search order. To diagnose or handle cases requiring all providers/resources, use `getResources`:

```java
import java.net.URL;
import java.util.Enumeration;

Enumeration<URL> resources =
    Main.class.getClassLoader().getResources(
        "META-INF/services/com.acme.spi.Plugin"
    );

while (resources.hasMoreElements()) {
    System.out.println(resources.nextElement());
}
```

If resources have duplicate names, do not rely on the first result unless that order is defined and controlled by your packaging. For SPI, prefer `ServiceLoader` over manually reading service files whenever possible.

## 6. Resources in JARs and Named Modules

### 6.1. Resources in a JAR

When a resource is packaged in a JAR, it resides at a path inside the archive:

```text
app.jar
├── com/acme/Main.class
└── defaults/app.properties
```

You can inspect JAR contents:

```bash
jar tf app.jar
```

Or use:

```bash
jar --list --file app.jar
```

If the resource is missing from the output, the issue lies in the packaging/build step rather than the working directory. If the resource is in the JAR yet the application fails to find it, check the path name, API call, class loader, and module encapsulation.

### 6.2. Resources in a Named Module

A module can contain classes and resources:

```text
src/
└── com.acme.app/
    ├── module-info.java
    └── com/
        └── acme/
            └── app/
                ├── Main.java
                └── messages.properties
```

Resources inside a package of a named module are subject to module encapsulation rules. An unopened package can prevent code in another module from accessing the resource via standard class loader APIs. This is a key difference when migrating a library from classpath to module path: previously readable resources may become inaccessible due to package encapsulation.

If an external framework needs to read resources or use deep reflection in a package, the module may need to open the package intentionally:

```java
module com.acme.app {
    opens com.acme.app to com.acme.framework;
}
```

`opens` grants deep reflective access to the specified module and allows resource access in the package per module rules. Only open packages that are truly necessary. `exports` primarily exposes public APIs to other modules; it does not replace `opens` when a framework needs deep reflection or access to encapsulated resources.

If a resource only serves the internal implementation of a module, access it from code in the owning module and keep the package internal. If a resource is data that other modules need to consume, design a clear API or open the package selectively rather than opening the entire module indiscriminately.

### 6.3. Default Resources vs. External Configuration

Distinguish two kinds of data:

- **Packaged default resources:** read-only data bundled with the application, such as templates, schemas, or default settings.
- **External deployment configuration:** data that varies by environment, such as connection details, log paths, endpoints, or resource limits.

Resources inside a JAR/module are generally not an appropriate place to override or store operational data. If the application needs environment-specific configuration, accept the path from arguments, system properties, or environment variables, then open it using `Files`.

Example:

```java
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

public final class AppConfig {
    public static Properties load() throws Exception {
        String configuredPath = System.getProperty(
            "app.config",
            System.getenv().getOrDefault(
                "APP_CONFIG",
                "config/app.properties"
            )
        );

        Path path = Path.of(configuredPath)
            .toAbsolutePath()
            .normalize();

        if (!Files.isRegularFile(path) || !Files.isReadable(path)) {
            throw new IllegalStateException(
                "Configuration file is not readable: " + path
            );
        }

        Properties properties = new Properties();
        try (InputStream input = Files.newInputStream(path);
             InputStreamReader reader =
                 new InputStreamReader(input, StandardCharsets.UTF_8)) {
            properties.load(reader);
        }

        return properties;
    }
}
```

Launch with a system property:

```bash
java -Dapp.config=/etc/acme/app.properties -cp "app.jar:lib/*" com.acme.Main
```

In this example, the `app.config` system property takes precedence; if absent, the application uses the `APP_CONFIG` environment variable; finally, it falls back to the default path relative to the working directory. This is an application-defined policy, not an automatic JVM precedence order.

Default resources can still serve as a fallback when no external configuration exists. In that case, clearly define how values are merged and never store sensitive data in resources packaged inside the artifact.

## 7. Context ClassLoader and Libraries/Frameworks

### 7.1. Why Are There Multiple Class Loaders?

The JVM can use multiple class loaders. Common loaders in a modern Java environment include:

- Bootstrap class loader: loads core platform classes.
- Platform class loader: loads platform/module classes assigned to this loader.
- Application class loader: typically loads the application classpath.

Application servers, plugin frameworks, or container environments can create their own class loaders. Consequently, a resource found by one class's class loader is not necessarily the same resource found by another class loader.

You can observe a class's loader:

```java
System.out.println(Main.class.getClassLoader());
System.out.println(Thread.currentThread().getContextClassLoader());
```

Classes belonging to the bootstrap loader may return `null` from `getClassLoader()`, because the bootstrap loader is represented specially.

### 7.2. Thread Context ClassLoader

Some frameworks and SPIs need to load implementations without knowing the caller class's class loader in advance. They can use the **Thread Context ClassLoader (TCCL)**:

```java
ClassLoader contextLoader =
    Thread.currentThread().getContextClassLoader();

if (contextLoader != null) {
    URL resource = contextLoader.getResource("plugin/defaults.properties");
    System.out.println(resource);
}
```

Add `import java.net.URL;` if using this snippet standalone.

The TCCL is typically set by a container or framework when creating a thread. It is useful for plugins and libraries that need visibility into the calling application's classes/resources. However, do not assume the TCCL is always non-null or is always the application class loader. When using it, check for null and understand who is responsible for setting it.

For Java SPI, prefer using:

```java
ServiceLoader<Plugin> plugins = ServiceLoader.load(Plugin.class);
```

This mechanism integrates with service configuration on both the classpath and module system. On the classpath, traditional providers can be declared in `META-INF/services`; in named modules, providers are declared with the `provides ... with ...` directive and consuming modules declare `uses`.

## 8. Where Should Resources Be Placed?

Choose the location based on usage purpose:

| Data Type | Appropriate Location | Access Method |
|---|---|---|
| Read-only default configuration | Resource inside JAR/module | `Class.getResourceAsStream` |
| Environment-specific configuration | External file or secret/config store | `Files.newInputStream` |
| Mutable user data | Configured data directory | `Path`, `Files` |
| Shared templates/schemas in a library | Resource in the library's package | `SomeLibrary.class.getResourceAsStream` |
| Plugin/service provider | SPI configuration or module descriptor | `ServiceLoader` |
| Log files or output files | Writable directory provisioned by deployment | Logging framework or `Files` |

Do not place writable files inside a JAR. A JAR is a deployment artifact, typically distributed in a read-only location or replaced as a whole during upgrades. Operational data needs an independent lifecycle, permissions, and backups.

Also avoid putting passwords or secrets into default resources, because anyone with read access to the artifact can extract those contents.

## 9. Diagnosing Common Errors

| Symptom | Common Cause | How to Check |
|---|---|---|
| `ClassNotFoundException` | Code calls `Class.forName` or a loader requests a class that cannot be found | Check classpath/module path, class name, and active loader |
| `NoClassDefFoundError` | A class needed for linking is absent or previously failed initialization | Read full stack trace; check dependencies and initial initialization errors |
| `FindException` / `ModuleNotFoundException` | Module is missing or module graph fails to resolve | Check `--module-path`, module name, `requires` |
| `getResource(...) == null` | Resource not packaged, wrong name, or inaccessible across module boundary | Check JAR contents, resource path, lookup API, and `opens` |
| `NoSuchFileException` | Relative filesystem path resolved from an unexpected working directory | Print `user.dir` and the absolute path |
| `AccessDeniedException` | Process user lacks read/write permissions | Check owner, permissions, mounts, and service/container policies |
| Runs in IDE, fails from JAR | IDE adds resources/classpath or sets a different working directory | Check artifact, actual launch command, Run Configuration |
| Resource found but characters read incorrectly | Inconsistent charset | Specify UTF-8 or the charset per data specification |
| Works on classpath, fails on module path | Package/resource encapsulated or dependency undeclared | Check descriptor, `requires`, `exports`, `opens` |

### 9.1. Printing Diagnostic Information at Startup

You can add temporary logging or a diagnostic mode:

```java
import java.net.URL;

public class StartupDiagnostics {
    public static void print() {
        System.out.println("user.dir = " +
            System.getProperty("user.dir"));
        System.out.println("java.version = " +
            System.getProperty("java.version"));
        System.out.println("java.class.path = " +
            System.getProperty("java.class.path"));
        System.out.println("jdk.module.path = " +
            System.getProperty("jdk.module.path"));
        System.out.println("Main loader = " +
            Main.class.getClassLoader());
        System.out.println("TCCL = " +
            Thread.currentThread().getContextClassLoader());

        URL resource =
            Main.class.getResource("/defaults/app.properties");
        System.out.println("Default resource = " + resource);
    }
}
```

Properties only reflect part of the configuration. For example, `java.class.path` does not list the entire module path. For modular applications, also inspect module resolution and descriptors.

### 9.2. Useful Commands

View runtime info and system properties:

```bash
java -version
java -XshowSettings:properties -version
```

View resolved modules:

```bash
java --show-module-resolution --module-path mods \
  --module com.acme.app/com.acme.app.Main
```

Inspect a JAR's module descriptor:

```bash
jar --describe-module --file app.jar
```

List resources and classes inside a JAR:

```bash
jar tf app.jar
```

When comparing environments, record the full launch command, working directory, relevant environment variables, Java version, classpath, module path, and actual artifact contents.

## 10. Practical Workflow from Source to Launch

Suppose an application has a default resource and an external deployment configuration:

```text
project/
├── src/
│   └── com/acme/
│       └── Main.java
├── resources/
│   └── defaults/
│       └── app.properties
├── config/
│   └── app.properties
└── lib/
    └── helper.jar
```

A clear deployment workflow:

1. **Compile:** output classes into the output directory.
2. **Package:** include default resources in the JAR at path `defaults/app.properties`.
3. **Prepare external configuration:** create an environment-specific config file in a location managed by the deployment system.
4. **Choose launch method:** pass the classpath or module path matching the packaging.
5. **Pass configuration:** use a system property or environment variable to specify the config file.
6. **Record working directory:** print `user.dir` and the absolute config path when diagnosing.
7. **Check resources:** use `getResourceAsStream` to read default resources; do not convert JAR URLs to `File`.
8. **Verify artifact:** use `jar tf` to confirm resources are actually inside the JAR.

Example classpath launch on Windows:

```powershell
java -Dapp.config="D:\apps\acme\config\app.properties" `
  -cp "D:\apps\acme\app.jar;D:\apps\acme\lib/*" `
  com.acme.Main
```

On Linux:

```bash
java -Dapp.config=/etc/acme/app.properties \
  -cp "/opt/acme/app.jar:/opt/acme/lib/*" \
  com.acme.Main
```

In real deployments, paths must match where files are mounted or installed. When running in a container, check both the paths inside the container and the permissions of the user running the application.

## 11. Startup Configuration Checklist

Before concluding that a resource or class is "missing", answer these questions:

- Does the launch command use `-cp`, `-jar`, or `--module-path`?
- Does the classpath include the directory/JAR containing the class or resource?
- Are required modules on the module path and resolved?
- If using `-jar`, does the manifest declare `Main-Class` and required dependencies?
- What is the actual working directory? Where does a relative path point after converting to an absolute path?
- Is the resource actually present in the output/JAR/module?
- Are you calling `Class.getResource` or `ClassLoader.getResource`; does the resource name follow the leading `/` rule properly?
- Is the resource inside a named module package that is not opened to the calling module?
- Do multiple JARs contain the same class/resource such that search order affects the result?
- Is the config file a packaged default resource or an external file? Is it readable?
- Is the charset specified explicitly?
- Do the IDE, service, scheduler, or container use the same command and working directory?

## 12. Takeaways

The classpath and module path determine where the JVM locates classes and packaged components. The working directory governs how relative filesystem paths are resolved. Resource lookup uses class or class loader APIs to read data packaged in directories, JARs, or modules. Deployment configuration files and writable data should generally live outside the artifact and be referenced via explicit configuration.

When an application works in the IDE but fails after packaging, check three things independently: whether classes/modules are loaded from the right location, whether the process is running from the expected working directory, and whether resources are packaged and accessed properly. Logging absolute paths, loaders, module resolution, and inspecting JAR contents usually pinpoints the root cause quickly.
