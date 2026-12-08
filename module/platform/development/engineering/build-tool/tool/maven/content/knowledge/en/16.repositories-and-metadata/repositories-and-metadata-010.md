# `.lastUpdated` Files and Locally Cached Failed Downloads in Maven

When Maven fails to find a dependency, parent POM, BOM, or plugin in a remote repository, the problem sometimes does not disappear even after the artifact is published later. The cause can be that Maven **cached the failed lookup result** in the local repository to avoid repeatedly sending the same request to remote repositories. In Maven 3, **artifact not found** results are typically cached and leave behind traces in files ending with `.lastUpdated`.

This trace is commonly called a **negative cache**: the local repository remembers *the previous check did not find the artifact*, rather than having downloaded a JAR successfully. For a duration governed by the **update policy**, Maven may avoid re-querying the remote repository and report an error like:

```text
... was not found in ... during a previous attempt.
This failure was cached in the local repository and resolution is
not reattempted until the update interval ... has elapsed or updates are forced.
```

This is a **shortened illustrative message sample**, not fixed verbatim logs across every Maven version. When encountering this error, accurately distinguish **an artifact that never existed**, **a remote repository/mirror returning not found**, **network/authentication failures**, and **client-side negative caching**. Deleting cache or running `mvn -U` cannot conjure a nonexistent artifact.

## 1. What does Maven store in the local repository?

The local repository typically resides at `~/.m2/repository` on Linux/macOS or `%USERPROFILE%\.m2\repository` on Windows, unless overridden by `settings.xml` or `-Dmaven.repo.local`.

This repository serves multiple roles:

1. **Success cache**: stores `.jar`, `.pom`, and artifacts/metadata downloaded from remote repositories.
2. **Locally installed artifacts**: artifacts built by projects and installed with `mvn install`.
3. **Metadata and resolution state**: tracks remote origins, metadata check timestamps/state, and, when policy enables it, **failed download results**.

The local repository is not merely "a folder holding every JAR". Maven Resolver maintains its own logic for origins, repository IDs, metadata, and update policies. Therefore **do not bulk-edit or wipe the local repository** merely because unfamiliar files appear. When building Maven integration tools, prefer Resolver APIs over inferring filesystem layouts.

Suppose an application requests the dependency:

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>9999.0.0-NOT-PUBLISHED</version>
</dependency>
```

This is a **POM fragment** with an intentionally fabricated version to illustrate a missing-artifact error, not a published Apache Commons Lang release. With the classic local repository layout, Maven may create files like:

```text
~/.m2/repository/
└── org/apache/commons/commons-lang3/
    └── 9999.0.0-NOT-PUBLISHED/
        ├── commons-lang3-9999.0.0-NOT-PUBLISHED.pom.lastUpdated
        └── commons-lang3-9999.0.0-NOT-PUBLISHED.jar.lastUpdated
```

The diagram shows **examples of files that may appear**, without guaranteeing every failure produces both markers: Maven may not request the JAR once the POM already failed, and layout/caching mechanisms vary by Resolver version. Even if you see `.jar.lastUpdated`, **it is not a runnable JAR**.

## 2. Why does Maven need to remember previous download errors?

Imagine a CI system with 200 projects all requesting an unpublished artifact. If every project queried remote repositories repeatedly for the same GAV (`groupId`, `artifactId`, `version`), failed requests would multiply pointlessly, slowing builds and straining Nexus/Artifactory/Central.

Negative caching serves three purposes:

- Avoid repeated requests when the result is likely still "not found".
- Keep builds predictable within the repository's update policy window.
- Reduce traffic and load on artifact storage systems.

However, negative caching also introduces **observation lag**: the artifact appears on the remote, yet the client has not re-checked because the previous lookup returned 404. This is an intentional trade-off.

Not every failed download is a 404. Classifying the failure matters more than the `.lastUpdated` filename itself.

## 3. Distinguishing "not found" from transfer/authentication errors

Apache Maven Resolver classifies resolution failures into two primary groups:

| Group | Meaning | Example | Common policy |
| --- | --- | --- | --- |
| **Type 1 — Not found** | The artifact or metadata does not exist in the examined remote repository | HTTP 404 for unpublished coordinates/version | **Maven 3 always caches this failure class** per Resolver; re-checks when update policy expires or forced |
| **Type 2 — Other errors** | Cannot access/download due to another error | 401, 403, timeout, proxy/TLS/transport error | **Maven 3 does not cache this class by default** per Resolver policy |

This describes Maven 3 behavior per *Maven Resolver — Local Repository, Error Handling and Caching* documentation. That documentation also notes Maven 4 still caches type 1 by default and provides `-canf false` to disable not-found caching; **do not pass this option to Maven 3** because its CLI lacks that feature.

**Common pitfall:** the name `.lastUpdated` suggests "Maven caches all failures". In reality, marker files are created/updated when **caching is enabled for that failure category**. Never claim 401/timeouts are always cached just because an example on the Internet showed `.lastUpdated`. Even when a marker from an earlier run exists, it does not prove a new request is currently blocked by a cached error.

### 3.1. Not found: wrong coordinates or unpublished artifact

For example, the POM references `com.example.internal:invoice-api:1.5.0` before the repository has that version. Maven queries the remote, gets "not found", and writes negative cache. If the team subsequently publishes `1.5.0`, the client may still see the stale result until re-check conditions are met.

The very first thing to verify is **whether the artifact actually exists in the repository/mirror Maven is using**, not merely "exists somewhere in some repository".

### 3.2. Authentication, proxy, and network: a different failure class

Examples:

- HTTP 401: missing or wrong credentials.
- HTTP 403: account lacks read permissions.
- HTTP 407: proxy requires authentication.
- TLS handshake failure, DNS failure, timeout: network or endpoint unusable.

Fixes start with `settings.xml`, mirrors, `<servers>`, `<proxies>`, certificates, or repository availability—**not deleting markers**. Under Maven 3's default policy, these type 2 errors do not fall under not-found negative caching like 404; fixing network/auth config is usually required.

**Operational exception:** an internal proxy repository might **return 404** because upstream is unreachable, the artifact is blocked, or the repository group lacks a member source. From the client's view, the response is "not found" and can be type 1 cached, even though the root cause lies in the repository manager rather than the artifact missing across the entire Internet.

## 4. What is a `.lastUpdated` file? Not an artifact release date

When Resolver enables error caching, it can write a Java Properties file at the local repository path matching the target artifact plus `.lastUpdated`.

Example filenames:

```text
some-lib-1.2.0.jar.lastUpdated
some-lib-1.2.0.pom.lastUpdated
```

Understand the extensions:

- `some-lib-1.2.0.jar` is the **expected path for a successful JAR artifact**.
- `.lastUpdated` is a **remote lookup marker / state file**, not a JAR format or build output file.
- An artifact may need both POM and JAR; they resolve separately and can each have markers.
- The file may persist from historical states; **never use its mere presence as sole proof** that the current version cannot download.

Per Resolver docs, the file contains properties with keys of the form `<canonical-remote-url>.error` for each checked remote repository. When a type 1 failure is cached, the corresponding `.error` value is the empty string; when another policy enables type 2 caching, the value may contain error details.

**Conceptual illustration**, not a live snapshot or stable format to parse with scripts:

```properties
https://repo.example.org/repository/maven-public/.error=
```

The key depends on the canonical URL of the repository Resolver checked (which may be a mirror URL), and real files may include timestamps, property escaping, and multiple repository entries. Never assume the key format always matches the example, or that hand-editing `.error` makes Maven "stop failing".

### 4.1. Why are there multiple marker files for one dependency?

Dependency resolution often involves several steps, depending on context:

1. Read the POM (artifact descriptor) for transitive dependencies, parent, and dependency management.
2. Resolve metadata when using SNAPSHOTs, version ranges, plugin prefixes, or metadata-driven versions.
3. Download the primary artifact, e.g. JAR.
4. Optionally fetch `sources`/`javadoc`/`tests` classifiers when requested by tools.

Each step fetches a different resource. Therefore markers for POM, JAR, and metadata **are not interchangeable**. Having a JAR already does not guarantee its POM descriptor or parent POM can resolve cleanly.

In particular, a missing parent POM can halt Maven **before compilation**; a missing plugin POM can fail the build even when all application dependencies are cached.

## 5. Distinguishing `.lastUpdated` from `_remote.repositories`, metadata, and downloaded artifacts

When diagnosing inside the local repository, you may encounter these file types:

| File or pattern | Common meaning | Is it a failed-download cache marker? |
| --- | --- | --- |
| `library-1.0.0.jar` | Locally cached or installed binary artifact | **No** |
| `library-1.0.0.pom` | Artifact's project descriptor | **No** |
| `library-1.0.0.jar.lastUpdated` | Download/check trace for JAR when Resolver tracks errors/updates | **Possibly** |
| `library-1.0.0.pom.lastUpdated` | Download/check trace for POM | **Possibly** |
| `_remote.repositories` | Tracks which remote repository/origin or local install supplied the artifact under enhanced Local Repository Manager | **Not** a 404 log |
| `maven-metadata-<repoId>.xml` | Version/SNAPSHOT metadata or repository artifact info | **No** |
| `resolver-status.properties` | Status/check timestamps for certain metadata resolution operations in Maven configs | **Not equivalent** to a JAR 404 marker |

**Do not delete `_remote.repositories` out of habit to troubleshoot 404s.** Maven Resolver's enhanced local repository manager uses origin tracking to distinguish an artifact downloaded from R1 from one from R2. When active repositories change, the same physical file in cache may be deemed ineligible for the new context; that is an integrity safeguard, not merely a marker bug.

Some Resolver versions support a split local repository or alternative cache strategies; example layouts here illustrate common Maven 3.x setups. For custom tooling, prefer Maven Resolver APIs and avoid hardcoding assumptions about internal files.

## 6. `updatePolicy` governs when Maven retries downloading

`updatePolicy` applies to repository policies and controls how often Maven checks remote artifacts/metadata. Values commonly documented by Maven:

| Value | Approximate meaning |
| --- | --- |
| `always` | Allows Maven to check for updates regularly |
| `daily` | Daily cycle; typically the default value |
| `interval:X` | After roughly X minutes, e.g. `interval:15` |
| `never` | Does not check for updates on regular intervals; understand interaction with missing artifacts and CLI flags |

Example POM repository policy snippet:

```xml
<repositories>
    <repository>
        <id>internal-releases</id>
        <url>https://repo.example.org/repository/maven-releases/</url>
        <releases>
            <enabled>true</enabled>
            <updatePolicy>daily</updatePolicy>
        </releases>
        <snapshots>
            <enabled>false</enabled>
        </snapshots>
    </repository>
</repositories>
```

This is an **XML snippet placed inside `<project>` or a POM profile**, not a standalone POM. The `repo.example.org` URL is illustrative, not a live repository. Similar policies can also be declared in repository definitions inside **settings profiles**.

Notes:

- For a release artifact already in the local repo, `updatePolicy` **does not mean Maven re-downloads every stored JAR on every build**; release versions are in principle immutable.
- For missing artifacts or SNAPSHOT metadata, update policy governs when Maven re-checks the remote.
- Mirrors in settings can redirect the actual repository URL; inspect effective POM/settings for `updatePolicy` and repository IDs.
- Plugin repositories have their own policies; not every plugin failure is fixed by editing `<repositories>` for dependencies.
- A repository manager has its own **server-side negative cache**: a client cache expiration or `-U` does not guarantee the proxy server immediately queries upstream.

Do not set `<updatePolicy>always</updatePolicy>` on every repository just to work around isolated issues: it increases requests and can slow builds or cause unnecessary load.

## 7. What does `mvn -U` actually help with?

In Maven 3, `-U` (CLI option `--update-snapshots`, historical name) is documented as **forcing checks for missing releases and updated snapshots on remote repositories**.

Example:

```bash
mvn -U clean verify
```

If an artifact was previously cached as "not found" yet **now exists in the right remote repository**, and the machine has valid network/credentials, `-U` is the least destructive way to ask Maven to re-check.

**What `-U` cannot do:**

- Cannot create an artifact/version missing from the repository.
- Cannot fix typos in `groupId`, `artifactId`, `version`, or `type`/`classifier`.
- Cannot grant 401/403 permissions, nor fix proxy/TLS/DNS.
- Cannot override `-o` offline mode; offline never contacts remotes.
- Cannot guarantee a server-side repository manager drops its negative cache or re-queries upstream.
- Does not mean wiping the local repository and re-downloading all existing release artifacts.
- Does not override the dependency version chosen by Maven from dependency management/BOMs.

The following example **will still fail** if the coordinates were never published:

```bash
mvn -U -B clean package
```

Because `-U` only requests a re-check. If the remote continues returning 404, Maven continues reporting not found and may update the error marker.

**Maven 4 differences:** Maven 4 introduces granular update flags in newer CLI docs such as `-UA` (artifact checks) and `-UM` (metadata updates), plus `-canf false` in Resolver docs for not-found caching. Never copy those into Maven 3 scripts without checking `mvn --version` and `mvn --help`.

## 8. Java 17 example: creating an intentional not-found error and observing markers

This example has two build runs:

1. **Broken POM**: requests a nonexistent version of Apache Commons Lang and the build is **expected to fail**.
2. **Fixed POM**: replaces the version with a real release, the build succeeds, and Java prints deterministic stdout.

It does not require setting up a fake repository manager or deleting caches. To observe markers, Maven must be online against Central or a mirror returning proper not-found responses for the invalid coordinate.

### 8.1. Project structure

```text
negative-cache-demo/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── vn/example/cache/App.java
```

### 8.2. Initial POM with intentionally wrong version

File `negative-cache-demo/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>negative-cache-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>9999.0.0-NOT-PUBLISHED</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.3.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

The `org.apache.commons:commons-lang3` library **is real**, while version `9999.0.0-NOT-PUBLISHED` was chosen specifically to **not exist in Maven Central**. The example expects 404 and negative caching for that version. If the network blocks Central, a proxy returns 401/503, or Maven is offline, the failure mode differs and markers are not guaranteed to appear.

### 8.3. Valid Java source for when a real dependency is used

File `src/main/java/vn/example/cache/App.java`:

```java
package vn.example.cache;

import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        String input = " \t ";
        String state = StringUtils.isBlank(input) ? "READY" : "ERROR";
        System.out.println("Maven negative cache demo: " + state);
    }
}
```

`StringUtils.isBlank` is an Apache Commons Lang API. The program prints `READY` once compiled and run with a valid Commons Lang copy.

### 8.4. First run: intentional failure

From `negative-cache-demo`, with Maven 3.9.x, JDK 17+, online network, and plugins downloadable from repositories:

```bash
java -version
mvn --version
mvn -B clean package
```

**Expected outcome:** the build fails because `commons-lang3:9999.0.0-NOT-PUBLISHED` cannot be resolved. This is by design, not a bug in Java code. There is no `Maven negative cache demo: READY` output because the program has not run.

Re-run **the same POM**:

```bash
mvn -B clean package
```

On the second run, with the same repository context and unexpired `updatePolicy`, Maven can replay the failure from the local negative cache without issuing identical requests to the remote. Messages commonly contain keywords `cached in the local repository` or `not reattempted until the update interval`.

**Important:** the second command only demonstrates the mechanism when negative caching applies; it does not promise byte-for-byte identical logs, request counts, or markers across every Maven/mirror/version.

### 8.5. Inspecting `.lastUpdated` files in the right folder

If the local repository is at the default location, the directory to check (for the intentionally invalid version) is:

```text
org/apache/commons/commons-lang3/9999.0.0-NOT-PUBLISHED/
```

Linux/macOS:

```bash
ls -la ~/.m2/repository/org/apache/commons/commons-lang3/9999.0.0-NOT-PUBLISHED/
```

Windows PowerShell:

```powershell
Get-ChildItem "$env:USERPROFILE\.m2\repository\org\apache\commons\commons-lang3\9999.0.0-NOT-PUBLISHED" -ErrorAction SilentlyContinue
```

Look for files ending in `.pom.lastUpdated` or `.jar.lastUpdated`. If none appear, **do not create markers manually**; check whether Maven is actually using a different `settings.xml`, custom local repo, split local repository, a proxy returning a different error, or failed before reaching that step.

Reading markers when needed can reveal canonical repository URLs/check statuses, yet files may contain internal endpoint details. Do not copy raw files into public issues. Manually editing marker contents is discouraged.

### 8.6. Using `-U` with invalid coordinates: still fails

Keeping version `9999.0.0-NOT-PUBLISHED`, run:

```bash
mvn -B -U clean package
```

**Expected outcome remains build FAILED**, because the artifact does not exist even though Maven re-checked. Merely seeing the build fail and concluding "`-U` didn't work" is an incomplete diagnosis: it likely worked properly by re-querying and receiving a fresh 404.

### 8.7. Fix the root cause: switch to a real release

In the same `pom.xml`, change **only** the dependency version line:

```xml
<version>9999.0.0-NOT-PUBLISHED</version>
```

to:

```xml
<version>3.14.0</version>
```

These are **two XML snippets to swap inside the `commons-lang3` dependency**, not two complete POMs. Version `3.14.0` is a real release of Apache Commons Lang.

Re-run:

```bash
mvn -B clean package
```

If Maven can fetch `commons-lang3:3.14.0` and build plugins, the build succeeds, producing:

```text
target/negative-cache-demo-1.0.0.jar
```

The default JAR does not embed the Commons Lang dependency, so run with the full classpath. Linux/macOS:

```bash
java -cp "target/negative-cache-demo-1.0.0.jar:$HOME/.m2/repository/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar" vn.example.cache.App
```

Windows PowerShell:

```powershell
java.exe -cp "target/negative-cache-demo-1.0.0.jar;$env:USERPROFILE\.m2\repository\org\apache\commons\commons-lang3\3.14.0\commons-lang3-3.14.0.jar" vn.example.cache.App
```

**Exact stdout of the program**:

```text
Maven negative cache demo: READY
```

**Why did fixing the version work?** The negative cache for `9999.0.0-NOT-PUBLISHED` is not a "ban on all of `commons-lang3`". It tracks the specific queried resource/version/repository. When the project switches to valid version `3.14.0`, Maven resolves the new artifact and builds normally.

If your organization uses `-Dmaven.repo.local=/path/to/custom-repo` or configures `<localRepository>`, adjust the Java classpath path to the real local repo. The commands above assume the classic default layout and are not meant to cover every split local repository variant.

## 9. Real-world troubleshooting cases in priority order

### 9.1. Artifact was just published, yet Maven still reports stale cache

**Symptom:**

```text
Could not find artifact com.example:report-api:jar:1.5.0
... failure was cached in the local repository ...
```

**Hypothesis:** an earlier request hit not-found and was cached; the artifact now exists in the right repository, and Maven has not reached its re-check interval.

Handling order:

1. Verify coordinates `groupId:artifactId:version[:type[:classifier]]`, scope, and active POM.
2. Verify both the **POM and corresponding binary artifact** finished publishing to the endpoint Maven uses.
3. Check mirrors/`mirrorOf` in settings, repository ID, and CI user permissions.
4. Run `mvn -U -B verify` **once** after fixing the source or confirming publication.
5. If 404 persists, check negative cache on Nexus/Artifactory proxies (server-side), propagation delay, snapshot/release repository policy, and exact version spelling.

Do not delete a user's entire `~/.m2/repository` just because one release was published.

### 9.2. Dependency typo or nonexistent version

If a POM declares `com.example:lib:2.0.00` while the repository has only `2.0.0`, the cached miss is the **expected consequence** of wrong data. Fixing the coordinates or version is the solution. Running `mvn -U` with the wrong version merely repeats the 404.

When Maven uses a BOM/parent management, the effective version may come from `dependencyManagement` rather than appearing directly in `<dependencies>`. Use the effective POM and `dependency:tree` to identify the selected version.

### 9.3. Missing plugin or parent POM

Example log:

```text
Plugin org.apache.maven.plugins:maven-jar-plugin:... could not be resolved
Non-resolvable parent POM ...
```

Do not run `dependency:tree` alone and conclude everything is fine: the failure may lie in **pluginRepositories**, parent POMs, imported BOMs, or unresolved extensions.

- Check `<parent>` or BOM `<type>pom</type><scope>import</scope>`.
- Check plugin versions and `pluginRepositories`/mirrors.
- Parent/BOM/plugin POMs are artifacts that can leave `.lastUpdated` markers if a not-found request is cached.
- `mvn -U` re-checks missing artifacts in the applicable context, yet cannot fix wrong versions or repositories.

### 9.4. Snapshot was just deployed

For `1.5.0-SNAPSHOT`, Maven may need metadata to find the current timestamped SNAPSHOT build. Errors to distinguish:

- SNAPSHOT repository not configured or `snapshots.enabled` is false;
- snapshot publish incomplete or metadata not yet updated;
- local metadata/`updatePolicy` re-check interval not yet elapsed;
- server-side repository proxy still caching stale data.

`mvn -U` is commonly used to trigger snapshot update checks in Maven 3 CLI. However, do not confuse **snapshot metadata** with a specific JAR's `.lastUpdated` marker. Inspect repositories and metadata per actual needs.

### 9.5. Offline mode

If running:

```bash
mvn -o clean package
```

Maven Resolver is not permitted to contact remote repositories. If any dependency or plugin is missing from the local cache, the build may fail. `-U` cannot make artifacts appear while offline.

Example of a **command that does NOT fix negative caching**:

```bash
mvn -o -U clean package
```

The two flags serve different purposes; when offline, no new remote requests are made to re-check. To fetch missing artifacts, run an online build first against a valid remote source.

## 10. Reading errors accurately and identifying which repository was queried

Do not just search the filesystem for `.lastUpdated` strings; read Maven's error message first and identify:

- **Artifact coordinates**: `groupId`, `artifactId`, version, extension/type, classifier.
- **Artifact kind**: dependency JAR, parent POM, BOM, Maven plugin, or metadata.
- **Remote repository ID and URL**: Central, internal mirror, or private repository.
- **Failure class**: not found / 404, authentication 401/403, proxy 407, timeout/TLS.
- **Update policy / "cached" wording**: does the error say it will not be reattempted until the interval elapses or updates are forced?
- **Exact profile/settings**: repositories may be declared in parents, POM profiles, or settings profiles; mirrors can change endpoints.
- **Actual local repository**: confirm from `settings.xml`/CLI options; never assume it is always `~/.m2/repository`.

Helpful commands:

```bash
mvn --version
mvn help:effective-settings
mvn help:effective-pom -Doutput=effective-pom.xml
mvn dependency:tree
```

`help:*` and `dependency:tree` goals require their respective plugins. When a plugin itself suffers a cache miss, those diagnostic commands **can fail too**; read the root cause log instead of treating Help Plugin's failure as proof the application source is broken.

In internal CI, you can temporarily enable verbose logs:

```bash
mvn -B -X -U verify
```

**Security:** `-X` logs and `effective-settings` can expose repository URLs, file paths, headers/metadata, or credential details depending on plugin/transport/version. Run only when permitted and **redact secrets** before sharing logs with others.

## 11. Should you manually delete `.lastUpdated`?

**Intervention order from lowest to highest risk:**

1. Fix coordinates/POM or publish the needed artifact.
2. Fix mirrors/repositories, credentials, and proxies.
3. Once online and the remote is ready, run `mvn -U` once.
4. If a stale marker truly still blocks progress, identify the **exact artifact/version** and consider **targeted cleanup** after stopping Maven processes using the same local repository.
5. Only under a planned cache-management procedure consider rebuilding an isolated cache. **Never wipe all of `~/.m2/repository` reflexively.**

### 11.1. Targeted cleanup with Maven Dependency Plugin

Maven Dependency Plugin offers the `purge-local-repository` goal to remove a set of dependencies from the local repository and optionally re-resolve them. Example once the artifact needing refresh is identified:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:purge-local-repository -DmanualInclude=org.apache.commons:commons-lang3 -DreResolve=false
```

**Warnings before running:**

- This command **deletes the cache for the specified artifact**, not merely `.lastUpdated` files.
- Depending on parameters, scope, and plugin version, it may delete one or multiple versions under that group/artifact. Never run on a shared local repository without coordination.
- `manualInclude` specifies artifacts to purge; when enabled, the plugin does not purge the normal dependency tree.
- `reResolve=false` prevents immediately re-resolving after purging; the next build will download the artifact when needed.
- The plugin itself must also resolve; if the environment is offline or mirrors are broken, the purge command itself may fail.

Normally, **`mvn -U` suffices** when the issue is simply a cached not-found and the artifact now exists. No purge is needed "just in case".

### 11.2. If you must delete a marker via filesystem operations

Proceed only after:

1. Confirming the **actual local repository** from the running Maven configuration.
2. Confirming the exact coordinates and path of the failing artifact.
3. Stopping any Maven processes that might share the same local repository.
4. Verifying the target file is `<artifact>.pom.lastUpdated` or `<artifact>.jar.lastUpdated`, never a valid JAR/POM.
5. Having a backup or rollback plan in critical CI environments.

Example path to **inspect**, not an automatic delete command:

```text
~/.m2/repository/com/example/report-api/1.5.0/report-api-1.5.0.pom.lastUpdated
```

Maven Resolver docs warn that relying on direct filesystem operations can break origin/locking logic and is incompatible with split local repositories. Do not write scripts auto-deleting all `*.lastUpdated` on dev machines or CI: a failure trace for one repository does not prove the entire cache is bad.

If you need a reliable way to check environment differences, a CI job can use an **isolated local repository**:

```bash
mvn -Dmaven.repo.local=/tmp/maven-cache-diagnosis -B -U verify
```

The directory above is a Unix example; Maven will re-download needed plugins/dependencies, increasing time and disk usage. This verifies whether the old local cache was involved, yet still cannot fix wrong coordinates or upstream/mirror 404s.

## 12. Client negative cache vs. repository manager negative cache

In organizations, there are usually at least two layers:

```text
Maven application on laptop/CI
    |
    |  local repository / .lastUpdated
    v
Repository manager: Nexus / Artifactory / corporate mirror
    |
    |  server-side proxy cache / negative cache
    v
Maven Central or other upstream repo
```

**Client negative cache:** Maven decides not to re-query the remote yet due to cached not-found and `updatePolicy`. `-U` can force client re-checks.

**Repository manager negative cache:** the server queried upstream, received 404, and temporarily cached the not-found result. When a client sends a new request, the server may still return 404 from cache. Client-side **`-U` does not force the server to drop its cache**; administrators must check the upstream proxy, TTL/cache invalidation, and permissions per repository manager.

A realistic scenario:

1. Service A builds at 09:00 before `com.example:orders-client:2.0.0` is published.
2. Maven stores a local negative cache entry for "not found".
3. The artifact is published at 09:10; the repository manager may see it right away or after sync/cache expiration.
4. A CI build at 09:15 may still report a client-side cached miss.
5. Running `mvn -U` forces the client to re-check. If the manager still returns 404, investigate server-side cache/upstream instead of deleting the entire local repository.
6. Once the repository manager serves valid files and the client downloads them, builds succeed normally with the right version.

Timelines and artifact names here are an **illustrative scenario**, not real logs or SLAs.

## 13. Do not confuse `.lastUpdated` with compile errors, version conflicts, or corrupted files

Some errors look like "dependency cannot be used", yet stem from completely different mechanisms:

| Symptom | Nature | Where to check |
| --- | --- | --- |
| Maven reports `was cached ... not reattempted` for missing artifact | Likely negative cache for not-found | Coordinates, remote existence, `-U`, policy |
| `Could not find artifact` right on first attempt | Artifact missing or remote returned not-found; marker may have just been created | Coordinates and repositories |
| `401 Unauthorized` or `403 Forbidden` | Access permissions | Settings server ID/credentials, policy |
| `PKIX path building failed` | Certificate/TLS trust | Java truststore, proxy/certificate |
| `Connection timed out` | Network/endpoint/proxy | Network, VPN, proxy, repo status |
| `Non-resolvable parent POM` | Parent POM missing/unresolvable | Parent coordinates, `relativePath`, repositories |
| `Plugin ... could not be resolved` | Plugin/POM/metadata/`pluginRepository` issue | Plugin versions, mirrors, `pluginRepositories` |
| `NoSuchMethodError` running Java | Binary API/version mismatch, differing classpath, duplicate classes | Effective dependency tree, runtime classloading |
| `checksum validation failed` | Downloaded file/metadata/checksum invalid | Artifact integrity, repository checksum policy |
| `mvn -o` says artifact not downloaded | Offline cache incomplete or invalid origin | Run online when authorized, cache policy |
| A JAR exists in `~/.m2/repository` yet Maven still tries downloading | May involve repository origin/context, layout, or artifact key | Enhanced LRM, `_remote.repositories`, settings |
| POM parsed by Maven yet Java compilation fails | Incompatible source/compiler/JDK or API | Compiler error, `mvn --version`; do not rush to delete markers |

**Do not treat having multiple versions in the local repository as a bad sign.** Maven can store many versions downloaded over time. What matters is **which version is currently selected**, which files resolved, and which repository context applied.

## 14. Best practices for running builds and CI

1. **Pin versions** of dependencies, parent BOMs, and build plugins appropriately; release versions should be immutable.
2. **Publish before consumers build**: when a pipeline builds an internal library, do not trigger downstream consumer builds in parallel before the library's POM/JAR and metadata finish publishing.
3. **Govern the repository manager**: `mirrorOf`, upstream proxies, snapshot/release policies, read permissions, and cache TTLs must be clear.
4. **Keep `updatePolicy` sensible**: default periodic checks are normal; use `-U` only when forcing a re-check is warranted.
5. **Do not share one Maven local repository across CI jobs without proper locking and isolation**. Maven Resolver has locking mechanisms; concurrent filesystem sharing across processes/machines still requires proper configuration.
6. **Capture enough log details to trace**: `groupId`, `artifactId`, version, repository ID, Maven version, profiles/CLI flags; strip secrets.
7. **Separate project builds from diagnostic caches**: a clean local repository in an investigation job isolates stale state, at the cost of extra downloads.
8. **Do not parse markers as a stable API**: `.lastUpdated` and internal metadata files depend on Resolver implementation and can change.
9. **Do not cache 404 results indefinitely in CI** if pipelines frequently publish new artifacts; use repository policies/forced re-checks at the right steps, or scope job caches to build lifecycles.
10. **Trace root causes**: if an internal library has not been published, fix publish/dependency coordination instead of wiping caches across hundreds of runners.

## 15. Self-check and answers

**Question 1.** Library version `1.5.0` was not yet in the repository when you ran Maven. Later a teammate published it, yet Maven still reports "failure cached". Do you need to delete all of `~/.m2/repository`?

**Answer:** No. Verify coordinates/version and that the actual repository has the files; run `mvn -U` online so the client re-checks. If 404 persists, check the repository manager proxy and upstream/permissions. Consider targeted cleanup only if there is evidence stale cache is causing an issue.

**Question 2.** Under default policy, does Maven 3 cache a timeout connecting to Nexus the same way it caches a 404?

**Answer:** No. Per Maven Resolver, Maven 3 always caches type 1 not-found errors, while type 2 errors like timeouts/authentication are not cached by default under the same error-cache policy. Fix network/proxy/server rather than just deleting `.lastUpdated`.

**Question 3.** Inside `~/.m2/repository` there is `lib-2.0.0.jar.lastUpdated`. Can it be used on the Java classpath?

**Answer:** No. It is not a JAR; it is a resolution status marker. Programs require an actual JAR artifact file (or real classes) on a proper runtime classpath.

**Question 4.** `mvn -U verify` still reports a dependency with a mistyped version could not be found. Is `-U` broken?

**Answer:** You cannot conclude that. `-U` likely forced Maven to re-check, yet the mistyped version still does not exist. Fix the dependency coordinates/version or publish the valid artifact to the right repository.

**Question 5.** The Maven client ran `-U`, yet the Nexus proxy still returns 404 from cache. Which cache layer is involved?

**Answer:** Likely the repository manager's **server-side negative cache**. The Maven client cannot force clearing server caches; administrators must check upstream/proxy cache TTL or invalidate per system policy.

**Question 6.** A project is running `mvn -o` and lacks Maven Compiler Plugin. Can you run `mvn -o -U` to automatically download the plugin?

**Answer:** No. Offline mode forbids Maven Resolver from downloading remote artifacts. You must populate the cache in an online step with repository access.

## Official documentation

- [Apache Maven Resolver — Local Repository, Error Handling and Caching](https://maven.apache.org/resolver/local-repository.html)
- [Apache Maven — Maven Local Repositories](https://maven.apache.org/repositories/local.html)
- [Apache Maven 3 — CLI Options Reference (especially `-U` and `-o`)](https://maven.apache.org/ref/3-LATEST/maven-embedder/cli.html)
- [Apache Maven — POM Reference: repositories/updatePolicy](https://maven.apache.org/pom.html)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven Dependency Plugin — purge-local-repository](https://maven.apache.org/plugins/maven-dependency-plugin/purge-local-repository-mojo.html)
- [Apache Maven Dependency Plugin — Purging local repository](https://maven.apache.org/plugins/maven-dependency-plugin/examples/purging-local-repository.html)
- [Apache Maven Resolver API — ResolutionErrorPolicy](https://maven.apache.org/resolver/apidocs/org/eclipse/aether/resolution/ResolutionErrorPolicy.html)
