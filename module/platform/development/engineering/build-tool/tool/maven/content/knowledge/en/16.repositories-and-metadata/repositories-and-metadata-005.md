# Releases, Snapshots, and `updatePolicy` Policies in Maven

## 1. One repository, two different artifact policies

Maven fetches libraries, plugins, POMs, and metadata from repositories. A single repository does not necessarily accept both **releases** and **snapshots**, and Maven allows configuring **download policies** for the two artifact types independently using `<releases>` and `<snapshots>` inside `<repository>` or `<pluginRepository>`.

- **Release:** an already released version, usually with fixed coordinates like `org.apache.commons:commons-lang3:3.14.0` or `edu.demo:billing-api:2.1.0`. Per best practice, the bytes of a release version **must not change after release**.
- **Snapshot:** an in-development version such as `edu.demo:billing-api:2.2-SNAPSHOT`. The same base version `2.2-SNAPSHOT` can point to different timestamped builds via repository metadata.
- **`updatePolicy`:** how often Maven checks/attempts to update information or artifacts from a remote when resolving a dependency/plugin. It is **not** an automatic build schedule, does not publish new versions by itself, and does not force external repositories to change.

Two most important points:

1. `<releases><enabled>false</enabled></releases>` **does not mean disabling the entire repository**; Maven can still use that repository for snapshots if `<snapshots>` is enabled.
2. `<snapshots><updatePolicy>always</updatePolicy></snapshots>` **does not mean "re-download the same JAR every single time"**; Maven may check metadata and find that the existing copy is still the latest. The download decision depends on metadata, local repository, HTTP cache, remote state, and resolver behavior.

This lesson focuses on **artifact download/resolution policies** (*repository policy*), not the detailed release workflow with Maven Release Plugin. However, understanding the release lifecycle helps pick safe policies for development and CI environments.

## 2. Releases and snapshots differ in version semantics

| Criterion | Release | Snapshot |
| --- | --- | --- |
| Sample coordinates | `edu.demo:billing-api:2.1.0` | `edu.demo:billing-api:2.2-SNAPSHOT` |
| Purpose | Verifiable and reusable release | Integrating in-progress code, pre-release testing |
| Expected stability | Same coordinates → same content, per repository policy | Same base version may change content across deploys |
| Key metadata | Version lists/metadata for version discovery and resolution | Metadata mapping snapshot to timestamp/build number, plus version list |
| Risks in CI | Illegally overwritten releases, version ranges, bad cache | Two builds at different times may pick two different snapshots |
| Common practice | Specific versions, release repository blocking overwrites | Dedicated snapshot repository, used only intentionally |
| Production suitability | Generally yes | Generally discouraged |

### 2.1. A release should be immutable

Suppose an application depends on:

```xml
<dependency>
    <groupId>edu.demo</groupId>
    <artifactId>billing-api</artifactId>
    <version>2.1.0</version>
</dependency>
```

Artifact distribution systems should ensure that once `2.1.0` is released, the bytes and critical metadata of that artifact **are not silently overwritten**. If a bug fix is needed, create a new version such as `2.1.1` and publish the change explicitly.

If a server allows overwriting `billing-api:2.1.0` with different content, Maven on machine A and CI on machine B may hold two copies **with the same name but different checksums**. `updatePolicy` cannot fix a release process with mutable artifacts; you must fix the repository manager's policies and release workflow.

### 2.2. A snapshot is a base version that can be deployed repeatedly

With `billing-api:2.2-SNAPSHOT`, a remote repository can store multiple builds as **timestamped snapshots**; illustrative example:

```text
billing-api-2.2-20261110.091500-1.jar
billing-api-2.2-20261110.103000-2.jar
```

Timestamps and build numbers here are only to **illustrate structure**, not real artifacts. Maven typically references `2.2-SNAPSHOT` in the POM, while remote metadata maps to the corresponding timestamped build. You should not hardcode timestamped JAR names into `<version>` as a universal workaround; specific resolver rules and snapshot/version conventions must be respected.

When a new snapshot is deployed, **a project without POM edits can still receive different content on the next build**, if Maven checks metadata and selects the newer snapshot. That is the convenience of snapshots for rapid development, and also why snapshots must be tightly governed in CI and product releases.

## 3. Reading repository policy configuration in a POM

Each repository has a URL/ID along with policies for releases and snapshots:

```xml
<repositories>
    <repository>
        <id>company-releases</id>
        <url>https://artifacts.example.invalid/maven-releases</url>
        <releases>
            <enabled>true</enabled>
            <updatePolicy>daily</updatePolicy>
            <checksumPolicy>fail</checksumPolicy>
        </releases>
        <snapshots>
            <enabled>false</enabled>
        </snapshots>
    </repository>

    <repository>
        <id>company-snapshots</id>
        <url>https://artifacts.example.invalid/maven-snapshots</url>
        <releases>
            <enabled>false</enabled>
        </releases>
        <snapshots>
            <enabled>true</enabled>
            <updatePolicy>interval:10</updatePolicy>
            <checksumPolicy>fail</checksumPolicy>
        </snapshots>
    </repository>
</repositories>
```

**This is a POM snippet to explain policies**, placed inside a valid `<project>`, not a standalone buildable file. The `example.invalid` domain is intentional because it is not a live repository endpoint; replace it with an organization-approved URL before real use.

How to read it:

- `company-releases`: allowed for releases; not used for snapshots under that policy.
- `company-snapshots`: allowed for snapshots; not used for releases.
- `enabled` controls which artifact types Maven can download from the declared repository, **not deploy permissions on the server**.
- `updatePolicy` controls the client-side cadence at which Maven checks for updates.
- `checksumPolicy=fail` makes checksum verification failures fail the build rather than just warn; this matters for download data integrity.
- `id` is an important identifier for selecting/tracking the repository and linking credentials when needed. Distinct repositories need consistent, distinguishable IDs.

A single repository can also serve both releases and snapshots with two different policies. Separating into two endpoints often makes managing deploy permissions, retention, approvals, and release immutability easier, though **Maven does not require two separate servers**.

## 4. Four values of `updatePolicy`: reading each case accurately

Apache Maven defines the values:

| Value | Semantics | Suitable when | Watch out for |
| --- | --- | --- | --- |
| `always` | Whenever resolution requires and evaluates policy, Maven checks the remote for updates | Rapidly changing snapshots, frequent integration testing | Can increase network requests and depends on repository availability |
| `daily` | Checks at most once per Maven daily cycle; this is the default when unconfigured | Balancing network load and freshness | Snapshots published earlier the same day may not be seen immediately |
| `interval:X` | Sets a minimum interval between checks in **X minutes**, e.g. `interval:10` | Needing new snapshots on a predictable development cadence | Does not mean Maven wakes up every 10 minutes to download |
| `never` | Avoids checking for updates when needed content is already cached locally; typically downloads only if absent locally | Special frozen repos, intentionally pinned caches | Easy to use stale metadata, including changing release metadata |

**The default `updatePolicy` is `daily`.** Standard values do not include `hourly`, `weekly`, `every-build`, or `interval:30s`. `interval:X` is measured in **whole minutes**, not seconds.

### 4.1. Example: a new snapshot appears after the first check

Suppose at 09:00 Maven resolved `billing-api:2.2-SNAPSHOT` and saw snapshot #1. Remote deploys #2 at 09:05. Then a build runs:

| Time | `updatePolicy` | What may happen |
| --- | --- | --- |
| 09:06 | `always` | Maven checks fresh metadata; if remote reflects #2, it can select/download the new build |
| 09:06 | `interval:10` | Check interval from 09:00 has not elapsed; may continue using the cached build |
| 09:11 | `interval:10` | ~10 minutes have passed; Maven can check for the new build on the next resolution |
| 09:06 | `daily` | Within the same daily window; typically keeps cached metadata |
| 09:06 | `never` | Does not actively check fresh metadata if required data is already present |

This is an **illustrative timeline model**, not a log guaranteed to the exact second across every Maven Resolver/repository manager. Many other factors affect real decisions: recorded check timestamps, local cache state, HTTP responses, mirrors, Maven version, and server-side cache policies.

**Key point:** `updatePolicy` is only evaluated **when Maven performs resolution**; Maven does not run a background cron to auto-check every 10 minutes.

### 4.2. Why shouldn't you set `never` for all releases?

Published releases should be immutable, yet **release metadata can still change** when **newer** versions of an artifact appear, when the resolver needs version info, or when plugins consult metadata.

Therefore, `<releases><updatePolicy>never</updatePolicy></releases>` can cause version discovery information to go stale, especially with version ranges or metadata-driven resolution. Official POM documentation also warns about `never` because it can affect both **artifacts and metadata** depending on Maven/Resolver version.

For builds needing reproducibility, prefer **pinning specific release versions, preventing release overwrites, and managing cache**, rather than using `never` as the sole way to lock out the outside world.

## 5. `enabled` is not the same as `updatePolicy`

The two fields serve different roles:

- `<snapshots><enabled>false</enabled></snapshots>`: Maven **does not use that repository** to look up/download snapshots under its snapshot policy.
- `<snapshots><enabled>true</enabled><updatePolicy>never</updatePolicy></snapshots>`: the repository is permitted to resolve snapshots, yet cached entries are not actively checked for updates by policy.

Scenario:

```text
repository company-releases
  releases.enabled = true
  snapshots.enabled = false

dependency in app
  edu.demo:billing-api:2.2-SNAPSHOT
```

Maven cannot fetch that snapshot **from `company-releases`** while snapshots are disabled there. It may still find it in **another repository** with snapshots enabled, or find a matching artifact in the local repository per resolution rules; one repository's policy does not forbid an artifact across the entire Maven environment.

Conversely, if a snapshot repo is enabled yet the URL is wrong or the server returns 401/404, setting `updatePolicy=always` will neither grant Maven download permission nor create a nonexistent artifact.

## 6. Maven metadata: what is checked and why snapshots can "change"?

A Maven repository stores artifacts by coordinate paths and adds XML metadata files named `maven-metadata.xml`. Metadata is not a dependency users add directly to a POM; Maven Resolver operates on it when needed.

### 6.1. GA/A-level metadata: listing published versions

At the `groupId/artifactId` level, metadata can list known versions and update times, simplified example:

```xml
<metadata>
    <groupId>edu.demo</groupId>
    <artifactId>billing-api</artifactId>
    <versioning>
        <latest>2.2-SNAPSHOT</latest>
        <release>2.1.0</release>
        <versions>
            <version>2.1.0</version>
            <version>2.2-SNAPSHOT</version>
        </versions>
        <lastUpdated>20261110101500</lastUpdated>
    </versioning>
</metadata>
```

This is an **illustrative metadata sample**, not a verbatim file downloaded from a real repository. Present fields can vary by repository and metadata version. It shows why a release repository with immutable artifacts still has updating metadata whenever a new release appears.

### 6.2. V-level metadata: mapping a SNAPSHOT base version to timestamped builds

Inside the `2.2-SNAPSHOT` version directory, snapshot metadata may describe:

```xml
<metadata>
    <groupId>edu.demo</groupId>
    <artifactId>billing-api</artifactId>
    <version>2.2-SNAPSHOT</version>
    <versioning>
        <snapshot>
            <timestamp>20261110.103000</timestamp>
            <buildNumber>2</buildNumber>
        </snapshot>
        <lastUpdated>20261110103000</lastUpdated>
        <snapshotVersions>
            <snapshotVersion>
                <extension>jar</extension>
                <value>2.2-20261110.103000-2</value>
                <updated>20261110103000</updated>
            </snapshotVersion>
            <snapshotVersion>
                <extension>pom</extension>
                <value>2.2-20261110.103000-2</value>
                <updated>20261110103000</updated>
            </snapshotVersion>
        </snapshotVersions>
    </versioning>
</metadata>
```

This sample demonstrates the **typical snapshot mapping layout**, not mandatory exact fields and values. The timestamped JAR referenced in metadata could be:

```text
billing-api-2.2-20261110.103000-2.jar
```

The consumer POM still typically declares `<version>2.2-SNAPSHOT</version>`. When Maven refreshes metadata, that base version can resolve to a new timestamped file. An older Maven cache might retain the previous mapping if the `updatePolicy` interval has not elapsed.

### 6.3. Metadata does not guarantee the artifact downloaded successfully

Metadata may report that snapshot #2 exists while the corresponding JAR/POM is unreachable due to repository manager synchronization, missing permissions, or missing upstream data. In that case, Maven can still report a resolution error despite fresh metadata.

When debugging snapshots, distinguish:

1. **Is Maven checking metadata or using cache?**
2. **Which build/timestamp does metadata point to?**
3. **Does the actual artifact for that timestamp exist and download?**
4. **Did the final JAR used by the project come from the local repo or which remote?**

## 7. Declaring repositories in POM and `settings.xml`

### 7.1. POM profile: sharing policy without secrets

A snapshot repository can be enabled intentionally via a Maven profile:

```xml
<profiles>
    <profile>
        <id>use-company-snapshots</id>
        <repositories>
            <repository>
                <id>company-snapshots</id>
                <url>https://artifacts.example.invalid/maven-snapshots</url>
                <releases>
                    <enabled>false</enabled>
                </releases>
                <snapshots>
                    <enabled>true</enabled>
                    <updatePolicy>interval:10</updatePolicy>
                    <checksumPolicy>fail</checksumPolicy>
                </snapshots>
            </repository>
        </repositories>
    </profile>
</profiles>
```

This is a POM fragment with a **hypothetical** URL. In a project with a real repository, you can activate the profile using:

```bash
mvn -Puse-company-snapshots -B test
```

If the profile is not declared in the POM/settings, `-P` does not invent a repository; the matching profile must actually exist. Placing a snapshot repo inside a profile prevents release CI from accidentally depending on snapshots when the profile is inactive.

### 7.2. Settings profile: configuring per environment

Repository policies can live in `settings.xml` by environment; example **minimal complete settings file** without credentials:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <profiles>
        <profile>
            <id>snapshot-development</id>
            <repositories>
                <repository>
                    <id>company-snapshots</id>
                    <url>https://artifacts.example.invalid/maven-snapshots</url>
                    <releases>
                        <enabled>false</enabled>
                    </releases>
                    <snapshots>
                        <enabled>true</enabled>
                        <updatePolicy>interval:10</updatePolicy>
                        <checksumPolicy>fail</checksumPolicy>
                    </snapshots>
                </repository>
            </repositories>
        </profile>
    </profiles>
    <activeProfiles>
        <activeProfile>snapshot-development</activeProfile>
    </activeProfiles>
</settings>
```

This file is a structural example only and **does not work with the `.invalid` domain**. In real environments, use official internal URLs and verify IDs and access permissions. Settings profiles support appropriate elements such as `repositories`, `pluginRepositories`, and `properties`, **not as a replacement for the entire build configuration of a POM**.

### 7.3. Credentials in settings separated from the POM

If a repository requires authentication, you might have:

```xml
<servers>
    <server>
        <id>company-snapshots</id>
        <username>${env.MAVEN_REPO_USER}</username>
        <password>${env.MAVEN_REPO_TOKEN}</password>
    </server>
</servers>
```

This is only **a `settings.xml` fragment**, not standalone XML. Environment variables must be supplied by CI's secret manager; never commit tokens or passwords to Git. `server id` must match **the actual repository ID being connected to or the mirror ID when a mirror is used**, not merely a server name from docs.

The `<servers>` section does not fix a repository's snapshot/release policy. It governs **how Maven authenticates on access**. On HTTP 401/403, changing `updatePolicy` will not resolve permissions.

## 8. Plugin repositories have their own releases/snapshots policies

Maven separates where it fetches **application dependencies** from where it fetches **build plugins**:

- `<repositories>`: where project dependencies are resolved.
- `<pluginRepositories>`: where Maven plugins and plugin artifacts are resolved per plugin resolution mechanisms.

If a team releases an internal Maven plugin at version `1.5-SNAPSHOT`, you may need to declare a snapshot policy for `pluginRepository`, not only `repository`.

Example **POM fragment**:

```xml
<pluginRepositories>
    <pluginRepository>
        <id>company-plugin-snapshots</id>
        <url>https://artifacts.example.invalid/maven-plugin-snapshots</url>
        <releases>
            <enabled>false</enabled>
        </releases>
        <snapshots>
            <enabled>true</enabled>
            <updatePolicy>daily</updatePolicy>
            <checksumPolicy>fail</checksumPolicy>
        </snapshots>
    </pluginRepository>
</pluginRepositories>
```

If Maven errors with `Plugin ... could not be resolved`, check `pluginRepository`, mirrors, metadata, and access permissions; do not just add a dependency repository for Java.

**Recommendation:** pin plugin versions for important builds. Using snapshot plugin versions continuously can cause build behavior to change even when the application POM does not change.

## 9. Mirrors and repository managers can produce results different from client policies

In many companies, Maven does not connect directly to Maven Central or snapshot servers, instead using a repository manager (Nexus, Artifactory, or an appropriate product). `settings.xml` may configure a mirror:

```xml
<mirrors>
    <mirror>
        <id>company-mirror</id>
        <mirrorOf>external:*</mirrorOf>
        <url>https://artifacts.example.invalid/maven-group</url>
    </mirror>
</mirrors>
```

Maven selects the matching mirror for a repository and connects to the mirror URL; some mirror rules funnel multiple repositories into a single endpoint. In that case:

- `enabled`/`updatePolicy` policies of the logical repositories and resolver details still matter when Maven decides how to resolve.
- The repository manager has its own **cache TTL, proxy policies, retention, and permissions**; the client checking fresh metadata does not mean the server has refreshed upstream.
- When using a mirror, credentials typically bind to the **mirror ID** to authenticate against the mirror endpoint.
- A mirror group not configured to proxy snapshots may lack snapshot artifacts even if the POM declares the snapshot repository properly.

**Do not treat `-U` as a switch bypassing every cache layer.** It can ask Maven to check for updates client-side, yet it cannot force a repository manager past upstream caches, create unpublished artifacts, or bypass server security policies.

To diagnose, examine **effective settings**, the original repository ID, the selected mirror, and responses from approved endpoints; never log passwords/tokens.

## 10. `-U`, `-o`, and caching: command-line effects

### 10.1. `-U` / `--update-snapshots`

```bash
mvn -U -B clean verify
```

`-U` asks Maven to **force checking for snapshot updates** and missing release cases per the corresponding Maven version's behavior. CLI docs typically describe it as forcing checks for updated snapshots/missing releases.

It **does NOT mean**:

- Re-downloading every existing release even if bytes have not changed.
- Changing versions declared in the POM to the latest version.
- Deleting the local repository.
- Bypassing mirrors or authentication permissions.
- Guaranteeing every build uses a new artifact if a proxy repository is stale, metadata has not updated, or the artifact cannot download.

For example, when using `billing-api:2.2-SNAPSHOT` and suspecting stale cached metadata, `mvn -U test` is a reasonable diagnostic step. If that does not change the result, inspect profiles/repositories/mirrors, metadata timestamps, and the actual published snapshot.

### 10.2. `-o` / `--offline`

```bash
mvn -o -B test
```

`-o` tells Maven to operate **offline**: do not check remotes; use artifacts/metadata already in the local repository that satisfy resolution. If dependencies/plugins are missing from the local repo, the build can fail.

This differs from `updatePolicy=never`:

| Situation | `updatePolicy=never` | `mvn -o` |
| --- | --- | --- |
| Required artifact not yet local | Can still download from remote when needed, depending on metadata/policy | Does not download from remote |
| Artifact already local | Avoids periodic update checks via policy | Uses local only |
| Need freshly deployed snapshot | May not update existing cache | Cannot check remote |
| Scope | Policy for one artifact type on a declared repository | Mode for the entire Maven invocation |

Do not conclude a project "needs no network" just because an offline build passes locally: the machine may simply have already cached every dependency and plugin.

### 10.3. Negative caching and `lastUpdated` files

When Maven previously failed to download an artifact/metadata, the local repository may record the failed attempt's status, often seen as `*.lastUpdated` files or Resolver cache tracking. Messages like `... was cached in the local repository, resolution will not be reattempted until the update interval ...` can relate to update check policies.

How to handle:

1. Verify **the artifact truly exists** on the remote and that the `enabled` policy allows that version type.
2. Check URL, mirror, DNS/TLS, proxy, credentials, and repository ID.
3. Once the cause is fixed and you need an immediate retry, run `-U` to ask Maven to re-check per its semantics.
4. If it still fails, inspect debug logs in a safe environment and check local repo state; do not arbitrarily wipe all of `~/.m2/repository` on a shared machine.
5. If clean verification is needed, use an **isolated local repository** instead of destroying the existing cache.

Intentional verification command:

```bash
mvn -B -Dmaven.repo.local=.m2-test-cache clean verify
```

This uses a local repository in `.m2-test-cache` relative to where Maven is invoked. Ensure the directory is ignored in Git, has sufficient disk space, and policy allows downloading dependencies from remotes. For multi-module projects or custom working directories, confirm the actual path.

## 11. Self-contained Java 17 example using a release dependency

This hands-on exercise uses **a real release dependency from a standard repository**, without relying on the `.invalid` servers in the configuration examples above. It verifies that when a POM has only fixed releases, building does not require enabling a separate snapshot repository.

### 11.1. Project structure

```text
repository-policy-demo/
├── pom.xml
└── src/
    ├── main/java/demo/policy/PolicyApp.java
    └── test/java/demo/policy/PolicyAppTest.java
```

Requires JDK 17+, a compatible Maven version, and access to an organization-approved repository to download dependencies/plugins the first time. If your environment uses an internal mirror, Maven may download via the mirror instead of directly from Maven Central.

### 11.2. Complete POM

File `repository-policy-demo/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>repository-policy-demo</artifactId>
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
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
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

No `<repositories>` are declared here because Maven's Super POM and appropriate settings already provide default repository resolution for released artifacts, usually Maven Central or a corporate mirror. All dependencies and plugins used are **releases with pinned versions**, making builds more reproducible than snapshots.

That does not mean every machine must connect directly to Central: CI's `settings.xml` may override the endpoint with a mirror. Verify actual organizational access permissions and download sources.

### 11.3. Production source code

File `repository-policy-demo/src/main/java/demo/policy/PolicyApp.java`:

```java
package demo.policy;

import org.apache.commons.lang3.StringUtils;

public final class PolicyApp {
    private PolicyApp() {
    }

    public static String message(String name) {
        if (StringUtils.isBlank(name)) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return "Repository policy: " + StringUtils.capitalize(name.trim());
    }

    public static void main(String[] args) {
        System.out.println(message("maven"));
    }
}
```

The code genuinely invokes the Commons Lang API, so `commons-lang3` is an actual compile/runtime dependency, not merely illustrative in the POM.

### 11.4. JUnit Jupiter unit tests

File `repository-policy-demo/src/test/java/demo/policy/PolicyAppTest.java`:

```java
package demo.policy;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PolicyAppTest {
    @Test
    void formatsText() {
        assertEquals("Repository policy: Maven",
                     PolicyApp.message(" maven "));
    }

    @Test
    void rejectsEmptyName() {
        assertThrows(IllegalArgumentException.class,
                     () -> PolicyApp.message("  "));
    }
}
```

Both tests use the JUnit Jupiter API; `test` scope keeps JUnit out of the production runtime classpath.

### 11.5. Build and run

Inside `repository-policy-demo`:

```bash
mvn -B clean test
mvn -B package
```

With the POM and code above, Surefire runs **2 tests, 0 failures, 0 errors** in builds where tests are not skipped (`package` may re-run tests). Exact Maven logs vary by environment version, so check `target/surefire-reports` to verify rather than fixing expectations on exact Maven stdout.

To run the Java class using a **real runtime classpath** on Linux/macOS, you must supply both the product classes and Commons Lang. Once the library is resolved, Maven Dependency Plugin can build the classpath:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.6.1:build-classpath -DincludeScope=runtime -Dmdep.outputFile=target/runtime.classpath
```

The file `target/runtime.classpath` holds paths to the dependency JARs selected by the plugin for runtime scope, **not automatically including `target/classes`**. On Linux/macOS you can run:

```bash
java -cp "target/classes:$(cat target/runtime.classpath)" demo.policy.PolicyApp
```

`$(cat ...)` is POSIX shell command substitution and cannot be used literally in Windows PowerShell. In PowerShell you can run:

```powershell
$deps = Get-Content -Raw target/runtime.classpath
java -cp "target\classes;$deps" demo.policy.PolicyApp
```

When the build and runtime classpath are right, the **stdout of the Java command alone** is:

```text
Repository policy: Maven
```

If you run `java -cp target/classes demo.policy.PolicyApp` without Commons Lang, the application may throw `NoClassDefFoundError`. That error is not caused by snapshots or `updatePolicy`, but by running Java outside Maven without supplying the required runtime JAR.

### 11.6. How to observe the effect of `updatePolicy` with snapshots?

The runnable POM above uses all releases; to test snapshot policies for real, you need an `*-SNAPSHOT` artifact **published** to an authorized snapshot repository with a valid POM and metadata.

Example of a dependency **that can only resolve once your organization deploys the corresponding artifact**:

```xml
<dependency>
    <groupId>edu.demo</groupId>
    <artifactId>billing-api</artifactId>
    <version>2.2-SNAPSHOT</version>
</dependency>
```

And a `company-snapshots` snapshot repository declared/enabled with the right policy. Practice:

1. Run the first build so Maven downloads snapshot #1.
2. Ensure the publisher deploys **snapshot #2** under the same base version and remote metadata has actually updated.
3. Re-run within the `interval:10` window; observe it may still use the cached snapshot.
4. Re-run after the interval expires or run `mvn -U test` to request a fresh check.
5. Compare the specific timestamped build resolved by Maven, its checksum, dependency tree, and tests; do not look only at the base version string in the POM.

**There is no fixed stdout** for this step: results depend on the real server, deploy timing, cache, policy, Maven version, and network. Do not fabricate a description claiming snapshot #2 was definitely downloaded if no matching artifact and metadata exist.

## 12. How to diagnose when Maven "does not see the new snapshot"

Follow this order to distinguish misconfiguration from caching:

1. **Confirm exact coordinates** `groupId:artifactId:version`; does the version end in `-SNAPSHOT`?
2. **Confirm the snapshot was published to the right remote repository**; check timestamp/build number metadata using repository manager tools within authorized access.
3. **Check repository policy**: is `<snapshots><enabled>true</enabled></snapshots>` effective for the needed repository?
4. **Check profiles**: which POM/settings profile holds the snapshot repository, and is that profile active in the running build?
5. **Check mirrors**: does `settings.xml` map the repository to another host; does the group repository actually include the upstream snapshot repo?
6. **Check `updatePolicy`**: is `daily`, `interval:10`, or `never` preventing an expected update check?
7. **Try `-U` in a controlled way**, not as a permanent workaround masking misconfiguration.
8. **Check offline settings**: is `-o` or `<offline>true</offline>` in settings blocking all remote requests?
9. **Check network/permission errors**: 401, 403, 404, DNS, proxy, TLS/CA, and cached failures.
10. **Compare on an isolated local repo** if permitted, to determine whether stale cache state is the cause.
11. **Re-run tests and inspect loaded artifacts** after picking up the new snapshot; the new snapshot may be incompatible with current code.

Useful Help Plugin tools:

```bash
mvn -B help:effective-settings
mvn -B help:active-profiles
mvn -B help:effective-pom
```

These help identify settings, profiles, and POM configuration used by Maven. When using `-X` to debug resolver or HTTP activity, logs may contain internal URLs or sensitive data. Never share unreviewed logs, and never print credentials.

## 13. Common errors and misconceptions

| Statement/symptom | Why is it inaccurate? | How to handle |
| --- | --- | --- |
| "`updatePolicy=always` re-downloads the JAR on every build." | Policy triggers update checks, not necessarily re-downloading bytes every time. | Compare metadata, timestamps, and local cache. |
| "`daily` means it checks automatically at 00:00." | Maven runs no background scheduler; it checks only during resolution when policy is due. | Run Maven when needed; explain check timing accurately. |
| "`interval:10` means 10 seconds." | The unit is **minutes**. | Use whole-minute values matching your needs. |
| "`never` forbids downloading missing artifacts." | It is not offline mode; missing artifacts can still download depending on metadata/policy. | Distinguish `never` from `mvn -o`. |
| "Releases don't change, so `releases updatePolicy=never` is always safe." | Release metadata can still change when newer versions appear. | Use immutable releases, explicit versions, and approved policies. |
| "`-U` upgrades all dependencies to latest." | It does not rewrite POM versions or pick latest regardless of coordinates. | Update/review versions separately; use `-U` to check snapshots/missing releases. |
| "Setting `<snapshots><enabled>false</enabled>` on one repo forbids snapshots across all repos." | Policy applies only to that repository; another repo/local cache may supply the artifact. | Inspect all effective repositories and mirrors. |
| "Adding `<repository>` is enough for Maven to find SNAPSHOT plugins." | Plugins use a separate `pluginRepositories` system. | Configure plugin repositories in the right scope. |
| "New snapshot metadata guarantees the JAR exists and downloads." | Server may miss the artifact, permissions, or have unsynced caches. | Verify metadata *and* artifact/HTTP responses. |
| "SNAPSHOT GAV didn't change, so builds are reproducible." | The same base version can resolve to a new timestamp/build. | Record specific artifacts or use releases for stable releases. |
| "`checksumPolicy=fail` guarantees complete safety." | Checksums verify integrity, not authentication, HTTPS, provenance, or dependency vetting. | Use TLS, trusted repositories, checksums, and supply chain policies. |
| "Maven downloads fine on my laptop, so CI will behave identically." | Local cache, settings, mirrors, profiles, or Maven/JDK may differ. | Verify on a clean agent with the same build command. |
| "404 cached means just delete all of `~/.m2/repository`." | Can break other projects' caches without fixing misconfiguration. | Check the error source, `-U`, then test with an isolated local repo. |

One easily overlooked cause: a release or snapshot version is already in the local repo **yet is not the version the organization expects** because it was previously installed manually with `mvn install` or fetched from a different repository. When tracing origin, inspect local metadata/repository origin and the release workflow—not just the folder name `~/.m2/repository/...`.

## 14. Choosing policies for development, CI, and release environments

There is no single optimal `updatePolicy` for every system. Decisions depend on **freshness requirements, reproducibility, repository load, and build duration**.

| Environment | Reasonable approach | Conditions for safe adoption |
| --- | --- | --- |
| Daily developer machines | Specific release versions; snapshots only for modules under active integration, `daily` or `interval:X` reasonable | Clear snapshot repository source, avoiding useless constant re-downloads |
| CI checking development branches | Can enable snapshots and use `-U` when immediate upstream changes are needed | Managed cache, real tests executed, logs recording resolved artifacts |
| Product release CI | Prefer immutable releases and fixed versions for dependencies/plugins | No hidden snapshot dependencies, checksum verification, manifest/SBOM saved |
| Offline builds | Use `-o` after preparing full cache from trusted sources | Do not expect to fetch new metadata/artifacts |
| Internal repository | Separate release/snapshot policies, block release overwrites, snapshot retention | Documented proxy/mirror, deploy permissions, snapshot cleanup, and cache TTL |

### 14.1. CI example for releases

In a project with a managed Maven Wrapper version and valid repositories:

```bash
./mvnw -B -ntp clean verify
```

This command omits `-U` because release builds should rely on explicit dependency/plugin versions. However, omitting `-U` **does not automatically guarantee reproducibility** if the POM has snapshots, version ranges, unpinned plugin versions, repositories allowing overwrites, or changing toolchains.

To verify build quality, inspect real test reports, dependency graphs, and artifact manifests. Use `-ntp` only on supported Maven/Wrapper versions approved by your organization.

### 14.2. CI example for snapshot integration branches

```bash
./mvnw -B -ntp -U clean verify
```

If the project has snapshot dependencies needing immediate updates, `-U` asks Maven to check snapshots under the run's override policy. Still inspect which timestamped artifact actually resolved and the test outcomes: two runs can pick two different snapshots and introduce regressions.

### 14.3. Reproducibility protection checklist

- [ ] Dependency and plugin versions are explicitly managed/pinned for product builds.
- [ ] Release repositories enforce **no overwriting already-published versions**.
- [ ] Snapshots are enabled only in intentional profiles/repositories.
- [ ] `updatePolicy` reflects integration cadence and acceptable repository load.
- [ ] Maven Wrapper/JDK/toolchain and effective POM are recorded.
- [ ] Mirrors/repository managers have clear cache rules and permissions.
- [ ] Checksum policy, TLS, and artifact source controls meet organizational requirements.
- [ ] Builds on clean environments resolve dependencies/plugins from permitted repositories.
- [ ] CI runs meaningful tests, not just JAR packaging.
- [ ] If snapshots are used, record timestamps/builds/SHAs or artifact manifests needed for traceability.

## 15. Summary: three questions before adjusting policy

Before changing `releases`, `snapshots`, or `updatePolicy`, answer:

**1. Is Maven allowed to use this repository for the needed artifact type?** Check `<releases><enabled>...` and `<snapshots><enabled>...`.

**2. If allowed, when does Maven attempt an update check?** Check `updatePolicy=always/daily/interval:X/never`, local cache state, and whether `-U` or `-o` is active.

**3. Which artifacts does the server actually provide?** Check `maven-metadata.xml`, snapshot mappings, mirrors/repository managers, permissions, and actual download responses. Client policy does not substitute for server metadata or contents.

**Remember:** a **release** should be an immutable published artifact; a **snapshot** is a version whose contents can change across deployments; **`updatePolicy`** tunes how often updates are checked **during Maven resolution**, rather than scheduling new builds or guaranteeing fresh bytes are downloaded. A reliable Maven setup combines repository policy, metadata, caching, testing, version pinning, and a controlled release process.

### Official documentation

- [Apache Maven — POM Reference: Repositories, releases, snapshots](https://maven.apache.org/pom.html)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — Maven Metadata](https://maven.apache.org/repositories/metadata.html)
- [Apache Maven — Guide to Multiple Repositories](https://maven.apache.org/guides/mini/guide-multiple-repositories.html)
- [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html)
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Configuring Apache Maven](https://maven.apache.org/configure.html)
