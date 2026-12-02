# Mark success only after required publish and consumer checks

## 1. Why does green CI not necessarily mean a successful release?

A pipeline may run the Maven deploy command and finish with BUILD SUCCESS, yet that does not always mean the library has appeared on Maven Central and users can download it. With Central Publisher Portal, upload, validation, and publish are separate phases. The Maven plugin by default waits until the bundle is uploaded and validation succeeds; if the deployment still requires a user to click Publish, the build can succeed while the release has not yet been published.

Even when Portal already reports PUBLISHED, the team still needs to verify the artifact from a consumer's perspective: can the GAV coordinate be resolved from Maven Central, does the POM pull the right dependencies, can the BOM/parent be downloaded, and does a test application compile and pass tests?

Therefore, a **release success contract** must be clearly defined before writing the pipeline:

> Record a release as successful only when the exact commit and GAV have been built, the deployment is confirmed PUBLISHED by Portal, and an independent consumer has resolved and verified the artifact from Maven Central.

In the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, this contract connects the GAV, namespace, POM, signing, Maven/Gradle, and CI/CD workflows. It prevents the pipeline from reporting success prematurely just because building or uploading finished.

### Learning objectives

After this lesson, learners can:

1. Distinguish build success, upload success, validation success, publish success, and consumer verification.
2. Design CI/CD jobs with clear ordering and dependency conditions.
3. Wait for the PUBLISHED state using the Maven plugin or Publisher API.
4. Verify artifacts using a consumer project with an isolated Maven/Gradle cache.
5. Handle asynchronous publishing, manual approvals, webhooks, timeouts, and retries.
6. Produce the RELEASE_SUCCEEDED state only when all mandatory checks pass.

## 2. Defining success levels

Do not use a single SUCCESS label for every phase. Each phase proves something different:

| Level | What has been confirmed | Enough to declare release success? |
| --- | --- | --- |
| BUILD_SUCCEEDED | Compile, unit tests, and build steps passed | Not yet |
| BUNDLE_READY | POM, JAR, sources/Javadoc, signatures, checksums, and archive prepared | Not yet |
| UPLOAD_SUCCEEDED | Portal received the bundle and returned a deployment ID | Not yet |
| VALIDATED | Portal validation passed | Not yet; may still be awaiting Publish |
| PUBLISHED | Portal published the deployment to Maven Central | Not yet; needs consumer verification |
| CONSUMER_VERIFIED | Clean consumer resolved and used the artifact | Not yet if other gates remain unmet |
| RELEASE_SUCCEEDED | All mandatory conditions passed and evidence is stored | Yes |

For example, a pipeline may have an internal WAITING_FOR_APPROVAL state after VALIDATED. This is a waiting state, not an error, yet it must not be marked as release complete either.

If the release uses AUTOMATIC, the pipeline can proceed straight from validation to publish. If it uses USER_MANAGED, an approval step is needed before Publish. Whichever mode is chosen, the final state must still be independently verified.

## 3. Defining the release success contract before implementation

Before writing CI YAML, the team should agree on the mandatory conditions. A typical contract:

| Check group | Pass condition |
| --- | --- |
| Source | Protected Git tag, exact commit SHA, and traceable |
| Identity | Namespace/GAV/version accurate, not -SNAPSHOT |
| Build | Compile, unit tests, integration tests, and required static checks all pass |
| Metadata | POM, parent POM, BOM, and dependency versions valid |
| Artifact | JAR/classifier contents accurate, sources/Javadoc present as required |
| Integrity | Signatures and checksums created and verified per policy |
| Bundle | Maven repository layout valid, archive extractable |
| Portal | Deployment has exact GAV and PUBLISHED state |
| Consumer | Maven/Gradle resolves from Maven Central with a clean cache and tests pass |
| Audit | Deployment ID, bundle checksum, CI run, commit, and results stored |

Not every project requires the same set of integration tests or classifiers. Clearly specify which checks are mandatory, which are optional, and who has authority to modify the contract. Avoid turning a best-effort step into a mandatory gate before the team has a stable way to evaluate its results.

## 4. Separating Pull Request CI and the release pipeline

Not every build should have publishing permissions.

**Pull Request / branch CI** focuses on source code quality:

- Compile and unit tests.
- Appropriate integration tests.
- Check POM, dependencies, licenses, and metadata.
- Verify ability to produce artifacts and bundles if needed.
- Does not need the Portal publishing token.
- Does not call the Publish endpoint.

**Release CI** runs only on protected tags/commits:

- Verify tag and version.
- Build from the locked commit.
- Create and verify artifacts/bundle.
- Use the Portal token retrieved from the secret store.
- Upload, monitor validation, and publish.
- Run consumer verification.
- Record the release record and final status.

Pull Requests from forks or untrusted source code must not read release secrets. This reduces the risk that a change in the pipeline or build script obtains the Portal token.

## 5. Pre-upload gate: confirming the exact payload to release

Before calling Portal, the pipeline must verify:

1. Release tag points to the exact commit SHA.
2. GAV and namespace belong to the verified publisher scope.
3. Version does not have the -SNAPSHOT suffix.
4. POM contains no dependencies, parents, or internal repositories that public consumers cannot resolve.
5. Modules in multi-module builds have accurate coordinates and dependencies.
6. BOM manages versions properly; parent POM is published if consumer POMs require it.
7. JARs and classifiers are the exact library artifacts, not mistakenly built files.
8. Signatures/checksums are generated after file contents are finalized.
9. Bundle has the correct layout and contains no secrets.
10. CI has stored commit, GAV, bundle name, and checksum.

If this gate fails, halt before upload. Do not use a real deployment to test an unverified POM or GAV.

## 6. Build and test gate

A release build typically consists of:

~~~bash
mvn -B clean verify
~~~

For Gradle:

~~~bash
./gradlew --no-daemon clean check
~~~

The verify and check commands only run lifecycles/tasks configured in the project. If the project requires integration tests, contract tests, API compatibility, or separate license checks, add them to the release job's dependency graph and ensure they actually execute.

### Do not use producer results as a consumer test

A producer build can succeed because:

- Other modules were built within the same Maven Reactor.
- Artifacts were already installed via mvn install into the local repository.
- Gradle used outputs of project dependencies within the same build.
- Parent POM/BOM or dependencies already existed in the runner cache.

These do not prove that an external project can download the artifact from Maven Central. Consumer verification must run in a separate project, without relying on the producer's reactor or local install.

## 7. Uploading and monitoring deployments on Central Publisher Portal

After the bundle passes gates, the pipeline uploads the bundle to Portal. With the Publisher API, the upload request returns a deployment ID; save the ID immediately upon receipt, along with the GAV, deployment name, commit, and bundle checksum.

Deployment states must be interpreted accurately:

| Portal state | Meaning | What the pipeline should do |
| --- | --- | --- |
| PENDING | Bundle uploaded and waiting for validation service | Wait and query again |
| VALIDATING | Portal is validating the bundle | Wait, do not re-upload duplicates |
| VALIDATED | Validation passed, awaiting manual publish if USER_MANAGED | Proceed to consumer pre-test/approval |
| PUBLISHING | Synchronizing to Maven Central | Continue monitoring |
| PUBLISHED | Portal published successfully to Maven Central | Proceed to consumer verification |
| FAILED | Validation or publish encountered an error | Save errors and halt release |

Only PUBLISHED proves Portal has completed the publishing step. UPLOADED or VALIDATED must not be used as the final release state.

### Checking status via Publisher API

Status endpoint:

~~~text
POST https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
~~~

The response contains deploymentState, deploymentId, deploymentName, purls, and possibly errors. The pipeline must confirm:

- deploymentId matches the exact ID saved from the upload.
- deploymentName matches the expected release.
- PURLs/GAVs in the deployment match the list of artifacts to release.
- Final deploymentState is PUBLISHED.
- No errors exist for the deployment.

Do not read the status of another deployment merely because the deployment name looks similar.

## 8. Configuring the Maven plugin to wait until PUBLISHED

central-publishing-maven-plugin defaults to waiting until the bundle is uploaded and validation succeeds (waitUntil=validated). That means mvn deploy can finish successfully while the deployment is still waiting for a user to Publish.

If policy permits automatic publishing, configure:

~~~xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>0.12.0</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
        <autoPublish>true</autoPublish>
        <waitUntil>published</waitUntil>
    </configuration>
</plugin>
~~~

The two settings are related:

- autoPublish=true allows Portal to auto-publish after validation passes.
- waitUntil=published instructs the plugin to wait until upload, validation, and publish all complete.

waitUntil=published requires enabling automatic publishing. If keeping autoPublish=false, the default behavior of waiting for validated suits workflows with human approvers. When using the plugin, pin a version tested by the team and update deliberately.

### Do not infer from BUILD SUCCESS without knowing waitUntil

| Configuration | Maven build finishes after | Release status |
| --- | --- | --- |
| Default (waitUntil=validated, autoPublish=false) | Upload and validation pass | Waiting for Publish |
| autoPublish=true, waitUntil=validated | Validation passes | May be publishing; needs further checking |
| autoPublish=true, waitUntil=published | Portal reports published | Can proceed to consumer verification |

Even the last configuration does not complete the entire release contract if post-publish consumer tests have not yet run.

## 9. USER_MANAGED workflow with an approval gate

When an authorized person must approve before publishing:

1. Upload deployment with type USER_MANAGED.
2. Save the deployment ID.
3. Wait until VALIDATED.
4. Run consumer pre-test from the validated deployment if the workflow supports it.
5. Create an approval request attached to the deployment ID, GAV/PURLs, commit, and test results.
6. Authorized person reviews evidence and approves.
7. Publish the exact deployment ID.
8. Monitor until PUBLISHED.
9. Run consumer tests from Maven Central.
10. Only after tests pass, mark RELEASE_SUCCEEDED.

If CI finishes after step 3 to wait for human approval, the status should be WAITING_FOR_APPROVAL or VALIDATED, not RELEASE_SUCCEEDED.

### Consumer pre-test before publish

The Publisher API provides a download URL for a validated deployment:

~~~text
https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>/download/
~~~

This URL can be configured as a temporary Maven/Gradle repository to test the release candidate before publishing. This is a useful early check, though after publishing you still must re-verify from public Maven Central.

## 10. Consumer verification using Maven with a clean local repository

The consumer test should be a separate project, ideally located in an independent repository or test directory. The consumer POM declares the exact published GAV:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example.verify</groupId>
    <artifactId>telemetry-consumer-smoke-test</artifactId>
    <version>1.0.0</version>

    <repositories>
        <repository>
            <id>central-public</id>
            <url>https://repo.maven.apache.org/maven2</url>
        </repository>
    </repositories>

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>telemetry-core</artifactId>
            <version>1.5.0</version>
        </dependency>
    </dependencies>
</project>
~~~

On Linux/macOS CI, create a fresh local repository:

~~~bash
VERIFY_REPO="$(mktemp -d)"

mvn -B -U \
  -Dmaven.repo.local="$VERIFY_REPO" \
  clean verify
~~~

On Windows PowerShell runners:

~~~powershell
$verifyRepo = Join-Path $env:TEMP ("m2-central-" + [guid]::NewGuid().ToString("N"))

mvn -B "-Dmaven.repo.local=$verifyRepo" -U clean verify
~~~

A fresh cache forces Maven to resolve dependencies and plugins anew from the configured repository. If the runner's Maven settings define an internal mirror replacing Maven Central, inspect effective settings or use an appropriate runner/settings to know whether the test is verifying public Central or the organization's mirror. A build running through a mirror is still valuable for internal consumers, yet does not directly prove the public endpoint is serving the artifact.

Do not run mvn install for the producer artifact before the consumer test and do not place the consumer in the same Maven Reactor. Otherwise, Maven may pick the local artifact instead of downloading the published one.

### Checking the dependency graph

In the consumer project, you can save the dependency tree:

~~~bash
mvn -B \
  -Dmaven.repo.local="$VERIFY_REPO" \
  dependency:tree \
  -DoutputFile=dependency-tree.txt
~~~

Check:

- Main artifact resolves to the exact version.
- Transitive dependencies have the expected versions and scopes.
- Parent POM/BOM can be downloaded if the publication references them.
- No unintended internal repositories or SNAPSHOTs appear.
- Public API compiles and passes tests in the consumer.

## 11. Consumer verification using Gradle with an isolated cache

A Gradle consumer should explicitly declare Maven Central:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example:telemetry-core:1.5.0")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}
~~~

On Linux/macOS:

~~~bash
GRADLE_USER_HOME="$(mktemp -d)" \
  ./gradlew --no-daemon --refresh-dependencies clean test
~~~

On Windows PowerShell:

~~~powershell
$env:GRADLE_USER_HOME = Join-Path $env:TEMP ("gradle-central-" + [guid]::NewGuid().ToString("N"))

.\gradlew --no-daemon --refresh-dependencies clean test
~~~

Gradle stores dependency caches under GRADLE_USER_HOME; a fresh cache prevents the consumer test from reusing artifacts downloaded by an earlier build. --refresh-dependencies instructs Gradle to recheck repository metadata/artifacts; it does not necessarily re-download every byte if checksums show cached files already match. Therefore, an isolated cache is a clearer way to prove consumers can resolve remotely.

Ensure the build does not declare mavenLocal() before mavenCentral() and has no init script/repository rule redirecting dependencies to a different repository outside the test target.

## 12. What must consumer tests verify?

Running only dependency:resolve or an empty compile is not enough for every library type. Write a small test exercising the public API and verifying key behaviors.

| Item | How to verify |
| --- | --- |
| GAV | Consumer declares the exact groupId, artifactId, version |
| POM | Maven/Gradle can read metadata and dependencies |
| Parent POM | Parent resolves from the public repository |
| BOM | Consumer imports the BOM and uses managed dependency versions |
| Main artifact | Compile/test against public classes from the published JAR |
| Transitive dependencies | Resolves and runs with the actual dependency graph |
| Sources/Javadoc | Download classifiers if the release commits to providing them |
| Runtime behavior | Run smoke tests for key APIs/behaviors |
| Compatibility | Test a sample consumer on supported JDK/Gradle/Maven versions |

For multi-module releases, verify all required GAVs, not just the first module in the bundle. For BOMs, the consumer test should import the BOM and declare dependencies without versions to confirm the BOM actually manages the exact coordinates.

## 13. Pipeline orchestration and aggregate state

A release pipeline can be organized into jobs:

~~~mermaid
flowchart TD
    A["Protected release tag"] --> B["Preflight GAV, namespace, commit"]
    B --> C["Build, tests, package, sign"]
    C --> D["Bundle checks"]
    D --> E["Upload to Portal"]
    E --> F["Save deployment ID"]
    F --> G["Wait for VALIDATED"]
    G --> H{"Validation passed?"}
    H -->|No| X["FAILED: validation"]
    H -->|Yes| I["Consumer pre-test / approval"]
    I --> J{"Publish authorized?"}
    J -->|No| K["WAITING_FOR_APPROVAL"]
    J -->|Yes| L["Publish deployment"]
    L --> M["Wait for PUBLISHED"]
    M --> N{"Portal published?"}
    N -->|No| Y["FAILED or PUBLISHING"]
    N -->|Yes| O["Maven/Gradle clean consumer test"]
    O --> P{"Consumer tests passed?"}
    P -->|No| Z["PUBLISHED_BUT_UNVERIFIED"]
    P -->|Yes| Q["Write RELEASE_SUCCEEDED"]
~~~

The pipeline must declare dependencies between jobs, not merely arrange them sequentially in display order. The final aggregate job must run only when every mandatory job passes:

- Build and artifact checks.
- Portal state PUBLISHED.
- Consumer verification.
- Release record saved.

If a job is skipped, canceled, or has not run, the aggregate job must not infer that the gate passed.

## 14. Pipeline pseudocode example

This is a CI-vendor-neutral model illustrating dependency conditions:

~~~yaml
stages:
  - preflight
  - build
  - package
  - upload
  - portal
  - consumer
  - finalize

preflight:
  script:
    - verify_protected_tag
    - verify_gav_and_namespace

build:
  needs: [preflight]
  script:
    - mvn -B clean verify

package:
  needs: [build]
  script:
    - create_signed_artifacts_and_bundle
    - verify_bundle_layout_and_checksums

upload:
  needs: [package]
  script:
    - upload_bundle_to_central
    - persist_deployment_id

portal:
  needs: [upload]
  script:
    - poll_until_published_or_failed
    - assert_deployment_state_published

consumer:
  needs: [portal]
  script:
    - create_clean_maven_or_gradle_cache
    - resolve_from_maven_central
    - run_consumer_smoke_tests

finalize:
  needs: [preflight, build, package, upload, portal, consumer]
  script:
    - verify_all_required_gates_passed
    - write_release_succeeded_record
~~~

This is pseudocode; the syntax of needs, script, and artifact-passing mechanisms varies across GitHub Actions, GitLab CI, Jenkins, and other platforms. When implementing, clearly configure how deployment ID, release record, and test results are passed between jobs.

Do not use a boolean variable set to true by the upload job as proof of publishing. The Portal job must query the deployment ID and confirm state; the consumer job must actually run and return a successful exit code.

## 15. Webhooks are signals, not final proof

Central Publisher Portal supports webhooks to notify when a deployment has been validated or published. Webhooks are helpful for waking up a downstream job to resume monitoring instead of polling too frequently.

However, Sonatype documentation notes several limitations:

- VALIDATED notifications are not sent when the Maven plugin enables automatic publishing.
- PUBLISHED notifications may be sent redundantly or omitted depending on publishing conditions.

Therefore:

1. Use the webhook as a signal to trigger subsequent checks.
2. Validate the payload and extract the deployment ID.
3. Query Publisher API status by ID.
4. Update status only from confirmed API results.
5. Handle duplicate webhooks idempotently, e.g., deduplicating by deployment ID and state.
6. Maintain a fallback polling/reconciliation path if webhooks are missed.

Do not mark RELEASE_SUCCEEDED merely because a webhook endpoint received HTTP 200 or the payload states PUBLISHED.

## 16. Timeouts, retries, and handling ambiguous outcomes

Publishing is an asynchronous operation. CI can time out while Portal continues processing. Distinguish between:

- **Job timeout:** runner stopped waiting.
- **Portal FAILED:** deployment genuinely encountered an error.
- **Portal PUBLISHING:** Portal is synchronizing.
- **Consumer unavailable:** artifact not yet resolvable from the repository or consumer configuration error.

If a job times out:

1. Preserve the received deployment ID.
2. Launch a job that resumes querying status instead of re-uploading.
3. If no ID was received due to a timeout after the upload request, check Portal by deployment name, timestamp, and GAV before resending.
4. Do not send unlimited POST upload retries; this can create multiple duplicate deployments and trigger rate limits/abuse prevention.

### Bounded consumer test retries

After PUBLISHED, if the consumer cannot resolve yet:

1. Confirm GAV, repository URL, and filenames.
2. Check whether the consumer is using a stale cache or an unintended mirror.
3. Wait a reasonable interval and retry with a clean cache.
4. Use bounded retry counts and wait intervals; record each attempt.
5. If it still fails, stop at PUBLISHED_BUT_UNVERIFIED and investigate.

Do not recreate the same version just to try fixing download issues. Published artifacts are immutable; if contents are wrong, a new version must be released.

## 17. Release record and final state

Store a record as evidence for the final decision:

~~~json
{
  "releaseStatus": "RELEASE_SUCCEEDED",
  "service": "DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL",
  "gav": [
    "com.example:telemetry-core:1.5.0"
  ],
  "gitTag": "v1.5.0",
  "gitCommit": "<commit-sha>",
  "ciRun": "<ci-run-url-or-id>",
  "deploymentName": "telemetry-core-1.5.0",
  "deploymentId": "<deployment-uuid>",
  "bundleSha256": "<bundle-sha256>",
  "portalState": "PUBLISHED",
  "consumerVerification": {
    "maven": "PASS",
    "gradle": "PASS",
    "isolatedCache": true,
    "verifiedAt": "<utc-timestamp>"
  },
  "completedAt": "<utc-timestamp>"
}
~~~

This is an illustrative sample. If only one build tool is supported, record the corresponding consumer status and explain the test scope. If the bundle contains multiple GAVs, record all GAVs/PURLs and consumer results for mandatory modules.

Do not record Portal username/password, Bearer token, private key, or passphrase in the release record. Store the record in a CI artifact/release register with versioning and an appropriate retention period; Portal purges old deployment history under its own policy.

### Suggested internal state set

| Internal state | Meaning |
| --- | --- |
| PREPARED | Built and verified bundle |
| UPLOADED | Obtained deployment ID |
| VALIDATED | Portal validation passed |
| WAITING_FOR_APPROVAL | Waiting for someone authorized to Publish |
| PUBLISHING | Portal synchronizing |
| PUBLISHED | Portal confirmed published |
| CONSUMER_VERIFIED | Consumer test passed |
| RELEASE_SUCCEEDED | All mandatory gates passed |
| FAILED | A mandatory gate failed |
| PUBLISHED_BUT_UNVERIFIED | Published, but consumer verification failed/did not complete |

The PUBLISHED_BUT_UNVERIFIED state is very useful operationally: it reflects the reality that the artifact is public while the pipeline lacks sufficient evidence to close the release as successful.

## 18. Handling common scenarios

| Scenario | Why is it not marked successful yet? | Action |
| --- | --- | --- |
| Maven BUILD SUCCESS, Portal VALIDATED | Not published yet | Wait for approval and Publish, or check automatic publishing |
| Upload returns HTTP 201 | Only created deployment | Save ID and monitor state |
| Portal PUBLISHING | Synchronization not yet complete | Continue monitoring |
| Portal FAILED | Validation/publish error | Save errors, stop, and fix root cause |
| Portal PUBLISHED, Maven consumer resolve fails | Consumability not yet verified | Check GAV, POM, repository/mirror, and cache; bounded retry |
| Maven consumer passes but Gradle fails | Potential metadata/resolution difference | Check POM, variants/metadata, and repository config |
| Consumer passes only when producer ran mvn install | Using local artifact | Run separate consumer project with fresh local repository |
| Consumer passes via internal Nexus but fails on Central | Mirror may hold separate artifact/cache | Test public Central directly on an appropriate runner |
| Webhook reports PUBLISHED but API has not confirmed | Webhook may be duplicate or state skewed | Query status API by deployment ID |
| Pipeline canceled after upload | Portal may still be processing | Resume using deployment ID; do not blindly re-upload |
| Wrong artifact after publish | Public release cannot be overwritten | Release new version and notify users |

## 19. Self-check exercises

**Q1.** mvn deploy finishes with BUILD SUCCESS under default plugin configuration. Can RELEASE_SUCCEEDED be recorded?

*Answer:* No. By default the plugin waits until VALIDATED; the deployment may still be awaiting user Publish.

**Q2.** Which Maven plugin configuration requires waiting until Portal reports publishing is complete?

*Answer:* Enable autoPublish=true and set waitUntil=published.

**Q3.** The status API returns PUBLISHED. Why are consumer tests still needed?

*Answer:* PUBLISHED confirms Portal published it; consumer tests confirm the GAV, POM, dependency graph, and API can be downloaded and used from Maven Central.

**Q4.** Why does a consumer test need a clean local Maven repository or Gradle cache?

*Answer:* To avoid picking up artifacts installed or downloaded from a previous build, thereby testing true resolution from the target repository.

**Q5.** Can a PUBLISHED webhook be used as the sole condition to mark a release successful?

*Answer:* No. Webhooks can be duplicated or missed; use them as a signal and confirm state via the Publisher API.

**Q6.** Portal is in PUBLISHING while CI times out. Should the bundle be re-uploaded?

*Answer:* No. Keep the deployment ID and continue querying status; re-uploading can create duplicate deployments.

**Q7.** Portal is PUBLISHED, yet the consumer smoke test fails. What is the appropriate state?

*Answer:* PUBLISHED_BUT_UNVERIFIED; preserve evidence, investigate, and do not mark the release successful yet.

**Q8.** After fixing a bug in a published artifact, can the same GAV be overwritten?

*Answer:* No. Maven Central preserves release immutability; a new version must be released.

## 20. Official references

- Sonatype Central — Publishing with the Maven Plugin (autoPublish, waitUntil): https://central.sonatype.org/publish/publish-portal-maven/
- Sonatype Central — Portal Publisher API (deployment states/status): https://central.sonatype.org/publish/publish-portal-api/
- Sonatype Central — Central Publisher Portal Guide (validation, publish, webhooks): https://central.sonatype.org/publish/publish-portal-guide/
- Sonatype Central — Immutability of Published Components: https://central.sonatype.org/publish/requirements/immutability/
- Sonatype Central — What Happened to My Deployments?: https://central.sonatype.org/faq/what-happened-to-my-deployments/
- Apache Maven — Dependency Plugin Usage (resolve, dependency tree): https://maven.apache.org/plugins/maven-dependency-plugin/usage.html
- Gradle — Dependency Caching and --refresh-dependencies: https://docs.gradle.org/current/userguide/dependency_caching.html
- Gradle — Managing Dependencies of JVM Projects: https://docs.gradle.org/current/userguide/dependency_management_for_java_projects.html
- Gradle — Declaring Repositories: https://docs.gradle.org/current/userguide/declaring_repositories.html

**Key takeaway:** Build success only confirms the build; upload success only confirms Portal received the bundle; VALIDATED only confirms validation. Only when the deployment is PUBLISHED, an independent consumer project resolves and uses the artifact from Maven Central, and complete release evidence is stored may the pipeline record RELEASE_SUCCEEDED.
