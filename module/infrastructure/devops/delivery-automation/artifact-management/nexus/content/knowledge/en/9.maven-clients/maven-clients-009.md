# Diagnosing Endpoints, Profiles, and Effective Maven Configuration with Sonatype Nexus Repository

## 1. Objectives and Real-World Context

In environments using **Sonatype Nexus Repository** to manage and distribute artifacts, Maven may read dependencies via a **group repository** such as `maven-public`, Nexus proxies access Maven Central or external repositories, and CI/CD pipelines push JARs to **hosted repositories** `maven-releases` or `maven-snapshots`. When these configurations work together, "Which URL is Maven calling?" cannot be answered merely by opening `pom.xml`.

A project may declare Maven Central in its POM yet get mirrored to Nexus via `settings.xml`. A profile may be activated on a laptop but inactive in CI, causing Maven to use a different repository. Or a user may have the right password while `<server><id>` fails to match the mirror ID, resulting in HTTP 401.

This lesson in the **Maven client** chapter helps you:

1. Locate every configuration source Maven is using, including inside CI.
2. Read `help:effective-settings`, `help:effective-pom`, and `help:active-profiles`.
3. Distinguish dependency/plugin read endpoints, mirrors, credentials, and deploy endpoints.
4. Reproduce requests with an isolated local Maven repository to eliminate stale cache effects.
5. Diagnose wrong profiles, URLs, 401/403, 404, TLS errors, offline mode, and plugin errors.

URLs like `nexus.example.org` and repository/account names in this lesson are illustrative. Substitute your actual configuration and verify behavior against the running Maven, Maven Help Plugin, and Nexus Repository versions.

## 2. Map of Maven Configuration Sources

| Source | Typical Location | What Can It Change? |
| --- | --- | --- |
| **Project POM** | `pom.xml`, modules | Dependencies, plugins, repositories, `pluginRepositories`, profiles, `distributionManagement` |
| **Parent POM / Super POM** | Via inheritance and Maven defaults | Dependency/plugin management and default repositories |
| **Global settings** | Maven install dir `conf/settings.xml` | Mirrors, servers, HTTP proxies, profiles |
| **User settings** | `~/.m2/settings.xml` | User-specific mirrors, servers, proxies, profiles |
| **Custom settings** | `-s /path/to/settings.xml`, `-gs /path/to/global-settings.xml` | Overrides corresponding default settings paths |
| **Project config** | `.mvn/maven.config`, `.mvn/jvm.config`, Maven Wrapper | CLI/JVM options and Maven distribution |
| **CLI / environment** | `-P`, `-D`, `-o`, `-U`, `JAVA_HOME`, CI environment | Profiles, properties, offline/update flags, JDK |
| **Local repository** | Typically `~/.m2/repository` or `-Dmaven.repo.local=...` | Downloaded artifacts/plugins and local metadata cache |

Maven merges global and user settings; for conflicting fields, **user settings generally take precedence**. Meanwhile, POM inheritance, active profiles, mirror matching, and plugin resolution each follow their own rules. Do not assume a single linear precedence order applies to all fields.

**Maven Wrapper** `./mvnw` can invoke a different version than `mvn` on `PATH`. `.mvn/maven.config` can inject flags into every project invocation. Thus two machines running the same commit can still use different settings, JDKs, active profiles, and local caches.

### 2.1. Chain from POM to Actual Called URL

```mermaid
flowchart TD
    A["pom.xml + parent POM + active profiles"] --> B["Repositories / pluginRepositories"]
    S["Global/user settings + CLI + .mvn config"] --> C["Maven effective configuration"]
    B --> C
    C --> D{"Mirror matching repository ID?"}
    D -- Yes --> E["Use mirror endpoint, e.g. Nexus group"]
    D -- No --> F["Use original repository URL"]
    E --> G["Credentials by mirror ID"]
    F --> H["Credentials by repository ID if needed"]
    G --> I["Maven local cache + network request"]
    H --> I
```

This is a conceptual diagram. At any moment Maven may need to resolve a dependency, parent POM, plugin, or metadata; actual HTTP requests also depend on cache state and release/snapshot policies.

### 2.2. Distinguishing Commonly Confused Elements

| Element | Role | Example |
| --- | --- | --- |
| `<repositories>` | Dependency download sources | Repository ID `central` or `company-maven` |
| `<pluginRepositories>` | Maven build plugin download sources | Plugin repository ID `company-plugins` |
| `<mirrors>` | Redirects repositories matching `mirrorOf` | Central mirrored to Nexus group |
| `<servers>` | Credentials bound to the selected endpoint ID | `nexus-public` or `nexus-releases` |
| `<profiles>` | Configuration active only when the profile is enabled | `company-nexus` |
| `<distributionManagement>` | Declares release/snapshot deploy destinations | Hosted `maven-releases` |
| Local repository | Where Maven stores artifacts/plugins locally | `~/.m2/repository` |

**A mirror does not automatically change the deploy target**; `distributionManagement` and publish accounts must still be configured separately. Also avoid confusing the **Maven local repository** with a **Nexus repository** or Nexus proxy cache.

## 3. Selecting the Right Endpoint in Nexus

| Illustrative URL | Nexus Repository Type | Purpose |
| --- | --- | --- |
| `https://nexus.example.org/repository/maven-public/` | Maven group | Read dependencies, parent POMs, and plugins across members |
| `https://nexus.example.org/repository/maven-central-proxy/` | Maven proxy | Proxies Maven Central and caches on demand |
| `https://nexus.example.org/repository/maven-releases/` | Maven hosted | Publish or read internal releases |
| `https://nexus.example.org/repository/maven-snapshots/` | Maven hosted | Publish or read internal snapshots |

Maven clients typically use the group to **resolve**, while CI uses hosted repositories to **deploy**. A group aggregates hosted/proxy members rather than storing an independent data copy. If the group lacks the hosted or proxy member serving the requested coordinates, Maven can receive a 404 even though the group URL itself is valid.

Three segments to observe during investigation:

- **Client → Nexus:** URLs in Maven logs, mirrors, credentials, and local cache.
- **Nexus group → member:** which hosted/proxy contains the artifact? Are repositories online, and what are the release/snapshot policies, permissions, and member order?
- **Nexus proxy → upstream:** remote storage, TLS, auth, DNS, cache, and status of Maven Central/vendor.

If a developer can reach Maven Central directly while Maven through Nexus fails, the fault may lie on **Nexus server → upstream**, not on the laptop's Internet connection.

## 4. Gathering Evidence About the Running Maven Process

### 4.1. Maven and Java Versions

Inside the project directory:

```bash
mvn -version
```

If the project uses Maven Wrapper:

```bash
./mvnw -version
```

On Windows, use `mvnw.cmd`. Record the Maven version, Java version, working directory, and full Maven command (with credentials stripped). If CI runs `mvnw` while a developer runs `mvn`, align them before changing repository settings.

### 4.2. Which Settings File Is Actually Used?

Suppose CI runs:

```bash
mvn -B -ntp -s ./ci/maven-settings.xml clean verify
```

Here Maven uses the specified settings path relative to the **job's working directory**, not the `~/.m2/settings.xml` file the developer just edited. Check:

1. Does the CI script pass `-s` or `-gs`?
2. Is the file path valid relative to the current working directory?
3. Is this file supplied by the repository, job template, secret manager, or runner image?
4. Are Maven options injected via `.mvn/maven.config` or the runtime environment?
5. Are `-P`, `-D`, `-o`, or `-U` added in another step?

Do not dump all CI environment variables to inspect settings, as that can expose tokens/passwords. For secrets, verify only the injection source and variable names.

### 4.3. Diagnostic Evidence Table

| What to Collect | Questions to Answer |
| --- | --- |
| Exact command executed | `mvn` or Wrapper? `-s`? `-P`? `-D`? Offline? |
| Effective settings | Which mirrors, server IDs, proxies, and `activeProfiles`? |
| Effective POM | Which repos, pluginRepos, versions, and profiles after merging? |
| Active profiles | Do activation conditions actually match? |
| Request URL | Did Maven actually call Nexus or Central/vendor? |
| Request type | Dependency, plugin, parent POM, deploy, or non-Maven script? |
| HTTP status | 401/403, 404, timeout, TLS, cached failure? |
| Cache | Is the artifact already in the local Maven repo or proxy cache? |

## 5. Inspecting Effective Configuration with Maven Help Plugin

### 5.1. Effective Settings

```bash
mvn -B -ntp -s ./ci/maven-settings.xml \
  help:effective-settings \
  -Doutput=./effective-settings.xml
```

The output lets you inspect mirrors, server IDs, proxies, and profiles from settings. Protect this file as **potentially sensitive data**: certain configurations or plugins may expose internal details or credentials; do not commit it or post full logs publicly.

Example snippet to look for:

```xml
<mirrors>
  <mirror>
    <id>nexus-maven-public</id>
    <mirrorOf>*</mirrorOf>
    <url>https://nexus.example.org/repository/maven-public/</url>
  </mirror>
</mirrors>
<activeProfiles>
  <activeProfile>company-nexus</activeProfile>
</activeProfiles>
```

If the expected mirror is missing, re-check the settings file path, `-s/-gs` flags, and Maven version. If the mirror appears, that confirms **the configuration was loaded**, though not yet that it matches the repository ID of the failing request.

### 5.2. Effective POM

In a project with a valid POM:

```bash
mvn -B -ntp -s ./ci/maven-settings.xml \
  help:effective-pom \
  -Doutput=./effective-pom.xml
```

When supported by the plugin version, enable verbose mode to trace declaration origins:

```bash
mvn -B -ntp -s ./ci/maven-settings.xml \
  help:effective-pom -Dverbose \
  -Doutput=./effective-pom-verbose.xml
```

Check `repositories`, `pluginRepositories`, `distributionManagement`, dependency management, and plugin versions. **The effective POM may still show Central** even when Maven actually contacts Nexus via a mirror: mirror selection happens at the resolution layer, so verify using effective settings and request logs.

### 5.3. Active Profiles

```bash
mvn -B -ntp -s ./ci/maven-settings.xml help:active-profiles
```

Or explicitly activate a profile:

```bash
mvn -B -ntp -s ./ci/maven-settings.xml \
  -Pcompany-nexus help:active-profiles
```

Profiles can be activated via `-P`, `<activeProfiles>` in settings, or `<activation>` conditions (property/JDK/OS/file, etc.). If an ID does not exist in any source Maven reads, passing `-P` alone cannot create a new repository; inspect warnings and the actual list of active profiles.

**Note:** Help Plugin goals must also be resolved by Maven like normal plugins. If the plugin is not in the local cache, a Maven client with broken networking/mirror config may fail to download `help:effective-settings` itself. In that case, start from the raw config files and initial request logs instead of concluding the POM is invalid.

## 6. Diagnosing mirrorOf and Credential Server IDs

### 6.1. Mirroring to a Nexus Group

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

With `mirrorOf=*`, Maven replaces matching repositories with this Nexus endpoint during resolution. It can serve both dependencies and plugins if the group contains the right members; it does not automatically add missing vendor upstreams to the Nexus group.

| mirrorOf Pattern | Meaning |
| --- | --- |
| `*` | Matches Maven repositories |
| `central` | Matches repository **ID** `central` |
| `external:*` | Matches remote repos other than localhost/`file:` |
| `*,!special-repo` | Matches most repos, excluding repository ID `special-repo` |

Patterns targeting external HTTP repositories depend on Maven version. **`mirrorOf` matches IDs, not URLs**. When multiple mirrors exist, selection rules must be verified for the running Maven version; avoid overlapping, ambiguous rules.

### 6.2. Server ID Must Match the Endpoint Selected by Maven

For mirror ID `nexus-maven-public`, declare matching credentials:

```xml
<servers>
  <server>
    <id>nexus-maven-public</id>
    <username>${env.NEXUS_READ_USER}</username>
    <password>${env.NEXUS_READ_PASSWORD}</password>
  </server>
</servers>
```

The two environment variables are placeholders for securely provisioned secrets. If settings only has `<server><id>central</id>` while Maven selects mirror `nexus-maven-public`, credentials will not be applied even if the username/password are valid.

For a repository **without a mirror**, credentials are looked up by the repository ID. For **deploy**, credentials must match the ID in `distributionManagement` (see section 8), not the read mirror.

## 7. Diagnosing Maven Profiles Containing Repositories

A settings profile can be used to add Maven sources. This is a **separate configuration approach** from the wildcard mirror in section 6:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <profiles>
    <profile>
      <id>company-nexus</id>
      <repositories>
        <repository>
          <id>company-maven</id>
          <url>https://nexus.example.org/repository/maven-public/</url>
          <releases><enabled>true</enabled></releases>
          <snapshots><enabled>false</enabled></snapshots>
        </repository>
      </repositories>
      <pluginRepositories>
        <pluginRepository>
          <id>company-plugins</id>
          <url>https://nexus.example.org/repository/maven-public/</url>
          <releases><enabled>true</enabled></releases>
        </pluginRepository>
      </pluginRepositories>
    </profile>
  </profiles>
  <activeProfiles>
    <activeProfile>company-nexus</activeProfile>
  </activeProfiles>
</settings>
```

A profile declared in `<profiles>` is **not necessarily active**; in the example above, `<activeProfiles>` activates it. Profile configuration adds repositories—it **does not force every URL through Nexus like a wildcard `mirrorOf`**. When the organization requires strict control of all download sources, evaluate mirrors and egress policies.

Reasons a profile behaves differently between a laptop and CI:

- The job does not pass `-Pcompany-nexus`, or uses settings without the corresponding `<activeProfiles>`.
- `<activation>` depends on JDK, OS, property, or file conditions that differ across machines.
- Both parent POM and project POM define profiles with the same ID/different sources; check how Maven merges them.
- `activeByDefault` does not remain active once another profile is explicitly activated.
- Different Maven versions, `.mvn/maven.config`, or CI flags.

If profile `company-nexus` appears in effective settings yet is absent from `help:active-profiles`, check its **activation mechanism**; being defined does not mean Maven merged its contents into the active build model.

## 8. Distinguishing Dependency Resolution, Plugin Resolution, and Deploy

### 8.1. Dependencies Differ from Plugins in Download Sources

A Maven project typically declares dependencies under `<dependencies>`:

```xml
<dependencies>
  <dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
  </dependency>
</dependencies>
```

Dependencies are fetched from `<repositories>` after Maven applies active profiles, mirrors, and policies. **Build plugins** such as Maven Compiler Plugin or Maven Surefire Plugin are resolved from `<pluginRepositories>`; plugins also carry their own dependencies.

A classic case: Maven downloads JARs fine yet fails with `PluginResolutionException` or "No plugin found for prefix." In that situation, do not look only at `<repositories>`; check `pluginRepositories`, mirrors, group membership, plugin versions, and caches. With a valid `mirrorOf=*`, both dependency and plugin sources route through the same Nexus group, though that group must still serve the required plugin artifacts.

### 8.2. Deploy Uses a Separate Endpoint

Internal publishing with Maven Deploy Plugin typically uses `<distributionManagement>` in the POM:

```xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.org/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.org/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

In `settings.xml`, publish credentials need `<server>` IDs `nexus-releases` or `nexus-snapshots` matching the build being deployed. **A download mirror does not alter the deploy URL**. If `mvn verify` succeeds yet `mvn deploy` returns 401/403, inspect deploy credentials, publish permissions on the **hosted** repo, version policy, and redeploy policy; never grant write permissions on a group or proxy to fix it.

Maven `-SNAPSHOT` builds also use metadata and timestamped filenames. Snapshot coordinates in a POM may not match the exact physical filename in the hosted repository; inspect metadata when troubleshooting snapshot errors.

## 9. Verifying the Real Endpoint with an Isolated Local Maven Repository

A successful build on a laptop does not prove Nexus is serving the package: Maven can pull artifacts/plugins from `~/.m2/repository` without sending network requests.

### 9.1. Create Minimal Diagnostic Settings

Example `settings-diagnostic.xml` saved in the working directory, replacing the placeholder domain with your real Nexus:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

This is a read configuration for environments not requiring login. If Nexus requires authentication, add `<servers>` with the mirror ID and matching secret per password protection practices. This test file is for diagnostics only; in CI, prioritize investigating the **job's actual effective settings** so you do not hide differences between settings files.

### 9.2. Use a Plugin with an Explicit Version

```bash
mvn -B -ntp -s ./settings-diagnostic.xml \
  -Dmaven.repo.local=./.m2-diagnostic \
  org.apache.maven.plugins:maven-dependency-plugin:3.7.1:get \
  -Dartifact=org.apache.commons:commons-lang3:3.14.0 \
  -Dtransitive=false
```

This downloads demo artifact `commons-lang3:3.14.0`. Maven may also download Maven Dependency Plugin and its own dependencies, so logs will contain more than a single POM/JAR request.

- `-Dmaven.repo.local=./.m2-diagnostic` uses an isolated temporary local repository to test live connectivity.
- `-Dtransitive=false` skips transitive dependencies of the **target artifact**, without skipping dependencies of the running Maven plugin itself.
- `-B` runs in batch mode; `-ntp` suppresses download progress output.
- Choose only approved plugin and library versions that actually exist in the Nexus source under test.

Do not delete developers' real local repositories or production proxy caches to "force Maven to re-download." Clean up the diagnostic directory afterward once sure no other job uses it.

### 9.3. Cross-Check Three Types of Evidence

1. **Maven logs:** Do lines show downloads from `https://nexus.example.org/repository/maven-public/`? Does anything fall back to Central unexpectedly?
2. **Nexus:** Does the group/member serve the expected package? If via a proxy, was the asset cached and do logs show upstream activity?
3. **Content:** Were POM/JAR files downloaded cleanly, and can checksums be verified when integrity checks are part of the goal?

To test HTTP independently of Maven, issue a GET to a POM known to exist:

```bash
curl --fail --location --show-error \
  --output commons-lang3-3.14.0.pom \
  --write-out 'HTTP %{http_code}\n' \
  'https://nexus.example.org/repository/maven-public/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom'
```

If the endpoint requires Basic Auth, use `curl --user USERNAME` to enter the password interactively (where supported), avoiding embedding passwords in commands or URLs. In PowerShell, use `curl.exe` if `curl` is an alias. Never disable TLS verification.

**HTTP 200 from curl** proves only that the URL can return content; it does not prove Maven is using the right settings, profiles, and server IDs. Pair it with Maven logs and the three Help Plugin goals.

## 10. Using Debug Logs Under Control

If the steps above do not clarify the target URL, use Maven's debug flag:

```bash
mvn -X -B -ntp -s ./settings-diagnostic.xml \
  -Dmaven.repo.local=./.m2-diagnostic \
  validate
```

`validate` does not normally trigger dependency downloads; it only reveals part of startup/configuration. To debug downloads, run a goal that actually resolves dependencies or plugins (as in section 9) in an environment with protected logs.

**`-X` logs can expose sensitive data** from URLs, properties, plugins, headers, or extensions. Enable only when scoped appropriately and sanitize logs before sharing; never upload raw debug logs as public CI artifacts.

Useful log indicators:

| Log Signal | Initial Analysis |
| --- | --- |
| `Using mirror nexus-maven-public for central` | Maven selected the mirror while resolving repo ID `central` |
| Request to Maven Central when Nexus is expected | Mirror did not apply, wrong settings, or plugin/script bypassed Resolver |
| `401 Unauthorized` | Check credentials, `server id`, and the actual endpoint called |
| `403 Forbidden` | Check read/publish permissions, policies, repository/members, and user |
| `404 Not Found` | Path, artifact version, group member, version policy, or negative cache |
| `PKIX path building failed` | Client or upstream certificate/CA/JDK truststore needs checking |
| `Unknown host` / `Connect timed out` | DNS, firewall, proxy, and network reachability |
| `Non-resolvable parent POM` | Check parent coordinates, `relativePath`, profile, and repository resolution |
| `No plugin found for prefix` | Check `pluginRepositories`, plugin metadata, and mirrors |
| `was not found ... during a previous attempt` | Likely related to Maven's cached failed download state |

Messages are indicators only, not substitutes for inspecting actual URLs and requests. Separate **Maven → Nexus** from **Nexus → Maven Central/vendor upstream** to pinpoint which hop owns the network/TLS issue.

## 11. Errors Caused by Local Cache, Offline Mode, and Update Policy

### 11.1. Local Maven Repository and Cached Failures

When Maven fails to find an artifact, the local repository can store status markers like `.lastUpdated`. Subsequent runs may reuse that cached failure until the update interval elapses, without immediately contacting the repository again. Verify `-Dmaven.repo.local`, artifact paths, and profiles/endpoints before concluding Nexus is out of date.

### 11.2. Effect of `-U`

`mvn -U` asks Maven to check for updates according to its rules, especially for snapshots, metadata, and prior resolution failures; this helps after an upstream package is published.

However, `-U`:

- Does not make an unpublished upstream artifact exist.
- Does not fix `401/403` permissions or a misconfigured mirror.
- Does not clear/invalidate **negative cache on a Nexus proxy**.
- Does not replace verifying the Maven local repository and version policies.

If a Nexus proxy previously cached a 404, check the TTL and use targeted invalidation/refresh on **that specific repository** only with justification, permission, and impact assessment.

### 11.3. Offline Mode

If the CLI or `.mvn/maven.config` inadvertently includes `-o`, Maven runs **offline** and makes no remote repository requests even when Nexus URLs are configured properly. A runner with a populated local cache can still build offline, while a fresh runner missing plugins will fail. That is not evidence that the Nexus group or proxy is working.

### 11.4. Same Commit, Different Results on Two Runners

Common causes of divergence: Maven/JDK versions, `mvnw` vs. `mvn`, settings file/secret injection, active profiles, DNS/TLS trust, local cache, and update policies. Reproduce in an environment with controlled Maven/JDK, settings, and local repo rather than comparing `pom.xml` alone.

## 12. Diagnostic Table for Endpoint, Profile, and Effective Configuration Errors

| Symptom | Common Cause | What to Check |
| --- | --- | --- |
| Developer hits Nexus, CI hits Central | CI reads different settings, `mirrorOf` mismatch, different Maven wrapper | Compare commands, `-s`, effective settings, and logged URLs |
| Effective POM shows Central yet logs hit Nexus | Mirror settings are working | Normal if mirror/group are configured properly |
| Profile repository defined yet inactive | Missing `-P`/`activeProfiles` or activation condition unmet | `help:active-profiles`, profile source, JDK/OS/properties |
| Dependencies resolve yet Maven plugin fails | `pluginRepositories`/mirror/plugin version/cache | Effective POM, plugin resolution logs, group members |
| Maven receives 401 reading group | Mirror ID differs from server ID or secret not injected | Effective settings, secrets source, and read user |
| `mvn verify` passes, `mvn deploy` gets 403 | Wrong deploy credentials or hosted policy | `distributionManagement`, deploy server ID, publish/redeploy privileges |
| Package just published yet Maven still gets 404 | Wrong coordinates/path, snapshot policy, local cache, Nexus negative cache | Check upstream/members, metadata TTL, and update policy |
| TLS fails in CI, passes on developer machine | Different JDK CA/truststore or TLS proxy | `mvn -version`, cert chain, CI network setup |
| Request times out | Network failure from client to Nexus or Nexus to upstream | Check DNS/routes, proxies, logs, and health on both sides |
| Maven offline reports missing plugin | `-o` enabled or incomplete cache | Command, `.mvn/maven.config`, local repo |
| Group cannot find internal package | Hosted missing from group, wrong version, insufficient permissions | Group membership, endpoint, policy, and actual assets |
| Same project resolves a different version | Different dependency management/BOM/profile/version range | Effective POM, active profiles, dependency tree |
| Logs mention non-Nexus URL despite valid mirror | Plugin, extension, or custom script calls URL directly | Separate non-Resolver network calls from dependency resolution |

## 13. Practice Scenarios with Answers

**Scenario A.** `pom.xml` has no Nexus URL, the effective POM still lists Maven Central, yet Maven logs show downloads from `maven-public`. Is the config contradictory?

**Answer:** Not necessarily. A mirror from effective settings can replace the URL during resolution. Check `mirrorOf` and Maven's mirror-selection log lines.

**Scenario B.** Mirror ID is `nexus-maven-public`; `<servers>` only contains `id=central`. Maven returns 401.

**Answer:** You need a server ID matching **the mirror ID actually selected**. Also verify secret injection, user status, and read permissions on the Nexus group.

**Scenario C.** Profile `company-nexus` exists in settings, yet `help:active-profiles` omits it on CI.

**Answer:** Check `activeProfiles`/`-P`, activation conditions, the exact settings file loaded, Maven version, and CI config. Simply defining a profile does not activate its repositories.

**Scenario D.** `mvn test` passes on a developer machine; a fresh CI runner cannot find Maven Surefire Plugin.

**Answer:** The developer likely has the plugin cached. Compare `pluginRepositories`, mirrors, Help Plugin outputs, plugin versions, and Nexus permissions; test with an isolated local repo.

**Scenario E.** Maven `-U` still gets 404 after a vendor just published a new version via a Nexus proxy.

**Answer:** Check whether the artifact exists upstream, check Nexus negative cache/metadata cache, and check Maven local cache. `-U` does not directly invalidate Nexus caches.

**Scenario F.** Maven reads dependencies from `maven-public` cleanly yet deploying a release to `maven-releases` fails with 403.

**Answer:** Resolution and deployment use separate URLs and privileges. Check `distributionManagement`, deploy server ID, publish account, and hosted policy. Never grant write access on the group to fix it.

**Scenario G.** CI runs `mvn -o verify` successfully while Nexus is unreachable.

**Answer:** The build likely ran entirely from local cache; it does not prove the Nexus endpoint or proxy upstream is available.

## 14. Sequential Investigation Procedure

1. **Inspect the actual command:** Maven/Wrapper/JDK versions, working directory, `-s/-gs`, `-P`, `-o`, and options loaded from project/CI.
2. **Inspect effective settings:** `help:effective-settings` to verify mirrors and server IDs; protect the output.
3. **Verify profiles:** `help:active-profiles` and activation conditions.
4. **Inspect effective POM:** `help:effective-pom` to inspect repositories, `pluginRepositories`, deployment config, and plugin/dependency versions.
5. **Identify real URLs:** distinguish the resolve endpoint (usually Nexus group) from deploy (hosted) and proxy upstream.
6. **Reproduce under control:** use an isolated local Maven repo to download a known artifact/plugin and observe requests and logs.
7. **Isolate the fault:** credentials/permissions, repository members/policies, local/negative cache, DNS/TLS/network, blob store, or upstream.
8. **Fix the right config and re-verify:** store changes in managed CI/infrastructure configuration, test with the same Maven/JDK versions, and verify both reads and publishes if in scope.

Avoid bulk-wiping Maven caches or Nexus proxy caches before knowing which layer failed. An inactive profile or mismatched mirror ID can mimic a broken repository.

## 15. Pre-Handover Pipeline Checklist

- [ ] Maven/Wrapper and Java versions documented; working directory verified.
- [ ] Confirmed which global/user/`-s`/`-gs` settings file Maven actually uses.
- [ ] `help:effective-settings` confirms mirrors and server IDs without exposing secrets.
- [ ] `help:active-profiles` lists all intended profiles.
- [ ] `help:effective-pom` verified for repositories, `pluginRepositories`, and `distributionManagement`.
- [ ] Maven resolution URLs route to approved Nexus endpoints without unintended upstream calls.
- [ ] Read credentials match mirror/repository ID; deploy credentials match `distributionManagement` ID.
- [ ] Tested end-to-end requests using an isolated local Maven repository where needed.
- [ ] Distinguished Maven local cache errors, Nexus negative cache, and upstream errors.
- [ ] Diagnostic steps documented for 401/403, 404, TLS, timeout, offline mode, and plugin resolution.
- [ ] Maven releases/snapshots publish to appropriate hosted repos; group/proxy used for reading.
- [ ] Settings, logs, and diagnostic reports protected against password/token leakage.

## 16. Key Takeaways

When Maven runs with Sonatype Nexus Repository, the **effective endpoint** is the combined result of the POM, global/user settings, CLI flags, active profiles, mirror selection, and local cache state. Reading `pom.xml` or seeing a profile declared is not enough to conclude Maven is hitting the right Nexus group.

Use `help:effective-settings`, `help:active-profiles`, and `help:effective-pom` to inspect configuration; then verify with real download requests using an isolated local repository. Separate mirrors for **reading dependencies/plugins** from `distributionManagement` for **deploying to hosted**, while protecting credentials and logs. This ordered diagnostic workflow keeps Maven pipelines reliable, auditable, and straightforward to troubleshoot.
