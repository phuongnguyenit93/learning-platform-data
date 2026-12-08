# SNAPSHOT, Maven Metadata, and Timestamped Artifacts

## 1. What is a SNAPSHOT and why do you need to understand metadata?

Maven identifies an artifact using the standard coordinates **groupId:artifactId:version**, plus packaging/type and classifier when needed. For example, `org.example.learning:snapshot-library:1.0-SNAPSHOT` is a library under active development. The **`-SNAPSHOT`** suffix has special semantics: the same base version can be built and deployed multiple times, and consumers can receive **newer contents** when Maven checks the snapshot repository.

Key points:

- **Base version:** `1.0-SNAPSHOT` is the coordinate typically declared in the producer's and consumer's `pom.xml`.
- **Timestamped snapshot version:** When uploading a SNAPSHOT to a remote repository under the standard unique snapshot mechanism, Maven replaces `SNAPSHOT` with a UTC timestamp and a build number, such as `1.0-20261110.143025-3`.
- **Timestamped artifact:** The JAR may be stored on the remote as `snapshot-library-1.0-20261110.143025-3.jar`, while the repository directory still carries the base version `1.0-SNAPSHOT`.
- **`maven-metadata.xml`:** repository metadata helps Maven map **`1.0-SNAPSHOT` → the currently published timestamped build** for each artifact extension/classifier.
- **Local repository:** `mvn install` and artifacts cached from a remote **do not necessarily share the same naming convention** on disk. Locally built/installed copies usually use the base version, whereas copies cached from a remote may use the timestamped filename.
- **Reproducibility:** `1.0-SNAPSHOT` is a **moving target**. Two resolutions at different times can pick up different bytecode even though the consumer POM has not changed.

SNAPSHOTs are convenient for **testing and continuous integration**; **RELEASEs** like `1.0.0` are better suited for releases requiring stable identification. A timestamped name does not imply a Git commit, nor is every timestamp the time the code was committed.

Objectives of this lesson: understand snapshot resolution/deployment mechanics, metadata location and contents, differences between local/remote repositories, how to control updates, and how to troubleshoot when CI or another machine receives the wrong version.

## 2. From `1.0-SNAPSHOT` to a timestamped artifact: an intuitive example

Suppose a library has:

~~~xml
<groupId>org.example.learning</groupId>
<artifactId>snapshot-library</artifactId>
<version>1.0-SNAPSHOT</version>
<packaging>jar</packaging>
~~~

On deploy, Maven can produce a unique snapshot with a transformed version:

~~~text
Producer POM:
  org.example.learning:snapshot-library:1.0-SNAPSHOT
                          |
                    mvn deploy
                          |
                          v
Remote snapshot repository:
  org/example/learning/snapshot-library/1.0-SNAPSHOT/
    snapshot-library-1.0-20261110.143025-3.jar
    snapshot-library-1.0-20261110.143025-3.pom
    maven-metadata.xml
    ... checksums and attached artifacts if any
~~~

Reading the timestamp version:

~~~text
1.0-20261110.143025-3
 |  |       |     |
 |  |       |     +-- buildNumber = 3
 |  |       +-------- HHmmss = 14:30:25 (UTC)
 |  +---------------- yyyyMMdd = 2026-11-10 (UTC)
 +------------------- version prefix = 1.0
~~~

**All dates, times, and build numbers throughout this lesson are illustrative examples**, not details from a real repository. In default Maven remote snapshots, the timestamp is in **UTC** formatted as `yyyyMMdd.HHmmss`; the build number is a monotonically increasing sequence tied to snapshot deployments of that base version in that repository. It is **not** a JDK version, Git commit number, global CI run count, or version `1.0.3`.

**Crucial point:** Consumers still normally declare `<version>1.0-SNAPSHOT</version>`. Maven reads metadata to know which **actual version** JAR/POM file to fetch. Consumers do not need to edit their POM after every producer deploy.

## 3. Distinguishing `baseVersion`, `version`, and storage directory

In Maven Resolver, the term **baseVersion** typically refers to the logical coordinate version ending in `-SNAPSHOT`, such as `1.0-SNAPSHOT`. A **resolved snapshot version** can be the timestamped build `1.0-20261110.143025-3`.

Comparison table:

| Component | Example value | Role |
| --- | --- | --- |
| Version declared in producer `pom.xml` | `1.0-SNAPSHOT` | Logical version of the artifact under development. |
| Version typically declared by consumer | `1.0-SNAPSHOT` | Requests the current snapshot per repository/update policy rules. |
| Remote directory of the base version | `.../snapshot-library/1.0-SNAPSHOT/` | Stores metadata and snapshot builds for that base version. |
| Filename of a deployed remote JAR | `snapshot-library-1.0-20261110.143025-3.jar` | Specific bytecode build stored on the repository. |
| Corresponding remote POM filename | `snapshot-library-1.0-20261110.143025-3.pom` | Artifact descriptor of the corresponding deployment. |
| Version-level metadata | `maven-metadata.xml` | Maps logical SNAPSHOT to the latest timestamped artifact per extension/classifier. |
| `mvn install` copy in local repository | Usually `snapshot-library-1.0-SNAPSHOT.jar` | Locally built and installed copy, using `baseVersion`. |
| Cached copy downloaded from remote | May carry timestamped filename | Depends on Maven Resolver and local repository organization. |

Do not write code/scripts assuming every machine always has the path `~/.m2/repository/.../artifact-1.0-SNAPSHOT.jar`. The Maven local repository is a **cache and store for locally installed artifacts**; its layout can vary with Resolver, split repository configuration, and artifact origin. Let Maven resolve coordinates via APIs/tools or purposeful goals instead of concatenating local repository paths in scripts.

Likewise, do not infer that "a file has a timestamp" means the artifact was published as a **RELEASE**. A timestamped snapshot still falls under snapshot policies and can be rejected by release/version validation tools as a SNAPSHOT.

## 4. `maven-metadata.xml` has three levels: group, artifact, and version

Maven repositories store multiple metadata forms for different purposes. According to the **G/A/V** classification in Apache Maven documentation:

| Metadata level | Location in Maven layout | Primary purpose |
| --- | --- | --- |
| **G (`groupId`)** | `org/example/learning/maven-metadata.xml` | Maps **plugin prefix → `artifactId`** for relevant Maven plugins. Not where library snapshot timestamps live. |
| **A (`artifactId`)** | `org/example/learning/snapshot-library/maven-metadata.xml` | Lists/discovers artifact versions (both releases and snapshots depending on repo): `latest`, `release`, `versions`, `lastUpdated`. |
| **V (`version`/`baseVersion`)** | `org/example/learning/snapshot-library/1.0-SNAPSHOT/maven-metadata.xml` | Maps SNAPSHOT `baseVersion` to timestamped artifacts, including `snapshot` and `snapshotVersions`. |

For this topic, **V-level metadata is the most important**. Maven needs it to resolve `1.0-SNAPSHOT` to deployed JAR/POM files.

**Do not confuse these two metadata sections:**

- `<versioning><versions>...` at the **A level** tells which **logical versions** the repository knows about, e.g. `1.0-SNAPSHOT`, `1.0.0`, `1.1-SNAPSHOT`.
- `<versioning><snapshotVersions>...` at the **V level** tells which timestamped version **the latest file for each extension/classifier** of a `1.0-SNAPSHOT` baseVersion points to.

Metadata **is not an artifact declared directly via `groupId:artifactId:version`**; Maven operates on it to discover and resolve artifacts. Repository managers may serve/merge metadata via their own mechanisms; never edit it directly on the server.

## 5. Reading a sample version-level `maven-metadata.xml` file

Suppose the producer deployed `1.0-SNAPSHOT` at 14:30:25 UTC on 2026-11-10 and it was assigned sequence 3. Remote metadata might look like:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<metadata>
    <groupId>org.example.learning</groupId>
    <artifactId>snapshot-library</artifactId>
    <version>1.0-SNAPSHOT</version>
    <versioning>
        <snapshot>
            <timestamp>20261110.143025</timestamp>
            <buildNumber>3</buildNumber>
        </snapshot>
        <lastUpdated>20261110143025</lastUpdated>
        <snapshotVersions>
            <snapshotVersion>
                <extension>jar</extension>
                <value>1.0-20261110.143025-3</value>
                <updated>20261110143025</updated>
            </snapshotVersion>
            <snapshotVersion>
                <extension>pom</extension>
                <value>1.0-20261110.143025-3</value>
                <updated>20261110143025</updated>
            </snapshotVersion>
        </snapshotVersions>
    </versioning>
</metadata>
~~~

This is **illustrative metadata**, not downloaded from a real server. Understand the elements:

- `groupId`, `artifactId`, and `version`: coordinates described by the metadata; `version` remains **baseVersion `1.0-SNAPSHOT`**.
- `<snapshot><timestamp>`: snapshot deployment time represented in UTC, formatted as `yyyyMMdd.HHmmss`.
- `<snapshot><buildNumber>`: build number incremented by the deployment metadata mechanism, e.g. `3`.
- `<lastUpdated>` and `<snapshotVersion><updated>`: metadata update timestamp, formatted as `yyyyMMddHHmmss`, **without a dot**.
- `snapshotVersions/snapshotVersion/extension`: groups artifacts by extension, such as `jar` or `pom`.
- `snapshotVersions/snapshotVersion/classifier`: if present, distinguishes attached artifacts such as `sources`, `javadoc`, `tests`.
- `snapshotVersions/snapshotVersion/value`: **resolved timestamped version**, used to construct the corresponding filename.

When an artifact has the `sources` classifier, metadata may additionally include:

~~~xml
<snapshotVersion>
    <classifier>sources</classifier>
    <extension>jar</extension>
    <value>1.0-20261110.143025-3</value>
    <updated>20261110143025</updated>
</snapshotVersion>
~~~

The corresponding filename is usually:

~~~text
snapshot-library-1.0-20261110.143025-3-sources.jar
~~~

**Metadata is not automatically a complete history of every past deployment.** V-level `snapshotVersions` describes the latest snapshot mapping **for each extension/classifier pair**; the server may still retain older timestamped files or may have purged them per retention policy. Do not count `snapshotVersion` entries to tally total deployments.

Furthermore, in a repo with a mid-flight failed upload, entries for `jar`, `pom`, and `sources.jar` may be out of sync or missing. Investigation must inspect metadata from the **right repository** as well as the actual files, rather than inferring solely from `timestamp`/`buildNumber`.

## 6. Role of Maven metadata when a consumer resolves a SNAPSHOT

Suppose `consumer/pom.xml` contains:

~~~xml
<dependency>
    <groupId>org.example.learning</groupId>
    <artifactId>snapshot-library</artifactId>
    <version>1.0-SNAPSHOT</version>
</dependency>
~~~

When Maven needs the dependency, the general process is:

~~~text
Consumer needs:
  org.example.learning:snapshot-library:1.0-SNAPSHOT
                     |
                     v
Identify repositories with snapshots enabled
                     |
                     v
Read or use cached V-level maven-metadata.xml
                     |
                     v
Look up snapshotVersions (jar, empty classifier)
                     |
                     v
Resolved: 1.0-20261110.143025-3
                     |
                     v
Download valid timestamped POM/JAR and POM's dependencies
                     |
                     v
Place artifact on compile/test/runtime classpath by scope
~~~

The remote path layout may look like:

~~~text
https://repository.example.invalid/maven-snapshots/
  org/example/learning/snapshot-library/1.0-SNAPSHOT/
    maven-metadata.xml
    snapshot-library-1.0-20261110.143025-3.pom
    snapshot-library-1.0-20261110.143025-3.jar
~~~

The `example.invalid` URL is only to illustrate the path; **it is not a live server for downloading artifacts**. A repository manager may display UI/download URLs different from physical storage layout; inspect the Maven repository endpoint rather than inferring from a file manager.

Because the `SNAPSHOT → timestamped version` mapping can change after a new deploy, the same consumer POM can fetch a different JAR on the next build. **That is why a SNAPSHOT is not strictly reproducible using only a `1.0-SNAPSHOT` string in the POM.**

## 7. SNAPSHOT vs. RELEASE: how stability differs

| Criterion | `1.0-SNAPSHOT` | `1.0.0` (RELEASE) |
| --- | --- | --- |
| Purpose | Integrating/testing in-progress versions. | Stably identified released artifact. |
| Can deploy multiple times under the same logical version? | Yes, typically each remote deploy creates a new timestamped build if the repo supports it. | Should be immutable; repository managers normally block release redeploys by policy. |
| Remote filename | Typically includes timestamp + buildNumber. | Typically keeps plain version like `artifact-1.0.0.jar`. |
| Version-level metadata | Snapshot V-level metadata used for timestamp mapping. | Does not use V-level snapshot metadata by the same mechanism. |
| Resolver updates | Can check for newer builds per `updatePolicy` and `-U`. | Not a moving target in the same way; fixed release versions must remain immutable. |
| Use in release pipelines | Should be avoided for artifacts needing reproducibility/certification. | Prefer tested release versions with appropriate checksums/provenance. |

**A timestamped SNAPSHOT does not automatically become a RELEASE.** The resolved coordinates still belong to a snapshot version, so build promotion/release tooling may reject a project still depending on a SNAPSHOT—even if you write the timestamped version string in the dependency.

**RELEASE does not mean unconditionally safe** if a repository permits artifact overwrites, uses version ranges, or builds without pinned plugins/JDK. Still, a release repository with an **immutable artifacts** policy enables far more reliable reproducibility and traceability than `-SNAPSHOT`.

## 8. `mvn install`, `deploy`, and snapshot repositories: distinct actions

These three commands serve different purposes:

~~~bash
mvn -B -ntp clean package
mvn -B -ntp clean install
mvn -B -ntp clean deploy
~~~

- `package`: creates JAR/POM outputs inside `target/` (and related plugin artifacts).
- `install`: executes phases up to `install` and places the artifact into the **local Maven repository** of the current machine. It **does not upload** to other machines.
- `deploy`: executes phases up to `deploy`, using Maven Deploy Plugin to **upload to the configured remote repository**; normally requires write permissions, a valid endpoint, and credentials if the repository is protected.

For the same project version `1.0-SNAPSHOT`:

~~~text
mvn install:
  local Maven repository
  .../snapshot-library/1.0-SNAPSHOT/
      snapshot-library-1.0-SNAPSHOT.jar   (typically local install)
      snapshot-library-1.0-SNAPSHOT.pom

mvn deploy:
  remote snapshot repository
  .../snapshot-library/1.0-SNAPSHOT/
      snapshot-library-1.0-20261110.143025-3.jar
      snapshot-library-1.0-20261110.143025-3.pom
      maven-metadata.xml
~~~

The path listing is **illustrative of the common layout**; there is no guarantee every resolver version/local repository setting places files identically. Official Maven Resolver distinguishes locally installed (base version) from remotely cached timestamped snapshots.

If person A runs `mvn install` on their laptop, person B **does not automatically receive** that JAR. To share across developers/CI, deploy to a snapshot remote that consumers have read access to and are configured to resolve from.

## 9. Configuring `distributionManagement` to deploy SNAPSHOTs

Typically the producer POM contains `distributionManagement`:

~~~xml
<distributionManagement>
    <repository>
        <id>training-releases</id>
        <url>https://repository.example.invalid/maven-releases</url>
    </repository>
    <snapshotRepository>
        <id>training-snapshots</id>
        <url>https://repository.example.invalid/maven-snapshots</url>
    </snapshotRepository>
</distributionManagement>
~~~

This is a **fragment inside `<project>`**, using the `example.invalid` URL as an illustrative placeholder, **not an endpoint you can actually deploy to**. In real systems, use the URL provided by the repository operations team.

- `<repository>` in `distributionManagement` is where **releases** are deployed.
- `<snapshotRepository>` is where **snapshots** are deployed when configured.
- `<id>` binds to the matching `<server><id>` in Maven's `settings.xml` when authentication is required.
- **Never put passwords/tokens in a committed POM**. Use settings/secret managers or organization-approved auth mechanisms.
- If `snapshotRepository` is omitted, Deploy Plugin may fall back to `repository` per deployment rules; however, the target server may reject SNAPSHOTs. Keep release/snapshot repositories explicitly separate.

Example credentials structure **illustrating only the ID**:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <servers>
        <server>
            <id>training-snapshots</id>
        </server>
    </servers>
</settings>
~~~

The file above shows only the **ID-matching mechanism**, contains no real auth, and **is insufficient to access an authenticated repository**. Maven reads user settings typically from `~/.m2/settings.xml` (on Windows inside the user's directory) or settings provided by CI. Never store secrets directly in lessons, POMs, or logs.

With a validly configured repository, the command:

~~~bash
mvn -B -ntp clean deploy
~~~

can create a remote timestamped snapshot and update metadata. **Do not run this deploy command against a real repository without release authorization/assignment**, as deploy writes new artifacts to the server; the exercises below use local install for safe practice.

Some repository managers have retention/cleanup or staged deployments. A new artifact might upload successfully while metadata/indexes do not sync immediately due to server policies or intermediate caches; resolve by inspecting logs and the actual server rather than editing metadata manually.

## 10. Consumers must configure a repository supporting SNAPSHOTs

If a consumer depends on `1.0-SNAPSHOT` from a private remote repository, the dependency declaration alone **is not enough** if Maven does not know the repository or snapshots are disabled.

Example **consumer** POM fragment:

~~~xml
<repositories>
    <repository>
        <id>training-snapshots</id>
        <url>https://repository.example.invalid/maven-snapshots</url>
        <releases>
            <enabled>false</enabled>
        </releases>
        <snapshots>
            <enabled>true</enabled>
            <updatePolicy>daily</updatePolicy>
        </snapshots>
    </repository>
</repositories>
~~~

This template is specifically for **reading artifacts**, distinct from `distributionManagement` used when **deploying artifacts**:

| Configuration | Role |
| --- | --- |
| `repositories/repository` | Defines where Maven **downloads** project dependencies. |
| `pluginRepositories/pluginRepository` | Defines where Maven **downloads Maven plugins** when needed. |
| `distributionManagement/snapshotRepository` | Defines where Maven **uploads** SNAPSHOTs on deploy. |
| `settings.xml/servers/server` | Authenticates based on the matching repository/server `id`. |
| `settings.xml/mirrors` | Can redirect requests through a repository manager/mirror; inspect actual config. |

Do not assume Maven Central is a place to publish internal snapshots; Maven Central primarily serves releases and is not your project's remote SNAPSHOT repository.

If a repository URL is shared within an organization, configure repositories/mirrors in `settings.xml` or a parent/company build setup instead of copying URLs into every POM. Avoid adding arbitrary external repositories; doing so affects **dependency trust sources** and supply-chain policies.

## 11. `updatePolicy`, `-U`, caching, and why a build misses a new SNAPSHOT

A remote snapshot is a moving target, yet Maven does not necessarily hit the network on every build. Repository policies govern the check cadence.

Inside `<repository><snapshots>`, you can set:

~~~xml
<snapshots>
    <enabled>true</enabled>
    <updatePolicy>daily</updatePolicy>
    <checksumPolicy>fail</checksumPolicy>
</snapshots>
~~~

Common `updatePolicy` values:

| Value | Meaning |
| --- | --- |
| `always` | Attempts to check the remote for updates whenever appropriate. |
| `daily` | Checks for updates on a daily interval, which is the common default. |
| `interval:30` | Re-checks after roughly 30 minutes since the previous applicable check. |
| `never` | Does not proactively refresh remote snapshots if a valid copy exists locally (per policy/resolver). |

Distinguish **"checking whether a newer build exists"** from **"always re-downloading the JAR"**. Maven can consult metadata/cache and download only when the resolved version changes; proxies/repository managers add their own cache layer too.

Useful CLI option for Maven 3:

~~~bash
mvn -U -B -ntp clean verify
~~~

`-U` asks Maven to **force checking for newer SNAPSHOTs** from remotes (and depending on Maven version, can update missing-artifact metadata/policies). It cannot fix broken repo URLs, credentials, DNS, server policies, or binary compatibility. If remote metadata still points to the old build, running `-U` will not conjure a newer snapshot into existence.

Conversely:

~~~bash
mvn -o -B -ntp clean verify
~~~

`-o` is **offline** mode: Maven uses only suitable artifacts, plugins, and metadata already present in the local repository; it cannot detect a newly deployed SNAPSHOT from the server during an offline run.

Common scenarios:

1. **Producer only ran `install`:** the new build sits on the producer's machine; others do not have it. Fix by deploying to a remote or sharing via standard artifact workflows.
2. **Producer deployed remotely, yet consumer has not refreshed metadata:** try `-U` once the right repository and read permissions are in place.
3. **Consumer uses a different mirror:** the metadata the consumer sees may not yet match the repository where the producer deployed.
4. **Repository server purged the timestamped build:** metadata/cached metadata may point to a gone file; inspect the repository manager and retention policies.
5. **Local cache contains a locally installed copy:** Maven may pick the local artifact instead of the remote version you expect; debug by distinguishing locally installed vs. remotely cached.
6. **Consumer is offline:** cannot fetch new timestamped builds. This is expected, not a Maven metadata bug.

Do not delete all of `~/.m2/repository` to fix every error; doing so destroys caches, slows builds, and can cause new errors offline. Investigate exact coordinates and repositories first.

## 12. Runnable Java 17 example: a SNAPSHOT producer and a consumer

This example illustrates **safe local SNAPSHOT development**: running `mvn install` locally and building a consumer referencing version `1.0-SNAPSHOT`. No remote repository is required to complete the practice. Afterward, we explain clearly what **changes** when moving to remote deploys.

Create **two standalone projects** in sibling directories:

~~~text
snapshot-practice/
├── snapshot-library/
│   ├── pom.xml
│   └── src/main/java/org/example/snapshot/Greeting.java
└── snapshot-consumer/
    ├── pom.xml
    └── src/main/java/org/example/consumer/Main.java
~~~

Requirements: JDK 17+, a compatible Maven 3.9.x, and ability to download required Maven plugins if not yet cached in the local repository. The `org.example.learning` coordinates are local examples, **not claimed to exist on Maven Central**.

### 12.1. Producer POM: `snapshot-library/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.example.learning</groupId>
    <artifactId>snapshot-library</artifactId>
    <version>1.0-SNAPSHOT</version>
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
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-install-plugin</artifactId>
                <version>3.1.3</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

This is a complete POM **without `distributionManagement`**, since the practice does not deploy remotely. `maven.compiler.release=17` compiles cleanly for Java 17 when supported by the JDK.

### 12.2. Producer Java source

File `snapshot-library/src/main/java/org/example/snapshot/Greeting.java`:

~~~java
package org.example.snapshot;

public final class Greeting {
    private Greeting() {
    }

    public static String message() {
        return "Hello from SNAPSHOT v1";
    }
}
~~~

The code uses only the Java standard library; there are no external dependencies.

### 12.3. Consumer POM: `snapshot-consumer/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.example.learning</groupId>
    <artifactId>snapshot-consumer</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.example.learning</groupId>
            <artifactId>snapshot-library</artifactId>
            <version>1.0-SNAPSHOT</version>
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
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The consumer intentionally uses the **SNAPSHOT version** of the producer. For local practice, no remote `<repositories>` are needed because the producer will be installed into the same local Maven repository.

### 12.4. Consumer Java source

File `snapshot-consumer/src/main/java/org/example/consumer/Main.java`:

~~~java
package org.example.consumer;

import org.example.snapshot.Greeting;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeting.message());
    }
}
~~~

The consumer directly imports `Greeting` from the producer artifact, so the dependency was declared in `snapshot-consumer/pom.xml`.

### 12.5. Build locally without needing a separate remote repository

In the first terminal, enter `snapshot-practice/snapshot-library`:

~~~bash
mvn -B -ntp clean install
~~~

Maven builds the JAR and installs `snapshot-library:1.0-SNAPSHOT` into the local repository. There is no timestamped remote deployment because **`deploy` was not run**.

Next, enter `snapshot-practice/snapshot-consumer`:

~~~bash
mvn -B -ntp clean package
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:copy-dependencies -DincludeScope=runtime -DoutputDirectory=target/dependency
java -cp "target/classes:target/dependency/*" org.example.consumer.Main
~~~

The lines above are for **Bash/Zsh** on Linux/macOS. On **Windows PowerShell/CMD**, use the corresponding Java run command:

~~~text
java -cp "target\classes;target\dependency\*" org.example.consumer.Main
~~~

**Exact stdout of the `java` command alone**:

~~~text
Hello from SNAPSHOT v1
~~~

Do not mix app stdout with `mvn` logs; Maven may print many lines from Compiler/Resources/JAR/Install plugins and first-time plugin downloads.

### 12.6. Demonstrating that SNAPSHOT is an updatable name

Edit **exactly one line** in producer `Greeting.java`:

~~~java
return "Hello from SNAPSHOT v2";
~~~

This is a **replacement line inside the `message()` method**, not a separate standalone Java class to copy.

Inside the producer directory:

~~~bash
mvn -B -ntp clean install
~~~

Then switch back to the consumer and rebuild/copy again:

~~~bash
mvn -B -ntp clean package
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:copy-dependencies -DincludeScope=runtime -DoutputDirectory=target/dependency
java -cp "target/classes:target/dependency/*" org.example.consumer.Main
~~~

Stdout of the `java` command alone once copying the new dependency succeeds:

~~~text
Hello from SNAPSHOT v2
~~~

Both times the consumer declared `1.0-SNAPSHOT`, yet the binary in the local repository was reinstalled. **This illustrates changing contents under the same `baseVersion`**, not a timestamped deploy demo. Timestamped filenames and V-level remote metadata appear only in the deploy scenarios from sections 2–6.

On a different consumer machine, having the producer merely run `install` will **not deliver v2 to that consumer**. The producer must push to an appropriate remote repository, and the consumer then checks remote metadata per repository policy.

## 13. Extending the demo to timestamped remote deploys: conceptual steps

Once comfortable with the local exercise, you can build a remote snapshot workflow on an **organization-controlled** repository manager:

1. Producer has POM version `1.0-SNAPSHOT`.
2. Producer POM or parent declares `distributionManagement/snapshotRepository` pointing to the assigned endpoint.
3. CI configures `settings.xml` with a matching `server/id` and dedicated upload permissions.
4. Run `mvn clean verify` on the right JDK/Maven; run unit/integration tests.
5. In an authorized publish job, run `mvn deploy`. Maven Deploy Plugin fetches needed remote metadata, computes timestamp/buildNumber, and uploads POM/JAR/attached artifacts plus updated metadata.
6. In the repository manager, observe the `1.0-SNAPSHOT` folder with timestamped version files; do not infer filenames solely from local `target` output.
7. Consumer declares `1.0-SNAPSHOT` and has a repository with **snapshots enabled**.
8. Consumer runs per update policy or `mvn -U ...` when checking for new builds.
9. Compare resolved artifact version/checksum and run consumer tests, rather than reading only the logical version in the POM.

For release CI, establish a separate **promote-to-release-version step** after testing, instead of treating a timestamped snapshot name as an official release. Publishing a new release artifact requires corresponding approval/security workflows and repository policies.

**Do not run `mvn deploy` from this section with the `example.invalid` URL**: that URL is illustrative and does not exist. Do not modify or upload to a company repository without confirmed permissions and a real endpoint.

## 14. Snapshot attached artifacts: sources, javadoc, and classifiers

A Maven project can attach artifacts besides the main JAR, for example:

~~~text
Main JAR:      snapshot-library-1.0-20261110.143025-3.jar
POM:           snapshot-library-1.0-20261110.143025-3.pom
Sources JAR:   snapshot-library-1.0-20261110.143025-3-sources.jar
Javadoc JAR:   snapshot-library-1.0-20261110.143025-3-javadoc.jar
Tests JAR:     snapshot-library-1.0-20261110.143025-3-tests.jar
~~~

Only artifacts actually created and attached by corresponding Maven plugins get deployed; not every SNAPSHOT automatically includes sources/javadoc/tests JARs.

`snapshotVersions` metadata can record a separate entry for **each extension/classifier pair**, for example:

| Extension | Classifier | Meaning |
| --- | --- | --- |
| `jar` | empty | Main JAR. |
| `pom` | empty | POM artifact. |
| `jar` | `sources` | Sources JAR. |
| `jar` | `javadoc` | Javadoc JAR. |
| `jar` | `tests` | JAR containing test classes if configured to generate. |

If a consumer requests `classifier=sources` and metadata lacks a matching entry, it may fail to download the sources JAR even though the main JAR resolves fine. Check **classifier, extension, metadata, and uploaded files**, not just `snapshot.timestamp`.

When a build creates multiple attached artifacts within one deployment session, Maven usually uses the session's timestamp for consistent mapping, yet final metadata can end up with different entries if attached artifacts were updated separately in different deploys. Never assume buildNumber alone implies every classifier file exists.

## 15. Inspecting repository metadata properly

Where to inspect for coordinates `org.example.learning:snapshot-library:1.0-SNAPSHOT`:

~~~text
Remote (conceptual):
  /org/example/learning/snapshot-library/
    maven-metadata.xml                        # A level
    /1.0-SNAPSHOT/
      maven-metadata.xml                      # V level
      snapshot-library-1.0-<timestamp>-<n>.jar
      snapshot-library-1.0-<timestamp>-<n>.pom

Local repository (commonly seen representation):
  ~/.m2/repository/org/example/learning/snapshot-library/1.0-SNAPSHOT/
    maven-metadata-<repository-id>.xml        # cached metadata from remote
    maven-metadata-local.xml                  # local/install metadata if any
    *.jar, *.pom                              # exact names vary by origin/caching
~~~

**Do not hardcode the pattern above as absolute paths in production programs.** Use Maven/Resolver APIs or official plugins to resolve. `-Dmaven.repo.local=...` can change the local repository, and CI environments often use different caches.

To diagnose why a snapshot is not updating, record:

- Exact `groupId`/`artifactId`/`baseVersion`.
- Repository ID and URL actually used by Maven (is a mirror active?).
- `snapshots/enabled` and `updatePolicy` settings.
- V-level metadata of that repository, especially `snapshotVersions` for the needed extension/classifier.
- Resolved JAR/POM filename/checksum; does the file actually exist on the server?
- Whether a local cache or locally installed copy shares the `baseVersion` and is being picked.
- Maven/JDK/plugin versions and build log timestamps (without secrets).

Do not inspect a metadata file from a **different** repository to explain a dependency currently being resolved from a mirror/virtual repository; proxies may hold stale caches or merged metadata from multiple sources.

## 16. Common errors and troubleshooting

| Symptom | Common cause | Appropriate action |
| --- | --- | --- |
| Consumer uses `1.0-SNAPSHOT` yet cannot download it. | Snapshot repository not configured or snapshots disabled. | Check `repositories`, `settings.xml`, mirrors, `enabled`, and endpoints. |
| Machine A has the new build while machine B uses the old one. | A only ran local `install`, not remote `deploy`. | Deploy via authorized pipeline or official artifact sharing. |
| Deployed already, yet consumer still gets previous build. | Metadata cache/update policy or proxy has not refreshed. | Inspect `maven-metadata.xml` of the active repo; try `-U` when appropriate. |
| `mvn -U` still does not see the new snapshot. | Wrong repository, server lacks new build, permissions/metadata error, stale CI mirror. | Compare URL/ID, remote metadata, credentials, and resolved filename. |
| `-o` does not download the new build. | Offline mode does not access remotes. | Run online when updates are needed and ensure repository availability. |
| Repo has timestamped JAR, yet Maven fails to resolve POM. | Missing POM upload, wrong metadata for `pom`, deploy/retention error. | Check both `jar` and `pom` `snapshotVersions` and actual files. |
| Metadata points to a deleted JAR. | Cleanup/retention out of sync with metadata or stale proxy cache. | Investigate repository manager; do not edit metadata manually. |
| Assuming `buildNumber=3` means CI build #3. | Confusing snapshot metadata counter with CI pipeline number. | Record Git SHA/CI run ID in separate build provenance. |
| Multiple timestamped files exist, yet only one `snapshotVersion` jar. | Metadata tracks the latest mapping per extension/classifier, not full history. | View the artifact list in the repository manager separately. |
| Local file is `*-SNAPSHOT.jar` while remote is `*-timestamp-n.jar`. | `install` and remote deploy/caching use different naming conventions. | Distinguish `baseVersion`, resolved version, and artifact origin. |
| Consumer still reads old bytecode even though project POM is unchanged. | `1.0-SNAPSHOT` is a moving target; runtime dependencies were not refreshed/copied again. | Rebuild consumer and verify classpath/runtime JAR actually executed. |
| `java -cp target/classes ...` misses producer classes. | JVM does not read POMs and lacks dependency JARs at runtime. | Use `copy-dependencies` or a launcher with the proper classpath. |
| Deploy gets HTTP 401/403. | Wrong server ID/credentials/upload permissions. | Match `distributionManagement/id` with `settings.xml/servers/id`; work with admin. |
| Deploy rejects SNAPSHOT at release repo. | Repo policy accepts releases only. | Use `snapshotRepository`/assigned endpoint. |
| Using SNAPSHOT in a release build triggers policy failure. | Release tooling forbids snapshot dependencies or artifact is not release-ready. | Switch to a valid release version; do not mask with timestamped filenames. |
| Switched to release yet build is still non-reproducible. | Unpinned plugins/JDK/version ranges, mutable repo, differing environments. | Pin build tool/plugins, verify checksums/provenance, enforce repo policy. |

**Effective debugging sequence:** identify whether you are looking at **producer or consumer** → **local `install` or remote `deploy`** → **right `baseVersion`/repository ID?** → **which file V-level metadata maps to** → **do artifact/checksum exist?** → **consumer `updatePolicy`/cache** → **re-run build/test/runtime**.

## 17. Checklist for safe SNAPSHOT publishing and CI management

- [ ] Producer declares a version with `-SNAPSHOT` suffix when truly doing snapshot development.
- [ ] Authorized snapshot repository and separate release repository are identified.
- [ ] `distributionManagement/snapshotRepository/id` matches server credentials in `settings.xml` if needed.
- [ ] Never commit usernames/passwords/tokens into POMs or pipeline logs.
- [ ] Producer runs appropriate `verify`/tests before publishing.
- [ ] CI pins required JDK/Maven/plugin versions; uses Maven Wrapper if the project has one.
- [ ] Record **Git commit SHA**, CI job/run ID, SBOM/checksum, and build provenance separately; snapshot timestamps do **not** substitute for provenance.
- [ ] After deployment succeeds, verify V-level metadata and timestamped JAR/POM actually exist.
- [ ] If attached artifacts exist, verify extensions/classifiers individually.
- [ ] Consumer has the right snapshot repository, snapshots enabled, and suitable update policy.
- [ ] Consumer does not rely on `-SNAPSHOT` as an immutable artifact for certified releases.
- [ ] CI `~/.m2` caches are managed intentionally; inspect cache/metadata when investigating stale snapshots.
- [ ] Repository manager has sane retention/cleanup policies so metadata never points to deleted files.
- [ ] Do not wipe the entire local repository out of habit; investigate exact coordinates and origin.
- [ ] When a stable release is needed, transition to a release version via a separate workflow and inspect the dependency graph.

## 18. Self-check exercises

1. **Producer declares `1.0-SNAPSHOT`, remote JAR is `1.0-20261110.143025-3.jar`. Which version should the consumer write to use automatic snapshot updates?**  
   Usually still `1.0-SNAPSHOT`; Maven uses V-level metadata to pick the matching timestamped artifact.

2. **Why is the remote directory still named `1.0-SNAPSHOT` even though files inside carry timestamps?**  
   Directories are organized by `baseVersion`; filenames of specific snapshot deployments carry the resolved version.

3. **What is the difference between A-level and V-level metadata?**  
   A-level lists/discovers artifact versions; V-level maps a SNAPSHOT `baseVersion` to timestamped files by extension/classifier.

4. **Is `snapshotVersions` a complete history of every deploy?**  
   No. It describes the latest snapshot mapping for each applicable extension/classifier pair.

5. **Does `mvn install` create a remote timestamped artifact for others to download?**  
   No. Install writes to the local repository; deploy uploads to a remote (when configuration and permissions allow).

6. **Why does `-U` not fix every snapshot error?**  
   It requests update checks, yet cannot create undeployed artifacts or fix broken repository URLs, credentials, corrupted metadata, or out-of-sync proxies.

7. **Is a timestamped filename already an immutable release?**  
   No. A timestamped snapshot is still a snapshot; releases have distinct versions and policies.

8. **Why does `20261110.143025` differ from `20261110143025`?**  
   `snapshot/timestamp` has a dot between date and time; `updated`/`lastUpdated` uses a continuous format without a dot.

9. **Why does a sources JAR have a different classifier from the main JAR?**  
   Metadata distinguishes files by extension/classifier; sources are attached separately when a plugin is configured to build them, not a mandatory output.

10. **If the same `baseVersion` `1.0-SNAPSHOT` contains new code today, will a release pipeline automatically reproduce yesterday's binary?**  
    Not guaranteed. You must use immutable releases or mechanisms pinning exact artifacts/provenance per organizational policy.

## 19. Apache Maven references

- [Maven Remote Repositories](https://maven.apache.org/repositories/remote.html): explains `SNAPSHOT → timestamp/build number` on deploy and mapping during consumer resolution.
- [Maven Metadata](https://maven.apache.org/repositories/metadata.html): G, A, V classification and the role of version-level metadata.
- [Maven Repository Metadata Model](https://maven.apache.org/ref/3-LATEST/maven-repository-metadata/): schema, `snapshot`, `snapshotVersions`, local/remote metadata filenames.
- [Maven Repository Metadata 3.9.2 Model](https://maven.apache.org/ref/3.9.2/maven-repository-metadata/repository-metadata.html): detailed definitions of `timestamp`, `buildNumber`, `snapshotVersion/value`, `updated`.
- [Maven Local Repositories](https://maven.apache.org/repositories/local.html): distinguishing local install from remote cache, `baseVersion` and timestamped version.
- [Maven Settings Reference](https://maven.apache.org/settings.html): policies `snapshots/enabled`, `updatePolicy`, `checksumPolicy`, `servers`, and `mirrors`.
- [Maven Deploy Plugin — Usage](https://maven.apache.org/plugins/maven-deploy-plugin-4.x/usage.html): `distributionManagement`, `snapshotRepository`, and repository credentials.
- [Maven Deployment Guide](https://maven.apache.org/guides/mini/guide-deployment-transports.html): repository IDs and `settings.xml`.
- [Maven Dependency Plugin — copy-dependencies](https://maven.apache.org/plugins/maven-dependency-plugin/copy-dependencies-mojo.html): preparing runtime JARs in the hands-on exercise.

**Takeaway:** `-SNAPSHOT` is a logical version **whose contents can change**; remote repositories typically store **timestamp + build-number artifacts** and use **V-level `maven-metadata.xml`** to point to the right file. `mvn install` is local, `mvn deploy` is remote publishing, and `updatePolicy`/`-U` control when consumers check for newer builds. When reproducible releases are required, never treat a SNAPSHOT as an immutable artifact.
