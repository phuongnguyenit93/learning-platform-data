# Analyzing a Deployment in FAILED State and Avoiding Guessing from a Short Message

A deployment on Central Publisher Portal can fail at several stages: bundle creation, upload, validation, or syncing artifacts to Maven Central. A log line such as `BUILD FAILURE` or a `FAILED` state only indicates the workflow did not complete; it does not yet identify the root cause. If the team guesses fixes, they may change the wrong GAV, create duplicate deployments, discard evidence needed for support, or release another build still carrying the same bug.

Within the **Troubleshooting** chapter of the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, this lesson guides you through analyzing a deployment in `FAILED` state and avoiding conclusions based on a short message. Learners will read statuses and the `errors` field from the Publisher API, cross-check Validation Results against the POM and bundle, distinguish upload/validation/publishing/consumer-resolution failures, troubleshoot credentials, signatures, checksums, namespaces, and dependencies, and prepare evidence for reproduction or Sonatype Support. The goal is to pinpoint errors using verifiable data and select the corresponding remediation step.

## 1. Do Not Start by Guessing the Cause

When a pipeline reports a failure, separate at least five stages:

| Stage | What is happening | Primary evidence |
| --- | --- | --- |
| Build/package | Maven or Gradle builds the POM, JAR, sources, Javadoc, signatures, and checksums | Build logs, effective POM, output file list |
| Upload | Bundle is sent to Central Publisher Portal | HTTP response, deployment ID, upload logs |
| Validation | Portal checks bundle structure and publishing requirements | Deployment state, `errors` field, Validation Results |
| Publishing/sync | Deployment was accepted and Portal syncs components to Central | `PUBLISHING`/`PUBLISHED` state, Central status |
| Consumer resolution | Maven/Gradle or users download the published artifact | Repository URL, HTTP status, dependency tree, client cache/logs |

Several commonly misunderstood situations:

- An upload returning HTTP 201 with a deployment ID only confirms the Portal received the bundle and created a deployment. It does not prove validation succeeded.
- A deployment in `VALIDATED` passed validation, yet with `USER_MANAGED` it is still waiting for the publisher's decision to publish.
- A deployment in `PUBLISHING` is syncing to Maven Central; it cannot yet be considered complete.
- A Maven plugin finishing with `BUILD SUCCESS` after waiting until validated does not mean the release is already in `PUBLISHED`.
- An artifact that is already `PUBLISHED` yet does not appear immediately in Search or fails to resolve from a mirror may be a sync/index/cache issue, not necessarily a validation error.

Record the first stage showing evidence of failure. Do not change multiple things at once, because if the next deployment succeeds, the team will not know which change actually fixed the root cause.

## 2. Deployment Lifecycle and the Meaning of FAILED

The Publisher API returns status in the `deploymentState` field:

| State | Meaning | Diagnostic action |
| --- | --- | --- |
| PENDING | Upload created the deployment, waiting for validation service | Wait and re-check; do not assume failure yet |
| VALIDATING | Portal is validating the bundle | Continue monitoring; do not re-upload just because results are pending |
| VALIDATED | Bundle passed validation | Cross-check GAV/PURL, then publish if using `USER_MANAGED` and approved |
| PUBLISHING | Portal started syncing to Maven Central | Wait for final state; do not resend publish just because the prior request timed out |
| PUBLISHED | Component has been pushed to Maven Central | Verify artifact from repository and consumer resolution |
| FAILED | Validation or publishing failed; response may contain `errors` field | Read all errors and identify the stage before fixing |

Key point: `FAILED` is an umbrella status. The API documents that the `errors` field carries additional context; do not assume every `FAILED` is a POM or signature error. A deployment can fail during validation or during publishing. Cross-check Portal state, `errors` details, and build logs to pinpoint the exact stage.

If the state is `VALIDATED` or `FAILED`, the API allows dropping the deployment. However, if Sonatype Support needs to investigate `FAILED`, keep the deployment because attached files can help support troubleshooting. Do not turn `DELETE` into an automatic default pipeline cleanup step.

## 3. Collecting Evidence Before Making Fixes

Create an incident record for each deployment. At minimum, include:

- Deployment ID and deployment name.
- Upload timestamp, timestamp when state switched to `FAILED`, and timezone.
- Namespace, groupId, artifactId, version, and PURLs returned by the Portal.
- Publishing type: `USER_MANAGED` or `AUTOMATIC`.
- Full sanitized status response, especially the `errors` field.
- Validation Results in the Portal; record every failed/warning item and detailed message.
- Build logs from the exact commit/tag, Maven/Gradle Wrapper version, and JDK version.
- Bundle file list, sizes, classifiers, and internal SHA-256 hashes if available.
- Generated POM, `.asc` signature files, and corresponding checksum sidecars.
- HTTP status, endpoint, timing, and request/correlation ID if returned.
- Most recent changes in POM, plugins, keys, credentials, repositories, or workflows.

Do not capture only the last line of CI output. Save the log segment starting from artifact generation through upload/validation completion. Never post user tokens, passwords, private keys, passphrases, `Authorization` headers, or full environment variable dumps into tickets or logs.

## 4. Reading Status via the Central Publisher API

If you saved the deployment ID, you can fetch status using the POST endpoint:

~~~http
POST https://central.sonatype.com/api/v1/publisher/status?id=<deployment-id>
Authorization: Bearer <base64-token>
~~~

Example using cURL with a header config file securely provisioned by the CI secret store:

~~~bash
BASE_URL="https://central.sonatype.com/api/v1/publisher"
DEPLOYMENT_ID="replace-with-deployment-uuid"

# CENTRAL_CURL_CONFIG is a temporary file with restricted read permissions,
# containing the Authorization header generated by the secret store.
curl --silent --show-error \
  --config "$CENTRAL_CURL_CONFIG" \
  --request POST \
  "$BASE_URL/status?id=$DEPLOYMENT_ID" \
  --output deployment-status.json

jq . deployment-status.json
~~~

Do not enable curl verbose mode or shell tracing when requests carry credentials. If not using a config file, use your CI's HTTP client/secret integration to pass headers without writing tokens to logs or command history. The example above assumes the runner has `jq`; if the response is not JSON, save the raw body and HTTP status to investigate before parsing.

A successful response typically contains these fields:

- `deploymentId`: ID to use for subsequent operations.
- `deploymentName`: display name of the deployment.
- `deploymentState`: current state.
- `purls`: Package URLs of components in the deployment.
- `errors`: additional context when the deployment encounters errors.

Do not assume `errors` always has a fixed schema or only one element. Save the exact JSON structure received, inspect every entry, and compare with Validation Results in the Portal. If the `errors` field is absent, check the Portal UI and upload/publishing logs; do not fabricate error messages in place of actual data.

Documentation: [Portal Publisher API — Verify Status of the Deployment](https://central.sonatype.org/publish/publish-portal-api/).

## 5. Distinguishing Upload Failures from Validation Failures

These two stages are often collapsed into one in CI reports:

| Symptom | Upload | Validation |
| --- | --- | --- |
| Deployment ID exists | Usually yes if upload was accepted by Portal | Yes |
| Deployment exists in Portal | Yes | Yes |
| State | `PENDING`/`VALIDATING` after receiving upload; may not create deployment if request was rejected | `FAILED` if bundle checks do not pass |
| Evidence | HTTP response, network error, archive size/format, authentication | `errors`, Validation Results, POM contents, and bundle files |
| How to fix | Fix request, credentials, network, or archive and re-upload | Fix artifact/bundle in build, create a new deployment |

If the upload did not create a deployment ID, check the HTTP status and response body first. If the Portal already returned a deployment ID, save that ID; do not re-upload the same bundle simply because status polling has not finished.

Central Publisher Portal supports uploading ZIP bundles following Maven Repository Layout. Current documentation states a maximum archive size of 1 GB and recommends verifying the file can be extracted if upload fails or does not create a deployment. If the archive is valid and under the limit yet still fails to upload, save evidence and contact Central Support.

## 6. Checking GAV, Namespace, and Version

Many failures stem from coordinates or publishing permissions:

- `groupId` does not belong to a verified namespace or the current account lacks publishing permission.
- `artifactId` or `version` in the POM differs from the Maven Repository Layout path.
- One module in a multi-module build uses the wrong version or a parent POM cannot be resolved.
- Release version ends in `-SNAPSHOT`; Central reserves this suffix for development versions.
- Bundle contains multiple modules yet has a component with wrong GAV or colliding with already published coordinates.
- Publisher used the wrong account/token or the namespace does not belong to the active organization.

Cross-check three places:

1. The actual POM inside the bundle.
2. The directory path inside the ZIP by `groupId/artifactId/version`.
3. The PURLs in the status response or Deployment card.

For example, if the POM declares `com.acme.libs:acme-core:4.2.0`, the path inside the bundle must reflect those exact coordinates. Do not look only at the ZIP filename or deployment name; display names do not replace GAV.

If namespace permissions are at fault, check namespaces in Central Publisher Portal and authorized users. Authorization errors cannot be fixed by modifying JARs or regenerating checksums.

## 7. Checking POM Metadata

Central requires POMs to have accurate coordinates and project descriptive information. For a standard JVM library, verify these fields:

- `groupId`, `artifactId`, `version`, and `packaging`.
- `name`, `description`, and `url`.
- `licenses`.
- `developers`.
- `scm`: `connection`, `developerConnection`, `url`, and `tag` if applicable.
- Accurate dependencies so consumers resolve transitive dependencies properly.

Minimal POM example:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.acme.libs</groupId>
    <artifactId>acme-core</artifactId>
    <version>4.2.0</version>
    <packaging>jar</packaging>

    <name>Acme Core</name>
    <description>Core APIs for Acme libraries</description>
    <url>https://github.com/acme/acme-core</url>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
        </license>
    </licenses>

    <developers>
        <developer>
            <name>Acme Maintainers</name>
            <organization>Acme</organization>
        </developer>
    </developers>

    <scm>
        <connection>scm:git:https://github.com/acme/acme-core.git</connection>
        <url>https://github.com/acme/acme-core</url>
        <tag>v4.2.0</tag>
    </scm>
</project>
~~~

This is an illustrative example; replace with real project details. Do not add fake metadata just to pass validation. Inspect the POM generated for publishing/bundling, not only the source POM, because plugins may produce a different POM after interpolating properties or flattening.

You can run:

~~~bash
./mvnw help:effective-pom -Dverbose
~~~

With Gradle `maven-publish`, inspect the POM generated in `build/publications` or the corresponding publication output. If a module depends on a parent POM, verify the parent is published/resolvable or the consumer POM is processed according to the project's strategy.

## 8. Checking Sources, Javadoc, Signatures, and Checksums

For components with packaging other than `pom`, Central requires corresponding sources JAR and Javadoc JAR files. Deployed files require GPG/PGP `.asc` signatures; `.md5` and `.sha1` checksums are required per current requirements guidance, while `.sha256` and `.sha512` are supported but optional.

Example for a main artifact:

~~~text
acme-core-4.2.0.jar
acme-core-4.2.0.jar.asc
acme-core-4.2.0.jar.md5
acme-core-4.2.0.jar.sha1

acme-core-4.2.0-sources.jar
acme-core-4.2.0-sources.jar.asc
acme-core-4.2.0-sources.jar.md5
acme-core-4.2.0-sources.jar.sha1

acme-core-4.2.0-javadoc.jar
acme-core-4.2.0-javadoc.jar.asc
acme-core-4.2.0-javadoc.jar.md5
acme-core-4.2.0-javadoc.jar.sha1

acme-core-4.2.0.pom
acme-core-4.2.0.pom.asc
acme-core-4.2.0.pom.md5
acme-core-4.2.0.pom.sha1
~~~

Notes:

- Every published file needs a corresponding `.asc` signature, except checksum files.
- Checksum files do not need signatures.
- `.asc` files do not need checksum sidecars.
- Filenames, versions, and classifiers must match exactly.
- Sources/Javadoc of the exact module and version must be generated in that build.
- If signing fails, check the selected key, keyring, passphrase/secret injection, and signing task logs; never commit private keys to the repository.

GPG command to verify generated signatures:

~~~bash
gpg --verify acme-core-4.2.0.jar.asc acme-core-4.2.0.jar
gpg --verify acme-core-4.2.0.pom.asc acme-core-4.2.0.pom
~~~

Local signature verification checks only that the signature matches the file and key used; you must still verify the public key fingerprint according to your organization's trust process.

## 9. Common Issues in Maven Builds and Plugins

| Symptom | Investigation | Remedy |
| --- | --- | --- |
| Maven deploy succeeds yet Portal has no deployment | Check which plugin is actually used and target endpoint | Maven Deploy Plugin sends PUT per Maven layout; if using OSSRH compatibility service, manual upload endpoint may apply |
| Plugin reports credentials/server ID not found | Match `publishingServerId` in plugin against server `id` in `settings.xml` | Use identical ID, supply Portal user token in `settings.xml`/secret store |
| HTTP 401 | Wrong token, stale token, wrong username/password, or revoked token | Generate a new Portal user token and update secret; do not print credentials to logs |
| HTTP 403 | Check publish permissions, namespace, account, and namespace verification status | Confirm user is granted permission for the namespace; contact Support if permissions look right |
| Bundle created yet validation fails | Check POM, sources/Javadoc, signatures, checksums, and archive paths | Fix configuration/build output then create a new deployment |
| Multi-module release fails due to already published component | Check old modules being repackaged | Include only components needing release in bundle; with `central-publishing-maven-plugin`, review `ignorePublishedComponents`/`skipPublishing` for intended usage |
| Build SUCCESS yet release not `PUBLISHED` | Check `waitUntil` and `autoPublish` configuration | With `autoPublish=false`, publish the `VALIDATED` deployment in Portal; with automatic, continue polling until `PUBLISHED` |
| GPG signing task fails in CI | Check secret/keyring, pinentry, and non-interactive configuration | Configure signing key via secret management and suitable runner; never commit private keys |

For `central-publishing-maven-plugin`, the defaults are `autoPublish=false` and `waitUntil=validated`. If the plugin stops at `validated`, it means the bundle uploaded and passed validation; the publisher still needs the publish step. If `waitUntil=uploaded`, the plugin waits only for upload, and validation errors must be inspected separately in the Portal. Only use `waitUntil=published` together with `autoPublish=true` when the pipeline is authorized to release publicly automatically.

## 10. Common Issues in Gradle Publications

With Gradle, separate build task failures, publish PUT failures, and Portal validation failures:

~~~bash
./gradlew tasks --all
./gradlew publishToMavenLocal --info
# Example when the publishing repository is named maven
./gradlew publishAllPublicationsToMavenRepository --info
./gradlew dependencies --configuration runtimeClasspath
~~~

Actual publish task names are generated by Gradle from the publication and repository names; check the task list before running. `publishToMavenLocal` helps inspect POM and artifact publications locally, yet does not prove Central will accept the bundle.

Points to check:

- Does the publication include the main artifact, sources, and Javadoc properly?
- Does the generated POM have accurate GAV, licenses, developers, SCM, and dependencies?
- Does the Signing plugin sign all published artifacts/POMs?
- Are checksums generated for the exact files and in the right format?
- Are repository credentials pulled from a secret store and non-empty?
- Is the publication task targeting the right repository URL?
- Are there duplicate classifier artifacts or extraneous outputs?

Some Gradle configurations may generate checksums for `.asc` files themselves, inflating file counts. Central does not require checksums for signature files; if the build fails due to `.asc` checksums or the bundle has excessive extraneous files, review checksum plugins and publication configuration per Gradle/Sonatype documentation. Do not delete required files just to reduce file count.

## 11. Invalid or Incomplete Bundle ZIP

If using bundle upload, verify the ZIP before submitting:

~~~bash
unzip -t central-bundle.zip
unzip -l central-bundle.zip
~~~

The structure must follow Maven Repository Layout, for example:

~~~text
com/acme/libs/acme-core/4.2.0/
    acme-core-4.2.0.pom
    acme-core-4.2.0.pom.asc
    acme-core-4.2.0.pom.md5
    acme-core-4.2.0.pom.sha1
    acme-core-4.2.0.jar
    acme-core-4.2.0.jar.asc
    acme-core-4.2.0.jar.md5
    acme-core-4.2.0.jar.sha1
    acme-core-4.2.0-sources.jar
    acme-core-4.2.0-sources.jar.asc
    acme-core-4.2.0-sources.jar.md5
    acme-core-4.2.0-sources.jar.sha1
    acme-core-4.2.0-javadoc.jar
    acme-core-4.2.0-javadoc.jar.asc
    acme-core-4.2.0-javadoc.jar.md5
    acme-core-4.2.0-javadoc.jar.sha1
~~~

The paths above are examples. Do not place the entire structure under an arbitrary root folder if doing so shifts the Maven layout. Verify filenames, GAV, classifiers, and checksums after extraction, not only before creating the ZIP.

If archive upload fails, check the size. Central Publisher Portal currently allows archives up to 1 GB. If the ZIP is under the limit yet cannot be extracted, recreate the archive with a standard tool and verify CRC before sending. If the archive is valid and under the limit yet upload still fails, save logs and contact Central Support.

## 12. When a Deployment Is FAILED After Validation or During Publishing

Inspect the state and transition timestamps:

- If `FAILED` immediately after `VALIDATING`, prioritize checking Validation Results and `errors`; usually the bundle needs fixing.
- If the deployment reached `VALIDATED`, was published, and then became `FAILED`, inspect publishing/sync information and Central status. Do not assume a POM error if validation already succeeded.
- If state is `PUBLISHING`, keep polling; do not resend publish or upload duplicate bundles.
- If state is `PUBLISHED`, move on to checking artifact URLs, POM, checksums, and consumer resolution.
- If state remains stuck unusually long, check the Central Status Page and request timestamps; if services are healthy yet the deployment remains stuck, send Support the deployment ID.

An HTTP 204 from the publish command only indicates the request was accepted. Query status again to see whether the Portal transitioned to `PUBLISHING` or `PUBLISHED`. Do not mark a release complete based solely on the publish operation's HTTP response.

If a request times out, retain the deployment ID and call status before retrying. If status shows `PUBLISHING` or `PUBLISHED`, do not resend publish. If status is still `VALIDATED`, verify the decision and then consider the next action. Do not assume repeated requests are always harmless.

## 13. Consumers Cannot Find the Artifact After PUBLISHED

When the Portal reports `PUBLISHED` yet Maven/Gradle still reports it cannot resolve the dependency, separate three questions:

1. Does the artifact exist at the Maven Repository URL under the exact GAV?
2. Is the client accessing the right repository and using the right coordinates?
3. Have Central Search/index or mirrors/caches updated yet?

Example URLs for coordinates `com.acme.libs:acme-core:4.2.0`:

~~~text
https://repo.maven.apache.org/maven2/com/acme/libs/acme-core/4.2.0/acme-core-4.2.0.pom
https://repo.maven.apache.org/maven2/com/acme/libs/acme-core/4.2.0/acme-core-4.2.0.jar
~~~

Use `curl` to check directly:

~~~bash
curl --head \
  "https://repo.maven.apache.org/maven2/com/acme/libs/acme-core/4.2.0/acme-core-4.2.0.pom"
~~~

If the URL returns 404:

- Check exact `groupId`/`artifactId`/`version` and casing.
- Confirm Portal state is genuinely `PUBLISHED`, not `VALIDATED`/`PUBLISHING`.
- Wait for synchronization; re-check the repository directly after a period.
- Check whether a different classifier or packaging applies compared to the URL being tested.
- Check whether an internal mirror/proxy cached a negative result or has not synced yet.

If the URL returns 200 yet Maven/Gradle still fails to resolve, inspect `settings.xml`, repositories, `mirrorOf`, Gradle repository declarations, proxies, TLS, and local caches. With Maven you can run:

~~~bash
./mvnw -U -X dependency:get \
  -Dartifact=com.acme.libs:acme-core:4.2.0
~~~

Do not share raw `-X` logs if they may contain internal URLs or authentication info; sanitize before sending. With Gradle, use `dependencyInsight` and `--info` to see the chosen version/repository.

Central Support notes that if a release is public yet results still do not appear after 4 hours or show discrepancies, publishers can submit a support request with the deployment ID and publish timestamp. Search/indexing and the artifact repository are related systems, yet should not be treated as the same check.

## 14. Failures Due to Existing Versions or Multi-Module Bundles

Maven Central enforces immutability on published components. You cannot reuse the same GAV to replace a JAR/POM once a version is `PUBLISHED`. If a deployment contains an already published component, validation/publishing may fail due to collision or attempting to overwrite an existing component.

In multi-module projects:

- Check that each module has its own GAV and which modules actually need releasing.
- Do not re-include an already published parent POM or child artifact unless the plugin is configured to exclude existing components.
- Use a new release version for components needing fixes.
- Update the BOM to point to the newly tested set of versions.
- Write release notes stating clearly which modules changed and which stayed unchanged.
- Verify POMs of dependent modules point to the exact published versions.

With `central-publishing-maven-plugin`, the `ignorePublishedComponents` option can exclude previously published components from the bundle in certain multi-module workflows. Read the exact semantics of the plugin version in use and verify the bundle file list after exclusion; do not enable the option merely to mask a GAV mistake.

## 15. When to Keep a FAILED Deployment vs. When to Drop It

Do not automatically drop every `FAILED` deployment. Follow these principles:

| Situation | Action |
| --- | --- |
| Need Sonatype Support investigation | Keep deployment, save ID and evidence |
| Validation failed, team identified cause and saved evidence | Keep as long as needed for investigation; can drop afterward per internal policy |
| `FAILED` deployment needs no support, has no investigative value | Can drop if state/API permits and ID is verified |
| `VALIDATED` deployment team decides not to release | Drop after confirming exact deployment |
| `PUBLISHING` deployment | Wait for status; do not drop on assumptions |
| `PUBLISHED` deployment | Cannot use drop to retract a public component |

The Publisher API permits `DELETE` on deployments in `VALIDATED` or `FAILED`. If support is needed for a `FAILED` deployment, Sonatype recommends not dropping it because files attached to the deployment may be needed for investigation. Dropping a deployment does not remove `PUBLISHED` artifacts and is not a Maven Central rollback mechanism.

When re-releasing after fixing validation errors, create a new bundle and a new deployment. If the component is already `PUBLISHED`, release a new version per your project's versioning policy.

## 16. Preparing an Actionable Support Ticket

Before contacting Central Support, check the Central Status Page and relevant FAQ documentation. Then prepare a concise, reproducible information packet:

- Deployment ID, namespace, and GAV/PURLs.
- Latest state and timestamps.
- Verbatim `errors`/Validation Results contents.
- Build tool, plugin version, JDK, OS/runner, and publishing type.
- Steps performed prior to failure, endpoint, and HTTP status.
- Bundle ZIP or file list/sizes/checksums if requested by Support.
- Generated POM and sanitized logs.
- Retry attempts, changes made, and results of each attempt.
- Whether the Central Status Page shows a related incident.

Submit requests via [Sonatype Central Support](https://central.sonatype.org/pages/support/). Never send user tokens, passwords, private keys, passphrases, `Authorization` headers, or internal credentials. Sonatype explicitly states Support does not ask for these secrets; if sent by mistake, tokens may need to be revoked and accounts recovered.

## 17. Step-by-Step FAILED Handling Workflow

~~~mermaid
flowchart TD
    A["Pipeline or Portal reports error"] --> B["Record deployment ID, GAV, and timestamp"]
    B --> C["Read status and errors"]
    C --> D{"Current state?"}
    D -->|"PENDING / VALIDATING"| E["Wait and poll again"]
    D -->|"VALIDATED"| F["Cross-check PURL/GAV and decide publish/drop"]
    D -->|"PUBLISHING"| G["Check Central Status, keep polling"]
    D -->|"PUBLISHED"| H["Check artifact URL and consumer resolution"]
    D -->|"FAILED"| I["Read Validation Results and classify error"]
    I --> J{"Enough evidence to self-resolve?"}
    J -->|"Yes"| K["Fix build/bundle and create new deployment"]
    J -->|"No"| L["Keep deployment and contact Central Support"]
    K --> M["Re-validate and monitor status"]
    M --> N["Publish only when VALIDATED and approved"]
~~~

Keep the operational sequence consistent:

1. Record the initial state, ID, and errors.
2. Identify whether the failure lies in build, upload, validation, publishing, or consumer resolution.
3. Change one group of configurations directly tied to the evidence.
4. Rebuild and inspect the bundle locally before uploading.
5. Create a new deployment and monitor until final state.
6. Retain old `FAILED` deployments when needed for Support or audit.
7. After `PUBLISHED`, fetch the artifact and verify consumer resolution.

## 18. Checklist and Self-Check Questions

**Diagnostic checklist**

- [ ] Recorded deployment ID, namespace, GAV/PURLs, and timestamps.
- [ ] Fetched status via Publisher API or Portal UI.
- [ ] Read all `errors` and Validation Results.
- [ ] Pinpointed failure in build, upload, validation, publishing, or consumer resolution.
- [ ] Cross-checked GAV across POM, Maven layout, and PURLs.
- [ ] Checked sources/Javadoc, signatures, and checksums.
- [ ] Checked licenses, developers, SCM, and required POM metadata.
- [ ] Checked token/namespace if authorization errors occurred.
- [ ] Verified ZIP extracts cleanly, follows Maven layout, and is under size limits.
- [ ] Checked duplicate GAV/multi-module components.
- [ ] Kept `FAILED` deployment if Sonatype Support investigation is needed.
- [ ] Checked Central Status before concluding a service outage.
- [ ] Confirmed `PUBLISHED` and test-downloaded artifact after release.

**Question 1.** Does HTTP 201 after upload mean the component has appeared on Maven Central?

**Answer:** Not yet. HTTP 201 indicates the bundle was received and a deployment ID was created. You must monitor validation and publishing through to `PUBLISHED`.

**Question 2.** Does a `FAILED` state always mean the POM is wrong?

**Answer:** No. `FAILED` can occur during validation or publishing. Read the `errors` field and Validation Results to identify the stage and root cause.

**Question 3.** Why should you not immediately drop a `FAILED` deployment?

**Answer:** If Sonatype Support is needed, the deployment's files may be required for investigation. Keep the deployment, ID, and errors until you confirm support is unnecessary.

**Question 4.** What roles do the Sources JAR, Javadoc JAR, checksums, and signatures serve?

**Answer:** Sources/Javadoc help consumers read source code and documentation; checksums verify integrity; GPG/PGP signatures verify the file was signed with the publisher's key. Filenames and versions must match.

**Question 5.** Why might `BUILD SUCCESS` not yet mean `PUBLISHED`?

**Answer:** The plugin may wait only until `uploaded` or `validated`. With `autoPublish=false`, a `VALIDATED` deployment still waits for the publisher to click Publish. Read the actual state instead of inferring from build output.

**Question 6.** If the Portal reports `PUBLISHED` yet Maven still reports 404, what should you do?

**Answer:** Check the direct URL by GAV, confirm state, classifiers, and repository/mirrors. Wait for sync if needed; if still missing or inconsistent after the supported window, send Support the deployment ID and publish timestamp.

**Question 7.** Can a `PUBLISHED` JAR be fixed by re-uploading the same GAV?

**Answer:** No. Public components are immutable. Release a new version with the fix and update upgrade guidance.

---

## Official References

- [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/)
- [Sonatype — Central Publisher Portal Guide and Component Validation](https://central.sonatype.org/publish/publish-portal-guide/)
- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/)
- [Sonatype — Maven Central Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/)
- [Sonatype — Uploading a Deployment Bundle](https://central.sonatype.org/publish/publish-portal-upload/)
- [Sonatype — Support and Troubleshooting](https://central.sonatype.org/pages/support/)
- [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/)
- [Sonatype — What Happened to My Deployments?](https://central.sonatype.org/faq/what-happened-to-my-deployments/)
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html)

Sonatype documentation, endpoints, plugin options, and requirements can evolve over time. Check current Portal documentation and your actual plugin version before modifying pipelines. GAVs, URLs, deployment IDs, and filenames in examples are illustrative only.

**Operational principle:** A short message is only a starting clue for investigation. Retrieve the deployment ID, read state and `errors`, cross-check Validation Results against the exact bundle/POM, and only then choose a fix. Retain `FAILED` deployments when support is needed; mark a release complete only when status is `PUBLISHED` and consumers can resolve the exact artifact.
