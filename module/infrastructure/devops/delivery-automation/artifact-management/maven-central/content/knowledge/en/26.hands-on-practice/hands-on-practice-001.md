# Orientation Exercise: Tracing a Coordinate from the Search Page to Artifact Files

A Maven coordinate is not just three strings: groupId, artifactId, and version. It also allows users to derive the location of the POM, JAR, classifier variants, metadata, checksums, and signatures in the repository. This hands-on exercise follows a public component from the search page to the actual files, then uses that exact coordinate in Maven or Gradle.

You will work with Central Search at central.sonatype.com and the public repository at repo.maven.apache.org. Search helps find components and read descriptive information; the repository stores downloadable files. The two addresses serve different purposes, so you must verify artifacts using direct repository URLs instead of relying solely on search results.

## 1. Expected Outcomes

After this exercise, you will be able to:

1. Find a component by groupId/artifactId on Central Search.
2. Select an exact version and record the GAV.
3. Convert a groupId into a Maven Repository Layout directory path.
4. Construct direct URLs for the POM, main artifact, and classifier files.
5. Distinguish content files, POM, Gradle module metadata, checksums, and signatures.
6. Download files directly, and inspect the HTTP response, checksum, and signature.
7. Read the POM to identify dependencies and metadata.
8. Declare the exact coordinate in Maven or Gradle and confirm the consumer can resolve it.
9. Save an evidence record sufficient for someone else to repeat the verification.

Suggested duration: 45–60 minutes. You need a browser, curl or PowerShell, Java, and Maven or Gradle. If GPG is not installed yet, you can still complete the search, file download, and checksum verification parts; signature verification can be performed after installing GnuPG.

## 2. Preparing a Sample Coordinate

Use the JUnit Jupiter API component with the coordinate:

~~~text
groupId:    org.junit.jupiter
artifactId: junit-jupiter-api
version:    5.10.2
GAV:        org.junit.jupiter:junit-jupiter-api:5.10.2
~~~

This is a specific release version, not a SNAPSHOT. When doing the exercise, record the exact version displayed on Central Search; do not replace it with latest because latest can change over time.

Open the official pages:

- Central Search: https://central.sonatype.com
- Central Search documentation: https://central.sonatype.org/search/

From the Central Search interface, enter junit-jupiter-api into the search box. You can search more accurately with groupId org.junit.jupiter if there are multiple results with the same artifactId. Select the result matching both groupId and artifactId, then open the component page.

Note: search.maven.org redirects browser users to central.sonatype.com. When doing the exercise, use the current Central Search instead of relying on old UI screenshots.

## 3. From Search Results to the Exact Component and Version

On the component page, check in order:

- Component name.
- groupId and artifactId.
- Version currently being viewed.
- Description and project information if available.
- POM or dependency snippet provided by the page.
- Tabs such as Overview, Versions, Dependencies, or Dependents if displayed by the UI.

Do not confuse the following three situations:

| Situation | Meaning |
| --- | --- |
| Found the artifactId but a different groupId | This may be a different component; both fields must match. |
| Correct component but viewing a different version | GAV does not match the requirement yet; select the exact version. |
| Search page does not yet display a newly released version | The search index may not be updated yet; check the publish status and direct repository URL. |

Record the full coordinate:

~~~text
groupId:    org.junit.jupiter
artifactId: junit-jupiter-api
version:    5.10.2
packaging:  jar
classifier: (none for the main artifact)
~~~

If the component page provides a dependency snippet, compare the snippet with the GAV you recorded. If the POM shows a packaging other than jar or has special classifiers/metadata, record the actual values.

**Checkpoint 1:** you must have the exact three values groupId, artifactId, version and know which component page you have open.

## 4. Computing the Repository Path from GAV

Maven Repository Layout converts a coordinate into a path according to the rules:

1. Replace each dot in the groupId with a forward slash.
2. Keep the artifactId unchanged.
3. Append the version directory.
4. The filename starts with artifactId-version.
5. If there is a classifier, add a hyphen and the classifier before the extension.
6. Append the file extension, for example pom, jar, or tar.gz.

With the sample GAV:

~~~text
org.junit.jupiter:junit-jupiter-api:5.10.2
~~~

groupId:

~~~text
org.junit.jupiter
~~~

is converted to:

~~~text
org/junit/jupiter
~~~

Relative path of the version:

~~~text
org/junit/jupiter/junit-jupiter-api/5.10.2/
~~~

Public repository root:

~~~text
https://repo.maven.apache.org/maven2/
~~~

Combining the two parts, the version directory to check is:

~~~text
https://repo.maven.apache.org/maven2/org/junit/jupiter/junit-jupiter-api/5.10.2/
~~~

Maven Repository Layout does not require the HTTP server to provide directory listing. Therefore, if opening the directory URL in a browser does not show a file list, that does not mean the artifact does not exist. Construct the URL for the specific filename based on the coordinate and classifier.

## 5. Deriving Artifact Filenames

Filename patterns:

~~~text
artifactId-version.extension
artifactId-version-classifier.extension
~~~

For the sample component, common content files include:

| File | Role |
| --- | --- |
| junit-jupiter-api-5.10.2.pom | POM describing GAV, packaging, metadata, and dependencies. |
| junit-jupiter-api-5.10.2.jar | Main JAR artifact. |
| junit-jupiter-api-5.10.2-sources.jar | Sources JAR if the publisher released this file. |
| junit-jupiter-api-5.10.2-javadoc.jar | Javadoc JAR if the publisher released this file. |
| junit-jupiter-api-5.10.2.module | Gradle Module Metadata if the publisher released this metadata. |

The sources and javadoc classifiers are not two separate GAV components. They are variants attached to the same groupId, artifactId, and version. The module extension is metadata for Gradle, not a JAR that can be placed directly on the classpath.

Do not assume every version has every file in the table. Use specific URLs to confirm whether a file was actually published. A component with packaging=pom may only have a POM; a typical JAR library usually has a POM and a main JAR, along with supplementary files depending on the publisher.

### Constructing URLs for Main Files

POM:

~~~text
https://repo.maven.apache.org/maven2/org/junit/jupiter/junit-jupiter-api/5.10.2/junit-jupiter-api-5.10.2.pom
~~~

JAR:

~~~text
https://repo.maven.apache.org/maven2/org/junit/jupiter/junit-jupiter-api/5.10.2/junit-jupiter-api-5.10.2.jar
~~~

Sources JAR:

~~~text
https://repo.maven.apache.org/maven2/org/junit/jupiter/junit-jupiter-api/5.10.2/junit-jupiter-api-5.10.2-sources.jar
~~~

Javadoc JAR:

~~~text
https://repo.maven.apache.org/maven2/org/junit/jupiter/junit-jupiter-api/5.10.2/junit-jupiter-api-5.10.2-javadoc.jar
~~~

Gradle module metadata:

~~~text
https://repo.maven.apache.org/maven2/org/junit/jupiter/junit-jupiter-api/5.10.2/junit-jupiter-api-5.10.2.module
~~~

If a URL returns 404, record that the file does not exist at the coordinate/version being tested. Do not randomly change the GAV or classifier to make the URL return 200.
## 6. Distinguishing Artifacts from Checksums and Signatures

In the repository, besides content files, there are sidecars:

| Suffix | Content | Usage |
| --- | --- | --- |
| .md5 | MD5 digest | Verify the file against the checksum sidecar. |
| .sha1 | SHA-1 digest | Verify the file against the checksum sidecar. |
| .sha256 | SHA-256 digest | May be published as an additional checksum. |
| .sha512 | SHA-512 digest | May be published as an additional checksum. |
| .asc | OpenPGP detached signature | Verify the file was signed with the corresponding private key. |

Under current Sonatype requirements, deployed content/metadata files need .md5 and .sha1 checksums along with an .asc signature. .sha256 and .sha512 are optional. An .asc file does not need a checksum; a checksum file does not need an .asc signature.

Example sidecar filenames for the JAR:

~~~text
junit-jupiter-api-5.10.2.jar
junit-jupiter-api-5.10.2.jar.asc
junit-jupiter-api-5.10.2.jar.md5
junit-jupiter-api-5.10.2.jar.sha1
~~~

Some mirrors may add SHA-256/SHA-512 checksums or their own auxiliary files. When inspecting Maven Central, distinguish Central requirements from files added by mirrors or intermediate tools.

A checksum answers whether the bytes match the digest. A signature answers whether the bytes match the signature created by the corresponding key. To verify the publisher's identity, you must compare the public key fingerprint against a trusted source; simply seeing an .asc file is not enough.

## 7. Downloading the POM and JAR Directly from the Repository

Use curl to download the two main files. The commands below save the response headers along with the downloaded files:

~~~bash
mkdir -p central-lab
BASE="https://repo.maven.apache.org/maven2/org/junit/jupiter/junit-jupiter-api/5.10.2"

curl --fail --location --show-error \
  --dump-header central-lab/pom-headers.txt \
  --output central-lab/junit-jupiter-api-5.10.2.pom \
  "$BASE/junit-jupiter-api-5.10.2.pom"

curl --fail --location --show-error \
  --dump-header central-lab/jar-headers.txt \
  --output central-lab/junit-jupiter-api-5.10.2.jar \
  "$BASE/junit-jupiter-api-5.10.2.jar"
~~~

Options:

- --fail makes the command return an error on unsuccessful HTTP responses.
- --location follows redirects if the repository/CDN redirects.
- --show-error displays curl errors.
- --dump-header saves response headers.
- --output writes content to the target file.

Inspect the downloaded files:

~~~bash
ls -lh central-lab
file central-lab/junit-jupiter-api-5.10.2.jar
unzip -t central-lab/junit-jupiter-api-5.10.2.jar
~~~

If using PowerShell, you can download the files with the following commands:

~~~powershell
$base = "https://repo.maven.apache.org/maven2/org/junit/jupiter/junit-jupiter-api/5.10.2"
Invoke-WebRequest -Uri "$base/junit-jupiter-api-5.10.2.pom" -OutFile ".\junit-jupiter-api-5.10.2.pom"
Invoke-WebRequest -Uri "$base/junit-jupiter-api-5.10.2.jar" -OutFile ".\junit-jupiter-api-5.10.2.jar"
Get-FileHash .\junit-jupiter-api-5.10.2.jar -Algorithm SHA256
~~~

If the download command returns 404, recheck the groupId path, artifactId, version, classifier, and extension. If it returns 403 or 429, record the URL, status, response body, and network environment; do not retry continuously.

## 8. Verifying Checksums of Downloaded Files

If the repository provides a .sha1 file, download the sidecar from the same version directory:

~~~bash
curl --fail --location --show-error \
  --output central-lab/junit-jupiter-api-5.10.2.jar.sha1 \
  "$BASE/junit-jupiter-api-5.10.2.jar.sha1"
~~~

Compute the SHA-1 of the downloaded file:

~~~bash
sha1sum central-lab/junit-jupiter-api-5.10.2.jar
cat central-lab/junit-jupiter-api-5.10.2.jar.sha1
~~~

Compare the digest strings. If you want to check automatically in Bash:

~~~bash
EXPECTED="$(tr -d '[:space:]' < central-lab/junit-jupiter-api-5.10.2.jar.sha1)"
ACTUAL="$(sha1sum central-lab/junit-jupiter-api-5.10.2.jar | cut -d ' ' -f 1)"
test "$EXPECTED" = "$ACTUAL"
~~~

If the repository has .sha256, prefer SHA-256 for additional verification:

~~~bash
sha256sum central-lab/junit-jupiter-api-5.10.2.jar
~~~

In PowerShell:

~~~powershell
Get-FileHash .\junit-jupiter-api-5.10.2.jar -Algorithm SHA256
~~~

If the checksum does not match:

1. Check whether the sidecar file belongs to the exact version and filename.
2. Check whether the download was interrupted or a proxy returned an HTML error page instead of the file.
3. Download again once after confirming the endpoint and network.
4. Compare with an authorized repository/mirror source.
5. Keep the response headers, URL, and digest to investigate if the discrepancy persists.

Do not modify the file to make the digest match. If the downloaded file does not match the sidecar checksum, do not use that file as a trusted dependency.

## 9. Verifying OpenPGP Signatures

If the .asc file exists, obtain the publisher's public key according to official instructions and verify the fingerprint through a trusted channel. Then verify the file pair:

~~~bash
gpg --verify \
  central-lab/junit-jupiter-api-5.10.2.jar.asc \
  central-lab/junit-jupiter-api-5.10.2.jar
~~~

A Good signature result means the signature matches the file according to the public key found by GPG. Continue by comparing the signer's full fingerprint against the publisher's official fingerprint. If GPG reports No public key, fetch the public key from a supported keyserver and then verify the fingerprint before trusting it.

If the .asc file does not exist or the signature cannot be verified:

- Check whether you selected the correct version and file.
- Check whether the sidecar URL has the correct filename and extension.
- Check the keyserver and public key fingerprint.
- Do not generate a signature yourself on behalf of the publisher.
- Do not treat a checksum as a substitute for a signature.

This hands-on exercise uses a public artifact to learn how to verify; it does not require you to possess the publisher's private key.

## 10. Reading the POM and Understanding Information on the Component Page

Open the downloaded POM file with an editor or command:

~~~bash
cat central-lab/junit-jupiter-api-5.10.2.pom
~~~

Look for the fields:

| POM Field | Question to Answer |
| --- | --- |
| groupId | Does it match the groupId on the search page? |
| artifactId | Does it match the artifactId? |
| version | Is it the exact version being inspected? |
| packaging | Is the component described as jar, pom, or another packaging? |
| parent | Does it inherit coordinates or metadata from a parent? |
| dependencies | Which dependencies does the component need for consumers to use it properly? |
| licenses | What license is declared? |
| scm/url/developers | Is project source and developer information present? |

An actual POM may inherit groupId or version from its parent. If a field does not appear directly, do not rush to conclude the POM is wrong; read the parent and effective model.

On Central Search, the dependency snippet helps copy the basic coordinate. The POM is the repository document consumers download to understand dependencies and metadata. If the snippet and POM differ, check the version you have open and the POM file of the exact GAV before using it.
## 11. Using Coordinates in Maven and Gradle

After confirming the GAV, use it in a consumer project.

### Maven

Add the dependency to the consumer project's POM:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter-api</artifactId>
    <version>5.10.2</version>
    <scope>test</scope>
</dependency>
~~~

Verify the dependency is resolved:

~~~bash
mvn -U dependency:get \
  -Dartifact=org.junit.jupiter:junit-jupiter-api:5.10.2

mvn dependency:tree
~~~

JUnit Jupiter API only provides the API; to run JUnit Jupiter tests you usually need JUnit Jupiter Engine and appropriate Surefire configuration. Successfully resolving one component does not mean the entire test runtime is configured.

### Gradle Groovy DSL

Add to build.gradle:

~~~groovy
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter-api:5.10.2")
}
~~~

Inspect the dependency graph:

~~~bash
./gradlew dependencies --configuration testCompileClasspath
./gradlew dependencyInsight \
  --dependency junit-jupiter-api \
  --configuration testCompileClasspath
~~~

If the project needs to execute JUnit Jupiter tests, declare the corresponding engine and configure the test task to use JUnit Platform. Do not add the engine to the API resolution example if the goal is only to verify the API coordinate.

## 12. Search Results, Repository Files, and Cache Are Not the Same Thing

There are three layers to distinguish:

| Layer | Role | How to Verify |
| --- | --- | --- |
| Central Search | Find components, view versions, POM snippets, and quality info | Search for the exact groupId/artifactId/version on central.sonatype.com. |
| Maven Central repository | Serve POM/JAR/metadata/sidecar files by URL | GET files directly from repo.maven.apache.org. |
| Local cache or repository manager | Store previously downloaded copies for faster builds and reduced traffic | Check the cache path, mirror URL, and checksum of the stored file. |

The search index updates regularly and usually displays new components within minutes after publishing, but search is not a file-download check. If a component was just released, confirm the deployment is PUBLISHED and then try a direct GET. If direct GET succeeds but Search does not show it yet, wait for indexing; if it remains inconsistent after 4 hours, consult Central Support documentation.

An HTTP directory listing is also not a requirement for Maven resolution. Build tools construct URLs from coordinates; learners should focus on path and filename rules rather than depending on whether the server displays a directory listing.

A local cache can cause a build to succeed even if the remote file is no longer accessible or the consumer is using an old version. To test independently, use a dedicated Maven local repository or controlled Gradle dependency refresh.

### Metadata for Version Tracking

At the artifactId directory, a Maven repository may provide maven-metadata.xml to describe available versions and update timestamps. This file helps build tools know which versions exist in the repository. It does not replace the POM of a specific version and is not a JAR file.

Example metadata location:

~~~text
org/junit/jupiter/junit-jupiter-api/maven-metadata.xml
~~~

The version directory remains the place containing the POM, JAR, classifiers, and sidecars of the corresponding version. Do not confuse maven-metadata.xml at the artifactId level with the version's POM.

## 13. Practice Result Worksheet

Fill out the worksheet below for the inspected component. Do not record passwords, tokens, or sensitive data.

| Field | Result to Record |
| --- | --- |
| Search URL | Central Search page of the component/version |
| groupId | org.junit.jupiter |
| artifactId | junit-jupiter-api |
| version | 5.10.2 |
| GAV | org.junit.jupiter:junit-jupiter-api:5.10.2 |
| Repository root | https://repo.maven.apache.org/maven2/ |
| Group path | org/junit/jupiter |
| Version directory | org/junit/jupiter/junit-jupiter-api/5.10.2/ |
| POM direct GET | HTTP status and downloaded filename |
| JAR direct GET | HTTP status, size, and SHA-256 |
| Sources/Javadoc | Present/absent according to checked URLs |
| Gradle metadata | Present/absent according to checked URLs |
| Checksum | Checksum type, comparison result |
| Signature | Present/absent, GPG result, and fingerprint if verified |
| POM dependencies | A few declared dependencies |
| Consumer resolve | Maven or Gradle, command, and result |

To make your work reproducible for inspection, save the UTC date and time, tools and tool versions, full URLs, HTTP status, digests, and conclusions. If a file is absent, record “not found at tested URL” along with the URL and status; do not write “Central is missing file” if you only tried the wrong path.

## 14. Check Exercises and Solutions

### Exercise 1 — Choosing the Right Component

You find two results with the same artifactId but different groupIds. Which fields must you check before choosing?

**Solution:** compare groupId, artifactId, and version. Having the same artifactId does not make two components the same GAV.

### Exercise 2 — Computing the Path

Given the coordinate:

~~~text
com.acme.platform:retry-client:1.6.0
~~~

Write the group path, version directory, and main JAR filename.

**Solution:**

~~~text
Group path:
com/acme/platform

Version directory:
com/acme/platform/retry-client/1.6.0/

JAR:
retry-client-1.6.0.jar
~~~

Full URL:

~~~text
https://repo.maven.apache.org/maven2/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.jar
~~~

### Exercise 3 — Finding the Sources JAR

With the GAV from Exercise 2, what is the Sources JAR filename?

**Solution:**

~~~text
retry-client-1.6.0-sources.jar
~~~

The sources classifier is appended after the version and before the extension.

### Exercise 4 — Distinguishing POM and JAR

The Central Search page displays a dependency snippet. The directly downloaded POM contains additional dependencies. Why?

**Solution:** the snippet usually only illustrates how to declare the GAV. The POM contains metadata and dependency declarations so Maven/Gradle can resolve transitive dependencies. Consumers need both the coordinate and the POM metadata.

### Exercise 5 — Search Has Results but GET Returns 404

You find the component on Central Search, but the JAR URL returns 404. List at least four points to check.

**Solution:**

1. Was the groupId converted from dots to forward slashes correctly?
2. Do the artifactId and version match the page being viewed?
3. Does the filename have a different classifier or extension?
4. Has the component finished publishing?
5. Was the repository root or mirror mistaken?
6. Was the file being tested actually published by the publisher?

### Exercise 6 — Checksum Matches but Signature Not Verified

Is that sufficient to confirm the publisher is the right organization?

**Solution:** not yet. A matching checksum confirms the bytes against the fetched digest. You must verify the OpenPGP signature and compare the public key fingerprint against a trusted channel to verify the signer's identity.

### Exercise 7 — Central Search Does Not Show the New Version Yet

The deployment is PUBLISHED and direct GET of the POM/JAR succeeds, but Search does not display the version yet. What should you do?

**Solution:** record the direct GET and wait for search indexing to update. Do not re-upload the same GAV just to make Search show it; published release components are immutable.

### Exercise 8 — Consumer Resolves the JAR but Fails to Run Tests

Does that prove the dependency is broken?

**Solution:** no. Resolving the JAR only proves the coordinate and file are downloadable. You need to check the test engine, plugins, Java compatibility, dependency tree, and test configuration. With JUnit Jupiter API, the project also needs an appropriate engine to run tests.

## 15. Completion Checklist

| Item | Passed When |
| --- | --- |
| Central Search | Opened the exact component and version. |
| GAV | Recorded complete groupId, artifactId, and version. |
| Maven layout | Computed the exact group path and version directory. |
| Filename | Constructed exact POM/JAR and classifier names to check. |
| Direct GET | Downloaded POM and JAR from the public repository. |
| File inventory | Distinguished existing files, optional files, and non-existent files. |
| POM inspection | Read GAV, packaging, and dependency declarations. |
| Checksum | Computed and compared digest with sidecar if present. |
| Signature | Know how to verify .asc and public key fingerprint. |
| Maven/Gradle | Consumer declared and resolved the exact GAV. |
| Evidence | Saved URL, status, digest, tool version, and result. |
| Search vs repository | Explained the difference between indexing and direct download. |

The hands-on exercise is complete when the learner can start from a Central Search result, confirm the exact GAV, construct Maven Repository Layout URLs themselves, download specific files, and explain the roles of POM, JAR, classifiers, metadata, checksums, and signatures.

## Official References

- [Sonatype – Central Search](https://central.sonatype.org/search/) — official search portal of Maven Central.
- [Sonatype – Example URLs](https://central.sonatype.org/search/example-urls/) — how to find groupId, artifactId, version, and classifier in Central Search.
- [Sonatype – What Happened To search.maven.org?](https://central.sonatype.org/faq/what-happened-to-search-maven-org/) — search.maven.org UI redirect and index update latency.
- [Sonatype – Publishing Requirements](https://central.sonatype.org/publish/requirements/) — GAV, POM metadata, published files, checksums, and signatures.
- [Apache Maven – Maven Repository Layout](https://maven.apache.org/repository/layout.html) — rules for converting groupId/artifactId/version/classifier/extension into file paths.
- [Apache Maven – Maven Artifacts](https://maven.apache.org/repositories/artifacts.html) — artifact coordinates, GAVCE, classifier, and extension.
- [Apache Maven – Repository Metadata](https://maven.apache.org/ref/3-LATEST/maven-repository-metadata/repository-metadata.html) — role of maven-metadata.xml and version information.
- [Sonatype – Support](https://central.sonatype.org/pages/support/) — support when files cannot be downloaded or Central Search results are inconsistent.
