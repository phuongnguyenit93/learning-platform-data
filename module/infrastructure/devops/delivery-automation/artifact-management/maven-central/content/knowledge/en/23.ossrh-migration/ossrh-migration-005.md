# Choosing Direct Publishing via the Portal or a Supported Compatibility Mechanism

OSSRH (OSS Repository Hosting) was previously Sonatype's service for receiving artifacts, creating staging repositories, closing staging, and releasing to Maven Central. This service reached end-of-life and was shut down on **June 30, 2025**. Legacy addresses such as `https://oss.sonatype.org` and `https://s01.oss.sonatype.org` are no longer publish targets. OSSRH namespaces have been migrated to the Central Publisher Portal, so every legacy pipeline must choose a new publishing path.

There are two primary migration directions:

- **Migrate directly to Central Publisher Portal:** use the Central Publishing Maven Plugin, package a bundle and upload via the Portal UI, or call the Publisher API. This is the right direction for new pipelines and long-term integration.
- **Use the OSSRH Staging API compatibility service:** replace legacy OSSRH endpoints with a partial compatibility service for the Nexus Repository Manager 2 Staging API. This lets legacy plugins keep working with fewer changes, though it has plugin, user, and IP limitations; it is not legacy OSSRH restarted.

This lesson belongs to the **OSSRH Migration** chapter of the JVM library management and publishing to Maven Central curriculum. The goal is to choose the right method based on build tool and migration needs, replace credentials/endpoints, complete the step of transferring deployments into the Portal, and verify releases.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the EOL status of OSSRH and distinguish legacy endpoints from the Central Publisher Portal.
2. Choose between direct Portal publishing and the OSSRH Staging API compatibility service.
3. Identify Sonatype-tested plugins compatible with the Staging API.
4. Configure Central Publishing Maven Plugin and a Portal user token.
5. Migrate Nexus 2 Staging API plugins to the compatibility endpoint.
6. Complete the manual upload step when using Maven or Gradle with the Maven deploy API style.
7. Explain the difference between a staging repository key and a Portal deployment ID.
8. Handle user/IP limitations, staging repository errors, and deployment states.
9. Update SNAPSHOT publishing paths separately from release paths.
10. Plan a verified migration with the ability to roll back build configuration upon errors.

## 2. OSSRH Has Shut Down: What Changed?

Sonatype announced OSSRH's EOL date as June 30, 2025. After this date, the OSSRH service is no longer operational; OSSRH namespaces were migrated to the Central Publisher Portal. Publishers can sign in to the Portal with the same username/password account used for OSSRH. If namespaces do not appear after signing in, contact Central Support to verify publish permissions. [Sonatype — OSSRH Sunset](https://central.sonatype.org/pages/ossrh-eol/) and [Announcement of the End-of-Life Sunset Date for OSSRH](https://central.sonatype.org/news/20250326_ossrh_sunset/).

| Legacy Component | Status After EOL | Migration Action |
| --- | --- | --- |
| `https://oss.sonatype.org` | Shut down | Replace with Portal or compatibility service |
| `https://s01.oss.sonatype.org` | Shut down | Replace with Portal or compatibility service |
| OSSRH Staging Repository Manager 2 | Legacy service EOL | Use Portal deployment or compatibility layer |
| OSSRH user token | Cannot authenticate to Portal | Generate a new Portal user token |
| OSSRH namespace | Migrated | Check namespace and permissions in Portal |
| Central Publisher Portal | Current publishing service | Use for new releases |
| OSSRH Staging API compatibility service | Transitional service still documented | Use when needing to keep tested Nexus 2 plugins |

**Do not confuse the two token types.** The compatibility service is a Central Publisher Portal service and requires a Portal user token. If you continue using a legacy OSSRH token, requests may receive HTTP 401. Generate a token from the Portal and update CI secrets before running publish. [Sonatype — Portal OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/).

## 3. Two Migration Paths

### 3.1. Publishing Directly via Central Publisher Portal

The Portal provides three main integration methods:

- **Central Publishing Maven Plugin:** Maven invokes the deploy lifecycle, and the plugin packages artifacts into a bundle, uploads, and monitors validation.
- **Bundle upload:** the build tool creates a ZIP following Maven Repository Layout; the publisher uploads via the Portal UI or API.
- **Publisher API:** CI calls the HTTP API to upload a bundle, obtain a deployment ID, monitor status, and publish.

Advantages:
- **Publisher API:** CI calls the HTTP API to upload a bundle, obtain a deployment ID, monitor status, and publish.

With the direct API, CI sends a ZIP in Maven Repository Layout under multipart field `bundle` to the endpoint:

```text
POST https://central.sonatype.com/api/v1/publisher/upload
```

A successful upload returns HTTP 201 and a `text/plain` body containing the deployment UUID. Use that UUID with the status endpoint to monitor validation/publish. This is the Portal's bundle/deployment model, different from how the compatibility service receives multiple PUT requests per file.

Advantages:

- Uses the Portal's current protocol and deployment model.
- Does not depend on the Nexus 2 staging repository model.
- Can store the deployment ID directly in the release record.
- Clearly separates upload, validation, and publish.
- Well-suited for standardizing new pipelines and reducing reliance on the compatibility layer.

This is the preferred option when the build can be updated. [Sonatype — Maven Publishing](https://central.sonatype.org/publish/publish-portal-maven/) and [Sonatype — Publisher API](https://central.sonatype.org/publish/publish-portal-api/).

### 3.2. Keeping Legacy Plugins via the OSSRH Staging API Compatibility Service

The compatibility service is a **partial reimplementation** of the OSSRH/Nexus Repository Manager 2 Staging APIs. It forwards a subset of Nexus 2 operations to the Central Publisher Portal so legacy plugins can continue using most of their workflow.

Replacement endpoint:

```text
https://ossrh-staging-api.central.sonatype.com
```

Use this path when:

- The project uses a Nexus staging plugin already tested by Sonatype.
- You cannot immediately switch to bundle upload or the Portal API.
- You need to minimize changes across many repositories or release pipelines.
- The pipeline can satisfy the compatibility service's user and IP limitations.

The compatibility service does not guarantee every OSSRH plugin will work. It is a re-implemented API subset; check the plugin against the compatibility list and test on a non-production pipeline before migrating all projects.

### 3.3. Quick Selection Table

| Situation | Suitable Path | Reason |
| --- | --- | --- |
| Maven project able to update configuration | Central Publishing Maven Plugin | Direct Portal path, documented by Sonatype |
| Build can produce an independent ZIP or uses another build tool | Bundle upload or Publisher API | No Nexus 2 plugin required |
| Using `nexus-staging-maven-plugin` | Compatibility service for transition, then consider Portal Maven plugin | Sonatype has tested this plugin with the compatibility service |
| Using `gradle-nexus/publish-plugin` | Compatibility service | Plugin uses Nexus 2 Staging API |
| Using plain Gradle `maven-publish` | Compatibility API with manual endpoint, or JReleaser/community plugin | Maven-like PUT API does not automatically finalize a deployment |
| Need Gradle publishing directly to Portal API | JReleaser or suitable community plugin | Sonatype does not yet have an official Gradle plugin |
| Custom plugin or not in tested list | Portal API or bundle upload; if using compatibility, test separately | Avoid assuming the API subset supports all behaviors |

## 4. Which Plugins Have Been Tested with the Compatibility Service?

Sonatype documentation lists the tested plugins:

| Plugin/Tool | Status in Sonatype Docs | Notes |
| --- | --- | --- |
| `gradle-nexus/publish-plugin` | Tested | Uses Nexus 2 Staging API; change endpoint and Portal token |
| `nexus-staging-maven-plugin` | Tested | Uses Nexus 2 Staging API; change endpoint and Portal token |
| Gradle built-in `maven-publish` | Tested | Must call manual endpoint to transfer repository to Portal |
| Maven built-in `maven-deploy` | Tested | Must call manual endpoint to transfer repository to Portal |
| `rife2/bld` | Not yet tested by Sonatype; project declares compatibility | Verify workflow yourself and contact authors on errors |

This list is subject to change. Before migrating, check the current Staging API documentation page and notify Sonatype if an unlisted plugin has a working example. When submitting bug reports, attach the plugin name, `pom.xml`/`build.gradle` configuration, errors, and build logs stripped of secrets. [Sonatype — Plugins Tested For Compatibility](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/).

## 5. How Authentication Works After Migration

Both the direct Portal and the compatibility service require a Portal user token. Generate a token in the Central Publisher Portal and save the token's username/password in a secret manager.

For Maven, the server ID in `pom.xml` must match the server ID in `settings.xml`:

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

For compatibility plugins, keep the exact server ID referenced by the plugin, but replace the credential values with the Portal user token. Do not use the old OSSRH token.

For manual endpoints, the authentication header is:

```http
Authorization: Bearer <BASE64_PORTAL_TOKEN_USERNAME_COLON_PASSWORD>
```

The Base64 string is formed from the Portal token username, a colon, and the token password. Do not print the header to logs, do not commit tokens to POM/build scripts, and do not share a publish token with jobs that only read dependencies.

## 6. Migrating Maven to Central Publisher Maven Plugin

For Maven projects, the simplest direct approach is usually replacing the legacy Nexus staging configuration with Central Publishing Maven Plugin.

### 6.1. Plugin Configuration

In the root POM or appropriate module:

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
        <autoPublish>false</autoPublish>
        <waitUntil>validated</waitUntil>
        <deploymentName>telemetry-core-1.4.0</deploymentName>
      </configuration>
    </plugin>
  </plugins>
</build>
```

`0.12.0` is the version published in Sonatype documentation at the time of writing. Pin a version tested with your project's Maven/JDK. The plugin uses server ID `central` to retrieve the Portal token from `settings.xml`.

Run:

```bash
mvn -B clean deploy
```

The plugin creates a bundle from staged components, uploads it to the Portal, and waits for validation per `waitUntil`. With `autoPublish=false`, a deployment that passes validation waits for an authorized user to publish in the Portal. When you want CI to auto-publish, you can set `autoPublish=true` and `waitUntil=published`.

### 6.2. What the Plugin Does Not Automatically Do

Central Publishing Maven Plugin generates checksums for files in the bundle by default, but does not generate every prerequisite of a valid release. The pipeline must still prepare:

- A POM with required metadata.
- Sources JAR and Javadoc JAR.
- GPG signatures or required signatures.
- Artifacts with the proper GAV and Maven Repository Layout.
- Verified namespace and publish permissions.

Switching plugins does not automatically guarantee the bundle meets all requirements. Run release validation in the Portal and address Validation Results before making it public. [Sonatype — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/).

### 6.3. Do Not Leave OSSRH URLs in distributionManagement

Find and remove old URLs from publish configuration. If the POM still declares `distributionManagement` for OSSRH, update it as required by the Portal plugin or remove unused configuration. Do not let one pipeline invoke both the Portal plugin and the legacy Nexus staging plugin for the same release; that can create two hard-to-reconcile upload streams.

## 7. Using the Compatibility Service with Nexus 2 Plugins

If you cannot replace the plugin yet, keep the existing workflow and change the endpoint.

### 7.1. gradle-nexus/publish-plugin

In `build.gradle.kts`, change the Nexus URL:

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

Replace OSSRH credentials with the Portal token in the plugin's credentials config or Gradle properties/secret store. Then run the workflow as before. The repository will be sent to the Central Publisher Portal when the close staging repository operation runs.

### 7.2. nexus-staging-maven-plugin

This plugin has also been tested by Sonatype. Update the Nexus Staging API URL from `https://oss.sonatype.org` or `https://s01.oss.sonatype.org` to the compatibility service:

```xml
<plugin>
  <groupId>org.sonatype.plugins</groupId>
  <artifactId>nexus-staging-maven-plugin</artifactId>
  <version>...</version>
  <extensions>true</extensions>
  <configuration>
    <nexusUrl>https://ossrh-staging-api.central.sonatype.com/service/local/</nexusUrl>
    <serverId>central</serverId>
  </configuration>
</plugin>
```

`...` represents the plugin version already pinned by the project; use the existing version configuration after verifying compatibility. `serverId` must match the server containing the Portal token in Maven settings.

When the plugin closes the staging repository, the compatibility service transfers the contents to the Central Publisher Portal. Track the new deployment in the Portal and complete manual/automatic publishing per configuration.

### 7.3. Nexus Staging Plugin Flow

```mermaid
sequenceDiagram
    participant CI as Maven/Gradle CI
    participant API as OSSRH Staging API
    participant Portal as Central Publisher Portal
    participant Central as Maven Central
    CI->>API: Upload artifacts
    CI->>API: Close staging repository
    API->>Portal: Transfer deployment
    Portal->>Portal: Validate bundle
    Portal-->>CI: Deployment visible
    Portal->>Central: Publish after approval/automatic
```

The compatibility service only transfers the deployment to the Portal; it does not turn legacy OSSRH hosts back into an active service. Once the deployment appears in the Portal, its status and publish/drop actions belong to the Portal.

## 8. Maven deploy and Gradle maven-publish Need Manual Endpoints

Built-in Maven `maven-deploy` and built-in Gradle `maven-publish` send individual files via multiple HTTP PUT requests following Maven repository layout. These requests do not automatically tell the service when a deployment starts or finishes. Therefore, changing only the URL is not enough for the deployment to appear in the Central Publisher Portal.

### 8.1. Changing the Repository URL

Endpoint for the Maven-like API:

```text
https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/
```

Gradle example:

```kotlin
publishing {
    repositories {
        maven {
            name = "ossrhStagingApi"
            url = uri(
                "https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/"
            )
            credentials {
                username = providers.gradleProperty("centralTokenUsername").orNull
                password = providers.gradleProperty("centralTokenPassword").orNull
            }
        }
    }
}
```

Maven example:

```xml
<distributionManagement>
  <repository>
    <id>central</id>
    <name>Central OSSRH Staging API</name>
    <url>https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/</url>
  </repository>
</distributionManagement>
```

The credentials must be the Portal token. After all artifacts finish uploading, CI must call a manual endpoint to transfer the repository to the Portal.

### 8.2. Method 1: Add a Manual Upload Step to CI

After publishing all files, call:

```http
POST https://ossrh-staging-api.central.sonatype.com/manual/upload/defaultRepository/<namespace>
Authorization: Bearer <BASE64_PORTAL_TOKEN>
```

`namespace` is the namespace visible in the Central Publisher Portal, e.g. `com.acme.platform`. The request must be sent from **the same IP** used to upload the files. Therefore, place this step at the end of the same job/runner or guarantee a fixed egress IP.

The endpoint accepts an optional `publishing_type` parameter:

| Value | Behavior |
| --- | --- |
| `user_managed` (default) | Transfers deployment to Portal for users to publish or drop |
| `automatic` | Transfers deployment to Portal and automatically attempts to publish if validation passes |
| `portal_api` | Only uploads to Portal; CI continues calling Publisher API to check status |

Example using curl:

```bash
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://ossrh-staging-api.central.sonatype.com/manual/upload/defaultRepository/com.acme.platform?publishing_type=portal_api"
```

`CENTRAL_AUTH` is the Bearer token created from the Portal user token and loaded from the secret store. If choosing `portal_api`, save the returned/retrieved deployment ID and use the Portal Publisher API to poll status.

### 8.3. Method 2: Search Repository Key and Upload Separately

If CI cannot be modified to call manual upload right after deploy, you can search for the created repository:

```http
GET https://ossrh-staging-api.central.sonatype.com/manual/search/repositories?ip=any&profile_id=<namespace>
Authorization: Bearer <BASE64_PORTAL_TOKEN>
```

The response returns a list of repositories with fields such as `key`, `state`, `portal_deployment_id`, and usage warnings if any. Use the repository key to:

- `POST /manual/upload/repository/<repository key>`: transfer the repository to the Portal.
- `DELETE /manual/drop/repository/<repository key>`: clean up a compatibility repository you do not want to transfer.

Once upload finishes, the Portal deployment ID can be used with the Publisher API Status endpoint to track validation/publish. Do not confuse the compatibility service's repository key with the Portal's deployment ID; the two IDs belong to two different services. [Sonatype — Manual API Endpoints](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/).

## 9. Limitations to Know Before Choosing the Compatibility Service

The compatibility service reduces migration effort, yet has specific limitations:

1. **Per-user staging repositories:** multiple users cannot publish into the same staging repository simultaneously. Use one consistent Portal publisher identity for a release pipeline.
2. **Maven-like API separated by IP:** requests from different IPs may belong to different staging repositories. Manual upload requires the same IP as the upload; distributed CI runners or changing NATs can prevent the deployment from being found.
3. **Requires close or manual upload:** a repository not closed or manually transferred will not appear in Portal Deployments.
4. **No editing after transfer:** once a deployment is transferred to the Portal, its contents cannot be edited. If the bundle is wrong, fix the build and create a new deployment.
5. **Two independent services:** dropping a Portal deployment does not automatically drop the repository in the compatibility service; dropping a repository in the compatibility service does not drop the Portal deployment.
6. **Supports only part of the Nexus 2 API:** plugins or workflows using APIs outside the subset may not work.

If a build fails midway, the compatibility repository may be in a bad state. Search for the repository key and drop the failed repository before retrying, especially since subsequent uploads from the same IP could attach to that state. Afterward, check Portal Deployments separately to see if any deployment was already created.

For pipelines with multiple publisher users, runners with changing IPs, or complex automation requirements, move to the direct Portal plugin/API to avoid relying on these compatibility rules. [Sonatype — Known Limitations](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/).

## 10. Gradle: Direct Portal, Compatibility, or Community Plugin?

Sonatype currently **does not provide an official Gradle plugin** for publishing directly via the Central Publisher Portal. There are three options:

| Option | Characteristics | Support Level |
| --- | --- | --- |
| OSSRH Staging API with Nexus plugin | Keeps legacy Nexus workflow, changes endpoint/token | Sonatype has tested several plugins |
| JReleaser | Has Central Publisher Portal publishing integration and Gradle plugin | Community tool; not an official Sonatype Gradle plugin |
| Other community Gradle plugins | Integrates Portal API/bundles in their own way | Not supported by Sonatype; contact plugin authors |

Sonatype documentation explicitly states that community plugins are not supported by Sonatype. Before adopting one, test its behavior with your project's Gradle version, Portal API, token, signing, multi-module setup, snapshots, and CI runners. Do not treat a plugin listed on the alternatives page as official or guaranteed by Sonatype. [Sonatype — Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/).

If you need a Gradle approach with clear control, you can have Gradle produce artifacts and a bundle, then use a script to call the Portal Publisher API. This requires managing the ZIP structure, token, upload, deployment ID, and status polling yourself, yet avoids relying on the Nexus 2 staging model.

## 11. SNAPSHOTs Must Be Migrated Separately

Snapshot publishing does not use the release flow. When migrating pipelines:

- Release versions are sent through the Central Publisher Portal or compatibility service.
- Versions ending in `-SNAPSHOT` are sent to the Central Portal Snapshots endpoint.
- Do not keep legacy OSSRH snapshot URLs.
- With `gradle-nexus/publish-plugin`, configure `snapshotRepositoryUrl` to `https://central.sonatype.com/repository/maven-snapshots/`.
- Check that the namespace has SNAPSHOT publishing enabled in the Portal.

Do not send `-SNAPSHOT` into the release bundle validation flow; the Portal will reject that version. The snapshot repository is a separate service and does not go through the same validation as releases. [Sonatype — Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/).

## 12. Step-by-Step Migration Process

### Step 1 — Inventory the Legacy Pipeline

For each repository/project, record:

- Build tool and Maven/Gradle/JDK versions.
- Publishing plugin and plugin version.
- OSSRH endpoint currently in use.
- Server ID and where the OSSRH token is stored.
- Namespace, GAV, and release/SNAPSHOT version types.
- CI runner, egress IP, and publisher user.
- How staging repositories are closed, released, or dropped.

Search source and CI configs for strings `oss.sonatype.org`, `s01.oss.sonatype.org`, `ossrh`, `nexus-staging-maven-plugin`, and `gradle-nexus/publish-plugin`.

### Step 2 — Verify Namespaces and Account

1. Sign in to the Central Publisher Portal using the legacy OSSRH account.
2. Confirm all namespaces were migrated and the user has publish permissions.
3. If any namespace is missing, contact Central Support.
4. Generate a new Portal user token.
5. Save the token in a secret manager; do not reuse OSSRH tokens.

### Step 3 — Choose the Publishing Path

- Maven project able to update: prefer Central Publishing Maven Plugin.
- Legacy Gradle/Nexus staging plugin: can transition via OSSRH Staging API.
- Maven/Gradle Maven-like deploy: add manual upload endpoint or move to bundle/API.
- Gradle needing direct Portal API: evaluate JReleaser/community plugin or integrate API directly.
- Custom build tool: create a Maven-layout bundle and use the Portal upload API.

### Step 4 — Update Endpoints and Credentials

Replace legacy OSSRH hosts with:

```text
Direct Portal API:
https://central.sonatype.com/api/v1/publisher/upload

Compatibility service:
https://ossrh-staging-api.central.sonatype.com

Compatibility Maven-like repository:
https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/

Central Portal Snapshots:
https://central.sonatype.com/repository/maven-snapshots/
```

Pick the endpoint matching your plugin. Do not use the compatibility service URL as the direct Publisher API URL; they have different protocols and endpoints.

### Step 5 — Test a Non-Auto-Publishing Deployment

For the first migration:

- Use `user_managed` or configure the Portal plugin with `autoPublish=false`.
- Upload a test bundle matching an unpublished release version.
- Confirm the deployment appears in the Portal.
- Read validation results and fix any errors.
- Test manual Publish and consumer resolution after publication.
- Record the deployment ID, GAV, Git tag, and bundle checksum.

Do not attempt to overwrite an already published GAV. Release components on Central are immutable.

### Step 6 — Cut Over CI and Remove Legacy Endpoints

After testing succeeds:

- Put the Portal token into the release job's secret manager.
- Update URLs in POM/build scripts/CI variables.
- Add the manual endpoint if using the Maven-like compatibility API.
- Pin the publisher identity and egress IP if required by the compatibility service.
- Remove legacy OSSRH tokens and URLs from secret stores/configurations once the new pipeline is confirmed.
- Monitor the first release and archive logs stripped of secrets.

## 13. Troubleshooting Common Migration Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| HTTP 401 when using Staging API | Using legacy OSSRH token | Generate and use a Portal user token |
| HTTP 404 or connection failure on legacy host | Still calling `oss.sonatype.org`/`s01.oss.sonatype.org` | Switch to Portal or compatibility endpoint |
| Upload succeeds yet no deployment in Portal | Maven-like API did not call manual upload endpoint | Call `POST /manual/upload/defaultRepository/<namespace>` from the same IP or search repository key |
| Manual upload cannot find repository | Request ran from a different IP or wrong namespace/user | Use same egress IP, verify namespace and token; try searching with `ip=any` |
| One deployment contains files from multiple releases | Maven-like uploads merged by IP/user | Separate jobs/IPs or use Portal bundle/API to define deployment boundaries |
| Build fails, subsequent publish also fails | Compatibility repository in a bad state | Search repository key, drop failed repository, then check Portal deployment separately |
| Portal deployment created yet validation fails | POM, signature, checksum, or bundle fails requirements | Fix the build, create a new bundle/deployment |
| Legacy plugin fails even after changing URL | Plugin calls an API outside the re-implemented subset | Check plugin tested list, file a bug report, or move to direct Portal |
| Gradle `maven-publish` uploads files but does not release | Manual upload step not called | Add manual endpoint or change integration method |
| SNAPSHOT publish fails | Still using release endpoint or legacy snapshot URL | Use separate Central Portal Snapshots endpoint |

### 13.1. Distinguishing Repository Key from Portal Deployment ID

In the compatibility flow, there may be two identifiers:

- **Repository key:** managed by the OSSRH Staging API compatibility service; used with manual upload/drop repository endpoints.
- **Portal deployment ID:** returned once contents have transferred into the Central Publisher Portal; used with Publisher API status/publish/drop endpoints.

Record both in migration logs. Do not call the Portal status API with a repository key or call the manual drop endpoint with a Portal deployment ID.

### 13.2. When Should You Stop Compatibility and Go Direct?

Go direct if:

- CI has multiple publisher users needing to work concurrently.
- Runners cannot maintain a stable egress IP.
- Plugins require Nexus 2 features missing from the API subset.
- Deployments are not cleanly separated per release.
- You want unified deployment ID/status tracking in the pipeline.
- The project is already capable of creating bundles and calling the Portal API.

## 14. Practical Exercise: Migrating a Gradle Project from OSSRH

**Context:** Project Acme uses `gradle-nexus/publish-plugin` to publish:

```text
com.acme.platform:telemetry-core:1.4.0
com.acme.platform:telemetry-json:1.4.0
```

The pipeline currently uses `s01.oss.sonatype.org` and an OSSRH token in CI secrets. Namespace `com.acme.platform` has been migrated to the Central Publisher Portal.

### Part A — Choosing the Compatibility Service

1. Confirm the current plugin is on the tested compatibility list.
2. Change `nexusUrl` to `https://ossrh-staging-api.central.sonatype.com/service/local/`.
3. Change the snapshot URL to the Central Portal Snapshots endpoint.
4. Generate a Portal user token and update CI secrets.
5. Pin the publisher user and runner egress IP.
6. Run the build and close the staging repository.
7. Verify the deployment appears in the Portal.
8. Validate, publish, and test consumer resolution.

### Part B — Evaluating the Direct Portal Path

1. Create a ZIP bundle following Maven Repository Layout.
2. Upload using the Publisher API.
3. Save the deployment ID from the response.
4. Call the status endpoint until `VALIDATED`.
5. Publish manually or enable automatic per policy.
6. Check the GAV on Maven Central and write the release record.

### Review Questions

1. Why can legacy OSSRH endpoints no longer be used after June 30, 2025?
2. Why does a legacy OSSRH token return HTTP 401 when calling the compatibility service?
3. Is the compatibility service OSSRH brought back online?
4. Why does Sonatype call it a partial reimplementation?
5. Which plugins have been tested by Sonatype with the Staging API?
6. Why does Gradle `maven-publish` require a manual upload endpoint?
7. Why must manual upload run from the same IP that uploaded artifacts?
8. How does a repository key differ from a Portal deployment ID?
9. If a staging repository fails, does dropping it in the compatibility service automatically drop the Portal deployment?
10. When should you migrate from compatibility to the direct Portal API?

**Suggested Answers:**

| Question | Answer |
| --- | --- |
| 1 | OSSRH reached EOL and shut down; legacy hosts no longer serve publishing. |
| 2 | The compatibility service authenticates with a Portal user token and does not accept legacy OSSRH tokens. |
| 3 | No. It is a new service forwarding a subset of the Nexus 2 Staging API to the Portal API. |
| 4 | Only a subset of behaviors/APIs is implemented; not every legacy plugin and workflow is guaranteed compatible. |
| 5 | `gradle-nexus/publish-plugin`, `nexus-staging-maven-plugin`, built-in `maven-publish`, and `maven-deploy` (the two built-in plugins require manual endpoints). |
| 6 | The plugin only sends individual PUT files and does not signal deployment boundaries; the manual endpoint completes transfer to the Portal. |
| 7 | Maven-like repositories are isolated by IP; manual upload needs the same IP to locate the right repository. |
| 8 | Repository key belongs to the compatibility service; deployment ID belongs to the Portal and is used to track publishing. |
| 9 | No. The two services are independent; dropping on one side does not automatically drop on the other. |
| 10 | When needing multiple publishers, dynamic IPs, custom workflows, or wanting to use the Portal protocol directly. |

## 15. Migration Checklist

**Account and namespace**

- [ ] Signed in to Central Publisher Portal using the legacy OSSRH account.
- [ ] Namespace migrated and publisher has permissions.
- [ ] New Portal user token generated.
- [ ] Legacy OSSRH token removed from the pipeline.

**Build and plugin**

- [ ] Legacy OSSRH plugins and endpoints inventoried.
- [ ] Direct Portal or compatibility service chosen.
- [ ] If using compatibility, plugin is on the tested list or tested separately.
- [ ] Maven/Gradle credentials use the Portal token.
- [ ] Maven-like API includes a manual upload step.
- [ ] If using compatibility, pipeline user/IP satisfies limitations.

**Deployment and publish**

- [ ] Deployment appears in Central Publisher Portal.
- [ ] Both repository key and deployment ID saved if both exist.
- [ ] Validation passes before publishing.
- [ ] GAV, POM, sources/Javadoc, signature, and checksums valid.
- [ ] Release/SNAPSHOT use their respective separate endpoints.
- [ ] Consumers can resolve the artifact after publishing.
- [ ] OSSRH URLs removed from configs and secret stores.

## 16. Official References

- [Sonatype — OSSRH Sunset](https://central.sonatype.org/pages/ossrh-eol/): shutdown date, namespace migration, and Portal accounts.
- [Sonatype — OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/): compatibility service, plugin tested list, endpoints, manual API, and user/IP limits.
- [Sonatype — Maven Publishing](https://central.sonatype.org/publish/publish-portal-maven/): Central Publishing Maven Plugin, credentials, bundles, validation, and automatic publishing.
- [Sonatype — Publisher API](https://central.sonatype.org/publish/publish-portal-api/): upload, status, publish, and drop deployments.
- [Sonatype — Gradle Publishing](https://central.sonatype.org/publish/publish-portal-gradle/): Gradle support status and community plugins.
- [Sonatype — Portal User Token](https://central.sonatype.org/publish/generate-portal-token/): generating tokens for the Portal and compatibility service.
- [Sonatype — SNAPSHOT Publishing](https://central.sonatype.org/publish/publish-portal-snapshots/): snapshot endpoints and workflow after migration.

Endpoints, GAVs, namespaces, and tokens in this lesson are examples. In real implementations, verify namespaces in the Portal, use a Portal user token, check the plugin tested list, and test a controlled deployment before switching production release pipelines.
