# Using Outdated OSSRH Guides as the Current Portal Workflow

Many Maven Central guides on the Internet still describe the old workflow: opening a ticket at issues.sonatype.org, configuring an OSSRH account, deploying to oss.sonatype.org or s01.oss.sonatype.org, creating a staging repository, and running close and release steps. That is the **OSSRH (Nexus Repository Manager 2)** workflow. The OSSRH service reached end-of-life and shut down on **June 30, 2025**.

The current publishing workflow uses the **Central Publisher Portal** at central.sonatype.com. The Portal manages namespaces, publisher permissions, user tokens, deployment bundles, validation, and publishing. Consequently, copying configuration verbatim from an old OSSRH article can lead to defunct endpoints, rejected tokens, plugins failing to create deployments visible in the Portal, or pipelines reporting success while the component remains unpublished.

There is one exception to distinguish: Sonatype still provides the **Portal OSSRH Staging API** as a compatibility layer for certain older plugins. This is a new service forwarding a subset of the Nexus 2 API to the Portal, not the old OSSRH reopened. This compatibility layer requires a Portal user token and a new URL; some Maven-style plugins require extra manual operations for the deployment to appear in the Portal.

This lesson belongs to the **Common Mistakes** chapter in the Maven Central artifact management module. The module guides you through GAV identification, namespace verification, POM preparation, artifact signing, and release verification. This lesson helps spot signs of outdated guides, select the right migration path, and verify releases against the actual state of the Central Publisher Portal.

After this lesson, you will be able to:

- Identify endpoints, plugins, tokens, and operations belonging to the retired OSSRH workflow.
- Distinguish legacy OSSRH from the compatible Portal OSSRH Staging API.
- Sign in to the Central Publisher Portal and verify migrated namespace permissions.
- Register and verify namespaces via DNS or code hosting.
- Generate a Portal user token and replace old credentials in builds/CI.
- Migrate Maven to the Central Publishing Maven Plugin.
- Choose an appropriate Gradle integration, understanding community plugin limitations and the compatibility API.
- Distinguish upload, validation, publish, and the PUBLISHED state.
- Build a migration checklist to avoid deploying to the wrong endpoint or reusing old configurations.

## 1. Recognizing signs of outdated OSSRH guides

A guide may be outdated if it asks for one or more of the following actions:

- Opening a namespace registration ticket at issues.sonatype.org.
- Using a JIRA key like OSSRH-xxxxx as the verification record for a new registration workflow.
- Configuring the server URL as https://oss.sonatype.org or https://s01.oss.sonatype.org.
- Using an OSSRH username/password or OSSRH user token in a publishing plugin.
- Configuring nexus-staging-maven-plugin to create a staging repository on Nexus 2.
- Running close/release/drop goals against an old staging repository.
- Relying on the Nexus Staging Repository Manager UI to close and promote releases.
- Using a Maven/Gradle configuration from an article that does not mention Central Publisher Portal, deployment bundles, or Portal user tokens.

These terms may still appear in migration documentation because the Portal OSSRH Staging API intentionally preserves part of the Nexus 2 compatibility interface. Always check the actual URL and token before concluding which system a plugin is talking to.

Sonatype confirmed that OSSRH reached EOL and shut down on June 30, 2025. Old OSSRH accounts sign in to the Central Publisher Portal with the same username/password; if a previously granted namespace is missing, contact Central Support to verify permissions. See [OSSRH Sunset](https://central.sonatype.org/pages/ossrh-eol/) and the [OSSRH EOL announcement](https://central.sonatype.org/news/20250326_ossrh_sunset/).

## 2. How do legacy OSSRH and Central Publisher Portal differ?

| Aspect | Legacy OSSRH/Nexus 2 workflow | Current Central Publisher Portal |
| --- | --- | --- |
| Publishing service | OSSRH server on Nexus Repository Manager 2 | Central Publisher Portal |
| UI | Nexus Staging Repository Manager | central.sonatype.com |
| Namespace registration | Legacy ticket/support workflow | Namespace request and verification in Portal |
| Proof of ownership | Ticket key, DNS/SCM per old instructions | Verification Key in Portal, DNS TXT, or code-hosting proof |
| Build authentication | OSSRH credentials/token | Portal user token |
| Endpoint | oss.sonatype.org or s01.oss.sonatype.org | Portal Maven plugin/API or OSSRH Staging API compatibility endpoint |
| Maven integration | nexus-staging-maven-plugin and legacy deploy setup | central-publishing-maven-plugin |
| Gradle integration | gradle-nexus/publish-plugin or Maven-like PUT workflow to OSSRH | Direct Portal integration via evaluated solution, or OSSRH Staging API |
| Release management | Staging repository, close, release/promote | Deployment, validation, publish |
| Final outcome | Release promoted from OSSRH staging | Deployment reaches PUBLISHED and is available on Maven Central |

Legacy OSSRH and the Portal are not two names for the same endpoint. Plugins may still keep names like `nexus-staging` or `gradle-nexus` because they are used with the compatibility layer; a plugin's name does not prove it is connecting to the old OSSRH server.

It is also important to distinguish a namespace from a groupId. A namespace is a publishing permission scope tied to a publisher/domain or source hosting. A groupId is part of an artifact's coordinates. Before publishing, an artifact's groupId must belong to a namespace the account is authorized to use.

Sources: [Sonatype — OSSRH Sunset](https://central.sonatype.org/pages/ossrh-eol/) and [What is the difference between a groupId and a namespace?](https://central.sonatype.org/faq/namespaces-vs-groupids/).

## 3. Parts of old guides to drop or replace

| Old instruction | Current problem | Replace with |
| --- | --- | --- |
| Register at issues.sonatype.org | Old JIRA intake has been decommissioned | Create an account and namespace in Central Publisher Portal |
| Create an OSSRH staging profile | No longer how Portal manages namespaces | Check namespaces and publisher access in Portal |
| Upload to oss.sonatype.org or s01.oss.sonatype.org | OSSRH has shut down | Portal Maven plugin/API or Sonatype-designated compatibility endpoint |
| OSSRH user token | Does not work with Portal; requests may return 401 | Generate a Portal user token |
| nexus-staging-maven-plugin to OSSRH | Plugin still targets old API if URL is unchanged | Use central-publishing-maven-plugin or switch endpoint to OSSRH Staging API if compatibility is needed |
| Close staging repository | Not a Portal validation state | Track deployment state VALIDATING/VALIDATED |
| Release staging repository | Not a Portal publish action | Publish deployment in Portal or use AUTOMATIC |
| Wait for Nexus staging repository to disappear | Not proof Portal has published | Confirm deployment state PUBLISHED and verify artifact on Central |

Old articles may still be accurate regarding certain artifact requirements such as POM, sources/Javadoc, GPG/PGP signatures, and checksums. Do not discard those requirements just because an article mentions OSSRH. Cross-check them against current Central publication requirements.

## 4. Signing in to the Portal and verifying migrated namespaces

OSSRH Sunset instructs legacy publishers to sign in to central.sonatype.com using the same username/password used for OSSRH. After signing in:

1. Open the account menu in the top-right corner.
2. Select View Namespaces.
3. Review the account/organization namespace list.
4. Match the groupId prefixes of artifacts being published against the corresponding namespaces.
5. Check which publisher users have publishing permissions.
6. If an old namespace does not appear, verify you are using the exact account that previously owned the namespace.
7. If the namespace is still missing or publish permission is absent, contact Central Support at central-support@sonatype.com and provide the namespace and account to inspect.

Do not create a new namespace just because you do not see the old one. The namespace may be attached to another account, registered under the OSSRH flow, or require Sonatype to restore permissions. Creating a duplicate namespace can cause ownership and groupId confusion.

Sonatype announced that OSSRH namespaces were migrated to the Central Publisher Portal. The namespace documentation also instructs checking both the Central Portal Namespaces and OSSRH Namespaces sections; if the expected namespace is absent, check the account first before requesting support. Sources: [OSSRH Sunset](https://central.sonatype.org/pages/ossrh-eol/) and [Register a Namespace — Existing OSSRH Namespaces](https://central.sonatype.org/register/namespace/).

## 5. Registering a new namespace via the Portal workflow

For new publishers, namespaces are registered in the Central Publisher Portal. A namespace is usually based on a domain or code-hosting account:

| Ownership | Example namespace |
| --- | --- |
| Domain example.com | com.example |
| Domain springframework.org | org.springframework |
| GitHub user myusername | io.github.myusername |
| GitLab user myusername | io.gitlab.myusername |
| Gitee user myusername | io.gitee.myusername |
| Bitbucket user myusername | io.bitbucket.myusername |

Basic steps:

1. Create or sign in to an account at central.sonatype.com.
2. Open View Namespaces in the account menu.
3. Select Add Namespace and enter the namespace based on domain or code-hosting identity.
4. The Portal creates a request in the Unverified state.
5. Open Verify Namespace to view the Verification Key.
6. Perform the ownership proof step according to the namespace type.
7. Only confirm verification after the DNS TXT record or repository proof is ready.
8. Wait for the status to change to Verified.

### Verification via DNS TXT

If the groupId starts from a domain owned by the organization, the Portal provides a Verification Key. Create a DNS TXT record with this exact value at the corresponding domain.

For example, namespace `com.example` is checked at domain `example.com`. Sonatype warns against placing the record by mistake at `com.example.com` or an arbitrary subdomain. Verify the DNS record is published and resolves before clicking Confirm; confirming too early may cause an NXDOMAIN result to be cached and delay the next check.

### Verification via code hosting

For personal namespaces like `io.gitlab.myusername`, the Portal requires creating a temporary public repository named exactly after the Verification Key. This repository only serves as proof of ownership of the code-hosting account and can be deleted after the namespace is verified.

If signing in to the Portal with GitHub, Sonatype can automatically grant the `io.github.<github-username>` namespace in many cases. This automatic grant applies to the GitHub username used to sign in; it does not apply by default to GitHub organization namespaces.

Sources: [Sonatype — Register a Namespace](https://central.sonatype.org/register/namespace/) and [Why do I need to verify project ownership?](https://central.sonatype.org/faq/verify-ownership/).

## 6. Generating a Portal user token and replacing old credentials

A common migration mistake is changing the URL while keeping the old OSSRH token. The Portal requires a user token generated from the Account page of the Central Publisher Portal. OSSRH tokens and Portal tokens are two different credentials; using an OSSRH token with the Portal Staging API can return HTTP 401.

Workflow:

1. Sign in to central.sonatype.com with a publisher account that has permission on the namespace.
2. Open Account.
3. Select Generate User Token.
4. Store the token username and password in a secret manager or user-level build settings.
5. Replace old credentials in CI, Maven settings, or Gradle secret configuration.
6. Confirm the build's publishing server ID points to the right credentials.
7. Do not commit tokens to Git and do not print tokens in build logs.

Example Maven user settings:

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

The example above uses placeholders; replace them with the token username/password issued by the Portal. The server ID must match `publishingServerId` in the Maven plugin.

For the Publisher API, Sonatype documentation requires an `Authorization Bearer` header built from the Base64 encoding of the token username, a colon, and the token password. Do not build Basic Auth yourself using Portal login credentials; use the user token per the API guide.

Sources: [Sonatype — Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/) and [Publisher API Authentication](https://central.sonatype.org/publish/publish-portal-api/).

## 7. Migrating Maven from the OSSRH plugin to Central Publishing Maven Plugin

An older Maven project often has `nexus-staging-maven-plugin`, `distributionManagement` pointing to OSSRH, and a server credentials ID like `ossrh`. When migrating directly to the Portal, replace the publishing integration with `central-publishing-maven-plugin`.

Plugin example:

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
                <autoPublish>false</autoPublish>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Version 0.12.0 is the version in the current Maven plugin documentation at the time of writing. When updating a project, check official release notes to choose a version compatible with your Maven/JDK/toolchain.

Maven settings must have server ID `central` as shown in the token section above. Once configured, run:

~~~bash
mvn clean deploy
~~~

The plugin stages artifacts, generates checksums and a deployment bundle, and uploads it to the Central Publisher Portal. The plugin does not generate every prerequisite automatically: the project must still prepare the POM, sources/Javadoc JARs, and GPG/PGP signatures as required.

### Distinguishing validation from publish

By default, `autoPublish` is `false`. A build can finish after the bundle is uploaded and validation passes, while the deployment waits for a user to click Publish in the Portal.

If CI policy allows automatic publishing, configure:

~~~xml
<configuration>
    <publishingServerId>central</publishingServerId>
    <autoPublish>true</autoPublish>
    <waitUntil>published</waitUntil>
</configuration>
~~~

`waitUntil=published` tells the plugin to wait until the deployment is uploaded, validated, and published. Do not enable `autoPublish` solely to avoid manual clicks; this decision must align with review processes, release approvals, and token access controls.

Do not continue using `nexus-staging:close` or `nexus-staging:release` as default steps for the Portal Maven plugin. Follow the lifecycle managed by the Central Publishing Maven Plugin.

Source: [Sonatype — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/).

## 8. Migrating Gradle and Maven-like plugins

Gradle has several publishing approaches, so migration requires checking which plugin and request protocol the build uses.

### Direct Portal integration

Sonatype currently states that there is no official Gradle plugin released by Sonatype for the Central Publisher Portal. Portal documentation lists JReleaser and several community plugins as options; publishers must evaluate their reliability, maintenance, token handling, and bundle generation themselves.

If choosing a community plugin, check:

- Is the plugin actively maintained with a release compatible with the project's Gradle version?
- Does it support the Central Publisher Portal API or upload bundles in the right format?
- Are tokens read from a secret manager or a protected local file?
- Can manual publishing or automatic publishing be chosen according to policy?
- Is there a way to retrieve the deployment ID and track the final state?
- Can the bundle be tested before upload and validation errors handled?

### Portal OSSRH Staging API for older plugins

If changes to older Nexus 2 plugins need to be minimized, Sonatype provides the Portal OSSRH Staging API. This is a compatibility service translating a subset of Nexus Repository Manager 2 requests to the Central Publisher Portal.

For example, the Gradle Maven Publish Plugin can configure a repository URL:

~~~kotlin
publishing {
    repositories {
        maven {
            name = "ossrhStagingApi"
            url = uri(
                "https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/"
            )
            credentials {
                username = providers.gradleProperty("centralTokenUsername").get()
                password = providers.gradleProperty("centralTokenPassword").get()
            }
        }
    }
}
~~~

Credentials here must be a Portal user token, not an OSSRH token. Supply values via Gradle user properties or a secret manager; do not commit them into `build.gradle.kts` or project `gradle.properties`.

With plugins that only send PUT requests following Maven repository layout, the service cannot automatically tell boundaries between deployments. Therefore, an additional manual API endpoint call is required per Sonatype documentation to transfer the deployment to the Portal and make it appear on the Deployments page. Changing only the URL without adding the necessary steps can mislead users into thinking a release was uploaded while the Portal shows no deployment.

With Gradle `maven-publish`, after uploading all artifacts, CI can invoke:

~~~bash
curl --request POST \
  --header "Authorization: Bearer <PORTAL_BEARER_TOKEN>" \
  "https://ossrh-staging-api.central.sonatype.com/manual/upload/defaultRepository/com.example"
~~~

Replace `com.example` with the actual namespace shown in the Portal. This request must be executed from the same IP used to upload artifacts; therefore, place it right after the publish task in the same CI job/runner. If you need to locate the repository from another step, the API supports `GET /manual/search/repositories?ip=any&profile_id=<namespace>`, followed by `POST /manual/upload/repository/<repository key>` to transfer the repository to the Portal. Manual endpoints also require a Portal Bearer token. Do not put real tokens into committed scripts or logs.

### Limitations of the compatibility layer

- This is a partial reimplementation of the OSSRH/Nexus 2 Staging API, not a complete clone.
- Some plugins are compatibility-tested by Sonatype; others may be untested.
- Maven-like deployments are partitioned by IP in some workflows.
- The staging repository must be closed or the manual upload endpoint called for it to appear in the Portal.
- Once a deployment is transferred to the Portal, its contents can no longer be edited; if changes are needed, create a new deployment.
- A Portal user token is required; old OSSRH tokens are rejected.

Prefer direct Portal integration when supported by your project's plugins and workflow. Use the compatibility API as an intentional transitional step and clearly document who is responsible for calling manual endpoints, checking validation, and publishing.

Sources: [Sonatype — Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/) and [Portal OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/).

## 9. Understanding deployment states instead of Nexus close/release

OSSRH staging used to instruct publishers to close a staging repository and then release/promote it. The Central Publisher Portal uses its own deployment lifecycle:

| Portal state | Meaning |
| --- | --- |
| PENDING | Bundle has been uploaded and is waiting for the validation service |
| VALIDATING | Portal is validating the deployment |
| VALIDATED | Validation passed; deployment awaits publisher clicking Publish if using USER_MANAGED |
| PUBLISHING | Deployment has been published manually or automatically and is syncing to Maven Central |
| PUBLISHED | Artifact has been pushed to Maven Central |
| FAILED | Deployment encountered errors; check errors and validation results |

Do not use the VALIDATED state as proof that the release is finished. If the deployment uses `USER_MANAGED`, you must click Publish in the Portal or call the Publisher API publish endpoint. If using `AUTOMATIC`, the Portal automatically transitions to publish after validation passes.

A pipeline should only report a release complete when it receives the PUBLISHED state. If the log only says the bundle was uploaded or validated, those are intermediate steps.

### Upload and status check API

The Publisher API uploads bundles at endpoint:

~~~text
POST https://central.sonatype.com/api/v1/publisher/upload
~~~

The request uses `multipart/form-data` with a part named `bundle` and the Portal token in the `Authorization Bearer` header. The API returns a deployment ID to track status.

Check status via endpoint:

~~~text
POST https://central.sonatype.com/api/v1/publisher/status?id=<deployment-id>
~~~

If the deployment was uploaded with `USER_MANAGED` and is `VALIDATED`, the publisher can call the publish endpoint or use the Portal UI. `AUTOMATIC` instructs the Portal to publish automatically once validation passes.

Do not copy real tokens into examples, logs, or tickets. The API docs provide full examples for upload, status, publish, and drop; consult current documentation when implementing a client.

Sources: [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) and [Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/).

## 10. Why you should not copy old OSSRH articles verbatim

An outdated article can cause a publisher to misconfigure multiple layers at once:

1. Creating namespace tickets through a retired workflow.
2. Creating the wrong type of credentials.
3. Configuring shut-down OSSRH endpoints.
4. Using plugins that only understand old staging repositories.
5. Waiting for close/release operations that do not exist in the direct Portal workflow.
6. Treating an upload-success log as proof the component is public.
7. Failing to inspect the deployment in the Central Publisher Portal.

Evaluate guides by their update date and referenced URLs, not by whether an article still ranks on a popular blog or whether a plugin can still be resolved from the Gradle Plugin Portal/Maven Central.

In particular, do not confuse these three concepts:

- **OSSRH**: the legacy Nexus 2 service, now EOL and shut down.
- **Central Publisher Portal**: the current publishing service.
- **Portal OSSRH Staging API**: a compatibility layer for part of the Nexus 2 Staging API, forwarding requests to the Portal.

The fact that "OSSRH" still appears in the compatibility API's name does not mean the old OSSRH endpoints still operate.

## 11. Migration table by symptom

| Symptom | Common cause | Remediation |
| --- | --- | --- |
| URL oss.sonatype.org or s01.oss.sonatype.org is unreachable | Pipeline still calls shut-down OSSRH endpoint | Migrate to Portal plugin/API or documented compatibility endpoint |
| HTTP 401 when calling Portal | Using OSSRH token or wrong credentials | Generate a Portal user token and update secrets |
| Old namespace not visible | Signed in to wrong account or permissions not migrated properly | Check legacy OSSRH account, contact Central Support |
| Cannot create new namespace | Namespace already exists or ownership not verified | Check existing namespaces and complete DNS/code-hosting verification |
| Gradle publish runs but Portal shows no deployment | Maven-like plugin only PUTs artifacts, missing manual upload endpoint | Follow OSSRH Staging API guide or switch to direct Portal integration |
| nexus-staging:close cannot find staging repo | Using Nexus 2 logic against direct Portal | Migrate to Portal deployment lifecycle |
| Portal reports VALIDATED but artifact not on Central | Deployment still awaiting manual publish | Click Publish or configure AUTOMATIC per release policy |
| Old plugin reports incompatibility errors | Compatibility API only supports part of Nexus 2 API | Check plugin on compatibility list, provide config/logs to Central Support, or switch API |
| Bundle fails validation | POM, signature, sources/Javadoc, or file layout non-compliant | Read Validation Results, fix build, and upload a new deployment |
| Token appears in logs | Debug mode or old plugin logs credentials | Rotate token, reduce debug output, update plugin, and audit logs |

## 12. Hands-on lab: identifying and migrating an old OSSRH configuration

Suppose a project has a legacy configuration:

~~~xml
<plugin>
    <groupId>org.sonatype.plugins</groupId>
    <artifactId>nexus-staging-maven-plugin</artifactId>
    <version>1.6.13</version>
    <extensions>true</extensions>
    <configuration>
        <serverId>ossrh</serverId>
        <nexusUrl>https://s01.oss.sonatype.org/</nexusUrl>
        <autoReleaseAfterClose>true</autoReleaseAfterClose>
    </configuration>
</plugin>
~~~

Exercise:

1. Flag `s01.oss.sonatype.org` as a legacy OSSRH endpoint.
2. Identify what kind of credentials server ID `ossrh` retrieves.
3. Sign in to the Central Publisher Portal and check migrated namespace permissions.
4. Generate a Portal user token.
5. Replace server credentials in user settings with the new token.
6. Replace the Maven publishing integration with `central-publishing-maven-plugin`.
7. Configure `publishingServerId` as `central`.
8. Choose manual publish or `autoPublish` according to release policy.
9. Run the build to create a bundle in a test environment and inspect bundle contents before uploading.
10. If uploading to test the Portal, track the deployment ID and VALIDATED/PUBLISHED states; do not treat `BUILD SUCCESS` as complete.
11. For old Gradle plugins, look up the OSSRH Staging API and determine whether the manual upload endpoint is required.
12. Document the URL, token source, plugin version, deployment ID, and migration result in the release runbook.

You do not need to publish a public test artifact to complete the exercise. You can create a bundle with `skipUpload`, review the files, and describe the steps required in the Portal.

### Self-check questions

1. On what date did OSSRH end operations?
2. Why is issues.sonatype.org no longer the place to register new namespaces?
3. Why can the URL s01.oss.sonatype.org not be kept after migration?
4. How do an OSSRH token and a Portal user token differ?
5. Is the Portal OSSRH Staging API the old OSSRH server?
6. Why might Gradle `maven-publish` need a manual upload endpoint when using the compatibility API?
7. How are namespace and groupId related?
8. On which domain must DNS TXT verification for namespace `com.example` be placed?
9. Does an automatic GitHub namespace usually attach to a username or an organization?
10. Which part of `nexus-staging-maven-plugin` does the Maven Central Publishing Maven Plugin replace?
11. How does VALIDATED differ from PUBLISHED?
12. When should the direct Portal API be used instead of the OSSRH Staging API layer?

## 13. Checklist for migrating away from legacy OSSRH guides

### Account and namespace

- [ ] Signed in to Central Publisher Portal with the right publisher account.
- [ ] Old OSSRH namespace is visible and has publish permission.
- [ ] If the namespace is missing, verified the account and contacted Central Support.
- [ ] New namespaces registered and verified via DNS TXT or code hosting.
- [ ] Artifact `groupId` lies within an authorized namespace.

### Credentials and endpoints

- [ ] Generated a new Portal user token.
- [ ] Replaced old OSSRH tokens in Maven/Gradle/CI.
- [ ] No publishing requests go to oss.sonatype.org or s01.oss.sonatype.org.
- [ ] Portal API or OSSRH Staging API URL matches the migration plan.
- [ ] Credentials are not committed to Git or printed in logs.

### Build integration

- [ ] Maven migrated to `central-publishing-maven-plugin` when publishing directly via Portal.
- [ ] Gradle uses an appropriate Portal integration or compatibility API.
- [ ] Community plugins evaluated for maintenance, token handling, and deployment status.
- [ ] If using a Maven-like plugin via compatibility API, manual endpoints are added.
- [ ] No longer assuming Nexus 2 close/release are Portal states.

### Release verification

- [ ] Bundle contains the right POM, JAR, sources/Javadoc, and signatures.
- [ ] Validation Results have zero errors.
- [ ] Deployment published manually or automatically per policy.
- [ ] Final state is PUBLISHED.
- [ ] Artifact can be resolved from Maven Central by the expected GAV.
- [ ] Migration runbook records plugins, endpoints, token sources, and troubleshooting steps.

## Official References

- [Sonatype Central — OSSRH Sunset](https://central.sonatype.org/pages/ossrh-eol/): OSSRH shutdown date and migration guide.
- [Sonatype — Announcement of OSSRH End-of-Life](https://central.sonatype.org/news/20250326_ossrh_sunset/): EOL schedule announcement.
- [Sonatype Central — Register a Namespace](https://central.sonatype.org/register/namespace/): choosing, registering, and verifying namespaces.
- [Sonatype Central — What Happened To issues.sonatype.org?](https://central.sonatype.org/faq/what-happened-to-issues-sonatype-org/): JIRA decommission and current support channels.
- [Sonatype Central — Generating a Portal Token](https://central.sonatype.org/publish/generate-portal-token/): generating a Portal user token.
- [Sonatype Central — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): Maven plugin configuration, credentials, upload, validation, and autoPublish.
- [Sonatype Central — Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/): Gradle support status and community plugins.
- [Sonatype Central — Portal OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/): compatibility endpoint, new tokens, manual endpoints, and limitations.
- [Sonatype Central — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/): bundle upload, deployment ID, status, and publish.
- [Sonatype Central — Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/): validation and publishing flow in the Portal.
