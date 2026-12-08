# Targeted Refresh Instead of Deleting the Entire `.m2` Repository in Maven

## 1. The real-world problem: why can Maven use stale data?

When building Java projects, Apache Maven resolves POMs, parent POMs, BOMs, dependencies, and plugins through repositories. To avoid downloading repeatedly, Maven stores downloaded artifacts and locally built/installed artifacts in the **local repository**.

By default in Maven 3, the local repository is typically:

```text
${user.home}/.m2/repository
```

where `${user.home}` is the Java system property of the account actually running Maven. On Linux this might be `/home/developer/.m2/repository`; on Windows, `C:\Users\Developer\.m2\repository`. That is only the default: `settings.xml` or `-Dmaven.repo.local` can change the active repository path.

Common symptoms that make developers suspect the cache:

- Maven reports **"was cached in the local repository, resolution will not be reattempted until the update interval ..."** after a failed download.
- A `-SNAPSHOT` dependency had a new build deployed, yet the build still uses the previously downloaded copy.
- A specific artifact is corrupted or only partially downloaded in the local repository.
- After switching proxies/mirrors/repository servers, Maven still reports a POM/plugin cannot be found.
- The project has a new parent/BOM, yet the local repo holds data corresponding to an earlier attempt.
- A module group builds on another machine while dependency resolution fails only on this machine.

A common yet expensive reaction is **deleting all of `~/.m2` or `~/.m2/repository`**. This lesson guides you to locate the **actual failing target** and choose the narrowest refresh scope instead of wiping everything.

**Principle:** first identify whether you are fixing **metadata/update policy, a cached artifact, version/dependency graph, repository permissions, or networking**. No single purge command cures every root cause.

## 2. Distinguish three data groups before deleting anything

### 2.1. `~/.m2` does not hold only artifacts

In the Maven user's home directory, typical layout:

```text
~/.m2/
├── settings.xml                 # optional: mirrors, proxies, servers, profiles
├── settings-security.xml        # optional: credential encryption config in Maven 3
├── toolchains.xml               # optional: per-user toolchains
├── wrapper/                     # may contain cache managed by Maven Wrapper
└── repository/                  # local artifact/metadata repository
```

Files outside `repository/` can contain repository config, mirrors, proxies, servers, and **authentication credentials**. Deleting the entire `~/.m2` directory risks losing configuration and breaking pipelines or development environments, in addition to forcing Maven to re-download artifacts.

**Do not confuse:** regular `mvn clean` deletes **project outputs** (like `target/`), not the local repository, and is not a "dependency cache refresh".

### 2.2. The local repository serves two roles

Apache Maven describes the local repository as both:

1. **A cache of artifacts downloaded** from remote repositories (dependencies, plugins, POMs, metadata);
2. **Storage for artifacts installed locally with `mvn install`** from projects on the machine.

For example, `com.example:internal-helper:1.0-SNAPSHOT` that was only `install`ed on a developer's machine may **not exist** on Maven Central or an internal server. Wiping the whole cache deletes that artifact too; to use it again, you must rebuild and reinstall from source.

Maven Resolver also supports metadata, locking, and in some configurations a **split local repository**. Therefore, avoid scripting direct deletions of repository files by guessed paths: internal layout can change and manual operations bypass Resolver synchronization mechanisms.

### 2.3. Local metadata is not the same as a JAR artifact

A Maven artifact is normally identified by `groupId:artifactId:version` and `type`/`classifier` variants. In the classic layout, one artifact may have:
- `.jar`: binary;
- `.pom`: dependency/parent descriptor;
- `maven-metadata*.xml`: version/SNAPSHOT metadata;
- `*.lastUpdated`: trace of unsuccessful checks/downloads in some Resolver versions;
- `_remote.repositories`: metadata recording the artifact's repository origin in some implementations;
- other auxiliary checksum/metadata files.

**Do not manually create, edit, or delete `.lastUpdated` or `_remote.repositories` as a "standard fix" valid across all Maven setups.** They are implementation details. Prefer officially supported options like `-U`, fixing remote repositories, and `dependency:purge-local-repository`.

## 3. Rule for choosing an action: from lightest to stronger

| Symptom / goal | First action | When to escalate? |
| --- | --- | --- |
| New SNAPSHOT not yet visible | `mvn -U ...` | If still failing, check server/metadata; selective purge |
| Cached missing-release failure | `mvn -U ...` | If still failing, purge exact artifact and check mirrors |
| One specific dependency has corrupted JAR/POM | `dependency:purge-local-repository` + `-Dinclude=groupId:artifactId` | Expand to related dependencies only if evidence points there |
| A parent POM, BOM, or plugin needs refresh | `-DmanualInclude=groupId:artifactId` when appropriate | Re-resolve/rebuild after purge; watch deletion scope |
| All dependencies of **one project** need re-checking | Scoped project tree purge or isolated test cache | Do not wipe caches of other projects |
| Suspect stale cache across the whole environment | Test build with `-Dmaven.repo.local` pointing to a fresh empty repo | Clean old cache only after verifying and backing up |
| DNS/TLS/HTTP 401/403/proxy or wrong mirror | Fix repository/settings/permissions first | Purging cannot fix server or network failures |
| Want a different dependency version selected | Update version/POM/BOM/`dependencyManagement` | Clearing cache does not change dependency coordinates |

**Do not start with `rm -rf ~/.m2` or `Remove-Item -Recurse ~/.m2`.** This lesson does not treat those commands as standard recovery procedures.

## 4. Step 0: identify which local repository Maven is using

Before modifying any data, inspect the exact Maven process and configuration.

```bash
mvn -version
```

If using Maven Wrapper:

```bash
./mvnw -version
```

Check `Maven home`, `Java home`, and Maven version. IDEs, terminals, CI, and containers can run Maven under **different user accounts or installations**, leading to different local repositories.

### 4.1. Check effective settings

```bash
mvn help:effective-settings -Doutput=effective-settings.xml
```

Look for `<localRepository>` inside `effective-settings.xml` and inspect relevant repository/mirror/proxy entries. **Do not make this file public** before inspecting and stripping sensitive information.

If the build command passes `-Dmaven.repo.local=/some/path`, the user-property override may differ from effective settings; compare against the **actual command** and debug logs when needed.

### 4.2. Debug repository path and queried repositories

```bash
mvn -X -B -ntp validate
```

In Maven 3 debug logs, locate the local repository path and the remote repositories/mirrors Maven actually considers. Never assume `~/.m2/repository` if debug output shows Maven using another path.

**Security:** `-X` can print extensive configuration and connection details emitted by plugins/environment. Run only in suitable diagnostic environments, store logs carefully, and never share raw output publicly.

## 5. Lightest touch: `-U` requests re-checking per Maven policy

Maven 3 syntax:

```bash
mvn -U -B -ntp clean verify
```

`-U`, long form `--update-snapshots`, asks Maven to **check remote repositories for previously missing releases and updated SNAPSHOTs**.

This is usually the first thing to try before deleting an artifact because:
- it does not delete the whole repository;
- Maven continues using Resolver and repository policy mechanisms;
- if the issue is purely a cached "not found" result or stale SNAPSHOT metadata, one fresh check may suffice.

**Important limitations:**

1. `-U` **does not force re-downloading every existing valid release JAR** already cached. Release versions are expected to be immutable in standard repositories.
2. `-U` **does not automatically upgrade versions** from `1.0.0` to `2.0.0` if the POM pins `1.0.0`.
3. `-U` does not grant server permissions, fix proxies/TLS, or create an unpublished artifact.
4. `-U` does not guarantee code compiles/tests pass; distinguish resolution errors from source/test errors.
5. When in `--offline`/`-o` mode, Maven cannot contact remotes to fetch missing artifacts.

### 5.1. Example missing release error

Suppose the previous build reported:

```text
Could not find artifact com.example:shared-api:jar:1.0.0 in ...
...
was cached in the local repository, resolution will not be reattempted ...
```

The snippet above is only a **message pattern illustration**, not full output from a specific build. If the artifact was later published with the exact coordinates to the server, try:

```bash
mvn -U -B -ntp verify
```

If still missing, check version, repository ID/URL, mirrors in `settings.xml`, credentials, and publish status on the server. Stop repeating purges when the URL or permissions remain wrong.

### 5.2. What do changing SNAPSHOTs mean?

For version `1.0-SNAPSHOT`, Maven can consult metadata to see which timestamped build is newer and when to check remotes. `-U` is suitable when you **need an immediate re-check** instead of waiting for the current update interval.

For **release** `1.0.0`, file contents in a repository should never change while keeping the same coordinates. If a release on a server was accidentally mutated, the sustainable fix is enforcing immutable release policies or bumping the version—not building workflows around deleting caches on every machine.

## 6. `updatePolicy`: why doesn't Maven check remotes every time?

Maven supports separate update check policies for a repository's `releases` and `snapshots`. Supported values include:

| Value | Meaning |
| --- | --- |
| `always` | Check for updates whenever policy is evaluated |
| `daily` | Check once per day; common default |
| `interval:60` | Re-check after a minimum interval of 60 minutes |
| `never` | Do not proactively check for updates when the artifact is already cached |

A repository config fragment in a POM may look like:

```xml
<repositories>
    <repository>
        <id>company-snapshots</id>
        <url>https://repo.example.org/maven-snapshots</url>
        <releases>
            <enabled>false</enabled>
        </releases>
        <snapshots>
            <enabled>true</enabled>
            <updatePolicy>daily</updatePolicy>
        </snapshots>
    </repository>
</repositories>
```

**This is an XML snippet purely for understanding policy**, not a real usable repository; `repo.example.org` is an illustrative address that must be replaced with an organization-supplied repository in real projects.

If the repository manager published a new SNAPSHOT, `-U` asks Maven to re-check. Changing `updatePolicy` to `always` across every project **is not a recommended default**: it can raise network traffic, slow builds, and still cannot fix nonexistent artifacts.

**Maven metadata** (such as `maven-metadata.xml`) helps determine versions and SNAPSHOT builds. In metadata corruption cases, inspect actual error logs, check remote policies, and purge narrowly only when truly needed.

## 7. Primary tool: `dependency:purge-local-repository`

Apache Maven Dependency Plugin provides the **`dependency:purge-local-repository`** goal, allowing deletion of **dependency artifacts in the local repository** within a chosen scope and optionally re-downloading/re-resolving them.

Instead of deleting all of `~/.m2/repository`, use the **Maven-documented plugin goal**. Examples below pin Maven Dependency Plugin `3.11.0` to keep parameter syntax consistent:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:purge-local-repository
```

**Warning:** without filters, the goal above can **purge the current project's entire dependency tree**, including transitive dependencies, and re-download them. It is *not* a "delete just one broken file" command. Never run unfiltered when your goal is refreshing a single artifact.

Key parameters for this goal:

| Parameter | Default / purpose | Impact to watch |
| --- | --- | --- |
| `-Dinclude=groupId:artifactId` | Targets only matching artifacts in the project dependency tree | Focuses purge on one GA |
| `-Dexclude=groupId:artifactId` | Excludes one or more GAs from purge scope | Useful when preserving a dependency |
| `-DactTransitively=true/false` | Default `true` | `false` restricts to direct dependencies rather than the whole transitive tree |
| `-DreResolve=true/false` | Default `true` | `true` attempts to re-download/re-resolve after deleting |
| `-DresolutionFuzziness=...` | Default `version` in plugin 3.11.0 | Controls deletion breadth across file/version/artifactId/groupId |
| `-DmanualInclude=groupId:artifactId` | Manually picks GAs not necessarily in the tree | Purges only manual items; skips normal tree purge |
| `-DsnapshotsOnly=true` | Default `false` | Restricts to snapshot artifacts |
| `-Dverbose=true` | Prints extra details | Aids observing the operation |

**Do not combine `include` and `manualInclude` as additive filters in the same command.** Per plugin documentation, enabling `manualInclude` switches to manual purge mode and should not be combined with `include`/`exclude`.

**Before purging:** verify full dependency coordinates, confirm whether locally installed copies can be restored from remote/source, and ensure no other Maven process relies on those artifacts mid-operation.

## 8. Refreshing exactly one dependency in a project

Suppose a project depends on `org.apache.commons:commons-lang3`. First, confirm which version it currently resolves to:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -Dincludes=org.apache.commons:commons-lang3
```

Once confirmed in the tree and needing a refresh, run:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:purge-local-repository -Dinclude=org.apache.commons:commons-lang3 -DactTransitively=false -DresolutionFuzziness=version -DreResolve=true
```

Explanation:
- `include` restricts to GA `org.apache.commons:commons-lang3` in the project's dependency tree;
- `actTransitively=false` avoids sweeping the entire transitive tree for an action targeting a direct dependency;
- `resolutionFuzziness=version` scopes deletion to the artifact's version rather than wiping all versions under the `artifactId`;
- `reResolve=true` instructs the plugin to re-resolve the artifact after purging.

**Condition:** the example command assumes `commons-lang3` is a **directly declared** dependency of the project. If it appears only transitively, `actTransitively=false` may exclude it from consideration. In that case, inspect the dependency tree and choose accordingly: drop `actTransitively=false` within a controlled scope, or use manual purge in section 9.

After the goal succeeds, verify again:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -Dincludes=org.apache.commons:commons-lang3
mvn -B -ntp verify
```

**Do not assume all versions of `commons-lang3` were deleted.** With `resolutionFuzziness=version`, the target is matching version(s) in the selected artifact set; plugin logs and cache metadata determine exact details per plugin resolution behavior.

### 8.1. Why use full goal coordinates?

`mvn dependency:purge-local-repository` works when Maven resolves the `dependency` plugin prefix. However, when diagnosing plugin/cache errors, using full coordinates with a pinned version:
- pins the exact plugin version and goal name;
- matches parameter documentation to the exact version;
- reduces ambiguity when repositories manage plugins differently.

**However**, if the pinned plugin version is not yet cached and the network is down, Maven still needs to download the plugin before purging. Fix connectivity/repositories or use an already-cached plugin; you cannot run purge when the plugin itself cannot resolve.

## 9. Refreshing a parent POM, BOM, or plugin with `manualInclude`

Some failing artifacts **do not sit in the project's regular dependency tree**:
- parent POM;
- BOM `<type>pom</type>` with `scope=import`;
- Maven plugin;
- artifacts on a plugin classpath separate from source code dependencies.

Maven Dependency Plugin supports **manual purge**:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:purge-local-repository -DmanualInclude=com.example:company-parent -DreResolve=false
```

This is an **illustrative command**—use only when you know the exact GA `com.example:company-parent` exists in the local repo and truly needs purging. It does not force immediate re-download because `reResolve=false`.

Maven documentation explains that `manualInclude`:
1. switches to **purging only manually specified artifacts**;
2. **does not purge the project's regular dependency tree**;
3. should not be combined with `include`/`exclude`;
4. manually purged artifacts **typically are not re-resolved until actually needed in a subsequent build**.

**Caution:** `manualInclude` accepts `groupId:artifactId`, not a `groupId:artifactId:version` triplet pinning a single release file. If the local repo holds multiple versions of that GA or internal artifacts, check actual scope and consider backup/recovery options before purging.

For lower impact, learners should start with `-U` and verify the repository; use manual purge only with evidence that a specific cached POM/plugin file has issues.

### Why is `reResolve=false` usually sensible with manual purge?

For a parent POM or plugin, purging directly can remove files needed by **the current build process itself**; immediate re-resolution does not always align with real needs. Safe steps:
1. confirm the artifact can be fetched again from remote or rebuilt from source;
2. purge the chosen artifact and **stop after the purge goal**;
3. re-run the Maven command requiring that parent/BOM/plugin with valid network and config;
4. inspect resolution logs and verify the resulting build.

Never bind the purge goal indiscriminately to lifecycle phases: deleting dependencies mid-build can affect subsequent steps. Maven docs warn that doing so in normal builds requires caution.

## 10. Deletion breadth: `resolutionFuzziness`

The `resolutionFuzziness` parameter controls how broadly Maven Dependency Plugin expands deletion once an artifact is selected:

| Value | General meaning | Risk level |
| --- | --- | --- |
| `file` | Deletes only the exact selected artifact file | Narrowest among the options |
| `version` | Deletes files associated with the selected artifact's **version** | Default in plugin 3.11.0 |
| `artifactId` | Expands across versions sharing the same `artifactId` | Can affect multiple versions |
| `groupId` | Expands across the entire `groupId` | Broadest; can affect many unrelated artifacts |

For a specific broken JAR/POM, **`version`** is an intuitive starting point since it also refreshes metadata tied to that version. Actual deletion breadth still depends on plugin and repository manager behavior; do not write scripts targeting guessed folders to replace the plugin.

**Never pick `-DresolutionFuzziness=groupId` as a default fix.** If `groupId` is `org.apache.commons`, the scope could sweep many libraries unrelated to the failure you are diagnosing.

Similarly, `artifactId` can wipe release and snapshot versions needed by other projects. Choose broader levels only after confirming the root cause lies at that metadata tier and having a recovery plan.

## 11. Hands-on Java 17 example: comparing `-U` and selective purge

Create a small project:

```text
maven-cache-refresh-demo/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── com/example/cache/App.java
```

### 11.1. Complete `pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>maven-cache-refresh-demo</artifactId>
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
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Maven reads the POM to resolve `commons-lang3:3.14.0`, and Compiler Plugin compiles Java 17 code. The POM pins a specific artifact so **there is no version upgrade** in this exercise: we verify re-downloading **the exact same artifact coordinates**.

### 11.2. `src/main/java/com/example/cache/App.java`

```java
package com.example.cache;

import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        String input = "Maven";
        System.out.println("Reverse: " + StringUtils.reverse(input));
        System.out.println("Upper: " + StringUtils.upperCase(input));
    }
}
```

This is a valid Java 17 class genuinely using `commons-lang3`. With the right dependency on the classpath, stdout is:

```text
Reverse: nevaM
Upper: MAVEN
```

If you run only `java -cp target/classes com.example.cache.App` **without** adding Commons Lang to the classpath, the app may fail with `NoClassDefFoundError`. The example below uses Maven Exec Plugin to construct the classpath from resolved dependencies.

### 11.3. Step A — normal build and inspecting the dependency tree

In the project directory:

```bash
mvn -version
mvn -B -ntp clean package
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -Dincludes=org.apache.commons:commons-lang3
```

The selected version should be `org.apache.commons:commons-lang3:jar:3.14.0:compile`. This is the **expected dependency coordinate** in the tree, not the full log or a claim about download timing.

Run the program:

```bash
mvn -q org.codehaus.mojo:exec-maven-plugin:3.5.1:java -Dexec.mainClass=com.example.cache.App
```

Output printed by the program on stdout:

```text
Reverse: nevaM
Upper: MAVEN
```

If plugins/remote repositories fail, fix resolution errors first. Never purge a healthy cache just to "be extra clean".

### 11.4. Step B — try `-U`, without deleting cache

```bash
mvn -U -B -ntp verify
```

Because `commons-lang3:3.14.0` is an **already-present release**, `-U` **does not mean the Java archive is re-downloaded from scratch**. This pass checks for updated SNAPSHOTs and missing releases if any. If a release JAR is truly corrupted, move to Step C.

### 11.5. Step C — purge only `commons-lang3` by version

```bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:purge-local-repository -Dinclude=org.apache.commons:commons-lang3 -DactTransitively=false -DresolutionFuzziness=version -DreResolve=true
```

This exercise intentionally targets a **direct** dependency and an exact `groupId:artifactId`, making the scope vastly smaller than deleting all of `repository/`. The plugin may log removing and re-downloading the artifact. Once the remote is healthy and the artifact exists, perform final checks:

```bash
mvn -B -ntp clean verify
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -Dincludes=org.apache.commons:commons-lang3
mvn -q org.codehaus.mojo:exec-maven-plugin:3.5.1:java -Dexec.mainClass=com.example.cache.App
```

Goal after purge: the graph still resolves `3.14.0`, the build succeeds, and Java prints the same two `Reverse`/`Upper` lines. Purging refreshes the cached copy of an artifact; **it does not upgrade versions or alter application logic**.

**Note on running commands:** these are **separate Maven invocations**. Step C actually deletes cached data for the chosen artifact; run it only when observing or fixing a real problem. Never run Step C on every routine build.

## 12. Isolated test repository: comparing without harming the shared cache

If you suspect the current local repository is corrupted yet are unsure which artifact causes the error, a strong and generally safer diagnostic method is using a **fresh local repository for a single build**.

Linux/macOS, from the project directory:

```bash
mkdir -p "$HOME/maven-cache-diagnostic"
mvn -B -ntp "-Dmaven.repo.local=$HOME/maven-cache-diagnostic" clean verify
```

Windows PowerShell:

```powershell
$cache = Join-Path $HOME 'maven-cache-diagnostic'
New-Item -ItemType Directory -Force -Path $cache | Out-Null
mvn "-Dmaven.repo.local=$cache" -B -ntp clean verify
$code = $LASTEXITCODE
Write-Host "Maven exit code: $code"
```

The new path holds a **separate** cache; these commands neither change `settings.xml` nor delete the old cache. Because plugins/dependencies are absent, the first run may download substantial data and requires network access. Account for disk space and environment mirrors/proxies.

Interpretation:

| Outcome using isolated test repo | Appropriate conclusion |
| --- | --- |
| Old cache fails, fresh repo succeeds | Suggests the issue lies in local repo cache/metadata or artifacts present only in the old repo; investigate the specific artifact |
| Both fail identically | Likely POM/version/repository/server/JDK or source issue; stop deleting caches |
| Fresh repo fails offline due to missing artifacts | Normal when the cache has not been populated yet; does not prove the fresh repo is broken |
| Fresh repo downloads artifacts from a different mirror | Re-check settings/environment; the test is no longer isolated solely by cache |

**Never automatically delete a diagnostic directory with a blind destructive command** without confirming it is indeed your test repo and holds no valuable artifacts. In CI, use job-specific directories and the runner's safe cleanup lifecycle.

## 13. Handling SNAPSHOTs and locally installed artifacts

### 13.1. SNAPSHOT already deployed to a remote

For `com.example:shared-core:1.0-SNAPSHOT` on a server, a subsequent build may need to check metadata to pick up the new build. Try:

```bash
mvn -U -B -ntp verify
```

If the server denies access or no SNAPSHOT was actually deployed, `-U` still will not make the artifact appear. Check the Maven repository manager, snapshot policies, exact version, and credentials before purging.

### 13.2. SNAPSHOT installed only via `mvn install` on this machine

An internal library may be built from source and installed locally:

```bash
mvn -B -ntp install
```

In that case, the locally installed copy is a **build output from source** and does not necessarily exist on any remote. If a purge or local repo switch removes that artifact, recover by **rebuilding and reinstalling the exact project/version**, not by trying to make Maven download it from Central.

### 13.3. Do not treat snapshots like immutable releases

Remote-published SNAPSHOT metadata and timestamped files can differ from how the local repository records freshly installed snapshot artifacts. Do not hand-edit filenames, timestamps, or metadata to "make Maven pick the new build"; use standard build/deploy lifecycle commands and dependency resolution.

## 14. Plugins, parents, and BOMs: which errors does project purge miss?

Java code dependencies and Maven plugin dependencies **do not necessarily share the same graph**. Likewise, a parent POM or imported BOM is used while assembling the Maven model, before Maven can resolve all project dependencies.

When encountering:

```text
Non-resolvable parent POM
Non-resolvable import POM
Plugin ... or one of its dependencies could not be resolved
```

do the following:
1. Check the **coordinates and remote repositories** Maven is using;
2. Verify the parent/BOM/plugin actually exists in that source;
3. Try `-U` if cached missing release or update intervals are involved;
4. Only when evidence confirms a specific cached artifact is faulty, consider `manualInclude` for that GA with `-DreResolve=false` followed by a fresh resolve/build.

**Do not mistake `dependency:purge-local-repository -Dinclude=...` for a tool guaranteed to purge all plugins, parents, or BOMs.** `include` mode operates on the project's dependency tree; manual purge targets artifacts outside the scanned tree.

## 15. Remote repositories, mirrors, and metadata: when purging is not the answer

Maven queries remote repositories according to POM, parent, profiles/settings, and applies mirrors before downloading. If configuration is wrong, deleting the local cache can **make things worse** because Maven loses the old artifact copy while still failing to re-download.

Quick checks:
- Does `settings.xml` have the right mirror URL?
- Do repository ID, URL, and credentials match?
- Is the profile containing that repository active?
- Does the repository enable `releases` or `snapshots` as needed?
- Are network, proxy, TLS, and certificates valid?
- Does the user have permission to download the artifact?
- Has the artifact with exact `groupId:artifactId:version:type:classifier` actually been published?

Example settings profile for a repository is an **illustrative configuration**, not a file to copy verbatim:

```xml
<profiles>
    <profile>
        <id>company-repos</id>
        <repositories>
            <repository>
                <id>company-releases</id>
                <url>https://repo.example.org/maven-releases</url>
            </repository>
        </repositories>
    </profile>
</profiles>
<activeProfiles>
    <activeProfile>company-repos</activeProfile>
</activeProfiles>
```

These tags belong in **`settings.xml`**, not a POM, inside the root `<settings>` element. The URL is illustrative, not a repository serving this exercise.

Diagnose configuration via:

```bash
mvn help:effective-settings -Doutput=effective-settings.xml
mvn help:effective-pom -Doutput=effective-pom.xml
```

Verify the right repository is configured and the profile is active. Fix missing permissions/mirrors/snapshot policies at the source; **never wipe the entire local repository in place of fixing remote configuration**.

## 16. Warnings for CI, parallel builds, and shared caches

A local repository may be shared by multiple projects, IDEs, Maven processes, or CI jobs. Purging while another build resolves dependencies can produce unpredictable results.

Principles:
- Never run bulk purges on a shared cache directory while multiple jobs are using it.
- In CI, prefer isolated caches per workspace/job or cache/concurrency management supported by the runner.
- Purge only the exact artifact when no other process needs to read/write that artifact set.
- Never attach the purge goal automatically to every build unless justified and its risks are understood.
- Never run as root/admin to "bypass permission errors" without identifying the root cause.
- Save logs of purge commands during investigations: which artifacts were purged, whether re-resolution succeeded, and exit codes.
- Never share unreviewed debug logs or internal effective settings, as they may expose server URLs, configurations, and sensitive details.

Inside containers, home may be `/root` or another user; mounted caches may differ from host paths. With `-Dmaven.repo.local`, always verify the path seen by processes **inside the container**, rather than assuming from a host file manager.

## 17. Common errors and how to handle them

| Symptom | Common cause | Lower-impact fix than wiping all of `.m2` |
| --- | --- | --- |
| `was cached in the local repository` | Failed resolution was cached until update interval | Try `mvn -U`; verify the remote actually has the artifact |
| SNAPSHOT stays stale | Update interval not elapsed, new snapshot not deployed, or wrong mirror | Try `-U`; check metadata/remote policy |
| One specific dependency is corrupted | Cached artifact/POM is broken or inconsistent | `purge-local-repository` with exact `include`, then re-resolve |
| Purge runs yet misses the faulty dependency | Artifact is transitive or outside the project tree | Check `dependency:tree` and `actTransitively`; consider manual mode |
| `manualInclude` deletes it yet next build still fails | Artifact missing on remote or network/auth error persists | Fix repository/credentials or reinstall local-only source |
| Deleted more versions than expected | Fuzziness too broad or broad manual GA | Specify narrower scope; inspect logs before touching shared caches |
| `mvn clean` does not fix dependency error | `clean` deletes only build outputs, not local repo | Use `-U` or purge the exact artifact |
| `-U` still uses old release JAR | Cached release is valid; `-U` does not force re-downloading all releases | If file is truly corrupted, targeted purge; if newer version needed, update POM |
| Deleting `~/.m2` lost mirrors/server settings | Wiped user configuration along with cache | Restore settings safely; never delete root folder |
| Maven in IDE uses different cache | IDE configured different user settings/local repo | Check Maven runtime and `-Dmaven.repo.local` in IDE |
| Fresh test repo fails offline | Missing plugins/dependencies to download from remote | Allow network, use right mirror, or warm cache |
| `401 Unauthorized`/`403 Forbidden` | Missing credentials or server access permissions | Fix settings/server/account; purging does not fix auth |
| `PKIX path building failed` | Truststore/certificate/TLS proxy issue | Fix CA/truststore/proxy; do not wipe cache blindly |
| `mvn dependency:purge-local-repository` cannot download plugin | Dependency Plugin itself is uncached and network fails | Fix network/repository first; cannot purge when goal cannot run |
| Local-only `SNAPSHOT` vanished | Artifact existed only from local `mvn install` | Rebuild and reinstall exact project/source |
| Artifact exists yet Maven refuses to use it | Differing repository provenance, version, type/classifier, or metadata | Inspect coordinates and repository/Resolver config; never hand-edit metadata |

## 18. Standard workflow to adopt in projects

A "targeted refresh" procedure suitable for code reviews or operational runbooks:

**Step 1 — Collect evidence.** Record the first Maven error, artifact coordinates, failing phase/goal, Maven/JDK versions, and exact project/module. Inspect `dependency:tree` if Maven can construct the dependency graph.

**Step 2 — Classify the error.** Is it a cached missing-artifact/SNAPSHOT update issue, corrupted binary JAR, POM/BOM/plugin issue, or network/permissions issue?

**Step 3 — Choose the smallest intervention.** For SNAPSHOTs/missing releases, try `-U`. For one corrupted direct dependency, use `purge-local-repository` + `include`. For out-of-tree parents/plugins, consider `manualInclude` after ensuring they can re-resolve.

**Step 4 — Bound the blast radius.** Check `actTransitively`, `resolutionFuzziness`, `reResolve`, and whether the cache is shared with other projects/CI jobs. Never default to purging `groupId`.

**Step 5 — Verify after the change.** Re-run `dependency:tree`, `mvn verify`/appropriate tests, and check exit codes. Verify the resolved artifact/version, not merely that Maven printed "Downloaded".

**Step 6 — Fix the root cause.** If a remote repository is misconfigured, fix settings/POM/repository manager. If a release's bytes were mutated, fix immutable publishing policies. If a continuously changing SNAPSHOT destabilizes builds, consider pinning explicit releases/versions.

**Step 7 — Controlled cleanup.** Remove diagnostic/old caches only after confirming it is the exact intended folder, contains no local-only artifacts, and is unused by other processes. In CI, let runners enforce retention policies; on developer machines, consider backups first.

## 19. Self-check exercises

1. Why are `~/.m2` and `~/.m2/repository` not the same concept?
2. Why does `mvn clean` not fix a cached artifact error in the local repository?
3. Does `-U` force re-downloading every existing release JAR? Which update types does it actually affect?
4. When only one artifact `org.apache.commons:commons-lang3` is corrupted, should you purge the entire dependency tree?
5. How does `-Dinclude` differ from `-DmanualInclude`?
6. What happens with `-DactTransitively=false` if the artifact you want to refresh is only a transitive dependency?
7. How do `-DreResolve=false` and `-DreResolve=true` differ during a purge?
8. Why is `-DresolutionFuzziness=groupId` riskier than `version`?
9. Why does purging a parent POM/BOM/plugin require ensuring that artifact can be re-downloaded or reinstalled?
10. When a build with a fresh cache via `-Dmaven.repo.local` succeeds, what should you conclude and check next?
11. Why does deleting the cache not fix TLS, DNS, mirror, or HTTP 401/403 errors?
12. If an artifact was only ever `mvn install`ed locally without being published remotely, what is the right way to restore it?

**Summary:** In Apache Maven, the local repository is both a **download cache** and a **store for locally installed artifacts**. Deleting all of `.m2` has too wide a blast radius and can destroy settings/credentials. Start with **`-U`** for SNAPSHOT/cached-miss issues, use **`dependency:purge-local-repository` with `include` and tight breadth** when refreshing an artifact is truly needed, use **`manualInclude`** for out-of-tree POMs/plugins, and **`-Dmaven.repo.local`** to test a fresh cache without breaking your working repository. Always verify versions/tree, build, and remote permissions after each change.

## Official Apache Maven documentation

- [Apache Maven — Maven Local Repositories (dual cache/install roles, warning on direct manipulation)](https://maven.apache.org/repositories/local.html)
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories)
- [Apache Maven Dependency Plugin — dependency:purge-local-repository parameters (3.11.0)](https://maven.apache.org/plugins/maven-dependency-plugin/purge-local-repository-mojo.html)
- [Apache Maven Dependency Plugin — Purging Project Dependencies](https://maven.apache.org/plugins/maven-dependency-plugin/examples/purging-local-repository.html)
- [Apache Maven — Maven CLI Options Reference (3.9.x)](https://maven.apache.org/ref/3.9.16/maven-embedder/cli.html)
- [Apache Maven — Settings Reference (`updatePolicy`, mirrors, profiles)](https://maven.apache.org/settings.html)
- [Apache Maven — Setting up Multiple Repositories](https://maven.apache.org/guides/mini/guide-multiple-repositories.html)
