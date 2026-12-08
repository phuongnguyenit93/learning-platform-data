# Handling Manifests, Colliding Resources, and Source JAR Signatures with Maven Shade and Assembly

> **Build Tool Maven · Shade and Assembly**  
> Illustrative environment: **Maven 3.9.x**, **Java 17**, **Maven Shade Plugin 3.6.2**, **Maven Assembly Plugin 3.8.0**, **Maven Compiler Plugin 3.14.1**. This guide focuses on issues that **actually occur when merging multiple JARs into an uber/fat JAR** and how to verify the produced artifact.

## 1. Why Is Merging JARs Not as Simple as Copying Files?

A standard Java program can run with multiple JARs on the classpath:

```text
app.jar
lib/provider-alpha.jar
lib/provider-beta.jar
```

Each dependency JAR owns its own ZIP entry namespace. Two JARs can both contain `META-INF/services/org.example.spi.GreetingProvider`, `META-INF/MANIFEST.MF`, `META-INF/NOTICE`, `reference.conf`, or a `config/settings.properties` file without **path collisions within the same archive**.

When merging dependencies into a **single JAR file**, entry paths collide. A typical resource consumer receives only one or a subset of entries depending on how the plugin handles duplicates. **Randomly keeping one copy** can break the application even when all `.class` files are packaged.

For example:

```text
provider-alpha.jar
  META-INF/services/org.example.spi.GreetingProvider
      org.example.alpha.AlphaGreeting

provider-beta.jar
  META-INF/services/org.example.spi.GreetingProvider
      org.example.beta.BetaGreeting
```

If the shaded JAR keeps only one descriptor, `ServiceLoader` may find **one** implementation instead of two. For a **line-by-line list** file, merging contents makes sense; for `config/settings.json` or XML, you cannot simply concatenate two documents and expect valid output. For JAR signatures, **keeping source signature bytes** after altering the manifest and contents invalidates verification.

Three problem groups must be handled explicitly:

1. **Manifest**: who determines `Main-Class` and final metadata, especially when every dependency has its own manifest?
2. **Colliding resources**: which resources must be merged, kept once, relocated in path, or split into another JAR?
3. **Source JAR signatures**: how to strip signature metadata that no longer matches the transformed JAR, and when to re-sign?

A build can **succeed** yet be **wrong at runtime**: for instance, `java -jar` runs yet loads only one of two service providers. Therefore, test the **final artifact**, not just sources in `target/classes`.

## 2. Shade and Assembly Solve Two Different Needs

| Criterion | Maven Shade Plugin | Maven Assembly Plugin |
| --- | --- | --- |
| Common goal | `shade:shade` | `assembly:single` |
| Primary goal | Build uber JARs, support namespace relocation, selectively merge resources | Build ZIP/TAR/JAR distribution packages per descriptor |
| Bundle classes/dependencies | Yes | Yes, e.g. `jar-with-dependencies` |
| Customize manifest | `ManifestResourceTransformer` | `<archive><manifest>` via Maven Archiver |
| Merge `META-INF/services` | `ServicesResourceTransformer` | Built-in descriptors provide no equivalent transformer |
| Format-aware resource merging | `AppendingTransformer`, `ComponentsXmlResourceTransformer`, other transformers | Based on basic descriptor/processing, lacking Shade's transformer suite |
| Package relocation | Yes | Not Assembly's strength |
| Preserve intact signed dependency JARs | No if unpacked and shaded | Possible with an Assembly ZIP/TAR keeping original JARs **unpacked** |
| When suitable | Executable fat JARs with complex resources/metadata | Distributions containing `app.jar`, `lib`, scripts, and configs |

Official Apache Maven Assembly documentation notes **`jar-with-dependencies` provides only basic uber JAR support**; when fine control over colliding resources is needed, the docs recommend **Shade**.

A workflow can also use **both for two separate purposes**: Shade builds `app-all.jar`, and Assembly packages a ZIP/TAR containing `app-all.jar`, scripts, configs, and license files. Do not let Shade and Assembly both mutate one output JAR without a clear artifact map.

## 3. Manifest: Redefining the Meaning of the Final JAR

### 3.1. Important Headers

A valid manifest under `META-INF/MANIFEST.MF` may contain:

```text
Manifest-Version: 1.0
Main-Class: org.example.app.Main
Implementation-Title: Example CLI
Implementation-Version: 1.0.0
```

Entries to understand:

- `Manifest-Version` specifies the manifest format version, typically `1.0`.
- `Main-Class` is the **fully qualified binary class name** for `java -jar` to execute. Do not add `.java`, `.class`, or `/` in the class name.
- `Class-Path` is a list of relative URLs/paths to external JARs. For a **fat JAR** bundling dependencies, old entries from source JARs may be redundant or wrong.
- `Implementation-Title`, `Implementation-Version` are package/implementation metadata; a source dependency's version is not necessarily the application's version.
- `Automatic-Module-Name`, `Multi-Release`, `Sealed`, and **named sections** can affect module behavior, class loading, or signed metadata.

When merging multiple JARs, you **cannot blindly merge every `Main-Class`**: the program needs one clear entry point.

### 3.2. Shade: `ManifestResourceTransformer`

Configured inside `<transformers>` of `maven-shade-plugin`:

```xml
<transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
    <mainClass>org.example.app.Main</mainClass>
    <manifestEntries>
        <Implementation-Title>Example CLI</Implementation-Title>
        <Implementation-Version>${project.version}</Implementation-Version>
        <Build-Channel>training</Build-Channel>
    </manifestEntries>
</transformer>
```

**This is a fragment**, insufficient by itself to build a JAR. This transformer can update manifest headers or create the shaded output's manifest. Specifying `mainClass` explicitly avoids depending on the order of source JARs if they also declare `Main-Class`.

For **Maven JAR Plugin/Assembly Plugin**, the syntax differs:

```xml
<archive>
    <manifest>
        <mainClass>org.example.app.Main</mainClass>
    </manifest>
</archive>
```

`<archive>` belongs to **Maven Archiver** inside archive-creating plugins, and is not a drop-in replacement for the Shade transformer.

### 3.3. When Does a Source Manifest Cause Breakage?

A library might contain a manifest with:

```text
Class-Path: ../lib/vendor-runtime.jar
Implementation-Version: 9.1.0
```

When merged into an app fat JAR, the `../lib/` directory may **no longer exist**. A vendor library's `Implementation-Version` also does not automatically represent the app. Similarly, Java modules/OSGi bundles carry metadata requiring different class loaders/layouts and are not automatically safe after fat-JAR merging.

That is why you must inspect the **manifest of the final artifact**, not just the POM. For signed source JARs, also inspect **named manifest sections** containing digest entries.

### 3.4. Manifest Format Standard

The Java JAR File Specification specifies:

- Headers formatted as `Name: value`, with a space after `:`.
- The **main section** comes first; named sections start with `Name:` and are separated by blank lines.
- No physical line may exceed **72 UTF-8 bytes**, not 72 characters.
- Continuation lines of a long header begin with **a single space**.
- Do not repeat header names within the same section; ordering among non-version headers typically carries no priority semantics.

Therefore, if a long `Class-Path` wraps across lines when extracting `MANIFEST.MF`, do not treat continuation lines as separate paths. Use **`java.util.jar.Manifest` or `JarFile`** to read logical values.

## 4. Colliding Resources: Each Kind Needs Its Own Strategy

| Category | Example | Appropriate Handling |
| --- | --- | --- |
| Java SPI descriptors | `META-INF/services/org.example.spi.GreetingProvider` | **`ServicesResourceTransformer`** |
| Line-by-line lists | `META-INF/demo/providers.list` | **`AppendingTransformer`** if format allows |
| Spring metadata | `META-INF/spring.handlers`, `META-INF/spring.schemas` | `AppendingTransformer`/framework-appropriate solution |
| Plexus metadata | `META-INF/plexus/components.xml` | **`ComponentsXmlResourceTransformer`** |
| ResourceBundles | `Messages.properties` and locale variants | **`ResourceBundleAppendingTransformer`** |
| Other XML/JSON/properties | `settings.xml`, `app.json` | Merge per **schema and consumer semantics**, do not concatenate blindly |
| Java classes with same FQCN | `org/example/Util.class` | Resolve via dependencies/versions/relocation; never append bytecode |
| `LICENSE`/`NOTICE` | `META-INF/LICENSE`, `META-INF/NOTICE` | Preserve legal notices per license terms |
| JAR signatures | `META-INF/*.SF`, `.RSA`, `.DSA`, `.EC`, `SIG-*` | Do not keep source signatures as the new JAR's signature |

### 4.1. Java `ServiceLoader` Requires Merging Service Files

Java SPI uses a file **named exactly after the interface**:

```text
META-INF/services/org.example.spi.GreetingProvider
```

Each line lists a **fully qualified provider class name**, e.g.:

```text
org.example.alpha.AlphaGreeting
```

When another dependency declares the same file containing:

```text
org.example.beta.BetaGreeting
```

Shade needs:

```xml
<transformer implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
```

This transformer merges service configurations and can also update class names during **relocation** when needed. Without merging, all classes may be in the JAR yet `ServiceLoader` still sees only one implementation.

### 4.2. `AppendingTransformer` for Appendable Files

If the format is a **line-by-line list**:

```text
alpha
```

and:

```text
beta
```

at the same logical resource path, you can use:

```xml
<transformer implementation="org.apache.maven.plugins.shade.resource.AppendingTransformer">
    <resource>META-INF/demo/providers.list</resource>
</transformer>
```

producing one resource containing both lines. **Line order is not guaranteed** because input ordering can vary; if the app requires stable output, sort while reading or use a format with priority rules.

**Do not apply** `AppendingTransformer` to two JSON objects or two XML documents when concatenating them yields invalid syntax. A properties file with duplicate keys may also be parsed under specific precedence rules; do not concatenate without knowing the policy.

### 4.3. Other Transformers

Per Shade documentation:

- `ComponentsXmlResourceTransformer` handles Plexus `components.xml`.
- `XmlAppendingTransformer` targets certain XML resources with compatible semantics.
- `ResourceBundleAppendingTransformer` handles localized resource bundles.
- `ApacheLicenseResourceTransformer` and `ApacheNoticeResourceTransformer` handle certain license/`NOTICE` cases, yet **do not remove the duty to preserve valid attribution**.
- Some plugin versions include dedicated transformers for MicroProfile, OpenWebBeans, or framework-specific metadata.

Depending on the library/framework, a specialized packager may be needed. One transformer cannot solve **every duplicate file**.

### 4.4. Duplicate `.class` vs. Duplicate `.properties`

If Shade prints:

```text
... have some overlapping classes
```

you must identify **which artifacts** own the same binary class name. Causes include two versions coexisting in the graph, forked libraries, incomplete package relocation, or a non-`clean` build holding stale artifacts. Inspect with:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

In a reactor:

```bash
mvn -pl :app org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

If you genuinely need two libraries with identically named classes, consider **Shade relocations** and tests for reflection/service files. **Never use `AppendingTransformer` to merge two `.class` files.**

## 5. Source JAR Signatures: Why Signatures Don't Carry Over to the New JAR

A signed JAR may contain:

```text
META-INF/MANIFEST.MF
META-INF/VENDOR.SF
META-INF/VENDOR.RSA
```

Other signature formats include `.DSA`, `.EC`, and `SIG-*` in `META-INF`, per the Java JAR File Specification.

When repackaging, entries can change in content, name, path, or manifest; previously signed signature/digest data **no longer represents the bytes of the new uber JAR**. If source signature metadata remains, runtime or `jarsigner` may report:

```text
java.lang.SecurityException:
Invalid signature file digest for Manifest main attributes
```

This is an **illustrative error pattern**, not a promise of exact wording across all JDKs/JARs.

### 5.1. Filtering Signature-Related Files in Shade

Scoped across artifacts processed by Shade:

```xml
<filters>
    <filter>
        <artifact>*:*</artifact>
        <excludes>
            <exclude>META-INF/*.SF</exclude>
            <exclude>META-INF/*.DSA</exclude>
            <exclude>META-INF/*.RSA</exclude>
            <exclude>META-INF/*.EC</exclude>
            <exclude>META-INF/SIG-*</exclude>
        </excludes>
    </filter>
</filters>
```

The three patterns `.SF`, `.DSA`, `.RSA` appear in official Shade examples; `.EC` and `SIG-*` come from the Java JAR File Specification. This filter **strips legacy signature files no longer valid in the new JAR**.

**Crucial distinction:** **filtering signature files is not signature verification; nor is it re-signing the output JAR**. If integrity/provenance guarantees are required, verify **original source artifacts before transformation**, then sign the **final artifact** itself if release policy requires it.

### 5.2. Why Not Filter All of `META-INF`?

Do not use an overly broad rule deleting everything under `META-INF`, because that can delete:

- `META-INF/services/...` used by Java SPI.
- `META-INF/LICENSE` and `META-INF/NOTICE` required by licenses.
- Framework descriptors, module metadata, and other runtime indexes.
- The manifest packaged at the end.

The goal of filtering is removing **specifically the obsolete files**, not "silencing all warnings".

### 5.3. Digests in the Manifest Can Remain

A signed JAR may contain **named sections**:

```text
Name: org/example/SomeClass.class
SHA-256-Digest: ...
```

After shading, those hashes may no longer match the final bytes. Do not claim filtering `.SF`/`.RSA` solves **all signed-source manifest metadata**. You must **inspect the final manifest**, especially when source JARs were signed and carried digest entries. If a completely fresh archive is needed, generate a clean/accurate manifest via the packaging workflow and run verification tests.

If a signed vendor JAR **must retain its original signature**, it is usually better to **keep that JAR intact under `lib/`** inside a distribution ZIP/TAR rather than unpacking it.

### 5.4. Verifying and Signing in the Right Order

A responsible workflow:

1. Resolve source dependencies from trusted repositories, pinning versions.
2. Where policy requires, verify checksums/signatures of **original source JARs**.
3. Shade/Assembly as planned, filtering invalidated source signature metadata.
4. Inspect manifest, service descriptors, resources, classes, and run smoke tests.
5. **Sign the final JAR** when needed, after the final packaging/merge step.
6. Use `jarsigner -verify` to verify the **final** signed artifact; never modify the JAR after signing.

Using the JDK tool:

```bash
jarsigner -verify -verbose -certs path/to/signed.jar
```

For an **unsigned** demo JAR, the tool may report `jar is unsigned`. This is **not** a passing signature check; nor does it automatically invalidate a lab that does not require signed output. Avoid storing private keys or keystore passwords in POMs or source control.

## 6. Java 17 Lab: Two JARs Declaring Services and Resources

To demonstrate a real resource collision, build a **5-project Maven reactor**: root parent, an SPI, two provider modules, and an app:

```text
shade-overlap-demo/
├── pom.xml
├── spi/
│   ├── pom.xml
│   └── src/main/java/org/example/spi/GreetingProvider.java
├── provider-alpha/
│   ├── pom.xml
│   └── src/main/
│       ├── java/org/example/alpha/AlphaGreeting.java
│       └── resources/
│           ├── META-INF/services/org.example.spi.GreetingProvider
│           └── META-INF/demo/providers.list
├── provider-beta/
│   ├── pom.xml
│   └── src/main/
│       ├── java/org/example/beta/BetaGreeting.java
│       └── resources/
│           ├── META-INF/services/org.example.spi.GreetingProvider
│           └── META-INF/demo/providers.list
└── app/
    ├── pom.xml
    └── src/main/java/org/example/app/Main.java
```

Each of the two providers lives in **its own JAR** with **identical resource paths** but different contents. Thus Shade must merge rather than arbitrarily copying one file.

Dependency graph:

```text
spi ---> provider-alpha --\
  \                         > app
   ---> provider-beta  ----/
```

`app` also declares a direct dependency on `spi`. The Maven reactor builds prerequisites before `app`, so from root only a single `mvn clean package` is needed.

### 6.1. Complete Root `pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>shade-overlap-demo</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>spi</module>
        <module>provider-alpha</module>
        <module>provider-beta</module>
        <module>app</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
    </properties>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.14.1</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.5.1</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
```

Root is both **aggregator** (via `<modules>`) and **parent** (children declare `<parent>`). `pluginManagement` pins compiler/JAR plugin versions. Shade is **configured only inside `app`**, not in the parent's `<build><plugins>`, so provider modules do not accidentally shade their own artifacts.

### 6.2. `spi/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>org.example</groupId>
        <artifactId>shade-overlap-demo</artifactId>
        <version>1.0.0</version>
    </parent>
    <artifactId>spi</artifactId>
    <packaging>jar</packaging>
</project>
```

### 6.3. `spi/src/main/java/org/example/spi/GreetingProvider.java`

```java
package org.example.spi;

public interface GreetingProvider {
    String id();
    String message();
}
```

Interface shared by providers and the consumer app; no frameworks beyond the JDK. Provider classes must implement both methods.

### 6.4. `provider-alpha/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>org.example</groupId>
        <artifactId>shade-overlap-demo</artifactId>
        <version>1.0.0</version>
    </parent>
    <artifactId>provider-alpha</artifactId>
    <packaging>jar</packaging>
    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>spi</artifactId>
            <version>${project.version}</version>
        </dependency>
    </dependencies>
</project>
```

### 6.5. `provider-alpha/src/main/java/org/example/alpha/AlphaGreeting.java`

```java
package org.example.alpha;

import org.example.spi.GreetingProvider;

public final class AlphaGreeting implements GreetingProvider {
    public AlphaGreeting() {
    }

    @Override
    public String id() {
        return "alpha";
    }

    @Override
    public String message() {
        return "Hello from Alpha";
    }
}
```

Public no-arg constructor so classpath-based Java `ServiceLoader` can instantiate the provider per contract.

Two resource files **for `provider-alpha`**:

`provider-alpha/src/main/resources/META-INF/services/org.example.spi.GreetingProvider`

```text
org.example.alpha.AlphaGreeting
```

`provider-alpha/src/main/resources/META-INF/demo/providers.list`

```text
alpha
```

Resource files should be UTF-8 **with a trailing newline**. The service descriptor line is the binary class name, not a Maven GAV or `.class` path.

### 6.6. `provider-beta/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>org.example</groupId>
        <artifactId>shade-overlap-demo</artifactId>
        <version>1.0.0</version>
    </parent>
    <artifactId>provider-beta</artifactId>
    <packaging>jar</packaging>
    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>spi</artifactId>
            <version>${project.version}</version>
        </dependency>
    </dependencies>
</project>
```

### 6.7. `provider-beta/src/main/java/org/example/beta/BetaGreeting.java`

```java
package org.example.beta;

import org.example.spi.GreetingProvider;

public final class BetaGreeting implements GreetingProvider {
    public BetaGreeting() {
    }

    @Override
    public String id() {
        return "beta";
    }

    @Override
    public String message() {
        return "Hello from Beta";
    }
}
```

Two resource files for **`provider-beta`**:

`provider-beta/src/main/resources/META-INF/services/org.example.spi.GreetingProvider`

```text
org.example.beta.BetaGreeting
```

`provider-beta/src/main/resources/META-INF/demo/providers.list`

```text
beta
```

**They intentionally share identical filenames** with `provider-alpha`, while the Java classes have distinct FQCNs. That is a valid resource collision requiring merging.

### 6.8. Complete `app/pom.xml`: Three Transformers and Signature Filters

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>org.example</groupId>
        <artifactId>shade-overlap-demo</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>spi</artifactId>
            <version>${project.version}</version>
        </dependency>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>provider-alpha</artifactId>
            <version>${project.version}</version>
        </dependency>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>provider-beta</artifactId>
            <version>${project.version}</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-shade-plugin</artifactId>
                <version>3.6.2</version>
                <executions>
                    <execution>
                        <id>create-executable-uber-jar</id>
                        <phase>package</phase>
                        <goals>
                            <goal>shade</goal>
                        </goals>
                        <configuration>
                            <shadedArtifactAttached>true</shadedArtifactAttached>
                            <shadedClassifierName>all</shadedClassifierName>
                            <createDependencyReducedPom>false</createDependencyReducedPom>
                            <minimizeJar>false</minimizeJar>
                            <filters>
                                <filter>
                                    <artifact>*:*</artifact>
                                    <excludes>
                                        <exclude>META-INF/*.SF</exclude>
                                        <exclude>META-INF/*.DSA</exclude>
                                        <exclude>META-INF/*.RSA</exclude>
                                        <exclude>META-INF/*.EC</exclude>
                                        <exclude>META-INF/SIG-*</exclude>
                                    </excludes>
                                </filter>
                            </filters>
                            <transformers>
                                <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                                    <mainClass>org.example.app.Main</mainClass>
                                    <manifestEntries>
                                        <Implementation-Title>Shade Overlap Demo</Implementation-Title>
                                        <Build-Channel>training</Build-Channel>
                                    </manifestEntries>
                                </transformer>
                                <transformer implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
                                <transformer implementation="org.apache.maven.plugins.shade.resource.AppendingTransformer">
                                    <resource>META-INF/demo/providers.list</resource>
                                </transformer>
                            </transformers>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

**This configuration is the core of the lesson:**

1. Shade runs at **`package`**, after app JAR packaging in the default lifecycle.
2. `shadedArtifactAttached=true` creates **classifier `all`** rather than replacing the main artifact.
3. `createDependencyReducedPom=false` avoids generating a reduced POM for the demo; in production libraries, decide based on artifact publication strategy.
4. `minimizeJar=false` prevents pruning providers loaded via `ServiceLoader` that static analysis might overlook.
5. `<filters>` strips legacy source signature files unsuitable for the new archive.
6. `ManifestResourceTransformer` sets `org.example.app.Main` for the final JAR.
7. `ServicesResourceTransformer` merges the two Java SPI service descriptors.
8. `AppendingTransformer` concatenates the identically named line-list resource from both provider JARs.

**Do not place Shade plugin in the root parent** because all child JARs would be affected by inheritance. Root manages only compiler/JAR plugin versions.

### 6.9. `app/src/main/java/org/example/app/Main.java`

```java
package org.example.app;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.ServiceLoader;
import org.example.spi.GreetingProvider;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws IOException {
        List<GreetingProvider> providers = new ArrayList<>();
        ServiceLoader.load(GreetingProvider.class).forEach(providers::add);
        providers.sort(Comparator.comparing(GreetingProvider::id));

        System.out.println("providers=" + providers.size());
        for (GreetingProvider provider : providers) {
            System.out.println(provider.id() + "=" + provider.message());
        }

        String path = "META-INF/demo/providers.list";
        InputStream input = Main.class.getClassLoader()
                .getResourceAsStream(path);
        if (input == null) {
            throw new IllegalStateException("Missing " + path);
        }

        try (BufferedReader reader = new BufferedReader(
                new InputStreamReader(input, StandardCharsets.UTF_8))) {
            List<String> lines = reader.lines()
                    .map(String::trim)
                    .filter(line -> !line.isEmpty())
                    .sorted()
                    .toList();
            System.out.println("resources=" + String.join(",", lines));
        }
    }
}
```

Java 17 provides `ServiceLoader` and `Stream.toList()`. Code uses `sorted()` so it does not depend on Shade's input order, since **provider/resource ordering is not an API contract**. `Main` reads both SPI providers and the line-list resource, verifying two independent transformers.

### 6.10. Run the Build and Observe Exact Output

From the `shade-overlap-demo/` directory:

```bash
java -version
javac -version
mvn -version
mvn -B clean package
```

Maven reactor builds the JAR modules in dependency order. Once plugins/dependencies resolve successfully, outputs:

```text
spi/target/spi-1.0.0.jar
provider-alpha/target/provider-alpha-1.0.0.jar
provider-beta/target/provider-beta-1.0.0.jar
app/target/app-1.0.0.jar
app/target/app-1.0.0-all.jar
```

**Run the right shaded artifact:**

```bash
java -jar app/target/app-1.0.0-all.jar
```

**Exact expected stdout:**

```text
providers=2
alpha=Hello from Alpha
beta=Hello from Beta
resources=alpha,beta
```

Output explanation:

- `providers=2`: both `META-INF/services` contributions survived merging.
- `alpha=...` and `beta=...`: both classes were bundled and instantiated by `ServiceLoader`.
- `resources=alpha,beta`: `META-INF/demo/providers.list` was appended, then sorted and comma-joined by the program.

This is the **application's stdout**, not full Maven logs.

**Warning about the JAR file:** `app/target/app-1.0.0.jar` is the **plain JAR** because Shade was configured with `shadedArtifactAttached=true`. It is not the executable fat JAR in this example; you must run `app-1.0.0-all.jar`.

### 6.11. Inspect Entries in the Shaded JAR

```bash
jar tf app/target/app-1.0.0-all.jar
```

Essential entries that must exist:

```text
META-INF/MANIFEST.MF
META-INF/services/org.example.spi.GreetingProvider
META-INF/demo/providers.list
org/example/spi/GreetingProvider.class
org/example/alpha/AlphaGreeting.class
org/example/beta/BetaGreeting.class
org/example/app/Main.class
```

`jar tf` only lists **entry names**, not verifying merged resource contents. To verify content and manifest, use `java.util.jar.JarFile` (next section) or extract **into a separate inspection directory** to avoid leaving clutter in the repository.

### 6.12. Java Utility to Read Manifest and Merged Resources

Create a **standalone** file `JarInspector.java` to inspect the archive without adding it to the demo reactor:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;
import java.util.jar.Manifest;

public final class JarInspector {
    private JarInspector() {
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException("Expected JAR path");
        }
        try (JarFile jar = new JarFile(args[0])) {
            Manifest manifest = jar.getManifest();
            if (manifest == null) {
                throw new IllegalStateException("Manifest missing");
            }
            System.out.println("Main-Class=" + manifest
                    .getMainAttributes().getValue("Main-Class"));

            for (String name : new String[] {
                    "META-INF/services/org.example.spi.GreetingProvider",
                    "META-INF/demo/providers.list"}) {
                JarEntry entry = jar.getJarEntry(name);
                if (entry == null) {
                    throw new IllegalStateException("Missing " + name);
                }
                try (InputStream input = jar.getInputStream(entry)) {
                    String content = new String(input.readAllBytes(),
                            StandardCharsets.UTF_8);
                    System.out.println("resource=" + name);
                    System.out.print(content);
                }
            }
        }
    }
}
```

How to run **when placing the utility next to the `shade-overlap-demo/` folder**:

```bash
javac JarInspector.java
java JarInspector shade-overlap-demo/app/target/app-1.0.0-all.jar
```

If running from inside root `shade-overlap-demo/`, change the JAR path argument to `app/target/app-1.0.0-all.jar`.

**Do not assert provider line order in the utility's stdout** because it prints raw merged contents. QA criteria are `Main-Class=org.example.app.Main`, **both class names appearing** in the SPI descriptor, and the list file containing both `alpha` and `beta`. For exact deterministic stdout, use the `Main` program with `sorted()` in section 6.10.

## 7. Experimenting by Intentionally Removing Transformers

### 7.1. Removing ServicesResourceTransformer

In the `app` POM, temporarily remove:

```xml
<transformer implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
```

Then run:

```bash
mvn -B clean package
java -jar app/target/app-1.0.0-all.jar
```

When two dependencies both have `META-INF/services/org.example.spi.GreetingProvider` without an appropriate merge rule, the descriptor may retain only one contribution. The program may print `providers=1`, or exhibit another symptom depending on packaging behavior. **Do not rely on alpha or beta winning consistently**: that is not a stable contract. Restore the transformer after the experiment.

### 7.2. Removing AppendingTransformer

Temporarily remove the fragment:

```xml
<transformer implementation="org.apache.maven.plugins.shade.resource.AppendingTransformer">
    <resource>META-INF/demo/providers.list</resource>
</transformer>
```

Then the line-list resource may keep only one copy, and `resources=` output will miss either `alpha` or `beta`. Merely checking `jar tf` and seeing `META-INF/demo/providers.list` **still exists** is not enough: you must inspect **its contents**.

After observing, restore both transformers and re-run `mvn clean package`.

### 7.3. Do Not Fix It by Hardcoding Providers

If removing a transformer causes `ServiceLoader` to miss an implementation, do not fix `Main` by directly calling `new AlphaGreeting()` and `new BetaGreeting()`. That hides the **SPI packaging metadata bug**. In a real plugin system, consumer source code does not know the provider list ahead of time; the proper fix is **preserving service registrations**.

## 8. Assembly `jar-with-dependencies` and Resource Merging Limitations

Maven Assembly Plugin provides the **`jar-with-dependencies`** descriptor. It unpacks project + runtime dependency JARs into a single JAR and can set `Main-Class` via Maven Archiver. However, this is **basic uber-JAR support**, not equivalent to Shade transformers when two JARs share SPI/resource paths.

To compare, replace **only the Shade configuration in `app/pom.xml`** with this plugin fragment:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-assembly-plugin</artifactId>
    <version>3.8.0</version>
    <configuration>
        <descriptorRefs>
            <descriptorRef>jar-with-dependencies</descriptorRef>
        </descriptorRefs>
        <archive>
            <manifest>
                <mainClass>org.example.app.Main</mainClass>
            </manifest>
        </archive>
    </configuration>
    <executions>
        <execution>
            <id>create-basic-fat-jar</id>
            <phase>package</phase>
            <goals>
                <goal>single</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

**This is an alternative test configuration**, not part of the runnable POM in section 6. Output from the built-in descriptor is typically:

```text
app/target/app-1.0.0-jar-with-dependencies.jar
```

`java -jar` can launch `Main`, yet **you should not expect both service files and line-list resources to merge completely**. Results depend on Assembly's unpack/duplicate handling logic. For this case, **Shade + transformers** is the more suitable choice.

### 8.1. An Assembly ZIP/TAR Can Be Better Than a Fat JAR

A distribution layout like this has practical value:

```text
release/
├── app.jar
├── lib/
│   ├── spi-1.0.0.jar
│   ├── provider-alpha-1.0.0.jar
│   └── provider-beta-1.0.0.jar
├── bin/
│   └── run.sh
└── config/
```

Here, JARs are kept **as intact files** (unpacked = false), so source manifests, service descriptors, and signatures if any **are not overwritten due to ZIP path collisions**. Configure the classpath/run script properly; Java `ServiceLoader` reads service descriptors from each JAR via the classloader.

This is especially useful when vendor artifacts must preserve original signatures, when running on the module path, or when frameworks rely on separate dependency JAR layouts.

### 8.2. When to Combine Shade and Assembly?

A pipeline can do:

```text
compile/test
    |
Shade -> app-all.jar
    |
Assembly -> distribution.zip (app-all.jar + scripts + config)
```

Each plugin has **one clear responsibility**, instead of two plugins fighting to alter the same artifact. If `app-all.jar` already embeds dependencies, do not unpack/re-bundle it with `jar-with-dependencies` by mistake.

## 9. Relocation, Minimization, and Dynamic Loading

### 9.1. Relocation Is Not Another Name for Exclusion

Shade supports renaming packages:

```xml
<relocations>
    <relocation>
        <pattern>org.example.alpha</pattern>
        <shadedPattern>org.example.internal.alpha</shadedPattern>
    </relocation>
</relocations>
```

**Advanced fragment** under Shade configuration; absent from the main demo. If `AlphaGreeting` is relocated, its binary class name changes. `ServicesResourceTransformer` supports updating service descriptor names accordingly.

However, relocation cannot automatically anticipate all reflection strings, serialized names, JNI registrations, OSGi/module metadata, or custom framework-parsed configurations. Real tests are needed for dynamic loading paths.

### 9.2. Why Doesn't the Demo Enable `minimizeJar`?

Classes like `AlphaGreeting` and `BetaGreeting` are used **indirectly via `ServiceLoader`**, not always explicitly imported/called by `Main`. Static-analysis-based minimization may drop classes that appear unused.

Hence the demo chooses:

```xml
<minimizeJar>false</minimizeJar>
```

This keeps source artifacts intact to demonstrate resource merging. If you want to use minimize in production, add **runtime integration tests** covering SPI, reflection, serialization, and framework-specific registrations, and review Shade's `includes`/`entryPoints`.

### 9.3. `dependency-reduced-pom.xml` Should Not Be Ignored in Published Libraries

Shade can generate **`dependency-reduced-pom.xml`** reflecting bundled dependencies. The demo sets:

```xml
<createDependencyReducedPom>false</createDependencyReducedPom>
```

to avoid generating a reduced POM in a lab where the shaded JAR is a separate **classifier** and the project is not deployed as a library for consumers. In production, especially when the shaded output **replaces the main artifact** and is published to a Maven repository, the reduced POM should be carefully evaluated so bundled dependencies are not pulled a second time. Do not blindly copy a demo setting.

## 10. Diagnosing Duplicate Warnings and Runtime Errors

| Symptom | Common Cause | How to Handle |
| --- | --- | --- |
| `no main manifest attribute` | Running plain JAR or missing `Main-Class` | Check shaded artifact and `ManifestResourceTransformer` |
| `ClassNotFoundException`/`NoClassDefFoundError` | Dependency class missing/excluded/minimized | `jar tf`, `dependency:tree`, try disabling minimization |
| `ServiceConfigurationError` | Descriptor points to missing or relocated class | `ServicesResourceTransformer`, check service path/content |
| Only one provider found | Colliding service file unmerged | Use `ServicesResourceTransformer` |
| `resources=alpha` missing beta | Colliding line-list file not appended | `AppendingTransformer` for that exact resource |
| JSON or XML fails to parse | Blind concatenation of incompatible formats | Appropriate transformer or custom merge strategy |
| `Invalid signature file digest` | Source JAR signature no longer valid | Filter incompatible signature metadata, re-sign if needed |
| `jarsigner` reports unsigned | JAR is not signed | Do not treat as verified; sign if release policy requires |
| `META-INF/*.SF` still in output | Missing filter or wrong pattern/scope | Check filters and actual entries |
| Stripping all of `META-INF` broke app | Overly broad filter | Exclude only necessary signature files |
| Missing `LICENSE`/`NOTICE` | Accidentally excluded/overwritten legal metadata | Review license policy, preserve attribution |
| Multiple `com/example/Util.class` | Duplicate class definitions | Check graph, versions, relocation |
| Shade warnings grow across non-`clean` builds | Re-shading an already-shaded artifact from previous run | Use `mvn clean package`, inspect inputs |
| Enabling minimize makes provider vanish | Static reachability misses dynamic SPI | Disable minimize, test and declare entry points |
| `ServiceLoader` fails after relocation | Descriptor not updated with new class names | Merge + relocation support, runtime tests |
| Manifest `Class-Path` points to missing JAR | Source manifest carried obsolete paths | Fix final manifest, test `java -jar` |
| JAR with `module-info.class` fails | Uber JAR does not preserve full module identity | Review module path/distribution strategy |
| Output does not match expected filename | Attached classifier/`finalName`/`outputFile` | Inspect Shade goal options and `target` |
| Failure occurs only in CI | Different JDK/version/caches/source artifacts | Pin versions, clean build, inspect dependency tree |

### 10.1. Step-by-Step Investigation

1. Run from root:

   ```bash
   mvn -B -V clean verify
   ```

2. Identify the exact **final shaded artifact**, do not confuse the plain main JAR with the fat JAR.
3. List archive entries via `jar tf`.
4. Inspect logical `Main-Class` in `META-INF/MANIFEST.MF`.
5. Inspect contents of `META-INF/services`, resource lists, and colliding configs.
6. Run `java -jar` and check **both provider count and resource contents**.
7. If duplicate classes exist, trace `dependency:tree`/artifact sources.
8. If signed JARs are involved, check source signature policy, inspect final signature paths/named manifest digests, and re-sign if needed.
9. Try a **clean build** before changing filters because cached output can cause noisy warnings.
10. Run CI/runtime smoke tests in an environment without the developer machine's dependency classpath.

## 11. Checking Resource Paths and Signatures in CI

Useful commands:

```bash
mvn -B clean verify
java -jar app/target/app-1.0.0-all.jar
jar tf app/target/app-1.0.0-all.jar
jarsigner -verify -verbose -certs app/target/app-1.0.0-all.jar
```

**Clearly distinguish purposes:** `java -jar` verifies runtime; `jar tf` verifies entries; `jarsigner` verifies signatures on signed archives. **For an unsigned demo, unsigned output is normal and is not a passing signature check.**

On Unix you can filter `META-INF`:

```bash
jar tf app/target/app-1.0.0-all.jar | grep 'META-INF/'
```

On PowerShell:

```powershell
jar tf app/target/app-1.0.0-all.jar | Select-String 'META-INF/'
```

These commands only show **names**, not validating named manifest sections, service descriptor contents, licenses, or trust policies.

### 11.1. Assertions Better Than Checking `BUILD SUCCESS`

For the demo, a quality test should verify:

```text
Main-Class = org.example.app.Main
Service providers count = 2
Provider IDs = alpha, beta
Merged resource lines = alpha, beta
Required classes all present
Unexpected signature-related files absent
```

If the app has framework plugin metadata, add corresponding tests. If legal/security policy requires a signed artifact, test signature verification **after signing**, not just checking that `.SF` files are absent.

### 11.2. Legal Metadata Is Not a Warning to Ignore

When Shade encounters multiple `LICENSE`, `LICENSE.txt`, `NOTICE`, or similar metadata files, specialized transformers can technically merge/deduplicate them. Yet each dependency's license may legally require retaining copyright notices, `NOTICE`, or license texts upon distribution.

Never apply a broad filter just to "tidy up the archive". Review license obligations of real artifacts and design an appropriate release process.

### 11.3. Reproducibility

The sample root POM includes:

```xml
<project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
```

This helps archive plugins supporting deterministic timestamps. However, reproducible builds also depend on plugin versions, input JAR bytes, code generation, resource merge order, environment, and metadata. Do not claim the same `outputTimestamp` **guarantees** identical JAR hashes on every machine.

## 12. Self-Check Questions

**1.** Two dependencies share path `META-INF/services/org.example.spi.GreetingProvider`. Why is a transformer needed?  
**Answer:** To merge provider declarations and avoid losing one implementation when paths collide.

**2.** Which transformer is used for Java SPI?  
**Answer:** `ServicesResourceTransformer`.

**3.** Which transformer sets `Main-Class` in Shade?  
**Answer:** `ManifestResourceTransformer`.

**4.** Can `AppendingTransformer` be used to concatenate two independent JSON objects?  
**Answer:** No if concatenation yields invalid JSON; merge according to schema.

**5.** Why shouldn't `.SF`/`.RSA` signatures be kept intact inside a shaded JAR?  
**Answer:** Those signatures protect original source JAR bytes and no longer represent the modified archive contents/manifest.

**6.** Does filtering signatures mean the shaded JAR is newly signed?  
**Answer:** No. A separate signing and verification step is required if needed.

**7.** Why shouldn't you exclude all of `META-INF`?  
**Answer:** Because it holds essential SPI descriptors, legal metadata, framework registries, and the manifest.

**8.** Does Assembly `jar-with-dependencies` guarantee merging services like Shade?  
**Answer:** No. It provides basic uber JAR support; use Shade for complex merging.

**9.** Why does the demo produce both `app-1.0.0.jar` and `app-1.0.0-all.jar`?  
**Answer:** Because `shadedArtifactAttached=true` and classifier name is `all`.

**10.** Does `jar tf` showing the service resource prove both providers are present?  
**Answer:** No. You must inspect the merged file contents or actually run `ServiceLoader`.

**11.** Why does the demo set `minimizeJar=false`?  
**Answer:** Providers are loaded indirectly, so the minimizer might drop them if it cannot infer dynamic references.

**12.** How can relocation affect SPI?  
**Answer:** Provider/interface names change; service descriptors must update accordingly.

**13.** Two JARs both contain `org/example/Foo.class`. Can `AppendingTransformer` fix that?  
**Answer:** No. You must resolve dependencies/version conflicts or use relocation.

**14.** What should you use if vendor signatures must remain intact?  
**Answer:** A distribution ZIP/TAR keeping original JARs unpacked rather than shading those JARs.

**15.** Why doesn't `BUILD SUCCESS` prove resource merging worked?  
**Answer:** Compilation and packaging can succeed even when SPI or config files are overwritten and fail at runtime.

**16.** When `jarsigner` prints `jar is unsigned`, should you report "signature verified"?  
**Answer:** No. Unsigned is different from signature verification PASS.

**17.** How should digest entries in named manifest sections from signed source JARs be handled?  
**Answer:** Check compatibility with the new JAR and generate a clean/accurate manifest when needed; do not treat filtering `.SF` alone as a guarantee.

**18.** When Shade prints excessive overlap warnings after a non-`clean` build, what should you try first?  
**Answer:** Try `mvn clean package` and inspect input artifacts and warnings before adding exclusions.

## 13. Pre-Release Checklist

- [ ] Clearly choose output type: shaded JAR, assembled JAR, or ZIP/TAR.
- [ ] `Main-Class` points to the right class with a Java entry point.
- [ ] Do not blindly inherit manifests from source dependencies.
- [ ] When signed source JARs exist, inspect manifest named sections/digests.
- [ ] `META-INF/services` requiring merging use `ServicesResourceTransformer`.
- [ ] Colliding resource lists have format-appropriate merge rules.
- [ ] Never blindly concatenate XML/JSON/properties with duplicate keys.
- [ ] Duplicate `.class` entries are resolved via dependency graph/versions/relocation, not hidden warnings.
- [ ] If relocating classes, test reflection/SPI/framework metadata.
- [ ] If using minimization, test dynamic providers.
- [ ] Never strip broad `META-INF` just for legacy signatures.
- [ ] Source signatures verified prior to transformation when policy requires.
- [ ] Final archive signed **after packaging** and verified when policy requires.
- [ ] `LICENSE`/`NOTICE` and legal obligations preserved.
- [ ] Runtime smoke tests run against the **actual final artifact**.
- [ ] Artifact name/classifier verified when deploying.
- [ ] CI uses controlled JDK/Maven/plugin versions.
- [ ] Never treat `BUILD SUCCESS` as proof of license, signature, or runtime semantics.

## 14. Official References

1. [Apache Maven Shade Plugin — Usage](https://maven.apache.org/components/plugins/maven-shade-plugin/usage.html)
2. [Apache Maven Shade Plugin — Resource Transformers](https://maven.apache.org/components/plugins/maven-shade-plugin/examples/resource-transformers.html)
3. [Apache Maven Shade Plugin — Selecting Contents for Uber JAR](https://maven.apache.org/components/plugins/maven-shade-plugin/examples/includes-excludes.html)
4. [Apache Maven Shade Plugin — shade:shade](https://maven.apache.org/components/plugins/maven-shade-plugin/shade-mojo.html)
5. [Apache Maven Shade Plugin — Executable JAR](https://maven.apache.org/plugins/maven-shade-plugin/examples/executable-jar.html)
6. [Apache Maven Assembly Plugin — Predefined Assembly Descriptors](https://maven.apache.org/plugins/maven-assembly-plugin/descriptor-refs.html)
7. [Apache Maven Assembly Plugin — Usage and Executable JAR](https://maven.apache.org/plugins/maven-assembly-plugin/usage.html)
8. [Java SE 17 — JAR File Specification / signed JAR](https://docs.oracle.com/en/java/javase/17/docs/specs/jar/jar.html)
9. [Oracle Java — Verifying Signed JAR Files](https://docs.oracle.com/javase/tutorial/deployment/jar/verify.html)
10. [Java SE 17 API — ServiceLoader](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/ServiceLoader.html)
11. [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)

**Remember:** **Shade does not automatically know which resources must merge semantically; configure manifest, service/resource transformers, and signature filters selectively. Assembly `jar-with-dependencies` only provides basic fat JAR support. Signatures from source JARs do not transfer intact to a repackaged JAR.** Only declare a build correct after checking the manifest, merged files, `ServiceLoader`, and security policies on the **final artifact itself**.
