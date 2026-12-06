# Checking Why Gradle or Maven Still Accesses Repositories Outside Nexus

When Sonatype Nexus Repository is designated as the centralized artifact access point, Maven and Gradle builds must fetch dependencies, plugins, and metadata through approved internal repositories. If a build still connects directly to Maven Central, the Gradle Plugin Portal, or another public repository, the cause usually lies in an unmigrated repository declaration, a user/CI setting overriding shared config, or a separate download flow such as Gradle Wrapper.

Troubleshooting must separate two questions: which URL is the build tool fetching dependencies from, and can the build machine still connect directly to the Internet? Changing a URL in one config file does not prove every download flow routes through Nexus. This article presents how to trace Maven and Gradle, audit commonly overlooked config points, and verify with a clean build.

## 1. Understand the Download Flows That Must Be Controlled

A Java build can open several independent connections:

- Maven downloads dependencies and metadata from `repositories`, downloads plugins from `pluginRepositories`, or inherits repositories from a parent POM and active profiles.
- Maven Deploy Plugin pushes artifacts to the URL declared in `distributionManagement`. This publish flow is separate from dependency resolution.
- Maven Wrapper may download the Maven distribution via `distributionUrl` in `.mvn/wrapper/maven-wrapper.properties` before Maven runs.
- Gradle downloads plugins via `pluginManagement.repositories`, legacy plugins via `buildscript.repositories`, and project dependencies via `repositories` or `dependencyResolutionManagement.repositories`.
- Gradle Wrapper downloads the Gradle distribution via `distributionUrl` in `gradle/wrapper/gradle-wrapper.properties` before executing the build.
- Custom build scripts, plugins, or tasks may download files independently using HTTP clients, `curl`, `wget`, or custom libraries.

Consequently, a build might resolve dependencies through Nexus while still downloading the Gradle distribution from the Internet; or plugins may route through Nexus while project dependencies still pull from a repository declared in `build.gradle`. Every flow must be checked rather than searching for just one URL in the project.

```mermaid
flowchart TD
    A[CI worker] --> B{Request type}
    B --> C[Maven or Gradle dependency/plugin]
    B --> D[Maven or Gradle Wrapper distribution]
    B --> E[Custom script or download tool]
    C --> F[Effective repository URL]
    F --> G[Nexus group/proxy]
    F -. overlooked config .-> H[External repo outside Nexus]
    D --> I[distributionUrl]
    E --> J[URL chosen by script/plugin]
```

## 2. Checking Maven

### Where Maven Gets Repositories

Maven can obtain repositories from multiple sources depending on project configuration and runtime environment:

1. `repositories` and `pluginRepositories` in the project's `pom.xml`.
2. Parent POMs: repositories declared in a parent can be inherited without appearing directly in the current POM file. Imported BOMs supply dependency management metadata, so you still need to inspect repository sources in other configs.
3. Profiles in a POM or `settings.xml`, including environment-activated profiles.
4. Maven global settings (`${maven.home}/conf/settings.xml`) and user settings (`~/.m2/settings.xml`).
5. CLI flags such as `-s`, `-gs`, `-P`, plus configuration passed by the CI job or Maven Wrapper.

Inspect the exact file used by the job. A developer workstation might read `~/.m2/settings.xml`, whereas CI passes a dedicated settings file via `-s`. Also inspect `MAVEN_HOME`, `M2_HOME`, `HOME`/user profile, and the runner working directory since they determine which config files are loaded.

### Using a Mirror to Redirect All Download Repositories to Nexus

In environments requiring all remote repository requests to be centralized, configure a mirror with `mirrorOf` set to `*` in `settings.xml`. The example below routes all remote repositories Maven uses for dependency and plugin resolution to one Nexus group:

```xml
<settings>
  <mirrors>
    <mirror>
      <id>nexus-all</id>
      <name>Approved Nexus group</name>
      <url>https://nexus.example.com/repository/maven-public/</url>
      <mirrorOf>*</mirrorOf>
    </mirror>
  </mirrors>

  <servers>
    <server>
      <id>nexus-all</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

Replace the URL with the appropriate Nexus-managed Maven group endpoint. The `id` in the `server` element must match the mirror `id` so Maven selects the right credentials when accessing the mirror. Supply credentials from CI secrets and protect the settings file; never store real passwords in source control.

Key details to understand:

- `mirrorOf=*` applies to remote download repositories, including repositories declared in POMs and `pluginRepositories`. This catches differently named repositories and funnels them through one endpoint.
- Maven picks one matching mirror per repository. Mirrors do not merge multiple URLs into a failover list. If multiple upstreams are needed, configure members and serving behavior in Nexus.
- `mirrorOf=external:*` matches only external repositories, excluding certain local addresses such as `localhost` and `file:` repositories. Choose the pattern matching organizational policy.
- If multiple mirrors match the same repository, declaration order and mirror selection rules affect the result. Avoid overlapping, hard-to-predict mirror rules.
- `mirrorOf` does not redirect Maven's deploy target. Publishing still uses the URL and `id` in `distributionManagement`; check the hosted repository target and deploy permissions separately.

If the project uses `distributionManagement`, a publish configuration might look like:

```xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.com/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.com/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

In this case, `settings.xml` needs `server` entries with `id` values `nexus-releases` and `nexus-snapshots` with appropriate permissions. Never grant deploy permissions on a group repository just to work around a publish failure; the deploy target is normally a designated hosted repository.

### Determining the URL Maven Actually Uses

These commands inspect effective configuration:

```bash
mvn help:effective-settings -Doutput=effective-settings.xml
mvn help:effective-pom -Doutput=effective-pom.xml
```

Inspect the output for active profiles, mirrors, repositories, and plugin repositories. Note that the `help` plugin goals themselves must be resolved and could be impacted by the very issue under investigation; if they fail to run, inspect settings/POM files and job arguments directly.

To see where Maven is downloading from, rerun the exact goal in a diagnostic environment with verbose logging:

```bash
mvn -X -U verify
```

Look for `Downloading from` and `Downloaded from` lines, and verify the hostname matches Nexus. `-U` tells Maven to check for missing releases and updated snapshots on remote repositories; use it only when reproducing remote resolution checks, as it generates extra requests. Debug logs and effective settings output may contain internal paths or sensitive information; review before sharing.

If Maven still connects directly, check whether the mirror actually resides in the loaded settings file, whether the mirror ID is wrong, whether the job passes a different settings file, whether a profile activates a dedicated repository, or whether an inner Maven invocation is triggered inside a build script.

## 3. Checking Gradle

Gradle has distinct repository blocks. Changing `repositories` in `build.gradle` is insufficient if plugins or the buildscript classpath still use another source.

| Flow | Common Declaration Location | Purpose |
|---|---|---|
| Plugin DSL | `pluginManagement.repositories` in `settings.gradle` or `settings.gradle.kts` | Resolves plugin markers and plugin artifacts used in `plugins {}`. |
| Legacy buildscript | `buildscript.repositories` in `build.gradle` or `build.gradle.kts` | Resolves build script classpath and legacy plugins. |
| Project dependencies | `repositories` in project build files or `dependencyResolutionManagement.repositories` in settings | Resolves libraries depended upon by source code and project configurations. |
| Automatically injected repositories | Gradle init scripts, convention plugins, or third-party plugins | Can add repositories at build startup or during configuration. |
| Gradle distribution | `distributionUrl` in `gradle-wrapper.properties` | Downloads the Gradle runtime before running the build. |

### Centralizing Dependency Repositories in Settings

In Gradle versions supporting dependency resolution management, declare shared repositories in `settings.gradle.kts`:

```kotlin
pluginManagement {
    repositories {
        maven {
            url = uri("https://nexus.example.com/repository/gradle-plugins/")
        }
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven {
            url = uri("https://nexus.example.com/repository/maven-public/")
        }
    }
}
```

In this example, `gradle-plugins` must be configured in Nexus to proxy the approved plugin source; `maven-public` is a group serving standard Maven dependencies. With Groovy DSL (`settings.gradle`), syntax differs slightly while configuration principles remain identical.

`RepositoriesMode.FAIL_ON_PROJECT_REPOS` fails the build if a project or plugin tries to add project-level repositories outside the centrally managed list in settings. This is a useful guardrail to catch decentralized configuration in environments requiring central governance. `pluginManagement.repositories` remains a separate configuration for plugin resolution and must be checked independently.

### Checking Buildscript and Init Scripts

If logs show Gradle still reaching a repository outside Nexus, search for these declarations:

- `mavenCentral()`, `gradlePluginPortal()`, `google()`, or `maven { url = ... }` across all `settings.gradle*` and `build.gradle*` files.
- `buildscript { repositories { ... } }` in the root project or subprojects.
- `pluginManagement.repositories` and plugin marker repositories.
- Init scripts under `GRADLE_USER_HOME/init.gradle`, `init.gradle.kts`, or the `init.d` directory; CI runners may set `GRADLE_USER_HOME` differently from developer accounts.
- Convention plugins, internal plugins, or scripts that dynamically add repositories during build configuration.

Do not search only inside the source code repository. An init script baked into a CI image or provided by the platform team can inject repositories into every build on the runner. Check the `GRADLE_USER_HOME` environment variable, `-I/--init-script` flags, `-Dorg.gradle.project...` flags, and the exact Gradle command invoked by the job.

If you also need to govern `buildscript` dependencies, configure matching repositories inside `buildscript.repositories` or use a managed init script to enforce global policy. Never assume `dependencyResolutionManagement.repositories` automatically overrides every other repository handler.

### Tracing Repositories Used by Gradle

Rerun the failing task with `--info` logging:

```bash
./gradlew --info build
```

On Windows, use `gradlew.bat --info build`. Look for URLs or hostnames in resource-download lines and verify they point to Nexus. You can combine `--stacktrace` to find which plugin or task triggered a request. Avoid `--debug` in shared CI logs because debug output can expose sensitive data.

When reproducing in a clean environment, use a temporary `GRADLE_USER_HOME` to prevent stale caches from hiding requests. Note that Gradle Wrapper will also download its distribution into that directory; that flow is governed by `distributionUrl`, not dependency repositories.

## 4. Checking Maven Wrapper and Gradle Wrapper

Wrappers download the build tool itself before dependency repositories are evaluated. Therefore, a build can fail or reach out to the Internet before any Maven/Gradle logs appear.

For Maven Wrapper, inspect `.mvn/wrapper/maven-wrapper.properties`: `wrapperUrl` (if configured) can download the Maven Wrapper JAR, while `distributionUrl` downloads the Maven distribution. Check checksums as well if configured. For Gradle Wrapper, inspect `gradle/wrapper/gradle-wrapper.properties`, for example:

```properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.10.2-bin.zip
distributionSha256Sum=<verified-sha256>
```

Replace the placeholder with the actual SHA-256 checksum from a trusted release source; never copy a placeholder literally into a config file. If policy requires workers to download exclusively via Nexus, change `distributionUrl` to an internal endpoint prepared to host or proxy the exact distribution. Verify the distribution's checksum and retain checksum verification in config. Never disable checksum verification to work around connection errors.

Do not confuse `distributionUrl` with dependency repositories. Maven mirrors and Gradle dependency repositories do not rewrite Wrapper URLs. Also inspect pipeline steps that install JDKs, download Node, pull Docker images, or fetch auxiliary tools, as each can initiate independent Internet traffic.

## 5. Verification via Network and Logs

### Distinguish Nexus-Routed Access from Direct Access

Run the test on the same runner, user, environment variables, and failing build command. Compare:

1. URLs printed in Maven/Gradle logs.
2. Corresponding entries in Nexus's request log, including timestamp, path, and repository.
3. CI network proxy, firewall, or DNS logs to see which external hostnames the runner contacted.
4. Nexus logs when Nexus contacts upstream. Connections from Nexus to upstream are expected proxy behavior; connections from the runner directly to upstream indicate the client bypassed Nexus.

If build logs show only Nexus URLs while the firewall records the runner connecting directly to an external domain at the same timestamp, check Wrappers, custom scripts, plugin-initiated downloads, and other pipeline steps. Never conclude Nexus proxied a request unless that request appears in Nexus logs or is supported by correlated evidence.

### Using Egress Policy as the Final Control Layer

When the goal is ensuring build machines cannot reach public repositories directly, configure network policy/firewall rules so runners can connect only to Nexus and approved infrastructure services. Allow the Nexus server to reach required upstreams via a separate allowlist. These two network paths are distinct:

- **CI worker → Nexus:** resolves dependencies and publishes to authorized hosted repositories.
- **Nexus → upstream:** proxy repositories fetch content from remote sources.

If you only edit build configs while runners retain unrestricted Internet egress, a new project or plugin can still introduce an external repository. Conversely, if you block egress before provisioning Nexus proxies and Wrapper distributions, builds will fail because required resources are not yet available internally.

Roll out policies environment by environment, test in staging, maintain an approved endpoint inventory, and establish a change process when adding legitimate upstreams. Avoid blocking all network traffic without accounting for essential services such as DNS, identity, source control, or secret management.

## 6. Investigation Workflow When Out-of-Nexus Connections Are Detected

1. **Gather evidence.** Capture the build command, timestamp, hostname, sanitized full URL, running task/goal, and relevant log excerpt.
2. **Classify the request.** Categorize as dependency, plugin, buildscript classpath, Wrapper distribution, or custom download.
3. **Locate the source declaration.** For Maven, check effective settings/POM, profiles, settings files, and CI flags. For Gradle, check settings, project build files, init scripts, plugins, and Wrapper properties.
4. **Select the right Nexus repository.** Verify the proxy/group has the right format, upstream, read permissions, and required content. For publishing, use a designated hosted repository and separate deploy permissions.
5. **Fix at the source configuration.** Replace external URLs with approved Nexus endpoints or remove redundant declarations; update Wrapper distributions separately if that is the source.
6. **Rerun with a clean cache.** Use a temporary local Maven repository or `GRADLE_USER_HOME` to force full re-resolution. Maven example: `mvn -Dmaven.repo.local=/tmp/m2-nexus-check verify`; Gradle example on POSIX shell: `GRADLE_USER_HOME=/tmp/gradle-nexus-check ./gradlew --info build`. On Windows, set the environment variable using PowerShell syntax or create a dedicated temporary user home for the process. Never rely solely on cached runs as proof.
7. **Correlate logs.** Confirm dependency/plugin download requests appear in Nexus and that the runner opened no direct connections to external repositories during the build.
8. **Enable appropriate egress controls.** Once all legitimate flows use internal endpoints, enforce network policy and re-verify pipelines.

When testing with a clean cache, run in a test workspace with adequate disk space. Never delete shared caches on runners serving other active pipelines just to test one build.

## 7. Common Scenarios

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Maven pulls dependencies via Nexus but plugins go to Maven Central | Missing mirror, CI settings not loaded, or different plugin repository config | Check `pluginRepositories`, effective settings, and `mirrorOf`; confirm the mirror applies to plugin repositories. |
| Gradle pulls libraries via Nexus but plugin DSL hits Gradle Plugin Portal | `pluginManagement.repositories` still uses default portal or external config | Declare an internal plugin repository proxying the approved source and verify plugin markers. |
| Gradle still uses URLs declared in a subproject | Project build file or plugin adds repositories | Use centralized repositories with `FAIL_ON_PROJECT_REPOS`; inspect plugins/init scripts adding repositories. |
| Build hits the Internet before any dependency logs appear | Wrapper downloads distribution from `distributionUrl` | Inspect Maven/Gradle Wrapper properties and host an internal distribution with checksum verification. |
| Developer machine uses Nexus while CI connects directly | CI uses different settings/init script, user home, or environment variables | Compare configuration and exact CLI flags in the CI job; check `-s`, `GRADLE_USER_HOME`, and init scripts. |
| Old builds succeed while builds on a fresh worker fail | Local cache masked external repositories or missing artifacts in Nexus | Run a build with a clean cache, identify missing requests, and route sources through Nexus. |

## 8. Criteria to Confirm Remediation

Only conclude that a build routes through Nexus when sufficient evidence is verified:

- Maven/Gradle logs show dependencies and plugins downloading from approved Nexus endpoints.
- Nexus request logs record the corresponding requests in the same time window.
- Wrapper distributions also download from internal sources if policy requires all build tooling to route through Nexus.
- A clean-cache build succeeds, proving results do not depend on pre-existing local caches.
- Network logs or egress policy confirm the runner did not contact public repositories directly during the test.
- Deploy flows target designated hosted repositories with appropriate credentials and deployment policies.

Document approved URLs, corresponding Nexus repositories, config files, and tool versions in the operations runbook. Whenever upgrading plugins, Maven/Gradle, or Wrappers, rerun the verification test because upgrades can introduce new repositories or alter plugin resolution. Combining centralized configuration with egress controls ensures Nexus truly serves as the artifact control point for your build and release pipeline.
