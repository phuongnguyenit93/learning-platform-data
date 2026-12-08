# Repository Order, Content Scope, and Artifact Download Sources

When a Java project needs libraries, the build tool must know where to look for artifacts, in what order to search, and which repository is allowed to supply which types of content. A project may declare multiple repositories: an internal repository, a Maven Central proxy, a snapshot repository, a release repository, or a dedicated repository for plugins. If configuration is unclear, builds may download from the wrong source, fail to find dependencies, use stale versions, or inadvertently pull an unauthorized artifact.

Three questions must be answered when configuring repositories:

1. **Repository order:** in what order does the tool check the repositories?
2. **Content scope:** which groups, modules, versions, or artifact types is each repository allowed to provide?
3. **Artifact download source:** from which repository are metadata and actual files downloaded, and how can that source be verified?

This lesson focuses on Maven and Gradle, two common tools in the Java ecosystem. Both support multiple repositories, though how they apply order and resolve dependencies differs in important ways.

## 1. What Does a Repository Contain?

A repository is a place storing metadata and artifacts so build tools can resolve dependencies or plugins. In Maven, an artifact is typically identified by coordinates:

    groupId:artifactId:version

Example:

    org.example:payment-client:3.2.1

Maven repositories typically organize directory paths by groupId, artifactId, and version:

    org/example/payment-client/3.2.1/
      payment-client-3.2.1.pom
      payment-client-3.2.1.jar
      payment-client-3.2.1-sources.jar
      payment-client-3.2.1-javadoc.jar

Different files serve different roles:

- **POM:** metadata describing the artifact, transitive dependencies, packaging, and build information.
- **JAR:** library bytecode and resources.
- **sources JAR:** accompanying source code for reading or debugging.
- **javadoc JAR:** API documentation.
- **Repository metadata:** information supporting version resolution, especially for SNAPSHOTs and version ranges.
- **Checksums/signatures:** data supporting integrity checks or artifact verification.

A repository can hold many types of artifacts and many versions. Repository configuration rules determine whether the build tool is allowed to look up and download that content.

## 2. Common Types of Repositories

### Local Repository

The local repository resides on the developer's machine. For Maven, the default location is usually:

    ~/.m2/repository

On Windows, the path typically looks like:

    C:\Users\your-user\.m2\repository

The local repository stores downloaded dependencies, locally installed artifacts, and related metadata. Maven generally checks the local repository before downloading from remote repositories. If a matching artifact is already present and does not require an update check, Maven can use the local copy.

You can install a project artifact into the local repository with:

    mvn install

This command is useful when a module is built and needs to be consumed by another module on the same machine. Locally installed artifacts do not automatically appear on the team's shared repository.

### Remote Repository

A remote repository resides on a server and is accessed over HTTP(S), or another protocol supported by the tool. Common sources include:

- Maven Central or other public repositories.
- An organization's internal repository manager.
- Release repositories managed by a release team.
- Snapshot repositories used for in-development artifacts.
- Proxy or group repositories aggregating multiple sources.

Remote repositories are the sources a build machine contacts when an artifact is not yet available locally or needs an update check.

### Repository Managers and Group Repositories

In organizations, users typically configure a single repository manager address rather than declaring multiple public servers directly. A repository manager can act as a proxy, cache, or group/virtual repository.

For example, an internal address might aggregate:

    company-group
       |----> company-releases
       |----> company-snapshots
       +----> maven-central-proxy

Clients only need to access company-group. The repository manager determines which member repository can supply an artifact, enforces access permissions, caches files, and applies security policies.

Group repositories unify download sources and prevent individual projects from configuring many URLs. However, the order of member repositories inside a group can also affect results if the same coordinates appear in multiple places.

## 3. Repository Order in Maven

Maven can search for artifacts in the local repository and multiple remote repositories. The local repository stores artifacts on disk; remote repositories are assembled from Maven's effective configuration, including repositories declared in the POM and active profiles in settings.xml.

In the typical model, Maven uses remote repositories in the order they appear in the effective model. Repositories declared in the POM, parent POMs, profiles, and settings can be merged; therefore, to know the actual order, inspect the effective configuration rather than reading a single POM snippet in isolation.

Example declaring two repositories in a POM:

    <repositories>
        <repository>
            <id>company-releases</id>
            <url>https://repo.example.com/releases/</url>
        </repository>
        <repository>
            <id>public-proxy</id>
            <url>https://repo.example.com/maven-central/</url>
        </repository>
    </repositories>

Declaring repositories informs Maven of the sources it can use to resolve dependencies. When the same artifact exists in multiple sources, repository order and metadata can affect which source Maven uses. Do not rely on assuming Maven will always search every repository and pick the newest artifact.

For SNAPSHOT dependencies, Maven also uses metadata and update policies to decide when to check for newer deployed versions. Repository order does not replace snapshot timestamps and caching mechanisms.

### Viewing Effective Configuration

You can inspect the effective POM:

    mvn help:effective-pom

To save it to a file:

    mvn help:effective-pom -Doutput=effective-pom.xml

You can inspect effective settings:

    mvn help:effective-settings

These commands help verify which repositories are included in the effective model, active profiles, and inherited settings. When troubleshooting, also inspect the user's settings.xml and mirror configuration.

## 4. Maven Mirrors Change the Access Source

Maven supports **mirrors** in settings.xml. A mirror replaces the repository URL that Maven accesses for repositories matching the **mirrorOf** rule.

For example, an organization wants all external repository requests to go through an internal repository manager:

    <settings>
        <mirrors>
            <mirror>
                <id>company-mirror</id>
                <mirrorOf>*</mirrorOf>
                <url>https://repo.example.com/all/</url>
            </mirror>
        </mirrors>
    </settings>

With this configuration, the mirror matches all repositories, and Maven accesses the internal address instead of each original URL.

Common mirrorOf patterns:

| Pattern | Meaning |
| --- | --- |
| Wildcard * | Matches all repositories. |
| external:* | Matches external repositories, excluding localhost or file-based repositories. |
| central | Matches the repository whose id is central. |
| repo1,repo2 | Matches the repositories whose ids are listed. |
| *,!internal-repo | Matches every repository except the repository with id internal-repo. |

Maven selects one matching mirror for each repository according to matching rules; mirrors do not automatically merge multiple mirrors into a single download source. If multiple mirrors match, the configuration order in settings can affect which mirror is picked. Therefore, write clear mirror rules and avoid unpredictable overlapping configurations.

A mirror only determines the substitute endpoint. Whether the mirror serves releases, snapshots, or a specific set of groups still depends on the repository manager's configuration and policies.

## 5. Repository Order in Gradle

Gradle lets you declare multiple repositories in build scripts or dependency management configuration. For repositories declared in the same list, declaration order matters: Gradle searches for module metadata in repository order. Once a module is found in a repository, Gradle associates that module's source with the repository where it was found; subsequent artifacts for that module are downloaded from that corresponding source rather than arbitrarily switching to a different repository.

Example:

    repositories {
        maven {
            url = uri('https://repo.example.com/releases/')
        }
        mavenCentral()
    }

Gradle evaluates the internal repository first, then Maven Central. If the module is found in the first repository, Gradle uses metadata from that source.

This prevents situations where a module's metadata comes from one source while an artifact with the same coordinates is downloaded from an unrelated source. It also means repository order can affect which artifact source is chosen.

### Internal Repository First or Maven Central First?

If an organization has internal libraries, place the appropriate internal repository first and restrict its content to internal groups. Then declare public repositories for external libraries.

Example:

    repositories {
        maven {
            url = uri('https://repo.example.com/releases/')
            content {
                includeGroupByRegex('com\\.company(\\..*)?')
            }
        }
        mavenCentral()
    }

This rule states that the internal repository is used only for groups matching **com.company** and its subgroups. Other public modules are searched in Maven Central.

Do not place an unrestricted repository before Maven Central unnecessarily. Doing so can cause the internal repository to inadvertently serve public coordinates of the same name, making source governance and trustworthiness harder to control.

## 6. Repository Content Scope in Maven

In Maven, a repository can enable or disable resolving releases and snapshots. These two content types have different lifecycles.

Example:

    <repositories>
        <repository>
            <id>company-releases</id>
            <url>https://repo.example.com/releases/</url>
            <releases>
                <enabled>true</enabled>
            </releases>
            <snapshots>
                <enabled>false</enabled>
            </snapshots>
        </repository>
        <repository>
            <id>company-snapshots</id>
            <url>https://repo.example.com/snapshots/</url>
            <releases>
                <enabled>false</enabled>
            </releases>
            <snapshots>
                <enabled>true</enabled>
                <updatePolicy>always</updatePolicy>
            </snapshots>
        </repository>
    </repositories>

In this example, the release repository serves only release versions, while the snapshot repository serves only development versions. Setting updatePolicy to **always** instructs Maven to check for snapshot updates more frequently.

Enabling snapshots does not mean the repository automatically contains every snapshot. Artifacts must still be deployed to the repository and access permissions must allow downloads.

### Scoping by Group or Module

Maven can rely on a repository manager to restrict groups, paths, or artifact types served. Such policies are usually configured on the server side. In a POM, basic repository configuration focuses on the URL and release/snapshot policies; there is no general-purpose content filter in POMs equivalent to Gradle's for arbitrary groups/modules.

If you need to ensure internal dependencies are fetched exclusively from internal repositories, configure appropriate mirrors, repository managers, or server-side policies. Do not treat declaring an internal URL as sufficient to guarantee the source if the same coordinates could still be resolved from another public repository.

## 7. Repository Content Scope in Gradle

Gradle provides content filtering to restrict which modules a repository is permitted to supply.

For example, an internal repository serving only company groups:

    repositories {
        maven {
            url = uri('https://repo.example.com/releases/')
            content {
                includeGroup('com.company')
                includeGroupByRegex('com\\.company\\..*')
            }
        }
        mavenCentral()
    }

Commonly used methods:

| Method | Purpose |
| --- | --- |
| **includeGroup(group)** | Allows only the specified group. |
| **includeGroupByRegex(regex)** | Allows only groups matching the regular expression. |
| **includeModule(group, name)** | Allows only a specific module. |
| **excludeGroup(group)** | Excludes a group from the repository. |
| **excludeModule(group, name)** | Excludes a specific module from the repository. |

You can also filter by version or module attributes through content rules supported by your Gradle version. Consult the documentation for your project's Gradle version before using advanced APIs.

### Exclusive Content

When a set of modules may come exclusively from an internal repository, Gradle can use **exclusiveContent** to bind the source:

    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = 'companyRepository'
                    url = uri('https://repo.example.com/releases/')
                }
            }
            filter {
                includeGroupByRegex('com\\.company(\\..*)?')
            }
        }

        mavenCentral()
    }

Exclusive content is stronger than a regular content filter: modules matching the filter are reserved solely for the designated repository, and are not searched in other repositories within that configuration block. This helps prevent internal dependencies from being spoofed or substituted by a module with matching coordinates from another source.

## 8. Repositories for Dependencies, Plugins, and Buildscript

Not every repository in a configuration serves the same purpose. Maven and Gradle have separate configuration areas for application libraries and build plugins.

### Maven repositories and pluginRepositories

In a POM:

- **repositories** is used to resolve project dependencies.
- **pluginRepositories** is used to locate Maven plugins.

Example:

    <pluginRepositories>
        <pluginRepository>
            <id>company-plugins</id>
            <url>https://repo.example.com/maven-plugins/</url>
        </pluginRepository>
    </pluginRepositories>

Plugins are declared in build/plugins or build/pluginManagement. Adding a repository to repositories does not necessarily allow plugins to be resolved from there; pluginRepositories is the dedicated configuration for this purpose.

### Gradle pluginManagement

Gradle uses **pluginManagement.repositories** in settings.gradle or settings.gradle.kts to locate plugins declared with the plugins DSL:

    pluginManagement {
        repositories {
            gradlePluginPortal()
            maven {
                url = uri('https://repo.example.com/gradle-plugins/')
            }
        }
    }

This is the repository list for plugin resolution. It is separate from application dependency repositories.

### Gradle Dependency Repositories

Repositories for project dependencies are typically declared in build.gradle:

    repositories {
        mavenCentral()
    }

For centralized configuration, settings.gradle can use dependencyResolutionManagement:

    dependencyResolutionManagement {
        repositories {
            mavenCentral()
        }
    }

### Gradle buildscript Repositories

Plugins or libraries loaded onto the legacy buildscript classpath can use:

    buildscript {
        repositories {
            mavenCentral()
        }
        dependencies {
            classpath 'com.example:build-plugin:1.2.0'
        }
    }

Do not confuse buildscript.repositories with application dependency repositories. If a plugin is not found, inspect the exact repository configuration area corresponding to how the plugin is applied.

## 9. Artifact Download Sources: Metadata and Actual Files

When a build tool resolves a dependency, it may need to download more than one file:

1. Module metadata or POM to learn dependencies, variants, packaging, and related info.
2. The main artifact, such as a JAR.
3. Supplementary artifacts like sources JARs, javadoc JARs, or other classifiers.
4. Checksums or signatures if supported by the repository and tool.

The metadata source can influence how the tool interprets dependencies. For Maven, the POM is key metadata. For Gradle, a repository can provide Gradle Module Metadata, a Maven POM, or metadata in another supported format.

Gradle generally prioritizes metadata according to repository selection rules and metadataSources configuration. Once a module is found in a repository, Gradle binds that module to the chosen source repository. Downloading the module's artifacts follows that source.

This has security implications: do not let an untrusted repository supply metadata for an internal module and expect the artifact to be downloaded from a different trusted repository. Control metadata and artifact sources together.

## 10. Downloading Artifact Sources and Documentation

Many libraries also publish sources JARs and javadoc JARs. These files are usually not needed to run the application, but are helpful when reading code, debugging, or viewing APIs.

For example, a Maven repository may contain:

    payment-client-3.2.1.jar
    payment-client-3.2.1-sources.jar
    payment-client-3.2.1-javadoc.jar

In an IDE, developers can choose to download or attach sources and documentation for dependencies. The IDE typically instructs Maven/Gradle to resolve the corresponding classifier artifacts from the repository.

With the Maven Dependency Plugin, you can request downloading sources:

    mvn dependency:sources

This goal requests resolving sources artifacts published by repositories. Sources JARs are typically identified by the **sources** classifier, and Javadoc JARs by the **javadoc** classifier. Downloading Javadoc is usually done through IDE integration or by explicitly requesting the javadoc classifier artifact from the repository.

With Gradle, downloading sources and Javadoc for dependencies can be enabled in IDE configuration or via IDE integration. Do not add a sources JAR to the application's runtime classpath; it is an artifact meant for development and debugging.

If a repository has not published sources or javadoc, requesting those classifiers may fail to find the artifact. This does not necessarily mean the main JAR is missing.

## 11. Authentication Configuration and Protecting Download Sources

Internal repositories may require a username, password, or token. Credentials must be kept in user configuration or a CI secret store.

### Maven Server Credentials

In settings.xml:

    <servers>
        <server>
            <id>company-releases</id>
            <username>build-user</username>
            <password>token-from-secret-store</password>
        </server>
    </servers>

The **id** value must match the corresponding repository or distributionManagement id. Do not commit real passwords or tokens in a POM.

### Gradle Credentials

Example using environment variables:

    repositories {
        maven {
            url = uri('https://repo.example.com/releases/')
            credentials {
                username = System.getenv('REPO_USER')
                password = System.getenv('REPO_TOKEN')
            }
        }
    }

In CI, REPO_USER and REPO_TOKEN should be provided via secret variables. Do not write secret values directly into build.gradle, settings.gradle, or committed files.

### HTTPS and Integrity Verification

Prefer HTTPS for remote repositories to protect data in transit. Repository managers should enforce appropriate read/write permissions and policies preventing release overwrites.

Checksums detect downloaded data that does not match published values. Signatures can provide stronger authenticity guarantees if properly managed and verified. Do not disable verification simply to bypass checksum or TLS errors; investigate the artifact source, proxy, cache, or certificate configuration.

## 12. Same Coordinates Appearing in Multiple Repositories

A major risk is having the same group, artifact, and version appear in multiple repositories. If sources are uncontrolled, builds may fetch artifacts from an unintended location.

For example:

    com.company:payment-client:3.2.1

may be stored in an internal repository, yet a public repository or untrusted mirror might also serve duplicate coordinates.

In Gradle, repository order and content filters help control where modules are searched. In Maven, mirrors and repository managers help route sources; server-side policies can prevent or restrict publishing internal coordinates in inappropriate sources.

Useful safeguards:

- Reserve internal groups for internal repositories.
- Restrict internal repositories by group or module.
- Use exclusive content in Gradle when a module must come from a single source.
- Use mirrors/company repository managers in Maven to centralize download sources.
- Disallow overwriting published releases.
- Retain dependency resolution logs or info when traceability is needed.
- Verify checksums/signatures per organizational policy.

Do not rely on repository order as the sole security mechanism. Content filters, mirrors, access permissions, and repository manager policies must work together.

## 13. Diagnosing When Artifacts Are Downloaded from an Unwanted Source

When a build downloads from the wrong source or fails to find an artifact, determine:

1. Full dependency coordinates: group, name/artifact, version, and classifier.
2. Which repositories are configured in POM, settings, or build scripts.
3. Which Maven profiles or Gradle configurations are active.
4. Whether a Maven mirror replaces the original URL.
5. Whether repository order and content filters permit that source to serve the module.
6. From which repository metadata was fetched.
7. Whether the local cache holds stale metadata or artifacts.
8. Whether the repository enables the requested content type, such as releases, snapshots, plugins, or the sources classifier.
9. Whether credentials, access permissions, and TLS certificates are valid.

### Useful Maven Commands

    mvn help:effective-pom
    mvn help:effective-settings
    mvn dependency:tree
    mvn -U dependency:resolve
    mvn -X dependency:resolve

**-U** forces checking for updates according to Maven rules; **-X** enables verbose debug logging. Debug logs can contain sensitive environment details or internal URLs, so exercise care before sharing.

### Useful Gradle Commands

    ./gradlew dependencies --configuration runtimeClasspath
    ./gradlew dependencyInsight --dependency payment-client --configuration runtimeClasspath
    ./gradlew build --info

These commands help identify the selected module, version, and resolution reason. **--info** logs can provide extra details about repository and cache activity depending on the Gradle version.

### Stale Cache

Both Maven and Gradle maintain local caches. If stale artifacts or metadata are retained, results can differ from what is currently on the remote.

With Maven, you can use **-U** to request checking for snapshot updates or missing artifacts. With Gradle, you can use:

    ./gradlew build --refresh-dependencies

This option instructs Gradle to refresh cached dependency info using its mechanism. It does not guarantee re-downloading every byte of every artifact if Gradle determines contents remain valid.

Delete cache entries manually only after identifying the exact artifact or metadata causing the issue. Deleting the entire local repository slows down subsequent builds and masks actual configuration problems.

## 14. Combined Configuration Example

Suppose an organization has:

- An internal release repository for group **com.company**.
- An internal snapshot repository for in-development versions.
- Maven Central for public libraries.

With Maven, you can declare:

    <repositories>
        <repository>
            <id>company-releases</id>
            <url>https://repo.example.com/releases/</url>
            <releases>
                <enabled>true</enabled>
            </releases>
            <snapshots>
                <enabled>false</enabled>
            </snapshots>
        </repository>
        <repository>
            <id>company-snapshots</id>
            <url>https://repo.example.com/snapshots/</url>
            <releases>
                <enabled>false</enabled>
            </releases>
            <snapshots>
                <enabled>true</enabled>
                <updatePolicy>always</updatePolicy>
            </snapshots>
        </repository>
    </repositories>

Maven Central is normally declared via Maven's default Super POM configuration, though organizations can replace it with a mirror in settings.xml so all requests route through an internal proxy.

With Gradle, you can use:

    repositories {
        maven {
            name = 'companyReleases'
            url = uri('https://repo.example.com/releases/')
            content {
                includeGroupByRegex('com\\.company(\\..*)?')
            }
        }
        mavenCentral()
    }

A snapshot repository can be declared separately with an appropriate content filter if the project needs SNAPSHOT dependencies. In enterprise environments, a repository manager can combine releases, snapshots, and public proxies into a single endpoint while still maintaining clear source policies.

## 15. Principles for Designing Controllable Repositories

- Order internal and public repositories intentionally.
- Restrict repository contents using group/module filters when supported by the tool.
- Use a separate snapshot repository for development versions and a release repository for published versions.
- Separate dependency repositories from plugin repositories.
- Use mirrors or repository managers to centralize control over download sources when appropriate.
- Never allow internal coordinates to be arbitrarily served from public sources.
- Use HTTPS and securely stored credentials.
- Protect releases from being overwritten.
- Record dependency sources and versions when reproducible builds are required.
- Use dependency tree, dependencyInsight, and effective settings/POM commands to investigate issues.

Repository order determines which source is checked first. Content scope limits which modules or artifact types a source is allowed to supply. Metadata and resolution rules decide the specific artifact selected, while caches determine when remotes must be consulted again. When these pieces are configured clearly, builds become more predictable and the risk of downloading the wrong artifact drops.
