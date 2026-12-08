# name, description, url, and Descriptive Project Metadata in Maven POM

A `pom.xml` file does more than declare `groupId`, `artifactId`, `version`, dependencies, and plugins. It also states **what human-readable name the project has, what problem it solves, where its homepage is, who maintains it, what license it uses, and where to find its source code or report bugs**. These details are *project metadata*.

For a library used by others, accurate metadata helps POM readers, reporting tools, artifact repositories, and plugins understand the project without guessing its purpose from a JAR filename. The three common opening fields are `<name>`, `<description>`, and `<url>`; additional descriptive blocks such as `<licenses>`, `<developers>`, and `<scm>` expand this information when needed.

This lesson focuses on descriptive elements in Apache Maven's POM model 4.0.0, valid declaration syntax, their meaning during builds or publishing, and common mistakes in real projects.

## 1. Distinguishing Maven Coordinates from Descriptive Metadata

A Maven artifact is typically identified by coordinates `groupId:artifactId:version`, along with `packaging` and `classifier` when usage requires. Those elements help Maven resolve dependencies and choose the right artifact. Meanwhile, `name`, `description`, and `url` serve **project description and discovery**.

Example:

```xml
<groupId>org.example.library</groupId>
<artifactId>order-core</artifactId>
<version>1.2.0</version>

<name>Order Core Library</name>
<description>Java library providing order domain models.</description>
<url>https://example.org/projects/order-core</url>
```

These lines are an **illustrative snippet inside `<project>`**, not a standalone POM. In it:

| Field | Answers Question | Primary Effect |
| --- | --- | --- |
| `groupId` | Which group does the artifact belong to? | Part of artifact identity. |
| `artifactId` | What is the artifact's technical name? | Part of identity, default artifact filename. |
| `version` | Which release is being used? | Selects artifact version. |
| `name` | What do humans call the project? | Display name in reports, docs, and tools. |
| `description` | What does the project do and for whom? | Explains purpose in prose. |
| `url` | Where do users view the official page? | Link to project homepage/documentation. |

**Changing `<name>` or `<description>` does not alter dependency coordinates.** If users depend on `org.example.library:order-core:1.2.0`, changing the display name to "Order Engine" does not cause Maven to look up a different artifact. Conversely, changing `artifactId` is a significant change to artifact coordinates.

Descriptive fields do not directly govern source directories, Java version, dependency graphs, or packaging. However, plugins can use metadata to render reports, generate published POMs, or run plugin-specific workflows; do not interpret "descriptive only" as "no tool reads it".

## 2. `<name>`: Human-Readable Project Name

`<name>` is a name meant for humans. It should be clear, short enough to display cleanly on information pages, and does not need to match `artifactId`.

```xml
<artifactId>order-core</artifactId>
<name>Order Core Library</name>
```

Here:

- `order-core` is the technical identifier used in Maven coordinates.
- `Order Core Library` is the name that can appear in Maven reports or project overview pages.

A good name usually conveys **which product/library** it is and, when helpful, **its primary role**. "Order Core Library" is much clearer than a generic name like "Java Project" or an internal code string lacking context.

In a multi-module project, each module can set its own `name`, such as "Order API", "Order Domain", and "Order Persistence", while `artifactId` values are `order-api`, `order-domain`, and `order-persistence`. The display name of the aggregator/parent should also reflect its role accurately.

Note: `name` is not a Java namespace, Git repository name, or output filename. Some downstream systems may use it to build titles, yet Maven does not treat it as a dependency lookup key.

## 3. `<description>`: Describing Project Purpose

`<description>` is a **short, concrete description aligned with the actual scope** of the module. A good description helps readers distinguish this module from sibling modules in the same group.

```xml
<description>
    Provides order domain models and input validation rules
    for the e-commerce application.
</description>
```

When writing a description, address three points where appropriate:

1. **Primary function:** what does it process or provide?
2. **Boundary:** which responsibility does this module own?
3. **Target audience:** which applications, services, or libraries need it?

For example, a description more precise than "Useful Java utilities" is:

```xml
<description>Java library validating order code formats and payment statuses.</description>
```

The description does not replace a README, API docs, or installation guide. Usage instructions, input/output examples, architecture diagrams, and lengthy design decisions belong in separate documentation.

**Because POM is XML, special characters must be escaped.** For example, `&` in content must be written as `&amp;`:

```xml
<description>Validation &amp; normalization for order data.</description>
```

Writing a bare `&` inside XML content renders the file invalid. Similarly, `<` inside text must be `&lt;`. Do not embed arbitrary HTML into `description`; this metadata should still make sense as plain text in other tools.

If a multi-line description is used in XML, whitespace and line breaks may affect how tools display it. One or two concise sentences, avoiding unnecessary indentation inside the text body, are usually easiest to reuse.

## 4. `<url>`: Project Homepage, Not a Maven Repository Address

`<url>` directly beneath `<project>` indicates the **project's main website or documentation page**:

```xml
<url>https://example.org/projects/order-core</url>
```

This value should lead where users can read introductions, guides, releases, or navigate to official docs. For an open-source library, a GitHub repository page with a clear README can also serve as the project URL if that is where main information is maintained.

Do not confuse `project.url` with URLs serving other purposes:

| Position in POM | Meaning |
| --- | --- |
| `<project><url>...` | Project overview or homepage. |
| `<scm><url>...` | Page for browsing source code/version control. |
| `<issueManagement><url>...` | Issue/bug tracking system page. |
| `<ciManagement><url>...` | Pipeline or continuous integration system page. |
| `<organization><url>...` | Page of the organization owning/managing the project. |
| `<licenses><license><url>...` | License text or license info page. |
| `<distributionManagement><repository><url>...` | Artifact deployment target when using the corresponding deploy mechanism. |

Putting an artifact repository manager URL into `<project><url>` **does not configure where Maven downloads dependencies or where `mvn deploy` pushes artifacts**. Those are separate configuration mechanisms.

In XML links with query strings, `&` must still be escaped as `&amp;`, for example:

```xml
<url>https://example.org/docs?lang=vi&amp;section=overview</url>
```

`example.org` addresses in this lesson only illustrate structure. When applying in practice, replace them with real, reachable URLs aligned with the project's publication permissions.

## 5. Other Descriptive Project Metadata Groups

Beyond the three basic fields, a POM has official elements for organization, licenses, contributors, source control, and operational systems. Not every project needs to declare all of them, but any fields used must be accurate.

| Element | Description | When Useful? |
| --- | --- | --- |
| `<inceptionYear>` | Year the project started, usually four digits. | Reports, copyright info, historical docs. |
| `<organization>` | Name and website of the associated organization. | Projects with a clear owning organization. |
| `<licenses>` | One or more licenses applying to **this project**. | Libraries distributed/shared with others. |
| `<developers>` | Members directly developing and maintaining. | Publishing maintainers or maintenance team. |
| `<contributors>` | Other contributors. | Crediting collaborators. |
| `<scm>` | Source code address and how tools access version control. | Helping readers find Git or letting SCM/release plugins use it. |
| `<issueManagement>` | System for receiving and tracking issues. | Projects with an issue tracker. |
| `<ciManagement>` | CI tool or page. | Linking to build/test pipelines. |
| `<mailingLists>` | Mailing list channels supporting the project. | Community projects using mailing lists. |

### 5.1. `<organization>`

```xml
<organization>
    <name>Example Engineering</name>
    <url>https://example.org</url>
</organization>
```

The organization name here is metadata for human readers; it is not `groupId` and does not determine Java package names. Organization name or website can change without altering artifact coordinates.

### 5.2. `<licenses>`

```xml
<licenses>
    <license>
        <name>Apache-2.0</name>
        <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
        <distribution>repo</distribution>
    </license>
</licenses>
```

- `name` should be a clear license name; use common SPDX identifiers like `Apache-2.0` when applicable.
- `url` points to the license text or official information page.
- `distribution` describes the distribution method in the Maven model, typically `repo` or `manual`.

**Do not copy the Apache-2.0 declaration just because the example uses it.** Metadata must reflect the license actually applied to the source code by its owner; declaring it in the POM does not itself grant legal rights to distributed code. Likewise, do not list the licenses of all dependencies inside the project's `<licenses>`: that section describes the **project's** license, while aggregating dependency licenses is a separate task.

### 5.3. `<developers>` and `<contributors>`

```xml
<developers>
    <developer>
        <id>maintainer</id>
        <name>Example Maintainer</name>
        <email>maintainer@example.org</email>
        <roles>
            <role>maintainer</role>
            <role>developer</role>
        </roles>
    </developer>
</developers>
```

For `developers`, `id` identifies the developer within project metadata, `name` is the display name, `email` is a public contact channel if available, and `roles` describes responsibilities. `contributors` uses a similar structure to credit contributors; not every contributor needs as much detail as primary maintainers.

Do not put unauthorized personal emails, passwords, tokens, or internal data into a POM that will be publicly released. When a shared maintenance group exists, agree on how contact addresses are published.

### 5.4. `<scm>`

```xml
<scm>
    <connection>scm:git:https://git.example.org/team/order-core.git</connection>
    <developerConnection>scm:git:ssh://git@git.example.org/team/order-core.git</developerConnection>
    <url>https://git.example.org/team/order-core</url>
    <tag>HEAD</tag>
</scm>
```

- `connection` is the SCM URL tools can use to access source code, typically for read purposes.
- `developerConnection` describes the connection for users/tools with write access, if applicable.
- `url` is the web page readers open in a browser.
- `tag` denotes the SCM branch/tag/reference for this project version; `HEAD` is commonly used when no specific release tag is set yet.

The `scm:git:...` syntax follows Maven SCM conventions; it differs from the project's HTTP URL. A release may require an exact tag/commit per release procedures. `scm` information is metadata and does not automatically clone the repository on every Maven build.

### 5.5. `<issueManagement>` and `<ciManagement>`

```xml
<issueManagement>
    <system>GitHub Issues</system>
    <url>https://github.com/example/order-core/issues</url>
</issueManagement>

<ciManagement>
    <system>GitHub Actions</system>
    <url>https://github.com/example/order-core/actions</url>
</ciManagement>
```

These two blocks describe **where issues are tracked** and **where CI is viewed**. Only add systems the project actually uses. Writing a pipeline URL in the POM does not mean the pipeline is configured or passing; the CI system still manages the pipeline.

## 6. Standalone `pom.xml` Example with Valid Metadata

Below is a **structurally valid XML** sample POM for a hypothetical Java library. The project follows Maven model 4.0.0, with coordinates, display name, description, URL, organization, license, maintainer, and source control. `example.org` URLs and simulated identities are purely for learning.

File: `pom.xml` at the project root.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.training</groupId>
    <artifactId>order-metadata-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <name>Order Metadata Demo</name>
    <description>Demo library illustrating Maven project metadata.</description>
    <url>https://example.org/projects/order-metadata-demo</url>
    <inceptionYear>2026</inceptionYear>

    <organization>
        <name>Example Engineering</name>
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
            <id>demo-maintainer</id>
            <name>Example Maintainer</name>
            <email>maintainer@example.org</email>
            <roles>
                <role>maintainer</role>
            </roles>
        </developer>
    </developers>

    <scm>
        <connection>scm:git:https://git.example.org/team/order-metadata-demo.git</connection>
        <developerConnection>scm:git:ssh://git@git.example.org/team/order-metadata-demo.git</developerConnection>
        <url>https://git.example.org/team/order-metadata-demo</url>
        <tag>HEAD</tag>
    </scm>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

This POM can be read and processed by Maven when the environment has compatible Java/Maven and can download plugins if uncached. You can run `mvn validate` to verify Maven loads the project model; `mvn package` executes the packaging lifecycle. Without source code in `src/main/java`, the generated JAR will contain no application classes; metadata does not generate Java code. There is no need to create Java classes merely to inspect descriptive fields.

Simulated addresses and identities in the example must be replaced with real information **before publishing**. In particular, the license listed in the POM must reflect the project's actual licensing choice.

## 7. How Does Maven Read and Display Metadata?

Plugins, reporting systems, and publishing tools can access `project.name`, `project.description`, `project.url`, and corresponding properties after Maven builds the project model.

### 7.1. Inspecting a Property with Maven Help Plugin

In the directory containing the POM, run:

```bash
mvn help:evaluate -Dexpression=project.name -q -DforceStdout
```

With the POM in section 6, the evaluated result of `project.name` is:

```text
Order Metadata Demo
```

Similarly, you can check:

```bash
mvn help:evaluate -Dexpression=project.description -q -DforceStdout
mvn help:evaluate -Dexpression=project.url -q -DforceStdout
mvn help:evaluate -Dexpression=project.groupId -q -DforceStdout
mvn help:evaluate -Dexpression=project.artifactId -q -DforceStdout
mvn help:evaluate -Dexpression=project.version -q -DforceStdout
```

Meaning: `-Dexpression=...` picks a Maven model expression; `-q` suppresses logs; `-DforceStdout` instructs the goal to print the value to stdout in quiet mode. Maven Help Plugin may need to be downloaded from a repository if not cached yet. Environment configs, profiles, plugin versions, and execution progress may produce additional messages; the value to check is the evaluated content.

### 7.2. Viewing the Effective POM

```bash
mvn help:effective-pom
```

This command prints the POM after Maven processes configuration, inheritance, and relevant defaults. It is useful when a metadata field appears even though you did not write it directly in a child POM, or when a URL value differs from expectations. You can redirect output to a file for comparison, e.g.:

```bash
mvn help:effective-pom -Doutput=effective-pom.xml
```

`effective-pom.xml` is an inspection output, not a source file to carelessly replace `pom.xml`. Depending on plugin versions and active profiles, the effective model can differ. If your real build runs with `-f path/to/pom.xml`, use the same `-f` flag when inspecting.

### 7.3. Where Can Metadata Appear?

- **Maven website documentation:** Maven Site and reporting plugins can use description, organization, developers, licenses, and SCM info to generate content.
- **Project Info Reports Plugin:** generates overview, licenses, team, SCM, issue management, CI management, and many other reports if configured/enabled.
- **POM distributed alongside the artifact:** artifact repository users can view the coordinates and metadata declared in the published POM.
- **Release plugins or SCM tools:** can read `scm` and supplementary fields to run configured workflows.

**Maven does not automatically create a website, release, issue tracker, or CI simply because metadata exists.** To generate reports or deploy artifacts, you must configure and run the appropriate goals/plugins. For instance, normal `mvn package` is not equivalent to `mvn site` or `mvn deploy`.

## 8. Metadata in Parent POMs and Multi-Module Projects

Suppose a repository has a parent POM and two modules:

```text
shop/
├── pom.xml                <- parent/aggregator
├── order-api/
│   └── pom.xml
└── order-core/
    └── pom.xml
```

The parent can declare shared metadata such as organization, licenses, and SCM. Child POMs declare `<parent>` to inherit. Example of the relevant section in the parent:

```xml
<groupId>org.example.shop</groupId>
<artifactId>shop-parent</artifactId>
<version>1.0.0</version>
<packaging>pom</packaging>

<organization>
    <name>Example Shop Team</name>
    <url>https://example.org/shop</url>
</organization>

<licenses>
    <license>
        <name>Apache-2.0</name>
        <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
    </license>
</licenses>

<modules>
    <module>order-api</module>
    <module>order-core</module>
</modules>
```

This is an **illustrative snippet placed inside `<project>` of the parent**, not a complete POM file.

A child POM can set its own name and description:

```xml
<parent>
    <groupId>org.example.shop</groupId>
    <artifactId>shop-parent</artifactId>
    <version>1.0.0</version>
    <relativePath>../pom.xml</relativePath>
</parent>

<artifactId>order-api</artifactId>
<name>Shop Order API</name>
<description>Module providing HTTP API for order features.</description>
<url>https://example.org/shop/order-api</url>
```

Key takeaways:

1. `<modules>` in the parent POM establishes **aggregation** (participating in the reactor); `<parent>` in the child POM establishes **inheritance** (inheriting configuration). These two relationships are not synonymous.
2. Many descriptive fields (e.g., organization, licenses, scm, developers) can be inherited per Maven rules. Effective values also depend on configuration and model interpolation/adjustment rules.
3. A module's `url` or SCM info can be derived/adjusted from the parent according to Maven rules; **do not guess the final URL merely by looking at the parent**. Check `help:effective-pom` and verify actual links.
4. Each module still needs a sufficiently specific `name` and `description` so users can tell them apart. Avoid reusing the exact same generic description if modules serve different purposes.
5. If a module has a different license from the parent, declare metadata reflecting reality; do not assume all modules share the same license when that is false.

When designing metadata for a monorepo, standardize truly shared fields in the parent while letting each module describe its own purpose. This reduces duplication and avoids publishing inaccurate responsibilities or websites.

## 9. Metadata and Artifact Publishing

When a library is published to a Maven repository, downloaders can usually access the POM corresponding to the artifact. Metadata in the POM helps users and tools discover **origin, license, maintainers, and where to report issues**.

However, distinguish the following:

- `<project><url>` introduces the project; it **does not** specify the publishing repository.
- `<licenses>` describes the license; it **does not** replace license text, legal processes, or license audits.
- `<scm>` indicates the source code; it **does not** prove that source was built from the exact tag unless the release pipeline enforces it.
- `<developers>` describes maintainers; it **does not** grant artifact upload permissions.
- `<distributionManagement>` and corresponding deploy tooling/methods handle publishing; repositories may enforce additional verification requirements.

Some artifact repositories enforce metadata validation rules when publishing libraries. Specific rules depend on the repository and can evolve, so check current policies of the target repository. Internal application projects can choose an appropriate level of metadata, yet should still provide at least a name, description, and a reliable documentation link.

For shared libraries, lacking `name` or `description` makes discovery harder even when dependencies resolve normally; broken URLs or inaccurate license info can cause confusion when users evaluate the library's suitability.

## 10. Principles for Writing Quality Metadata

**Display name (`name`):** use a name reflecting the module that reads naturally; avoid cryptic technical names for consumers. For instance, `<name>Order Validation Core</name>` is clearer than `<name>backend-lib-2</name>`.

**Description (`description`):** one or two sentences stating the core functionality without overblown marketing. For example, "Validates and normalizes order data before persisting to the database" is better than "Best framework for every project".

**URL (`url`):** point to a maintained project resource, avoiding unrelated personal pages or internal links when the POM is publicly released.

**Organization, maintainers, and license:** provide only information permitted for public disclosure; use accurate names and licenses. If a repository mandates specific metadata, add it per that policy.

**Operational info (`scm`, `issueManagement`, `ciManagement`):** keep the three roles distinct. A Git repository URL does not substitute for an issue tracker page or CI info.

**Consistency:** keep metadata synchronized with README, repository, releases, and parent POM. After renaming a repo, switching issue trackers, or changing websites, update the POM because stale links can get published to many consumers.

## 11. Common Mistakes

### Mistake 1: Confusing `name` with `artifactId`

Changing `<name>` and expecting consumers to update dependency coordinates. Technical names still come from `groupId:artifactId:version`. Renaming an artifact requires assessing impacts on consumers and the release process.

### Mistake 2: Treating `description` as a Place for README

Putting pages of tutorials, long HTML, or build notes inside `description`. This metadata should be brief and readable as plain text; learning guides, API references, and detailed instructions belong in README/docs.

### Mistake 3: Writing Invalid XML

Invalid example:

```xml
<description>Fast & simple</description>
```

Valid example:

```xml
<description>Fast &amp; simple</description>
```

The `&` character must be encoded. Use an XML-aware editor and run `mvn validate` to catch POM syntax errors.

### Mistake 4: Putting a URL in the Wrong Field

Entering a Maven repository URL into `<project><url>` and expecting Maven to download dependencies from it. Configuring dependency downloads requires repository/mirror configuration; configuring artifact deployment targets requires appropriate publish configuration.

### Mistake 5: Listing a License That Does Not Match the Source Code

Copying `Apache-2.0` from an example when the project has not actually been licensed under the Apache License. Only declare the license genuinely applied to the project and verify with the owner when needed.

### Mistake 6: Parent Metadata Misapplied to Every Module

Every module inherits a shared description or URL even though each module has a distinct purpose and page. Inspect the effective POM and write module-specific metadata in child POMs.

### Mistake 7: Storing Secrets in Metadata

Writing access tokens in `scm`, `url`, `developers`, or other public values. The POM can be shared and published alongside the artifact; secrets should be managed by CI or secure environments.

### Mistake 8: Believing Metadata Activates Integrations Automatically

Declaring `<ciManagement>` does not create a pipeline, `<issueManagement>` does not create an issue tracker, and `<scm>` does not automatically perform releases. Those integrations require dedicated tools and configuration.

## 12. Comprehension Self-Check

**Question 1.** Changing `<name>Order Domain</name>` to `<name>Order Core</name>` in the POM while keeping `groupId`, `artifactId`, `version` unchanged. Do consumers' dependency coordinates change?

**Answer:** No. `name` changes the display name, whereas coordinates are determined by the technical fields.

**Question 2.** Where should one put the Git source repository link, and where should one put the project overview link?

**Answer:** Use `<scm><url>...` for source code and `<project><url>...` for the project homepage/documentation. Both URLs may point to the repository page if that truly is the main overview site, yet the two elements have distinct roles.

**Question 3.** Should `<licenses>` in a POM contain the license of the module itself or all dependent libraries?

**Answer:** Primarily the license applying to the project itself. Aggregating dependency licenses is a separate dependency auditing concern.

**Question 4.** A child POM lacks `<organization>`, yet the effective POM still shows organization. What explains this?

**Answer:** The child POM may inherit metadata from a parent. Use `mvn help:effective-pom` to determine active values and inspect the inheritance chain.

**Question 5.** A public repository requires a valid project website and SCM address, yet the POM still contains `https://example.org/...` from a tutorial. What should be done?

**Answer:** Replace them with the real website/source repository, verify public accessibility for readers, and validate related fields before publishing. Do not treat illustrative URLs as release data.

## References

- [Apache Maven – POM Reference](https://maven.apache.org/pom.html): elements `name`, `description`, `url`, `organization`, `licenses`, `developers`, `scm`, `issueManagement`, and other metadata groups.
- [Apache Maven – Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): POM model, parent, inheritance, and effective POM.
- [Apache Maven – POM Code Conventions](https://maven.apache.org/developers/conventions/code.html): recommended element ordering when organizing `pom.xml`.
- [Apache Maven – SCM URLs](https://maven.apache.org/pom-scm-urls.html): `scm:git:...` syntax and SCM connection types.
- [Apache Maven – Project Info Reports Plugin](https://maven.apache.org/plugins/maven-project-info-reports-plugin/): reports built from project metadata.
- [Apache Maven – Help Plugin: evaluate](https://maven.apache.org/plugins/maven-help-plugin/evaluate-mojo.html) and [effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): how to inspect metadata values after Maven processing.
