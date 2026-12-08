# Local Repositories, Remote Repositories, and Build Tool Caches

A Java project typically uses many external libraries. Rather than downloading individual JAR files and copying them into the project directory, build tools resolve dependencies from **repositories**. A repository can reside on a developer's machine, on an organization's server, or on a public service such as Maven Central.

To speed up builds and reduce redundant downloads of the same data, build tools also use **caches**. A cache can store dependency metadata, downloaded artifacts, artifact transformation results, or build task outputs. Both repositories and caches can contain JAR files, but they have different purposes and lifecycles.

Understanding this distinction helps resolve common situations:

- Why does a personal machine build successfully offline while a fresh CI machine fails to build?
- Why does Gradle keep using an old version even after a new JAR has been published?
- Why does deleting the `build/` directory not cause dependencies to be re-downloaded?
- Why can `mavenLocal()` cause a developer's machine to use a stale JAR that differs from the shared repository?
- When should you use offline mode, refresh dependencies, or clear the cache?
- How do you control dependency download sources, credentials, and artifact integrity?

## 1. Repositories and Caches Are Two Different Concepts

A **repository** is a place for storing and distributing modules/artifacts along with metadata. Build tools access repositories to locate dependencies by coordinates or module name, version, variant, and related information.

A **cache** is a local storage area for reusing already resolved data or build results. Caches reduce network latency and avoid repeating unnecessary work.

| Concept | Purpose | Examples |
|---|---|---|
| Local repository | An artifact repository on the machine or in tool-managed local storage | Maven `~/.m2/repository`; a file-based Maven repository; `mavenLocal()` in Gradle |
| Remote repository | An artifact repository accessed over a network or repository service | Maven Central, Nexus, Artifactory, GitHub Packages |
| Dependency cache | Stores resolved metadata and artifacts for reuse | Gradle dependency cache; Maven local repository when downloading dependencies from remote |
| Build cache | Stores build task outputs for reuse when inputs are equivalent | Gradle local/remote build cache |
| Wrapper distribution cache | Stores downloaded Gradle/Maven Wrapper distributions | Gradle distributions in Gradle User Home |

A repository can be local or remote depending on its access location. A cache typically resides on the machine running the build and can be deleted, refreshed, or regenerated. A cache should not be treated as the official release source of a library.

## 2. General Dependency Resolution Flow

When a build requires a dependency, the build tool identifies the requested module and version, then searches for metadata and artifacts across configured sources. If the data is already present in the cache and still valid according to cache policy, the tool can reuse it without downloading again.

General flow:

```text
Build script / POM
       |
       v
Dependency request
       |
       v
Check local cache
       |
       +---- Valid data exists ----> Reuse artifact/metadata
       |
       +---- Missing or refresh needed
                     |
                     v
              Remote repository
                     |
                     v
             Download metadata/artifact
                     |
                     v
               Store in cache
                     |
                     v
               Continue build
```

This is a general model. Specific rules for selecting repositories, metadata, versions, variants, and cache lifetimes depend on Maven or Gradle as well as project configuration.

## 3. Maven Local Repository

Maven uses a local repository to store artifacts and metadata that Maven has downloaded or installed. The default location is usually:

```text
Linux/macOS: ~/.m2/repository
Windows:     %USERPROFILE%\.m2\repository
```

The path can be changed via the `<localRepository>` setting in `settings.xml`.

Example repository structure:

```text
~/.m2/repository/
└── com/
    └── example/
        └── order-service/
            └── 2.4.0/
                ├── order-service-2.4.0.jar
                ├── order-service-2.4.0.pom
                └── order-service-2.4.0.jar.sha1
```

Path components reflect `groupId`, `artifactId`, and `version`. The repository may also store sources, Javadoc, checksums, metadata, and artifacts with other classifiers.

### 3.1. Maven Downloads Dependencies from Remote to Local Repository

When a POM declares:

```xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>order-service</artifactId>
  <version>2.4.0</version>
</dependency>
```

Maven searches for the module in the local repository and configured remote repositories. If the artifact is not yet in the local repository, Maven can download it from an appropriate remote repository and store it in the local repository for future reuse.

Thus, Maven's local repository serves both as a local store for installed artifacts and as a cache for remotely downloaded dependencies.

### 3.2. Installing a Project Artifact into the Local Repository

The command:

```bash
mvn install
```

executes the lifecycle up to the `install` phase, during which the project's artifact is installed into the user's local repository. Other projects on the same machine can declare a dependency on those coordinates and use the installed artifact.

Example module:

```xml
<groupId>com.example</groupId>
<artifactId>reporting-library</artifactId>
<version>1.0.0-SNAPSHOT</version>
```

After running `mvn install`, the artifact may appear in:

```text
~/.m2/repository/com/example/reporting-library/1.0.0-SNAPSHOT/
```

`install` only installs into the current environment's local repository. It does not publish to a shared server and does not make the artifact automatically visible to other machines.

### 3.3. Installing an External JAR File into the Local Repository

When you need to place a JAR that is not in any repository into the Maven local repository, you can use `maven-install-plugin:install-file` with appropriate coordinates:

```bash
mvn install:install-file \
  -Dfile=libs/vendor-library.jar \
  -DgroupId=com.vendor \
  -DartifactId=vendor-library \
  -Dversion=3.2.1 \
  -Dpackaging=jar
```

This command creates/installs metadata and the artifact under the provided coordinates. Without the original POM or accurate dependency metadata, Maven cannot automatically infer all transitive dependencies of that JAR. Additional dependencies and artifact provenance must be managed explicitly.

Do not use the local repository as a long-term distribution method for an entire team. If multiple projects or machines need an artifact, publish it to a shared repository with version and access management.

## 4. Maven Remote Repositories

A remote repository is an artifact repository accessed over a network, typically using HTTPS. Common sources:

- Maven Central for public libraries.
- An organization's internal repository.
- Repositories managed by Nexus or Artifactory.
- Package hosting platform repositories.

Maven can retrieve dependencies from multiple remote repositories. Projects can declare repositories in the POM; users or organizations can also configure repositories and mirrors via `settings.xml`.

### 4.1. Declaring Repositories in the POM

```xml
<repositories>
  <repository>
    <id>company-releases</id>
    <url>https://repo.example.com/maven/releases</url>
    <releases>
      <enabled>true</enabled>
    </releases>
    <snapshots>
      <enabled>false</enabled>
    </snapshots>
  </repository>
</repositories>
```

`id` is the repository identifier in Maven configuration. `url` is the repository address. `releases` and `snapshots` configure whether the repository serves the corresponding version types.

Typically, a release repository should not allow snapshots. Separating release and snapshot repositories helps control stable releases and in-development artifacts.

### 4.2. Repositories for Maven Plugins

Maven has a separate `pluginRepositories` concept for resolving build plugins. Application dependencies and plugins use their respective repository configurations.

Example:

```xml
<pluginRepositories>
  <pluginRepository>
    <id>company-plugins</id>
    <url>https://repo.example.com/maven/plugins</url>
  </pluginRepository>
</pluginRepositories>
```

Do not assume a dependency repository configuration always replaces all plugin repository configurations in every case. When Maven plugin downloads fail, check the plugin repository section and mirrors in `settings.xml`.

## 5. Maven `settings.xml`, Mirrors, and Credentials

`settings.xml` contains per-user or per-environment Maven configuration, such as local repository location, mirrors, proxies, server credentials, and profiles. The file is typically located at:

```text
~/.m2/settings.xml
```

On Windows:

```text
%USERPROFILE%\.m2\settings.xml
```

You can configure a mirror to route all repository requests through an internal repository manager:

```xml
<settings>
  <mirrors>
    <mirror>
      <id>company-mirror</id>
      <mirrorOf>*</mirrorOf>
      <url>https://repo.example.com/maven/group</url>
    </mirror>
  </mirrors>
</settings>
```

`mirrorOf` specifies which repositories are replaced by the mirror. The value `*` means the mirror applies to all matching repositories. Organizations can use mirrors to control download sources, centralize dependency caching, and enforce security policies.

### 5.1. Credentials in Maven Settings

Credentials should be configured in `settings.xml` using an `id` matching the repository or mirror requiring authentication:

```xml
<settings>
  <servers>
    <server>
      <id>company-mirror</id>
      <username>${env.REPO_USERNAME}</username>
      <password>${env.REPO_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

The example uses environment variables to illustrate retrieving credentials from the environment. Ensure environment variables are provided securely and not printed to logs. Maven supports password encryption, but Maven's encryption mechanism does not replace a secret manager or workstation security policies.

Do not commit real credentials into a POM or shared `settings.xml`. For CI, use the platform's secret store and generate a temporary settings file or pass appropriate configuration within the job.

### 5.2. Proxies

If an environment requires a proxy to access repositories, Maven can configure the proxy in `settings.xml`:

```xml
<settings>
  <proxies>
    <proxy>
      <id>company-proxy</id>
      <active>true</active>
      <protocol>https</protocol>
      <host>proxy.example.com</host>
      <port>8443</port>
      <nonProxyHosts>localhost|127.0.0.1|*.example.internal</nonProxyHosts>
    </proxy>
  </proxies>
</settings>
```

The proxy information in the example is a placeholder. If the proxy requires authentication, credentials must also be protected just like repository credentials.

## 6. Gradle Repositories

Gradle declares where to look for dependencies in `repositories {}` or in dependency resolution management in `settings.gradle`.

Example in `build.gradle`:

```groovy
repositories {
    mavenCentral()

    maven {
        name = 'companyReleases'
        url = uri('https://repo.example.com/maven/releases')
    }
}
```

Gradle uses configured repositories to resolve modules. Declaration order matters: when a module is found in a repository, Gradle binds the resolution of that module to the corresponding repository and looks up the module's artifacts from the same source according to metadata. Do not rely on Gradle taking metadata from one repository and arbitrarily fetching the JAR from another.

### 6.1. Centralizing Repository Declarations in Settings

For multi-project builds, dependency repositories can be centrally managed in `settings.gradle`:

```groovy
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        mavenCentral()
        maven {
            name = 'companyReleases'
            url = uri('https://repo.example.com/maven/releases')
        }
    }
}
```

`FAIL_ON_PROJECT_REPOS` forbids projects from declaring their own repositories, helping organizations centrally control dependency sources. Gradle also offers other repository management modes; choose a mode based on build policy.

`pluginManagement { repositories { ... } }` in settings configures repositories for resolving Gradle plugins. It is separate from `dependencyResolutionManagement` for project dependencies. When a plugin fails to download, check `pluginManagement` rather than looking only at `repositories` in the build script.

### 6.2. Using `mavenLocal()` in Gradle

Gradle can read the Maven local repository via:

```groovy
repositories {
    mavenLocal()
    mavenCentral()
}
```

`mavenLocal()` points to the user's local Maven repository, typically `~/.m2/repository`. This is useful when developing two independent projects and wanting to test a library just installed via `mvn install` into the local repository.

However, `mavenLocal()` can make builds depend on machine-specific state. An older locally installed artifact might be selected over a newer artifact in the shared repository, causing build results to differ between personal machines and CI.

Use `mavenLocal()` only for specific development purposes. For CI builds and builds requiring reproducibility, prefer repositories with explicit versions and shared release sources.

## 7. Gradle Dependency Cache

Gradle has its own dependency cache, usually located under Gradle User Home:

```text
Linux/macOS: ~/.gradle/caches/
Windows:     %USERPROFILE%\.gradle\caches\
```

Some dependency-related data is stored in areas such as:

```text
~/.gradle/caches/modules-2/
```

The dependency cache may store:

- Module metadata and repository information.
- Version resolution results.
- Downloaded artifacts.
- Dependency graph information.
- Data needed to reuse resolution results.

Internal paths and structures can change between Gradle versions; do not rely on internal directory names as a stable API.

### 7.1. The Dependency Cache Is Not the Project Output Directory

A Gradle project usually has its own `.gradle/` directory containing project build state, while `build/` contains task outputs. Gradle User Home contains caches shared across builds for the same user.

| Location | Typical Role |
|---|---|
| `<project>/.gradle/` | Project-local build state and data |
| `<project>/build/` | Class files, resources, archives, and task outputs |
| `GRADLE_USER_HOME/caches/` | Dependency cache, local build cache, and other cache data |
| `GRADLE_USER_HOME/wrapper/dists/` | Gradle distributions downloaded via the Wrapper |

Deleting `build/` is not the same as deleting the dependency cache. Running `clean` typically deletes only the project's build outputs, not all downloaded dependencies.

### 7.2. When Does Gradle Use the Cache?

When a dependency has been resolved and the artifact is in the cache, Gradle can reuse it without re-downloading all the data. With fixed versions and valid metadata, this speeds up builds and can enable offline builds.

With dynamic versions like `1.+`, or changing modules such as snapshots/unstable versions, Gradle needs a cache policy to determine when to check the repository again. Default cache durations can vary by dependency type and configuration; do not rely on the cache to guarantee always receiving the newest build immediately.

## 8. Gradle Dependency Cache vs. Gradle Build Cache

These two caches are often confused because both reside inside Gradle User Home.

The **dependency cache** stores dependency resolution information and artifacts from repositories.

The **build cache** stores reusable build task outputs based on inputs and cache keys.

| Characteristic | Dependency Cache | Build Cache |
|---|---|---|
| What does it store? | Dependency metadata and downloaded artifacts | Cacheable build task outputs |
| What is it used for? | Avoiding repeated dependency downloads/resolution | Avoiding re-running tasks when inputs are equivalent |
| Data source | Repositories and dependency resolution | Task outputs from previous builds or a remote build cache |
| Common configuration | `repositories`, dependency cache policy | `buildCache`, `outputs.cacheIf`, task inputs/outputs |
| Example | Downloaded Jackson JAR | Output of a compile task or cacheable code generation task |

A task may not need to run again because outputs are still up-to-date within the project, or because outputs were restored from the build cache. That is different from Gradle using a downloaded JAR from the dependency cache.

Example of enabling the build cache:

```bash
./gradlew build --build-cache
```

The build cache requires tasks to have properly declared inputs/outputs and to be safely cacheable. Not every task can or should be cached, especially tasks with external side effects or outputs depending on undeclared state.

## 9. Gradle Wrapper Distribution Cache

The Gradle Wrapper downloads the Gradle distribution declared in:

```text
gradle/wrapper/gradle-wrapper.properties
```

Example:

```properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.5-bin.zip
```

The downloaded distribution is stored in Gradle User Home, typically under `wrapper/dists/`. This is the cache for the Gradle distribution itself, not the project's dependency cache.

If a build runs on a personal machine while a CI machine has to download Gradle first, the CI machine may simply not have the distribution in its cache yet. When the network is unavailable and the distribution is not cached, the Wrapper cannot synthesize the required distribution on its own.

## 10. Cache Policy, Dynamic Versions, and Changing Modules

### 10.1. Fixed Versions

Declaring specific versions makes dependency resolution more stable:

```groovy
dependencies {
    implementation 'com.example:reporting-library:1.4.2'
}
```

With a fixed version, the build requests the exact version `1.4.2`. If the artifact in the repository is replaced with different contents while keeping the same version, that is poor repository behavior and can break build reproducibility. Release artifacts should be treated as immutable.

### 10.2. Dynamic Versions

Example of a dynamic version in Gradle:

```groovy
dependencies {
    implementation 'com.example:reporting-library:1.+'
}
```

Gradle needs to inspect metadata to select a version matching the dynamic selector. The result can change over time when new versions appear in the repository. Caching dynamic versions avoids querying the repository on every build, but it also means builds may continue using an older result while the cache remains valid.

For applications requiring reproducible builds, prefer explicit versions or use dependency locking/constraints to control outcomes.

### 10.3. Changing Modules and SNAPSHOTs

A changing module can have its contents updated while the version string remains unchanged. For instance, Maven's `1.0-SNAPSHOT` typically points to the latest snapshot build of that version line. Repositories use snapshot metadata to map `1.0-SNAPSHOT` to a specific timestamped artifact.

Gradle can mark a dependency as changing:

```groovy
dependencies {
    implementation('com.example:reporting-library:1.0-SNAPSHOT') {
        changing = true
    }
}
```

For changing modules, Gradle applies cache policies to check for updated contents/metadata. If an early update is needed, `--refresh-dependencies` can be used, though you should not turn every build into re-downloading all artifacts.

Maven has update policies for snapshots in repositories and local metadata. You can use `-U` to instruct Maven to check for updated snapshots and certain missing release artifacts according to Maven rules:

```bash
mvn -U verify
```

### 10.4. Gradle Cache Expiration

Gradle has default cache durations for dynamic versions and changing modules; these can be adjusted with `resolutionStrategy.cacheDynamicVersionsFor(...)` and `cacheChangingModulesFor(...)`.

Example:

```groovy
configurations.configureEach {
    resolutionStrategy {
        cacheDynamicVersionsFor 10, 'minutes'
        cacheChangingModulesFor 5, 'minutes'
    }
}
```

The example above shortens cache lifetimes for illustration. Do not set TTLs too low unnecessarily, as builds will query repositories more frequently. For immutable release dependencies, using fixed versions remains easier to control than dynamic versions.

## 11. Offline Mode

Offline mode instructs the build tool not to access network repositories and to use only data already available locally/in caches.

### 11.1. Gradle Offline

```bash
./gradlew build --offline
```

If all required dependencies are already in the Gradle dependency cache and tasks require no other network resources, the build can complete. If a needed artifact or metadata is missing, Gradle reports an error because it cannot download more.

Offline mode does not mean every task avoids the network. A custom task might make its own HTTP client call or run a download command. `--offline` controls Gradle's dependency resolution; it does not automatically block network connections made by custom logic.

### 11.2. Maven Offline

```bash
mvn -o verify
```

Maven uses only artifacts/plugins already present in the local repository. If a plugin or dependency has not been downloaded yet, the build fails.

### 11.3. When to Use Offline Mode?

Offline mode is useful when:

- Working on a plane or in a network-restricted environment.
- Verifying that a build can reuse a prepared cache.
- CI has a separate dependency download step and a subsequent build step must run without network access.
- Investigating an issue that depends on a remote repository.

Do not use offline mode as a default workaround to hide repository errors. If a build fails due to missing artifacts, prepare the cache or fix the repository configuration.

## 12. Refreshing the Dependency Cache

### 12.1. Gradle `--refresh-dependencies`

When suspecting cached metadata or artifacts are stale, you can run:

```bash
./gradlew build --refresh-dependencies
```

This option instructs Gradle to refresh dependency resolution state. It does not mean every JAR will always be re-downloaded from scratch; Gradle can check metadata/checksums and reuse artifacts if contents have not changed.

This is the first option when you need to check for dependency updates without deleting the entire Gradle User Home.

### 12.2. Maven `-U`

With Maven:

```bash
mvn -U verify
```

`-U` forces checking for snapshot updates and missing releases according to Maven's rules. It is not a command to delete the entire local repository.

### 12.3. When Should You Delete the Cache?

Consider deleting a cache only when there is evidence of cache corruption, inconsistent data, or when normal refresh methods fail to resolve the issue. Clearing a cache can force the next build to re-download many artifacts, wipe shared data used by other projects, and increase build times.

With Maven, the local repository often contains both artifacts installed via `install` and downloaded dependencies. Deleting all of `~/.m2/repository` can wipe internal modules not yet published to a remote.

With Gradle, deleting all of `~/.gradle/caches` can remove both the dependency cache and the build cache. Stop the Gradle daemon/builds before performing cache maintenance and delete only the specific area necessary.

## 13. Repository Order and Dependency Sources

When a build declares multiple repositories, repository order and scope can affect resolution outcomes.

Gradle example:

```groovy
repositories {
    maven {
        name = 'company'
        url = uri('https://repo.example.com/maven')
    }
    mavenCentral()
}
```

If a module is found in the first repository, Gradle binds resolution of that module to that repository. Do not expect Gradle to fetch metadata from the company repository and then take the artifact from Maven Central if the first repository is missing a file. An internal repository manager should proxy or store the complete artifacts it exposes.

In Maven, repository order and mirrors also affect where artifacts are searched. In organizations, it is usually better to configure a centralized mirror/group repository to control download sources rather than letting individual projects add heterogeneous sources.

### 13.1. Restricting Repository Content in Gradle

Gradle allows restricting which groups or modules are searched in a specific repository:

```groovy
repositories {
    maven {
        name = 'companyInternal'
        url = uri('https://repo.example.com/maven')
        content {
            includeGroupByRegex 'com\\.example(\\..*)?'
        }
    }

    mavenCentral()
}
```

This example limits the internal repository to the `com.example` group and its subgroups via regex. This prevents an untrusted repository from serving a module with coordinates colliding with an internal module.

For critical modules, exclusive content can be used to designate the sole repository allowed to serve that group/module. Specific configuration should be designed consistently at the settings/project level according to build repository policy.

### 13.2. Internal Repositories as a Centralized Proxy/Cache

A repository manager like Nexus or Artifactory can act as a repository group:

```text
Gradle/Maven build
       |
       v
Company repository manager
       |
       +---- Local hosted releases
       |
       +---- Local hosted snapshots
       |
       +---- Proxy Maven Central
       |
       +---- Proxy external repositories
```

Benefits:

- Controls which dependency sources builds are allowed to use.
- Caches external artifacts to reduce network load and speed up builds.
- Hosts internal releases at a shared location.
- Manages publish and download permissions.
- Enforces vulnerability scanning, licensing, and retention policies.
- Reduces reliance on per-machine local repository state.

## 14. Release and Snapshot Repositories

Organizations typically separate stable release artifacts from in-development artifacts.

| Type | Characteristics | Version Examples |
|---|---|---|
| Release | Artifacts treated as immutable after release | `1.4.2`, `2.0.0` |
| Snapshot | Artifacts that can be updated within the same development version line | `1.5.0-SNAPSHOT` |

Maven typically distinguishes snapshots and releases in repository policies. Snapshot metadata can map a base version like `1.5.0-SNAPSHOT` to a specific timestamped artifact. This permits multiple snapshot publishes without creating a new release version for each test iteration.

Release repositories should reject overwriting artifacts with the same coordinates/version. If contents change without changing the version, caches and consumers may hold stale contents, leading to non-reproducible builds.

Gradle also supports changing modules and has corresponding cache policies. However, continuously changing versions should not be used for production dependencies. Fixed versions together with an immutable release process help pinpoint exact build inputs.

## 15. Dependency Locking and Verification

Repositories and caches help download, store, and reuse dependencies. Yet for reliable builds, you must also control artifact versions and contents.

### 15.1. Dependency Locking

Dependency locking records the selected versions for certain configurations. When version selectors can change, lock state ensures subsequent builds use the same resolution results until the lock is intentionally updated.

In Gradle, locking can be enabled for configurations:

```groovy
dependencyLocking {
    lockAllConfigurations()
}
```

Then run the task appropriate for your Gradle version to write lock state, for example:

```bash
./gradlew dependencies --write-locks
```

Locking manages the selected versions; it does not by itself guarantee that file contents in the repository have not been replaced. Therefore, dependency locking can be combined with dependency verification.

### 15.2. Dependency Verification

Gradle dependency verification allows checking checksums or signatures of resolved artifacts. The configuration file is usually:

```text
gradle/verification-metadata.xml
```

Verification metadata can be initialized via:

```bash
./gradlew --write-verification-metadata sha256 help
```

This command can record checksums for dependencies observed during the run. Review the metadata before committing and ensure trusted sources are verified. Do not blindly accept new checksums while investigating an unexplained change.

Maven also supports repository checksums and has plugins/mechanisms for dependency control, though the level of verification depends on configuration and tooling used. Do not assume checksums downloaded from the same server are always sufficient to independently verify provenance; high-security requirements need appropriate trust/signature workflows.

## 16. Credentials and Repository Security

When accessing private repositories, builds may require a username/password or token. Credentials should be supplied from the environment or a secret manager, never placed directly in committed build scripts.

Gradle example:

```groovy
repositories {
    maven {
        name = 'companyReleases'
        url = uri('https://repo.example.com/maven/releases')

        credentials {
            username = providers.environmentVariable('REPO_USERNAME').orNull
            password = providers.environmentVariable('REPO_PASSWORD').orNull
        }
    }
}
```

In real projects, configure credentials using the API/provider appropriate for your Gradle version and avoid accessing secrets during the configuration phase if unnecessary. Gradle can supply credentials when a repository requires authentication; do not print values to the console.

Security principles:

- Use HTTPS only for remote repositories whenever possible.
- Grant read and publish permissions separately.
- Use minimally scoped tokens with appropriate lifetimes.
- Do not commit tokens, passwords, or private keys.
- Do not allow untrusted repositories to serve internal modules with matching coordinates.
- Enable dependency verification when the project needs artifact integrity guarantees.
- Review changes to repository declarations as security-sensitive build changes.

## 17. Checking Where Dependencies Come From

### 17.1. Maven Dependency Tree

```bash
mvn dependency:tree
```

This command displays the dependency graph and helps identify which dependency pulls in a library. You can filter for specific dependencies using appropriate plugin options.

To inspect effective settings or Maven configuration, use the appropriate help goals; be careful because outputs may contain sensitive environment information.

### 17.2. Gradle Dependencies

```bash
./gradlew dependencies --configuration runtimeClasspath
```

This command displays the dependency graph of the `runtimeClasspath` configuration.

To find out why a module/version was selected:

```bash
./gradlew dependencyInsight \
  --dependency jackson-databind \
  --configuration runtimeClasspath
```

`dependencyInsight` shows the dependency path and why resolution chose a version. When investigating repository sources, enable appropriate logging to observe artifact downloads and inspect repository configuration.

### 17.3. Checking Local Caches and Artifacts

For Maven, you can look for artifacts in `~/.m2/repository` or the configured local repository location.

For Gradle, the dependency cache has a more complex internal structure. Do not edit or move files inside the cache manually. Use Gradle commands to refresh or configure caches rather than manipulating internal files directly.

## 18. Common Errors

| Symptom | Common Cause | Resolution Approach |
|---|---|---|
| `Could not resolve` or dependency not found | Wrong repository URL, missing credentials, non-existent version, or network/proxy error | Check repository declarations, settings, credentials, and connectivity |
| Personal machine builds, CI fails | Dependency exists only in the personal machine's local cache/local Maven repository | Publish artifact to shared repository or prepare CI cache |
| Maven uses an old JAR from local repository | Release artifact overwritten or older local artifact installed earlier | Use a new version, verify artifact source, and avoid overwriting releases |
| Gradle does not pick up a new snapshot | Changing module metadata still in cache | Check `changing`, cache TTL, and try `--refresh-dependencies` |
| Offline build fails | Cache lacks a required dependency/plugin/metadata | Run online to populate cache or configure appropriate repositories |
| Deleted `build/` yet dependencies remain | `clean` does not delete the dependency cache | Distinguish project outputs from Gradle/Maven dependency caches |
| Using `mavenLocal()` causes results different from CI | Local repository has artifacts differing from the shared repository | Use only when needed, verify coordinates/versions, and prefer shared repositories |
| Maven fails to download plugins | Plugin repositories or mirrors misconfigured | Check `pluginRepositories` and `settings.xml` mirrors |
| Gradle pulls module from an unexpected repository | Repository order or content filters misconfigured | Check repository order, content filtering, and metadata |
| 401/403 errors | Incorrect credentials or insufficient permissions | Check token, server id/repository name, and access permissions |
| Checksum verification fails | Artifact differs from trusted checksum or verification metadata is wrong | Verify source and content before updating checksums |
| Build cache does not reuse outputs | Task not cacheable, incomplete inputs/outputs, or different cache key | Check task annotations, inputs, outputs, and build cache configuration |

## 19. Repository/Cache Troubleshooting Workflow

When a build fails to download or uses the wrong dependency, trace in order:

1. **Identify the dependency request:** group/module, artifact, version, classifier, and configuration used.
2. **Identify configured repositories:** Maven POM/settings/mirrors or Gradle settings/build repositories.
3. **Check credentials and network:** HTTPS, proxy, tokens, read permissions, and certificates.
4. **Check local state:** whether the Maven local repository or Gradle dependency cache has the artifact/metadata.
5. **Check version policy:** releases, snapshots, dynamic versions, changing modules, and cache TTL.
6. **Try targeted refresh:** Maven `-U` or Gradle `--refresh-dependencies` when checking for updates.
7. **Try offline to isolate network reliance:** if the cache is incomplete, the build will identify unavailable artifacts.
8. **Inspect the dependency graph:** determine which module pulls in the dependency and which version was selected.
9. **Check integrity:** checksums, signatures, or dependency verification if configured.
10. **Delete cache only with clear evidence:** prefer targeted refreshes over wiping entire storage areas.

## 20. Team Repository Organization Principles

A stable build workflow typically exhibits these traits:

- Release dependencies are published to a shared repository, without relying on `mvn install` on an individual's machine.
- Public and internal repositories are clearly managed; internal modules are not mistakenly pulled from untrusted sources.
- Snapshots and releases are separated per organizational policy.
- Credentials are supplied via secret stores or secure personal configs.
- CI can use caches for speed while remaining capable of building from a clean cache.
- Dependency versions are controlled via fixed versions, constraints, or dependency locking.
- Artifacts are verified by checksums/signatures when security requirements dictate.
- Caches can be deleted and regenerated without losing the official release source.

## 21. Summary

A repository is the source for storing and distributing modules/artifacts; a cache is where resolved data or build outputs are stored for reuse. The Maven local repository typically holds both downloaded dependencies and artifacts installed via `mvn install`. Maven remote repositories distribute artifacts over the network and can be controlled via POMs, `settings.xml`, mirrors, proxies, and credentials.

Gradle declares repositories in build/settings files, while its dependency cache resides in Gradle User Home. `mavenLocal()` lets Gradle read the local Maven repository, though it can make builds depend on machine-specific state. The Gradle dependency cache differs from the Gradle build cache: one stores dependency metadata/artifacts, while the other stores task outputs.

Offline mode only works when required data is already cached. `--refresh-dependencies` and Maven `-U` help check for updates without wiping the entire cache. For reproducible and secure builds, use explicit versions, controlled repositories, protected credentials, and appropriate dependency locking and verification.
