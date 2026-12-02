# Identifying Legacy OSSRH Configuration and Why You Need to Migrate to Central Portal

## 1. Background and Service Status

OSSRH (OSS Repository Hosting) was a Maven Central publishing service based on Nexus Repository Manager 2 and the Staging API. The legacy workflow typically used `nexus-staging-maven-plugin`, `gradle-nexus/publish-plugin`, Maven `deploy`, or Gradle `maven-publish`, along with an OSSRH username/token and endpoints such as `oss.sonatype.org` or `s01.oss.sonatype.org`.

Sonatype announced that OSSRH reached end-of-life and shut down on **June 30, 2025**. OSSRH namespaces have been migrated to the Central Publisher Portal. From that point on, legacy OSSRH endpoints are no longer active publish targets. Publishers need to update their authentication method and upload workflow to send releases to the Central Publisher Portal. [Sonatype OSSRH Sunset Announcement](https://central.sonatype.org/publish/publish-manual/).

Central Publisher Portal is the system for managing namespaces, receiving deployments, performing validation, and publishing releases to Maven Central. To reduce disruption for publishers still using legacy plugins, Sonatype still provides the **Portal OSSRH Staging API Service**. This is a compatibility layer that re-implements part of the Nexus Repository Manager 2 Staging API and transfers deployments to the Portal; it is not the legacy OSSRH server turned back on.

Therefore, migration has two paths:

- **Migrate directly to Portal Publisher:** use Central Publishing Maven Plugin, bundle upload, or Portal Publisher API; for Gradle, choose a Portal-compatible community plugin or integrate the API directly.
- **Use the OSSRH Staging API compatibility service:** keep the legacy plugin during the transition period, replace the endpoint and token, and add a step to transfer the staging repository to the Portal.

The compatibility path can reduce initial changes, but it only supports part of the legacy API and has user/IP limitations. For long-term release systems, you should plan to gradually migrate to the Portal API or tools that support the Portal directly.

After this lesson, learners can:

1. Identify legacy OSSRH components that need to be changed.
2. Verify publisher permissions and namespaces on the Central Publisher Portal.
3. Choose a migration path suited to existing Maven, Gradle, and CI setups.
4. Replace the OSSRH token with a Portal user token and update endpoints.
5. Understand how to transfer a deployment from the compatibility service to the Portal.
6. Test a safe cutover and verify the release after publishing.
7. Troubleshoot 401 errors, deployments not appearing, failed staging repositories, and IP issues.

## 2. Distinguishing Legacy OSSRH, Portal, and Compatibility Service

| Component | Role | Status / Usage |
| --- | --- | --- |
| Legacy OSSRH servers (oss.sonatype.org, s01.oss.sonatype.org) | Legacy Nexus Repository Manager 2 Staging API and hosting | EOL and shut down as of June 30, 2025 |
| Central Publisher Portal | Manages namespaces, validation, deployments, and publishing to Central | Current publishing target |
| Portal OSSRH Staging API Service | Partial compatibility with Nexus 2 Staging API so legacy plugins can transfer deployments to the Portal | Still documented by Sonatype as a migration option |
| Central Portal User Token | Credential used for the Portal and compatibility service | Replaces legacy OSSRH token |
| Central Publishing Maven Plugin | Official Maven plugin that creates bundles and uploads directly to the Portal | Direct path for Maven |
| Community Gradle plugin / Portal API | Way to publish Gradle directly to the Portal | Sonatype does not currently provide an official Gradle plugin; check the support level of community plugins |

The compatibility service is only a partial implementation of the Nexus 2 Staging API. Do not assume every endpoint, feature, staging profile, or OSSRH plugin works identically to before. Sonatype lists tested compatible plugins including `gradle-nexus/publish-plugin`, `nexus-staging-maven-plugin`, Gradle `maven-publish`, and Maven `maven-deploy` (the two Maven-like plugins require calling a manual endpoint). [Compatibility service plugin list and limitations](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/).

## 3. Building an Inventory Before Making Changes

Do not start by editing an endpoint in a single build file. First, list all places where publishing may occur so no credentials or release jobs are missed.

### 3.1. Configuration Inventory

Check:

- `pom.xml`, parent POM, and release profiles.
- `settings.xml` for developers, runners, and CI.
- `build.gradle`, `build.gradle.kts`, `gradle.properties`.
- Configurations for `nexus-staging-maven-plugin`, `central-publishing-maven-plugin`, `maven-deploy`, or Gradle plugins.
- GitHub Actions, GitLab CI, Jenkinsfile, and internal pipelines.
- Scripts calling curl/API or commands to close/promote staging repositories.
- Repository URLs, `serverId`, staging profile IDs, and snapshot repository URLs.
- Maven Wrapper, Gradle Wrapper, and JDK/Maven/Gradle versions.

Search for legacy OSSRH endpoint strings:

```text
https://oss.sonatype.org
https://s01.oss.sonatype.org
https://oss.sonatype.org/service/local/staging/deploy/maven2/
https://s01.oss.sonatype.org/service/local/staging/deploy/maven2/
```

Also search for secret names or environment variables such as `OSSRH_USERNAME`, `OSSRH_PASSWORD`, `SONATYPE_USERNAME`, `SONATYPE_PASSWORD`, `NEXUS_USERNAME`, and `NEXUS_PASSWORD`. Variable names may vary by project; the goal is to find every credential currently in use.

### 3.2. Namespace and Publisher Inventory

Record:

| Information | What to Confirm |
| --- | --- |
| Namespace/groupId | Which OSSRH namespace is used for publishing |
| Account | The OSSRH account associated with the namespace |
| Publisher list | Who still needs publishing permissions |
| Artifact/version | Published GAVs and releases currently in development |
| Plugin | Which plugin is calling the Nexus 2 Staging API |
| CI egress IP | Whether the runner has a fixed IP or a changing IP |
| Release flow | At which steps upload, close, release, and cleanup are performed |
| Signing key | Fingerprint, where the private key is stored, and the maintainer |
| Consumer | Which Maven/Gradle projects need to be tested after migration |

Do not write tokens or private keys into the inventory. Only record the secret name, where it is managed, the owner, and the planned rotation date.

### 3.3. Classifying Workflows

Group projects by how they publish:

1. Maven using `nexus-staging-maven-plugin`.
2. Maven using `maven-deploy` or Maven repository PUT operations.
3. Gradle using `gradle-nexus/publish-plugin`.
4. Gradle using `maven-publish`.
5. Other tools calling the Nexus Staging API directly.
6. Projects already able to create bundles or call the Portal Publisher API.

This classification determines whether the compatibility service can be used in the short term or if more extensive build logic changes are required.

## 4. Verifying Account and Namespace on the Portal

### 4.1. Signing In with the Existing OSSRH Account

Sonatype instructs legacy publishers to sign in to the Central Publisher Portal using the **same username/password account** used with OSSRH. After signing in, open the Namespaces page and verify the namespaces/groupIds owned by the project.

Some legacy accounts only support OSSRH username/password. Signing in with Google/GitHub social login or a new Portal account may put the user into a different account, causing legacy namespaces not to appear. Verify the correct account before concluding a namespace is missing.

If you used the right account and still do not see the expected namespace, contact Central Support at central-support@sonatype.com and provide the namespace along with publisher account details. Do not self-register a duplicate namespace to replace the legacy namespace.

### 4.2. Do Not Re-register Legacy Namespaces

Namespaces are tied to groupId ownership and published component history. Sonatype does not allow a namespace to operate simultaneously under both the legacy OSSRH flow and the new Portal flow in order to preserve component immutability.

For existing OSSRH namespaces, check their status in the Portal and handle access according to Sonatype's instructions. If a namespace is missing or the account lacks permission, use Central Support to restore/map access. Do not change the `groupId` in the POM just to bypass an authentication error.

### 4.3. Checking Permissions and Child Namespaces

Confirm:

- The root namespace appears in the right account.
- Active publishers have access permissions.
- Child namespaces or additional groupIds are properly managed.
- The account can generate user tokens.
- The release POM uses a `groupId` belonging to a verified namespace.

If a team manages multiple namespaces or publishers, clearly document the owning account, administrators, and who is responsible for rotating tokens. Do not share a single personal token across multiple pipelines if they can be separated by publisher/CI owner.

## 5. Generating a Portal User Token and Replacing Credentials

### 5.1. Generating a New Token

Central Publisher Portal requires a user token to publish. In the Portal:

1. Sign in with an account that has permission to publish to the namespace.
2. Open the User Tokens page at https://central.sonatype.com/usertoken.
3. Select Generate User Token.
4. Set an identifiable name by project or pipeline and choose an appropriate expiration.
5. Save the token username/password into your secret manager immediately when displayed.
6. Check that secret access is granted only to release jobs.

The Portal does not let you view the secret again after closing the token creation dialog. If the token is lost, you need to generate a new token and update the secrets. [Guide to generating a Portal token](https://central.sonatype.org/publish/generate-portal-token/).

### 5.2. Distinguishing the Token from the Bearer Header

For the Maven plugin, place the token username/password in `settings.xml`; the plugin retrieves credentials by `serverId`. Do not manually Base64-encode the token when configuring a Maven server.

For the Portal Publisher API or the compatibility service's manual endpoints, HTTP requests use the `Authorization: Bearer ...` header, where the value is the Base64 encoding of the string `tokenUsername:tokenPassword`.

Example of generating the Bearer value in shell:

```bash
printf '%s' "$PORTAL_TOKEN_USERNAME:$PORTAL_TOKEN_PASSWORD" | base64
```

Then pass the generated value into the `Authorization: Bearer` header. Do not print the token username/password or the actual header to CI logs. Do not use the legacy OSSRH token; the compatibility service will return HTTP 401 if a request uses an OSSRH token instead of a Portal token.

### 5.3. Updating Secrets in CI

Store credentials in your CI platform's secret manager. Example new secret names:

```text
CENTRAL_PORTAL_TOKEN_USERNAME
CENTRAL_PORTAL_TOKEN_PASSWORD
```

These are only suggested names. Update all workflows, temporary settings files, and secret references. After a successful cutover, remove OSSRH credentials from pipelines and revoke/rotate legacy credentials per internal procedures.

## 6. Choosing a Migration Path

| Current Situation | Suitable Path | Main Changes |
| --- | --- | --- |
| Maven using nexus-staging-maven-plugin | Compatibility service first, or migrate straight to Central Publishing Maven Plugin | Replace token and endpoint; or replace plugin |
| Gradle using gradle-nexus/publish-plugin | Compatibility service | Replace nexusUrl, token, and snapshot URL; keep staging close flow |
| Gradle using maven-publish | Compatibility service with manual endpoint, or community plugin / Portal API | Replace URL, token, and add deployment transfer step |
| Maven using maven-deploy | Compatibility service with manual endpoint, or Portal Maven plugin | Replace URL/token; add step to transfer repository to Portal |
| Tool calling Nexus 2 API directly | Compatibility service if required endpoints are supported; otherwise migrate to Portal API | Evaluate each endpoint and replace client |
| Need full control over bundle/status | Portal Publisher API or bundle upload | Create bundle, upload, save deployment ID, and track status |

The compatibility service lets you preserve part of the legacy calling pattern, but Sonatype encourages plugins to gradually move to the Portal API. Sonatype does not yet have an official Gradle plugin for the Portal; the Gradle documentation lists community plugins and recommends that legacy OSSRH plugin users can use the compatibility service. [Current Gradle publishing documentation](https://central.sonatype.org/publish/publish-portal-gradle/).

## 7. Option A — Migrating Maven to Central Publishing Maven Plugin

This is the direct path for Maven projects. The plugin creates a bundle, generates checksums, and uploads to the Portal for validation.

### 7.1. Replacing the OSSRH Plugin

Example plugin configuration per current Sonatype documentation:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.sonatype.central</groupId>
      <artifactId>central-publishing-maven-plugin</artifactId>
      <version>0.12.0</version>
      <extensions>true</extensions>
      <configuration>
        <publishingServerId>central</publishingServerId>
        <deploymentName>${project.artifactId}-${project.version}</deploymentName>
      </configuration>
    </plugin>
  </plugins>
</build>
```

Version `0.12.0` is the version listed in Sonatype documentation at the time of writing. During actual migration, check the latest release notes and known issues before pinning a version. Current documentation also notes a known issue with Maven 4.x; do not assume the plugin works with Maven 4 until Sonatype confirms it is resolved.

The plugin does not automatically generate all bundle prerequisites. The project must still prepare the Sources JAR, Javadoc JAR, GPG signatures, and POM metadata per publishing requirements. By default, the plugin generates MD5, SHA-1, SHA-256, and SHA-512 checksums for files in the bundle.

### 7.2. Replacing Credentials in settings.xml

Declare a server ID matching `publishingServerId`:

```xml
<settings>
  <servers>
    <server>
      <id>central</id>
      <username>PORTAL_TOKEN_USERNAME</username>
      <password>PORTAL_TOKEN_PASSWORD</password>
    </server>
  </servers>
</settings>
```

The values above are placeholders. In CI, generate a temporary `settings.xml` from secret environment variables or a secret manager; do not commit tokens to the repository.

### 7.3. Build and Upload

Run:

```bash
./mvnw -B clean deploy
```

The plugin will create a bundle and upload it to the Portal. By default, the plugin waits for the deployment to reach the `VALIDATED` state; publishing still requires action in the Portal if `autoPublish` is not enabled.

During the pilot phase, keep manual publish mode so reviewers can inspect the deployment. Only enable `autoPublish` once release policies, approvals, and post-publish checks are established. If CI needs to wait until the artifact is actually published, use `autoPublish=true` together with `waitUntil=published`.

Example:

```xml
<configuration>
  <publishingServerId>central</publishingServerId>
  <autoPublish>true</autoPublish>
  <waitUntil>published</waitUntil>
</configuration>
```

Do not enable auto-publish just to make the pipeline turn green faster. First verify that the version, GAV, POM, signatures, and bundle are correct.

## 8. Option B — Keeping Nexus Staging Plugins via Compatibility Service

If a project is using a plugin already verified as compatible with the OSSRH Staging API, you can keep the current release structure during the transition period.

### 8.1. Replacing the Endpoint

Replace the legacy OSSRH server URL:

```text
https://s01.oss.sonatype.org
https://oss.sonatype.org
```

with the compatibility endpoint:

```text
https://ossrh-staging-api.central.sonatype.com
```

For Nexus 2 Staging API plugins, example `gradle-nexus/publish-plugin` configuration:

```kotlin
nexusPublishing {
    repositories {
        sonatype {
            nexusUrl.set(
                uri("https://ossrh-staging-api.central.sonatype.com/service/local/")
            )
            snapshotRepositoryUrl.set(
                uri("https://central.sonatype.com/repository/maven-snapshots/")
            )
        }
    }
}
```

After replacing the endpoint and Portal token, legacy repository publish/close commands can continue working within the compatible subset of the API. The repository is transferred to the Central Publisher Portal when the staging repository is closed.

### 8.2. Replacing the Token and Server ID

If the plugin uses `serverId` to read credentials from Maven settings, keep that ID if the plugin still requires it, but replace the username/password with the Portal user token. If the plugin uses Gradle properties or CI variables, replace the corresponding credential source.

Do not keep both the OSSRH token and Portal token under the same variable name without distinguishing them. Name them clearly so the new pipeline does not accidentally use legacy credentials.

### 8.3. Checking Close/Release Behavior

In the legacy flow, closing a staging repository could be understood as preparing for release. Through the compatibility service, closing sends the repository to the Central Publisher Portal; the final publishing state is managed in the Portal.

After closing:

1. Open Central Publisher Portal Deployments.
2. Locate the corresponding deployment.
3. Verify the namespace, GAV, and deployment name.
4. Wait for validation.
5. Publish or drop the deployment based on results and approval.

Do not assume a legacy release command means the artifact is already publicly available on Maven Central. Check the Portal status until `PUBLISHED` and verify the artifact URL.

## 9. Option C — Maven-like API and Manual Endpoints

Some plugins only send `PUT` requests to a Maven repository path, such as Maven `maven-deploy` or Gradle `maven-publish`. These requests do not explicitly signal when a deployment starts and ends. The compatibility service groups staging repositories by client IP; therefore, a manual transfer step must be added.

### 9.1. Replacing the Repository URL

Example Gradle `maven-publish`:

```kotlin
publishing {
    repositories {
        maven {
            name = "ossrhStagingApi"
            url = uri(
                "https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/"
            )
            credentials {
                username = providers.gradleProperty("portalTokenUsername").orNull
                password = providers.gradleProperty("portalTokenPassword").orNull
            }
        }
    }
}
```

This is the repository URL for uploading files in Maven layout. It does not automatically move the deployment into the Portal.

### 9.2. Transferring the Default Repository to the Portal

After upload completes, CI calls:

```http
POST https://ossrh-staging-api.central.sonatype.com/manual/upload/defaultRepository/<namespace>
Authorization: Bearer <base64-token-username:token-password>
```

`<namespace>` is the namespace shown on the Namespaces page of the account that generated the Portal token. This request needs to be called from the same IP that uploaded the artifacts. Place it immediately after the publish command in the same job/runner to avoid a different egress IP.

The endpoint supports `publishing_type`:

- `user_managed` (default): transfers the deployment into the Portal for users to inspect and publish/drop in the UI.
- `automatic`: transfers the deployment and requests the Portal to auto-publish if validation succeeds.
- `portal_api`: only transfers the deployment to the Portal; the workflow continues using the Publisher API to read status.

On the first migration, prefer `user_managed` or `portal_api` to retain review control before publishing.

### 9.3. Finding the Repository If defaultRepository Is Not Called Immediately in the Job

If CI cannot call the default endpoint after upload, search for the staging repository:

```http
GET https://ossrh-staging-api.central.sonatype.com/manual/search/repositories?ip=any&profile_id=<namespace>
Authorization: Bearer <base64-token-username:token-password>
```

The response contains the repository key and may include `portal_deployment_id`. Use the repository key to call:

```http
POST https://ossrh-staging-api.central.sonatype.com/manual/upload/repository/<repository-key>
Authorization: Bearer <base64-token-username:token-password>
```

If a repository failed and you do not intend to upload it, clean up using:

```http
DELETE https://ossrh-staging-api.central.sonatype.com/manual/drop/repository/<repository-key>
Authorization: Bearer <base64-token-username:token-password>
```

Only drop a repository after confirming the exact repository key and being certain its contents do not need to be transferred to the Portal. Dropping a staging repository in the compatibility service does not automatically drop a deployment already transferred to the Central Publisher Portal; they are two separate services.

### 9.4. IP and User Limitations

The compatibility service currently has limitations that must be factored into CI design:

- Staging repositories are per-user; multiple accounts uploading into the same staging repository are not supported.
- With the Maven-like API, staging repositories are separated by IP.
- Deployments only appear in the Portal after the staging repository is closed or manually uploaded using a manual endpoint.
- Once transferred to the Portal, a deployment cannot be edited; you must drop it and create a new deployment if the bundle is wrong.

Therefore, use one publisher account and one stable runner/egress IP for a single upload. Do not split modules of the same release across multiple runners with different IPs if the plugin relies on the Maven-like API.

## 10. Option D — Migrating Directly to the Portal Publisher API

If you need explicit control over the deployment lifecycle or the current plugin is incompatible, you can build a bundle and call the Portal Publisher API.

General flow:

1. Build POM, JAR, Sources, Javadoc, signatures, and checksums.
2. Package the files in Maven repository layout into `central-bundle.zip`.
3. Upload the bundle via `POST /api/v1/publisher/upload`.
4. Save the deployment ID immediately upon receiving HTTP 201.
5. Call `POST /api/v1/publisher/status?id=<deployment-id>` to monitor.
6. When `VALIDATED`, publish via the API or Portal UI according to the publishing type.
7. Wait for `PUBLISHED` and verify the public artifact.

Upload example:

```bash
curl --fail --show-error \
  --request POST \
  --header "Authorization: Bearer $PORTAL_BEARER" \
  --form "bundle=@central-bundle.zip" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=report-core-1.4.0"
```

Status example:

```bash
curl --fail --show-error \
  --request POST \
  --header "Authorization: Bearer $PORTAL_BEARER" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
```

Status results include `PENDING`, `VALIDATING`, `VALIDATED`, `PUBLISHING`, `PUBLISHED`, and `FAILED`. If an upload times out after sending the body but before receiving the ID, check for the deployment in the Portal before retrying; do not blindly resend the bundle.

## 11. Migration Testing Plan

### 11.1. Selecting a Pilot Project

Choose a library with:

- Confirmed namespace and publisher access.
- Few modules and transitive dependencies.
- A build that can run independently in CI.
- Existing consumer tests.
- An unpublished test/release candidate version.

Avoid picking the largest project or the most critical production release for the first attempt.

### 11.2. Pre-upload Checks

Before calling the Portal:

- Confirm the GAV and namespace.
- Check POM, license, SCM, and developer metadata.
- Generate JAR, Sources JAR, and Javadoc JAR.
- Verify signatures and fingerprint.
- Verify checksums.
- Ensure there are no out-of-policy SNAPSHOT dependencies.
- Archive the bundle and checksums for reference.
- Record the commit SHA, CI run ID, and deployment name.

### 11.3. Testing in Manual Mode

For the Maven plugin, leave `autoPublish` as default `false`. For the compatibility service, use `user_managed` or `portal_api`. For the API, upload and wait for `VALIDATED`.

Verify:

1. The deployment appears in the Central Publisher Portal.
2. The namespace and GAV are correct.
3. Validation has no errors.
4. The bundle contains the expected artifacts and metadata.
5. Consumer tests can resolve from the manual testing endpoint if you need to test the candidate before publishing.

Do not use `autoPublish` on the first run without an approval gate. Do not pick a previously published version to re-test with different contents.

### 11.4. Controlled Publish and Post-Publish Verification

After reviewer approval:

1. Publish the `VALIDATED` deployment.
2. Monitor until `PUBLISHED`.
3. Check POM/JAR/Sources/Javadoc on Maven Central.
4. Verify checksums/signatures.
5. Run a Maven/Gradle consumer in a clean environment.
6. Record the deployment ID, checksums, fingerprint, and release record.

If validation is `FAILED`, read the errors and fix the build. Keep the `FAILED` deployment if Central Support needs to investigate; do not drop it before saving evidence.

## 12. Production Cutover

After a successful pilot, migrate projects or project groups on a controlled schedule.

### 12.1. Before Cutover

- [ ] All legacy OSSRH endpoints have been inventoried.
- [ ] Namespace and publisher access on the Portal have been confirmed.
- [ ] A Portal user token has been generated and stored securely.
- [ ] The build plugin/compatibility path has been tested on a pilot.
- [ ] Manual endpoints have been added if using the Maven-like API.
- [ ] A fixed runner/IP is in place if required by the compatibility service.
- [ ] The release version and artifact candidate have been verified.
- [ ] Someone is assigned to monitor the Portal deployment.
- [ ] A plan exists to halt the release if upload or validation fails.

### 12.2. During Cutover

1. Pause parallel release jobs for the same namespace/GAV.
2. Update the endpoint and credentials in a reviewed change.
3. Run preflight checks confirming server ID, token secret reference, and version.
4. Run the release job for the selected candidate.
5. Confirm the deployment appears in the Portal.
6. Monitor validation and publish only after approval.
7. Verify public artifacts and consumer resolution.
8. Record the outcome, timestamp, and deployment ID.

### 12.3. Controlled Rollback

OSSRH has shut down, so there is no rollback option to legacy OSSRH servers. If the migration fails:

- Stop the publish job and keep the release unpublished.
- Revert to a known-good Portal configuration or temporarily switch to bundle/API upload.
- Do not submit the same GAV through multiple paths when it is unclear whether the previous deployment was created.
- If a deployment was already created, query its status and handle that specific deployment.
- If the deployment is already `PUBLISHED`, do not attempt to overwrite it; fix it with a new version per versioning policy.

Rollback here means returning to a verified Portal publishing path or pausing the release, not reverting to OSSRH endpoints.

## 13. Common Post-Migration Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| HTTP 401 | Still using OSSRH token or wrong Portal token | Generate a Portal user token and replace the secret |
| Namespace does not appear | Signed into wrong account, used a different social login, or missing publisher access | Use legacy OSSRH username/password; if still missing, contact Central Support |
| HTTP 403 on upload | Account lacks namespace permission or wrong endpoint/config | Check namespace and publisher permissions |
| Build succeeds but no deployment in Portal | Maven-like API did not call the manual upload endpoint | Call POST /manual/upload/defaultRepository/<namespace> or search repository key and upload |
| Deployment split into multiple parts | Runner used multiple egress IPs when uploading via Maven-like API | Use one stable IP for the entire publish |
| Staging repository stuck | Unhandled legacy repository in compatibility service | Search repository by namespace/IP; only drop the exact failed repository |
| Dropped Portal deployment but staging still remains | The two services have separate lifecycles | Clean up the staging repository and Portal deployment independently |
| Legacy plugin calls unsupported endpoint | Compatibility service only re-implements part of Nexus 2 API | Change plugin or integrate Portal Publisher API |
| Validation error after transfer | Bundle missing POM, signature, checksum, or metadata | Fix the build and create a new deployment |
| Upload timeout with no deployment ID | Response lost after Portal received the bundle | Look up the deployment in the Portal before retrying |
| Maven plugin fails with Maven 4 | Known issue in the plugin version currently documented | Use a verified compatible Maven version or wait for a plugin fix |

When reporting errors to Sonatype, send the plugin name, `pom.xml`/`build.gradle` configuration, error message, and logs stripped of credentials. Do not send Portal tokens, OSSRH tokens, private keys, or passphrases.

## 14. Post-Cutover: Cleanup and Operations

After the project publishes stably through the Portal:

- Remove legacy OSSRH endpoints from build scripts and CI variables.
- Remove OSSRH tokens from the secret store or mark them as retired.
- Maintain Portal tokens according to rotation/expiration policies.
- Update release documentation, runbooks, and maintainer onboarding.
- Document the plugin version, Maven/Gradle version, and compatibility path in use.
- Consider migrating from the compatibility service to the Portal API or an evaluated community plugin.
- Periodically review publisher permissions and remove accounts that are no longer needed.
- Record the deployment ID, GAV, checksums, signing fingerprint, and release provenance.
- Keep consumer repository configurations pointing to Maven Central; typical consumers do not need to change just because the publisher changed upload systems.

The compatibility service is a migration bridge. Over time, reduce reliance on Nexus 2 assumptions such as staging profiles, IP-based grouping, and legacy close/release commands.

## 15. Migration Diagram

```mermaid
flowchart TD
    A["Inventory OSSRH endpoints, plugins, tokens, namespaces"] --> B["Verify namespace and publishers on Portal"]
    B --> C["Generate Portal user token"]
    C --> D{"Choose migration path"}
    D --> E["Portal Maven plugin / API / bundle"]
    D --> F["OSSRH Staging API compatibility"]
    E --> G["Pilot: upload and validation"]
    F --> H["Replace endpoint + token + manual transfer if needed"]
    H --> G
    G --> I{"Deployment VALIDATED?"}
    I -- "No" --> J["Fix config/bundle and retry"]
    J --> G
    I -- "Yes" --> K["Approval and publish"]
    K --> L["Verify on Maven Central"]
    L --> M["Cutover and retire OSSRH secrets"]
```

## 16. Overall Migration Checklist

### Account and Namespace

- [ ] Signed in to Portal using the right OSSRH account.
- [ ] Legacy namespace appears and publisher access is valid.
- [ ] No duplicate namespace registered.
- [ ] Portal user token created, stored, and granted proper access.
- [ ] Central Support contacted if namespace/user is missing.

### Build and CI

- [ ] Legacy Maven/Gradle plugins and endpoints inventoried.
- [ ] Direct Portal path or compatibility service chosen.
- [ ] OSSRH token replaced with Portal token.
- [ ] Legacy OSSRH URLs replaced.
- [ ] If using Maven-like API, manual upload endpoint added.
- [ ] If using compatibility service, IP and publisher account controlled.
- [ ] Signing, checksums, Sources/Javadoc, and POM metadata still generated properly.
- [ ] Release jobs only receive credentials in protected environments.

### Pilot and Cutover

- [ ] Pilot run executed with an unpublished candidate.
- [ ] Deployment visible in Portal.
- [ ] Validation passed and reviewer inspected.
- [ ] Correct deployment published.
- [ ] Artifact accessible from Maven Central.
- [ ] Maven/Gradle consumer resolution and tests succeeded.
- [ ] Release record includes deployment ID, GAV, checksums, and fingerprint.
- [ ] Legacy OSSRH endpoints/secrets retired.

## 17. Exercises and Self-Assessment Questions

### Exercise 1 — Inventorying an OSSRH Project

A Maven project uses `nexus-staging-maven-plugin`, while a Gradle project uses `maven-publish`. Inventory the endpoints, server ID, token, namespace, CI runner/IP, and close/release steps. Classify the migration path for each project.

### Exercise 2 — Migrating the Nexus Staging Plugin

Replace the legacy OSSRH endpoint with `https://ossrh-staging-api.central.sonatype.com/service/local/`, replace credentials with a Portal token, run upload/close, and verify the deployment appears in the Portal. Explain why the close operation does not by itself prove the release is `PUBLISHED`.

### Exercise 3 — Adding the Manual Endpoint

With Gradle `maven-publish`, configure the compatibility service repository and add `POST /manual/upload/defaultRepository/<namespace>` after upload. Describe how to use the search endpoint if CI cannot call the default endpoint in the same job.

### Exercise 4 — Handling IPs and Stuck Repositories

A pipeline uploads modules from two runners with different IPs and does not see a single unified deployment. Explain how the compatibility service groups staging repositories, how to find the repository using `ip=any`, and how to transfer the right repository key to the Portal.

### Exercise 5 — Direct Migration Using the Maven Plugin

Replace the OSSRH plugin with `central-publishing-maven-plugin`, configure the Portal token in `settings.xml`, generate Sources/Javadoc/signatures, and run `mvn deploy`. Check the `VALIDATED` state, publish with approval, and verify the public artifact.

### Self-Assessment Questions

1. On what date did OSSRH end operations?
2. How does the Central Publisher Portal differ from the OSSRH Staging API compatibility service?
3. Why cannot a Portal token be substituted with a legacy OSSRH token?
4. Why is it necessary to verify the correct account before concluding a namespace is lost?
5. Which plugin is suitable for publishing Maven directly to the Portal?
6. Why does Gradle `maven-publish` require a manual endpoint when using the compatibility service?
7. Why are Maven-like staging repositories grouped by IP?
8. What can `portal_deployment_id` be used for after upload?
9. How do dropping a staging repository and dropping a Portal deployment differ?
10. Why can rollback not revert to legacy OSSRH endpoints?
11. What checks need to be completed before enabling `autoPublish`?
12. Do consumers using Maven Central have to change their repository URL after migration?

Migration is complete when the publisher has verified the namespace and access permissions, the pipeline uses a valid Portal token/endpoint, the deployment appears and passes validation, the release is published, and consumers can download the right artifact. The compatibility service can reduce immediate changes; the long-term plan should aim for a direct Portal workflow with clear deployment IDs, validation, and provenance.

## 18. Official References

- [Sonatype — OSSRH Sunset](https://central.sonatype.org/publish/publish-manual/): OSSRH shutdown date, migrated namespaces, and options for publishing via the Portal.
- [Sonatype — Publishing By Using the Portal OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/): compatibility endpoint, tested plugins, manual endpoints, IP/user limitations.
- [Sonatype — Publishing By Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): Central Publishing Maven Plugin, credentials, bundles, and validation.
- [Sonatype — Publishing By Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/): Gradle support status, community plugins, and compatibility API.
- [Sonatype — Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/): generating user tokens and storing credentials.
- [Sonatype — Register a Namespace](https://central.sonatype.org/register/namespace/): existing OSSRH namespaces, publisher accounts, and namespace verification.
- [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/): bundle upload, deployment status, publish/drop, and manual testing.
- [Sonatype — What Happened To issues.sonatype.org?](https://central.sonatype.org/faq/what-happened-to-issues-sonatype-org/): Central Support and support workflow changes.

Plugins and endpoints are subject to change. When performing an actual migration, check the latest Sonatype documentation, plugin release notes, and known issues for the exact Maven/Gradle versions in use.
