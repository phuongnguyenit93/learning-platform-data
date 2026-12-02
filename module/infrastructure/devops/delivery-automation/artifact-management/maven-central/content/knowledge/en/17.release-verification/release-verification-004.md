# Checking JAR, POM, Sources, and Documentation Contents After Publishing

## 1. Why verify from the public repository?

A deployment reported as `PUBLISHED` by the Central Publisher Portal indicates that publishing completed on the Portal side. Publishers still need to inspect the files that consumers actually download from Maven Central. This step confirms that GAV coordinates, POM, JAR, Sources JAR, Javadoc JAR, checksums, and signatures have appeared properly in the public repository.

Post-release verification catches defects that build logs or Portal validation cannot fully reflect, such as:

- The JAR is present yet missing classes or resources required at runtime.
- The POM was published with the wrong GAV, dependency scopes, license, or SCM URL.
- The Sources JAR or Javadoc JAR is missing, empty, or mismatched with the binary.
- Consumers download the wrong version, classifier, or stale artifacts from cache.
- Checksums do not match the downloaded files.
- Signatures exist yet fail verification, or the fingerprint does not match the publisher's announced key.
- A Maven consumer resolves properly yet a Gradle consumer selects the wrong variant, or vice versa.

In the workflow of distributing JVM libraries to Maven Central, a release should only be marked complete after the publisher inspects the public file set and tests resolution from an independent consumer environment. This lesson guides inspecting the repository directly, reading archive contents, and verifying metadata/signatures from a user's perspective.

After this lesson, learners can:

1. Construct exact repository URLs from GAV.
2. Verify the presence of the POM, primary JAR, Sources JAR, and Javadoc JAR.
3. Read metadata and dependencies in the published POM.
4. Inspect classes, resources, source code, and Javadoc pages inside each archive.
5. Compare checksums and verify GPG signatures with a trusted public key.
6. Test the artifact with Maven and Gradle in a clean environment.
7. Diagnose errors caused by publishing, propagation, caching, or consumer configuration.

## 2. Determining artifact paths from GAV

Maven Central uses the Maven repository layout. Directory paths are constructed from `groupId` by replacing dots with slashes, followed by `artifactId` and `version`.

Example with GAV:

```text
groupId    = com.example
artifactId = report-core
version    = 1.4.0
```

Version directory path:

```text
https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/
```

Within that directory, common files include:

```text
report-core-1.4.0.pom
report-core-1.4.0.jar
report-core-1.4.0-sources.jar
report-core-1.4.0-javadoc.jar
```

For each released file, Central requires corresponding checksums and signatures per current policy. Filenames typically have variants:

```text
<artifactId>-<version>.<extension>
<artifactId>-<version>-<classifier>.<extension>

Example:
report-core-1.4.0.jar
report-core-1.4.0-sources.jar
report-core-1.4.0-javadoc.jar
```

Do not put classifiers into standard dependency coordinates. Consumers declare the module's GAV; IDEs or build tools can fetch supplementary Sources/Javadoc artifacts based on classifiers.

### 2.1. Constructing URLs for each file

With the example above, direct URLs:

| Component | URL |
| --- | --- |
| POM | https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0.pom |
| JAR | https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0.jar |
| Sources | https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0-sources.jar |
| Javadoc | https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0-javadoc.jar |

The URLs above are illustrative examples, not released coordinates. When verifying a real release, replace `groupId`, `artifactId`, and `version` with the actual GAV.

### 2.2. Checking paths via HTTP

You can use a `HEAD` request to check if the server returns metadata for the file:

```bash
curl --head --fail --show-error \
  https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0.pom
```

To download the file:

```bash
curl --fail --location --show-error --output report-core-1.4.0.pom \
  https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0.pom
```

HTTP 200 confirms the endpoint serves a file at that URL. It does not confirm the file's contents are right. Download and inspect contents, checksums, and signatures in the next steps.

If you just received `PUBLISHED` status yet the URL is not reachable yet, do not immediately conclude the bundle was wrong. Repository synchronization and caches may need time. Retry after a reasonable interval, verify the exact path, and cross-check the Central Portal. If it still does not appear, record the URL, timestamp, HTTP status, and deployment ID to investigate.

## 3. Checking the published file set

For components with packaging other than POM, Sonatype requires the primary JAR, Sources JAR, and Javadoc JAR. Each published file needs valid checksums and a detached GPG/PGP signature; checksum files do not need separate signatures.

Example expected structure for a release:

```text
report-core-1.4.0.pom
report-core-1.4.0.pom.asc
report-core-1.4.0.pom.md5
report-core-1.4.0.pom.sha1
report-core-1.4.0.pom.sha256
report-core-1.4.0.pom.sha512

report-core-1.4.0.jar
report-core-1.4.0.jar.asc
report-core-1.4.0.jar.md5
report-core-1.4.0.jar.sha1

report-core-1.4.0-sources.jar
report-core-1.4.0-sources.jar.asc
report-core-1.4.0-javadoc.jar
report-core-1.4.0-javadoc.jar.asc
```

The list above abbreviates some checksums for readability. When verifying in practice, cross-check every published file and its corresponding checksums. According to Sonatype's requirements documentation, MD5 and SHA-1 are listed as mandatory, while SHA-256 and SHA-512 are supported; the Central Publishing Maven plugin can currently generate all checksums by default. Policies and tool configurations may change, so check current requirements at release time.

### 3.1. Checking via browser or directory listing

Open the version directory on the repository to view the names of published files. Cross-check:

- Right group path, `artifactId`, and `version`.
- Presence of the POM and primary artifact.
- Presence of Sources JAR and Javadoc JAR with the exact classifiers.
- Presence of `.asc` signatures for every content file requiring a signature.
- Presence of required checksum files.
- No extra files, wrong classifiers, or other versions slipped into the release.

Do not infer that a file exists just because the local deployment bundle had that file. Check the public URL or download directly to confirm.

### 3.2. Downloading all files to a verification directory

Example with a POSIX shell:

```bash
mkdir -p release-check
cd release-check

curl --fail --location --show-error --remote-name \
  https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0.pom

curl --fail --location --show-error --remote-name \
  https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0.jar

curl --fail --location --show-error --remote-name \
  https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0-sources.jar

curl --fail --location --show-error --remote-name \
  https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0-javadoc.jar
```

Repeat for `.asc` and checksum files. If using PowerShell, each URL can be downloaded with `Invoke-WebRequest` or `curl.exe`. Keep original filenames so they pair easily with signatures and checksums sharing the same basename.

## 4. Reading the POM after publishing

The POM is the primary metadata Maven consumers use to identify components and resolve dependencies. Download the POM from Central and open it with an editor or XML tool.

### 4.1. Confirming coordinates and project information

Check these fields:

| Field | What to confirm |
| --- | --- |
| `groupId` | Resides under the publisher's verified namespace |
| `artifactId` | Exact library name |
| `version` | Exact release version, not an unintended RC/SNAPSHOT version |
| `packaging` | Matches the component type |
| `name`/`description`/`url` | Accurately describes the project and URL is still reachable |
| `licenses` | Accurate declared licenses |
| `developers` | Appropriate publisher information |
| `scm` | Accurate source repository and accessible per project policy |

Example excerpt:

```xml
<groupId>com.example</groupId>
<artifactId>report-core</artifactId>
<version>1.4.0</version>
<packaging>jar</packaging>
```

If the POM has a parent, BOM, or relocation, inspect those coordinates as well. Ensure the parent/BOM can also be resolved by consumers and does not point to an internal non-public repository.

### 4.2. Checking dependencies

Read each dependency and determine:

- Which dependencies are needed to compile the public API?
- Which dependencies are needed only at runtime?
- Are any dependencies missing due to mistakenly declaring `implementation`, `compileOnly`, or an equivalent configuration?
- Are there internal or snapshot dependencies that cannot be resolved from Central?
- Are there version ranges or dynamic versions causing resolution results to vary over time?
- Do scopes, `optional`, and exclusions accurately reflect the consumer contract?

A POM generated from Gradle may map variants to Maven scopes. Do not assume the POM is an exact duplicate of Gradle Module Metadata. Test a real Maven consumer to confirm the dependency tree.

### 4.3. Checking consistency with the release candidate

If the pipeline saved the pre-upload POM or release provenance, compare the POM downloaded from Central with the approved version:

- GAV must match.
- Dependencies and versions must match.
- License, SCM, and developer metadata were not altered unexpectedly.
- No internal repository URLs or credentials were placed into the POM.
- No build environment details or personal machine paths appear.

A published POM is public metadata bound to an immutable release. If errors are found, prepare a new version per versioning policy instead of trying to overwrite the existing POM.

## 5. Checking primary JAR contents

### 5.1. Listing archive contents

Use JDK `jar`:

```bash
jar tf report-core-1.4.0.jar
```

Or use `unzip -l`:

```bash
unzip -l report-core-1.4.0.jar
```

Check packages/classes:

- Public classes described by API documentation exist in the archive.
- Package names and class layout match API expectations.
- Resources needed at runtime are present.
- `META-INF/services` has the right provider files if using `ServiceLoader`.
- Manifest contains appropriate information.
- `module-info.class` is present if releasing a Java module and a module descriptor was intended.
- No test classes, temporary files, secrets, private keys, tokens, or personal machine configs exist.

Specifically check resources such as schemas, templates, native libraries, logging configurations, or properties files needed by the library at runtime. A JAR with all `.class` files can still fail consumers at runtime if resources are missing.

### 5.2. Checking the Java bytecode target

If the library commits to supporting a minimum Java version, check the class file version with:

```bash
javap -verbose -classpath report-core-1.4.0.jar com.example.report.ReportClient
```

In the output, inspect the `major version`. Cross-check with the JDK target declared by the project. For example, major version 52 corresponds to Java 8, and 61 corresponds to Java 17. Pick a representative class; if the JAR has multi-release entries, check `META-INF/versions/` directories as well.

You can use `jdeps` to inspect bytecode dependencies:

```bash
jdeps --summary report-core-1.4.0.jar
```

The results help detect unexpected module dependencies or references to incompatible JDK packages. This is a supplementary analysis step; consumer tests remain necessary to verify behavior.

### 5.3. Comparing against the approved binary

If the release pipeline recorded the SHA-256 of the JAR before uploading, recompute the checksum on the file downloaded from Central and compare. Identical values prove byte-for-byte identity between the recorded candidate and the artifact under inspection.

If checksums differ, check:

- Is it the right version and URL?
- Was a redirect page or HTML error mistakenly downloaded?
- Did any repackage/transform step happen after recording the checksum?
- Was the recorded release candidate the exact artifact that was submitted?

Do not accept a mismatch merely because a GPG signature is present. Signatures and checksums must be verified on the exact downloaded file.

## 6. Checking the Sources JAR

The Sources JAR must correspond to the binary with the same GAV and the `sources` classifier. Use:

```bash
jar tf report-core-1.4.0-sources.jar
```

Check:

- Source files of public classes are present in the archive.
- Packages and source paths match classes in the primary JAR.
- Sources were built from the same commit/version as the binary.
- No test sources, unauthorized generated sources, `.env` files, tokens, or private keys were accidentally included.
- No required project source sets are missing.

To inspect a specific class, extract the Sources JAR into a temporary directory and compare package/class names. Do not modify the downloaded archive; if missing or wrong sources are found, record evidence and prepare a new release.

The Sources JAR does not necessarily contain the entire build system or test suite source code. What needs confirming is that the published sources are sufficient for consumers to understand/debug the APIs and implementations the project commits to providing.

## 7. Checking the Javadoc JAR

The Javadoc JAR must share the same version and the `javadoc` classifier. List contents:

```bash
jar tf report-core-1.4.0-javadoc.jar
```

Check common files:

- `index.html` or an equivalent landing page.
- `index-all.html` if the Javadoc version generates this index page.
- Package, class, interface, enum, and public annotation pages.
- Module pages and links if the project uses Java modules.
- CSS, JavaScript, and resources needed to render the documentation.

Open the HTML pages in a browser to check rendering and internal links. Check that key API classes have descriptions, parameters, return values, and exceptions as expected. A Javadoc JAR that exists yet is empty or contains only error pages does not fulfill its documentation purpose.

Javadoc is not required to document every internal detail. Focus on public APIs and information consumers need to use the library correctly.

## 8. Verifying checksums

Checksums detect downloaded files that were altered or transferred incompletely. Sonatype requirements describe MD5 and SHA-1 as mandatory checksums for deployed files; SHA-256 and SHA-512 are supported. Publishing plugins may generate stronger algorithms depending on configuration.

### 8.1. Comparing SHA-256 checksums

On Linux/macOS:

```bash
sha256sum report-core-1.4.0.jar
cat report-core-1.4.0.jar.sha256
```

On Windows PowerShell:

```powershell
Get-FileHash .\report-core-1.4.0.jar -Algorithm SHA256
Get-Content .\report-core-1.4.0.jar.sha256
```

Compare the hex string in the checksum file with the result computed on the artifact. Some checksum files may include a filename after the hex value; parse the format properly instead of mechanically comparing the entire line.

### 8.2. Recomputing with another tool

OpenSSL can be used:

```bash
openssl dgst -sha256 report-core-1.4.0.jar
```

If checksums from two tools do not match, recheck the algorithm, input file, and how output is read. Never edit a checksum file just to make a comparison pass.

### 8.3. Checksums do not replace signatures

Checksums downloaded from the same repository detect transmission errors or deviations from published checksums. If an attacker can alter both the artifact and checksum on an untrusted channel, checksums do not prove origin. Digital signatures and verified public key fingerprints provide additional proof of the key that signed the content.

## 9. Verifying GPG/PGP signatures

Each published content file needs a detached `.asc` signature. Checksum files do not need separate signatures. Download the publisher's public key from a keyserver or official source, then cross-check the full fingerprint through a trusted independent channel before trusting the signature.

### 9.1. Checking signatures

Example:

```bash
gpg --verify report-core-1.4.0.jar.asc report-core-1.4.0.jar
gpg --verify report-core-1.4.0.pom.asc report-core-1.4.0.pom
gpg --verify report-core-1.4.0-sources.jar.asc report-core-1.4.0-sources.jar
gpg --verify report-core-1.4.0-javadoc.jar.asc report-core-1.4.0-javadoc.jar
```

GPG needs the corresponding public key in the keyring. If absent, import the public key per organizational procedure or download from a keyserver published by the publisher.

### 9.2. Verifying fingerprints

List the fingerprint:

```bash
gpg --fingerprint YOUR_KEY_ID
```

Compare the full fingerprint against the project website, release docs, or an independent announcement channel controlled by the publisher. UID names or email addresses in the output are not sufficient to confirm key identity.

A `Good signature` message only confirms the signature matches the public key in the keyring. It does not prove the public key belongs to the right publisher unless the fingerprint has been authenticated.

### 9.3. If a signature is invalid

Distinguish the cases:

- Public key not found: keyring lacks the required key.
- `.asc` file not found: bundle is missing a signature or URL classifier/file is wrong.
- `BAD signature`: file does not match signature, was modified, or mismatched file pairs were passed.
- `Good signature` but wrong fingerprint: signed with a key different from the one published by the publisher.
- Expired or revoked key: inspect signing timestamp, key status, and publisher notices; do not automatically ignore warnings.

Do not conclude an artifact is trustworthy merely because an `.asc` file exists. You must verify the signature and the public key's identity.

## 10. Checking Gradle Module Metadata if present

A Gradle publication may also publish a `.module` file alongside the POM. This file describes variants, attributes, dependency constraints, and artifacts for Gradle consumers.

Check the `.module` URL in the same version directory if the publication is expected to include Gradle Module Metadata. Read:

- Component `group`/`module`/`version`.
- Variant names and attributes such as `usage`, `category`, and `library elements`.
- Dependencies and constraints within each variant.
- List of artifacts and classifiers.
- Marker in the POM indicating Gradle Module Metadata is available.

Maven consumers primarily use the POM and do not fully consume Gradle's variant model. Therefore, inspect both the POM and `.module` if the library supports both Maven and Gradle.

Not every publication has a `.module` file. If the build is configured not to publish Gradle Module Metadata, its absence is not automatically an error. What matters is that the metadata the project intends to provide actually exists on the repository and is read accurately by corresponding consumers.

If a `.module` file is published, verify its checksums and detached signature just like other content files. Do not skip this metadata when checking the inventory merely because the POM and primary JAR are present.

## 11. Testing with an independent Maven consumer

Direct file checks are necessary, while testing resolution from a consumer project confirms Maven can read the POM and fetch dependencies like a real user.

Create a separate consumer project with the dependency:

```xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>report-core</artifactId>
  <version>1.4.0</version>
</dependency>
```

Run in a clean Maven local repository to prevent stale artifacts from masking bugs:

```bash
mvn -Dmaven.repo.local=./target/verification-m2 dependency:tree
mvn -Dmaven.repo.local=./target/verification-m2 test
```

In the consumer project, check:

- The dependency resolves from Maven Central.
- The dependency tree contains the expected transitive libraries.
- Consumer code compiles when calling public APIs.
- Runtime tests pass and resources are found.
- No manual declaration is needed for dependencies the POM committed to providing.

If the project has a BOM or parent POM, test importing that exact BOM/parent in an independent consumer. Merely downloading a JAR does not prove the BOM, parent, or dependency metadata was published properly.

## 12. Testing with an independent Gradle consumer

Create a new Gradle project and declare:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example:report-core:1.4.0")
}
```

Run with a temporary Gradle user home to avoid stale caches:

```bash
GRADLE_USER_HOME=./.gradle-verification ./gradlew dependencies --configuration runtimeClasspath
GRADLE_USER_HOME=./.gradle-verification ./gradlew test
```

On Windows PowerShell, set the environment variable for the current process and run the Gradle Wrapper:

```powershell
$env:GRADLE_USER_HOME = "$PWD\.gradle-verification"
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat test
```

Check:

- Gradle resolves the right module/version.
- Selected variants match usage.
- Dependency constraints and transitive dependencies are accurate.
- Consumer code compiles and tests pass.
- No internal repositories or manual dependencies are needed to compensate for missing metadata.

For Java library projects with API/runtime separation, inspect both `compileClasspath` and `runtimeClasspath`. If Gradle picks the wrong variant, check `dependencyInsight` and the published `.module` file.

## 13. Post-publishing error diagnostics

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Portal reports `PUBLISHED` yet URL lacks files | Repository propagation or cache not updated, wrong URL/path | Check deployment PURL/central path, wait then retry, and record HTTP status |
| POM returns 404 yet JAR is present | Wrong name/version path or incomplete publication | Cross-check Maven layout and file list |
| POM has wrong GAV | Publication metadata was wrong in the build | Record broken release and prepare a new version |
| JAR is missing resources | Packaging or source set/resource configuration is wrong | Compare archive with candidate; fix build and release a new version |
| Sources JAR lacks corresponding sources | Source set not attached or wrong classifier | Inspect archive and Sources publication config |
| Javadoc JAR is empty or broken | Javadoc task did not produce proper output | Inspect archive, doc generation, and release a new version |
| Checksum mismatch | Corrupted download, wrong file, or altered artifact | Re-download, recompute checksum, and compare with provenance |
| `BAD signature` | Artifact modified or mismatched signature | Verify exact file pair, re-download, and check fingerprint |
| `Good signature` yet wrong fingerprint | Signed with a key other than the publisher's announced key | Halt release confirmation, inspect signing records, and notify release team |
| Maven consumer missing dependencies | Wrong POM scope/metadata or dependency not published | Inspect dependency tree and release a fix |
| Gradle consumer selects wrong variant | Incorrect Gradle Module Metadata or attributes | Inspect `.module` file and component variants |
| Developer machine resolves yet clean machine fails | Maven Local/Gradle cache masks missing artifacts or private repos | Use a fresh local repo/cache and test Central directly |

### 13.1. Distinguishing propagation from release errors

If URLs do not appear right after publishing:

1. Confirm the deployment ID reached `PUBLISHED`.
2. Cross-check the PURL and central path in the Portal/API if available.
3. Verify the URL has the right group path, `artifactId`, `version`, and filename.
4. Retry `GET`/`HEAD` requests after a wait interval without changing versions.
5. Test from another network or environment if suspecting a local proxy/cache.
6. If files are still missing, save the deployment ID, URLs, timestamp, and HTTP responses and contact Central Support.

Do not create a new version just because one HTTP request returned 404 right after publishing; first determine whether it is propagation delay or a genuinely wrong bundle/path.

### 13.2. Published releases cannot be edited directly

Central Repository is an immutable release repository. Once a component is published, publishers cannot edit or overwrite the contents of the same version. If the POM, JAR, Sources, or Javadoc has a defect:

- Preserve evidence and document the affected GAV.
- Assess impact on consumers.
- Fix the build/publishing configuration.
- Create a new version per versioning and compatibility policy.
- Publish release notes stating the fixed bug and replacement version.

Do not attempt to re-upload the same GAV with different contents to fix a bug. That violates Maven Central's immutability model and can cause consumers to receive inconsistent contents.

## 14. Post-release verification record

Each release should save a brief traceable report:

| Field | Contents |
| --- | --- |
| GAV | `groupId`, `artifactId`, `version` |
| Deployment ID | ID from Central Publisher Portal |
| PURL/central path | Package path and public repository |
| Verification timestamp | UTC timestamp |
| HTTP result | Status code for each file |
| File inventory | POM, JAR, Sources, Javadoc, signatures, checksums, module metadata if present |
| SHA-256 | Checksums computed from downloaded files |
| Signing fingerprint | Verified public key fingerprint |
| Maven consumer | Resolve/compile/test pass or error |
| Gradle consumer | Resolve/compile/test pass or error |
| Conclusion | `VERIFIED` or action required |

Record verification tool versions and JDK/Maven/Gradle environments if they affect outcomes. Never store publishing tokens, private keys, or passphrases in reports.

## 15. Release verification checklist

Before marking a release verified:

- [ ] Deployment reached `PUBLISHED` state in Central Publisher Portal.
- [ ] GAV and central path match the release record.
- [ ] POM downloaded from Central has accurate coordinates and metadata.
- [ ] Dependency scopes, `optional` flags, exclusions, and BOM/parent references are accurate.
- [ ] Primary JAR contains expected classes, resources, manifest, and bytecode target.
- [ ] Sources JAR contains sources matching the binary.
- [ ] Javadoc JAR contains API pages and renderable assets.
- [ ] Gradle Module Metadata has been inspected if the project intends to publish `.module` files.
- [ ] Checksums match downloaded files.
- [ ] `.asc` signatures verify successfully for every mandatory content file.
- [ ] Public key fingerprint is authenticated through a trusted publisher channel.
- [ ] Maven consumer resolves, compiles, and tests successfully from the public repository.
- [ ] Gradle consumer resolves the right variant, compiles, and tests successfully.
- [ ] Report records deployment ID, checksums, fingerprint, and test results.

## 16. Practical exercises and self-check questions

### Exercise 1 — inspecting a published release

Pick an accessible GAV on Maven Central. Construct the version directory URL, download the POM, JAR, Sources JAR, Javadoc JAR, checksums, and signatures. Build a table confirming HTTP status and presence of each file.

### Exercise 2 — inspecting archive contents

Use `jar tf` to list the primary JAR, Sources JAR, and Javadoc JAR. Select a public API class, confirm the class is in the binary, corresponding source is in the Sources JAR, and the API page is in the Javadoc JAR. Check one critical resource and the Java bytecode target.

### Exercise 3 — verifying metadata and integrity

Read the POM, recording GAV, license, SCM, and dependency tree. Compute SHA-256 for the JAR, compare published checksums, then run GPG verify with the public key and cross-check the fingerprint.

### Exercise 4 — testing an independent consumer

Create separate Maven and Gradle projects declaring only the release GAV dependency. Use a temporary Maven local repository and Gradle user home to resolve from Central. Run compile/test and record the dependency tree/selected variants.

### Exercise 5 — analyzing post-release errors

A release has an accessible POM and JAR, yet Sources JAR returns 404 and Javadoc JAR is empty. Identify the evidence to collect, build configurations that could cause the failure, and a plan to release a new version without modifying the published version.

### Self-check questions

1. How does the Maven repository layout construct paths from `groupId`, `artifactId`, and `version`?
2. Why is HTTP 200 not sufficient to prove artifact contents are accurate?
3. How does the POM help consumers determine dependencies?
4. What roles do the Sources JAR and Javadoc JAR play after publishing?
5. Why must the fingerprint be verified in addition to receiving a `Good signature` message?
6. How do checksums differ from digital signatures in purpose and level of trust?
7. When is it necessary to inspect the Gradle Module Metadata `.module` file?
8. Why must Maven and Gradle consumers be tested in a clean environment?
9. What evidence distinguishes propagation delay from a publication error?
10. Why can a published release on Maven Central not be overwritten?

Post-release verification closes the release lifecycle: publishers confirm the exact files, metadata, and signatures that consumers actually receive, while preserving sufficient evidence to trace and troubleshoot incidents if any arise.

## 17. Official references

- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/): requirements for Sources/Javadoc JARs, checksums, and signatures on published files.
- [Sonatype — Publishing By Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): how the plugin creates bundles/checksums and waits for publish status.
- [Sonatype — Publishing By Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/): Maven repository layout and bundle structure.
- [Apache Maven — Repository Layout](https://maven.apache.org/repository/layout.html): rules for group paths, `artifactId`, `version`, classifiers, checksums, and `.asc` signatures.
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html): local/remote repositories and how Maven resolves artifacts.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): repositories, dependency metadata, and checksum policies.
- [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): immutability of published components and security data in the Central Repository.

Repository and tool requirements may change. When verifying real releases, check current Sonatype documentation and retain URLs, checksums, fingerprints, and consumer test results for the exact released version.
