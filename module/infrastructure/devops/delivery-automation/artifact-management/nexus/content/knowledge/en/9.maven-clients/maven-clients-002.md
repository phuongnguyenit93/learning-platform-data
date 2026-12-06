# Distinguishing Library Download Repositories and pluginRepository

> **Chapter:** Maven client
> **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`
> **Context:** Learning to operate Sonatype Nexus Repository to manage, distribute, and control Maven artifacts in the build/release chain, combining hosted, proxy, and group repositories, access permissions, and CI/CD integration.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `<repositories>` and `<pluginRepositories>` in Maven and describe **which type of artifact Maven downloads** from each list.
2. Explain why application dependencies download successfully while build plugins still fail, even though both are Maven artifacts.
3. Distinguish `<dependencies>`, `<build><plugins>`, `<distributionManagement>`, `<mirrors>`, and `<servers>` to avoid misconfiguration.
4. Configure Maven to use a **Maven group repository in Nexus** for both dependencies and plugins, via `pom.xml` or `settings.xml`.
5. Handle differences in release/snapshot policies, Maven local cache, access permissions, plugin prefixes, and metadata.
6. Apply a reproducible configuration for CI/CD pipelines and verify whether Maven still accesses public repositories directly.

## 2. Why Are There Two Repository Lists?

Maven uses JAR/POM artifacts for **two distinct purposes**:

- **Project dependencies:** components an application needs to compile, test, or run. For example, `org.apache.commons:commons-lang3:3.14.0`, `org.junit.jupiter:junit-jupiter-api:5.10.2`.
- **Build plugins (Maven plugins):** executable code that helps Maven carry out a step of the build lifecycle. For example, `org.apache.maven.plugins:maven-compiler-plugin:3.13.0` to compile, `maven-surefire-plugin` to run unit tests, and `maven-deploy-plugin` to publish artifacts.

Both are stored in the **Maven repository layout** with the coordinate structure `groupId:artifactId:version`, `.pom`, `.jar` files, and metadata. However, Maven maintains **two separate download source configurations**:

| Need | Configuration in POM | Configuration in `settings.xml` | Example Artifacts |
| --- | --- | --- | --- |
| Download dependencies, parent POMs, and artifacts used to build the model/project | `<repositories><repository>...` | `<profiles><profile><repositories>...` | `commons-lang3-3.14.0.jar`, BOM/parent POM |
| Find and download Maven build/reporting plugins and components needed to run plugins | `<pluginRepositories><pluginRepository>...` | `<profiles><profile><pluginRepositories>...` | `maven-compiler-plugin-3.13.0.jar` |
| Publish artifacts produced by the project itself | `<distributionManagement><repository>...` and `<snapshotRepository>` | `<servers><server>...` for credentials | `orders-api-1.7.3.jar`, `orders-api-1.7.3.pom` |
| Override the download endpoint of declared/inherited repositories | Do not declare `<mirrors>` in `pom.xml` | `<mirrors><mirror>...` | Redirect `central` to a Nexus group |

**Key takeaway:** `<repositories>` and `<pluginRepositories>` are **two separate download source lists**. They can point to the **same Nexus group URL**, but they do not merge into a single XML element.

### 2.1. Concrete Project Example

```xml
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
      <version>3.13.0</version>
    </plugin>
  </plugins>
</build>
```

Here, `commons-lang3` is an application **dependency**; `maven-compiler-plugin` is a Maven **plugin** executed to compile the project. If a company sets up a Nexus repository containing only application libraries without the required Maven plugins, the build can still fail when running `mvn compile`.

Plugins also have **their own plugin dependencies**. Those are components needed for the plugin to run, and they do not automatically become runtime/compile dependencies of the application. When diagnosing `PluginResolutionException`, you must check the **plugin repository and the artifacts required to resolve the plugin**.

### 2.2. Flow Diagram for Both Artifact Types

```mermaid
flowchart LR
    MVN["Maven CLI / CI"] --> ART["Resolve project dependencies"]
    MVN --> PLU["Resolve Maven build plugins"]
    ART --> RP["repositories / repository"]
    PLU --> PR["pluginRepositories / pluginRepository"]
    RP --> MIR["Mirror selection in settings.xml"]
    PR --> MIR
    MIR --> GROUP["Nexus Maven group"]
    GROUP --> H["Hosted Maven"]
    GROUP --> P["Proxy Maven Central"]
    P --> CENTRAL["Upstream Maven Central"]
    MVN --> PUB["mvn deploy"]
    PUB --> DM["distributionManagement"]
    DM --> REL["Nexus Maven hosted (release/snapshot)"]
```

The diagram shows the logical configuration. In practice, Maven also uses a **local repository** on the build machine to cache artifacts; an artifact already valid in the local cache may not trigger an HTTP request to Nexus.

## 3. Super POM: Why Can Maven Download Without Any Declaration?

Every Maven POM inherits a **Super POM** matching the Maven version. The Super POM declares Maven Central under **both lists**:

```xml
<!-- Abbreviated view of relevant sections in the Super POM -->
<repositories>
  <repository>
    <id>central</id>
    <url>https://repo.maven.apache.org/maven2</url>
  </repository>
</repositories>

<pluginRepositories>
  <pluginRepository>
    <id>central</id>
    <url>https://repo.maven.apache.org/maven2</url>
  </pluginRepository>
</pluginRepositories>
```

Other attributes such as release/snapshot policies depending on the specific Maven version's Super POM are not fully shown in this abbreviated snippet.

This explains a common scenario:

1. A developer adds `<repositories>` pointing to a Nexus group but does **not** add `<pluginRepositories>`.
2. Project dependencies start downloading via Nexus.
3. Build plugins may still download from the **default plugin repository in the Super POM**, usually Maven Central, if no mirror or separate configuration is set.
4. On a laptop with Internet access, the build appears to succeed; on a CI runner with Internet blocked, plugins may fail to resolve.

**Do not assume that because the two default URLs are identical, the two lists share the same configuration.** You must inspect the effective POM, effective settings, and active mirrors.

## 4. XML Definitions: repository and pluginRepository

### 4.1. Declaring Directly in `pom.xml`

A project using Nexus can declare them explicitly:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">

  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>orders-api</artifactId>
  <version>1.7.3</version>

  <!-- Source for downloading project dependencies and POMs -->
  <repositories>
    <repository>
      <id>nexus-dependencies</id>
      <url>https://nexus.example.internal/repository/maven-public/</url>
      <releases><enabled>true</enabled></releases>
      <snapshots><enabled>false</enabled></snapshots>
    </repository>
  </repositories>

  <!-- Source for finding/downloading Maven build plugins -->
  <pluginRepositories>
    <pluginRepository>
      <id>nexus-plugins</id>
      <url>https://nexus.example.internal/repository/maven-public/</url>
      <releases><enabled>true</enabled></releases>
      <snapshots><enabled>false</enabled></snapshots>
    </pluginRepository>
  </pluginRepositories>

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
        <version>3.13.0</version>
      </plugin>
    </plugins>
  </build>
</project>
```

This is an **abbreviated example of repository configuration**, not a complete production project. It assumes `maven-public` contains the Maven Central proxy and required hosted repositories, and that the user has read permission. Both lists point to the **same group** because the group holds both libraries and plugins compatible with the Maven layout.

You can configure **two different endpoints** if the enterprise governs allowed plugins more strictly than dependencies, but each endpoint must contain all components needed for its request type. For example, `maven-dependencies-group` for libraries and `maven-approved-plugins` for vetted plugins. You must also consider the dependencies used by the plugins themselves and metadata for version/prefix lookup.

### 4.2. Why Adding Only `<pluginRepositories>` Is Still Not Enough

If you declare only `<pluginRepositories>` without configuring `<repositories>` or a mirror, project dependencies may continue to be fetched from the default Central. That is the exact inverse misconfiguration: plugins route through Nexus, while libraries go straight to the Internet.

A system requiring all downloads to go through Nexus should use **`settings.xml` with a mirror** for centralized control, or ensure both lists are fully declared/inherited and verify the effective configuration.

### 4.3. Release/Snapshot Attributes

Both `<repository>` and `<pluginRepository>` can include:

```xml
<releases>
  <enabled>true</enabled>
  <updatePolicy>daily</updatePolicy>
  <checksumPolicy>fail</checksumPolicy>
</releases>
<snapshots>
  <enabled>false</enabled>
</snapshots>
```

- `enabled` controls whether Maven considers the source for **releases** or **snapshots**.
- `updatePolicy` controls checking for metadata/artifact updates from the **Maven client side**: for example `always`, `daily`, `interval:X`, `never`.
- `checksumPolicy` adjusts the reaction to checksum issues, such as `fail` or `warn`; check how the Maven/Nexus version and upstream provide checksums.

**Maven client policies differ from Nexus proxy caching.** Changing `updatePolicy` on the client is not equivalent to **Maximum Metadata Age** or **Negative Cache TTL** on Nexus. Even if the client chooses to refresh, if Nexus still holds a negative cache entry, a newly published package may remain invisible.

## 5. Recommended Organizational Approach with Nexus: Maven Mirror

### 5.1. Why Are Mirrors Useful?

Instead of modifying `pom.xml` across hundreds of projects, an administrator can create a Maven group such as:

```text
maven-releases        hosted: internal release artifacts
maven-snapshots       hosted: internal snapshots
maven-central-proxy   proxy: Maven Central
maven-public          group: read endpoint for Maven clients
```

Then configure **`settings.xml` on developer machines and CI runners**:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <name>Company Nexus Maven Group</name>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

Maven uses `mirrorOf=*` to redirect requests for **applicable remote repositories** to the mirror endpoint, covering both dependency and plugin sources. `nexus-public` must be a group with sufficient members containing the required artifacts. A mirror configuration routes plugin requests through Nexus even when the Super POM defines default `<pluginRepositories>` pointing to Central.

**Common pitfall:** a Maven `mirror` is an **endpoint replacement rule**. It does not aggregate content from multiple URLs on its own. To combine hosted and proxy repositories, you must configure a **Nexus group**, then point the mirror to that group.

### 5.2. Common `mirrorOf` Rules

| Value | Scope Matched | When to Use |
| --- | --- | --- |
| `central` | Repository with ID `central` | Only want to replace Central; custom repos may still go direct |
| `*` | All repository IDs | Require all remote downloads to go through one Nexus group |
| `external:*` | Repositories outside localhost and not `file:` | Want to keep repositories used for local integration |
| `*,!internal-special` | Most repositories, except ID `internal-special` | Approved exception is needed |
| `external:http:*` | External HTTP remotes (Maven 3.8.0+) | Often used to block/control insecure HTTP sources |

When multiple mirror rules exist, Maven prioritizes an exact repository ID match followed by matching wildcard rules in order; avoid confusing overlapping configurations. For multi-condition syntax, write `*,!internal-special` **without arbitrary spaces** between tokens.

**Do not use `mirrorOf=central` and claim all requests go through Nexus** if the project or parent POM declares other repositories. Use `external:*` or `*` according to network policy, combined with observing actual logs/requests.

### 5.3. Snapshots Require Two Layers of Configuration

Even when `maven-public` in Nexus contains `maven-snapshots`, a Maven client **may fail to download snapshots** if the corresponding repository in the effective POM/settings has `<snapshots><enabled>false</enabled>`. A mirror replaces the URL; it **does not automatically enable a disabled snapshot policy**.

Sonatype's example for **reading both releases and snapshots from a single group** uses a mirror combined with a profile that overrides the Super POM's `central` definition and enables snapshots for both source types.

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>

  <profiles>
    <profile>
      <id>use-nexus</id>
      <repositories>
        <repository>
          <id>central</id>
          <url>https://invalid.example/placeholder</url>
          <releases><enabled>true</enabled></releases>
          <snapshots><enabled>true</enabled></snapshots>
        </repository>
      </repositories>
      <pluginRepositories>
        <pluginRepository>
          <id>central</id>
          <url>https://invalid.example/placeholder</url>
          <releases><enabled>true</enabled></releases>
          <snapshots><enabled>true</enabled></snapshots>
        </pluginRepository>
      </pluginRepositories>
    </profile>
  </profiles>

  <activeProfiles>
    <activeProfile>use-nexus</activeProfile>
  </activeProfiles>
</settings>
```

In the example above, the URL `https://invalid.example/placeholder` is intentionally a **non-connectable value**: the `*` mirror must replace it with the Nexus group. If the mirror is not applied, the build fails and settings must be fixed rather than connecting directly to this URL.

Enable snapshot plugins only if the development workflow truly requires them; for production, prefer release plugins with explicit versions. If snapshots are not required, the simpler mirror example in section 5.1 is a lower-risk configuration.

### 5.4. Mirroring and Cases Where It Should Not Be Applied Blindly

- If integration tests require `file:` or localhost repositories, `mirrorOf=*` may redirect unexpectedly; consider `external:*` per organizational policy.
- If a parent POM or plugin declares a special remote repository that the Nexus group does not proxy, the build may fail even though the package exists on the Internet.
- Some artifacts/plugins live on partner repositories requiring upstream credentials: the Nexus proxy must be configured properly by an administrator, or an approved exception granted.
- Developer machine settings may differ from CI runners. Having `~/.m2/settings.xml` on a laptop does not prove the runner uses the same mirror.
- When using another repository manager, the mirror must point to that system's repository group; do not point directly at a hosted repository containing only internal products.

## 6. `settings.xml`, `servers`, and Nexus Access Permissions

**`settings.xml`** lives at the user level (`~/.m2/settings.xml`) or global Maven installation; CI usually provides a dedicated file via the `-s` flag. For a private Nexus group, Maven needs credentials to read dependencies and plugins.

### 6.1. Authentication When Using a Mirror

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>

  <servers>
    <server>
      <id>nexus-public</id>
      <username>${env.NEXUS_READ_USER}</username>
      <password>${env.NEXUS_READ_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

**`server.id` must match `mirror.id`** when requests are routed to Nexus by a mirror. When no mirror is used, `server.id` matches the repository ID of the corresponding `<repository>` or `<pluginRepository>`.

`${env.NEXUS_READ_USER}` and `${env.NEXUS_READ_PASSWORD}` use the environment variable interpolation syntax supported by Maven in settings. Keep **no real secrets** in templates; CI must inject variables from a secret manager into the Maven process. Settings files containing real passwords or populated secrets must still have restricted file permissions and must never be committed to Git.

### 6.2. Publish Permissions: Separate Configuration

The **download** path differs from **publish**. `maven-deploy-plugin` may be downloaded via `pluginRepositories` or a mirror, but the **destination it publishes to** comes from `distributionManagement` or a corresponding deploy override mechanism.

Example `pom.xml`:

```xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.internal/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.internal/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

Additional credentials in `settings.xml` for the release pipeline:

```xml
<servers>
  <server>
    <id>nexus-releases</id>
    <username>${env.NEXUS_PUBLISH_USER}</username>
    <password>${env.NEXUS_PUBLISH_PASSWORD}</password>
  </server>
  <server>
    <id>nexus-snapshots</id>
    <username>${env.NEXUS_PUBLISH_USER}</username>
    <password>${env.NEXUS_PUBLISH_PASSWORD}</password>
  </server>
</servers>
```

This is an **XML snippet**, not a standalone complete `settings.xml`. If combining with section 6.1, place all `<server>` elements inside a **single** `<servers>` element in a valid file.

Maven chooses `snapshotRepository` for versions ending in `-SNAPSHOT`, and `repository` for release versions. The publish account only needs write permission on the corresponding hosted repository and appropriate read permission; do not grant Nexus admin rights to resolve plugin download errors.

## 7. Using a `settings.xml` Profile Instead of a Mirror

In some systems, administrators want to **select separate endpoints** for project dependencies and build plugins rather than applying a global mirror. A profile can be configured in settings:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <profiles>
    <profile>
      <id>company-repositories</id>
      <repositories>
        <repository>
          <id>company-dependencies</id>
          <url>https://nexus.example.internal/repository/maven-dependencies-group/</url>
          <releases><enabled>true</enabled></releases>
          <snapshots><enabled>false</enabled></snapshots>
        </repository>
      </repositories>
      <pluginRepositories>
        <pluginRepository>
          <id>company-plugins</id>
          <url>https://nexus.example.internal/repository/maven-approved-plugins/</url>
          <releases><enabled>true</enabled></releases>
          <snapshots><enabled>false</enabled></snapshots>
        </pluginRepository>
      </pluginRepositories>
    </profile>
  </profiles>

  <activeProfiles>
    <activeProfile>company-repositories</activeProfile>
  </activeProfiles>
</settings>
```

**Operational warning:** simply adding two repositories in a profile **does not eliminate all inherited sources** from the POM, parent POM, and Super POM. If you need to guarantee every request goes through internal repositories, design an appropriate mirror and verify the effective model/network traffic. You must also ensure that `maven-dependencies-group` and `maven-approved-plugins` exist and contain all required content; these are illustrative names only.

A profile only takes effect when activated via `<activeProfiles>`, `-Pcompany-repositories`, or a matching activation rule. A profile present in the file but inactive provides no additional repositories to the build.

## 8. How Maven Resolves Dependencies and Plugins in CI

### 8.1. Typical Build Lifecycle

```mermaid
sequenceDiagram
    autonumber
    participant CI as CI runner
    participant MVN as Maven
    participant LOC as Local ~/.m2/repository
    participant NEX as Nexus Maven group
    participant UP as Upstream (via proxy)
    CI->>MVN: mvn -B -s settings-nexus.xml verify
    MVN->>LOC: Check project dependencies
    opt Missing or needs refresh
        MVN->>NEX: GET dependency/POM/metadata
        NEX->>UP: Query on proxy miss/stale
        UP-->>NEX: Artifact
        NEX-->>MVN: Artifact
        MVN->>LOC: Store artifact
    end
    MVN->>LOC: Check compiler/surefire plugins
    opt Missing or needs refresh
        MVN->>NEX: GET plugin/POM/dependencies
        NEX->>UP: Query on proxy miss/stale
        UP-->>NEX: Artifact
        NEX-->>MVN: Plugin artifact
        MVN->>LOC: Store plugin
    end
    MVN-->>CI: Build/test result
```

Abbreviated diagram: in practice Maven may also download parent POMs, BOMs, plugin prefix metadata, extensions, and other artifacts before running a goal; Maven selects repositories from effective settings/POM and then applies mirrors before accessing remote endpoints.

### 8.2. Why a "Warm" Cache Hides Misconfiguration

Maven stores dependencies and plugins in the **local repository** (defaulting typically to `~/.m2/repository`). On a laptop with many prior builds, the compiler plugin may already be in the cache. Even if `pluginRepositories` or the mirror is misconfigured, the build still succeeds if no further fetch is needed.

To test the actual download path, use an **empty isolated local repository for the test**, for example:

```bash
# Run inside the test project; the /tmp/maven-nexus-test directory
# must be writable by the pipeline and removable after the test.
mvn -B -s settings-nexus.xml \
  -Dmaven.repo.local=/tmp/maven-nexus-test \
  org.apache.maven.plugins:maven-dependency-plugin:3.7.1:resolve
```

This command invokes a **plugin with explicit coordinates/version** and resolves project dependencies. It is a combined check: Maven must download the plugin and its dependencies, then download the project dependencies. Choose a plugin version compatible with the lab's Maven/JDK; if the tool already resides in the test local cache, the result does not reflect a fresh fetch.

A command to test real compilation/testing:

```bash
mvn -B -s settings-nexus.xml \
  -Dmaven.repo.local=/tmp/maven-nexus-test-verify \
  verify
```

If the project has unpinned plugin versions or plugins/snapshots from an external repository, failures may come from the build definition rather than Nexus alone. Read the error by checking the **artifact coordinates and the repository selected by Maven**.

### 8.3. Pinning Plugin and Dependency Versions

Declare explicit versions for build plugins and essential dependencies in `pom.xml` or a controlled parent/BOM/`pluginManagement`:

```xml
<build>
  <pluginManagement>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-surefire-plugin</artifactId>
        <version>3.2.5</version>
      </plugin>
    </plugins>
  </pluginManagement>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-surefire-plugin</artifactId>
    </plugin>
  </plugins>
</build>
```

`pluginManagement` defines inherited or applied plugin versions/configurations when used; do not assume every plugin listed in `pluginManagement` runs automatically. Maven also binds default plugins by packaging/lifecycle; pinning required plugins makes builds more predictable.

If artifact provenance/signatures and dependency checks are required, integrate CI with the appropriate scanner/policy; a Nexus repository group only centralizes **storage/distribution** and does not automatically verify plugin safety.

## 9. Procedure for Inspecting Effective Repositories

When suspecting Maven is not using Nexus properly, investigate in order:

1. **Identify which settings Maven actually uses:** `-s path`, user settings, global settings, container/Jenkins tool config. Note that CI and a laptop may differ.
2. **Inspect effective settings:** confirm `mirrors`, `servers`, active profiles, URLs, and repository IDs.
3. **Inspect effective POM:** confirm `repositories`, `pluginRepositories`, release/snapshot policies, and sources from parent/Super POM.
4. **Re-run with an isolated local cache:** rule out pre-existing cached artifacts.
5. **Cross-check Nexus-side logs:** do requests reach the right group/proxy? Are there 401/403/404/5xx errors, negative caches, or offline upstreams?
6. **Check Nexus policies:** group members, version policy, account read permissions, TLS, Maven layout.
7. **Fix only the appropriate layer:** POM/settings to change sources; role/privilege to fix permissions; proxy cache to handle stale entries; hosted/`distributionManagement` to fix publishing.

Example inspection commands:

```bash
mvn -B -s settings-nexus.xml help:effective-settings
mvn -B -s settings-nexus.xml help:effective-pom -Dverbose
```

Both commands use **maven-help-plugin**; therefore, if plugin resolution is broken and the plugin is not in the local cache, the inspection command itself may fail. In that case, inspect the settings/POM files, parent POMs, and existing logs manually, or use an environment that already has the help plugin to audit configuration.

**Do not paste raw effective-settings or debug logs into public channels:** even though some Maven versions mask secrets, output may still expose internal endpoints, parameters, or sensitive data. Redact/classify information before sharing.

## 10. Common Errors: Reading Messages Accurately

| Symptom / Log | Affected Resource | Causes to Check | Remediation |
| --- | --- | --- | --- |
| `Could not resolve dependencies for project ...` | Application dependencies | `<repositories>`, mirror, group, version, policy, auth, cache | Check dependency coordinates and where Maven fetches from |
| `PluginResolutionException` or `Plugin ... could not be resolved` | Build plugin or plugin dependency | `pluginRepositories`, mirror, plugin version, auth, group members | Verify plugin POM/JAR and its dependencies via Nexus |
| `No plugin found for prefix 'foo'` | Plugin prefix metadata/discovery | Plugin group undeclared, missing metadata/plugin repo, wrong goal name | Use full coordinates; check `pluginGroups` and plugin repositories |
| `Failed to execute goal ...` | Plugin was found and started running | Plugin execution error, JDK, project/source/test issue | Read stack trace/goal; do not assume Nexus is at fault |
| `401 Unauthorized` | Dependency or plugin | Missing credentials, `server.id` mismatch with mirror/repository ID | Check settings and Nexus read permissions |
| `403 Forbidden` | Dependency or plugin | Account lacks privilege, or repository policy | Check roles/privileges, endpoint, and enabled policies |
| `404 Not Found` | Artifact/POM/metadata | Wrong version/coordinates, missing group member, missing upstream, negative cache | Check upstream, cache, release/snapshot policy |
| `Plugin ... not found` only on CI | Plugin repository / cache | Laptop cached it, CI lacks mirror or Internet access | Compare effective settings and test with isolated cache |
| Snapshot dependencies work but snapshot plugins are missing | Snapshot plugin | `snapshots` disabled in `pluginRepositories` | Enable under control, check group and TTL |
| Maven downloads dependencies via Nexus but plugins go to Internet | Plugin repository defaults | Only `<repositories>` declared, no mirror configured | Configure `mirrorOf=*` or matching plugin repository |
| `Non-resolvable parent POM` | Parent POM | Parent missing locally/relativePath, wrong dependency repo/mirror | Check parent coordinates and project repository sources |
| `No plugin descriptor found` or `Invalid plugin descriptor` | Plugin content | Wrong packaging/corrupt artifact, broken cache, or bad upload | Verify plugin version, POM/JAR, and checksum |
| `PKIX path building failed` | HTTPS to Nexus or upstream | Truststore/CA/TLS chain | Install trusted CA per policy; do not disable TLS verification |
| `Blocked mirror for repositories ...` | Insecure HTTP repository | Maven default block or mirror blocked policy | Switch source to HTTPS and a valid endpoint |
| New version still reported missing despite `-U` | Local or Nexus cache | Client `.lastUpdated`, Nexus negative cache, missing upstream | Check both cache tiers; selectively invalidate Nexus if needed |

### 10.1. What Does `-U` Help With, and What Does It Not?

The `-U` flag tells Maven to check for updates to snapshots and missing releases depending on Maven/version behavior; it is helpful when metadata or prior failures were cached. **`-U` does not force Nexus proxy to clear its negative cache** and does not cause upstream to publish an artifact.

For example, when a plugin was just published upstream but the client reports it missing:

1. Verify the plugin coordinates/version actually exist on upstream.
2. Check the group/hosted/proxy repository holding the plugin and its release/snapshot policy.
3. Check Nexus negative cache or metadata cache; invalidate cache on the specific repository when justified.
4. Re-run the client with `-U` or an isolated local cache as appropriate.
5. Read logs to distinguish a missing plugin, bad certificate, missing permission, or plugin runtime error.

Do not delete the entire `~/.m2` across a CI fleet or wipe all Nexus caches/blobs just to resolve one missing artifact.

## 11. Comparison with Commonly Confused Configurations

| Configuration | What It Specifies | Primary Effect | What It Does **Not** Do Automatically |
| --- | --- | --- | --- |
| `<dependencies>` | Specific project libraries | Joins classpath and dependency graph by scope | Does not select remote URLs directly |
| `<repositories>` | List of repos for project dependencies/POMs | Gives Maven sources to resolve dependencies | Does not force plugins to use the same sources |
| `<build><plugins>` | Which plugins and goals/configs execute | Build behavior | Does not declare where to download plugins |
| `<pluginManagement>` | Manage plugin versions/configs across POM hierarchy | Plugin conventions | Does not execute all listed plugins automatically |
| `<pluginRepositories>` | List of repos to find/download Maven plugins | Plugin resolution | Does not govern where project dependencies are fetched |
| `<mirrors>` in settings | Replaces endpoints of matched repositories | Can route both dependencies and plugins to Nexus | Does not merge artifacts or enable snapshot policy |
| `<servers>` in settings | Credentials by repository/mirror ID | Authenticates download or publish | Does not select artifacts/versions |
| `<distributionManagement>` | Release/snapshot publish destination | `mvn deploy` and publishing | Does not decide where to fetch compiler plugin |
| `maven-public` (Nexus group) | Hosted/proxy members of the same Maven format | Aggregates content for reading | Not a normal artifact publish target |
| `maven-releases` (hosted) | Stores releases published by CI | Distributes internal artifacts | Does not proxy all plugins on Central |
| Maven local `~/.m2/repository` | Artifact cache on build machine | Reduces remote requests when valid | Does not replace Nexus in an organization |

## 12. Securing Plugins in the Software Supply Chain

Maven plugins are **code executed inside the build process**; therefore, a malicious or compromised plugin can directly affect source code, the CI environment, and sensitive data. Separating repositories helps govern plugins intentionally:

- **Restrict plugin sources:** administrators approve appropriate remote proxies/groups, preventing runners from connecting freely to the Internet.
- **Pin plugin versions:** use specific tested versions, considering checksums/signatures/provenance and approved-artifact policies.
- **Separate read/publish accounts:** runners only have permission to read from the group; release pipelines write to the proper hosted target. Do not use a Nexus admin account.
- **Protect CI secrets:** do not run untrusted plugins with broad credentials; isolate runners and issue short-lived tokens where possible.
- **Maintain audit trails:** record commit, build run, Maven/JDK versions, plugin/dependency versions, and published artifact coordinates.
- **Audit dependencies:** software composition analysis, SBOMs, and vulnerability policies aid review, but base Nexus Repository does not automatically audit and sign all plugins.
- **Control repository IDs:** libraries/parents may declare extra repositories; proper mirror policies limit direct downloads from unauthorized sources.
- **Do not use snapshot plugins in release pipelines** unless strict version pinning, approval, and rollback processes exist.

**A plugin repository is a build risk control point**, not merely an XML configuration detail. An application dependency might only load at runtime, whereas a Maven plugin executes immediately inside the pipeline where it has access to code, artifacts, and credentials.

## 13. Lab Exercise: Finding and Fixing a Missing Plugin Issue with Nexus

**Objective:** prove `<repositories>` and `<pluginRepositories>` are two independent download sources; verify that a shared mirror resolves the issue and ensures both plugins and libraries route through Nexus.

**Prerequisites:** a lab Nexus Repository 3 instance, Maven 3.x/4.x per environment, a small Java project, and a Maven group `maven-public` proxying Maven Central. Use `nexus.example.internal` as a placeholder and replace with your actual endpoint. Practice only on test projects/runners.

### Step 1 — Declare Dependency and Plugin

In `pom.xml`, declare `commons-lang3` as a dependency and `maven-compiler-plugin` as a plugin as in section 2.1, pinning a JDK-compatible version. Configure `<repositories>` pointing to the Nexus group, **without** adding `<pluginRepositories>` yet.

**Expected observation:** the dependency downloads via Nexus; the plugin may use the Super POM default and continue reaching Central. If the plugin is already cached locally, you must use an isolated local repository to observe real downloads.

### Step 2 — Inspect Effective POM and Logs

Run `mvn help:effective-pom -Dverbose` if the Help Plugin is already available or resolvable. Observe `repositories` and `pluginRepositories` after inheritance/profiles. Check the logs for where `commons-lang3` and `maven-compiler-plugin` are downloaded. Record which URL is actually used, rather than just reading URLs in the POM.

If the runner has restricted outbound access and the plugin is not in the local cache, a plugin resolution failure may occur; this is the exact scenario to analyze.

### Step 3 — Add a Mirror via `settings.xml`

Create `settings-nexus.xml` with `mirrorOf=*` and the Nexus group URL as in section 5.1. If the group is private, add a `<server>` with a matching ID and CI-provided secret.

```bash
mvn -B -s settings-nexus.xml \
  -Dmaven.repo.local=/tmp/maven-nexus-lab \
  verify
```

Inspect Nexus requests (if you have access to logs/metrics), Maven logs, and build results. Both newly downloaded dependencies and plugins must route through the group when the mirror is properly configured.

### Step 4 — Test a Misconfigured Snapshot Scenario

In a dedicated lab, test a **snapshot plugin** present only in a controlled snapshot hosted repo. If `<pluginRepositories>`/effective policy disables snapshots, the plugin may fail to resolve even though the Nexus group contains it. Enable snapshots per appropriate policy in a profile and observe the difference; do not introduce unapproved snapshot plugins into production releases.

### Step 5 — Write a Short Report

| Test | Maven Dependency Source | Maven Plugin Source | Build Result | Explanation |
| --- | --- | --- | --- | --- |
| Only `<repositories>` in POM | Record from log | Record from log | Pass/Fail | Super POM has a separate plugin repository |
| Added matching `<pluginRepositories>` | Record from log | Record from log | Pass/Fail | Both lists explicitly declared |
| Used `mirrorOf=*` to `maven-public` | Record from log | Record from log | Pass/Fail | Mirror replaces endpoint for both |
| Snapshots disabled in plugin repo | Record from log | Record from log | Pass/Fail | Maven snapshot policy |
| Snapshots enabled in lab plugin repo | Record from log | Record from log | Pass/Fail | Changed effective policy |

If no self-managed snapshot plugin is available, you may omit the last two rows, but you must explain snapshot policy theory and describe how to verify it in an appropriate lab.

## 14. Common Enterprise Scenarios

### Scenario A: Laptop Works, Jenkins Runner Fails on Compiler Plugin

A developer declares Nexus `maven-public` in the POM's `<repositories>`. The laptop builds fine. On a Jenkins runner with Internet blocked, `maven-compiler-plugin` is not cached, so Maven reports a plugin resolution error.

**Analysis:** `<repositories>` for dependencies does not guarantee plugins download from the same place. The Super POM still provides a default plugin repository. Check Jenkins effective settings; configure `mirrorOf=*` pointing to the Nexus group or proper `<pluginRepositories>`, then test with an isolated local cache. Verify the group includes a Maven Central proxy and read permissions.

### Scenario B: Plugin Exists in Hosted Repo but Still Reported Missing

The DevOps team uploads plugin version `2.0-SNAPSHOT` to `maven-snapshots`. Maven group `maven-public` contains that hosted repo; dependency snapshots work, but plugin `2.0-SNAPSHOT` fails.

**Analysis:** snapshot policy for plugin sources may still be disabled. Check effective `<pluginRepositories>`, active profiles, mirror, group members, and metadata; enable plugin snapshots only where needed. Being able to download snapshot dependencies does not imply plugin snapshots are enabled.

### Scenario C: `mvn deploy` Downloads Plugin via Nexus but Upload Fails

`maven-deploy-plugin` resolves successfully from `maven-public`. When publishing `orders-api:1.7.3`, Maven returns `401` or `403` from `maven-releases`.

**Analysis:** plugin download uses the plugin repo/mirror. Publishing gets its target from `distributionManagement` and credentials from the `server.id` for `nexus-releases`. Check the CI publish account, roles/privileges, version policy, and release immutability. Do not alter `pluginRepository` to fix deploy permissions.

### Scenario D: Plugin Prefix `foo:run` Not Recognized

A custom Maven plugin with coordinates `com.acme.build:foo-maven-plugin:1.2.0` is stored in a hosted repository. Running `mvn foo:run` reports no plugin found for prefix `foo`, while invoking full coordinates resolves.

**Analysis:** prefix discovery uses plugin groups and metadata; `settings.xml` may need `<pluginGroups><pluginGroup>com.acme.build</pluginGroup></pluginGroups>`, alongside appropriate `pluginRepositories`/mirror. Also verify the plugin descriptor and prefix metadata. To isolate prefix discovery issues, test a command like `mvn com.acme.build:foo-maven-plugin:1.2.0:run` and verify the plugin actually has a `run` goal.

### Scenario E: Mirror Added but SNAPSHOTs Still Fail

An admin adds `mirrorOf=*` to a group containing snapshots. Release builds succeed, while a project requesting `1.4-SNAPSHOT` still reports not found.

**Analysis:** a mirror only replaces the endpoint; check `<snapshots><enabled>true</enabled>` in the appropriate effective repository, group membership, auth, version policy, and Nexus negative/metadata cache. Do not rely on `-U` as the sole fix.

## 15. Maven Client Configuration Checklist with Nexus

- [ ] Know that **library download repositories** are `<repositories>/<repository>`; **plugin repositories** are `<pluginRepositories>/<pluginRepository>`.
- [ ] Know that the Maven Super POM defaults to Central for both repository types.
- [ ] Nexus Maven group includes the required hosted/proxy members, all sharing the Maven format and clear policies.
- [ ] Use `settings.xml` with an appropriate mirror to route dependencies and plugins to Nexus on both laptops and CI, if centralization is required.
- [ ] `mirrorOf=*` has been tested against internal/`file:`/local repository cases, with approved exclusions if needed.
- [ ] Release/snapshot policies in effective POM/settings match dependency and plugin needs; do not assume a mirror enables snapshots.
- [ ] If the group requires auth, `server.id` matches `mirror.id`; credentials are pulled from a secret store.
- [ ] `distributionManagement` publishes to a hosted repo, and the deploy account has least-privilege access; never publish to a group.
- [ ] Critical plugin and dependency versions are pinned, with review/provenance aligned with security policy.
- [ ] Checked `help:effective-settings`, `help:effective-pom` when possible, and verified actual URLs in logs.
- [ ] Tested with a clean local repository to prevent Maven local cache from masking misconfigurations.
- [ ] On build failures, clearly separate dependency resolution, plugin resolution, plugin prefix, plugin execution, and publish permissions.
- [ ] Have a procedure to inspect Maven local cache, Nexus proxy cache, upstream, and TLS/auth before invalidating or purging data.
- [ ] CI records Maven/JDK versions, POM/parent, provided settings, and artifact/version info for audit.

## 16. References

1. [Apache Maven — POM Reference](https://maven.apache.org/pom.html): `<repositories>`, `<pluginRepositories>`, `<distributionManagement>`, and build declarations.
2. [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): `<servers>`, `<mirrors>`, `<profiles>`, repository IDs, and plugin repositories in settings.
3. [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html): `mirrorOf`, `*`, `external:*`, and endpoint replacement mechanics.
4. [Apache Maven — Setting up Multiple Repositories](https://maven.apache.org/guides/mini/guide-multiple-repositories.html): download source ordering, inheritance, effective settings/POM, and mirrors.
5. [Apache Maven — Super POM](https://maven.apache.org/ref/3-LATEST/maven-model-builder/super-pom.html): default Central definitions in `repositories` and `pluginRepositories`.
6. [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): configuring Maven groups, proxy/hosted repos, and `settings.xml` mirrors for Nexus Repository.

## 17. Conclusion

`<repositories>` answers **where Maven looks for libraries and project artifacts**; `<pluginRepositories>` answers **where Maven looks for plugins to run the build**. Both artifact types use a similar Maven repository layout and can be served by the same **Nexus Maven group**, yet Maven maintains two distinct source lists. When all requests must be centralized through Nexus, `settings.xml` with an appropriate mirror is the primary mechanism; you must also check release/snapshot policies, credentials, local cache, and the effective POM to avoid builds that only pass on a single machine.

To operate a reliable CI/CD pipeline, always separate **dependency download**, **plugin download**, and **artifact publish** as three distinct flows to inspect. Distinguishing them properly speeds up troubleshooting and reduces the risk of downloading plugins directly from unmanaged sources.
