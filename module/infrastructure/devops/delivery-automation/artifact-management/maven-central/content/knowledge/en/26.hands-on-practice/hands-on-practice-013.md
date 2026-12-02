# Self-Assessment Criteria for Metadata Accuracy, Consumability, and Traceability

A Maven Central release can build successfully yet still not be ready for users. The POM might declare wrong coordinates or lack metadata; the dependency graph might leave consumers missing classes at compile time or runtime; signatures might match the files yet belong to an unauthorized release key; and the release team might be unable to tell which commit, workflow, or deployment produced a JAR.

This hands-on exercise constructs a three-dimensional release self-assessment rubric:

1. **Metadata accuracy:** GAV coordinates, POM, license, developers, SCM, and files in the bundle accurately reflect the component.
2. **Consumability:** consumers can resolve dependencies, compile, and run using Maven or Gradle without undocumented custom configuration.
3. **Traceability:** every released file can be linked back to the source commit, build configuration, CI run, checksum, signature, and deployment on the Central Publisher Portal.

You will compile an evidence dossier, score a release candidate, and make a GO/NO-GO decision. The scores are an internal rubric used in this exercise, not a grading scale published by Sonatype. Mandatory Central requirements are always independent blocking gates: missing one mandatory requirement blocks the release, regardless of a high total score.

## 1. Objectives and Deliverables

After the exercise, you will be able to:

- Inspect the final POM instead of reading only build source files.
- Cross-check GAV against the namespace and release tag.
- Evaluate the dependency contract via independent Maven/Gradle consumers.
- Verify sources, Javadoc, checksums, and signatures per Central requirements.
- Link artifact digests to the source commit and CI run.
- Verify the deployment ID and publish state.
- Score with evidence and make an explainable GO/NO-GO decision.

**Deliverable package:**

1. Final POM of the release candidate.
2. File list inside the deployment bundle.
3. Metadata and dependency graph inspection results.
4. Consumer verification results.
5. Checksum/signature verification results.
6. Release evidence manifest recording GAV, commit, CI run, digests, and deployment ID.
7. Scorecard with points, evidence, open issues, and GO/NO-GO decision.

Do not award points based solely on verbal assurances such as “checked”, “green build”, or “Portal said success”. Every point must reference an auditable file, command output, log, digest, URL, or status.

## 2. Distinguishing Mandatory Requirements from Strengthening Recommendations

Maven Central has specific publication requirements. Additionally, organizations may set further requirements for consumer testing, SBOM, provenance, or release approvals.

| Item | Status | Required Evidence |
|---|---|---|
| POM has valid GAV, version not ending in `-SNAPSHOT` | Mandatory by Central | Final POM and authorized namespace |
| POM has `name`, `description`, `url`, `licenses`, `developers`, `scm` | Mandatory by Central | POM inside the bundle |
| Sources JAR and Javadoc JAR for components with packaging other than `pom` | Mandatory by Central | Corresponding files in the bundle |
| `.md5` and `.sha1` checksums for deployed files | Mandatory by Central | Checksum files and verification results |
| GPG/PGP `.asc` for each deployed file | Mandatory by Central | Signature files and verify output |
| Dependencies accurately declared in POM | Strongly recommended by Sonatype; essential for consumer contract | POM and dependency tree |
| Consumer tests in a clean environment | Operational recommendation | Maven/Gradle consumer logs |
| Source commit, CI run, toolchain, and artifact digests | Traceability recommendation | Release manifest and CI record |
| SBOM and SLSA/build provenance attestation | Strengthening evidence; does not replace Central requirements | Verifiable SBOM/attestation |
| Deployment ID and `PUBLISHED` state | Publication completion evidence | Portal/API record |

Sonatype states that the Central Publishing Maven Plugin does not automatically create all prerequisites for a valid bundle: the plugin creates checksums, yet the publisher must still configure sources, Javadoc, signatures, and mandatory POM fields. Therefore, `BUILD SUCCESS` or completing the plugin upload cannot replace bundle inspection. See [Sonatype Publishing Requirements](https://central.sonatype.org/publish/requirements/) and [Central Publishing Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/).

Exact notes on verification files per Central documentation:

- `.md5` and `.sha1` are mandatory checksums; `.sha256` and `.sha512` are supported but not required under the current requirements page.
- Each deployed file needs a GPG/PGP `.asc` signature.
- `.asc` files do not need checksums; checksum files do not need `.asc` signatures.
- Components with packaging other than `pom` require the main artifact, corresponding sources JAR, and Javadoc JAR.

## 3. Setting Up the Release Candidate for Evaluation

Use a hypothetical release candidate in this exercise:

| Property | Illustrative Value |
|---|---|
| `groupId` | `org.example.orders` |
| `artifactId` | `order-client` |
| `version` | `1.4.0` |
| GAV | `org.example.orders:order-client:1.4.0` |
| Git tag | `order-client-1.4.0` |
| Source repository | `https://github.com/example/order-client` |
| CI workflow | `release.yml` |
| Java toolchain | 17 |
| Build tool | Maven Wrapper |
| Central deployment | Record actual ID upon upload |

The values above are only for the exercise. When evaluating a real project, replace them with organization-verified data. Do not use `example.org`, fake emails, or illustrative repositories as metadata for a real release.

### 3.1. Preparing the Evidence Workspace

Create an inspection directory outside the source build, for example:

~~~text
release-review/
├── pom-final.xml
├── bundle-file-list.txt
├── dependency-tree.txt
├── consumer-maven.log
├── consumer-gradle.log
├── signature-verification.txt
├── checksums.txt
├── release-evidence.yml
└── scorecard.md
~~~

Do not place tokens, passwords, private signing keys, or Maven `settings.xml` containing credentials into this directory. You may store URLs to access-controlled logs, but never copy secrets into reports.

## 4. Gate A — Evaluating Coordinate and Metadata Accuracy

Start from the final packaged POM. If using Maven, generate the effective POM to inspect inheritance and property resolution:

~~~bash
./mvnw help:effective-pom -Doutput=target/effective-pom.xml
~~~

If using Gradle, generate the publication's POM:

~~~bash
./gradlew generatePomFileForMavenJavaPublication
~~~

Gradle Maven Publish Plugin generates the POM at `build/publications/<publication-name>/pom-default.xml` according to the publication name. Do not assume the source POM or `build.gradle.kts` represents the final published content; inspect the generated file and the POM inside the bundle.

### 4.1. Cross-Checking GAV and Namespace

Verify:

- `groupId` falls within a namespace verified and authorized for the publisher.
- `artifactId` accurately identifies the component, not confused with the project name or another module name.
- `version` matches the tag/release plan and does not end with `-SNAPSHOT`.
- `packaging` is declared when not using the default `jar`.
- GAV in the POM, filenames, and release manifest all match.
- Referenced parent POMs and BOMs can resolve from public repositories.

Example coordinate section:

~~~xml
<groupId>org.example.orders</groupId>
<artifactId>order-client</artifactId>
<version>1.4.0</version>
<packaging>jar</packaging>
~~~

Cross-check across three independent sources: the final POM, Git tag/commit, and deployment manifest. If any of the three uses a different version, halt evaluation to fix it before uploading.

### 4.2. Evaluating the Six Mandatory POM Fields

| Field | Self-Assessment Question | Failure Indicator |
|---|---|---|
| `name` | Does the name help users recognize the component? | Empty, generic, or accidentally copied from another module |
| `description` | Does the description match the artifact's public functionality? | Placeholder, inaccurate content, or unsubstantiated marketing |
| `url` | Does the URL point to an appropriate project info page? | Fake URL, wrong repository, or contains credentials |
| `licenses` | Does the license match the distributed component? | Picking a common license without approval |
| `developers` | Is maintainer info real and approved for publication? | Fake name/email or someone not responsible |
| `scm` | Do SCM connection and URL point to the right source repository? | Wrong repository, non-existent tag, or leaked token |

SCM should enable readers to understand where the source came from. The `tag` value should point to the tag/commit corresponding to the release if the project workflow uses tags. The SCM URL does not necessarily have to be public, but it must never contain authentication credentials.

### 4.3. Checking Metadata Consistency

Compare the POM against other information sources:

- License in the POM matches the organization-approved license and the license file in source.
- Project URL and SCM URL point to the same project.
- Developer/organization reflects the currently responsible team.
- Name and description match the artifact's functionality, not a generic description of the entire repository.
- `scm.tag` matches the tag used to build.
- All Maven properties have been interpolated to final values, with no unresolved variables remaining.

**Passing evidence:** save the final POM, recording the verified GAV, namespace, and commit/tag. If any field cannot be verified, mark `FAIL` or `NEEDS_REVIEW`; never fabricate data just to score points.

## 5. Gate B — Evaluating Deployment Bundle Completeness

List bundle contents before uploading. Example for a JAR library:

~~~text
order-client-1.4.0.pom
order-client-1.4.0.jar
order-client-1.4.0-sources.jar
order-client-1.4.0-javadoc.jar

order-client-1.4.0.pom.asc
order-client-1.4.0.jar.asc
order-client-1.4.0-sources.jar.asc
order-client-1.4.0-javadoc.jar.asc

order-client-1.4.0.pom.md5
order-client-1.4.0.pom.sha1
order-client-1.4.0.jar.md5
order-client-1.4.0.jar.sha1
order-client-1.4.0-sources.jar.md5
order-client-1.4.0-sources.jar.sha1
order-client-1.4.0-javadoc.jar.md5
order-client-1.4.0-javadoc.jar.sha1
~~~

This is an abbreviated list for the four main files. Actual bundles may include additional classifiers or artifacts; each deployed file must be checked against the corresponding checksum and signature requirements. Do not create signatures for checksum files or `.asc` files.

### 5.1. Checking Sources and Javadoc

- Sources JAR contains source matching the binary version.
- Javadoc JAR was generated from the same source revision.
- Did not accidentally package output from a previous version.
- Did not use placeholder JARs as a substitute for real documentation when accurate source/Javadoc can be provided.
- Files have classifiers and extensions matching the publication.

The goal is not merely having files with the right names. The files must have the right contents and the right version.

### 5.2. Checking Checksums

Checksums must match each file accurately. You can compute SHA-256 yourself to record in release evidence, even though that checksum is supplementary evidence beyond the mandatory `.md5`/`.sha1`.

Linux/macOS:

~~~bash
sha256sum target/central-staging/org/example/orders/order-client/1.4.0/*
~~~

PowerShell:

~~~powershell
Get-ChildItem -File target/central-staging/org/example/orders/order-client/1.4.0 |
  Get-FileHash -Algorithm SHA256
~~~

If the Central Publishing Maven Plugin uses default configuration, it generates checksums for files in the bundle. Even so, inspect the actual bundle to confirm no files are missing and checksums are not from a prior build.

### 5.3. Checking Signatures and Fingerprints

For each signed file, verify `.asc` accompanies the exact file:

~~~bash
gpg --verify order-client-1.4.0.jar.asc order-client-1.4.0.jar
gpg --verify order-client-1.4.0.pom.asc order-client-1.4.0.pom
~~~

Repeat for the sources JAR, Javadoc JAR, and every deployed file.

A `Good signature` message only proves the signature matches the public key GPG used. The evaluator must also compare the public key's fingerprint with the fingerprint published or confirmed by the project via a trusted channel. If the key is technically valid yet is not an authorized release key, the result is still NO-GO.

## 6. Gate C — Evaluating Consumability with Maven

A syntactically valid POM does not prove consumers can compile and run. Inspect the dependency contract.

### 6.1. Reading the Publisher's Dependency Tree

~~~bash
./mvnw dependency:tree -Dverbose
~~~

Evaluate:

- Dependencies exposed by the public API are on the compile classpath.
- Dependencies needed only at runtime are declared with the appropriate scope.
- Directly used dependencies do not implicitly rely on a transitive dependency.
- No dependency resolves only from an internal repository.
- Version mediation does not pick an incompatible version.
- `optional` and `exclusions` have clear reasons and documentation.

You can supplement with:

~~~bash
./mvnw dependency:analyze
~~~

Treat the result as a review signal, not an automated verdict. Reflection, service loaders, generated code, and frameworks can cause the analyzer to miss used dependencies.

### 6.2. Creating a Consumer Project Outside the Reactor

Consumer verification must live outside the publisher's multi-module reactor and declare only the public GAV:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.example.orders</groupId>
        <artifactId>order-client</artifactId>
        <version>1.4.0</version>
    </dependency>
</dependencies>
~~~

Do not manually add transitive dependencies to make the consumer test pass. If the consumer has to declare an extra library that the publication needs for its normal API, revisit the release candidate's POM.

If the version is not yet publicly published, test first using a staging/local repository containing the exact publication bundle. Once the Portal reaches `PUBLISHED`, re-run the consumer test from Maven Central using a fresh local repository.

### 6.3. Using a Clean Local Repository

Example running the consumer with a temporary Maven local repository:

~~~bash
./mvnw -f consumer-check/pom.xml \
  -Dmaven.repo.local=consumer-check/target/m2-repository \
  clean verify
~~~

A fresh local repository helps catch cases where a build only succeeds because artifacts were manually installed in `~/.m2/repository` or an old cache. Do not run `install:install-file` to manually copy the JAR into the clean repository before the test.

The consumer test must include:

- Compiling code using the public API.
- Running a smoke test exercising at least one flow needing runtime dependencies.
- Checking resolved versions in the dependency tree.
- No reliance on `mavenLocal()` or undocumented private repositories.

## 7. Gate D — Evaluating Consumability with Gradle

If the project claims to support Gradle consumers, verify both the publication and how Gradle resolves artifacts.

### 7.1. Inspecting POM and Gradle Module Metadata

Gradle Maven Publish Plugin generates a POM for each publication. Run:

~~~bash
./gradlew generatePomFileForMavenJavaPublication
~~~

Inspect `build/publications/mavenJava/pom-default.xml` and confirm GAV, dependencies, scopes, license, developers, and SCM.

If the publication has Gradle Module Metadata, also inspect the `.module` file. Gradle metadata can describe richer variants than a POM, but does not replace the POM for Maven consumers.

### 7.2. Checking Dependency Mapping

With Gradle Java Library Plugin:

| Configuration | Meaning for Consumers |
|---|---|
| `api` | Dependency appears in public API; required on compile contract |
| `implementation` | Internal dependency, still required for consumer runtime |
| `compileOnly` | Needed to compile the library, not propagated as a runtime dependency |
| `runtimeOnly` | Needed at runtime |
| `testImplementation` | Only serves the project's own tests |

Check dependency insight:

~~~bash
./gradlew dependencyInsight \
  --dependency jackson-databind \
  --configuration runtimeClasspath
~~~

Also run `dependencies` on the relevant configurations to inspect the overall graph. If the public API uses a type from a dependency without exporting that dependency properly, Maven or Gradle consumers may fail to compile.

### 7.3. Testing an Independent Gradle Consumer

Create a new Gradle project declaring only the release candidate's public dependency. Do not manually add implementation dependencies unless the library documentation instructs consumers to do so.

Run:

~~~bash
./gradlew clean build
~~~

If the release is already published, use the public Central repository and a fresh Gradle cache. If not yet published, use a staging/local Maven repository containing the exact bundle. Record the Gradle version, JDK, and dependency resolution results in the evidence manifest.

## 8. Gate E — Evaluating Source and Build Traceability

Traceability answers the question: **which source, which build, which inputs, and which deployment created this JAR file?**

POM SCM is only part of the evidence. The SCM URL and tag do not prove CI built the exact commit; you must link the source revision to the workflow run and artifact digests.

### 8.1. Identifying the Immutable Source Revision

Record:

- Source repository URL.
- Release tag.
- Full commit SHA the tag points to.
- Review/merge status of the commit.
- Who or what process is authorized to create the tag.
- Timestamp when the tag was created.

Example verification with Git:

~~~bash
git rev-parse HEAD
git rev-parse "refs/tags/order-client-1.4.0^{commit}"
git show --no-patch --format=fuller order-client-1.4.0
~~~

If the tag points to a different commit than the one CI built, halt the release. Do not rely on the tag name as sole proof because tags can be moved if the repository is unprotected.

### 8.2. Recording the Build Environment and CI Run

Release evidence must indicate:

- CI provider and workflow/job.
- Run ID or URL to the run.
- Source repository and commit SHA.
- JDK vendor/version.
- Maven/Gradle version and wrapper distribution.
- Build plugin versions.
- Profiles/flags affecting artifacts.
- Dependency lockfile or version catalog if used by the project.
- Test and package results.
- Verifiable runner or builder identity.

You do not need to put entire logs into a single file. You can store links to access-controlled logs and record the run ID in the manifest.

### 8.3. Linking Artifacts to Digests

Compute SHA-256 for each main file:

- Main JAR.
- POM.
- Sources JAR.
- Javadoc JAR.
- SBOM if present.
- Bundle ZIP if cross-checking the entire bundle.

A digest is the content fingerprint. If two files share the same name yet have different digests, they are not the same content. Never record only the version or filename in the release record.

Example on Linux/macOS:

~~~bash
sha256sum order-client-1.4.0.jar order-client-1.4.0.pom
~~~

On PowerShell:

~~~powershell
Get-FileHash order-client-1.4.0.jar -Algorithm SHA256
Get-FileHash order-client-1.4.0.pom -Algorithm SHA256
~~~

After uploading, when downloading artifacts from the public repository, recompute digests and compare against the digests of the reviewed files. This confirms the public files match the release record.

## 9. Supplementing with SBOM and Build Provenance

SBOM and provenance strengthen supply chain investigation, yet do not replace the POM, checksums, or GPG/PGP signatures required by Central.

### 9.1. SBOM Answers “What Components Are Inside?”

An SBOM describes the components and dependencies inside an artifact or product. Depending on tooling, an SBOM may use CycloneDX or SPDX format.

When self-assessing an SBOM:

- The SBOM binds to the exact version/GAV.
- The dependency list matches the resolved dependency graph.
- Direct/transitive dependencies can be identified.
- Contains no secrets or internal paths that should not be made public.
- Has digests or links clear enough to identify the artifact the SBOM describes.

An SBOM does not by itself prove who built the artifact or which source commit produced it.

### 9.2. Provenance Answers “How Was the Artifact Built?”

SLSA provenance is verifiable information linking an artifact back to its source, builder, and build process. Useful provenance binds the subject digest to the source repository/revision, build definition, builder identity, and key dependencies/materials.

Verify:

- Subject in the attestation has a digest matching the released JAR.
- Source URI and commit SHA match the release tag.
- Builder identity is a CI platform trusted by the organization.
- Build invocation ID matches the CI run.
- Build definition reflects the actual workflow/build config.
- The attestation can be verified with an appropriate tool.

Refer to [SLSA Provenance v1.2](https://slsa.dev/spec/v1.2/provenance). If using GitHub Actions, [Artifact Attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations) can produce evidence of where and how binaries were built. Attestation is a supplementary layer of evidence; it does not replace the publication's GPG/PGP `.asc`.

## 10. Connecting the Release into an Evidence Chain

A traceable release should form the chain:

~~~mermaid
flowchart LR
    A["Git tag + commit SHA"] --> B["CI workflow + run ID"]
    B --> C["Build inputs + toolchain"]
    C --> D["JAR / POM / sources / Javadoc"]
    D --> E["SHA-256 + GPG signature"]
    D --> F["SBOM / provenance attestation"]
    E --> G["Central deployment ID"]
    F --> G
    G --> H["PUBLISHED GAV"]
    H --> I["Consumer verification"]
~~~

Each arrow must have evidence. For example, a manifest recording only commit SHA and GAV without digests does not prove which JAR was built from that commit. A valid signature without a verified fingerprint also does not prove the right publisher key.

### 10.1. Release Evidence Manifest Template

Create `release-evidence.yml` and fill in real values:

~~~yaml
release:
  groupId: org.example.orders
  artifactId: order-client
  version: 1.4.0
  namespace: org.example

source:
  repository: https://github.com/example/order-client
  tag: order-client-1.4.0
  commit: FULL_GIT_COMMIT_SHA

build:
  ciProvider: GitHub Actions
  workflow: release.yml
  runId: CI_RUN_ID
  jdk: "17"
  maven: "MAVEN_WRAPPER_VERSION"
  startedAt: "2026-11-30T08:00:00Z"

signing:
  publicKeyFingerprint: "AUTHORIZED_KEY_FINGERPRINT"
  verification: PASS

artifacts:
  - file: order-client-1.4.0.jar
    sha256: "SHA256_DIGEST"
  - file: order-client-1.4.0.pom
    sha256: "SHA256_DIGEST"
  - file: order-client-1.4.0-sources.jar
    sha256: "SHA256_DIGEST"
  - file: order-client-1.4.0-javadoc.jar
    sha256: "SHA256_DIGEST"

deployment:
  portalDeploymentId: "CENTRAL_DEPLOYMENT_ID"
  state: PUBLISHED
  publishedAt: "2026-11-30T08:20:00Z"

supplyChain:
  sbom: "PATH_OR_URI_TO_SBOM"
  provenance: "PATH_OR_URI_TO_ATTESTATION"
~~~

This is an illustrative structure, not an official Central schema. Replace all placeholders with verifiable data. Never put tokens, passwords, private keys, or secret contents into the manifest.

## 11. Checking Deployment Status on Central

Save the deployment ID upon upload. Track the exact deployment instead of relying solely on build logs.

Common states:

| State | Meaning | Self-Assessment Outcome |
|---|---|---|
| `VALIDATING` | Portal is checking the bundle | No final result yet |
| `VALIDATED` | Bundle passed validation and awaits publish if using user-managed | Not a public release yet |
| `PUBLISHING` | Portal is pushing artifacts to Central | Wait for completion |
| `PUBLISHED` | Deployment published successfully | Can execute public consumer verification |
| `FAILED` | Deployment encountered an error | Read errors, fix, and create an appropriate new deployment |

`BUILD SUCCESS` and `VALIDATED` are not synonymous with `PUBLISHED`. Central Publishing Maven Plugin by default may stop after the deployment is validated; if the workflow uses manual publishing, an authorized person must perform publish on the Portal.

Once the state is `PUBLISHED`:

1. Check the GAV on the public repository.
2. Download the POM/JAR and compare digests against release evidence.
3. Verify signatures and public key fingerprint.
4. Run consumer verification with a clean local repository/cache.
5. Record the public verification timestamp and results in the release record.

Refer to [Central Publisher API](https://central.sonatype.org/publish/publish-portal-api/) to understand deployment IDs and deployment states.

## 12. 100-Point Self-Assessment Scorecard

Use the following scorecard to evaluate the release candidate. Each criterion can receive full points, partial points, or 0 points. Award points only when evidence exists.

### 12.1. Metadata and Bundle Accuracy — 30 Points

| Criterion | Max Points | Evidence |
|---|---:|---|
| GAV matches namespace, release tag, and version is not SNAPSHOT | 6 | POM, namespace, Git tag |
| Six mandatory metadata fields are valid and have real values | 8 | Final POM |
| Dependency metadata and packaging are accurate | 4 | POM, dependency graph |
| Main JAR, POM, sources, and Javadoc match version | 4 | Bundle listing and file inspection |
| Mandatory checksums are valid | 4 | `.md5`, `.sha1`, checksum verification |
| GPG/PGP signatures are valid and fingerprint is confirmed | 4 | `.asc`, GPG output, fingerprint |

### 12.2. Consumability — 35 Points

| Criterion | Max Points | Evidence |
|---|---:|---|
| Direct, transitive dependencies, and scopes are declared accurately | 8 | POM, `dependency:tree` |
| Independent Maven consumer compiles successfully | 8 | Consumer project and logs |
| Maven consumer passes runtime smoke test | 6 | Test output |
| Gradle consumer resolves/compiles if project supports Gradle | 5 | Gradle consumer log |
| No reliance on undocumented private repositories or local installs | 4 | Consumer settings and clean cache test |
| Sources/Javadoc and public API match the binary | 4 | Sources/Javadoc inspection |

If the project does not claim to support Gradle consumers, mark `N/A` and reallocate the 5 points according to an internal evaluation policy agreed upon before scoring. Do not drop a criterion after observing a failing result.

### 12.3. Traceability — 35 Points

| Criterion | Max Points | Evidence |
|---|---:|---|
| Source repository, protected tag, and full commit SHA | 8 | Git record |
| CI workflow/run ID, JDK, build tool, and plugin versions | 6 | CI log, wrapper, manifest |
| Artifact SHA-256 matches release evidence | 6 | Digest report |
| Signing key fingerprint independently verified | 5 | Public key fingerprint and GPG output |
| Central deployment ID and final `PUBLISHED` state | 5 | Portal/API record |
| Verifiable SBOM or provenance attestation | 5 | SBOM/attestation |

If SBOM/provenance is not yet present, mark `NOT PROVIDED` and award 0 points for this item. This is strengthening evidence, not a requirement replacing Central's mandatory gates.

### 12.4. Internal Decision Thresholds

| Score | Assessment | Decision |
|---|---|---|
| 90–100 | Strong dossier, minimal gaps | Eligible for GO if all hard gates PASS |
| 80–89 | Missing evidence or secondary checks | NO-GO until remediated |
| Below 80 | Release not yet trustworthy | NO-GO |
| Any score with a FAIL hard gate | Violates mandatory requirement or critical error | NO-GO |

Do not use total score to compensate for a hard gate. For example, a release scoring 96/100 yet missing an `.asc` signature for the JAR is still NO-GO.

## 13. Hard Gates — Mandatory Conditions Before GO

Mark each item `PASS`, `FAIL`, or `NOT VERIFIED`:

**Metadata and Bundle**

- [ ] GAV belongs to a namespace authorized for publishing.
- [ ] Version is a release version, not ending in `-SNAPSHOT`.
- [ ] POM has complete `name`, `description`, `url`, `licenses`, `developers`, `scm`.
- [ ] POM inside the bundle matches the reviewed POM.
- [ ] Sources JAR and Javadoc JAR are present for components with packaging other than `pom`.
- [ ] `.md5` and `.sha1` are valid for deployed files.
- [ ] Every deployed file has a valid `.asc`.
- [ ] Signing key fingerprint matches the key authorized by the project.

**Consumability**

- [ ] Dependency contract accurately reflects compile/runtime needs.
- [ ] Key dependencies resolve from public repositories.
- [ ] Independent Maven consumer compiles and runs.
- [ ] No private/local dependencies are missed.
- [ ] Gradle consumer passes if the project claims Gradle support.

**Traceability and Publication**

- [ ] Release tag points to the exact reviewed commit.
- [ ] CI run built that exact commit.
- [ ] Artifact digests are recorded and match reviewed files.
- [ ] Deployment ID is saved.
- [ ] Portal state is `PUBLISHED` before marking the release complete.
- [ ] No secrets or private keys in the bundle, public logs, or evidence manifest.

If any mandatory requirement is `FAIL` or `NOT VERIFIED`, the decision is NO-GO. For consumer or traceability criteria mandated by the organization, apply the corresponding hard gates as well.

## 14. Exercise: Evaluating a Release Candidate

A team prepares to release `org.example.orders:order-client:1.4.0`. They provide the evidence:

- POM has valid GAV, `name`, `description`, `url`, `licenses`, `scm`, but is missing `developers`.
- Main JAR and POM are in the bundle; sources JAR and Javadoc JAR were generated by the build.
- `.md5` and `.sha1` exist for the files.
- `.asc` exists for the POM and main JAR, but there is no `.asc` for the sources JAR and Javadoc JAR.
- `mvn verify` succeeded on the runner.
- Independent Maven consumer compiles, yet the runtime test fails due to a missing HTTP transport dependency.
- Git tag `order-client-1.4.0` points to commit `abc...123`; CI log records commit `def...789`.
- Release manifest has the SHA-256 of the JAR, but no digest for the POM.
- GPG reports `Good signature`, yet the fingerprint was not cross-checked against the published key.
- Central deployment is currently in the `VALIDATED` state.

Perform the following:

1. Mark each hard gate `PASS`, `FAIL`, or `NOT VERIFIED`.
2. Score the three groups: metadata, consumability, and traceability.
3. Identify which errors can be fixed by rebuilding.
4. Identify which evidence must be obtained from Git, CI, or the key owner.
5. Make a GO/NO-GO decision and explain.
6. Write the checklist of items to complete before creating a new deployment.
7. After the release reaches `PUBLISHED`, describe the public consumer checks to run.

**Expected conclusion:** this release candidate must be NO-GO. Missing developer metadata and signatures for two files are hard gate failures; the runtime consumer test failed; tag and CI commit mismatch; fingerprint is unverified; deployment is only `VALIDATED`, not `PUBLISHED`. Total score cannot compensate for these failures.

## 15. Self-Assessment Report Template

You can use the short template below for each release:

~~~markdown
# Release Readiness Review

- GAV:
- Namespace:
- Git tag:
- Commit SHA:
- CI run:
- Central deployment ID:
- Portal state:

## Scores

- Metadata and bundle: /30
- Consumer compatibility: /35
- Traceability: /35
- Total: /100

## Hard gates

- Metadata: PASS / FAIL / NOT VERIFIED
- Bundle files: PASS / FAIL / NOT VERIFIED
- Checksums: PASS / FAIL / NOT VERIFIED
- Signatures and fingerprint: PASS / FAIL / NOT VERIFIED
- Maven consumer: PASS / FAIL / NOT VERIFIED
- Gradle consumer: PASS / FAIL / NOT VERIFIED / N/A
- Source-to-build link: PASS / FAIL / NOT VERIFIED
- Deployment published: PASS / FAIL / NOT VERIFIED

## Evidence

- POM:
- Bundle listing:
- Dependency tree:
- Consumer logs:
- Digest report:
- Signature verification:
- Provenance / SBOM:
- Portal deployment record:

## Open issues

- ...

## Decision

GO / NO-GO

Reviewer:
Reviewed at:
~~~

The report must retain evidence or links to evidence. Do not mark `PASS` if there is only verbal confirmation from someone.

## 16. Self-Check Questions

1. Why does `BUILD SUCCESS` not prove the deployment was published?
2. Which six metadata fields are mandatory in the POM?
3. Which files need checksums and which files need `.asc` signatures?
4. Why can a syntactically valid POM still cause consumer runtime failure?
5. What problems does a clean consumer test detect that a publisher build misses?
6. Why is an SCM tag insufficient to prove the JAR was built from the corresponding commit?
7. How does a SHA-256 digest connect an artifact to the release record?
8. How does `Good signature` differ from verifying the release key fingerprint?
9. How does an SBOM differ from provenance in the questions they answer?
10. Why is `VALIDATED` not synonymous with `PUBLISHED`?
11. Can a release scoring 95 points yet missing one mandatory `.asc` get a GO?
12. What minimum evidence should be preserved to investigate an artifact six months later?

**Answer requirement:** each answer must tie to a specific piece of evidence or verification step. Do not answer by merely repeating definitions.

## Official References

- [Sonatype — Requirements for Publishing](https://central.sonatype.org/publish/requirements/) — POM metadata, sources/Javadoc, checksums, and GPG/PGP signatures.
- [Sonatype — Publishing with the Central Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — creating bundles, validation, auto publish, and awaiting publish state.
- [Sonatype — Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — deployment ID and deployment states.
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html) — dependency graph, scopes, and mediation.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html) — generated POM and publications.
- [SLSA — Provenance v1.2](https://slsa.dev/spec/v1.2/provenance) — data verifying source, builder, and how an artifact was produced.
- [GitHub Actions — Artifact Attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations) — generating build provenance and SBOM attestations.
