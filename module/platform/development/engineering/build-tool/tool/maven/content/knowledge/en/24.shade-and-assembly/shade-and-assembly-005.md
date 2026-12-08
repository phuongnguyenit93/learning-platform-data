# Resource Transformers and Merging META-INF/services Files with Maven Shade Plugin

## 1. The Problem: Uber-JAR Contains All Classes, Yet ServiceLoader Misses Providers

The Maven Shade Plugin can combine classes and resources from a project and its dependency JARs into one **uber-JAR** (also called a shaded/fat JAR). However, multiple dependencies may contain **resources at the exact same path**. For example, two libraries implementing a Java SPI may both contain:

~~~text
META-INF/services/org.example.spi.GreetingProvider
~~~

JAR A lists provider name:

~~~text
org.example.providers.alpha.AlphaGreetingProvider
~~~

JAR B lists provider name:

~~~text
org.example.providers.beta.BetaGreetingProvider
~~~

When running the application with **two separate JARs on the classpath**, `java.util.ServiceLoader` reads the provider-configuration files and discovers both implementations. Inside a single resulting ZIP/JAR, however, **a given entry path should have only one valid resource copy**. If packaging does not meaningfully merge contents, one descriptor can be lost/overwritten or packaged unexpectedly. The application still compiles, Shade still builds a JAR, yet `ServiceLoader` may find only one provider, no providers, or fail with configuration errors.

The proper solution with Maven Shade is:

~~~xml
<transformer implementation=
    "org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
~~~

**`ServicesResourceTransformer`** specifically handles entries under `META-INF/services/`: it **merges provider lists** for the same service, and also **renames classes inside service metadata when Shade performs relocation**. Official Maven Shade documentation clearly describes both responsibilities.

> **Remember:** Merely merging `.class` files into one archive is not enough. For SPIs using `ServiceLoader`, you must preserve and merge the **provider registration resources** in `META-INF/services/`.

This lesson focuses on resource transformers, especially `ServicesResourceTransformer`, the `ServiceLoader` mechanism, and a Java 17 example featuring **two provider JARs + one app** to verify the post-Shade uber-JAR discovers both providers. It also distinguishes Shade's role from the Maven Assembly Plugin, manifests, and relocation/minimization scenarios.

## 2. What Are Resources in a JAR and Why Can Names Collide?

A standard JAR is a ZIP archive containing Java bytecode and various resources. Example layout:

~~~text
some-library.jar
├── org/example/lib/SomeClass.class
├── META-INF/MANIFEST.MF
├── META-INF/services/org.example.spi.GreetingProvider
├── META-INF/spring.handlers
├── config/defaults.properties
└── META-INF/NOTICE
~~~

Components:

- `.class`: Java bytecode.
- `META-INF/MANIFEST.MF`: manifest metadata, which may contain `Main-Class`.
- `META-INF/services/<fully-qualified-service-name>`: one or more implementation names for `ServiceLoader` to locate providers.
- `META-INF/spring.handlers`, `META-INF/spring.schemas`: integration metadata for certain frameworks.
- `.properties`, XML, JSON, resource bundles: contents read by code or frameworks via classloader/resource APIs.
- `LICENSE`/`NOTICE`: copyright/attribution documents that must be reviewed when distributing.

While each dependency remains in its own JAR, two files sharing the path `META-INF/services/org.example.spi.GreetingProvider` exist in **two separate archives**. The Java classloader can find multiple resources with the same name across the classpath.

When building an uber-JAR, Shade must **choose how to handle collisions**. "Take one file", "append bytes unconditionally", "merge XML", or "merge Java SPI service descriptors" are **different behaviors**. There is no single "merge every resource" rule that is always right.

A common mistake is merely verifying that:

~~~text
AlphaGreetingProvider.class
BetaGreetingProvider.class
~~~

are both inside the uber-JAR and concluding `ServiceLoader` will definitely use both. **Class presence does not mean the provider is properly registered.**

## 3. How Do Java SPI and ServiceLoader Work?

In Java, a **Service Provider Interface (SPI)** is an interface or abstract class known upfront to the application, while a provider is an implementation discoverable at runtime.

Example interface:

~~~java
package org.example.spi;

public interface GreetingProvider {
    String id();
    String greet(String name);
}
~~~

Provider A:

~~~java
package org.example.providers.alpha;

import org.example.spi.GreetingProvider;

public final class AlphaGreetingProvider implements GreetingProvider {
    public AlphaGreetingProvider() {
    }

    @Override
    public String id() {
        return "alpha";
    }

    @Override
    public String greet(String name) {
        return "Hello " + name + " from Alpha";
    }
}
~~~

The application does not necessarily call `new AlphaGreetingProvider()`. It can request:

~~~java
ServiceLoader<GreetingProvider> loader =
        ServiceLoader.load(GreetingProvider.class);

for (GreetingProvider provider : loader) {
    System.out.println(provider.id());
}
~~~

The Java snippets in this section are **conceptual standalone fragments**, not a full project; the complete runnable project is in sections 9–13.

For **service providers on the classpath**, `ServiceLoader` discovers providers through files under `META-INF/services/`. The filename is the full binary name of the **service type**, and the contents are implementation class names.

For interface `org.example.spi.GreetingProvider`:

~~~text
File:
META-INF/services/org.example.spi.GreetingProvider

Content:
org.example.providers.alpha.AlphaGreetingProvider
~~~

The file must be **UTF-8** encoded. One file can list multiple implementations, one name per line; blank lines and appropriate whitespace are ignored; `#` starts a comment per Java SPI format.

**Provider requirements in this lesson (classpath SPI):**

- The implementation class is a `public` concrete class.
- Implements/extends the appropriate service type.
- Has a `public` no-argument constructor so Java can instantiate it.
- The name in the descriptor matches the compiled package and class name completely.
- The provider class and its dependencies are visible to the appropriate classloader.

Java 17 `ServiceLoader` documentation also defines separate rules for **named JPMS modules**, discussed in section 19. The runnable example here **does not use `module-info.java`**, so classpath descriptor rules apply.

## 4. Why Can a Multi-JAR Classpath Succeed While a Fat JAR Fails?

Suppose:

~~~text
Provider Alpha JAR:
    org/example/providers/alpha/AlphaGreetingProvider.class
    META-INF/services/org.example.spi.GreetingProvider
        -> org.example.providers.alpha.AlphaGreetingProvider

Provider Beta JAR:
    org/example/providers/beta/BetaGreetingProvider.class
    META-INF/services/org.example.spi.GreetingProvider
        -> org.example.providers.beta.BetaGreetingProvider
~~~

When archives are separate:

~~~text
java -cp "app.jar:spi-api.jar:provider-alpha.jar:provider-beta.jar" \
    org.example.app.Main
~~~

This command is **illustrative for Linux/macOS** and only runs when those files actually exist at those names/paths. Windows uses `;` to separate classpath entries.

A classpath can contain **two identically named resources** across different archives; `ServiceLoader` processes all service configuration files found. When Shade **unpacks and merges** everything into one JAR without appropriate service metadata handling, the path collision means **you cannot assume both lists are preserved**.

For example, a broken result might be:

~~~text
META-INF/services/org.example.spi.GreetingProvider
    org.example.providers.alpha.AlphaGreetingProvider
~~~

while the actual JAR still contains both:

~~~text
org/example/providers/alpha/AlphaGreetingProvider.class
org/example/providers/beta/BetaGreetingProvider.class
~~~

The Beta class is present, yet **`ServiceLoader` does not scan all class files looking for classes implementing an interface**. It primarily relies on service registration metadata for classpath providers.

**Do not claim Shade without a transformer will always pick Alpha or always drop Beta**; collision behavior depends on input archives, plugin, and ordering. The takeaway is that **there is no guarantee of proper SPI merging** without an appropriately capable transformer.

## 5. What Exactly Does ServicesResourceTransformer Do?

Full implementation name:

~~~text
org.apache.maven.plugins.shade.resource.ServicesResourceTransformer
~~~

Responsibilities per Apache Maven Shade Plugin:

1. Collects `META-INF/services/...` entries appearing in the project and dependencies.
2. Aggregates provider lines belonging to the **same service interface**.
3. Writes a single consolidated service descriptor into the output shaded JAR.
4. When Shade performs **class/package relocation**, updates provider class names inside descriptors as well as the service descriptor filename when the service type itself is relocated.

Example with two input files:

~~~text
# provider-alpha.jar
META-INF/services/org.example.spi.GreetingProvider
org.example.providers.alpha.AlphaGreetingProvider
~~~

~~~text
# provider-beta.jar
META-INF/services/org.example.spi.GreetingProvider
org.example.providers.beta.BetaGreetingProvider
~~~

After merging, the logical output content must contain **both**:

~~~text
META-INF/services/org.example.spi.GreetingProvider
org.example.providers.alpha.AlphaGreetingProvider
org.example.providers.beta.BetaGreetingProvider
~~~

**Line order in the output should not be treated as a business contract.** Do not design the application to rely on Alpha or Beta being discovered first; if ordering matters, use `id`, explicit priority, or sorting defined by the application itself.

**Do not treat the transformer as a full semantic validator:** if a provider name points to a nonexistent class, invalid constructor, missing dependency, or broken relocated provider, `ServiceLoader` can still throw `ServiceConfigurationError`. The transformer handles metadata at packaging time; the application must still be tested at runtime.

## 6. Minimal Shade Plugin Configuration

Basic XML fragment for a project building an uber-JAR:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-shade-plugin</artifactId>
    <version>3.6.2</version>
    <executions>
        <execution>
            <id>shade-package</id>
            <phase>package</phase>
            <goals>
                <goal>shade</goal>
            </goals>
            <configuration>
                <transformers>
                    <transformer
                        implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
                </transformers>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

This is a **fragment to place inside `<build><plugins>`** of a POM, not a standalone POM.

- `version` is the **Maven Shade Plugin** version, not a Java SPI version.
- `shade:shade` runs in the `package` phase when bound as above.
- `ServicesResourceTransformer` must sit inside `configuration/transformers` applying to the Shade goal.
- The transformer is **not added automatically** just because Maven sees dependencies containing `META-INF/services`.
- Java `ServiceLoader` does not need to be declared as a project dependency since it is part of the JDK.

This fragment alone **does not make the JAR runnable with `java -jar`**: an executable JAR needs a **manifest `Main-Class`**. Section 7 adds another transformer with that specific job.

## 7. ManifestResourceTransformer Does Not Replace ServicesResourceTransformer

To run:

~~~bash
java -jar target/service-app-1.0.0-all.jar
~~~

the shaded JAR needs a manifest containing `Main-Class` pointing to a valid main class. Shade provides the transformer:

~~~xml
<transformer
    implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
    <mainClass>org.example.app.Main</mainClass>
</transformer>
~~~

**`ManifestResourceTransformer`** sets/updates manifest entries in the shaded output JAR. It **does not merge `META-INF/services` provider lists**. Conversely, `ServicesResourceTransformer` processes SPI entries but **does not write `Main-Class`**.

In an executable SPI-enabled build, both are needed:

~~~xml
<transformers>
    <transformer
        implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
    <transformer
        implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
        <mainClass>org.example.app.Main</mainClass>
    </transformer>
</transformers>
~~~

The two transformers solve **two distinct goals**:

| Transformer | Target File/Resource | Role |
| --- | --- | --- |
| `ServicesResourceTransformer` | `META-INF/services/*` | Merges provider entries, updates class names upon relocation. |
| `ManifestResourceTransformer` | `META-INF/MANIFEST.MF` | Sets `Main-Class` and other manifest entries. |

**Do not turn every duplicate resource into manifest entries.** Resource transformation depends on the **format and semantics of each resource type**.

## 8. Java SPI Service Descriptors: Easy-to-Miss Details

### 8.1. Filename Must Be the Service Interface Name

For service type:

~~~java
package org.example.spi;
public interface GreetingProvider {}
~~~

the correct registration path is:

~~~text
src/main/resources/META-INF/services/org.example.spi.GreetingProvider
~~~

Do not mistake it for:

~~~text
src/main/resources/META-INF/services/org.example.providers.alpha.AlphaGreetingProvider
~~~

because that is the **implementation name**, not the service type name.

### 8.2. Contents List the Provider Class Name, Without `.class`

Correct:

~~~text
org.example.providers.alpha.AlphaGreetingProvider
~~~

Wrong:

~~~text
org/example/providers/alpha/AlphaGreetingProvider.class
~~~

Do not add `.java`, do not write `new`, and do not write Maven coordinates.

### 8.3. Must Reside in the Resources Directory

In a standard Maven Java project:

~~~text
src/main/resources/META-INF/services/org.example.spi.GreetingProvider
~~~

is copied by Maven Resources Plugin into:

~~~text
target/classes/META-INF/services/org.example.spi.GreetingProvider
~~~

and packaged into the JAR by Maven JAR Plugin. If placed in `src/test/resources`, it normally goes only into test output and **does not become a runtime provider descriptor of the main JAR**.

### 8.4. Newlines and Encoding

A valid UTF-8 descriptor can contain:

~~~text
# Provider used by the Alpha library
org.example.providers.alpha.AlphaGreetingProvider

# Another provider, if packaged in the same archive:
org.example.providers.beta.BetaGreetingProvider
~~~

`ServiceLoader` ignores comments and blank lines per format rules. For separate libraries, each provider JAR only lists its own provider. In the uber-JAR output, the transformer merges both sources.

### 8.5. Class Name Must Match Final Bytecode

If you change a `package`, rename a class, or use Shade relocation, the descriptor **must reflect the final name present in the output**. A provider cannot be found merely because the source name still exists in Git; runtime reads the **packaged metadata**.

## 9. Complete Java 17 Project: Two Provider JARs and One App

The following lab uses a **Maven reactor with four child projects**:

1. `spi-api`: exposes the `GreetingProvider` interface.
2. `provider-alpha`: contains `AlphaGreetingProvider` and a `META-INF/services` file.
3. `provider-beta`: contains `BetaGreetingProvider` and an identically named `META-INF/services` file.
4. `service-app`: depends on the three projects above and runs `ServiceLoader`; only this module builds the uber-JAR with Shade.

The parent `pom.xml` uses `pom` packaging and manages Maven plugin versions. The project **does not use `module-info.java`**, so the demo stays focused on **classpath `ServiceLoader` + `META-INF/services`**.

Directory tree:

~~~text
shade-services-demo/
├── pom.xml
├── spi-api/
│   ├── pom.xml
│   └── src/main/java/org/example/spi/GreetingProvider.java
├── provider-alpha/
│   ├── pom.xml
│   └── src/main/
│       ├── java/org/example/providers/alpha/AlphaGreetingProvider.java
│       └── resources/META-INF/services/org.example.spi.GreetingProvider
├── provider-beta/
│   ├── pom.xml
│   └── src/main/
│       ├── java/org/example/providers/beta/BetaGreetingProvider.java
│       └── resources/META-INF/services/org.example.spi.GreetingProvider
└── service-app/
    ├── pom.xml
    └── src/
        ├── main/java/org/example/app/Main.java
        └── test/java/org/example/app/ServiceLoadingTest.java
~~~

In the examples:

- JDK 17+ and Maven 3.9.x compatible with the plugins.
- Maven Shade Plugin `3.6.2`; Maven Compiler Plugin `3.13.0`; Maven Surefire `3.5.2`; JUnit Jupiter `5.11.4` for a smoke test.
- Version `1.0.0` is chosen for training, not an existing artifact on Maven Central.
- Provider names are sorted **in the application** so stdout does not depend on Java discovery order.

## 10. Parent pom.xml and SPI API

### 10.1. Root shade-services-demo/pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.shade</groupId>
    <artifactId>shade-services-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>spi-api</module>
        <module>provider-alpha</module>
        <module>provider-beta</module>
        <module>service-app</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.13.0</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-resources-plugin</artifactId>
                    <version>3.3.1</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-surefire-plugin</artifactId>
                    <version>3.5.2</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
~~~

This is a **complete POM**. Root acts as both aggregator (listing child modules) and parent (children declare `<parent>`), yet **does not produce a Java JAR itself** because packaging is `pom`.

`pluginManagement` manages plugin versions when child lifecycle/plugin executions use them. It does not run Shade in the parent; Shade is declared **only in `service-app/pom.xml`**. This avoids trying to package the whole reactor before child artifacts exist.

### 10.2. spi-api/pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.example.shade</groupId>
        <artifactId>shade-services-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>spi-api</artifactId>
    <packaging>jar</packaging>
</project>
~~~

### 10.3. spi-api/src/main/java/org/example/spi/GreetingProvider.java

~~~java
package org.example.spi;

public interface GreetingProvider {
    String id();
    String greet(String name);
}
~~~

This is the shared interface implemented by both provider classes. Keeping the API in a separate module ensures each provider depends on **the exact same** Java type; if you accidentally package two different versions of the SPI API at runtime, class identity/compatibility errors can occur.

## 11. Provider Alpha: POM, Java Class, and Service Descriptor

### 11.1. provider-alpha/pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.example.shade</groupId>
        <artifactId>shade-services-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>provider-alpha</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.example.shade</groupId>
            <artifactId>spi-api</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</project>
~~~

The provider depends on `spi-api` to compile `implements GreetingProvider`. This is a real **Maven project dependency**, not the provider name string inside `META-INF/services`.

### 11.2. provider-alpha/src/main/java/org/example/providers/alpha/AlphaGreetingProvider.java

~~~java
package org.example.providers.alpha;

import org.example.spi.GreetingProvider;

public final class AlphaGreetingProvider implements GreetingProvider {
    public AlphaGreetingProvider() {
    }

    @Override
    public String id() {
        return "alpha";
    }

    @Override
    public String greet(String name) {
        return "Hello " + name + " from Alpha";
    }
}
~~~

The class has a public no-argument constructor and implements the interface properly. Java `String` operations here are minimal so focus stays off business logic.

### 11.3. provider-alpha/src/main/resources/META-INF/services/org.example.spi.GreetingProvider

**Exact contents of the resource file:**

~~~text
org.example.providers.alpha.AlphaGreetingProvider
~~~

The filename **is the SPI interface name**; the line inside is the **provider implementation name**. Do not add `;`, `.class`, or mix XML in here.

When building `provider-alpha`, Resources Plugin copies this file to `target/classes/META-INF/services/...`, then JAR Plugin packages it into `provider-alpha-1.0.0.jar`.

## 12. Provider Beta: Colliding META-INF/services Path

### 12.1. provider-beta/pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.example.shade</groupId>
        <artifactId>shade-services-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>provider-beta</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.example.shade</groupId>
            <artifactId>spi-api</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</project>
~~~

### 12.2. provider-beta/src/main/java/org/example/providers/beta/BetaGreetingProvider.java

~~~java
package org.example.providers.beta;

import org.example.spi.GreetingProvider;

public final class BetaGreetingProvider implements GreetingProvider {
    public BetaGreetingProvider() {
    }

    @Override
    public String id() {
        return "beta";
    }

    @Override
    public String greet(String name) {
        return "Hello " + name + " from Beta";
    }
}
~~~

### 12.3. provider-beta/src/main/resources/META-INF/services/org.example.spi.GreetingProvider

~~~text
org.example.providers.beta.BetaGreetingProvider
~~~

This is the **exact same path** as `provider-alpha`'s service resource file, yet **different contents**. That is completely normal across two separate JARs, and is precisely the problem that must be solved when packaging both into one shaded JAR.

Notice:

~~~text
provider-alpha.jar -> META-INF/services/org.example.spi.GreetingProvider
provider-beta.jar  -> META-INF/services/org.example.spi.GreetingProvider
~~~

If you inspect the local Maven repository, each JAR keeps its own descriptor. When Shade creates the final output JAR, `ServicesResourceTransformer` merges the provider lists into a single valid descriptor.

## 13. App POM: Shade Plugin + Two Resource Transformers

### 13.1. service-app/pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.example.shade</groupId>
        <artifactId>shade-services-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>service-app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.example.shade</groupId>
            <artifactId>spi-api</artifactId>
            <version>1.0.0</version>
        </dependency>

        <dependency>
            <groupId>org.example.shade</groupId>
            <artifactId>provider-alpha</artifactId>
            <version>1.0.0</version>
        </dependency>

        <dependency>
            <groupId>org.example.shade</groupId>
            <artifactId>provider-beta</artifactId>
            <version>1.0.0</version>
        </dependency>

        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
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
                        <id>make-executable-uber-jar</id>
                        <phase>package</phase>
                        <goals>
                            <goal>shade</goal>
                        </goals>
                        <configuration>
                            <!-- Keep the ordinary thin JAR and attach a separate -all JAR. -->
                            <shadedArtifactAttached>true</shadedArtifactAttached>
                            <shadedClassifierName>all</shadedClassifierName>
                            <createDependencyReducedPom>false</createDependencyReducedPom>
                            <minimizeJar>false</minimizeJar>

                            <!-- Remove signature files made invalid by repackaging.
                                 Do not remove service descriptors, LICENSE or NOTICE. -->
                            <filters>
                                <filter>
                                    <artifact>*:*</artifact>
                                    <excludes>
                                        <exclude>META-INF/*.SF</exclude>
                                        <exclude>META-INF/*.DSA</exclude>
                                        <exclude>META-INF/*.RSA</exclude>
                                    </excludes>
                                </filter>
                            </filters>

                            <transformers>
                                <transformer
                                    implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
                                <transformer
                                    implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                                    <mainClass>org.example.app.Main</mainClass>
                                </transformer>
                            </transformers>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

This is the **complete POM** for `service-app`. Key parts explained:

- The three project dependencies `spi-api`, `provider-alpha`, `provider-beta` are built by the Maven reactor and provided to the app. **Declaring only one provider JAR means the transformer cannot invent the missing provider.**
- `junit-jupiter` is in `scope=test`: used for `ServiceLoadingTest`, not a runtime provider.
- `shade:shade` is bound to `package` on **`service-app`**, after the thin JAR is built by the JAR Plugin.
- `shadedArtifactAttached=true` and `shadedClassifierName=all` produce an extra JAR with classifier `all`, while keeping the normal main artifact intact. This is intentional to avoid confusing *thin* and *uber* JARs.
- `createDependencyReducedPom=false` keeps the lesson POM easy to follow; for this demo app with a shaded classifier, we do not generate a dependency-reduced POM. When publishing shaded libraries to consumers, evaluate a separate dependency-reduced POM strategy.
- `minimizeJar=false` prevents bytecode-based pruning from dropping providers discovered only via reflection/service metadata.
- `filters` drop legacy JAR signature files such as `.SF`, `.RSA`, `.DSA` that become invalid once JAR contents change. **Do not** exclude `META-INF/services/**`.
- `ServicesResourceTransformer` merges SPI descriptors.
- `ManifestResourceTransformer` writes `Main-Class` so the Java launcher can execute `-all.jar`.

**Security:** stripping old signature metadata avoids "invalid signature digest" errors during repackaging, **not meaning the shaded JAR is newly signed or verified**. If your enterprise requires final artifact signing, sign the final output in a trusted pipeline and verify checksums/provenance. Do not delete `LICENSE`/`NOTICE` arbitrarily.

## 14. App Java Source and JUnit Test

### 14.1. service-app/src/main/java/org/example/app/Main.java

~~~java
package org.example.app;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.ServiceLoader;

import org.example.spi.GreetingProvider;

public final class Main {
    private Main() {
    }

    public static List<String> describeProviders() {
        List<String> lines = new ArrayList<>();

        for (GreetingProvider provider : ServiceLoader.load(GreetingProvider.class)) {
            lines.add(provider.id() + "=" + provider.greet("Maven"));
        }

        // Service discovery order is not a business contract.
        Collections.sort(lines);
        return List.copyOf(lines);
    }

    public static void main(String[] args) {
        List<String> providers = describeProviders();
        if (providers.size() != 2) {
            throw new IllegalStateException(
                    "Expected 2 providers, found " + providers.size());
        }

        System.out.println("providers=" + providers.size());
        providers.forEach(System.out::println);
    }
}
~~~

Key points:

1. App **only imports the interface** `GreetingProvider`, not the Alpha/Beta implementation classes.
2. `ServiceLoader.load(GreetingProvider.class)` finds providers from SPI registrations.
3. Code intentionally **sorts** the ID-prefixed strings so stdout is deterministic regardless of discovery order.
4. If only one provider remains after shading, the app throws `IllegalStateException` instead of silently running with missing features.
5. `List.copyOf` is available in Java 10+ and valid on Java 17.
6. Checking `providers.size() == 2` is specific to a demo with exactly two implementations; in real apps, provider count may vary by configuration.

### 14.2. service-app/src/test/java/org/example/app/ServiceLoadingTest.java

~~~java
package org.example.app;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class ServiceLoadingTest {
    @Test
    void findsBothImplementationsOnTestClasspath() {
        assertEquals(
                List.of(
                        "alpha=Hello Maven from Alpha",
                        "beta=Hello Maven from Beta"),
                Main.describeProviders());
    }
}
~~~

The test is named `ServiceLoadingTest`, matching Surefire's `*Test` rule. It proves the Maven test classpath sees both provider JARs and the Java SPI descriptors **before building the shaded JAR**.

**Important limitation:** unit tests run in the `test` phase, whereas Shade runs in the `package` phase. Thus, this test **does not automatically verify the merged `-all` JAR**. To ensure the transformer actually worked, run `java -jar ...-all.jar` as a smoke test in sections 15/20.

## 15. Build the Full Reactor and Run the Executable Shaded JAR

At the root `shade-services-demo/`:

~~~bash
mvn -B -ntp clean package
~~~

The Maven reactor detects project dependencies, ordering the API library before providers, then the app. Inside `service-app`, Surefire runs `ServiceLoadingTest` first, then Maven Shade Plugin builds the executable uber-JAR.

Key outputs:

~~~text
spi-api/target/spi-api-1.0.0.jar
provider-alpha/target/provider-alpha-1.0.0.jar
provider-beta/target/provider-beta-1.0.0.jar

service-app/target/
  service-app-1.0.0.jar       # thin main JAR (does not contain provider JARs)
  service-app-1.0.0-all.jar   # shaded attached artifact, classifier "all"
~~~

This tree is abbreviated. Plugins may also generate metadata, `target/classes`, `target/test-classes`, and reports.

Run from the **reactor root**:

~~~bash
java -jar service-app/target/service-app-1.0.0-all.jar
~~~

**Exact stdout of just the `java` command**, given the exact sample files and resolved dependencies:

~~~text
providers=2
alpha=Hello Maven from Alpha
beta=Hello Maven from Beta
~~~

Do not mistake those three lines for the entire `mvn clean package` log. Maven may print plugin download logs, compilation, test execution, shade warnings, and lifecycle milestones.

**Why must you choose `-all.jar`?** The project sets `shadedArtifactAttached=true`. The classifierless JAR is the thin JAR and is not guaranteed to contain runtime provider classes. Running by mistake:

~~~bash
java -jar service-app/target/service-app-1.0.0.jar
~~~

is not a valid test of this lesson's shaded JAR, and the thin JAR also **has no `Main-Class`** set by the Shade transformer in this sample. When encountering `no main manifest attribute` or missing classes, verify **which archive you are running** before blaming `ServiceLoader`.

### 15.1. Test Classpath and Shaded JAR Verify Two Different Things

| Check | Stage | What Does It Verify? |
| --- | --- | --- |
| `ServiceLoadingTest` via Surefire | Before Shade (`test`) | Both dependency JARs have valid SPI descriptors on the test classpath. |
| `java -jar ...-all.jar` | After Shade (`package`) | The uber-JAR preserved provider classes and service metadata. |
| Inspect `META-INF/services` in `-all.jar` | After Shade | One merged descriptor holds the expected provider lines. |
| `jar --list` | After Shade | Necessary classes/resources are actually in the archive. |

**These are two separate QA layers.** Passing JUnit before Shade does not eliminate the risk that misconfigured transformers or filters broke the output archive.

## 16. Reading the Merged Service Descriptor in the JAR

The Java JDK provides the `jar` command. To list entries:

~~~bash
jar --list --file service-app/target/service-app-1.0.0-all.jar
~~~

Among the entries in the output, verify presence of:

~~~text
META-INF/services/org.example.spi.GreetingProvider
org/example/spi/GreetingProvider.class
org/example/providers/alpha/AlphaGreetingProvider.class
org/example/providers/beta/BetaGreetingProvider.class
org/example/app/Main.class
META-INF/MANIFEST.MF
~~~

This list shows **expected entries**, not full stdout, and makes no promise on print order.

### 16.1. Extracting Only the Service File to Read

On Linux/macOS, if `unzip` is available:

~~~bash
unzip -p service-app/target/service-app-1.0.0-all.jar \
  META-INF/services/org.example.spi.GreetingProvider
~~~

Logically, contents must include **both** class names:

~~~text
org.example.providers.alpha.AlphaGreetingProvider
org.example.providers.beta.BetaGreetingProvider
~~~

**Do not assert exact byte-for-byte line ordering** when the goal is `ServiceLoader` discovering all providers. Assert by the valid set of provider names or runtime output.

### 16.2. Using Only the JDK jar Tool When unzip Is Unavailable

At root, create a **separate inspection directory** (Linux/macOS):

~~~bash
mkdir -p inspect-service-jar
cd inspect-service-jar
jar --extract --file ../service-app/target/service-app-1.0.0-all.jar \
  META-INF/services/org.example.spi.GreetingProvider
cat META-INF/services/org.example.spi.GreetingProvider
~~~

These commands **extract the file from the JAR into `inspect-service-jar`** without modifying the original JAR. When run in the right directory, you can delete the inspection folder afterward as needed. On Windows PowerShell, use `New-Item`/`Get-Content` or a ZIP viewer to read the resource rather than pasting `cat` as a default CMD command.

**Do not extract JARs from untrusted sources** into directories containing sensitive data or a production workspace; verify the source and use an isolated directory.

## 17. What Happens When You Remove ServicesResourceTransformer?

This experiment **should only be performed on a copy of the project** to understand the failure, not as a final configuration:

1. Keep `ManifestResourceTransformer` so the JAR still has an entry point.
2. Delete the `ServicesResourceTransformer` line in `service-app/pom.xml`.
3. Re-run `mvn clean package`.
4. Run `java -jar service-app/target/service-app-1.0.0-all.jar`.
5. Inspect `META-INF/services/org.example.spi.GreetingProvider` in the new archive.

Risk: the output archive still contains both provider `.class` files, yet the resource is not merged properly, so the app may throw:

~~~text
java.lang.IllegalStateException: Expected 2 providers, found 1
~~~

This is only **one possible observable error**, **not guaranteed stdout/stack trace across every version**: depending on collision handling, you might see 0, 1, 2, or another error. What this proves is that **you cannot rely on default merging to guarantee Java SPI correctness**.

**After the experiment, restore the transformer** and re-run `mvn clean package`. Consider it complete only when the `java -jar ...-all.jar` smoke test prints both providers.

## 18. Relocation: When Packages Change, META-INF/services Must Update Too

Maven Shade supports **class/package relocation**, e.g., moving implementation classes to an internal namespace to avoid conflicts with other libraries.

If we add the following fragment to Shade's `configuration` in the app (without modifying the original demo POM):

~~~xml
<relocations>
    <relocation>
        <pattern>org.example.providers</pattern>
        <shadedPattern>org.example.internal.shaded.providers</shadedPattern>
    </relocation>
</relocations>
~~~

then implementation classes can become:

~~~text
org/example/internal/shaded/providers/alpha/AlphaGreetingProvider.class
org/example/internal/shaded/providers/beta/BetaGreetingProvider.class
~~~

In this case, the service interface `org.example.spi.GreetingProvider` is **not** relocated because it sits outside the pattern. Thus the **resource filename** remains:

~~~text
META-INF/services/org.example.spi.GreetingProvider
~~~

but the **provider names inside** must be updated:

~~~text
org.example.internal.shaded.providers.alpha.AlphaGreetingProvider
org.example.internal.shaded.providers.beta.BetaGreetingProvider
~~~

`ServicesResourceTransformer` can update these names when Shade performs relocation. If a descriptor were simply copied/concatenated as plain text without rewriting FQCNs, `ServiceLoader` would try loading classes **from the old nonexistent package** and throw `ServiceConfigurationError`.

**Boundary:** if the service interface itself is also relocated, both the **filename after `META-INF/services/`** and provider class references may need updating according to the renamed module/type names. Hence, a specialized transformer is much safer than a plain text-appending transformer.

In public library design, you generally should not relocate an SPI API that consumers use directly without understanding binary compatibility consequences. The runnable example **leaves relocation off** so learners can inspect the initial result easily.

## 19. How Does ServicesResourceTransformer Differ from AppendingTransformer?

Some colliding resources only need their contents appended, yet **each format has different semantics**.

| Resource Type | Typically Suitable Transformer | Reason |
| --- | --- | --- |
| `META-INF/services/<service-type>` | **`ServicesResourceTransformer`** | Merges provider names, updates class names on relocation. |
| `META-INF/MANIFEST.MF` | `ManifestResourceTransformer` | Replaces/sets manifest attributes, `Main-Class`. |
| `META-INF/spring.handlers` | `AppendingTransformer` | Appends contents of resources meant to be appended per framework docs. |
| `META-INF/spring.schemas` | `AppendingTransformer` | Collects metadata sharing a path via appropriate appending. |
| Resource bundle `Messages.properties` | `ResourceBundleAppendingTransformer` | Supports merging resource bundles, including locales. |
| Special XML descriptors | `XmlAppendingTransformer` or a dedicated transformer | Must understand how to concatenate/merge XML structure. |
| `META-INF/plexus/components.xml` | `ComponentsXmlResourceTransformer` | Merges Plexus component descriptors. |
| `LICENSE`, `NOTICE` | Appropriate license transformer/treatment | Prevents losing attribution; do not strip arbitrarily. |

Example `AppendingTransformer` for a specific file:

~~~xml
<transformer
    implementation="org.apache.maven.plugins.shade.resource.AppendingTransformer">
    <resource>META-INF/spring.handlers</resource>
</transformer>
~~~

This is only a **fragment to add inside `transformers`**, not required for the demo. `AppendingTransformer` appends contents generically; it **has no dedicated responsibility for rewriting Java class names inside SPI files**. For `META-INF/services/`, prefer `ServicesResourceTransformer`.

**Do not add every transformer at once "just to be safe".** Transformers touching the same resource or assuming the wrong format can yield broken or non-reproducible output. Select the right transformer based on actual colliding files.

## 20. How Assembly jar-with-dependencies Differs from Shade Here

Maven Assembly Plugin has a predefined `jar-with-dependencies` descriptor to produce a JAR containing binary output and **unpacked** dependencies. It works well for simple packaging needs. However, Apache Maven Assembly documentation explicitly states **`jar-with-dependencies` only provides basic uber-JAR support** and recommends Shade when finer control is needed.

Comparison:

| Criterion | Assembly `jar-with-dependencies` | Shade + `ServicesResourceTransformer` |
| --- | --- | --- |
| Combines project classes/dependencies | Yes, per assembly descriptor. | Yes, per Shade artifact selection. |
| Merges multiple identically named provider descriptors with Java SPI semantics | **Do not assume** SPI-aware merging by default. | Has a dedicated transformer designed for this. |
| Relocates Java packages/classes | Not a primary feature of built-in `jar-with-dependencies`. | Shade supports relocation. |
| Updates provider names in `META-INF/services` after relocation | Do not expect automatically. | `ServicesResourceTransformer` handles it accordingly. |
| Manifest `Main-Class` | Configurable via assembly/archiver archive/manifest. | `ManifestResourceTransformer` for shaded JAR. |
| When to use | Simple distribution archives or cleanly defined descriptors. | Uber-JARs requiring SPI/service metadata merging and relocation. |

Do not claim "Assembly always drops service descriptors"—collision behavior can vary by config, dependency order, and plugin. The point is that **the `jar-with-dependencies` template does not offer guaranteed semantic SPI merging like Shade's dedicated transformer**. If an application uses `ServiceLoader`, inspect actual output or pick Shade + transformer.

## 21. minimizeJar Can Break Provider Discovery

Shade has an option:

~~~xml
<minimizeJar>true</minimizeJar>
~~~

It attempts to remove classes deemed unnecessary by dependency analysis. This can shrink archive size, yet code loaded **dynamically** via `ServiceLoader`, reflection, annotations, dependency injection, or dynamic plugin mechanisms may **not appear as a direct class reference in bytecode**.

For example:

~~~java
ServiceLoader.load(GreetingProvider.class)
~~~

does not explicitly name `AlphaGreetingProvider.class` or `BetaGreetingProvider.class`. A reachability analyzer unaware of the dynamic pattern may strip the provider classes or dependencies a provider uses only at runtime.

That is why the demo sets:

~~~xml
<minimizeJar>false</minimizeJar>
~~~

This is an intentional choice for the lesson. **`ServicesResourceTransformer` preserves the descriptor, yet should not be assumed to guarantee every provider class survives if minimizers/filters drop them.**

If your organization needs minimization:

1. Read Shade version docs on `minimizeJar` and entry points.
2. Configure exclusions/`entryPoints` for classes used via reflection/SPI as supported by the plugin.
3. Inspect both class files and `META-INF/services` in the output.
4. Run an actual `java -jar` smoke test and relevant integration tests.
5. Account for dynamic proxies, serializers, `ServiceLoader` providers, and frameworks.

A smaller JAR that drops a provider is **not valid output** even when Maven prints `BUILD SUCCESS`.

## 22. Filters, Signatures, and Legal Resources

An uber-JAR combining multiple JARs may contain digital signatures bound to **original archive contents**. After packaging/relocation, old signatures no longer represent the final bytes. Therefore, many Shade configs exclude legacy signature files under `META-INF`:

~~~xml
<filters>
    <filter>
        <artifact>*:*</artifact>
        <excludes>
            <exclude>META-INF/*.SF</exclude>
            <exclude>META-INF/*.RSA</exclude>
            <exclude>META-INF/*.DSA</exclude>
        </excludes>
    </filter>
</filters>
~~~

This prevents errors like:

~~~text
java.lang.SecurityException: Invalid signature file digest for Manifest main attributes
~~~

but applies only when the real issue is stale signature metadata after shading. Do not treat it as eliminating supply-chain risk; dependency origins still must be verified, and the final shaded artifact needs its own integrity/provenance.

**Do not write a filter like:**

~~~xml
<exclude>META-INF/**</exclude>
~~~

because it can wipe out `META-INF/services`, `META-INF/NOTICE`, `META-INF/LICENSE`, the manifest, and other vital metadata. Frameworks rely on metadata under `META-INF` to operate.

**Licenses:** when bundling third-party libraries into one distributable file, preserve `LICENSE`/`NOTICE` per their respective terms. Shade offers transformers such as Apache License/Notice transformers, though you must review your actual project and licenses; never delete copyright files just to silence duplicate warnings.

## 23. Classpath ServiceLoader and JPMS Module Path Are Different Mechanisms

Java 9+ supports the **Java Platform Module System (JPMS)**. When running **explicit named modules** on the module path, a provider can be declared in `module-info.java` with:

~~~java
module org.example.alpha {
    requires org.example.spi;
    provides org.example.spi.GreetingProvider
        with org.example.providers.alpha.AlphaGreetingProvider;
}
~~~

And the consumer module can declare:

~~~java
module org.example.app {
    requires org.example.spi;
    uses org.example.spi.GreetingProvider;
}
~~~

**The two snippets above are only JPMS illustrations**, **not files from the classpath-based demo in sections 9–15**. With explicit named modules, `uses` and `provides ... with ...` have module-aware semantics; do not assume copying service files recreates the entire module graph.

Key distinctions:

- **Classpath service providers:** usually registered via `META-INF/services/<service-type>`.
- **Explicit named JPMS providers:** registered via `provides ... with ...` in `module-info.java`.
- **Automatic modules:** follow separate bridge/migration rules; check docs and manifest/module names.
- **Shading multiple explicit modular JARs into one file:** can cause `module-info.class` collisions, split packages, and loss of module graph semantics. `ServicesResourceTransformer` is **not a tool for merging `module-info.class` files**.
- The demo uses `java -jar ...-all.jar` as a **classpath launcher**; it makes no claim that output is a properly declared JPMS named module.

If a system truly requires a `jlink` modular runtime image or named modules, design and test a dedicated JPMS packaging strategy rather than merely adding `ServicesResourceTransformer`.

## 24. Relationship to Maven Dependency Scope and Artifact Filtering

Shade can only process artifacts selected into the shaded result per configuration and effective dependency graph. Having `ServicesResourceTransformer` **does not supply a missing dependency JAR**.

In the app example:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.example.shade</groupId>
        <artifactId>spi-api</artifactId>
        <version>1.0.0</version>
    </dependency>
    <dependency>
        <groupId>org.example.shade</groupId>
        <artifactId>provider-alpha</artifactId>
        <version>1.0.0</version>
    </dependency>
    <dependency>
        <groupId>org.example.shade</groupId>
        <artifactId>provider-beta</artifactId>
        <version>1.0.0</version>
    </dependency>
</dependencies>
~~~

Both provider JARs are **compile/runtime dependencies** in the app POM. Thus Maven resolves them with the project, allowing Shade to include them when building the uber-JAR.

Common mistakes:

- Putting a provider dependency in `scope=test`: the test classpath sees the provider, yet production shaded output is not guaranteed to contain it.
- Marking a provider as `provided` thinking the JDK runtime supplies it: when running a standalone fat JAR, the provider may be missing.
- Using Shade `artifactSet/excludes` or `filters` to drop a provider JAR or class.
- Using `minimizeJar` and having the provider class pruned due to dynamic loading.
- Using the wrong classifier: running the thin JAR instead of `-all.jar`.
- Parent declares the provider in `dependencyManagement` yet the app **lacks an actual dependency declaration**.

To debug, run:

~~~bash
mvn -pl :service-app -am org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

This command is for the **complete reactor demo**. It inspects the project dependency graph, **not** whether Shade kept all service metadata. You must check both the output JAR and run the app.

## 25. A Strong Testing Layer: Test Classpath and Post-Shade Smoke Tests

Treat build quality as having **two verification gates**:

### Gate 1: Unit Tests While Dependency JARs Are Still Separate

~~~bash
mvn -B -ntp clean test
~~~

With the sample structure, JUnit `ServiceLoadingTest` expects the list:

~~~text
alpha=Hello Maven from Alpha
beta=Hello Maven from Beta
~~~

This is the **expected Java `List` value**, not Surefire's default stdout. Only when Surefire runs the test and assertions pass can you conclude providers are present on the test classpath.

### Gate 2: Integration/Smoke Test on the Shaded Output

~~~bash
mvn -B -ntp clean package
java -jar service-app/target/service-app-1.0.0-all.jar
~~~

The real app confirms:

~~~text
providers=2
alpha=Hello Maven from Alpha
beta=Hello Maven from Beta
~~~

This is the **end-to-end evidence** that post-transformation output works. If the same JAR ships into containers/serverless/CI, smoke tests should run against the exact artifact being deployed.

Bash shell example for CI to auto-check output from the root:

~~~bash
actual="$(java -jar service-app/target/service-app-1.0.0-all.jar)"
expected="$(printf 'providers=2\nalpha=Hello Maven from Alpha\nbeta=Hello Maven from Beta')"
test "$actual" = "$expected"
~~~

The snippet above uses **Bash/Zsh syntax**; not PowerShell or CMD syntax. `test` exits 0 on match and non-zero on mismatch; CI jobs must fail on non-zero exit codes. Do not use this script when app output includes dynamic fields like timestamps or unsorted random provider order.

On Windows, run `java -jar ...` separately and compare stdout, or write equivalent assertions in PowerShell per CI conventions.

## 26. Troubleshooting: Errors Related to META-INF/services and Shade

| Symptom | Likely Cause | How to Check and Fix |
| --- | --- | --- |
| Classpath finds 2 providers, fat JAR finds only 1. | Two colliding service descriptor files not merged properly. | Add/check `ServicesResourceTransformer`, read merged service file. |
| Provider `.class` exists yet `ServiceLoader` misses it. | Missing `META-INF/services` file or missing provider name inside. | Inspect resource file in JAR, verify path and UTF-8. |
| `ServiceConfigurationError: Provider ... not found` | Descriptor points to old name after relocation or class stripped by filters/minimize. | Compare descriptor against class paths in output. |
| `ServiceConfigurationError: ... not a subtype` | Provider does not implement right SPI type or classloader identity differs. | Check interface version, package, and dependency graph/runtime loader. |
| `ServiceConfigurationError: Unable to get public no-arg constructor` | Provider class breaks classpath provider constructor contract. | Use a `public` concrete class + `public` no-arg constructor. |
| Shade builds JAR yet `java -jar` reports no main manifest. | Missing `ManifestResourceTransformer` or ran thin JAR by mistake. | Check `Main-Class` and make sure you run `-all.jar`. |
| `java -jar` throws `NoClassDefFoundError` despite complete service descriptor. | Missing class or other runtime dependency needed by the provider. | Check included dependencies, filtering, scopes, and compile/runtime graph. |
| App runs providers in unstable order. | Discovery order is not a business contract. | Sort/prioritize by ID in code rather than relying on descriptor order. |
| Provider disappears only when `minimizeJar=true`. | Bytecode analysis misses dynamic `ServiceLoader` references. | Turn off minimize or configure entry points/retention; smoke test. |
| `META-INF/services` vanishes from JAR after filtering. | Overly broad filter like `META-INF/**`. | Narrow filters; do not exclude service metadata. |
| `ServiceConfigurationError` after relocation. | Provider metadata names not rewritten properly. | Use the dedicated transformer, inspect relocated class names. |
| Assembly `jar-with-dependencies` drops SPI providers. | Unpacked service file collisions are not semantically merged. | Use Shade with `ServicesResourceTransformer` or distribute separate JARs. |
| 2 provider names in resource yet only 1 actually loads. | Provider lacks constructor/API/deps or filter/loader failed. | Run `java -jar`, check full exception and JAR entries, not just line count. |
| Signature digest error after shading. | Legacy archive signature invalid after content changes. | Check signature metadata, use proper filters, and re-sign final artifact if policy requires. |
| `-all.jar` missing. | Different `shadedArtifactAttached`/`shadedClassifierName` config, `shade` goal unbound/skipped. | Inspect effective POM, `shade:shade` logs, and output directory. |
| CI uploads only the thin JAR. | Wildcard or wrong path used. | Explicitly upload `service-app-1.0.0-all.jar` when that is the runtime target. |
| Reactor build fails because provider artifacts are missing. | Missing project dependencies or built app module without `-am`. | Build from root or use `-pl :service-app -am`. |
| Provider fails in named module runtime. | JPMS `uses`/`provides`/module graph differs from classpath mode. | Check `module-info.java` and runtime launcher; do not blindly patch with service appending. |
| Duplicate provider names in descriptor. | Multiple provider JARs register the same implementation. | JDK `ServiceLoader` ignores duplicate names when reading; still review duplicate versions/graph to avoid conflicts. |

**Effective investigation chain:** Maven dependency graph → input JARs → Shade transformers/filters/relocation/minimize → merged descriptor and class files → manifest/classloader → run `java -jar` → smoke test report. Never stop at `BUILD SUCCESS` during the Maven `package` stage.

## 27. Security and Reliability Principles

An uber-JAR contains bytes from multiple dependencies, usually running with the application's privileges. Merging metadata alters how provider code is discovered and executed; therefore verify:

1. **Dependency sources:** use only trusted Maven repositories and managed/pinned versions.
2. **SPI implementation code:** `ServiceLoader` instantiates providers; providers can execute code in constructors/static initializers and must not be treated as sandboxed.
3. **Never blindly trust provider names in descriptors:** if an unexpected implementation appears, trace the dependency source and SBOM.
4. **Preserve `LICENSE`/`NOTICE`** and ensure license compliance when repackaging.
5. **Do not ship debug resources/secrets** accidentally left in `src/main/resources`.
6. **Strip obsolete signature metadata deliberately**, and sign/provide provenance for the final artifact per release policy.
7. **Minimize with tests**, never relying solely on static analysis when reflection/SPI exists.
8. **Enable post-Shade smoke tests**, asserting actual provider count or provider IDs.
9. **Check artifact classifier and paths** before upload/deployment.
10. **Evaluate JPMS/classloaders** separately if the app uses frameworks/containers with plugin loaders distinct from the application classloader.
11. **Document Shade/plugin versions** and rationale for transformers/exclusions in code review.
12. **Avoid hand-patching service descriptors via shell post-package** as it diverges the artifact from its POM and reproducibility.
13. **Separate compile-time tests from packaged-artifact tests** in CI; passing tests before Shade does not guarantee the final archive is right.
14. **Do not assume every provider belongs in a single fat JAR:** some providers supply environment-specific implementations; choose dependencies intentionally and understand the discovery strategy.

## 28. Review Checklist Before Delivering an Executable Shaded JAR

- [ ] Project has a clear SPI interface and every provider implements the exact API.
- [ ] Provider classes are concrete, `public`, with a `public` no-arg constructor when using classpath descriptors.
- [ ] Resource files reside at `src/main/resources/META-INF/services/<service-FQCN>`.
- [ ] Descriptor is UTF-8 containing exact fully qualified **provider class names**, with no `.class` or Java source syntax.
- [ ] All needed provider artifacts are Maven dependencies included in shaded output.
- [ ] `shade` goal is bound to the `package` phase in the proper module.
- [ ] `ServicesResourceTransformer` is present, not just `ManifestResourceTransformer`.
- [ ] Manifest has `Main-Class` when running with `java -jar`.
- [ ] If attaching classifier `all`, CI runs/uploads **`-all.jar`**, not the thin JAR by mistake.
- [ ] Filters do not exclude `META-INF/services/**`; signature excludes are considered separately.
- [ ] If relocating classes/packages, post-Shade descriptors reference the new class names.
- [ ] `minimizeJar` does not drop dynamically loaded providers; verified by smoke test.
- [ ] Inspected JAR entries and merged service configuration file.
- [ ] Executed the real app via `java -jar`, confirming **all expected provider IDs**.
- [ ] Distinguished classpath SPI descriptors from JPMS module declarations if modular.
- [ ] Audited licensing/`NOTICE`/security of bundled dependencies.
- [ ] Parent/child Maven reactor dependencies are correct; Shade does not run prematurely at aggregator level.
- [ ] CI stores output artifacts with the right version/classifier and tracks provenance.
- [ ] Provider ordering is handled intentionally by the application, independent of metadata merge order.

## 29. Knowledge Self-Check

1. **Why do two provider JARs with the same `META-INF/services/org.example.spi.GreetingProvider` file still work when kept separate on the classpath?**  
   Because `ServiceLoader` can locate multiple service configuration resources for the same service across the classloader context; each file describes its own provider.

2. **Is merely unpacking every JAR into one archive enough to preserve both providers?**  
   Not guaranteed. Descriptors at the same path must be merged meaningfully.

3. **Which transformer handles `META-INF/services`?**  
   `org.apache.maven.plugins.shade.resource.ServicesResourceTransformer`.

4. **Which transformer writes `Main-Class` for an executable shaded JAR?**  
   `ManifestResourceTransformer`; it does not replace the SPI transformer.

5. **Should a service descriptor filename carry the service name or implementation name?**  
   The **service type** name; inside it lists the fully qualified names of provider implementations.

6. **Is descriptor content `org.example.providers.alpha.AlphaGreetingProvider.class` valid?**  
   No. Write the fully qualified class name without the `.class` extension.

7. **If relocation is enabled for `org.example.providers`, what metadata requires attention?**  
   Provider class names in the service descriptor must update accordingly; `ServicesResourceTransformer` handles that.

8. **Why can JUnit `ServiceLoadingTest` pass while the executable `-all.jar` still fails?**  
   JUnit runs **before Shade** against separate dependency JARs, not checking the merged output.

9. **Why does the demo sort `ServiceLoader` results?**  
   Because discovery order should not be treated as a business contract; sorting by ID yields deterministic stdout.

10. **What issue can `minimizeJar=true` cause?**  
    Dynamically loaded providers can be stripped if static analysis misses them; retain classes or verify at runtime.

11. **Should `META-INF/**` be used as an exclude filter?**  
    Not arbitrarily; it can delete service descriptors, manifests, and license/notice files.

12. **Does Assembly `jar-with-dependencies` completely replace Shade when SPI merging/relocation is needed?**  
    No. Assembly provides basic uber-JAR support, whereas Shade provides specialized transformers and relocation.

13. **What roles do the two JARs created by `shadedArtifactAttached=true` and `shadedClassifierName=all` serve?**  
    A thin main JAR and an attached shaded JAR with classifier `all`; runtime smoke tests must pick `-all.jar`.

14. **Why doesn't using `ServiceLoader` mean you have to write `module-info.java`?**  
    `ServiceLoader` supports service descriptors on the classpath; JPMS named modules are a separate mechanism.

15. **Does a merged descriptor with both provider lines guarantee the app will run?**  
    No. You must verify classes exist, constructors/APIs/dependencies/classloaders are valid, and actually run the app.

## 30. Official References

- [Apache Maven Shade Plugin — Resource Transformers](https://maven.apache.org/plugins/maven-shade-plugin/examples/resource-transformers.html): `ServicesResourceTransformer`, `AppendingTransformer`, `ManifestResourceTransformer`, and other resource types.
- [Apache Maven Shade Plugin — Usage](https://maven.apache.org/plugins/maven-shade-plugin/usage.html): configuring the `shade:shade` goal in the `package` phase.
- [Apache Maven Shade Plugin — Executable JAR](https://maven.apache.org/plugins/maven-shade-plugin/examples/executable-jar.html): `Main-Class` with `ManifestResourceTransformer`.
- [Apache Maven Shade Plugin — shade:shade Goal](https://maven.apache.org/plugins/maven-shade-plugin/shade-mojo.html): `shadedArtifactAttached`, `shadedClassifierName`, `createDependencyReducedPom`, `minimizeJar`, `filters`, and relocations.
- [Apache Maven Shade Plugin — Attaching the Shaded Artifact](https://maven.apache.org/plugins/maven-shade-plugin/examples/attached-artifact.html): main artifact vs. classifier for shaded output.
- [Apache Maven Shade Plugin — Class Relocation](https://maven.apache.org/plugins/maven-shade-plugin/examples/class-relocation.html): renaming packages/classes inside an uber-JAR.
- [Apache Maven Assembly Plugin — Predefined Descriptors](https://maven.apache.org/plugins/maven-assembly-plugin/descriptor-refs.html): built-in `jar-with-dependencies` with basic uber-JAR support.
- [Oracle Java SE 17 — ServiceLoader](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/ServiceLoader.html): SPI, `META-INF/services` files, provider constructors, `ServiceConfigurationError`, and JPMS.
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): scopes and transitive dependencies.
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): reactor and project dependency build order.
- [Apache Maven Surefire Plugin — Usage](https://maven.apache.org/surefire/maven-surefire-plugin/usage.html): running JUnit tests prior to the `package` phase.

**Conclusion:** When multiple JARs register providers for an SPI, building an uber-JAR requires **merging `META-INF/services` according to Java `ServiceLoader` semantics**. With Maven Shade, use **`ServicesResourceTransformer`** to merge and update provider class names, paired with **`ManifestResourceTransformer`** when an executable JAR is desired. Do not rely solely on `BUILD SUCCESS` or `.class` presence: inspect the merged descriptor and run the `-all.jar` itself to confirm `ServiceLoader` sees all providers.
