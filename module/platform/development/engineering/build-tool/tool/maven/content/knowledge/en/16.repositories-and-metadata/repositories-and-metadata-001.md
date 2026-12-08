# Local Repository, Remote Repositories, and the Role of Maven Central

Every time you run `mvn compile`, `mvn test`, or `mvn package`, Maven may need more than just your project's source code: library JARs, POMs describing transitive dependencies, build plugins, parent POMs, and version metadata. Maven stores and retrieves those artifacts through a **repository (Maven repository)**.

There are three foundational concepts to distinguish:

1. **Local repository** resides on the machine running Maven: it caches artifacts downloaded from remote sources and also stores artifacts you explicitly install using `mvn install` or `install:install-file`.
2. **Remote repository** is accessed over the network or via a configured repository protocol, providing artifacts that Maven needs to download or receiving artifacts permitted for deployment.
3. **Maven Central** is a key public remote repository in the Java ecosystem, configured by Maven as a default source through the **Super POM**. It is not a local directory, not the entire Internet, and does not contain every organization's libraries.

In a typical configuration, Maven attempts to resolve dependencies using the local repository and appropriate remote repositories when needed; if Maven Central is selected and not replaced by a mirror, public artifacts can be downloaded from there and then cached in the local repository for subsequent builds.

```text
                          Maven Project
                            pom.xml
                               |
                               v
                    Maven Resolver / Core
                               |
                     +---------+---------+
                     |                   |
                     v                   v
            Local repository     Remote repository
           ~/.m2/repository      (if download needed)
                     ^                   |
                     |          +--------+---------+
                     |          |                  |
                     |          v                  v
                     |     Maven Central     Private repo/manager
                     |       or mirror         (as configured)
                     |          |                  |
                     +----------+------------------+
                       cache valid artifacts
```

This diagram is conceptual: Maven Resolver also considers the artifact's origin in the cache, mirror selection, repository policies, metadata, and offline state. **You should not assume that "having a file in `~/.m2/repository`" means Maven will always use that file under every repository configuration.**

This lesson explains the role of each repository type, how artifact coordinates map to repository paths, walks through downloading a real library from Maven Central using a Java 17 example, and covers how to organize mirrors, private repositories, CI, and troubleshooting.

## 1. What does a Maven repository contain?

A Maven repository is an artifact store organized by well-defined **coordinates** and a **layout**, not merely a folder containing random JARs.

A dependency is typically identified by:

```text
groupId:artifactId:version
```

Example of a public artifact:

```text
org.apache.commons:commons-lang3:3.14.0
```

Meaning:

| Component | Example value | Role |
| --- | --- | --- |
| `groupId` | `org.apache.commons` | Identifying group or namespace of the artifact. |
| `artifactId` | `commons-lang3` | Name of the artifact within the group. |
| `version` | `3.14.0` | Specific version of the artifact. |
| `type` | `jar` (default for typical dependencies) | Requested artifact type. |
| `classifier` | None in this example | Can indicate an artifact variant, such as sources or documentation. |

Under the standard Maven layout, a release JAR can be located at:

```text
org/apache/commons/commons-lang3/3.14.0/
    commons-lang3-3.14.0.jar
    commons-lang3-3.14.0.pom
```

Dots in `groupId` are replaced with `/` characters in the layout path. Each version has its own directory; the artifact filename consists of `artifactId-version` along with the extension and classifier if present.

A repository also contains:

- **JARs, POMs, and other artifacts:** bytecode, project configurations, ZIPs, `pom`-type artifacts, JARs with classifiers, etc.
- **Metadata:** information about available versions, snapshots, and data needed for version resolution.
- **Checksums/signatures when published:** support integrity verification, depending on repository policies and tooling.
- **Accompanying information:** POM dependencies, parent, license, SCM, or relevant plugin metadata.

Not every file at a repository path is a classpath dependency. **A POM can act as an artifact** (parent POM, BOM) even though it contains no Java classes. Maven plugins are also distributed as artifacts and have their own dependencies.

### 1.1. Why is POM metadata important?

When an application's POM declares:

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
</dependency>
```

Maven does not only need the `commons-lang3-3.14.0.jar` file; it also needs the appropriate POM model to know what transitive dependencies, conditions, or metadata the artifact has. If library A depends on B and C, Maven can read A's POM to collect those branches.

A JAR manually copied into a project directory **does not automatically become a Maven dependency**. For Maven to resolve by coordinates, metadata/a repository or a properly declared special mechanism is required.

## 2. Local repository: where Maven caches and installs artifacts

On Maven 3.x, the typical local repository location is:

```text
Linux/macOS: ~/.m2/repository
Windows:     C:\Users\<user>\.m2\repository
```

These are illustrative paths for the default environment. The `<user>` placeholder represents the actual machine account name, not a literal string to enter into configuration. The location can be changed via settings or Maven options.

The local repository serves **two independent functions that share the same storage system**:

1. **Download cache:** Maven resolves JARs/POMs/plugins from remote repositories and stores suitable copies so they do not need to be downloaded again under matching conditions.
2. **Storage for locally installed artifacts:** running `mvn install` on a project places the project's artifacts into the local repository, allowing other projects on the same machine to reference them by coordinates.

Example:

```bash
mvn clean install
```

When the command completes successfully for a JAR project, Maven has typically produced the artifact under `target` and installed it into the local repository under the project's coordinates. **`install` is not synonymous with `deploy`**: it does not automatically publish files to Maven Central or your company's repository.

If a project has coordinates:

```text
com.example.training:demo-core:1.0.0
```

you can observe the traditional layout such as:

```text
~/.m2/repository/
└── com/example/training/demo-core/1.0.0/
    ├── demo-core-1.0.0.pom
    └── demo-core-1.0.0.jar
```

The path above only illustrates the layout. Modern Maven Resolver supports a **split local repository**, separating the area for remotely downloaded artifacts from the area for locally installed artifacts. Therefore, you should not write scripts that depend on a single internal file structure as if it were a stable API.

### 2.1. Do not treat the local repository as a manually managed library folder

Common mistakes:

- Drag-and-dropping a JAR into `~/.m2/repository` and assuming Maven has properly installed the artifact.
- Manually renaming version directories or editing POMs inside the cache.
- Committing the entire `.m2/repository` to Git to "share dependencies".
- Checking a single cached file and treating it as the sole proof that Maven will use that artifact.
- Deleting the entire cache on minor errors without investigating the cause.

Apache Maven recommends against manipulating local repository contents directly with simple file operations as a substitute for the resolver API. The Resolver's internal retrieval/distribution may involve origin state, error caching, locking, and different implementations.

**Right practice:** use Maven goals to install/download artifacts, use a repository manager for sharing, and only clean the cache purposefully when you understand the consequences.

### 2.2. Changing the local repository without editing every POM

Maven allows setting the local repository location in `settings.xml`:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0
                              https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <localRepository>/work/maven-cache</localRepository>
</settings>
```

This is an illustrative Maven 3.x settings file; choose a valid absolute path on the actual machine. On Windows, use an appropriate path, such as `C:/maven-cache`.

Or specify it for a single run:

```bash
mvn -Dmaven.repo.local=/work/maven-cache clean package
```

The `maven.repo.local` option isolates the cache for a single build session; these paths must have appropriate write permissions. In CI, decide whether to reuse the cache across jobs, whether to separate it by JDK/Maven/profile, and whether to control cache contents.

**Distinguishing paths:**

| Directory | Purpose |
| --- | --- |
| `project/target` | Project build output, cleared on `mvn clean`. |
| `~/.m2/repository` | Cache and locally installed artifacts organized by Maven coordinates. |
| `~/.m2/settings.xml` | User Maven configuration, which may contain internal/authentication details. |
| `MAVEN_HOME/conf/settings.xml` | Global settings for the Maven installation in use. |
| Directory containing `pom.xml` | The project's own configuration source. |

Deleting `target` **does not clean the local repository**. Conversely, cleaning the local repository does not delete source files or existing build output in `target`.

## 3. Remote repository: artifact source accessible outside the machine's repository

A **remote repository** is a repository accessed by Maven from an appropriate endpoint to **download** artifacts or, when publishing/permissions configuration allows, **upload** artifacts.

Examples of remote repositories include:

- Maven Central, containing a wide range of public Java libraries and Maven plugins.
- An organization's internal repository manager, providing private artifacts and proxying/caching public artifacts.
- A vendor or partner repository, when required artifacts are not published to Central.
- Repositories serving releases or snapshots with different policies.

Maven distinguishes two directions:

**Resolution (download):** fetching JARs/POMs/metadata/plugins for building. Related configuration can live in `<repositories>`, `<pluginRepositories>`, settings profiles, and mirrors.

**Publishing (upload/deploy):** releasing artifacts produced by your project to a repository you have permission to manage. Configuration typically lives in `<distributionManagement>`; `mvn deploy` performs the corresponding work.

Do not confuse **"repositories declared in the POM"** with **"the repository Maven deploys artifacts to"**. `<repositories>` configuration primarily describes sources for resolving dependencies; it does not automatically grant upload permissions.

### 3.1. Example of adding a remote repository for dependencies

If private artifacts are distributed at an endpoint managed by your organization and you have access permissions:

```xml
<repositories>
    <repository>
        <id>company-public-group</id>
        <url>https://repo.example.invalid/repository/maven-public/</url>
        <releases>
            <enabled>true</enabled>
        </releases>
        <snapshots>
            <enabled>false</enabled>
        </snapshots>
    </repository>
</repositories>
```

This is an **XML snippet placed inside `<project>`**, not a complete POM. The `example.invalid` domain is for learning only; an actual build command will not be able to connect to this placeholder endpoint.

Key parts:

- `id`: repository identifier, used in policies, mirrors, and related configuration.
- `url`: endpoint with a valid Maven layout.
- `releases`: controls using the repository for release artifacts.
- `snapshots`: controls using the repository for SNAPSHOT artifacts.
- `updatePolicy`, `checksumPolicy`, and other settings can affect metadata updates and artifact checks, per Maven documentation.

**Note:** `<repositories>` is for project dependencies; plugins have their own source mechanism, `<pluginRepositories>`. A build failing to download a plugin will not necessarily be fixed merely by adding `<repositories>`.

### 3.2. Why is pluginRepositories needed?

Maven plugins, such as Maven Compiler Plugin or Maven Surefire Plugin, are also Maven artifacts. To run a goal, Maven must resolve the plugin and the plugin's own dependencies.

Example configuration adding a plugin repository, if your organization actually requires it:

```xml
<pluginRepositories>
    <pluginRepository>
        <id>company-plugin-group</id>
        <url>https://repo.example.invalid/repository/maven-plugins/</url>
    </pluginRepository>
</pluginRepositories>
```

This is an illustrative example, not advice to add a plugin repository to every project. In most projects using public artifacts, the default configuration or a centralized repository manager is sufficient.

If a plugin fails to download, inspect **plugin repositories, mirrors, settings, network, and the plugin version**, rather than only looking at application dependencies.

## 4. The role of Maven Central

**Maven Central** is a major public artifact repository of the JVM ecosystem, widely used by Maven and other build tools. In standard Maven configurations, Central is declared by default through the **Super POM**, so a project can download public dependencies **without having to write a `<repositories>` element pointing to Central**.

Commonly seen details:

```text
Repository ID: central
Repository URL: https://repo.maven.apache.org/maven2
```

This is the Central endpoint described in official Apache Maven documentation. Maven may go through a CDN, mirror, or repository manager, so build logs on corporate machines **do not necessarily show that exact URL**.

Roles of Central:

1. **Default public source** for many released libraries, such as Apache Commons, logging libraries, and many Maven plugins.
2. **Standardizes artifact coordinates:** projects reference dependencies by GAV instead of manually downloading JARs and storing them in Git.
3. **Provides POM metadata:** Maven learns transitive dependencies, versions, parents, and information needed for resolution.
4. **Supports CI/developer ecosystems:** machines with appropriate network and access policies can resolve the same release artifact.
5. **Acts as an upstream source for repository managers:** organizations can proxy/cache Central to control access, bandwidth, and security policies.

**However, Central is NOT:**

- Your local `.m2` directory.
- A repository storing every commercial, internal, or proprietary JAR.
- A default target receiving `mvn deploy` from any unauthorized project.
- A service guaranteeing that any coordinates you invent exist.
- A tool automatically certifying that a dependency is safe, vulnerability-free, and compatible with your application.

Central primarily serves **public release artifacts**. For snapshots of a project under development or private artifacts, another appropriate repository is usually needed, such as an organization's snapshots repository.

### 4.1. Why might a newly created POM declare no repositories?

Maven has a **Super POM** providing many defaults, including a repository with ID `central` and a default plugin repository. A project's Effective POM can show these values even when the source `pom.xml` file has no `<repositories>`.

Command to inspect:

```bash
mvn help:effective-pom
```

Do not confuse "the source POM declares no repositories" with "Maven cannot access any repository". You must consider the Super POM, settings, profiles, mirrors, and network policies.

### 4.2. Why might Maven Central not be the final URL of a request?

A repository manager or mirror can override the endpoint of `central`. For example:

```text
POM needs: org.apache.commons:commons-lang3:3.14.0
Logical repository: central
Effective mirror: company-mirror
Actual HTTP connection: internal repository manager
Upstream source proxied by manager: Maven Central
```

This is a **hypothetical flow**, not the learner's network address. It shows that rerouting downloads does not necessarily change dependency coordinates in `pom.xml`.

## 5. Java 17 hands-on: downloading a real library from Central

The example below creates a small project using **Apache Commons Lang 3.14.0**. This is a public dependency with coordinates:

```text
org.apache.commons:commons-lang3:3.14.0
```

The goal is to observe Maven resolving the artifact by GAV, downloading via a remote repository when needed, and storing it in the local repository; then running the application with that dependency on the classpath.

Requirements: **JDK 17+**, a Maven version compatible with the declared plugins, network access to the repository when not yet in the local cache, and write permissions for the build/cache directories. If your machine uses a corporate mirror, the mirror's network/authorization configuration must also be valid.

### 5.1. Structure

```text
central-demo/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── org/example/repository/
                └── App.java
```

Linux/macOS:

```bash
mkdir -p central-demo/src/main/java/org/example/repository
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path "central-demo/src/main/java/org/example/repository" | Out-Null
```

### 5.2. Complete POM: `central-demo/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.training</groupId>
    <artifactId>central-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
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
                <artifactId>maven-dependency-plugin</artifactId>
                <version>3.8.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

**Points to observe:**

- The POM **has no `<repositories>`**. Maven uses the default repository and appropriate environment configuration.
- The dependency points to the **public coordinates** of Commons Lang, not to a `.jar` file on disk.
- The dependency scope is omitted, so it defaults to `compile`.
- The Maven Compiler Plugin version is explicitly specified; `maven.compiler.release=17` configures the Java 17 target.
- Maven Dependency Plugin declares a version so that `dependency:copy-dependencies` works consistently.
- The project has `packaging=jar`; building a default JAR **does not automatically embed Commons Lang into the app JAR**.

### 5.3. Java source: `central-demo/src/main/java/org/example/repository/App.java`

```java
package org.example.repository;

import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("blank=" + StringUtils.isBlank(" \t"));
        System.out.println("reverse=" + StringUtils.reverse("Maven"));
    }
}
```

`StringUtils` is a class from Commons Lang; this Java project cannot compile using only the standard JDK if Commons Lang is not on the classpath. Maven will use the declared dependency to provide that class during compilation.

The two calls have deterministic results:
- `isBlank(" \t")` returns `true` because the string contains only spaces and a tab character.
- `reverse("Maven")` returns `nevaM`.

### 5.4. Build and observe artifact downloads

From the **parent directory of `central-demo`**:

```bash
mvn -version
mvn -B -ntp -f central-demo/pom.xml clean package dependency:copy-dependencies
```

When the local repository does not yet contain the required artifacts, Maven may download:
- Maven plugins and the plugins' own dependencies.
- Commons Lang POM/JAR.
- Other dependency/metadata information if applicable.

The paths/names in each download log and execution time depend on Maven version, local cache, mirrors, and network. **Do not claim that every run must re-download from Central.**

Upon success, the project typically contains:

```text
central-demo/
└── target/
    ├── classes/org/example/repository/App.class
    ├── central-demo-1.0.0.jar
    └── dependency/commons-lang3-3.14.0.jar
```

`dependency:copy-dependencies` is a separate goal, invoked in the command above to place dependency JARs into `target/dependency`; it **is not an automatic step of every `mvn package`**.

### 5.5. Run the program: the classpath must include the dependency

Linux/macOS:

```bash
java -cp "central-demo/target/classes:central-demo/target/dependency/*" org.example.repository.App
```

Windows PowerShell:

```powershell
java -cp "central-demo\target\classes;central-demo\target\dependency\*" org.example.repository.App
```

**Exact stdout** if the build and run command succeed:

```text
blank=true
reverse=nevaM
```

The `:` is the classpath separator on Linux/macOS; `;` is the separator on Windows. The `*` wildcard inside the dependency directory is supported by the **Java launcher** to expand JAR files directly inside that directory.

Do not try running `java -jar central-demo/target/central-demo-1.0.0.jar` and conclude the dependency is missing due to a broken Maven Central: the default JAR typically lacks `Main-Class` in its manifest and does not bundle dependencies. That is a launcher/packaging issue, not a Maven Central issue.

### 5.6. Inspect the dependency tree and local repository

After building, run from the parent directory:

```bash
mvn -f central-demo/pom.xml dependency:tree
```

The relevant part of the dependency tree is expected to show coordinates like:

```text
org.example.training:central-demo:jar:1.0.0
\- org.apache.commons:commons-lang3:jar:3.14.0:compile
```

This is an **illustrative tree snippet**, not the full log; plugin versions may format output differently.

With the traditional default local repository layout, Commons Lang may reside under:

```text
~/.m2/repository/org/apache/commons/commons-lang3/3.14.0/
```

Inspecting the path is for learning; **do not edit cached files manually**. If the local repository is configured elsewhere or uses a different layout/split mechanism, the actual path may differ from the example.

### 5.7. Test offline mode

Once all dependencies and plugins **needed for the test command** are already present in the appropriate local repository:

```bash
mvn -o -f central-demo/pom.xml package
```

`-o` is offline mode. If it succeeds, it illustrates that Maven can use local artifacts without needing to access remote repositories.

**However, this does not guarantee offline mode will succeed on another machine.** It may fail if that machine is missing plugins, artifacts, POMs, metadata, or if its cache does not match the repository context. Two machines do not have identical local caches even when sharing the same Git commit.

Avoid concluding "the project no longer depends on remote repositories" merely because one offline build succeeded on a personal machine.

## 6. Local cache vs. artifacts installed with Maven install

Suppose you create an internal library:

```text
com.example.training:math-tools:1.0.0
```

If the library project has a POM with the right coordinates and you run:

```bash
mvn clean install
```

the artifact is installed into the local repository of **the machine running the command**. Another project on the same machine can reference it:

```xml
<dependency>
    <groupId>com.example.training</groupId>
    <artifactId>math-tools</artifactId>
    <version>1.0.0</version>
</dependency>
```

This is an illustrative XML snippet in a consumer POM. Installing the library on machine A **does not automatically install it on machine B or a CI runner**. If the consumer source code is pushed to Git, others still need an accessible artifact source.

**Comparison:**

| Action | Where does the artifact go? | Do other machines get it automatically right away? |
| --- | --- | --- |
| `mvn package` | The project's `target`. | No. |
| `mvn install` | `target` and the local Maven repository of the machine running the command. | No. |
| `mvn deploy` | Configured remote repository for publishing, when authorized. | Other machines can download by coordinates when granted permission. |
| Download dependency from Central | Local cache of the building machine. | Other machines download separately when needed or via a proxy cache. |
| Copy JAR into `lib/` manually | User-chosen directory. | Does not become a Maven artifact by coordinates just by copying the file. |

### 6.1. If you only have an external JAR outside Maven

Maven Install Plugin has the `install:install-file` goal to install a licensed JAR into the local repository under specified coordinates.

Example single-line syntax:

```bash
mvn org.apache.maven.plugins:maven-install-plugin:3.2.0:install-file -Dfile=/path/to/approved-library.jar -DgroupId=com.example.training -DartifactId=approved-library -Dversion=1.0.0 -Dpackaging=jar
```

The path `/path/to/approved-library.jar` is a Linux/macOS example and **must be replaced with an actual file**; on Windows, use an appropriate path. The command does not conjure a JAR out of thin air, does not verify distribution rights on your behalf, and **does not upload to Central**. If the vendor provides a POM describing dependencies, use valid metadata rather than assuming the JAR has no dependencies.

**Do not use `install-file` to hide an unstandardized distribution workflow**: in larger teams, an access-controlled repository manager is a better choice if publishing is permitted.

## 7. Internal remote repositories and repository managers

In an organization, multiple CI machines and developers may need:
- Private artifacts that do not exist on Central.
- A proxy/cache for Maven Central to save bandwidth.
- Control over licenses, vulnerabilities, provenance, and artifact sources.
- Access control for deploying releases/snapshots.
- Availability and access logging.

A **repository manager** typically consolidates these roles and provides a shared endpoint for Maven:

```text
                  Developer / CI
                         |
                         v
               Repository manager
                 (group endpoint)
                /      |       \
               /       |        \
              v        v         v
     Private hosted  Hosted      Proxy/cache
       releases     snapshots   Maven Central
                                      |
                                      v
                                 Maven Central
```

Specific configuration depends on the product and organizational policy. A Maven client can use a single group endpoint for resolution, while the repository manager manages multiple upstream repositories. This model is generally preferred over configuring countless separate URLs in each POM.

**Not every repository manager is Maven Central.** It may **proxy Central**; acting as a proxy/cache does not turn private artifacts into artifacts publicly published to Central.

### 7.1. Using mirrors in settings.xml

Example settings declaring rerouting downloads from the logical repository `central`:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0
                              https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <mirrors>
        <mirror>
            <id>company-mirror</id>
            <name>Example corporate Maven mirror</name>
            <url>https://repo.example.invalid/repository/maven-public/</url>
            <mirrorOf>central</mirrorOf>
        </mirror>
    </mirrors>
</settings>
```

This is an **illustrative file that cannot actually connect** because it uses the `example.invalid` domain. In practice, the URL must be provided by administrators; the ID is a logical name. With `mirrorOf=central`, Maven can use that endpoint when accessing the repository with ID `central`.

Key points to understand:
- `mirrorOf` **matches the repository ID**, not a substring of the URL.
- `mirrorOf=central` only reroutes repositories with ID `central`.
- `mirrorOf=*` can apply broadly across repositories; the selected group endpoint must serve all required artifacts or proxy appropriate sources.
- `external:*` typically applies to repositories that are not localhost/file; use per network policy.
- Maven **does not combine all matching mirrors as multiple independent search sources**; mirror selection follows matching rules, and each remote repository is bound to one selected mirror.
- If an internal mirror fails, Maven may not automatically "bypass the mirror to download directly from Central"; that may be an intentional network policy.

This lets organizations keep POMs free of unnecessary private URLs while managing networking in user settings or CI runners.

### 7.2. Distinguishing mirrors from adding repositories

**Mirror:** replaces the endpoint Maven uses for an existing repository matched by ID/`mirrorOf` rule.

**Adding a repository:** declares an additional artifact source via `<repositories>` or settings profiles.

Maven does not by default "try every mirror in order" as a fallback list. If you want to combine multiple upstream repositories into a single endpoint with unified policies, use a repository manager rather than creating multiple mirrors for the same repository.

## 8. Deploying artifacts: a publishing target is not a download source

To publish a release of a Maven project, the configuration typically looks like:

```xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.invalid/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
        <id>company-snapshots</id>
        <url>https://repo.example.invalid/repository/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
```

This is a **snippet inside the POM of a project authorized to publish**. The `example.invalid` endpoint is for explanation only. When running:

```bash
mvn clean deploy
```

Maven Deploy Plugin can upload the artifact and POM to the corresponding repository, **if both configuration and permissions are valid**. It does not turn the project into a public artifact on Central just because Maven Central is the default download source.

Authentication details are typically linked via `server.id` in settings:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <servers>
        <server>
            <id>company-releases</id>
            <username>EXAMPLE_USER_NOT_REAL</username>
            <password>EXAMPLE_PASSWORD_NOT_REAL</password>
        </server>
    </servers>
</settings>
```

This is **illustrative dummy data**—never copy real passwords into examples, Git, screenshots, or logs. In a working environment, store credentials via an approved mechanism and supply them to Maven in settings/CI secrets with restricted permissions.

**The ID must match the actual target** Maven is connecting to. For a mirror, the server ID used to authenticate downloads through the mirror usually corresponds to **the ID of the selected mirror**; for deploy, the ID in `distributionManagement` needs a matching server configuration.

### Is publishing to Maven Central just running `mvn deploy`?

No. Publishing public artifacts to Maven Central requires **namespace ownership, account/authorization, metadata, and a valid publishing workflow** through a system accepted by Central. You cannot by default upload using an arbitrary Maven command without proper configuration and authorization.

In enterprises, most private code should be published to internal repositories per policy; do not upload proprietary code/bytecode to Central.

## 9. Release policies, SNAPSHOT, and metadata

Maven distinguishes releases and snapshots in many repository contexts.

A **Release** typically has a version like `1.4.0`; a well-governed release artifact should be **immutable at those coordinates**. Do not replace an already published JAR while keeping the same GAV, as this breaks reproducibility expectations.

A **SNAPSHOT** uses a version with the `-SNAPSHOT` suffix, such as `1.4.1-SNAPSHOT`. A remote repository can store snapshots with a timestamp/build number to distinguish separate publications; the local Maven repository has corresponding rules for handling version/baseVersion.

A repository can set policies:

```xml
<repository>
    <id>company-snapshots</id>
    <url>https://repo.example.invalid/repository/maven-snapshots/</url>
    <releases>
        <enabled>false</enabled>
    </releases>
    <snapshots>
        <enabled>true</enabled>
        <updatePolicy>daily</updatePolicy>
    </snapshots>
</repository>
```

This is illustrative XML used inside `<repositories>` of a POM. Do not run the `example.invalid` endpoint as a real repository.

### What is metadata used for?

An artifact directory may contain `maven-metadata.xml` listing versions or SNAPSHOT metadata:

```text
org/example/training/demo-core/
    maven-metadata.xml
    1.0.0/
    1.1.0/
    1.2.0-SNAPSHOT/
```

Maven uses metadata in certain version/snapshot resolution operations. When a POM uses a version range, the versions actually available in the repository and cached metadata can affect the outcome.

### Update policy and caching

Depending on configuration, repository policy can include:
- `always`: check for updates frequently.
- `daily`: on a daily cycle, which is the common default.
- `interval:30`: on roughly a 30-minute interval.
- `never`: do not proactively check for updates under that policy.

Depending on Maven version, cache, repository/metadata, and artifact type, these rules affect when Maven sees a new version. **Do not use `-U` as a cure-all for every error**, as it cannot create a nonexistent artifact or fix wrong credentials.

## 10. Journey of a dependency: from POM to classpath

Consider the dependency:

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
</dependency>
```

The process can be understood as follows:

1. Maven reads the project POM, parents, profiles, and dependency management to form the effective model.
2. Resolver needs to locate the artifact `org.apache.commons:commons-lang3:3.14.0` and appropriate metadata.
3. Resolver checks the local repository according to **rules identifying installed/cached artifacts and repository origins**.
4. If missing or needing an update, Maven determines the appropriate remote repository and applies mirror/repository policies.
5. Maven downloads the required POM/JAR/metadata and caches them in the local repository via supported mechanisms.
6. From the dependency's POM, Maven can collect transitive dependencies.
7. With scope/conflict management, Maven determines the set of artifacts needed for compile/test/runtime.
8. Compiler/test/package plugins use the corresponding classpath and configuration to execute their goals.

**The internal order is not simply "if the file exists, skip the network" in every case.** Snapshots, dynamic metadata, cached errors, repository origin, and update policy can all cause Maven to check for fresh information.

### Having a dependency in the POM does not mean the JAR is on the runtime classpath

A library with `scope=test` appears only in the test context, a `provided` library expects the runtime to supply it externally, and `optional` dependencies or `exclusions` can affect transitive propagation.

Additionally, Maven plugins have their own graphs. A JAR required by a plugin may sit in the cache even though it does not appear in `dependency:tree` for application dependencies.

## 11. Checking which repositories Maven actually uses

### 11.1. Identifying Maven and JDK

```bash
mvn -version
```

This command verifies the Maven version, Java version, Java home, and reported operating system. It does not show the entire repository contents; diagnostics require combining it with other commands.

### 11.2. Viewing the effective POM

```bash
mvn -f central-demo/pom.xml help:effective-pom
```

Inspect the `repositories`, `pluginRepositories`, and dependency version sections in the model. You can see Central provided by the Super POM or repositories from profiles/parents.

**However, the effective POM does not fully tell you which final URL Maven connects to after mirror selection.** A mirror in settings can override the URL Maven actually accesses.

### 11.3. Viewing effective settings safely

```bash
mvn help:effective-settings
```

This goal helps inspect effective `localRepository`, `mirrors`, `servers`, `proxies`, and settings profiles. Per Maven Help Plugin documentation, `showPasswords` defaults to `false`, yet **the output may still contain usernames, internal hostnames, private URLs, paths, or tokens in other fields**.

Do not attach full effective settings or `settings.xml` to public issues. When sharing an incident, send only a redacted summary, such as "mirror ID X was selected; artifact Y returned 401", without sending usernames/passwords/tokens.

### 11.4. Viewing the dependency tree

```bash
mvn -f central-demo/pom.xml dependency:tree
```

This goal shows which dependency versions the project uses and the corresponding transitive branches. It **is not a command displaying every JAR sitting in the local repository**.

### 11.5. Inspecting download logs only when truly necessary

Maven logs may include lines like:

```text
Downloading from central: ...
Downloaded from central: ...
```

With a mirror, the repository ID shown in the log may be the mirror name. **Do not treat download logs as sole proof of artifact trustworthiness**; they only help diagnose the resolution source during a run.

The `-X` option can add debug details, but before using it on CI or sharing logs externally, review security policy: debug/logs may contain paths, internal URLs, or other sensitive data.

## 12. Offline mode and CI caching: understanding the local repository's capabilities

After one machine builds successfully, `mvn -o ...` can use cached dependencies:

```bash
mvn -o -f central-demo/pom.xml package
```

However, distinguish the following:

- **Offline does not mean reproducible build:** another machine may have different cached versions or lack POMs/plugins.
- **The cache is not a shared artifact repository:** independent CI jobs do not automatically see a developer machine's local cache.
- **A warm cache can hide missing declarations:** an artifact installed manually beforehand may make a project work on a personal machine even though the remote repository lacks it.
- **Version ranges and SNAPSHOTs can change:** cache/metadata cause results to differ across environments, even when the POM does not change.
- **Clearing the cache can cause errors to reappear:** do not assume a new error after clearing the cache is a source code bug.
- **Caching does not replace access permissions:** private artifacts require valid permissions to download into a clean environment.

A reliable pipeline should:

1. Pin or manage versions of critical dependencies/plugins.
2. Use an authorized repository manager for private artifacts and proxying Central.
3. Define appropriate cache keys/retention; avoid sharing writable caches among processes that are not safely coordinated.
4. Periodically run builds on clean runners to catch "works only on my machine" dependencies.
5. Check licenses, checksums/provenance, and scan for vulnerabilities per policy.
6. Never print raw credentials/repository settings into CI logs.

**Do not manually wipe the cache of an entire CI system** without checking whether it is shared/cross-job; doing so can impact other pipelines and trigger heavy re-downloads.

## 13. Common Maven repository errors

### Error A — `Could not find artifact` or `Could not resolve dependencies`

Possible causes:
- Wrong GAV or unpublished version.
- The artifact exists only in a private repository, but the POM/settings do not declare the proper source.
- A mirror blocks access to the right repository or fails to proxy the needed artifact.
- Release/SNAPSHOT policy disallows downloading that version type.
- Metadata/cache error or the repository is temporarily unavailable.

How to handle: verify the exact GAV from an authoritative artifact source, check repositories/mirrors, and try resolving in an authorized environment. **Do not fix it by downloading random JARs from unfamiliar websites and copying them directly into the Maven cache.**

### Error B — `401 Unauthorized` or `403 Forbidden`

This is an access/permission error, not automatic proof that the artifact does not exist. Check:
- The server ID and mirror ID actually used.
- Credentials in settings/CI secret store.
- Expired token or account lacking permissions.
- Repository policy for the artifact/path being downloaded or deployed.

Do not post `settings.xml` containing secrets; when sharing logs, redact internal URLs/tokens/usernames as needed.

### Error C — `PluginResolutionException` or plugin not found

Maven plugins must be downloaded from plugin repositories. Check `pluginRepositories`, mirrors, the repository manager, and plugin versions. Do not just add `<repositories>` and expect plugin resolution to be fixed for sure.

### Error D — Local machine builds, clean CI fails to build

Common causes:
- The artifact was installed with `mvn install` or `install-file` only on the personal machine.
- The CI runner lacks cache and cannot access the required repository.
- CI settings/mirrors/proxies differ from local.
- Using snapshots or version ranges causes the graph to differ.
- CI has network/TLS/credential restrictions.

How to handle: identify which artifact exists only in the local repository, then properly publish it to a shared repository or adjust resolution configuration correctly. Do not copy the entire local repo from a laptop to CI as a long-term management solution.

### Error E — `Non-resolvable parent POM`

Maven needs to resolve the parent POM **before fully forming the child model**. The parent may reside at `relativePath` or in an appropriate repository. If the parent was only installed in machine A's local repo, machine B lacking the parent will fail.

Check the parent `groupId:artifactId:version`, `relativePath`, and parent publishing policy. Do not confuse a parent POM with a compile dependency JAR.

### Error F — SNAPSHOT not updating or changing unexpectedly

Snapshot metadata and update policy can cause environments to see different build timestamps. Check the remote snapshot repository, Maven version, offline flag, metadata updates, and local cache. For releases requiring reproducibility, prefer immutable release artifacts.

### Error G — HTTP/TLS/proxy/network

Plain HTTP repository URLs may be blocked by modern Maven policies or corporate networks. Check HTTPS, certificate truststore, proxy, mirror, and actual connectivity. **Do not indiscriminately disable TLS/certificate verification** just to get a build passing; ask administrators to provide appropriate certificates and configuration.

### Error H — Previously cached failure remembered

Maven can cache a failed resolution attempt and refuse to retry immediately depending on policy. Look for logs mentioning "resolution will not be reattempted until update interval..." and check the actual artifact/repository. `-U` can help in some metadata/missing-artifact update scenarios, but **cannot fix a wrong GAV, missing permissions, or a remote repository lacking the file**.

### Error I — Difference between dependency repository and deploy repository

A project has `<repositories>` for downloading, but `mvn deploy` lacks appropriate `distributionManagement`, or the server ID lacks upload credentials. These two directions require their own proper configuration. Central is the default public download source, not the default deploy target for a private project.

## 14. Safe and maintainable repository configuration

Practical principles:

1. **Do not redeclare Central in every POM** if you only use the default; that adds repetition and can cause confusion.
2. **Prefer HTTPS and trusted repository managers** for corporate networks; avoid unfamiliar URLs that could substitute artifacts at the same coordinates.
3. **Place credentials in settings/CI secret managers**, never hardcode passwords or tokens in POMs.
4. **Distinguish dependency download repositories, plugin repositories, and deploy repositories.**
5. **Do not publish private artifacts to Central** if your organization lacks permission/approval.
6. **Keep release artifacts immutable**; if a bug is found, release a new version instead of overwriting an old binary.
7. **Do not rely on a special local cache** for builds to succeed; test from a clean environment.
8. **Do not manually edit the cache** or treat the folder layout as a guaranteed API.
9. **Pin versions of critical Maven plugins/dependencies** to reduce variance across builds.
10. **Inspect repository metadata, scopes, mirrors, and network** when an issue occurs only on one machine.
11. **Verify artifact integrity and provenance**, because successfully downloading from a repository does not guarantee a library is safe.
12. **Apply least privilege**: CI accounts should only read the repositories they need; deploy permissions belong only to appropriate pipelines, rather than giving one all-powerful account to every job.

## 15. Self-check questions

**Question 1.** If a POM has no `<repositories>`, does Maven by default fail to download dependencies from the network?

**Answer:** No. Maven typically includes Maven Central in its default configuration via the Super POM; settings/mirrors may override the actual endpoint.

**Question 2.** Where is an artifact stored once downloaded from Central?

**Answer:** In the local Maven repository via Maven Resolver's caching mechanism, by default typically under `~/.m2/repository`. Do not confuse it with the `target` directory.

**Question 3.** How do `mvn install` and `mvn deploy` differ?

**Answer:** `install` places the artifact into the local repository on the machine running the command; `deploy` uploads the artifact to a configured and authorized remote repository. Running install does not automatically publish publicly.

**Question 4.** Why does the same POM using Commons Lang download from `repo.maven.apache.org` on machine A while machine B accesses an internal repository?

**Answer:** Machine B may be using a mirror or repository manager proxying Central via settings. The artifact coordinates in the POM can still be identical.

**Question 5.** If an organization has a library installed only via `mvn install:install-file` on a laptop, will a fresh CI runner automatically fetch it from Central?

**Answer:** No, unless that library has actually been published under the right coordinates to a remote repository that CI has permission to access. Local install does not distribute artifacts to other machines.

**Question 6.** Why is `dependency:tree` not a list of every file in `~/.m2/repository`?

**Answer:** The tree describes resolved dependencies for a single project, whereas the local repo can hold artifacts from multiple projects and Maven plugins across many builds.

**Question 7.** What does a mirror with `mirrorOf=central` do?

**Answer:** It replaces the access endpoint for the repository with ID `central` according to mirror selection; it does not add a dependency on its own and does not mean every other repository is mirrored too.

**Question 8.** When `mvn -o package` succeeds on a personal machine, can we conclude that a clean offline CI will also work?

**Answer:** No. CI may lack cache or have a different repository context; offline mode does not distribute dependencies.

**Question 9.** A dependency JAR is already in the local repo, but the parent POM cannot be downloaded. Will Maven necessarily build?

**Answer:** No. Maven may need to resolve parent/POM metadata to form the model and dependency graph; having only the JAR is not enough.

**Question 10.** In the `central-demo` example, if running `java -jar target/central-demo-1.0.0.jar` fails, can we conclude Maven Central is missing Commons Lang?

**Answer:** No. The default JAR may lack a Main-Class and does not bundle dependencies. A proper launcher/classpath or packaging configuration is needed.

**Question 11.** Do `<repositories>` and `<distributionManagement>` serve the same function?

**Answer:** No. `repositories` mainly describes dependency download sources; `distributionManagement` describes the publish destination for the project's artifacts.

**Question 12.** Why is an internal repository manager often useful when there are multiple projects and CI?

**Answer:** It can provide a cache/proxy for Central, store private artifacts, control permissions, artifact provenance, policies, and availability in line with organizational workflows.

## Official references

- [Apache Maven – Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html): local/remote repositories, default downloads from Central, offline, deploy, and internal repositories.
- [Apache Maven – Maven Repositories](https://maven.apache.org/repositories/): overview of artifact repositories, coordinates, metadata, layout, and how Maven accesses remotes.
- [Apache Maven – Maven Local Repositories](https://maven.apache.org/repositories/local.html): cache and installed artifacts, split local repository, and why not to manipulate cache contents directly.
- [Apache Maven – Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html): `mirrorOf`, ID `central`, mirror selection, and repository managers.
- [Apache Maven – Settings Reference](https://maven.apache.org/settings.html): `localRepository`, `mirrors`, `servers`, `proxies`, `profiles`, and update policies.
- [Apache Maven – POM Reference](https://maven.apache.org/pom.html): `repositories`, `pluginRepositories`, `distributionManagement`, dependency coordinates, and Super POM.
- [Apache Maven – Maven Central Repository](https://maven.apache.org/repository/): usage information and publishing to Central.
- [Apache Maven – Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): transitive dependencies and classpath.
- [Apache Maven Dependency Plugin – dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): viewing the resolved dependency graph.
- [Apache Maven Dependency Plugin – dependency:copy-dependencies](https://maven.apache.org/plugins/maven-dependency-plugin/copy-dependencies-mojo.html): copying resolved dependency JARs to inspect the runtime classpath.
- [Apache Maven Install Plugin – install:install-file](https://maven.apache.org/plugins/maven-install-plugin/install-file-mojo.html): installing an external JAR into the local repository.
