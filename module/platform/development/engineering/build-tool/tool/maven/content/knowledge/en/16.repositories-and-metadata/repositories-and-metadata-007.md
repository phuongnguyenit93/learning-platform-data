# Maven `checksumPolicy` and Handling Integrity Errors on Download

> **Build Tool Maven · Repositories and Metadata**  
> This lesson focuses on configuring **`checksumPolicy`**, how Maven Resolver verifies artifacts/metadata when downloading from repositories, distinguishing failure types, and recovery workflows **without sacrificing integrity**.

## 1. The problem: downloading a file does not mean the file is right

A Maven project often needs to download POMs, JARs, plugins, and metadata from **remote repositories** or an organization's **repository manager/mirror**. If downloaded data is truncated, corrupted in transit, a proxy cache holds an inconsistent copy, or an artifact was replaced without updating its corresponding checksum, Maven needs a way to detect an **integrity error**.

A **checksum** is a hash value computed from the **bytes** of a file, usually published by the repository alongside the artifact or returned through a metadata/transport mechanism supported by Resolver. Maven Resolver computes the checksum of the received data and compares it against the **expected** checksum. If the two differ, the data **fails to match the verification value**. This error differs from situations where a file has the wrong version, wrong repository URL, or the Internet is disconnected.

For example, a repository might contain:

```text
org/example/demo-lib/1.2.3/
├── demo-lib-1.2.3.pom
├── demo-lib-1.2.3.pom.sha1
├── demo-lib-1.2.3.jar
├── demo-lib-1.2.3.jar.sha1
└── ... other metadata/checksums depending on the repository
```

This is an **illustrative structure**; not every repository is guaranteed to have exact `.sha1` sidecar files. Modern Resolvers have multiple ways to obtain expected checksums: inline data supplied by transport, checksums in responses, or separate checksum files. Sidecar presence depends on the repository, transport, and configuration.

**`checksumPolicy`** governs what Maven should do when a checksum is missing or mismatches. It **does not verify who authored/published the artifact**, does not replace digital signatures/trust chains, and cannot repair corrupted bytes itself.

### Objectives after this lesson

1. Understand how checksums are computed and compared; distinguish **integrity** from **authenticity**.
2. Accurately distinguish `fail`, `warn`, and `ignore`, and pick safe defaults in CI.
3. Configure checksum policy for **releases** and **snapshots**, for both **dependency repositories** and **plugin repositories**.
4. Use Maven CLI flags `-C`/`--strict-checksums` and `-c`/`--lax-checksums` in the right context.
5. Diagnose checksum mismatch, missing checksum, artifact 404, timeouts, TLS/401/403 errors, and local cache discrepancies.
6. Verify using a Java 17 project with real dependencies; understand the limits of testing without a broken repository.
7. Recover via **scoped** inspection of sources, cache, and repository managers, without disabling policies just to "get a green build".

This lesson explains standard behavior of **Maven 3.9.x** and Maven Resolver; version/transport differences may change exact log wording or supported checksum algorithms. Always check `mvn -version` when running in practice.

## 2. Checksums and byte comparison

Suppose a repository publishes a JAR artifact with bytes `B`, accompanied by a hash `H(B)`. After downloading, Maven Resolver computes `H(B')` from the received bytes. If:

```text
H(B') == H(B)  -> data matches expected checksum
H(B') != H(B)  -> data does not match: checksum mismatch
no H(B)        -> no expected checksum: missing checksum
```

The **hash algorithm** can be SHA-1, MD5, or another algorithm supported by Maven Resolver/the remote. Traditional Maven repositories commonly use `.sha1` and `.md5` files; however, that **does not mean Maven supports only those two algorithms**, or that every repository supplies both.

**Checksums are not file size:** Two files with the same byte count can have different checksums. **Checksums are not filenames:** A file still named `demo-lib-1.2.3.jar` whose contents were altered will have a different checksum. **Checksums are not digital signatures:** if an attacker replaces both the artifact **and** the expected checksum from the same untrusted source, the comparison can still match.

### 2.1. Why SHA-1/MD5 alone are not enough to guarantee origin

In traditional Maven setups, checksum sidecars primarily protect **transfer integrity** (notably detecting upload/download/cache corruption). If both the artifact and the `.sha1` file are fetched from an attacker-controlled source, a matching checksum still **does not verify the publisher**. SHA-1 and MD5 also have known collision weaknesses; do not rely on them as sole cryptographic authentication proof.

For sensitive builds:

- Download over **HTTPS** from trusted repositories and managed mirrors.
- Enable **strict checksum validation** so missing or failing checksums per policy halt the build.
- Consider **trusted checksums** from independent sources or signature/publisher verification when security policy requires it.
- Maintain immutable releases (*immutable releases*), logging, publish permission auditing, and supply chain controls.

Maven Resolver has dedicated documentation on **trusted checksums**. Do not equate `checksumPolicy=fail` from the same transport source with an independent digital signature verification mechanism.

## 3. Three values of `checksumPolicy`

`checksumPolicy` has three primary options: **`fail`**, **`warn`**, **`ignore`**.

| Value | When checksum is missing or wrong | Risks/consequences | Recommended practice |
| --- | --- | --- | --- |
| `fail` | Enforces checksum; resolution/build can **fail** | Halts pipeline if repository does not supply valid checksums | **Preferred for CI/releases** and trusted repos with complete checksums |
| `warn` | Logs a warning and may continue using the file | Artifact may not be fully verified | Legacy compatibility; warnings must be investigated |
| `ignore` | Ignores checksum presence/verification per policy | Loses signal for corrupted or incomplete downloads | Avoid in production; consider only in explicitly controlled scenarios |

Per Maven Settings/POM Reference and Maven Resolver's `RepositoryPolicy` API, `warn` is the **common default**. That default favors compatibility across diverse repositories, yet **is not the strongest control for CI requiring strict integrity**.

### 3.1. Does `fail` always mean "nothing is downloaded"?

`fail` is **policy enforcement behavior when Resolver verifies checksums during resolution/transport**. Maven may already have received data or attempted to fetch the checksum before deciding to fail. Do not interpret `fail` as always preventing any bad bytes from temporarily touching disk. What matters is **never treating an unverified download as a successful resolution**.

Analyze logs to identify which artifact/metadata failed. An error on a **dependency POM**, **plugin JAR**, or **`maven-metadata.xml`** can halt the build **before the compile phase**, even when Java source code has no errors.

### 3.2. What does `warn` mean?

`warn` typically logs messages such as "checksum validation failed" or "checksum missing", yet Maven may continue. That **does not prove the file is safe**. Warnings remain signals that need investigation, especially since releases are expected to be immutable.

If a team uses `warn`, at least collect/monitor warnings, locate the offending repository, and transition toward `fail` after fixing the source. Do not treat `BUILD SUCCESS` as an integrity certification when logs contain checksum warnings.

### 3.3. Why not use `ignore` to fix errors?

If a checksum mismatches because a proxy returned a different JAR than the `.sha1`, switching `checksumPolicy` to `ignore` merely **masks the symptom**. The project may load unexpected classes, causing `ClassNotFoundException`, API mismatches, or security risks. The real fix is reconciling the source artifact, metadata, mirrors, and cache.

**Never copy `<checksumPolicy>ignore</checksumPolicy>` into a POM just to pass CI.** Doing so removes an error-detection guardrail without fixing the repository contents.

## 4. Where is checksum policy configured?

Maven can receive repository definitions from `pom.xml`, parent POMs, the super POM, or `settings.xml` (e.g., profiles in settings). Each repository has policies for **releases** and **snapshots**, and inside those policies sits `checksumPolicy`.

### 4.1. Fragment in `pom.xml`: `repositories`

```xml
<repositories>
    <repository>
        <id>company-artifacts</id>
        <url>https://repo.example.org/maven/public</url>
        <releases>
            <enabled>true</enabled>
            <updatePolicy>daily</updatePolicy>
            <checksumPolicy>fail</checksumPolicy>
        </releases>
        <snapshots>
            <enabled>true</enabled>
            <updatePolicy>always</updatePolicy>
            <checksumPolicy>fail</checksumPolicy>
        </snapshots>
    </repository>
</repositories>
```

This is a **fragment** placed inside `<project>` of a POM, **not a complete POM**. `https://repo.example.org/maven/public` is an **illustrative URL**; replace it with a real organization-controlled repository. Do not try downloading from the example domain and confuse DNS failure with checksum mismatch.

Meaning:

- `<releases>` specifies how artifacts with release versions are handled.
- `<snapshots>` specifies how versions ending in `-SNAPSHOT` and snapshot metadata are handled.
- `<enabled>` enables/disables that artifact kind on the repository.
- `<updatePolicy>` governs when Maven checks for metadata/artifact updates per policy.
- `<checksumPolicy>` governs the reaction when a checksum is missing or mismatches.

The `<releases>` and `<snapshots>` blocks are **independent**: a repository can allow only releases or only snapshots. Never place `<checksumPolicy>` inside individual `<dependency>` entries in `<dependencies>` as if it were a per-dependency attribute.

### 4.2. Fragment for `pluginRepositories`

Maven must also download **build plugins** such as `maven-compiler-plugin`, `maven-surefire-plugin`, `maven-resources-plugin`, and plugin dependencies.

```xml
<pluginRepositories>
    <pluginRepository>
        <id>company-plugins</id>
        <url>https://repo.example.org/maven/plugins</url>
        <releases>
            <enabled>true</enabled>
            <checksumPolicy>fail</checksumPolicy>
        </releases>
        <snapshots>
            <enabled>false</enabled>
        </snapshots>
    </pluginRepository>
</pluginRepositories>
```

This is also only a **POM fragment**. Strict configuration in `<repositories>` alone **does not necessarily** cover all plugin sources. When auditing build integrity, identify **which repositories actually serve both dependencies and plugins**.

### 4.3. Placing repositories in `settings.xml`

Many organizations want one repository manager for all projects. Repository configuration can then live in **user/global settings** instead of being repeated in every POM:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0
                              https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <profiles>
        <profile>
            <id>checksum-strict</id>
            <repositories>
                <repository>
                    <id>company-artifacts</id>
                    <url>https://repo.example.org/maven/public</url>
                    <releases>
                        <enabled>true</enabled>
                        <checksumPolicy>fail</checksumPolicy>
                    </releases>
                    <snapshots>
                        <enabled>true</enabled>
                        <checksumPolicy>fail</checksumPolicy>
                    </snapshots>
                </repository>
            </repositories>
            <pluginRepositories>
                <pluginRepository>
                    <id>company-plugins</id>
                    <url>https://repo.example.org/maven/plugins</url>
                    <releases>
                        <enabled>true</enabled>
                        <checksumPolicy>fail</checksumPolicy>
                    </releases>
                    <snapshots>
                        <enabled>false</enabled>
                    </snapshots>
                </pluginRepository>
            </pluginRepositories>
        </profile>
    </profiles>
    <activeProfiles>
        <activeProfile>checksum-strict</activeProfile>
    </activeProfiles>
</settings>
```

This is a **minimal structurally complete `settings.xml` example**, yet it uses **nonexistent URLs**. To use it, replace URLs with live endpoints, merge with existing settings, and verify access permissions. **Do not overwrite personal/CI settings just to run the example** if they already hold proxies, mirrors, and credentials.

A profile inside `<profiles>` **must be activated** for its repositories to apply; the example activates it explicitly with `<activeProfiles>`. If the profile is inactive, `<checksumPolicy>` rules inside it **do not automatically take effect**.

**Configuration warning:** `settings.xml` also contains `<mirrors>` and `<servers>`. Mirrors change the actual endpoint Maven uses; credentials can bind to repository/mirror IDs. Inspect effective settings and logs to verify where files are actually downloaded from rather than assuming a POM URL is the final connection URL.

### 4.4. Difference between repositories and mirrors

`<repositories>` / `<pluginRepositories>` define sources Maven can use; `<mirrors>` can **replace** one or more endpoints via `<mirrorOf>`. If an enterprise configures a global mirror with `mirrorOf=*`, checksum errors may originate from the **repository manager/mirror**, not Central, even if the POM never mentions an internal repository.

Example **mirror fragment** in settings:

```xml
<mirrors>
    <mirror>
        <id>company-mirror</id>
        <mirrorOf>*</mirrorOf>
        <url>https://repo.example.org/maven/proxy</url>
    </mirror>
</mirrors>
```

This is a placeholder endpoint. A mirror changes the actual download route; it is not a `checksumPolicy=ignore` switch and cannot fix broken checksums on a repository manager. With mirrors, reconcile **effective repository policies** and server logs at the real endpoint, especially when POM, settings, super POM, and profiles all define repositories.

### 4.5. Releases and snapshots differ during update checks

A **release** like `1.2.3` is normally expected to be immutable. If a server **overwrites the contents** of `demo-lib-1.2.3.jar` without updating `.sha1`, a checksum mismatch can appear.

A **snapshot** like `1.2.4-SNAPSHOT` can be republished through timestamped snapshot metadata and update policies. Maven reads `maven-metadata.xml` to select the concrete snapshot. If metadata, POM, JAR, and checksums in a proxy cache are **out of sync**, missing-artifact errors or checksum mismatches can occur.

`updatePolicy` and `checksumPolicy` are **two different policies**:

| Setting | Question answered |
| --- | --- |
| `updatePolicy` | When does Maven check whether metadata/artifacts have updated versions? |
| `checksumPolicy` | When a file is checked and its checksum is missing/wrong, how should Maven respond? |
| `<enabled>` | Are releases/snapshots permitted from this repository? |

**Changing `updatePolicy=always` will not fix a bad checksum by itself.** It only affects when updates/checks happen; the artifact source must still be consistent.

## 5. Maven CLI: `-C` and `-c`

Maven supports the CLI options:

```text
-C, --strict-checksums  Fail the build if checksums don't match
-c, --lax-checksums     Warn if checksums don't match
```

How to run a normal project in strict verification mode:

```bash
mvn -B -C clean verify
```

Where:

- `-B` enables **batch mode** for CI/non-interactive logs.
- `-C` or `--strict-checksums` requires **failing on checksum mismatch** during resolution.
- `clean verify` runs the build lifecycle through the `verify` phase; it is not a digital signature scanner itself.

In environments investigating compatibility with legacy repositories:

```bash
mvn -B -c clean verify
```

`-c` switches mismatches to **warnings** instead of strict failures. **Do not use `-c` as a permanent fix** when an artifact is suspected of corruption. `-C` and `-c` are **mutually exclusive choices**; never pass both in one command and guess which wins.

Even when `checksumPolicy=fail` is configured in repository policies, still note **actual CLI flags** during diagnostics. Maven/Resolver versions, profiles, mirrors, and session configuration can influence effective policies; do not assume one XML line in an unused repository controls the entire build session. In CI, prefer consistent rules verified on machines running the real Maven version.

### 5.1. Related flags that are not checksum policies

| Flag | Effect | Do not mistake it for |
| --- | --- | --- |
| `-C` / `--strict-checksums` | Fail when checksum checks fail | Digital signatures authenticating the publisher |
| `-c` / `--lax-checksums` | Warn on checksum mismatch | Guaranteeing the artifact is healthy |
| `-U` | Asks Maven to check updates per applicable mode; helpful for snapshots and cached failures | Fixing a server returning inconsistent JARs/checksums |
| `-o` | Offline: do not download from remotes | Verifying every cached artifact carries a trusted signature |
| `-e` | Prints deeper error details/stacktraces | Replacing URL and byte inspection |
| `-X` | Detailed debug log | Data safe to post publicly |
| `-s` | Uses a specified user settings file | Automatically activating all profiles in that file |
| `-Dmaven.repo.local=...` | Selects a dedicated local repository for the build | Changing remote checksum policies |

If you run `mvn -C -o verify`, any uncached dependency/plugin will not be downloaded; Maven may fail **because of offline mode**, not a checksum mismatch. When an artifact is already cached, strict flags **do not guarantee re-downloading every artifact and checking against an independent source** in all situations; Resolver has its own mechanisms for local caching and internal checks. Do not treat a passing offline run as proof that all local files were re-compared against current remote checksums.

## 6. An artifact download and verification workflow

Typical conceptual flow:

```text
Maven needs artifact G:A:V
          |
          v
Check local repository and metadata cache
          |
      usable?  ----- yes -----> Use suitable local data
          |
          no
          v
Select effective repository/mirror and policy
          |
          v
Connect HTTPS / download POM, JAR, or metadata
          |
          v
Obtain expected checksum (sidecar / headers / supported mechanism)
          |
          v
Compute checksum from downloaded data
          |
    +-----+----------------------+----------------------+
    | match                      | mismatch             | missing
    v                            v                      v
Accept data             Apply checksumPolicy     Apply checksumPolicy
                         fail / warn / ignore     fail / warn / ignore
```

This diagram **simplifies** Maven Resolver internals: it does not claim Maven always opens a separate `.sha1` URL, always follows one fixed file order, or handles caching identically between Maven 3 and Maven 4. Depending on transport, checksums can be supplied in multiple ways; sessions can carry additional policies.

### 6.1. Which files can require checksums?

- Main artifacts: `.jar`, `.war`, `.zip`, `.pom`, or other packaging.
- POM metadata needed to compute the dependency graph.
- `maven-metadata.xml` used to resolve versions/snapshots.
- Plugin artifacts and plugin dependencies.
- Other resources/artifacts handled by Resolver through the same mechanism.

Because Maven must resolve POMs, parents/BOMs, and build plugins **before compilation** in many builds, checksum errors can happen **as early as `mvn validate` or plugin startup**. Not every download failure means the Java compiler corrupted a JAR.

### 6.2. `missing checksum` vs. `checksum mismatch`

**Missing checksum**: Resolver could not retrieve an expected checksum via supported methods. The server may not publish sidecars, a proxy may strip checksum responses, or the repository may lack complete metadata. If `fail` policy requires a checksum, resolution can stop.

**Checksum mismatch**: Resolver obtained an expected checksum, yet the hash computed from received data **differs**. Investigate consistency of bytes and checksums: truncated upload, unsynced cache, proxy serving the wrong file, repository overwriting an artifact without updating its sidecar, or tampering.

**404 artifact**: The requested POM/JAR **does not exist at the GAV path** on the chosen repository. That is *not found*, not automatically a checksum mismatch. A 404 can also occur when Maven requests a **checksum sidecar** while the main artifact still downloads; inspect **which URL returned 404** before concluding.

## 7. Java 17 project to practice strict checksums

This exercise uses a real JAR dependency from Maven Central so Maven has reason to **download dependencies and associated POMs/plugins**. Meanwhile, Java code computes SHA-256 of a known string to illustrate hashing principles.

**Two layers must not be confused:**

1. **`mvn -C`**: Maven Resolver checks checksums when resolving artifacts from repositories. This is the feature we are studying.
2. **`MessageDigest` in Java**: the program computes a hash of in-memory data, **purely to demonstrate the principle**. It neither configures nor replaces Maven's `checksumPolicy`.

### 7.1. Project structure

```text
checksum-policy-demo/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── org/
                └── example/
                    └── ChecksumApp.java
```

Prerequisites: Java 17+, Maven 3.9.x (or compatible), and permission to download artifacts from trusted repositories. No sensitive data files required.

### 7.2. Complete `pom.xml` file

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>checksum-policy-demo</artifactId>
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
        </plugins>
    </build>
</project>
```

**Explanation:**

- The POM declares JAR artifact `commons-lang3:3.14.0` so Maven actually **resolves/downloads** it from a repository.
- No custom repository URL is declared in this POM: it uses Maven Central or whatever mirror/settings your environment configures.
- The project uses `maven.compiler.release=17`, and Compiler Plugin has a pinned version.
- The project **does not** need to adjust `checksumPolicy` in the POM to test `-C`; the strict flag is applied to the Maven invocation.
- No complex build plugins or internal servers; suitable as a reproducible lesson on a networked machine.

### 7.3. File `src/main/java/org/example/ChecksumApp.java`

```java
package org.example;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import org.apache.commons.lang3.StringUtils;

public final class ChecksumApp {
    private ChecksumApp() {
    }

    private static String sha256(String value)
            throws NoSuchAlgorithmException {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        return HexFormat.of().formatHex(digest.digest(bytes));
    }

    public static void main(String[] args)
            throws NoSuchAlgorithmException {
        String message = StringUtils.upperCase("maven checksum demo");
        String expected =
                "ba7816bf8f01cfea414140de5dae2223"
                + "b00361a396177a9cb410ff61f20015ad";

        System.out.println(message);
        System.out.println("sha256(abc)=" + sha256("abc"));
        System.out.println("unchanged=" + expected.equals(sha256("abc")));
        System.out.println("tampered=" + expected.equals(sha256("abd")));
    }
}
```

`MessageDigest`, `StandardCharsets`, and `HexFormat` are **JDK 17** APIs. `StringUtils` is imported directly from `commons-lang3`. Filename, package, and class match the directory structure. The SHA-256 hash of the ASCII string `"abc"` is a **well-known test vector**, so the output does not depend on timezone, OS, or locale.

### 7.4. Run Maven in strict mode

In the project directory:

```bash
java -version
javac -version
mvn -version
mvn -B -C clean package
```

Against a valid Maven Central/mirror serving consistent artifacts and checksums, the commands above are **expected to build successfully**. `-C` does not try to manufacture errors: it simply turns checksum mismatches into build failures if they occur.

To run the program with its dependency classpath, use Maven Exec Plugin with a pinned version:

```bash
mvn -B -C -q org.codehaus.mojo:exec-maven-plugin:3.5.1:java -Dexec.mainClass=org.example.ChecksumApp
```

**Exact stdout of the Java code** (excluding Maven logs):

```text
MAVEN CHECKSUM DEMO
sha256(abc)=ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
unchanged=true
tampered=false
```

Explanation:

1. Unmodified `"abc"` produces the checksum matching `expected`, so `unchanged=true`.
2. `"abd"` differs by one byte so the checksum differs, giving `tampered=false`.
3. The Java part **does not corrupt any artifact** and is not a test verifying Maven actually hits a checksum mismatch; it illustrates the mathematical meaning of checksum comparison.
4. Earlier, Maven resolved POMs/JARs/plugins under policy while running the build with `-C`.

**Do not** run `java -cp target/classes org.example.ChecksumApp` without supplying external JARs: `commons-lang3` will be missing at runtime. Maven Exec Plugin supplies the project dependency classpath for the main class.

### 7.5. Testing with an isolated local repository without touching the main cache

If you want to watch Maven **re-download** dependencies/plugins from repositories into an independent cache:

```bash
mvn -B -C -Dmaven.repo.local=.m2-checksum-lab clean package
```

`.m2-checksum-lab` is a **test local Maven repository**, a relative path in the execution environment. Use a fresh empty directory so Maven must download artifacts; do not add this directory to Git. Your other builds using `~/.m2/repository` are not forcibly modified.

Across Windows PowerShell, Linux, and macOS, Maven accepts the `-D` option in the same form. Relative paths may be interpreted relative to the process working directory; run from the project directory as instructed. For reproducible CI, pick an explicit absolute path inside a CI-managed workspace/cache.

**Warning:** a separate local repository also re-downloads all required plugins/dependencies; the command is not meant as a way to "purge" all production caches. If a repository has a **real integrity error**, strict mode will catch it and no command in this lesson forces it past the error.

### 7.6. Inspecting cache files solely for diagnostics

With standard repository layout, after a successful download, artifacts may sit at:

```text
~/.m2/repository/org/apache/commons/commons-lang3/3.14.0/
    commons-lang3-3.14.0.jar
    commons-lang3-3.14.0.pom
    ... metadata/checksum/tracking files depending on Resolver
```

File structure may differ if Maven Resolver uses a **split local repository** or different cache configuration. Therefore, do not write production scripts assuming fixed local repo internals; Maven docs recommend using Resolver APIs for tool-scale repository operations.

Do not directly edit `.jar`, `.pom`, or checksum sidecars to try forcing errors on a work machine; doing so can corrupt caches of other projects. To test checksum errors end-to-end in a lab, use a **test HTTP repository you control**, non-sensitive test artifacts, and a completely separate local repo without reusing real mirrors/credentials.

## 8. Distinguishing download error messages

Signs that can appear in Maven logs:

| Symptom | Possible issue type | Investigation direction |
| --- | --- | --- |
| `Checksum validation failed` | Downloaded bytes differ from expected checksum | Repository/mirror/proxy cache, artifact, and checksum sidecar |
| `Checksum failure` | Strict policy blocked invalid data | Verify authoritative source and fix mismatch; do not weaken policy |
| `Checksum not available` / missing | Expected checksum not received | Server publish, sidecar/headers, proxy path, checksum policy |
| `Could not find artifact ...` | Artifact missing at chosen repo/version | GAV, version, releases/snapshots enabled, repository URL |
| `401 Unauthorized` | Missing or wrong credentials | `settings.xml` servers, ID, repo manager permissions |
| `403 Forbidden` | Access denied | ACL, token scopes, mirror/repository permissions |
| `407 Proxy Authentication Required` | Proxy requires authentication | Proxy settings, corporate network |
| `Unknown host` / DNS error | Failed hostname resolution | URL, DNS, VPN, network |
| TLS/PKIX handshake error | TLS trust/chain/certificate issue | JDK truststore, CA, endpoint cert; do not skip TLS validation |
| Timeout / connection reset | Network or server interrupted | Connectivity, proxy, repository status, controlled retry |
| `maven-metadata.xml` fails to download | Metadata index/version/snapshot error | Repository metadata/proxy cache, `updatePolicy` |
| `.lastUpdated` related to artifact | Resolver recorded caching info for failed resolution | GAV/URL, cached error kind, update interval; do not assume mismatch |
| SHA mismatch on one machine, OK on another | Different local cache/mirror/route or inconsistent artifact | Compare actual URLs, hashes, settings, cache |
| `Unsupported checksum algorithm` | Resolver/transport/config expects unsupported algorithm | Maven/Resolver version, checksum algorithms, server config |

**Real logs may differ noticeably from the table wording**, depending on Maven 3/4, Resolver transport, plugins, and servers. Do not diagnose from the single word `checksum`; read the **URL, artifact GAV, file type, repository ID, and root cause**.

### 8.1. Is `.lastUpdated` a corrupted checksum?

No. Maven Resolver has a mechanism to **cache failed resolution results**. For certain *not found* errors, it may create a `.lastUpdated` file in the local repository recording prior query state. That information is **not** a checksum file and does not by itself prove an artifact had corrupted bytes.

In Maven 3, artifact-not-found errors are normally cached per policy; transfer/network errors follow different caching rules. Check the exact **original error line** before deleting any cache.

### 8.2. Missing artifacts and missing checksums are easily confused

Suppose Maven tries to download:

```text
https://repo.example.org/maven/public/org/example/lib/1.2.3/lib-1.2.3.jar
https://repo.example.org/maven/public/org/example/lib/1.2.3/lib-1.2.3.jar.sha1
```

These are **illustrative URLs**. If the second URL returns 404 while the first JAR URL returns full bytes, that is a **missing checksum sidecar** situation. If the first JAR URL returns 404, that is a **missing artifact**, not a "checksum mismatch". `fail`/`warn`/`ignore` policy decides what happens when the expected checksum is missing, yet cannot conjure a nonexistent artifact.

### 8.3. Overwritten releases are a noteworthy warning sign

If a release version `1.2.3` was cached earlier yet the repository suddenly returns a different JAR under the **same GAV**, investigate possible deploy overwrites, proxy cache bugs, or publisher compromise. In modern artifact management, **immutable releases** are a top priority practice. Do not simply pick `warn` to accept two differing `1.2.3` builds.

## 9. Safe runbook for resolving checksum mismatches

### Step 1 — Capture sufficient incident details

From Maven logs, record:

- Maven/JDK version: `mvn -version`.
- Exact command and flags: `-C`, `-c`, `-U`, `-o`, `-s`, profiles.
- Project/module and artifact coordinates: `groupId:artifactId:version:type`.
- Actual remote path, repository ID, and mirror ID if any.
- Failing file: JAR, POM, plugin, BOM, or `maven-metadata.xml`.
- **Expected** checksum and **computed** checksum if provided in logs; never share secrets.

**Do not post full debug logs** to public issues if they contain tokens, internal URLs, or credentials.

### Step 2 — Verify which repositories Maven is actually using

Check:

```bash
mvn -version
mvn help:effective-settings
mvn help:effective-pom -Doutput=effective-pom.xml
```

Help Plugin goals may need to resolve plugins first; if that plugin itself hits a checksum error, Help Plugin may also fail. In that case read `settings.xml`, POMs, parents, `.mvn/maven.config`, and existing logs directly.

Identify:

- Project `<repositories>` and `<pluginRepositories>`.
- User/global `settings.xml` and active profiles.
- Mirrors with `<mirrorOf>` replacing repository URLs.
- Effective release/snapshot `enabled` and `checksumPolicy`.
- Whether a repository manager proxies Maven Central or serves internal artifacts.
- Access permissions and endpoint TLS.

**Remember:** a repository URL in the POM is not necessarily the real endpoint if a mirror is active.

### Step 3 — Classify the error before changing anything

Check whether it is:

1. **Mismatched checksum**: same file received yet hash differs from server value.
2. **Missing checksum**: server did not supply an expected hash.
3. **Missing artifact**: main URL returned 404.
4. **Auth/network/TLS**: file could not be downloaded properly.
5. **Stale metadata/cache**: cached metadata or failure no longer reflects the remote.
6. **Inconsistent artifact version**: overwritten release or unsynced snapshot metadata.

Only cases 1 and 2 belong directly to checksum policy. Other cases may appear alongside them and require different fixes.

### Step 4 — Inspect the publishing source and mirror/proxy cache

For internal repositories:

- Check the original publication on the repository manager to verify the artifact and matching checksum exist.
- Compare the hash of the **source artifact** against the hash of the **artifact served by the proxy**.
- Check whether a deploy/upload was interrupted or overwritten.
- For snapshots, verify timestamped metadata, POM/JAR/checksums belong to the same valid publish.
- If a proxy cache serves an old artifact with a new checksum, **invalidate the cache on the proxy** via admin procedures instead of only editing the POM.
- If the repository server does not publish checksums, fix the server/deploy plugin publishing configuration and repo policies; **do not weaken policies on clients**.

Maven Central may be proxied through Nexus/Artifactory or another tool. If you use a mirror, the fact that upstream Central is healthy **does not prove** the company's mirror/cache is healthy.

### Step 5 — Rule out the local cache without breaking other projects

To compare against the current local repo, run the build **only against a separate test cache**:

```bash
mvn -B -C -Dmaven.repo.local=.m2-checksum-diagnostic clean verify
```

If results differ from the old cache, stale cached metadata/artifacts or differing origins may be involved. Continue comparing URLs, artifact bytes, and Resolver tracking before declaring root cause.

If a specific artifact in the cache is confirmed corrupted, **manage/remove only the exact coordinate entry** via approved procedures after ensuring no other builds are using it, then re-download from the fixed repository. Never do:

```text
Not recommended:
  Delete all of ~/.m2/repository
  Wipe the entire repository manager cache
  Manually edit .jar/.pom or .sha1 files to force checksums to match
```

Local repositories can use locking and advanced layouts; manual edits can break synchronization across processes. Best to use a separate cache for diagnostics, or proper artifact management tools.

### Step 6 — Re-run strict after fixing the source

```bash
mvn -B -C -U clean verify
```

`-U` can make Maven re-check snapshot/updates and certain cached-failure situations per version rules; it **cannot fix bad checksums on the server**. If the mismatch persists, keep fixing the source/proxy. If building with a separate cache passes while the old cache fails, identify why the old cache differs instead of switching everything to `ignore`.

Declare resolved only when:

- Checksum errors **no longer occur** under strict policy against a **controlled source and cache**.
- Artifact/version and repository origin match expectations.
- Unit/integration/build checks pass after the change.
- No temporary workarounds like `-c` or `checksumPolicy=ignore` remain forgotten in the pipeline.

## 10. Manual hashing commands for investigation (not a Maven Resolver substitute)

If you already have an artifact copy you are **authorized** to inspect on disk, you can compute hashes to compare. The commands below run **on existing files**; they neither download artifacts nor verify publisher origin.

### Linux

```bash
sha256sum path/to/artifact.jar
sha1sum path/to/artifact.jar
```

### macOS

```bash
shasum -a 256 path/to/artifact.jar
shasum -a 1 path/to/artifact.jar
```

### Windows PowerShell

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath ".\path\to\artifact.jar"
Get-FileHash -Algorithm SHA1 -LiteralPath ".\path\to\artifact.jar"
```

If a repository publishes a SHA-1 checksum, compare **SHA-1 against SHA-1** of the exact bytes; never compare a SHA-256 hash against a `.sha1` file and conclude mismatch. Differences can come from fetching the wrong version, a modified file, or inconsistent proxy responses. If an artifact contains internal data, never upload it to external hash-checking services without authorization.

### 10.1. Hashing in Java 17

In the section 7 example, Java:

```java
MessageDigest digest = MessageDigest.getInstance("SHA-256");
byte[] bytes = "abc".getBytes(StandardCharsets.UTF_8);
String hex = HexFormat.of().formatHex(digest.digest(bytes));
```

This is a **fragment** that already appeared in the complete Java program. It illustrates digest computation. In practice, when hashing large files, stream bytes instead of loading entire files into RAM; Maven Resolver runs its own transport/integrity pipeline.

### 10.2. Do not "fix" by rewriting checksum sidecars yourself

If you write a new `.sha1` for a corrupted artifact just to make the hashes match, that **does not restore the valid artifact**. It merely turns "anomalous data + old checksum" into "anomalous data + newly generated checksum". To ensure integrity, compare against a **verified copy from a trusted source**, or redeploy a valid signed artifact through an approved workflow.

## 11. Advanced option: trusted checksums

Checksums supplied alongside data from the **same remote repository** protect partly against transfer corruption, yet do not protect if the repository **and checksum** are replaced together.

Maven Resolver provides an **Expected/Trusted Checksums** mechanism when an **independent trusted checksum source** is needed. The idea:

1. The team maintains a list of expected artifact checksums in a managed, change-controlled source.
2. Maven Resolver computes checksums from received artifacts or local bytes.
3. Resolver checks against the **trusted** list, rather than trusting only checksums served alongside the artifact.
4. Policy can fail on mismatch or when required checksums are missing, depending on configuration.

Example option described in Resolver documentation:

```text
-Daether.artifactResolver.postProcessor.trustedChecksums.failIfMissing=true
```

This is **one setting of the trusted-checksum post-processor**, **insufficient by itself to enable a complete trusted checksums setup**. You must configure the source, algorithm, checksum data, and Resolver compatibility per your running version's documentation. Do not drop this single line into a build and claim all dependencies are verified.

**When is it needed?** Environments requiring strict supply chain controls, sensitive builds, artifact pinning, or third-party repositories. For normal projects, high-value foundations remain **HTTPS + trusted repository manager + strict checksums + immutable releases + CI logs**.

## 12. Operational and security pitfalls

### 12.1. Maven can use cache; strict does not mean scanning the whole repo

A `mvn -C verify` build may not download a dependency already in cache. When no transport occurs for that file, do not assume it is always re-checked against remote checksums. Maven Resolver has mechanisms to check local bytes in some contexts, yet there is no simple guarantee like "`-C` scans all of `~/.m2` before every build".

When investigating a suspected corrupted artifact, use a **fresh test local repo** or trusted checksums; do not rely solely on a passing run using an old cache.

### 12.2. Proxies can cause checksum mismatches even when the source is fine

A repository proxy cache may hold an artifact version and checksum from **two different publish times**, especially if a release was overwritten. Therefore:

- Ask repository manager admins about invalidating/resyncing **that specific artifact**.
- Compare origin and proxy using authorized data.
- Check policies blocking release overwrites and snapshot configurations.
- Never disable strict mode on clients to work around an infrastructure bug that can affect the whole team.

### 12.3. SSL errors, credentials, and checksums are separate layers

- TLS certificate errors require checking truststore/CA, endpoint, JDK, and proxy; **never disable TLS validation**.
- 401/403 errors require configuring `servers`/credential IDs and access permissions; **do not edit `checksumPolicy`**.
- Artifact 404 errors require checking GAV/URL/release-snapshot policies; **do not edit `checksumPolicy`**.
- Checksum mismatches require checking bytes and source hashes; **do not tweak passwords without basis**.

### 12.4. Broken metadata and sidecars can mask another problem

`maven-metadata.xml` helps Maven pick snapshot timestamps, available versions, and plugin metadata. If metadata is stale or mismatched against real files, errors can surface as missing artifacts, metadata download warnings, or checksum mismatches. Do not immediately conclude "broken JAR" when **the file mentioned in the log is metadata**.

### 12.5. A checksum check is not a CVE scan

`checksumPolicy` does not check whether a library has security vulnerabilities, violates licenses, altered APIs, or whether the publisher is trustworthy. A JAR with a valid checksum can still contain malicious code **if the checksum/artifact source was compromised**. Keep controls separate: artifact integrity, provenance/signatures, vulnerability scanning, dependency version pinning, SBOM, and runtime testing.

## 13. Writing team configuration: CI, dev, and repository manager

### 13.1. CI: keep strict mode

A minimal pipeline:

```bash
mvn -B -C clean verify
```

When using an isolated cache environment:

```bash
mvn -B -C -Dmaven.repo.local=.m2-ci-cache clean verify
```

In real CI, align caches with workspace and runner cache key/locking policies. Pipeline platforms may provide a standard Maven repository path; avoid forcing all runners onto arbitrary shared paths.

### 13.2. Developer: preserve diagnostics

During development:

```bash
mvn -C clean test
```

On failure, try:

```bash
mvn -C -e clean test
mvn -C -X clean test
```

`-X` helps inspect repository/mirror resolution, yet prints very long logs. Never share logs containing sensitive data without reviewing first.

### 13.3. Repository manager: fix the right source

Admins should ensure:

- Release publishing is consistent and immutable; snapshot metadata stays valid.
- Artifacts/POMs/metadata/checksums are written and served atomically.
- Mirror/proxy caches never return files from mismatched publish runs.
- HTTPS and access permissions are properly configured.
- Where checksums are missing, update server publishing rather than asking clients to disable checks.

**A strict client policy cannot compensate for a repository serving bad data.** Integrity is trustworthy only when both client and server are configured responsibly.

## 14. Q&A and real-world scenarios

### Scenario 1: `checksumPolicy=fail`, yet a repository has no `.sha1`

**Analysis:** If Resolver cannot obtain an expected checksum via any supported method, strict policy may halt resolution. However, **not seeing a `.sha1` file in a browser is not enough** to conclude no checksum exists, because transport may deliver checksums another way.

**Action:** check Maven/Resolver logs, verify checksum responses/sources and repository publishing policy; collaborate with repo admins. Do not switch `fail` to `ignore`.

### Scenario 2: `mvn package` passes, `mvn -C package` fails

**Analysis:** Likely the default/`warn` policy allowed continuing despite an artifact/checksum failure, whereas the strict flag blocked it. Also verify **which exact artifacts were downloaded in both runs**, because caching/`updatePolicy` and profiles can make two runs non-equivalent.

**Action:** record Maven version, URLs, local repo, flags, and expected/actual hashes; use a test cache when needed to compare.

### Scenario 3: CI fails only on another machine

**Analysis:** CI may use different mirrors, settings, JDK, or local repo. Identical `pom.xml` files do not guarantee identical artifact download paths.

**Action:** compare `help:effective-settings`, mirror IDs, `-C`, repository policies, local caches, and actual URLs before editing the POM.

### Scenario 4: A release version's bytes changed while `.sha1` did not

**Analysis:** This is a textbook mismatch. Never regenerate the checksum from the new JAR without verifying which build is authentic and who is authorized to alter releases.

**Action:** check repository audit logs, publisher, immutable release policy, and canonical artifact; restore from a trusted source or release a new version.

### Scenario 5: Stale snapshot metadata causes 404

**Analysis:** Maven may receive metadata pointing to a snapshot build that was cleaned up or not yet replicated, returning 404 for that JAR. There is no basis to blame JAR checksums.

**Action:** resync metadata and storage on the repository manager, verify `updatePolicy`, and clean cache narrowly if needed.

### Scenario 6: Checksum warning on a build plugin, not a dependency

**Analysis:** Maven must resolve both plugins and dependencies. If logs mention `maven-compiler-plugin`, the issue may lie in plugin repositories or configured mirrors.

**Action:** check `<pluginRepositories>` and mirror/effective settings, not just `<repositories>` in the POM.

### Scenario 7: Already downloading over HTTPS—do you still need checksums?

**Analysis:** HTTPS protects transport between client and TLS endpoint; checksums detect certain corruption/inconsistencies in served artifacts and caches. Neither replaces publisher signatures/trusted checksums if the server itself is compromised.

**Action:** combine HTTPS, strict checksums, immutable releases, and trusted provenance controls where needed.

## 15. Checksum failure investigation checklist

- [ ] Identify Maven/JDK versions, exact command, and flags (`-C`, `-c`, `-U`, `-o`, `-s`).
- [ ] Distinguish whether the failing file is a **JAR**, **POM**, **plugin**, or **metadata**.
- [ ] Record exact artifact GAV, repository/mirror ID, and download URL.
- [ ] Distinguish **missing checksum**, **mismatch**, **missing artifact**, network/TLS/auth, and stale metadata.
- [ ] Check `<releases>`/`<snapshots>` policies on the corresponding repository.
- [ ] Inspect POM, settings, and active profiles, especially corporate mirrors.
- [ ] Do not assume `checksumPolicy=warn` or `BUILD SUCCESS` confirms integrity.
- [ ] Do not switch to `ignore` to push a build past an error without investigating.
- [ ] Compare hashes **of the same algorithm** across source/proxy/client when needed; never mix SHA-1 and SHA-256.
- [ ] Never rewrite checksum sidecars of suspected corrupted artifacts to force a match.
- [ ] Check repository manager publishing/overwrite/replication and cache consistency.
- [ ] Use an isolated test local repository instead of deleting all of `~/.m2/repository`.
- [ ] After fixing the source, run strict `mvn -B -C clean verify` against a controlled cache and endpoint.
- [ ] For sensitive CI, consider trusted checksums/digital signatures alongside provenance/SBOM supply chain controls.
- [ ] Document root cause and remediation, not merely that the Maven command exited green.

## 16. Knowledge check

**Question 1.** What are the three values of `checksumPolicy`?  
**Answer:** `fail`, `warn`, `ignore`. `fail` blocks on missing/bad checksums per policy; `warn` warns; `ignore` skips checks.

**Question 2.** How do `-C` and `-c` differ?  
**Answer:** `-C` enforces strict checksums, failing on mismatch; `-c` uses warning mode.

**Question 3.** Is a `.jar.sha1` file beside a `.jar` proof that the artifact comes from a trusted origin?  
**Answer:** No. Hashes help verify integrity; if the same compromised source alters both artifact and checksum, independent signatures/trusted checksums/provenance are needed.

**Question 4.** Does `updatePolicy=always` replace `checksumPolicy=fail`?  
**Answer:** No. Update policy governs when updates are checked, whereas checksum policy governs how missing/bad hashes are handled.

**Question 5.** Why cannot `mvn -C -o verify` prove every artifact was re-verified against fresh remote checksums?  
**Answer:** Offline mode does not contact remotes and may use cached files; strict mode does not automatically scan all cached artifacts against an independent source.

**Question 6.** The POM uses Maven Central, yet logs show an internal repository URL. Why?  
**Answer:** `settings.xml` may configure a mirror or repository profile overriding the actual source.

**Question 7.** Can a checksum mismatch on a `.pom` fail a build before compilation?  
**Answer:** Yes. Maven must read parent/BOM/dependency POMs and plugin metadata to assemble the build model.

**Question 8.** Does a `.lastUpdated` file in the local repository always mean a bad checksum?  
**Answer:** No. Resolver uses it to cache failed resolution attempts; check the underlying failure type.

**Question 9.** If a proxy returns an old artifact with a new checksum, how do you fix it?  
**Answer:** Investigate/invalidate the proxy cache for that exact artifact and the publishing source; do not weaken `checksumPolicy`.

**Question 10.** Should you change policy on every project to `ignore` to silence checksum warnings from a company repo?  
**Answer:** No. Fix repository publishing, checksum sidecars/headers, or proxy consistency; `ignore` hides errors.

**Question 11.** If a repository does not return checksums yet you want `fail`, what should you do first?  
**Answer:** Inspect how Resolver obtains expected checksums, server configuration, and publishing workflows; standardize the repository to supply reliable checksums.

**Question 12.** Why does the Java demo hashing `"abc"` with SHA-256 not prove Maven actually downloaded a bad JAR?  
**Answer:** The Java demo only illustrates hash comparison on local data; Maven Resolver and `-C` are what verify repository artifacts during resolution.

## 17. Official documentation and references

1. [Apache Maven — Settings Reference: repositories, releases/snapshots, and checksumPolicy](https://maven.apache.org/settings.html)
2. [Apache Maven — POM Reference: repository checksumPolicy](https://maven.apache.org/pom.html)
3. [Apache Maven Embedder — CLI Options Reference (`-C`, `-c`)](https://maven.apache.org/ref/3.9.5/maven-embedder/cli.html)
4. [Apache Maven Resolver — Checksums](https://maven.apache.org/resolver/about-checksums.html)
5. [Apache Maven Resolver — Expected/Trusted Checksums](https://maven.apache.org/resolver/expected-checksums.html)
6. [Apache Maven Resolver — RepositoryPolicy API](https://maven.apache.org/resolver/apidocs/org/eclipse/aether/repository/RepositoryPolicy.html)
7. [Apache Maven Resolver — Local Repository and Error Caching](https://maven.apache.org/resolver/local-repository.html)
8. [Apache Maven — Guide to Multiple Repositories](https://maven.apache.org/guides/mini/guide-multiple-repositories.html)
9. [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html)
10. [Apache Maven — Guide for Resolver Transport](https://maven.apache.org/guides/mini/guide-resolver-transport.html)
11. [Sonatype — Maven: The Complete Reference, Downloading and Verifying Dependencies](https://www.sonatype.com/maven-complete-reference/running-maven)

**Conclusion:** `checksumPolicy` controls Maven's reaction to **missing or mismatched** checksums. For critical builds, prefer **`fail`/`-C`** while keeping repositories and proxies consistent. When errors arise, fix **the source bytes/checksums or scoped cache**—never rely on `warn`/`ignore` as a long-term way to accept unverified artifacts.
