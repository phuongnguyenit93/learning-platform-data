# Distinguishing repositories, pluginRepositories, and distributionManagement

## 1. Three Configurations, Three Different Questions

In a Maven project, a command like `mvn package` may need to download application libraries, download plugins used for compiling/packaging, and produce artifacts for later use. If the project also publishes a library to a remote repository, Maven needs to know **the address receiving the release**. These three needs correspond to three easily confused configurations:

| POM Element | Question Answered | Primary Effect |
| --- | --- | --- |
| `<repositories>` | **Where to download project dependencies?** | Specifies remote repositories to resolve dependencies and metadata of libraries the project uses. |
| `<pluginRepositories>` | **Where to download Maven build plugins?** | Specifies remote repositories to resolve Maven plugins and artifacts serving those plugins. |
| `<distributionManagement>` | **Where to publish built artifacts?** | Supplies the deployment destination for compatible publishing tools, typically the Maven Deploy Plugin. |

**The first two elements serve the download direction (*consumption*); the third element serves the upload direction (*publication*).** All three can contain similar-looking URLs, yet their meanings differ because Maven uses them for different tasks.

In the Maven Central module, accurately distinguishing these elements helps learners declare dependencies by GAV, prepare POMs, handle build plugins, and configure CI/CD to publish JVM libraries without mixing up where to **read** and where to **write**.

### Illustrating the Flows

```mermaid
flowchart LR
    P["Maven project / pom.xml"]
    R["repositories"]
    PR["pluginRepositories"]
    DM["distributionManagement"]
    C["Dependency repository (e.g., Maven Central)"]
    PL["Maven plugin repository"]
    DEST["Release destination repository"]
    P -->|"resolve dependency"| R
    R -->|"download POM/JAR"| C
    P -->|"resolve build plugin"| PR
    PR -->|"download plugin"| PL
    P -->|"mvn deploy or compatible publish workflow"| DM
    DM -->|"upload artifact"| DEST
```

The diagram illustrates data directions conceptually. In practice, Maven also uses the local repository, `settings.xml` configuration, parent POMs, the Super POM, and mirrors when determining effective remote repositories.

## 2. `repositories`: Source for Downloading Project Dependencies

### 2.1. Where Are Dependencies Resolved From?

Suppose an application declares:

```xml
<dependencies>
  <dependency>
    <groupId>org.slf4j</groupId>
    <artifactId>slf4j-api</artifactId>
    <version>2.0.16</version>
  </dependency>
</dependencies>
```

Maven uses the coordinate `org.slf4j:slf4j-api:2.0.16` to locate the corresponding POM and JAR, then reads the POM to process transitive dependencies if any. The remote repositories used for this process are determined through the effective repository configuration.

In a typical Maven project, **Maven Central is already defined by default via the Super POM**. Thus, when a public library is available on Maven Central, declaring the dependency alone is usually enough; there is no need to copy Central's repository configuration into every `pom.xml`.

If the project uses libraries in a private company repository, the POM can declare additionally:

```xml
<repositories>
  <repository>
    <id>company-releases</id>
    <name>Company release repository</name>
    <url>https://repo.example.org/repository/maven-releases/</url>
    <releases>
      <enabled>true</enabled>
    </releases>
    <snapshots>
      <enabled>false</enabled>
    </snapshots>
  </repository>
</repositories>
```

The URL `https://repo.example.org/...` here is only an illustrative address; replace it with the actual endpoint when implementing. `<id>` is the repository identifier in Maven configuration, not the library's `groupId`.

The `<releases>` and `<snapshots>` branches specify whether the repository is considered for each version type. Enabling both on a repository that does not support snapshots still does not allow Maven to conjure up nonexistent snapshot files.

### 2.2. `repositories` Does Not Mean Publishing a Library

Declaring `company-releases` inside `<repositories>` helps **consumers find and download** dependencies from that address. It **does not** grant permission to push artifacts to the repository and does not turn a `mvn package` run into a release.

Conversely, if you only configure `<distributionManagement>` pointing to a private repository, a project consuming the library elsewhere **does not automatically know** to download dependencies from that repository. The consumer side still needs a repository configuration capable of resolving the dependency, unless the corresponding endpoint is already present in its effective configuration.

### 2.3. Lookup Mechanism Involves More Than a Single URL

Maven has a **local repository** (typically `~/.m2/repository`) to hold downloaded artifacts as well as artifacts created by `mvn install`. Only when an artifact is not yet in the local repository or needs an update check per policy does Maven query eligible remote repositories. This process is influenced by:

- Current `pom.xml`, parent POM, and Super POM.
- Active profiles in `settings.xml` or the POM.
- Repository ordering/policies and mirrors.
- Caching policies, release checks, or snapshot checks.

For public libraries on Maven Central, avoid adding multiple repositories of unclear provenance because they can alter where Maven looks for artifacts and increase the risk of using unintended dependencies.

## 3. `pluginRepositories`: Source for Downloading Build Plugins

### 3.1. Plugins Are Different Artifacts from Application Dependencies

Maven build plugins perform tasks such as compiling, testing, packaging, code generation, or deploying. An application may use the `slf4j-api` library for logging, while Maven uses `maven-compiler-plugin` to compile source code. Both can be artifacts in a Maven repository, yet they are resolved via two different mechanisms:

- Dependencies declared under `<dependencies>` participate in **the project's** classpath and dependency graph according to scope.
- Build plugins declared under `<build><plugins>` execute goals in **the build lifecycle**, with their own plugin-serving classpath and dependencies.

Example plugin configuration:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-compiler-plugin</artifactId>
      <version>3.13.0</version>
      <configuration>
        <release>17</release>
      </configuration>
    </plugin>
  </plugins>
</build>
```

When Maven needs the compiler plugin, it resolves the plugin from the repository group dedicated to **plugins**. `<repositories>` is only for project dependencies and therefore is not the way to directly declare plugin sources.

### 3.2. Configuring a Private Plugin Repository

If an organization uses an internal plugin like `com.example.build:quality-maven-plugin:1.0.0` and this artifact exists only in a private repository, you can add:

```xml
<pluginRepositories>
  <pluginRepository>
    <id>company-build-plugins</id>
    <name>Company Maven plugin repository</name>
    <url>https://repo.example.org/repository/maven-plugins/</url>
    <releases>
      <enabled>true</enabled>
    </releases>
    <snapshots>
      <enabled>false</enabled>
    </snapshots>
  </pluginRepository>
</pluginRepositories>
```

The inner element name is **`<pluginRepository>`** (singular), while the container is **`<pluginRepositories>`** (plural). Similarly, the `<repositories>` container holds `<repository>` elements.

Maven Central is also the default plugin source in standard Maven configurations. There is no need to add `pluginRepositories` just to use common Maven plugins available on Central.

### 3.3. Diagnostic Clues When Plugin Resolution Fails

Suppose a project downloads application dependencies from a private repository yet running `mvn package` reports:

```text
Plugin com.example.build:quality-maven-plugin:1.0.0
or one of its dependencies could not be resolved
```

This message must be investigated along **the plugin path**, including:

1. Are the plugin coordinate and version accurate?
2. Are the plugin or dependencies serving the plugin present in the repository Maven uses to resolve plugins?
3. Do `pluginRepositories`, mirrors, access permissions, or caches cause Maven to hit the wrong endpoint?

Adding the URL to `repositories` and expecting it to definitely resolve the plugin confuses the two scopes. Conversely, adding a URL to `pluginRepositories` does not make regular application dependencies downloadable from that URL.

If a command is invoked by *plugin prefix*, such as `mvn compiler:compile`, Maven may also have to resolve the prefix to a plugin coordinate; that process also involves plugin metadata and plugin repositories.

## 4. `distributionManagement`: Deployment Destination for Project Artifacts

### 4.1. Repository Receiving Releases

For a JVM library project, after running `mvn package`, the artifact resides in a build directory such as `target/`. `mvn install` installs the artifact into the **local repository**. To push the artifact to a shared remote repository via the Maven Deploy Plugin, the project needs to know **the deploy destination**.

Illustrative example:

```xml
<distributionManagement>
  <repository>
    <id>company-release-deploy</id>
    <name>Company release deployment</name>
    <url>https://repo.example.org/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>company-snapshot-deploy</id>
    <name>Company snapshot deployment</name>
    <url>https://repo.example.org/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

`<repository>` is the destination for release versions, while `<snapshotRepository>` is the destination for versions ending in `-SNAPSHOT`. Whether the repository accepts uploads still depends on access permissions, server policies, and publishing tools.

Suppose `pom.xml` has:

```xml
<groupId>com.example</groupId>
<artifactId>report-core</artifactId>
<version>1.3.0</version>
```

With a compatible Deploy Plugin workflow, `mvn deploy` will look up the release destination `company-release-deploy`. If switched to `<version>1.4.0-SNAPSHOT</version>`, it will select `company-snapshot-deploy` when configured. **This is a publishing action**, so execute it only when the build, tests, version info, and publishing permissions are ready.

### 4.2. One URL Can Appear in Two Places Yet Serve Two Directions

If the organization's repository manager uses one endpoint for both reading and writing, that URL can appear simultaneously in:

- The consumer's `<repositories>`: the endpoint where dependencies are **downloaded**.
- The publisher's `<distributionManagement>`: the endpoint where artifacts are **uploaded**.

Having the same URL does not make the two elements equivalent. In fact, in a real system, an organization may let consumers read through a **repository group/mirror** while requiring publishers to upload directly to a different **hosted repository**.

### 4.3. Maven Central Has Its Own Publishing Workflow

Maven Central is a very common place for **consumers to download** public JVM libraries; hence it usually participates via default `repositories`. For **publishers to release** artifacts to Maven Central, in addition to a valid GAV and POM, they must verify namespace ownership, prepare required components, sign artifacts, and use **the current publishing mechanism of the Sonatype Central Portal or compatible tools**.

Do not assume that configuring `<distributionManagement>` to point to `repo.maven.apache.org/maven2` will allow uploading to Maven Central. That is the distribution endpoint for consumers. In workflows using the **Central Publishing Maven Plugin**, the publishing plugin has its own configuration and upload flow; in that case, one cannot infer the entire publishing behavior solely from Maven Deploy Plugin's `distributionManagement`.

Distinguishing these two workflows is very useful for CI/CD: `mvn deploy` to an internal repository manager can rely on `distributionManagement`, whereas publishing via Central Portal must follow the guide and plugin matching the publishing portal in use.

## 5. POM Defines Policy, `settings.xml` Holds Environment-Specific Configuration

### 5.1. Shared Repository Configuration and Mirrors

In enterprises, `settings.xml` is commonly placed at `~/.m2/settings.xml` (per user) or in Maven's `conf/settings.xml` directory (global). Administrators can create profiles and mirrors so developers/CI use shared repositories without adding internal repositories to every project.

Example of a mirror forwarding queries to Central through the organization's proxy:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>company-central-proxy</id>
      <name>Internal proxy for Maven Central</name>
      <url>https://repo.example.org/repository/maven-central-proxy/</url>
      <mirrorOf>central</mirrorOf>
    </mirror>
  </mirrors>
</settings>
```

This is an illustrative example, not a real endpoint. `mirrorOf=central` tells Maven to use this mirror when accessing the repository with id `central`; it can affect downloading **both dependencies and plugins** from Central. A broader `mirrorOf=*` policy can redirect all eligible remote repositories; configure intentionally.

Mirrors are for **resolving/downloading remote artifacts**; do not use a mirror as a way to define the upload destination for `mvn deploy`. Publishing destinations belong to the corresponding deploy/publish configuration and tools.

### 5.2. Keeping Credentials Out of the POM

A POM may be committed and publicly published, so do not put usernames, passwords, tokens, or private keys in URLs or XML sections of the POM. Credentials for Maven servers are linked via `<id>` in `settings.xml`.

For example, if the deploy destination has id `company-release-deploy`:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>company-release-deploy</id>
      <username>${env.RELEASE_REPO_USER}</username>
      <password>${env.RELEASE_REPO_TOKEN}</password>
    </server>
  </servers>
</settings>
```

Maven supports environment variable expressions in `settings.xml`; in this example CI/CD must supply `RELEASE_REPO_USER` and `RELEASE_REPO_TOKEN` via a secret management mechanism. The `<id>` must match the repository target using the credentials. If a mirror has its own `id` and requires authentication to **download** artifacts, `settings.xml` also needs a server credential entry matching that mirror id.

The example above illustrates only the standard Maven configuration model. Specialized plugins or publishing portals may require different server names, tokens, and authentication flows, so consult the documentation of the tool being used.

### 5.3. Effective Configuration Sources

In Maven, the final configuration is also affected by parent POMs, active profiles, the Super POM, and `settings.xml`. Useful commands for inspection:

```bash
# View the project's effective POM model
mvn help:effective-pom

# View effective settings on the running machine
mvn help:effective-settings

# Display project dependencies after resolution
mvn dependency:tree
```

The `help:*` goals require the Maven Help Plugin, while `dependency:tree` requires the Maven Dependency Plugin to be available. When sharing logs or output in a corporate environment, check and redact any internal URLs, account names, or sensitive data that may appear.

## 6. End-to-End Example: A Company Both Consuming and Publishing a Library

Team A builds `com.example:report-core:1.3.0`, uses a public logging library from Maven Central, needs to build with an internal plugin, and publishes to the company's repository manager.

The POM below is **only the configuration slice related to the three mechanisms**, not a standalone POM with complete release metadata:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>report-core</artifactId>
  <version>1.3.0</version>

  <dependencies>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-api</artifactId>
      <version>2.0.16</version>
    </dependency>
  </dependencies>

  <repositories>
    <repository>
      <id>company-releases</id>
      <url>https://repo.example.org/repository/maven-releases/</url>
    </repository>
  </repositories>

  <pluginRepositories>
    <pluginRepository>
      <id>company-build-plugins</id>
      <url>https://repo.example.org/repository/maven-plugins/</url>
    </pluginRepository>
  </pluginRepositories>

  <build>
    <plugins>
      <plugin>
        <groupId>com.example.build</groupId>
        <artifactId>quality-maven-plugin</artifactId>
        <version>1.0.0</version>
      </plugin>
    </plugins>
  </build>

  <distributionManagement>
    <repository>
      <id>company-release-deploy</id>
      <url>https://repo.example.org/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
      <id>company-snapshot-deploy</id>
      <url>https://repo.example.org/repository/maven-snapshots/</url>
    </snapshotRepository>
  </distributionManagement>
</project>
```

In this example:

1. Maven looks up the `slf4j-api` dependency from Maven Central (already present by default) and can look up other project dependencies from `company-releases`.
2. Maven needs `quality-maven-plugin` from `company-build-plugins`; the example plugin and version are assumed to exist there.
3. When Team A runs deploy following the Maven Deploy Plugin workflow and has been granted permissions, release `1.3.0` is sent to `company-release-deploy`.
4. Team B wanting to **consume** `report-core:1.3.0` must have read access and configure a repository containing that release; merely because Team A deployed successfully does not mean Team B automatically sees the endpoint.

Both the publishing URL and download URL look like Maven repositories. The difference lies in **the role of the POM element and transaction direction**.

## 7. Common Confusions and How to Handle Them

| Symptom | Confusion to Check | Remediation |
| --- | --- | --- |
| Internal dependency reports `Could not find artifact` | Only `distributionManagement` exists; missing download path on consumer side | Configure `repositories` or mirror/profile containing the repository with the artifact; check GAV, release/snapshot policy, and read permissions. |
| Maven cannot download internal plugin | Added repository to `repositories`, yet plugins do not belong to project dependency resolution | Check `pluginRepositories` and plugin mirrors/profiles; verify plugin GAV and access permissions. |
| `mvn deploy` reports missing deployment repository | Only declared `repositories` or `pluginRepositories` | Set up the appropriate deploy destination in `distributionManagement` or tool-supported deploy parameters/mechanisms. |
| `mvn deploy` returns `401 Unauthorized` or `403 Forbidden` | URL may be right yet server credentials or write permissions are missing/wrong | Check `<id>` in `distributionManagement` and `settings.xml`, token, and upload permissions. |
| Build downloads dependencies from a URL different from the POM | Mirror or profile in `settings.xml` altered effective repositories | Inspect effective settings, active mirrors, and active profiles. |
| Publishing `-SNAPSHOT` fails | Snapshot was sent to a release-only repository | Check `snapshotRepository` and server policy. |
| Can read from Maven Central yet cannot publish | Confused distribution endpoint with upload endpoint | Follow Central Portal's namespace verification and publishing workflow with compatible plugins/tools. |
| `mvn dependency:tree` does not show build plugins | Project dependency graph differs from plugin graph | Check `build/plugins` and plugin resolution logs; `dependency:tree` is not a list of all build plugins. |

## 8. Practice Exercises

### Exercise 1 — Choosing the Right Element

For each requirement below, choose `repositories`, `pluginRepositories`, or `distributionManagement` and explain:

1. The project must download library `com.example:domain-model:2.1.0` from a private repository.
2. The project must execute `com.example.build:codegen-maven-plugin:1.2.0`, hosted only in an internal plugin repository.
3. The pipeline needs to push `com.example:domain-model:2.2.0` to the company's release repository.
4. An application downloaded all dependencies yet fails when running a goal of an internal plugin.
5. A team uses Maven Central to download SLF4J and prepares to release its own library to Maven Central.

Hint: the corresponding answers for the first three requirements are `repositories`, `pluginRepositories`, and `distributionManagement`. For the fifth requirement, distinguish configuring **consuming via Central** from **publishing via Central Portal**.

### Exercise 2 — Analyzing a CI/CD Error

A job has `distributionManagement` pointing to `https://repo.example.org/repository/maven-releases/`, `pom.xml` has version `1.5.0`, and CI runs `mvn deploy`. The log reports `401 Unauthorized`, while `mvn dependency:tree` succeeds.

Explain why downloading dependencies successfully does not prove upload permissions; find the `<id>` of the deploy destination; inspect the `settings.xml` configuration loaded by CI and the token's permissions. Do not put real tokens into logs or submissions.

### Exercise 3 — Self-Test with a Sample Maven Project

In a Maven project able to reach Maven Central, declare `org.slf4j:slf4j-api:2.0.16` and run:

```bash
mvn dependency:tree
mvn help:effective-pom
```

Identify which repository the dependency was downloaded from when no custom `repositories` are configured; find the plugin list in the effective POM; explain why running Help/Dependency goals requires plugins yet **does not require writing custom `pluginRepositories`** if Maven Central suffices. Then sketch a separate `distributionManagement` block for a hypothetical staging repository, without performing an upload yet.

Learners master this lesson when they can explain the three elements according to the exact actions **download dependencies – download plugins – publish artifacts**, know when default Maven Central is enough, know how to use `settings.xml` and `<id>` to configure access permissions, and avoid using Maven Central's distribution endpoint as an upload target.
