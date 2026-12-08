# `licenses`, `developers`, `scm`, and Publishing Information in Maven POM

## 1. Why Does a POM Need Publishing Information?

A `pom.xml` file does more than describe how to compile Java. It also tells users and repository management systems **what the artifact is, who maintains it, under what license it is distributed, where the source code lives, and where to report issues**. When a project is published under Maven coordinates, this information travels alongside the POM so tools and humans understand the library's provenance.

This lesson focuses on project-level metadata: `<name>`, `<description>`, `<url>`, `<organization>`, `<licenses>`, `<developers>`, `<scm>`, and supporting fields for publishing. You will:

1. Write a valid POM for a Java 17 project.
2. Distinguish **project descriptive metadata** from **artifact upload configuration**.
3. Understand the meaning of each field for licenses, developers, and source control.
4. Verify configuration with Maven and distinguish `package`, `install`, and `deploy`.
5. Recognize additional steps needed before publishing a library to public or internal repositories.

The scope of examples is a typical Java JAR artifact; URLs like `git.example.org` and `maven.example.org` below are illustrative only and **are not live publishing endpoints**.

## 2. Big Picture: Metadata, Coordinates, and Distribution

POM fields address different questions:

| POM Component | Answers Question | Primary Impact |
| --- | --- | --- |
| `groupId`, `artifactId`, `version`, `packaging` | Which artifact, which version, which format? | Artifact identity and path in a Maven repository. |
| `name`, `description`, `url` | What is the project called, what does it do, where to view info? | Displayed in catalogs, sites, repository pages, and docs. |
| `licenses` | Under which license is this project distributed? | Legal metadata for users and artifact verification services. |
| `developers`, `contributors`, `organization` | Who develops, contributes, owns, or represents the project? | Contact, accountability, and traceability metadata. |
| `scm` | Where is source code managed and via which connection? | Source links, integration with SCM/release tools when configured. |
| `issueManagement`, `ciManagement`, `mailingLists` | Where are issues, CI, and discussions tracked? | Links to operational and support channels. |
| `distributionManagement` | For traditional Maven Deploy workflows, which repository receives uploads? | Publishing target configured for the `deploy` step. |

Do not confuse `<licenses><license><distribution>repo</distribution>` with `<distributionManagement>`. The word `distribution` inside a license refers to the **distribution method under the license**, whereas `distributionManagement` holds **target repository info** for deployment.

Metadata does not grant domain ownership, legally license source code, configure Git remotes, or upload artifacts onto the Internet. Those are separate tasks requiring proper verification and tools.

## 3. Complete `pom.xml` Example

Assume a team owns an illustrative library `pom-metadata-demo` and **genuinely has the rights to release its code under the Apache License 2.0**. The project has the directory tree:

~~~text
pom-metadata-demo/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── com/
                └── example/
                    └── Demo.java
~~~

The following `pom.xml` is valid under POM model 4.0.0 and can build Java 17; before real publishing, all placeholder identities/contacts must be replaced with accurate information:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>pom-metadata-demo</artifactId>
    <version>0.1.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <name>POM Metadata Demo</name>
    <description>Java example for Maven publishing metadata.</description>
    <url>https://git.example.org/team/pom-metadata-demo</url>
    <inceptionYear>2026</inceptionYear>

    <organization>
        <name>Example Team</name>
        <url>https://example.org</url>
    </organization>

    <licenses>
        <license>
            <name>Apache-2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
            <distribution>repo</distribution>
        </license>
    </licenses>

    <developers>
        <developer>
            <id>maintainer-one</id>
            <name>Example Maintainer</name>
            <email>maintainer@example.org</email>
            <organization>Example Team</organization>
            <organizationUrl>https://example.org</organizationUrl>
            <roles>
                <role>maintainer</role>
                <role>developer</role>
            </roles>
        </developer>
    </developers>

    <scm>
        <connection>scm:git:https://git.example.org/team/pom-metadata-demo.git</connection>
        <developerConnection>scm:git:ssh://git@git.example.org/team/pom-metadata-demo.git</developerConnection>
        <tag>HEAD</tag>
        <url>https://git.example.org/team/pom-metadata-demo</url>
    </scm>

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

Two notes about the example:

- `com.example`, `example.org` addresses, and the name `Example Maintainer` are only for learning syntax. They **do not** prove you own the `com.example` namespace or have a corresponding Git repository. For real releases, use coordinates/URLs/contacts you manage and that actually exist.
- Do not declare a license merely to fill in metadata. Check rights over source code, actual LICENSE contents, and third-party components. The sample POM assumes the project is entitled to use Apache-2.0; never assign a license to content you do not own.

Java file **`src/main/java/com/example/Demo.java`** verifies the POM still builds as a normal Java project:

~~~java
package com.example;

public final class Demo {
    private Demo() {
    }

    public static void main(String[] args) {
        System.out.println("POM metadata demo");
    }
}
~~~

With JDK 17+ and Maven installed, open a terminal in the directory containing the POM:

~~~bash
mvn clean package
java -cp target/pom-metadata-demo-0.1.0-SNAPSHOT.jar com.example.Demo
~~~

**Stdout of the second Java command:**

~~~text
POM metadata demo
~~~

The build usually finishes with `BUILD SUCCESS` if Maven downloads the required plugins and the environment is compatible. `java -cp` is used because this POM does not declare `Main-Class` for the JAR manifest; metadata like `licenses`, `developers`, and `scm` do not turn a JAR into an executable JAR.

## 4. The `<licenses>` Field: License Applied Directly to the Project

In the example:

~~~xml
<licenses>
    <license>
        <name>Apache-2.0</name>
        <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
        <distribution>repo</distribution>
    </license>
</licenses>
~~~

`<licenses>` contains one or more `<license>` elements. Common fields:

| Field | Meaning |
| --- | --- |
| `name` | License name. Use an **SPDX identifier** when applicable, such as `Apache-2.0` or `MIT`, so tools recognize it consistently. |
| `url` | Link to the official license text or description page. |
| `distribution` | Distribution method per license metadata: `repo` (can be distributed via Maven repositories) or `manual` (installed/distributed manually per license terms). |
| `comments` | Additional notes if needed; does not replace the legal text of the license. |

**Especially important to remember:** `licenses` refers to **the license of the artifact being published itself**, not a list of every license of the dependencies that the artifact uses. Dependencies carry their own license metadata; when distributing a product, their legal obligations must still be checked independently.

POM metadata also **does not replace** the actual license file. For a project using Apache-2.0, project owners must provide an appropriate LICENSE text and meet requirements regarding notices, copyright, and NOTICE if applicable. You can place `LICENSE` at the repository root and consider packaging the license in a suitable location such as `META-INF/LICENSE`. License choice must be decided by those who hold rights to the source code.

Do not set `<distribution>repo</distribution>` and assume Maven is now authorized to upload to Maven Central. This only describes the distribution mode in license metadata. Uploading still depends on accounts, repositories, release workflows, and provider requirements.

### When Multiple Licenses Exist

A POM permits multiple `license` elements, yet that **does not itself clarify** whether the project is dual-licensed, allows choosing either license, or has code sections under differing terms. If a project has multiple licenses, the LICENSE documentation and release policy must explicitly describe scope and choice; merely adding multiple XML tags is insufficient.

## 5. `<developers>` and `<contributors>` Fields: Who Maintains the Project?

`<developers>` describes people who develop and maintain the project. An entry can contain the following details:

~~~xml
<developers>
    <developer>
        <id>maintainer-one</id>
        <name>Example Maintainer</name>
        <email>maintainer@example.org</email>
        <organization>Example Team</organization>
        <organizationUrl>https://example.org</organizationUrl>
        <roles>
            <role>maintainer</role>
            <role>developer</role>
        </roles>
        <timezone>+7</timezone>
    </developer>
</developers>
~~~

The snippet above is an **illustrative XML fragment** that can replace the corresponding `<developers>` block in the full POM. Meaning:

- `id`: developer identifier within project metadata; not a login token or Maven Central account.
- `name` and `email`: name and contact address that may be publicly visible in the distributed POM. Use details approved for public release.
- `organization` / `organizationUrl`: the entity the developer is affiliated with; does not necessarily match project-level `<organization>` in every case.
- `roles`: list of roles describing responsibilities, such as `maintainer`, `developer`. Maven does not grant Git access, deploy permissions, or CI authorization based on these `role` strings.
- `timezone`: developer's timezone info; forms like `+7` are offset examples. Optional if not useful.
- `properties`: extensible key/value metadata used by specific tools; avoid misusing it to store private data.

If a team has multiple maintainers, add multiple `<developer>` entries inside `<developers>`. Use real info, and do not automatically list all committers if they have not consented to publishing their contact details.

`<contributors>` can also describe people who contributed without holding primary developer roles. `contributor` entries have fields like `name`, `email`, `url`, `organization`, `roles`; the structure is similar though it need not mirror the maintainer list. `developers` and `contributors` metadata do not replace Git history, maintenance policies, or CODEOWNERS.

### Distinguishing Developers, Organization, and Publishing Accounts

- **`<developers>`:** who develops/maintains the project.
- **`<organization>`:** the organization/team behind the project.
- **Repository publishing account:** the person or machine authorized to publish in the actual repository system; this permission is authenticated at the repository service and CI, **not inferred from `developers`**.

For example, a library may have three maintainers belonging to one organization, while uploads are performed by a CI pipeline granted a dedicated token. Never place tokens, signing keys, or passwords into POM metadata.

## 6. `<scm>` Field: Links and Connections to Source Code

`SCM` stands for Software Configuration Management, typically a source control system like Git. In a POM:

~~~xml
<scm>
    <connection>scm:git:https://git.example.org/team/pom-metadata-demo.git</connection>
    <developerConnection>scm:git:ssh://git@git.example.org/team/pom-metadata-demo.git</developerConnection>
    <tag>HEAD</tag>
    <url>https://git.example.org/team/pom-metadata-demo</url>
</scm>
~~~

| Field | What Is It Used For? |
| --- | --- |
| `connection` | SCM connection method for source access, semantically a read connection. |
| `developerConnection` | SCM connection method for development/writable operations if the user has permissions. |
| `tag` | SCM branch/tag/reference of this project version; `HEAD` is commonly used during development. For releases, set the exact release commit tag per team workflow. |
| `url` | Browser-viewable source code page for users visiting the repository. |

SCM connections use the convention:

~~~text
scm:<provider>:<provider-specific-connection>
~~~

With Git, `provider` is `git` and the remainder can be an HTTPS/SSH URL suited to the source control host. The `connection` line in the example only describes the HTTPS fetch address; `developerConnection` describes SSH. **The Git/SSH/token system itself determines who can write**, not the XML tag names.

Do not confuse `scm.url` with `project.url`. They can point to the same page when the project homepage is its repository, yet semantically:

- `project.url` is the overview/homepage of **the project**.
- `scm.url` is the page to browse **the source code**.
- `scm.connection` and `scm.developerConnection` are **SCM connection strings** plugins can use, not simply web links.

The `scm:git:...` format is not a URL to paste directly into a browser. If a Maven SCM/release plugin needs to checkout, tag, or commit, it can read these fields; you still must properly configure tools, credentials, and access rights.

### `<tag>` Value Across the Release Cycle

While developing `0.1.0-SNAPSHOT`, `HEAD` is a common example. After releasing `0.1.0` at the commit corresponding to tag `v0.1.0`, metadata for the **release build** should link to the exact tag so consumers can trace the artifact's source. Tag names can follow other conventions, but must match the actual tag.

Changing `<tag>HEAD</tag>` to `<tag>v0.1.0</tag>` in the POM **does not create a Git tag**. Conversely, creating a Git tag in the repository does not automatically update every published POM. If using the Maven Release Plugin or a custom release pipeline, inspect exactly how that workflow synchronizes versions and tags.

## 7. Additional Project Information Fields

In a full POM, you can add fields so users can find information more easily.

### `name`, `description`, `url`, and `inceptionYear`

~~~xml
<name>POM Metadata Demo</name>
<description>Java example for Maven publishing metadata.</description>
<url>https://git.example.org/team/pom-metadata-demo</url>
<inceptionYear>2026</inceptionYear>
~~~

- `name` is the human-readable name; distinct from `artifactId` which is part of coordinates.
- `description` is a brief summary that should clarify what purpose the artifact serves rather than merely repeating its name.
- `url` is the official homepage/docs, which can be the Git page if the project has no separate website.
- `inceptionYear` is the year the project started, not the release version.

These are metadata; they do not speed up Java compilation or automatically publish artifacts. If a description contains XML special characters such as `&`, write `&amp;`; Unicode characters are allowed when the XML file is saved in UTF-8 as declared.

### `organization`

~~~xml
<organization>
    <name>Example Team</name>
    <url>https://example.org</url>
</organization>
~~~

Organization info tells users which entity stands behind the project. It is not legal proof of namespace ownership or control over a repository server.

### `issueManagement` and `ciManagement`

Example of **additional configuration fragments at the `project` level** (siblings of `scm`, not placed inside `scm`):

~~~xml
<issueManagement>
    <system>Issue Tracker</system>
    <url>https://git.example.org/team/pom-metadata-demo/issues</url>
</issueManagement>

<ciManagement>
    <system>CI Pipeline</system>
    <url>https://git.example.org/team/pom-metadata-demo/pipelines</url>
</ciManagement>
~~~

`issueManagement` describes where bugs, proposals, or change requests are tracked. `ciManagement` describes the continuous integration system. These are links/metadata; they do not automatically create tickets, trigger CI jobs, or configure webhooks.

A POM also has `<mailingLists>` to publish discussion channels and `<contributors>` to credit contributors. Only add fields if the project has real, maintained channels/details. A POM with inaccurate metadata makes finding support harder than omitting optional fields.

## 8. `distributionManagement` Specifies the Upload Target on Deploy

Fields like `licenses`, `developers`, and `scm` help satisfy metadata requirements, yet **they do not tell Maven which repository receives builds**. For a workflow using Maven's traditional `deploy` phase, the target configuration is usually placed in `<distributionManagement>`.

Example of an **optional configuration fragment** placed directly under `<project>`, not inside `<build>`; `maven.example.org` URLs are solely for explanation:

~~~xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <name>Example Release Repository</name>
        <url>https://maven.example.org/releases</url>
    </repository>
    <snapshotRepository>
        <id>company-snapshots</id>
        <name>Example Snapshot Repository</name>
        <url>https://maven.example.org/snapshots</url>
    </snapshotRepository>
</distributionManagement>
~~~

Meaning:

- `repository`: target for **release versions** under the normal Maven deploy mechanism.
- `snapshotRepository`: target for **`-SNAPSHOT` versions** when supported by repository configuration. If no separate snapshot repository is declared, target selection behavior depends on existing deploy/repository settings.
- `id`: repository identifier; important when Maven looks up matching credentials in the `<servers>` section of `settings.xml`.
- `url`: actual upload endpoint provided by the repository operator. The download URL for consumers can differ from the upload endpoint.
- `name`: descriptive label aiding readability; has no authorization function.

A practical setup typically uses `~/.m2/settings.xml` for the user running Maven or a dedicated CI settings file to declare server credentials. **`server.id` must match the `repository.id` or `snapshotRepository.id` being used**; in many cases tokens, certificates, namespace permissions, transport, and repository manager settings are also needed. Do not commit passwords/tokens into `pom.xml` or a `settings.xml` checked into Git. Use a secret store and proper CI authorization mechanisms.

### Distinguishing `repositories` from `distributionManagement`

Both sections contain repository URLs, yet their purposes differ:

| Configuration | Data Flow Direction | When Does It Take Effect? |
| --- | --- | --- |
| `<repositories>` | Maven **downloads** project dependencies for building. | During dependency resolution. |
| `<pluginRepositories>` | Maven **downloads** plugins and plugin dependencies. | When resolving build plugins. |
| `<distributionManagement><repository>` | Maven **uploads** artifacts built by the project. | When running deploy via the corresponding mechanism. |
| `<distributionManagement><snapshotRepository>` | Maven **uploads** snapshots. | When deploying snapshot versions with that config. |

Adding a `<repository>` into `<repositories>` does not mean Maven will upload build outputs there. To upload, an explicit publish/deploy workflow is required.

## 9. Related Maven Commands: Validation and Publishing

First, validate the POM without publishing:

~~~bash
mvn validate
mvn clean package
~~~

- `validate` checks basic model/build conditions, such as whether the POM can be read and required project initialization info is present. It **does not verify** whether the license is legally valid, whether SCM URLs exist, whether you own the namespace, or whether Maven Central criteria are met.
- `package` produces the artifact per packaging type, e.g., `target/pom-metadata-demo-0.1.0-SNAPSHOT.jar`. Neither command sends artifacts to a remote repository.

To inspect the effective POM configuration after parent inheritance, profiles, and Maven Help Plugin defaults:

~~~bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
~~~

Open `target/effective-pom.xml` and look for `licenses`, `developers`, `scm`, `distributionManagement`. The output may include values inherited from a parent POM or declared in profiles. **Do not treat a field appearing in the effective POM as proof that actual URLs and access rights are valid.** Maven Help Plugin may need to be downloaded on the first run if not cached.

To query a specific value via Help Plugin:

~~~bash
mvn help:evaluate -Dexpression=project.version -q -DforceStdout
~~~

With the sample POM, the expected configured value is `0.1.0-SNAPSHOT`. Depending on plugin versions and dependency download state, the terminal may print additional messages; this result inspects the project model, not publishing permissions.

### Distinguishing Three Artifact Storage Levels

| Command | Operation Scope | Expected Outcome |
| --- | --- | --- |
| `mvn package` | Builds and packages inside the workspace. | Creates JAR in `target/`. |
| `mvn install` | Runs preceding phases and installs artifact into Maven's **local repository**. | Other Maven projects in the same environment can reference the coordinates from the local cache. |
| `mvn deploy` | Runs preceding phases and attempts to send artifact/POM to a **remote repository** per configured plugins/workflows. | Performs network operations and requires valid endpoints, auth, permissions, format, and repository policies. |

**Do not run `mvn deploy` on a learning POM containing fake URLs.** Only when a real publishing environment and authorization are in place should the release team configure real targets, credentials, and version policies and execute that operation.

Some publishing systems, notably Maven Central via **Sonatype Central Portal**, use dedicated publisher plugins/workflows rather than solely a standard `distributionManagement` block. Thus, do not assume adding a URL suffices to publish to Maven Central: follow the current instructions of the specific service used.

## 10. Metadata When Preparing to Publish to Maven Central

Public Maven repositories generally require sufficient metadata so users can locate source code, licenses, maintainers, and the project page. For Maven Central, check the current requirements from Sonatype Central Portal prior to release. Commonly required items include:

1. **Valid coordinates:** unique `groupId`, `artifactId`, `version` under a controlled namespace; do not use `com.example` from tutorials for publishing.
2. **Human-readable info:** real `name`, `description`, and `url`.
3. **License:** `licenses` accurately describing the licensing rights of the artifact itself, along with relevant license texts/notices.
4. **Maintainers:** `developers` with contact details suitable for public disclosure.
5. **Source traceability:** `scm` pointing to source code or providing valid source management info per repository policy.
6. **Supplementary artifacts:** depending on service requirements, source JAR, Javadoc JAR, digital signatures, and corresponding metadata/checksums may be required.
7. **Publishing permissions and workflow:** verifying namespace, setting up credentials/tokens, configuring publisher plugins, and executing the service's validation/release steps.

Plugin availability, signature policies, and bundle requirements change per provider. Therefore, the items above form an **awareness checklist**, not a POM guaranteed to self-publish. Official docs to consult:

- Maven POM Reference: https://maven.apache.org/pom.html
- Sonatype Central Portal — Requirements: https://central.sonatype.org/publish/requirements/
- Sonatype Central Portal — Publishing By Using Maven: https://central.sonatype.org/publish/publish-portal-maven/

In particular, `-SNAPSHOT` indicates a development branch; many public release repositories only accept **stable releases** and forbid overwriting already-published version contents. A real release workflow must finalize versions and tag sources before publishing, rather than treating `mvn deploy` as a harmless experiment.

## 11. Parent POM, Multi-Module, and Source of Truth for Metadata

In a Maven project with a parent POM, fields like `name`/`description`, `url`, `licenses`, `developers`, or `scm` may have inherited values or be adjusted by Maven based on parent–child relationships. Therefore:

- For a shared license/organization, the **parent POM** is often a sensible place for shared metadata if every module adheres to it.
- For modules with a different website, license, or maintainer, declare appropriately scoped metadata in the child POM and verify the effective POM.
- For `scm`, paths or links to child modules may be transformed by inheritance rules; do not assume the repository browser link automatically points to the module's exact commit.
- When publishing multiple artifacts, inspect the **final POM accompanying each artifact**, not just the parent POM in the repository.

For example, suppose a `parent` has Apache-2.0 metadata while one module includes third-party resources under a different license: inheriting the `licenses` tag does not automatically resolve the legal requirements of those resources. You must review the actual distribution scope.

## 12. Common Errors and Misconceptions

| Symptom or Wrong Inference | Cause / Correct Understanding | How to Check |
| --- | --- | --- |
| `mvn validate` passes, so publishing will definitely succeed | `validate` does not verify all target repository rules or legal validity of metadata. | Check repository requirements, namespace, and license; run publisher-specific checks. |
| `<modelVersion>4.0.0</modelVersion>` means Maven 4 | This is the **POM model** version, not the Maven CLI release. | `mvn --version` to see the active Maven runtime. |
| Adding `<licenses>` legally licenses every file | Metadata is a declaration; authorship, LICENSE files, and dependencies must still be reviewed. | Cross-check LICENSE, NOTICE, and source ownership. |
| Dependency licenses are listed inside the project's `<licenses>` | `licenses` describes the license applying directly to this artifact. | Audit dependency license reports separately. |
| `<developer><id>...` grants deploy permissions | `developer.id` is a metadata identifier, not an auth account. | Check repository permissions, IAM, and token configs outside the POM. |
| `scm.url` means a Git remote is configured | The URL in the POM only describes the repository; Git remote is a separate Git setting. | `git remote -v` in the local repository if needed; do not alter Git just for metadata. |
| `scm.tag=HEAD` means the release was tagged | `HEAD` does not create a tag and does not prove the release's source commit. | Verify actual Git tag/commit, release POM version, and pipeline. |
| `distributionManagement` is where Maven downloads dependencies | That is deploy configuration; dependency resolution uses `repositories`/other sources. | Check both config branches and download/upload logs. |
| `mvn package` finished, yet artifact is missing on Maven Central | `package` only builds artifacts locally. | Check `target/` and an authorized publish workflow. |
| Deploy URL exists, yet `mvn deploy` fails with 401/403 | Server requires credentials or user lacks permission. | Match `repository.id` with `settings.xml` and actual permissions; do not expose secrets in logs/shared files. |
| "repository not found"/404 error on deploy | Wrong target URL, release/snapshot mismatch, or wrong plugin/publisher config. | Verify official upload endpoint and version before retrying. |
| POM contains unescaped XML `&` | `&` is an XML special character; causes parse error. | Use `&amp;` when displaying an ampersand in XML text. |
| Project lists `developers`, yet users cannot find support | Email or URL is unmaintained or placeholder data. | Verify and update public contact details prior to release. |

For metadata issues, a helpful diagnostic sequence is: **check XML/POM → inspect effective POM → verify actual URLs/licensing → check repository format and policies → then evaluate publish step logs**. Do not rush to change JDK or Java dependencies when the cause is publishing info.

## 13. Practice Exercise and Self-Assessment Criteria

On the `pom-metadata-demo` project:

1. Create the POM and `Demo.java` per the template; confirm `mvn clean package` succeeds and the program prints `POM metadata demo`.
2. Run `mvn help:effective-pom -Doutput=target/effective-pom.xml`. Locate each group `licenses`, `developers`, and `scm` in the output file.
3. Change `<name>` from `POM Metadata Demo` to `Metadata Learning Project`, and run `mvn validate`. Confirm the coordinates `com.example:pom-metadata-demo:0.1.0-SNAPSHOT` **do not change** with the human-readable name.
4. Add `issueManagement` and `ciManagement` metadata using the XML fragments in section 7; ensure they are direct children of `project`.
5. Try writing `<description>Build &amp; Publish Demo</description>` with valid XML syntax, then explain why `&` must be escaped.
6. Write a table describing the destination of `mvn package`, `mvn install`, and `mvn deploy`; practice only the first two commands in a learning environment, never deploying to a fake repository.
7. Assume the team prepares to release `0.1.0`: list which data must be updated (version no longer `SNAPSHOT`, exact SCM tag, real URLs/contacts, license verification, namespace rights, publisher policies).

**Self-check questions:** Why does `<licenses>` differ from `<distributionManagement>`? Does `developerConnection` grant Git write permission? Must `project.url` match `scm.url`? Does `mvn validate` guarantee acceptance into Maven Central? When do you need to inspect `effective-pom.xml` instead of reading only the current POM?

Once you can answer these questions and cross-check against the created POM, you grasp a crucial boundary: **coordinates identify the artifact; metadata aids identification and traceability; publishing configuration and authorization determine whether the artifact can actually be published**.
