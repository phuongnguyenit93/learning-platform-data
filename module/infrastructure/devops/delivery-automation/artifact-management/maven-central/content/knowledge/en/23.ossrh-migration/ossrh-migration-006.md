# Reviewing Legacy Plugins, Service Addresses, and Close or Release Steps

Many Maven/Gradle projects still retain publishing configurations written for OSSRH: the Nexus Staging plugin, repository URLs pointing to `oss.sonatype.org` or `s01.oss.sonatype.org`, old user tokens, and staging repository close/release steps. These configurations no longer send artifacts to the legacy publishing service. OSSRH ended operations on June 30, 2025; OSSRH namespaces have been migrated to the Central Publisher Portal.

When migrating, you need to determine which API type the plugin uses. Plugins calling the Nexus Repository Manager 2 Staging API can use the OSSRH Staging API compatibility service. Plugins that only send PUTs following the Maven repository layout require an additional manual operation to convert uploaded files into a deployment in the Portal. Another option is migrating straight to the Central Publishing Maven Plugin, Portal Publisher API, or bundle upload.

The most important point is that **close in the legacy Nexus workflow no longer equates to an artifact being published on Maven Central**. In the compatibility service, a close operation transfers the repository to the Central Publisher Portal; the deployment must still undergo validation and be published according to the chosen publishing type.

## 1. OSSRH Has Ended Operations

Sonatype announced that OSSRH reached end-of-life on June 30, 2025. The legacy Nexus Repository Manager 2 staging service was shut down and OSSRH namespaces were migrated to the Central Publisher Portal.

Consequences for pipelines:

- Do not continue uploading releases to `oss.sonatype.org` or `s01.oss.sonatype.org`.
- Do not use legacy OSSRH user tokens to authenticate to Portal services.
- Do not assume Nexus Staging close/release operations equate to the Portal `PUBLISHED` state.
- Do not rely on old guides if they still configure OSSRH endpoints.
- Verify namespaces, user tokens, plugins, and publishing paths on Central Portal.

Your Central Portal login account can use the same account details used with OSSRH. However, publishing credentials must be a Central Portal user token generated inside the Portal. If namespaces do not appear after signing in, check permissions and contact Central Support.

## 2. Inventorying OSSRH Configuration Before Making Changes

Before modifying pipelines, find every place that may contain legacy configuration:

| Location | Contents to Review |
| --- | --- |
| `pom.xml` | `nexus-staging-maven-plugin`, `distributionManagement`, repository URLs, `serverId`, release profiles |
| `build.gradle`/`build.gradle.kts` | `gradle-nexus/publish-plugin`, `maven-publish`, `nexusUrl`, `snapshotRepositoryUrl` |
| `settings.xml` | server IDs, OSSRH username/password, mirrors, and profiles |
| `gradle.properties` | nexus username/password, signing properties, repository URLs |
| Maven/Gradle Wrapper | Runtime and plugin compatibility versions |
| CI workflow | close/release tasks, shell curl, endpoints, environment variables, and approval gates |
| CI secrets | OSSRH tokens, new Portal tokens, GPG key/passphrase |
| Release scripts | Requests to staging, close, promote, release, or drop repositories |
| Internal documentation | Release guides, runbooks, dashboards, and error-handling procedures |

Create a table for each pipeline: plugin ID/version, API type, current endpoint, server ID, token type, post-upload action, and owner. Do not search only for the string `oss.sonatype.org` in POMs; URLs can be placed in properties, secrets, or CI scripts.

### Identifying Plugin Type by How It Communicates

| Integration Type | Signs | Common Migration Approach |
| --- | --- | --- |
| Nexus Repository Manager 2 Staging API | Has staging repository open/close/release/drop operations | Change endpoint to OSSRH Staging API compatibility service and use Portal token |
| Maven-like API | Sends PUT requests to `group/artifact/version` paths, with no deployment completion signal | Change repository URL; after upload call manual upload endpoint or search repository key and transfer |
| Direct Central Publisher Portal | Uses Central Publishing Maven Plugin, Publisher API, or bundle upload | Update config/token per Portal docs; remove legacy Nexus operations |
| Portal-integrated community plugin | Plugin has its own DSL to create Portal deployments | Check documentation and support owner of that specific plugin |

Sonatype has tested the compatibility service with `gradle-nexus/publish-plugin`, `nexus-staging-maven-plugin`, Gradle `maven-publish`, and Maven `maven-deploy`. The two built-in Maven/Gradle plugins belong to the Maven-like category and require manual endpoints for deployments to appear in the Portal. Being on the tested compatibility list does not mean Sonatype is the maintainer of third-party plugins.

## 3. Mapping Legacy Endpoints to New Endpoints

| Legacy Configuration | Replacement / New Target | Notes |
| --- | --- | --- |
| `https://oss.sonatype.org` | No longer used for publishing | OSSRH has shut down |
| `https://s01.oss.sonatype.org` | No longer used for publishing | OSSRH has shut down |
| Legacy Nexus Staging API | `https://ossrh-staging-api.central.sonatype.com/service/local/` | For plugins using the Nexus Repository Manager 2 Staging API |
| Legacy Maven-like deploy endpoint | `https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/` | After PUTs, the repository must be transferred manually per instructions |
| OSSRH snapshots endpoint | `https://central.sonatype.com/repository/maven-snapshots/` | Separate SNAPSHOT endpoint; namespace needs SNAPSHOT enabled |
| Direct release publishing | Central Publisher Portal Maven Plugin, Publisher API, or bundle upload | This is the Portal workflow, not legacy Nexus staging |

The address used to consume release artifacts from Maven Central remains the regular consumer repository, e.g. `https://repo.maven.apache.org/maven2/`. Do not replace an application's download repository with the compatibility publishing service endpoint.

### Distinguishing the Two Compatibility Endpoints

For plugins using the Nexus Staging API, base URL configuration typically ends in `service/local/`:

~~~text
https://ossrh-staging-api.central.sonatype.com/service/local/
~~~

For Maven-like plugins, the repository URL includes the `deploy/maven2` path:

~~~text
https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/
~~~

Do not swap these two URLs. Check your plugin's documentation to confirm whether the plugin calls the Nexus staging API or only PUTs artifacts in Maven layout.

## 4. Replacing OSSRH Tokens with a Central Portal User Token

The compatibility service is a Central Publisher Portal service. It requires a Central Portal user token and does not accept legacy OSSRH tokens. If an old OSSRH token is used, requests may return HTTP 401.

Process:

1. Sign in to Central Portal.
2. Open the Account page and generate a user token.
3. Store the token username/password in CI's secret manager.
4. Update pipeline secret mappings.
5. Ensure plugins/server IDs reference the new secret.
6. Revoke or delete old OSSRH secrets once no workflow uses them.

With Maven, credentials typically live in `settings.xml`:

~~~xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username>PORTAL_TOKEN_USERNAME</username>
            <password>PORTAL_TOKEN_PASSWORD</password>
        </server>
    </servers>
</settings>
~~~

With Gradle, load tokens via Gradle user properties or a secret store:

~~~properties
centralUsername=PORTAL_TOKEN_USERNAME
centralPassword=PORTAL_TOKEN_PASSWORD
~~~

The values above are placeholders. Do not commit real tokens, do not use your Portal login password, and do not print credentials in logs. Authorization for manual APIs uses a Bearer token generated by Base64-encoding the string of token username, a colon, and token password:

~~~bash
printf '%s' "$CENTRAL_TOKEN_USERNAME:$CENTRAL_TOKEN_PASSWORD" | base64
~~~

The header has the form:

~~~text
Authorization: Bearer <base64-token>
~~~

## 5. Migrating Plugins Using Nexus Repository Manager 2 Staging API

If a plugin performs Nexus staging-style operations such as create/open, close, release, and drop, the compatibility service is the path with the fewest changes. Sonatype has tested compatibility with:

- `nexus-staging-maven-plugin`.
- `gradle-nexus/publish-plugin`.

This is a partial reimplementation of a subset of the Nexus Repository Manager 2 Staging API, not a full Nexus server. The goal is to let legacy plugins keep communicating while artifacts are transferred to the Portal.

### Gradle Nexus Publish Plugin Example

Configure the Sonatype repository:

~~~kotlin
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
~~~

Credentials must use the Portal user token in the way required by the pinned plugin. Do not only replace `nexusUrl` while keeping the old OSSRH token.

After upload, the repository is transferred to the Central Publisher Portal when the repository is closed. From that point, inspect the deployment in the Portal and handle validation/publish according to the publishing type. Do not assume the plugin reporting close succeeded means the artifact is in the `PUBLISHED` state.

### Maven Nexus Staging Plugin Example

With `nexus-staging-maven-plugin`, review the existing plugin configuration and replace the legacy Nexus endpoint with the compatibility service per the instructions for your exact plugin version. Illustrative endpoint configuration example:

~~~xml
<plugin>
    <groupId>org.sonatype.plugins</groupId>
    <artifactId>nexus-staging-maven-plugin</artifactId>
    <version>YOUR_VERIFIED_PLUGIN_VERSION</version>
    <extensions>true</extensions>
    <configuration>
        <serverId>central</serverId>
        <nexusUrl>https://ossrh-staging-api.central.sonatype.com/</nexusUrl>
    </configuration>
</plugin>
~~~

Replace `YOUR_VERIFIED_PLUGIN_VERSION` with a specific tested version. Configuration names, base URLs, and close/release behaviors should be checked against the documentation of the plugin version in use; do not copy configurations meant for a different API plugin type. Server ID `central` must match the ID in `settings.xml`.

## 6. Understanding the Close Operation Properly in the Compatibility Service

In legacy OSSRH, a staging repository was created, received artifacts, was then closed to run checks, and was released/promoted to publish contents to Maven Central.

In the compatibility service:

1. The plugin sends artifacts to the compatibility service.
2. Files are collected into a staging repository according to the service's rules.
3. When the repository is closed, contents are transferred into a deployment in the Central Publisher Portal.
4. The Portal performs validation.
5. The deployment is published automatically or awaits user confirmation depending on the publishing type.

Therefore:

| Legacy Operation | Meaning in Compatibility Path | Next Thing to Check |
| --- | --- | --- |
| Deploy/upload | Puts artifacts into the compatibility service's staging repository | Confirm all files and proper GAV |
| Close | Transfers the collected repository to Central Publisher Portal | Locate deployment in Portal, check validation |
| Release/promote | Should not be treated as final publish proof | Check publishing type and `deploymentState` in Portal |
| Drop staging repository | Cleans up a repository not yet transferred to Portal | Affects only the repository in the compatibility service |

Sonatype explicitly notes that the compatibility API does not have full Nexus-like close/release concepts; it provides manual endpoints to complete the transfer. For plugins using the Nexus Repository Manager 2 API, close is the event that triggers uploading the repository to the Portal. Final publishing still follows the Portal workflow.

### Three Publishing Types After Transfer to the Portal

The manual upload endpoint supports the `publishing_type` parameter:

| Value | Behavior |
| --- | --- |
| `user_managed` | Default; creates a deployment on the Portal for users to review, publish, or drop via the UI |
| `automatic` | Transfers deployment to Portal and requests automatic publishing if validation succeeds |
| `portal_api` | Only uploads deployment to Portal; CI continues querying and controlling via Portal Publisher API |

With `user_managed`, an authorized user must confirm Publish after validation passes. With `automatic`, do not send a manual publish command again; still monitor the final status. With `portal_api`, save the deployment ID and continue using the Portal's status/publish API.

## 7. Migrating Maven-like Plugins: maven-deploy and Gradle maven-publish

Maven-like plugins only send PUT requests to a Maven repository layout. They do not signal to the service where a deployment starts and ends. Sonatype's compatibility service distinguishes request batches by IP, so a manual upload step is required after all artifacts have been sent.

Sonatype has tested:

- Built-in Maven `maven-deploy` plugin.
- Built-in Gradle `maven-publish` plugin.

These are not Nexus Staging API plugins. Simply changing the URL and waiting for a deployment to appear on the Portal is not enough.

### Configuring a Maven-like Repository

Gradle example:

~~~kotlin
publishing {
    repositories {
        maven {
            name = "ossrhStagingApi"
            url = uri(
                "https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/"
            )
            credentials {
                username = providers.gradleProperty("centralUsername").orNull
                password = providers.gradleProperty("centralPassword").orNull
            }
        }
    }
}
~~~

Credentials must be the Portal token. After the publish task finishes sending all POMs, JARs, classifiers, signatures, and checksums, CI must call the manual upload endpoint from the same IP that sent the PUT requests.

### Calling Manual Upload After PUTs Complete

Endpoint:

~~~text
POST https://ossrh-staging-api.central.sonatype.com/manual/upload/defaultRepository/<namespace>
~~~

Namespace must be a namespace visible in Central Portal, e.g. `com.example`. Call example:

~~~bash
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://ossrh-staging-api.central.sonatype.com/manual/upload/defaultRepository/com.example?publishing_type=user_managed"
~~~

`CENTRAL_AUTH` is generated from the Portal user token. The command must run on the same runner/egress IP that uploaded the artifacts. Place this step right after the publish task in the same CI job to avoid requests being assigned to a different staging repository.

The `publishing_type` parameter can be `user_managed`, `automatic`, or `portal_api`. If omitted, `user_managed` is the default.

## 8. When You Cannot Add a Manual Upload Step to CI

You can search for an already created staging repository using the endpoint:

~~~text
GET https://ossrh-staging-api.central.sonatype.com/manual/search/repositories?ip=any&profile_id=<namespace>
~~~

Main query parameters:

| Parameter | Meaning |
| --- | --- |
| `profile_id` | Namespace or profile ID used by the plugin |
| `state` | Filter `open`, `closed`, or `released` |
| `ip=any` | Search repositories associated with credentials regardless of IP |
| `ip=client` | Default; search only repositories tied to the calling client's IP |
| `ip=<address>` | Filter by a specific IP |

The response contains a repository list with `key`, `state`, `portal_deployment_id`, and `warnings` if any. Note that the compatibility staging repository key is different from the Central Publisher Portal's deployment ID.

Once the right repository key is found:

- `POST /manual/upload/repository/<repository key>` to transfer repository contents to the Portal.
- `DELETE /manual/drop/repository/<repository key>` to clean up a compatibility repository you do not want to transfer.

Query example:

~~~bash
curl --request GET \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://ossrh-staging-api.central.sonatype.com/manual/search/repositories?ip=any&profile_id=com.example"
~~~

Example transferring a specific repository:

~~~bash
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://ossrh-staging-api.central.sonatype.com/manual/upload/repository/$REPOSITORY_KEY?publishing_type=user_managed"
~~~

After transfer, use `portal_deployment_id` to query status via the Central Publisher API. Do not use the compatibility service's repository key as a deployment ID for the Portal.

## 9. Distinguishing Dropping a Staging Repository from Dropping a Portal Deployment

These are two different services:

| Operation | Target | Meaning |
| --- | --- | --- |
| `DELETE /manual/drop/repository/<repository key>` | OSSRH Staging API compatibility service | Cleans up a staging repository not yet transferred to Portal |
| Drop deployment in Portal/API | Central Publisher Portal | Drops a deployment already transferred to Portal |

Sonatype notes that dropping a deployment on the Portal does not drop the repository in the compatibility service and vice versa. When a build fails, the compatibility repository may be in a bad state; find the right repository key and clean it up so it does not affect the next deploy from the same IP.

Before dropping:

1. Confirm the repository key belongs to the exact release being handled.
2. Check whether the repository has already been transferred to the Portal.
3. If evidence needs to be kept for support, save logs and state before cleaning up.
4. Do not use the `DELETE` repository endpoint with a Portal deployment ID.
5. If the deployment already entered the Portal, handle it via the UI or Publisher API according to deployment state.

Do not confuse a drop operation with deleting a released component. Artifacts already published to Maven Central are immutable; release errors must be addressed with a new version.

## 10. Reading the Deployment After Close or Manual Upload

When a repository transfers successfully, find the deployment in the Central Publisher Portal. You can use `portal_deployment_id` returned from manual search or the upload response.

Central Publisher API status endpoint:

~~~text
POST https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
~~~

Common states:

| State | Meaning |
| --- | --- |
| `PENDING` | Deployment received and awaiting validation |
| `VALIDATING` | Portal is checking the bundle |
| `VALIDATED` | Validation succeeded, awaiting publish if `user_managed` |
| `PUBLISHING` | Transferring artifacts to Maven Central |
| `PUBLISHED` | Successfully released |
| `FAILED` | Validation or publishing encountered an error; response contains errors |

With `user_managed`, publish a `VALIDATED` deployment via the Portal UI or the Publisher API publish `POST` endpoint. With `automatic`, continue polling until `PUBLISHED`. With `portal_api`, CI is responsible for orchestrating status and publish per the API docs.

Do not conclude success based on a plugin reporting that close or a release command finished. Only confirm a release after the deployment reaches `PUBLISHED` and artifacts can be downloaded from Maven Central.

## 11. Compatibility Service Limitations

The OSSRH Staging API is a partial reimplementation, not OSSRH restored intact. Limitations published by Sonatype:

- Staging repositories belong to individual users; multiple users publishing into one repository is not supported.
- With the Maven-like API, staging repositories are isolated by IP.
- Repositories must be closed or manually uploaded before appearing in the Central Publisher Portal.
- Once transferred to the Portal, a deployment's contents cannot be edited; to change a bundle, follow the drop/redeploy workflow.
- Not all plugins or all legacy Nexus workflows are supported.

In particular, if CI splits PUT steps across multiple runners with different IPs, the service may create different staging repositories or fail to assemble the release set properly. Keep upload and manual upload on the same runner/IP, or move to the direct Portal Publisher API to get an explicit deployment ID.

## 12. When Should You Leave the Compatibility Service Behind?

The compatibility service is suitable when:

- The project uses a stable Nexus Staging plugin and needs to minimize initial changes.
- The plugin does not yet support the Portal API directly.
- The team accepts per-user/IP limitations and can control egress IPs.

Consider migrating directly to the Portal when:

- Starting a new project or undertaking a major release process upgrade.
- CI is distributed across multiple runners/IPs.
- You want explicit control over deployment ID, status, publish, and drop.
- You want to eliminate dependence on a partial compatibility API.
- You need a workflow with more direct official support from Sonatype.

Direct options:

| Method | Characteristics |
| --- | --- |
| Central Publishing Maven Plugin | Maven plugin provided by Sonatype; integrates with Maven deploy lifecycle |
| Portal Publisher API | CI sends bundle, receives deployment ID, polls status, and publishes/drops |
| Upload bundle on Portal | Create bundle in Maven Repository Layout and upload via UI |
| Portal-supporting community Gradle plugin | Can use JReleaser or other plugins; check maintainer/support boundary |

Sonatype does not currently provide an official Gradle plugin to publish directly through the Central Publisher Portal per the Gradle documentation; community plugins do not automatically fall under Sonatype's plugin support scope.

## 13. Step-by-Step Migration Process

### Phase A: Inventory and Preparation

1. List plugins, versions, endpoints, server IDs, and secrets currently in use.
2. Determine whether the plugin uses the Nexus Staging API or Maven-like PUT API.
3. Sign in to Central Portal and verify namespaces have been migrated.
4. Generate a new Central Portal user token.
5. Record the test release GAV and owner.

### Phase B: Replace Endpoints and Credentials

1. Replace `oss.sonatype.org` or `s01.oss.sonatype.org` with the appropriate compatibility endpoint.
2. For Nexus Staging plugins, configure the `service/local` base URL.
3. For Maven-like plugins, configure the `deploy/maven2` URL and add a manual upload step.
4. Replace the OSSRH token with the Portal user token.
5. Ensure manual APIs use the `Bearer` header and exact namespace.
6. Keep a separate SNAPSHOT endpoint if the project publishes SNAPSHOTs.

### Phase C: Controlled Test Publish

1. Use a new test version; do not reuse an already published GAV.
2. Run build, signing, checksums, and upload.
3. For Nexus Staging plugins, close the repository and find the deployment in the Portal.
4. For Maven-like plugins, send manual upload from the same IP or search repository key and transfer.
5. Choose `user_managed` to review first on the initial test run.
6. Inspect Validation Results and deployment status.
7. Manually publish after validation succeeds.
8. Download POM/JAR from Central and verify GAV, checksums, and signatures.

### Phase D: Cut Over CI and Clean Up Legacy Configuration

1. Add steps to record both the repository key and Portal deployment ID.
2. Add status polling and `FAILED` handling.
3. Add cleanup drop logic targeting the right service if the compatibility repository fails.
4. Run a test release on the actual runner to confirm IP stability.
5. Delete legacy OSSRH secrets once confirmed no pipeline still uses them.
6. Update runbooks, dashboards, and team guides.
7. Evaluate a plan to migrate directly to the Portal API if the compatibility service is no longer suitable.

## 14. Common Errors and Resolutions

| Symptom | Cause | Resolution |
| --- | --- | --- |
| HTTP 401 after changing endpoint | Still using legacy OSSRH token | Generate a Central Portal user token and update secrets |
| HTTP 404 / connection failure to legacy host | OSSRH has shut down | Replace endpoint according to plugin type |
| Gradle `maven-publish` finishes upload yet no deployment in Portal | Missing manual upload or requests grouped by a different IP | Call manual upload/`defaultRepository` from the same IP or search repository key |
| Nexus plugin close succeeds yet not yet `PUBLISHED` | Close only transfers repository to Portal; deployment still awaits validation/publish | Locate Portal deployment, poll status, and publish per publishing type |
| Plugin calls wrong path | Confused base Nexus API with Maven-like deploy URL | Identify plugin type and use the proper endpoint |
| Repository stuck after build failure | Compatibility staging repository left in a bad state | Search repository by namespace/IP, save key, and drop the right repository |
| Dropped Portal deployment yet next upload still fails | Repository in compatibility service still remains | Clean up compatibility repository separately; two services are independent |
| Multiple runners create incomplete deployment | Maven-like API distinguishes repositories by IP | Keep upload/manual upload on the same IP or move to Portal API |
| Two users sharing a staging repository | Compatibility staging repositories are per-user | Use one publishing identity per upload or change workflow |
| Close finished yet deployment has no result yet | Portal is `PENDING`/`VALIDATING` | Poll status; do not re-upload just because validation is not complete |
| Release sent to snapshot endpoint | `snapshotRepository` configuration used by mistake | Separate release/SNAPSHOT repositories and verify version |
| Unknown if plugin is supported | Confused tested compatibility list with ownership | Check Sonatype's plugin table and support owner; provide POM/build logs when reporting bugs |

When reporting issues to Central Support, send the plugin/version, relevant POM or Gradle configuration snippets, endpoint, request path, timestamp, repository key or Portal deployment ID, and logs stripped of credentials. Do not send tokens, passwords, or private keys.

## 15. Migration Review Checklist

- [ ] Confirmed OSSRH has shut down and namespace is present in Central Portal.
- [ ] No release endpoint still points to `oss.sonatype.org` or `s01.oss.sonatype.org`.
- [ ] Classified plugin as Nexus Staging API or Maven-like API.
- [ ] New endpoint matches the plugin type.
- [ ] Replaced OSSRH token with Central Portal user token.
- [ ] Server IDs and secret mappings synchronized.
- [ ] Maven-like uploads include a manual endpoint and run from the same IP.
- [ ] Nexus plugin close is understood as transferring the repository to the Portal.
- [ ] Publishing type explicitly chosen: `user_managed`, `automatic`, or `portal_api`.
- [ ] CI stores repository key and Portal deployment ID separately.
- [ ] Dropping staging repository and dropping Portal deployment are not confused.
- [ ] Deployment tracked until `PUBLISHED`.
- [ ] Artifact downloaded from Central has proper GAV, checksums, and signatures.
- [ ] Release runbook and secrets updated.

## 16. Practical Exercises

### Exercise 1: Legacy OSSRH Endpoint

A POM still declares staging URL `https://s01.oss.sonatype.org/service/local/` and the pipeline returns a connection error.

**Question:** What needs to be determined before fixing the URL?

**Answer:** Determine whether the plugin uses the Nexus Repository Manager 2 Staging API or Maven-like PUT API. If it is a Nexus Staging plugin, switch the base URL to the compatibility service per plugin configuration. If Maven-like, use the `deploy/maven2` endpoint and add manual upload.

### Exercise 2: Old Token Returns HTTP 401

The team switched the endpoint to `ossrh-staging-api.central.sonatype.com` yet kept the OSSRH user token.

**Question:** Why was the request rejected?

**Answer:** The compatibility service requires a Central Portal user token. Generate a new token in the Portal, update secrets, and use a `Bearer` header for manual APIs.

### Exercise 3: Gradle Upload Shows No Deployment

Gradle `maven-publish` sends PUT requests successfully yet Central Portal has no deployment.

**Question:** Which step is missing?

**Answer:** Maven-like APIs do not know deployment boundaries. After uploading all artifacts, call `POST /manual/upload/defaultRepository/<namespace>` from the same IP. Or search repositories to get the key and call `manual/upload/repository/<key>`.

### Exercise 4: Is Close Equivalent to Published?

Gradle Nexus Publish Plugin reports close succeeded and the team assumes the artifact is now on Maven Central.

**Question:** What needs to be verified?

**Answer:** Close transfers the repository to the Central Publisher Portal. You must locate the deployment, track `PENDING`/`VALIDATING`/`VALIDATED`/`PUBLISHING`/`PUBLISHED`, and perform publish if using `user_managed`.

### Exercise 5: Dropping on the Wrong Service

CI calls `DELETE /manual/drop/repository/<key>` yet the Portal deployment still appears.

**Question:** Is this an API bug?

**Answer:** Not necessarily. That endpoint cleans up a repository of the OSSRH Staging API compatibility service. The Portal deployment is a separate object and must be dropped via the Portal UI/API if its state permits.

### Exercise 6: Runner Changes IP

The upload job runs on runner A, and the manual upload job runs on runner B with a different egress IP.

**Question:** Why might the deployment not be transferred properly?

**Answer:** The Maven-like compatibility API groups repositories by IP. Run upload and manual upload on the same runner/IP or move directly to the Portal Publisher API to avoid this limitation.

### Exercise 7: Choosing a Long-Term Migration Direction

An organization has many pipelines distributed across multiple runners, frequently needing to query deployments and handle automated publishing.

**Question:** Should the compatibility service be kept as the long-term architecture?

**Answer:** It can be kept temporarily if limits are satisfied, yet moving directly to the Portal Publisher API or Central Publishing Maven Plugin should be evaluated. The direct API provides clear deployment IDs and status/publish operations, better suited for distributed CI; factor in the cost of self-maintaining a client if not using the Maven plugin.

OSSRH migration is complete when pipelines **no longer depend on legacy endpoints/tokens, clearly understand that close only transfers staging repositories to the Portal, and verify the final deployment in the `PUBLISHED` state**. Inventorying plugins, replacing endpoints accurately by API type, adding manual upload for Maven-like workflows, and distinguishing the two drop operations enable a controlled transition without mistaking an upload for a completed release.

## Official References

- [Sonatype: OSSRH Sunset](https://central.sonatype.org/pages/ossrh-eol/) — shutdown date and migration paths.
- [Sonatype: Portal OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/) — compatibility endpoint, tested plugins, manual upload/search/drop, and limitations.
- [Sonatype: Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — deployment ID, status, publish, and drop on the Portal.
- [Sonatype: Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — Central Publishing Maven Plugin and credentials.
- [Sonatype: Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/) — Gradle options and support boundaries.
- [Sonatype: OSSRH Sunset Announcement](https://central.sonatype.org/news/20250326_ossrh_sunset/) — OSSRH end-of-life announcement.

The URLs and behaviors above were cross-checked against current Sonatype documentation on November 30, 2026. The compatibility service only implements part of the legacy staging API; before upgrading plugins or changing workflows, check current plugin documentation and OpenAPI specifications.
