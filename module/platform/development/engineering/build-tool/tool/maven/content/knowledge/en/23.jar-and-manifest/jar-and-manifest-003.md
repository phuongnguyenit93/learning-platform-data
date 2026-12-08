# Maven Archiver and Configuring the Manifest for a JAR

> **Build Tool Maven · JAR and Manifest**  
> Hands-on lab: **Java 17, Maven 3.x, Maven JAR Plugin 3.5.1, Maven Dependency Plugin 3.11.0**. This guide distinguishes **Maven Archiver (the packaging library)** from **the JAR-creating plugin**, showing how to configure `Main-Class`, `Class-Path`, implementation info, and custom manifest entries.

## 1. Why Does the Manifest Matter?

A **JAR** file is essentially a ZIP-formatted archive containing `.class` files, resources, and metadata. The **`META-INF/MANIFEST.MF`** file inside the JAR is where attributes readable by the Java launcher, class loader, and related tools can be declared.

Example manifest:

```text
Manifest-Version: 1.0
Main-Class: org.example.Main
Class-Path: lib/commons-lang3-3.14.0.jar
Implementation-Title: Archiver Manifest Demo
Implementation-Version: 1.0.0
Build-Channel: training
```

These are **illustrative key lines**, not a promise regarding the ordering of all attributes Maven generates. An actual manifest may also include `Created-By`, `Build-Jdk-Spec`, or other attributes depending on the Maven Archiver version; long lines may also be wrapped per the JAR specification.

Meaning of each entry:

- **`Manifest-Version`**: manifest format version, normally `1.0`.
- **`Main-Class`**: fully qualified name of the class containing the entry point suitable for running via `java -jar`.
- **`Class-Path`**: list of paths/URLs **relative to the JAR's location** pointing to external libraries to add to the classpath.
- **`Implementation-Title`**, **`Implementation-Version`**: implementation metadata readable via the Java Package API.
- **`Build-Channel`**: a **custom** attribute, meaningful only if your application or tooling actively reads it.

**What the manifest does not do:** it does not compile Java code, does not download Maven libraries when users run `java -jar`, does not copy dependencies into the JAR, and does not turn an ordinary JAR into a **fat/uber JAR**.

### Learning Objectives

1. Properly distinguish Maven Archiver from the Maven JAR Plugin.
2. Understand the structure of `META-INF/MANIFEST.MF`, the main section, and named sections.
3. Create a Java 17 POM configured with `<archive><manifest>...`.
4. Build and run a JAR via `java -jar` with external libraries in `lib/`.
5. Verify `Main-Class`, `Class-Path`, `Implementation-Version`, and custom manifest entries using Java's `JarFile`.
6. Know when to use `addClasspath`, `classpathPrefix`, `manifestEntries`, `manifestSections`, `manifestFile`, and `addDefaultImplementationEntries`.
7. Distinguish skinny/thin JARs from fat JARs; avoid broken classpaths upon deployment.
8. Diagnose `no main manifest attribute`, `ClassNotFoundException`, missing runtime JARs, and malformed manifests.

## 2. Is Maven Archiver a Maven Plugin?

**Not in standard usage.** **Maven Archiver** is a **shared library component** (*shared component*) used by packaging plugins to build archives and related metadata. POM authors normally **do not invoke an `archiver:...` goal** to create a JAR.

With a `<packaging>jar</packaging>` project, the standard mechanism is:

```text
pom.xml
   |
   |  <build><plugins>...
   v
maven-jar-plugin
   |
   |  jar:jar in the package phase
   v
Maven Archiver / archive configuration
   |
   +--> collects class files & resources
   |
   +--> generates META-INF/MANIFEST.MF
   |
   +--> adds META-INF/maven/... if configured
   |
   v
target/<artifactId>-<version>.jar
```

Therefore, Archiver configuration sits **under the Maven JAR Plugin**:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-jar-plugin</artifactId>
    <version>3.5.1</version>
    <configuration>
        <archive>
            <manifest>
                <mainClass>org.example.Main</mainClass>
            </manifest>
        </archive>
    </configuration>
</plugin>
```

This is a **POM fragment** to illustrate structure, not a complete `pom.xml`.

### 2.1. Three Layers of Responsibility

| Component | Primary Responsibility | What Not to Confuse |
| --- | --- | --- |
| Maven core/lifecycle | Decides which phase and plugin goals run | Does not automatically know the application's `main` class |
| Maven JAR Plugin | `jar:jar` goal, packages output into a JAR | Does not automatically build an executable fat JAR |
| Maven Archiver | Shared manifest metadata and archive content configuration | Not a runtime dependency manager |
| Maven Dependency Plugin | Can copy dependency JARs to a `lib/` directory | Does not modify the manifest unless additionally configured |
| JVM `java -jar` | Reads `Main-Class` and manifest classpath to launch | Does not read the POM to download libraries from Maven Central |

**Maven JAR Plugin 3.5.1** is a stable release in the 3.x branch of Apache Maven documentation; there is a 4.x plugin branch for Maven 4 with different requirements. This lesson uses version 3.5.1 for consistency with **Maven 3.x**.

### 2.2. When Does the `jar:jar` Goal Run?

In `jar` packaging, Maven has a **default binding** to run `maven-jar-plugin:jar` in the `package` phase.

```bash
mvn clean package
```

This command runs through compile/test and preceding phases before packaging the JAR. It is not a standalone Maven Archiver invocation. If a POM only has `<packaging>pom</packaging>`, Maven does not build an application JAR at the package phase by default; a separate JAR module or appropriate explicit plugin configuration is required.

## 3. Standard Structure of a JAR and Manifest

The JAR of our sample project after packaging might look like:

```text
archiver-manifest-demo-1.0.0.jar
├── META-INF/
│   ├── MANIFEST.MF
│   └── maven/
│       └── org.example/
│           └── archiver-manifest-demo/
│               ├── pom.xml
│               └── pom.properties
└── org/
    └── example/
        ├── Main.class
        └── ManifestReader.class
```

With Maven Archiver, `addMavenDescriptor` is typically enabled by default, so Maven may add the **POM descriptor** and `pom.properties` at `META-INF/maven/<groupId>/<artifactId>/`. Those two files are **separate metadata** from `MANIFEST.MF`; do not look for `Implementation-Version` in the POM descriptor and conclude it is a manifest key.

### 3.1. Main Section

The top of the manifest contains pairs such as:

```text
Manifest-Version: 1.0
Main-Class: org.example.Main
Implementation-Version: 1.0.0
```

Attributes in the main section pertain to the JAR/application as a whole and can serve as defaults for package entries when Java defines a package from the JAR.

### 3.2. Named Sections

After a **blank line**, the manifest can contain sections for specific packages/paths/files:

```text
Manifest-Version: 1.0
Main-Class: org.example.Main

Name: org/example/
X-Doc-State: reviewed
```

This is a **syntax illustration**, not default values generated by Maven. `Name` identifies which path the section applies to. The Java JAR Specification defines rules for main attributes and per-entry attributes; do not mix `Name:` into the main section.

### 3.3. Physical Format Differs from Terminal Display

Per the Java JAR File Specification:

- A manifest consists of **header name/value** pairs separated by `:` followed by a single space.
- Header names have character rules (letters, digits, hyphens, `_`) and are **case-insensitive** on lookup per the specification.
- **No physical line may exceed 72 UTF-8 bytes**; long headers must continue on a new line starting with **a single leading space**.
- Sections are separated by **blank lines**; the order of main attributes other than `Manifest-Version` carries no precedence meaning.
- Avoid hand-crafting manifests in ways that omit the trailing newline, break continuations, or duplicate keys within the same section.

For example, a long `Class-Path` may appear in the physical file as:

```text
Class-Path: lib/first-library.jar lib/second-library.jar lib/third-l
 ibrary.jar
```

This is an **example of line continuation**; do not manually split strings like this in production code. Maven Archiver and the Java `jar` tool manage this rule. When reading a manifest via `java.util.jar.Manifest`, Java returns the **reassembled logical value**, preventing the indented fragment from being mistaken for another artifact's name.

## 4. Core Configuration Inside `<archive>`

Under `<configuration><archive>` of a packaging plugin that uses Maven Archiver, common groups include:

```xml
<archive>
    <manifest>
        <mainClass>org.example.Main</mainClass>
        <addClasspath>true</addClasspath>
        <classpathPrefix>lib/</classpathPrefix>
        <addDefaultImplementationEntries>true</addDefaultImplementationEntries>
    </manifest>

    <manifestEntries>
        <Build-Channel>training</Build-Channel>
    </manifestEntries>
</archive>
```

**Important nesting rules:**

- `<archive>` is a child of `<configuration>` **inside the plugin**.
- `<manifest>` holds standard options like `mainClass`, `addClasspath`, `classpathPrefix`.
- `<manifestEntries>` is a **sibling of `<manifest>`**, not a child of `<manifest>`.
- `<manifestSections>` also goes under `<archive>`, used when named sections are needed.
- `<manifestFile>` (if used) also goes under `<archive>` to supply a pre-existing manifest.

### 4.1. `mainClass`: Entry Point for `java -jar`

```xml
<manifest>
    <mainClass>org.example.Main</mainClass>
</manifest>
```

Creates the main manifest attribute:

```text
Main-Class: org.example.Main
```

The name must be a **fully qualified binary class name**, without `.java` or `.class` extensions; that class must reside in a valid archive/classpath and provide a suitable entry point.

For traditional Java projects:

```java
public static void main(String[] args)
```

is the straightforward entry point. Setting `mainClass` does not generate a `main` method if the source lacks one.

If a JAR lacks a proper `Main-Class` and you run:

```bash
java -jar target/app.jar
```

you may receive an error:

```text
no main manifest attribute, in target/app.jar
```

The root cause is usually **missing entry point in the manifest**, not lack of Java 17 support in the Maven Compiler Plugin.

### 4.2. `addClasspath`: Generating `Class-Path` from Project Dependencies

```xml
<manifest>
    <addClasspath>true</addClasspath>
</manifest>
```

This tells Maven Archiver to generate `Class-Path` from dependency artifacts relevant to the build/runtime classpath. It **only writes names/paths into the manifest**; it does not **copy JARs** and does not **merge external `.class` files** into the archive.

By default in the Maven Archiver reference, `addClasspath` is `false`. So if you want the JAR to run against external libraries shipped in a distribution, explicitly decide whether a manifest `Class-Path` is needed.

### 4.3. `classpathPrefix`: Setting a Relative Path Prefix

```xml
<manifest>
    <addClasspath>true</addClasspath>
    <classpathPrefix>lib/</classpathPrefix>
</manifest>
```

When a runtime library is named `commons-lang3-3.14.0.jar`, the resulting entry can be:

```text
Class-Path: lib/commons-lang3-3.14.0.jar
```

This file must **actually exist** in a `lib/` directory **alongside the main JAR** in the example's deployment layout:

```text
release/
├── archiver-manifest-demo-1.0.0.jar
└── lib/
    └── commons-lang3-3.14.0.jar
```

`classpathPrefix` **does not create directories**, does not download libraries from Maven Central at runtime, and does not resolve JARs by GAV coordinates. A `Class-Path` only works if the declared paths **match the actual distribution layout**.

### 4.4. `addDefaultImplementationEntries`

```xml
<manifest>
    <addDefaultImplementationEntries>true</addDefaultImplementationEntries>
</manifest>
```

Instructs Maven Archiver to add implementation metadata from the project. Common keys:

```text
Implementation-Title: Archiver Manifest Demo
Implementation-Version: 1.0.0
```

If the POM has suitable organization metadata, `Implementation-Vendor` may also appear. **Do not assume `Implementation-Vendor` is always present** if the POM lacks organization details.

In Java, you can read:

```java
Package info = Main.class.getPackage();
System.out.println(info.getImplementationVersion());
```

When `Main` is loaded from a JAR with matching implementation attributes, the value can be the version from the manifest. When run directly from `target/classes` **without loading from a JAR**, package manifest info may be `null`. This is not a Maven build error; it is a difference in **where the class was loaded from**.

### 4.5. `addDefaultSpecificationEntries`

```xml
<manifest>
    <addDefaultSpecificationEntries>true</addDefaultSpecificationEntries>
</manifest>
```

Depending on project metadata, Archiver can add `Specification-Title`, `Specification-Version`, and `Specification-Vendor`. These represent **specification metadata**, distinct from `Implementation-*` which describes the specific artifact version. Do not use them to infer semantic versioning or prove binary compatibility.

### 4.6. `manifestEntries`: Custom Attributes

```xml
<manifestEntries>
    <Build-Channel>training</Build-Channel>
    <Build-Label>${project.artifactId}</Build-Label>
</manifestEntries>
```

Expected logical output:

```text
Build-Channel: training
Build-Label: archiver-manifest-demo
```

Values can be literals or interpolated Maven expressions. **Never place secrets** like API keys, access tokens, passwords, internal endpoints, or personally identifiable information into the manifest: anyone receiving the JAR can read them.

If a property or project metadata referenced via `${...}` is unconfigured, verify the actual output; do not assume an undefined POM variable will always yield a valid entry value.

### 4.7. `manifestSections`: Per-Entry/Package Metadata

Fragment example:

```xml
<manifestSections>
    <manifestSection>
        <name>org/example/</name>
        <manifestEntries>
            <X-Doc-State>reviewed</X-Doc-State>
        </manifestEntries>
    </manifestSection>
</manifestSections>
```

Place inside `<archive>`, not under `<manifest>`. It creates a named section with `Name: org/example/` and `X-Doc-State: reviewed`.

**Note:** `Sealed: true` in manifest sections or the main section enables **package sealing** and can cause a `SecurityException` if classes in the same package are loaded from multiple different JARs. Do not enable `Sealed` just to test custom attributes; understand its impact on class loading and the libraries in use.

## 5. Runnable Example: Java 17 + JAR + `lib/` Library

This lab uses:

- Java sources `Main.java` and `ManifestReader.java`.
- A real runtime dependency: `org.apache.commons:commons-lang3:3.14.0`.
- **Maven JAR Plugin 3.5.1** to generate `Main-Class`, `Class-Path`, implementation info, and custom entries.
- **Maven Dependency Plugin 3.11.0** with the `copy-dependencies` goal to copy runtime JARs into `target/lib` **before packaging**.
- Maven Compiler Plugin 3.14.1 targeting Java 17.

**Goal:** run:

```bash
mvn clean package
java -jar target/archiver-manifest-demo-1.0.0.jar
```

without manually typing an external classpath, provided **the main JAR and the `lib` directory travel together**.

### 5.1. Project Structure

```text
archiver-manifest-demo/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── org/
                └── example/
                    ├── Main.java
                    └── ManifestReader.java
```

After building, you will also see:

```text
target/
├── archiver-manifest-demo-1.0.0.jar
├── lib/
│   └── commons-lang3-3.14.0.jar
└── classes/
    └── org/example/...
```

Source code and directory layout match the `org.example` package. Internet access or a valid mirror may be needed on the first run for Maven to download plugins/dependencies.

### 5.2. Complete `pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>archiver-manifest-demo</artifactId>
    <version>1.0.0</version>
    <name>Archiver Manifest Demo</name>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-dependency-plugin</artifactId>
                <version>3.11.0</version>
                <executions>
                    <execution>
                        <id>copy-runtime-libraries</id>
                        <phase>prepare-package</phase>
                        <goals>
                            <goal>copy-dependencies</goal>
                        </goals>
                        <configuration>
                            <includeScope>runtime</includeScope>
                            <outputDirectory>${project.build.directory}/lib</outputDirectory>
                        </configuration>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.5.1</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>org.example.Main</mainClass>
                            <addClasspath>true</addClasspath>
                            <classpathPrefix>lib/</classpathPrefix>
                            <addDefaultImplementationEntries>true</addDefaultImplementationEntries>
                        </manifest>
                        <manifestEntries>
                            <Build-Channel>training</Build-Channel>
                            <Build-Label>${project.artifactId}</Build-Label>
                        </manifestEntries>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

**This is a complete POM**, not a fragment. Key points to note:

1. `maven.compiler.release=17` targets Java 17.
2. `commons-lang3` is a **real** code dependency, not just a `dependencyManagement` entry.
3. Maven Dependency Plugin `copy-dependencies` is bound to **`prepare-package`** and copies only dependencies on the runtime classpath (which includes `compile` dependencies).
4. Maven JAR Plugin is bound to **`package`** per the `jar` packaging lifecycle.
5. `addClasspath=true` generates manifest `Class-Path` from dependencies; `classpathPrefix=lib/` matches the copy directory.
6. `mainClass=org.example.Main` is the executable JAR entry point.
7. `addDefaultImplementationEntries=true` adds Implementation metadata from the POM.
8. `manifestEntries` supplies two custom keys.
9. `project.build.outputTimestamp` fixes archive entry timestamps to **support reproducible builds**; it does not promise every artifact byte stays identical across different toolchains/dependencies/environments.

**Why do we need a dependency-copying plugin?** `addClasspath` only writes paths; it does not perform file copying. `copy-dependencies` creates the `target/lib/...` layout that the Java launcher can locate.

**Why not use `includeScope=test`?** This exercise only needs runtime dependencies. Per Maven Dependency Plugin documentation, `includeScope=runtime` selects runtime and compile dependencies; `test` selects more broadly and could pull JUnit/Mockito unnecessarily into the distribution.

### 5.3. `src/main/java/org/example/Main.java`

```java
package org.example;

import org.apache.commons.lang3.StringUtils;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String word = StringUtils.capitalize("maven");
        System.out.println("Hello, " + word + " Archiver!");

        Package info = Main.class.getPackage();
        System.out.println("Implementation-Title=" + info.getImplementationTitle());
        System.out.println("Implementation-Version=" + info.getImplementationVersion());
    }
}
```

Explanation:

- `StringUtils` from `commons-lang3` proves the application genuinely needs an external library at runtime.
- `capitalize("maven")` produces `"Maven"`; the output is independent of OS, time zone, or locale.
- The Java Package API reads implementation info from the manifest when the class is loaded from **the corresponding JAR**.
- Both metadata lines may be `null` if you run `Main` directly from `target/classes` rather than from the packaged JAR with its manifest; therefore, in this lesson, verify via `java -jar`.

### 5.4. `src/main/java/org/example/ManifestReader.java`

Create a class that reads `META-INF/MANIFEST.MF` using the **Java API**, avoiding manual JAR extraction or line-wrapping parsing:

```java
package org.example;

import java.io.IOException;
import java.util.jar.Attributes;
import java.util.jar.JarFile;
import java.util.jar.Manifest;

public final class ManifestReader {
    private ManifestReader() {
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException("Expected a JAR file path");
        }

        try (JarFile file = new JarFile(args[0])) {
            Manifest manifest = file.getManifest();
            if (manifest == null) {
                throw new IllegalStateException("JAR has no manifest");
            }

            Attributes attrs = manifest.getMainAttributes();
            System.out.println("Main-Class=" + attrs.getValue("Main-Class"));
            System.out.println("Class-Path=" + attrs.getValue("Class-Path"));
            System.out.println("Implementation-Title="
                    + attrs.getValue("Implementation-Title"));
            System.out.println("Implementation-Version="
                    + attrs.getValue("Implementation-Version"));
            System.out.println("Build-Channel="
                    + attrs.getValue("Build-Channel"));
            System.out.println("Build-Label="
                    + attrs.getValue("Build-Label"));
        }
    }
}
```

This is a **standalone-compilable** Java 17 class using only the Java standard library. `JarFile` parses the manifest standard automatically; it gives you values with **continuation lines already joined**, rather than forcing you to parse `MANIFEST.MF` syntax by hand.

**Why is the reader a separate class?** `Main` verifies the executable JAR and runtime dependency. `ManifestReader` verifies manifest attributes without depending on startup code.

### 5.5. Clean Build

From inside `archiver-manifest-demo`:

```bash
java -version
javac -version
mvn -version
mvn clean package
```

Expectations:

- `compiler:compile` produces `Main.class` and `ManifestReader.class`.
- The `copy-dependencies` plugin places `commons-lang3-3.14.0.jar` into `target/lib`.
- `jar:jar` produces `target/archiver-manifest-demo-1.0.0.jar` with the configured manifest.
- The build succeeds if Maven resolves dependencies/plugins and Java sources are valid.

Other plugins such as Surefire may participate in the lifecycle per default bindings; since the example has no test sources, no unit tests run. Do not equate a successful build with a test suite having passed.

### 5.6. Running with `java -jar`

```bash
java -jar target/archiver-manifest-demo-1.0.0.jar
```

**Exact stdout of the sample program** when the JAR is packaged and the library is at the right path:

```text
Hello, Maven Archiver!
Implementation-Title=Archiver Manifest Demo
Implementation-Version=1.0.0
```

Conditions for accurate output:

1. The Java launcher reads `Main-Class: org.example.Main`.
2. `target/lib/commons-lang3-3.14.0.jar` exists next to the JAR per the classpath prefix.
3. `Main.class` is inside the JAR.
4. Implementation entries are generated by Archiver from the POM as configured.
5. No special environment configuration alters class loading.

**Do not conclude** the JAR is wrong just because `java -cp target/classes org.example.Main` fails or prints `null` metadata: that command neither includes the Commons JAR nor reads the archive manifest the way `java -jar` does.

### 5.7. Reading the Manifest with Java

Run:

```bash
java -cp target/classes org.example.ManifestReader target/archiver-manifest-demo-1.0.0.jar
```

**Exact expected stdout** for the POM/demo:

```text
Main-Class=org.example.Main
Class-Path=lib/commons-lang3-3.14.0.jar
Implementation-Title=Archiver Manifest Demo
Implementation-Version=1.0.0
Build-Channel=training
Build-Label=archiver-manifest-demo
```

These are **logical values** read by Java `JarFile`. The physical manifest file may order keys differently, include extra default entries, or wrap lines as needed; none of that affects the values printed by the reader code.

### 5.8. Viewing JAR Entries

Use the `jar` tool bundled with the JDK:

```bash
jar tf target/archiver-manifest-demo-1.0.0.jar
```

Look for the entries:

```text
META-INF/MANIFEST.MF
org/example/Main.class
org/example/ManifestReader.class
META-INF/maven/org.example/archiver-manifest-demo/pom.xml
META-INF/maven/org.example/archiver-manifest-demo/pom.properties
```

Output order may vary. By Maven Archiver defaults, the POM descriptor and `pom.properties` are normally added when `addMavenDescriptor=true`.

**Crucial point:** `commons-lang3-3.14.0.jar` **does not** appear inside the thin JAR in this example; it resides in **external `target/lib`**. If `jar tf` does not show external libraries, that is the expected default behavior of the Maven JAR Plugin.

### 5.9. Trying to Move the JAR Without Bringing `lib`

If you copy only the file:

```text
archiver-manifest-demo-1.0.0.jar
```

to a new directory **without bringing**:

```text
lib/commons-lang3-3.14.0.jar
```

running Java may produce an error similar to:

```text
java.lang.NoClassDefFoundError:
org/apache/commons/lang3/StringUtils
```

This is an **illustrative symptom**, not a verbatim stacktrace guarantee. The manifest still has `Class-Path`, yet the relative path points to a location **with no library**.

Fix: distribute both the main JAR and the `lib/` directory in the proper layout, or choose a **fat JAR** packaging mechanism when a single file is required.

## 6. Thin JAR Is Not a Fat JAR

Three common distribution formats:

| Format | Main JAR Contents | How to Run | When Appropriate |
| --- | --- | --- | --- |
| **Thin JAR** | App classes/resources, manifest, no bundled deps | `java -jar` + manifest `Class-Path` or external classpath | Distribution uses an `app.jar` and `lib/*.jar` layout |
| **Uber/Fat JAR** | App classes/resources **and** merged libraries | Usually `java -jar single.jar` after suitable plugin setup | Want to deploy one artifact; requires handling resource merges, service files, signatures |
| **Framework executable JAR** | Framework-specific layout | Dedicated launcher/repackager | E.g., Spring Boot ecosystem; differs from default Maven JAR Plugin |

**Maven Archiver by itself does not create fat JARs.** `<addClasspath>true</addClasspath>` only emits a **list of paths**. If dependencies must be merged, look at the Maven Shade Plugin, Maven Assembly Plugin, or framework packaging plugins; those plugins have their own manifest configuration, resource transformers, and tradeoffs.

### 6.1. FAQ: Why Doesn't `jar tf` Show Commons Lang?

Because this example uses a **thin JAR**. The Commons Lang file is a separate JAR sitting alongside the application JAR. The JVM uses manifest `Class-Path` to locate it at runtime. This is valid packaging, not a sign of a missing build step.

### 6.2. If You Want to Use `java -cp` Instead of the Manifest

You can omit `Main-Class` and launch the program with a command supplying the full classpath. For example on Linux/macOS:

```bash
java -cp "target/archiver-manifest-demo-1.0.0.jar:target/lib/*" org.example.Main
```

On Windows PowerShell/cmd:

```powershell
java -cp "target/archiver-manifest-demo-1.0.0.jar;target/lib/*" org.example.Main
```

This selects the class via the Java CLI; `*` in `target/lib/*` is a Java classpath wildcard for library JARs, **different** from `Class-Path` syntax in a manifest. With **`java -jar`**, the Java launcher reads `Main-Class` and **ignores user-supplied `-cp` in the usual manner**; use the manifest or a dedicated packaging approach.

In the main example, using `java -jar` is the clearest way to verify `Main-Class`/`Class-Path`.

### 6.3. Manifest Class-Path Does Not Understand Maven Coordinates

Do not write:

```text
Class-Path: org.apache.commons:commons-lang3:3.14.0
```

and expect the JVM to fetch the artifact from `~/.m2/repository`. `Class-Path` requires valid URLs/path entries **relative to the JAR**, not POM dependency syntax. `groupId`, `artifactId`, and `version` are **build-time** Maven resolution data; the Java runtime is not a Maven dependency resolver.

## 7. `manifestFile`: Supplying a Pre-Written Manifest

Maven Archiver allows:

```xml
<archive>
    <manifestFile>${project.basedir}/src/main/manifest/MANIFEST.MF</manifestFile>
</archive>
```

This is a **fragment**. The referenced file must exist, have valid manifest syntax, and not unintentionally conflict with Archiver-generated attributes.

Example source file:

```text
Manifest-Version: 1.0
Main-Class: org.example.Main
Build-Channel: training

```

The actual file must obey newline, line-wrapping, and section rules per the Java JAR Specification. **Do not guess precedence** if you simultaneously specify `manifestFile`, `<manifest><mainClass>`, and `<manifestEntries>` with overlapping keys: plugin/Archiver merge behavior depends on rules and versions; it is best to pick **a single source of truth** per attribute and inspect the manifest after building.

In most Maven projects, **XML configuration under `<archive>` is simple enough and interpolates easily from the POM**, making a hand-written manifest unnecessary. `manifestFile` is useful when custom manifest standardization is required or metadata is imported from another build step.

### 7.1. Do Not Drop a MANIFEST.MF Arbitrarily and Expect Maven to Use It

Merely creating:

```text
src/main/resources/META-INF/MANIFEST.MF
```

is not a reliable way to **control** the Maven JAR Plugin's manifest output. The clearly documented approach is **`<archive>` configuration** or `<manifestFile>` with an explicit path. If a project already has a resource manifest generated by another plugin, determine which plugin wins and inspect the final file.

### 7.2. Why You Need a Single Source of Truth

If the POM has `mainClass=org.example.Main` while a manifest file has `Main-Class: org.example.OtherMain`, you have introduced a conflicting configuration. The outcome depends on merge behavior and can be hard to debug across plugin upgrades. Keep `Main-Class` managed in one place, run a clean build, and verify with `JarFile`/`jar xf`.

## 8. Implementation/Specification Attributes and the Java Package API

Entries in the package metadata group:

```text
Specification-Title: ...
Specification-Version: ...
Specification-Vendor: ...
Implementation-Title: ...
Implementation-Version: ...
Implementation-Vendor: ...
```

In the POM you can enable:

```xml
<manifest>
    <addDefaultImplementationEntries>true</addDefaultImplementationEntries>
    <addDefaultSpecificationEntries>true</addDefaultSpecificationEntries>
</manifest>
```

**Not all keys will be populated if the project lacks the corresponding metadata.** `Implementation-Title` typically uses `project.name`; `Implementation-Version` uses `project.version`. `Vendor` usually requires organization information. The Maven Archiver reference and plugin version are the authoritative sources for verification.

Java Package API:

```java
Package p = Main.class.getPackage();
String title = p.getImplementationTitle();
String version = p.getImplementationVersion();
String spec = p.getSpecificationVersion();
```

These lines are a **fragment** to be used inside a method after `Main` has been loaded.

**Class loader warning:** package metadata comes from how the class loader defines the package. If multiple JARs share the same package or classes are loaded through another tool/framework, the retrieved metadata may differ from expectations. Never use `Package.getImplementationVersion()` as a security mechanism to prove an artifact comes from a trusted source.

### 8.1. POM Version and Manifest Version Do Not Always Match

If you manually set `Implementation-Version` via custom `manifestEntries`, use `manifestFile`, or use packaging plugins with transformers, it can **differ** from `project.version`. To stay synchronized, use a single source interpolated from the POM and verify the output. Do not hardcode the version string in three places and forget to update one.

## 9. Advanced `Class-Path`: Layout and Snapshots

Maven Archiver supports:

- `classpathLayoutType=simple`: common, JAR filenames.
- `classpathLayoutType=repository`: layout mirroring the Maven repository tree.
- `classpathLayoutType=custom`: uses an expression in `customClasspathLayout`.
- `classpathPrefix`: prefix prepended to entries.
- `useUniqueVersions`: controls how timestamped SNAPSHOT versions appear in the classpath when applicable.

**Fragment** example:

```xml
<manifest>
    <addClasspath>true</addClasspath>
    <classpathLayoutType>simple</classpathLayoutType>
    <classpathPrefix>lib/</classpathPrefix>
</manifest>
```

With the `simple` layout, a path like:

```text
Class-Path: lib/commons-lang3-3.14.0.jar
```

is concise and fits a `lib/` distribution nicely.

### 9.1. What Does Repository Layout Mean?

If `repository` is selected, manifest entries may use a directory structure resembling the Maven cache:

```text
lib/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar
```

This is a **conceptual layout illustration**; actual paths depend on the artifact and options. **You must copy dependencies using the same layout.** If default `copy-dependencies` copies all JARs into a flat `lib/` directory while the manifest uses `repository` layout, the application will not find the libraries.

Do not change `classpathLayoutType` without redesigning the distribution layout to match.

### 9.2. Custom Layout Requires a Matching Expression

Setting:

```xml
<classpathLayoutType>custom</classpathLayoutType>
```

without `customClasspathLayout` is an **incomplete** configuration. Maven Archiver requires a layout expression for `custom`. This is only a structural example, not a copy-paste runnable config. Unless you genuinely need custom artifact path variants, keep `simple` to avoid filename mismatches.

### 9.3. Snapshots Require Attention to `useUniqueVersions`

Maven can publish snapshots with timestamps/build numbers—for instance, a logical `1.0-SNAPSHOT` artifact stored in the repository under a timestamped version. `useUniqueVersions` affects snapshot JAR filenames in the manifest classpath depending on resolver/Archiver config.

When releasing a thin JAR with snapshot dependencies, make sure **the actual copied filename** matches the manifest entry exactly. If the manifest uses a timestamped snapshot while the copy step writes a generic `-SNAPSHOT.jar`, the runtime may report missing classes. Avoid using snapshots in releases unless there is a clear reason and a consistent pinning/packaging process.

## 10. `Automatic-Module-Name` and `Multi-Release`

These two manifest attributes relate to the Java module system, yet are **not the same as `Main-Class`**.

### 10.1. Automatic-Module-Name

A non-modular JAR wanting a stable module name when placed on the module path can declare:

```xml
<manifestEntries>
    <Automatic-Module-Name>org.example.archiverdemo</Automatic-Module-Name>
</manifestEntries>
```

This is a **fragment**, not included in the main demo. It assigns an automatic module name when the JAR lacks an explicit module descriptor. If the JAR contains `module-info.class`, the actual module descriptor takes precedence over the manifest entry on the module path.

`Automatic-Module-Name` **does not** generate `module-info.java` and does not make the JAR “fully modularized”. Nor is it an entry point for running `java -jar`.

### 10.2. Multi-Release

The Java JAR Specification supports:

```text
Multi-Release: true
```

when the archive holds version-specific classes under:

```text
META-INF/versions/9/
META-INF/versions/17/
```

However, **adding the `Multi-Release: true` header alone does not compile/copy class variants**. A build process must produce the proper bytecode/versioned entries and maintain public API/module compatibility rules.

In many standard Java 17 applications, **a multi-release JAR is unnecessary**. Enabling it without reason can make class-loading behavior harder to predict, especially when tests do not run on multiple JDK versions.

## 11. Reproducible Builds: Manifest and Timestamps

A JAR's bytes can change between two builds even when source code is unchanged, due to timestamps and environment metadata. The Maven JAR Plugin supports the property:

```xml
<properties>
    <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
```

The JAR Plugin's `outputTimestamp` parameter uses `${project.build.outputTimestamp}` to set the timestamp on archive entries. This is **an important step** toward reproducible builds.

However, it is **not sufficient** if:

- Build plugin or dependency versions change.
- Annotation processors/code generators insert the current time.
- Custom manifest entries include `${user.name}`, hostname, absolute paths, or current timestamps.
- Artifacts exist outside version control, snapshots shift, or the build toolchain differs.
- Libraries are copied/packaged from untrusted or altered repositories.

### 11.1. Avoid Putting Developer Machine Details in the Manifest

Not recommended:

```xml
<manifestEntries>
    <Built-By>${user.name}</Built-By>
</manifestEntries>
```

if the goal is reproducible artifacts and avoiding leaking local account names. This is an **anti-pattern**. Similarly, avoid embedding home paths, tokens, or hostnames in custom entries.

Better entries: project version, `artifactId`, a non-sensitive build channel, or a CI-injected commit ID **under a well-defined controlled process**. If a commit hash is embedded, understand that this intentionally makes artifacts differ across commits.

### 11.2. Comparing Hashes After Two Clean Builds

A way to verify the principle:

```bash
mvn clean package
```

Compute the SHA-256 of `target/archiver-manifest-demo-1.0.0.jar`, record the value, then run it again with **the same environment/inputs/toolchain**. On Linux:

```bash
sha256sum target/archiver-manifest-demo-1.0.0.jar
```

On Windows PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath ".\target\archiver-manifest-demo-1.0.0.jar"
```

If hashes differ, inspect the entries/manifest/ZIP metadata rather than immediately blaming a plugin bug. A fixed `outputTimestamp` helps in part, but does not promise all plugins produce deterministic outputs.

## 12. Manifest and JAR Signing

`META-INF/MANIFEST.MF` also plays a role in **signed JARs**: `*.SF`, `*.RSA`, `*.DSA`, `*.EC`, and per-entry digests are part of `jarsigner` signing and verification.

**Modifying the manifest or archive contents after signing can invalidate the signature.** If JAR signing is required in a pipeline:

1. Finish compiling and packaging, including manifest entries.
2. Verify the exact output file.
3. Sign using a valid tool/process.
4. Do not alter the manifest or archive after signing.
5. Verify the signature with the proper tool in CI/release workflows.

Do not confuse:

- `Implementation-Version`: **metadata**, not a signature.
- `Build-Channel`: custom string, does not prove provenance.
- `Class-Path`: URL search paths, does not prove libraries are verified.
- `META-INF/*.SF` and signature blocks: part of the JAR signing mechanism.

If an application requires supply-chain assurance, combine artifact repository policies, checksums/signatures, and CI provenance; a manifest version string is **not** security proof.

## 13. Maven Modules, Parent, and pluginManagement

In a multi-module reactor:

```text
workspace/
├── pom.xml          (parent/aggregator, packaging=pom)
├── api/pom.xml      (jar)
└── cli/pom.xml      (jar, has Main-Class)
```

Do not put `mainClass=org.example.cli.Main` in `<build><plugins>` of the parent if all child JARs inherit that configuration and `api` has no such main class. Result: the API JAR could carry an invalid `Main-Class` even though it is not an executable application.

### 13.1. Managing Shared Versions in the Parent

The parent can manage the plugin version:

```xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

This is a **fragment**. Children configure `<archive>` to match their specific roles. `pluginManagement` does not force arbitrary goals to run; however, the Maven JAR Plugin still has a default lifecycle binding for `jar` packaging, so managed settings/versions can apply when the plugin is used.

### 13.2. Application Module Declares Its Own mainClass

In `cli/pom.xml`:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-jar-plugin</artifactId>
            <configuration>
                <archive>
                    <manifest>
                        <mainClass>org.example.cli.Main</mainClass>
                    </manifest>
                </archive>
            </configuration>
        </plugin>
    </plugins>
</build>
```

This is an illustrative fragment. The `api` module needs only a normal library JAR, with no `Main-Class` unless it is meant to be executable.

### 13.3. `modules` Does Not Automatically Build an Aggregated Fat JAR

An aggregator POM listing `<modules>` does not merge all child JARs into a single JAR. Each module has its own packaging/goals. To distribute a CLI application alongside the `api` JAR, declare proper dependencies and select a **distribution layout** or fat JAR strategy. Do not confuse **Maven reactor aggregation** with **archive aggregation**.

## 14. Practical Troubleshooting

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `no main manifest attribute` | Missing `Main-Class` | Check `<archive><manifest><mainClass>` and final JAR |
| `Could not find or load main class` | Typo in FQCN or class not packaged | `jar tf`, verify package and `Main-Class` |
| `NoClassDefFoundError` on `java -jar` | External runtime JAR missing from `Class-Path` location | Compare `target/lib` and manifest |
| `java -cp ...` works yet `java -jar` fails | Two different classpath mechanisms | Check manifest `Main-Class`/`Class-Path` |
| `jar tf` lacks Commons Lang | Thin JAR does not bundle dependencies | Expected by default; copy `lib` or choose Shade |
| `Class-Path` has `lib/...` yet copies are in `target/dependency` | `classpathPrefix` mismatches `outputDirectory` | Align distribution layout |
| `Implementation-Version` exists yet Java prints `null` | Class loaded from `target/classes`/another classloader | Run `java -jar`, check which JAR actually loaded |
| Implementation entries missing | `addDefaultImplementationEntries` off or missing metadata | Check option and effective POM |
| Custom entry missing | Wrong nesting for `<manifestEntries>` or uninterpolated var | Check XML nesting and `JarFile` output |
| Wrong `Main-Class` in child build | Parent plugin config inherited | Put config in the application module |
| `java -jar` ignores `Class-Path` wildcard | Manifest does not use Java CLI shell-style wildcards | List paths to real JARs, not `lib/*` |
| JAR runs on dev machine, fails on server | Dev machine has extra classpath, server lacks `lib` | Package full distribution and test in a clean environment |
| Repository layout used yet libs are in flat `lib/` | Manifest and copy layout mismatch | Use `simple` layout or copy using repository layout |
| Snapshot runtime dependency not found | Manifest uses timestamped name differing from copied file | Check `useUniqueVersions` and output filenames |
| Added `Multi-Release: true` yet no versioned classes appear | Header does not generate multi-release variants | Configure compiler/packaging for versioned entries |
| `jar xf` shows `Class-Path` line wrapped | 72-byte-per-line limit in spec | Use `JarFile` to read logical attribute |
| Editing manifest breaks JAR signature | Signed JAR contents were modified | Finalize build before signing, then verify |
| `mvn compile` shows no new JAR | `package` phase has not run | Run `mvn clean package` |
| Valid POM yet `java -jar` says JAR not found | Wrong working directory or artifact name/version | Check `target/` and `artifactId/version` |
| Java 17 code fails on Java 11 | Bytecode/runtime mismatch | Check `maven.compiler.release` and JVM runtime |
| Manifest contains secrets | Token/user info put in `manifestEntries` | Remove from POM, rotate secrets, review artifacts |
| Two builds have different SHA despite fixed `outputTimestamp` | Remaining non-deterministic sources/plugins/env | Compare archive entries, codegen, metadata |
| `Class-Path` uses Maven GAV | JVM does not resolve GAVs | Replace with relative URLs and copy JARs |

### 14.1. Minimal Debugging Workflow

Run from the root module:

```bash
mvn -version
mvn help:effective-pom -Doutput=effective-pom.xml
mvn clean package
jar tf target/archiver-manifest-demo-1.0.0.jar
java -cp target/classes org.example.ManifestReader target/archiver-manifest-demo-1.0.0.jar
java -jar target/archiver-manifest-demo-1.0.0.jar
```

Check in order:

1. **Actual project POM/plugin version**: Is the JAR Plugin properly declared? Does a parent/profile override it?
2. **Actual file**: Does `target/...jar` match the GAV, and is it from the current build rather than stale?
3. **Archive contents**: Are `Main.class` and `META-INF/MANIFEST.MF` present?
4. **Logical manifest values**: Are `Main-Class`, `Class-Path`, `Implementation-Version`, and custom entries correct?
5. **External distribution**: Is `target/lib/...` right?
6. **JDK runtime**: Can Java read the classfile format and load dependencies?
7. **CI deploy**: Are both the JAR and external libraries shipped on publish?

`mvn -X clean package` can help when details about plugin execution or Archiver configuration are needed. However, debug logs may contain internal URLs, environment values, or sensitive details; never post them publicly without redacting.

### 14.2. Missing Class Errors Differ from Missing Main-Class Errors

`no main manifest attribute` occurs **before** the program runs: the Java launcher does not know the entry point class. `NoClassDefFoundError` for `StringUtils` occurs **after** the entry point is found, when Commons Lang is missing at runtime. Therefore, the two errors require different fixes; adding `Main-Class` does not fix missing libraries.

### 14.3. A Successful Build Does Not Prove Deployment Is Correct

Maven can compile using dependencies cached in the local repository, whereas a runtime server lacks that JAR. That is why this lab uses `target/lib` and a matching `Class-Path`, then runs the packaged JAR itself. In CI, verify the application in a **production-like distribution layout**, rather than running `mvn package` and stopping.

## 15. Self-Check Questions

**Q1.** Is Maven Archiver a Maven goal we run directly to package a JAR?  
**Answer:** No. It is a packaging library used by plugins such as the Maven JAR Plugin; `jar:jar` is the packaging goal.

**Q2.** Where in the POM is `Main-Class` configured?  
**Answer:** Under `<build><plugins><plugin>` of the JAR Plugin, inside `<configuration><archive><manifest><mainClass>`.

**Q3.** Does `Main-Class` include the `.class` suffix?  
**Answer:** No; write the fully qualified class name, e.g., `org.example.Main`.

**Q4.** Does `addClasspath=true` copy `commons-lang3` into the JAR?  
**Answer:** No. It generates manifest `Class-Path`; you must copy JARs to the matching paths or use a fat JAR plugin.

**Q5.** Why does `classpathPrefix=lib/` require `app.jar` next to `lib/`?  
**Answer:** Manifest `Class-Path` resolves **relative to the JAR's location**; the path must exist at runtime.

**Q6.** Should `manifestEntries` go under `<manifest>` or under `<archive>`?  
**Answer:** Under `<archive>`, at the same level as `<manifest>`.

**Q7.** How can `Implementation-Version` be read from Java?  
**Answer:** `Main.class.getPackage().getImplementationVersion()` when the class is loaded from a JAR with appropriate manifest metadata.

**Q8.** Why can running `Main` via `java -cp target/classes` return `Implementation-Version=null`?  
**Answer:** Because the class is loaded from a classes directory, not a JAR archive with a manifest.

**Q9.** What need does `manifestSections` address?  
**Answer:** Creating named sections for specific paths/packages/files, distinct from JAR-wide main attributes.

**Q10.** Is writing `Class-Path: lib/*` the same as the wildcard in `java -cp "lib/*"`?  
**Answer:** No. Manifest `Class-Path` lists relative URLs to JARs/directories; it does not support Java CLI wildcards the same way.

**Q11.** Why doesn't `jar tf` show dependency JARs inside the main JAR?  
**Answer:** Because the Maven JAR Plugin creates a thin JAR; dependencies are copied to an external directory.

**Q12.** How can `manifestFile` combine with `<mainClass>` and custom entries?  
**Answer:** Archiver/the plugin has merge rules; avoid duplicate keys and inspect the output JAR to verify rather than guessing precedence.

**Q13.** What does `project.build.outputTimestamp` help with?  
**Answer:** Fixing archive entry timestamps for reproducibility; it does not guarantee every tool/dependency yields byte-identical artifacts.

**Q14.** Does `Automatic-Module-Name` generate `module-info.class`?  
**Answer:** No. It supplies an automatic module name for a non-modular JAR in a module-path context.

**Q15.** Does `Multi-Release: true` generate classes under `META-INF/versions/17`?  
**Answer:** No; the build must create the proper versioned entries.

**Q16.** What is the risk of editing the manifest after signing a JAR?  
**Answer:** It can invalidate the signature; sign only after finalizing the archive.

**Q17.** A parent POM sets `Main-Class` for a CLI module; what happens if an API module inherits it too?  
**Answer:** It can attach a non-existent entry point to the API JAR; configure it only on the executable module.

## 16. Pre-Release JAR Checklist

- [ ] Pinned a Maven JAR Plugin version compatible with Maven/JDK.
- [ ] Understood Maven Archiver is a supporting **library** for plugins, not a direct artifact-building goal.
- [ ] Selected the exact package/class name for `Main-Class`.
- [ ] Confirmed the entry point class is inside the output JAR and runtime-compatible.
- [ ] If external dependencies exist, clearly decided between thin JAR + `lib` or fat JAR.
- [ ] If using `addClasspath`, confirmed `classpathPrefix` matches actual dependency paths.
- [ ] Confirmed the dependency-copy step runs early enough and copies only required runtime JARs.
- [ ] Avoided generated manifest `Class-Path` pointing to GAVs or local machine caches.
- [ ] Placed `manifestEntries` in the right spot, avoided duplicate keys, and embedded no secrets.
- [ ] Enabled `addDefaultImplementationEntries` if implementation metadata is desired.
- [ ] Checked main section and sections as needed, without confusing `manifestSections`.
- [ ] Avoided manually copying `MANIFEST.MF` against Archiver settings without verifying the result.
- [ ] Used `jar tf` to inspect archive entries.
- [ ] Read `META-INF/MANIFEST.MF` using Java `JarFile` or an appropriate tool.
- [ ] Executed `java -jar` from the actual layout to verify the runtime classpath.
- [ ] If using SNAPSHOTs, confirmed dependency JAR names in the manifest match copied output filenames.
- [ ] If reproducible builds are needed, controlled timestamps and environment metadata.
- [ ] If JAR signing is needed, signed **after finalizing the manifest**, then verified the signature.
- [ ] In multi-module builds, configured `Main-Class` only on modules requiring executable JARs.
- [ ] Confirmed CI does not report release success solely from `mvn package`; verifies the distributed artifact.

## 17. Official Documentation

1. [Apache Maven JAR Plugin — Plugin Overview](https://maven.apache.org/plugins/maven-jar-plugin/)
2. [Apache Maven JAR Plugin — jar:jar](https://maven.apache.org/plugins/maven-jar-plugin/jar-mojo.html)
3. [Apache Maven JAR Plugin — Manifest Customization](https://maven.apache.org/plugins/maven-jar-plugin/examples/manifest-customization.html)
4. [Apache Maven Archiver — Configuration Reference](https://maven.apache.org/components/shared/maven-archiver/)
5. [Apache Maven Archiver — Set Up The Classpath](https://maven.apache.org/shared/maven-archiver/examples/classpath.html)
6. [Apache Maven Archiver — Manifest Entries](https://maven.apache.org/shared/maven-archiver/examples/manifestEntries.html)
7. [Apache Maven Archiver — Manifest Sections](https://maven.apache.org/shared/maven-archiver/examples/manifestSections.html)
8. [Apache Maven Archiver — Implementation & Specification Entries](https://maven.apache.org/shared/maven-archiver/examples/manifest.html)
9. [Apache Maven Dependency Plugin — dependency:copy-dependencies](https://maven.apache.org/plugins/maven-dependency-plugin/copy-dependencies-mojo.html)
10. [Java SE 17 — JAR File Specification](https://docs.oracle.com/en/java/javase/17/docs/specs/jar/jar.html)
11. [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
12. [Apache Maven — Guide to Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)

**Final takeaway:** Maven Archiver helps packaging plugins **generate and configure manifests**, yet a working executable JAR needs a **valid `Main-Class`, packaged classes, and runtime dependencies actually present on a matching classpath**. `Class-Path` is path metadata, not a mechanism to download or bundle JARs. Always verify **logical manifest values, distribution layout, and `java -jar` execution results**.
