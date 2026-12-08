# Reviewing Licenses and Distribution Scope of Libraries Bundled with an Application

## 1. Problem to solve

A Maven dependency may let `mvn clean verify` report `BUILD SUCCESS`, yet Maven does not grant an organization the legal right to use or distribute that software. Maven Resolver determines coordinates, versions, and dependency paths; it **does not decide** whether a product must ship with `LICENSE`, `NOTICE`, attributions, a source offer, or satisfies commercial terms.

This lesson focuses on **two questions that must be answered together**:

1. **Under what license does each third-party component fall, backed by what evidence?** Inspect the exact artifact/version, `LICENSE`/`COPYING`, `NOTICE`, license headers, upstream information, POM metadata, and any exceptions.
2. **Is the component actually delivered with the application, and in what form?** Used only in build/test, copied beside a thin JAR, embedded into a fat JAR, placed in a WAR, Docker image, SDK, installer, or run strictly internally on a server.

Answering the second question helps determine which terms require evaluation in a specific case. However, **never** conclude "not inside the main JAR means no obligations", because the component may sit in the image, a `lib` directory, or another package.

After this lesson, you will be able to:

- Read Maven scopes and transitive dependency graphs in proper context.
- Build an inventory tracking coordinates, version, digest, license evidence, and packaging location.
- Use Maven Dependency Plugin, MojoHaus License Maven Plugin, and CycloneDX SBOMs.
- Distinguish POM license metadata from verified upstream terms.
- Understand MIT/BSD/Apache-2.0, MPL/LGPL/GPL/AGPL license families, and dual/commercial cases.
- Create a Java 17 lab packaging a thin JAR + Commons Lang, proving JUnit stays strictly in the test dependency graph.
- Create a `LICENSE`/`NOTICE` checklist and pre-release verification gate.

**This lesson provides technical and governance guidance, not legal advice for any specific product or jurisdiction.** When encountering copyleft licenses, exceptions, custom licenses, or commercial terms, escalate the dossier to authorized legal/OSS reviewers and apply the exact license text, integration model, and actual distribution channel.

## 2. Why separate security from license compliance?

Dependency governance spans multiple axes:

| Axis | Example | Tooling / checks |
| --- | --- | --- |
| Security | Vulnerability in a JAR version | CVE scan, dependency upgrade |
| License | Missing attribution/`NOTICE` or source obligation | License text and policy review |
| Supply chain | Forged or unknown-origin artifact | Repository policy, digest, provenance |
| Runtime | Exclusion causes missing class at runtime | Integration tests and artifact inspection |

An Apache-2.0 library can still have a CVE, and a library with zero CVEs can still carry a license unsuitable for a given distribution model. `dependency:tree` shows the resolved graph, **not a legal review outcome**.

## 3. Three sets: declared, resolved, and delivered

A Maven project typically involves three distinct lists:

- **Declared:** dependencies listed in the POM, excluding expanded transitive paths.
- **Resolved:** artifacts selected by Maven via dependency mediation, scopes, exclusions, `optional`, active profiles, and management.
- **Delivered:** actual bytes/classes residing inside the released package.

For example:

~~~text
pom.xml
├── commons-lang3:3.14.0    compile
├── logging-api:x.y.z       compile
├── logging-provider:x.y.z  runtime
├── servlet-api:x.y.z       provided
└── junit-jupiter:5.11.4    test

dist/
├── application.jar
├── lib/
│   ├── commons-lang3-3.14.0.jar
│   ├── logging-api-x.y.z.jar
│   └── logging-provider-x.y.z.jar
└── legal/
    ├── THIRD-PARTY-NOTICES.md
    └── licenses/
~~~

This is a conceptual diagram; `x.y.z` is a placeholder version, not a runnable configuration. JUnit is used for testing and normally stays out of the runtime bundle; servlet APIs may be provided by the server.

If the application uses the Shade Plugin, Commons Lang may enter `application-all.jar` as merged classes rather than a separate file in `lib`. **Never rely on a simple list of JAR filenames to overlook embedded components.**

## 4. Coordinates and evidence to record

A Maven artifact can be identified by:

~~~text
groupId : artifactId : version : type : classifier
~~~

For example:

~~~text
org.apache.commons:commons-lang3:3.14.0:jar
~~~

An inventory record should capture:

| Field | Example |
| --- | --- |
| Coordinates | `org.apache.commons:commons-lang3:3.14.0` |
| Artifact SHA-256 | Digest computed from the exact binary |
| Dependency path | Direct compile; or via another library |
| Delivery location | `dist/lib/commons-lang3-3.14.0.jar` |
| License evidence | POM + upstream `LICENSE`/`NOTICE` |
| SPDX license | `Apache-2.0` |
| Modified | Yes/no, and what changes |
| Distribution | On-prem thin JAR |
| Required notices | License copy and `NOTICE` if required by terms |
| Status | Approved / Review required / Blocked |
| Owner | OSS/legal reviewer, review date |

Record the exact version to distinguish different releases of the same artifact. Tie decisions to **the exact binary/digest and distribution model**, not merely the `groupId`.

## 5. POM license metadata can be wrong or missing

A POM may include:

~~~xml
<licenses>
    <license>
        <name>Apache License, Version 2.0</name>
        <url>https://www.apache.org/licenses/LICENSE-2.0</url>
        <distribution>repo</distribution>
    </license>
</licenses>
~~~

This is an illustrative fragment. It provides useful metadata **but is not a legal certificate**. Sometimes POMs omit `<licenses>`, link to dead URLs, use non-standard license names, or ship source/binary files carrying different licenses.

Sources to cross-check:

1. `LICENSE`/`COPYING`/`NOTICE` inside the exact source or binary release.
2. Copyright/permission headers inside source files.
3. Official upstream website or release tag.
4. Maven POM metadata.
5. SPDX/SBOM/third-party license databases as supporting evidence.

**Missing license metadata is not proof of public domain.** If sources conflict, mark `REVIEW_REQUIRED` and escalate instead of picking whichever license name looks easiest to approve.

## 6. Distinguishing `LICENSE` and `NOTICE`

- **`LICENSE`** states the terms governing use, copying, modification, and distribution.
- **`NOTICE`** may contain attributions, copyrights, rights notices, and contents that must be preserved upon distribution per the license or project release.

Under Apache License 2.0, distribution generally requires providing a copy of the license, retaining applicable notices, marking modified files, and forwarding attribution notices from `NOTICE` where terms apply.

Not every Apache-2.0 JAR has the same `NOTICE` contents. Extract the actual file from the exact upstream version; **never invent a generic `NOTICE` file** and claim compliance is complete.

MIT/BSD licenses also typically require retaining copyright, permission, and disclaimer text. A hyperlink does not automatically satisfy providing the text when a license requires recipients to receive a copy.

## 7. Maven scope is not a distribution license

| Scope | Typical technical effect | Packaging relevance |
| --- | --- | --- |
| `compile` | Compile and runtime | Can be copied alongside a thin JAR or embedded in a fat JAR |
| `runtime` | Runtime/test | Provider/driver libraries may appear in the bundle |
| `provided` | Compile/test; runtime supplied by environment | Excluded from default WAR lib, yet still requires review if shipping the container |
| `test` | Needed only for tests | Absent from ordinary main JARs; may ship if distributing a test harness |
| `system` | Binary from local path | Easily missed in Maven inventories; discouraged |
| `import` | BOM POM inside `dependencyManagement` | Manages versions; not a runtime JAR |

**Scope describes the Maven classpath—it grants no usage rights and waives no license obligations.** A `provided` dependency may ship inside a Docker image via the server base layer; a `test` dependency may be distributed if source/tests/tooling are delivered to an external party.

`optional=true` changes transitivity for downstream consumers, without erasing the component's license for the project directly using it.

## 8. Transitive dependencies and exclusions

Example:

~~~text
my-app
└── api-client:1.0
    └── http-core:2.0
        └── utility-lib:3.0
~~~

Even though the direct POM declares only `api-client`, the remaining dependencies can still land in the runtime bundle depending on packaging.

If an exclusion drops `utility-lib` from one dependency path, the library can still enter through another path. After modifying dependencies, run `dependency:tree`, inspect copied JARs, inspect fat JARs/WARs/images, and run integration tests.

Never use exclusions merely to **scrub a license report on paper** when the application needs the library at runtime.

## 9. Distribution models to distinguish

| Product / activity | Technical questions |
| --- | --- |
| Internal build/test only | Are artifacts or tests transferred externally? |
| Delivering JAR + `lib/*.jar` to customers | Which JARs, `LICENSE`, and `NOTICE` files are in the bundle? |
| Delivering a fat/shaded JAR | Which classes/resources from which libraries were merged? |
| Delivering a WAR | Which libraries sit in `WEB-INF/lib`, and what container is provided? |
| Publishing SDK/JAR to a Maven repository | Which dependencies/POMs will recipients resolve? |
| Delivering a Docker image | Base image, JRE, OS packages, native libs, Maven components? |
| Operating SaaS | Which components were modified, and do network-interaction terms apply? |
| Delivering source/tests | Are third-party code, test tools, scripts, or assets included? |

Operating software strictly internally differs from **transferring binaries/images to customers**. Yet you cannot assume all obligations vanish under SaaS; AGPL is one example requiring dedicated evaluation.

## 10. MIT, BSD, and Apache-2.0

| SPDX ID | Key items to verify |
| --- | --- |
| `MIT` | Copyright and permission notice when distributing copies or substantial portions |
| `BSD-2-Clause` | Clauses retaining copyright and disclaimer |
| `BSD-3-Clause` | Adds a non-endorsement condition |
| `Apache-2.0` | Providing the license, proper notices, marking modified source files, and other terms |
| `ISC` | Copyright/permission/disclaimer per exact license text |

**"Permissive" does not mean dropping `LICENSE`/`NOTICE` or gaining rights to upstream trademarks.** Read the exact text and preserve every required notice.

### Specifically Apache-2.0

When distributing a component under Apache License 2.0:

- Provide a copy of the license per its terms.
- Retain relevant copyright, patent, trademark, and attribution notices.
- If files were modified, add prominent notices stating the files were changed.
- If upstream provides a `NOTICE` file, include applicable attribution notices in a readable form.
- Do not imply upstream endorses your product without permission.

Apache-2.0 generally permits use within proprietary applications when its conditions are met; it does not by itself require releasing proprietary source code merely because the library is used. Still, verify the terms of every other component in the deliverable.

Official text: https://www.apache.org/licenses/LICENSE-2.0.

## 11. MPL, LGPL, GPL, AGPL, and commercial licenses

These license families carry distinct requirements:

- **MPL-2.0:** typically file-level copyleft; examine covered source files, modifications, and distribution.
- **LGPL-2.1/LGPL-3.0:** examine linking, replacement/relinking, license notices, library modifications, and source obligations per exact terms.
- **GPL:** examine combined/derivative work, conveying, exceptions, and corresponding source.
- **AGPL:** includes network-interaction provisions for modified AGPL-covered programs; do not assume SaaS automatically bypasses all obligations.
- **Commercial/dual-license:** may grant rights under a separate contract, requiring verification of terms, duration, customer scope, and distribution channels.

There is no accurate blanket rule like "every LGPL library is banned in proprietary products" or "dynamic linking is always automatically safe". When encountering a license needing analysis, document binary packaging, modifications, linking mode, and distribution model, then escalate to authorized reviewers.

## 12. SPDX license IDs and expressions

Common SPDX IDs:

~~~text
Apache-2.0
MIT
BSD-3-Clause
EPL-2.0
MPL-2.0
LGPL-2.1-only
GPL-3.0-or-later
AGPL-3.0-only
~~~

SPDX expressions:

~~~text
MIT OR Apache-2.0
MIT AND Apache-2.0
GPL-2.0-only WITH Classpath-exception-2.0
LicenseRef-Vendor-Custom
NOASSERTION
NONE
~~~

- `OR` represents a choice when upstream explicitly grants that choice.
- `AND` indicates all listed terms apply concurrently.
- `WITH` attaches a license exception.
- `LicenseRef-*` denotes a license lacking a standard SPDX ID, requiring the full text and evidence.
- `NOASSERTION` means insufficient information to assert a license; **it does not mean free or public domain**.
- `NONE` has a specific meaning in the SPDX schema; never jump straight to assuming permission to use.

A POM listing two `<license>` elements **does not automatically prove** an `OR` or `AND` relationship. Verify from upstream.

## 13. Maven Dependency Plugin: seeing the real graph

In a Maven project:

~~~bash
mvn -version
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

Show omitted nodes where supported by the goal:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree -Dverbose
~~~

Runtime scope only:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree -Dscope=runtime
~~~

Write report:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree -DoutputFile=target/dependency-tree.txt
~~~

The tree shows modules, coordinates, and dependency paths. It **is not a list of actual classes merged into a JAR by the Shade Plugin**, nor does it contain OS packages inside a container image. For multi-module builds, inspect trees for modules whose artifacts are released.

## 14. Copying runtime dependencies via Maven scope filtering

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:copy-dependencies -DincludeScope=runtime -DoutputDirectory=target/audit-runtime
~~~

Official documentation notes `includeScope=runtime` selects **both runtime and compile dependencies** per Maven classpath scope filtering. It does not select only dependencies declaring a literal `<scope>runtime</scope>`.

`copy-dependencies` is a solid technical check to observe dependency JARs, yet it **cannot replace** inspecting the final `dist/lib`, shaded JAR, WAR, or Docker image.

## 15. MojoHaus License Maven Plugin

To collect a list of third-party licenses:

~~~bash
mvn -B -ntp org.codehaus.mojo:license-maven-plugin:2.7.1:add-third-party
~~~

The report is usually written to:

~~~text
target/generated-sources/license/THIRD-PARTY.txt
~~~

To download license texts referenced by metadata:

~~~bash
mvn -B -ntp org.codehaus.mojo:license-maven-plugin:2.7.1:download-licenses
~~~

The plugin may inspect transitive/test dependencies depending on configuration. The report can miss licenses or rely on dead URLs; it does not automatically verify every license text embedded inside actual JARs.

**A goal succeeding is not a legal approval decision.** A `missingFile`/metadata override should only be used after verifying provenance and saving evidence. Never alter a binary's effective license merely by relabeling the report.

## 16. Multi-module license reporting

MojoHaus supports an aggregate goal:

~~~bash
mvn -B -ntp org.codehaus.mojo:license-maven-plugin:2.7.1:aggregate-add-third-party
~~~

It aggregates across modules/leaf projects according to plugin rules; verify Maven reactor selection and actual output for your plugin version.

Notes:

- `-N` on the root aggregator can skip children.
- A `packaging=pom` root POM does not hold all runtime libraries of child modules.
- A test-harness module and an application-release module have different footprints.
- The same artifact can appear across multiple modules, so determine which deliverable actually ships it.
- If the final product is a container, the Maven aggregate report still omits base image layers.

Use both per-module inventories and product-level inventories.

## 17. CycloneDX SBOM as a supplement to review

~~~bash
mvn -B -ntp org.cyclonedx:cyclonedx-maven-plugin:2.9.3:makeBom
~~~

For multi-module builds:

~~~bash
mvn -B -ntp org.cyclonedx:cyclonedx-maven-plugin:2.9.3:makeAggregateBom
~~~

The plugin can produce files such as `bom.xml` and `bom.json` in the build directory; names/formats depend on version and configuration.

SBOMs are useful for recording components/versions, dependency relationships, hashes, and license metadata (where available). However, a Maven SBOM **does not automatically cover** JavaScript bundles, fonts, native libs, or OS/JRE packages. An SBOM showing `NOASSERTION` is also not a license approval.

## 18. Java 17 lab: inspecting the actual runtime JARs

Create a project with two dependencies having distinct scopes:

- `org.apache.commons:commons-lang3:3.14.0` — `compile`; used at runtime, Apache-2.0.
- `org.junit.jupiter:junit-jupiter:5.11.4` — `test`; serves unit tests only.

Maven Dependency Plugin will copy runtime libraries into `target/dist/lib`. Maven JAR Plugin will create a **thin executable JAR** whose manifest points to `lib`.

~~~text
license-review-lab/
├── pom.xml
├── src/
│   ├── main/java/dev/learning/license/App.java
│   └── test/java/dev/learning/license/AppTest.java
└── target/
    ├── license-review-lab-1.0.0.jar
    └── dist/
        └── lib/
            └── commons-lang3-3.14.0.jar
~~~

This is the expected structure after building. Legal files are not auto-generated by the lab; add and review them before treating the bundle as distribution-ready.

## 19. Complete Java 17 POM

File `pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.learning.license</groupId>
    <artifactId>license-review-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.build.outputTimestamp>2024-01-01T00:00:00Z</project.build.outputTimestamp>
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
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <addClasspath>true</addClasspath>
                            <classpathPrefix>lib/</classpathPrefix>
                            <mainClass>dev.learning.license.App</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-dependency-plugin</artifactId>
                <version>3.8.1</version>
                <executions>
                    <execution>
                        <id>stage-runtime-dependencies</id>
                        <phase>prepare-package</phase>
                        <goals>
                            <goal>copy-dependencies</goal>
                        </goals>
                        <configuration>
                            <includeScope>runtime</includeScope>
                            <excludeTransitive>false</excludeTransitive>
                            <outputDirectory>${project.build.directory}/dist/lib</outputDirectory>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Explanation:**

1. Compiler targets Java 17 API/classfile format.
2. `commons-lang3` omits `<scope>`, defaulting to `compile`.
3. JUnit Jupiter uses `test` scope.
4. `copy-dependencies` at `prepare-package` selects runtime+compile dependencies and copies them to `target/dist/lib`.
5. `excludeTransitive=false` retains transitive runtime dependencies if resolved.
6. JAR Plugin sets `Main-Class` and relative `Class-Path` with prefix `lib/` in the manifest.
7. The build outputs a thin JAR without embedding Commons Lang classes inside the main artifact.
8. `outputTimestamp` supports reproducible archives, not license verification.
9. Maven plugin versions are pinned for the lab.

## 20. `App.java`

File `src/main/java/dev/learning/license/App.java`:

~~~java
package dev.learning.license;

import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    public static String message() {
        return "Hello, " + StringUtils.capitalize("maven")
                + " | runtime libs reviewed";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

The code calls `StringUtils.capitalize` from Commons Lang 3; runtime requires the library JAR on the classpath.

Exact line printed by Java `main`:

~~~text
Hello, Maven | runtime libs reviewed
~~~

## 21. `AppTest.java`

File `src/test/java/dev/learning/license/AppTest.java`:

~~~java
package dev.learning.license;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void formatsMessage() {
        assertEquals(
                "Hello, Maven | runtime libs reviewed",
                App.message());
    }
}
~~~

Surefire detects `AppTest` and runs JUnit Jupiter. `AppTest.class` resides in test output, not the main JAR. Test-scoped JUnit is not copied into the baseline lab's `dist/lib`.

## 22. Build and run commands

From the project directory:

~~~bash
mvn -version
java -version
mvn -B -ntp clean verify
~~~

When JDK 17+, Maven, and dependency repositories work properly:

- Source compiles cleanly.
- Unit tests PASS.
- `target/dist/lib/commons-lang3-3.14.0.jar` is copied.
- `target/license-review-lab-1.0.0.jar` is packaged.

**Linux/macOS**:

~~~bash
mkdir -p target/dist
cp target/license-review-lab-1.0.0.jar target/dist/
java -jar target/dist/license-review-lab-1.0.0.jar
~~~

**Windows PowerShell**:

~~~powershell
New-Item -ItemType Directory -Force -Path "target\dist"
Copy-Item "target\license-review-lab-1.0.0.jar" "target\dist\"
java -jar "target\dist\license-review-lab-1.0.0.jar"
~~~

Stdout:

~~~text
Hello, Maven | runtime libs reviewed
~~~

The main JAR must sit next to the `lib/` directory, because the manifest `Class-Path` resolves relative to the JAR's location. Copying only the main JAR to another machine will fail with missing Commons Lang when calling `App.message()`.

## 23. Verifying the exact distributed files

After copying the main JAR:

~~~text
target/dist/
├── license-review-lab-1.0.0.jar
└── lib/
    └── commons-lang3-3.14.0.jar
~~~

Inspect on Unix-like systems:

~~~bash
find target/dist -type f
jar tf target/dist/license-review-lab-1.0.0.jar
jar tf target/dist/lib/commons-lang3-3.14.0.jar
~~~

Windows PowerShell:

~~~powershell
Get-ChildItem -Recurse -File "target\dist"
jar tf "target\dist\license-review-lab-1.0.0.jar"
jar tf "target\dist\lib\commons-lang3-3.14.0.jar"
~~~

Confirm:

- Main JAR contains `dev/learning/license/App.class`.
- Commons Lang JAR contains `org/apache/commons/lang3/StringUtils.class`.
- No JUnit JAR exists in `dist/lib` under the baseline POM.
- Main JAR did not shade Commons Lang classes into its binary.
- Manifest lists the correct entry point and relative classpath.

**JARs present in `~/.m2/repository` yet absent from the deliverable are not necessarily distributed to customers.** Distinguish resolved artifacts from copied/delivered artifacts.

## 24. Reconciling legal reports with the lab bundle

Run:

~~~bash
mvn -B -ntp org.codehaus.mojo:license-maven-plugin:2.7.1:add-third-party
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

The third-party report typically lands at:

~~~text
target/generated-sources/license/THIRD-PARTY.txt
~~~

Classification table:

| Component | Scope | Present in `dist/lib`? | Review |
| --- | --- | --- | --- |
| `commons-lang3:3.14.0` | compile | Yes | Apache-2.0; obtain `LICENSE`/`NOTICE` for the exact upstream version |
| `junit-jupiter:5.11.4` | test | No | Classify as build/test-only; re-evaluate if shipping tests |
| `license-review-lab:1.0.0` | own | Main JAR | Confirm license of your own code |

The entry count in `THIRD-PARTY` reports may exceed the file count in `dist/lib`, since the plugin can include test/transitive graphs. **Never treat that report as the actual packaged file list without inspecting the files.**

## 25. Locating `LICENSE`/`NOTICE` inside a JAR

Linux/macOS:

~~~bash
jar tf target/dist/lib/commons-lang3-3.14.0.jar | grep -Ei '(^|/)(LICENSE|NOTICE)([._-]|$)'
~~~

Windows PowerShell:

~~~powershell
jar tf "target\dist\lib\commons-lang3-3.14.0.jar" | Select-String -Pattern '(^|/)(LICENSE|NOTICE)([._-]|$)'
~~~

Entry names may live under `META-INF/` or elsewhere depending on upstream. Only after confirming the two entries below **actually exist**, use this extraction example:

~~~bash
jar --extract --file path/to/commons-lang3-3.14.0.jar META-INF/LICENSE.txt META-INF/NOTICE.txt
~~~

This command uses an **illustrative path** and should be run in a separate working directory so it does not overwrite existing files. If a release uses different entry names, adjust to match the actual listing or fetch from the official source distribution.

A bundle with added legal docs might be structured as:

~~~text
dist/
├── license-review-lab-1.0.0.jar
├── lib/commons-lang3-3.14.0.jar
└── legal/
    ├── THIRD-PARTY-NOTICES.md
    └── commons-lang3-3.14.0/
        ├── LICENSE.txt
        └── NOTICE.txt
~~~

`LICENSE`/`NOTICE` files must contain the **verbatim text for the exact release** and be verified by a reviewer. Creating empty files or listing only URLs is not enough to claim obligations are fulfilled.

## 26. Sample `THIRD-PARTY-NOTICES.md`

~~~markdown
# Third-party components: license-review-lab 1.0.0

## Runtime components

| Name | Version | License | Delivered path |
| --- | --- | --- | --- |
| Apache Commons Lang | 3.14.0 | Apache-2.0 | lib/commons-lang3-3.14.0.jar |

Upstream: https://commons.apache.org/proper/commons-lang/
License copy: legal/commons-lang3-3.14.0/LICENSE.txt
Attributions: legal/commons-lang3-3.14.0/NOTICE.txt

## Test-only dependencies

JUnit Jupiter 5.11.4 is used in tests but not included
in the thin-JAR runtime package illustrated here.

## Evidence

- Maven dependency tree and SBOM for release 1.0.0
- Actual runtime file inventory of dist/
- Human review recorded in release approval system
~~~

This is a **sample record**, not an already-approved document. Every referenced path must actually exist in the deliverable, and all terms and notices must be verified.

## 27. `test` scope and `provided` scope do not waive license review

In the lab:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
~~~

JUnit serves build/test and is absent from `dist/lib`. However, if an organization distributes a test harness or SDK source alongside test dependencies, the inventory must expand accordingly.

Similarly, in a WAR project:

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

Servlet API is normally supplied by the container and excluded from WAR `WEB-INF/lib` by default. Yet if the product delivers **the entire container image or application server**, those runtime components still belong in the overall review scope.

## 28. Fat/shaded JARs require inspecting class contents

A fat JAR can contain:

~~~text
my-app-all.jar
├── dev/example/app/App.class
├── org/apache/commons/lang3/StringUtils.class
└── META-INF/...
~~~

The absence of `lib/commons-lang3.jar` does not mean Commons Lang is not distributed. When Shade Plugin merges classes and resources, some `LICENSE`/`NOTICE` files may be dropped or overwritten.

You must:

- Know the exact input artifacts.
- Inspect packaged classes/resources and relocations.
- Preserve license and notice files for all bundled components.
- Produce an accurate SBOM, attribution bundle, and release manifest.
- Verify scanners still detect components even when original JAR filenames are gone.

Never alter Maven scopes to "hide" code that was bundled into the binary.

## 29. Docker images and non-Maven components

A Docker/OCI image can contain:

~~~text
Base OS packages
JDK/JRE distribution
Application JAR
Runtime Maven dependency JARs
Native tools/libraries
Frontend assets/fonts
~~~

A Maven SBOM does not list base image components. Combine Maven inventory with image filesystem/layer scanning.

~~~text
Maven tree + Maven SBOM
            |
            v
Build JAR/WAR, then OCI image
            |
            v
Inspect image layers and create image SBOM
            |
            v
Reconcile components/licenses/notices
            |
            v
OSS/legal review gate
            |
            v
Publish reviewed artifact
~~~

Running an image internally versus transferring an image to partners can carry different obligations; explicitly document the distribution channel and recipient.

## 30. SaaS and AGPL: real-world scenario analysis

Sometimes software runs strictly on company servers without delivering binaries. That can affect how certain licenses apply. However, AGPLv3 contains provisions regarding network interaction with modified covered programs.

Therefore:

- Never assume "because it is SaaS, copyleft does not matter".
- Never assume "one AGPL dependency automatically forces all service source code to be published".
- Inspect the exact program, license version, modifications, combining/linking, and user interaction.
- Record evidence and escalate to legal reviewers before deciding.

Maven coordinates cannot replace legal analysis.

## 31. Workflow when a license is missing, custom, or conflicting

1. Mark `REVIEW_REQUIRED`.
2. Record coordinates, digest, dependency path, release, and distribution model.
3. Locate `LICENSE`/`COPYING`/`NOTICE`/source headers for the exact version.
4. Inspect POM and upstream release notes.
5. For dual licenses, verify `OR`/`AND` and exceptions.
6. For commercial licenses, verify contracts in a secure repository.
7. If evidence is missing, contact upstream or the legal owner.
8. If unapproved, block the release or replace the dependency.
9. Archive the decision with owner, rationale, and review date.
10. Re-review whenever updating version, packaging, or distribution channel.

**Never modify POM metadata in the local cache to fabricate compliance results.** Report overrides are only valid when backed by reliable evidence.

## 32. Sample CI release gate

~~~text
Checkout pinned source
        |
        v
Maven clean verify
        |
        v
Generate tree + license report + SBOM
        |
        v
Package final thin/fat/WAR/image
        |
        v
Inspect delivered files and embedded code
        |
        v
Reconcile components and legal files
        |
    +---+---+
    |       |
    v       v
 APPROVED  REVIEW/BLOCK
    |       |
    v       v
 Publish   Stop / remediation
~~~

Automated checks can catch:

- Unknown licenses or unreviewed versions.
- Runtime files missing from the inventory.
- Missing required `LICENSE`/`NOTICE` files.
- JARs in the final bundle differing from reviewed GAV/digests.
- Images containing components outside the Maven SBOM.
- Expired exceptions.
- Dependency upgrades whose reports were not regenerated.

**A single SPDX label is not enough to determine all legal compatibility automatically.** A sound policy distinguishes contextually approved from review-required and blocked.

## 33. Allowlists, denylists, and exceptions

| Status | Meaning |
| --- | --- |
| Approved | License evidence and use case approved |
| Review required | Unknown/new license, new packaging mode, or missing docs |
| Blocked | Policy violation or legal determination |
| Exception approved | Has owner, scope, reason, expiry, and supporting evidence |

An organization may enforce different policies for source-only distribution, on-prem binaries, and SaaS. Never attach a "universally safe" label to a license without considering context.

## 34. Dependencies outside the Maven graph

Components easily missed:

- Manually copied JARs.
- Vendor SDKs placed inside `src/main/resources`.
- Native `.dll`/`.so`/`.dylib` libraries.
- Frontend JS/CSS, fonts, icons, and media.
- Base OS/JRE packages inside containers.
- Third-party generated code/templates.
- Runtime files loaded from CDNs.
- Test tooling/source delivered to customers.
- Bundled application servers.

This is why Maven-only inventories must be paired with **final artifact inspection**.

## 35. Upgrading a library version requires re-review

When changing `commons-lang3:3.14.0` to a newer release:

1. Check the upstream `LICENSE`/`NOTICE`/source release.
2. Compare POM metadata and transitive dependencies.
3. Build the final artifact and inspect files/classes.
4. Regenerate SBOM and license reports.
5. Check whether obligations changed.
6. Run unit/integration tests and security scans.
7. Update the legal bundle and review record.
8. Publish only when approval covers the exact version and binary.

Never assume an approval for 3.14.0 covers all future versions.

## 36. Troubleshooting

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| POM omits license | Missing metadata | Locate primary upstream `LICENSE`/`NOTICE` |
| Report lists JUnit yet dist lacks it | Test scope was scanned | Classify as test-only |
| Dist has a JAR absent from report | Manually copied, vendored binary | Inspect final files and add to inventory |
| Fat JAR has no `lib` folder | Shading | Inspect bundled classes |
| Docker image has extra packages | OS/JRE/base layers | Generate image SBOM |
| License plugin PASSES yet bundle lacks `LICENSE` | Report is not packaging proof | Add legal files for the exact release |
| POM says MIT, source says Apache | Conflicting metadata | Review primary upstream evidence |
| `NOASSERTION` treated as approved | Undetermined data | Block / review |
| Exclusion causes `NoClassDefFoundError` | Library needed at runtime | Fix graph and test |
| Wrong `NOTICE` version | Copied wrong file | Match coordinates and digest |
| Broken license URL | Stale upstream metadata | Fetch from trusted release source |
| `provided` scope inside Docker image | Container still holds component | Review entire image |
| AGPL component in SaaS | Network terms need review | OSS/legal review |
| License report covers only root POM | Ignored children | Per-module/aggregate inventory |
| CI scans only dependencies, not product | Missing final bundle reconciliation | Add packaging inspection |

## 37. Release checklist

- [ ] Identified product, version, and distribution channel.
- [ ] Dependency tree generated for exact modules and profiles.
- [ ] Complete direct and transitive inventory.
- [ ] Classified `compile`/`runtime`/`test`/`provided`/`optional` scopes.
- [ ] Inspected actual thin/fat JAR, WAR, or image.
- [ ] Accounted for manually copied binaries, native assets, and OS/JRE.
- [ ] Generated SBOM and license report tied to the release.
- [ ] Cross-checked POM license metadata against primary sources.
- [ ] Reviewed unknown, custom, and multiple licenses.
- [ ] SPDX IDs/expressions accurately reflect upstream grants.
- [ ] `LICENSE`/`NOTICE` supplied per exact terms.
- [ ] If covered files were modified, addressed notice/source obligations.
- [ ] Copyleft/commercial licensing escalated to authorized reviewers.
- [ ] All files referenced in `THIRD-PARTY-NOTICES` actually exist.
- [ ] Artifact digests linked to compliance records.
- [ ] Test scope not confused with distributed code.
- [ ] Security scanning kept distinct from legal compliance.
- [ ] Recorded owner, review date, rationale, and exception expiry.
- [ ] CI blocks release when approval is missing.
- [ ] Rebuilt and repackaged after altering exclusions/dependencies.
- [ ] Legal notices versioned alongside the release.
- [ ] No secrets or sensitive contracts leaked into public artifacts.

## 38. Exercises and answers

1. **Is Maven `BUILD SUCCESS` a license approval?** No.
2. **Is a `compile`-scope dependency always distributed?** No; inspect the final package.
3. **What does `includeScope=runtime` select?** Compile and runtime dependencies.
4. **Is the JUnit test JAR inside the lab's `dist`?** No.
5. **Does a POM lacking `<licenses>` mean public domain?** No.
6. **Which Maven goal displays the resolved graph?** `dependency:tree`.
7. **Which tool generates `THIRD-PARTY.txt`?** `license:add-third-party`.
8. **Which tool generates a Maven SBOM?** CycloneDX Maven Plugin.
9. **Does an SBOM verify legal compliance on its own?** No.
10. **Why is a transitive inventory needed?** Dependencies can be pulled in by other libraries.
11. **Can Apache-2.0 license text simply be omitted?** Not by default; follow its terms.
12. **What does MIT commonly require?** Retaining copyright and permission notices upon distribution.
13. **How does BSD-3-Clause differ from BSD-2-Clause?** Includes a non-endorsement condition.
14. **What is `NOTICE` used for?** Recording required attributions and notices.
15. **Are GPL and LGPL identical?** No.
16. **Is SaaS always exempt from AGPL?** No.
17. **Does `MIT OR Apache-2.0` mean the same as `AND`?** No.
18. **Does `NOASSERTION` mean free-to-use?** No.
19. **Does a fat JAR with embedded classes still distribute that component?** Yes.
20. **Does `provided` scope keep a component out of every container image?** No.
21. **Why does the lab need `target/dist/lib`?** Holds Commons Lang for the runtime thin JAR.
22. **What is the lab's Java main output?** `Hello, Maven | runtime libs reviewed`.
23. **Which third-party runtime file is in the lab?** `commons-lang3-3.14.0.jar`.
24. **What happens if you copy the main JAR without `lib`?** Likely `NoClassDefFoundError`.
25. **Should you edit cached POM license metadata yourself?** No.
26. **What must you do when bumping a dependency version?** Regenerate/review inventory, `NOTICE`, and SBOM.
27. **What extra layers must be scanned in a Docker image?** OS/JRE/native/base layers.
28. **Can you approve strictly by SPDX ID alone?** No; evaluate use case and evidence.
29. **Who approves exceptions?** Authorized owners under OSS/legal policy.
30. **What is the most important principle?** Verify license evidence **and** what is actually distributed.

## 39. Official references

- [Maven Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): scopes, optional, transitivity.
- [Maven POM Reference](https://maven.apache.org/pom.html): licenses, dependencies, and model.
- [Maven Dependency Plugin — tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html).
- [Maven Dependency Plugin — copy-dependencies](https://maven.apache.org/plugins/maven-dependency-plugin/copy-dependencies-mojo.html): `includeScope` semantics.
- [Maven JAR Plugin](https://maven.apache.org/plugins/maven-jar-plugin/).
- [Maven Archiver Classpath](https://maven.apache.org/shared/maven-archiver/examples/classpath.html).
- [MojoHaus License Maven Plugin](https://www.mojohaus.org/license-maven-plugin/).
- [MojoHaus License add-third-party](https://www.mojohaus.org/license-maven-plugin/add-third-party-mojo.html).
- [MojoHaus License download-licenses](https://www.mojohaus.org/license-maven-plugin/download-licenses-mojo.html).
- [MojoHaus License aggregate-add-third-party](https://www.mojohaus.org/license-maven-plugin/aggregate-add-third-party-mojo.html).
- [CycloneDX Maven Plugin](https://cyclonedx.github.io/cyclonedx-maven-plugin/).
- [SPDX License List](https://spdx.org/licenses/).
- [SPDX License Expressions](https://spdx.github.io/spdx-spec/v2.2.2/SPDX-license-expressions/).
- [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0).
- [Commons Lang 3.14.0 Maven Central](https://central.sonatype.com/artifact/org.apache.commons/commons-lang3/3.14.0).
- [GNU GPL FAQ](https://www.gnu.org/licenses/gpl-faq.html).
- [GNU AGPLv3](https://www.gnu.org/licenses/agpl-3.0.html).

**Conclusion:** Maven determines the dependency graph and builds binaries; license compliance requires verifying the terms of the exact component version **and** reconciling against the actual components inside the delivered product. Combine Maven dependency trees, license reports, SBOMs, final package inspection, and accountable review before releasing.
