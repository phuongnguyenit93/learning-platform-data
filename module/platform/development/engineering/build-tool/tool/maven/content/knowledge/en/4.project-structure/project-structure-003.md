# `src/main/resources` and Application Resources in Maven

## 1. What is `src/main/resources` used for?

In a Maven Java project, the application's Java source code typically resides in `src/main/java`, while **resources that need to be placed on the runtime classpath** are placed in `src/main/resources`. Resources can be `.properties` files, text templates, JSON, XML, SQL, localized messages, public certificates, or small images that the application needs to read.

Maven uses directory conventions to handle them during the build: for a standard JAR project, files in `src/main/resources` are copied into **`target/classes`**, preserving their relative paths. When packaged with the `package` phase, they usually become **entries inside the JAR** alongside the Java bytecode. As a result, the application can read resources via the **classpath** without depending on the current working directory.

Three important concepts to distinguish from the start:

- `src/main/resources` is the **source location of resources in the project**, not a path required to exist when deploying the JAR.
- `target/classes` is the **build output** containing `.class` files and processed/copied resources. You should not manually edit files here because subsequent builds may overwrite them.
- The classpath is the JVM's **mechanism for locating classes and resources**. It can point to a directory like `target/classes` or to a JAR file; a classpath resource is not necessarily a regular `java.io.File`.

This article builds a runnable Java 17 project that reads a `.properties` configuration and a UTF-8 message template. Afterward, we observe how resources flow through the build, into the JAR, and during program execution.

## 2. Example Directory Tree

Create a Maven project `resources-demo`:

~~~text
resources-demo/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── com/
        │       └── example/
        │           └── App.java
        └── resources/
            ├── config/
            │   └── app.properties
            └── templates/
                └── greeting.txt
~~~

Here:

| Path | Role |
| --- | --- |
| `pom.xml` | Declares project coordinates, Java release, and Maven configuration. |
| `src/main/java/com/example/App.java` | Java class that reads and uses the resources. |
| `src/main/resources/config/app.properties` | Key-value configuration pairs for the application. |
| `src/main/resources/templates/greeting.txt` | UTF-8 text message template. |
| `target/classes/config/app.properties` | Copied resource that appears after Maven processes resources. |
| `target/classes/templates/greeting.txt` | Message template copied after build. |

The subdirectories `config/` and `templates/` have no special meaning to Maven; we choose them to organize content clearly. The path **relative to `src/main/resources`** becomes the path used to look up the resource on the classpath.

For example, the file at `src/main/resources/config/app.properties` has the classpath resource name **`config/app.properties`**. Do not include the `src/main/resources` prefix in the resource name when loading via a ClassLoader.

You can create the directories using Bash on Linux/macOS:

~~~bash
mkdir -p resources-demo/src/main/java/com/example
mkdir -p resources-demo/src/main/resources/config
mkdir -p resources-demo/src/main/resources/templates
cd resources-demo
~~~

Or using Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force -Path "resources-demo\src\main\java\com\example" | Out-Null
New-Item -ItemType Directory -Force -Path "resources-demo\src\main\resources\config" | Out-Null
New-Item -ItemType Directory -Force -Path "resources-demo\src\main\resources\templates" | Out-Null
Set-Location resources-demo
~~~

Then create the files below using a text editor and save them as UTF-8. Directory creation commands do not automatically create file contents.

## 3. Creating `pom.xml` for a Java 17 Project

At the root directory `resources-demo`, create `pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>resources-demo</artifactId>
    <version>1.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

This POM intentionally **does not declare `<resources>`**. Maven already has a default convention for `src/main/resources`, so a simple example needs no extra configuration. `maven.compiler.release` targets Java 17; the `project.build.sourceEncoding` property tells supporting plugins the charset of source code/text resources. The Maven Compiler Plugin version is explicitly declared so Java 17 compilation does not rely on the default compiler plugin version chosen by Maven.

The expected JAR file after `mvn package` is `target/resources-demo-1.0-SNAPSHOT.jar`. Because the example does not configure a `Main-Class` manifest attribute yet, we will run it using `java -cp` rather than relying on `java -jar`.

## 4. Creating Configuration Resources and Message Templates

The file **`src/main/resources/config/app.properties`** contains:

~~~properties
app.name=Demo tài nguyên Maven
~~~

The file **`src/main/resources/templates/greeting.txt`** contains:

~~~text
Xin chào, {name}!
~~~

These files need to be saved in **UTF-8** so Vietnamese diacritics are preserved. In the template above, `{name}` is just a placeholder handled by our own Java code; Maven does not automatically interpret or replace that content.

A `.properties` file uses basic `key=value` syntax. Multiple configuration pairs can be stored:

~~~properties
app.name=Demo tài nguyên Maven
app.mode=local
~~~

However, the program below only needs `app.name`. Placing this file under `src/main/resources` does not turn it into environment variables or cause Java to load it automatically: **the program must explicitly request to read it**.

## 5. Writing Java Code to Read Resources from the Classpath

Create the file **`src/main/java/com/example/App.java`**:

~~~java
package com.example;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

public final class App {
    private App() {
    }

    public static void main(String[] args) throws IOException {
        Properties config = new Properties();

        try (InputStream input =
                     App.class.getResourceAsStream("/config/app.properties")) {
            if (input == null) {
                throw new IllegalStateException(
                        "Không tìm thấy config/app.properties trên classpath");
            }
            config.load(new InputStreamReader(input, StandardCharsets.UTF_8));
        }

        String template;
        try (InputStream input = App.class.getClassLoader()
                .getResourceAsStream("templates/greeting.txt")) {
            if (input == null) {
                throw new IllegalStateException(
                        "Không tìm thấy templates/greeting.txt trên classpath");
            }
            template = new String(input.readAllBytes(), StandardCharsets.UTF_8)
                    .strip();
        }

        System.out.println("Ứng dụng: " + config.getProperty("app.name"));
        System.out.println(template.replace("{name}", "Maven"));
    }
}
~~~

This is **a complete Java 17 program**: it uses no libraries outside the JDK, needs no framework, and does not access files using absolute machine paths. Both resource-reading styles are used to illustrate the APIs:

- `App.class.getResourceAsStream("/config/app.properties")`: a method on `Class`. **The leading `/`** indicates an absolute path starting from the **classpath root**. Without `/`, the resource name is resolved relative to the `App` class's package, i.e., `com/example`.
- `App.class.getClassLoader().getResourceAsStream("templates/greeting.txt")`: a method on `ClassLoader`. The passed name must be relative to the **classpath root**, normally **without a leading `/`**.
- Both return an `InputStream` if found. If not found, they normally return **`null`**; therefore, the program checks for `null` before reading to avoid an unclear `NullPointerException`.
- `try-with-resources` closes the stream when reading finishes, even if an exception occurs. This is the proper way to manage I/O resources.
- `StandardCharsets.UTF_8` explicitly defines how bytes are decoded into characters. `InputStreamReader` enables `Properties.load(Reader)` to read UTF-8 Unicode text properly.
- `input.readAllBytes()` is suitable for the very small sample file in this example. For large files, read via streams or buffers so the entire content is not held in RAM.
- `String.strip()` removes trailing newlines/whitespace in the template; `replace("{name}", "Maven")` produces the output message.

**Why does `Properties.load(new InputStreamReader(..., UTF_8))` matter?** The traditional `Properties.load(InputStream)` call interprets bytes according to the properties format's ISO-8859-1 rule rather than assuming every file is UTF-8. To read Vietnamese characters like `tài nguyên` directly, use **`load(Reader)` with an explicit charset** as shown above. If a file contains only ASCII and Unicode escapes, the two approaches may produce equivalent results, but they are not identical APIs regarding encoding.

## 6. Building, Inspecting Resource Copies, and Running the Application

First, check the tools:

~~~bash
mvn --version
java -version
javac -version
~~~

Use JDK 17 or higher and a Maven installation that runs with that JDK. Run in the directory containing `pom.xml`:

~~~bash
mvn clean package
~~~

Maven processes resources in the **`process-resources`** phase of the build lifecycle. For this JAR project, the Maven Resources Plugin copies resources in `src/main/resources` to `target/classes`; then the Maven Compiler Plugin compiles Java classes and the `package` phase creates the JAR file.

The successful completion log typically includes:

~~~text
[INFO] BUILD SUCCESS
~~~

Inspect the directory after the build:

~~~text
resources-demo/
├── pom.xml
├── src/
│   └── main/
│       ├── java/com/example/App.java
│       └── resources/
│           ├── config/app.properties
│           └── templates/greeting.txt
└── target/
    ├── classes/
    │   ├── com/example/App.class
    │   ├── config/app.properties
    │   └── templates/greeting.txt
    └── resources-demo-1.0-SNAPSHOT.jar
~~~

The tree above shows only the key files: Maven may create additional metadata or report directories inside `target`.

Run directly from the built classes directory:

~~~bash
java -cp target/classes com.example.App
~~~

**Exact expected stdout:**

~~~text
Ứng dụng: Demo tài nguyên Maven
Xin chào, Maven!
~~~

Next, run **the classes and resources directly from inside the JAR**:

~~~bash
java -cp target/resources-demo-1.0-SNAPSHOT.jar com.example.App
~~~

**Exact expected stdout remains:**

~~~text
Ứng dụng: Demo tài nguyên Maven
Xin chào, Maven!
~~~

This is key proof: the same classpath paths `config/app.properties` and `templates/greeting.txt` work whether the classpath points to `target/classes` **or** the JAR. When moving the JAR to another machine, you do not need to ship the `src/main/resources` tree alongside it to read the two files already packaged in the JAR.

You can list entries inside the JAR using the JDK tool:

~~~bash
jar tf target/resources-demo-1.0-SNAPSHOT.jar
~~~

Look for entries named:

~~~text
com/example/App.class
config/app.properties
templates/greeting.txt
~~~

The complete list will also include metadata such as `META-INF/`. The resource path inside the JAR is **`config/app.properties`**, not `src/main/resources/config/app.properties`.

The command `java -jar target/resources-demo-1.0-SNAPSHOT.jar` **will not necessarily work** with this POM because the manifest does not yet declare `Main-Class`. To run the example properly and verifiably, use `java -cp ... com.example.App` as shown above.

## 7. How Do Classpath and Filesystem Paths Differ?

Suppose the program is run inside the project root directory; you might be tempted to try:

~~~java
new java.io.File("src/main/resources/config/app.properties");
~~~

This is a filesystem path **relative to the working directory** of the Java process. It may work in a development environment when run from the project directory, but typically fails when only the JAR file is deployed in a different directory. That is why you should not use `new File("src/main/resources/...")` to read packaged resources.

Similarly, calling `getResource(...)` and converting the URL into a `Path`/`File` is not safe in all cases: when a resource lives inside a JAR, the URL typically uses the `jar:` scheme rather than a regular `file:` path. Using `getResourceAsStream` is the right approach when you only want to read bytes regardless of whether the source is a directory or a JAR.

Comparison:

| Need | Suitable reading approach | Notes |
| --- | --- | --- |
| Read a file packaged with the application | `Class.getResourceAsStream` or `ClassLoader.getResourceAsStream` | Use a path relative to the classpath. |
| Read an external file at a fixed path, such as a deployment environment config file | `Files.newInputStream(Path)`, `Files.readString(Path, charset)` | The file path must be provided by the runtime environment; do not assume the file is inside the JAR. |
| Write data at runtime | External data directory outside the JAR, database, or authorized storage | Resources packaged inside a JAR are not runtime write targets. |
| Read part of a large file | Use a stream and buffer | Avoid `readAllBytes()` if size is large or unbounded. |

**Classpath resources** are generally ideal for assets that ship with the source code version: default messages, templates, sample data, schemas, or public default configuration files. **Deployment configurations** often differ across environments (database addresses, ports, credentials, storage paths), so they usually need an appropriate external configuration mechanism rather than hardcoding every value inside the JAR.

## 8. `src/main/resources` and `src/test/resources`

Maven distinguishes resources used when running the application from resources dedicated to testing:

~~~text
src/
├── main/
│   ├── java/
│   └── resources/
│       └── config/app.properties
└── test/
    ├── java/
    └── resources/
        └── fixtures/sample.json
~~~

- `src/main/resources` is processed in the `process-resources` phase, usually placed into `target/classes`, and included in the main JAR artifact.
- `src/test/resources` is processed in the `process-test-resources` phase, usually placed into `target/test-classes` so tests can access it when executed.
- For a standard JAR, `src/test/resources` **is not packaged into the main application JAR**. It holds test data such as JSON/XML fixtures, parser input files, mock data, or test configurations.

A Maven test can read `fixtures/sample.json` from the test classpath without knowing the machine path of `src/test/resources`. When tests run, the classpath usually includes both `target/test-classes` and `target/classes`; if a **resource has the exact same name and path** in both test and main, the test resource may shadow the application resource depending on classpath order. Therefore, use clear names/paths and inspect the actual data used if test results look unexpected.

Do not place real secrets or personal data into fixtures committed to the repository. They could end up in Git history or CI artifacts.

## 9. How Does Maven Handle Resources by Default?

For a standard Java JAR project without custom resource settings, Maven takes matching resources in `src/main/resources` and copies them to the default output directory `target/classes`. Key characteristics:

1. **Preserves relative directory structure.** `images/logo.png` at the resource root will be named `images/logo.png` on the classpath/JAR.
2. **Copies content as resources**, without compiling `.properties`, `.txt`, or `.png` files into Java bytecode.
3. **Resource filtering is disabled by default for application resources in the example configuration.** Strings like `@project.version@` usually remain unchanged unless filtering is configured.
4. **Does not automatically scan arbitrary directories.** If you place files outside the resource directories declared to Maven, Maven will not automatically include them in the artifact.
5. **`mvn clean`** deletes old build outputs per the clean configuration; thus, after editing resources, running `mvn clean package` ensures no stale files in `target` cause confusion.

You can check that resources are copied **before Java compilation** with:

~~~bash
mvn resources:resources
~~~

This directly invokes the `resources` goal of the Maven Resources Plugin. In real projects, this syntax may use the plugin version resolved from configuration; to verify a full build, still run the standard lifecycle command `mvn clean package`. You do not need to call that goal separately before every normal build.

## 10. When Do You Need to Configure `<resources>` in `pom.xml`?

When deviating from default conventions or wanting to customize which resources are copied, you can declare `<resources>` inside `<build>`.

### 10.1. Filtering Resources with `includes` / `excludes`

The example below **is only a configuration snippet** to insert inside the POM's `<build>` element, alongside `<plugins>`. It selects `.properties` and `.txt` files to copy, omitting all other files:

~~~xml
<resources>
    <resource>
        <directory>src/main/resources</directory>
        <includes>
            <include>**/*.properties</include>
            <include>**/*.txt</include>
        </includes>
        <filtering>false</filtering>
    </resource>
</resources>
~~~

With this configuration, `config/app.properties` and `templates/greeting.txt` are still copied; an `images/logo.png` file in the same directory will not be copied because it does not match `includes`. **Once `<resources>` is explicitly declared, you must include all directories and file types you want packaged.** Do not assume the default configuration still automatically adds all files in `src/main/resources`.

To change the output directory inside `target/classes`, a resource can also use `<targetPath>`; this feature is useful in some specialized packaging setups but is unnecessary for the default layout.

### 10.2. Resource Filtering: Replacing Placeholders at Build Time

**Filtering** means Maven replaces recognized expressions in resource files with configuration values at **build time**, before placing the files into `target/classes`. For instance, suppose you add `src/main/resources/build-info.properties`:

~~~properties
build.version=@project.version@
~~~

When resource filtering is enabled for `.properties` files, the Maven Resources Plugin can replace `@project.version@` with the POM's version `1.0-SNAPSHOT`:

~~~properties
build.version=1.0-SNAPSHOT
~~~

This value is baked in at **build time**. If you move the built JAR to another machine, it does not automatically update to match that machine's environment variables.

To filter only `.properties` files while **not filtering other files**, you can use the following snippet inside `<build>`:

~~~xml
<resources>
    <resource>
        <directory>src/main/resources</directory>
        <includes>
            <include>**/*.properties</include>
        </includes>
        <filtering>true</filtering>
    </resource>
    <resource>
        <directory>src/main/resources</directory>
        <excludes>
            <exclude>**/*.properties</exclude>
        </excludes>
        <filtering>false</filtering>
    </resource>
</resources>
~~~

This snippet defines two non-overlapping groups: `.properties` files are filtered; all remaining files are copied verbatim. Use it to **replace the previous custom `<resources>` section**, rather than adding multiple `<resources>` blocks side by side. In the initial simple example, you do not need to enable filtering.

**Do not indiscriminately enable filtering for images, fonts, archives, PDFs, or binary files.** Processing them as text can corrupt bytes and render the resource unreadable. Filtering can also accidentally replace placeholder strings that the application expects to process at runtime. For Unicode content, keep encoding consistent; `project.build.sourceEncoding` and relevant Maven Resources Plugin settings must match the actual file charset.

**Filtering is not a mechanism for embedding passwords/secrets into a JAR.** Values substituted at build time remain verbatim inside the artifact and can be easily extracted. For secrets or environment-dependent settings, use external configuration mechanisms, environment variables, or a secret manager provided by the operational environment.

## 11. Common Misconceptions and Errors

| Symptom | Likely explanation | How to check and fix |
| --- | --- | --- |
| `getResourceAsStream(...)` returns `null` | Wrong resource name, file missing from classpath, case mismatch, or copy step has not run. | Check `src/main/resources`, `target/classes`, and `jar tf`; match exact characters in the filename. |
| Works in IDE but resource is missing when running JAR | Code uses a filesystem path like `src/main/resources/...` or the IDE adds source folders to classpath. | Switch to a classpath stream; verify the resource is inside the JAR. |
| `App.class.getResourceAsStream("config/app.properties")` not found | `Class.getResourceAsStream` without `/` resolves relative to package `com/example`. | Use `App.class.getResourceAsStream("/config/app.properties")` or ClassLoader with `"config/app.properties"`. |
| `ClassLoader.getResourceAsStream("/config/app.properties")` not found | ClassLoader typically expects a path relative to root without a leading `/`. | Use `"config/app.properties"`. |
| Vietnamese text garbled like `Ã...` | File charset differs from read charset; or `Properties.load(InputStream)` used on UTF-8. | Save as UTF-8, load with `Properties.load(Reader)` and `StandardCharsets.UTF_8`; read text as UTF-8. |
| Resource names behave differently between Windows and Linux | Filename case mismatch; OS/filesystems have different case sensitivity rules. | Use consistent naming and verify exact case. |
| `.png` file corrupted after build | Resource filtering mistakenly processed binary files. | Place binaries in a resource group with `<filtering>false</filtering>` and rebuild. |
| Placeholder like `@project.version@` is not replaced | Resource filtering is not enabled, or file is excluded from the filtered group. | Check `<resources>`, `includes`, placeholder syntax, and output in `target/classes`. |
| File exists in source but is missing from JAR | File placed in wrong folder, excluded by `excludes`, or build not re-run. | Check resources configuration, `mvn clean package`, and `jar tf`. |
| Resource read successfully, but cannot be written/modified at runtime | An entry inside a JAR is not a directly writable config file. | Write to an application-controlled location outside the JAR. |
| Output remains stale after editing file | Running a previously built artifact or invoking the wrong JAR. | Run `mvn clean package`, check artifact timestamp/path and actual classpath. |

A good diagnostic principle is to check sequentially: **does the source file exist → did Maven copy it into `target/classes` → does the JAR have the matching entry → does the runtime classpath contain that directory/JAR → are the resource name and reading code accurate**. Do not rewrite stream-reading code before confirming the artifact contains the resource.

## 12. Hands-On Practice and Verification

On the `resources-demo` project just created, perform sequentially:

1. Run `mvn clean package` and confirm `BUILD SUCCESS`.
2. Locate `target/classes/config/app.properties` and `target/classes/templates/greeting.txt`. Compare contents with the source files.
3. Run `jar tf target/resources-demo-1.0-SNAPSHOT.jar` and confirm both resources appear at their relative paths.
4. Run `java -cp target/resources-demo-1.0-SNAPSHOT.jar com.example.App` and verify the exact two lines of stdout.
5. Edit `templates/greeting.txt` to `Chúc bạn học tốt, {name}!`, run `mvn clean package` again, and run the application. The first line stays the same; the second line should become `Chúc bạn học tốt, Maven!`.
6. Change the path from `templates/greeting.txt` to `templates/missing.txt` in Java, build, and run again. Observe the exception reporting the missing resource; revert the path and verify.
7. Try adding `src/test/resources/fixtures/data.txt` and verify that this resource is not automatically included in the main application JAR.

**Self-assessment questions:** Why does classpath-based resource loading still work from a JAR? Why is the source path `src/main/resources/config/app.properties` not the resource name when using ClassLoader? How do `Class.getResourceAsStream` and `ClassLoader.getResourceAsStream` differ regarding `/`? Does filtering happen at build time or runtime? Why should sensitive configuration files be kept outside the JAR?

When you can answer using your own build and execution results, you understand the role of `src/main/resources` in the Maven lifecycle: **source resources → process-resources → target/classes → JAR packaging → reading from classpath**.
