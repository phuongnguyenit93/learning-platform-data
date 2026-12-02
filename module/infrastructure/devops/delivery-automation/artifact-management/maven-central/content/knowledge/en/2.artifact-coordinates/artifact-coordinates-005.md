# Distinguishing Namespace, groupId, and Java Package Name

When publishing a JVM library to Maven Central, three names often look similar yet serve three distinct purposes: **namespace** defines the scope a publisher is authorized to use, **`groupId`** is part of artifact identification so Maven/Gradle locate the right version, and **Java package name** organizes classes and defines fully qualified type names in source code. Distinguishing them helps avoid publishing rejections, unresolvable dependencies, and unintended API changes.

After this lesson, learners can:

- Explain the roles and relationships among a verified namespace in Central Portal, `groupId` in the POM, and `package` declarations in Java.
- Choose a `groupId` within the authorized publishing scope, even when a group contains multiple libraries.
- Read `groupId:artifactId:version` coordinates, repository artifact paths, and class paths inside JARs without confusion.
- Identify the different impacts of changing `groupId`, `artifactId`, or Java packages.

## 1. Three Identity Layers and One Artifact

| Concept | Where declared/managed? | Which question does it answer? | Example |
| --- | --- | --- | --- |
| **Namespace** | Registered, verified, and authorized in **Sonatype Central Portal** | Under which identifier prefix may the publisher release? | `com.acme` |
| **`groupId`** | Maven POM metadata; Maven/Gradle publishing configuration | Which group in the dependency repository does the artifact belong to? | `com.acme.libs` |
| **`artifactId`** | Maven POM; Gradle publication configuration | What is the specific library/artifact named? | `text-codec` |
| **Java package** | `package` statement at the top of `.java` files | What is the fully qualified name of the class or interface? | `com.acme.text.codec` |

Running example throughout this lesson: suppose an organization holds publishing rights under the **`com.acme`** namespace on Maven Central. The organization creates a text encoding library with these values:

```text
Verified namespace  : com.acme
groupId             : com.acme.libs
artifactId          : text-codec
version             : 1.4.0
Java package        : com.acme.text.codec
Public class name   : com.acme.text.codec.TextCodec
```

Here, `groupId` and Java package are not identical. That is **valid** because they belong to two independent naming mechanisms.

```mermaid
flowchart TD
    N["Central Portal: namespace com.acme verified"] -->|"Authorizes publishing under prefix"| G["POM: groupId com.acme.libs"]
    G --> A["Coordinates: com.acme.libs:text-codec:1.4.0"]
    A --> J["JAR: text-codec-1.4.0.jar"]
    P["Java source: package com.acme.text.codec"] -->|"Classes compiled and packaged"| J
```

**Key takeaway:** dependency managers look up artifacts by Maven coordinates; compilers and the JVM reference classes by fully qualified class name. Where a JAR is downloaded from does not dictate the package names inside that JAR.

## 2. Namespace: Right to Use a Prefix When Publishing

On Maven Central, a namespace proves the publisher has rights to an identifier space, preventing others from publishing libraries under an organization's name they do not own. In the Maven ecosystem, Sonatype documentation also refers to namespace as `groupId` at registration level; when managing multiple libraries, a verified namespace can be viewed as an **authorized prefix** for specific `groupId`s.

Typically, a namespace derives from a domain controlled by the organization, written in reverse order:

```text
Organization-managed domain : acme.com
Proposed namespace          : com.acme
Usable groupIds             : com.acme
                              com.acme.libs
                              com.acme.tools.build
```

To publish via Central Portal, an organization needs a verified namespace and an account/publishing setup authorized to use that namespace. For domain-based namespaces, Sonatype supports proving ownership via DNS TXT records. Certain namespaces based on source-hosting accounts, such as `io.github.<account-name>`, have their own verification flows; signing in with GitHub can grant the corresponding namespace automatically when eligible.

When checking an intended `groupId`:

- `com.acme` and `com.acme.libs` fall under prefix `com.acme`.
- `com.other.libs` does **not** fall under prefix `com.acme`.
- `com.acmeother` is also **not** a subgroup of `com.acme`: subgroups must continue with a dot, such as `com.acme.other`.

You cannot claim publishing rights under `org.apache`, `com.google`, or another organization's namespace merely by typing that value in `pom.xml`. Build config may be syntactically valid yet fail at publish time due to missing namespace permissions.

**Note on hyphens:** Sonatype allows a `groupId` to reflect a hyphenated domain literally, e.g., `my-domain.com` can lead to `com.my-domain`. This `-` character is illegal in Java package name segments. Therefore, the recommendation to keep `groupId` close to Java package naming conventions is a **convention**, not a requirement that both strings be character-for-character identical.

## 3. `groupId`: The Library's Identifier in the Dependency System

A Maven artifact is usually called by its **GAV** coordinate triple:

```text
groupId:artifactId:version
com.acme.libs:text-codec:1.4.0
```

- `groupId` groups artifacts and usually carries a reversed domain prefix or project identity.
- `artifactId` distinguishes products within the same group, such as `text-codec`, `text-codec-json`, or `text-codec-test-utils`.
- `version` distinguishes releases of the same `groupId:artifactId` pair.

In Maven, all three values live in the POM. The following example illustrates the coordinates section of a `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.libs</groupId>
    <artifactId>text-codec</artifactId>
    <version>1.4.0</version>
    <packaging>jar</packaging>
</project>
```

This is only a **minimal POM to identify coordinates**, not a complete POM for publishing to Maven Central. Real releases also require mandatory metadata such as project info, licenses, developers, SCM, plus artifacts requiring signing and release verification steps per the publishing workflow.

In Gradle Kotlin DSL, the equivalent info can be configured as:

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.acme.libs"
version = "1.4.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "text-codec"
        }
    }
}
```

In this configuration, Gradle's `group` serves as the publication's `groupId`, `artifactId` is set explicitly, and `version` is the release version. In real projects, inspect the **publication and generated POM**, because publication `artifactId` does not necessarily match the project directory name.

When storing artifacts in Maven repository layout, dots in `groupId` become directories; `artifactId` and `version` form subsequent levels:

```text
com/acme/libs/
└── text-codec/
    └── 1.4.0/
        ├── text-codec-1.4.0.pom
        └── text-codec-1.4.0.jar
```

Supplementary files like signatures, checksums, source JARs, or Javadoc JARs can reside in the same location. **The repository path above is computed from GAV**, not inferred from Java `package` names.

## 4. Java Package: Class Identity and Source Structure

Java packages are declared directly in source code:

```java
// src/main/java/com/acme/text/codec/TextCodec.java
package com.acme.text.codec;

import java.nio.charset.StandardCharsets;
import java.util.Base64;

public final class TextCodec {
    private TextCodec() {}

    public static String encode(String input) {
        return Base64.getEncoder().encodeToString(input.getBytes(StandardCharsets.UTF_8));
    }
}
```

An application using the library can reference the class via:

```java
import com.acme.text.codec.TextCodec;

class Demo {
    public static void main(String[] args) {
        System.out.println(TextCodec.encode("  hello  "));
    }
}
```

The class's fully qualified name is `com.acme.text.codec.TextCodec`, consisting of **package + class name**. Inside the JAR, the class is packaged at the matching path:

```text
text-codec-1.4.0.jar
└── com/
    └── acme/
        └── text/
            └── codec/
                └── TextCodec.class
```

A single library can contain **multiple packages**, such as `com.acme.text.codec`, `com.acme.text.codec.json`, and `com.acme.text.internal`. Conversely, one package can appear across multiple JARs, though this often causes classpath headaches or *split package* conflicts when using the Java Platform Module System (JPMS).

Maven/Gradle do not require package names to equal `groupId`. Choose packages with a prefix reflecting project ownership and stay consistent, yet never alter packages merely to match the Maven Central path character-for-character. In addition, Java package segments must be valid Java identifiers: for instance, `textcodec` and `text_codec` are valid, whereas `text-codec` is not.

## 5. One Library, Two Naming Usages

Suppose the artifact was published at coordinates `com.acme.libs:text-codec:1.4.0`. Maven users add the dependency:

```xml
<dependency>
    <groupId>com.acme.libs</groupId>
    <artifactId>text-codec</artifactId>
    <version>1.4.0</version>
</dependency>
```

In Gradle Kotlin DSL, the equivalent dependency is:

```kotlin
dependencies {
    implementation("com.acme.libs:text-codec:1.4.0")
}
```

After the build tool downloads the right JAR, Java code then uses the package name:

```java
import com.acme.text.codec.TextCodec;
```

Two steps answer two questions:

1. **Dependency resolution:** `com.acme.libs:text-codec:1.4.0` tells the build tool which artifact to download.
2. **Code compilation:** `com.acme.text.codec.TextCodec` tells the compiler which Java type to use from artifacts on the classpath/module path.

If someone declares dependency `com.acme.text.codec:text-codec:1.4.0` merely because they saw package `com.acme.text.codec`, Maven searches **different coordinates** and may report artifact not found. If the dependency is right yet code imports `com.acme.libs.TextCodec`, the compiler also fails to find the class because no class has that fully qualified name.

## 6. Which Changes Affect Consumers?

| Change | What build tools see | What consumer Java code sees | Consequences to handle |
| --- | --- | --- | --- |
| Changing `groupId` from `com.acme.libs` to `com.acme.codec` | **New artifact coordinates**, even if the JAR holds the same classes | Imports can stay unchanged | Consumers must update dependencies or use transition/migration mechanisms |
| Changing `artifactId` from `text-codec` to `codec-core` | **New artifact coordinates** | Imports can stay unchanged | Consumers must update dependencies |
| Changing `version` from `1.4.0` to `1.5.0` | Another release of the same library | Imports stay unchanged if API remains compatible | Update version and run compatibility tests |
| Changing package from `com.acme.text.codec` to `com.acme.codec` | GAV may remain **unchanged** | **Fully qualified class names change** | Fix imports, public APIs, reflection, and related string references |
| Changing registered namespace or transferring to another organization | Publishing rights need verification/adjustment | Does not change class names automatically | Audit namespace rights for every intended `groupId` |

Keeping GAV unchanged does **not** guarantee source compatibility; keeping package names unchanged does **not** guarantee consumers can download the artifact if Maven coordinates change. Therefore, when designing public libraries, treat both GAV and Java APIs as contracts impacting consumers.

## 7. Confusing Scenarios and How to Handle Them

**Scenario A — Own `com.acme`, want to publish `com.acme.tools.cli`.** This `groupId` sits under the root namespace; ensure the publishing account/config has corresponding permissions. There is no need to create a Java package named literally `com.acme.tools.cli` if code is already organized cleanly another way.

**Scenario B — Own `com.acme`, want to publish `com.acmeother.tool`.** This name does not sit under `com.acme.` and is not covered by rights to the root namespace `com.acme`. Choose an appropriate `groupId` or verify a separate valid namespace.

**Scenario C — Hyphenated namespace, such as `com.my-domain`.** You can use `com.my-domain.libs` as `groupId` if that namespace is authorized. Never write `package com.my-domain.libs;` in Java because syntax is invalid. Choose a valid Java package such as `com.mydomain.libs` and document the mapping between both names clearly.

**Scenario D — Moving a library from an internal repository to Maven Central.** First determine which namespace the organization is authorized to publish; then pick a stable GAV and check Java package names to avoid conflicts. Never assume using a `groupId` in an internal repository grants rights to publish that name on Central.

## 8. Pre-Publish Verification Workflow

1. **Confirm namespace:** namespace is verified in Central Portal and the account or CI has rights to publish via this namespace.
2. **Cross-check GAV:** `groupId` equals the namespace or a valid subgroup; `artifactId` describes the artifact accurately; `version` is the intended release version.
3. **Inspect actual POM:** in Maven, run `mvn help:effective-pom` or `mvn help:evaluate -Dexpression=project.groupId -q -DforceStdout` to see `groupId` after inheritance; in Gradle, inspect the POM generated by `generatePomFileForMavenJavaPublication` (if publication is named `mavenJava`).
4. **Inspect JAR contents:** run `jar tf text-codec-1.4.0.jar`, confirm public classes reside in expected packages; test imports from a sample consumer project.
5. **Test integration:** in a consuming project, declare the exact dependency GAV and import the exact Java class. The two checks answer two different questions.
6. **Finalize release:** prepare POM metadata, source/Javadoc artifacts, signatures, and CI/CD configs per Maven Central publishing requirements; run release verification before publishing.

### Official References

- [Sonatype Central — Register a Namespace](https://central.sonatype.org/register/namespace/): namespace scope, ownership verification, and hyphenated domain exceptions.
- [Apache Maven — Naming Conventions of Maven Coordinates](https://maven.apache.org/guides/mini/guide-naming-conventions.html): conventions for naming `groupId`, `artifactId`, and `version`.
- [Apache Maven — Getting Started Guide](https://maven.apache.org/guides/getting-started/): meaning of POM elements and dependency declarations.
- [Apache Maven — Maven Artifacts](https://maven.apache.org/repositories/artifacts.html): determining artifact coordinates from the effective POM.
- [Sonatype Central — Requirements](https://central.sonatype.org/publish/requirements/): POM metadata, source/Javadoc JARs, checksums, and release signatures.
