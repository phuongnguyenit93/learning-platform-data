# POM Files, Artifacts, Checksums, and `maven-metadata.xml` in Maven

## 1. Four concepts that must be kept separate

When Maven downloads a dependency or publishes a project, a repository does not hold just a single JAR file. Typically there is a **POM descriptor**, the **actual artifact**, **checksum sidecars**, and sometimes **repository metadata**. They serve distinct purposes:

| File type | Example | Purpose |
| --- | --- | --- |
| **POM artifact** | `catalog-core-1.0.0.pom` | Describes the Maven project and dependencies |
| **Binary artifact** | `catalog-core-1.0.0.jar` | Contains classes/resources for consumers to use |
| **Checksum** | `catalog-core-1.0.0.jar.sha1` | Hash of the JAR file itself, used for byte verification |
| **Repository metadata** | `maven-metadata.xml` | Discovers versions, plugin prefixes, or snapshot timestamps |
| **Detached signature** | `catalog-core-1.0.0.jar.asc` | Can verify the publisher using a trusted public key |

**A POM is not a JAR. Metadata is not a POM. A checksum alone does not authenticate the publisher.** Keeping these four distinctions clear makes diagnosing Maven errors far more accurate than assuming every file in the same directory plays the same role.

In this lesson, the coordinate group `com.example:catalog-core` is a **hypothetical example**; there is no claim that this artifact has been uploaded to Maven Central. Use Maven 3.9+ and Java 17+ for the hands-on exercise at the end.

## 2. Rules for converting GAV coordinates to a repository path

A basic Maven dependency:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.16.0</version>
</dependency>
~~~

The triplet `groupId:artifactId:version` is **GAV**. When locating a specific artifact, Maven also considers **extension/type** and **classifier**.

The **Maven 2/default** layout uses the mapping:

~~~text
repository-root/
  groupId-with-dots-replaced-by-slashes/
    artifactId/
      baseVersion/
        artifactId-version.pom
        artifactId-version.extension
        artifactId-version-classifier.extension
~~~

Example release GAV `com.example:catalog-core:1.0.0` with packaging `jar`:

~~~text
com/
  example/
    catalog-core/
      1.0.0/
        catalog-core-1.0.0.pom
        catalog-core-1.0.0.jar
~~~

For the dependency `org.apache.commons:commons-lang3:3.16.0`, the two typical relative paths are:

~~~text
org/apache/commons/commons-lang3/3.16.0/commons-lang3-3.16.0.pom
org/apache/commons/commons-lang3/3.16.0/commons-lang3-3.16.0.jar
~~~

These paths can be appended to a repository's root URL, such as Maven Central:

~~~text
https://repo.maven.apache.org/maven2/org/apache/commons/commons-lang3/3.16.0/commons-lang3-3.16.0.pom
https://repo.maven.apache.org/maven2/org/apache/commons/commons-lang3/3.16.0/commons-lang3-3.16.0.jar
~~~

Observations:

- Only the **groupId** converts dots into directories; for example `com.example` → `com/example`.
- The next directory is **artifactId**, followed by **baseVersion**.
- A file that does not follow the layout will not be automatically found by Maven via GAV even if it exists on the server.
- `extension` can be `.jar`, `.war`, `.pom`, `.zip`, `.tar.gz`, etc. depending on the artifact.
- `classifier` is an optional qualifier such as `sources`, `javadoc`, `tests`, present only when the publisher released that file variant.
- An HTTP repository **does not need to provide HTML directory listings**: Maven constructs the path from coordinates and uses metadata for discovery operations.

**Exception to remember:** a remote snapshot typically uses the `1.1.0-SNAPSHOT` directory while files carry timestamped names like `1.1.0-20261110.143000-4`. This does not apply to the simple release above.

## 3. How does the source POM differ from the published POM?

The source project has the file:

~~~text
catalog-core/
├── pom.xml
└── src/main/java/com/example/catalog/App.java
~~~

When the module is published or installed, the repository typically contains:

~~~text
catalog-core-1.0.0.pom
~~~

That is the **POM artifact**: the descriptor used by Maven consumers to understand the module. It usually originates from the source `pom.xml`; however, some publication workflows process/flatten the POM, so **you should not claim the two files are always byte-for-byte identical**. When debugging dependencies of an already released version, read the `.pom` file **actually sitting in the repository**.

The POM provides:

1. **groupId, artifactId, version, packaging**, and information about the module.
2. **Dependencies** with groupId/artifactId/version/type/scope/classifier when declared.
3. Information needed for Maven to build the **transitive dependency graph**: dependencies, exclusions, dependency management, parent POM/BOM, etc.
4. Publisher metadata such as name, description, license, SCM/developers if declared.
5. Other Maven model configurations.

Maven does not by default inspect bytecode inside `.jar` files to infer the full dependency graph: the primary dependency descriptor is the **POM**.

### A POM exists but no JAR exists: the repository is not necessarily broken

A project with:

~~~xml
<packaging>pom</packaging>
~~~

can be a parent/BOM/aggregator. Its primary published artifact is typically the **POM**, with no main JAR. Example of using a BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>platform-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This XML snippet is a POM fragment, not a standalone program. Maven uses the **BOM's POM**, rather than looking for a main JAR for the BOM like a Java library.

If a `packaging=jar` module's POM exists yet the `.jar` does not, the publisher may have failed to upload the binary, used the wrong version/classifier, the repository proxy cache may be incomplete, or artifact access may be denied. You must verify **packaging, type, classifier, and the specific file URL**, not just look at metadata.

## 4. Primary artifact and supplementary artifacts

A JAR module may be released alongside files such as:

~~~text
catalog-core-1.0.0.pom
catalog-core-1.0.0.jar
catalog-core-1.0.0-sources.jar
catalog-core-1.0.0-javadoc.jar
catalog-core-1.0.0-tests.jar
~~~

| File | Content | Is it always present? |
| --- | --- | --- |
| `.pom` | Maven descriptor | Typically part of publication |
| `.jar` without classifier | Main JAR for `jar` packaging | Typically present after package/install/deploy |
| `-sources.jar` | Sources for IDEs/users | No; requires a plugin to attach sources |
| `-javadoc.jar` | Javadoc | No; requires a plugin to generate/attach |
| `-tests.jar` | Test classes if attached | No; not a default output |
| `.war`, `.zip`, `.tar.gz` | Other artifact types | Depends on packaging and plugins |

Example of a dependency requesting a **test JAR**:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>catalog-core</artifactId>
    <version>1.0.0</version>
    <type>test-jar</type>
    <scope>test</scope>
</dependency>
~~~

Maven requires a tests artifact of the right type/classifier. **Declaring `test-jar` does not make Maven automatically create or publish that file**; the publisher must produce the attached artifact beforehand.

At publication time, plugins decide attached artifacts. At consumption time, Maven maps dependency type/classifier to the appropriate extension and path. Do not merely see that "the JAR exists" and assume every classifier exists too.

## 5. Checksum sidecars and `.asc` signatures

A remote repository may contain:

~~~text
catalog-core-1.0.0.jar
catalog-core-1.0.0.jar.sha1
catalog-core-1.0.0.jar.sha256
catalog-core-1.0.0.jar.asc

catalog-core-1.0.0.pom
catalog-core-1.0.0.pom.sha1

maven-metadata.xml
maven-metadata.xml.sha1
~~~

**Checksums accompany each file individually:** the JAR's hash differs from the POM's hash; the metadata checksum is not the JAR's checksum either. Historical Maven layout docs mention `.md5` and `.sha1`; some repositories also provide `.sha256` or `.sha512`. Never assume every repository provides all of these suffixes.

| Algorithm | Digest size | Hex representation length |
| --- | ---: | ---: |
| MD5 | 128 bits | 32 characters |
| SHA-1 | 160 bits | 40 characters |
| SHA-256 | 256 bits | 64 characters |
| SHA-512 | 512 bits | 128 characters |

How to verify a checksum:

1. Obtain the exact artifact file.
2. Obtain the expected digest for **that specific file** from a trusted source.
3. Recompute the hash over the actual bytes.
4. Compare the entire digest.

If there is a checksum mismatch, the file may be truncated/corrupted, a repository mirror may be returning different bytes, the sidecar may be stale, or an unauthorized modification may have occurred. **You should not disable checksum policy just to get a green build.**

### Checksum vs. authenticity

A checksum by itself **does not authenticate the publisher**. If a malicious party controls both the JAR and the sidecar, they can publish both so they match. MD5 and SHA-1 also have known collision weaknesses, making them even less suitable as standalone authentication proof.

An `.asc` file is typically a **detached OpenPGP signature**. To trust the signature, you must verify the file using a trusted public key and verify the exact person/company owning that public key. Simply seeing that `.asc` exists or seeing the signature match an arbitrary public key is not enough.

To guarantee publishing provenance, combine repository access policies, TLS, trusted signing keys, provenance, and appropriate supply chain controls. **SHA-256 is stronger than SHA-1, yet still does not replace origin verification.**

### Computing SHA-256 yourself

On Linux:

~~~bash
sha256sum target/catalog-core-1.0.0.jar
~~~

On macOS:

~~~bash
shasum -a 256 target/catalog-core-1.0.0.jar
~~~

On PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 -Path "target/catalog-core-1.0.0.jar"
~~~

The specific hash value depends on the **byte contents** of the built JAR file. Because timestamps, manifests, compilers, or input files can alter bytes, you cannot state a fixed hash and promise it will always match across every environment.

## 6. Maven repository metadata: three G/A/V levels

The filename **maven-metadata.xml** does not have just one meaning. Apache Maven distinguishes three levels:

| Level | Path | Content/purpose |
| --- | --- | --- |
| **G** (group) | `groupId-path/maven-metadata.xml` | Maps **plugin prefix** to plugin artifactId |
| **A/GA** (artifact) | `groupId-path/artifactId/maven-metadata.xml` | Version list, latest/release/lastUpdated |
| **V** (snapshot) | `groupId-path/artifactId/baseVersion-SNAPSHOT/maven-metadata.xml` | Timestamp, buildNumber, snapshotVersions |

**Metadata is an XML file for discovery/resolution, not a normal dependency artifact.** Maven manages metadata automatically; it does not replace `.pom` files and does not contain binary classes.

### 6.1. G-level: plugin prefix

Example path:

~~~text
org/apache/maven/plugins/maven-metadata.xml
~~~

**Illustrative** example:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<metadata>
    <plugins>
        <plugin>
            <name>Apache Maven Compiler Plugin</name>
            <prefix>compiler</prefix>
            <artifactId>maven-compiler-plugin</artifactId>
        </plugin>
    </plugins>
</metadata>
~~~

When running a plugin by shorthand prefix, such as `mvn compiler:compile`, Maven can use the plugin prefix information in the corresponding `pluginGroups` to determine the **artifactId**. This metadata **is not a list of versions for every dependency in the group**.

### 6.2. A-level: artifact version list

Example with artifact **com.example:catalog-core**:

~~~text
com/example/catalog-core/maven-metadata.xml
~~~

Illustrative XML (not live metadata):

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<metadata>
    <groupId>com.example</groupId>
    <artifactId>catalog-core</artifactId>
    <versioning>
        <latest>1.1.0-SNAPSHOT</latest>
        <release>1.0.0</release>
        <versions>
            <version>0.9.0</version>
            <version>1.0.0</version>
            <version>1.1.0-SNAPSHOT</version>
        </versions>
        <lastUpdated>20261110143000</lastUpdated>
    </versioning>
</metadata>
~~~

Reading each field accurately:

- **groupId/artifactId**: which artifact this metadata belongs to.
- **versions/version**: version entries recorded by the repository.
- **latest**: latest version recorded in metadata; may be a snapshot, **does not mean stable**.
- **release**: recorded release version, **does not guarantee SemVer compliance or API compatibility**.
- **lastUpdated**: metadata update timestamp in UTC **yyyyMMddHHmmss** format, not a hash or the build timestamp of individual JARs.

Version list metadata is useful when Maven resolves **version ranges**, picks a plugin version, or needs to discover available versions. For a **fixed release version**, Maven can usually construct the POM/JAR path without scanning a version list.

### 6.3. V-level: SNAPSHOT metadata

When a project publishes version:

~~~xml
<version>1.1.0-SNAPSHOT</version>
~~~

**BaseVersion** is `1.1.0-SNAPSHOT`. A hypothetical remote deployment can replace the SNAPSHOT part in **filenames** with timestamp/buildNumber:

~~~text
1.1.0-20261110.143000-4
~~~

The directory still uses the baseVersion:

~~~text
com/example/catalog-core/1.1.0-SNAPSHOT/
    maven-metadata.xml
    catalog-core-1.1.0-20261110.143000-4.pom
    catalog-core-1.1.0-20261110.143000-4.jar
    catalog-core-1.1.0-20261110.143000-4.jar.sha1
~~~

Illustrative metadata content:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<metadata>
    <groupId>com.example</groupId>
    <artifactId>catalog-core</artifactId>
    <version>1.1.0-SNAPSHOT</version>
    <versioning>
        <snapshot>
            <timestamp>20261110.143000</timestamp>
            <buildNumber>4</buildNumber>
        </snapshot>
        <lastUpdated>20261110143000</lastUpdated>
        <snapshotVersions>
            <snapshotVersion>
                <extension>pom</extension>
                <value>1.1.0-20261110.143000-4</value>
                <updated>20261110143000</updated>
            </snapshotVersion>
            <snapshotVersion>
                <extension>jar</extension>
                <value>1.1.0-20261110.143000-4</value>
                <updated>20261110143000</updated>
            </snapshotVersion>
        </snapshotVersions>
    </versioning>
</metadata>
~~~

Timestamp **20261110.143000** and buildNumber **4** are illustrative only and do not imply such an artifact has been deployed. `snapshotVersions` may contain entries for each extension/classifier, including sources/javadoc if attached by the publisher.

Explaining the sequence:

1. The consumer requests version **1.1.0-SNAPSHOT**.
2. Resolver checks repository metadata according to update policy.
3. Metadata maps baseVersion to the appropriate timestamped file.
4. Maven fetches the exact POM/binary matching the extension/classifier.
5. A later deploy can cause metadata to point to a different timestamp/buildNumber.

Because snapshots can change over time, **the same POM declaring a SNAPSHOT does not guarantee two builds receive the same bytes**. For local `mvn install`, the filename normally uses the baseVersion ending in `-SNAPSHOT`, unlike remote timestamped publication.

## 7. Local repository differs from remote repository

The default local repository is usually:

~~~text
~/.m2/repository/
~~~

but it can be adjusted in settings or Maven parameters. This is a **local cache/artifact store**, not a Git source repository.

The metadata filename on a remote is usually:

~~~text
maven-metadata.xml
~~~

When caching metadata from remotes with distinct IDs, the local repo may contain:

~~~text
maven-metadata-central.xml
maven-metadata-company-snapshots.xml
~~~

When installing an artifact locally, there may be:

~~~text
maven-metadata-local.xml
~~~

Some Resolver support files also include:

~~~text
_remote.repositories
*.lastUpdated
resolver-status.properties
~~~

These auxiliary files can track repository origin, cache state, and resolution outcomes. They **are not source code or Java artifacts**, nor published POMs, and do not need to have the same set of files across every Maven version/installation.

**Do not edit local metadata arbitrarily** and treat it as the remote truth: a refresh can overwrite it, and the real POM/JAR bytes may still differ. When encountering a cached failure, inspect coordinates, URL, repository ID, access policy, and the failing file first.

## 8. Where do package, install, and deploy place artifacts?

| Maven phase/command | Primary result | Scope |
| --- | --- | --- |
| **mvn package** | Produces build outputs usually inside `target/` | Project workspace |
| **mvn install** | Installs POM and artifact into local Maven repo | Current machine/runner |
| **mvn deploy** | Publishes to remote repository | Requires remote destination and valid credentials/permissions |

Example with `com.example:catalog-core:1.0.0` packaging jar:

~~~text
mvn package:
  target/catalog-core-1.0.0.jar

mvn install:
  ~/.m2/repository/com/example/catalog-core/1.0.0/
    catalog-core-1.0.0.pom
    catalog-core-1.0.0.jar

mvn deploy:
  remote-repository/com/example/catalog-core/1.0.0/
    catalog-core-1.0.0.pom
    catalog-core-1.0.0.jar
    checksum sidecars / metadata per policy
~~~

With `packaging=pom`, **there is no default main JAR**. For attached sources/javadoc artifacts, those supplementary files are installed/deployed only if plugins actually generate and attach them.

**`mvn install` does not let teammates automatically download the JAR from a remote.** Deploying a Maven artifact to a repository also **is not the same as deploying an application to a runtime server/Kubernetes**. Maven Deploy Plugin requires a repository destination (typically in `distributionManagement`), access permissions, and proper configuration.

## 9. Complete Java 17 example to inspect the files

Create the following project:

~~~text
catalog-core/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── com/example/catalog/
                └── App.java
~~~

Contents of **pom.xml**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>catalog-core</artifactId>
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
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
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
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-install-plugin</artifactId>
                <version>3.1.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Contents of **src/main/java/com/example/catalog/App.java**:

~~~java
package com.example.catalog;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("POM and JAR are different files");
    }
}
~~~

Requires Maven 3.9+ and JDK 17+; Maven needs to resolve the plugins if they are not already cached. Run from the directory containing `pom.xml`:

~~~bash
mvn -version
mvn -B clean package
java -cp target/catalog-core-1.0.0.jar com.example.catalog.App
jar tf target/catalog-core-1.0.0.jar
~~~

**Exact stdout of the java command**:

~~~text
POM and JAR are different files
~~~

In the `jar tf` output, there must be at least:

~~~text
com/example/catalog/App.class
~~~

The JAR may also contain `META-INF/` entries and directories. The example does not declare `Main-Class` in the manifest, so `java -cp ... com.example.catalog.App` is used instead of assuming `java -jar` runs directly.

Continue:

~~~bash
mvn -B install
~~~

With the default local repo, after install succeeds the main files will be:

~~~text
~/.m2/repository/com/example/catalog-core/1.0.0/
  catalog-core-1.0.0.pom
  catalog-core-1.0.0.jar
~~~

Other metadata/tracking files may exist. **This is only a local install**, not a remote publication.

Compare the checksum of the built file and the installed file on Linux:

~~~bash
sha256sum target/catalog-core-1.0.0.jar
sha256sum ~/.m2/repository/com/example/catalog-core/1.0.0/catalog-core-1.0.0.jar
~~~

The two hashes will be equal if both files share the same bytes. Hash values must be computed dynamically and cannot be hardcoded for all builds.

## 10. Java 17 computing SHA-256 on its own, without external libraries

You can use a pure Java program to check checksums. Create **Sha256.java** in an independent test directory:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;

public final class Sha256 {
    private Sha256() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.err.println("Usage: java Sha256 <file>");
            System.exit(2);
        }

        MessageDigest hash = MessageDigest.getInstance("SHA-256");
        try (InputStream input = Files.newInputStream(Path.of(args[0]))) {
            byte[] buffer = new byte[8192];
            int n;
            while ((n = input.read(buffer)) != -1) {
                hash.update(buffer, 0, n);
            }
        }
        System.out.println(HexFormat.of().formatHex(hash.digest()));
    }
}
~~~

From the directory containing **Sha256.java**:

~~~bash
javac Sha256.java
java Sha256 path/to/catalog-core/target/catalog-core-1.0.0.jar
~~~

Stdout is **64 lowercase hex characters**, varying according to actual bytes. The code reads the file in chunks without loading an entire large JAR into RAM. The program **only computes SHA-256**; it does not verify `.asc` signatures or authenticate the artifact source.

## 11. How does Maven resolve a dependency with a fixed version?

Suppose the application POM contains:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.16.0</version>
</dependency>
~~~

An overview of the flow:

1. Maven builds the project's **effective POM**, applying parent, profiles, and `dependencyManagement`.
2. Resolver identifies the dependency coordinates, type, classifier, and version to use.
3. For a **fixed release version**, Maven can construct `.pom` and `.jar` paths from the layout.
4. `.pom` supplies metadata to resolve transitive dependencies.
5. When a goal needs a classpath, Maven downloads/caches the binary `.jar`.
6. Artifacts are checked and stored per repository policy; checksum sidecars may be used.
7. Compiler/test/plugins use the classpath based on those resolved dependencies.

**Sources/Javadoc are not automatically forced to download** just because the main JAR is present. An IDE or plugin may request attached classifiers later.

For **version ranges** or **SNAPSHOTs**, metadata serves to select versions/timestamps. When a dependency graph has multiple versions of the same artifact, Maven also applies mediation/`dependencyManagement` rules; you cannot treat `latest` in metadata as the automatically chosen version for every application.

## 12. SNAPSHOT, version range, and reproducible builds

### SNAPSHOT

A `1.1.0-SNAPSHOT` version in a POM **is not a promise of identical bytes across builds**. A snapshot repository can receive new deployments with different timestamps/buildNumbers, and the resolver can pick up newer builds when metadata/update policies allow.

When reproducible production releases are needed, restrict SNAPSHOTs in frozen dependencies, or record exact provenance and artifact bytes used.

### Version range

A dependency using a range, for example:

~~~xml
<version>[1.0,2.0)</version>
~~~

may need A-level metadata to discover available version candidates. When a publisher adds a new version or metadata updates, the same range can select a different candidate. Even the range `[1.0,2.0)` can include `2.0-rc1` because Maven orders this qualifier below `2.0`; ranges are ordering constraints, not simple SemVer major filters.

**Prevention:** pin tested versions via POM/`dependencyManagement`/BOM, review the dependency tree, manage plugin/JDK versions, and know which inputs affect artifact output.

## 13. Diagnosing POM, JAR, checksum, and metadata issues

Common commands from a real project:

~~~bash
mvn -version
mvn help:effective-pom
mvn dependency:tree
mvn -X dependency:tree
~~~

- `help:effective-pom`: inspects the merged POM, `dependencyManagement`, and plugin config.
- `dependency:tree`: inspects the dependency graph and final resolved versions.
- `-X`: debug log containing repository URLs/IDs and resolution messages, which may contain sensitive info; filter before sharing.

Force metadata updates or offline checks purposefully:

~~~bash
mvn -U dependency:tree
mvn -o dependency:tree
~~~

- `-U`: asks Maven to check for snapshot and metadata updates per Maven's rules; **does not upgrade all releases to latest**.
- `-o`: runs offline; if artifacts/plugins lack a valid local cache, it may fail.

| Symptom | Possibility | How to determine |
| --- | --- | --- |
| POM downloads but JAR 404 | POM-only, wrong type/classifier, or missing binary upload | Check packaging and exact JAR path |
| JAR visible on server but Maven lacks POM | Missing descriptor publication or out-of-sync mirror/cache | Check the version's `.pom` |
| Checksum mismatch | Bytes, sidecar, or mirror do not match | Investigate source/policy, do not bypass verification |
| SNAPSHOT stays on old build | V-level metadata/cache/update policy unchanged | Check metadata, repo ID, and appropriate `-U` |
| Missing `-sources.jar` | Attached sources were never published | Do not treat as a main JAR failure by default |
| Local builds, CI cannot download | Artifact was only `mvn install`ed on laptop | Publish to remote via authorized pipeline |
| Plugin prefix fails to resolve | G-level plugin metadata or `pluginGroups` | Use full plugin coordinates |
| Metadata lists version yet file is missing | Stale metadata or incomplete deploy | Investigate repository manager |
| Same GAV from two mirrors gives different hashes | Inconsistent content | Verify trusted origin/checksum |
| Switching build machines yields different dependencies | SNAPSHOT, version range, different settings/mirrors | Pin versions, compare effective POM and tree |

**Do not wipe all of `~/.m2/repository` on errors**: that discards cache, can affect other builds, and does not fix wrong coordinates. Only clean cache/metadata selectively after identifying the cause.

If remote metadata needs repair, use the repository manager/publisher workflow; manually editing an XML file does not guarantee artifacts and checksum sidecars stay aligned.

## 14. Checklist for inspecting a repository properly

1. Record full **groupId, artifactId, version, extension/type, and classifier**.
2. Construct the path from layout, verifying the right repository ID/URL.
3. Inspect the POM descriptor for packaging, dependencies, and parent/BOM.
4. Verify the binary artifact was actually published with the right classifier.
5. Distinguish `.md5/.sha1/.sha256` checksums from `.asc` signatures.
6. For version lists, inspect **GA-level metadata**.
7. For plugin prefixes, inspect **G-level metadata**.
8. For SNAPSHOTs, inspect **V-level metadata** and `snapshotVersions`.
9. Remember snapshot `baseVersion` differs from remote timestamped filenames.
10. Distinguish remote `maven-metadata.xml` from cached metadata `maven-metadata-<repo-id>.xml` and local metadata.
11. Remember **package → install → deploy** have different scopes.
12. Use Maven logs, effective POM, dependency tree, checksums, and provenance before concluding.
13. Do not take `latest/release` as evidence a version has been tested or is safe.
14. Do not trust an artifact just because its bytes match a sidecar fetched from the same untrusted source.
15. For critical CI/releases, pin dependencies/plugins/JDK, record provenance, and verify artifact output.

## 15. Self-check exercises

**Question 1.** A repository contains `catalog-core-1.0.0.pom` and `catalog-core-1.0.0.jar`. Which file contains Java classes?

**Answer:** The main JAR typically contains classes/resources; the POM descriptor describes the model and dependencies.

**Question 2.** A parent has `packaging=pom` and no main JAR is found; is this necessarily an error?

**Answer:** No. POM-only artifacts are normal for parents/BOMs.

**Question 3.** A `.jar.sha1` file matches the JAR downloaded from the same host; has the publisher been authenticated?

**Answer:** Not yet. A hash alone does not authenticate origin; trusted keys/signatures/provenance are required.

**Question 4.** Which metadata lists the versions of `com.example:catalog-core`?

**Answer:** `com/example/catalog-core/maven-metadata.xml` at the GA level.

**Question 5.** Why is the SNAPSHOT folder named `1.1.0-SNAPSHOT` while the JAR file has a timestamp?

**Answer:** The folder uses `baseVersion`; the file uses the resolved timestamped version mapped by V-level metadata.

**Question 6.** You see `maven-metadata-central.xml` in the local repo; is that a POM artifact?

**Answer:** No. It may be cached metadata from the remote repo with ID `central`.

**Question 7.** Does a successful `mvn install` mean teammates can download from the remote?

**Answer:** No. Install targets the local repository; deploy per policy is needed to publish to a remote.

**Question 8.** No `-sources.jar` is present; is the main dependency necessarily broken?

**Answer:** No. Sources are an optional attached artifact.

**Question 9.** For a specific release version, can you construct the POM/JAR URL from GAV and layout?

**Answer:** Usually yes if you know extension/classifier. That does not guarantee the file exists or is permitted for download.

**Question 10.** Mirror A and B have different hashes for the same GAV; can they be treated as equivalent?

**Answer:** No. You must check the bytes, trusted source, publication, and provenance.

## Official references

- [Apache Maven — Repository Layout](https://maven.apache.org/repositories/layout.html)
- [Apache Maven — Maven Metadata](https://maven.apache.org/repositories/metadata.html)
- [Apache Maven — Repository Metadata Model](https://maven.apache.org/ref/3-LATEST/maven-repository-metadata/)
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Introduction to Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Maven Deploy Plugin](https://maven.apache.org/plugins/maven-deploy-plugin/)
- [Apache Software Foundation — Verify Releases](https://apache.org/info/verification.html)
