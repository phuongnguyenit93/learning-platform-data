# Reducing Duplicate Attachments While Keeping All Required Components

A Maven Central release can contain many more files than the artifacts a developer sees in the POM. Beyond the POM and main JAR, the build produces a Sources JAR, Javadoc JAR, OpenPGP signatures, and checksums. Some plugins also attach alternate archives, duplicate-content classifiers, or checksums of the signature files themselves. Without inspecting staging outputs, an organization can spend file count and release size on files that add no value for consumers.

Reducing file count does not mean arbitrarily deleting auxiliary files. Maven Central requires a minimum set of components so consumers can download metadata, sources, Javadoc, checksums, and verify signatures. This lesson explains how to distinguish required files from supplementary files, detect duplicate content, configure Maven/Gradle, and audit bundles before uploading.

This lesson belongs to the **Operations and Limits** chapter of the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module. The goal is to eliminate unnecessary files while preserving full consumability, integrity verification, and provenance verification of the release.

## 1. Why does every attachment matter?

Central counts published files toward an organization's publishing usage. A file can be an artifact used directly by consumers, Maven metadata, a signature, or a checksum. Consequently, a single JAR can generate many files in the repository.

For example, a Java library releasing version 1.6.0 has:

~~~text
retry-client-1.6.0.pom
retry-client-1.6.0.jar
retry-client-1.6.0-sources.jar
retry-client-1.6.0-javadoc.jar
~~~

Those four content files are not the whole release. For each deployed content/metadata file, corresponding .md5, .sha1 checksums and an .asc signature are required. Two exceptions are that .asc files do not need checksums, and checksum files do not need signatures.

If a plugin adds an archive retry-client-1.6.0-all.jar containing the exact same content already in the main JAR, that archive increases file count without helping consumers. If the build also attaches .asc.md5 and .asc.sha1, those checksum files are likewise unnecessary under Central requirements.

Before optimizing, open Usage Center to check whether the growing metric is **file count**, **release size**, or **release count**. This lesson focuses on file count and auxiliary files; reducing file count does not necessarily reduce release size significantly if the removed files are small.

## 2. Required file set for a Java library

For components with non-pom packaging, Central requires the main artifact, POM, Sources JAR, and Javadoc JAR. Each content/metadata file requires signatures and checksums per the rules below; signature files and checksum files have their own exceptions.

| Component | Required? | Role |
| --- | --- | --- |
| POM | Yes | GAV, project metadata, and dependencies for Maven/Gradle resolution. |
| Main artifact, typically JAR | Yes | Primary binary used by consumers. |
| Sources JAR | Yes for non-pom packaging | Allows IDEs and developers to browse source code. |
| Javadoc JAR | Yes for non-pom packaging | Allows IDEs and developers to view API documentation. |
| .asc for each content/metadata file | Yes | OpenPGP signature for the corresponding file. |
| .md5 and .sha1 for each content/metadata file | Yes | Sidecar checksums per current Central requirements. |
| .sha256 and .sha512 | Optional | Additional checksums; may be kept if required by organizational policy. |
| Extra classifiers | Project-dependent | Keep only if consumers genuinely need that variant. |
| Alternate distribution archives | Not required by default | Can be omitted if content is duplicated and there is no dedicated use case. |

For the retry-client-1.6.0 example, the standard minimum file set under checksum/signature rules consists of:

~~~text
retry-client-1.6.0.pom
retry-client-1.6.0.pom.asc
retry-client-1.6.0.pom.md5
retry-client-1.6.0.pom.sha1

retry-client-1.6.0.jar
retry-client-1.6.0.jar.asc
retry-client-1.6.0.jar.md5
retry-client-1.6.0.jar.sha1

retry-client-1.6.0-sources.jar
retry-client-1.6.0-sources.jar.asc
retry-client-1.6.0-sources.jar.md5
retry-client-1.6.0-sources.jar.sha1

retry-client-1.6.0-javadoc.jar
retry-client-1.6.0-javadoc.jar.asc
retry-client-1.6.0-javadoc.jar.md5
retry-client-1.6.0-javadoc.jar.sha1
~~~

That is 4 content files and 12 accompanying files, totaling 16 files for one standard JAR component. This count excludes optional SHA-256/SHA-512 checksums or extra classifiers.

### Exception for POM-only components

Parent POMs and BOMs typically have pom packaging. Under Central requirements, projects with pom packaging do not need a Sources JAR or Javadoc JAR. The POM is still a deployed file, so it still requires an .asc signature and .md5 and .sha1 checksums.

A BOM containing no JAR should not generate a dummy JAR just to match the file set of a Java library. Check the actual packaging in the POM and apply the corresponding requirement set.

If a project cannot provide sources or documentation, Sonatype allows a placeholder JAR to pass validation and recommends including a README pointing users to where information can be obtained. This is an exception to satisfy validation, not a reason to silently omit Sources/Javadoc.

## 3. Checksum and signature rules: do not accidentally delete required files

Three file groups must be distinguished:

1. **Content/metadata files:** POM, JAR, Sources JAR, Javadoc JAR, and additional published artifacts.
2. **Signature files:** .asc files corresponding to each deployed file.
3. **Checksum files:** .md5, .sha1, and possibly .sha256, .sha512 corresponding to deployed files.

Central rules:

- Each deployed content/metadata file needs valid .md5 and .sha1 checksums.
- .sha256 and .sha512 are supported but not required.
- Each deployed content/metadata file needs a GPG/PGP .asc signature.
- .asc files do not need checksum files.
- Checksum files do not need .asc files.

Valid example:

~~~text
retry-client-1.6.0.jar
retry-client-1.6.0.jar.asc
retry-client-1.6.0.jar.md5
retry-client-1.6.0.jar.sha1
~~~

The following files are redundant if generated solely to checksum signatures:

~~~text
retry-client-1.6.0.jar.asc.md5
retry-client-1.6.0.jar.asc.sha1
retry-client-1.6.0.jar.asc.sha256
retry-client-1.6.0.jar.asc.sha512
~~~

Do not delete retry-client-1.6.0.jar.md5 or .sha1 just because you see an .asc signature next to it. A JAR's checksum and a JAR's signature serve two different verification checks. Likewise, do not generate .asc files for .md5/.sha1 files.

If an organization wants to keep SHA-256/SHA-512 to satisfy internal policy, it may continue publishing them. File count optimization must be guided by consumer requirements, Central rules, and organizational security policy, not file count alone.

## 4. Identifying supplementary files and duplicate content

A file should only be published if it has a clear distribution purpose. Common groups to review:

| Supplementary file | When can it be removed? | When must it be kept? |
| --- | --- | --- |
| *-all.jar, *-uber.jar, *-shaded.jar | When content duplicates the main JAR or no consumer uses that variant. | When it is a documented distribution binary and consumers require shaded dependencies. |
| *-bin.zip, *-dist.zip, *.tar.gz | When the archive merely repackages already-present JARs/POMs with no distinct download scenario. | When the project provides a standalone distribution package with required launchers, configs, or runtime. |
| Classifiers such as tests, test-fixtures, integration | When used only internally during builds and no external consumer depends on them. | When other projects genuinely depend on those test fixtures or test APIs. |
| Multiple JARs with different classifiers but identical bytes | When only the classifier name differs and no meaningful variant is represented. | When classifiers represent distinct compatibility contracts even if contents happen to match in a particular release. |
| Extra source/documentation archives | When duplicating Sources JAR/Javadoc JAR or just a redundant ZIP copy. | When providing an extra format or documentation that consumers are instructed to use. |
| Checksums .asc.md5, .asc.sha1, .asc.sha256, .asc.sha512 | Can be removed; not needed for Central. | Only keep if a specific internal system requires them and accepts the added file count. |
| Checksums .sha256, .sha512 of deployed files | Can be removed if policy only requires .md5/.sha1 per Central. | Keep when required by consumers or organizational security policy. |
| Logs, reports, test results, build caches, temporary archives | Do not publish if not intended for consumers. | Store in internal CI/evidence stores rather than Maven Central if needed for audit. |

Do not delete a file simply because its name contains sources, javadoc, tests, or a classifier. Determine whether consumers use that file, whether POM/Gradle metadata references it, and whether it is committed in product documentation.

### Identical checksums do not always mean redundant

Two artifacts with the same SHA-256 share identical content bytes at the time of inspection. However, if two classifiers carry different contract meanings or consumers depend on both coordinates, removing one classifier can break compatibility.

Use checksums to find duplicate candidates; decisions to drop files must consider functionality, classifiers, metadata, and consumer usage. Do not automatically delete every file with matching digests.

## 5. Creating an allowlist before building the bundle

The easiest way to stay in control is to define which files are allowed in a release. For a simple Java library, an allowlist may include:

- POM.
- Main JAR.
- Sources JAR.
- Javadoc JAR.
- .asc, .md5, .sha1 corresponding to the four files above.

For projects with multiple modules/classifiers, build an allowlist by GAV and artifact type. For example:

| GAV | Artifact | Classifier | Reason to keep |
| --- | --- | --- | --- |
| com.acme.platform:retry-client:1.6.0 | JAR | (none) | Main binary |
| com.acme.platform:retry-client:1.6.0 | JAR | sources | Required by Central |
| com.acme.platform:retry-client:1.6.0 | JAR | javadoc | Required by Central |
| com.acme.platform:retry-client:1.6.0 | JAR | tests | Do not publish if internal-only |
| com.acme.platform:retry-client:1.6.0 | ZIP | bin | Keep only if it is a supported distribution package |

The allowlist should be reviewed alongside release notes and dependency metadata. When changing published files, recheck user guides, Gradle module metadata, Maven POMs, and downstream pipelines to see whether any rely on that classifier.

## 6. Finding duplicate content with SHA-256

Different filenames do not prove different contents. You can compute SHA-256 hashes of content artifacts to find repeated archives.

Linux/macOS example, skipping sidecar checksums and signatures to focus on comparing payloads:

~~~bash
STAGING="build/central-staging"

find "$STAGING" -type f \
  ! -name "*.md5" \
  ! -name "*.sha1" \
  ! -name "*.sha256" \
  ! -name "*.sha512" \
  ! -name "*.asc" \
  -print0 |
  sort -z |
  xargs -0 sha256sum |
  sort -k1,1
~~~

Lines with the same digest are candidates with identical contents. Inspect duplicate groups by name, classifier, and purpose before removing any file.

PowerShell:

~~~powershell
$staging = "build/central-staging"

Get-ChildItem -LiteralPath $staging -File -Recurse |
    Where-Object {
        $_.Name -notmatch '\.(md5|sha1|sha256|sha512|asc)$'
    } |
    Get-FileHash -Algorithm SHA256 |
    Group-Object Hash |
    Where-Object { $_.Count -gt 1 } |
    ForEach-Object {
        Write-Output ("DUPLICATE HASH: " + $_.Name)
        $_.Group | ForEach-Object { Write-Output ("  " + $_.Path) }
    }
~~~

The script only reports groups with matching hashes; it does not delete files automatically. For recompressed JARs or archives containing different timestamps, logical contents may be identical even though SHA-256 hashes differ. When deeper comparison is needed, inspect the extracted archive contents and confirm whether differences are meaningful.

## 7. Auditing the Maven Repository Layout inventory

After building and staging, generate a file list:

~~~bash
find build/central-staging -type f -printf '%P\n' | sort \
  > release-evidence/published-files.txt
~~~

Inspect the inventory:

~~~bash
cat release-evidence/published-files.txt
~~~

For each GAV, the release team should verify:

1. POM is present with matching coordinates.
2. Main artifact is present.
3. Sources JAR and Javadoc JAR are present if packaging is not pom.
4. .asc, .md5, .sha1 exist for each deployed file.
5. No checksum sidecars exist for .asc files.
6. No .asc signatures exist for checksum files.
7. No duplicate archives/classifiers without a use case.
8. No temporary files, logs, reports, or build caches.
9. No overwritten files of the same name or previously published component versions being resubmitted.
10. Remaining files match the allowlist and consumer documentation.

You can save the inventory along with internal SHA-256 checksums to compare before and after bundling. The inventory does not replace required sidecar checksums; it tells release reviewers exactly which files were placed into the archive.

## 8. Reducing redundant files in Maven

Maven typically generates artifacts through multiple plugins:

- maven-jar-plugin generates the main JAR.
- maven-source-plugin generates the Sources JAR.
- maven-javadoc-plugin generates the Javadoc JAR.
- maven-assembly-plugin generates distribution archives.
- maven-shade-plugin generates shaded/uber JARs.
- build-helper-maven-plugin can attach additional artifacts/classifiers.

Plugins producing extra outputs are not inherently wrong. Each execution must be checked to ensure it actually produces a file consumers need.

### Keeping the standard file set

Example configuration for generating Sources/Javadoc:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-source-plugin</artifactId>
            <version>3.3.1</version>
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
            <version>3.11.2</version>
            <executions>
                <execution>
                    <id>attach-javadocs</id>
                    <goals>
                        <goal>jar</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

These are the standard supplementary artifacts required for library releases. Do not drop these two plugins to cut file count if the project uses jar packaging.

### Reviewing extra archives and classifiers

If maven-assembly-plugin builds a ZIP/TAR containing only already-published JARs, determine whether consumers genuinely download that archive. If not, remove the attach-archive execution from the release lifecycle or run it only in a separate distribution profile not published to Central.

If maven-shade-plugin builds a shaded JAR, decide based on the API and dependency model: a shaded artifact may be the main product or a variant consumers need. If it is only used to run internal integration tests, do not attach it to the publication.

Check build-helper-maven-plugin to avoid attaching the same file again under another classifier. An artifact with a different classifier is still a separate published file and increases file count.

### Reducing redundant checksums with Central Publishing Maven Plugin

Central Publishing Maven Plugin has a checksums configuration:

~~~xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>0.12.0</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
        <checksums>required</checksums>
    </configuration>
</plugin>
~~~

Values:

| Value | Result |
| --- | --- |
| all | Generates MD5, SHA-1, SHA-256, and SHA-512. |
| required | Generates only MD5 and SHA-1 per Central requirements. |
| none | Plugin generates no checksums. Only use if another tool generates all required checksums before validation. |

The current default is all. If the organization does not require SHA-256/SHA-512 sidecars in the repository, required reduces checksum file count while still meeting Central minimums. Do not choose none unless the pipeline already has another step generating and verifying .md5/.sha1 for every deployed file.

## 9. Reducing redundant files in Gradle

Gradle's Java component can automatically attach Sources/Javadoc when configured:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
    id("signing")
}

group = "com.acme.platform"
version = "1.6.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}

signing {
    sign(publishing.publications["mavenJava"])
}
~~~

from(components["java"]) publishes the Java component; withSourcesJar() and withJavadocJar() attach the two required supplementary artifacts; the Signing Plugin signs the publication and automatically adds signatures to the publication. If a component has already added an artifact to the publication, do not attach the same task output again using artifact(...).

### Do not manually attach signature files or archives a second time

Some build scripts both call sign(publishing.publications["mavenJava"]) and manually add .asc files to the publication. Such configuration can declare signatures twice or produce incorrect filenames. Let the Signing Plugin attach signatures to the publication automatically, then inspect the staging output.

Similarly, if using withSourcesJar() and withJavadocJar(), do not add sourcesJar/javadocJar again to the publication if the component already included them. Inspect the final inventory to confirm there is only one entry per artifact name.

### Gradle and checksums of signatures

Some configurations or older Gradle/plugin versions generate checksums for .asc files as well, such as .asc.md5 and .asc.sha1. Central does not require those files. Gradle 9.7 and later changed Maven/Ivy publishing behavior so checksums are no longer generated for .asc/.sig signature files; the signature files themselves continue to be published intact.

If a build still generates checksums for .asc, inspect the Gradle Wrapper version and publishing plugins in use. A community plugin may have its own checksum configuration; only use DSL documented for that exact plugin/version. Do not delete checksums of POM/JAR/Sources/Javadoc without confirming that required .md5 and .sha1 files remain intact.

## 10. Avoiding loss of required files when cleaning staging

Avoid running bulk pattern deletions such as:

~~~bash
find build/central-staging -type f -name "*.sha1" -delete
find build/central-staging -type f -name "*.asc" -delete
~~~

Those commands can delete required checksums or signatures. Do not delete all *.asc, *.md5, or *.sha1 files to reduce counts.

Safe workflow:

1. Identify redundant files from the inventory and hash report.
2. Fix plugin configuration or attachment steps so the build does not produce redundant files in the first place.
3. Rebuild from a clean staging directory.
4. Regenerate signatures and checksums once final artifacts are stable.
5. Re-verify the allowlist and inventory.
6. Build a new bundle from the verified staging tree.
7. Extract the bundle to confirm contents are right before uploading.
8. Save the internal inventory/checksums for traceability.

If files must be manually removed from staging, remove only against a reviewed list and before generating final checksums/signatures. After modifying any payload, all related signatures/checksums must be regenerated; do not keep old sidecars for changed content.

## 11. Comparing before and after optimization

Consider a release with four standard content files:

- POM.
- Main JAR.
- Sources JAR.
- Javadoc JAR.

With .asc, .md5, .sha1 for each file, the total is 16 files. The old build also attached:

- retry-client-1.6.0-all.jar and its signatures/checksums.
- retry-client-1.6.0-bin.zip and its signatures/checksums.
- .asc.md5 and .asc.sha1 for every signature file.
- SHA-256 and SHA-512 for deployed files.

If the two extra artifacts are unused by consumers, removing them eliminates both the artifacts and their corresponding sidecars. If the pipeline stops generating checksums for .asc, each signature no longer carries two redundant checksum files. If policy does not require SHA-256/SHA-512 sidecars, only the required MD5/SHA-1 can be generated.

| Change | Files retained | Files reducible |
| --- | --- | --- |
| Remove duplicate-content archive | Standard JAR/POM/Sources/Javadoc | Extra archive and its sidecars |
| Remove unused internal classifier | Required public artifacts | Classifier and classifier sidecars |
| Remove checksums of .asc | .asc signatures | .asc.md5, .asc.sha1, and other checksum variants |
| Set checksums=required in Maven plugin | .md5, .sha1 of deployed files | .sha256, .sha512 if not required by policy |
| Keep Sources/Javadoc | Sources/Javadoc and required sidecars | Cannot cut file count here since these are standard requirements |
| Keep POM and main JAR | POM/JAR and required sidecars | Cannot cut file count here since these are standard requirements |

There is no fixed savings figure for every project. File count depends on module count, classifiers, artifacts, checksum variants, and plugins. Re-measure Usage Center after releasing to confirm the change impacts the metric being optimized.

## 12. Published releases cannot have extra files cleaned from old versions

Maven Central preserves published components intact so consumers can re-download the exact original content. You cannot re-upload the same GAV to replace a JAR, remove a classifier, or remove checksum sidecars from an already-published release.

If extra files are discovered after publishing:

- Leave the old version intact.
- Adjust configuration for the next release.
- Do not re-release the same GAV with stripped contents.
- If the change affects API/consumers, release a new version following compatibility policy.
- Update documentation so consumers know which artifacts/classifiers remain supported.

Therefore, reviewing the inventory before uploading is far more valuable than trying to clean up the repository afterward.

## 13. Practice exercise: reducing file count for retry-client

Team Acme is preparing to release com.acme.platform:retry-client:1.6.0. The staging inventory contains:

~~~text
retry-client-1.6.0.pom
retry-client-1.6.0.jar
retry-client-1.6.0-sources.jar
retry-client-1.6.0-javadoc.jar
retry-client-1.6.0-all.jar
retry-client-1.6.0-bin.zip
retry-client-1.6.0.jar.asc
retry-client-1.6.0.jar.asc.md5
retry-client-1.6.0.jar.asc.sha1
retry-client-1.6.0.jar.md5
retry-client-1.6.0.jar.sha1
~~~

Upon inspection:

- all.jar has the exact same SHA-256 as the main JAR.
- bin.zip contains only the main JAR, with no launcher or custom configuration.
- Consumers declare only the main GAV and do not use the all classifier.
- The pipeline generates .asc.md5 and .asc.sha1 for every signature.
- POM/JAR/Sources/Javadoc already have required signatures and checksums.

**Questions:**

1. Which files can be removed without affecting consumers?
2. Can Sources JAR and Javadoc JAR be deleted to lower file count?
3. Can .jar.md5 and .jar.sha1 be deleted because .jar.asc already exists?
4. If using Central Publishing Maven Plugin, which setting generates only required checksums?
5. After removing redundant files, can old signatures/checksums be reused?
6. If release 1.6.0 is already published, can all.jar be deleted from that version?

**Solution guide:**

1. all.jar can be removed because its content is duplicated and no consumer uses it; bin.zip can be removed if it merely repeats the JAR without a dedicated distribution use case. Also remove sidecars of the omitted artifacts.
2. No. For jar packaging, Sources JAR and Javadoc JAR are standard Central requirements. Only projects with pom packaging do not need these two JARs.
3. No. .jar.asc is the signature; .jar.md5 and .jar.sha1 are required checksums of the JAR.
4. Set checksums required so the plugin generates MD5 and SHA-1. Do not use none unless another tool already generates all sidecars.
5. No if the payload has changed. Regenerate signatures and checksums from the final files once the inventory is finalized.
6. No. Published releases are immutable. Apply the change to the next released version.

## 14. Checklist before uploading a bundle

| Item | Pass condition |
| --- | --- |
| Inventory | Full list of files to be uploaded following Maven Repository Layout exists. |
| GAV | Each artifact has the right groupId, artifactId, version, and classifier. |
| POM | POM is present with accurate metadata and dependencies. |
| Main artifact | Main JAR is present with proper contents. |
| Sources/Javadoc | Sources JAR and Javadoc JAR are present for non-pom packaging. |
| POM-only | Parent/BOM with pom packaging does not get an unnecessary dummy JAR. |
| Signatures | Each deployed file has a valid .asc. |
| Checksums | Each deployed file has valid .md5 and .sha1. |
| Signature sidecars | No .asc.md5, .asc.sha1, or unnecessary signature checksums. |
| Optional checksums | SHA-256/SHA-512 are kept only when required by policy/consumers. |
| Classifiers | Each classifier has a clear consumer use case. |
| Duplicate content | Matching SHA-256 groups have been reviewed; not deleted solely by hash. |
| Alternate archives | Duplicate-content ZIP/TAR/uber JARs are excluded from publication if unneeded. |
| Build plugins | No executions attach duplicate artifacts or temporary outputs. |
| Bundle | Archive extracts cleanly and contains the exact approved inventory. |
| Immutability | Version has not been published before; not attempting to alter an old release. |

Reducing attachments effectively starts by understanding why each file is generated. Keep the POM, main artifact, Sources/Javadoc, required checksums, and signatures; eliminate duplicate archives/classifiers, temporary files, and unnecessary checksums of signatures. Auditing staging with an inventory and digests before upload lowers publishing usage while preserving resolution, integrity checks, and component provenance verification.

## Official documentation

- [Sonatype – Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/) — lowering file count, removing duplicate archives/classifiers, redundant checksums, and artifacts not meant for consumers.
- [Sonatype – Requirements](https://central.sonatype.org/publish/requirements/) — Sources/Javadoc, .md5/.sha1 checksums, .asc signatures, and exceptions for checksums/signatures.
- [Sonatype – Maven Publishing Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — checksums=all|required|none option and how the plugin generates checksums.
- [Gradle – The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html) — publications, components, artifacts, and checksums.
- [Gradle – The Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html) — signing publications and automatically attaching signatures to published artifacts.
- [Gradle – Upgrading within Gradle 9.x](https://docs.gradle.org/current/userguide/upgrading_version_9.html) — change from Gradle 9.7: stopping publishing checksums for .asc/.sig signature files.
- [Sonatype – Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/) — not modifying/deleting components after publication.
