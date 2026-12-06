# Configuring a Mirror in settings.xml to Download via Nexus

> **Chapter:** Maven client. **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS` — operating Sonatype Nexus Repository to manage and distribute artifacts across hosted/proxy/group repositories, integrating Maven, npm, Docker, CI/CD, access control, storage, and troubleshooting.

## 1. Problem Statement and Learning Objectives

An enterprise has dozens of Java services. The services use an internal library `com.acme:pricing-core:1.4.2` and dependencies from Maven Central. If every laptop or CI runner accesses multiple repositories on the Internet directly, the company will struggle to control download sources, caching, access permissions, and build reproducibility when upstream has an outage.

**Objective:** use a **Maven mirror** in `settings.xml` so that requests to download dependencies and build plugins go through a single read endpoint of **Sonatype Nexus Repository**. Nexus serves internal libraries from a hosted repository and caches public libraries via a proxy repository, then combines the sources in a Maven group repository. The Maven client only needs to configure the group address and authentication credentials if required.

After this lesson, learners should be able to:

1. Identify the exact `settings.xml` used by Maven and where `<mirrors>` is configured.
2. Understand `id`, `url`, `mirrorOf`, patterns `central`, `*`, `external:*`, and exclusions.
3. Bind a read account to the **mirror ID** via `<servers>` without embedding tokens in source code.
4. Verify resolution of regular dependencies, snapshots, and Maven plugins.
5. Distinguish a mirror for **downloading** from `distributionManagement` for **publishing**, and troubleshoot 401/403/404, TLS, and cache errors.

Names such as `nexus.example.internal` and `com.acme` are examples only; replace them with actual domains, repositories, and accounts. All illustrated endpoints use HTTPS.

## 2. Where Does Maven Look for Dependencies When Using Nexus?

Maven reads dependencies from `pom.xml`, parent POMs, and transitive dependencies; it also checks repositories in Maven configuration, profiles, and the Super POM. Maven maintains a repository list for **dependencies** and a `pluginRepositories` list for **plugins**. A mirror replaces the **retrieval destination** of an original repository according to rules declared in `settings.xml`.

| Component | Responsibility | Example |
| --- | --- | --- |
| Maven client | Resolves dependencies/plugins and caches locally | `mvn -B verify`, `~/.m2/repository` |
| Maven mirror | Redirects requests to an alternate URL | `mirrorOf=external:*` |
| Nexus hosted | Stores artifacts published by the organization | `maven-releases`, `maven-snapshots` |
| Nexus proxy | Caches and fetches artifacts from an allowed upstream | `maven-central-proxy` |
| Nexus group | Unified read endpoint combining hosted/proxy of the same format | `maven-public` |

```mermaid
flowchart LR
    A["pom.xml + plugin resolution"] --> M["Maven selects repository"]
    M --> F["settings.xml: mirrorOf"]
    F --> G["Nexus maven-public (group)"]
    G --> H["maven-releases (hosted)"]
    G --> S["maven-snapshots (hosted, if needed)"]
    G --> P["maven-central-proxy (proxy/cache)"]
    P --> U["Maven Central (upstream)"]
```

Before configuring the client, the operator must confirm that Nexus has `maven-public` containing at least `maven-releases` and `maven-central-proxy`. If the project requires snapshots, add `maven-snapshots` when policy permits. If there are vendor dependencies outside Maven Central, configure an appropriate proxy and add it to the group (or use a controlled mirror exclusion).

**A mirror does not automatically ensure Nexus has all data.** When the group lacks an upstream source, Maven can still receive a `404` error. A Maven group also does not aggregate npm or Docker because each format uses its own protocol.

## 3. Location and Precedence of settings.xml

| File | Common Path | Scope |
| --- | --- | --- |
| User settings | Linux/macOS: `~/.m2/settings.xml`; Windows: `%USERPROFILE%\.m2\settings.xml` | Current user running Maven |
| Global settings | `${maven.home}/conf/settings.xml` | Maven installation on the machine |
| User settings specified at runtime | `mvn -s /path/to/settings.xml ...` | Current run |
| Global settings specified at runtime | `mvn -gs /path/to/global-settings.xml ...` | Current run |

Maven merges global and user settings, with **user settings taking precedence** when configurations overlap. On CI runners, `HOME` may differ from a developer's laptop; use `-s` to specify the exact settings provided for the job. Maven 4 also supports project settings in `.mvn/settings.xml` but restricts personal/credential entries; do not place credentials in a per-project file.

Use `mvn -version` to determine the Maven/JVM version before explaining behavior. Maven versions may have changes regarding HTTP policies and credential protection mechanisms.

## 4. Minimal, Complete Mirror Configuration

The following example is a **complete valid `settings.xml` file** if Nexus allows anonymous reads. When login is required, use the variant in section 5:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <name>Company Nexus Maven Group</name>
      <url>https://nexus.example.internal/repository/maven-public/</url>
      <mirrorOf>external:*</mirrorOf>
    </mirror>
  </mirrors>
</settings>
```

- `<id>nexus-maven-public</id>` is the **mirror ID**; it must be unique and is typically used to look up credentials in `<servers>`.
- `<url>` is the actual **Maven group** endpoint in Nexus, not a link to the admin UI or REST API.
- `<mirrorOf>external:*</mirrorOf>` tells Maven to use this mirror instead of external repositories, excluding local repositories such as `file:` or `localhost`.
- `<name>` aids identification; it does not participate in the resolution algorithm.

### 4.1. Understanding mirrorOf Expressions

| `mirrorOf` | Repositories Replaced | When to Use |
| --- | --- | --- |
| `central` | Repository with the **exact ID** `central` | Redirects only Maven Central; other repositories may still be accessed directly |
| `*` | All repositories Maven resolves | When all requests should go through one comprehensive group, including local repositories |
| `external:*` | All repositories except `file:` and localhost | Common for keeping repositories used by integration tests |
| `external:http:*` | HTTP repositories outside localhost | Mainly used to route/block HTTP, **does not match all HTTPS** |
| `*,!my-local-repo` | All repositories except ID `my-local-repo` | When an explicit exclusion is needed |
| `central,vendor-public` | The two listed repository IDs | Mirror only an explicit set of IDs |

**Important:** `mirrorOf` matches against the **repository ID**, not the hostname or URL. Therefore, `mirrorOf=central` does not mean "mirror every repository on the Internet." When a POM or parent POM declares an additional ID `vendor-repository`, Maven will not route that repository to Nexus unless the pattern matches.

Do not leave arbitrary whitespace in comma-separated lists: use `*,!my-local-repo`; writing `!my-local-repo, *` may not match as intended.

### 4.2. Multiple Mirrors Are Not a Fallback List

Maven selects **one matching mirror per repository**: prioritizing a `mirrorOf` that matches the repository ID exactly, then picking the first mirror matching a wildcard/exclusion expression. It does not treat mirrors as endpoints to automatically try sequentially when the first server fails.

Example routing only a vendor repository through a dedicated proxy:

```xml
<mirrors>
  <mirror>
    <id>nexus-vendor</id>
    <url>https://nexus.example.internal/repository/vendor-proxy/</url>
    <mirrorOf>vendor-special</mirrorOf>
  </mirror>
  <mirror>
    <id>nexus-maven-public</id>
    <url>https://nexus.example.internal/repository/maven-public/</url>
    <mirrorOf>external:*,!vendor-special</mirrorOf>
  </mirror>
</mirrors>
```

The repository ID `vendor-special` goes to `nexus-vendor`, and the remaining external repositories go to `nexus-maven-public`. Prefer configuring multiple sources in a **Nexus group** instead of adding countless mirrors on each client.

## 5. Authentication: server.id Must Match mirror.id

If Nexus requires login to download dependencies, configure `<servers>`. Here is a **complete file** example with credentials provided by CI via environment variables:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
  <servers>
    <server>
      <id>nexus-maven-public</id>
      <username>${env.NEXUS_READ_USER}</username>
      <password>${env.NEXUS_READ_TOKEN}</password>
    </server>
  </servers>
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <name>Company Maven Group</name>
      <url>https://nexus.example.internal/repository/maven-public/</url>
      <mirrorOf>external:*</mirrorOf>
    </mirror>
  </mirrors>
</settings>
```

Maven interpolates environment variables using `${env.NAME}`. CI must actually supply `NEXUS_READ_USER` and `NEXUS_READ_TOKEN` from a secret manager. Do not commit real passwords, tokens, or user settings containing secrets to Git, and do not print credentials to logs.

| Identifier | Example | Function |
| --- | --- | --- |
| Original repository ID | `central` | `mirrorOf` matches this ID |
| Mirror ID | `nexus-maven-public` | Chosen by Maven as the download destination |
| `server.id` | `nexus-maven-public` | **Must match the mirror ID** when accessing an authenticated mirror |
| Nexus repository name | `maven-public` | Appears in the URL; does not have to match the mirror ID |
| Publish ID | `nexus-maven-releases-publish` | Must match `distributionManagement.repository.id` for deploy |

With Maven 3.x, use `<server><id>` matching `<mirror><id>` when downloading via a mirror; setting `server.id=central` will **not** automatically send credentials to the mirror with ID `nexus-maven-public`. Newer Maven versions add origin controls for sending credentials, but the ID remains the configuration baseline to verify.

The read account should only have the required read/browse permissions on the corresponding group/repository. The publish account must be separate and only have add/edit permissions on the hosted repository for that format. Do not grant an `admin` account to all pipelines to resolve permission errors.

### When the Enterprise Uses an HTTP Forward Proxy

`<proxies>` in Maven settings configures the **network forward proxy of the Maven client**, which is different from a **Nexus proxy repository** that caches artifacts. If a CI machine must go through a corporate forward proxy, check `nonProxyHosts`/bypass rules for internal Nexus and TLS certificates. Do not configure `<proxies>` pointing to the `/repository/maven-public/` URL: that is a Maven artifact repository, not a forward proxy.

## 6. Snapshots, Releases, and Maven Plugins

### 6.1. A Mirror Does Not Automatically Enable Snapshots

`mirrorOf=external:*` only changes the endpoint used for downloading; it does not automatically add a snapshot repository to the Nexus group or enable `<snapshots><enabled>true</enabled></snapshots>` in the repositories Maven evaluates.

For a consumer to use `com.acme:pricing-core:1.5.0-SNAPSHOT`, you must have:

1. A hosted `maven-snapshots` repository storing SNAPSHOT builds, with an appropriate version policy applied.
2. Group `maven-public` containing `maven-snapshots` if that is the consumer's read endpoint.
3. Maven configuration allowing snapshot lookup in the appropriate repository, for example via an active profile in settings or POM per policy.
4. Appropriate read permissions and credentials; if a plugin is a snapshot, check `pluginRepositories` separately.

Example profile snippet **added inside the root `<settings>`** to enable snapshots when permitted by the organization:

```xml
<profiles>
  <profile>
    <id>allow-company-snapshots</id>
    <repositories>
      <repository>
        <id>company-snapshots</id>
        <url>https://nexus.example.internal/repository/maven-public/</url>
        <releases><enabled>true</enabled></releases>
        <snapshots><enabled>true</enabled></snapshots>
      </repository>
    </repositories>
  </profile>
</profiles>
<activeProfiles>
  <activeProfile>allow-company-snapshots</activeProfile>
</activeProfiles>
```

If the `external:*` mirror is active, Maven can still mirror repository ID `company-snapshots` to the same `maven-public` URL. The primary purpose of the profile is to **inform Maven that snapshots are permitted to resolve**; the actual source in Nexus must be ready. Enable it only in environments/workflows that need snapshots, avoiding pulling unstable builds into production releases.

### 6.2. Plugin Dependencies Must Also Be Downloadable

Maven resolves `maven-compiler-plugin`, `maven-surefire-plugin`, `maven-deploy-plugin`, and their dependencies. Plugin resolution uses the **plugin repositories** list, which is separate from regular repositories; a wildcard mirror typically applies to both.

If a plugin exists only in a vendor repository not yet added to the Nexus group, the build can fail at `compile` or `test` even though main dependencies download successfully. During a PoC, test independently: public Maven artifacts, internal releases, snapshots (if used), public plugins, and internal/vendored plugins. Do not "fix" this by adding direct Internet download URLs to the POM if the goal is centralized control.

## 7. Verifying Maven Actually Routes Through Nexus

### 7.1. Checking Configuration and Running with an Isolated Local Cache

Run as the **exact OS user** of the developer or CI runner:

```bash
mvn -version

# Check effective settings; review for sensitive data before sharing logs.
mvn -B -s ./ci-settings.xml help:effective-settings

# Run on Linux with a separate local Maven cache to prevent stale cache from masking errors.
mvn -B -s ./ci-settings.xml \
  -Dmaven.repo.local=/tmp/nexus-maven-verify \
  dependency:resolve

# Run a real build, including plugin resolution.
mvn -B -s ./ci-settings.xml \
  -Dmaven.repo.local=/tmp/nexus-maven-verify \
  verify
```

`/tmp/nexus-maven-verify` is an example path for a Linux lab; on Windows use a writable lab directory. `help:effective-settings` itself is a plugin and may need to be downloaded through the mirror the first time. Do not share raw effective settings or `-X` debug logs containing secrets; filter/mask them and keep logs internal per policy.

Maven messages may look like:

```text
Using mirror nexus-maven-public
  (https://nexus.example.internal/repository/maven-public/)
  for central (https://repo.maven.apache.org/maven2/).
```

Log formatting and verbosity depend on the Maven version. To verify more reliably, cross-check request logs in Nexus, components cached in the proxy, and network traffic from the runner. **A successful build with an existing cache in `~/.m2/repository` does not prove requests went through Nexus.** There is no need to delete the shared Maven cache; use a separate cache directory for testing.

### 7.2. Understanding Cache and Offline Mode

Maven has a **local cache** on the client (`~/.m2/repository` or the `maven.repo.local` path); the Nexus proxy has a **server-side cache**. The two caches are independent:

- If the Maven local cache has all dependencies/plugins, it can build without contacting Nexus.
- If Nexus has the artifact in its proxy cache, it can serve it when upstream is temporarily unreachable, depending on policy and metadata state.
- Uncached artifacts, new metadata, or expired policies may require upstream access.

`mvn -U` forces checking for snapshot updates and cached failures according to Maven behavior; this flag does not fix an incorrect mirror URL, TLS, or RBAC. `mvn -o verify` uses the client's local Maven cache; offline success does not prove the Nexus server has cached all dependencies. During testing, explicitly record **which cache tier** you are testing.

## 8. Mirror Is for Downloading; Publishing Uses distributionManagement

The development team publishes `pricing-core:1.4.2` to a **Maven hosted** repository. In the producer's `pom.xml`:

```xml
<distributionManagement>
  <repository>
    <id>nexus-maven-releases-publish</id>
    <url>https://nexus.example.internal/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-maven-snapshots-publish</id>
    <url>https://nexus.example.internal/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

In `<servers>` of the settings used by the producer, declare **write credentials** matching the deploy target `id`:

```xml
<server>
  <id>nexus-maven-releases-publish</id>
  <username>${env.NEXUS_PUBLISH_USER}</username>
  <password>${env.NEXUS_PUBLISH_TOKEN}</password>
</server>
```

This `<server>` block must reside inside `<servers>`, and can be in the same file as the read credentials if the pipeline needs both. `mvn -B deploy` uses `distributionManagement` to write to **hosted**, whereas the mirror is used when Maven resolves dependencies/plugins. **Do not assume `mirrorOf=*` means "maven deploy will publish to the maven-public group."** Separate read and publisher accounts following the principle of least privilege.

## 9. Integrating the Mirror into a CI/CD Pipeline

A Maven job needs centrally managed settings, a network path to Nexus, and securely injected secrets. Example command:

```bash
# Runner receives ci-settings.xml from managed configuration;
# NEXUS_READ_USER/NEXUS_READ_TOKEN are supplied by the CI secret manager.
mvn -B -ntp \
  -s /workspace/ci-settings.xml \
  -Dmaven.repo.local=/workspace/.m2-cache \
  clean verify
```

Here `-B` disables interactive mode, `-ntp` reduces progress logs, and `-s` specifies the exact settings file. The `/workspace` path is a Linux CI example, not a requirement. A shared Maven cache can speed up builds but can also hide configuration errors; during a PoC, test with a fresh runner/fresh cache at least once. Do not run tests by deleting `~/.m2` for all users.

Principles to maintain:

1. **HTTPS and CA:** The JVM must trust Nexus's CA; configure the truststore properly instead of disabling SSL verification.
2. **Secrets:** Tokens are supplied by the CI vault/secret manager, never printed to the console or stored in source code.
3. **RBAC:** Consumers read the group, publishers write to the properly scoped hosted repo, and administrators have separate accounts.
4. **Dependency sources:** The group contains only approved upstreams; do not configure direct Internet fallback to bypass policy.
5. **Reproducibility:** Restrict dynamic versions; record version, commit, checksum, build ID, and plugin versions for auditing.
6. **Observability:** Monitor 401/403/404 responses, build duration, traffic/cache hits, upstream errors, and Nexus storage capacity.

## 10. Troubleshooting Common Errors

| Symptom | Common Cause | Verification and Fix |
| --- | --- | --- |
| Maven still downloads directly from the Internet | Wrong user settings, `-s` not passed, `mirrorOf=central` misses other repos | Check effective Maven config, mirror ID/matching, logs, and requests reaching Nexus |
| `401 Unauthorized` | Token not injected or `server.id` does not match **mirror ID** | Check `<mirror><id>` and `<server><id>`, secret injection, and auth realm |
| `403 Forbidden` | Authenticated but missing read permission | Check repository-view role/privileges on the group and artifact scope |
| `404 Not Found` for internal artifact | Wrong coordinates/version, hosted not added to group, or not published | Check `pom.xml`, Nexus Browse, group members, release policy |
| `404` or public metadata not updating | Wrong proxy URL/upstream, negative cache, or TTL | Check proxy config, logs/upstream, and perform targeted cache invalidation |
| SNAPSHOT fails to download | Maven has not enabled snapshots, group lacks snapshot hosted repo | Check profile `snapshots.enabled` and member configuration |
| Plugin fails even though dependencies work | Missing plugin repository/proxy, plugin artifact uncached | Check `pluginRepositories`, mirror, group, and run `verify` with clean cache |
| `PKIX path building failed` | JVM does not trust CA, incomplete chain, or hostname mismatch | Check TLS certificate/SAN/truststore; do not disable SSL verification |
| `Blocked mirror for repositories` | Maven HTTP blocker or `blocked` mirror | Switch endpoint to HTTPS, check effective settings and HTTP policy |
| Timeout or DNS error | Runner cannot reach Nexus, reverse proxy, firewall, wrong DNS | Test DNS/TLS/connectivity from the runner itself |
| Build still succeeds when Nexus is down | All artifacts/plugins are already in the local cache | Test with a new isolated cache, cross-check Nexus request logs |
| `mvn -U` still fails | URL, permission, TLS, or group error, not stale metadata | Fix the root cause; `-U` does not replace valid configuration |

Investigate in the order **Maven settings → client network/TLS → Nexus auth/RBAC → group members/proxy/hosted → cache and blob store**. Avoid fixing errors by granting admin rights to CI, enabling anonymous read system-wide, disabling HTTPS, or manually deleting the entire cache/blob store.

## 11. Lab Exercise with Acceptance Criteria

**Lab context:** Nexus already has `maven-public` containing `maven-releases` and `maven-central-proxy`, an internal library `com.acme:pricing-core:1.4.2` is published, a Maven project depends on both internal and public libraries, and a `ci-reader` account has read-only access to the group.

**Execute in order:**

1. Identify the Maven version, actual `settings.xml` used, group URL, members, and read permissions.
2. Write `settings.xml` using `mirrorOf=external:*`, `id=nexus-maven-public`, and `server.id` matching the mirror ID if auth is required.
3. Run `help:effective-settings` with controlled output; verify mirror ID/URL.
4. Run `dependency:resolve` with an empty cache, confirming internal and public dependencies route through Nexus.
5. Run `verify` to download plugins and plugin dependencies; verify the flow via request logs.
6. Test `mirrorOf=central` and compare against `external:*` on a project with a vendor repository; record which sources are not mirrored.
7. If the organization uses snapshots, configure a profile enabling snapshots and add the snapshot hosted repo to the group, then test a snapshot artifact.
8. Verify that a consumer cannot publish to the hosted repo using read credentials; save redacted logs with tokens removed.

| Code | PASS Condition | Evidence |
| --- | --- | --- |
| `MAV-01` | Maven reads the specified settings | `mvn -version`, inspected effective settings |
| `MAV-02` | Mirror pattern, URL, and ID are correct | `<mirrors>` and mirror selection log |
| `MAV-03` | Credentials use mirror ID and have read-only access | `<servers>`, RBAC, filtered auth log |
| `MAV-04` | Internal and public dependencies download via Nexus | Fresh runner cache, Nexus logs, checksum |
| `MAV-05` | Build plugins resolve successfully | `mvn verify` completes |
| `MAV-06` | Download and publish are separated | Read credentials cannot deploy to hosted |
| `MAV-07` | Snapshots work properly if required | Policy/profile/group member and build result |
| `MAV-08` | Observability and troubleshooting results documented | Logs, checklist, and brief conclusion |

**Self-check questions:** Why does `mirrorOf=central` not necessarily block all direct Internet downloads? Should `<server><id>` match `central` or `nexus-maven-public` when downloading via a mirror? Does a mirror make `mvn deploy` write to the group? Why does a successful build with an old local cache not prove traffic went through Nexus? Why do snapshots require both Maven configuration and the group containing the hosted repo?

Learners pass when, starting from a fresh local cache, they can **download internal libraries, public dependencies, and plugins via Nexus**, while proving correct read permissions, routing, and configuration documentation.

## 12. Official References

- [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html): `mirrorOf` patterns, exclusions, and mirror selection order.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): user/global settings locations, credentials, mirrors, profiles.
- [Apache Maven — Settings Descriptor](https://maven.apache.org/ref/3-LATEST/maven-settings/settings.html): schema and attributes of configuration elements.
- [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): integrating Maven with Nexus, mirrors, hosted/proxy/group, and deploy.
- [Sonatype Support — Repository: Troubleshooting Artifact Download Failures](https://support.sonatype.com/hc/en-us/articles/23865666617747-Repository-Troubleshooting-Artifact-Download-Failures): dependency download errors, release/snapshot, repository configuration.
