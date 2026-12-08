# Javadoc and Documentation Linking for Dependent Libraries in Maven

## 1. What Is Javadoc and Why Do Libraries Need Linked Documentation?

A Java library published to a Maven repository typically includes a **binary JAR**, a POM, and sometimes sources/Javadoc JARs. The binary JAR lets applications compile and run. The POM specifies `groupId`, `artifactId`, `version`, and dependencies. **Javadoc** explains the public API: data types, parameters, return values, exceptions, usage contracts, compatibility level, and version introduced.

The `javadoc` tool is included in the **JDK**. **Apache Maven Javadoc Plugin** uses this tool to turn Java sources/comments into HTML, obtain the classpath from Maven dependencies, generate external links, and package API docs when needed.

For example, our library uses `org.apache.commons.lang3.StringUtils`. When documentation contains `{@link StringUtils#isBlank(CharSequence)}`, readers want to click it to view **Commons Lang's Javadoc**, rather than seeing plain text `StringUtils`.

For this to happen, two conditions must be met:

1. **Symbol resolution:** The Java source/Javadoc tool knows about the `StringUtils` class and `isBlank(CharSequence)` method via the dependency on the classpath.
2. **External documentation resolution:** Javadoc knows the **root of the API docs bundle** for Commons Lang and can read the `package-list` or `element-list` metadata.

Having a dependency in the POM **does not automatically create Javadoc hyperlinks**. Having an external docs URL also **does not help the compiler know about a class without a dependency**.

This lesson covers Maven Javadoc Plugin **3.12.0**, how to use `links`/`offlineLinks`, Java 17 Javadoc, Maven Site, Javadoc JARs, publishing and debugging, along with a runnable Java 17/JUnit 5 example.

## 2. Distinguishing Maven Outputs

| Output | Contents | Tool/command |
| --- | --- | --- |
| Binary JAR | Compiled `.class` files and resources | `mvn package` with `jar` packaging |
| HTML Javadoc | HTML pages describing the project's API | `javadoc:javadoc` |
| Maven Site | Intro pages, reports, and API docs | `mvn site` and `<reporting>` |
| Javadoc JAR | HTML API docs in an archive with classifier `javadoc` | `javadoc:jar` |
| Sources JAR | Java source files | Maven Source Plugin, not Javadoc Plugin |

External links are simply hyperlinks from your HTML to **dependency HTML**. Maven Javadoc Plugin does not embed all of Commons Lang's Javadoc into your Javadoc JAR just because a link was declared.

### Role of Javadoc Comments

A Javadoc comment uses a special comment syntax starting with `/**` before a declaration. Inside are descriptions and tags:

| Tag | Effect |
| --- | --- |
| `@param` | Explains parameter and constraints |
| `@return` | Explains return value |
| `@throws` | Conditions under which exceptions are thrown |
| `@see` | Reference displayed under the "See Also" section |
| `{@link Type}` | Inline hyperlink to a Java symbol |
| `{@link Type#method(Type)}` | Hyperlink to a method with signature |
| `{@code null}` | Code literal, not a hyperlink |
| `@since` | Version in which the API was introduced |
| `@deprecated` | Explains legacy API and replacement path |
| `@apiNote` and `@implNote` | API/implementation notes when needed |

A good comment does not just "restate the method name" but specifies behavior, nullability, immutability, exceptions, and what API consumers need to know.

**Javadoc does not automatically treat every comment like a Markdown README.** The Standard Doclet supports Javadoc tags and valid HTML, such as `<p>` and `<ul><li>`. Java code can compile while the Javadoc tool fails due to unresolved links or invalid HTML.

## 3. Internal Links, External Links, and Method Signatures

Several reference styles:

```text
{@link #label(String)}
{@link NameFormatter#labels(List)}
{@link org.apache.commons.lang3.StringUtils}
{@link org.apache.commons.lang3.StringUtils#isBlank(CharSequence)}
{@link java.util.List}
```

- `#label(String)`: method belonging to the class being documented, usually an **internal link**.
- `NameFormatter#labels(List)`: method of a type within the project itself.
- `StringUtils`: type **external to the project**, belonging to the Commons Lang dependency.
- `java.util.List`: JDK API, also external to the project's sources.

**The signature in a member reference must match the actual declaration.** For example, `StringUtils.isBlank` takes a `CharSequence` parameter, even though Java callers can pass a `String`. Writing `isBlank(String)` in `@link` may prevent Javadoc from resolving that method.

`@see StringUtils` is a block tag; `{@link StringUtils}` creates a link inline in prose. `{@code StringUtils}` only renders code-styled text and does not open a documentation page.

## 4. Why Do External Javadoc URLs Need `package-list` or `element-list`?

The Javadoc tool cannot reliably guess the HTML URL of a type without knowing which packages/modules an external docs bundle publishes. When processing a link option, it typically looks for metadata at the **root of the HTML Javadoc bundle**:

```text
https://docs-provider.example/api/package-list
https://docs-provider.example/api/element-list
```

These are sample URLs only. Older docs bundles usually have `package-list`; docs bundles for modular Java APIs may have `element-list`. The Javadoc tool and plugin must support the corresponding format.

**Do not point to a single class file** like `StringUtils.html`, a project homepage URL, or a binary `.jar`. You must point to the docs root containing metadata and class pages.

Two docs roots used in the example:

- `https://docs.oracle.com/en/java/javase/17/docs/api/` — Java SE 17 API.
- `https://javadoc.io/doc/org.apache.commons/commons-lang3/3.14.0/` — Commons Lang Javadoc, version 3.14.0.

**Verify actual metadata in the build environment.** CDNs, proxies, redirects, or HTTP 404s can cause a URL that opens in a browser not to serve the list file to the Javadoc tool. When a URL is no longer compatible, choose another docs root with valid metadata or prepare `offlineLinks`.

## 5. Ways to Configure External Javadoc Links

### 5.1. Declaring Explicit Links

```xml
<configuration>
    <links>
        <link>https://docs.oracle.com/en/java/javase/17/docs/api/</link>
        <link>https://javadoc.io/doc/org.apache.commons/commons-lang3/3.14.0/</link>
    </links>
</configuration>
```

This is a **plugin configuration snippet**, not a standalone POM. It corresponds to JDK Javadoc's `-link` capability.

**Pin link versions to the dependency binary version**: if a project uses `commons-lang3:3.14.0` while docs point to `latest`, readers may view an API method that only exists in a newer release.

### 5.2. `detectLinks`

```xml
<configuration>
    <detectLinks>true</detectLinks>
</configuration>
```

Maven Javadoc Plugin can infer docs URLs from metadata/conventions of Maven dependencies. However:
- A dependency POM's `project.url` may point to a homepage rather than a docs root.
- A project may change hosting or paths.
- A URL shared across multiple versions may always serve `latest`.
- Some dependencies do not publish API docs metadata.
- Offline/proxied CI may block inferred URLs.

Therefore, **`detectLinks` does not guarantee links are always accurate**. The main example uses explicit links and `detectLinks=false`.

### 5.3. `detectJavaApiLink`

The plugin can auto-detect Java SE API docs based on source/compile configuration or the Javadoc executable. If you have already added an explicit **Java SE 17** URL to `links`, you can set:

```xml
<detectJavaApiLink>false</detectJavaApiLink>
```

to control the JDK URL and avoid duplicate links. Do not accidentally attach docs of a higher JDK onto a library that promises Java 17 compatibility.

### 5.4. `detectOfflineLinks`

This parameter targets **cross-links between Maven modules**, distinct from links to libraries outside the reactor. With Maven Javadoc Plugin 3.12.0, release notes state that the default for `detectOfflineLinks` changed to `false` for **JAR goals**. If cross-module docs are needed, configure and verify explicitly per goal/version rather than relying on ambiguous defaults.

## 6. Complete Java 17 and JUnit 5 Hands-On Exercise

The exercise creates library `name-format-docs`, using Commons Lang 3.14.0 and including sources, Javadoc comments, and unit tests.

### 6.1. File Structure

```text
name-format-docs/
├── pom.xml
└── src/
    ├── main/java/com/example/docs/
    │   ├── package-info.java
    │   ├── NameFormatter.java
    │   └── Demo.java
    └── test/java/com/example/docs/
        └── NameFormatterTest.java
```

Paths in the diagram are shorthand for folders under `src/main/java` and `src/test/java`. The package of the Java files is `com.example.docs`.

### 6.2. Complete `pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.docs</groupId>
    <artifactId>name-format-docs</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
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
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-site-plugin</artifactId>
                <version>3.22.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-javadoc-plugin</artifactId>
                <version>3.12.0</version>
                <configuration>
                    <release>17</release>
                    <encoding>UTF-8</encoding>
                    <docencoding>UTF-8</docencoding>
                    <charset>UTF-8</charset>
                    <show>public</show>
                    <linksource>true</linksource>
                    <failOnError>true</failOnError>
                    <detectLinks>false</detectLinks>
                    <detectJavaApiLink>false</detectJavaApiLink>
                    <detectOfflineLinks>false</detectOfflineLinks>
                    <links>
                        <link>https://docs.oracle.com/en/java/javase/17/docs/api/</link>
                        <link>https://javadoc.io/doc/org.apache.commons/commons-lang3/3.14.0/</link>
                    </links>
                </configuration>
            </plugin>
        </plugins>
    </build>

    <reporting>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-javadoc-plugin</artifactId>
                <version>3.12.0</version>
                <configuration>
                    <release>17</release>
                    <show>public</show>
                    <linksource>true</linksource>
                    <detectLinks>false</detectLinks>
                    <detectJavaApiLink>false</detectJavaApiLink>
                    <detectOfflineLinks>false</detectOfflineLinks>
                    <links>
                        <link>https://docs.oracle.com/en/java/javase/17/docs/api/</link>
                        <link>https://javadoc.io/doc/org.apache.commons/commons-lang3/3.14.0/</link>
                    </links>
                </configuration>
            </plugin>
        </plugins>
    </reporting>
</project>
```

**This is a complete POM.** Key choices:
1. Java release 17 matches the code and JDK API version.
2. Commons Lang is a compile dependency so source and Javadoc resolve `StringUtils`.
3. JUnit Jupiter has test scope only.
4. Javadoc Plugin in `<build><plugins>` applies to directly invoked goals.
5. Javadoc Plugin in `<reporting><plugins>` applies to the Maven Site report.
6. `show=public` targets documentation at the public API.
7. `linksource=true` generates HTML with links to the **project's** sources; it does not auto-download dependency sources.
8. `detectLinks=false` and `detectJavaApiLink=false` keep explicit links as controlled docs sources.
9. `failOnError=true` makes the Javadoc goal fail when generation encounters errors.
10. **No Javadoc goal is bound to the build lifecycle yet**: `mvn package` does not automatically generate Javadoc HTML/JAR.

If the Javadoc tool cannot fetch external docs metadata at the two links, check the `offlineLinks` section instead of concluding the Java source is wrong.

### 6.3. `src/main/java/com/example/docs/package-info.java`

```java
/**
 * API for formatting user names, referencing
 * {@link org.apache.commons.lang3.StringUtils} from Commons Lang.
 *
 * @since 1.0.0
 */
package com.example.docs;
```

`package-info.java` is where **package-level documentation** is written. It gives HTML docs a package summary page.

### 6.4. `src/main/java/com/example/docs/NameFormatter.java`

```java
package com.example.docs;

import java.util.List;
import java.util.Objects;

import org.apache.commons.lang3.StringUtils;

/**
 * Name formatting methods for Java applications.
 *
 * <p>{@link #label(String)} uses
 * {@link StringUtils#isBlank(CharSequence)} and
 * {@link StringUtils#capitalize(String)} from Commons Lang.
 *
 * <p>{@link #labels(List)} returns a {@link java.util.List}.
 *
 * @see StringUtils
 * @since 1.0.0
 */
public final class NameFormatter {

    private NameFormatter() {
    }

    /**
     * Produces a display name, or uses a fallback value when blank.
     *
     * @param input input string, may be {@code null}
     * @return normalized name or {@code "Anonymous"} if blank
     * @see StringUtils#isBlank(CharSequence)
     */
    public static String label(String input) {
        if (StringUtils.isBlank(input)) {
            return "Anonymous";
        }
        return StringUtils.capitalize(input.strip());
    }

    /**
     * Formats each element in a list.
     *
     * <p>Each element is processed via {@link #label(String)}.
     * The result from {@link java.util.stream.Stream#toList()}
     * is a list that does not allow adding or removing elements.
     *
     * @param inputs input list; {@code null} is not allowed
     * @return unmodifiable list of normalized names
     * @throws NullPointerException if {@code inputs} is {@code null}
     * @see java.util.List
     */
    public static List<String> labels(List<String> inputs) {
        Objects.requireNonNull(inputs, "inputs");
        return inputs.stream().map(NameFormatter::label).toList();
    }
}
```

**This is compilable Java 17.** Important links:
- `{@link #label(String)}` is an internal member link.
- `{@link StringUtils#isBlank(CharSequence)}` is an external member link to Commons Lang.
- `{@link java.util.List}` is a link to the Java SE API.

**Actual behavior:**
- `label("  maven  ")` returns `"Maven"`.
- `label(null)` or `label("   ")` returns `"Anonymous"`.
- `labels(List.of(" java ", "maven"))` produces `[Java, Maven]`.
- `labels(null)` throws `NullPointerException`.
- `Stream.toList()` on Java 17 returns an unmodifiable list.

### 6.5. `src/main/java/com/example/docs/Demo.java`

```java
package com.example.docs;

import java.util.List;

/**
 * Usage example for {@link NameFormatter}.
 *
 * @since 1.0.0
 */
public final class Demo {

    private Demo() {
    }

    /**
     * Prints the results.
     *
     * @param args command-line arguments (unused)
     */
    public static void main(String[] args) {
        System.out.println(NameFormatter.label("  maven  "));
        System.out.println(NameFormatter.label("   "));
        System.out.println(NameFormatter.labels(List.of(" java ", "maven")));
    }
}
```

**Exact stdout of the program** when the runtime has the required dependency:

```text
Maven
Anonymous
[Java, Maven]
```

### 6.6. `src/test/java/com/example/docs/NameFormatterTest.java`

```java
package com.example.docs;

import java.util.List;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class NameFormatterTest {

    @Test
    void capitalizesTrimmedName() {
        assertEquals("Maven", NameFormatter.label("  maven  "));
    }

    @Test
    void usesFallbackForNullAndBlank() {
        assertEquals("Anonymous", NameFormatter.label(null));
        assertEquals("Anonymous", NameFormatter.label("   "));
    }

    @Test
    void returnsUnmodifiableLabels() {
        List<String> result =
                NameFormatter.labels(List.of(" java ", "maven"));

        assertEquals(List.of("Java", "Maven"), result);
        assertThrows(UnsupportedOperationException.class,
                () -> result.add("Other"));
    }
}
```

These are **3 JUnit Jupiter test methods**. Maven Surefire picks up classes with the `Test` suffix. The standard main-source Javadoc goal does not generate API docs for this test class; to document tests separately, use `javadoc:test-javadoc`.

## 7. Build, Generate Javadoc, Generate Site, and Run Java

### Step 1: Check Maven/JDK

From the `name-format-docs` root:

```bash
mvn -version
java -version
```

You need JDK 17+ with the `javadoc` tool, a Maven version compatible with the pinned plugins, and a repository with the plugins/dependencies. A minimal JRE may not include `javadoc`.

### Step 2: Build and Tests

```bash
mvn -B -ntp clean verify
```

The project builds the binary JAR and runs 3 tests. The report is typically at:

```text
target/surefire-reports/TEST-com.example.docs.NameFormatterTest.xml
```

**Do not confuse:** because no Javadoc goal is bound to `verify`, `BUILD SUCCESS` at this step **does not** mean Javadoc external links succeeded.

### Step 3: Generate Standalone HTML Javadoc

```bash
mvn -B -ntp javadoc:javadoc
```

With Javadoc Plugin 3.12.0 invoked directly, a common output location is:

```text
target/reports/apidocs/index.html
target/reports/apidocs/com/example/docs/NameFormatter.html
target/reports/apidocs/com/example/docs/package-summary.html
```

If `reportOutputDirectory` was customized or the goal ran inside Site, the output directory may differ. Inspect the Maven log and actual files.

Open `NameFormatter.html`; look for internal links, external links to `StringUtils`/`List`, `@param`/`@return` sections, and HTML source when `linksource=true`.

### Step 4: Generate Maven Site

```bash
mvn -B -ntp site
```

Because the POM has `<reporting>`, the site is typically at:

```text
target/site/index.html
target/site/project-reports.html
target/site/apidocs/index.html
```

**`mvn site` only generates a local website**; it does not deploy to the Internet.

### Step 5: Run Demo with Full Classpath

On Linux/macOS with the default Maven local repository:

```bash
java -cp "target/classes:$HOME/.m2/repository/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar" com.example.docs.Demo
```

On Windows, the Java classpath normally uses `;` instead of `:`. If the local repository is customized, substitute the actual path.

Stdout:

```text
Maven
Anonymous
[Java, Maven]
```

Do not run `java -jar target/name-format-docs-1.0.0.jar` expecting the demo to run: the POM does not create an executable `Main-Class` manifest and does not embed Commons Lang into the library JAR.

## 8. Distinguishing `<links>` and `<offlineLinks>`

When the Javadoc tool has Internet access, `<links>` can fetch metadata from the docs root. However, in offline CI or behind a restricted firewall, the Javadoc tool may fail to read that metadata.

With `<offlineLinks>`, two items are required:
- **`<url>`**: the public URL written into the final hyperlink.
- **`<location>`**: the folder/location containing `package-list`/`element-list` metadata that the tool reads **during generation**.

Example with Commons Lang 3.14.0 HTML Javadoc unpacked:

```text
name-format-docs/
└── third-party-javadoc/
    └── commons-lang3-3.14.0/
        ├── index.html
        ├── element-list  (or package-list)
        └── org/apache/commons/lang3/...
```

The offline option **replaces** the plugin's online `<links>` section:

```xml
<configuration>
    <detectLinks>false</detectLinks>
    <detectJavaApiLink>false</detectJavaApiLink>
    <offlineLinks>
        <offlineLink>
            <url>https://javadoc.io/doc/org.apache.commons/commons-lang3/3.14.0/</url>
            <location>${project.basedir}/third-party-javadoc/commons-lang3-3.14.0/</location>
        </offlineLink>
    </offlineLinks>
</configuration>
```

This is a **configuration fragment**, not a complete POM and not used to add a second Javadoc Plugin entry.

**Notes:**
- `location` must be where the metadata sits directly underneath that folder; an unpacked `.jar` file is **not equivalent** to an unpacked docs root directory.
- To link Java SE 17 offline, prepare local JDK docs metadata and add an `offlineLink` for Java docs.
- Maven `-o` also requires build plugins and dependencies to already be cached. Offline links do not supply Maven with the Commons Lang binary JAR.
- HTML hyperlinks can still point to the public website, even when generation reads metadata locally.
- Do not specify both an online link and an offline link **for the same docs root** without understanding configuration/precedence.

### Preparing a Dependency Javadoc Archive While Online

A dependency may publish an artifact with classifier `javadoc`. You can try copying the Javadoc JAR using Maven Dependency Plugin:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:copy -Dartifact=org.apache.commons:commons-lang3:3.14.0:jar:javadoc -DoutputDirectory=target/external-doc-archives
```

Then unpack it into the chosen directory and inspect the metadata. This is an **online preparation step**; not every third-party library publishes a Javadoc JAR.

## 9. `linksource` Is Not Dependent Library Sources

Configuration:

```xml
<linksource>true</linksource>
```

instructs the Javadoc tool to generate HTML with line numbers for the **project's own source files being documented**, and then link API pages to the corresponding HTML source.

It **does not automatically**:
- download `commons-lang3-sources.jar`;
- download all of Commons Lang's Javadoc;
- open the dependency's Git repository;
- generate Javadoc for compiled dependencies without separate sources/docs.

When publishing documentation, check your project's disclosure policy before enabling source links on a public site.

## 10. Javadoc JAR for Library Publishing

After building, you can invoke:

```bash
mvn -B -ntp clean package javadoc:jar
```

Javadoc Plugin generates HTML and packages it into a JAR with the default classifier `javadoc`. Outputs to look for:

```text
target/name-format-docs-1.0.0.jar
target/name-format-docs-1.0.0-javadoc.jar
```

Inspect contents:

```bash
jar tf target/name-format-docs-1.0.0-javadoc.jar
```

You should see the HTML pages of `com.example.docs`; **not** all of Commons Lang's HTML.

To automatically attach the Javadoc JAR when a release build reaches the `package` phase, place this **execution fragment into the existing Javadoc Plugin in `<build><plugins>`**:

```xml
<executions>
    <execution>
        <id>attach-javadoc</id>
        <phase>package</phase>
        <goals>
            <goal>jar</goal>
        </goals>
    </execution>
</executions>
```

Calling `javadoc:jar` directly attaches the artifact **only within the current Maven session**. If you want to install/deploy it alongside the main JAR, run it in the same invocation before `install`/`deploy`, or bind the goal to the lifecycle.

- `mvn install`: installs artifacts/POM into the **local repository**.
- `mvn deploy`: publishes Maven artifacts to a **remote repository** if valid `distributionManagement`/credentials exist.
- `mvn site`: generates the local website.
- `site:deploy`: publishes the site via website deployment mechanisms, distinct from artifact deploy.

Do not invoke deploy against a production repository just to practice.

## 11. `<reporting>` and `<build><plugins>` Differ

In the full POM, Maven Javadoc Plugin appears in two places:

- `<build><plugins>`: configures goals invoked directly, or an execution bound to the default lifecycle.
- `<reporting><plugins>`: configures the Javadoc **report** when running Maven Site Plugin.

Declaring the plugin only in `<reporting>` **does not cause** `mvn package` to generate a Javadoc JAR. Declaring the plugin only in `<build>` **should not be assumed** to provide full Site report/menu configuration.

A Maven Site reporting fragment:

```xml
<reporting>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-javadoc-plugin</artifactId>
            <version>3.12.0</version>
            <configuration>
                <show>public</show>
                <links>
                    <link>https://docs.oracle.com/en/java/javase/17/docs/api/</link>
                    <link>https://javadoc.io/doc/org.apache.commons/commons-lang3/3.14.0/</link>
                </links>
            </configuration>
        </plugin>
    </plugins>
</reporting>
```

This is an **illustrative fragment** already present in the full POM; do not copy it to create a second `<reporting>` block. If a parent POM exists, check the **effective configuration** and actual output because build/report plugin configurations have different inheritance/merge semantics.

## 12. Multi-Module Javadoc and Aggregate Reports

Suppose a Maven reactor:

```text
root/pom.xml            (packaging=pom)
├── api/pom.xml
├── impl/pom.xml
└── cli/pom.xml
```

There are three distinct tasks:
1. Generating Javadoc per module.
2. Generating an **aggregate** Javadoc bundle across modules in the reactor.
3. Creating external hyperlinks to dependencies outside the reactor (Commons Lang, JDK).

When you want an aggregate report:

```bash
mvn -B -ntp javadoc:aggregate
```

Run from a valid aggregator root, then inspect output. `javadoc:aggregate` **does not automatically download all Javadoc outside the reactor**. Including dependency sources requires separate mechanisms and artifacts.

In the root `<reporting>` of a multi-module project, you can use `reportSets`:

```xml
<reportSets>
    <reportSet>
        <id>aggregate</id>
        <inherited>false</inherited>
        <reports>
            <report>aggregate</report>
        </reports>
    </reportSet>
    <reportSet>
        <id>default</id>
        <reports>
            <report>javadoc</report>
        </reports>
    </reportSet>
</reportSets>
```

This is a **fragment for a multi-module root**, not an addition needed in the single-module demo POM. Since Javadoc Plugin 3.1.0, aggregate behavior applies at multiple levels, so control inheritance/`reportSets` to avoid generating unwanted duplicate aggregate reports.

`detectOfflineLinks` helps certain goals create links **between modules** when metadata/module URLs match; it does not replace `<links>` to third-party documentation.

## 13. Versions, `doclint`, and Reproducibility

When a library targets Java 17 but links to Java 25 docs, users may read APIs not yet present in Java 17. When the POM uses Commons Lang 3.14.0 but links to `latest` docs, users may read methods that do not exist in their binary version.

**When updating a dependency/version:**
1. Update the version in the POM.
2. Verify source imports and member signatures.
3. Update the docs URL to the matching version.
4. Run compile/tests.
5. Run Javadoc generation.
6. Open HTML, click a few representative external links, and verify destination URLs.

Javadoc may report:
- Unresolved type/member reference;
- Invalid HTML markup;
- Missing tag descriptions per the active `doclint` level;
- Incorrect encoding;
- Unreadable external metadata;
- JDK/toolchain too old for the source release.

**Compiler success does not equal Javadoc success.** Fix Javadoc sources/metadata before thinking about disabling `doclint` entirely or setting `failOnError=false`.

### UTF-8 and Vietnamese Text

Set:

```xml
<properties>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>
</properties>
```

This is a properties fragment, not a full POM. The plugin has `encoding`, `docencoding`, and `charset` if you want to specify them directly. Java source files must actually be saved as UTF-8.

## 14. Common Errors Table

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `StringUtils` link is plain text | Missing docs root metadata | Check `<links>` and list files |
| `reference not found` | Wrong type/member signature | Cross-check Java classpath and declaration |
| `isBlank(String)` link fails | Actual signature is `isBlank(CharSequence)` | Fix Javadoc reference |
| `package-list` HTTP 404 | URL points to class/landing page instead of docs root | Choose a valid docs root |
| Link points to another Commons version | Non-fixed `latest` URL | Pin docs to dependency version |
| Offline CI lacks external links | Metadata cannot be downloaded | Prepare `<offlineLinks>` |
| `<location>` points to `.jar` file | Javadoc JAR not unpacked | Unpack and check file list |
| JDK API link mismatches release | Wrong `detectJavaApiLink`/manual URL | Select Java 17 docs |
| Javadoc HTML corrupts Vietnamese text | Mismatched source/output charset | Pin UTF-8 |
| `mvn test` passes, Javadoc fails | Test phase does not run Javadoc | Run `javadoc:javadoc` |
| `mvn site` lacks API docs | Missing reporting or wrong config | Check `<reporting>`/Site output |
| `mvn package` has no javadoc JAR | `javadoc:jar` not invoked/bound | Add execution or invoke goal |
| Javadoc JAR lacks Commons HTML | External docs are only referenced | Expected behavior |
| `linksource` does not download dependency source | Only creates project's own HTML source | Distinguish from Maven Source Plugin |
| Maven uses an older JDK | Javadoc tool does not support release 17 | Check `mvn -version`/toolchain |
| Javadoc source compiles, docs fail | Unresolved tag or HTML `doclint` | Fix Javadoc comments |
| Local hosting works, deployed links break | Different site base URL/layout | Test HTML after publishing |

### Debugging Workflow

1. Check Maven and JDK with `mvn -version`.
2. Run `mvn clean verify` to ensure sources/dependencies are valid.
3. Check Javadoc Plugin version/configuration.
4. Run `mvn javadoc:javadoc`; read the **first error**.
5. Verify FQCNs, method signatures, and Java imports.
6. Check docs roots and `package-list`/`element-list` metadata.
7. If offline, check the directory in `<offlineLinks><location>`.
8. Open HTML and click external links; verify target versions.
9. For Site, inspect `target/site/apidocs`.
10. For Javadoc JAR, use `jar tf` to inspect contents.

## 15. CI and Documentation Quality Gate

A CI job can perform two steps:

```bash
mvn -B -ntp clean verify
mvn -B -ntp javadoc:javadoc
```

The first command verifies code/tests; the second verifies Javadoc sources and external links. In the demo POM, **`mvn verify` alone does not generate Javadoc**, because the goal is not bound to that phase.

An illustrative GitHub Actions workflow:

```yaml
name: API documentation
on:
  pull_request:
  push:

jobs:
  docs:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: maven
      - name: Verify Java
        run: mvn -B -ntp clean verify
      - name: Generate Javadoc
        run: mvn -B -ntp javadoc:javadoc
```

This is an **illustrative** workflow; it does not set up branch protection or deploy the site. For offline CI, prepare the Maven artifact cache and external metadata beforehand. Do not treat an external website connectivity error as a code defect and disable Javadoc checks indefinitely.

## 16. Self-Check Exercises

1. Why are Maven dependencies and external Javadoc URLs two separate configurations?
2. Does `{@code StringUtils}` create a link like `{@link StringUtils}`?
3. Where do `@see` and `{@link}` appear in the HTML?
4. Why might `isBlank(String)` fail to resolve while `isBlank(CharSequence)` resolves?
5. Does `<links>` point to a docs root or a single class page?
6. What purpose do `package-list` and `element-list` serve?
7. Does `detectLinks=true` guarantee every dependency has docs of the right version?
8. When is `detectJavaApiLink=false` useful?
9. Why does `linksource` not download dependency sources?
10. Where do `mvn javadoc:javadoc` and `mvn site` typically output HTML?
11. What is the purpose of a Javadoc JAR with classifier `javadoc`?
12. Why does invoking `javadoc:jar` not implicitly mean it was deployed?
13. How do `<offlineLinks><url>` and `<location>` differ?
14. Why must a Javadoc archive be unpacked to use a local metadata folder?
15. How does `javadoc:aggregate` differ from external Javadoc links?
16. What are the three output lines of `Demo`?
17. When upgrading Commons Lang from 3.14.0, besides the POM dependency, what else needs updating?
18. Why should you click real links before publishing?

## 17. Release Checklist

- [ ] Public API has clear Javadoc descriptions that do not contradict the implementation.
- [ ] `@param`, `@return`, and `@throws` are complete where required by the API.
- [ ] Symbol/member signatures in `{@link}`/`@see` exist.
- [ ] Java dependencies are complete for the Javadoc tool to resolve.
- [ ] Maven Javadoc Plugin and Maven Site Plugin have pinned versions.
- [ ] Java release and Java SE docs URL are compatible.
- [ ] External docs URLs have valid metadata list files.
- [ ] Docs dependency version matches the binary dependency version.
- [ ] `detectLinks`/`detectJavaApiLink` are chosen intentionally.
- [ ] Offline metadata is prepared if CI lacks network access.
- [ ] `linksource` aligns with public source disclosure policy.
- [ ] Source/HTML charsets are consistently UTF-8.
- [ ] `javadoc:javadoc` produces real HTML and links have been tested.
- [ ] Maven Site includes the Javadoc report if website docs are needed.
- [ ] `javadoc:jar` is invoked/bound when publishing the classifier is needed.
- [ ] Binary JAR, sources JAR, Javadoc JAR, and Site HTML are not confused.
- [ ] Multi-module builds use aggregate goals only when genuinely needed.
- [ ] CI does not hide all docs errors via `failOnError=false`.
- [ ] Versioned docs are retained long-term for consumers.
- [ ] No secrets are placed in public Javadoc or the POM.

**Conclusion:** Maven Javadoc Plugin generates API documentation for Java libraries. To link to **documentation of dependent libraries**, sources must resolve the right classes/members and the Javadoc tool must have a docs root URL + `package-list`/`element-list` metadata. Use `<links>` when online, `<offlineLinks>` when local metadata is needed; `javadoc:javadoc` generates standalone HTML, `mvn site` integrates Javadoc into the website, and `javadoc:jar` produces an artifact with classifier `javadoc` for consumers. Pinning versions and testing real HTML/links before release ensures useful and maintainable docs.

## References

- [Apache Maven Javadoc Plugin — Introduction](https://maven.apache.org/plugins/maven-javadoc-plugin/)
- [Apache Maven Javadoc Plugin — Usage](https://maven.apache.org/plugins/maven-javadoc-plugin/usage.html)
- [Apache Maven Javadoc Plugin — Links/OfflineLinks](https://maven.apache.org/plugins/maven-javadoc-plugin/examples/links-configuration.html)
- [Apache Maven Javadoc Plugin — javadoc:javadoc](https://maven.apache.org/plugins/maven-javadoc-plugin/javadoc-mojo.html)
- [Apache Maven Javadoc Plugin — javadoc:jar](https://maven.apache.org/plugins/maven-javadoc-plugin/jar-mojo.html)
- [Apache Maven Javadoc Plugin — Aggregation](https://maven.apache.org/plugins/maven-javadoc-plugin/examples/aggregate.html)
- [Apache Maven Javadoc Plugin — FAQ](https://maven.apache.org/plugins/maven-javadoc-plugin/faq.html)
- [Apache Maven Site Plugin](https://maven.apache.org/plugins/maven-site-plugin/)
- [Apache Maven — POM/Reporting](https://maven.apache.org/pom.html)
- [Java SE 17 API Reference](https://docs.oracle.com/en/java/javase/17/docs/api/)
- [Java Javadoc Tool Reference](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javadoc.html)
- [Apache Commons Lang 3.14.0 API](https://javadoc.io/doc/org.apache.commons/commons-lang3/3.14.0/)