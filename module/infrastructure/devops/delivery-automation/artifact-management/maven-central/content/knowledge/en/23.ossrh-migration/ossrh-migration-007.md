# Reconciling Deployment Transfer Steps When Using Tools That Only Send Files via the Maven Protocol

OSSRH (OSS Repository Hosting) previously provided staging endpoints based on Nexus Repository Manager 2. Many Maven and Gradle projects use tools that only send individual files following the Maven repository layout: POM, JAR, sources, Javadoc, signatures, and checksums are sent via PUT requests. This approach does not send an explicit signal telling the server when a deployment starts or finishes. When migrating to the Central Publisher Portal, that exact difference requires treating the upload step and the deployment creation step separately.

In the **OSSRH Migration** chapter of the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, this lesson reconciles how to transfer deployments when using tools that only send files via the Maven protocol. Learners will distinguish the Maven-like protocol from the Nexus Staging API, replace endpoints and credentials, transfer staging repositories into the Portal, monitor deployments, handle IPs and repository states, and evaluate when to keep the compatibility service versus migrating to a direct publishing mechanism. The goal is to maintain a verifiable release workflow after OSSRH ceased operations.

## 1. OSSRH Has Ended and Central Publisher Portal Manages Releases

Sonatype announced OSSRH reached end-of-life on **June 30, 2025**. Legacy OSSRH endpoints such as:

~~~text
https://oss.sonatype.org
https://s01.oss.sonatype.org
~~~

are no longer places to keep sending new releases. Namespaces were migrated to the Central Publisher Portal; publishers sign in with their legacy OSSRH account to check namespaces and access permissions. If a namespace is missing, contact Central Support to restore permissions.

What needs to change in pipelines is not only the hostname. Central Publisher Portal manages a deployment as a single unit of upload, validation, and publish. A tool that merely PUTs individual files to a Maven layout does not automatically create deployment boundaries as the Portal requires. Sonatype therefore provides the **OSSRH Staging API compatibility service** as a transitional layer for legacy plugins, while also supporting direct publishing via the Maven plugin, bundle upload, or Publisher API.

Foundational documentation:

- [OSSRH Sunset](https://central.sonatype.org/publish/publish-maven/)
- [Announcement of OSSRH End-of-Life Date](https://central.sonatype.org/news/20250326_ossrh_sunset/)
- [OSSRH Staging API compatibility service](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/)

## 2. First, Identify Which Protocol the Tool Uses

Not every plugin with "Nexus" in its name sends data the same way. Classify by the API the plugin calls:

| Tool Type | How It Sends Data | Aware of Deployment Boundaries? | Transition Step |
| --- | --- | --- | --- |
| Maven Deploy Plugin | PUTs individual files in Maven 2 repository layout | No | Use OSSRH Staging API compatibility service and call manual upload endpoint |
| Gradle maven-publish | PUTs POM, artifacts, and metadata in Maven layout | No | Use compatibility service and call manual upload endpoint |
| nexus-staging-maven-plugin | Uses Nexus Repository Manager 2 Staging API | Has close/release/drop operations | Change Nexus endpoint and Portal token; closing repository transfers contents to Portal |
| gradle-nexus/publish-plugin | Uses Nexus Repository Manager 2 Staging API | Has close/release/drop operations | Change Nexus endpoint and snapshot endpoint; closing repository transfers contents to Portal |
| central-publishing-maven-plugin | Builds bundle and sends directly to Central Publisher Portal | Yes | Configure Portal token and run Maven deploy |
| HTTP client / bundle uploader | Sends bundle to Publisher API | Yes | Manage upload, status, publish/drop directly via Portal API |

Maven Deploy Plugin and Gradle `maven-publish` are classic examples of **Maven-API-like clients**: they only generate a series of PUT requests to paths like `group/artifact/version/file`. They do not inform the server that the final request of a release has been sent. Therefore, changing only the URL to the compatibility service is not sufficient for the deployment to appear in the Central Publisher Portal's list.

## 3. Why Does a Sequence of PUTs Not Automatically Create a Deployment in the Portal?

A Maven repository stores files following the structure:

~~~text
com/acme/libs/acme-core/4.2.0/
    acme-core-4.2.0.pom
    acme-core-4.2.0.jar
    acme-core-4.2.0-sources.jar
    acme-core-4.2.0-javadoc.jar
    acme-core-4.2.0.jar.asc
    acme-core-4.2.0.pom.asc
    acme-core-4.2.0.jar.sha256
~~~

Clients can send individual files via PUT in any order. The server cannot be sure whether a version directory already has every required file, or whether the client still intends to send another classifier, signature, or checksum. OSSRH/Nexus RM2 previously solved this with staging repositories and close/release operations. Maven-like clients have no equivalent close operation.

Sonatype's compatibility service keeps the legacy file reception method, yet adds a **manual upload** step to package the staging repository and transfer it into a Central Publisher Portal deployment. With the Maven-like API, the service currently distinguishes staging repositories by client IP; therefore, pipelines must carefully manage egress IPs and the transition step.

## 4. Two Staging Layers to Distinguish

When using the compatibility service, two systems are involved:

| Layer | Role | Management Unit |
| --- | --- | --- |
| OSSRH Staging API compatibility service | Receives PUTs in Maven layout, holds temporary staging repository | Repository key / staging repository |
| Central Publisher Portal | Receives deployment bundle, validation, publish or drop | Deployment ID |

A staging repository not yet transferred into the Portal is not yet a deployment that can be published to Central. When manual upload succeeds, the Portal creates a separate deployment and can return a deployment ID. Afterward, Portal status is managed by the Portal workflow.

Both systems have separate cleanup actions. **Dropping a deployment in the Central Publisher Portal does not automatically drop the compatibility service's staging repository; dropping a repository in the compatibility service also does not delete a deployment already transferred into the Portal.** Identify the right layer and exact ID before cleaning up.

## 5. Replacing OSSRH Tokens with a Central Portal User Token

Publishers must generate a **Central Portal user token** from their Central Publisher Portal account. The token consists of a separate username and password dedicated to publishing. Legacy OSSRH tokens are no longer valid with the OSSRH Staging API compatibility service; using an old token will receive HTTP 401.

In Maven or Gradle, repository credentials are typically passed as the Portal user token's username/password. For manual HTTP API endpoints, Sonatype requires an `Authorization` header in `Bearer` format, where the value is Base64 of the string `username:password`.

Illustrative example:

~~~text
username: example_username
password: example_password
base64(username:password): ZXhhbXBsZV91c2VybmFtZTpleGFtcGxlX3Bhc3N3b3Jk
Authorization: Bearer ZXhhbXBsZV91c2VybmFtZTpleGFtcGxlX3Bhc3N3b3Jk
~~~

The values above only illustrate the format. Base64 is encoding, not encryption. Store tokens in a secret store or CI environment variables; do not commit tokens into POM/`build.gradle`, do not print tokens to logs, and do not enable shell tracing when constructing headers.

Documentation: [Generate a Portal Token](https://central.sonatype.org/publish/generate-portal-token/) and [Portal Publisher API authentication](https://central.sonatype.org/publish/publish-portal-api/).

## 6. Changing the Endpoint for Maven Deploy Plugin

If a pipeline uses Maven Deploy Plugin to send individual files, replace the legacy OSSRH endpoint with the compatibility service's Maven 2 deployment URL:

~~~text
https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/
~~~

Example configuration in POM:

~~~xml
<distributionManagement>
    <repository>
        <id>ossrh-staging-api</id>
        <name>Central Portal OSSRH compatibility service</name>
        <url>https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/</url>
    </repository>

    <snapshotRepository>
        <id>central-snapshots</id>
        <name>Central Portal snapshots</name>
        <url>https://central.sonatype.com/repository/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
~~~

In Maven `settings.xml`, the server ID must match the ID in `distributionManagement`:

~~~xml
<settings>
    <servers>
        <server>
            <id>ossrh-staging-api</id>
            <username>PORTAL_TOKEN_USERNAME</username>
            <password>PORTAL_TOKEN_PASSWORD</password>
        </server>
    </servers>
</settings>
~~~

Replace placeholders with secret references suitable for your CI environment; do not enter real tokens into committed files. When running:

~~~bash
./mvnw -B -ntp clean deploy
~~~

Maven Deploy Plugin sends the POM and artifacts to the compatibility service. This step only places files into a staging repository; an additional manual upload step is needed to transfer the staging repository to the Central Publisher Portal. Do not mark a release as successfully transferred merely because the deploy command exited with code 0.

## 7. Changing the Endpoint for Gradle maven-publish

With Gradle `maven-publish`, replace the legacy OSSRH repository URL with the Maven 2 compatibility service URL:

~~~kotlin
publishing {
    repositories {
        maven {
            name = "ossrhStagingApi"
            url = uri(
                "https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/"
            )

            credentials {
                username = providers.environmentVariable(
                    "CENTRAL_TOKEN_USERNAME"
                ).get()
                password = providers.environmentVariable(
                    "CENTRAL_TOKEN_PASSWORD"
                ).get()
            }
        }
    }
}
~~~

In CI, configure the two environment variables from the secret store:

~~~text
CENTRAL_TOKEN_USERNAME
CENTRAL_TOKEN_PASSWORD
~~~

Gradle sends publication files following the Maven repository layout. Just like Maven Deploy Plugin, completing PUTs does not mean Central Publisher Portal has received a deployment. The pipeline must call the manual upload endpoint after all modules, classifiers, POMs, signatures, and checksums have been sent.

Ensure all upload requests and the manual upload are performed from the same public egress IP. If runners are provisioned across regions or use different NATs, the compatibility service may classify staging repositories differently than expected.

Gradle documentation: [The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html).

## 8. Adding Manual Upload to the End of the CI Job

For Maven-like clients, Sonatype provides the endpoint:

~~~http
POST https://ossrh-staging-api.central.sonatype.com/manual/upload/defaultRepository/<namespace>
Authorization: Bearer <base64-token>
~~~

The `namespace` parameter is a verified namespace in the Central Publisher Portal, not arbitrarily derived from an artifact name. Illustrative example with namespace `com.acme.libs` and `user_managed` mode:

~~~bash
set +x

CENTRAL_AUTH="$(printf '%s' "${CENTRAL_TOKEN_USERNAME}:${CENTRAL_TOKEN_PASSWORD}" | base64 | tr -d '\r\n')"

curl --silent --show-error --fail \
  --config <(printf 'header = "Authorization: Bearer %s"\n' "$CENTRAL_AUTH") \
  --request POST \
  "https://ossrh-staging-api.central.sonatype.com/manual/upload/defaultRepository/com.acme.libs?publishing_type=user_managed"

unset CENTRAL_AUTH
~~~

This example uses Bash process substitution, suited for Linux/macOS runners running Bash. Do not enable `set -x`; do not echo the `CENTRAL_AUTH` variable; keep this step in the same job or on the same runner with a stable egress IP as the file upload step. If CI uses multiple runners, check NAT/egress settings so both steps exit through the same IP.

The endpoint has the `publishing_type` parameter:

| Value | Behavior |
| --- | --- |
| `user_managed` | Default. Transfers deployment into Portal for publisher review, then publish or drop in Portal |
| `automatic` | Transfers deployment and auto-publishes to Maven Central after validation succeeds |
| `portal_api` | Only transfers deployment into Portal; pipeline continues using Portal Publisher API to read status and publish/drop |

For the first migration, `user_managed` allows inspecting the deployment in the Portal before making it public. Only switch to `automatic` once the team has verified all preflight checks and release approval gates.

## 9. If You Cannot Add Manual Upload to CI

You can search for the staging repository created by the Maven-like API and transfer a specific repository. Call:

~~~http
GET https://ossrh-staging-api.central.sonatype.com/manual/search/repositories?ip=any&profile_id=<namespace>
Authorization: Bearer <base64-token>
~~~

Parameters:

- `ip=any`: searches repositories belonging to the credentials in use, without restricting to the current request's IP.
- `ip=client`: searches only repositories associated with the current IP; this is the default.
- `profile_id`: namespace or profile ID used by the plugin, per publisher configuration.
- `state`: can filter `open`, `closed`, or `released`.

The response may contain:

~~~json
{
  "repositories": [
    {
      "key": "staging-repository-key",
      "state": "open",
      "portal_deployment_id": null,
      "warnings": []
    }
  ]
}
~~~

Values in the JSON are only examples. Based on the repository key, transfer the repository:

~~~http
POST https://ossrh-staging-api.central.sonatype.com/manual/upload/repository/<repository-key>
Authorization: Bearer <base64-token>
~~~

Or clean up a staging repository that should not be transferred:

~~~http
DELETE https://ossrh-staging-api.central.sonatype.com/manual/drop/repository/<repository-key>
Authorization: Bearer <base64-token>
~~~

If the response includes `portal_deployment_id`, save this ID to monitor status in the Central Publisher Portal. Before `POST` or `DELETE`, cross-check repository key, namespace, IP, state, and release version; do not pick a repository just because it is the first result.

## 10. Distinguishing Maven-like Clients from Nexus Staging API Plugins

If the project uses `nexus-staging-maven-plugin` or `gradle-nexus/publish-plugin`, the plugin already understands the staging repository concept and close/release/drop operations. In that case, you do not need to mechanically apply the manual upload step meant for individual files like Maven Deploy Plugin.

With `gradle-nexus/publish-plugin`, Sonatype instructs replacing the Nexus URL with:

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

After configuration, the plugin continues executing the staging workflow as before. When the repository is closed, the compatibility service transfers that repository to the Central Publisher Portal. The publisher continues validation and publishing per Portal policy.

With `nexus-staging-maven-plugin`, update the Nexus endpoint and credentials according to the corresponding plugin/compatibility service guide. Check the plugin version in use and the logs of the close step; do not assume every plugin bearing the name Nexus has identical compatibility.

Sonatype has tested the compatibility service with `gradle-nexus/publish-plugin`, `nexus-staging-maven-plugin`, Gradle `maven-publish`, and Maven `maven-deploy` (the latter two require manual endpoints). Other plugins may work, but require checking documentation or testing separately.

## 11. Direct Migration Path Using Central Publishing Maven Plugin

The compatibility service is a transitional layer to minimize changes for legacy plugins. For Maven projects, you can skip sending individual files to the staging compatibility service and use the Central Publisher Portal's official plugin:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.sonatype.central</groupId>
            <artifactId>central-publishing-maven-plugin</artifactId>
            <version>0.12.0</version>
            <extensions>true</extensions>
            <configuration>
                <publishingServerId>central</publishingServerId>
                <deploymentName>acme-core-4.2.0</deploymentName>
                <autoPublish>false</autoPublish>
                <waitUntil>validated</waitUntil>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

In `settings.xml`, declare server ID `central` with the Portal token username/password:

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

After configuration, run:

~~~bash
./mvnw -B -ntp clean deploy
~~~

The plugin creates a staging directory, generates checksums, packages a bundle, and uploads the bundle to the Portal. By default `autoPublish=false` and `waitUntil=validated`; the build waits for Portal validation and stops for the publisher to review the deployment. If you want auto-publish after validation, configure `autoPublish=true` and `waitUntil=published`.

Example plugin version `0.12.0` is the version in Sonatype documentation at the time of writing; check release notes and choose a project-approved version when upgrading.

**The plugin does not automatically create all bundle prerequisites.** The project still needs to generate a sources JAR, Javadoc JAR, PGP signatures, and required POM metadata. The plugin generates checksums for files in the bundle under its default configuration, yet checksums do not replace GPG signatures and POM content checks.

Documentation: [Publishing with the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/).

## 12. Using Portal Publisher API When Self-Managing Deployments

If the current tool can create a Maven-layout bundle yet is not directly compatible with the Portal, you can upload the bundle via the Publisher API instead of sending individual PUTs to the compatibility service.

Basic flow:

1. Create a ZIP bundle following Maven Repository Layout, containing POM, JAR, sources/Javadoc, signatures, and checksums.
2. Send the bundle via `POST /api/v1/publisher/upload` with `multipart/form-data`.
3. Save `deploymentId` from the response.
4. Call `POST /api/v1/publisher/status?id=<deploymentId>` to track validation.
5. When state is `VALIDATED`, publish via the Portal UI or `POST /api/v1/publisher/deployment/<deploymentId>`.
6. Wait for state `PUBLISHED` and verify artifacts from Maven Central.

Use `USER_MANAGED` when a manual approval gate is needed; use `AUTOMATIC` when the workflow is already controlled and you want the Portal to auto-publish after validation. For large deployments, you can choose to upload via the compatibility manual API with `portal_api` and then continue using the Publisher API.

Documentation: [Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) and [Upload a Deployment Bundle](https://central.sonatype.org/publish/publish-portal-upload/).

## 13. Limitations to Factor In When Keeping the Compatibility Service

The compatibility service is a partial reimplementation of the OSSRH/Nexus Repository Manager 2 Staging API, not a full Nexus Repository Manager 2. Sonatype publishes several limitations:

- Staging repositories are tied to a user; multiple users publishing into one repository is not supported.
- Repositories created via the Maven-like API are isolated by IP.
- Staging repositories must be closed or manually uploaded before appearing in the Central Publisher Portal.
- After a repository is transferred into the Portal, the publisher can manually test, publish, or drop the deployment; contents of an already transferred deployment cannot be edited.
- Dropping a staging repository and dropping a Portal deployment are two operations on two different services.

Because the Maven-like API classifies by IP, multiple parallel releases running from the same egress IP can make identifying repositories difficult. Avoid concurrent release pipelines sharing an IP unless you have verified how that configuration separates repositories. If the workflow requires multiple publishers, multiple runners, or precise deployment control, consider moving to the direct Publisher API or a Portal-aware plugin.

## 14. Diagnosing Errors During Migration

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| HTTP 401 | Using legacy OSSRH token or wrong Portal token | Generate new Portal user token, verify username/password and Bearer header |
| PUT succeeds yet Portal sees no deployment | Manual upload endpoint not called | Call `POST` manual upload from the same IP that uploaded files |
| Manual upload cannot find repository | Different IP, wrong `namespace`/`profile_id`, or wrong user token | Search with `ip=any`, check `profile_id` and account |
| Multiple release files merged into one staging repository | Maven-like pipelines sharing an IP | Separate egress IPs or serialize releases; check repository key before uploading |
| Repository in failed or incomplete state | Partial file upload failed or release interrupted | Search repository, inspect state, drop failed staging repository if not yet transferred to Portal |
| Portal deployment created yet validation fails | Missing POM metadata, signature, checksum, or required file | Inspect Validation Results; fix bundle and create a new deployment |
| Dropped in Portal yet staging repository remains | Operated at the wrong layer | Search compatibility service repository and clean up separately if needed |
| Closed staging repository yet not public on Central | Close only transfers contents to Portal; validation/publish steps remain | Inspect deployment in Portal and its status |
| Snapshot does not enter release staging | Snapshot uses a separate repository URL | Check `snapshotRepository` or `centralSnapshotsUrl` |

When a build fails, the staging repository may be left in a bad state and obstruct the next publish from the same IP. Find the exact repository key and clean it up in the compatibility service if it does not need to be transferred. If the deployment already entered the Portal, handle it according to Portal status; do not assume dropping on one service automatically syncs to the other.

## 15. Controlled Migration Plan

Migration can be broken into the following steps:

1. **Inventory:** record plugins, versions, OSSRH endpoints, server IDs, snapshot URLs, and close/release steps currently in use.
2. **Verify account:** sign in to Central Publisher Portal, confirm namespaces and publish permissions.
3. **Generate new credentials:** create a Portal user token, update the secret store, and retire old tokens per policy.
4. **Classify protocol:** determine whether the plugin is a Maven-like PUT client or a Nexus RM2 Staging API client.
5. **Change endpoints:** configure the compatibility service or direct Portal plugin.
6. **Add transition step:** for Maven-like clients, add manual upload after all files have been sent successfully.
7. **Stabilize IP:** ensure the PUT step and manual upload use the same egress IP; avoid multiple releases competing for the same staging identity.
8. **Run USER_MANAGED test:** create a deployment with an appropriate test version, confirm the Portal receives the right namespace/GAV, and validation passes.
9. **Inspect artifacts:** cross-check POM, JAR, sources, Javadoc, signatures, checksums, and dependency resolution.
10. **Finalize publish:** publish only after reviewing the right deployment and obtaining release approval.
11. **Monitor Central:** wait for `PUBLISHED`, re-download artifacts, and check consumer resolution.
12. **Evaluate direct migration:** once the compatibility path is stable, plan migrating to `central-publishing-maven-plugin` or Portal Publisher API to reduce reliance on the compatibility layer.

Do not use a version already public on Maven Central to re-test the same GAV. Published components follow an immutability policy; migration tests should use a new unpublished version and `user_managed` mode so you can review before making it public.

## 16. Practical Exercise and Self-Check Questions

**Exercise.** A Java project uses Maven Deploy Plugin to send POM, JAR, sources, and Javadoc to OSSRH. After OSSRH's end-of-life date, the team changes the URL to the compatibility service and Maven deploy finishes successfully, yet no deployment appears in the Central Publisher Portal.

Perform the following:

1. Explain why the sequence of PUTs did not create a deployment in the Portal.
2. Identify the exact namespace in the Central Publisher Portal.
3. Update `distributionManagement` and `settings.xml` with the compatibility endpoint and Portal user token.
4. Write a CI step calling `POST` manual `upload/defaultRepository` after deploy completes.
5. Explain why the manual upload step must use the same egress IP as the PUT step.
6. Describe how to find the staging repository using `GET manual/search/repositories?ip=any`.
7. Distinguish dropping a staging repository from dropping a Portal deployment.
8. Propose a direct migration option using `central-publishing-maven-plugin`.
9. Write a deployment verification checklist before publishing.

**Question 1.** Why does Gradle `maven-publish` need a manual upload step when using the OSSRH Staging API compatibility service?

**Answer:** The plugin only sends PUTs following the Maven repository layout and does not signal when a deployment finishes. Manual upload establishes the boundary to transfer the staging repository to the Central Publisher Portal.

**Question 2.** Is changing the URL from `s01.oss.sonatype.org` to `ossrh-staging-api.central.sonatype.com` enough?

**Answer:** Not for Maven-like clients. You must replace the OSSRH token with a Portal user token and add a manual upload or search/upload repository step for the deployment to appear in the Portal.

**Question 3.** Why must manual upload run from the same IP as the file upload step?

**Answer:** The compatibility service currently distinguishes staging repositories created by the Maven-like API by IP. If the manual request comes from a different IP, the service may fail to locate the repository that just received the files.

**Question 4.** Do Nexus Staging API plugins require the same manual upload step as Maven Deploy Plugin?

**Answer:** Usually no. Those plugins already have the staging repository and close concepts; when switched to the compatibility service, closing the repository transfers contents into the Central Publisher Portal. You still must monitor validation and publish in the Portal.

**Question 5.** Can a Portal user token replace an OSSRH token on the compatibility service?

**Answer:** Yes, and it is the required credential. Using an old OSSRH token will return HTTP 401.

**Question 6.** If manual upload returns a deployment yet validation fails, should you immediately resend the same PUTs?

**Answer:** You should not. Read Validation Results and identify the error. Fix the bundle and create a new deployment per release policy; avoid creating duplicate repositories or repeating unhandled data.

**Question 7.** Why should `central-publishing-maven-plugin` be considered over the compatibility service in the long run?

**Answer:** The direct Portal plugin builds a bundle and uploads following the Central Publisher Portal's deployment model. It eliminates the IP-dependent transition step of Maven-like PUT clients and reduces reliance on a partial reimplementation of the Nexus Staging API.

---

## Official References

- [Sonatype — OSSRH Sunset](https://central.sonatype.org/publish/publish-maven/)
- [Sonatype — OSSRH Sunset Announcement](https://central.sonatype.org/news/20250326_ossrh_sunset/)
- [Sonatype — Publish Using the OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/)
- [Sonatype — Publish Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/)
- [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/)
- [Sonatype — Upload a Deployment Bundle](https://central.sonatype.org/publish/publish-portal-upload/)
- [Sonatype — Generate a Portal Token](https://central.sonatype.org/publish/generate-portal-token/)
- [Gradle — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html)
- [Apache Maven — Maven Deploy Plugin](https://maven.apache.org/plugins/maven-deploy-plugin/)

Endpoint names, states, parameters, and compatible plugin lists may be updated by Sonatype. Before changing production pipelines, cross-check current compatibility service and OpenAPI documentation. Namespaces, GAVs, repository keys, tokens, and versions in examples are illustrative data.

**Applied rule:** For tools that only PUT files following the Maven layout, uploading files and creating a Portal deployment are two separate steps. Replace the token, change the endpoint, keep the egress IP stable, and call manual upload after all files have been sent successfully. Then verify the deployment in the Portal and publish only after validation and release details have been reviewed.
