# Distinguishing Decommissioned OSSRH from the Portal's Compatible OSSRH Staging API

Legacy OSSRH and the Portal OSSRH Staging API are two different services despite their similar names. **Legacy OSSRH ceased operations on June 30, 2025**; the endpoints **oss.sonatype.org** and **s01.oss.sonatype.org** are no longer valid publish targets. **Portal OSSRH Staging API** is a partial compatibility service provided by the Central Publisher Portal to support legacy plugins using the Nexus Repository Manager 2 Staging API during the transition period.

The compatibility API is not the legacy OSSRH server continuing to run. It is a bridge that receives a subset of requests using the legacy protocol and then transfers deployments to the Central Publisher Portal. Depending on the plugin, publishers must also call a manual endpoint for the deployment to appear in the Portal.

This lesson distinguishes the two services, identifies which API category a plugin belongs to, replaces credentials and endpoints, migrates Maven/Gradle workflows, handles manual uploads, and verifies deployments after migration.

## 1. Legacy OSSRH Has Ended

OSSRH (OSS Repository Hosting) previously provided Maven Central publishing services through Sonatype's Nexus Repository Manager 2 servers. Two common endpoints were:

```text
https://oss.sonatype.org
https://s01.oss.sonatype.org
```

Publishers used **nexus-staging-maven-plugin**, **gradle-nexus/publish-plugin**, Maven **deploy**, or Gradle **maven-publish** to upload to a staging repository. The familiar workflow was to upload, close the staging repository, run staging rules, and then release/promote so the artifact appeared on Maven Central.

Sonatype announced that OSSRH reached end-of-life and **shut down on June 30, 2025**. OSSRH namespaces have been migrated to the Central Publisher Portal. From this point forward, builds still sending requests to the two legacy endpoints will fail; renaming the server ID or rerunning jobs cannot bring back the shut-down servers.

Legacy accounts can still be used to sign in to the Central Publisher Portal using the OSSRH account's username/password. If a namespace does not appear, confirm you are signed in with the right account that holds publish permissions; if it is still missing, contact Central Support to check namespace permissions. [Sonatype — OSSRH Sunset](https://central.sonatype.org/pages/ossrh-eol/).

## 2. What Is the Portal OSSRH Staging API?

The Portal OSSRH Staging API is **a partial re-implementation** of the OSSRH/Nexus Repository Manager 2 Staging API. Its goal is to help publishers with legacy plugins migrate to the Central Publisher Portal with fewer changes during the migration period.

Compatibility service endpoint:

```text
https://ossrh-staging-api.central.sonatype.com
```

This is a new hostname belonging to the Central Publisher Portal system. It is not **oss.sonatype.org** with changed DNS, nor is it legacy Nexus Repository Manager 2 kept running longer.

| Attribute | Legacy OSSRH | Portal OSSRH Staging API |
| --- | --- | --- |
| Status | Shut down on June 30, 2025 | Compatibility service of the Central Publisher Portal |
| Host | oss.sonatype.org, s01.oss.sonatype.org | ossrh-staging-api.central.sonatype.com |
| Backend platform | Nexus Repository Manager 2 Staging | Partial compatibility adapter transferring data to the Portal |
| Publish credential | Legacy OSSRH token | Central Portal User Token |
| Staging repository | Staging repository on OSSRH | Compatible repository, after which the deployment must be transferred to the Portal |
| Final validation/publish | Close/release on OSSRH | Central Publisher Portal validation and publish |
| Compatibility scope | Original OSSRH/Nexus 2 API | Supports only a subset of APIs and plugins |

Sonatype recommends that plugins gradually migrate to the Portal Publisher API instead of relying long-term on the compatibility service. Therefore, treat the compatibility service as a transitional option when you cannot immediately replace the plugin. [Sonatype — Portal OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/).

## 3. What Must Change During Migration

There are three minimum changes:

1. **Credential**: replace the OSSRH token with a Central Portal User Token. Sending a legacy OSSRH token to the compatibility service will receive HTTP **401**.
2. **Endpoint**: replace **oss.sonatype.org** or **s01.oss.sonatype.org** with the compatibility service hostname or migrate directly to the Portal API/plugin.
3. **Deployment transfer step**: identify whether the plugin uses the Nexus Staging API or only sends Maven **PUT** requests. With the Maven PUT style, you must call a manual endpoint to transfer the repository into the Portal.

A Central Portal User Token is generated in the Portal. The token consists of a separate username and password; store both values in a secret manager or CI secrets. Do not use your Portal login password as the publish password, and do not keep an old token just because it used to work on OSSRH.

In Maven **settings.xml**, place the two token components in the proper username/password fields:

```xml
<settings>
  <servers>
    <server>
      <id>central</id>
      <username>${env.CENTRAL_TOKEN_USERNAME}</username>
      <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

This example uses ID **central**; the ID name can vary, but it must match the **serverId** or **publishingServerId** configured by the plugin. Do not commit files containing real credentials. [Sonatype — Generate a Portal Token](https://central.sonatype.org/publish/generate-portal-token/).

## 4. Identifying Which API Type a Plugin Uses

Not all legacy plugins require the same migration step. Check the logs and current configuration to classify them:

| Integration Style | How It Works | What Is Needed on the Compatibility Service |
| --- | --- | --- |
| Nexus Repository Manager 2 Staging API | Creates staging repository, uploads, closes, and may release/drop | Usually replace endpoint and credential; close repository to transfer deployment to Portal |
| Maven-like API | Sends multiple PUT requests to Maven 2 repository layout, with no command signaling deployment completion | After upload, call manual upload by namespace or search repository and upload by key |
| Portal Publisher API | Uploads bundle, receives deployment ID, queries status, publishes/drops | Call Portal API directly; compatibility service not needed |
| Central Publishing Maven Plugin | Creates bundle, uploads, and monitors validation/publish | Use direct Portal plugin for Maven |
| Gradle maven-publish | Sends PUT requests to repository | Can use compatibility service, but must add manual endpoint |

Sonatype has tested the compatibility service with **gradle-nexus/publish-plugin** and **nexus-staging-maven-plugin**. Gradle **maven-publish** and Maven **maven-deploy** have also been tested, but **require using manual endpoints** for deployments to appear in the Portal. **rife2/bld** has been announced as having declared compatibility, though it is not yet in the group of plugins Sonatype has tested. Other plugins must be tested separately. [Sonatype — Tested plugins and compatibility behavior](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/).

## 5. Path A: Migrating Directly to Central Publisher Portal

This is the preferred path when the current plugin has a suitable replacement.

### Maven: Central Publishing Maven Plugin

Sonatype provides **central-publishing-maven-plugin** so Maven can create a bundle, upload it to the Portal, and wait for validation. Minimal configuration:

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
      </configuration>
    </plugin>
  </plugins>
</build>
```

**publishingServerId** must match **server/id** in `settings.xml`. When running **mvn deploy**, the plugin creates a bundle and uploads it to the Portal for validation. The default configuration keeps user-managed mode, meaning the publisher completes the publish step in the Portal after validation.

If you want CI to auto-publish after validation, configure **autoPublish=true**. To have the build wait until the component is actually published, also set **waitUntil=published**; if it only waits for validation, the build may finish before publication completes.

```xml
<configuration>
  <publishingServerId>central</publishingServerId>
  <autoPublish>true</autoPublish>
  <waitUntil>published</waitUntil>
</configuration>
```

The plugin does not automatically create every prerequisite for a valid bundle. The project still needs POM metadata, source JAR, Javadoc JAR, and GPG signatures. The plugin generates checksums for files in the bundle under its default configuration. Check Central requirements before the first release. [Sonatype — Publishing with Maven](https://central.sonatype.org/publish/publish-portal-maven/).

Check the plugin's Known Issues and release notes before upgrading Maven. Documentation for plugin version 0.12.0 currently lists publishing issues with Maven 4.x; do not assume upgrading the plugin to the latest release means every Maven combination is compatible. If your build uses Maven 4, confirm support status before changing production pipelines; you can create a bundle and upload via the Portal as an interim option.

### Gradle: Choosing a Portal-Compatible Publisher

According to current Sonatype documentation, there is no official Gradle publishing plugin provided by Sonatype for the Central Publisher Portal. Sonatype mentions JReleaser and several community plugins as options to consider; community plugins are not directly supported by Sonatype.

If you want to keep an existing Gradle plugin that uses the Nexus Repository Manager 2 Staging API, you can keep the plugin and switch to the compatibility service per Path B. If you choose a community plugin or call the Portal API directly, verify its ability to generate bundles, signatures, checksums, metadata, validation status, and retry handling before changing production pipelines. [Sonatype — Gradle publishing options](https://central.sonatype.org/publish/publish-portal-gradle/).

### Bundle Upload or Direct Publisher API Calls

If your build tool lacks a suitable plugin, you can create a Maven Repository Layout bundle and upload it via the Portal UI or Publisher API. The direct API is suitable when you want full control over deployment ID, validation, publish, and drop. This flow does not need to emulate legacy Nexus 2 endpoints.

## 6. Path B: Using the Compatibility Service with Nexus Staging API Plugins

For plugins using the Nexus Repository Manager 2 Staging API, Sonatype notes that typically only the endpoint and credentials need to be changed.

### Gradle gradle-nexus/publish-plugin

Replace the legacy OSSRH URL with the compatibility service URL and use the Portal's separate snapshot repository:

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

Supply the Central Portal User Token via Gradle project properties, such as environment variables **ORG_GRADLE_PROJECT_sonatypeUsername** and **ORG_GRADLE_PROJECT_sonatypePassword**. Do not put tokens directly in `build.gradle.kts`.

The plugin manages the staging workflow; when the staging repository is closed, the compatibility service uploads that repository to the Central Publisher Portal. Afterward, inspect the deployment in the Portal, monitor validation, and complete publishing according to the chosen mode.

### Maven nexus-staging-maven-plugin

Minimal configuration example:

```xml
<plugin>
  <groupId>org.sonatype.plugins</groupId>
  <artifactId>nexus-staging-maven-plugin</artifactId>
  <version>1.7.0</version>
  <extensions>true</extensions>
  <configuration>
    <serverId>central</serverId>
    <nexusUrl>https://ossrh-staging-api.central.sonatype.com/</nexusUrl>
  </configuration>
</plugin>
```

**serverId** must match the server ID in Maven settings containing the Portal token. **nexusUrl** points to the compatibility service hostname. After the build uploads and closes the staging repository, check the Central Publisher Portal to confirm the deployment has been transferred to the Portal.

The compatibility service only implements part of the Nexus Staging API. If the plugin uses custom operations or extensions outside the tested scope, the build may need adjustments or require moving to the direct Publisher API/Portal plugin.

## 7. Path C: Maven-like Maven Deploy or Gradle maven-publish

This is the branch most easily overlooked during migration. Maven **maven-deploy** and Gradle **maven-publish** only send PUT requests for each POM, JAR, checksum, and signature. They do not explicitly notify the compatibility service that a deployment has finished uploading.

In legacy OSSRH, Nexus 2 relied on staging profiles and staging repository mechanisms to group files. The compatibility service currently separates Maven-like repositories by **client IP**. After uploading all files, the pipeline must call a manual endpoint to transfer the repository into the Central Publisher Portal.

### Replacing the Release Repository URL

Example Maven `distributionManagement` configuration:

```xml
<distributionManagement>
  <repository>
    <id>central</id>
    <url>https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/</url>
  </repository>
  <snapshotRepository>
    <id>central-snapshots</id>
    <url>https://central.sonatype.com/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

Releases go through the compatibility endpoint; SNAPSHOTs use the Portal's separate snapshot repository. The namespace must have SNAPSHOTs enabled in the Portal if the project uses the snapshot repository.

For Gradle `maven-publish`, the Maven repository URL for releases looks like:

```kotlin
publishing {
    repositories {
        maven {
            name = "ossrhStagingApi"
            url = uri(
                "https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/"
            )
            credentials {
                username = providers.environmentVariable("CENTRAL_TOKEN_USERNAME").orNull
                password = providers.environmentVariable("CENTRAL_TOKEN_PASSWORD").orNull
            }
        }
    }
}
```

This configuration only sends files to the compatibility service. Seeing **mvn deploy** or Gradle **publish** succeed does not prove the deployment has appeared in the Portal.

### Calling Manual Upload After All Files Complete

After uploading the POM, JAR, sources, Javadoc, signatures, and checksums, call:

```bash
TOKEN="$(printf '%s:%s' \
  "$CENTRAL_TOKEN_USERNAME" \
  "$CENTRAL_TOKEN_PASSWORD" | base64 | tr -d '\r\n')"

curl --fail-with-body --request POST \
  --header "Authorization: Bearer $TOKEN" \
  "https://ossrh-staging-api.central.sonatype.com/manual/upload/defaultRepository/com.example?publishing_type=user_managed"
```

Replace **com.example** with the actual namespace shown in the Central Publisher Portal. The manual API uses a Bearer token whose value is Base64 of **username:password**, matching the Publisher API authentication mechanism. Call this step from **the same egress IP** that uploaded the files; placing the command at the very end of the upload job is more reliable when CI runners use dynamic IPs.

The **publishing_type** parameter has three options:

| Value | Behavior |
| --- | --- |
| user_managed | Default; transfers deployment to the Portal for the publisher to inspect, publish, or drop |
| automatic | Transfers deployment to the Portal and requests auto-publish if validation succeeds |
| portal_api | Only uploads the deployment; the pipeline must call the Portal Publisher API next to query status or control publish |

Values in the compatibility manual API use lowercase and underscores. Do not confuse this with the **publishingType** parameter of the direct Portal Publisher API.

### When Manual Upload Is Executed in Another Job or IP

If manual upload cannot be called immediately in the upload job, search for the staging repository first:

```bash
curl --fail-with-body --request GET \
  --header "Authorization: Bearer $TOKEN" \
  "https://ossrh-staging-api.central.sonatype.com/manual/search/repositories?ip=any&profile_id=com.example"
```

The JSON response contains a list of repositories, their states, and possibly **portal_deployment_id**. Use the repository key to transfer a specific repository to the Portal:

```bash
curl --fail-with-body --request POST \
  --header "Authorization: Bearer $TOKEN" \
  "https://ossrh-staging-api.central.sonatype.com/manual/upload/repository/$REPOSITORY_KEY?publishing_type=user_managed"
```

If an old repository failed and there is no intention of transferring it to the Portal, you can clean up the compatibility repository with:

```bash
curl --fail-with-body --request DELETE \
  --header "Authorization: Bearer $TOKEN" \
  "https://ossrh-staging-api.central.sonatype.com/manual/drop/repository/$REPOSITORY_KEY"
```

The search endpoint supports filtering **state** by **open**, **closed**, **released**, and **ip** by **any**, **client**, or a specific address. If the response contains **portal_deployment_id**, use that ID with the Portal Publisher API Status endpoint to monitor the deployment after transfer.

## 8. Properly Understanding the Boundary Between Compatibility Repository and Portal Deployment

The compatibility service and the Central Publisher Portal are two separate services. A repository in the compatibility service is not automatically a visible deployment in the Portal. Dropping on one side also does not automatically drop data on the other side.

```mermaid
flowchart TD
  A["Maven / Gradle build"] --> B["OSSRH Staging API compatibility service"]
  B --> C{"Plugin/API style"}
  C -->|"Nexus Staging API"| D["Close staging repository"]
  C -->|"Maven-like PUT"| E["POST manual upload"]
  D --> F["Portal deployment"]
  E --> F
  F --> G["Validation"]
  G --> H{"Result"}
  H -->|"FAILED"| I["Inspect errors / drop"]
  H -->|"VALIDATED"| J["Publish manually or automatic"]
  J --> K["PUBLISHED on Maven Central"]
```

With the Maven-like API, the compatibility repository must be transferred via a manual endpoint before the deployment can be inspected in the Portal. With Nexus Staging API plugins, the close staging repository action is the data transfer point. Once the Portal has received the deployment, files in that deployment cannot be edited; you must fix the build and upload a new deployment.

## 9. Limitations to Account For

The compatibility service is not a full replica of Nexus Repository Manager 2. Current Sonatype documentation states the following limitations:

- **Staging repositories are separated by user**: the same repository does not support multiple users publishing together.
- **Maven-like staging repositories are separated by IP**: upload requests from different IPs may be treated as different repositories.
- **Deployments do not automatically appear in the Portal immediately upon file upload**: closing or manual upload is required.
- **Once transferred to the Portal, deployments cannot be edited**: you must drop and create a new deployment if the bundle is wrong.
- **Plugins outside the tested list may be incompatible**: the API only supports a subset of Nexus 2 operations.
- **Close/release no longer has the same meaning as legacy OSSRH**: close transfers the repository into the Portal; validation and final publish are performed by the Portal mechanism.

For pipelines using ephemeral runners, NAT, or multiple cloud regions, keep the egress IP stable for the Maven-like upload and manual upload steps. Do not split file uploads and manual transfers across runners with different IPs unless you use the search API to identify the exact repository key.

If a build fails midway, the compatibility repository may be in an incomplete state. Sonatype recommends dropping the failed repository before proceeding with another deployment from the same IP. If the deployment has already transferred to the Portal, inspect and drop the deployment in the Portal separately; dropping the compatibility repository does not delete the Portal deployment.

## 10. Step-by-Step Migration Process

1. **Inventory publishers**: record legacy endpoints, plugins, versions, server IDs, staging profiles, snapshot URLs, credentials, and CI egress IPs.
2. **Verify namespaces**: sign in to the Central Publisher Portal using the legacy OSSRH account and confirm namespaces are displayed.
3. **Resolve permissions**: if a namespace is missing, confirm the right account and contact Central Support before changing production pipelines.
4. **Generate a Portal User Token**: store the separate username/password in a secret manager; replace the legacy OSSRH token.
5. **Classify plugins**: determine whether the plugin uses Nexus Staging API, Maven-like PUT, Portal API, or the new Maven Central plugin.
6. **Choose a path**: for Maven, prioritize Central Publishing Maven Plugin; for Gradle, consider Portal-supporting publishers; use the compatibility service when you need to keep legacy plugins.
7. **Change endpoints**: replace legacy hosts with the Portal or compatibility URL; separate the snapshot endpoint if the project uses SNAPSHOTs.
8. **Update credentials**: edit `settings.xml`, Gradle project properties, or CI secrets; keep server IDs consistent.
9. **Fix transfer flow**: if using Maven-like PUT, add manual upload from the same egress IP or a search/upload mechanism by repository key.
10. **Test with an appropriate test version**: verify the bundle, POM, sources/Javadoc, signatures, checksums, and namespace before an actual release.
11. **Check the Portal**: confirm the deployment appears, monitor validation, and complete publishing.
12. **Retire legacy configuration**: remove OSSRH tokens from CI secrets once migration is stable; remove legacy URLs from workflows and internal docs.

## 11. Common Migration Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| HTTP 401 from compatibility service | Still using legacy OSSRH token or wrong Portal token | Generate a Central Portal User Token and update username/password |
| HTTP 404 on upload | Still using legacy endpoint or misassembled service/local path | Use the correct compatibility hostname and path for the plugin type |
| Upload succeeds but Portal has no deployment | Maven-like plugin only sent PUTs, did not call manual upload | Call POST manual upload by namespace after upload |
| Manual upload cannot find repository | Upload and manual request came from two different egress IPs | Run the manual request on the same runner/IP or search with ip=any and use the repository key |
| Files of one release split into multiple repositories | Maven-like PUT uploaded from multiple IPs | Keep egress IP stable or move to an API with a deployment ID |
| Nexus Staging API plugin closes repository but not yet published | Deployment transferred to Portal and is awaiting validation/publish | Open Deployments in the Portal, check validation, and publish per mode |
| Multiple users uploading to one staging repository | Compatibility service separates staging by user | Use one publisher identity per deployment or separate deployments |
| Dropped repository but Portal still has deployment | Both services have independent lifecycles | Drop compatibility repository and Portal deployment separately if needed |
| Snapshot uploaded to release endpoint | Confused release staging with snapshot repository | Use the Portal snapshot endpoint and enable SNAPSHOT on the namespace |
| Legacy plugin uses unsupported endpoint | Compatibility service is only a partial re-implementation | Update plugin, use Central Publishing Maven Plugin/Publisher API, or contact Support |

When sending bug reports to Central Support, attach the plugin name and version, relevant configuration (`pom.xml`/`build.gradle`), failing request logs, endpoint, repository state, and egress IP details. Do not send Portal tokens, private keys, or passphrases.

## 12. Scenario Exercises with Answers

**Scenario A.** A project still sends releases to **https://s01.oss.sonatype.org**. Can we just replace the OSSRH token with a new one and continue?

**Answer:** No. Legacy OSSRH shut down on June 30, 2025. You must change the endpoint to the Central Publisher Portal or the compatibility service and use a Portal User Token.

**Scenario B.** Gradle `maven-publish` uploads all POM/JAR files to the compatibility endpoint, the build reports success, yet the Portal shows no deployment. What step is missing?

**Answer:** This is a Maven-like PUT flow. After upload finishes, call manual upload by namespace from the same IP that uploaded the files, or find the repository with manual search and upload by repository key.

**Scenario C.** A team uses `gradle-nexus/publish-plugin`, switches `nexusUrl` to the compatibility service, and uses a new Portal token. When is the deployment transferred to the Portal?

**Answer:** When the staging repository is closed. Afterward, you must inspect the deployment on the Portal, wait for validation, and publish according to the chosen mode.

**Scenario D.** The upload job runs on runner A, and the manual upload runs on runner B in a different cloud region. Why might the repository not be found?

**Answer:** Maven-like repositories are separated by IP. Running manual upload from the same egress IP as the upload is reliable; if jobs are split, use manual search with `ip=any` to find the repository key.

**Scenario E.** A manual upload request uses `publishing_type=automatic`. Does it skip validation?

**Answer:** No. `automatic` asks the Portal to auto-publish if validation succeeds. If validation fails, the deployment is still not published. `user_managed` keeps manual publishing; `portal_api` only transfers the deployment and waits for subsequent Publisher API requests.

**Scenario F.** The team drops a repository in the compatibility service, yet the deployment remains in the Central Portal. Is this a sync bug?

**Answer:** Not necessarily. The compatibility repository and Portal deployment are two separate services. You need to inspect the Portal deployment and drop it separately if you no longer intend to release it.

**Scenario G.** A Maven project migrated to Central Publishing Maven Plugin, yet still declares `nexus-staging-maven-plugin` in the parent POM. What needs to be checked?

**Answer:** Check whether the legacy plugin is still active in the effective POM. Remove or disable the legacy execution so two publishers do not participate in the same deploy lifecycle. Then verify `publishingServerId` and the Portal token in settings.

## 13. Official References

- [Sonatype — OSSRH Sunset](https://central.sonatype.org/pages/ossrh-eol/): OSSRH shutdown date, accounts, and namespaces migrated to the Portal.
- [Sonatype — Portal OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/): compatibility endpoint, tokens, tested plugins, manual upload/search/drop, and known limitations.
- [Sonatype — Maven Publishing Plugin](https://central.sonatype.org/publish/publish-portal-maven/): Central Publishing Maven Plugin, `publishingServerId`, `autoPublish`, and `waitUntil`.
- [Sonatype — Gradle Publishing](https://central.sonatype.org/publish/publish-portal-gradle/): status of official Gradle plugin and community options.
- [Sonatype — Generate Portal Token](https://central.sonatype.org/publish/generate-portal-token/): generating a Central Portal User Token to replace OSSRH tokens.
- [Sonatype — Publisher API](https://central.sonatype.org/publish/publish-portal-api/): querying status and controlling deployments after transfer to the Portal.
- [Gradle Nexus Publish Plugin — README](https://github.com/gradle-nexus/publish-plugin): configuring `nexusUrl`, snapshot repository, and Portal token for the Gradle plugin.
- [Sonatype Nexus Staging Maven Plugin — README](https://github.com/sonatype/nexus-maven-plugins/blob/main/staging/maven-plugin/README.md): `nexusUrl`, `serverId`, and Maven staging workflow.

Legacy OSSRH has shut down; the compatibility service only retains part of the legacy staging protocol to support migration. Identify the plugin type accurately before changing URLs: Nexus Staging API transfers deployments on close, whereas Maven-like PUT requires manual upload. Once a deployment enters the Portal, validation and publishing follow the Central Publisher Portal workflow.
