# Artifacts Recorded as Not Found and Inspecting `.lastUpdated` in Maven

## 1. Common Scenario

A Maven project has a valid dependency, yet the current build reports:

~~~text
Could not find artifact org.example:sample-lib:jar:1.0.0 in central
~~~

Or:

~~~text
Failure to find ... was cached in the local repository.
Resolution will not be reattempted until the update interval
of the repository has elapsed or updates are forced.
~~~

These lines are **abbreviated message templates**, not an executed build from this guide. When Maven attempts to download an artifact and the remote returns **not found**, Maven can record the negative result in the **local repository**. Next time, to save network requests, the Resolver can reuse that status until the update interval expires or updates are forced.

Thus, a timeline can happen: at 09:00 Maven queries an unpublished version and gets 404; at 09:05 another team publishes that version; at 09:06 Maven on the old machine still says “cached not found”. However, **never assume every not-found error is caused by cache**. Wrong GAV, repository missing the file, missing parent POM, snapshots disabled, wrong mirror, denied auth, and network errors all require separate diagnosis.

This guide focuses on Maven **3.9.x / JDK 17+**: how **negative resolution caching** works, where to find `.lastUpdated` files, safely reading them, `-U`, `-o`, verifying repositories, and when targeted cache cleanup is actually needed. It includes a Java 17 Maven demo with a profile that intentionally adds a synthetic dependency to observe the failure.

## 2. Artifact Coordinates and Repository Paths

Maven identifies a dependency by fields such as `groupId`, `artifactId`, `version`, `type/extension`, and `classifier` when present.

Example of a real dependency:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
</dependency>
~~~

In the standard Maven layout, the primary files normally sit under:

~~~text
org/apache/commons/commons-lang3/3.14.0/
    commons-lang3-3.14.0.pom
    commons-lang3-3.14.0.jar
~~~

**The POM is the artifact descriptor**, and the JAR is the compiled binary. A POM may fail to download even if the JAR is already in the local repo; that error typically appears as `Failed to read artifact descriptor`. Parent POMs and BOMs use `packaging=pom` and do not need a main JAR; do not report a missing JAR when the actual artifact is `pom`.

Classifiers change filenames: `sources` maps to `-sources.jar`, `javadoc` maps to `-javadoc.jar`. Therefore, before acting, copy the **entire coordinates and extension/classifier** from the error; do not just glance at `artifactId` and delete similarly named folders.

## 3. Local Repository and Remote Repository

Per Apache Maven:

- **Local repository:** Maven's cache on the build machine, typically `~/.m2/repository`, though it can be overridden via `settings.xml` or `-Dmaven.repo.local=...`.
- **Remote repository:** a repository accessed via `https://` or `file://` following the Maven layout. Maven Central, private Nexus/Artifactory, and corporate proxies are examples.
- **Mirror:** configuration in settings can route requests to a repository manager different from the URL the POM author expected.
- **CI cache:** a CI service can save/restore the entire local repository directory across jobs. This is a cache layer **distinct** from what Maven Resolver writes.
- **Repository manager negative cache:** a proxy server can cache 404s itself; this is yet another layer.

A GAV may exist on Maven Central, yet corporate Maven builds only go through a proxy mirror that either lacks or is unauthorized to serve that artifact. In that case, `-U` forces the Maven client to retry, **but will not make the proxy magically obtain the artifact**.

First determine which local repo the build is using. In CI, the local repository does not necessarily live under the default home directory; use the exact `-Dmaven.repo.local` and actual settings of the invocation.

## 4. How Does Maven Resolver Create `.lastUpdated`?

Basic flow:

~~~text
Project POM + settings + active profiles
            |
            v
Compute effective coordinates and repositories
            |
            v
Check local repository and update policy
            |
      +-----+------+
      |            |
  Available      Need remote request
      |            |
      v            v
  Use file    Remote repository
                   |
             +-----+-----+
             |           |
         Download OK   Not found
             |           |
             v           v
         Save POM/JAR  Record miss as applicable
                         in *.lastUpdated
~~~

`.lastUpdated` is a **local marker file**, not a dependency and not something a publisher uploads. Maven Resolver uses it to remember check/failure states corresponding to an artifact and remote repository.

Example in local cache:

~~~text
org/example/training/missing-demo-lib/999.0.0/
    missing-demo-lib-999.0.0.pom.lastUpdated
    missing-demo-lib-999.0.0.jar.lastUpdated
~~~

Both names are **files that may appear**, not a guarantee Maven always writes both. An invocation may stop at the POM, at the JAR, or even before contacting remote. **Absence of a marker does not prove no error ever occurred**: you may be inspecting the wrong local repo, the file was cleaned up, offline mode skipped querying remote, or the Resolver/version behaved differently.

## 5. What Does `.lastUpdated` Contain?

Apache Maven Artifact Resolver documentation describes the marker as a **Java Properties file**. Contents can associate a canonical remote URL, check timestamp, and error information. A key like `<remote-url>.error` distinguishes statuses under Resolver policy:

- An **empty** error value can represent a **not found** error type.
- A **non-empty** error value represents other transfer errors if Resolver policy caches that error type.
- Keys/timestamps may be escaped in Java Properties format, such as `:` in URLs.

**Default Maven 3 policy:** per Resolver documentation, **not-found errors (type 1) are always cached**, whereas other errors like authentication/timeouts (type 2) are **not cached** by Maven 3 under default policy. Thus, you cannot conclude “HTTP 401 is being cached” merely because you see a `.lastUpdated` file.

Do not rely on the **exact format of properties keys** to write a production parser, as this is internal Resolver state. You can use the file as supporting evidence, while **Maven logs + coordinates + remote URL** remain the primary diagnostic basis.

**Security:** markers/logs can expose private repo URLs or sensitive details if URLs were misconfigured. Never post raw files to public issues without redacting.

## 6. Cached Miss vs. Current Remote 404

When an artifact is absent on remote, Maven may receive a 404 from a real request. Subsequently, another run within the update interval can be blocked by the local cache:

~~~text
Failure to find ... was cached in the local repository.
Resolution is not reattempted until the update interval ...
~~~

The “was cached” message states that **this time Maven may not have sent a fresh request to remote**. It does not prove the artifact is still missing on the server right now.

Conversely, a 404 after running `-U` could mean the remote genuinely still lacks the artifact, or a proxy/permission policy still returns 404. If the repository never published it, deleting markers will not help; if it was newly published yet Maven points to the wrong mirror, deleting markers will not help either.

When seeing `Failed to read artifact descriptor`, locate the **associated POM/parent/BOM**, not just the JAR. When seeing `PluginResolutionException`, check `pluginRepositories` and the repositories Maven uses for plugins.

## 7. `updatePolicy` Controls the Recheck Cadence

Maven supports `updatePolicy` for `releases` and `snapshots` in repository configuration:

| Value | Common meaning |
| --- | --- |
| `always` | Check on demand whenever policy requests an update. |
| `daily` | Check on a daily cadence; common default. |
| `interval:30` | Check every 30 minutes (example value). |
| `never` | Do not proactively check frequently for files already handled per policy. |

Illustrative POM snippet:

~~~xml
<repositories>
    <repository>
        <id>corp-snapshot</id>
        <url>https://repo.example.invalid/maven/snapshots/</url>
        <releases><enabled>false</enabled></releases>
        <snapshots>
            <enabled>true</enabled>
            <updatePolicy>daily</updatePolicy>
        </snapshots>
    </repository>
</repositories>
~~~

`example.invalid` is a dummy domain, not a usable Maven repository. If repository policy is waiting for the next check interval, an older miss may be reused. **Do not switch all repos to `always`** just to fix one artifact: it increases network traffic and will not cure wrong GAVs/permissions.

## 8. `-U`: Force Recheck, Not a Universal Fix-All

Apache Maven 3.x Compatibility Notes describe using `-U` to invalidate cached resolution errors and force an update check after a remote repository has been fixed.

~~~bash
mvn -B -ntp -U clean verify
~~~

Use when:

1. You have confirmed the version/GAV is right.
2. The artifact was just published or the repository manager just changed proxy sources.
3. The log states the miss was cached, or there is reason to suspect local negative caching.
4. Maven has the permissions/connectivity to download the artifact from the right remote.

**Do not expect `-U` to:** publish missing files itself, fix wrong coordinates, bypass 401/403 permissions, disable TLS, clear server-side proxy negative caches, or force re-downloading every valid existing release JAR.

If `-U` still reports not found, pivot to checking **actual remote repository contents, repo ID, mirror, visibility, credentials, and SNAPSHOT policies**. Do not retry continuously and pollute logs/quotas.

## 9. `-o`: Offline Mode Does Not Download New Artifacts

Command:

~~~bash
mvn -B -ntp -o verify
~~~

uses only the local repository. If only `.lastUpdated` markers exist without the corresponding POM/JAR, an offline build still lacks the required bytes.

Do not assume `-o -U` means “both offline and download fresh versions”: those goals conflict. `-U` can only recheck remote when Maven is allowed to connect.

If an offline build fails at Maven Compiler Plugin, the **plugin** may be uncached rather than a project dependency. Inspect the very first artifact reported missing.

## 10. Releases, SNAPSHOTs, and `maven-metadata.xml`

Release GAV `org.example:lib:1.0.0` has filenames like:

~~~text
org/example/lib/1.0.0/lib-1.0.0.pom
org/example/lib/1.0.0/lib-1.0.0.jar
~~~

Well-behaved release repositories should be immutable; bytes under an already published release version should not change.

SNAPSHOT `1.0.1-SNAPSHOT` can be resolved using version-level metadata:

~~~text
org/example/lib/1.0.1-SNAPSHOT/
    maven-metadata.xml
    lib-1.0.1-20261110.101112-1.pom
    lib-1.0.1-20261110.101112-1.jar
~~~

The timestamp above is **illustrative only**, not a downloaded result. Local repos may store metadata under `maven-metadata-<repo-id>.xml`. **`maven-metadata.xml` and `.lastUpdated` are not the same**: metadata serves version discovery/snapshot timestamps, whereas markers record update checks/failure states.

When a SNAPSHOT is missing, verify the `snapshotRepository` actually deployed to, `snapshots.enabled` in the consumer repository, metadata, and timestamped files. `-U` can force a metadata update, but cannot fix a publish that omitted the POM/JAR.

## 11. Java 17 Demo: A Normal Project and a Profile That Creates a Miss

Layout:

~~~text
maven-miss-demo/
├── pom.xml
└── src/main/java/org/example/diagnostics/Main.java
~~~

By default, the project uses only JDK 17. Profile `simulate-missing` adds synthetic coordinates so this guide can observe negative caching **inside an isolated local repository** without touching production projects.

**Requirements:** JDK 17+, Maven 3.9.x, connectivity to an approved Maven plugin repository. If the plugin repository is blocked, Maven may fail before even attempting the synthetic dependency; fix plugin repos first.

## 12. Complete `pom.xml`

Create `maven-miss-demo/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.diagnostics</groupId>
    <artifactId>maven-miss-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>

    <profiles>
        <profile>
            <id>simulate-missing</id>
            <dependencies>
                <dependency>
                    <groupId>org.example.training</groupId>
                    <artifactId>missing-demo-lib</artifactId>
                    <version>999.0.0</version>
                </dependency>
            </dependencies>
        </profile>
    </profiles>
</project>
~~~

The coordinates `org.example.training:missing-demo-lib:999.0.0` are a **synthetic artifact absent from the demo repositories**. If a test environment happens to publish a matching artifact, pick another synthetic coordinate inside your **test repository** rather than a real product artifact.

The profile is inactive by default, so normal builds are not intentionally broken. Never commit a “simulate-missing” profile into a production project as operational config.

## 13. `Main.java` and a Normal Build

Create `src/main/java/org/example/diagnostics/Main.java`:

~~~java
package org.example.diagnostics;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("Maven resolver demo OK");
    }
}
~~~

Run from `maven-miss-demo`:

~~~bash
mvn -B -ntp clean package
java -cp target/classes org.example.diagnostics.Main
~~~

**Exact stdout of the Java command:**

~~~text
Maven resolver demo OK
~~~

Maven logs are not Java stdout and vary across Maven/plugin versions. If `package` fails before the profile is enabled, inspect JDK/compiler plugin/repositories; do not blame the synthetic dependency.

## 14. Create Negative Cache in a Controlled Way

From the project root, run:

~~~bash
mvn -B -ntp -Dmaven.repo.local=./resolver-demo-repo -Psimulate-missing compile
~~~

Use `-Dmaven.repo.local=./resolver-demo-repo` to select an **isolated cache**, leaving `~/.m2/repository` untouched. Maven may download plugins into the fresh cache before trying the synthetic dependency.

Because the synthetic GAV is expected to be absent from remote, `compile` should yield **`BUILD FAILURE`**. This is the **intended outcome**. A local directory may be created:

~~~text
resolver-demo-repo/
└── org/example/training/missing-demo-lib/999.0.0/
    ├── missing-demo-lib-999.0.0.pom.lastUpdated
    └── missing-demo-lib-999.0.0.jar.lastUpdated   # may appear
~~~

Both markers are not required to appear. Depending on Resolver, phase, and error, only the POM marker may be written. If plugin resolution fails completely earlier, having no synthetic dependency marker is also understandable.

Rerun the exact same command within one update interval:

~~~bash
mvn -B -ntp -Dmaven.repo.local=./resolver-demo-repo -Psimulate-missing compile
~~~

Logs may shift from “remote not found” to “cached ... until update interval”. Do not fabricate exact request counts or timestamps: actual behavior depends on settings and state.

## 15. Inspect the Marker on Linux/macOS

From the project directory:

~~~bash
find ./resolver-demo-repo/org/example/training/missing-demo-lib/999.0.0 \
  -type f -name '*.lastUpdated' -print
~~~

If the POM marker file exists, read it:

~~~bash
cat ./resolver-demo-repo/org/example/training/missing-demo-lib/999.0.0/missing-demo-lib-999.0.0.pom.lastUpdated
~~~

If `find` finds no directory, verify Maven actually used `-Dmaven.repo.local=...`, plugins did not fail early, and a remote request was attempted. Do not manually create `.lastUpdated` files to “populate cache”.

**What to observe:** filename matching artifact and extension, remote URL in properties if present, error status, file last-modified time, and the Maven log message. Never upload raw files to public issues if they contain private repo URLs.

## 16. Inspect the Marker on Windows PowerShell

Inside `maven-miss-demo`:

~~~powershell
$dir = ".\resolver-demo-repo\org\example\training\missing-demo-lib\999.0.0"
if (Test-Path -LiteralPath $dir) {
    Get-ChildItem -LiteralPath $dir -Filter "*.lastUpdated" -File |
        Select-Object Name, Length, LastWriteTime
}
~~~

Read the POM marker if it exists:

~~~powershell
$marker = Join-Path $dir "missing-demo-lib-999.0.0.pom.lastUpdated"
if (Test-Path -LiteralPath $marker) {
    Get-Content -LiteralPath $marker
}
~~~

PowerShell on Windows typically uses default local repo `$HOME\.m2\repository`, yet **the demo uses `./resolver-demo-repo`**. Your shell path must match the path Maven actually uses. If the file is missing there, do not assume no cached miss exists elsewhere.

## 17. Try `-U` on the Demo and Understand the Result

Run:

~~~bash
mvn -B -ntp -U -Dmaven.repo.local=./resolver-demo-repo -Psimulate-missing compile
~~~

The `-U` flag tells Maven to **retry/update checks** for cached statuses. Because the synthetic dependency is still unpublished, the build still fails with 404 — that is **not** a sign `-U` is useless. It simply confirms no artifact currently resolves through effective repositories.

For a library **published after an earlier miss**, `-U` can allow Maven to download it successfully. Still verify the actual POM/JAR on the repo, read permissions, and the URL Maven uses. If a server-side proxy caches 404, a local `-U` can still receive 404.

## 18. Use `dependency:get` to Test a Known-Available Artifact

You can use Maven Dependency Plugin `3.8.1`, goal `get`, to test a specific public GAV in isolation:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:get \
  -Dartifact=org.apache.commons:commons-lang3:3.14.0 \
  -Dtransitive=false
~~~

This is an **already released** version, not necessarily the latest. The goal may hit Maven Central via Super POM/mirror config and still must download the Dependency Plugin itself before downloading the artifact.

The `-Dartifact` syntax in plugin `3.8.1` is:

~~~text
groupId:artifactId:version[:packaging[:classifier]]
~~~

To specify JAR type explicitly:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:get \
  -Dartifact=org.apache.commons:commons-lang3:3.14.0:jar \
  -Dtransitive=false
~~~

**Do not swap version and packaging**. If a known-good public artifact resolves while an internal artifact fails, inspect the internal repo profile/mirror/auth. If both fail, the problem likely lies in network, corporate proxy, `pluginRepositories`, or TLS.

Note `-Dtransitive=false` trims the dependency graph fetched by the goal; it does **not** mean Maven plugin resolution needs zero dependencies.

## 19. Inspect Effective Repositories and Credentials

Checklist for `pom.xml` and `settings.xml`:

- `<repositories>` for project dependencies; `<pluginRepositories>` for Maven build plugins.
- Do active settings profiles and `activeProfiles` actually enable the needed private repo?
- Does `<mirrors>` `mirrorOf` redirect requests to another server? What is the repository ID after mirroring?
- Does `<servers><server><id>...` match the actual selected repository or mirror ID?
- Does the token have **read** permission for the artifact? Some private repos return 404 to avoid disclosing packages when unauthorized.
- Does the repo have `<releases><enabled>...` and `<snapshots><enabled>...` matching the version?
- Do proxy/TLS/corporate CA/firewall/DNS allow connections?
- Has the artifact truly been **published**, or is it still staging/installed only locally on the publisher's machine?

Illustrative mirror snippet:

~~~xml
<mirrors>
    <mirror>
        <id>corp-mirror</id>
        <mirrorOf>external:*</mirrorOf>
        <url>https://repo.example.invalid/maven/proxy/</url>
    </mirror>
</mirrors>
~~~

`example.invalid` is only an example and must never be used as a production URL. A server entry for `corp-mirror` must match the mirror ID, not necessarily the original `central` ID.

**Do not print** settings passwords/API keys/tokens into logs. `401` usually indicates missing or wrong auth; `403` may indicate insufficient permissions or policy. Never fix by disabling TLS verification or handing out admin tokens recklessly.

## 20. Help Plugin Inspects Config, with Limitations

Maven Help Plugin goals:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.1:effective-settings
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.1:effective-pom
~~~

They help reveal settings and effective POM after merging. However, if a **parent POM is missing**, `effective-pom` can also fail before printing output. If the Help Plugin has not been downloaded and plugin repos fail, the diagnostic tool itself fails.

Never enable options that print passwords in logs. Even when hiding passwords, effective settings still contain private repo URLs and proxy metadata; store/share only redacted copies.

When multiple profiles/BOMs manage versions, trace the exact **resolved** GAV/version, not just the version line on a direct dependency.

## 21. Cleaning `.lastUpdated`: Do Not Wipe All of `~/.m2`

Recommended order of actions:

1. Verify **GAV/version/type/classifier** and confirm the artifact truly exists on remote.
2. Verify mirror/credentials/snapshot enablement and local repository path.
3. Run **one `-U` pass** once you know the request needs retrying.
4. Only when evidence shows local cache/miss state still blocks resolution, consider **removing only that artifact/version's markers** or using an isolated local repo.
5. Verify Maven downloads the POM/JAR and the project build passes.

**Do not run commands deleting all** of `~/.m2/repository` or wildcard-deleting all `*.lastUpdated` system-wide. That destroys thousands of cached artifacts, slows CI, risks deleting local-only undeployed artifacts, and may not fix the root cause.

Deleting marker files will not magically make an artifact exist on remote. Do not hand-edit Java Properties contents/timestamps as a supported API to trick Resolver.

## 22. Dependency Plugin: Bounded Purge

The `purge-local-repository` goal can delete cached project dependencies and optionally re-resolve them. **If run unfiltered, its blast radius can be very wide**. In Plugin `3.8.1`, `manualInclude` is available:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:purge-local-repository \
  -DmanualInclude=org.example.training:missing-demo-lib \
  -DreResolve=false
~~~

This is a **destructive command** inside the local repository; do not run it on machines/runners sharing caches without review. `manualInclude` targets `groupId:artifactId`; `resolutionFuzziness` controls granularity of removed files/versions. `-DreResolve=false` prevents immediate re-download.

Because this is a diagnostic exercise, **you do not need purge to inspect markers**. Try `-U` first; when isolating, pointing `-Dmaven.repo.local=...` to a separate repo is safer than mutating the default cache.

Never pass an overly broad `manualInclude` that accidentally deletes unrelated versions.

## 23. Parent POMs, BOMs, and Plugins Can Be the Missing Artifact

Not only project JARs fail this way. Example:

~~~text
Non-resolvable parent POM for org.example:my-service:1.0.0
~~~

In that case, Maven needs a **parent POM artifact**, and the marker can be `parent-version.pom.lastUpdated`. The author's source checkout may have the parent via `relativePath`, while a partial CI checkout lacks the parent or remote never published it.

A BOM import is a POM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example.platform</groupId>
            <artifactId>company-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This is only an illustrative POM fragment. If a BOM is missing, check the `company-bom-1.0.0.pom` path and the BOM's markers rather than searching for a non-existent JAR.

Maven plugins and plugin dependencies use `pluginRepositories` or plugin mirrors; the application's `dependency:tree` does not necessarily include the plugin classpath. A missing Maven Compiler Plugin follows a different investigation track than an application compile dependency.

## 24. CI Caches Can Persist Old Misses Across Jobs

A restored CI cache containing `.lastUpdated` files from a prior run can preserve a miss longer than developers expect. Meanwhile, proxy registry caches and server-side HTTP CDN/proxy caches may also be involved.

Distinguish the layers:

| Layer | Location | How to inspect |
| --- | --- | --- |
| Maven local repository | Runner/home or `-Dmaven.repo.local` | Markers and artifact files by GAV. |
| CI cache service | Cache store/restore across jobs | Cache key, timestamp, trust domain. |
| Maven repository manager | Nexus/Artifactory/proxy | Upstream availability, negative cache policy, repository routing. |
| Proxy/CDN | Network infrastructure | Response status/headers, incident/provider logs. |

`-U` forces the **Maven client** to recheck per policy; it **does not clear server-side negative caches**. If a newly published dependency remains invisible through a proxy, check the upstream proxy/registry manager per operations workflow.

Never cache Maven `settings.xml` containing credentials, and never share caches between untrusted PRs and privileged release jobs where cache poisoning/disclosure risks exist.

## 25. Ordered Diagnostic Checklist

1. Read the full error and copy **GAV, version, extension, classifier, repo ID/URL**.
2. Confirm the artifact **is truly published**, with POM/JAR (or POM-only) present in an authorized repo.
3. Check release vs. SNAPSHOT, staging/publication state, and credentials.
4. Check settings profiles, mirrors, repository IDs, and `pluginRepositories` if a plugin failed.
5. Identify the local repo path of the **exact failing invocation**.
6. Locate exact `*.lastUpdated` files in the GAV/version folder and read redacted supporting info.
7. Try `mvn -U` once after verifying the conditions above.
8. If still failing, determine whether it is local negative cache, remote 404, 401/403, TLS/network, or proxy cache.
9. Only when necessary and reviewed, perform a targeted purge or test an isolated cache.
10. Verify the downloaded artifact/POM and that project tests/runtime pass.
11. Record the root cause to fix the workflow: publish dependency before consumer, repository config, snapshot policy, or CI cache timing.

**Never solve an incident by wiping all caches and declaring it fixed**, because the failure can recur if GAV/repo config is wrong.

## 26. Self-Check Questions

**Q: Does `-U` force Maven to re-query a release artifact that was previously not found?**  
Per Apache Maven 3.x notes, it bypasses cached resolution errors and forces a check; it does not mean re-downloading every valid release JAR.

**Q: Does deleting `.lastUpdated` publish an artifact to the repository?**  
No, it only alters local cache state.

**Q: Does `.lastUpdated` always mean HTTP 404 right now?**  
No. It may reflect an earlier miss; inspect remote and current logs.

**Q: Why can there be a local JAR yet still an artifact descriptor error?**  
The POM or a needed parent/BOM may have failed to resolve.

**Q: Why do public dependencies work while an internal artifact reports missing?**  
Repository/profile/mirror/auth likely differs; Maven itself is not necessarily broken.

**Q: Should you run offline to bypass a miss?**  
No; offline cannot download missing POMs/JARs.

**Q: Is `_remote.repositories` the same as `.lastUpdated`?**  
No; it tracks local repository artifact provenance, not a negative-cache marker with the same function.

**Q: How does `maven-metadata.xml` differ from `.lastUpdated`?**  
Metadata handles version discovery/snapshot mapping; markers track check/failure state in the local resolver.

**Q: Is Maven 4 completely identical to Maven 3 here?**  
No. Resolver docs note differences in not-found caching policies and CLI configurability; do not pass Maven 4 flags into Maven 3.9.

## 27. Official Documentation

- [Apache Maven 3.x Compatibility Notes — Caching of Artifact Resolution Errors](https://cwiki.apache.org/confluence/spaces/MAVEN/pages/2852668/Maven+3.x+Compatibility+Notes): explains markers and `-U` after cached errors.
- [Apache Maven Artifact Resolver — Local Repository](https://maven.apache.org/resolver/local-repository.html): `.lastUpdated`, error classification, and default Maven 3 caching policy.
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html): local/remote repos and dependency downloads.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): mirrors, profiles, server IDs, and localRepository.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): repositories, dependency types, policies, and plugins.
- [Apache Maven — Repository Layout](https://maven.apache.org/repositories/layout.html): GAV to paths.
- [Apache Maven — Maven Metadata](https://maven.apache.org/repositories/metadata.html): snapshot metadata/version-level entries.
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): resolved versions/transitive graph.
- [Maven Dependency Plugin 3.8.1 — dependency:get](https://maven.apache.org/plugins-archives/maven-dependency-plugin-3.8.1/get-mojo.html): `artifact`/`transitive` parameters.
- [Maven Dependency Plugin 3.8.1 — purge-local-repository](https://maven.apache.org/components/plugins-archives/maven-dependency-plugin-3.8.1/purge-local-repository-mojo.html): `manualInclude`, `reResolve`, `resolutionFuzziness`.
- [Apache Maven — Purging Local Repository](https://maven.apache.org/components/plugins/maven-dependency-plugin/examples/purging-local-repository.html): purge scope/handling.
- [Apache Maven — Guide to Using Mirrors](https://maven.apache.org/guides/mini/guide-mirror-settings.html): mirror IDs/patterns.
- [Apache Maven Help Plugin](https://maven.apache.org/plugins/maven-help-plugin/): effective-pom/effective-settings and diagnostics.

**Conclusion:** When Maven reports “not found”, **verify the artifact actually exists on the right remote with download permission**, then check logs/`.lastUpdated` inside the **exact local repo**. `mvn -U` retries stale cached misses, but cannot fix wrong GAVs, auth, TLS, server proxies, or unpublished artifacts. Before deleting cache, distinguish POM vs. JAR, SNAPSHOT metadata, parent/BOM/plugins, and client/CI/server cache layers. **Targeted diagnosis first, targeted cleanup second** is the safe, verifiable approach.
