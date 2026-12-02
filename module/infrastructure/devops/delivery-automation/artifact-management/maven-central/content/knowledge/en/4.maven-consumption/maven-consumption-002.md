# Understanding Central's Role in Maven Repository Configuration

## 1. How Does Maven Central Appear in the Build Workflow?

When building a JVM application or library with Apache Maven, we declare dependencies in `pom.xml`. Maven needs to find and download JARs, POMs, and indirect dependencies to have all inputs for compiling, testing, and packaging. **Maven Central** is the public artifact repository commonly used for that task.

Example of declaring a library:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.slf4j</groupId>
        <artifactId>slf4j-api</artifactId>
        <version>2.0.16</version>
    </dependency>
</dependencies>
~~~

The dependency's GAV coordinate is `org.slf4j:slf4j-api:2.0.16`. Maven uses the `groupId`, `artifactId`, and `version` components to locate the artifact file and related metadata. In a typical Maven project, you do not need to declare Central's URL because Maven already has a default repository configuration.

**Distinguish roles:** Apache Maven is the build and dependency resolution tool; Maven Central is the remote repository hosting public releases; Central Publisher Portal is the system managing the publishing workflow for library owners. Declaring a dependency to **download** an artifact is different from having permission to **publish** an artifact to Central.

This lesson belongs to the **Consuming with Maven** chapter, aiming toward using JVM libraries with clear provenance and laying the groundwork for integrating Maven, Gradle, and CI/CD across the entire Maven Central workflow.

### Objectives

After this lesson, you will be able to:

1. Distinguish the local repository, Maven Central, and internal repositories.
2. Explain why Maven normally accesses Central even when the POM has no `<repositories>`.
3. Identify the roles of the Super POM, `pom.xml`, `settings.xml`, and mirrors.
4. Distinguish dependency repositories from plugin repositories and deployment destinations.
5. Trace the path of a dependency and troubleshoot common resolution errors on a personal machine or in CI.

## 2. Repositories Involved When Maven Searches for Dependencies

| Type | Location | Role | Example |
| --- | --- | --- | --- |
| **Local repository** | On the developer's machine or CI runner | Stores downloaded artifacts; receives artifacts after `mvn install` | `~/.m2/repository` |
| **Maven Central** | Public repository server | Distributes releases of libraries and plugins | `https://repo.maven.apache.org/maven2/` |
| **Other remote repository** | Organization's or vendor's server | Distributes internal libraries, snapshots, or proxies/caches Central | `https://repo.example.org/maven/` |

Addresses using `example.org` in examples are **hypothetical** and must be replaced with real repository addresses when practicing in an organization.

### What Does the Local Repository Mean?

Suppose Maven just downloaded the `slf4j-api` library. The files can reside under:

~~~text
~/.m2/repository/
└── org/slf4j/slf4j-api/2.0.16/
    ├── slf4j-api-2.0.16.pom
    └── slf4j-api-2.0.16.jar
~~~

The path above illustrates only the main files; Maven can also store checksums, metadata, and repository tracking information. The local repository reduces network downloads, yet **is not a public repository that colleagues can automatically access**.

`mvn install` copies the project's artifact into the local repository of **the machine running the command**. If another machine needs to use that library, an appropriate remote repository or separate artifact distribution method is required. `mvn install` does not upload to Central.

### Conceptual Resolution Flow

~~~mermaid
flowchart TD
    A["POM declares dependency GAV"] --> B["Maven Resolver"]
    B --> C{"Local repository has matching copy?"}
    C -->|Yes, no update needed| D["Use cached artifact"]
    C -->|Absent or update check needed| E["Check remote repository config"]
    E --> F["Maven Central"]
    E --> G["Internal repository or mirror"]
    F --> H["Download POM/JAR/metadata"]
    G --> H
    H --> I["Save to local repository"]
    I --> J["Resolve indirect dependencies and build"]
    D --> J
~~~

This is a conceptual diagram. Maven does not necessarily call every remote repository during a single build; if a mirror is configured to replace Central, queries can go through the mirror. Update policies, cache state, and the active repository list determine exact behavior.

## 3. Where Is Central Declared by Default?

Maven uses a built-in **Super POM**, providing default settings that projects inherit. In standard Maven configurations, the Super POM defines a repository with ID `central` for downloading public release artifacts, along with configuration for plugin repositories.

You can picture the default repository configuration in abbreviated form:

~~~xml
<repositories>
    <repository>
        <id>central</id>
        <url>https://repo.maven.apache.org/maven2</url>
        <releases>
            <enabled>true</enabled>
        </releases>
        <snapshots>
            <enabled>false</enabled>
        </snapshots>
    </repository>
</repositories>
~~~

This snippet **illustrates key properties**, and is not a verbatim copy of the Super POM. `central` is the logical ID Maven uses to identify the repository; `url` is the repository's HTTP(S) address.

Thanks to this inherited configuration, a project's POM can declare only dependencies and still download from Central. Conversely, a POM not mentioning Central's URL **does not prove the project avoids the network or avoids Central**.

### Inspecting the Effective POM

In the project directory:

~~~bash
mvn help:effective-pom
~~~

This command uses the Maven Help Plugin to display the POM assembled after inheritance layers and profiles. Look for `<repositories>` and `<pluginRepositories>`. If the environment has a mirror in settings, the effective POM still does not show the entire actual network access path.

## 4. Sources of Maven Repository Configuration

| Source | Typical Location | Responsibility |
| --- | --- | --- |
| Super POM | Built into Maven | Declares default repositories and baseline configuration |
| Project POM | `pom.xml` | Dependencies, plugins, additional repositories, profiles |
| Parent POM | Inherited parent project | Shares configuration across multiple modules |
| User settings | `~/.m2/settings.xml` | Mirrors, proxies, server credentials, per-user profiles |
| Global settings | `conf/settings.xml` in Maven installation | Shared policies per installation |
| Maven parameters | CLI/CI flags | Selects settings/profiles, offline mode, update checks |

In `settings.xml`, repositories can be declared through an activated **profile**; mirrors, proxies, and login credentials belong in settings. Do not put internal repository tokens or passwords into `pom.xml` and commit them to Git.

View effective settings:

~~~bash
mvn help:effective-settings
~~~

Inspect the content before sharing command output or debug logs, as configuration details, internal addresses, or secrets may need redaction.

### Adding an Internal Release Repository

Suppose a library exists only in the organization's repository:

~~~xml
<repositories>
    <repository>
        <id>company-releases</id>
        <name>Company Releases</name>
        <url>https://repo.example.org/releases</url>
        <releases>
            <enabled>true</enabled>
        </releases>
        <snapshots>
            <enabled>false</enabled>
        </snapshots>
    </repository>
</repositories>
~~~

This configuration adds a **source for downloading dependencies**; it does not upload artifacts there. Default Central may still appear in the effective repository list, depending on inheritance, profiles, and mirrors. If a GAV exists in multiple repositories, repository ordering policies, caches, and metadata affect artifact selection; the operations team needs a consistent policy on permitted sources.

## 5. What Is a Mirror, and Why Do Enterprises Often Use One?

An organization's repository manager such as Sonatype Nexus Repository or JFrog Artifactory can act as a **proxy/cache** for Maven Central. Maven calls the company server; that server accesses and caches public releases according to configured policies.

Example in `~/.m2/settings.xml`:

~~~xml
<settings>
    <mirrors>
        <mirror>
            <id>company-mirror</id>
            <name>Company Maven Proxy</name>
            <url>https://repo.example.org/repository/maven-public/</url>
            <mirrorOf>central</mirrorOf>
        </mirror>
    </mirrors>
</settings>
~~~

`mirrorOf=central` means: queries that would go to the repository with **ID central** are redirected to the URL of `company-mirror`. Central remains the public artifact source behind the distribution mechanism if the mirror is configured to proxy to it; the Maven client may connect only to the mirror.

Notes:

- `<mirrorOf>central</mirrorOf>` targets the repository with ID `central`.
- `<mirrorOf>*</mirrorOf>` has a broader scope and can replace other repositories; use only when the mirror supplies every source the project needs.
- A mirror has its own `<id>`; if the mirror requires authentication, the corresponding server credential must use **the mirror ID**.
- A mirror **replaces the access endpoint** of matching repositories. It differs from adding a regular `<repository>` entry.

Example of the relationship between mirror ID and server in settings:

~~~xml
<settings>
    <servers>
        <server>
            <id>company-mirror</id>
            <username>build-user</username>
            <password>REPLACE_WITH_SECURE_CREDENTIAL_SOURCE</password>
        </server>
    </servers>
</settings>
~~~

This is only an illustrative template, **containing no real credentials**. Let CI inject secrets via a proper secret management system; do not commit authentication contents to source code repositories.

Mirrors help control **consumption** of artifacts. Using a mirror does not itself grant permission to publish to Maven Central.

## 6. Dependency Repositories and Plugin Repositories

Maven separates configuration for **finding dependencies** from configuration for **finding plugins**:

| Input Maven Needs to Download | Repository Declaration | Example |
| --- | --- | --- |
| Library dependencies and indirect dependencies | `<repositories>` | `org.slf4j:slf4j-api` |
| Maven plugins and plugin dependencies | `<pluginRepositories>` | `maven-compiler-plugin` |

For example, a project uses a plugin:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
        </plugin>
    </plugins>
</build>
~~~

When needing to run this plugin, Maven must resolve it from appropriate plugin repositories. In typical configurations, Central is declared by default for both dependencies and plugins. If an **internal** plugin exists only in a private repository, adding `<repositories>` may still fail to resolve the error; you must configure:

~~~xml
<pluginRepositories>
    <pluginRepository>
        <id>company-plugins</id>
        <url>https://repo.example.org/plugins</url>
        <releases>
            <enabled>true</enabled>
        </releases>
        <snapshots>
            <enabled>false</enabled>
        </snapshots>
    </pluginRepository>
</pluginRepositories>
~~~

When handling error messages, determine whether Maven is missing a dependency, a plugin, or a plugin dependency. Configuring the wrong repository group can still prevent Maven from downloading the needed files.

## 7. Releases on Central and Snapshots in Other Repositories

Maven Central is a public repository for **releases**. A version like `1.2.3-SNAPSHOT` is an in-development version and usually lives in a separately configured **snapshot repository**.

Example:

~~~xml
<repositories>
    <repository>
        <id>team-snapshots</id>
        <url>https://repo.example.org/snapshots</url>
        <releases>
            <enabled>false</enabled>
        </releases>
        <snapshots>
            <enabled>true</enabled>
            <updatePolicy>daily</updatePolicy>
        </snapshots>
    </repository>
</repositories>
~~~

Here the URL is illustrative only. The properties `releases.enabled=false` and `snapshots.enabled=true` indicate a snapshot-dedicated repository, different from default Central. A repository can store multiple timestamped builds of the same SNAPSHOT version; metadata and cache determine which build Maven uses.

Some useful commands:

~~~bash
# Force Maven to check for new snapshots and releases previously marked missing
mvn -U verify

# Use only local content already present, without accessing remote repositories
mvn -o verify
~~~

`-U` does not itself upload a new snapshot and does not turn Central into a snapshot repository. `-o` typically fails if the machine lacks dependencies or plugins needed for the build. In CI when verifying reproducible builds, pin appropriate dependency versions and manage repository configurations clearly.

## 8. Distinguishing Download Repositories from Publishing Destinations

In a POM, `<repositories>` provides the list of **where Maven searches for dependencies**. Meanwhile, `<distributionManagement>` can describe **the deployment destination** for a deploy mechanism. They serve two different purposes:

| Action | Role | Does It Make the Artifact Appear on Maven Central? |
| --- | --- | --- |
| Declaring `<dependency>` | Maven searches for the needed artifact | No |
| Declaring `<repositories>` | Adds a dependency download source | No |
| `mvn package` / `mvn verify` | Builds and tests locally or in CI | No |
| `mvn install` | Saves artifact to the local repository | No |
| `mvn deploy` | Executes deployment step per configured plugin/settings | Not guaranteed by itself; depends on target and workflow |
| Upload to Central Publisher Portal | Creates a deployment for Portal validation | Not yet; still needs validation and publishing |
| Publish release and verify download from Central | Publishes and verifies public distribution | Yes, once present in the public repository |

To put **your own JVM library** onto Maven Central, the publisher needs a verified namespace, a POM with complete metadata, the required artifact bundle (JAR, sources/Javadoc where applicable), signatures, and publishing integration via the Central Publisher Portal. Configuring Maven Central as a dependency download repository **does not grant upload permissions** to Central.

### Two Separate Data Flows

~~~mermaid
flowchart LR
    A["Consumer application"] --> B["Maven Resolver"]
    B --> C["Local cache / mirror"]
    C --> D["Maven Central: public releases"]
    E["Publisher source code"] --> F["Build, POM, sources/Javadoc, and signatures"]
    F --> G["Central Publisher Portal"]
    G --> H["Validate and Publish"]
    H --> D
~~~

On the left branch, Maven only needs to locate and download the declared version. On the publishing branch, ownership of the GAV identifier and Portal validation results determine whether the artifact is published.

## 9. Practice Consuming a Public Library via Maven

Create a Maven project with the following illustrative POM:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.demo</groupId>
    <artifactId>central-consumer</artifactId>
    <version>1.0.0-SNAPSHOT</version>

    <dependencies>
        <dependency>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-api</artifactId>
            <version>2.0.16</version>
        </dependency>
    </dependencies>
</project>
~~~

Here `com.example.demo:central-consumer:1.0.0-SNAPSHOT` is the identifier of **the project being built**, while `org.slf4j:slf4j-api:2.0.16` is the identifier of **the dependency to download**. The project carrying a SNAPSHOT suffix does not turn the consumed release library into a SNAPSHOT.

Run:

~~~bash
mvn --batch-mode --no-transfer-progress dependency:tree
mvn --batch-mode --no-transfer-progress verify
~~~

`dependency:tree` invokes the Maven Dependency Plugin to list the dependency tree. The plugin itself may also need to be downloaded from the plugin repository on the first run. `verify` executes the build lifecycle and corresponding test steps. Therefore, a Maven build can download **more artifacts than** the libraries declared directly in `<dependencies>`.

To verify:

1. Compare the GAV shown in the dependency tree against the POM configuration.
2. Locate the JAR and POM in the local repository at the path corresponding to the GAV.
3. Use `mvn help:effective-pom` and `mvn help:effective-settings` to inspect configuration sources.
4. If a mirror exists, determine whether Maven actually connects to the mirror URL or directly to Central.
5. Run application tests to confirm the dependency is suitable; Maven downloading successfully alone does not prove the API runs properly.

This exercise only consumes a public release. No namespace registration or publisher account is needed.

## 10. What Happens If Gradle Is Added to the Same System?

**Maven Central is a build-tool-independent repository.** Gradle applications can also consume those public artifacts with the configuration:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("org.slf4j:slf4j-api:2.0.16")
}
~~~

The example above uses Gradle Kotlin DSL. Maven and Gradle have **separate configuration, cache, and resolution policies**, so `~/.m2/settings.xml` cannot be taken as proof that Gradle applied the same mirror or credentials. Yet both can access the same public artifact coordinates on Central.

In mixed Maven/Gradle CI/CD, align on allowed repository sources and version policies, then configure each tool via its own mechanism.

## 11. Diagnosing Dependency and Plugin Resolution Errors

| Symptom | Common Possibility | Investigation Direction |
| --- | --- | --- |
| `Could not find artifact` | Wrong GAV, wrong version, unpublished, or repository lacks artifact | Re-check coordinate and active repositories |
| `Could not transfer artifact` | Network/proxy/mirror/TLS issue | Check connectivity and actual URLs |
| HTTP `401` or `403` | Insufficient permissions for private repository/mirror | Check server ID and credentials in settings/CI |
| Dependency downloads, plugin fails to download | `pluginRepositories` differs from `repositories` | Check repository configuration for plugins |
| `-SNAPSHOT` does not exist on Central | Central is not a snapshot repository | Use an authorized snapshot repository |
| Snapshot updated yet build uses old copy | Cache, metadata, update policy | Check snapshot timestamps, `-U`, and proxy cache |
| Personal machine works yet CI fails | Different local cache or settings | Test building in a clean environment; compare repositories/credentials |
| Maven offline fails to build | Missing required artifacts/plugins in cache | Download required dependencies while online |
| Version resolved yet functionality fails at runtime | Dependency conflict or API issue | Inspect dependency tree, selected version, and run application tests |

Useful diagnostic commands:

~~~bash
# View the resolved dependency tree
mvn dependency:tree

# View POM after inheritance and profiles
mvn help:effective-pom

# View effective settings
mvn help:effective-settings

# Check snapshot updates and releases previously recorded as missing
mvn -U verify

# Use only artifacts already in local cache
mvn -o verify

# Detailed logs for analyzing difficult errors
mvn -X verify
~~~

With `-X` and settings-inspection commands, **do not share raw logs if they still contain sensitive data**. Redact secrets, tokens, internal URLs, or information that could aid system access.

### Scenario: Personal Machine Works, CI Cannot Download Artifact from Central

Suppose the organization's CI has no direct Internet access and only has a route to an internal repository manager:

1. Confirm CI has a `settings.xml` with mirror `mirrorOf=central` pointing to the permitted repository manager.
2. Verify the repository manager actually proxies Central content or has cached the needed releases.
3. If the mirror requires authentication, verify `<server><id>` matches **the mirror ID** and CI supplied the right credentials.
4. On CI, inspect error messages and HTTP status codes to determine whether the issue is network, permissions, or GAV.
5. Once resolution succeeds, run build/tests in a clean environment to be sure the project does not accidentally rely on artifacts present only on a personal machine.

Do not fix errors by committing passwords into the POM or arbitrarily changing library versions.

## 12. Tips for Operating Maven in CI/CD

A reliable dependency consumption workflow needs to control **artifact coordinates**, **repository sources**, and **build environment** simultaneously:

- Pin specific GAVs for release builds; limit unmanaged SNAPSHOTs and version ranges/dynamic versions.
- Supply the organization's repository/mirror configuration via proper settings, test on clean runners, and avoid relying on personal caches.
- Store credentials in CI's secret management system; separate read-only accounts from accounts with publish permissions.
- Record the dependency tree, plugin versions, test results, and build metadata for incident traceability.
- Use HTTPS and trusted repository policies; where needed, verify checksums, signatures, provenance, and dependency security status.
- In a **library publishing** pipeline, add signing, upload/validate/publish via Central Publisher Portal, and verify consumption with the public GAV.

**Fixed GAVs alone do not guarantee a completely reproducible build**: JDK, plugin versions, mirror contents, OS configuration, and other inputs can also affect results.

## 13. Self-Check Questions

**1. Without declaring `<repositories>`, how can Maven still download dependencies?**

*Answer:* Maven inherits default Central from the Super POM (in standard configurations); the environment may use a mirror to redirect the connection path.

**2. Running `mvn install` on machine A, why does machine B not see the newly built artifact?**

*Answer:* `install` only adds the artifact to machine A's local repository. Machine B needs the artifact in a remote repository or an appropriate sharing mechanism.

**3. Does `mirrorOf=central` eliminate the role of Maven Central?**

*Answer:* No. It routes requests intended for repository ID `central` through the mirror. The mirror can proxy/cache Central.

**4. Can `<repositories>` completely replace `<pluginRepositories>`?**

*Answer:* No. Maven plugins have their own repository group; check the right configuration when plugins are missing.

**5. With only default Central, can every `-SNAPSHOT` be downloaded?**

*Answer:* No. A repository supporting snapshots must be configured and must actually hold the desired artifact.

**6. How do `<distributionManagement>` and `<repositories>` differ?**

*Answer:* Distribution management describes the deployment target for the deploy mechanism, whereas repositories supply sources to find/download dependencies.

**7. Can a library be considered safe merely because it appears on Maven Central?**

*Answer:* No. Appearing in a public repository does not replace evaluating license, provenance, compatibility, or dependency security.

## 14. Official References

- Apache Maven — Introduction to Repositories: https://maven.apache.org/guides/introduction/introduction-to-repositories.html
- Apache Maven — POM and Super POM: https://maven.apache.org/guides/introduction/introduction-to-the-pom.html
- Apache Maven — Settings Reference: https://maven.apache.org/settings.html
- Apache Maven — Using Mirrors for Repositories: https://maven.apache.org/guides/mini/guide-mirror-settings.html
- Apache Maven — Multiple Repositories: https://maven.apache.org/guides/mini/guide-multiple-repositories.html
- Apache Maven — Dependency Mechanism: https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html
- Sonatype Central — About the Central Repository: https://central.sonatype.org/pages/about/
- Sonatype Central — Publisher Portal Guide: https://central.sonatype.org/publish/publish-portal-guide/

**Key takeaway:** Maven Central is a source for **downloading public releases** for Maven; the Super POM typically supplies default Central configuration. The local repository caches downloaded files, while settings and mirrors can change the actual connection path. Publishing to Central is a separate workflow requiring a namespace, POM, artifacts, signatures, and acceptance by the Central Publisher Portal.
