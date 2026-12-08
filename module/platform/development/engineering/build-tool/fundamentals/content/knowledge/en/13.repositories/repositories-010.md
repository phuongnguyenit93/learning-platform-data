# Artifact Not Found, Transfer Failures, and Stale Metadata in the Cache

Gradle and Maven fetch dependencies from repositories such as Maven Central or internal repositories. During a build, the tool must locate the right artifact coordinates, read metadata describing versions and dependencies, and then download the required files into the local cache. If any step in this chain runs into trouble, the build may report an artifact not found, fail to transfer files, use stale metadata, or continue failing even after the repository has been updated.

These failures are often lumped together as "repository errors," yet their root causes can differ widely: wrong dependency coordinates, unpublished artifacts, undeclared repositories, invalid credentials, proxy/TLS/DNS errors, unrefreshed metadata, or caches storing a previous failed attempt. To fix them properly, determine which artifact the tool is looking for, in which repository, whether it is reading metadata or downloading content files, and which cache affects the current build.

## 1. Artifacts, Coordinates, and Repositories

An **artifact** is an output stored and distributed so other builds can use it. For Java, artifacts are commonly JARs, WARs, ZIPs, POMs, or module metadata. A library can consist of multiple files: a JAR holding bytecode, a POM describing Maven dependencies, Gradle Module Metadata describing variants, and checksum/signature files.

### 1.1. Maven Coordinates of an Artifact

A Maven dependency is typically identified by these components:

- `groupId`: namespace or publishing group.
- `artifactId`: artifact name.
- `version`: version.
- `type`/`packaging`: file type, typically `jar`, `pom`, `war`, or another type.
- `classifier`: additional variant if present, such as `sources`, `javadoc`, or `tests`.

Example:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>customer-client</artifactId>
    <version>2.4.1</version>
</dependency>
```

The shorthand coordinates are `com.example:customer-client:2.4.1`. In the default Maven repository layout, these components map to the corresponding path:

```text
com/example/customer-client/2.4.1/
    customer-client-2.4.1.pom
    customer-client-2.4.1.jar
```

If a `sources` classifier is used, the file may be `customer-client-2.4.1-sources.jar`. Coordinates with the right name but the wrong version, classifier, or packaging can still cause the tool to search for a non-existent file.

### 1.2. Repositories Store and Distribute Artifacts

A repository is a source that Gradle/Maven queries for metadata and artifact files. Common types:

| Repository Type | Purpose |
|---|---|
| Public repository | Provides public libraries, such as Maven Central |
| Private repository | Stores internal libraries or access-restricted artifacts |
| Proxy/cache repository | Acts as an intermediary, caching and governing access to external repositories |
| Local Maven repository | Stores locally installed or downloaded artifacts on disk, usually at `~/.m2/repository` |
| Gradle dependency cache | Caches metadata and artifacts resolved/downloaded by Gradle inside Gradle User Home |

A repository does not necessarily host every file at the exact same address. The tool may query metadata first, then download the POM/module metadata, JAR, checksum, or signature from their corresponding URLs.

### 1.3. Distinguishing Dependency Artifacts from Project Artifacts

A dependency artifact is a file the project needs to download for compiling or running. A project artifact is the file produced by the current build itself. When published, a project artifact is uploaded to a repository so other projects can consume it as a dependency.

A project building successfully locally does not prove the artifact has been published to a repository. For instance, `mvn package` builds a JAR in `target/`, while `mvn install` puts it in the local Maven repository. For another project on a different machine or CI to download it from a remote repository, the artifact must be published/deployed to a shared repository and the coordinates must match.

## 2. Artifact Resolution and Download Flow

When encountering a dependency, the build tool does more than look up a single JAR file. It must resolve coordinates, versions, metadata, and transitive dependencies.

General flow:

```mermaid
flowchart TD
    A["Dependency declaration"] --> B["Select configuration / scope"]
    B --> C["Resolve module metadata"]
    C --> D["Select version and variant"]
    D --> E["Locate artifact file"]
    E --> F["Download via repository / mirror"]
    F --> G["Verify content / checksum"]
    G --> H["Store in local cache"]
    H --> I["Place on classpath or into packaging"]
```

An error at each stage manifests differently:

- Cannot find module/version: wrong coordinates, repository lacks the artifact, or metadata does not list the version.
- Cannot download metadata: network, HTTP, TLS, proxy, credentials, or repository error.
- Metadata found yet JAR missing: incomplete publish, out-of-sync mirror, or metadata pointing to the wrong artifact.
- File downloaded yet checksum mismatches: corrupted file, proxy/mirror returning different contents, or repository issue.
- Cache holds stale state: the tool has not rechecked the remote per update policy/TTL or is running offline.

It is critical to pinpoint whether the failure is in metadata or the artifact file itself. "Could not find artifact" and "Could not transfer artifact" do not always share the same root cause.

## 3. Common Error Types and How to Read Messages

### 3.1. Artifact Not Found (404 / Not Found)

Messages may look like:

```text
Could not find com.example:customer-client:2.4.1.
Searched in the following locations:
  https://repo.example.com/maven2/com/example/customer-client/2.4.1/customer-client-2.4.1.pom
```

Common causes:

- Wrong `groupId`, `artifactId`, version, or classifier.
- Artifact not yet published, publish incomplete, or deleted.
- Required repository not declared in the build.
- Build uses a different repository/mirror than where the artifact resides.
- Repository metadata out of sync with actual files.
- Version is a snapshot or dynamic version whose metadata has not been updated.
- Cache stored a not-found result from an earlier query.

Read the full URL in the log. It shows which file the tool searched for in which repository. Compare every path segment against the artifact coordinates and check whether that file exists on the repository.

### 3.2. Cannot Transfer Artifact (Transfer/Download Failure)

Example:

```text
Could not transfer artifact com.example:customer-client:pom:2.4.1
from/to internal-repo (https://repo.example.com/maven2):
Connect timed out
```

The artifact may exist while the machine cannot reach it. Common causes:

- DNS cannot resolve the hostname.
- Firewall, VPN, or proxy blocks the connection.
- Repository server is overloaded or down.
- TLS certificate is untrusted or TLS configuration is incompatible.
- Credentials expired or lack read permission.
- Wrong repository URL or unexpected redirect handling.
- Connection dropped mid-transfer on large files.

If logs report `Connect timed out`, `Connection refused`, `UnknownHostException`, or TLS handshake failures, investigate connectivity before changing dependency coordinates.

### 3.3. HTTP 401 and 403

These two status codes typically relate to access control:

| Code | Common Meaning | What to Check |
|---|---|---|
| 401 Unauthorized | Unauthenticated or invalid/expired credentials | Username/token, server ID configuration, CI secrets |
| 403 Forbidden | Reached server, yet denied access to resource | Repository read permissions, token scopes, policies, or IP allowlists |

Some repositories return 404 instead of 401/403 to avoid disclosing private resources. Therefore, when an internal artifact is reported "not found" after verifying the URL and coordinates, also check access permissions.

Never place tokens or passwords directly in URLs, committed build scripts, or logs. Maven typically reads credentials from `settings.xml` with a server ID matching the repository/mirror. Gradle can read credentials from environment variables or secret stores and attach them to the repository configuration.

### 3.4. HTTP 5xx, Timeouts, and Gateway Errors

HTTP 500, 502, 503, or 504 typically indicate an issue on the repository server, reverse proxy, or intermediary service. If the failure occurs intermittently and the same dependency downloads successfully later, it is likely a temporary infrastructure outage.

Do not rush to change dependency versions when the error is `503 Service Unavailable`. Check repository/mirror health, CI retry policies, and server logs if accessible. Retries can recover from transient errors, though they cannot fix a wrong URL or denied permissions.

### 3.5. Checksum Mismatch or Corrupted Downloads

Repositories may provide SHA-1/SHA-256 checksums or integrity verification metadata. If the downloaded file's checksum fails to match, the build tool can reject the artifact.

Possible causes:

- File was partially uploaded or improperly replaced on the repository.
- Proxy/cache returned an old file alongside new metadata, or vice versa.
- Interrupted connection truncated the downloaded file.
- Repository metadata/checksums were not updated synchronously.
- Mutable artifact was overwritten while multiple clients accessed it.

Never disable checksum verification merely to let the build continue. Verify the source file on the repository, published checksums, and proxy/mirror logs. If an artifact was published incorrectly, fix or republish it per repository policy, then selectively refresh the cache.

## 4. What is Metadata and Why Can It Be Stale?

Metadata describes modules and artifacts. It can tell the tool which versions exist, which dependencies are required, which variants can be selected, where artifact files reside, and which checksums are published.

Examples of metadata types:

- Maven POM (`.pom`): coordinates, dependencies, scopes, dependency management, and related settings.
- Maven metadata (`maven-metadata.xml`): version listings, snapshot info, and data supporting version resolution.
- Gradle Module Metadata (`.module`): variants, attributes, capabilities, dependency constraints, and artifacts.
- Checksums/signatures: integrity or provenance verification data.

Metadata can be cached to reduce requests to repositories. This improves speed, while also meaning clients do not necessarily query the server on every build.

### 4.1. How Does Stale Metadata Manifest?

Suppose a repository just published `customer-client:2.4.2`, while the client holds metadata listing versions only up to `2.4.1`. The build may report the new version as not found even though the file is already on the server. In another case, stale metadata still points to a deleted or moved file, causing artifact downloads to fail.

Symptoms include:

- Newly published version is not yet visible to Gradle/Maven.
- Snapshot still resolves to an older build after a newer build was published.
- A previously non-existent version continues to be reported missing for a period of time.
- A dynamic dependency like `1.+` picks an older version because the version list has not refreshed.
- Machine A downloads successfully while Machine B still uses cached stale metadata.

### 4.2. Negative Caching: Caching Not-Found Results

Caches do not store only successful downloads. Some mechanisms also record that a module or version did not exist, or that a previous lookup failed. This is **negative caching**.

For instance, a build queries the repository for `customer-client:2.4.2` before the publisher finishes uploading. The repository returns 404. The client may remember that missing result for its update policy/TTL window. Once the publisher finishes uploading, the client might not re-query immediately; it can continue serving the cached failure.

This explains why a freshly published dependency sometimes fails to resolve immediately on a machine that ran a build earlier. Refreshing metadata or waiting for the cache window to expire causes the client to query again.

### 4.3. Snapshots and Releases Have Different Properties

Release versions like `2.4.1` are normally treated as immutable: release coordinates should never be overwritten with different contents after publishing. Snapshot versions like `2.5-SNAPSHOT` can change over time and are managed by repositories via snapshot metadata.

For example, a snapshot may be stored under a unique filename:

```text
customer-client-2.5-20261113.071500-4.jar
```

Snapshot metadata tells clients which timestamp/build number `2.5-SNAPSHOT` currently points to. If snapshot metadata has not refreshed, clients can continue downloading an earlier build.

Never reuse the same release version for different contents. If a released artifact needs changes, create a new version per versioning policy. Overwriting releases makes cache contents unpredictable and breaks reproducibility.

## 5. Maven's Cache

Maven typically stores downloaded or installed artifacts in its local repository, defaulting to:

```text
~/.m2/repository
```

On Windows, the default path usually resides under the user home directory, for example:

```text
C:\Users\<user>\.m2\repository
```

The path can be changed via `<localRepository>` in `settings.xml` or via environment-specific settings.

### 5.1. What Does the Local Repository Store?

Example structure:

```text
~/.m2/repository/
└── com/example/customer-client/2.4.1/
    ├── customer-client-2.4.1.pom
    ├── customer-client-2.4.1.jar
    ├── customer-client-2.4.1.pom.sha1
    └── customer-client-2.4.1.jar.sha1
```

The local repository may contain:

- Artifacts downloaded from remote repositories.
- Artifacts installed via `mvn install` on the current machine.
- Resolved POMs and metadata.
- Auxiliary files tracking download attempts, update checks, or checksums.

Because the local repository is shared across projects run by the same Maven configuration/user, a downloaded artifact can be reused without downloading again.

### 5.2. `.lastUpdated` Files and Failed Transfer Tracking

When Maven fails to find or download an artifact from a remote repository, the local repository may contain a marker file such as:

```text
customer-client-2.4.1.pom.lastUpdated
```

This file records information related to the prior check/download attempt. Maven Resolver can use it to avoid repeatedly querying remotes during the update policy interval. Consequently, even after the artifact is published, Maven may continue reporting an error until the policy allows rechecking or the user forces an update.

Do not delete all of `~/.m2/repository` as a knee-jerk reaction. Once a specific coordinate is identified as poorly cached, consider deleting only that specific artifact/version directory after understanding the impact. Maven will re-download the needed files on the next build.

### 5.3. Maven Repository Update Policy

Maven supports update policies for metadata and snapshots via repository configuration. Common values:

- `always`: checks for updates on every applicable resolution.
- `daily`: checks once per day; a common default.
- `interval:X`: checks every X minutes.
- `never`: does not automatically check the remote for updates under that policy.

Example configuration:

```xml
<repositories>
    <repository>
        <id>internal-repo</id>
        <url>https://repo.example.com/maven2</url>
        <releases>
            <enabled>true</enabled>
            <updatePolicy>daily</updatePolicy>
        </releases>
        <snapshots>
            <enabled>true</enabled>
            <updatePolicy>always</updatePolicy>
        </snapshots>
    </repository>
</repositories>
```

This example enables both releases and snapshots, while checking for snapshot updates more frequently. Real policies should match the organization's repositories and release workflows. Setting `always` on every repository can increase requests and build times; setting `never` can allow stale metadata to persist.

### 5.4. Forcing Maven to Recheck

Maven provides the `-U` option:

```bash
mvn -U clean verify
```

`-U` forces Maven to check for missing releases and updated snapshots on remote repositories. It is useful when an artifact was just published or when the cache holds a stale missing state.

Note: `-U` does not fix wrong coordinates, wrong URLs, denied permissions, or missing files on the repository. It instructs Maven to recheck according to update mechanisms rather than conjuring unpublished artifacts.

### 5.5. Maven Offline Mode

Maven has `-o`/`--offline`:

```bash
mvn -o verify
```

In this mode, Maven does not contact remote repositories. The build only succeeds if all required dependencies/plugins are already in the local repository and metadata is sufficient to resolve. If an artifact is missing, Maven cannot download it.

When troubleshooting repository errors, verify whether the command or IDE has offline mode enabled. A machine might run Maven normally in a terminal while the IDE has "Work offline" checked, producing different results.

## 6. Gradle's Cache

Gradle stores its dependency cache inside Gradle User Home, defaulting to:

```text
~/.gradle/caches/
```

On Windows, usually:

```text
C:\Users\<user>\.gradle\caches\
```

Gradle User Home can be changed via the `GRADLE_USER_HOME` environment variable or corresponding settings. Gradle's cache manages metadata and artifact files in its own way; do not assume its cache layout mirrors the Maven local repository.

### 6.1. Gradle Caches Metadata and Artifacts

The Gradle cache can store:

- Module metadata query results per repository.
- Version listings and dynamic version resolution results.
- Information about selected artifacts for modules/variants.
- Downloaded JARs, POMs, module metadata, and artifact files.
- Resolution state or missing-module outcomes for cache TTL durations.

Gradle associates cache entries with the repository and dependency identity. This avoids redundant downloads and reduces the risk of mixing metadata across different sources.

### 6.2. Dynamic Versions and Changing Modules

Dynamic versions such as `1.+`, `latest.release`, or version ranges require Gradle to find matching versions from repository metadata. This result is cached for a period of time.

A dependency can be marked changing if the same coordinates/version are allowed to return updated contents, common with snapshots or mutable modules. Gradle applies TTLs to dynamic versions and changing module metadata/artifacts based on cache settings.

Example:

```groovy
dependencies {
    implementation 'com.example:customer-client:1.+'
    implementation('com.example:customer-client:2.5-SNAPSHOT') {
        changing = true
    }
}

configurations.configureEach {
    resolutionStrategy.cacheDynamicVersionsFor 10, 'minutes'
    resolutionStrategy.cacheChangingModulesFor 0, 'seconds'
}
```

The example above merely illustrates TTL configuration. Setting TTL to 0 forces Gradle to recheck changing modules more frequently, increasing repository load and network reliance. Whenever possible, prefer immutable release versions and avoid dynamic versions in build workflows requiring reproducibility.

### 6.3. Refreshing Gradle's Dependency Cache

Gradle provides `--refresh-dependencies`:

```bash
./gradlew build --refresh-dependencies
```

This flag instructs Gradle to refresh dependency resolution state and recheck required sources. Gradle does not necessarily re-download every file if it determines server artifacts have not changed; it can use checksums/metadata to skip unnecessary transfers.

This is the right option when suspecting cached metadata or resolution results are stale. If the underlying problem is credentials, DNS, proxy, or an unpublished artifact, refreshing will query again yet still fail because the root cause remains unresolved.

### 6.4. Gradle Offline Mode

Gradle has `--offline`:

```bash
./gradlew build --offline
```

Gradle uses only cached dependencies. If an uncached module/artifact is required, resolution fails. Offline mode is useful while traveling or on restricted networks, though it cannot inspect updated repository metadata.

In IDEs, Gradle may also have an "Offline work" toggle. If terminal and IDE outputs differ, check offline settings in both.

### 6.5. Do Not Modify the Gradle Cache Directly

The Gradle cache directory is a tool-managed structure. Do not rename files, edit metadata contents, or randomly delete subdirectories inside it without understanding the format. Run `--refresh-dependencies` first; if suspecting a specific artifact is corrupted, stop Gradle processes, clear only the relevant cache portion according to your tool version's guidance, and let Gradle re-download.

Deleting all of `~/.gradle/caches` wipes caches across multiple projects, lengthens download times, and can expose network issues previously masked by the cache. Do so only with a clear reason and understanding of the impact.

## 7. Comparing Maven and Gradle Cache and Update Commands

| Scenario | Maven | Gradle |
|---|---|---|
| Default dependency cache | `~/.m2/repository` | `~/.gradle/caches` inside Gradle User Home |
| Force dependency/metadata recheck | `-U` | `--refresh-dependencies` |
| Offline build | `-o` / `--offline` | `--offline` |
| Dynamic versions | Version ranges and Maven metadata; snapshot metadata | Dynamic versions like `1.+`, `latest.release`, ranges |
| Mutable artifacts | Snapshots and update policies | Changing modules and cache TTLs |
| Recording missing/failed fetches | May create `.lastUpdated` and Resolver tracking | Caches metadata/resolution per repository and expiration window |
| Managing update intervals | Repository `updatePolicy` | TTLs for dynamic/changing modules |

Both `-U` and `--refresh-dependencies` share the goal of forcing a recheck, yet neither wipes the entire cache nor operates identically. The caching, metadata, and resolution mechanics of the two tools differ.

## 8. Repositories, Mirrors, Proxies, and Credentials

When an artifact is missing or fails to download, confirm the build is contacting the right repository.

### 8.1. Declaring Repositories in Gradle

Example:

```groovy
repositories {
    mavenCentral()

    maven {
        name = 'internalRepo'
        url = uri('https://repo.example.com/maven2')
    }
}
```

Gradle resolves dependencies from declared repositories using its resolution rules. In modern builds, plugin repositories inside `pluginManagement.repositories` have a separate scope from repositories resolving project dependencies. Declaring a dependency repository does not automatically make plugin markers resolvable, and vice versa.

In `settings.gradle`, organizations can centralize repositories via `dependencyResolutionManagement` so projects follow a uniform policy. Pay attention to `repositoriesMode` since it determines whether project build scripts are allowed to add or override settings repositories.

### 8.2. Declaring Repositories in Maven

Example repository in a POM:

```xml
<repositories>
    <repository>
        <id>internal-repo</id>
        <url>https://repo.example.com/maven2</url>
        <releases>
            <enabled>true</enabled>
        </releases>
        <snapshots>
            <enabled>true</enabled>
        </snapshots>
    </repository>
</repositories>
```

Maven also supports mirrors in `settings.xml`. A mirror can route all requests or a subset of repositories to an internal proxy repository. When debugging, determine the final URL Maven accesses, because a mirror can override the URL declared in the POM.

### 8.3. Maven Server IDs and Credentials

Maven uses `<server><id>...</id></server>` in `settings.xml` to link credentials with the matching repository/mirror ID:

```xml
<servers>
    <server>
        <id>internal-repo</id>
        <username>${env.REPO_USER}</username>
        <password>${env.REPO_TOKEN}</password>
    </server>
</servers>
```

This snippet illustrates referencing environment variables; secret interpolation and provisioning must align with organizational Maven/settings standards. Never commit real tokens or passwords to repositories. The ID in `settings.xml` must match the repository or mirror ID Maven actually uses.

### 8.4. Credentials in Gradle

Gradle can read credentials from the environment:

```groovy
repositories {
    maven {
        url = uri('https://repo.example.com/maven2')
        credentials {
            username = System.getenv('REPO_USER')
            password = System.getenv('REPO_TOKEN')
        }
    }
}
```

In practice, handle cases where variables are not supplied and require credentials only when repositories need authentication. Avoid placing secrets directly in `build.gradle`, committed `gradle.properties`, or logs. Use user-level Gradle properties or a CI secret store.

### 8.5. Proxies and TLS

Developer machines may require a proxy/VPN to reach internal repositories or the Internet. Maven and Gradle configure proxies separately, typically via user-level settings or system properties. CI runners may also operate on different networks than personal workstations.

When encountering TLS handshake errors, check:

- Whether the URL points to the right HTTPS endpoint.
- Whether the repository/proxy certificate chain is valid and trusted by the JDK running the build.
- Whether a proxy intercepts certificates or requires separate authentication.
- Whether the JDK in the IDE and terminal use different truststores.
- Whether the server supports the TLS protocol used by the JDK.

Never disable certificate checks or fall back to insecure HTTP as a permanent fix. Install the proper trust chain according to organizational policy.

## 9. When a Repository Has Published an Artifact, Yet Clients Still Cannot Find It

This is a common situation in systems with proxy repositories or snapshots. The publisher may have uploaded the artifact to one node while the client accesses an unsynchronized mirror.

### 9.1. Checking Publish vs. Resolution Locations

Confirm:

1. Which repository was the artifact published to?
2. Which repository is the client resolving from after applying mirrors/proxies?
3. Do coordinates and file paths on the repository match?
4. Have both POM/module metadata and the JAR appeared completely?
5. Has snapshot metadata or the version listing been updated?

If published to the `releases` repository while the client searches only `snapshots`, the artifact will not be found under the current setup. Similarly, if an artifact has a classifier that the dependency omits, the build may look up the wrong file.

### 9.2. Repository Manager Replication and Caching

Many organizations run Nexus, Artifactory, or other proxy repositories. Repository managers may cache 404 responses for a window, sync from remotes on a schedule, or distribute requests across multiple nodes. Consequently, a newly published file might not be visible across every access path immediately.

When a client has refreshed its local cache and still receives 404, inspect the repository manager/mirror. Client-side refreshes cannot clear server-side negative caches. Repository administrators may need to invalidate caches or wait for replication to complete per system design.

### 9.3. Incomplete Publishes

A publish job might upload the POM first and the JAR afterward, or upload multiple related files in separate requests. If a client resolves right in the middle of an incomplete upload, metadata may exist while the artifact file is missing.

Publish pipelines should mark success only after all required files have been uploaded and verified readable. For release artifacts, avoid reusing the same version for publishes with different contents. For snapshots, metadata must update accurately after uploading timestamped files.

## 10. Step-by-Step Diagnostic Workflow

When encountering artifact not found or download failures, gather evidence before clearing caches.

### Step 1: Record Full Dependency Details

Record group, artifact/module, version, classifier, packaging/type, and configuration/scope. For Gradle, identify which configuration is resolving. For Maven, identify active scopes and profiles.

### Step 2: Read URLs and Repositories in Logs

Look for `Searched in the following locations`, `from/to`, `Could not transfer`, or corresponding repository messages. Identify the metadata URL and artifact URL. If mirrors/proxies are active, determine the effective URL after applying configuration.

### Step 3: Classify the Error

| Message | Priority Causes to Check |
|---|---|
| `Could not find` / 404 | Coordinates, version, publish status, repository, negative cache |
| 401 / 403 | Credentials, server ID, permissions, token scopes |
| Timeout / connection refused | DNS, VPN, firewall, proxy, server availability |
| TLS handshake / certificate | Truststore, certificate chain, JDK, proxy TLS |
| Checksum mismatch | Published file, mirror/cache, checksum metadata, transfer corruption |
| Snapshot remains stale | Snapshot metadata, update policy, changing-module TTL |
| Dynamic version misses new release | Version listing metadata, cache TTL, offline mode |

### Step 4: Verify the Artifact in the Repository

Inspect the exact URL/file using a browser or appropriate tool with proper access permissions. If lacking repository read permissions, supply the URL and coordinates to administrators. Never assume a file exists solely because the publisher claims the publish task succeeded.

### Step 5: Check Offline Mode and Update Policies

Verify terminal/IDE/CI do not have offline mode enabled. Check Maven update policies or Gradle TTLs if the dependency is a snapshot, changing module, or dynamic version.

### Step 6: Request a Targeted Refresh

Maven:

```bash
mvn -U clean verify
```

Gradle:

```bash
./gradlew build --refresh-dependencies
```

Compare logs before and after refreshing. If the error shifts from missing to 401/403 or timeout, that evidence narrows down the actual root cause.

### Step 7: Delete Specific Cache Entries Only with Evidence of Corruption

If a specific artifact was stored corrupted or Maven keeps a missing-status marker, delete only that coordinate/version directory in the local Maven repository and re-resolve. In Gradle, prefer refreshing first; if manual cache deletion is required, stop Gradle processes and manipulate only the relevant cache area per tool documentation. Never wipe the entire cache just to try your luck.

### Step 8: Re-verify in a Clean Environment

Run the build in a clean checkout or CI runner with an empty cache to prove the artifact genuinely resolves from repositories. If only machines with pre-existing caches build successfully, the repository or publish process may not be providing everything needed.

## 11. Useful Investigation Commands

### 11.1. Maven

```bash
# View dependency tree
mvn dependency:tree -Dverbose

# Filter for one artifact
mvn dependency:tree -Dincludes=com.example:customer-client

# Force recheck of missing dependencies and snapshot updates
mvn -U verify

# Build offline to check if current cache suffices
mvn -o verify

# View POM after parent/profile inheritance
mvn help:effective-pom
```

`dependency:tree` identifies which dependency pulls an artifact in. `effective-pom` shows repositories, dependency management, and profiles after merging. `-U` forces rechecking; `-o` disables remote access.

### 11.2. Gradle

```bash
# View dependency graph for runtime classpath
./gradlew dependencies --configuration runtimeClasspath

# Find why a version was selected
./gradlew dependencyInsight \\
    --dependency customer-client \\
    --configuration runtimeClasspath

# Refresh dependency resolution state
./gradlew build --refresh-dependencies

# Use only cached dependencies
./gradlew build --offline

# Increase logging to view repositories and resolution
./gradlew build --info
```

In PowerShell, you can write the `dependencyInsight` command on a single line to avoid line-continuation differences. Run these commands from the exact Gradle build root or specify it explicitly with `-p`.

### 11.3. Checking Repository Connectivity

You can test DNS and HTTP endpoints with OS tools, keeping in mind that browsers/curl and the JVM may use different proxies, truststores, or credentials. A URL opening in a browser does not prove Gradle/Maven share the same access.

On PowerShell, check DNS with:

```powershell
Resolve-DnsName repo.example.com
```

And test the TCP port if permitted:

```powershell
Test-NetConnection repo.example.com -Port 443
```

On Linux/macOS, tools like `curl`, `nslookup`, or `openssl s_client` can check HTTP/DNS/TLS. Never pass tokens in command-line arguments if commands can be saved in shell history or exposed in process listings.

## 12. Preventing Stale Caches and Publish Errors in Project Workflows

### 12.1. Prefer Immutable Release Versions

Release artifacts should be published once per coordinate/version. If contents need fixing, publish a new version. This keeps caches, checksums, and consumers predictable.

Snapshots fit continuous development, though they require understanding update policies/TTLs and snapshot metadata. Never use snapshots as stable releases expected to remain reproducible long-term.

### 12.2. Manage Dependency Versions Explicitly

Limit dynamic versions in release builds. Use version catalogs, BOMs/platforms, dependency management, or lockfiles to govern versions per project policy. When dynamic versions are unavoidable, configure appropriate TTLs and update schedules, and record resolved versions in build metadata.

### 12.3. Ensure Publishes Complete Before Triggering Consumer Builds

Producer pipelines should wait for publishing to finish and confirm artifacts are readable before triggering consumer pipelines. In replicated setups, account for sync latency or use confirmation mechanisms from the repository manager.

### 12.4. Keep Repository Configuration Consistent

Terminals, IDEs, and CI should share the same repository definitions, mirror policies, and version constraints. Credentials are provisioned separately per environment, yet must point to the same repositories with appropriate permissions. Avoid undocumented IDE-specific mirrors that cause local builds to resolve artifacts unreachable by CI.

### 12.5. Monitor Repository and Cache Health

For internal repositories, monitor:

- 4xx/5xx error request rates.
- Response times and timeouts.
- Cache hit/miss ratios and negative caching.
- Replication status across nodes.
- Disk capacity and checksum validation.
- Token/service account permissions.
- Age of snapshot/dynamic version metadata.

This visibility separates client-side issues from repository infrastructure failures.

## 13. Things to Avoid

- Do not wipe all of `.m2` or `.gradle` whenever a build fails.
- Do not disable checksum or TLS verification to bypass download errors.
- Do not shift internal dependencies to public repositories just to avoid configuring credentials.
- Do not overwrite published release artifacts with new contents.
- Do not enable `--offline` when you need to check for updated versions/metadata on remotes.
- Do not treat `-U` or `--refresh-dependencies` as fixes for wrong URLs, permissions, or networking.
- Do not put passwords/tokens into POMs, build scripts, URLs, or logs.
- Do not conclude an artifact does not exist from a single 404 if the repository uses mirrors or negative caching.
- Do not inspect only the JAR; POMs/module metadata and checksums can also be the missing or stale files.

When an artifact is missing or fails to download, trace the chain from dependency coordinates to repository URL, metadata, artifact files, and caches. Maven can persist missing status via local repository tracking and update policies; Gradle caches metadata, version resolution, and artifacts with distinct TTLs. `mvn -U` and `gradle --refresh-dependencies` force rechecks yet cannot fix wrong coordinates, missing repository files, access permissions, or network failures. Pinpointing the failing layer, refreshing caches selectively, and verifying from a clean environment keeps builds reliable without blanket cache deletions.
