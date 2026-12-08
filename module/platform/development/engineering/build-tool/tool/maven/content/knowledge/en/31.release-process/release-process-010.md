# Verifying POM, Checksums, and Accompanying Files After Maven Publication

## 1. Goal: "Deploy Succeeded" Is Not Enough to Conclude a Release Is Valid

A `mvn deploy` run returning `BUILD SUCCESS` only tells you that Maven finished the steps requested by configuration and plugins during that build. It **does not prove** that a user in an independent environment can download the right version, that the POM contains the right dependencies, that sources/Javadoc/signatures are complete, or that repository bytes match what the team approved.

After publishing a library, perform post-release verification on at least **five contracts**:

1. **Right coordinates and files:** `groupId:artifactId:version` maps to the right repository path; expected POM and binaries/artifacts are present.
2. **Usable POM:** metadata, dependencies, parent/BOM, and versions are right; consumers do not need the author's source checkout.
3. **Byte integrity:** checksums of every downloaded file match a trusted expected value; verify presence/absence of checksum sidecars.
4. **Verified origin:** if OpenPGP signatures (`.asc`) exist, signatures verify successfully using a public key whose fingerprint was independently verified.
5. **Consumer-verified:** a fresh project resolves the artifact from the target repository, compiles, resolves transitive dependencies, and runs on the target Java/JDK.

Artifact example:

~~~text
org.example.release:release-audit-lib:1.0.0
~~~

A release repository following Maven layout typically stores:

~~~text
org/example/release/release-audit-lib/1.0.0/
    release-audit-lib-1.0.0.pom
    release-audit-lib-1.0.0.jar
    release-audit-lib-1.0.0-sources.jar
    release-audit-lib-1.0.0-javadoc.jar
    ... checksum sidecars/signatures depending on repository and publishing flow ...
~~~

`-sources.jar` and `-javadoc.jar` here are **classifier artifacts**, not Java runtime dependencies. Signatures and checksums are separate files too; Maven does not generate all of them merely because you declared `<packaging>jar</packaging>`.

**Example scope:** Maven 3.9.x, JDK 17+, a Java 17 library, and a `file://` demo repository. This is a **local repository test publish**, not a Maven Central upload. All Central requirements are separated into their own sections so the local demo is never equated with a public release.

## 2. Chronological Post-Release Verification Sequence

A sound release workflow:

~~~text
Source commit + release plan
    |
    v
Build, test, generate sources/Javadoc (+ sign if required by policy)
    |
    v
Review artifact set: JAR, POM, classifiers, signature/checksum policy
    |
    v
Upload/stage to target repository
    |
    v
Repository confirms publication/validation and artifacts are downloadable
    |
    v
Download/check all files for the same GAV
    |
    +--> POM/metadata: valid GAV, dependencies, parent, and license
    +--> SHA-256/SHA-512 or checksum sidecars per policy
    +--> GPG: verify .asc, verify signing key
    +--> JAR: main bytecode, sources, Javadoc
    |
    v
Consumer build/test from fresh repo, avoiding accidental cache
    |
    v
Record release evidence: Git SHA, GAV, repository, checksums, key ID,
                         test results, publication URL, and approval
~~~

**Do not start at the end by checking only that a `.jar` file exists.** A Maven library also needs its POM descriptor for consumers to resolve dependencies. Likewise, never inspect only `.pom` while ignoring the risk of a truncated JAR or wrong contents.

Post-release verification should run **before announcing the release to users**. With staging repositories or Central Portal, upload and bundle validation/publication can be **two distinct states**; wait for the provider workflow to confirm `published` status rather than inferring from the upload tool's stdout.

## 3. Three Types of Metadata: POM, Maven Metadata, and Manifest

| Component | Role | What to Check |
| --- | --- | --- |
| `artifactId-version.pom` | Published Maven Project Object Model. | GAV/packaging, metadata, dependencies, parent/BOM, exclusions/scopes. |
| `maven-metadata.xml` | Repository-level/group/artifact/version metadata. | Version discovery, snapshot timestamps/build numbers; does not replace POM. |
| `META-INF/MANIFEST.MF` inside JAR | Java archive manifest. | `Main-Class`/`Implementation-Version`/module-related information if configured. |
| `META-INF/maven/groupId/artifactId/pom.properties` inside JAR | Project info optionally added by Maven Archiver. | Coordinates to aid identification; does not replace published POM. |
| External release manifest/attestation | Organizational release evidence. | Git commit, hashes, signatures, CI run, approver, build environment. |

**POM ≠ metadata.xml ≠ JAR manifest.** Dependencies that Maven consumers receive come from the POM/effective model (possibly inherited from a parent or imported BOM), not from `maven-metadata.xml` or `MANIFEST.MF`.

When debugging dependency resolution, do not try to "fix" missing `<dependencies>` by adding a line to the JAR manifest. When debugging SNAPSHOT timestamps, do not look for everything in `artifactId-version.pom`; repository metadata maps base snapshots to timestamped files.

## 4. Verifying Repository Layout from GAV

With `groupId=org.example.release`, `artifactId=release-audit-lib`, `version=1.0.0`, Maven normalizes `groupId` into folders by replacing dots with slashes:

~~~text
groupId:    org.example.release       -> org/example/release/
artifactId: release-audit-lib         -> release-audit-lib/
version:    1.0.0                     -> 1.0.0/
~~~

So the primary paths are:

~~~text
org/example/release/release-audit-lib/1.0.0/release-audit-lib-1.0.0.pom
org/example/release/release-audit-lib/1.0.0/release-audit-lib-1.0.0.jar
~~~

Artifacts sharing the GAV with different classifiers live in the same folder with filename suffixes:

~~~text
release-audit-lib-1.0.0-sources.jar
release-audit-lib-1.0.0-javadoc.jar
~~~

Never interpret `-sources` or `-javadoc` as **new versions**. They are classifiers attached to the same `1.0.0` version.

If `packaging=pom`, the project may **have no main JAR**: parent POMs/BOMs use the POM file as the primary artifact. If `packaging=war`, the main artifact is a WAR; release checklists must match actual packaging and attached artifacts rather than assuming `.jar` for every project.

A file sitting at the right path **is not enough**: inspect its bytes and internal POM contents.

## 5. Runnable Example: Java 17 Library with Main JAR, Sources JAR, Javadoc JAR

Create the project:

~~~text
release-audit-lib/
├── pom.xml
├── src/
│   ├── main/java/org/example/release/ReleaseGreeting.java
│   └── test/java/org/example/release/ReleaseGreetingTest.java
└── target/          # created on build
~~~

The library exposes a static method `ReleaseGreeting.greet(String)`. Plugins configured in the POM will:

- Compile Java 17.
- Run a JUnit Jupiter test.
- Package the main JAR.
- Attach sources JAR via `maven-source-plugin:jar-no-fork`.
- Attach Javadoc JAR via `maven-javadoc-plugin:jar`.
- Use Maven Deploy Plugin when running `deploy`.
- **Not** sign with PGP automatically in the demo; GPG is covered separately because it requires private keys and release policy.

This allows hands-on inspection of the difference between **files required for the local example** and **additional files required by public repositories**.

## 6. Complete `pom.xml` for `release-audit-lib`

Create `release-audit-lib/pom.xml` with:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.release</groupId>
    <artifactId>release-audit-lib</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <name>Release Audit Library Example</name>
    <description>Java 17 library for learning Maven publication audits.</description>
    <url>https://example.org/release-audit-lib/</url>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
            <distribution>repo</distribution>
        </license>
    </licenses>

    <developers>
        <developer>
            <id>demo-maintainer</id>
            <name>Example Maintainer</name>
        </developer>
    </developers>

    <scm>
        <connection>scm:git:https://example.org/release-audit-lib.git</connection>
        <url>https://example.org/release-audit-lib/source</url>
    </scm>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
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
                <version>3.5.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-source-plugin</artifactId>
                <version>3.3.1</version>
                <executions>
                    <execution>
                        <id>attach-sources</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>jar-no-fork</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-javadoc-plugin</artifactId>
                <version>3.11.2</version>
                <executions>
                    <execution>
                        <id>attach-javadoc</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>jar</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-deploy-plugin</artifactId>
                <version>3.1.4</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Things to understand before running:**

1. `1.0.0` is the **release version** in the example. Never redeploy the same version to a real repository if that release is already published.
2. `example.org` URLs, developer name, and namespace `org.example.release` are **training values only**. Never use them to register/publish a real package on Maven Central. A public release must have **owned/real** SCM, license, developer, and URL metadata.
3. The JUnit dependency has `scope=test`, so it does not propagate transitively into application runtimes as a production dependency.
4. Source Plugin goal `jar-no-fork` builds the `sources` classifier file, and Javadoc Plugin goal `jar` builds the `javadoc` classifier file. Both executions bind to `verify` (before `install` and `deploy`) so the files are attached at publication time.
5. `maven-deploy-plugin` in the POM **does not know the target repository by itself**. During testing, we pass `-DaltDeploymentRepository` pointing to a **local file repository**.
6. There is no Maven GPG Plugin in the runnable POM. Therefore **do not expect `.asc` files** after the demo deploy command; lacking `.asc` in the local demo is not a QA failure, though it will fail Central requirements.

## 7. Complete Java Source and Javadoc Metadata

Create `release-audit-lib/src/main/java/org/example/release/ReleaseGreeting.java`:

~~~java
package org.example.release;

/**
 * An example library to inspect Maven release artifact sets.
 */
public final class ReleaseGreeting {

    private ReleaseGreeting() {
    }

    /**
     * Returns a greeting, trimming whitespace from both ends of the name.
     *
     * @param name name to greet, must not be null
     * @return formatted greeting
     */
    public static String greet(String name) {
        return "Hello, " + name.strip() + "!";
    }
}
~~~

The method uses `String.strip()` from Java 11+, making it Java 17 compatible. Given `" Maven "`, the exact return value is:

~~~text
Hello, Maven!
~~~

Because the class/method have Javadoc comments, Javadoc Plugin generates `org/example/release/ReleaseGreeting.html` inside the Javadoc JAR. The sources JAR must contain `org/example/release/ReleaseGreeting.java`, while the main JAR must contain `org/example/release/ReleaseGreeting.class`.

A common post-publication mistake is a sources JAR built from a **different commit** than the binary JAR under the same GAV. All three artifacts must be produced from **the same pipeline/revision**, never copied manually from separate builds.

## 8. JUnit Test to Verify Behavior Before Publishing

Create `release-audit-lib/src/test/java/org/example/release/ReleaseGreetingTest.java`:

~~~java
package org.example.release;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class ReleaseGreetingTest {
    @Test
    void greetingStripsWhitespace() {
        assertEquals("Hello, Maven!", ReleaseGreeting.greet(" Maven "));
    }
}
~~~

This test has one method and one assertion. Maven Surefire 3.5.2 discovers the file by the `Test` suffix and executes it via JUnit Platform per declared dependencies.

In `release-audit-lib/`:

~~~bash
mvn -B -ntp clean verify
~~~

The command compiles Java, runs the test, and generates attached source/Javadoc artifacts because both plugin executions are bound to `verify`.

Key expected outputs:

~~~text
target/release-audit-lib-1.0.0.jar
target/release-audit-lib-1.0.0-sources.jar
target/release-audit-lib-1.0.0-javadoc.jar
target/surefire-reports/
~~~

Additional files/classes/generated docs may exist. **No PGP `.asc` files are produced by `mvn verify` alone in this demo.**

## 9. Pre-Deploy Check: Artifact Inventory

From the project root on Linux/macOS:

~~~bash
ls -l target/release-audit-lib-1.0.0.jar
ls -l target/release-audit-lib-1.0.0-sources.jar
ls -l target/release-audit-lib-1.0.0-javadoc.jar
~~~

These files must **exist and be non-empty** per the POM config in section 6.

Inspect the main JAR:

~~~bash
jar tf target/release-audit-lib-1.0.0.jar
~~~

The listing must show:

~~~text
org/example/release/ReleaseGreeting.class
~~~

Inspect the sources JAR:

~~~bash
jar tf target/release-audit-lib-1.0.0-sources.jar
~~~

The listing must show:

~~~text
org/example/release/ReleaseGreeting.java
~~~

Inspect the Javadoc JAR:

~~~bash
jar tf target/release-audit-lib-1.0.0-javadoc.jar
~~~

It must contain `index.html` and the class's API page, typically:

~~~text
org/example/release/ReleaseGreeting.html
~~~

`jar tf` commands also print manifests, directories, and module-level assets. The blocks above list only **key entries for QA**. `jar tf` uses a JDK launcher tool; no extra Maven plugin is needed to inspect ZIP/JAR containers.

If sources/Javadoc are not attached, check plugin executions and lifecycle phases. Never work around it by renaming the main JAR to `-sources.jar` or `-javadoc.jar`: classifier artifacts must hold **the corresponding content**.

## 10. Test Deploy to a `file://` Repository on Linux/macOS

To practice post-release verification without publishing anything to the Internet, use a demo Maven repository on the filesystem. From `release-audit-lib/`:

~~~bash
mkdir -p /tmp/maven-release-audit-repo
mvn -B -ntp clean deploy "-DaltDeploymentRepository=audit::file:///tmp/maven-release-audit-repo"
~~~

**Exact meaning:**

- `-DaltDeploymentRepository=id::url` uses Maven Deploy Plugin 3.x syntax; here `id=audit` and the URL is `file:///tmp/maven-release-audit-repo`.
- There is no remote `distributionManagement` in the POM; the CLI parameter chooses the target repository for this trial run.
- `file://` writes to a **local repository-formatted directory** on your machine; it is not Maven Central or a teammate's server.
- `clean deploy` runs lifecycle phases through `deploy`, including compile/test, executions attaching sources/Javadoc, and uploading/copying artifacts + POM to the file repository.
- A file repository may not enforce an immutable-release policy like a dedicated repository manager. **Do not rerun repeatedly as proof that overwriting releases is valid**; use a separate demo folder or bump the version for further experiments.

In Windows shells, convert the repository path into a **valid absolute file URI** (e.g., `file:///C:/.../maven-release-audit-repo`); do not place `C:\...` directly after `id::` expecting Maven to infer a URI. The Unix command above assumes Linux/macOS with `/tmp`.

**If a real repository uses credentials**, be careful with `altDeploymentRepository`: the ID can match an entry in `settings.xml`; newer Deploy Plugin versions enforce rules against sending credentials to a different URL. In the example, `id=audit` with a `file:` URI stores no server credentials. Never change IDs/URLs to production casually.

## 11. Verifying the File Set After Deploying to the Demo Repository

After the command succeeds, inspect the folder:

~~~bash
ls -l /tmp/maven-release-audit-repo/org/example/release/release-audit-lib/1.0.0/
~~~

The **primary** files that must exist:

~~~text
release-audit-lib-1.0.0.pom
release-audit-lib-1.0.0.jar
release-audit-lib-1.0.0-sources.jar
release-audit-lib-1.0.0-javadoc.jar
~~~

Checksum sidecars like `.sha1`/`.md5` may be generated depending on Maven transport/repository policy. **Never assume a local `file://` demo always produces the exact checksum and signature set required by Maven Central.** No `.asc` exists in the demo because the POM does not sign.

Verify **filenames, byte lengths, readability**, and contents:

- POM must have GAV `org.example.release:release-audit-lib:1.0.0`.
- POM has no private/missing `<parent>` from another source tree.
- JAR contains `ReleaseGreeting.class`.
- Sources JAR contains source `ReleaseGreeting.java`.
- Javadoc JAR contains API documentation.
- All files come from **the same release** and passed tests.
- No unintended test file (such as an accidentally attached `tests.jar`) was published unreviewed.

A file with the right name yet `0 bytes`, truncated, or holding wrong content must be treated as a release defect, not an ignorable warning.

## 12. Published POM: Checking GAV and the Consumer Contract

POM path in the demo:

~~~text
/tmp/maven-release-audit-repo/org/example/release/release-audit-lib/1.0.0/release-audit-lib-1.0.0.pom
~~~

Check the fields:

~~~xml
<groupId>org.example.release</groupId>
<artifactId>release-audit-lib</artifactId>
<version>1.0.0</version>
<packaging>jar</packaging>
~~~

Also check:

- `<name>`, `<description>`, and `<url>`.
- `<licenses>` matches the license under which source/binaries may be distributed.
- `<developers>` and `<scm>` point to real maintainers/addresses when preparing public publication.
- `<dependencies>` and scopes are right. For example, only `junit-jupiter:5.11.4` with scope `test`, not propagated as a consumer runtime dependency.
- `<parent>` and `<dependencyManagement>`/BOM (if used by a real library) resolve from wherever consumers access them.
- Any Maven 3 CI-friendly `revision/changelist` placeholders are resolved in the published POM as consumable metadata, without breaking consumer builds.

**Having XML with the right GAV is only the first step.** If the POM omits a required compile/runtime dependency, consumers can fail to compile or hit `NoClassDefFoundError` even when the main JAR's checksum is valid. Checksums prove bytes match the expected digest, **not that the POM is semantically valid**.

Another bug: the repo POM says `version=1.0.1` while the folder/artifact name is `1.0.0`, or the POM references a non-existent parent artifact. That is a release metadata defect requiring blocking consumers from using the unverified release.

## 13. What Is a Checksum, and What Does It Prove?

A checksum/digest is the output of applying a hash function to a file's bytes. With SHA-256, the output is typically displayed as **64 hex characters**. Changing even a single byte alters the hash with overwhelming probability.

Common suffixes in Maven repositories:

| Suffix | Algorithm | Reasonable Usage |
| --- | --- | --- |
| `.md5` | MD5 | Compatibility with legacy repositories/protocols; **not** a security guarantee against active attackers. |
| `.sha1` | SHA-1 | Legacy integrity verification; **not** trustworthy enough against active attacks. |
| `.sha256` | SHA-256 | Preferred for modern integrity comparison. |
| `.sha512` | SHA-512 | Similar, with a longer digest. |

Per currently documented **Sonatype Central Publishing Requirements**, bundles need `.md5` and `.sha1` checksum files; `.sha256` and `.sha512` are supported though optional. That is a **repository bundle compatibility rule**, not a claim that MD5/SHA-1 are stronger than SHA-256. Central Publishing Maven Plugin can generate checksums in its bundling workflow; do not assume every Maven Deploy Plugin `file:` repository generates the exact same set.

**Distinguish:**
- **Digest computed locally on a just-downloaded file** is only a fingerprint of the bytes you currently have.
- **Digest compared against an expected value from a trusted source** confirms bytes match the declared build.
- **Both the file and checksum altered by an attacker** can still match; checksums alone do not prove publisher identity.

Therefore combine checksums with signatures/provenance and trusted channels when high security is required.

## 14. Computing SHA-256 on Linux, macOS, and Windows

After fetching the JAR and POM from the repository, compare against the hashes recorded in the release manifest/trusted checksum record.

Linux (GNU coreutils):

~~~bash
sha256sum release-audit-lib-1.0.0.jar
sha256sum release-audit-lib-1.0.0.pom
sha256sum release-audit-lib-1.0.0-sources.jar
sha256sum release-audit-lib-1.0.0-javadoc.jar
~~~

macOS (standard tool):

~~~bash
shasum -a 256 release-audit-lib-1.0.0.jar
shasum -a 256 release-audit-lib-1.0.0.pom
~~~

Windows PowerShell:

~~~powershell
Get-FileHash -LiteralPath .\release-audit-lib-1.0.0.jar -Algorithm SHA256
Get-FileHash -LiteralPath .\release-audit-lib-1.0.0.pom -Algorithm SHA256
Get-FileHash -LiteralPath .\release-audit-lib-1.0.0-sources.jar -Algorithm SHA256
Get-FileHash -LiteralPath .\release-audit-lib-1.0.0-javadoc.jar -Algorithm SHA256
~~~

**Never fabricate a specific hash value**: SHA-256 depends on exact generated bytes (and can vary with build timestamps/archive ordering). Output must be read **after producing actual files**.

If the repository provides a sidecar `release-audit-lib-1.0.0.jar.sha256` containing a hex digest, compare it against the computed SHA-256. If no sidecar exists, check a **protected/signed release pipeline manifest containing hashes**, or use a checksum from an independently verified source.

Mind sidecar formats: some systems store only hex, others include filename or whitespace; parse per repository policy. Never blindly run `sha256sum -c somefile.sha256` if the file contains only hex without the filename format expected by the tool.

## 15. Comparing Bytes Between Local Build and Deployed Copy

The `file://` `mvn deploy` example created:

~~~text
release-audit-lib/target/release-audit-lib-1.0.0.jar
/tmp/maven-release-audit-repo/org/example/release/release-audit-lib/1.0.0/release-audit-lib-1.0.0.jar
~~~

From `release-audit-lib/`, verify:

~~~bash
sha256sum target/release-audit-lib-1.0.0.jar
sha256sum /tmp/maven-release-audit-repo/org/example/release/release-audit-lib/1.0.0/release-audit-lib-1.0.0.jar
~~~

If these are **the exact artifact bytes** just deployed, both SHA-256 values must match. Repeat for sources/Javadoc JARs.

On Linux/macOS, you can also check byte equality directly:

~~~bash
cmp -s target/release-audit-lib-1.0.0.jar /tmp/maven-release-audit-repo/org/example/release/release-audit-lib/1.0.0/release-audit-lib-1.0.0.jar
~~~

`cmp -s` exits 0 if identical, non-zero if different/error; it **does not necessarily print "PASS"**. A more durable approach is recording digests/sizes in release evidence. For remote HTTPS repositories, **download the artifact from the published URL** and compare against the trusted hash; checking a file still sitting in the build workspace does not prove remote publication.

**Do not assume the deployed POM must be byte-for-byte identical to source `pom.xml`** if the pipeline runs flatten, version resolution, descriptor transformation, or metadata injection. In that case, inspect the **published POM that consumers actually see**, verifying semantic metadata and release policy.

## 16. Checking Detached `.asc` Signatures vs. Checksums

Detached GPG/PGP signatures typically follow the naming:

~~~text
release-audit-lib-1.0.0.pom.asc
release-audit-lib-1.0.0.jar.asc
release-audit-lib-1.0.0-sources.jar.asc
release-audit-lib-1.0.0-javadoc.jar.asc
~~~

Per published Maven Central requirements, primary uploaded files need matching `.asc` signatures; **signatures are not generated from hash sidecars**, and `.asc` files must not be confused with hex checksum files.

Once you have the publisher's public key **whose fingerprint is verified via a trusted channel**, run from the directory containing the artifacts:

~~~bash
gpg --verify release-audit-lib-1.0.0.jar.asc release-audit-lib-1.0.0.jar
gpg --verify release-audit-lib-1.0.0.pom.asc release-audit-lib-1.0.0.pom
gpg --verify release-audit-lib-1.0.0-sources.jar.asc release-audit-lib-1.0.0-sources.jar
gpg --verify release-audit-lib-1.0.0-javadoc.jar.asc release-audit-lib-1.0.0-javadoc.jar
~~~

**Passing conditions:** verify exits successfully for each file, the signature binds to **the exact content**, and the signer key's fingerprint matches the approved identity. A `Good signature` line from an unverified key identity **is insufficient** for supply-chain trust.

To inspect key fingerprints in the keyring:

~~~bash
gpg --list-keys --fingerprint
~~~

Never import a public key **solely** from the same untrusted site serving the artifact and treat the publisher as verified. Public keys and fingerprints must be checked against the publisher's trusted announcements/chain of trust.

**The `file://` demo in section 10 does not generate `.asc` files**, so do not run these verify commands against the demo expecting files to exist. For real releases, integrate a signing workflow with policy-compliant key management.

## 17. Maven GPG Plugin Configuration: Release Pipeline Example Only

Apache Maven GPG Plugin has goal `gpg:sign` to sign the project POM, main artifact, and attached artifacts for deploy. Sample configuration snippet (not in the local runnable POM of section 6):

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-gpg-plugin</artifactId>
    <version>3.2.8</version>
    <executions>
        <execution>
            <id>sign-release</id>
            <phase>verify</phase>
            <goals>
                <goal>sign</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

Explanation:

- `gpg:sign` requires GnuPG/keys or a properly configured signer and produces attached signatures for deploy.
- In a release pipeline, run `gpg:sign` **after** main JAR, sources, and Javadoc are attached; if sharing phase `verify`, check plugin execution order and all signed artifacts.
- Maven GPG Plugin 3.2.x offers best-practices options to avoid writing passphrases directly in POM/settings/CLI. Prefer GPG agent, CI secret environments, and organizational key-handling policies.
- Never store private keys, passphrases, server passwords, or tokens in sample Git/POM files.
- If the producer uses alternative signing mechanisms, verify signature format/repository acceptance before choosing the tool.

**Scope boundary:** the local example requires no GPG key to practice post-publish file audits; the GPG section describes authorized release pipelines rather than providing commands to "register new public keys" or auto-publish to Central.

## 18. Why Does Central Require MD5/SHA-1 Even Though SHA-256 Is Stronger?

Traditional Maven systems use `.md5` and `.sha1` sidecars in the repository layout for checksum validation. Sonatype Central Publishing Requirements currently specify:

- `.md5` and `.sha1` are **required checksum filenames in the upload bundle** per their publication requirements.
- `.sha256` and `.sha512` are supported though not mandatory.
- `.asc` signatures are required for primary files; **there is no need to create `.asc.asc` or checksum sidecars for signatures themselves**, per Central docs.
- Central Publishing Maven Plugin can generate checksums for the bundle, yet does not automatically create complete sources/Javadoc/signatures or valid metadata if the project lacks configuration.

This is a **repository provider bundle format requirement**, not a recommendation to rely on MD5 for security. For modern security integrity checks, **prefer SHA-256/SHA-512 and signature/origin verification**. Never skip signature checks simply because `.sha1` matched.

Each repository manager has its own policy. A local file repo does not necessarily generate every Central sidecar; an internal Nexus/Artifactory instance may generate/display checksums differently. Checklists must specify **the concrete target repository** instead of forcing one universal standard on every repository.

## 19. Public POM Metadata: Fields to Review

For a public Java library, users and repository policies typically require:

| POM Field | What to Verify |
| --- | --- |
| `modelVersion` | Valid model, commonly `4.0.0`. |
| `groupId` | Authorized namespace matching repository path. |
| `artifactId` | Exact artifact name, avoiding accidental collisions. |
| `version` | Approved release version; no `-SNAPSHOT` if repo accepts releases only. |
| `packaging` | Exact main artifact type (`jar`/`pom`/`war`...). |
| `name` | Human-recognizable project name. |
| `description` | Concrete functional description. |
| `url` | Accessible real project/documentation page. |
| `licenses` | License matching actual distribution rights. |
| `developers` | Contactable developers/maintainers. |
| `scm` | Valid source repository URL and read-only connection. |
| `dependencies` | Direct dependencies actually needed for compile/runtime/test. |
| `parent` | Parent POM with valid GAV, resolvable when consumers download. |
| `dependencyManagement`/BOM | Version management does not hide missing dependencies or unpublished BOMs. |

**Never claim the demo POM with `example.org` meets Maven Central requirements.** It only illustrates valid learning structure. License, developer, and SCM fields **must be replaced with accurate project data** before any public publication.

Besides the POM, Central normally requires main artifact, sources JAR, Javadoc JAR, signatures, and valid checksums. Requirements can evolve; when building production pipelines, consult the target repository's documentation at release time.

## 20. Checking Dependencies: Right POM GAV Yet Broken Graph

Suppose a library compiles thanks to a dependency:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.example.utils</groupId>
        <artifactId>text-core</artifactId>
        <version>2.0.0</version>
        <scope>compile</scope>
    </dependency>
</dependencies>
~~~

This is a **hypothetical POM snippet**, not part of the runnable demo; `org.example.utils:text-core` does not exist in this lesson.

If the author's build had `text-core` in local cache yet **the published POM omits this dependency**, consumers outside the source tree can fail compilation or runtime. The POM descriptor is what Maven uses for transitive resolution, not JAR bytecode by itself.

During post-release verification, confirm:

1. **Compile/runtime dependencies** have accurate GAV/versions.
2. **`test` dependencies** did not accidentally become transitive production dependencies.
3. **`provided`/`optional`** are chosen intentionally without causing missing classes at runtime when no container supplies them.
4. **`exclusions`** do not strip genuinely required modules.
5. Parent/BOM/CI-friendly versions resolve in **the consumer's context**.
6. Consumer dependency mediation does not silently pick a different version due to graph conflicts.

Running `dependency:tree` on an **isolated consumer** is a stronger check than reading the author's POM alone because it simulates the dependencies real users actually receive.

## 21. Parent POM and BOM Must Actually Resolve

A published library POM may declare:

~~~xml
<parent>
    <groupId>org.example.build</groupId>
    <artifactId>company-parent</artifactId>
    <version>3.0.0</version>
</parent>
~~~

Or import a BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example.platform</groupId>
            <artifactId>release-bom</artifactId>
            <version>2.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

These are **two separate illustrative snippets**, not part of the single-module demo. Consumers must be able to resolve `company-parent:3.0.0` or `release-bom:2.0.0` if the published POM references them. A `relativePath` pointing to the author's local source tree does nothing for consumers on another machine.

If the parent lives only in a private repository inaccessible to public consumers, the main JAR may still download while Maven fails with `Non-resolvable parent POM`. If the imported BOM is missing, consumers hit `Non-resolvable import POM`.

**Proper verification:** build a consumer outside the reactor pointing only to the real repository. Never manually install the parent/BOM into local cache and conclude remote publication is complete.

## 22. Maven 3 CI-Friendly Versions and Post-Publish POM Flattening

When using Maven 3 CI-friendly versions, a source POM may contain:

~~~xml
<version>${revision}${changelist}</version>
~~~

The Maven reactor source builds properly when `revision` and `changelist` are supplied via properties/CI. However, the **published POM** must be consumable from the repository; if version placeholders remain where downstream resolvers do not handle them as expected, consumers can fail to resolve the parent/dependency graph.

Per Apache Maven CI-Friendly Versions, **Flatten Maven Plugin** with `flattenMode=resolveCiFriendliesOnly` and `updatePomFile=true` is commonly used to produce a published POM with resolved coordinates. Inspect **the actual POM in the repository**, not just the source POM in Git.

Do not pick an overly aggressive flatten mode that **strips dependencies** needed for transitive resolution from the published POM. When the publish step transforms the POM, checking **byte-for-byte equality between source POM and remote POM** no longer makes sense; instead compare effective metadata and prove a consumer can build/run.

An incompatible published POM is a release defect even if the main JAR hash matches expectations.

## 23. Verifying the POM Signature Matters as Much as the JAR Signature

A library pulls in many modules via its POM. An attacker does not have to alter JAR bytecode: merely modifying a POM dependency to inject a malicious artifact causes consumers to download unwanted code.

Therefore, in supply-chain verification:

- Verify the checksum of the **POM**, not just the main JAR.
- Verify the detached signature of the **POM** when provided by the repository/publisher.
- Verify key parent/BOM POMs if they lie inside the trust boundary.
- Verify transitive dependencies and repository provenance.
- Never treat "JAR signature good" as proof that the POM at the same GAV was untouched.

Good release evidence records hashes of the main JAR, POM, sources, Javadoc, and the signer fingerprint for every file required to be signed. If SBOM/attestation/provenance files exist, verify them per schema/signature/policy rather than assuming Maven validates them automatically.

## 24. Sources JAR: Verify Real Source Matching the Version

A sources JAR lets IDEs browse source code; when provided to users, it must correspond to the running binary. Expected file:

~~~text
release-audit-lib-1.0.0-sources.jar
~~~

Inspect:

~~~bash
jar tf release-audit-lib-1.0.0-sources.jar
~~~

Must include:

~~~text
org/example/release/ReleaseGreeting.java
~~~

**Common defects:**

- Sources JAR is an empty archive or contains only a `README` disallowed by release policy.
- Sources were built from a different commit than the main binary.
- Sources contain generated code that does not match published class files.
- Source package paths differ from `.class` package paths.
- `-sources.jar` is missing even though required by the repository.

Some repositories permit placeholder sources/Javadoc archives under special guidelines, yet **pretending they are complete documentation is discouraged**. For ordinary Java libraries, attaching actual sources is genuinely helpful to consumers.

## 25. Javadoc JAR: File Presence Does Not Guarantee Good Documentation

Expected file:

~~~text
release-audit-lib-1.0.0-javadoc.jar
~~~

Inspect:

~~~bash
jar tf release-audit-lib-1.0.0-javadoc.jar
~~~

Normally files like these should appear:

~~~text
index.html
org/example/release/ReleaseGreeting.html
~~~

Additional checks:

- Javadoc built from **the exact source revision**.
- API pages accurately describe public classes/methods.
- Internal/private APIs are not unintentionally exposed.
- No links to internal unshareable documentation.
- Java version matches API/bytecode target; if Java 17+, consumers on older JDKs cannot run the binary.
- HTML opens cleanly in a browser without encoding/resource-path errors.

Maven Central requires a Javadoc JAR per publication policy; a `-javadoc.jar` containing wrong content remains a quality defect even if a validator only checks file existence.

## 26. GPG Signing vs. `jarsigner` and Java Manifests

Several forms of "signing" are easily confused:

- **OpenPGP detached signature `.asc`**: standard when publishing Maven artifacts to Central; signs bytes of `.jar`/`.pom`/`-sources.jar`/`-javadoc.jar`.
- **JAR signing (Jarsigner)**: signature entries and metadata live **inside the JAR** per Java's mechanism; does not produce `.jar.asc` per Maven Central convention.
- **Git tag signature**: verifies SCM tag/commit, **does not replace** byte signatures for each published file.
- **Checksum sidecar**: involves no private key; represents only a digest.

`jarsigner -verify release-audit-lib-1.0.0.jar` does not substitute for `gpg --verify release-audit-lib-1.0.0.jar.asc release-audit-lib-1.0.0.jar`. If repository policy requires OpenPGP signatures, use the exact required type.

Signed Git tags help source provenance, yet artifact bytes can still be wrong if a pipeline builds from different source. Post-release verification should link Git SHA → build job → artifact hashes → signatures → repository coordinates.

## 27. SNAPSHOT Publication vs. Release Publication

For `1.0.1-SNAPSHOT`, a Maven remote snapshot repository may store:

~~~text
release-audit-lib/1.0.1-SNAPSHOT/
    release-audit-lib-1.0.1-20261110.103020-1.jar
    release-audit-lib-1.0.1-20261110.103020-1.pom
    maven-metadata.xml
~~~

Timestamps are **illustrative**, not an actual deployed build. Version-level `maven-metadata.xml` lets Maven resolve base snapshots to timestamped artifacts. Checking a SNAPSHOT publication requires comparing **metadata timestamps/buildNumbers, extensions/classifiers, and the exact file resolved by consumers**.

For release `1.0.0`, filenames are normally fixed to the version and repository policy should block overwrites. **Do not use `-U` to "verify" a release file just changed**, because a release's bytes must never change under the same GAV.

If a release is found to have a bad POM or checksum/signature mismatch once immutable, normally **release a new version** (e.g. `1.0.1`) per policy instead of patching `1.0.0` in the repository. This preserves cache reliability and artifact coordinate integrity.

## 28. An Independent Consumer to Verify from the File Repository

After deploying the demo to `/tmp/maven-release-audit-repo`, create a consumer project **outside the `release-audit-lib` source directory**, e.g.:

~~~text
release-audit-consumer/
├── pom.xml
└── src/main/java/org/example/consumer/AuditMain.java
~~~

The consumer points to the file repository URL and declares only the main library.

Create `release-audit-consumer/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.consumer</groupId>
    <artifactId>release-audit-consumer</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <repositories>
        <repository>
            <id>audit</id>
            <url>file:///tmp/maven-release-audit-repo</url>
            <releases><enabled>true</enabled></releases>
            <snapshots><enabled>false</enabled></snapshots>
        </repository>
    </repositories>

    <dependencies>
        <dependency>
            <groupId>org.example.release</groupId>
            <artifactId>release-audit-lib</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

This POM is a **complete consumer demo**, using a Unix path matching the deployment command in section 10. It needs no parent from the library source. `<repositories>` points to the file repository to fetch **project dependencies**, not `<distributionManagement>` (deploy target), and not the Maven local cache.

In real applications, manage repositories via corporate settings/mirrors or standard Central rather than hardcoding local paths into shared POMs.

## 29. Consumer Java Code and Running Outside the Source Tree

Create `release-audit-consumer/src/main/java/org/example/consumer/AuditMain.java`:

~~~java
package org.example.consumer;

import org.example.release.ReleaseGreeting;

public final class AuditMain {
    private AuditMain() {
    }

    public static void main(String[] args) {
        System.out.println(ReleaseGreeting.greet(" Maven "));
    }
}
~~~

From `release-audit-consumer/` on Linux/macOS, run:

~~~bash
mvn -B -ntp "-Dmaven.repo.local=/tmp/maven-audit-consumer-cache" clean verify
~~~

`-Dmaven.repo.local` sets an isolated local cache so the consumer does not pick up a `release-audit-lib` accidentally installed in the author's default local repository. Maven plugins/third-party dependencies also need to resolve from an allowed Maven/CI repository, so the environment needs connectivity or a standard cache.

After building, the library JAR from the file repository is cached at:

~~~text
/tmp/maven-audit-consumer-cache/org/example/release/release-audit-lib/1.0.0/release-audit-lib-1.0.0.jar
~~~

Run Java:

~~~bash
java -cp "target/classes:/tmp/maven-audit-consumer-cache/org/example/release/release-audit-lib/1.0.0/release-audit-lib-1.0.0.jar" org.example.consumer.AuditMain
~~~

**Exact stdout of the Java program:**

~~~text
Hello, Maven!
~~~

On Windows, use a valid file URI and `;` instead of `:` as the classpath separator. This consumer is a local experiment and does not test a Maven Central upload. Still, it demonstrates a powerful principle: **download/copy from the target repository and run in a consumer outside the reactor**, without relying on the library's source tree.

## 30. Checking the Clean Consumer's Dependency Graph

In `release-audit-consumer/`:

~~~bash
mvn -B -ntp "-Dmaven.repo.local=/tmp/maven-audit-consumer-cache" org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

Expected graph excerpt:

~~~text
org.example.consumer:release-audit-consumer:jar:1.0.0
\- org.example.release:release-audit-lib:jar:1.0.0:compile
~~~

The library had JUnit Jupiter with `scope=test` in the author's POM, so the consumer **does not** inherit it as a production transitive dependency merely because the library has unit tests.

If a real library uses `compile`/`runtime` dependencies, they must appear according to Maven scope/optional/exclusion rules when the consumer resolves. That is why inspecting **the actual published POM**, rather than just source `pom.xml` on the author's machine, matters.

A passing consumer proves Maven locates and uses the artifact by coordinates; it does not replace verifying signatures/checksums if the threat model requires supply-chain authenticity.

## 31. Classifying Auxiliary Files in a Complex Release

Projects may attach more files than the demo:

| File or Classifier | Role | Post-Release Verification Notes |
| --- | --- | --- |
| Main `.jar`/`.war` | Primary artifact binary. | Compatible contents/manifest/classpath. |
| `-sources.jar` | Corresponding Java source. | Source paths and revision match main JAR. |
| `-javadoc.jar` | API docs. | Valid pages, no private doc leaks. |
| `-tests.jar` | Test classes (when using Test JAR Plugin). | Absent if project does not attach; consumers normally specify matching type/classifier. |
| `-native-*.jar` | OS/architecture-specific binaries. | Accurate classifier, runtime platform, and checksum. |
| `-all.jar`/`-shaded.jar` | Bundled artifact. | Review dependency-reduced POM/class conflicts. |
| `.asc` | OpenPGP detached signature. | Verify each signed file; check signer fingerprint. |
| `.md5`/`.sha1`/`.sha256`/`.sha512` | Checksum sidecars. | Compare bytes; never treat as authenticated identity. |
| SBOM (CycloneDX/SPDX) | Component and dependency inventory, if generated. | Verify version, schema, provenance, and signing policy. |
| Provenance/attestation | Build origin evidence. | Verify signer/trust policy, build identity, and source commit. |
| `maven-metadata.xml` | Repository metadata. | Release version discovery or snapshot resolution. |

**There is no rule that "every Maven library must contain all of the file types above."** Required sets depend on packaging, attached classifiers, and repository requirements (Central vs. internal). Verification should start from an **expected artifact inventory**, not a fixed file list that risks false alarms.

Additionally, never confuse `-sources.jar` with `-test-sources.jar`, `-tests.jar` with a JUnit runtime dependency, or an SBOM with the POM dependency graph. They serve different purposes.

## 32. Handling a Missing File or Checksum Mismatch

**Case A: missing `-sources.jar`.** Check `maven-source-plugin`, execution phase, `attach`, and deploy logs. If the target repository requires sources, treat the release as not ready.

**Case B: missing `-javadoc.jar`.** Check plugin/goal, JDK toolchain, Javadoc warnings/errors; never rename the main JAR to fake it.

**Case C: POM differs from expectations.** Check flatten/revision/parent/`dependencyManagement`/exclusions; build a clean consumer. If the production release is already immutable, never silently update the POM at the same GAV.

**Case D: checksum mismatch.** Never just retry endlessly and declare pass. Confirm the expected hash comes from a trusted source, check incomplete downloads/proxies/caches, compare against the release manifest, download mode (binary mode), and log an incident. Never accept a file with a wrong digest to continue publishing.

**Case E: `.asc` signature fails verification.** Check that you paired the exact file, right public key/fingerprint, and whether the signature is corrupted or data altered. If unresolved, halt the release and treat it as a provenance issue; **never skip `gpg --verify` just because a self-computed checksum matches a sidecar**.

**Case F: consumer fails to resolve.** Check repository URL/visibility, namespace/GAV, published POM, parent/BOM, credentials/mirrors, and transitive dependencies. Maven's local cache can hide missing remote files, so test with an isolated cache.

A serious post-release verification error must be logged concretely: artifact coordinates, filename, expected/actual checksum, repository endpoint, job ID, timestamp, and owner responsible for remediation.

## 33. Post-Publication Release Gate Checklist

- [ ] Release plan exists: GAV, packaging, target repository, and expected attached classifiers.
- [ ] Publication service confirmed **published/released** state, not merely "uploaded/staged."
- [ ] POM and binaries are downloadable from the URL consumers are permitted to use.
- [ ] Filenames and folders match Maven repository layout for the GAV.
- [ ] Published POM has accurate GAV, license, developers, SCM, description/url.
- [ ] Published POM has exact direct compile/runtime/test dependencies, scopes/optional/exclusions.
- [ ] Parent POM and imported BOM (if any) resolve from the consumer environment.
- [ ] Maven 3 CI-friendly placeholders are resolved in the published POM per release config.
- [ ] Main JAR contains expected Java packages/classes and valid manifest.
- [ ] Sources JAR contains source matching the binary and release revision.
- [ ] Javadoc JAR contains documentation for the public API.
- [ ] Checksum sidecars present/absent per **concrete repository policy**.
- [ ] SHA-256/SHA-512 or trusted digest of every file compared against expected checksums.
- [ ] `.asc` signatures on files requiring signing verify with a trusted signer fingerprint.
- [ ] Checksum match is not confused with publisher identity verification.
- [ ] No unplanned attachments inflating size or leaking data.
- [ ] If SBOM/attestation exists, schema/content/signatures match the release artifact set.
- [ ] Consumer outside the source reactor resolves from the target repository without relying on local install cache.
- [ ] Consumer compile/test/runtime smoke test passes on a supported JDK.
- [ ] Release evidence recorded: Git SHA, CI run ID, GAV, file hashes, signatures, repository URL, approval.
- [ ] Release repository enforces immutability; post-publish bugs are handled with a new version per policy.
- [ ] No credentials/private keys or source secrets inside POM/Sources/Javadoc/release bundle.

## 34. Quick Diagnostic Table

| Symptom | Possible Cause | Right Action |
| --- | --- | --- |
| Maven says `BUILD SUCCESS` yet Central lacks the GAV. | Upload/staging not yet released or wrong repository endpoint. | Verify status from Portal/repository; never infer from build log. |
| JAR exists, `.pom` missing. | Published by copying JAR instead of Maven artifact set. | Publish the POM descriptor for the exact GAV. |
| POM exists, consumer reports missing parent. | Private/missing/wrong-version parent POM. | Publish/fix parent reference; test clean consumer. |
| Consumer reports missing BOM. | Imported BOM absent from accessible repository. | Check BOM GAV and repository visibility. |
| `-sources.jar` exists yet holds only main class bytecode. | Attached wrong JAR or renamed file. | Use Source Plugin, verify with `jar tf`. |
| Javadoc JAR empty/wrong API. | Javadoc plugin built wrong source/inclusions. | Regenerate docs and verify output. |
| SHA-256 differs from expected. | Downloaded wrong file, corruption, proxy/cache, or different build. | Halt release, compare trusted data, and investigate. |
| SHA-1 matches yet GPG signature fails. | Invalid file/key/signature or trust issue. | Never treat SHA-1 as a substitute for signatures. |
| `gpg: Good signature` yet unknown fingerprint. | Key identity unverified. | Compare fingerprint via an independent channel. |
| No `.asc` in `file://` demo. | Signing not configured. | Expected for demo; production Central needs signing. |
| Main JAR signature passes, POM modified. | POM not verified at the same trust level. | Verify POM hash/signature separately. |
| Maven tree shows JUnit as runtime transitive. | Test scope misdeclared. | Inspect published dependency scopes. |
| Consumer passes only on author's laptop. | Local install cache masks missing remote artifact. | Run fresh consumer with isolated local repo. |
| `.pom` differs byte-for-byte from source POM. | Possibly due to flatten/transform publication. | Compare semantic metadata and graph rather than forcing blind byte equality. |
| `maven-metadata.xml` shows different snapshot timestamp. | Snapshot redeployed or cache policy. | Check `snapshotVersions`, resolved files, checksums. |
| `-shaded.jar` exists with duplicate class dependencies. | Shade/POM publication out of sync. | Check classifier and dependency-reduced POM. |
| Release POM wrong once already immutable. | Metadata defect in published release. | Publish a new version and announce; never overwrite silently. |
| SHA-256 mismatches sidecar yet `.jar` still opens. | Integrity unconfirmed. | Stop; never use "JAR opens" as a pass criterion. |

**Debugging sequence:** coordinates/URL → inventory → POM/parent/BOM → checksums → signatures → source/Javadoc archive contents → consumer test → release provenance and immutability.

## 35. Self-Check Questions

1. **Does a successful `mvn deploy` prove the release is public on Central Portal?** No; confirm publication workflow/status.
2. **Are Maven metadata and POM the same?** No; POM is the artifact descriptor, while `metadata.xml` supports version/snapshot resolution.
3. **Why verify the POM's checksum/signature and not only the JAR?** The POM determines the transitive dependency graph and could be altered to make consumers pull different code.
4. **Are `-sources.jar` and `-javadoc.jar` Java runtime dependencies?** No; they are attached classifier artifacts.
5. **Must every `packaging=pom` project have a main JAR?** No; parent POMs/BOMs use the POM as the primary artifact.
6. **Does a self-computed SHA-256 on a file prove the official author created it?** No; you need a trusted expected digest or signature/provenance.
7. **Is "Good signature" enough to authenticate the author?** Not yet; verify the public key's fingerprint and trust.
8. **Do MD5/SHA-1 sidecars replace SHA-256/SHA-512 against active attacks?** No; they are legacy/compatibility requirements.
9. **What does Maven Central currently require regarding sources/Javadoc/PGP signatures for a Java library?** Per Sonatype Central docs, supply sources/Javadoc artifacts and detached `.asc` signatures alongside required files; check policy at release time.
10. **When a repo provides a `.sha256` containing only a hash, can you always run `sha256sum -c file.sha256` directly?** No; the tool's format expects matching filename/hash syntax.
11. **Why use a consumer outside the reactor with a fresh local cache?** To avoid accidentally reading parent/JAR caches from the author's machine and properly test published artifacts.
12. **If a child POM requires a private parent unreachable by consumers, is a valid JAR hash enough?** No; Maven may fail to resolve the effective model.
13. **Should you silently overwrite a bad release POM on an immutable repository?** No; use a new version and remediation procedure.
14. **Did `gpg:sign` run in the local demo?** No; the demo lacks keys/signing plugin, and signing is covered as a separate release pipeline example.
15. **Does Maven Release Plugin prepare/tag replace post-deploy repository file verification?** No; source tags and repository artifacts can diverge if the pipeline is misconfigured.
16. **Does a `javadoc.jar` containing arbitrary files prove API docs are complete?** No; inspect entries and open docs against source/public API.
17. **Why must checksums be recorded per file?** Main, POM, sources, and Javadoc have different bytes; each artifact requires independent verification.
18. **Why is `-DaltDeploymentRepository=audit::file:///tmp/...` safer for learning?** It writes only to a local repository-formatted folder without touching production servers, while still allowing layout and consumer-resolution checks.
19. **Should you keep tokens/repository passwords in the POM for quick deploys?** No; use settings/CI secret stores and permission policies.
20. **What evidence should be preserved after publication?** GAV, file manifest/hashes, signatures/fingerprints, Git SHA, CI run, repository URL/status, and consumer test results.

## 36. Official Documentation and Further Reading

- [Apache Maven — Guide to Uploading Artifacts to the Central Repository](https://maven.apache.org/repository/guide-central-repository-upload): artifacts, POM, signatures, sources/Javadoc, and publication.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): GAV, packaging, metadata, dependencies, parent, and `distributionManagement`.
- [Apache Maven — Maven Repository Layout](https://maven.apache.org/repositories/layout.html): mapping artifact coordinates to file paths.
- [Apache Maven — Maven Metadata](https://maven.apache.org/repositories/metadata.html): version/artifact/snapshot metadata details.
- [Apache Maven — Maven Deploy Plugin Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html): deploy lifecycle, `altDeploymentRepository`, and `deploy-file`.
- [Apache Maven — Deploy Plugin 3.1.4](https://maven.apache.org/plugins-archives/maven-deploy-plugin-3.1.4/deploy-mojo.html): parameters/phase of the demo version.
- [Apache Maven — Source Plugin: jar-no-fork](https://maven.apache.org/plugins-archives/maven-source-plugin-3.3.1/jar-no-fork-mojo.html): generating attached sources JARs.
- [Apache Maven — Javadoc Plugin](https://maven.apache.org/plugins/maven-javadoc-plugin/): generating Javadoc JARs and API docs.
- [Apache Maven — GPG Plugin](https://maven.apache.org/plugins/maven-gpg-plugin/): signing POMs and attached artifacts.
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): transitive graphs and scope semantics.
- [Apache Maven — CI Friendly Versions](https://maven.apache.org/guides/mini/guide-maven-ci-friendly.html): `revision/changelist` and POM publishing.
- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): POM metadata, sources/Javadoc, checksums, and OpenPGP signatures.
- [Sonatype Central — Publishing via Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): Central Publisher Portal and bundle/checksum generation.
- [Sonatype Central — Working with PGP Signatures](https://central.sonatype.org/publish/requirements/gpg/): signing/verifying `.asc` and managing public keys.
- [Sonatype Central — Immutability](https://central.sonatype.org/publish/requirements/immutability/): not overwriting/deleting public artifacts and fixing bugs via new versions.
- [Sonatype Central — Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/): reviewing artifact sets and unnecessary accompanying files.

**Conclusion:** A Maven release can only be trusted when **artifact files, published POM, and dependencies are all right; checksums reconcile; signatures/identities are verified when required by policy; and a consumer outside the source tree resolves and runs successfully**. `BUILD SUCCESS` is a build signal, not a replacement for repository QA. Verify `.pom`, main binary, `-sources.jar`, `-javadoc.jar`, checksum sidecars, `.asc`, and release provenance file by file; for immutable releases, fix bugs with a new version rather than silently replacing the same coordinates.
