# Plugin, Library Download, and Repository Access Errors

In a Java project, Maven or Gradle can fail even before the compiler runs because required plugins or libraries cannot be downloaded. Messages such as 401 Unauthorized, 403 Forbidden, 404 Not Found, 407 Proxy Authentication Required, PKIX path building failed, UnknownHostException, Read timed out, or Could not resolve dependency commonly appear at this stage.

These errors can look similar because they all prevent the build from fetching a component over the network, yet their causes vary widely: wrong artifact coordinates, undeclared repository, plugins and dependencies using two separate resolution mechanisms, invalid credentials, proxy blocking connections, untrusted TLS certificates, stale metadata, offline repository, or unpublished artifacts.

To diagnose effectively, you must first identify whether the build is downloading a **plugin**, a **project dependency**, a **plugin/build script dependency**, or **publishing an artifact**. Then read the error type and inspect the appropriate repository, authentication configuration, network path, and relevant metadata. This lesson presents the mechanisms and troubleshooting procedures for Maven and Gradle.

## 1. What Components Do Build Tools Download?

A Java build may need to download several kinds of components at different times:

| Component | Examples | Purpose |
|---|---|---|
| Build plugin | Maven Compiler Plugin, Gradle Checkstyle Plugin | Perform compilation, testing, packaging, quality checks |
| Plugin dependency | Libraries required by the plugin itself to run | Provide functionality for the plugin |
| Project dependency | Jackson, JUnit, JDBC driver | Used by the application or tests |
| Build script dependency | Libraries used inside build script logic | Extend build logic, scripts, or convention plugins |
| Parent POM/BOM | Parent POM, dependency BOM | Inherit configuration or manage versions |
| Metadata | POM, Gradle Module Metadata, Maven snapshot metadata | Describe versions, variants, dependencies, and artifact locations |
| Publication artifact | JAR, POM, sources, Javadoc, ZIP | Uploaded to a repository for consumers to use |

Not all components are resolved through the same repository configuration. Therefore, when an error says "Could not resolve plugin", check where plugin repositories are declared; when it says "Could not resolve dependency", check dependency repositories; when an upload fails, check the publication repository and write permissions.

## 2. Distinguishing Plugin Resolution and Dependency Resolution

This is the most important first step. A repository declared for application dependencies does not mean the build tool will automatically use it to download plugins.

### 2.1. Maven

Maven has separate configurations:

- repositories: where Maven looks for project dependencies.
- pluginRepositories: where Maven looks for Maven build plugins.
- distributionManagement: where the project publishes its artifacts.
- mirrors in settings.xml: redirect repository requests to another endpoint, which may apply to both dependency and plugin repositories according to mirror rules.

Example dependency repository declaration:

~~~xml
<repositories>
    <repository>
        <id>company-public</id>
        <url>https://repo.example.com/maven-public</url>
    </repository>
</repositories>
~~~

Example plugin repository declaration:

~~~xml
<pluginRepositories>
    <pluginRepository>
        <id>company-plugins</id>
        <url>https://repo.example.com/maven-plugins</url>
    </pluginRepository>
</pluginRepositories>
~~~

If Maven downloads dependencies successfully yet fails to download the Maven Compiler Plugin, check pluginRepositories, mirrors in settings.xml, and the CI environment's Maven configuration. Do not conclude that the entire repository server is down based on a single resolution type.

### 2.2. Gradle

Gradle also separates repositories for plugins and dependencies:

- pluginManagement.repositories in settings.gradle or settings.gradle.kts: resolves plugins declared in the plugins block.
- dependencyResolutionManagement.repositories in settings or project repositories: resolves application dependencies.
- buildscript.repositories: resolves dependencies for legacy build script classpaths.
- publishing.repositories: where publications are uploaded.

Kotlin DSL example:

~~~kotlin
// settings.gradle.kts
pluginManagement {
    repositories {
        gradlePluginPortal()
        maven {
            url = uri("https://repo.example.com/gradle-plugins")
        }
    }
}

dependencyResolutionManagement {
    repositories {
        mavenCentral()
        maven {
            url = uri("https://repo.example.com/maven-public")
        }
    }
}
~~~

If the plugin DSL reports a missing plugin while Maven Central dependencies download fine, check pluginManagement.repositories. If the build script uses a buildscript block with classpath dependencies, check buildscript.repositories; that block does not automatically inherit repositories from dependencyResolutionManagement.

### 2.3. Gradle Plugin Marker Artifacts

With the syntax:

~~~kotlin
plugins {
    id("com.example.quality") version "1.2.0"
}
~~~

Gradle typically resolves the plugin marker artifact first, then locates the implementation artifact. Consequently, an internal repository that mirrors only the implementation JAR without the marker artifact can cause the plugin DSL to fail.

If your organization stores plugins in an internal Maven repository, confirm that the repository contains the marker artifacts Gradle needs, or configure `pluginManagement.resolutionStrategy` to map the plugin ID to the implementation module according to your organization's conventions.

Mapping example:

~~~kotlin
pluginManagement {
    repositories {
        maven {
            url = uri("https://repo.example.com/gradle-plugins")
        }
    }
    resolutionStrategy {
        eachPlugin {
            if (requested.id.id == "com.example.quality") {
                useModule("com.example.build:quality-gradle-plugin:1.2.0")
            }
        }
    }
}
~~~

This is an example configuration mapping a plugin ID to a module. The repository must hold the exact module/version and required metadata. If using this mapping, verify whether the plugin marker is genuinely unpublished and keep the mapping synchronized with the plugin release process.

## 3. Identifying the Error Type from Messages

HTTP status codes or exceptions in logs usually provide the first clue:

| Message | Common meaning | Investigation direction |
|---|---|---|
| 400 Bad Request | Malformed request, repository policy, or server rejected request | URL, metadata, request, and repository manager logs |
| 401 Unauthorized | Missing or invalid authentication info | Credentials, server ID, expired token |
| 403 Forbidden | Client identified but lacks permission or blocked by policy | Read/write permissions, repository policy, IP/network policy |
| 404 Not Found | URL or artifact does not exist at queried endpoint | Coordinates, version, repository, classifier, metadata |
| 407 Proxy Authentication Required | Proxy requires authentication | Proxy host/port and proxy credentials |
| 408 Request Timeout | Request timed out at server/gateway | Connection, server load, and timeouts |
| 409 Conflict | Upload conflict or version already exists per policy | Release immutability, version, and deployment rules |
| 429 Too Many Requests | Rate limited | Rate limits, retry/backoff, cache/proxy |
| 500/502/503/504 | Repository manager, gateway, or upstream error | Server status, upstream proxy, retry, and operations |
| UnknownHostException | DNS could not resolve hostname | DNS, VPN, hostname, and network |
| ConnectException / Connection refused | TCP connection refused | Host, port, firewall, running service |
| SocketTimeoutException / Read timed out | Connection or response too slow | Proxy, network, server load, timeout |
| PKIX path building failed | JVM cannot build certificate trust chain | CA, truststore, certificate chain, proxy TLS inspection |
| Hostname mismatch | Certificate does not match hostname | URL and server certificate |
| Checksum validation failed | Downloaded digest does not match metadata/checksum | Corrupted artifact, cache, proxy, or incomplete publish |
| Could not find artifact/module | Matching coordinates or version not found | Repository, coordinates, metadata, and publication |

Error codes may be intentionally altered by a repository manager for security reasons. For example, some servers return 404 for both non-existent artifacts and artifacts the user is not authorized to read. Check server logs or consult an administrator when the status code alone is inconclusive.

## 4. Check Artifact Coordinates Before Changing Network Settings

Many library download failures are actually dependency declaration mistakes.

In Maven, coordinates usually take the form:

~~~text
groupId:artifactId:version
~~~

Example:

~~~xml
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.17.2</version>
</dependency>
~~~

In Maven repository layout, groupId is converted into a path using slashes. Example:

~~~text
com/fasterxml/jackson/core/jackson-databind/2.17.2/
    jackson-databind-2.17.2.pom
    jackson-databind-2.17.2.jar
~~~

Check the details:

- Is every segment of groupId right?
- Is artifactId exact, including hyphens and capitalization?
- Has the version been published?
- Does the dependency have a special classifier or type?
- Does the repository have the right release/snapshot policy?
- Is an exclusion or dependency management altering the version?

For instance, declaring the wrong classifier can make Maven look for a non-existent file even though the main JAR was published. A dependency with classifier `tests` is not equivalent to the main JAR.

### 4.1. Release and SNAPSHOT

Maven typically distinguishes release versions like `1.4.0` from snapshots like `1.5.0-SNAPSHOT`. Repositories can enable or disable release and snapshot policies separately.

Example of a release-only repository:

~~~xml
<repository>
    <id>company-releases</id>
    <url>https://repo.example.com/maven-releases</url>
    <releases>
        <enabled>true</enabled>
    </releases>
    <snapshots>
        <enabled>false</enabled>
    </snapshots>
</repository>
~~~

If a project requests `1.5.0-SNAPSHOT` while the endpoint only serves releases, Maven may fail to find the artifact. Check both the repository policy in the POM/settings and the policy on the repository manager.

Snapshots typically use metadata to map `-SNAPSHOT` versions to timestamped artifacts. If metadata is stale or publishing was interrupted, the client may look for an old snapshot build or fail to find the new file.

### 4.2. Indirectly managed versions

Versions can come from a Maven parent POM, a BOM in dependencyManagement, a Gradle version catalog, a platform, or a constraint. When logs show it is trying to download an unexpected version, check the actual resolved version rather than just reading the direct dependency declaration.

With Maven:

~~~bash
./mvnw help:effective-pom
./mvnw dependency:tree
~~~

With Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
~~~

These commands help identify the version and dependency path. If an artifact fails to download because another version is being chosen, fix the dependency management/constraint or version declaration according to project policy.

## 5. Repository URLs and Endpoint Structure

The repository URL must point to an endpoint compatible with the protocol used by the build tool. Some URLs are the root of a repository; some are group/virtual repositories; some are dedicated upload endpoints.

Example:

~~~text
https://repo.example.com/repository/maven-public/
https://repo.example.com/repository/maven-releases/
https://repo.example.com/repository/maven-snapshots/
~~~

Do not guess URLs from the repository manager's web UI. The browse UI page, REST API, raw storage path, and Maven repository endpoint can all be different URLs.

Check:

1. Does the URL have the right https scheme and hostname?
2. Does the path match the repository name or group/virtual repository?
3. Are there extra or missing path segments?
4. Does the endpoint support Maven layout/Gradle metadata?
5. Is the client reading or uploading? Read URLs and deployment URLs may differ.
6. Does the repository require a VPN or internal network?

For repository managers, a group/virtual endpoint is normally provided for consumers reading dependencies; hosted release/snapshot repositories may be separate endpoints meant for publishers. Use the exact URL provided by the administrator.

## 6. Maven: Configuring Repositories, Mirrors, and Profiles

### 6.1. Repositories in POM

A project can declare repositories in its POM:

~~~xml
<repositories>
    <repository>
        <id>company-public</id>
        <url>https://repo.example.com/repository/maven-public/</url>
        <releases>
            <enabled>true</enabled>
        </releases>
        <snapshots>
            <enabled>true</enabled>
        </snapshots>
    </repository>
</repositories>
~~~

`id` is the repository identifier and is also used to match credentials in `settings.xml`. The URL must be a Maven repository endpoint.

### 6.2. Repositories in settings profiles

An organization can place repositories in a `settings.xml` profile and activate the profile:

~~~xml
<settings>
    <profiles>
        <profile>
            <id>company-repositories</id>
            <repositories>
                <repository>
                    <id>company-public</id>
                    <url>https://repo.example.com/repository/maven-public/</url>
                </repository>
            </repositories>
            <pluginRepositories>
                <pluginRepository>
                    <id>company-plugins</id>
                    <url>https://repo.example.com/repository/maven-plugins/</url>
                </pluginRepository>
            </pluginRepositories>
        </profile>
    </profiles>
    <activeProfiles>
        <activeProfile>company-repositories</activeProfile>
    </activeProfiles>
</settings>
~~~

If a repository works on a developer machine yet fails in CI, compare the settings files, active profiles, mirrors, and environments of both places.

### 6.3. Mirrors

A mirror redirects repository requests to another endpoint. For instance, an organization wants all Maven requests to go through an internal repository manager:

~~~xml
<settings>
    <mirrors>
        <mirror>
            <id>company-mirror</id>
            <mirrorOf>*</mirrorOf>
            <url>https://repo.example.com/repository/maven-public/</url>
        </mirror>
    </mirrors>
</settings>
~~~

`mirrorOf` determines which repositories are replaced. Rules can use wildcards or exclude specific repositories. If a mirror applies too broadly, Maven may send plugin requests or special repositories to an endpoint that does not contain those artifacts.

When an artifact seems to exist on Maven Central yet fails to download through an internal mirror, check:

- Was the mirror selected for that repository?
- Is the repository manager proxying the right upstream?
- Is there a cache/proxy error or stale metadata?
- Does the group repository's policy include the needed hosted/proxy repositories?

### 6.4. Credentials in settings.xml

Maven credentials are usually placed under `servers` in `settings.xml`:

~~~xml
<settings>
    <servers>
        <server>
            <id>company-public</id>
            <username>BUILD_USER</username>
            <password>BUILD_TOKEN_FROM_SECRET_STORE</password>
        </server>
    </servers>
</settings>
~~~

The `id` value in `server` must match the actual repository or mirror ID that Maven uses. If requests go through a mirror with ID `company-mirror`, credentials may need to be tied to the mirror ID instead of the original repository ID.

Do not commit real passwords/tokens into POMs or repository source. CI should generate/provide the settings file from a secret store or use an organization-approved credential mechanism. When enabling `-X`, be careful not to share logs containing sensitive details.

### 6.5. Effective settings and effective POM

When configuration inherits across multiple layers, inspect the merged effective configuration that Maven sees:

~~~bash
./mvnw help:effective-settings
./mvnw help:effective-pom
~~~

Check active profiles, mirrors, repository URLs, plugin repositories, and distribution management. If the Help Plugin itself cannot be downloaded, use Maven logs and inspect the settings file directly selected by the launcher.

## 7. Gradle: Configuring Repositories and Resolution Order

### 7.1. Dependency repositories

Kotlin DSL:

~~~kotlin
repositories {
    mavenCentral()
    maven {
        name = "companyPublic"
        url = uri("https://repo.example.com/repository/maven-public/")
    }
}
~~~

Groovy DSL:

~~~groovy
repositories {
    mavenCentral()
    maven {
        name = 'companyPublic'
        url = uri('https://repo.example.com/repository/maven-public/')
    }
}
~~~

Gradle queries repositories according to resolution rules and module metadata. Do not add a bunch of public/random repositories just to make an error disappear; doing so can cause the same coordinates to be fetched from an unintended source.

### 7.2. Repositories in settings

An organization can centralize dependency repositories in settings:

~~~kotlin
// settings.gradle.kts
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
        maven {
            name = "companyPublic"
            url = uri("https://repo.example.com/repository/maven-public/")
        }
    }
}
~~~

`repositoriesMode` governs the relationship between repositories in settings and repositories declared in project build scripts. If `FAIL_ON_PROJECT_REPOS` is used, a project declaring its own repositories will fail the build by policy. Check the current mode before adding repositories to a build script.

### 7.3. Plugin repositories

The Plugin DSL needs repositories in `pluginManagement`:

~~~kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
        maven {
            name = "companyPlugins"
            url = uri("https://repo.example.com/repository/gradle-plugins/")
        }
    }
}
~~~

If a plugin does not exist on the Gradle Plugin Portal yet is published internally, the internal endpoint needs to be declared here. Regular dependency repositories do not automatically substitute for plugin repositories.

### 7.4. Buildscript repositories

Legacy build scripts may download plugins/libraries for the build itself:

~~~groovy
buildscript {
    repositories {
        mavenCentral()
        maven {
            url 'https://repo.example.com/repository/build-tools/'
        }
    }
    dependencies {
        classpath 'com.example:legacy-build-plugin:1.2.0'
    }
}
~~~

This is the build script's classpath. If an error occurs on the buildscript classpath, check repositories inside the `buildscript` block, not just `repositories` meant for application dependencies.

### 7.5. Repository content filters and exclusive content

Gradle supports restricting which repositories are allowed to serve a group of modules. Content filters help avoid querying the wrong source and reduce the risk of pulling internal packages from public repositories.

Example:

~~~kotlin
repositories {
    maven {
        name = "companyInternal"
        url = uri("https://repo.example.com/repository/internal/")
        content {
            includeGroupByRegex("com\\.example(\\..*)?")
        }
    }
    mavenCentral()
}
~~~

If the filter does not match the actual group, Gradle will not query that repository for the needed module. When getting a module-not-found error despite the artifact existing, check content filters, exclusive content, and repository mode.

## 8. Authentication: 401, 403, and 407

### 8.1. 401 Unauthorized

401 usually means the server requires credentials, yet the client either did not send them or sent invalid ones.

Check:

- Are the username/token correct?
- Has the token expired or been revoked?
- Are credentials provided in the CI environment?
- Does the Maven server ID match the repository/mirror ID?
- Is Gradle reading the right environment variables/secrets?
- Is the request hitting the right repository host?

Do not resolve 401 by switching the repository to HTTP or disabling authentication. Fix the credentials and secret delivery mechanism.

### 8.2. 403 Forbidden

403 usually indicates the client was identified but lacks permission to perform the action, or the request is blocked by policy. Some repository managers also return 403 when a user is not allowed to see a repository.

Distinguish permissions:

- Read/download: permission to fetch artifacts.
- Browse: permission to view contents via the UI.
- Add/deploy: permission to publish artifacts.
- Delete/overwrite: permission to delete or replace artifacts.

Developers may have read permission without publish permission. CI release jobs may have deploy permission to a release repository while CI pull requests only have read permission.

### 8.3. 407 Proxy Authentication Required

407 is a response from a proxy, not necessarily from the artifact repository. Check the proxy host, port, and proxy authentication details. Proxy credentials differ from repository credentials; do not use a Maven repository server ID to fix proxy authentication errors.

## 9. Maven and Gradle: Proxy Configuration

### 9.1. Maven proxy in settings.xml

Example proxy configuration:

~~~xml
<settings>
    <proxies>
        <proxy>
            <id>corporate-proxy</id>
            <active>true</active>
            <protocol>http</protocol>
            <host>proxy.example.com</host>
            <port>8080</port>
            <nonProxyHosts>localhost|127.0.0.1|*.internal.example.com</nonProxyHosts>
        </proxy>
    </proxies>
</settings>
~~~

If the proxy requires authentication, Maven settings has corresponding `username`/`password` fields. Credentials must be kept in private configuration and never committed.

`nonProxyHosts` specifies hostnames connected to directly. If an internal repository is in this list yet the network requires going through the proxy (or vice versa), the connection may fail.

### 9.2. Gradle proxy via system properties

Gradle/JVM can receive proxy properties in `gradle.properties`:

~~~properties
systemProp.http.proxyHost=proxy.example.com
systemProp.http.proxyPort=8080
systemProp.https.proxyHost=proxy.example.com
systemProp.https.proxyPort=8080
systemProp.http.nonProxyHosts=localhost|127.0.0.1|*.internal.example.com
~~~

If the proxy requires a username/password, Gradle/JVM has corresponding system properties, though secrets should be passed via CI secure environments and kept out of committed files.

Not every transport or plugin handles proxy configuration the same way. If a request goes through a custom client, check plugin documentation and how that client reads proxy configuration.

### 9.3. Distinguishing network proxies from repository mirrors

A network proxy forwards outbound HTTP(S) connections. A repository proxy is a repository manager that receives Maven/Gradle requests and caches or forwards artifacts to an upstream. Both layers can coexist:

~~~text
Maven / Gradle
      |
      v
Corporate HTTP proxy (if needed)
      |
      v
Internal repository manager
      |
      v
Upstream repository
~~~

If requests to the internal repository manager succeed yet the repository manager cannot download from Maven Central, the problem lies at the repository manager's upstream/proxy layer. Developers cannot fix this by changing project credentials if the error occurs server-to-server.

## 10. TLS, Certificates, and PKIX Errors

When accessing HTTPS, the JVM verifies the server's certificate chain. Common error:

~~~text
PKIX path building failed
unable to find valid certification path to requested target
~~~

It usually means the JVM does not trust the CA that issued the certificate or did not receive a proper chain. Some causes:

- The repository uses a certificate from an internal CA not yet added to the JDK truststore.
- A corporate proxy performs TLS inspection and substitutes the certificate with an organizational CA.
- The server is missing an intermediate certificate.
- The certificate is expired or not yet valid.
- The URL uses a hostname that does not match the certificate's Subject Alternative Name.
- CI uses a different JDK/truststore than the developer machine.
- An incorrect system clock makes the certificate appear not yet valid or expired.

### 10.1. Checking certificates and hostnames

First, confirm the hostname in the repository URL matches the certificate hostname. Do not access via an IP or an alias missing from the SAN if the server does not support that alias.

You can view the certificate chain using an appropriate tool for your environment:

~~~bash
openssl s_client -connect repo.example.com:443 -servername repo.example.com -showcerts
~~~

On Windows, you can use a browser, PowerShell, or certificate management tools to inspect the issuer, validity, and SAN. OpenSSL output helps observe the chain, though it does not by itself prove the JVM trusts the certificate.

### 10.2. Adding an internal CA to the truststore

If your organization uses an internal CA, obtain the CA certificate from a trusted administrative source and verify its fingerprint through an independent channel. Then manage the truststore for the JDK/CI according to organizational policy.

You can specify a custom truststore for a JVM:

~~~text
-Djavax.net.ssl.trustStore=/path/to/company-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

If the truststore has a password, supply it via a secret store or CI security mechanism. Do not write real passwords into build files or logs.

Do not disable certificate validation, use a trust-all manager, or enable insecure protocol options just to make a build pass. That removes server verification and can allow dependencies to be replaced in transit.

### 10.3. TLS versions and proxy inspection

Some handshake errors occur because the client and server lack a compatible TLS protocol/cipher suite, or due to proxy inspection. Check:

- JDK version and security policy.
- Does the repository server/proxy support modern TLS versions?
- What certificate chain is the JVM actually receiving?
- Is a proxy intercepting HTTPS?
- Are there differences between the developer JDK and CI JDK?

Do not downgrade TLS to old versions or enable weak ciphers as a default solution. Coordinate with repository/network administrators to fix server configuration and the trust chain.

## 11. DNS, Firewalls, and Network Connectivity

### 11.1. UnknownHostException

This error indicates the JVM cannot resolve the hostname to an IP address. Check:

- Is the hostname accurate?
- Can the machine/CI's DNS resolve it?
- Is the VPN or internal network connected?
- Does the CI runner have access to internal DNS?
- Is a proxy required to reach external hosts?

Diagnostic commands on Windows:

~~~powershell
Resolve-DnsName repo.example.com
Test-NetConnection repo.example.com -Port 443
~~~

On Linux/macOS you can use:

~~~bash
getent hosts repo.example.com
curl -I https://repo.example.com/
~~~

A repository endpoint might disallow root path access or return a non-200 status. The goal of these commands is to verify DNS and HTTP(S) connectivity, not to confirm a specific artifact coordinate exists.

### 11.2. Connection refused or timeout

Connection refused usually indicates the host responded, yet the port is not accepting connections, the service is not running, or a firewall rejected it. Timeouts can result from routing, VPN, firewalls, proxies, server overload, or dropped packets.

Check the port and network path before changing dependency versions. If every artifact on the same hostname times out, the issue is likely network/server rather than Maven coordinates.

### 11.3. Do not use ping as sole proof

A server may block ICMP while still serving HTTPS. A failed ping does not prove a repository is unreachable. Check DNS and the actual TCP port of the endpoint, then test an appropriate HTTP request.

## 12. Offline Mode, Caching, and Stale Metadata

Build tools keep downloaded dependencies in a local cache. This speeds up builds and can support offline builds, yet it can also mask repository errors or retain stale metadata.

### 12.1. Maven offline and updates

Run Maven offline:

~~~bash
./mvnw -o package
~~~

In offline mode, Maven does not access remote repositories. If a dependency or plugin is not yet in the local repository, the build fails even if the remote server is up.

Maven can be instructed to check for updates/snapshots:

~~~bash
./mvnw -U clean verify
~~~

`-U` tells Maven to check updated snapshots and previously missing release artifacts according to its update mechanism. It does not fix wrong URLs, wrong credentials, or unpublished artifacts.

Maven records failed download states in the local repository, potentially including `.lastUpdated` files. If you suspect corrupted cache state, try `-U` first. Only delete the exact failing artifact/version directory once you have confirmed a refresh is needed; do not delete the entire `~/.m2/repository` as a first step.

### 12.2. Gradle offline and refresh

Gradle offline:

~~~bash
./gradlew --offline build
~~~

The build uses only dependencies/metadata already present in the cache. If a module is missing, the build cannot download it.

Ask Gradle to refresh dependency metadata:

~~~bash
./gradlew --refresh-dependencies build
~~~

Gradle re-checks dependency status according to its cache rules. This does not necessarily re-download every file if contents and metadata are still determined to be identical.

If dependencies resolve wrongly due to cached metadata, `--refresh-dependencies` can help. If the repository URL, permissions, or version are wrong, fix the underlying configuration.

### 12.3. Distinguishing dependency cache from build output cache

Gradle's dependency cache stores resolved metadata and artifacts. The build cache stores reusable task outputs. These are two distinct caches.

- Dependency cache errors: check repositories, metadata, artifacts, and `--refresh-dependencies`.
- Build output cache errors: check task inputs/outputs, cache keys, and `--no-build-cache`.

Do not delete the build cache to fix a 401/PKIX error when downloading dependencies. Likewise, do not delete the dependency cache to fix a custom task declaring wrong inputs.

## 13. Missing Artifact: Repository Works but File Does Not Exist

If the server returns 404, verify whether the artifact has actually been published.

For Maven, check the path corresponding to GAV, classifier, and extension. Example:

~~~text
vn/acme/platform/platform-api/2.1.0/
    platform-api-2.1.0.pom
    platform-api-2.1.0.jar
~~~

If only the POM exists without a JAR, the dependency might be POM-only/BOM or the publication missed its binary. If the project declares a JAR dependency yet the repository only contains a POM, resolution can fail when downloading the artifact.

Other causes:

- The build only ran `mvn install`, not `mvn deploy`.
- The artifact only resides in the publishing machine's local repository.
- A Gradle task built the JAR, yet the publication did not attach the JAR.
- Published to the wrong repository (snapshot instead of release or vice versa).
- Version in the consumer does not match the published version.
- Wrong classifier/type.
- Repository manager has not synced/cached metadata yet.
- Release was rejected because the version already exists and policy forbids overwrites.

For internal artifacts, confirm coordinates and files in the repository manager or ask the artifact's owning team. Do not create dummy empty files with the same coordinates to bypass resolution.

## 14. Broken or Inconsistent Metadata

Build tools do not just download JARs. They usually download POMs, Gradle Module Metadata, or Maven metadata first to determine the dependency graph and artifacts to fetch.

### 14.1. Missing or invalid POM

An invalid POM can prevent Maven from reading dependencies or metadata. A POM missing runtime dependencies can allow a consumer to compile yet fail with missing libraries at runtime.

Check:

- Was the POM published alongside the JAR?
- Is the XML valid?
- Do referenced parent POMs/BOMs exist?
- Are dependency versions managed correctly?
- Do scopes and `optional` flags accurately reflect the library contract?

### 14.2. Gradle Module Metadata

Gradle can use `.module` files in addition to Maven POMs to express variants and attributes. If this metadata is broken or references a non-existent artifact, Gradle consumers may resolve differently from Maven consumers.

When Maven downloads fine yet Gradle fails, check:

- Does the repository serve `.module` files?
- Was the metadata published properly?
- Do variants/attributes match the consumer?
- Did the publication upload all files referenced by the metadata?
- Is a `metadataSources` rule changing how Gradle reads metadata?

### 14.3. Snapshot metadata

Maven snapshot metadata maps a `-SNAPSHOT` version to a timestamped artifact. If an upload is interrupted midway or metadata is not updated properly, clients may receive metadata pointing to a missing file.

When the error happens only with SNAPSHOTs:

1. Confirm snapshot repositories are enabled.
2. Inspect the snapshot version's metadata.
3. Confirm the publisher uploaded both POM and binaries completely.
4. Check if the repository manager is caching stale metadata.
5. Refresh metadata on the client after confirming the server finished publishing.

## 15. Checksum Mismatch and Corrupted Artifacts

Checksum mismatches can be caused by:

- Incomplete upload or truncated file.
- Proxy/cache returning stale or corrupted content.
- Metadata checksum not matching the artifact.
- Incomplete synchronization on the repository manager.
- Artifact altered after the checksum was generated.
- Same release version overwritten against policy.

Verify the file hash at the publish location against the downloaded file. If the repository provides separate checksums, compare with locally computed digests. For signed artifacts, verify signatures per trust policy.

Do not disable checksum validation just to get a green build. If checksums do not match, identify the source of the discrepancy and re-download/re-publish a valid artifact.

## 16. Uploading Artifacts: Read Access Does Not Imply Write Access

A developer may download dependencies successfully yet lack permissions to publish. In Maven, publish targets are usually declared in `distributionManagement`:

~~~xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.com/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
        <id>company-snapshots</id>
        <url>https://repo.example.com/repository/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
~~~

Credentials must match the IDs in `settings.xml`. Release versions and snapshot versions may be sent to different endpoints.

With Gradle Maven Publish:

~~~kotlin
publishing {
    repositories {
        maven {
            name = "companyReleases"
            url = uri("https://repo.example.com/repository/maven-releases/")
            credentials {
                username = System.getenv("REPO_USER")
                password = System.getenv("REPO_TOKEN")
            }
        }
    }
}
~~~

In practice, verify environment variables are provided and non-empty before publishing. Never print credential values to logs.

### 16.1. Immutable release versions

Many repository managers forbid overwriting an existing release version. Uploading the same GAV a second time may return 400 or 409. This is typically a policy protecting release immutability.

The solution is to release a new version following versioning rules, or use a snapshot repository for development builds. Do not replace binaries under the same release coordinates because consumers could receive different contents for the exact same version.

### 16.2. Incomplete artifact publication

If uploading succeeds for the main JAR yet misses Sources/Javadoc/POM or metadata, check whether the publication attached all artifacts. In Maven, check plugin executions and deploy logs. In Gradle, check whether `MavenPublication` pulls from the Java component or explicitly declares supplemental artifacts.

## 17. Rate Limits, Retries, and Repository Managers

A public repository or proxy may rate-limit requests by IP, token, or time window. Error 429 indicates the client sent too many requests or exceeded quota. Errors 503/504 may stem from slow upstreams or an overloaded repository manager.

Handling approaches:

- Use an internal repository manager/cache if provided by your organization.
- Avoid running unnecessary concurrent builds.
- Keep dependency versions stable and utilize caching appropriately.
- Check the `Retry-After` header if provided by the server.
- Use bounded retry/backoff rather than tight loops.
- Notify repository administrators when errors affect multiple projects/runners.

Do not add multiple different public repositories as a way to bypass rate limits. Doing so causes redundant fetches and makes dependency provenance harder to control.

## 18. Step-by-Step Diagnostic Workflow

When a build reports it cannot download a plugin or library, proceed in the following order:

**Step 1 — Record the artifact and failing phase.** Identify the plugin/dependency name, version, classifier if any, repository URL, and running task/phase. Do not just note the last line "build failed".

**Step 2 — Classify the resolution.** Determine whether it is a Gradle plugin, Maven plugin, buildscript dependency, project dependency, parent/BOM, or publication. Inspect the corresponding repository block.

**Step 3 — Classify the error.** Look at the HTTP status or exception: 401/403/407 is auth/policy; 404 is endpoint/coordinates/metadata; PKIX is TLS trust; UnknownHost is DNS; timeout is network/server; checksum is integrity.

**Step 4 — Check coordinates and repository policy.** Confirm group, artifact, version, classifier, extension, release/snapshot, and endpoint.

**Step 5 — Check credentials and proxy.** Confirm secrets exist, IDs match, tokens are valid, and proxy/network settings are right. Do not share secrets in logs.

**Step 6 — Check metadata and server.** Confirm the artifact/POM/module metadata actually exists and the repository manager has proxied/cached/published completely.

**Step 7 — Check cache/offline.** Confirm offline mode is not enabled unintentionally. Use targeted refreshes when metadata/cache may be stale.

**Step 8 — Collect detailed logs and a minimal reproduction.** Run a small resolve command with appropriate logging. Do not enable broad debug logging and publicly share logs containing credentials.

**Step 9 — Fix the cause at the right layer.** Fix coordinates, repositories, credentials, proxies, truststores, metadata, or publications. Avoid workarounds that weaken security.

**Step 10 — Verify with a clean build and CI.** Confirm both the developer environment and CI runners have the same repository policy and required access.

## 19. Maven Diagnostic Commands

Useful commands:

~~~bash
# View Maven version and JVM in use
./mvnw -version

# Display merged effective settings
./mvnw help:effective-settings

# Display POM after inheritance/profiles are applied
./mvnw help:effective-pom

# View dependency graph
./mvnw dependency:tree

# Force checking snapshots and previously missing release artifacts
./mvnw -U clean verify

# Run offline to determine if build depends on uncached remote artifacts
./mvnw -o package

# Detailed debug log
./mvnw -X -e clean verify
~~~

`-X` can produce very long logs, and some plugins may output sensitive environment info. Before sending logs to others, remove tokens, sensitive usernames, URLs with embedded credentials, and internal data.

To test resolving a specific dependency, you can use the Maven Dependency Plugin goal `dependency:get` with known coordinates, provided the plugin itself can be resolved:

~~~bash
./mvnw dependency:get -Dartifact=com.fasterxml.jackson.core:jackson-databind:2.17.2
~~~

If this goal also fails because it cannot download the plugin or reach a repository, it does not prove the dependency coordinates are wrong; read the first resolution error in the log.

## 20. Gradle Diagnostic Commands

~~~bash
# View Gradle version and JVM
./gradlew --version

# View runtime dependency graph
./gradlew dependencies --configuration runtimeClasspath

# View why a module/version was selected
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath

# Info logging
./gradlew build --info

# Deeper debug logging when needed
./gradlew build --debug

# Refresh dependency metadata/cache
./gradlew --refresh-dependencies build

# Run offline to identify which components are missing from cache
./gradlew --offline build
~~~

For plugin resolution, inspect `pluginManagement` in settings and logs at the start of the build. `dependencies --configuration runtimeClasspath` does not show plugin marker resolution the way it shows application dependencies. Use `--info` or `--debug` to see plugin/repository requests, and check which settings file the build actually uses.

## 21. Symptom and Resolution Matrix

| Symptom | Check first | Common fix |
|---|---|---|
| Maven downloads dependencies yet fails on plugins | pluginRepositories, mirrors, plugin versions | Declare proper plugin repository or fix mirror |
| Gradle downloads dependencies yet plugin DSL fails | pluginManagement.repositories, plugin markers | Add proper plugin repository/markers or plugin ID mapping |
| 401 from repository | Credentials, tokens, matching IDs | Reissue token and match server/repository ID |
| 403 on download | Read permissions, policies, IP restrictions | Grant read permission or fix policy/network |
| 403/409 on deploy | Write permissions or release already exists | Grant publish permission or release a new version |
| 407 | Proxy authentication | Configure proxy credentials |
| 404 for internal dependency | Coordinates, versions, endpoints, publications | Publish proper artifact or fix coordinates/repository |
| 404 for plugin | Plugin repository/markers or version | Check plugin portal, marker artifact, and version |
| PKIX path building failed | CA/truststore/JDK/proxy inspection | Install trusted CA into the proper truststore |
| Hostname mismatch | Repository URL and certificate SAN | Use correct hostname or fix server certificate |
| UnknownHostException | DNS/VPN | Fix DNS or internal network connection |
| Connection timeout | Firewall/proxy/server load | Check TCP route, proxy, and server health |
| 429 | Rate limits | Use cache/proxy, reduce requests, and retry with backoff |
| Checksum mismatch | Artifact/cache/proxy/publish | Verify file and re-download/re-publish valid artifact |
| SNAPSHOT does not see new build | Snapshot policy and metadata | Check metadata, complete publish, and refresh |
| Fails only in CI | Settings, secrets, JDK, runner network | Synchronize configuration and grant proper CI access |
| Fails only locally | VPN, proxy, local settings/cache | Inspect local environment and targeted cache |

## 22. Security When Diagnosing and Accessing Repositories

Repository credentials can grant access to read internal sources, unreleased packages, or publish releases. Treat repository tokens as high-value secrets.

Good practices:

- Store credentials in a secret store or settings files outside the source repository.
- Use scoped tokens with appropriate expiration.
- Separate read, publish snapshot, and publish release permissions.
- Never embed usernames/passwords in repository URLs.
- Never commit `settings.xml`, `gradle.properties` with secrets, or personal config files.
- Never print credentials in build logs.
- When sending debug logs, redact tokens, authorization headers, proxy passwords, and sensitive URLs.
- Use HTTPS and proper truststores; do not disable TLS verification.
- Restrict repositories allowed to serve internal groups to prevent dependency confusion.
- Control plugin versions and provenance because plugins execute code inside the build process.

For Gradle, dependency verification can be used to verify checksums/signatures against metadata managed in the source repository. When verification is enabled, a new dependency or changed artifact can fail the build until checksums/signatures are inspected and intentionally updated. Do not disable verification broadly just to bypass errors.

## 23. Preventing Repository Errors in Projects and CI

- Use a single organization-maintained internal repository manager endpoint if available.
- Separate plugin repositories, dependency repositories, and publication repositories by function.
- Explicitly record repository IDs/names and URLs in controlled configuration.
- Use Maven Wrapper/Gradle Wrapper to standardize build tool versions.
- Pin critical plugin and dependency versions; avoid dynamic versions when reproducible builds are needed.
- Configure credentials via secret stores; do not commit secrets.
- Grant least-privilege permissions for developers, CI pull requests, and release pipelines.
- Configure mirrors/proxy caches properly and monitor upstreams.
- Keep release artifacts immutable; use snapshots for development builds.
- Verify metadata, checksums, and signatures when publishing/consuming per policy.
- Log JDK, repository endpoints, and build tool versions in environment logs.
- Consider running a resolve/dependency warm-up step in CI to catch network/auth issues early.

## 24. Things to Remember

- Before fixing a download error, identify whether the build is resolving a plugin, application dependency, buildscript dependency, or publishing an artifact.
- Maven uses `repositories`, `pluginRepositories`, `distributionManagement`, and `settings.xml` mirrors for distinct roles.
- Gradle separates `pluginManagement.repositories`, dependency repositories, `buildscript.repositories`, and `publishing.repositories`.
- The Gradle plugin DSL may require plugin marker artifacts; having only the implementation JAR may not be enough.
- 401, 403, 407, 404, PKIX, UnknownHost, timeouts, 429, and checksum mismatches point to different cause layers.
- Check coordinates, classifiers, versions, release/snapshot policies, and endpoints before concluding the repository server is broken.
- Repository credentials and proxy credentials are two separate authentications; Maven server IDs must match the active repository/mirror.
- PKIX usually involves trust chains/JDKs/proxy TLS inspection; do not disable TLS validation to bypass the error.
- Offline mode uses only cached artifacts; refreshing dependencies re-checks metadata yet does not fix wrong configuration.
- Artifacts may be unpublished or publications incomplete even when local builds succeed.
- Checksum mismatches require integrity investigation and should not be bypassed by disabling validation.
- Debug logs can contain sensitive information; secrets must be removed before sharing.

When Maven or Gradle fails to download a plugin or library, start from the component name and resolution phase, then classify the status/exception. Inspect the right repository block, coordinates, policies, credentials, proxies, and truststore; finally confirm the artifact/metadata actually exists at the endpoint. A layered approach helps fix the exact cause, protects authentication secrets, and keeps builds consistent across developer machines and CI.
