# Classpath Resources and How They Differ from External Filesystem Files

Java applications often need to read data outside source code: default configuration files, messages, templates, schemas, images, SQL scripts, or sample test data. Some data is packaged with the application inside resource directories and JARs; other data resides outside the application, such as configuration files supplied by operators on a server.

These two kinds of data are accessed differently. **Classpath resources** are located through a class loader or the module containing a class. **External filesystem files** are accessed using OS paths via APIs such as `Path` and `Files`. Confusing the two concepts commonly leads to bugs that appear only after packaging a JAR, path errors when launching from a different working directory, or configurations that cannot be updated after deployment.

## 1. What are resources and where are they placed?

Resources are data that a program needs to use other than Java source code compiled into `.class` files. Examples include:

- `application.properties` or `messages.properties`.
- JSON, XML, YAML, or CSV files containing initialization data.
- HTML, email, or report templates.
- JSON or XSD schemas, SQL files, and migration scripts.
- Images, icons, fonts, or binary data.
- Default configuration files and fixture data used in tests.

In a Java project following Gradle Java plugin or Maven conventions, resources typically reside in:

```text
src/
├── main/
│   ├── java/
│   │   └── com/example/App.java
│   └── resources/
│       ├── application.properties
│       ├── config/defaults.json
│       └── templates/welcome.html
└── test/
    ├── java/
    │   └── com/example/AppTest.java
    └── resources/
        └── fixtures/sample-user.json
```

`src/main/resources` holds resources for the main application. `src/test/resources` holds resources for tests. Build tools copy these resources into the corresponding output directories so they appear on the source set's classpath.

With the Gradle Java plugin, default outputs are typically:

```text
build/
├── classes/java/main/       # .class files of main source code
├── resources/main/          # Processed main resources
├── classes/java/test/       # .class files of test source code
└── resources/test/          # Processed test resources
```

With Maven, main resources are usually copied into `target/classes`, and test resources into `target/test-classes`. Output directories may change if the build is configured differently.

When packaging a JAR, main resources are typically placed into the archive alongside bytecode. For example:

```text
order-service-1.0.0.jar
├── META-INF/
│   └── MANIFEST.MF
├── com/
│   └── example/
│       └── OrderService.class
├── application.properties
├── config/
│   └── defaults.json
└── templates/
    └── welcome.html
```

Inside a JAR, resources reside at paths relative to the archive root. They are no longer necessarily individual files in a directory that the program can modify directly.

## 2. How do classpath resources differ from filesystem files?

| Characteristic | Classpath resource | External filesystem file |
|---|---|---|
| How located | Resource name looked up via class loader or module | OS `Path` |
| Common APIs | `Class.getResource`, `ClassLoader.getResource`, `getResourceAsStream` | `Path`, `Files`, `File` |
| Data source | Classpath directories, JARs, or modules | Directories, disks, volumes, or mounted filesystems |
| When packaged in JAR | May live inside the JAR | Typically remains in an external location managed by the deployment environment |
| Writability | Normally read-only; do not assume writability | Readable/writable if permissions and filesystem allow |
| Working directory dependence | Does not need to rely on current working directory | Relative paths usually depend on current working directory |
| Suitable purpose | Defaults, templates, schemas, immutable data shipped with the app | Deployment config, mutable data, logs, uploads, and user-supplied files |

For instance, `config/defaults.json` in `src/main/resources` is a classpath resource. Meanwhile, `/etc/order-service/application.properties` on a Linux machine is an external filesystem file. Even though both are text files, how they are located and their lifecycles differ.

An easy rule to remember: if data is packaged as part of the application and only needs to be read, treat it as a resource. If data is managed by operators or users outside the artifact, access it via a filesystem path.

## 3. Locating resources using Class

### 3.1. `Class.getResource`

`Class.getResource(String name)` searches for a resource relative to the class on which it is called. How the name is interpreted depends on its first character:

- If the name starts with `/`, the path is resolved from the resource/classpath root.
- If the name does not start with `/`, the path is resolved relative to the class's package.

Suppose the class is in package `com.example.config`:

```java
package com.example.config;

public class Settings {
    public void locate() {
        var relative = Settings.class.getResource("defaults.properties");
        var absolute = Settings.class.getResource("/config/defaults.properties");
    }
}
```

The two calls search two different locations:

| Call | Path searched |
|---|---|
| `Settings.class.getResource("defaults.properties")` | `com/example/config/defaults.properties` |
| `Settings.class.getResource("/config/defaults.properties")` | `config/defaults.properties` from the resource root |

If the file is at `src/main/resources/com/example/config/defaults.properties`, the first relative call matches. If the file is at `src/main/resources/config/defaults.properties`, the call starting with `/` matches.

`getResource` returns a `URL` if found, or `null` if no matching resource exists. Therefore, always handle the missing-resource case rather than assuming it is always found.

### 3.2. Reading data with `getResourceAsStream`

If your goal is to read content, `Class.getResourceAsStream` is often more convenient because it returns an `InputStream`:

```java
package com.example.config;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public class Settings {
    public Properties loadDefaults() throws IOException {
        Properties properties = new Properties();

        try (InputStream input = Settings.class.getResourceAsStream(
                "/config/defaults.properties")) {
            if (input == null) {
                throw new IllegalStateException(
                    "Missing resource: /config/defaults.properties");
            }
            properties.load(input);
        }

        return properties;
    }
}
```

`try-with-resources` ensures the stream is closed even if an exception occurs while reading. If the resource does not exist, `getResourceAsStream` returns `null`, so the example checks for it and reports a clear error.

For UTF-8 text files, use `InputStreamReader` with an explicit charset:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

public String readTemplate() throws IOException {
    try (var input = getClass().getResourceAsStream("/templates/welcome.html")) {
        if (input == null) {
            throw new IllegalStateException("Template not found");
        }

        try (var reader = new BufferedReader(
                new InputStreamReader(input, StandardCharsets.UTF_8))) {
            return reader.lines().collect(java.util.stream.Collectors.joining("\n"));
        }
    }
}
```

For binary data such as images or PDF files, keep the data as a byte stream or byte array; do not arbitrarily convert it to a `String`.

## 4. Locating resources using ClassLoader

### 4.1. `ClassLoader.getResource`

`ClassLoader.getResource(String name)` searches for a resource by a name resolved from the classpath root. Unlike `Class.getResource`, the name passed in must not have a leading `/`.

```java
ClassLoader loader = Thread.currentThread().getContextClassLoader();
var url = loader.getResource("config/defaults.properties");

if (url == null) {
    throw new IllegalStateException("Resource not found");
}
```

If using `Settings.class.getClassLoader()`, the resource is also looked up by name from the classpath root:

```java
var loader = Settings.class.getClassLoader();
try (var input = loader.getResourceAsStream("config/defaults.properties")) {
    if (input == null) {
        throw new IllegalStateException("Missing config/defaults.properties");
    }
    // Read input stream
}
```

Do not add a leading `/` to the resource name when calling `ClassLoader.getResource` or `getResourceAsStream`. For example, `"config/defaults.properties"` is the right form; `"/config/defaults.properties"` will typically not be found as intended.

### 4.2. Choosing Class or ClassLoader?

| API | Name syntax | Search scope |
|---|---|---|
| `SomeClass.class.getResource("name")` | Relative to the class's package | Resource in the class's context |
| `SomeClass.class.getResource("/path/name")` | From the resource root | Resource in the class's context |
| `classLoader.getResource("path/name")` | Always from the classpath root, no leading `/` | Resources visible to that class loader |

If a resource belongs to a specific class, `SomeClass.class.getResourceAsStream(...)` is often easier to read because relative names stay anchored to the class's package. If you are writing a framework or need to look up resources by class loader conventions, the `ClassLoader` API may be appropriate.

`Thread.currentThread().getContextClassLoader()` is commonly used in frameworks, containers, or libraries that need to use the class loader supplied by the calling environment. In simple applications, a specific class's loader is usually more predictable. Avoid changing class loaders arbitrarily without understanding the class-loading environment.

## 5. Why you should not convert every classpath resource into a File

When running from an IDE, resources often reside in a directory such as `build/resources/main` or `target/classes`. In that case, the URL may use the `file:` protocol and can be converted to a `Path`. However, once packaged, the resource may live inside a JAR:

```text
jar:file:/opt/apps/order-service.jar!/config/defaults.properties
```

This is a URL with the `jar:` protocol, not a standalone file path that `new File(...)` can open directly.

Error-prone example:

```java
// Unsafe for resources residing inside a JAR
var url = getClass().getResource("/config/defaults.properties");
File file = new File(url.getFile());
```

This code may run in the IDE yet fail after the application is packaged. Even when the URL uses `file:`, `url.getFile()` may contain encoded characters or spaces; do not manually parse URL strings into file paths.

If you only need to read the contents, use a stream:

```java
try (var input = getClass().getResourceAsStream("/config/defaults.properties")) {
    if (input == null) {
        throw new IllegalStateException("Resource not found");
    }
    // Read data directly from the stream
}
```

If you genuinely need a `Path` to pass to an API requiring a filesystem path, first check whether the resource is a physical file. For `file:` URLs, convert via URI:

```java
var url = getClass().getResource("/config/defaults.properties");
if (url == null) {
    throw new IllegalStateException("Resource not found");
}

if ("file".equals(url.getProtocol())) {
    var path = java.nio.file.Paths.get(url.toURI());
    // Can use path with Files when the resource is a physical file
} else {
    // e.g. jar: URL - read via stream or use archive-appropriate APIs
}
```

For resources inside a JAR, you can use `JarFile` or an NIO `FileSystem` if you truly must operate on paths inside an archive. Nevertheless, reading via a stream remains the simplest approach and depends least on packaging format.

## 6. External filesystem files: Path and Files

### 6.1. Absolute and relative paths

External filesystem files are located by filesystem paths. Modern Java encourages using `Path` and `Files` rather than starting with `File`.

```java
import java.nio.file.Path;

Path absolute = Path.of("/etc/order-service/application.properties");
Path relative = Path.of("config/application.properties");
```

An absolute path identifies a location from the filesystem root or corresponding volume. A relative path is resolved against the process's current working directory, not automatically against a class's package or the JAR's location.

You can check the current working directory:

```java
System.out.println(System.getProperty("user.dir"));
```

If a program is launched from different directories, `Path.of("config/app.properties")` can point to different files. This is a common reason why a program works in an IDE yet cannot find a file when run from a service manager or container.

### 6.2. Reading files with Files

For small text files:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path configPath = Path.of("/etc/order-service/application.properties");
String content = Files.readString(configPath, StandardCharsets.UTF_8);
```

For large files or line-by-line processing, use `Files.newBufferedReader`:

```java
try (var reader = Files.newBufferedReader(configPath, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        // Process each line
    }
}
```

For binary data, use `Files.newInputStream`, `Files.readAllBytes`, or APIs suitable for the file size. Avoid loading entire large files into memory unnecessarily.

### 6.3. Checking and writing files

Filesystem files can be created, modified, or deleted if permissions allow:

```java
Path output = Path.of("var/reports/result.txt");
Files.createDirectories(output.getParent());
Files.writeString(output, "Build completed\n", StandardCharsets.UTF_8);
```

The relative path in the example above still depends on the working directory. For production applications, obtain the output directory from explicit configuration or a data directory supplied by the deployment environment.

Before reading or writing, you can check:

```java
if (!Files.exists(configPath)) {
    throw new IllegalStateException("Config file does not exist: " + configPath);
}

if (!Files.isReadable(configPath)) {
    throw new IllegalStateException("Config file is not readable: " + configPath);
}
```

Pre-checking does not eliminate all I/O errors because the file or its permissions can change between the check and opening it. You still need to handle `IOException` on the actual operation.

## 7. Choosing resources or external files for application configuration?

An application often needs both:

- **Default configuration** shipped with the application, such as default timeouts or logger names. This can live in `src/main/resources`.
- **Environment-specific configuration** supplied by operators, such as database URLs, listening ports, or feature flags. This should usually live outside the JAR.

If all configuration is packaged inside the JAR, every database URL change or memory limit adjustment may require rebuilding and releasing the artifact. Conversely, placing all immutable templates and schemas on the external filesystem forces deployments to manage many separate files.

A common design is to package default configuration as a resource, then allow an external file or environment arguments to override values that need to change.

Example with properties:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

public final class AppConfiguration {
    public static Properties load() throws IOException {
        Properties properties = new Properties();

        // 1. Load default configuration bundled with the application
        try (InputStream input = AppConfiguration.class.getResourceAsStream(
                "/application-defaults.properties")) {
            if (input == null) {
                throw new IllegalStateException(
                    "Missing classpath resource: application-defaults.properties");
            }
            properties.load(input);
        }

        // 2. If an external configuration path is set, load it to override defaults
        String externalConfig = System.getProperty("app.config");
        if (externalConfig != null && !externalConfig.isBlank()) {
            Path path = Path.of(externalConfig);
            try (InputStream input = Files.newInputStream(path)) {
                properties.load(input);
            }
        }

        return properties;
    }

    private AppConfiguration() {
    }
}
```

Running the application with an external configuration file:

```bash
java -Dapp.config=/etc/order-service/application.properties -jar order-service.jar
```

In this example, the resource file provides default values. If the `app.config` property is passed, the external file is loaded afterward and can override matching keys. This allows a single artifact to run across environments without repackaging.

`Properties.load(InputStream)` interprets characters using the traditional ISO-8859-1 and Unicode-escape convention of properties files. If a `.properties` file is saved in UTF-8 and needs to be read as UTF-8, use a `Reader`:

```java
try (var reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    properties.load(reader);
}
```

For UTF-8 resources, similarly wrap `InputStream` in `InputStreamReader` with `StandardCharsets.UTF_8`. Keep encoding consistent between file creation and reading.

## 8. Classpath resources in JARs and across multiple libraries

### 8.1. A classpath can contain directories and JARs

A classpath is not just a single directory. It can contain multiple output directories and multiple JARs. For example, when running Java:

```bash
java -cp "build/classes/java/main:build/resources/main:lib/*" com.example.Main
```

On Windows, the classpath entry separator is `;` instead of `:`:

```bat
java -cp "build\classes\java\main;build\resources\main;lib\*" com.example.Main
```

When running with `-jar`, Java uses the specified JAR as an executable archive along with the appropriate classpath settings from the manifest or packaging mechanism. Do not assume external `-cp` arguments will be combined the same way as when running a regular main class with `-jar`.

### 8.2. Duplicate resource names

Multiple JARs can contain a resource with the same name, such as `META-INF/services/...` or `config/defaults.properties`. When calling `ClassLoader.getResource`, the first matching URL in search order is normally returned. Classpath or class loader order can affect the result.

If you need to list all resources sharing a name, use `getResources`:

```java
var loader = Thread.currentThread().getContextClassLoader();
var resources = loader.getResources("META-INF/services/com.example.Plugin");

while (resources.hasMoreElements()) {
    System.out.println(resources.nextElement());
}
```

This is useful for service providers or plugin discovery. If an application uses a generic config filename matching a library's file, the result can depend on search order. Choose clearly namespaced resource names, such as `com/example/order/config/defaults.properties`.

### 8.3. Resources in executable/fat JARs

Some framework plugins package dependencies into an executable JAR with a custom layout. Resources may sit inside nested archives or be served by a custom class loader. Using `getResourceAsStream` keeps your code less coupled to archive layout than trying to construct a `File` from a URL.

When using a library or framework with its own class loader, follow the resource APIs provided by that framework if it has specific conventions. Avoid assuming resources always live in a flat JAR or always have the `file:` protocol.

## 9. Resources in the Java Platform Module System (JPMS)

The classpath and module path have different packaging models. When an application uses JPMS, resources can belong to a named module rather than simply being an entry on an unnamed classpath.

### 9.1. Resources belonging to a module

A module can contain resources in the same package as its classes:

```text
src/main/java/
└── com/example/orders/
    ├── module-info.java
    ├── OrderService.java
    └── defaults.properties
```

Within a class in that module, you can look up the resource relatively:

```java
package com.example.orders;

public class OrderService {
    public void loadDefaults() {
        try (var input = OrderService.class.getResourceAsStream("defaults.properties")) {
            if (input == null) {
                throw new IllegalStateException("defaults.properties not found");
            }
            // Read resource belonging to this module
        } catch (java.io.IOException e) {
            throw new RuntimeException(e);
        }
    }
}
```

When a resource belongs to a named module, module encapsulation rules can affect access from other modules. A resource inside a module's package does not automatically become publicly accessible simply because a JAR file contains it.

### 9.2. `exports` and `opens` do not serve the same purpose

In `module-info.java`:

```java
module com.example.orders {
    exports com.example.orders.api;
    opens com.example.orders.config;
}
```

- `exports` allows other modules to access public types in the exported package under JPMS rules.
- `opens` allows deep reflective access to the package at runtime and also governs resource access under module rules.

If another module needs to read a resource located inside a package of `com.example.orders`, that package may need to be opened to the calling module. You can open it to a specific module rather than to all modules:

```java
module com.example.orders {
    opens com.example.orders.config to com.example.config.reader;
}
```

Use `opens` only for the necessary packages. `exports` is not a substitute for opening resources or enabling deep reflection.

### 9.3. Module API for reading resources

`Module` provides `getResourceAsStream(String name)` to access resources by module. The resource name is passed as a relative path inside the module, without a leading `/`:

```java
Module module = OrderService.class.getModule();

try (var input = module.getResourceAsStream("com/example/orders/defaults.properties")) {
    if (input == null) {
        throw new IllegalStateException("Module resource not found");
    }
    // Read data
}
```

For resources inside packages, access from other modules is subject to JPMS encapsulation and package openness rules. Code inside the module itself can access its own module's resources; when sharing resources across module boundaries, design `opens` and access permissions intentionally.

## 10. Customizing resource directories in Gradle and Maven

### 10.1. Gradle sourceSets

The Java plugin uses `src/main/resources` and `src/test/resources` by default, though additional directories can be configured:

```groovy
sourceSets {
    main {
        resources {
            srcDir 'src/shared-resources'
        }
    }
}
```

During a build, resources from the declared directories are processed and placed into the source set's resource output. If multiple directories contain files with the same relative path, define handling rules to avoid order-dependent results or duplicate errors depending on configuration.

You can configure the resource processing task—for example, excluding certain files from the output:

```groovy
tasks.named('processResources') {
    exclude '**/*.bak'
}
```

### 10.2. Maven resources

Maven uses `src/main/resources` and `src/test/resources` by default. You can configure other directories in `pom.xml`:

```xml
<build>
    <resources>
        <resource>
            <directory>src/main/resources</directory>
            <filtering>false</filtering>
        </resource>
        <resource>
            <directory>src/shared-resources</directory>
            <filtering>false</filtering>
        </resource>
    </resources>
</build>
```

The Maven Resources Plugin copies resources into the output directory according to configuration. `filtering` can substitute placeholders with properties during the build. Enable filtering only for text files requiring substitution; do not apply it indiscriminately to images, fonts, archives, or binary data, as their contents can be corrupted.

Gradle also provides resource processing and substitution mechanisms via `CopySpec`, such as `expand`. Clearly specify which files are processed and which values are baked into the artifact. If the same JAR is released across multiple environments, baking environment-specific values into resources at build time reduces artifact reusability.

## 11. Testing resources

Resources in `src/test/resources` are placed on the test runtime classpath. Tests can read fixtures using the same resource APIs:

```java
package com.example;

import org.junit.jupiter.api.Test;

import java.io.InputStream;

import static org.junit.jupiter.api.Assertions.assertNotNull;

class OrderServiceTest {
    @Test
    void loadsFixture() {
        try (InputStream input = getClass().getResourceAsStream(
                "/fixtures/sample-user.json")) {
            assertNotNull(input, "Fixture should be available on the test classpath");
        } catch (java.io.IOException e) {
            throw new RuntimeException(e);
        }
    }
}
```

Do not write tests that rely solely on paths like `src/test/resources/fixtures/sample-user.json`. That path may exist in a source checkout, yet it does not reflect how the application locates resources when running from the test classpath or a JAR.

To verify that the final artifact contains a resource, inspect the JAR contents or run an integration test against the packaged artifact. Finding a resource on the test classpath does not automatically prove that the resource was included in the main JAR.

## 12. Common errors and how to fix them

| Symptom | Possible cause | How to check or fix |
|---|---|---|
| `getResource` returns `null` | Wrong name, wrong letter case, resource not copied, or wrong leading `/` rule | Inspect the resource in output/JAR and verify leading `/` usage |
| Works in IDE but JAR cannot find resource | Code converts URL to `File`, or resource was not packaged | Use `getResourceAsStream`; inspect JAR contents |
| Config file not found when run as a service | Using relative path dependent on working directory | Pass absolute path or explicit directory config |
| `FileNotFoundException` on paths with spaces | Taking `URL.getFile()` directly to construct a `File` | For resources, read via stream; for `file:` URLs, convert via URI |
| Resource returns stale content | Reading resource packaged inside JAR or stale build output | Verify resource source, rebuild if needed, or move mutable config outside |
| Resource with duplicate name loaded from another library | Multiple classpath entries contain the same name | Use a distinct namespace or `getResources` to list them |
| JPMS prevents another module from reading a resource | Package containing resource is not open to caller | Check `module-info` and open the right package/module if needed |
| Vietnamese characters are garbled | Read charset does not match file encoding | Use explicit UTF-8 with `Reader` or corresponding API |
| Image or font files corrupted after build | Binary resources went through filtering/expand | Disable filtering for binary files |

When a resource is missing, determine which source set it belongs to, which output directory it gets copied to, and whether it is present in the artifact. Then verify the resource name and lookup API. Do not start by changing paths wholesale across the source code.

## 13. Workflow for diagnosing missing resources

You can check step by step:

1. **Identify the data type:** is it a packaged resource or a file supplied by the deployment environment?
2. **Locate the source file:** is the file in `src/main/resources`, `src/test/resources`, or a directory outside the project?
3. **Inspect build output:** did Gradle copy it to `build/resources/main` or did Maven copy it to `target/classes`?
4. **Inspect the artifact:** if the error only happens when running the JAR, list the JAR contents and verify the resource path.
5. **Check naming rules:** does `Class.getResource` use the right relative/absolute name; does `ClassLoader.getResource` omit any leading `/`?
6. **Check modules:** if using JPMS, is the package encapsulated against the caller?
7. **Check the filesystem:** if it is an external file, print the resolved path and `user.dir`, then verify permissions.

Useful commands:

```bash
# Gradle: run resource processing
./gradlew processResources

# Maven: process main resources via the process-resources phase
./mvnw process-resources

# List JAR contents
jar tf build/libs/order-service-1.0.0.jar
```

The actual JAR name and path depend on project configuration. With Maven, JARs are usually in `target/`; with the Gradle Java plugin, they are usually in `build/libs/`.

## 14. Security and operations when reading external files

External filesystem files are typically supplied by operators or users, so access permissions and path validity must be considered.

- Do not trust arbitrary paths from requests or user input. Restrict accessible root directories and prevent path traversal.
- Do not embed tokens, passwords, or private keys into default resources packaged inside JARs.
- Restrict read/write permissions on configuration files and data directories to the application's service account.
- Handle missing files, unreadable files, or invalid contents with clear error messages.
- Do not dump entire sensitive configuration contents into diagnostic logs.
- If a file can change while the application is running, define a reload and synchronization policy instead of assuming immutable contents.

Treat classpath resources as data shipped with the artifact and typically immutable throughout the runtime lifecycle. For external files, identify who owns the file, who can modify it, and how the application reacts when it changes.

## 15. Practice exercise

An `order-service` application has the structure:

```text
src/main/resources/
├── application-defaults.properties
├── templates/receipt.html
└── schemas/order.json

src/test/resources/
└── fixtures/order-created.json
```

At deployment, the operations team supplies `/etc/order-service/application.properties`. Determine:

1. Which API should be used to access `application-defaults.properties`, `receipt.html`, and `order.json`?
2. Which classpath does `fixtures/order-created.json` appear on?
3. Why should you not create a `File` directly from the URL of `receipt.html`?
4. If using `Class.getResource` from `com.example.receipt.ReceiptRenderer`, what relative name points to a resource in the same package and what name points from the root?
5. If using `ClassLoader.getResource`, should you add a leading `/` to the resource name?
6. Should the external configuration file be read using `Path`/`Files` or a class loader? Why?
7. How can the external configuration override default values in the resource?
8. If the application migrates to JPMS and another module needs to read a resource in an internal package, which rules must be considered?

You can verify this yourself by reading resources in a test, running `./gradlew processResources` or `./mvnw process-resources`, packaging the JAR, and running `jar tf` to see whether the resources are inside the artifact. Try launching from a different working directory to observe the difference between resource lookups and relative filesystem paths.

When designing how data is read in Java, first identify whether that data belongs to the artifact or to the deployment environment. Classpath resources suit default, immutable data packaged with the application; `Path` and `Files` suit external files whose location and lifecycle are managed by operations. Choosing the right model keeps programs working reliably across IDEs, classpaths, JARs, and production environments.
