# Distinguishing Public Repositories, Internal Repositories, Caches, and Local Repositories

When a JVM project declares a dependency such as `org.apache.commons:commons-lang3:3.14.0`, Maven or Gradle must locate the JAR file, POM, and related metadata to compile the application. Those files can pass through several places: Maven Central on the Internet, a repository managed by an enterprise, caches, and a storage directory on the developer's machine. Understanding the role of each place helps choose safe dependency sources, diagnose CI errors, and know to whom a library has been released.

In this lesson, **public repository** and **internal repository** primarily describe artifact distribution scope; **cache** describes copies retained for reuse; **local repository** describes artifact storage on a specific machine. They can coexist within a single dependency resolution workflow.

## 1. Artifacts and GAV Coordinates

A JVM library is typically identified by **GAV** coordinates (Group ID, Artifact ID, Version):

| Component | Example | Role |
| --- | --- | --- |
| `groupId` | `com.example.internal` | Identifier of the publishing group/organization. |
| `artifactId` | `payment-client` | Artifact name within the group. |
| `version` | `1.4.0` | Specific version being used. |

The example `com.example.internal:payment-client:1.4.0` is an **illustrative** coordinate, not a claim that this artifact actually exists. A typical Maven repository organizes files by path:

```text
com/example/internal/payment-client/1.4.0/
  payment-client-1.4.0.pom
  payment-client-1.4.0.jar
```

The POM provides metadata, especially transitive dependencies. Depending on the artifact, `-sources.jar`, `-javadoc.jar`, signatures, and integrity check files may also exist. **Having GAV coordinates does not mean the artifact is present on Maven Central**: coordinates only state what to look for, while repository configuration and access permissions decide where to look.

## 2. How Do the Four Concepts Differ?

| Concept | Example Location | Who Manages and Accesses It? | Primary Purpose | Is It an Official Publishing Location? |
| --- | --- | --- | --- | --- |
| **Public repository** | Maven Central: `https://repo.maven.apache.org/maven2/` | Public service; users normally download artifacts without an account | Distribute libraries to the community | **Yes**, for versions published there |
| **Private/internal repository** | Hosted repository of Nexus Repository, Artifactory, or equivalent service | Owning organization; usually has authentication, authorization, and access policies | Distribute libraries across internal teams and environments | **Yes**, for artifacts the organization publishes to that repository |
| **Cache** | Repository manager's proxy cache; Gradle dependency cache | Maintained automatically by the repository manager or build tool | Reduce network load, speed up repeated resolutions | **No**, a cached copy does not automatically become a new release |
| **Local repository** | Maven: `~/.m2/repository` | The user or build process on that machine | Store downloaded artifacts or artifacts installed by local commands | **No**, valid only on the machine/environment using that repository |

`~` typically represents the user's home directory. In CI, home often belongs to a container or runner; therefore, CI's local repository may start empty on every run.

A real-world system may use an **internal repository in the form of a repository manager**, containing **hosted** repositories for enterprise libraries, **proxy** repositories caching from Maven Central, and **group/virtual** repositories offering a single shared URL for applications. Thus, an internal URL does not necessarily hold only internal artifacts.

## 3. Public Repository: Maven Central

[Maven Central](https://central.sonatype.com/) is the widely used public repository in the JVM ecosystem. Maven includes Central access configuration by default, while Gradle uses Central when projects declare `mavenCentral()` or an equivalent configuration.

An artifact successfully published to Central has coordinates and metadata so others can find and declare it as a dependency. **Downloading from Central** differs from **publishing to Central**. Publishing a library to Central requires a dedicated workflow, including verifying the right namespace, preparing POM/metadata and signatures per the publishing service's requirements, and verifying the release.

Public repositories suit libraries intentionally shared outside the organization. Never place proprietary source code or sensitive internal artifacts onto a public repository just to quickly fix a "dependency not found" error.

## 4. Internal Repositories: Where Enterprises Distribute Libraries

Internal repositories are commonly used for proprietary SDKs, internal build plugins, test builds, and artifacts not yet released to the community. For example, a company might manage these endpoints (URLs illustrative only):

- `https://repo.example.org/repository/maven-releases/`: **hosted** repository for internal release versions.
- `https://repo.example.org/repository/maven-snapshots/`: **hosted** repository for in-development `-SNAPSHOT` builds.
- `https://repo.example.org/repository/maven-central-proxy/`: **proxy** repository to Maven Central, with server-side caching.
- `https://repo.example.org/repository/maven-public/`: **group** repository combining several repositories above into a single shared URL.

Exact endpoint names and configuration depend on the repository manager. Development teams typically have **read** access to many artifacts, while **push/publish** permissions are granted separately to responsible accounts or pipelines. An internal repository can serve fixed release versions, mutable snapshots, or both through separate sub-repositories.

When needing a library that exists only inside the organization, declaring the right repository and access permissions is mandatory. Maven Central cannot magically locate an internal artifact merely because the artifact has a valid name and version.

## 5. Caches: Copies to Accelerate Resolution

Caches can appear in two places:

1. **Client-side:** Maven stores downloaded artifacts in the local repository `~/.m2/repository`; Gradle maintains its own dependency cache, usually under `~/.gradle/caches/modules-2/`. Metadata storage and refresh policies differ between the two tools.
2. **Server-side:** A repository manager uses a proxy repository, fetches artifacts from Central when needed, and stores copies to serve subsequent requests. Multiple runners or developers can share the server-side cache.

The diagram below depicts a common deployment pattern; each build tool has its own algorithms and cache:

```mermaid
flowchart LR
    A["Maven / Gradle project"] --> B["Local storage / client-side cache"]
    B -->|"artifact missing or refresh needed"| G["Repository manager: group URL"]
    G --> H["Internal hosted repository"]
    G --> P["Proxy repository + shared cache"]
    P -->|"no cached copy yet"| C["Public Maven Central"]
```

If Central is temporarily unreachable, a proxy or client cache **may** allow using already cached artifacts; there is no guarantee every required metadata file, plugin, and version is available. Offline modes in Maven (`mvn -o ...`) or Gradle (`./gradlew --offline ...`) also work only if required resources are already cached and valid.

**A cache is not proof of a successful publish.** A JAR sitting in a cache only indicates it was once downloaded or saved there. Caches can be wiped, expire, or fail to carry over across environments. Especially for snapshots and dynamic versions, tools may need to refresh metadata instead of using stale copies indefinitely.

## 6. Local Repositories: Watch Differences Between Maven and Gradle

### Maven: `~/.m2/repository`

Maven uses the local repository to hold resolved dependencies/plugins and artifacts installed via the command:

```bash
mvn clean install
```

This command builds the project and installs artifacts into the Maven repository **on the current machine**. For GAV `com.example.internal:payment-client:1.4.0`, the result may reside at:

```text
~/.m2/repository/com/example/internal/payment-client/1.4.0/
```

Another project on the same machine can resolve that artifact. However, colleagues or CI do not automatically see your `~/.m2/repository` contents. To share with CI and colleagues, publish to an appropriate remote repository.

### Gradle: Separate Cache and `mavenLocal()`

Gradle has its own dependency cache under Gradle User Home (typically `~/.gradle/caches/`); **this is not Maven's `~/.m2/repository` itself**. If you want Gradle to consider the local Maven repository during resolution, you can declare:

```kotlin
repositories {
    mavenLocal()
    mavenCentral()
}
```

This is an intentional choice. Gradle queries declared repositories according to its resolution rules; placing `mavenLocal()` early can cause a locally installed test build to be selected, while a clean CI runner fetches a different build or fails to find the dependency.

For projects using Gradle's `maven-publish` plugin, `./gradlew publishToMavenLocal` publishes into the Maven local repository. That command likewise **does not** upload artifacts to Central or an internal repository.

## 7. Configuring Dependency Resolution in Maven and Gradle

### Maven: Declaring Dependencies and Repositories

Example POM using a hypothetical internal artifact:

```xml
<project>
  <!-- Project identification and other POM configuration omitted -->
  <repositories>
    <repository>
      <id>company-releases</id>
      <url>https://repo.example.org/repository/maven-releases/</url>
    </repository>
  </repositories>

  <dependencies>
    <dependency>
      <groupId>com.example.internal</groupId>
      <artifactId>payment-client</artifactId>
      <version>1.4.0</version>
    </dependency>
  </dependencies>
</project>
```

For public dependencies, Maven can use the default Central configuration. In corporate networks, administrators often route requests to Central through a **mirror/proxy** via `settings.xml`:

```xml
<settings>
  <mirrors>
    <mirror>
      <id>company-central-proxy</id>
      <mirrorOf>central</mirrorOf>
      <url>https://repo.example.org/repository/maven-central-proxy/</url>
    </mirror>
  </mirrors>
</settings>
```

`mirrorOf=central` replaces only the repository with ID `central`. If using `mirrorOf=*`, the mirror replaces matching repositories across the entire configuration: the chosen endpoint must serve **both** internal and public artifacts required by the build. Repository credentials are typically declared in `settings.xml` by matching repository/mirror ID, pulling secrets from a secret management system or CI environment variables; never place tokens in source code or POMs.

### Gradle: Declaring Dependency Sources

Example using Gradle Kotlin DSL (`build.gradle.kts`):

```kotlin
repositories {
    maven {
        name = "companyReleases"
        url = uri("https://repo.example.org/repository/maven-releases/")
        credentials {
            username = providers.environmentVariable("REPO_USER").orNull
            password = providers.environmentVariable("REPO_TOKEN").orNull
        }
        content {
            includeGroup("com.example.internal")
        }
    }
    mavenCentral()
}

dependencies {
    implementation("com.example.internal:payment-client:1.4.0")
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

This is a configuration example requiring real organizational endpoints and credentials to function. The `content` filter restricts which artifact groups are queried at the internal repository; when needing to enforce that a group comes **only** from one source, stricter repository content/exclusive content rules can be used. In multi-project builds, repositories can be configured centrally in `settings.gradle.kts` so modules and CI use them consistently.

In both Maven and Gradle, configuring **reading dependencies** differs from configuring **pushing artifacts**. Adding a repository as a resolution source does not set up a publish target.

## 8. Distinguishing install, deploy, and publish Operations

| Operation | Observable Result | Does It Put the Library on Maven Central? |
| --- | --- | --- |
| `mvn install` | Installs built GAV into the Maven local repository on the machine running the command | No |
| `mvn deploy` | Pushes artifacts to the remote repository configured in `distributionManagement`/corresponding deploy config | Not automatically; depends on configured target and workflow |
| `./gradlew publishToMavenLocal` | Puts configured publication artifacts into Maven local | No |
| `./gradlew publish` | Publishes to repositories configured for the publishing plugin | Not automatically; depends on repository and publishing mechanism |
| Maven Central publishing workflow | Submits release per Central requirements, then verifies public artifacts/GAV | Yes, if completed successfully |

For example, when a team publishes `com.example.internal:payment-client:1.4.0` to an internal hosted repository, projects with access can consume that library. That **does not** turn the version into a public artifact on Maven Central. Conversely, an artifact published to Central can be proxied/cached by an internal repository manager, yet **the original publishing source** remains Central.

For libraries intended for public release, prepare the namespace, POM (name, description, license, project/developer info), required artifacts, and signatures per current process requirements, then inspect the release in Central Portal and verify resolution from a clean environment.

## 9. Situations Easily Confused in Practice

| Situation | Possible Root Cause | How to Check and Handle |
| --- | --- | --- |
| Build runs on machine A yet CI reports `payment-client` not found | Artifact was only `mvn install`ed/published locally on machine A | Publish to internal repository; configure URL and access permissions in CI |
| Project has valid GAV yet Central returns 404 | Artifact not yet published publicly or wrong coordinates/version | Confirm GAV; check whether an internal repository holds the artifact |
| Second build runs faster despite using same dependencies | Maven/Gradle or proxy already cached a copy | Inspect client cache and repository manager; do not infer a new release occurred |
| Gradle runs on personal machine yet fails on clean runner | `mavenLocal()` or personal cache hides missing remote config | Run in a clean environment; ensure dependencies exist in declared repositories |
| Maven reports 401/403 accessing internal repository | Missing/wrong credentials or missing read permissions | Check repository/mirror IDs and CI secrets; contact repo admins if lacking permissions |
| Enabled offline yet build still fails | Missing plugins, metadata, or dependencies in local storage | Run online against approved repositories to populate artifacts before needing offline |
| Artifact is in internal proxy yet outsiders do not see it on Central | Proxy only caches artifacts or hosted repo is internal-only | Distinguish artifact origin and execute public publishing workflow if needed |

Some useful commands:

```bash
# Maven: view actual dependency tree
mvn dependency:tree

# Maven: force checking snapshot/metadata updates per Maven mechanism
mvn -U verify

# Gradle: view dependencies of runtimeClasspath configuration
./gradlew dependencies --configuration runtimeClasspath

# Gradle: test building from existing cache without accessing remote repositories
./gradlew --offline build
```

When diagnosing, start from **GAV → effective repository list → access permissions → cache → actual published release**. Only clear caches when evidence shows the cache is wrong or corrupted; clearing caches unconditionally slows builds and masks root causes.

## 10. Self-Check Scenarios

**Scenario A.** You run `mvn install` for a library, and an application on the same laptop resolves the GAV. A new CI runner reports the artifact does not exist. Where is the artifact, and what needs to be done?

**Answer:** The artifact is in the Maven local repository on the laptop. You must publish it to a remote repository the runner has read access to (typically an internal repository), then configure resolution and credentials for CI.

**Scenario B.** The company provides `https://repo.example.org/repository/maven-public/`, from which both internal libraries and `commons-lang3` can be fetched. Is this URL a public repository or an internal repository?

**Answer:** It is an internal endpoint, likely a **group repository** combining internal hosted repositories and a proxy of Maven Central. `commons-lang3` remains a public artifact originating from Central; copies served via the proxy may have been cached within company infrastructure.

**Scenario C.** A version is present in `~/.gradle/caches/` and an offline build succeeds. Does that prove the version was published to Maven Central?

**Answer:** Not yet. A cache only proves the environment had enough data to resolve/build at that moment. Proving a public release requires verifying the GAV and artifacts on Central from an environment independent of personal caches.

**Scenario D.** The development team wants to share a release with all JVM users outside the company. Is using `publishToMavenLocal` or uploading to an internal hosted repository enough?

**Answer:** No. You must complete the publishing workflow to Maven Central with a verified namespace, POM/metadata, signatures, and release verification. Only when that succeeds can external consumers resolve the artifact via Central or proxies of Central.

When designing a JVM library distribution pipeline, clearly distinguish the **original publishing destination**, **sources consumers are authorized to access**, **which caches exist only for acceleration**, and **state that exists solely on the build machine**. Distinguishing these four roles prevents "works on my machine" failures that cannot be reproduced in CI or downloaded by target users.
