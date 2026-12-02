# Declaring Developers and SCM Information in the Publication POM

A JVM library can be downloaded successfully from Maven Central, yet users still do not know who maintains it, where to find its source code, which commit corresponds to the binary version, or how to make contact when discovering a bug. That information does not live in the JAR filename or the GAV coordinates. The Maven POM provides the **`developers`**, **`contributors`**, and **`scm`** elements to describe the project's development team and source control management system.

In the **Publication POM** chapter of the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, this lesson guides you through declaring these fields in Maven and Gradle, distinguishing the project homepage URL from the SCM URL and publishing endpoint, and verifying both the generated POM and the actually published POM. The goal is to provide clear metadata so users can trace a release and pipelines can verify provenance.

## 1. Why Are Developer and SCM Metadata Important?

When a consumer declares:

~~~xml
<dependency>
    <groupId>org.acme.libs</groupId>
    <artifactId>vector-core</artifactId>
    <version>1.2.0</version>
</dependency>
~~~

Maven needs GAV and dependency metadata to resolve the library. However, maintainers, auditing tools, and users also need answers to other questions:

- What are the project's official homepage, documentation, and source code repository?
- Which team or organization is responsible for development and maintenance?
- Which tag/commit in SCM corresponds to version 1.2.0?
- How can readers access the source code?
- Where is the appropriate contact point for contributing or reporting issues?

The POM can carry these answers in `<developers>`, `<contributors>`, and `<scm>`. These fields support **identification, traceability, and contact**, and help tools display project details. They do not replace verifying namespace ownership, artifact signatures, provenance, source code reviews, or security testing. A POM containing a URL and developer name does not by itself prove that person built the downloaded binary.

## 2. Distinguishing Information Fields in the POM

Before writing configuration, understand that each element describes a different kind of relationship.

| Element | Meaning | Example content |
| --- | --- | --- |
| `<url>` at project level | Project homepage or main information page | Library website/documentation |
| `<developers>` | People recognized by the project in a development role | ID, name, role, organization, contact |
| `<contributors>` | People who contributed to the project | Contributors of patches, docs, tests |
| `<scm>` | Source control management system info and repository location | Git URL, repository browsing link, tag |
| `<distributionManagement>` | Target repository for distributing/publishing artifacts per Maven config | Staging or release repository |

**Do not confuse `<scm>` with `<distributionManagement>`.** SCM points to the source code and how to access it. `distributionManagement` describes where Maven deploys artifacts. In modern Maven Central workflows, publishing endpoints and plugins may be configured according to the publishing service's mechanism; SCM information remains source metadata, not a URL for downloading JARs or pushing releases.

Also distinguish `<url>` at the project level from `<scm><url>`: the first is typically the project homepage, while the second is the web page for browsing the source repository. Both URLs may coincide in small projects, yet their roles differ.

## 3. Declaring developers and contributors

### 3.1. Structure of the developer Element

The POM supports a `<developers>` list. Each `<developer>` can declare:

| Field | Purpose |
| --- | --- |
| `id` | Stable identifier of the member within the project ecosystem |
| `name` | Display name |
| `email` | Contact address, if actively published by the project |
| `url` | Personal page or public profile page |
| `organization` | Organization the member represents/belongs to |
| `organizationUrl` | Organization website |
| `roles` | One or more roles in the project |
| `timezone` | Timezone providing contact context |
| `properties` | Additional properties per project conventions |

Not every project needs to fill in every field. Provide information that is real, maintainable, and authorized for public disclosure. `id` should remain stable across releases; avoid values tied to changing account names or temporary titles if the project already has dedicated member identifiers.

Illustrative example:

~~~xml
<developers>
    <developer>
        <id>release-maintainer</id>
        <name>Example Release Maintainer</name>
        <email>maintainers@example.org</email>
        <url>https://example.org/team</url>
        <organization>Example Engineering</organization>
        <organizationUrl>https://example.org</organizationUrl>
        <roles>
            <role>maintainer</role>
            <role>release-manager</role>
        </roles>
        <timezone>+07:00</timezone>
        <properties>
            <team>jvm-platform</team>
        </properties>
    </developer>
</developers>
~~~

All domain names and details in the example are **fictional data**, not real contact points. When creating your project's POM, replace them with information confirmed by the project owner.

Roles should be short, clear, and meaningful to the team: `maintainer`, `developer`, `release-manager`, `security-contact`, or `documentation`. These are text values by project convention, not a permissions list enforced by Maven. Writing `release-manager` does not automatically grant permission to publish artifacts.

### 3.2. When to Use contributors?

`<contributors>` recognizes people who contributed without necessarily being regular maintainers. The contributor structure includes fields such as `name`, `email`, `url`, `organization`, `organizationUrl`, `roles`, `timezone`, and `properties`. This element does not use `id` like `developer`.

~~~xml
<contributors>
    <contributor>
        <name>Example Documentation Contributor</name>
        <url>https://example.org/community</url>
        <organization>Example Community</organization>
        <roles>
            <role>documentation</role>
        </roles>
    </contributor>
</contributors>
~~~

Use contributors to acknowledge meaningful contributions with appropriate consent, rather than automatically copying the entire Git commit author list into the POM. Git history may contain many people, bots, private emails, or inactive addresses; the POM is intentional release metadata, not a copy of the Git log.

### 3.3. Privacy and Maintainability

POMs on Maven Central can be downloaded publicly and archived long-term. Therefore:

- Do not put personal emails, phone numbers, home addresses, or unnecessary data into the POM.
- Prefer group/alias addresses authorized for public disclosure by the organization, such as `maintainers@example.org`.
- Do not record tokens, passwords, signing keys, SCM credentials, or secret data in `properties`.
- When a member leaves the project, update contact points and roles in an appropriate release.
- If there is a security policy, use a public contact page or security policy rather than publishing individuals' private details.

Good metadata is metadata someone is responsible for keeping up to date. An outdated email address can cost users a bug-reporting channel; an inaccurate role can create confusion about permissions and responsibilities.

## 4. Declaring scm: Repository Connection and Release Tag

### 4.1. Four Important Fields

The `<scm>` element in a Maven POM typically includes:

| Field | Purpose | Usage |
| --- | --- | --- |
| `connection` | SCM connection string for reading the repository | Typically uses a public read URL or SCM provider syntax |
| `developerConnection` | Connection string for developers with write access | Can use SSH or an appropriate authentication method |
| `url` | Web interface URL for users to browse the repository | Repository page on GitHub/GitLab or similar platforms |
| `tag` | Label/tag in SCM corresponding to the release source | Concrete release tag, e.g., `vector-core-1.2.0` |

With Git, the syntax typically has the `scm:git:` prefix. Fictional example:

~~~xml
<scm>
    <connection>scm:git:https://github.com/acme-example/vector-core.git</connection>
    <developerConnection>scm:git:ssh://git@github.com/acme-example/vector-core.git</developerConnection>
    <url>https://github.com/acme-example/vector-core</url>
    <tag>vector-core-1.2.0</tag>
</scm>
~~~

These are illustrative URLs. Replace them with the project's official repository and syntax supported by the SCM provider. Some providers or protocols have different URI forms; do not omit the `scm:git:` prefix and assume every Maven tool parses plain URLs identically.

### 4.2. Distinguishing connection and developerConnection

- `connection` allows users/tools to access the repository in read mode. A public HTTPS URL is usually suitable for this purpose.
- `developerConnection` describes how developers with write access connect to SCM. SSH is a common choice in Git, yet declaring the URL does not grant access; users still need validly issued keys/credentials.
- `url` is the browser address for viewing source, commits, tags, and issues. Users should not have to decode SCM syntax to find the web interface.

Do not include credentials in URLs. The following example is **unsafe**:

~~~text
scm:git:https://username:token@example.org/team/project.git
~~~

The POM is published publicly; a token inside it may be exposed permanently in caches, mirrors, and replicas. Use secret-free URLs and dedicated Git/CI authentication mechanisms such as an SSH agent, credential helper, or secret manager.

### 4.3. The tag Field Must Point to the Exact Release Source

For release `1.2.0`, `tag` should identify the corresponding SCM tag, such as `vector-core-1.2.0`. Reviewers must be able to verify:

1. The tag exists in the official repository.
2. The tag points to the commit containing the source used to build the artifact.
3. The published POM records the exact tag.
4. Release notes, the build version, and the published GAV are consistent.
5. If the project signs Git tags or commits, the signature can be verified with a trusted key.

Avoid leaving `tag` pointing generically to a continuously moving branch such as `main` or `HEAD` when describing a published release, because users cannot re-identify the source at binary build time. For snapshots or certain development workflows, rules may differ; document the project's policy clearly. Git tags can be moved if repository permissions allow, so organizations should protect release tags, restrict write permissions, and record the commit hash in release records.

## 5. Complete Maven POM: Developers and SCM

The following example places metadata fields in a JAR library POM. GAV and organization details are fictional examples:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.acme.libs</groupId>
    <artifactId>vector-core</artifactId>
    <version>1.2.0</version>
    <packaging>jar</packaging>

    <name>Vector Core</name>
    <description>Core vector operations for JVM applications.</description>
    <url>https://example.org/vector-core</url>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
            <distribution>repo</distribution>
        </license>
    </licenses>

    <developers>
        <developer>
            <id>release-maintainer</id>
            <name>Example Release Maintainer</name>
            <email>maintainers@example.org</email>
            <organization>Example Engineering</organization>
            <organizationUrl>https://example.org</organizationUrl>
            <roles>
                <role>maintainer</role>
                <role>release-manager</role>
            </roles>
        </developer>
    </developers>

    <contributors>
        <contributor>
            <name>Example Documentation Contributor</name>
            <url>https://example.org/community</url>
            <roles>
                <role>documentation</role>
            </roles>
        </contributor>
    </contributors>

    <scm>
        <connection>scm:git:https://github.com/acme-example/vector-core.git</connection>
        <developerConnection>scm:git:ssh://git@github.com/acme-example/vector-core.git</developerConnection>
        <url>https://github.com/acme-example/vector-core</url>
        <tag>vector-core-1.2.0</tag>
    </scm>
</project>
~~~

The example includes `<licenses>` because license metadata is important for a publication; when publishing in practice, replace it with the actual license of the source and artifact. Do not copy Apache 2.0 just because it appears in the example.

In an actual project, the POM may also contain `<dependencies>`, `<dependencyManagement>`, `<issueManagement>`, `<ciManagement>`, and other fields. This lesson focuses on developer/SCM; the remaining sections must accurately reflect the build and publishing policy.

## 6. Generating POM Metadata with Gradle maven-publish

With Gradle, publication metadata is declared inside the publication. Kotlin DSL example:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "org.acme.libs"
version = "1.2.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "vector-core"

            pom {
                name.set("Vector Core")
                description.set("Core vector operations for JVM applications.")
                url.set("https://example.org/vector-core")

                licenses {
                    license {
                        name.set("Apache License, Version 2.0")
                        url.set("https://www.apache.org/licenses/LICENSE-2.0.txt")
                        distribution.set("repo")
                    }
                }

                developers {
                    developer {
                        id.set("release-maintainer")
                        name.set("Example Release Maintainer")
                        email.set("maintainers@example.org")
                        organization.set("Example Engineering")
                        organizationUrl.set("https://example.org")
                        roles.set(listOf("maintainer", "release-manager"))
                    }
                }

                scm {
                    connection.set("scm:git:https://github.com/acme-example/vector-core.git")
                    developerConnection.set("scm:git:ssh://git@github.com/acme-example/vector-core.git")
                    url.set("https://github.com/acme-example/vector-core")
                    tag.set("vector-core-1.2.0")
                }
            }
        }
    }
}
~~~

URLs and identities in the example remain placeholders. Replace them with verified metadata before creating a publication.

If you want to add contributors, Gradle's Maven Publish DSL can configure the corresponding POM elements depending on the Gradle version; when the DSL cannot represent a specialized case, you can use POM XML customization such as `pom.withXml`. However, prefer the typed DSL whenever it already supports the needed fields: manual XML editing easily produces elements with wrong namespaces, duplicate elements, or differences across Gradle versions.

### 6.1. Project Metadata vs. Publication Metadata

Project-level `group` and `version` do not automatically populate every POM field. `pom { ... }` is where Maven publication metadata is configured. A project may have multiple publications, each with different artifactId, components, and metadata; therefore verify the exact publication being published.

With Groovy DSL, the structure is similar:

~~~groovy
publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifactId = 'vector-core'

            pom {
                name = 'Vector Core'
                description = 'Core vector operations for JVM applications.'
                url = 'https://example.org/vector-core'

                developers {
                    developer {
                        id = 'release-maintainer'
                        name = 'Example Release Maintainer'
                        email = 'maintainers@example.org'
                        organization = 'Example Engineering'
                        organizationUrl = 'https://example.org'
                        roles = ['maintainer', 'release-manager']
                    }
                }

                scm {
                    connection = 'scm:git:https://github.com/acme-example/vector-core.git'
                    developerConnection = 'scm:git:ssh://git@github.com/acme-example/vector-core.git'
                    url = 'https://github.com/acme-example/vector-core'
                    tag = 'vector-core-1.2.0'
                }
            }
        }
    }
}
~~~

Gradle DSL and publication APIs can change across versions; always test with the actual Gradle Wrapper. Do not mix Groovy and Kotlin syntax in the same build script.

## 7. Inspecting the Generated POM Before Publishing

Do not wait until the artifact reaches Maven Central to inspect metadata. Generate the publication and read the POM first:

~~~bash
./gradlew generatePomFileForMavenJavaPublication
~~~

On Windows:

~~~powershell
.\gradlew.bat generatePomFileForMavenJavaPublication
~~~

With a publication named `mavenJava`, Gradle typically generates the POM at:

~~~text
build/publications/mavenJava/pom-default.xml
~~~

Verify these fields:

- `groupId`, `artifactId`, `version`, `packaging` match the expected GAV and artifact type.
- `name`, `description`, `url` accurately describe the project.
- `licenses` reflects the true license.
- `developers` has approved contact points and roles without leaking private info.
- `scm.connection`, `developerConnection`, `url` point to the right repository and access method.
- `scm.tag` identifies the source of the version being released.
- Generated `dependencies` and scopes/optional flags match the component's API and runtime.

If the build has multiple MavenPublications, generate and inspect the POM for **each publication**. Do not assume one task or one POM file represents all modules.

With Maven, you can inspect the effective model during development using:

~~~bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
~~~

The effective POM shows the merged result with parent, profiles, and relevant Maven configurations. It is useful for checking the constructed Maven model, but **it is not necessarily the exact POM file deployed**. Read both the source POM and the final POM in the target repository.

## 8. Verifying Metadata After Release

After releasing, download the POM directly from the exact repository by GAV. For the example:

~~~text
https://repo.maven.apache.org/maven2/org/acme/libs/vector-core/1.2.0/vector-core-1.2.0.pom
~~~

This is a sample URL that only works if the illustrative coordinates actually exist; it does not represent a verified artifact.

You can download it with:

~~~bash
curl -fLsS -o published.pom "https://repo.maven.apache.org/maven2/org/acme/libs/vector-core/1.2.0/vector-core-1.2.0.pom"
~~~

Then compare the published POM against the expected POM:

| Content | Check |
| --- | --- |
| GAV | Does it match the release version, module name, and verified namespace? |
| Developers | Do ID, roles, organization, and contact address match approved data? |
| SCM connection | Is the source repository accessible in read mode? |
| SCM developerConnection | Is the write URL format correct and free of credentials? |
| SCM URL | Does a browser open the right repository, rather than a generic homepage or fork? |
| SCM tag | Does the tag exist, point to the release commit, and match the source used to build the artifact? |
| License | Do name, URL, and license file match the source/artifact? |
| Artifact | Do JAR/POM/sources/Javadoc share the same GAV and appropriate contents? |

If the POM in source is right yet the POM downloaded from the repository lacks or has wrong metadata, inspect the publication config, plugins, POM transformation steps, parent/inheritance, and which artifact was actually uploaded. Do not draw conclusions from the POM file in the working tree.

### 8.1. Cross-Checking Tag and Commit

With Git, verify the tag on a fully fetched local repository:

~~~bash
git fetch --tags origin
git show --no-patch --decorate vector-core-1.2.0
git rev-parse vector-core-1.2.0^{commit}
~~~

These commands assume a remote named `origin` and that tag `vector-core-1.2.0` exists. Compare the commit hash with the saved release/CI records. If the organization signs tags, verify the signature with a trusted key, for example:

~~~bash
git verify-tag vector-core-1.2.0
~~~

Tags can be altered or deleted if repository permissions permit. Therefore protect release tags, restrict write permissions, store the commit hash, and record the artifact's build source in the release record. POM `scm.tag` is reference metadata; it does not by itself prove the binary was built from that commit.

## 9. Common Mistakes and How to Handle Them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| POM has `<developers>` but lacks a contact point | Metadata has only an ID or unusable data | Choose an approved team contact channel; do not fill in personal emails arbitrarily |
| SCM URL opens homepage instead of repository | Project `url` used by mistake for `scm.url` | Use the repository page where source/tags can be viewed |
| `connection` not understood by Maven SCM | Missing prefix or wrong provider syntax | Check SCM provider and URI format `scm:git:...` |
| `developerConnection` contains a token | Credentials embedded in POM/URL | Remove secret, rotate exposed token, and switch to SSH/credential helper |
| `scm.tag` still says `HEAD` after release | Metadata lacks a concrete tag or release process failed to update POM | Configure the release tag and inspect the generated POM |
| Tag exists but does not match release source | Tag was moved or build ran from another commit | Cross-check commit hash, build provenance, and protect tags |
| POM in build is right yet Central lacks developers/SCM | Wrong publication published, POM modified, or stale artifact | Download POM for exact GAV, inspect publication tasks, and release a fix version |
| Gradle DSL does not produce expected elements | Wrong Gradle/API version or improper XML editing | Inspect generated POM, use supported DSL, and validate XML |
| Many outdated developer entries | No owner assigned for metadata | Identify current maintainers and update in the next release |

Some fields can be inherited from a parent POM in the Maven model, yet that does not mean every consumer or verification service sees the exact data the publisher intended. To control the output, inspect the **deployed POM** and the consumer-side effective model. Do not rely on a parent POM sitting in the workspace if the parent is not published or consumers cannot resolve it.

## 10. Applying in a CI/CD Pipeline

A JVM library release pipeline can divide metadata verification into the following gates:

~~~mermaid
flowchart TD
    A["Verify GAV and namespace ownership"] --> B["Declare developers and SCM"]
    B --> C["Generate publication and POM"]
    C --> D["Inspect XML, GAV, license, developers, SCM"]
    D --> E{"Metadata valid?"}
    E -- "No" --> X["Stop release and fix configuration"]
    E -- "Yes" --> F["Build artifact and verify source/tag"]
    F --> G["Sign artifact and create release record"]
    G --> H["Publish to target repository"]
    H --> I["Download POM/artifact from repository"]
    I --> J["Cross-check tag, commit, GAV, and signature"]
    J --> K["Store release evidence"]
~~~

Recommended control steps:

1. **Before build:** identify GAV, official source repository, release tag, and metadata owner.
2. **Before publish:** generate the POM from Maven/Gradle, check public fields, and ensure no credentials or private data are included.
3. **During release:** confirm the tag points to the exact commit; build from locked source; sign artifacts with a securely managed key.
4. **After publish:** download POM/artifacts from the target repository, compare against expected metadata, verify signatures, and store logs/commit hash.
5. **When changes occur:** if SCM or developer information changes, update in an appropriate release and inspect the new version's POM.

Do not place signing keys or tokens in the POM, Git repository, or logs. Credentials with deploy permissions should be restricted to release jobs; pull request test jobs do not need publish permissions. Signing and verification steps should use a secret manager/agent appropriate for the CI environment.

## 11. Pre-Release POM Review Checklist

- [ ] GAV and namespace match publishing authorization.
- [ ] `name`, `description`, and project `url` accurately describe the artifact.
- [ ] `developers` reflects the current development team with stable IDs/roles.
- [ ] `contributors` acknowledges only appropriate contributions authorized for publication.
- [ ] Email/URL/organization fields contain no private or outdated data.
- [ ] `scm.connection` allows read access to the source.
- [ ] `scm.developerConnection` has valid syntax and contains no secrets.
- [ ] `scm.url` opens the right web repository.
- [ ] `scm.tag` points to a concrete release tag and the tag matches the built commit.
- [ ] License and SCM can be cross-checked against actual source.
- [ ] Generated POM and POM downloaded from the target repository have been inspected.
- [ ] Artifact signatures and public key are verified per policy.
- [ ] Release record stores GAV, commit hash, tag, toolchain, and check results.

## 12. Hands-On Exercise and Self-Check Questions

**Exercise.** Suppose the team is developing a library `org.example:sample-client:2.1.0` (fictional coordinates). Add developers and SCM metadata to the POM or Gradle MavenPublication:

1. Choose an illustrative project page and source code repository; identify the read URL, write URL, and web URL.
2. Create at least one developer entry with an ID, name, role, and approved contact channel; consider a contributor entry if there are separate contributions.
3. Set `scm.tag` to the tag corresponding to release `2.1.0`.
4. Generate the publication POM, and inspect the XML and generated fields.
5. Create a release tag in the practice project's Git repository, verify the tag points to the right commit, and record the commit hash.
6. After publishing to an authorized test repository, re-download the POM and compare; upon official release, repeat the check from the public repository.
7. Write a short note summarizing the verified evidence and remaining limitations.

**Question 1.** Are `<scm><url>` and project-level `<url>` identical?

**Answer:** Not necessarily. The project URL is typically the project homepage/documentation; the SCM URL is the source repository web interface for viewing source, commits, and tags.

**Question 2.** Can `developerConnection` contain an SSH private key or token so users can publish?

**Answer:** No. It is an SCM connection URI, not a place to store credentials. Keys and tokens must be managed outside the POM, such as via an SSH agent or secret manager.

**Question 3.** If the POM states `scm.tag=vector-core-1.2.0`, can you conclude the JAR was definitely built from that tag?

**Answer:** Not yet. You must verify that the tag exists, which commit it points to, and cross-check against build records/provenance, signatures, and the release commit hash. The POM provides only a reference.

**Question 4.** Why should you not copy all Git commit authors into `developers`?

**Answer:** Commit author does not equate to current maintainer role; the list may contain bots, private emails, or one-time contributors. Developers is development responsibility metadata intentionally published by the project.

**Question 5.** If the POM in source has the right SCM yet the POM downloaded from Central lacks the `scm` field, where should you investigate?

**Answer:** Inspect the actual publication, generated POM, parent/inheritance, POM editing steps, uploaded artifact/version, and the POM downloaded for the exact GAV. Do not conclude based on the file in the workspace.

---

`developers` and `scm` metadata help users understand who maintains the library and locate the exact source of a release. Treat them as **verifiable informational commitments**: declare intentionally, do not leak private data, tie releases to concrete tags, inspect the POM after publishing, and preserve commit/build evidence. Combined with namespace verification, signatures, and consumer testing, the POM becomes a more reliable link in the JVM library distribution chain.
