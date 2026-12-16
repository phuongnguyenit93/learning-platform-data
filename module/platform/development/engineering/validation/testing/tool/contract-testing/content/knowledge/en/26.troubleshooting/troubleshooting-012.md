# Stub Artifact Fails to Download or Uses the Wrong Classifier

Spring Cloud Contract Stub Runner locates a packaged **stub artifact**, reads the HTTP mappings inside, and launches a stub server for consumer tests. When the artifact fails to download, the error typically lies in coordinates, repository, version, or access permissions. When a JAR downloads yet contains no mappings, the producer may have published an application JAR by mistake. Another common case is the consumer requesting the wrong **classifier**, causing the resolver to look for a nonexistent artifact variant.

Under standard Spring Cloud Contract conventions, stub JARs carry the `stubs` classifier, whereas application JARs usually have no classifier. Two artifacts can share the same group, artifact, and version while holding completely different contents:

```text
orders-api-1.4.2.jar
orders-api-1.4.2-stubs.jar
```

If the consumer requests classifier `stubs` yet the producer only published the application JAR, normal application dependencies may still resolve cleanly while Stub Runner fails to find the stub. Conversely, if the consumer omits the classifier or passes the wrong classifier, the resolver may download the wrong artifact or find no mappings.

This lesson belongs to the **Troubleshooting** chapter of the practical Java/Spring contract testing module using Pact, Pact Broker, and Spring Cloud Contract. It focuses on reading Maven coordinates, understanding classifiers in Gradle/Maven publications, building and publishing stub JARs, configuring Stub Runner `LOCAL`/`REMOTE`/`CLASSPATH`, analyzing resolution errors, and confirming artifacts actually contain mappings. Task names, properties, and APIs can vary across Spring Cloud Contract versions; cross-check against the plugins and dependencies pinned in your project.

## 1. Distinguishing application artifacts from stub artifacts

Producer `orders-api` typically produces at least two artifact variants:

| Artifact | Example filename | Contents | When does consumer use it? |
|---|---|---|---|
| Application JAR | `orders-api-1.4.2.jar` | Application bytecode/runtime and resources | Deploying or running provider |
| Stub JAR | `orders-api-1.4.2-stubs.jar` | WireMock-compatible mappings generated from contracts | Stub Runner starting HTTP stubs |
| Sources/Javadoc | `orders-api-1.4.2-sources.jar` | Source or documentation | IDE/developer tooling |
| Test artifact | Build-dependent | Test classes/reports if published | Not a default stub |

An application JAR can be published cleanly while consumer tests still fail because Stub Runner needs the artifact holding mappings. Never conclude "the artifact exists" simply from seeing `orders-api:1.4.2` in a repository manager. Verify **the file has the right classifier and contents**.

### 1.1. What does a stub JAR contain?

A stub JAR typically packages mapping files generated from SCC contracts. Mappings describe:
- HTTP method and URL/path.
- Query parameters.
- Request header/body matchers.
- Response status, headers, and body.
- Priorities or metadata if used by the generator.

Stub Runner reads these mappings to configure a mock HTTP server. It does not need provider application classes or databases to serve contract responses.

### 1.2. A stub JAR is not provider verification evidence

Having `*-stubs.jar` proves only that the artifact was packaged. It does not prove provider tests ran and PASSED. A "verified stubs" publishing workflow needs an independent gate: generated provider tests must execute against the provider implementation, after which the stub artifact is built from that exact contract revision and published per policy.

## 2. What is a classifier in Maven coordinates?

Basic Maven coordinates consist of:

```text
groupId : artifactId : version : packaging
```

When distinguishing multiple artifacts sharing the same group/artifact/version, Maven uses a classifier:

```text
groupId : artifactId : version : classifier : extension
```

Example:

```text
com.example.platform:orders-api:1.4.2:stubs:jar
```

These coordinates denote a JAR with classifier `stubs`. The file path in a Maven repository usually looks like:

```text
com/example/platform/orders-api/1.4.2/
    orders-api-1.4.2.pom
    orders-api-1.4.2.jar
    orders-api-1.4.2-stubs.jar
```

This illustrates standard Maven repository layout. Metadata, checksums, and auxiliary files may also appear. The classifier sits inside the artifact filename; it is not a separate group ID or artifact ID.

### 2.1. Classifier differs from artifact ID

These two declarations are not equivalent:

- Artifact ID `orders-api`, classifier `stubs`.
- Artifact ID `orders-api-stubs`, no classifier.

They resolve to different coordinates. Never blindly append `-stubs` to the artifact ID if the producer publishes a classifier. Inspect the actual publication coordinates.

### 2.2. Classifier differs from version

`1.4.2:stubs` and `1.4.3:stubs` are two distinct versions of the same artifact variant. If the consumer pins the wrong version, swapping classifiers will not fix it. Identify the exact failing component: group, artifact, version, classifier, or extension.

## 3. Coordinates commonly used by Stub Runner

Stub Runner typically accepts stub coordinates using convention:

```text
groupId:artifactId:version:classifier:port
```

Example:

```text
com.example.platform:orders-api:1.4.2:stubs:0
```

In this convention:
- `com.example.platform`: group ID.
- `orders-api`: artifact ID.
- `1.4.2`: version.
- `stubs`: classifier.
- `0`: requests a dynamic port in configurations supporting this convention.

Common JUnit/Spring annotation example:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example.platform:orders-api:1.4.2:stubs:0",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class CheckoutOrderClientTest {
    // Consumer real client test.
}
```

This follows a widespread SCC convention. Exact `ids` syntax, segment order, and port specification must be verified against the version in use. If your version supports property-based configuration, the consumer can declare equivalent settings in test properties.

**Do not drop the classifier just because the application dependency resolves.** Stub Runner needs the variant carrying mappings—typically `stubs`.

## 4. Signs of using the wrong classifier

| Symptom | Possibility |
|---|---|
| Maven/Gradle reports artifact `...:stubs` not found | Producer omitted classifier or consumer requested wrong one |
| JAR resolves yet Stub Runner reports no mappings | Consumer downloaded application JAR or JAR lacks stub resources |
| Runs locally, fails in CI | Local repo holds stub artifact yet remote repo lacks it |
| Application dependency compiles yet Stub Runner fails | Ordinary dependency lacks stub classifier |
| Artifact path has `-stubs.jar` yet consumer requests another classifier | Coordinate mismatch |
| Artifact ID has `-stubs` suffix yet classifier is also `stubs` | Consumer may be requesting doubled wrong coordinates |
| New version has only application JAR | Stub packaging task skipped or publication missed artifact |

Compare **the coordinates the consumer requested** side-by-side against **the coordinates the producer published** component by component. Never start by wiping caches; that can erase evidence of which artifact resolved.

## 5. Generating the stub JAR on the producer with Gradle

In projects using the Spring Cloud Contract Gradle plugin, contract DSLs typically reside in a folder like `src/test/resources/contracts`. The plugin can generate provider verification tests and stub mappings/JARs.

Illustrative configuration:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '<spring-boot-version>'
    id 'io.spring.dependency-management' version '<dependency-version>'
    id 'org.springframework.cloud.contract' version '<scc-version>'
    id 'maven-publish'
}

dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.cloud:spring-cloud-starter-contract-verifier'
}

contracts {
    testFramework = 'JUNIT5'
    testMode = 'MOCKMVC'
    baseClassForTests = 'com.example.orders.contract.BaseContractTest'
    contractsDslDir = file('src/test/resources/contracts')
}
```

Replace version placeholders with a compatible Spring Boot/SCC/Gradle/Java combination. Plugin version and dependency BOM must align with your project's release train.

The common task building the stub JAR is:

```text
verifierStubsJar
```

Exact task names and dependency graphs can change across plugin versions. Inspect actual task lists and build outputs rather than assuming identical wiring across all SCC versions.

### 5.1. Producer-side steps

1. Contract DSLs reside in the right contracts directory.
2. Plugin reads contracts and generates provider tests.
3. Provider tests compile and run against the implementation.
4. Plugin generates stub mappings.
5. Stub mappings are packaged into a stub JAR.
6. Publication attaches the JAR with the appropriate classifier.
7. Artifact is published to the shared repository.

Running the JAR task alone does not prove provider verification PASSED. CI must gate publication on test outcomes.

### 5.2. Inspecting output artifacts

After building, locate the stub artifact in the plugin's configured output directory. Do not hardcode paths when versions/projects use custom output folders. Verify:
- File matches `artifact-version-stubs.jar`.
- File size is non-zero.
- JAR opens cleanly as a ZIP/JAR archive.
- Mapping resources are present inside.
- Mappings were generated from the right contract source revision.

If only the application JAR appears, inspect stub packaging tasks and publication configuration.

## 6. Publishing classifiers with Gradle Maven Publish

Having a stub JAR in `build/libs` does not mean it was published. Gradle's `maven-publish` plugin needs the classified artifact added to the publication. While the Spring Cloud Contract plugin may wire parts automatically depending on version, never assume custom project publications include the stub artifact automatically.

Illustrative publication setup:

```groovy
publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java

            artifact(tasks.named('verifierStubsJar')) {
                classifier = 'stubs'
            }
        }
    }

    repositories {
        maven {
            name = 'internal'
            url = uri('https://repo.example.invalid/releases')
            credentials {
                username = findProperty('repoUser')
                password = findProperty('repoPassword')
            }
        }
    }
}
```

This is an illustrative template, not verbatim config for every SCC Gradle plugin version. If the plugin already attaches the stub artifact to the publication, attaching it again can cause duplicate classifier or publication errors. Inspect the publication model/task output before customizing.

### 6.1. Inspecting publication artifact lists

Before publishing, confirm the publication contains:
- Application JAR if needed.
- Stub JAR with classifier `stubs`.
- POM with right group/artifact/version.
- No duplicate artifacts sharing the same classifier/extension.
- Target repository matching snapshot/release policy.

If only the application JAR appears in the publication, consumers will fail to download the `stubs` classifier from that repository.

### 6.2. Watch credentials

Never hardcode repository usernames/passwords in build files. Use CI secrets or protected Gradle properties. Publication logs must not print tokens. 401 typically indicates authentication issues; 403 indicates insufficient publish/read permissions.

## 7. Publishing stub artifacts with Maven

In Maven, the SCC plugin can build stub artifacts during lifecycle/package phases depending on version config. Confirm the output file carries classifier `stubs` and is installed/deployed to the repository.

Expected coordinates:

```text
com.example.platform:orders-api:1.4.2:stubs:jar
```

If a project produces both an application JAR and a stub JAR, Maven publication must attach the stub JAR with its classifier. Specific plugin config or executions depend on the SCC Maven plugin version; use the exact lifecycle goals of your pinned version.

Inspect the repository after deployment:
- Main POM exists.
- Application JAR (if published) exists.
- `*-stubs.jar` exists.
- Checksums/metadata updated.
- Repository allows reads from consumer identities.

Never use `install:install-file` to slap a classifier label onto an arbitrary JAR without verifying its contents. That puts an artifact with valid coordinates into the repository lacking valid mappings.

## 8. Local repository differs from build output folder

A common mistake is when a producer builds the stub JAR into `build/libs`, a developer sees the file, and assumes Stub Runner `LOCAL` mode will find it automatically. In reality, **`LOCAL` mode normally queries the local Maven repository**, not `build/libs` directly.

Distinguish:

| Location | Meaning |
|---|---|
| `build/libs/orders-api-1.4.2-stubs.jar` | Build output file |
| Local Maven repository | Artifact installed under Maven coordinates |
| Remote Maven repository | Artifact published for other machines/CI |
| Test classpath | Resources/JARs placed directly on classpath |
| Gradle cache | Cache of resolved dependencies/artifacts |

If using Stub Runner `LOCAL`, ensure the artifact was installed into the local repository under exact group/artifact/version/classifier. If using `REMOTE`, publish to the repository configured on the resolver. If using `CLASSPATH`, stub resources must genuinely sit on the test classpath following the layout supported by your SCC version.

### 8.1. When to use LOCAL?

- Developer just built the producer and installed the stub artifact locally.
- Consumer tests run on the same machine for rapid feedback.
- An explicit local install workflow exists, rather than relying arbitrarily on build output files.

`LOCAL` does not mean "scan every JAR in the workspace." Without installing the artifact, the resolver can report not found even though the file sits in `build/libs`.

### 8.2. When to use REMOTE?

- Consumer repository is separate from producer repository.
- CI pulls stub artifacts from Nexus/Artifactory/Maven repositories.
- You want to test exact published, traceable versions.

`REMOTE` requires repository root, credentials, TLS, and network access configured properly for Stub Runner. Do not assume the resolver inherits every repository declared in Gradle/Maven for application dependencies; check Stub Runner configuration specifically.

### 8.3. When to use CLASSPATH?

- Stub mappings are packaged/placed directly onto test classpath.
- Demos or test modules should avoid repository artifact resolution.
- Resources and dependency packaging are controlled directly.

If using `CLASSPATH` while only application classes—and no stub resources—exist, Stub Runner cannot launch a server. Do not switch mode to `CLASSPATH` as a workaround when the authoritative artifact sits in a remote repository.

## 9. Configuring the Stub Runner repository

Stub Runner exposes properties/settings to select sources and repositories. Exact names vary by SCC version, yet confirm these details:

```properties
stubrunner.ids=com.example.platform:orders-api:1.4.2:stubs:0
stubrunner.stubs-mode=REMOTE
stubrunner.repository-root=https://repo.example.invalid/maven
```

This is a conceptual example; property prefixes, kebab/camel naming, and binding vary by version. With `@AutoConfigureStubRunner`, IDs and mode can be declared directly. Do not set conflicting values simultaneously in annotations and properties.

Check:
- Stub IDs resolve as expected.
- Repository root is the actual repository endpoint, not a UI URL.
- Release/snapshot repository matches the version.
- Credentials hold read permissions.
- Proxies/TLS are configured in test runtime.
- Mode matches where the artifact is actually installed/published.

### 9.1. Repository managers with multiple repositories

Nexus/Artifactory often expose group/virtual repositories aggregating releases and snapshots. A producer might publish to repository A while the consumer resolver reads repository B. The artifact exists on the server yet is invisible inside the repository group queried by the consumer.

Verify the artifact path via the exact URL/root used by the consumer, not only through an administrator UI search. If the repository manager enforces routing rules or content filters, confirm classifier artifacts are not blocked.

## 10. Configuring classifiers on the consumer

In Stub Runner IDs, the classifier is normally a dedicated coordinate segment. Example:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = {
        "com.example.platform:orders-api:1.4.2:stubs:0",
        "com.example.platform:inventory-api:2.1.0:stubs:0"
    },
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class CheckoutIntegrationTest {
}
```

This illustrates multiple producer stubs in one test context. Verify ID parsing for your SCC version; never swap the order of version/classifier/port. If the project wraps coordinates in properties, use a single configuration source and log resolved coordinates.

### 10.1. Omitting the classifier can pull the wrong artifact

If an ID includes only group/artifact/version and the resolver applies a different default classifier, it might pull a non-stub artifact or fail resolution. Do not assume the default classifier is always `stubs`; declare it explicitly per your version and publication conventions.

### 10.2. Using the wrong classifier name

Producer publishes classifier `stubs`, while consumer requests `stub`, `contract-stubs`, or `tests`. Those are distinct coordinates. Classifier names are not normalized automatically. Align the consumer ID or publication so both sides agree.

### 10.3. Double classifiers

If a producer uses artifact ID `orders-api-stubs` and classifier `stubs`, filenames become `orders-api-stubs-1.4.2-stubs.jar`. While valid in Maven, that is rarely the intended convention. Inspect actual publication metadata instead of guessing from filenames.

## 11. Verifying the artifact contains valid mappings

When the resolver downloads a JAR yet Stub Runner reports no stubs found, inspect the package contents.

A stub JAR is normally a ZIP/JAR containing mapping resources. Exact folder/layout conventions depend on SCC/WireMock integration versions. Do not construct layouts manually by dumping arbitrary JSON files; the plugin must package them in the layout recognized by Stub Runner's loader.

Confirm:
- JAR opens cleanly.
- Mapping files exist.
- Mapping JSON parses cleanly.
- Contents match expected contracts.
- Artifact came from the right module/provider.
- Version/digest matches what the consumer resolved.
- It does not hold only generated Java tests or application classes.

If the JAR holds only compiled application classes, the consumer probably downloaded the application JAR instead of the stub JAR.

### 11.1. Distinguishing "no stubs found" from "request unmatched"

- **No stubs found:** Stub Runner found no mapping resources to boot the server.
- **Request unmatched:** server started yet the request matched no mapping; typically HTTP 404/near-miss.
- **Wrong response:** request matched a mapping yet the mapping returned a response for a different scenario.

These three failures need three different fixes. Never tweak classifiers once the server has started and only the request path/header mismatches.

## 12. Version mismatches and artifact caches

The consumer may request `1.4.2:stubs`, while the remote repository holds only `1.4.1:stubs`. Or version `1.4.2` exists without the classifier. Check:
- Version declared in annotations/properties.
- Version the producer actually published.
- Snapshot vs. release.
- Repository metadata.
- Local Maven cache.
- Gradle cache/resolution results.
- Profile/environment overrides.

Never use `+`, `latest`, or wildcards in release tests requiring repeatability. If using dynamic versions during development, log the resolved version and never treat it as a stable artifact identity.

### 12.1. Snapshots and releases

Snapshot metadata updates by timestamp/build; release artifacts should be immutable. If a repository allows overwriting a release classifier under the same version, consumer caches can retain old contents while the server holds new ones. Release a new version rather than overwriting identical coordinates.

### 12.2. Caches are not the cause of every error

Refresh caches only after recording resolved coordinates and repository responses. If the fault is an unpublished producer classifier, clearing caches will not conjure the file. If the fault is a wrong classifier, refreshing caches still requests the same wrong coordinates.

## 13. HTTP/repository errors when fetching artifacts

| Outcome | Possible cause | How to check |
|---|---|---|
| 404 Not Found | Artifact/version/classifier unpublished or wrong repository path | Check Maven artifact path |
| 401 Unauthorized | Missing/invalid/expired credentials | Check secrets and auth config |
| 403 Forbidden | Identity lacks read permission | Check repository permissions |
| 407 Proxy Authentication | Proxy requires auth | Check runner proxy config |
| TLS/certificate error | Trust store/certificate mismatch | Check CA/certs and endpoint |
| Timeout | Network/DNS/overloaded repository | Check runner/network and retry policy |
| Metadata parse error | Corrupt repository metadata or non-Maven response | Check endpoint/content type |
| Artifact downloaded yet no mappings | Wrong classifier or bad packaging | Inspect JAR contents |

An HTML login page can be returned instead of an artifact if the endpoint/proxy is misconfigured. Do not treat HTTP 200 as sufficient; the resolver needs a valid JAR file.

## 14. Producer vs. consumer comparison matrix

| Field | Producer | Consumer | Must align? |
|---|---|---|---|
| Group ID | Publication group | Stub Runner ID | Yes |
| Artifact ID | Publication artifact | Stub Runner ID | Yes |
| Version | Published version | Requested/resolved version | Yes |
| Classifier | `stubs` | `stubs` | Yes |
| Extension | JAR | JAR | Yes |
| Repository | Publish target | Resolve root | Consumer must read what producer published |
| Mode | Install/publish location | `LOCAL`/`REMOTE`/`CLASSPATH` | Must match source |
| Contract revision | Revision used to generate stubs | Expected revision | Must be traceable |
| Provider verification | Test report/result | Referenced evidence | Requires gate if labeled verified |

When errors occur, place both sides side by side. Never tweak fields at random.

## 15. Runbook: consumer cannot download stub artifact

1. Record the exact resolved Stub Runner ID.
2. Split into group/artifact/version/classifier/port.
3. Confirm active `stubsMode`.
4. If `LOCAL`, verify the artifact is installed in the local Maven repository.
5. If `REMOTE`, verify repository root and read permissions.
6. Confirm the repository contains `artifact-version-stubs.jar` at exact coordinates.
7. Confirm extension/package type is JAR.
8. Verify the producer ran its stub packaging task.
9. Verify publication attached classifier `stubs`.
10. Confirm version and snapshot/release metadata.
11. Download/inspect that exact artifact and verify mappings inside.
12. Re-run one consumer test after locking resolved coordinates.

Never switch to the application artifact just to silence resolution errors. Consumers need mappings, not the provider runtime JAR.

## 16. Runbook: artifact downloads yet contains no stub mappings

1. Record coordinates and digest of the downloaded file.
2. Confirm the actual classifier.
3. Inspect JAR contents.
4. Confirm the file is a stub JAR built by the SCC generator.
5. Check contracts directory and generation tasks on the producer.
6. Verify publication did not replace the stub JAR with the application JAR.
7. Regenerate the artifact from the exact contract revision.
8. Publish a new, immutable version.
9. Update consumer to the new version and confirm the stub server boots.

If the JAR contains generated test classes yet no mappings, the wrong output directory may have been packaged. Fix the packaging source rather than adding fake mappings inside the consumer repository.

## 17. Runbook: local passes yet CI fails

Common causes:
- Developer uses `LOCAL`, CI uses `REMOTE`.
- Stub installed in local Maven repository yet not published remotely.
- Local credentials work while CI secrets are missing.
- Local repository mirrors differ from CI.
- Different snapshot caches.
- Case-insensitive Windows filesystem vs. case-sensitive Linux runner.
- Consumer CI requests a different version/classifier via profile.
- Different Stub Runner lifecycle or port mapping.

How to investigate:
1. Log exact mode and coordinates in both local and CI.
2. Log repository root with credentials redacted.
3. Compare resolved versions and classifiers.
4. Check the artifact path from the exact repository CI reads.
5. Compare JAR digests.
6. Confirm identical test sources/configurations run.

Never treat "works on my machine" as proof the artifact was published properly for other consumers.

## 18. Publication gate: stub classifier must follow provider verification

A safe release pipeline connects:
- Contract DSL revision.
- Generated provider verification tests.
- Test execution reports.
- Stub JAR generation.
- Artifact coordinates/digest.
- Publication outcome.

Conceptual flow:

```mermaid
flowchart TD
    A["Contract DSL at commit C"] --> B["Generate provider tests"]
    A --> D["Generate stub mappings"]
    B --> E["Run tests against provider"]
    E --> F{"Required interactions PASS?"}
    F -->|No| X["Block verified publication"]
    F -->|Yes| G["Package stub JAR with classifier stubs"]
    D --> G
    G --> H["Publish immutable coordinates"]
    H --> I["Consumer Stub Runner resolves exact artifact"]
```

Never let `publish` run on test failure or skip. Nor publish a stub JAR generated from a different commit than the verified contract. If generated test count is 0 when the project expects interactions, the gate must fail or report missing evidence.

### 18.1. Generated does not equal verified

An artifact carrying classifier `stubs` can be generated without provider tests ever running. Call it a "verified stub" only when the workflow exercised the provider implementation and saved evidence. Classifiers denote artifact type, not quality certification.

### 18.2. Never overwrite the same version

When mappings change, release a new version. Overwriting identical coordinates invalidates caches and verification reports. Log commit SHA or digest alongside metadata for traceability.

## 19. Distinguishing SCC stub artifacts from Pact artifacts

This module uses both Pact and Spring Cloud Contract, yet their artifacts are not interchangeable:

| Topic | SCC Stub Runner | Pact |
|---|---|---|
| Contract source | SCC Groovy/YAML DSL | Pact interactions from consumer tests |
| Consumer mock | Generated WireMock-compatible stub mappings/JAR | Pact mock server |
| Provider verification | Generated tests from SCC contracts | Pact provider verifier |
| Distribution | Maven/Ivy artifact, typically classifier `stubs` | Pact Broker stores Pacts and verification records |
| Classifier `stubs` | Standard meaning for stub JARs | Not a standard classifier for identifying Pacts |
| Compatibility evidence | Provider test reports + publication gate | Broker verification records |
| Deployment decision | Organizational release policy | Broker can support `can-i-deploy` |

Do not look for Pact JSON inside classifier `stubs` when using Pact Broker. Never upload an SCC stub JAR to Pact Broker pretending it is a Pact contract. Diagnose the right tool/source before hunting for files.

## 20. Classifier and artifact verification checklist

- [ ] Identified whether consumer uses SCC Stub Runner or a Pact mechanism.
- [ ] Full Stub Runner ID recorded.
- [ ] Group ID matches producer publication.
- [ ] Artifact ID matches producer publication.
- [ ] Version exists and obeys release/snapshot policy.
- [ ] Consumer requests the right classifier, typically `stubs`.
- [ ] Extension/package type is JAR.
- [ ] Producer ran the stub JAR packaging task.
- [ ] Publication genuinely attached the stub JAR with its classifier.
- [ ] Application JAR is not confused with stub JAR.
- [ ] JAR contains mapping resources in the right layout.
- [ ] `LOCAL` mode has the artifact installed in the local Maven repository.
- [ ] `REMOTE` mode points to the right repository root.
- [ ] `CLASSPATH` mode places stub resources on test classpath.
- [ ] Repository credentials hold read permissions for the artifact.
- [ ] Consumer and producer share identical repository coordinates.
- [ ] Resolved version and digest are logged.
- [ ] Dynamic/`latest` versions avoided in release verification when repeatability matters.
- [ ] Same artifact version is never overwritten.
- [ ] Provider verification runs and PASSES before verified publication.
- [ ] Generated test count is not unintentionally zero.
- [ ] CI blocks publishing when provider verification fails/skips.
- [ ] SCC stub artifacts are not confused with Pact files/Pact Broker.

## Conclusion

When Stub Runner fails to download a stub artifact or resolves the wrong classifier, inspect coordinates part by part: **group ID, artifact ID, version, classifier, and extension**. In Spring Cloud Contract, application JARs and stub JARs normally share group/artifact/version while differing by classifier; the standard stub JAR convention is `stubs`. Producers must generate and publish the right stub artifact, while consumers must request the right classifier and configure the matching `LOCAL`, `REMOTE`, or `CLASSPATH` source.

If the artifact downloads yet lacks mappings, inspect JAR contents and packaging tasks instead of altering HTTP requests. When local passes yet CI fails, compare repository modes, credentials, coordinates, versions, and digests. Ultimately, a classifier denotes only artifact type; it never proves the provider was verified. To treat stubs as verified, CI must execute provider interactions against the exact contract revision, store evidence, and publish the corresponding artifact only after verification passes.
