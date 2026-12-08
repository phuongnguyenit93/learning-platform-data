# Release Versioning Policy and Avoiding Overwriting Published Artifacts

When a Java library or application is published to an artifact repository, other modules can download and use it via coordinates such as `groupId:artifactId:version` in Maven or the equivalent dependency notation in Gradle. From that moment on, the version becomes part of the contract between producer and consumer. If the same coordinates are republished with different contents, consumers may receive different bytes even though their dependency declarations never changed. One machine with a cache may continue using the old file, while a fresh CI run downloads the overwritten file. This breaks build reproducibility, causes hard-to-explain errors, and destroys artifact traceability.

Therefore, a release policy must define how versions are named, when snapshot/development versions may be used, when a version becomes an immutable release, and how the repository must prevent overwriting published artifacts. Each release must tie to a specific source revision, build process, and defined set of artifacts. When bugs are discovered after publishing, teams should release a new version or apply a yank/quarantine process per repository policy; never silently swap contents under an old version.

## 1. Artifact Coordinates Identify a Release

A Java artifact is commonly identified by these components:

- `groupId`: group or namespace owning the artifact.
- `artifactId`: artifact/module name.
- `version`: artifact version.
- `packaging` or `extension`: file type, e.g., JAR, WAR, POM.
- `classifier`: supplementary variant, e.g., sources, javadoc, tests, or a platform variant.

Example Maven coordinates:

    com.example.platform:customer-client:2.4.1

For a regular JAR, the filename might be:

    customer-client-2.4.1.jar

Corresponding POM:

    customer-client-2.4.1.pom

In Gradle, consumers can declare:

    dependencies {
        implementation 'com.example.platform:customer-client:2.4.1'
    }

In Maven:

    <dependency>
        <groupId>com.example.platform</groupId>
        <artifactId>customer-client</artifactId>
        <version>2.4.1</version>
    </dependency>

Whenever the same coordinates are used, consumers expect to receive the exact same artifact contents. Therefore, a release version should represent exactly one published set of contents. Rebuilding from different source and overwriting those coordinates leaves dependency declarations unchanged while bytecode, resources, or metadata change underneath.

### 1.1. Identical Filenames Are Not Enough to Identify an Artifact

Two files both named `customer-client-2.4.1.jar` can have different contents. To uniquely identify an artifact, combine coordinates with checksums, repository origin, and build metadata. In a release workflow, record:

- Full coordinates and classifier/extension.
- Source commit or tag that built the artifact.
- Build run ID and toolchain.
- SHA-256 of each published file.
- Target repository and publish timestamp.
- Signatures/provenance if used by the organization.

### 1.2. All Files in a Release Must Be Consistent

A release usually comprises multiple related files: binary JAR, POM/module metadata, sources JAR, Javadoc JAR, checksums, and signatures. Do not swap one file in the set without controlling the others. For instance, replacing the JAR while leaving the old POM can cause the dependency graph or metadata to mismatch the new binary.

With Gradle Module Metadata, additional variant and dependency information may be published alongside the POM. Immutability policy must apply to the entire set of contents at those coordinates/version, not just the main JAR file.

## 2. Why Must Published Release Contents Never Be Replaced?

Suppose two CI jobs both publish `com.example:payments:3.1.0`. The first job produces a file with SHA-256 `aaa...`; the second job runs on a different commit and overwrites it with a file having SHA-256 `bbb...`.

~~~mermaid
flowchart TD
    A["Consumer A resolves payments:3.1.0"] --> B["Receives JAR content X"]
    C["Producer republishes payments:3.1.0"] --> D["Repository overwrites with content Y"]
    E["Consumer B resolves payments:3.1.0"] --> F["Receives JAR content Y"]
    B --> G["Same coordinates, different bytes"]
    F --> G
~~~

Common consequences:

- **Non-reproducible builds:** the same source and dependency declarations yield different results depending on resolution time.
- **Inconsistent caches:** machines with caches retain old artifacts; fresh-cache machines download new artifacts.
- **Hard incident investigation:** logs record only the version, which is insufficient to identify the actual binary that ran.
- **Checksum/signature mismatches:** previously recorded checksums or signatures may no longer match the new file.
- **Supply chain risk:** someone with repository write access could swap contents of an already-trusted release.
- **Cascading impact:** multiple applications using the same version may exhibit different behaviors without any change to dependency declarations.
- **Difficult rollbacks:** the team no longer has stable coordinates to reference the old contents.

Immutable releases give versions lasting meaning: whenever consumers declare `3.1.0`, they always receive the exact same approved artifact.

## 3. Versioning Policies

Versioning is the naming rule for releases that communicates the degree of change. Policy must match product type, public API, how consumers upgrade, and release workflow.

### 3.1. Semantic Versioning

Semantic Versioning (SemVer) uses the form:

    MAJOR.MINOR.PATCH

Example: `2.4.1`.

- **MAJOR:** backward-incompatible changes in public API or published contract.
- **MINOR:** backward-compatible feature additions.
- **PATCH:** backward-compatible bug fixes without intentionally breaking the contract.

For Java libraries, changes to evaluate include public classes/methods, constructors, visibility, parameter/return types, exception behavior, serialization formats, annotation contracts, and dependencies exposed through public APIs.

SemVer works well when teams clearly define public APIs and commit to compatibility. If the artifact is an internal deployed application, schema/data migrations or deployment contracts may matter more than Java signatures; teams must document matching versioning rules.

### 3.2. Pre-release Versions

SemVer permits pre-release labels after a hyphen:

    2.5.0-alpha.1
    2.5.0-beta.2
    2.5.0-rc.1

Alpha/beta/rc builds indicate non-final, pre-release status. They can be used to test with consumers prior to issuing an official version.

Under SemVer rules, pre-releases have lower precedence than the corresponding release version. For example, `2.5.0-rc.1` precedes `2.5.0`. Actual version comparison depends on package manager/repository rules, so do not assume every tool treats all version strings identically to SemVer.

### 3.3. Build Metadata

SemVer permits build metadata after a plus sign, e.g., `2.5.0+build.184`. This metadata does not affect precedence under SemVer. However, Maven version comparison and repository version normalization have their own rules. Before putting strings with `+` into artifact coordinates, confirm compatibility with Maven, Gradle, and your repository manager. For CI builds needing unique versions, a pre-release identifier like `2.5.0-dev.184` or an internal version following organizational convention is often easier to control.

### 3.4. Calendar or Build-Number Versions

Some products use Calendar Versioning (CalVer), such as `2026.11.0`, or internal versions combining build numbers/commits. This fits frequently released applications or products not committing to SemVer.

What matters is publishing clear rules:

- Which components represent year/month or release train?
- Which versions are considered compatible?
- How are hotfixes named?
- How do experimental builds differ from stable releases?
- Do versions increase monotonically?

Do not arbitrarily switch versioning schemes between releases because consumers and dependency tools must understand upgrade ordering.

## 4. Release Versions and Snapshot/Development Versions

A common policy separates mutable development versions from immutable release versions.

| Version type | Example | Typical characteristics |
|---|---|---|
| Development/Snapshot | `2.5.0-SNAPSHOT` | Can be updated inside the snapshot repository |
| Alpha/Beta/RC | `2.5.0-rc.1` | Distinct pre-release build; should have unique coordinates |
| Release | `2.5.0` | Immutable once published |
| Hotfix | `2.5.1` | New release fixing bugs from a prior version |

### 4.1. Maven SNAPSHOT

In Maven, a version ending with `-SNAPSHOT` indicates a development version. Maven repositories can store snapshots using timestamped/build-number filenames and metadata indicating the latest snapshot.

Consumer declares:

    <dependency>
        <groupId>com.example.platform</groupId>
        <artifactId>customer-client</artifactId>
        <version>2.5.0-SNAPSHOT</version>
    </dependency>

Maven can resolve newer snapshots according to repository metadata and update policies. Because snapshots can change, two builds at different times may receive different binaries even when the consumer POM has not changed.

Snapshots suit active integration across unreleased modules. Do not use mutable snapshots as foundational dependencies for reproducible production releases.

### 4.2. Gradle Development Versions

Gradle does not mandate the `-SNAPSHOT` suffix, though many repositories and teams adopt the same convention. Pre-release versions or dedicated versions can be used for experimental builds. With dependencies marked as changing modules or dynamic versions, Gradle may need to re-check metadata per cache policies.

Example:

    dependencies {
        implementation 'com.example.platform:customer-client:2.5.0-SNAPSHOT'
    }

When using mutable versions, understand changing semantics, cache TTL, and repository metadata policies. Do not mistake appending `SNAPSHOT` for a guarantee that every resolution immediately fetches fresh content.

### 4.3. Snapshot Repositories and Release Repositories

Separate repositories—or at least separate policies—for snapshots and releases:

- Snapshot repositories allow updating development versions per policy.
- Release repositories reject redeployment of existing coordinates/versions.
- Production consumers resolve only release repositories by policy.
- Development consumers can add snapshot repositories when needed.

Separating repositories prevents accidentally publishing snapshots into stable release storage and allows applying different retention rules.

### 4.4. Do Not Reuse One Release Version Across Multiple Commits

If `2.5.0` was published from commit A, commit B must not overwrite `2.5.0`. If commit B contains a bug fix that needs releasing, create `2.5.1` (or a new version per policy). This keeps release history unambiguous.

## 5. Immutability Rules in Artifact Repositories

Versioning policies work effectively only when the repository manager enforces write rules. Build scripts can check versions, but artifact storage must reject release redeployment operations.

### 5.1. Disable Redeploy for Release Repositories

Repository managers typically offer equivalent settings:

- Release repository: disallow redeploy/redeployment.
- Snapshot repository: allow snapshot updates per policy.
- Staging repository: accept release candidates prior to promotion.

Exact option names vary by product, yet the goal is the same: once release coordinates are published, they cannot be overwritten with another file.

### 5.2. Do Not Delete and Republish the Same Version to Fix a Bug

Deleting an old artifact and re-uploading the same version still breaks immutability. Consumers may already have cached the old file, mirrors may retain stale metadata, and prior checksums/signatures may still exist elsewhere.

When a release has a bug:

1. Preserve the published artifact for investigation and traceability.
2. Identify the buggy source/commit.
3. Fix the code or build configuration.
4. Bump the version per policy.
5. Re-run the release pipeline.
6. Publish the new release and announce migration/upgrade guidance.

If you need to prevent new consumers from downloading a flawed version, repositories may support quarantine, yanking, or download blocking per policy. That differs from swapping binaries under the same coordinates.

### 5.3. Publish Accounts Must Have Least Privilege

Regular developers do not need write access to release repositories. Permissions can be partitioned:

- Developer: read releases and snapshots; write snapshots if allowed.
- Trusted CI branches: write snapshots or pre-releases.
- Release pipeline: publish/promote releases after passing gates.
- Repository administrator: manage policies, retention, and permissions.

Publish credentials must never be granted to arbitrary pull requests or jobs executing untrusted code.

### 5.4. Audit Logs and Retention

Repository managers should record who published, when, from which pipeline, and to which repository. Audit logs help investigate anomalous checksums or unauthorized publish operations.

Do not delete older released artifacts merely because newer versions exist. Consumers may still depend on older versions, need to roll back, or need to reproduce historical builds. Retention must align with organizational archival and legal policies.

## 6. Configuring Maven to Separate Snapshots and Releases

A Maven POM can declare target repositories for releases and snapshots in `distributionManagement`.

~~~xml
<distributionManagement>
    <repository>
        <id>internal-releases</id>
        <url>https://repo.example.com/maven-releases/</url>
    </repository>
    <snapshotRepository>
        <id>internal-snapshots</id>
        <url>https://repo.example.com/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
~~~

Each `id` must match a server entry in Maven settings of the publishing environment:

~~~xml
<settings>
    <servers>
        <server>
            <id>internal-releases</id>
            <username>USERNAME_INJECTED_BY_CI</username>
            <password>SECRET_INJECTED_BY_CI</password>
        </server>
        <server>
            <id>internal-snapshots</id>
            <username>USERNAME_INJECTED_BY_CI</username>
            <password>SECRET_INJECTED_BY_CI</password>
        </server>
    </servers>
</settings>
~~~

The username/password values in this example are placeholders; CI should generate/supply the settings file from a secret store or use platform credential mechanisms. Never commit files containing real tokens to repositories.

### 6.1. Maven Selects Repository Based on Version

For `2.5.0-SNAPSHOT`, Maven deploys to `snapshotRepository`. For a release version like `2.5.0`, Maven deploys to `repository`. The repository manager must still enforce its own redeploy policy; `distributionManagement` only selects the target, and does not itself enforce artifact immutability.

### 6.2. Pin Maven Plugin Versions

Release processes should pin versions of Maven Deploy Plugin, Compiler Plugin, Release Plugin, and plugins generating metadata/packages. If plugin versions drift silently, identical source may be published with different packaging or metadata.

Example plugin version declaration:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-deploy-plugin</artifactId>
            <version>3.1.3</version>
        </plugin>
    </plugins>
</build>
~~~

The version here is an example. Projects should use versions tested with their Maven/JDK and manage them centrally in a parent POM or `pluginManagement`.

### 6.3. Do Not Deploy Releases from Every Pull Request

Pull requests should normally run verify/test checks and optionally publish snapshots or temporary artifacts to a separate repository. Release repositories should be written to only by release pipelines under explicit conditions, such as a valid tag, protected branch, passing required checks, and granted publish permissions.

## 7. Configuring Gradle for Controlled Version Publishing

Gradle `maven-publish` builds a publication from the Java component and sends artifacts to a Maven repository. Project `version` forms part of the coordinates.

Example:

~~~groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.example.platform'
version = providers.gradleProperty('releaseVersion')
    .orElse('2.5.0-SNAPSHOT')
    .get()

publishing {
    publications {
        library(MavenPublication) {
            from components.java
        }
    }
    repositories {
        maven {
            name = 'internal'
            url = uri(
                version.toString().endsWith('-SNAPSHOT')
                    ? 'https://repo.example.com/maven-snapshots/'
                    : 'https://repo.example.com/maven-releases/'
            )
            credentials {
                username = System.getenv('REPO_USER')
                password = System.getenv('REPO_TOKEN')
            }
        }
    }
}
~~~

This is an example configuring URL selection by version convention. In real builds, obtain `releaseVersion` from a verified pipeline/tag, keep release/snapshot URLs clearly separated, and never place credentials in source. The repository manager must reject release version redeployment even if a build script accidentally picks or alters the version.

Publish:

~~~bash
# Publish snapshot using the default version in the example
./gradlew publish

# Publish version passed in by pipeline
./gradlew publish -PreleaseVersion=2.5.0
~~~

The `publish` command has side effects on the repository. Run it only in authorized jobs under proper conditions. Before publishing, the pipeline should confirm the version does not yet exist, or rely on the repository rejecting duplicates.

### 7.1. Separate Project Version from Experimental Build Versions

Do not let every local build automatically default to an official release version. Use `SNAPSHOT`, pre-release identifiers, or distinct build numbers for experimental artifacts. Release pipelines derive the version from a verified tag and check that those coordinates have not already been used.

### 7.2. Multi-Module Versioning

In multi-project builds, modules can share a single version or have independent versions. When releasing a unified product/BOM, version alignment helps consumers know which modules belong to a release. If modules have independent lifecycles, they may be versioned separately while managing dependency compatibility clearly.

Never publish two different binaries under the same module/version coordinates simply because they were built from two different branches.

## 8. Release Workflow from Source Revision to Repository

A trustworthy release should follow a traceable sequence of steps:

~~~mermaid
flowchart TD
    A["Select commit and create release tag"] --> B["Verify version and working tree"]
    B --> C["Clean build with pinned Wrapper/toolchain"]
    C --> D["Compile, test, and quality gates"]
    D --> E["Create candidate artifacts"]
    E --> F["Verify coordinates are unreleased"]
    F --> G["Publish to staging"]
    G --> H["Inspect POM, metadata, checksums, and signatures"]
    H --> I{"Approved?"}
    I -->|No| J["Drop staging candidate and fix version/source"]
    I -->|Yes| K["Promote to release repository"]
    K --> L["Record provenance and announce release"]
~~~

### 8.1. Selecting the Source Revision

Releases must be tied to a specific commit/tag. Use protected tags or explicit release-branch workflows. Avoid publishing from a working tree containing uncommitted changes.

### 8.2. Verifying the Version

The pipeline must verify that the version obeys product policy, matches the release tag or release metadata, is not a snapshot version when publishing to a release repository, has unused coordinates/version, and maintains proper version alignment across related modules/BOMs.

### 8.3. Building and Verifying

Run clean verification with pinned Wrapper/JDK/plugins. This includes compilation, required unit/integration tests, static analysis, coverage, and security checks per release policy.

### 8.4. Staging Repositories

Staging lets you publish candidates before broad release. Teams can inspect contents, metadata, dependency graphs, and signatures. Once requirements pass, the staging repository is promoted or released per repository manager mechanics.

Staging prevents consumers from seeing a half-published release while multiple files are being uploaded. If publishing fails midway, close/drop the staging candidate and recreate it properly without touching published releases.

### 8.5. Publish/Promote Once

Once a candidate is approved, promote it to the release repository. The release repository should reject redeployment. If a pipeline retries after a successful publish whose response timed out, the retry step must check coordinates and checksums before retrying; do not assume a second upload is safe.

## 9. Release Tag, Version, and Artifact Must Match

A common convention is Git tag `v2.5.0` corresponding to artifact version `2.5.0`. The `v` prefix is a Git tag convention and does not necessarily appear in Maven/Gradle coordinates.

Example:

    Git tag: v2.5.0
    Maven version: 2.5.0
    Artifact: com.example.platform:customer-client:2.5.0

The pipeline can derive the version from the tag, strip the configured prefix, and pass it into the build. Verify that the tag is valid and points to a commit authorized for release.

### 9.1. Do Not Maintain Versions Independently in Multiple Places

If the version lives in `gradle.properties`, `pom.xml`, release tags, Docker tags, and manifests and each is updated manually, they can drift out of sync. Choose a single authoritative version source and derive or validate the remaining values from it.

### 9.2. Immutable Tags

Release tags should be protected and never moved to another commit. If tag `v2.5.0` has already been used to publish, do not force-update the tag to point elsewhere. If a release fix is needed, create a new tag/version per policy.

### 9.3. Container Image Versions

Container images typically carry version tags and digests. Tags can be updated if the registry allows; digests uniquely identify image contents. Release workflows should record digests and deploy by digest when exact verified images are required.

## 10. Checksums, Signatures, and Provenance

Repository immutability keeps coordinates stable. Checksums, signatures, and provenance add content and origin verification.

### 10.1. Checksums

SHA-256 confirms a downloaded file matches recorded contents:

~~~bash
sha256sum customer-client-2.5.0.jar
~~~

On PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath 'customer-client-2.5.0.jar'
~~~

Checksums detect byte-level differences, though if a checksum is fetched from the same compromised source, it does not independently prove trusted origin.

### 10.2. Digital Signatures

Digital signatures allow consumers to verify that an artifact was signed by the identity holding the corresponding key and that contents were not altered after signing. Processes must protect private keys, manage key rotation, and publish public keys/fingerprints over trusted channels.

Do not store private signing keys in repositories or CI logs. Use a signing service or secret manager/HSM per organizational policy.

### 10.3. Provenance

Provenance describes which source revision, build definition/tool, environment, and identity produced the artifact. For releases, link the artifact digest with repository and commit SHA, release tag/version, CI workflow and run ID, key JDK/build tool/plugin versions, dependencies/SBOM if available, and the identity of the building pipeline.

Provenance assists investigation and build-chain verification. It does not replace repository immutability or signatures.

### 10.4. SBOM

A Software Bill of Materials lists dependencies/components inside a product. SBOMs help teams know which libraries a release includes for vulnerability or license evaluation. An SBOM must tie to the exact artifact digest/version; an SBOM from another commit cannot represent the published binary.

## 11. Version Conflicts and Dependency Resolution

When multiple modules require different versions of the same dependency, Gradle/Maven may pick a version via resolution rules. This should never be relied upon to mask overwritten release artifacts.

### 11.1. Gradle Dependency Constraints and Platforms

Gradle can use platforms/BOMs or constraints to align versions:

~~~groovy
dependencies {
    implementation platform('com.example.platform:platform-bom:2.5.0')
    implementation 'com.example.platform:customer-client'
}
~~~

A BOM manages a compatible set of versions. BOM versions must also be immutable. When releasing a new BOM, bump the BOM version instead of altering contents under a published version.

### 11.2. Maven `dependencyManagement`

Maven can manage versions centrally:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.platform</groupId>
            <artifactId>customer-client</artifactId>
            <version>2.5.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Consumers can declare dependencies without repeating versions. However, `dependencyManagement` only supplies default managed versions; modules still must declare the dependencies they actually use.

### 11.3. Avoid Dynamic Versions in Releases

Declarations such as `1.+`, `latest.release`, version ranges, or changing modules can resolve to different versions over time. They may be convenient during development, yet undermine release build reproducibility.

Release pipelines should resolve dependencies using pinned or locked versions, save dependency trees/SBOMs, and verify checksums. Do not rely on repositories happening to return the same version on every run.

## 12. Fixing Bugs After Release

If a bug is discovered after publishing, handling depends on severity and compatibility.

### 12.1. Releasing a Patch Version

For a backward-compatible fix, release a new patch version. Example:

    2.5.0  ->  2.5.1

Consumers intentionally upgrade their dependency. Release `2.5.0` keeps its original contents so systems already using it can reproduce builds.

### 12.2. Releasing a Minor/Major Version

If a backward-compatible API addition is needed, bump MINOR. If breaking the contract, bump MAJOR. Teams must provide migration notes and upgrade instructions for consumers.

### 12.3. Yanking, Quarantine, or Blocking Downloads

Repository managers or registries may support flagging faulty versions, hiding them from new resolution results, or blocking downloads. This reduces the chance of new consumers picking that version, though it does not remove artifacts from machines with existing caches or fix pinned dependency declarations.

Do not arbitrarily erase release history. Document the reason, impact scope, and replacement version.

### 12.4. Rollback

Rollback typically means redeploying a prior artifact version known to be stable, or reverting source changes and releasing a new version through the workflow. For libraries, consumers can pin back to an earlier version if compatible. For database schemas or stateful applications, rollbacks also require dedicated migration strategies.

## 13. Scenarios That Risk Unintended Artifact Overwrites

| Scenario | Risk | Control |
|---|---|---|
| CI retries publish after timeout | Unknown whether first attempt succeeded | Check coordinates/checksum before retrying |
| Two pipelines release the same version concurrently | Race condition and overwritten files | Single release job/lock and repository redeploy policy |
| Developer publishes from local machine | Artifact lacks provenance or comes from wrong commit | Restrict release publish permissions to CI |
| Version read from arbitrary environment variable | Multiple commits reuse the same version | Derive version from verified tag/release metadata |
| Snapshot consumed as a release | Dependency mutates over time | Separate snapshot/release repositories and policies |
| Delete release and re-upload | Inconsistent caches, mirrors, and checksums | Increment to a new version, preserve history |
| JAR and POM published out of sync | Metadata misdescribes binary | Staging, verify complete publication before promotion |
| Release tag moved | Source tag no longer matches artifact | Protect tags and record commit SHA |
| Repository allows redeploy | Same coordinates hold multiple payloads | Disable redeploy on release repositories |

## 14. Designing an Immutable CI Release Pipeline

A release pipeline should clearly separate verification and publishing:

1. Pull request: compile/test/quality checks; do not write to release repositories.
2. Main branch: integration verification, optionally publish snapshots/pre-releases.
3. Release tag: verify tag, version, and commit; run clean verification.
4. Candidate: create publication into staging repository.
5. Validation: verify artifact coordinates, POM/metadata, checksums, signatures, and SBOM.
6. Promotion: promote approved candidate to release repository.
7. Record: store release manifest, provenance, and checksums.
8. Notify: deliver release notes and new version to consumers.

### 14.1. Check Version Existence Before Publishing

Pipelines can query the repository manager or use its API to check coordinates/version. This serves as early detection. The repository manager must still block redeploy because two pipelines could check concurrently and both see the version absent.

### 14.2. Handling Incomplete Publishes

If uploading multiple files and one fails, consumers must not see a half-published release. Staging repositories or transaction/promotion mechanisms keep candidates hidden until every required file is present and verified.

If the backend lacks staging, implement sequential publishing, full-file verification, and restricted access until the publication is complete.

### 14.3. Retries Must Be Content-Idempotent

A publish step can time out after the server already received the file. On retry, the pipeline must determine whether the coordinates already exist, whether the repository checksum matches the freshly built artifact, whether the publication is complete or partial, and whether the repository policy rejects redeploy.

If the same version already exists with an identical checksum, the pipeline may treat the prior publish as succeeded per policy. If checksums differ, stop and investigate; do not force an overwrite.

## 15. Example Versioning Rules for a Java Library

Suppose the `customer-client` library has a public API and follows SemVer:

| Change | Previous Version | New Version |
|---|---:|---:|
| Fix null-handling bug, no API change | 2.5.0 | 2.5.1 |
| Add backward-compatible new method | 2.5.1 | 2.6.0 |
| Remove published public method | 2.6.0 | 3.0.0 |
| Change public parameter type | 2.6.0 | 3.0.0 |
| Pre-release candidate before release | 2.7.0 | 2.7.0-rc.1 |

These illustrate applying SemVer. For behavioral changes, serialization changes, transitive dependencies, or runtime requirements, evaluate actual compatibility rather than looking solely at Java signatures.

A release lifecycle may follow:

    main branch:
      2.7.0-SNAPSHOT

    release candidate:
      2.7.0-rc.1
      2.7.0-rc.2

    stable release:
      2.7.0

    post-release bug fix:
      2.7.1

Each pre-release has distinct coordinates and must not have its contents arbitrarily changed once published. If a new candidate is needed, increment the identifier such as `rc.2`.

## 16. Pre- and Post-Publish Checklists

Before publishing:

- Version complies with the artifact's versioning policy.
- Release tag points to the exact commit and has not moved.
- Working tree/build inputs are controlled.
- Wrapper, JDK, plugins, and dependencies are pinned per policy.
- Clean verification and required quality gates pass.
- Release coordinates are unused.
- Candidate artifacts are built once from verified source.
- POM/Gradle metadata, classifiers, and supplementary files are complete.
- Target repository is snapshot, staging, or release as intended.
- Job holds least-privilege publish permissions; secrets are never exposed.

After publishing:

- Artifact resolves from the repository at expected coordinates.
- Checksums in the repository match candidate files.
- Signatures/provenance/SBOM are stored if required by policy.
- Release manifest links the version to commit and CI run.
- Release repository rejects redeployment of the same version.
- Release notes cover changes, compatibility, and upgrade paths.
- Consumers receive the new version and migration instructions when needed.

## 17. Common Misconceptions

| Misconception | Reality |
|---|---|
| You can republish the same version for a minor bug fix | Same coordinates/version must represent identical contents; fixes need a new version |
| Snapshots and releases differ only by name | Snapshots can mutate per metadata/update policies; releases must be immutable |
| `distributionManagement` prevents redeployment | It chooses the target repository; the repository manager enforces redeploy policies |
| Deleting the old version and re-uploading is safe | Caches, mirrors, checksums, and existing consumers may hold old contents |
| Same JAR filename means same artifact | Checksums and metadata are required to confirm contents |
| SemVer fits every product | Versioning schemes must reflect the product's contract and lifecycle |
| Checksums alone prove origin | Checksums verify content; signatures/provenance verify identity and process |
| CI publish retries are always safe | Check coordinates and checksums first because the initial attempt may have succeeded |
| Release tags can be moved for hotfixes | Published release tags should be immutable; hotfixes use new tags/versions |
| Publish success means all publication files are complete | Inspect POM, metadata, classifiers, signatures, and staging/promotion |

A release versioning policy defines what each version means and how consumers upgrade. Release artifacts must be immutable: identical coordinates/versions must always represent identical contents. Snapshot or development versions can mutate inside dedicated repositories per update policies; release versions must be protected by disallowing redeployment in the repository manager. CI should release from verified commits/tags, run full verification, publish candidates to staging, verify checksums/metadata/signatures, and then promote. When bugs arise, publish a new version or apply quarantine/yanking per policy while retaining historical artifacts for traceability and rollback. That keeps builds reproducible, dependency resolution reliable, and every release clearly traceable to its source.
