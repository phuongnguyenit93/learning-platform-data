# Verifying POM, JAR, Sources, and Javadoc After Publishing to Nexus Repository

## 1. Objectives and Context

In a build and release pipeline, seeing `mvn deploy` report **BUILD SUCCESS** is only the first step. DevOps teams need to know exactly what was written into **Sonatype Nexus Repository**, whether downloads through user-facing repositories match the expected version and bytes, and whether Maven consumers can actually resolve and use the artifact. This lesson in the **Maven Repositories** chapter walks through verifying **the POM, main JAR, sources JAR, and Javadoc JAR after publishing**.

After this lesson, learners will be able to:

1. Identify the required file set based on GAV, packaging, and release standards.
2. Inspect each asset through Nexus Browse, Search, and the REST Search API; distinguish components from assets.
3. Use HTTP GET to verify bytes, SHA-256 hashes, and actual contents of POM/JAR/sources/Javadoc files.
4. Test with Maven from a clean local repository through the Group read path, separate from the Hosted publish target.
5. Read SNAPSHOT metadata and build an automated verification gate before promoting artifacts to downstream environments.
6. Diagnose missing classifiers, missing permissions, misconfigured Group members, corrupt files, or metadata/cache issues.

In the artifact management model, **Hosted** is where CI writes releases; **Proxy** caches Maven Central or other upstreams; **Group** aggregates approved sources so developers/CI download from a single URL. Verification procedures must cover **both Hosted and Group**, along with access control, retention policies, backups, and build traceability.

> **Scope distinction:** having all files present with matching checksums verifies publishing and byte-accurate distribution. It does not guarantee the software is secure or functionally sound; code quality requires test reports, security scans, SBOMs, signatures, or provenance when required by your organization.

## 2. Building an Expected Artifact Inventory Before Verification

Suppose a project publishes a Java library:

```text
groupId    = com.acme.billing
artifactId = invoice-client
version    = 2.7.4
packaging  = jar
```

Two illustrative endpoints:

```text
Publish: https://nexus.example.internal/repository/maven-releases/
Consume: https://nexus.example.internal/repository/maven-public/
```

Under an example release policy, the library must include:

| Asset | Classifier | Extension | Purpose | Requirement |
|---|---|---|---|---|
| `invoice-client-2.7.4.pom` | None | `pom` | Maven metadata, coordinates, dependency graph | Mandatory |
| `invoice-client-2.7.4.jar` | None | `jar` | Classes and resources for compile/runtime | Mandatory for `packaging=jar` |
| `invoice-client-2.7.4-sources.jar` | `sources` | `jar` | Source code for IDE navigation and debugging | If required by release policy |
| `invoice-client-2.7.4-javadoc.jar` | `javadoc` | `jar` | Packaged HTML Java API documentation | If required by release policy |

`sources` and `javadoc` are **classifiers**, while both files still have **extension `jar`**. Along with the POM and main JAR, they share **one GAV**: `com.acme.billing:invoice-client:2.7.4`. In Nexus, [Maven components are identified by GAV](https://help.sonatype.com/en/nexus-repository-component-definitions.html), while the POM, JAR, and attachments are **multiple assets**. A component-level Search result row does not replace inspecting individual assets.

**Do not demand a main JAR for every module.** Parent POMs or BOMs with `packaging=pom` usually publish only a POM; WAR, ZIP, and specialized packages have different asset sets. Verification checks must read the **packaging** and project rules rather than simply counting files.

### Converting GAVCE into Maven paths

Maven Repository Layout:

```text
<groupId with dots replaced by />/<artifactId>/<version>/
    <artifactId>-<version>[-<classifier>].<extension>
```

For release `2.7.4`, the corresponding layout is:

```text
com/acme/billing/invoice-client/2.7.4/
├── invoice-client-2.7.4.pom
├── invoice-client-2.7.4.jar
├── invoice-client-2.7.4-sources.jar
└── invoice-client-2.7.4-javadoc.jar
```

File download URL from Hosted:

```text
https://nexus.example.internal/repository/maven-releases/com/acme/billing/invoice-client/2.7.4/invoice-client-2.7.4-sources.jar
```

Only swap `maven-releases` for `maven-public` if the Group is configured to read from this Hosted repo. Never assume the Group already includes the member or read permission merely because the Hosted repo exists.

```mermaid
flowchart LR
    CI["CI publish"] -->|"POM/JAR/sources/Javadoc"| H["Maven Hosted"]
    Q["Verifier"] -->|"Browse, Search API, GET"| H
    CLIENT["Maven consumer"] -->|"Resolve GAV + classifier"| G["Maven Group"]
    G --> H
    G --> P["Maven Proxy"]
    P --> U["Maven Central / upstream"]
```

## 3. Collecting Evidence from the Publish Job

Before opening the UI, confirm CI actually published the intended build:

| What to record | Source | What it catches |
|---|---|---|
| `groupId`, `artifactId`, `version`, `packaging` | POM/effective POM of the exact job | Publishing the wrong module or version |
| Target Hosted | `distributionManagement` and Maven deploy logs | Writing to snapshots instead of releases or a wrong URL |
| Four expected files | Artifact packaging logs, file list in `target/` | Sources/Javadoc not generated or not attached |
| CI job ID, Git commit | Build run metadata | Poor publish traceability |
| Original SHA-256 | Manifest generated from **files CI actually uploaded** | Downloaded file altered or mismatched after publish |
| Build/test outcome | Build log, test report | Build skipped tests or ignored Javadoc errors |

On the producer host, one way to inspect generated files:

```bash
mvn -B clean verify
find target -maxdepth 1 -type f -name 'invoice-client-2.7.4*' -print
```

Run inside the target Maven module; `verify` builds/checks artifacts per lifecycle yet **does not upload to Nexus**. Actual publishing typically runs `mvn deploy` and requires `distributionManagement` and server credentials. If sources/Javadoc do not appear in `target/`, check producer plugins before blaming Nexus.

Apache Maven confirms that [Source Plugin `jar-no-fork`](https://maven.apache.org/plugins/maven-source-plugin/jar-no-fork-mojo.html) defaults to classifier `sources` and attaches the artifact; [Javadoc Plugin `jar`](https://maven.apache.org/plugins/maven-javadoc-plugin/jar-mojo.html) defaults to classifier `javadoc` and attaches the artifact. Generating files in `target/` without attaching them prior to the `deploy` phase will prevent Nexus from receiving those classifiers.

## 4. Inspecting Directly in the Nexus UI

Depending on the Nexus Repository version, Browse, Repositories, and Search menu paths may differ. On the **target instance**:

1. Select the **Hosted** repository used for publishing, such as `maven-releases`; verify format `maven2` and online status.
2. Navigate to `com/acme/billing/invoice-client/2.7.4/` in Browse, or Search by group, artifact, and version.
3. Open the **component** by GAV and inspect the list of **assets** belonging to it.
4. Check `.pom`, `.jar`, `-sources.jar`, and `-javadoc.jar` against your release standard.
5. Check `path`, `downloadUrl`, `size`, and checksum if exposed by UI/API; record any missing assets.
6. Open the Group used by applications; inspect members and test reading the same files.
7. Save evidence capturing repository, GAV, Nexus build, verifier, and timestamp—never storing passwords or tokens.

Do not confuse "one **component** exists" with "only one **file** exists," or "GAV exists" with "all four files are present." If assets are missing from the Group yet complete in Hosted, investigate **Group members, order, permissions, and metadata/cache**.

Never edit the blob store or database directly to add sources or docs. If an artifact is missing, fix the producer/plugin or follow an approved release remediation process; immutable releases typically require cutting a **new version**.

## 5. Inventorying Assets with the Nexus REST Search API

On Nexus Repository 3 versions supporting the Search API, endpoints typically include:

```text
GET /service/rest/v1/search
GET /service/rest/v1/search/assets
```

Per [Sonatype Search API](https://help.sonatype.com/en/search-api.html), the first searches **components**, while the second searches **assets**, returning fields such as `path`, `downloadUrl`, and `checksum`. Both are paginated, so inspect `continuationToken` before concluding a file is absent.

### Querying by Hosted repository and GAV

```bash
export NEXUS_URL='https://nexus.example.internal'
export NEXUS_READ_USER='release-auditor'

curl --fail --silent --show-error \
  --user "$NEXUS_READ_USER" \
  --get "$NEXUS_URL/service/rest/v1/search/assets" \
  --data-urlencode 'repository=maven-releases' \
  --data-urlencode 'group=com.acme.billing' \
  --data-urlencode 'name=invoice-client' \
  --data-urlencode 'version=2.7.4' |
  jq -r '.items[] | [.path, (.checksum.sha256 // "n/a"), .downloadUrl] | @tsv'
```

`curl --user "$NEXUS_READ_USER"` with only a username prompts interactively for a password in an interactive terminal. In CI, use a secret manager and an approved non-interactive credential mechanism; **never put passwords in query strings, shell history, or logs**.

Example of four expected paths (illustrative only):

```text
com/acme/billing/invoice-client/2.7.4/invoice-client-2.7.4.pom
com/acme/billing/invoice-client/2.7.4/invoice-client-2.7.4.jar
com/acme/billing/invoice-client/2.7.4/invoice-client-2.7.4-sources.jar
com/acme/billing/invoice-client/2.7.4/invoice-client-2.7.4-javadoc.jar
```

Generic response structure:

```json
{
  "items": [
    {
      "repository": "maven-releases",
      "format": "maven2",
      "path": "com/acme/billing/invoice-client/2.7.4/invoice-client-2.7.4.jar",
      "checksum": {"sha256": "<example-sha256>"},
      "downloadUrl": "https://nexus.example.internal/repository/maven-releases/com/acme/billing/invoice-client/2.7.4/invoice-client-2.7.4.jar"
    }
  ],
  "continuationToken": null
}
```

This is an **abbreviated sample**, not a live response. If `continuationToken` is non-null, keep querying the endpoint with that token until exhausted. Filter further by GAV, path, or classifier on the client if needed, and verify against Swagger/API docs on your **exact Nexus version**, as Search details vary by release.

A GAV may also include signature or checksum files, so **counting exactly four assets** is not a universal check. Rather, check that **all project-required asset types are present**.

## 6. Downloading Artifacts via HTTP GET to Verify Access

API/Search shows metadata; perform an actual **byte download** from Hosted:

```bash
mkdir -p verify-maven-release
cd verify-maven-release

export NEXUS_URL='https://nexus.example.internal'
export NEXUS_READ_USER='release-auditor'
export MAVEN_PATH='com/acme/billing/invoice-client/2.7.4'

for name in \
  invoice-client-2.7.4.pom \
  invoice-client-2.7.4.jar \
  invoice-client-2.7.4-sources.jar \
  invoice-client-2.7.4-javadoc.jar
do
  curl --fail --location --silent --show-error \
    --user "$NEXUS_READ_USER" \
    --output "$name" \
    "$NEXUS_URL/repository/maven-releases/$MAVEN_PATH/$name" || exit 1
done
```

This check assumes a project **requiring all four files**. Adjust the list for POM-only BOMs or projects not publishing sources/Javadoc. To validate the developer experience, repeat the URL check through `maven-public` from a **read-only** identity and network path.

`401` may mean unauthenticated; `403` usually means missing permissions; `404` may mean wrong GAV/path, missing file, wrong Group member, or routing/proxy error. Before concluding a file is missing, compare the same path on Hosted and Group using the proper account. Do not rely solely on `curl -I` (HEAD); **saving the file via GET** gives stronger proof of availability and content.

## 7. Comparing Checksums Against the CI-Published Build

After downloading:

```bash
sha256sum invoice-client-2.7.4.pom
sha256sum invoice-client-2.7.4.jar
sha256sum invoice-client-2.7.4-sources.jar
sha256sum invoice-client-2.7.4-javadoc.jar
```

On macOS use `shasum -a 256 file.jar`; on Windows use `Get-FileHash -Algorithm SHA256 file.jar`. Compare the SHA-256 downloaded from Nexus against the **digest computed by CI from the uploaded files**, or check consistency with the Search API checksum. Record the exact algorithm used. If Nexus only exposes SHA-1, a SHA-1 match **is not strong proof of trusted provenance**; use SHA-256 and signatures/attestations as required by security policies.

| Comparison | Valid conclusion | Limitation |
|---|---|---|
| CI file vs. Hosted download | Bytes were stored/served accurately matching CI's record | Does not prove CI or source code is trustworthy |
| Downloaded file vs. Search API checksum | Asset response matches Nexus metadata | Does not replace independent cryptographic signatures |
| Hosted vs. Group | Group currently returns exact bytes from Hosted | Group might have another member with the same GAV |
| Old vs. new release hash on same GAVCE | Detects silent byte overwrites on a version | Requires securely storing prior digests |

If hashes mismatch, re-check GAV, classifier, repository, whether the pipeline **rebuilt** files after generating the manifest, Group member priority, and deployment policy. Two separate builds from identical source **are not guaranteed to be byte-identical** if timestamps, archive entry ordering, or build environments differ. Never alter production files to force a match.

## 8. Inspecting the Published POM

The `.pom` file is the **Maven Project Object Model** in XML format. Abbreviated example:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.billing</groupId>
  <artifactId>invoice-client</artifactId>
  <version>2.7.4</version>
  <packaging>jar</packaging>
  <dependencies>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-api</artifactId>
      <version>2.0.17</version>
    </dependency>
  </dependencies>
</project>
```

Dependency versions are **illustrative only**. Verification criteria:

1. Content is genuinely **valid Maven XML**, not a `401/403` HTML page or proxy error saved as `.pom`.
2. Effective `groupId`, `artifactId`, and `version` match the release. A POM can **inherit** `groupId`/`version` from its parent, so all three tags may not appear directly.
3. `packaging` matches project type—e.g., `pom` for BOM/parent, `jar` for libraries.
4. Dependencies, exclusions, optional flags, parent/BOM, and release properties match the published source/tag.
5. Required parent POMs or transitive dependencies can be resolved by a Maven consumer over the Nexus Group network/role path.
6. The POM leaks no secrets or internal restricted paths.

Inspecting the POM on the current Git branch **is insufficient**, since `main` may have moved after the release. Inspect the **POM downloaded from Nexus** and compare it with the exact CI job's project model.

## 9. Inspecting the Main JAR

A JAR is a ZIP archive containing Java bytecode, resources, `META-INF/MANIFEST.MF`, and build metadata. Use the JDK's `jar` tool:

```bash
jar tf invoice-client-2.7.4.jar
```

**Illustrative** output:

```text
META-INF/
META-INF/MANIFEST.MF
com/acme/billing/InvoiceClient.class
com/acme/billing/InvoiceRequest.class
com/acme/billing/InvoiceResponse.class
```

**Questions to answer:**

- Does the archive open and list cleanly? If `jar tf` fails, check the checksum, ZIP structure, and whether the downloaded file is actually an HTML error page.
- Are the library's key public classes and resources present? If the project emitted a tiny or unexpectedly empty JAR, check Maven Jar Plugin and build lifecycle config.
- Were `.env` files, private keys, credentials, or sensitive internal sources accidentally packaged? Enforce pre-publish checks.
- Are manifest attributes, `module-info.class`, service provider configs, or multi-release layouts present when required by the project? **Not every library JAR requires `Main-Class`**.
- Can a real consumer import classes and resolve transitive dependencies? Opening the archive does not replace compile/test checks.

You can also validate ZIP integrity with `unzip -t invoice-client-2.7.4.jar` if `unzip` is installed. Run all inspections on **downloaded copies**, never modifying archives inside Nexus.

## 10. Inspecting the Sources JAR

The sources JAR carries classifier `sources` and typically contains `.java` files, source resources, or generated source code:

```bash
jar tf invoice-client-2.7.4-sources.jar
```

Example:

```text
META-INF/
META-INF/MANIFEST.MF
com/acme/billing/InvoiceClient.java
com/acme/billing/InvoiceRequest.java
com/acme/billing/InvoiceResponse.java
```

In Kotlin/Scala projects, source files may use `.kt`/`.scala` extensions; do not hardcode a rule requiring `.java` for every JVM library. Verify sources represent the **exact commit/version** of the main JAR, contain no secrets, do not mix test sources with main sources, and can be fetched by IDEs through the Group.

### Generating a sources JAR if the producer does not

In a producer Maven project, a standard setup uses the Maven Source Plugin:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-source-plugin</artifactId>
      <version>3.4.0</version>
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
  </plugins>
</build>
```

The `jar-no-fork` goal packages and **attaches** the source archive; the default classifier is `sources`. Binding to `verify` ensures the attached artifact exists before `deploy`. The plugin version in this example is based on [official documentation](https://maven.apache.org/plugins/maven-source-plugin/jar-no-fork-mojo.html); for real projects, use an approved version compatible with your toolchain.

**A very common mistake:** running `mvn deploy` first and `mvn source:jar` afterward. The second command generates the file in the local build directory without uploading it to Nexus. Bind attachment **before deploy** or use supported attached-artifact deployment workflows while respecting release immutability policies.

## 11. Inspecting the Javadoc JAR

The Javadoc JAR carries classifier `javadoc` and stores API HTML pages generated by the Javadoc Tool:

```bash
jar tf invoice-client-2.7.4-javadoc.jar
```

Partial example structure:

```text
index.html
allclasses-index.html
com/acme/billing/InvoiceClient.html
com/acme/billing/package-summary.html
```

Page filenames can vary by JDK, Javadoc Plugin version, and build config; verify **HTML files and key public API pages exist**, without requiring every exact path above. Check:

1. Archive opens cleanly and is not an empty placeholder or HTML error page.
2. Javadoc pages exist for committed public API packages/classes.
3. Content reflects the exact published version/commit, not stale documentation.
4. No confidential comments or restricted internal APIs were inadvertently published.
5. Javadoc failures were not silently ignored just to pass the pipeline; any suppressed warnings must comply with policy.
6. IDEs and read-authorized users can fetch `:jar:javadoc` through the Maven Group.

### Attaching Javadoc in the Maven lifecycle

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-javadoc-plugin</artifactId>
      <version>3.12.0</version>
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
  </plugins>
</build>
```

Per [Maven Javadoc Plugin `javadoc:jar`](https://maven.apache.org/plugins/maven-javadoc-plugin/jar-mojo.html), default classifier is `javadoc` and `attach=true`. Choose a plugin version compatible with your JDK/Maven and configure doclint and public API scope. If Javadoc is missing in Hosted, inspect **producer logs + attached files + deploy phase** before investigating Group.

## 12. Testing with a Real Maven Client via Group

Byte-exact HTTP GET does not prove Maven consumers resolve **GAV + type/classifier** cleanly. Create a Maven settings file pointing to the Nexus **Group**:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-mirror</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

If the Group requires authentication, add a server entry matching `id` `nexus-mirror` with password/token supplied from secrets management. The XML above is an example only and contains no credentials. Organizations with multiple repositories should review `mirrorOf=*` and exclusions carefully.

### 12.1. Testing main JAR, POM, sources, and Javadoc

Per [Maven Dependency Plugin](https://maven.apache.org/plugins/maven-dependency-plugin/get-mojo.html), `dependency:get` accepts:

```text
groupId:artifactId:version[:packaging[:classifier]]
```

For the example library:

```bash
# .m2-verify must be fresh / free of pre-cached artifacts.
mvn -s ./settings-verify.xml -U \
  -Dmaven.repo.local=./.m2-verify \
  org.apache.maven.plugins:maven-dependency-plugin:3.11.0:get \
  -Dartifact=com.acme.billing:invoice-client:2.7.4:jar \
  -Dtransitive=false

mvn -s ./settings-verify.xml -U \
  -Dmaven.repo.local=./.m2-verify \
  org.apache.maven.plugins:maven-dependency-plugin:3.11.0:get \
  -Dartifact=com.acme.billing:invoice-client:2.7.4:pom \
  -Dtransitive=false

mvn -s ./settings-verify.xml -U \
  -Dmaven.repo.local=./.m2-verify \
  org.apache.maven.plugins:maven-dependency-plugin:3.11.0:get \
  -Dartifact=com.acme.billing:invoice-client:2.7.4:jar:sources \
  -Dtransitive=false

mvn -s ./settings-verify.xml -U \
  -Dmaven.repo.local=./.m2-verify \
  org.apache.maven.plugins:maven-dependency-plugin:3.11.0:get \
  -Dartifact=com.acme.billing:invoice-client:2.7.4:jar:javadoc \
  -Dtransitive=false
```

**Why use a fresh local repository?** If `~/.m2/repository` already holds cached artifacts, Maven can succeed without ever contacting Nexus. `-U` helps force metadata update checks—especially for SNAPSHOTs—yet does not replace using a clean cache when proving a fresh download.

When the plugin itself is not cached, Maven also resolves the Dependency Plugin and its dependencies; failures there are distinct from missing `invoice-client`. Pin an organization-approved plugin version and inspect URL logs to confirm traffic passes through the Nexus Group.

`-Dtransitive=false` downloads only the specified file. For comprehensive verification, run a **real consumer module** declaring the normal dependency:

```xml
<dependency>
  <groupId>com.acme.billing</groupId>
  <artifactId>invoice-client</artifactId>
  <version>2.7.4</version>
</dependency>
```

Run `mvn -s ./settings-verify.xml test` in a consumer whose code imports a public class. This catches missing/broken transitive dependencies in the POM, inaccessible parent/BOM repositories, and API/bytecode issues missed by `jar tf`.

### 12.2. Checking discrepancies between Hosted and Group

If Maven via Group returns `404` while direct Hosted GET succeeds:

- Verify the Group includes the right **Hosted repo**, and no earlier member contains the same GAV with different bytes.
- Verify the read-only account has permissions on the **Group path**; Group access rights do not automatically mirror direct Hosted access.
- Check mirror settings, endpoints, and local caches.
- Check proxy/upstream errors or negative caching if the Group contains Proxy members.

**Never switch to the `admin` user as a workaround during testing**: doing so hides consumer permission errors.

## 13. SNAPSHOT Specifics: baseVersion, Metadata, and Timestamps

For `invoice-client:2.8.0-SNAPSHOT`, Maven may store files under a timestamped version:

```text
com/acme/billing/invoice-client/2.8.0-SNAPSHOT/
├── maven-metadata.xml
├── invoice-client-2.8.0-20261130.040512-3.pom
├── invoice-client-2.8.0-20261130.040512-3.jar
├── invoice-client-2.8.0-20261130.040512-3-sources.jar
└── invoice-client-2.8.0-20261130.040512-3-javadoc.jar
```

The timestamp is illustrative only. `baseVersion` is `2.8.0-SNAPSHOT`; `resolvedVersion` may be `2.8.0-20261130.040512-3`. Maven reads `maven-metadata.xml` to locate snapshot files instead of guessing the newest file by sorting filenames:

```xml
<versioning>
  <snapshot>
    <timestamp>20261130.040512</timestamp>
    <buildNumber>3</buildNumber>
  </snapshot>
  <snapshotVersions>
    <snapshotVersion>
      <extension>jar</extension>
      <value>2.8.0-20261130.040512-3</value>
    </snapshotVersion>
    <snapshotVersion>
      <classifier>sources</classifier>
      <extension>jar</extension>
      <value>2.8.0-20261130.040512-3</value>
    </snapshotVersion>
  </snapshotVersions>
</versioning>
```

This XML is a partial example; entries for POM and Javadoc may also appear. SNAPSHOT verification steps:

1. Select the **snapshots Hosted** repo and logical version `2.8.0-SNAPSHOT`.
2. Read `maven-metadata.xml`, capturing the snapshot value for each **classifier + extension**.
3. Confirm timestamped files actually exist, download cleanly, and match the **CI build ID** checksums.
4. Use a fresh Maven local cache with approved update policy to confirm which snapshot build consumers resolve.
5. Cross-check retention/cleanup: snapshots may be purged after a set window per policy.

For SNAPSHOTs, logging only `2.8.0-SNAPSHOT` is insufficient for reproducibility; record timestamp, build number, repository, checksum, and job ID. For releases needing immutability, prefer fixed versions and overwrite controls.

## 14. Post-Publish Troubleshooting

| Symptom | What to investigate | Remediation |
|---|---|---|
| BUILD SUCCESS yet missing `-sources.jar` | Source Plugin didn't run or attach; profile inactive | Check effective POM and source packaging logs; fix producer before publishing |
| Missing `-javadoc.jar` | Javadoc Plugin didn't run, was skipped, or hit doclint/JDK error | Check plugin, version, and logs; generate/attach before deploy |
| POM present without JAR | Valid `packaging=pom` or main JAR wasn't built | Check packaging; do not require JAR for BOMs/parents |
| JAR exists yet POM fails dependency resolution | Minimal generated POM, wrong dependencies/parent/BOM | Inspect published POM and consumer build |
| GAV appears in UI yet classifier 404s | Component exists, classifier asset absent | Open asset list or query REST Search Assets |
| Hosted has all files, Group missing them | Missing member, wrong URL, permissions, or metadata/cache | Inspect Group config and test with read user |
| GET downloads `.jar` yet `jar tf` fails | Corrupt archive or HTML error saved as JAR | Check checksum/status/content, halt promotion |
| SHA-256 differs from CI build | Wrong version/classifier, release redeploy, Group member collision | Compare manifest, Hosted/Group, and deploy history |
| CI/consumer receives `401` | Unauthenticated, expired token, or wrong realm | Verify credentials/`server id` and auth policy |
| CI/consumer receives `403` | Missing read/add/edit permission | Inspect role on exact repository; don't grant blanket rights |
| Maven works on dev laptop, fails in CI | Dev uses local cache or different mirror | Run with clean cache, check effective settings and URLs |
| SNAPSHOT pulls stale build | `maven-metadata.xml`/cache/update policy | Compare `snapshotVersions`, `-U`, and Group/proxy metadata |
| Search API returns only two files | Incomplete pagination or overly broad/wrong version query | Follow `continuationToken` and filter by GAV/Repository |
| Release blocks backfilling Javadoc | Hosted uses anti-redeploy deployment policy | Follow hotfix release workflow, typically cutting a new version |
| Files disappear after some time | Misconfigured or premature cleanup/retention policy | Review policies, tasks, and release protection goals |

Troubleshooting records should capture **Nexus version, repository name/type, GAVCE, URL, HTTP status, Maven/plugin versions, checksums, and CI timestamps**. Mask `Authorization` headers, cookies, tokens, passwords, and credential file contents before sharing logs.

## 15. Adding a Verification Gate Before Further Release Stages

A practical release gate runs **after CI publish** and **before production promotion/deployment**:

```mermaid
flowchart TD
    A["CI deploys to Hosted"] --> B["Verify GAV / target repository / build logs"]
    B --> C["Search Assets: POM, JAR, sources, Javadoc"]
    C --> D["HTTP GET + match SHA-256 against build manifest"]
    D --> E["jar tf / validate POM XML and Javadoc HTML"]
    E --> F["Maven consumer resolves via Group"]
    F --> G{"All criteria pass?"}
    G -->|Yes| H["PASS: archive evidence, allow promotion"]
    G -->|No| I["FAIL: halt promotion, investigate"]
```

| Step | PASS condition | On FAIL |
|---|---|---|
| Publish | CI targeted right GAV and Hosted, deploy succeeded | Halt release advancement |
| Asset inventory | All required files present per packaging/policy | Report exact missing assets rather than generic error |
| Integrity | HTTP GET succeeds and SHA-256 matches manifest | Halt, inspect files/repository |
| POM / JAR | Valid POM, readable JAR, expected API present | Return error to producer |
| Sources / Javadoc | Right classifiers, valid content, no leaked secrets | Fix plugin or documentation content |
| Consumer | Maven resolves via Group using read-only role and fresh local cache | Inspect permissions, metadata, members |
| SNAPSHOT | All files present for selected timestamp/build | Inspect metadata and publish completeness |
| Record | Save build ID, Git commit, GAVCE, digests, results | Release not yet cleared for promotion |

The gate needs only **read** access: querying Search API, downloading, and resolving dependencies. Never let a verification gate assume admin rights, delete assets, purge global caches, or overwrite releases during verification. If deployment policy blocks redeploys on an incomplete release, the release team must cut a **new version** or execute a controlled remediation procedure.

For multi-module projects, check **each module** according to its own packaging. Success on a parent aggregator does not prove child modules published all attached files.

## 16. Hands-On Lab: Auditing a payment-sdk Release

**Scenario:** the DevOps team just published `com.acme.payments:payment-sdk:4.6.1` to `maven-releases`; developers consume via `maven-public`. Policy mandates that the POM, main JAR, sources, and Javadoc are all required. Account `ci-publish` has write access to Hosted, and `ci-read` has read access to Group.

### Task A — Determine expected files

Write all four full paths for this GAV under the Maven layout; identify classifiers and extensions. Explain why `payment-sdk-4.6.1-javadoc.jar` still belongs to **version `4.6.1`**, not version `4.6.1-javadoc`.

### Task B — Verify in Hosted

1. Record the Nexus build number, Hosted URL, and CI job ID/commit.
2. Query `GET /service/rest/v1/search/assets` with `repository=maven-releases`, `group=com.acme.payments`, `name=payment-sdk`, `version=4.6.1`.
3. Fetch all Search pages, recording asset list, sizes, and checksums.
4. Download all required files with a read-only user; match SHA-256 against the pre-upload CI manifest.
5. Inspect the POM; run `jar tf` on the main JAR, sources, and Javadoc, capturing evidence of key classes/sources/HTML files.

### Task C — Verify in Group

1. Configure Maven settings pointing to Group `maven-public`.
2. Using a fresh local repository, resolve `:jar`, `:pom`, `:jar:sources`, and `:jar:javadoc` in turn.
3. Confirm logs show Maven hitting the Nexus Group rather than pulling from a stale cache or another repo.
4. Run a consumer test calling a public SDK class to verify transitive dependencies.
5. Check permissions: an unauthorized account cannot download restricted assets, whereas `ci-read` succeeds.

### Task D — Troubleshoot a real failure

Suppose POM, JAR, and sources PASS, yet Javadoc returns 404 through the Group:

1. Check whether Javadoc exists in **Hosted**.
2. If missing in Hosted, inspect the producer's `maven-javadoc-plugin` and attach/deploy phases.
3. If present in Hosted, inspect Group members, read permissions, mirror URL, and metadata/cache.
4. Because policy mandates Javadoc, **do not mark PASS**; handle per deployment policy and bugfix release procedures.

### Suggested answer for Task A

| Asset | Repository path | Classifier / extension |
|---|---|---|
| POM | `com/acme/payments/payment-sdk/4.6.1/payment-sdk-4.6.1.pom` | None / `pom` |
| Main JAR | `com/acme/payments/payment-sdk/4.6.1/payment-sdk-4.6.1.jar` | None / `jar` |
| Sources | `com/acme/payments/payment-sdk/4.6.1/payment-sdk-4.6.1-sources.jar` | `sources` / `jar` |
| Javadoc | `com/acme/payments/payment-sdk/4.6.1/payment-sdk-4.6.1-javadoc.jar` | `javadoc` / `jar` |

**Passing criteria:** the learner identifies the full GAVCE set, verifies both Hosted and Group, matches bytes against the manifest, diagnoses whether missing sources/Javadoc stem from the publisher vs. permissions/caching, and issues an evidence-backed PASS/FAIL decision.

## 17. Post-Publish Verification Report Template

| Field | Example value / how to record |
|---|---|
| Environment | `staging` / `production` |
| Nexus version/edition | Exact build number and edition |
| Coordinates | `com.acme.billing:invoice-client:2.7.4` |
| Publish repository | `maven-releases`, type Hosted |
| Consume repository | `maven-public`, type Group |
| CI job/commit | Job ID, Git SHA, publish timestamp |
| Packaging & required files | `jar`; POM, main JAR, sources, Javadoc |
| POM | FOUND / VALID / SHA256_MATCH / FAIL |
| Main JAR | FOUND / ARCHIVE_VALID / SHA256_MATCH / FAIL |
| Sources JAR | FOUND / CONTENT_VALID / SHA256_MATCH / FAIL |
| Javadoc JAR | FOUND / HTML_VALID / SHA256_MATCH / FAIL |
| Maven resolution via Group | PASS / FAIL, credential-redacted logs |
| SNAPSHOT metadata | N/A for releases or timestamp/buildNumber if SNAPSHOT |
| Retention / immutability | Active policies, blob store, release protection window |
| Verifier / date | Owner, timestamp, ticket |
| Verdict | PASS / FAIL / NEEDS_VERIFICATION and root cause |

### Acceptance checklist

- [ ] Exact GAV, packaging, and required classifiers/extensions are known.
- [ ] CI deployed to the right Hosted release/snapshot repo with confirming logs.
- [ ] Checked **every asset** in UI/Search API, paging through any continuation tokens.
- [ ] POM is valid, metadata accurate, and dependency graph resolves via a Maven consumer.
- [ ] Main JAR opens cleanly and contains key classes/resources per release contract.
- [ ] Sources JAR has expected contents and no leaked secrets, if policy requires it.
- [ ] Javadoc JAR has required HTML/API pages, if policy requires it.
- [ ] SHA-256 hashes downloaded from Nexus match the build manifest of the **exact CI job**.
- [ ] Consumer uses a fresh local repo to resolve via **Group** with a read-only role.
- [ ] For SNAPSHOTs, recorded resolved timestamp and matching `maven-metadata.xml`.
- [ ] Release immutability, cleanup, backup, and access control policies reviewed.
- [ ] Report archives complete URLs, GAVCE, digests, build IDs, and results with zero secrets.

## 18. Official References

1. [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): Maven coordinates and repository organization.
2. [Sonatype — How Components Are Defined](https://help.sonatype.com/en/nexus-repository-component-definitions.html): one Maven component can span multiple assets under the same GAV.
3. [Sonatype — Search API](https://help.sonatype.com/en/search-api.html): `GET /service/rest/v1/search/assets`, checksums, URLs, and pagination.
4. [Sonatype — API Reference](https://help.sonatype.com/en/api-reference.html): version-specific Swagger and schemas.
5. [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html): Hosted, Proxy, Group, release/snapshot.
6. [Apache Maven — Repository Layout](https://maven.apache.org/repository/layout.html): Maven paths, SNAPSHOTs, and metadata.
7. [Apache Maven Source Plugin — jar-no-fork](https://maven.apache.org/plugins/maven-source-plugin/jar-no-fork-mojo.html): generating and attaching sources.
8. [Apache Maven Javadoc Plugin — jar](https://maven.apache.org/plugins/maven-javadoc-plugin/jar-mojo.html): generating and attaching Javadoc.
9. [Apache Maven Dependency Plugin — get](https://maven.apache.org/plugins/maven-dependency-plugin/get-mojo.html): checking GAV/classifiers via Maven client.
10. [Apache Maven Deploy Plugin — sources and Javadoc](https://maven.apache.org/plugins/maven-deploy-plugin/examples/deploying-sources-javadoc.html): deploying attached archives when using `deploy-file`.

**Key takeaway:** A Maven release is verified once the **POM and main JAR**—along with **policy-mandated sources/Javadoc**—are present in Hosted, downloadable with valid content, match the CI-published checksums, and resolve cleanly for Maven consumers via Group. When failures arise, trace **producer → Hosted → Group → permissions/metadata → consumer** in order to pinpoint root causes rather than trusting `BUILD SUCCESS` alone.
