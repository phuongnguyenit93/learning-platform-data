# Bundle Exercise: Inspecting Layout, Coordinates, and File Set Before Uploading

## 1. Practice Objectives

In this lab, you will create a release candidate for the JVM library `bundle-lab:1.0.0`, have the Central Publishing Maven Plugin generate a local ZIP bundle, and then inspect its structure, Maven coordinates (GAV), classifiers, POM, signatures, and checksums before uploading.

The goal is to demonstrate that the bundle is ready according to the Maven Repository Layout. The lab uses the illustrative namespace `org.example.training` and enables `skipUpload=true`, so no Central User Token is needed, no deployment is created on the Portal, and no real artifact is published. When applying to a project, replace the illustrative namespace with a groupId belonging to a verified namespace and perform a separate approval step.

After the lab, you will be able to:

- Create a release bundle with Maven containing the required artifacts.
- Explain the relationship between the GAV and directory paths inside the bundle.
- Check filenames, classifiers, and components for each GAV.
- Verify the POM matches the coordinates in the path.
- Verify OpenPGP signatures and payload checksums.
- Detect extra files, missing files, wrong ZIP root directories, and unwanted Maven metadata.
- Make a pass/fail decision before uploading.

**Reference duration:** 60–90 minutes, depending on preparing JDK, Maven, and GnuPG.

## 2. Scope and Prerequisites

This lab only builds and inspects a local bundle. Do not upload to the Central Publisher Portal. Use a dedicated signing key for practice; do not use a real publisher private key if unnecessary.

| Component | Requirement |
| --- | --- |
| JDK | JDK 17 or a version compatible with the project |
| Maven | Maven 3.9+ and Maven Wrapper if the project has one |
| GnuPG | GnuPG CLI and a secret key capable of signing |
| Project | A Maven JAR project with Java source and POM metadata |
| Plugins | Source Plugin, Javadoc Plugin, GPG Plugin, and Central Publishing Maven Plugin |
| Connectivity | Repository access to download plugins/dependencies during build |

Check the tools:

```bash
java -version
mvn -version
gpg --version
```

If you do not yet have a GPG key for the lab, generate a local key. The example below creates a 3072-bit RSA signing key valid for one year; GnuPG will prompt for key details and a passphrase:

```bash
gpg --quick-generate-key "Bundle Lab Local <bundle-lab@example.invalid>" rsa3072 sign 1y
gpg --list-secret-keys --keyid-format LONG
```

Only use this key for local bundle testing. When releasing for real, use the published publisher key and verify the fingerprint according to your organization's process.

## 3. Creating the Practice Project

Create the `bundle-lab` directory with the structure:

```text
bundle-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── org/
                └── example/
                    └── training/
                        └── BundleLab.java
```

### 3.1. Create the Java Class

Create the file `src/main/java/org/example/training/BundleLab.java`:

```java
package org.example.training;

/**
 * Small library used to practise Maven Central bundle inspection.
 */
public final class BundleLab {

    private BundleLab() {
    }

    /**
     * Returns a greeting for the supplied name.
     *
     * @param name recipient name
     * @return greeting text
     */
    public static String greet(String name) {
        return "Hello, " + name;
    }
}
```

Javadoc comments help the Javadoc task produce API content to package. This is an illustrative project; you can add unit tests if you want to verify library behavior.

### 3.2. Create the POM

Create `pom.xml` with a fixed GAV, metadata, and the required plugins:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.training</groupId>
    <artifactId>bundle-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <name>Bundle Lab</name>
    <description>Local practice project for inspecting a Maven Central publishing bundle.</description>
    <url>https://example.org/bundle-lab</url>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
        </license>
    </licenses>
    <developers>
        <developer>
            <name>Bundle Lab Training Team</name>
            <email>bundle-lab@example.invalid</email>
        </developer>
    </developers>
    <scm>
        <connection>scm:git:https://example.org/training/bundle-lab.git</connection>
        <developerConnection>scm:git:ssh://git@example.org/training/bundle-lab.git</developerConnection>
        <url>https://example.org/training/bundle-lab</url>
    </scm>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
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
                <artifactId>maven-source-plugin</artifactId>
                <version>3.4.0</version>
                <executions>
                    <execution>
                        <id>attach-sources</id>
                        <goals>
                            <goal>jar-no-fork</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-javadoc-plugin</artifactId>
                <version>3.12.0</version>
                <executions>
                    <execution>
                        <id>attach-javadocs</id>
                        <goals>
                            <goal>jar</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-gpg-plugin</artifactId>
                <version>3.2.8</version>
                <executions>
                    <execution>
                        <id>sign-artifacts</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>sign</goal>
                        </goals>
                        <configuration>
                            <bestPractices>true</bestPractices>
                        </configuration>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.sonatype.central</groupId>
                <artifactId>central-publishing-maven-plugin</artifactId>
                <version>0.12.0</version>
                <extensions>true</extensions>
                <configuration>
                    <publishingServerId>central</publishingServerId>
                    <autoPublish>false</autoPublish>
                    <skipUpload>true</skipUpload>
                    <deploymentName>bundle-lab-1.0.0-local-check</deploymentName>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

**Note:** `org.example.training` and the website/SCM/email details are illustrative data. Do not upload this project. When publishing for real, groupId must belong to a verified namespace; the POM must contain the publisher's real metadata.

`skipUpload=true` tells the Central Publishing Maven Plugin to perform staging and create the ZIP as usual, then stop before uploading. With plugin 0.12.0, the bundle is written by default to `target/central-publishing/central-bundle.zip`. This configuration lets you practice inspecting the exact file the plugin prepares without needing a Central token.

## 4. Building and Generating the Local Bundle

From the directory containing `pom.xml`, run:

```bash
mvn --batch-mode clean deploy
```

The command walks through the Maven lifecycle:

1. `compile`: compiles Java classes.
2. `package`: builds the main JAR, sources JAR, and Javadoc JAR.
3. `verify`: GPG Plugin signs the POM and attached artifacts.
4. `deploy`: Central Publishing Maven Plugin stages files, generates checksums, and creates the ZIP bundle; `skipUpload=true` prevents sending the bundle to the Portal.

If GnuPG asks for a passphrase, enter the passphrase for the local key. In CI, supply the secret through a secure mechanism supported by the plugin; do not write the passphrase in the POM or command line.

Expected output:

```text
target/
├── bundle-lab-1.0.0.jar
├── bundle-lab-1.0.0-sources.jar
├── bundle-lab-1.0.0-javadoc.jar
├── central-staging/
│   └── org/example/training/bundle-lab/1.0.0/
└── central-publishing/
    └── central-bundle.zip
```

The plugin may create additional intermediate files or checksum sidecars depending on configuration and version. Do not conclude the bundle passes just because Maven prints `BUILD SUCCESS`; open the ZIP and inspect its contents.

If the build fails:

- Compile error: check JDK and `maven.compiler.release`.
- Javadoc error: run `mvn javadoc:jar` to isolate source/doclint/classpath errors.
- GPG error: check `gpg --list-secret-keys`, the agent, and the key fingerprint.
- No bundle: check the Central plugin version, extensions flag, and logs in the deploy phase.

## 5. Understanding How GAV Maps to Maven Repository Layout

With:

| Property | Value |
| --- | --- |
| `groupId` | `org.example.training` |
| `artifactId` | `bundle-lab` |
| `version` | `1.0.0` |

The groupId is split into directories at each dot:

```text
org.example.training
        ↓
org/example/training
```

The version path must be:

```text
org/example/training/bundle-lab/1.0.0/
```

Do not use an arbitrary directory like `org.example.training` or `bundle-lab-1.0.0` in place of these path levels. `artifactId` and `version` must also match the file basenames.

### 5.1. Expected File List

Main payloads:

| Type | File |
| --- | --- |
| POM | `bundle-lab-1.0.0.pom` |
| Main JAR | `bundle-lab-1.0.0.jar` |
| Sources | `bundle-lab-1.0.0-sources.jar` |
| Javadoc | `bundle-lab-1.0.0-javadoc.jar` |

Corresponding detached signatures:

```text
bundle-lab-1.0.0.pom.asc
bundle-lab-1.0.0.jar.asc
bundle-lab-1.0.0-sources.jar.asc
bundle-lab-1.0.0-javadoc.jar.asc
```

Required checksums for each payload:

```text
bundle-lab-1.0.0.pom.md5
bundle-lab-1.0.0.pom.sha1
bundle-lab-1.0.0.jar.md5
bundle-lab-1.0.0.jar.sha1
bundle-lab-1.0.0-sources.jar.md5
bundle-lab-1.0.0-sources.jar.sha1
bundle-lab-1.0.0-javadoc.jar.md5
bundle-lab-1.0.0-javadoc.jar.sha1
```

`.sha256` and `.sha512` are supported but not required. Do not confuse checksums with signatures: checksums confirm the digest; `.asc` verifies the payload's OpenPGP signature.

## 6. Extracting and Inspecting the ZIP Structure

### 6.1. Extract the Bundle

On Windows PowerShell:

```powershell
$bundle = "target/central-publishing/central-bundle.zip"
$inspect = "target/bundle-inspect"

if (Test-Path $inspect) {
    Remove-Item -LiteralPath $inspect -Recurse -Force
}

Expand-Archive -LiteralPath $bundle -DestinationPath $inspect
Get-ChildItem -LiteralPath $inspect -Recurse -File |
    Select-Object -ExpandProperty FullName
```

On Linux/macOS:

```bash
rm -rf target/bundle-inspect
mkdir -p target/bundle-inspect
unzip -q target/central-publishing/central-bundle.zip -d target/bundle-inspect
find target/bundle-inspect -type f | sort
```

### 6.2. Check the ZIP Root

After extraction, relative paths must start at `org/example/training/...`. There must not be an extra wrapper directory such as:

```text
central-staging/org/example/training/bundle-lab/1.0.0/...
bundle-lab/central-staging/org/example/training/bundle-lab/1.0.0/...
```

A manually uploaded bundle must extract directly into Maven Repository Layout. An outer nested staging directory prevents the Portal from finding the POM at the expected location.

### 6.3. Check the GAV Directory

On PowerShell:

```powershell
$versionDir = Join-Path $inspect "org\example\training\bundle-lab\1.0.0"
if (-not (Test-Path -LiteralPath $versionDir)) {
    throw "Missing Maven layout for org.example.training:bundle-lab:1.0.0"
}

Get-ChildItem -LiteralPath $versionDir -File |
    Select-Object -ExpandProperty Name |
    Sort-Object
```

If the directory does not exist, check groupId, artifactId, version, staging root, and exclude configurations. Do not rename directories manually to cover up a wrong GAV in the POM.

## 7. Comparing the POM Against GAV and Path

The POM located in `org/example/training/bundle-lab/1.0.0/` must declare exactly:

```xml
<groupId>org.example.training</groupId>
<artifactId>bundle-lab</artifactId>
<version>1.0.0</version>
```

Check with PowerShell:

```powershell
$pomPath = Join-Path $versionDir "bundle-lab-1.0.0.pom"
[xml]$pom = Get-Content -LiteralPath $pomPath -Raw
$ns = New-Object System.Xml.XmlNamespaceManager($pom.NameTable)
$ns.AddNamespace("m", "http://maven.apache.org/POM/4.0.0")

$groupId = $pom.SelectSingleNode("/m:project/m:groupId", $ns).InnerText
$artifactId = $pom.SelectSingleNode("/m:project/m:artifactId", $ns).InnerText
$version = $pom.SelectSingleNode("/m:project/m:version", $ns).InnerText

if ($groupId -ne "org.example.training") { throw "groupId mismatch: $groupId" }
if ($artifactId -ne "bundle-lab") { throw "artifactId mismatch: $artifactId" }
if ($version -ne "1.0.0") { throw "version mismatch: $version" }
if ($version.EndsWith("-SNAPSHOT")) { throw "Snapshot version is not a release" }

"GAV PASS: {0}:{1}:{2}" -f $groupId, $artifactId, $version
```

If a POM inherits `groupId` or `version` from a parent, XPath must read effective values from Maven rather than only looking at direct nodes. In this lab, all three coordinates are declared directly for easy checking.

For real releases, groupId must belong to a verified namespace on the Central Portal. `org.example.training` is only an illustrative coordinate, not a granted publishing permission.

## 8. Checking the File Set and Classifiers

Run the required filename check on PowerShell:

```powershell
$required = @(
    "bundle-lab-1.0.0.pom",
    "bundle-lab-1.0.0.jar",
    "bundle-lab-1.0.0-sources.jar",
    "bundle-lab-1.0.0-javadoc.jar"
)

foreach ($name in $required) {
    $path = Join-Path $versionDir $name
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Missing payload: $name"
    }
}

"Required payloads: PASS"
```

Check classifiers:

- `bundle-lab-1.0.0.jar` is the main artifact, with no classifier.
- `bundle-lab-1.0.0-sources.jar` has classifier `sources`.
- `bundle-lab-1.0.0-javadoc.jar` has classifier `javadoc`.

Names like `bundle-lab-1.0.0-test-sources.jar` or `bundle-lab-1.0.0-tests.jar` do not substitute for the main component's source/Javadoc JARs.

Inspect JAR contents:

```bash
jar tf target/bundle-lab-1.0.0.jar
jar tf target/bundle-lab-1.0.0-sources.jar
jar tf target/bundle-lab-1.0.0-javadoc.jar
```

The output should show:

- Main JAR has `org/example/training/BundleLab.class`.
- Sources JAR has `org/example/training/BundleLab.java`.
- Javadoc JAR has API pages for `org.example.training.BundleLab` and related HTML resources.

Files with the right names that are empty or contain the wrong content are still invalid bundles.

## 9. Verifying Signatures and Checksums

### 9.1. Verify OpenPGP Signatures

From the project directory or using full paths:

```bash
gpg --verify target/bundle-inspect/org/example/training/bundle-lab/1.0.0/bundle-lab-1.0.0.pom.asc target/bundle-inspect/org/example/training/bundle-lab/1.0.0/bundle-lab-1.0.0.pom
gpg --verify target/bundle-inspect/org/example/training/bundle-lab/1.0.0/bundle-lab-1.0.0.jar.asc target/bundle-inspect/org/example/training/bundle-lab/1.0.0/bundle-lab-1.0.0.jar
gpg --verify target/bundle-inspect/org/example/training/bundle-lab/1.0.0/bundle-lab-1.0.0-sources.jar.asc target/bundle-inspect/org/example/training/bundle-lab/1.0.0/bundle-lab-1.0.0-sources.jar
gpg --verify target/bundle-inspect/org/example/training/bundle-lab/1.0.0/bundle-lab-1.0.0-javadoc.jar.asc target/bundle-inspect/org/example/training/bundle-lab/1.0.0/bundle-lab-1.0.0-javadoc.jar
```

Each command must report a valid signature. Compare the public key fingerprint with the key used for signing. A valid signature with the lab key only proves the bundle is consistent with the lab key; it does not prove a real publisher's identity.

### 9.2. Check Checksums

Each payload must have valid `.md5` and `.sha1` files. PowerShell example verifying SHA-1 (and MD5):

```powershell
$payloadNames = @(
    "bundle-lab-1.0.0.pom",
    "bundle-lab-1.0.0.jar",
    "bundle-lab-1.0.0-sources.jar",
    "bundle-lab-1.0.0-javadoc.jar"
)

foreach ($name in $payloadNames) {
    $payload = Join-Path $versionDir $name
    foreach ($algorithm in @("MD5", "SHA1")) {
        $sidecar = Join-Path $versionDir ($name + "." + $algorithm.ToLowerInvariant())
        if (-not (Test-Path -LiteralPath $sidecar -PathType Leaf)) {
            throw "Missing checksum: $sidecar"
        }

        $expected = ((Get-Content -LiteralPath $sidecar -Raw).Trim() -split "\s+")[0].ToLowerInvariant()
        $actual = (Get-FileHash -LiteralPath $payload -Algorithm $algorithm).Hash.ToLowerInvariant()
        if ($expected -ne $actual) {
            throw "$algorithm mismatch for $name"
        }
    }
}

"MD5 and SHA-1 checksums: PASS"
```

If the plugin configuration also generates `.sha256` or `.sha512`, you can add the corresponding algorithms to the list to verify.

`.asc` signatures do not need checksums to satisfy Central requirements; checksum sidecars do not need `.asc` signatures. Some configurations may also generate checksums for signature files; those are extra files, not substitutes for payload signatures.

## 10. Checking for Extra Files and Unwanted Metadata

List all files in the version directory:

```powershell
Get-ChildItem -LiteralPath $versionDir -File |
    Select-Object -ExpandProperty Name |
    Sort-Object
```

Check for signs of:

- `maven-metadata.xml` or `maven-metadata-local.xml` files that do not belong to the release payload of the GAV being checked.
- `_remote.repositories`, `.lastUpdated`, or local Maven metadata leaking into staging.
- Build logs, temporary files, unrelated source files, or duplicate archives.
- Duplicate classifiers with identical content.
- POM or files with a different version than the version directory.
- A module in a multi-module build unintentionally excluded.

Central Publishing Maven Plugin 0.12.0 handles some local metadata generated by Maven in staging before bundling. Even so, you must inspect the final ZIP; do not rely on assuming every build tool or plugin cleans intermediate files properly.

Do not delete a file merely because its name looks unfamiliar before knowing whether it is an artifact intentionally published by the project. Cross-reference the file list with the publication and plugin configuration before removing anything.

## 11. Checking the ZIP and Upload Limits

The Central Publisher Portal accepts archives in Maven Repository Layout. One archive can contain multiple components/GAVs, but one publishing request uploads only one ZIP. The maximum archive size is 1 GB. The archive must be extractable with standard tools and have no extra wrapper directories.

On PowerShell, check the size:

```powershell
$bundle = Get-Item -LiteralPath "target/central-publishing/central-bundle.zip"
"Bundle size (bytes): $($bundle.Length)"
if ($bundle.Length -ge 1GB) {
    throw "Bundle must be smaller than 1 GB"
}
```

On Linux/macOS:

```bash
ls -lh target/central-publishing/central-bundle.zip
unzip -t target/central-publishing/central-bundle.zip
```

If the ZIP cannot be opened, exceeds the size limit, or has the wrong structure, fix the local bundle and create a new deployment. Do not repeatedly try to upload an archive known to be invalid.

## 12. Intentional Error Exercises

After completing a valid bundle, make a copy of `target/bundle-inspect` to test errors. Do not modify the original bundle.

| Experiment | Change | Expected Result |
| --- | --- | --- |
| Wrong GAV path | Rename directory `org/example/training` to `org/example/train` | POM and directory no longer match the namespace |
| Wrong artifactId in POM | Change `bundle-lab` to `bundle-lab-core` | GAV check fails |
| Wrong version | Change POM to `1.0.1` while keeping directory `1.0.0` | GAV/version mismatch |
| Snapshot release | Change POM version to `1.0.0-SNAPSHOT` | Invalid release candidate |
| Missing sources | Delete `*-sources.jar` | Required payload check fails |
| Wrong classifier | Rename sources to `*-test-sources.jar` | Main sources classifier missing |
| Missing signature | Delete `*-javadoc.jar.asc` | Signature check fails |
| Modified payload | Append bytes to JAR after signing | GPG verify and checksum verify fail |
| Wrong checksum | Modify `.sha1` contents | Checksum verification fails |
| ZIP with wrapper folder | Package an extra `bundle-lab/` directory at the root | Layout check fails |
| Extra files | Add logs or `_remote.repositories` file | Bundle audit requires review/removal |

Record which errors are detected by automated checks and which require a reviewer reading the contents. A good process not only checks file existence, but also verifies coordinates, contents, and integrity.

## 13. Acceptance Criteria

A bundle is considered to pass the lab when all of the following conditions hold:

- [ ] ZIP is generated by Central Publishing Maven Plugin with `skipUpload=true`.
- [ ] ZIP extracts successfully and the root follows Maven Repository Layout.
- [ ] Path `groupId/artifactId/version` matches the GAV in the POM.
- [ ] Version is a release version, not ending in `-SNAPSHOT`.
- [ ] Contains POM, main JAR, sources JAR, and Javadoc JAR.
- [ ] Classifiers `sources` and `javadoc` are named accurately.
- [ ] Contents of the three JARs match their artifact types.
- [ ] POM, main JAR, sources, and Javadoc have valid `.asc` signatures.
- [ ] Each payload has `.md5` and `.sha1` matching its contents.
- [ ] No local Maven metadata or unwanted temporary files.
- [ ] Bundle is smaller than 1 GB and has no extra wrapper directories.
- [ ] `skipUpload=true` remains enabled; no deployment was sent to the Portal.

If any mandatory condition fails, fix the project/build, re-run from `clean`, and inspect the new bundle. Do not manually edit an old ZIP and treat it as the output of a reproducible build.

## 14. Preparing for a Real Upload

After passing the lab, to transition to a real release:

1. Replace the illustrative GAV with a groupId belonging to a verified namespace and an official release version.
2. Replace illustrative POM metadata with real website, SCM, license, and developer contact info.
3. Use the publisher's signing key; verify the fingerprint and private key control.
4. Confirm the bundle was built from the reviewed tag/commit and exact tested artifacts.
5. Save the ZIP, digest, file manifest, and build log as a release record.
6. Only after approval, replace `skipUpload=true` with the appropriate upload workflow and supply the Central User Token from a secret store.
7. Track the deployment to `VALIDATED`; with `USER_MANAGED`, publish after reviewer verification.
8. After publishing, verify the GAV and download public artifacts to check checksums/signatures.

Maven Central does not allow replacing or deleting the contents of a published release like ordinary files. If a published bundle is faulty, create a new version after fixing and re-verifying.

## 15. Self-Check Questions

1. Why does groupId `org.example.training` become path `org/example/training`?
2. If the POM specifies version `1.0.1` while the directory is `1.0.0`, what is wrong?
3. Why does `*-test-sources.jar` not replace `*-sources.jar`?
4. How does `skipUpload=true` in Central Publishing Maven Plugin help the lab?
5. Why must the ZIP extract directly to the groupId directory without a wrapper folder?
6. What two different things do checksums and `.asc` signatures verify?
7. If GPG verify passes but SHA-1 fails, what must be investigated?
8. Why inspect the file list after the plugin builds the ZIP instead of only checking `target/`?
9. Which local Maven metadata files should be identified before uploading?
10. Why must the illustrative namespace in the lab not be used for a real upload?
11. If a multi-module ZIP contains three GAVs, how must each component be verified?
12. If a bundle passes checks but has not been approved by a reviewer yet, what is the next step?

**Answer hints:** (1) Maven Repository Layout converts each dot in groupId into a directory level. (2) Coordinates in the POM do not match the path; consumers may resolve incorrectly or validation will reject it. (3) Classifier `test-sources` describes test code, not the source of the main artifact. (4) The plugin performs staging/ZIP creation but stops before upload, requiring no token. (5) The Portal expects Maven Repository Layout directly at the archive root. (6) Checksums verify the digest; signatures verify the payload was signed with the corresponding key. (7) The file may have changed after checksum generation, the sidecar is wrong, or the wrong file is being checked; compare both digest and signature on the exact same payload. (8) Files in `target/` are not guaranteed to be attached/staged; the ZIP is what gets uploaded. (9) `maven-metadata.xml`, `maven-metadata-local.xml`, `_remote.repositories`, `.lastUpdated`. (10) The namespace must be verified and owned by the publisher. (11) Check each path/GAV, POM, payloads, signatures, and checksums independently. (12) Keep the bundle local, wait for approval; do not upload/publish yet.

## 16. Official References

- [Sonatype Central — Publishing by Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/): Maven Repository Layout, archive format, size limits, and uploading a bundle.
- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): GAV, POM metadata, sources/Javadoc, signatures, and checksums.
- [Sonatype Central — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): configuring Central Publishing Maven Plugin, `skipUpload`, staging, and output bundle.
- [Sonatype Central — Publisher API](https://central.sonatype.org/publish/publish-portal-api/): uploading bundles, deployment IDs, and querying status.
- [Sonatype Central — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): published releases cannot be replaced or deleted.

Complete the lab when the local ZIP has valid Maven Repository Layout, all GAVs and classifiers match, the POM has proper metadata, payloads have valid signatures/checksums, and there are no unwanted staging files. At that point, a reviewer can inspect a specific candidate before authorizing upload.
