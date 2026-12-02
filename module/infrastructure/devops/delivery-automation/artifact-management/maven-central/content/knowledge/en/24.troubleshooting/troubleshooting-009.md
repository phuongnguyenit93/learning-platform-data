# Diagnosing Undownloadable Artifacts by Distinguishing Repositories, Caches, and Search Indexes

## 1. Three Layers to Check Separately

When a library has just been released yet Maven, Gradle, or an IDE cannot find it, the cause usually lies in one of three layers:

1. **The repository does not have the artifact or the artifact has not been published:** the deployment is still validating, GAV is wrong, file path is wrong, a classifier is missing, or the publisher has not pushed that deployment to Maven Central.
2. **The build client is resolving through another repository or using a stale cache:** a Maven mirror, Nexus/Artifactory proxy, local repository, Gradle metadata cache, offline mode, or CI cache can make the client see a state different from the public repository.
3. **The search index has not updated yet:** the artifact is already downloadable from Maven Central, yet Central Search, IDE autocomplete, or the Lucene index does not display results yet.

These three layers are independent. Missing from Search does not prove the artifact does not exist; a build failing to resolve also does not prove Maven Central has not received the artifact. Effective diagnosis starts by checking publish status, then testing the exact Maven repository URL, and only then checking caches and search indexes.

After this lesson, learners can identify deployment states, build exact URLs from GAVs, distinguish repository/cache/search failures, use HTTP/Maven/Gradle for independent verification, refresh caches in a controlled way, and record evidence for escalation.

## 2. Starting from Publish Status on Central Publisher Portal

If the library was released via Central Publisher Portal, open Deployments and locate the deployment by name or deployment ID. Status shows how far the process has progressed:

| Status | Meaning | Action |
| --- | --- | --- |
| PENDING | Deployment is waiting for processing | Wait and check status again |
| VALIDATING | Portal is validating the bundle | Wait for validation to finish; check errors if it turns FAILED |
| VALIDATED | Bundle passed validation but is not published yet | Authorized user needs to publish the deployment |
| PUBLISHING | Portal is pushing contents to Maven Central | Wait until PUBLISHED |
| PUBLISHED | Deployment was uploaded to Maven Central successfully | Check artifact URLs directly |
| FAILED | Deployment encountered an error | Read errors, fix bundle or configuration, and create an appropriate deployment |

`VALIDATED` does not mean consumers can download the artifact from Maven Central yet. If the publisher chose `user-managed` mode, the deployment still has to be published. `PUBLISHING` is also not the final state. Only when the state is `PUBLISHED` should you move to checking the public repository. [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/).

If the deployment does not appear in the Portal, verify the right account/namespace, confirm the pipeline uploaded to the right endpoint, and check for a deployment ID. Some Maven-like APIs require a manual transfer step. If an upload request times out, search for an existing deployment before retrying to avoid creating duplicates.

The Portal cleans up deployment records older than 90 days. When auditing an old release, use the deployment ID saved in release records or contact Central Support; do not infer that an artifact was deleted from Maven Central merely because the deployment record is no longer displayed. [Sonatype — What Happened To My Deployments?](https://central.sonatype.org/faq/what-happened-to-my-deployments/).

## 3. Constructing Artifact URLs from Maven Coordinates

### 3.1. Converting GAV to Repository Path

Maven repositories use the layout:

```text
<repository-root>/<groupId-as-path>/<artifactId>/<version>/
    <artifactId>-<version>[-<classifier>].<extension>
```

- groupId: replace dots with slashes.
- artifactId: keep the artifact name as-is.
- version: use the published version.
- classifier: optional part such as `sources` or `javadoc`.
- extension: file type such as `pom`, `jar`, `war`, or another format.

Example for coordinates `com.example:report-core:1.4.0`:

```text
POM:
https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0.pom

JAR:
https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0.jar

Sources:
https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0-sources.jar

Javadoc:
https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0-javadoc.jar
```

The URLs above are examples. Actual artifacts may not publish Sources/Javadoc or may use different extensions/classifiers. Do not assume every GAV must have all four files.

### 3.2. Checking the POM and Binary Separately

A POM may exist while a JAR is absent if the project publishes only POM packaging (parent POM/BOM), packaging differs from `jar`, the consumer requests an unpublished classifier, or the publisher omitted files in the upload.

Inspect the POM to confirm GAV, packaging, and dependencies; then check the exact binary/classifier requested by the consumer. Maven repositories over HTTP are not required to provide directory listings. Do not open a version folder URL in a browser to conclude the directory is empty; request exact filenames instead. [Apache Maven — Repository Layout](https://maven.apache.org/repository/layout.html).

### 3.3. SNAPSHOTs Use a Separate Repository

Do not check `-SNAPSHOT` versions like a release on Maven Central. SNAPSHOTs are typically published to a separately configured snapshot repository. `maven-metadata.xml` identifies the current timestamped snapshot; physical filenames may carry timestamps/build numbers.

If a consumer requests `1.4.0-SNAPSHOT`, verify that the snapshots repository is declared and has snapshots enabled. A release path `.../1.4.0/...` cannot be used to verify a SNAPSHOT version.

## 4. Checking the Public Repository via HTTP

### 4.1. Using HEAD and GET

The public Maven Central repository has the root:

```text
https://repo.maven.apache.org/maven2/
```

Use `curl --head` to view HTTP status and headers without downloading the entire JAR:

```bash
curl --head --location --show-error \
  https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0.pom
```

If you need to confirm actual bytes, download the file:

```bash
curl --fail --location --show-error \
  --output report-core-1.4.0.pom \
  https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0.pom
```

`HEAD` is a quick check; `GET` confirms content is downloadable. Some proxies/gateways handle the two methods differently, so if `HEAD` returns unexpected results, try `GET`.

### 4.2. Checking Multiple Files

Bash example:

```bash
BASE="https://repo.maven.apache.org/maven2"
GROUP_PATH="com/example"
ARTIFACT="report-core"
VERSION="1.4.0"

for FILE in \
  "$ARTIFACT-$VERSION.pom" \
  "$ARTIFACT-$VERSION.jar" \
  "$ARTIFACT-$VERSION-sources.jar" \
  "$ARTIFACT-$VERSION-javadoc.jar"
do
  printf '%s ' "$FILE"
  curl --silent --output /dev/null --write-out '%{http_code}\n' \
    --head "$BASE/$GROUP_PATH/$ARTIFACT/$VERSION/$FILE"
done
```

PowerShell example:

```powershell
$base = "https://repo.maven.apache.org/maven2"
$files = @("report-core-1.4.0.pom", "report-core-1.4.0.jar", "report-core-1.4.0-sources.jar")
foreach ($file in $files) {
  $uri = "$base/com/example/report-core/1.4.0/$file"
  try {
    $response = Invoke-WebRequest -Method Head -Uri $uri
    "$file $([int]$response.StatusCode)"
  }
  catch {
    $status = $_.Exception.Response.StatusCode.value__
    "$file $status"
  }
}
```

If the POM returns 200 while the JAR returns 404, check packaging and artifact name. If the main file returns 200 while Sources/Javadoc return 404, verify whether the publisher generated and attached those classifiers.

## 5. Interpreting HTTP Statuses Properly

| HTTP/result | Common meaning | What to check |
| --- | --- | --- |
| 200 | File is accessible at that URL | Download file and verify content/hash if needed |
| 301/302 | Repository or gateway redirect | Follow redirect; confirm final URL is still the expected source |
| 404 | File not found at queried path | Check GAV, classifier, extension, publish state, and repository |
| 401 | Endpoint requires authentication or invalid credentials | Check if calling a private repository/Portal API instead of public Central |
| 403 | Denied by permissions or policy | Check token, namespace, IP allowlist, proxy, or repository policy |
| 429 | Requests exceeded rate limit | Reduce polling, use caching, or internal repository manager |
| 5xx | Temporary server/gateway/proxy error | Retry with backoff, check status and proxy logs |
| DNS/TLS/connect timeout | Cannot connect to host | Check DNS, proxy, firewall, certificates, and egress |

Do not conclude every HTTP 404 is a publish failure. A consumer may be requesting the wrong classifier/version while the main artifact already exists. HTTP 200 on an internal proxy URL only proves the proxy served a file; if stale content is suspected, compare against the public Maven Central URL.

## 6. Distinguishing the Maven Central Repository from the Search Index

### 6.1. Repository and Search Are Two Separate Systems

Maven/Gradle resolve dependencies by requesting POMs, metadata, and artifacts according to repository layout. Central Search finds components using a separately updated index.

Consequently, the following can occur:

- An artifact is downloadable at the exact URL yet does not appear in search results yet.
- Search displays a component yet a specific classifier or file does not exist.
- IDE autocomplete does not see the artifact yet even though Maven/Gradle already resolve it.
- The IDE's full Lucene index has not updated even though Central Search already shows the component.

Central Search typically updates within minutes after a component is published. The full Maven Central Lucene index downloaded by IDEs/offline tools updates on roughly a two-week cycle and does not reflect new components in real time. A stale search index is not evidence that an artifact is missing. [Sonatype — What Happened To search.maven.org?](https://central.sonatype.org/faq/what-happened-to-search-maven-org/) and [Maven Central index download limits](https://central.sonatype.org/faq/429-maven-index/).

### 6.2. Verification Order

When an artifact does not appear in search:

1. Check whether the deployment is `PUBLISHED`.
2. Try `GET` on the exact POM/JAR URL from `repo.maven.apache.org`.
3. If `GET` succeeds, use the GAV directly in Maven/Gradle to test resolution.
4. If builds resolve it yet search does not show it, wait for index updates or check again on Central Search.
5. If the IDE does not suggest the artifact, refresh the IDE index; no need to change dependency repositories if the build tool already resolves it.

Do not use Central Search as the sole health check for the Maven Central repository.

### 6.3. Search Results Do Not Replace Classifier Checks

Search typically presents components by GAV coordinates. It does not guarantee every auxiliary file was published. When consumers report missing sources, javadoc, native classifiers, or specific extensions, verify the exact file URLs.

## 7. Diagnosing Maven Local Repository and Cache

### 7.1. Locating the Local Repository

Maven stores downloaded artifacts in the local repository, by default:

```text
Linux/macOS: ~/.m2/repository
Windows:     %USERPROFILE%\.m2\repository
```

The path can be changed via `settings.xml` or `-Dmaven.repo.local`. CI may cache this directory across multiple jobs.

### 7.2. Refreshing Remote Checks

Use `-U` to ask Maven to re-check remote repositories for missing releases and updated snapshots:

```bash
mvn -U dependency:get \
  -Dartifact=com.example:report-core:1.4.0 \
  -Dtransitive=false
```

If you need to test in a clean local repository without affecting the current cache:

```bash
mvn -U \
  -Dmaven.repo.local=target/diagnostic-m2 \
  dependency:get \
  -Dartifact=com.example:report-core:1.4.0 \
  -Dtransitive=false
```

The second command uses an isolated local repository for the diagnostic run. If resolution succeeds here yet fails with the default local repository, the issue likely lies in the local cache or differing repository configuration.

`-U` does not mean always re-downloading every byte of every existing release. It requests appropriate update checks; if a release artifact already exists in the local repository, do not assume `-U` will replace it in every scenario.

### 7.3. Checking Cached Error Markers

When Maven previously received a 404 for an artifact, Resolver may write a `.lastUpdated` marker next to the artifact path. Subsequent builds may skip querying the remote until the update policy permits or an update is requested.

Inspect the exact coordinate under `.m2/repository`, then try `-U` or a fresh diagnostic local repository. If you confirm that coordinate's cache is poisoned, handle only that artifact/version directory after verifying the path; do not wipe all of `.m2/repository` as your first step.

### 7.4. Checking Effective Repositories and Mirrors

Maven may not query Maven Central directly. `settings.xml` may define a mirror such as `mirrorOf=*`, profiles may add repositories, and CI may inject settings different from a developer's local setup.

Run:

```bash
mvn help:effective-settings
mvn help:effective-pom
mvn dependency:tree -Dverbose
```

Inspect mirror URLs, repository IDs, active profiles, and dependency versions. When sharing output, remove usernames, passwords, tokens, and sensitive internal details.

If builds use an internal Nexus/Artifactory:

1. Test the public Maven Central URL with `curl`.
2. Test the internal repository manager URL.
3. Compare status and checksums of the same file.
4. Check repository manager cache/proxy logs.
5. Check whether a mirror policy blocks that groupId or release version.

If the public URL returns 200 while the internal mirror returns 404, the fault lies in the mirror/cache/routing rather than Central Search.

## 8. Diagnosing Gradle Dependency Cache

### 8.1. Checking Repository Declarations

Ensure the project declares the appropriate repository:

```kotlin
repositories {
    mavenCentral()
}
```

If using an internal or private repository, verify the exact URL and credentials. Gradle caches metadata separately per repository; querying the same coordinates through a different repository URL can yield a different resolution result.

### 8.2. Seeing Where a Dependency Is Resolved From

Use:

```bash
./gradlew dependencyInsight \
  --dependency report-core \
  --configuration runtimeClasspath
```

Combine with more detailed logging when needed:

```bash
./gradlew --info dependencies
```

Inspect the actual version, configuration, accessed repositories, and HTTP errors in the logs. Do not enable debug logging or share raw logs if there is risk of exposing credentials.

### 8.3. Refreshing Cache

Use:

```bash
./gradlew --refresh-dependencies dependencyInsight \
  --dependency report-core \
  --configuration runtimeClasspath
```

Gradle refreshes resolution results and re-checks remotes. If metadata/checksums show the artifact is unchanged, Gradle may retain the cached file instead of re-downloading everything.

Check offline mode: `--offline` uses only cached dependencies and never queries remotes. If builds fail on only one machine, verify the IDE or CI has not enabled offline mode.

### 8.4. Testing in a Separate Gradle User Home

Gradle cache usually resides under `GRADLE_USER_HOME`, defaulting to `.gradle` in the user's home directory. CI may restore cache from an old archive.

On Linux/macOS you can test a temporary Gradle User Home:

```bash
GRADLE_USER_HOME="$(mktemp -d)" \
  ./gradlew --refresh-dependencies dependencyInsight \
  --dependency report-core \
  --configuration runtimeClasspath
```

On Windows PowerShell:

```powershell
$env:GRADLE_USER_HOME = Join-Path $env:TEMP "gradle-diagnostic-cache"
.\gradlew.bat --refresh-dependencies dependencyInsight --dependency report-core --configuration runtimeClasspath
```

If the fresh cache resolves yet the old cache does not, inspect cache restore keys, prior repository URLs, and error metadata. Do not immediately delete the entire Gradle cache; first save logs and identify the exact failing module/repository.

Gradle stores metadata and artifact caches per repository, and also caches missing module/artifact results. `--refresh-dependencies` requests re-verification; it does not mean always re-downloading every dependency. [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html).

## 9. Fault-Layer Identification Matrix

| Portal | Maven Central URL | Search | Build client | Primary assessment |
| --- | --- | --- | --- | --- |
| Not PUBLISHED yet | 404 | Not visible | Cannot resolve | Publish incomplete or not published yet |
| VALIDATED | 404 | Not visible | Cannot resolve | Await/complete publish action; VALIDATED is not enough |
| PUBLISHED | 200 | Not visible | Resolves by URL/GAV | Search index has not updated yet |
| PUBLISHED | 200 | Results shown | Cannot resolve | Repository/mirror/cache/client configuration |
| PUBLISHED | 404 | Results shown | Cannot resolve | Wrong file path/classifier/version or check propagation/status |
| PUBLISHED | 200 | Results shown | Machine A works, Machine B fails | Compare local cache, mirror, proxy, settings, and offline mode |
| No Portal deployment | 200 | Results shown | Resolves | Artifact may have been published earlier or belong to another publisher/deployment; verify provenance |
| PUBLISHED | 401/403 from test URL | Unclear | Cannot resolve | Possibly called private/Portal API endpoint by mistake or proxy requires auth |

This matrix is a starting point, not a substitute for checking URLs and deployment IDs. When the Portal says `PUBLISHED` yet the exact file still returns 404 from the public repository after verifying GAV/path, record timestamp, URL, status, and deployment ID, then contact Central Support if the issue persists.

## 10. Common Path and Metadata Errors

### 10.1. Wrong groupId Path

Example:

- GAV: `io.acme.platform:report-core:1.4.0`
- Right group path: `io/acme/platform`
- Common wrong path: `io.acme.platform`

Maven repository paths replace dots in `groupId` with slashes. Do not build URLs by concatenating the raw `groupId`.

### 10.2. Wrong Version or Casing

Artifact paths depend strictly on exact version and artifact name. Check:

- Was a `v` prefix accidentally included in the version?
- Is there a difference between `1.4.0`, `1.4.0.Final`, and `1.4.0-rc.1`?
- Does `artifactId` differ in upper/lowercase?
- Is the consumer using an old version or a SNAPSHOT version?

### 10.3. Wrong Classifier or Extension

A dependency looks by default for a JAR without a classifier. If the publisher only produced `report-core-1.4.0-all.jar`, a consumer requesting `report-core-1.4.0.jar` will not automatically pick up the `all` file.

Check dependency type/classifier declarations, Maven publication, Gradle publication, and uploaded filenames.

### 10.4. POM Exists Yet Transitive Dependency Fails to Resolve

If the main JAR downloads yet a child dependency fails to download:

1. Read the published POM.
2. Check `dependency:tree` (Maven) or `dependencyInsight` (Gradle).
3. Build URLs for the child dependency's GAV.
4. Check which repository hosts the child dependency.
5. Check version ranges, optional dependencies, scopes, and exclusions.

Do not conclude the main artifact is broken if only a transitive dependency is absent from configured repositories.

## 11. Distinguishing Local Install, Deploy, and Publish

`mvn install` puts the artifact into the current machine's local Maven repository. It does not upload to Maven Central.

`mvn deploy` is normally the phase used to deploy artifacts to a configured deployment repository. With Central Publishing Maven Plugin, the build creates a bundle and uploads it to the Portal; the deployment must still go through validation and publishing per the publishing type.

Similarly, Gradle `publishToMavenLocal` writes only to the Maven local repository. Gradle `publish` or a repository-specific publish task sends artifacts to the declared remote repository.

When a developer says “publish succeeded”:

- Ask whether the actual command was `install`, `publishToMavenLocal`, `deploy`, or Portal upload.
- Check the target URL.
- Check the Portal deployment ID and state if using Portal.
- Verify the file directly on the public repository.

A green build is insufficient proof that the artifact has appeared on Maven Central.

## 12. Checking Proxies, DNS, and Network

If both `curl` and Maven/Gradle fail to connect:

1. Confirm `repo.maven.apache.org` resolves via DNS.
2. Check whether the runner requires an HTTP/HTTPS proxy.
3. Check firewall/egress policies for HTTPS port 443.
4. Check the TLS certificate chain and JDK trust store.
5. Compare results from a developer machine, CI runner, and another permitted network.
6. Check whether the proxy returns an HTML error page instead of a POM/JAR.

If the response is HTML while the filename ends in `.pom` or `.jar`, a proxy/WAF may have returned a login/error page. Inspect content type and the first few bytes of the downloaded file before concluding the artifact is corrupted.

When encountering 429, avoid tight polling loops or re-downloading the full Maven Central index. Sensible caching and an internal repository manager reduce repeated requests. Sonatype has dedicated documentation on `.index` download limits and recommends avoiding overly frequent index downloads. [Sonatype — Maven Central index download limits](https://central.sonatype.org/faq/429-maven-index/).

## 13. Step-by-Step Diagnostic Workflow

Follow this order to avoid wiping caches or changing configurations before identifying the cause:

1. **Confirm coordinates:** record `groupId`, `artifactId`, `version`, `classifier`, and `extension` from the actual dependency.
2. **Confirm publisher:** check the Central Publisher Portal deployment ID and state.
3. **Construct exact URLs:** convert `groupId` to path and join exact filenames.
4. **Test HTTP directly:** `HEAD`, then `GET` the needed files from `repo.maven.apache.org`.
5. **Check Search separately:** do this only after knowing whether the file URL exists.
6. **Check repository routing:** Maven mirrors/profiles or Gradle repository URLs/order; compare with Central directly.
7. **Check offline/cache:** inspect Maven `.lastUpdated`, local repo path, Gradle User Home, and CI caches.
8. **Test an isolated clean cache:** use `-Dmaven.repo.local` or a temporary Gradle User Home.
9. **Check transitive dependencies:** inspect the POM and dependency tree.
10. **Record evidence:** deployment ID, GAV, URL, HTTP status, timestamp, build tool version, repository/mirror, and redacted logs.

If step 4 returns 200 while step 8 still fails, focus on repository resolution, credentials, metadata, or how the build declares dependencies. If step 4 returns 404, resolve path, publication state, and publisher issues before modifying client caches.

## 14. Quick Error and Action Table

| Symptom | Common cause | First action |
| --- | --- | --- |
| Missing in Search yet URL returns 200 | Search index not yet updated | Use GAV directly; wait for Central Search update |
| Portal VALIDATED yet URL returns 404 | Deployment not yet published | Publish after approval and re-check |
| Portal PUBLISHED yet URL returns 404 | Wrong GAV/path/file or distribution failure | Check each segment and deployment ID |
| Maven reports artifact not found right after publisher fixed error | `.lastUpdated` cache or update policy | Try `mvn -U` and an isolated local repository |
| Gradle still reports module not found | Cached metadata/not-found or offline mode | Try `--refresh-dependencies`, check `--offline` |
| Local machine downloads fine, CI fails | CI mirror, proxy, credentials, or cache archive | Compare settings/repository URLs and test clean cache on CI |
| POM downloads, JAR missing | POM-only packaging or missing binary/classifier | Check packaging and bundle inventory |
| Main JAR downloads, Sources missing | Sources JAR not published | Check classifier and build plugin |
| Central Search shows result yet consumer gets 404 | Search record does not guarantee requested file/classifier exists | Check exact file URL |
| 429 when downloading index | Downloading Lucene index too frequently | Reduce frequency, use incremental updates or search service |
| Proxy returns HTML instead of JAR | Proxy/WAF/login page | Check response body, content type, and proxy policy |
| Child dependency resolution fails | POM pulls dependency absent from repository | Inspect dependency tree and child dependency URLs |

## 15. Incident Reporting Checklist

- [ ] Complete GAV, including classifier and extension if present.
- [ ] Portal deployment ID and state (if publisher uses Portal).
- [ ] Exact URLs of the POM and main artifact.
- [ ] HTTP status of each URL.
- [ ] Check timestamp and region/network/runner.
- [ ] Actual repository used by Maven/Gradle.
- [ ] Checked Maven settings mirrors/profiles or Gradle repositories.
- [ ] Local cache path, offline mode, and isolated cache test results.
- [ ] Dependency tree/insight if the fault is in a transitive dependency.
- [ ] Logs stripped of tokens, passwords, private keys, and Authorization headers.

## 16. Practice Exercises and Self-Assessment Questions

### Exercise 1 — Artifact Missing from Search

A release has been published, yet Central Search does not display it yet. Use the exact Maven repository URLs to check the POM and JAR. Explain why search results and file downloadability can differ.

### Exercise 2 — Maven Cached 404 Error

A developer tried resolving an artifact before the publisher finished publishing and got a not-found error. After the Portal switched to `PUBLISHED`, that machine still failed while a fresh local repository resolved fine. Identify the roles of `.lastUpdated`, update policy, and `-U`.

### Exercise 3 — Gradle CI and Local Differ

Local builds resolve fine yet CI reports module not found. Inspect `mavenCentral()`, internal repositories, `GRADLE_USER_HOME`, `--offline`, cache restore keys, and `--refresh-dependencies`. Design a clean-cache test without deleting the active cache.

### Exercise 4 — POM Exists Yet JAR Is Missing

A POM URL returns 200, the JAR URL returns 404, and Search displays the GAV. Check packaging, extension, classifier, publication task, and file inventory.

### Exercise 5 — Portal PUBLISHED Yet Internal Proxy Returns 404

Test the same URL through public Maven Central and the internal repository manager. Collect HTTP status, checksums, proxy logs, and cache refresh timestamps. Determine whether the fault is at Central or the mirror.

### Self-Assessment Questions

1. Why is Central Search not the sole proof of an artifact's existence?
2. How does Portal state `VALIDATED` differ from `PUBLISHED`?
3. How do you convert `groupId` into a Maven repository path?
4. Why can a POM exist while a JAR or Sources JAR does not?
5. What does the Maven local repository store and what role does `.lastUpdated` play?
6. What does `mvn -U` help with and what does it not guarantee?
7. How does Gradle `--refresh-dependencies` differ from `--offline`?
8. Why can an artifact resolve directly via Central yet fail through an internal mirror?
9. Do the Lucene index and Central Search share the same update cadence?
10. What evidence should be saved before escalating an incident to a repository operator?

## 17. Official References

- [Sonatype — Publish Portal API](https://central.sonatype.org/publish/publish-portal-api/): deployment states and publish operations.
- [Sonatype — What Happened To search.maven.org?](https://central.sonatype.org/faq/what-happened-to-search-maven-org/): `search.maven.org` redirect and Central Search update frequency.
- [Sonatype — Maven Central index download limits](https://central.sonatype.org/faq/429-maven-index/): full/incremental Lucene index and download limits.
- [Sonatype — What Happened To My Deployments?](https://central.sonatype.org/faq/what-happened-to-my-deployments/): deployment records older than 90 days.
- [Apache Maven — Repository Layout](https://maven.apache.org/repository/layout.html): GAV path structure, classifiers, extensions, and metadata.
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html): local repositories and remote repositories.
- [Apache Maven Resolver — Local Repository](https://maven.apache.org/resolver/local-repository.html): local cache, `.lastUpdated` markers, and resolution error handling.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): repository-specific caching, missing modules, offline mode, and refresh.

When applying this to a real incident, always verify the documentation and behavior of the exact Maven/Gradle version in use. Record the URL, status, timestamp, and source repository before clearing caches or altering configuration.
