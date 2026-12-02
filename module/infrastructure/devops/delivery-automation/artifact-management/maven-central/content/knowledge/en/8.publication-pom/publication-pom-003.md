# Declaring License Information Appropriate for the Project

When releasing a JVM library to Maven Central, the POM not only helps Maven and Gradle locate the exact GAV coordinates, but also provides information so users understand the **terms for using and distributing the artifact**. The `<licenses>` section describes the license that applies directly to the project being released. Accurate declaration helps consumers and risk management tools identify the usage rights actually granted by the owner.

Choosing a license is a decision about rights and obligations regarding source code, documentation, and distributed components. You cannot arbitrarily pick a popular license merely to pass Maven Central validation. You must determine who holds licensing authority, which components belong to the project, which upstream licenses must be retained, and how to represent that choice in metadata.

This lesson guides you through categorizing licenses, using SPDX identifiers, writing `<licenses>` in a Maven POM and configuring Gradle's Maven Publish plugin, and verifying the content before signing and publishing.

## 1. Project License Differs from Dependency Licenses

A license is a legal instrument governing rights and obligations when using, copying, modifying, or distributing software. A JVM project may contain multiple categories of content:

- Source code written by the project team.
- Configuration files, build scripts, documentation, and examples.
- Code copied or adapted from another project.
- Third-party libraries packaged directly into the artifact (e.g., via shading/relocation).
- Generated files, templates, schemas, resources, or native binaries.

Not all of this content automatically carries the same license. You must check the rights and accompanying obligations of each component before declaring a license for the release.

| Information type | Description | Where to check |
| --- | --- | --- |
| License of the artifact itself | Terms applying directly to the code/project being released | POM `<licenses>`, LICENSE/COPYING files, and project documentation |
| License of dependencies | Terms granted by upstream projects for each library the project depends on | Dependency POMs, upstream project pages, SBOM |
| License of vendored/shaded code | Terms of code copied or packaged into the artifact | Source files, copyright notices, upstream LICENSE/NOTICE |
| License of documentation or examples | May differ from executable code license | Documentation headers, docs/examples directories |
| Ownership and licensing authority | Determines who has the right to release the code | Contributor agreements, contracts, organizational policies |

**The project's POM is not a license inventory of the entire dependency graph.** Maven specifies that the license section in a POM lists the licenses that apply directly to the project; do not copy all licenses of dependent libraries into `<licenses>` of the current project. Consumers can inspect each dependency's metadata separately.

However, if the project copies code or repackages third-party libraries into the JAR, you must fulfill the license and notice obligations for that distributed portion. Simply declaring a dependency in the POM does not resolve obligations when upstream code has been bundled into the artifact.

## 2. Choosing a License Based on Actual Rights

Before editing the POM, answer three questions:

1. **Who owns or holds the right to license?** Was the code written by the team, created by employees within the scope of employment, supplied by contractors, or contributed by the community? Are there copyright assignment agreements or contributor license agreements?
2. **What rights are you granting to recipients?** Do you allow commercial use, modification, redistribution, derivative works, or use in closed-source products? Do you require preserving copyright notices, providing source code, or compatible licensing?
3. **Do packaged components carry separate conditions?** Are there libraries, fonts, schemas, sample data, vendored code, or documentation requiring separate licenses/notices to be retained?

Some common licenses in the JVM ecosystem:

| License | SPDX identifier | General characteristics |
| --- | --- | --- |
| Apache License 2.0 | `Apache-2.0` | Allows use, modification, and distribution under conditions; includes patent clauses and requires retaining notices/NOTICE where applicable |
| MIT License | `MIT` | Concise license permitting broad use and distribution; requires retaining copyright and license notices |
| BSD 2-Clause | `BSD-2-Clause` | Permissive license conditioned on retaining copyright notice and disclaimer |
| BSD 3-Clause | `BSD-3-Clause` | Similar to BSD 2-Clause, adding a clause prohibiting using contributor names for endorsement without permission |
| GNU GPL v3.0 | `GPL-3.0-only` or `GPL-3.0-or-later` | Strong copyleft; distributing derivative works may carry obligations to provide source code and license under GPL |
| GNU LGPL v2.1 | `LGPL-2.1-only` or `LGPL-2.1-or-later` | Library-scoped copyleft with specific terms on linking, modification, and distribution |
| Eclipse Public License 2.0 | `EPL-2.0` | Weak copyleft under EPL conditions; requires reviewing scope of modified and distributed code |

This table provides only a general overview for identification and does not replace reading the license text. The same license name can have multiple versions or "only/or later" options; using the wrong identifier misrepresents the information consumers receive.

**There is no single default license suitable for every library.** If ownership, code provenance, or obligations toward upstream components remain unclear, clarify them with the project owner or legal counsel before publishing.

## 3. SPDX: Standardized License Identifiers

The [SPDX License List](https://spdx.org/licenses/) is a list of short identifiers, full names, and canonical texts for many common licenses and exceptions. For example:

- `Apache-2.0`: Apache License 2.0.
- `MIT`: MIT License.
- `BSD-3-Clause`: BSD 3-Clause License.
- `GPL-3.0-only`: GNU GPL version 3, only that version.
- `GPL-3.0-or-later`: GNU GPL version 3 or any later version under the license terms.

The Maven POM Reference recommends using the SPDX identifier as the content of `<name>` for a license in the POM. This helps readers and tools identify license names more consistently than free-form strings such as `Apache License`, `Apache License 2`, or `ASL v2`.

For example, `Apache-2.0` and `GPL-3.0-only` are not two different spellings of the same license. The terms `only` and `or-later` carry specific meaning in determining which versions the owner grants rights under.

### Do Not Invent SPDX Identifiers

Only use identifiers present in the current SPDX list. If a license is not on the list, do not invent a similar-looking name like `Company-License` and treat it as a valid SPDX ID. In an SPDX document, you can use a custom `LicenseRef-...` reference per SPDX rules and supply the corresponding license text; custom identifiers must be explicitly defined.

Beyond identifiers, SPDX also supports **license expressions** to represent relationships among multiple licenses:

| Expression | Meaning |
| --- | --- |
| `MIT` | A single MIT license applies |
| `MIT OR Apache-2.0` | The recipient may choose to comply with one of the stated licenses |
| `Apache-2.0 AND MIT` | The terms of both licenses apply together |
| `GPL-2.0-only WITH Classpath-exception-2.0` | GPL-2.0-only with the specific Classpath exception |

Use `OR` when the owner genuinely grants a **choice** of licenses. Use `AND` when the terms of multiple licenses apply simultaneously to the described content. `WITH` attaches a named exception to the corresponding license. Do not use these operators merely to list every license the team found in the dependency tree.

### POM 4.0.0 and SPDX Expressions Have Different Limitations

The `<licenses>` section of Maven POM 4.0.0 is a list of `<license>` elements, each having `<name>`, `<url>`, `<distribution>`, and `<comments>`. POM 4.0.0 has no standard `<licenseExpression>` field to declare a full SPDX expression such as `MIT OR Apache-2.0`.

Therefore:

- For a single license, you can use the SPDX identifier directly inside `<name>`.
- For multiple licenses, declare each relevant license in the POM list and clearly explain the choice/combination relationship in the LICENSE file or project documentation.
- If machine-readable metadata about `AND`/`OR`/`WITH` relationships is needed, maintain an appropriate SPDX document or SBOM; do not assume multiple `<license>` entries automatically express a full SPDX expression.

## 4. Structure of `<licenses>` in a Maven POM

A Maven POM places `<licenses>` directly under the `<project>` element, alongside project descriptive fields such as `<name>`, `<description>`, `<url>`, `<developers>`, and `<scm>`.

Example of a project genuinely licensed under Apache License 2.0:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>com.example.libs</groupId>
  <artifactId>invoice-client</artifactId>
  <version>1.4.0</version>
  <packaging>jar</packaging>

  <name>Invoice Client</name>
  <description>Client library for the Example invoice service.</description>
  <url>https://example.com/invoice-client</url>

  <licenses>
    <license>
      <name>Apache-2.0</name>
      <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
      <distribution>repo</distribution>
    </license>
  </licenses>
</project>
```

The coordinates and project URL above are illustrative examples. Only use `Apache-2.0` if the license text and project rights truly match Apache License 2.0.

Meaning of each field:

| Field | Purpose | How to populate |
| --- | --- | --- |
| `name` | License name | Prefer the exact SPDX identifier, e.g., `Apache-2.0` |
| `url` | License text address | Stable, official URL pointing to the right version of the text |
| `distribution` | How the license permits distributing the project | `repo` if downloadable from a Maven repository; `manual` if it must be installed manually |
| `comments` | Additional notes | Use only for helpful explanations; does not replace license text or proof of rights |

`distribution` describes how distribution is modeled in the POM; it does **not** indicate whether a license is permissive or copyleft, is not an "approved" status, and does not alter legal terms. For libraries published for users to download from Maven Central, `repo` is usually the appropriate value.

`comments` is free-form text for human readers. Do not put tokens, internal information, or complex license expressions in this field expecting tools to parse it as SPDX.

## 5. Declaring Multiple Licenses and Describing Choices

A project can be licensed under multiple licenses. For example, the owner allows users to choose MIT or Apache-2.0. The POM can list each license:

```xml
<licenses>
  <license>
    <name>MIT</name>
    <url>https://opensource.org/license/mit/</url>
    <distribution>repo</distribution>
    <comments>One of the licensing options; see LICENSE for terms.</comments>
  </license>
  <license>
    <name>Apache-2.0</name>
    <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
    <distribution>repo</distribution>
    <comments>One of the licensing options; see LICENSE for terms.</comments>
  </license>
</licenses>
```

This example is for a project that **genuinely grants a choice** between two licenses. The LICENSE file or accompanying documentation must describe exactly how the choice works. Two entries in the POM merely list the licenses; do not rely on their order to infer `OR` or `AND`.

If a project consists of two code portions under different licenses and the terms of both apply to the distribution, document that clearly in the appropriate documentation/SPDX analysis. Do not casually turn every multi-license case into "users may choose either one."

### Licenses with Exceptions

Some licenses come with exceptions, such as the Classpath Exception. In that case, the license text and exception must be provided/retained properly. In an SPDX expression, an exception is represented with `WITH`, such as `GPL-2.0-only WITH Classpath-exception-2.0`. POM 4.0.0 has no dedicated `WITH` operator; use the accurate identifier in metadata and keep appropriate explanatory documentation.

### Custom Licenses or Licenses Not in the SPDX List

If the project uses a custom license, `<name>` should be a clear, understandable name and `<url>` should point to the actual text recipients can read. Do not claim an internal name is a standard SPDX identifier. When generating an SPDX document, you can declare `LicenseRef-Company-Internal` (illustrative example) and define the reference in the SPDX document per the specification.

For proprietary software, ensure the organization has the right to publish the artifact through the intended channel and that the license/terms of use are properly provided to recipients. Do not attach MIT or Apache-2.0 merely because those licenses are common on Maven Central.

## 6. Do Not Confuse Project License with Dependency Licenses

Suppose `invoice-client` depends on Jackson, SLF4J, and another SDK. Each dependency has its own license described by its own upstream metadata.

```text
com.example.libs:invoice-client:1.4.0
  +-- com.fasterxml.jackson.core:jackson-databind:2.17.2
  +-- org.slf4j:slf4j-api:2.0.16
  +-- com.example.vendor:invoice-schema:3.2.0
```

The POM of `invoice-client` should describe the license of **invoice-client**. Do not copy Jackson's or SLF4J's `Apache-2.0` or `MIT` into your own POM as if they were the license of the entire project. Consumers or analysis tools will read each component's license from upstream metadata.

However, if the team **shades** Jackson into the JAR, copies part of the SDK's source, or repackages upstream resources, the team must review the redistribution obligations for that content. Depending on the license, you must retain copyright notices, license texts, NOTICE files, or provide source/written offers per the corresponding terms. Putting a single `Apache-2.0` line in the POM does not fulfill those obligations.

### Distinguishing LICENSE and NOTICE

- `LICENSE` or `COPYING` usually contains the license text applying to the project.
- `NOTICE` (when required by the license/component or when the project has notices to preserve) contains additional copyright/attribution notices.
- `SPDX-License-Identifier` headers in source files help link files to a license; headers do not by themselves replace distributing the license text when the license requires providing it.
- An SBOM/SPDX document can describe packages, files, and component licenses; it adds traceability but does not by itself grant usage rights.

For Apache-2.0, review the clauses on retaining copyright, providing a copy of the license, and preserving `NOTICE` if upstream has an applicable NOTICE. For MIT, retain copyright and permission notices in all substantial portions of the software. For copyleft licenses, obligations when distributing modified or linked works can differ significantly; read the exact text and distribution circumstances carefully.

## 7. Configuring Licenses When Publishing with Gradle

Projects using Gradle Maven Publish can configure POM metadata in the publication. Kotlin DSL example:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.example.libs"
version = "1.4.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "invoice-client"

            pom {
                name.set("Invoice Client")
                description.set("Client library for the Example invoice service.")
                url.set("https://example.com/invoice-client")

                licenses {
                    license {
                        name.set("Apache-2.0")
                        url.set("https://www.apache.org/licenses/LICENSE-2.0.txt")
                        distribution.set("repo")
                    }
                }

                scm {
                    url.set("https://github.com/example/invoice-client")
                    connection.set("scm:git:https://github.com/example/invoice-client.git")
                    developerConnection.set("scm:git:ssh://git@github.com/example/invoice-client.git")
                }
            }
        }
    }
}
```

This is an illustrative example. GAV values, project name, SCM, and license must match the real project. The `licenses` configuration block generates POM metadata for the publication; it does not create a LICENSE file, does not verify code ownership, and does not verify that all code is licensed under Apache-2.0.

If using a convention plugin or centralized publication configuration, ensure each artifact carries the appropriate license. Do not apply a global license block to every module if a multi-module build contains modules with different licenses.

## 8. Parent POM, Multi-Module, and License Inheritance

Maven allows child POMs to inherit many metadata fields from a parent, including `licenses`. This is convenient when all modules belong to the same project and share the same licensing terms.

Example:

```xml
<!-- parent pom.xml -->
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.libs</groupId>
  <artifactId>invoice-parent</artifactId>
  <version>1.4.0</version>
  <packaging>pom</packaging>

  <licenses>
    <license>
      <name>Apache-2.0</name>
      <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
      <distribution>repo</distribution>
    </license>
  </licenses>
</project>
```

Child modules can inherit license metadata from the parent. However, do not allow inheritance mechanically if a child module contains upstream code or assets with different licensing terms. In that case, design the metadata and documentation to match the actual distributed content. Inspect `effective-pom` to see which licenses are actually inherited.

In a Gradle multi-project build, each `MavenPublication` can generate its own POM. Inspect each publication rather than assuming one module's `pom.licenses` block automatically applies accurately to all artifacts.

## 9. Checks Before Publishing to Maven Central

Sonatype requires deployment POMs to contain license information. Central documentation specifies declaring the license(s) used to distribute the component. Passing validation primarily indicates that the bundle/metadata satisfies the service's checks; **it is not a legal conclusion that you have the right to grant that license**.

The verification workflow should include:

1. **Inventory contents:** identify source code, documentation, resources, vendored code, shaded JARs, and generated files present in the artifact.
2. **Confirm rights:** check authors, ownership, contributor agreements, upstream licenses, and notice obligations.
3. **Select identifiers:** look up the exact SPDX ID, license version, and exception if any.
4. **Include license files:** provide the appropriate LICENSE/COPYING text; retain required NOTICE and attributions.
5. **Declare in POM:** add `<licenses>` for the license directly applying to the project, with an official URL and appropriate `distribution`.
6. **Check the effective POM:** confirm parent/profile/convention plugins do not overwrite or corrupt metadata.
7. **Inspect the actual artifact:** open the packaged POM and accompanying license/notice files inside the JAR/source bundle.
8. **Inspect the release bundle:** verify POM, binary, sources/Javadoc, checksums, and signatures per publishing requirements; only then submit via the Central Portal.

### With Maven

Useful commands:

```bash
# Inspect the POM after applying parent, profiles, and properties.
mvn help:effective-pom

# Build/package the artifact after running project checks.
mvn clean verify

# Install to Maven local if the workflow needs consumer testing.
mvn install
```

Open `target/classes/META-INF/maven/<groupId>/<artifactId>/pom.xml` if your project's plugin/packaging embeds the POM in the JAR, or open the POM generated in release staging. The exact path depends on configuration. Do not inspect only the source POM file if the pipeline uses resource filtering or profiles that modify metadata.

### With Gradle

```bash
# Generate the POM for the Maven publication named mavenJava.
./gradlew generatePomFileForMavenJavaPublication

# Generate Gradle Module Metadata if the publication has metadata enabled.
./gradlew generateMetadataFileForMavenJavaPublication

# Publish to Maven local to test with a separate consumer.
./gradlew publishToMavenLocal
```

The POM is typically generated under `build/publications/mavenJava/pom-default.xml`; Gradle Module Metadata is typically at `build/publications/mavenJava/module.json`. Path names depend on the publication. `publishToMavenLocal` only enables consumer testing on the current machine; it is not an operation to publish to Central.

### Consumer-Side Check

Create an independent consumer project, declare the exact GAV, and verify:

- Whether users can open the license text from the POM.
- Whether the license file/NOTICE is present in the artifact or distribution package when required by the terms.
- Whether the library's POM accurately describes the library's license without confusing it with dependency licenses.
- If multiple licenses are used, whether documentation clearly explains the choice or combination relationship.
- Whether the artifact downloaded from the public repository has the same POM, checksums, and contents verified at the staging step.

## 10. Common Scenarios

| Scenario | Mistake | Resolution |
| --- | --- | --- |
| Copying another project's POM and keeping `Apache-2.0` | Metadata does not reflect the actual license of your code | Determine ownership and license of each component before declaring |
| Choosing MIT because the license is short and easy | Confusing convenience with granted rights | Choose according to the owner's decision/licensing authority |
| Project uses two licenses but writes `MIT OR Apache-2.0` in a single `<name>` field | POM 4.0.0 has no standard license expression field | Use an SPDX expression in an appropriate SPDX document; in POM list each license and document the relationship |
| Putting Jackson's license into your own library's `<licenses>` | Confusing project license with dependency license | Keep upstream metadata separate; POM declares only licenses applying directly to the artifact |
| Shading a third-party library while omitting LICENSE/NOTICE | Ignoring redistribution obligations | Check upstream licenses and preserve required notices/texts |
| Using a URL to a generic homepage instead of the license text | Users do not know the exact terms | Point to the official, stable, version-accurate license text |
| Entering `distribution>manual` for a library published from Maven Central | Misdescribing the distribution method | Use `repo` if the license permits downloading via Maven repository |
| Sonatype validation passes so concluding the license is legally valid | Confusing metadata checks with rights assessment | Verify rights and obligations separately; validation does not replace license review |
| Parent POM declares Apache-2.0 for all modules | May inherit incorrectly into a module with a different license | Inspect the effective POM and declare accurately per artifact |

## 11. Hands-On Exercises with Answers

**Scenario A.** A team developed the library `com.example.libs:invoice-client:1.4.0` internally and received organizational confirmation to license it under Apache License 2.0. How should `<licenses>` be populated?

**Answer:** Use `<name>Apache-2.0</name>`, the official text URL `https://www.apache.org/licenses/LICENSE-2.0.txt`, and `<distribution>repo</distribution>` if distributed via Maven Central. Provide a LICENSE file and retain NOTICE/attribution if applicable. Do not use this example for a project whose Apache-2.0 rights have not been confirmed.

**Scenario B.** An artifact uses Jackson (Apache-2.0) and SLF4J (MIT). Should both licenses be declared in your artifact's `<licenses>`?

**Answer:** Not simply because they are dependencies. Your artifact's POM should describe the license that directly applies to the project itself. Users and analysis tools will read Jackson/SLF4J licenses from upstream metadata. If the project copied or packaged their code, evaluate redistribution obligations separately.

**Scenario C.** A project offers a choice of MIT or Apache-2.0. The POM author puts `<name>MIT OR Apache-2.0</name>`. What is the issue?

**Answer:** Maven POM 4.0.0 does not define a standard `<licenseExpression>`; `<name>` is used for the name/identifier of a single license. List each license with its own SPDX identifier and explain the choice in LICENSE/documentation. Use the SPDX expression `MIT OR Apache-2.0` in an SPDX document or metadata file that supports expressions.

**Scenario D.** The Portal reports that the bundle passed validation. Does that prove the team has the right to publish source code taken from another repository?

**Answer:** No. Validation checks deployment and metadata rules; it does not replace verifying ownership, upstream terms, and redistribution obligations. You must check the license of code used/packaged and any mandatory notices before publishing.

**Scenario E.** A child module in a Maven multi-module build uses a different license from the parent POM. Why is it necessary to run `mvn help:effective-pom`?

**Answer:** Because license metadata can be inherited from the parent. The effective POM shows the actual configuration after inheritance/profiles are applied, helping detect a module publishing an inaccurate license relative to its own content and rights.

## 12. References

- [Maven POM Reference — Licenses](https://maven.apache.org/pom.html#Licenses): `<licenses>` structure, meaning of `name`, `url`, `distribution`, and recommendation to use SPDX identifiers.
- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): requirement to declare licenses in the POM when publishing to Maven Central.
- [SPDX License List](https://spdx.org/licenses/): list of canonical license identifiers and texts.
- [SPDX Specification — License Expressions](https://spdx.github.io/spdx-spec/v3.0.1/annexes/spdx-license-expressions/): syntax for `AND`, `OR`, `WITH`, and `LicenseRef`.
- [SPDX — Handling License Info](https://spdx.dev/learn/handling-license-info/): how to represent licenses with SPDX identifiers in source and documentation.
- [Central Publisher Portal — Publishing with Maven](https://central.sonatype.org/publish/publish-portal-maven/): integrating Maven with the Central publishing workflow.

A good POM helps users understand the exact license applying to an artifact, but metadata is only valuable when it reflects the rights actually granted by the owner. Verify code provenance and upstream obligations, use standard SPDX identifiers, provide the corresponding license/notice texts, and inspect the final POM inside the bundle before publishing.
