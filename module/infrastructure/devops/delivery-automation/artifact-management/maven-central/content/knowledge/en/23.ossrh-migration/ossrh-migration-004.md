# Replacing OSSRH Credentials with a Portal User Token

A project that previously released JVM libraries through OSSRH typically stores a username/password or an OSSRH user token in Maven settings, Gradle properties, and CI secrets. When migrating to the Central Publisher Portal, replacing a single environment variable is not enough if the token, endpoint, and plugin in use belong to different services.

OSSRH ended operations on June 30, 2025. OSSRH namespaces have been migrated to the Central Publisher Portal. The account used to sign in to the Portal may still be the legacy username/password account, but the credential for publishing must be a **Portal user token generated inside the Portal**. Legacy OSSRH tokens cannot authenticate against the Portal OSSRH Staging API and may return HTTP 401.

This lesson belongs to the **OSSRH Migration** chapter and focuses on how to generate a Portal user token, replace legacy credentials in Maven and Gradle, choose between the compatibility publishing path or migrating straight to the Portal, protect tokens in CI, and verify the post-migration release.

## 1. Distinguishing Three Types of Credentials

Before changing configuration, distinguish between the Portal account, the Portal user token, and legacy OSSRH credentials.

| Type | What Is It Used For? | Used Directly in Current Publish Builds? |
|---|---|---|
| Portal account username/password | Signing in to Central Publisher Portal and managing namespaces/accounts | Should not be used as a publishing credential |
| Portal user token username/password | Authenticating Maven/Gradle plugins or generating the Authorization header for the Portal API | Yes |
| Legacy OSSRH token | Authenticating with OSSRH/Nexus Staging before the service shut down | No; Portal OSSRH Staging API rejects old tokens with HTTP 401 |

A Portal user token is a separate credential pair generated from the User Tokens page. When configuring plugins, you typically put the token username into the username field and the token password into the password field. Do not replace these two values with an email address, Portal login password, or a Base64 string.

### 1.1. Legacy Login Accounts Can Still Be Used to Enter the Portal

Legacy OSSRH publishers can sign in to the Central Publisher Portal using the username/password account they previously used to sign in to OSSRH. Being able to sign in does not mean that credential is still allowed for publishing in Maven/Gradle.

If signing in succeeds yet you do not see the legacy namespace, check the account/organization and contact Central Support to restore publish permissions. Do not work around a missing namespace by creating a new namespace with a similar name; doing so can corrupt ownership and GAV identity.

### 1.2. OSSRH Has Shut Down, But a Compatibility Service Exists

The name **OSSRH Staging API** is easy to misunderstand. It is a compatibility service provided by the Central Publisher Portal to forward a subset of legacy Nexus Repository Manager 2 APIs to the Portal. It is not the legacy OSSRH server and does not bring OSSRH back online.

Therefore, there are two migration paths:

- Keep the legacy plugin during the transition period and switch the endpoint to the Portal OSSRH Staging API, while replacing the OSSRH token with a Portal user token.
- Move to the Central Publisher Portal's direct publishing mechanism, such as Central Publishing Maven Plugin, bundle upload, or Publisher API.

Do not mix legacy OSSRH endpoints, compatibility endpoints, and direct Portal endpoints in the same configuration.

## 2. Generating a Portal User Token

Tokens are generated from the Central Publisher Portal. Perform this using an account that has permission to publish to the project's namespace.

1. Sign in at [Central Publisher Portal](https://central.sonatype.com/).
2. Open the User Tokens page at https://central.sonatype.com/usertoken.
3. Select **Generate User Token**.
4. Enter a display name to identify its purpose, e.g. `order-client-release-ci`.
5. Choose an expiration period appropriate for your operational policy.
6. Generate the token and save both the token username and token password into a secret manager.

The Portal only displays the credentials when the token is created; after closing the dialog, you cannot view that pair again. If lost, generate a new token instead of searching for the token in logs or old configuration files.

### 2.1. Choosing Token Names and Expiration Deliberately

Token names should indicate the consuming system and purpose, such as:

- `library-release-github-actions`;
- `company-maven-release`;
- `gradle-publisher-prod`.

If an organization has multiple repositories or environments, create separate tokens per publisher/CI pipeline when token policies and namespace permissions allow. This lets you revoke one token without disrupting every project.

Choose an expiration aligned with your rotation cycle. Shorter-lived tokens limit exposure if a credential leaks, but pipelines must have a process to replace tokens before expiration. Do not pick an expiration date without someone responsible for tracking it.

### 2.2. Storing Tokens Immediately After Creation

Save the credential pair in a secret manager or controlled secret storage. Do not:

- commit tokens to Git;
- write tokens into `pom.xml`, `build.gradle`, or `gradle.properties` inside the repository;
- send tokens through issues, chat, email, or pull requests;
- store them in CI artifacts or caches;
- take screenshots of the token dialog to share;
- print the token or its Base64 value into logs.

Base64 is only encoding, not encryption. If someone obtains the Base64 string of the token pair, they can decode the credentials back.

## 3. Replacing Credentials in Maven settings.xml

With Maven, publishing plugins read credentials from the `server` section in `settings.xml`. The server ID must match the ID used by the plugin.

Example when using Central Publishing Maven Plugin directly:

~~~xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username>${env.CENTRAL_TOKEN_USERNAME}</username>
            <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
        </server>
    </servers>
</settings>
~~~

In this example:

- `CENTRAL_TOKEN_USERNAME` is the token username generated by the Portal.
- `CENTRAL_TOKEN_PASSWORD` is the token password generated by the Portal.
- `central` must match `publishingServerId` in the plugin. If `publishingServerId` is omitted, the current plugin defaults to ID `central`.

Do not place literal tokens into a committed settings file. The settings file can live in the developer's user home or be generated temporarily in CI from a secret manager.

### 3.1. Configuring Central Publishing Maven Plugin

Direct publishing through the Portal uses the plugin `org.sonatype.central:central-publishing-maven-plugin`. Illustrative minimal configuration:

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

`0.12.0` is an example version per current plugin documentation at the time of writing. Pin a specific version tested with your project's Maven/JDK and read the release notes before upgrading.

When running `mvn deploy`, the plugin creates a deployment bundle and sends it to the Portal for validation. With `autoPublish=false`, the deployment typically waits for a publisher to review and click Publish in the Portal. Only enable `autoPublish=true` after release gates and approval workflows for the project have been verified.

### 3.2. If Still Using Nexus Staging Maven Plugin via Compatibility API

If the project has not migrated the plugin yet and uses `org.sonatype.plugins:nexus-staging-maven-plugin`, you can use the Portal OSSRH Staging API during the transition. In that case, keep the server ID referenced by the plugin, e.g. `ossrh`, while replacing the endpoint and credentials.

Plugin configuration example:

~~~xml
<plugin>
    <groupId>org.sonatype.plugins</groupId>
    <artifactId>nexus-staging-maven-plugin</artifactId>
    <version>1.7.0</version>
    <extensions>true</extensions>
    <configuration>
        <serverId>ossrh</serverId>
        <nexusUrl>https://ossrh-staging-api.central.sonatype.com/service/local/</nexusUrl>
    </configuration>
</plugin>
~~~

This is an illustrative configuration for the compatible plugin. Check the plugin version in use and the specific features your project requires. In `settings.xml`, the ID `ossrh` must still match the plugin's `serverId`:

~~~xml
<settings>
    <servers>
        <server>
            <id>ossrh</id>
            <username>${env.CENTRAL_TOKEN_USERNAME}</username>
            <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
        </server>
    </servers>
</settings>
~~~

What changed are the credential values and the server URL. Keeping ID `ossrh` in plugin configuration does not mean the credentials remain the OSSRH token; the pair must be the Portal user token.

### 3.3. Do Not Confuse Server ID with Token Username

`server.id` is the link name between Maven settings and the plugin. It is not the token username, namespace, or `groupId`.

For example, if the plugin has `publishingServerId` set to `central`, settings must contain a server with ID `central`. If a legacy plugin has `serverId` set to `ossrh`, settings must have server ID `ossrh`, even when the username/password inside have been replaced with the Portal token.

## 4. Replacing Credentials in Gradle

Gradle Nexus Publish Plugin typically reads credentials from project properties `sonatypeUsername` and `sonatypePassword`. These can be supplied via environment variables following the `ORG_GRADLE_PROJECT_...` convention:

~~~bash
export ORG_GRADLE_PROJECT_sonatypeUsername="$CENTRAL_TOKEN_USERNAME"
export ORG_GRADLE_PROJECT_sonatypePassword="$CENTRAL_TOKEN_PASSWORD"
~~~

In PowerShell:

~~~powershell
$env:ORG_GRADLE_PROJECT_sonatypeUsername = $env:CENTRAL_TOKEN_USERNAME
$env:ORG_GRADLE_PROJECT_sonatypePassword = $env:CENTRAL_TOKEN_PASSWORD
~~~

Source variables `CENTRAL_TOKEN_USERNAME` and `CENTRAL_TOKEN_PASSWORD` must be provided from a secret manager or CI protected variables. Do not hardcode them into the project's `gradle.properties`.

### 4.1. Updating the Endpoint of Gradle Nexus Publish Plugin

If continuing to use `io.github.gradle-nexus.publish-plugin` via the Portal OSSRH Staging API, repository configuration must point to the compatibility URL:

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

Property names `sonatypeUsername` and `sonatypePassword` are the convention this plugin looks for. Other plugins may use different property names; read the documentation for your exact plugin version before changing variables.

After configuring the endpoint and Portal token, the compatible plugin's close/release tasks will transfer the staging repository to the Portal according to the service's workflow. Monitor the deployment in the Central Publisher Portal to confirm status.

### 4.2. Plain Gradle maven-publish Needs a Deployment Transfer Step

Gradle `maven-publish` only sends files via `PUT` requests following the Maven repository layout. It does not inherently describe the boundary between two deployments. When using the Portal OSSRH Staging API, you must use the compatibility endpoint and add a manual upload step to move the received repository into the Portal.

Example repository declaration:

~~~kotlin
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
~~~

After all artifacts of a release have finished uploading, CI must call `POST /manual/upload/defaultRepository/<namespace>` from the same IP that uploaded the files. `<namespace>` is the namespace shown in the Central Publisher Portal, not an arbitrary deployment name. If this step is omitted, files may sit in the compatibility service without appearing in the Portal's Deployments list.

If you do not want to manage manual endpoints and upload boundaries yourself, consider using a plugin that supports the staging API or moving to a direct Portal publishing solution.

## 5. Using a Portal User Token with the Publisher API

When calling the Publisher API directly, the token is sent in the HTTP `Authorization` header. The API requires Base64 encoding of the two token values joined by a colon:

~~~text
tokenUsername:tokenPassword
~~~

Then use a header of the form:

~~~text
Authorization: Bearer <base64(tokenUsername:tokenPassword)>
~~~

Illustrative example with dummy values:

~~~bash
printf '%s' 'example_username:example_password' | base64
~~~

Do not run this example with real credentials in documentation, logs, or shell history. In real runs, retrieve both values from a secret manager and avoid enabling shell tracing. Base64 does not protect secrets; it only transforms data into another representation.

### 5.1. Prefer Bearer Authorization

The Portal API documents the standard `Bearer` header. The compatibility service also requires a `Bearer` token for manual endpoints. There is a non-standard `UserToken` scheme supported for compatibility, but documentation recommends `Bearer`; do not design new integrations around the legacy scheme.

### 5.2. Plugins and APIs Accept Credentials in Two Different Formats

This is an important distinction:

| Integration Method | Passed Value |
|---|---|
| Maven/Gradle plugins using repository credentials | Token username and token password in two separate fields |
| Publisher API or manual endpoints | A single Base64 string from `tokenUsername:tokenPassword`, placed after `Bearer` |

Do not paste a Base64 string into the username or password field of Maven/Gradle. Do not send a separated username/password pair in an `Authorization` header if the endpoint requires a `Bearer` token.

## 6. Choosing the Right Migration Path

Not every project has to replace its plugin at the same time. Choose a migration path based on the plugin, the extent of build changes, and CI control.

| Path | Main Changes | When Suitable |
|---|---|---|
| Portal OSSRH Staging API | Replace token, change to compatibility URL, keep most of the Nexus staging plugin | Want to minimize initial changes or current plugin is already tested compatible |
| Central Publishing Maven Plugin | Use Portal plugin directly, server ID, and Portal token | Maven project wanting to use the Sonatype-supported Portal mechanism |
| Portal Publisher API / bundle upload | Build bundle yourself, upload, and track deployment | Pipeline needs granular control or already has custom release tooling |
| Portal-supporting Gradle community plugin | Change plugin/config per plugin docs | Gradle project wanting to publish directly via the Portal |

The Portal OSSRH Staging API is a partial compatibility layer for the Nexus Repository Manager 2 Staging API. It lets legacy plugins keep working within supported limits, but it is not a full replica of OSSRH.

### 6.1. When Should You Migrate Straight to the Portal?

If a Maven project can update its plugin and release pipeline, Central Publishing Maven Plugin is the direct integration path documented by Sonatype. This removes reliance on legacy staging assumptions and uses the Portal's deployment bundles.

For Gradle, current Sonatype documentation does not provide an official Gradle plugin for the Portal. You can use the OSSRH Staging API with a legacy plugin or choose a community plugin that supports the Portal. Check the plugin's maintenance status, version, issues, and support scope before putting it into a release pipeline.

### 6.2. Do Not Mix Two Publishing Paths in the Same Release

Do not run Central Publishing Maven Plugin and Nexus Staging Plugin simultaneously for the same publication without an explicit design. Doing so may send two deployments or produce diverging results between the direct Portal and the compatibility service.

Pick one upload mechanism per release pipeline. After upload, monitor the deployment in the Portal and only publish after validation succeeds.

## 7. Updating CI/CD Secrets

After generating a Portal token, replace secrets in CI. Do not reuse legacy variable names to hold old OSSRH values; rename them as well, or at minimum update their contents and documentation to avoid confusion.

GitHub Actions example:

~~~yaml
- name: Publish to Maven Central
  run: ./mvnw --batch-mode -Prelease deploy
  env:
    CENTRAL_TOKEN_USERNAME: ${{ secrets.CENTRAL_TOKEN_USERNAME }}
    CENTRAL_TOKEN_PASSWORD: ${{ secrets.CENTRAL_TOKEN_PASSWORD }}
~~~

In the `settings.xml` used by Maven, these environment variables are referenced as shown in the earlier example. If using Gradle, map them to the project properties required by the plugin.

GitLab CI example:

~~~yaml
publish:
  stage: publish
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
    - when: never
  script:
    - ./mvnw --batch-mode -Prelease deploy
~~~

In GitLab, create `CENTRAL_TOKEN_USERNAME` and `CENTRAL_TOKEN_PASSWORD` as protected CI/CD variables. Restrict them to protected tags/branches and expose them only to publish jobs. Pull request check jobs do not need the Central token.

### 7.1. Replacing Tokens in a Controlled Order

A safe rotation workflow:

1. Generate a new Portal user token.
2. Save the new token in the secret manager.
3. Update the test environment or protected release pipeline.
4. Check server ID, variable names, and endpoint configuration.
5. Run build/package and review the bundle before executing an actual publish.
6. Execute a controlled release and confirm the deployment appears in the Portal.
7. Revoke the old token once confirmed no job still uses it.

If an old token has been exposed, revoke it immediately and accept the need to update pipelines using it. Do not keep a compromised token around merely to preserve rollback capability.

### 7.2. Do Not Put Secrets in Artifacts or Caches

Do not cache Maven settings containing tokens, Gradle properties with tokens, GPG keyrings, or the release runner's home directory. Do not upload those files as CI artifacts. Dependency caches may be used separately, but must be isolated from credentials.

## 8. Verifying Migration Before the First Real Publish

A migration is only complete when the build uses the Portal token and sends the deployment to the right service. Replacing an environment variable while keeping a legacy OSSRH endpoint does not prove the integration has migrated.

Check in sequence:

- The Portal account sees the namespace to be released.
- The token was generated from the User Tokens page and is still valid.
- Maven server ID matches `publishingServerId` or `serverId`.
- Gradle property names match the plugin in use.
- The endpoint is no longer `oss.sonatype.org` or `s01.oss.sonatype.org`.
- The compatibility API is configured with the right URL and includes a manual upload step if using a Maven-like plugin.
- Central Publishing Maven Plugin creates the bundle and sends the deployment to the Portal.
- POM, JAR, sources/Javadoc, checksums, and signatures have been verified.
- The deployment appears in the Portal and reaches the expected status.

Do not run `mvn deploy` on a real release tag just to test whether the token is right. Review configuration, generate a local bundle if the plugin supports it, and verify GAVs and files before granting publish permissions to the release job.

### 8.1. Understanding BUILD SUCCESS Properly

With Central Publishing Maven Plugin, `mvn deploy` can finish successfully after the bundle is uploaded and validation completes, while the deployment still awaits the user clicking Publish. Therefore:

- `BUILD SUCCESS` does not necessarily mean the artifact has appeared on Maven Central.
- `VALIDATED` means the bundle passed validation, not necessarily that it has been published.
- `PUBLISHED` is the status confirming the Portal has published the deployment.

After publishing, check the GAV on the public repository and run an independent consumer verification.

## 9. Common Errors After Replacing Credentials

| Symptom | Possible Cause | Resolution |
|---|---|---|
| HTTP 401 from OSSRH Staging API | Still using legacy OSSRH token or using account password instead of Portal token | Generate a new Portal user token and update the username/password pair |
| HTTP 401 from Publisher API | Wrong Base64, missing `:`, expired/revoked token, or wrong header | Re-encode from the token pair, use `Bearer`, check secret |
| HTTP 403 | Account lacks permission for namespace or token belongs to an unauthorized publisher | Check namespace/organization and publish permissions |
| Maven reports server credentials not found | `server.id` does not match `serverId`/`publishingServerId` | Synchronize the ID in the plugin and `settings.xml` |
| Maven still calls s01.oss.sonatype.org | `nexusUrl` or `distributionManagement` still has legacy endpoint | Update endpoint to compatibility API or direct Portal plugin |
| Gradle does not pick up token | Wrong project property name or environment variable not exported | Use the plugin's exact property names and check job environment |
| Upload succeeds but Portal shows no deployment | Gradle `maven-publish` has not called manual upload endpoint | Call `POST /manual/upload/defaultRepository/<namespace>` after upload, from the same IP |
| Deployment in compatibility service not transferred | Staging repository has not been closed or manually uploaded | Check close/manual endpoint workflow and repository state |
| Portal shows missing namespace | Signed-in account has not been granted namespace permissions | Contact Central Support to restore permissions |
| Legacy plugin reports endpoint/operation error | Plugin calls a Nexus 2 API outside the supported subset | Check compatibility matrix, upgrade plugin, or move to direct Portal API |

### 9.1. Interpreting Errors by Authentication Layer

- **401 Unauthorized:** usually invalid credentials, wrong token type, expired token, or malformed header.
- **403 Forbidden:** authentication may have passed, yet the publisher lacks permission to operate on the namespace/resource.
- **404 Not Found:** may be calling the wrong endpoint, wrong path, or a service that no longer exists.
- **BUILD SUCCESS with no deployment:** inspect the upload/close/manual transfer workflow, not just credentials.

Do not repeatedly retry with the same token when encountering 401. Check the token type, server ID, and endpoint first; retrying does not fix invalid credentials.

## 10. Points to Watch When Using the OSSRH Staging API

The compatibility service supports a subset of Nexus Repository Manager 2 APIs, so there are operational differences compared to previous OSSRH.

### 10.1. Maven-like API Repositories Are Distinguished by IP

For plugins that only send `PUT`s to a Maven repository layout, the service receives no explicit signal for when one deployment ends and the next begins. The compatibility service currently groups request batches by client IP.

Therefore, send all artifacts of a single release from the same CI job/egress IP. Do not split uploads of the same deployment across multiple runners or different IPs.

### 10.2. Manual Upload Must Use the Exact Namespace

With the Maven-like API, after finishing uploading files, CI calls:

~~~text
POST https://ossrh-staging-api.central.sonatype.com/service/local/manual/upload/defaultRepository/<namespace>
~~~

`<namespace>` must be a granted namespace visible in the Central Publisher Portal. Per Sonatype documentation, the request must be made from the same IP that sent the previous files.

If using the search API to locate a staging repository instead, you can query the manual search endpoint and then call upload or drop by repository key. Do not use legacy OSSRH repository keys for Portal deployments.

### 10.3. Staging API and Portal Are Two Different Services

Dropping a repository in the compatibility service does not mean the deployment is dropped in the Portal, and vice versa. After a repository has been uploaded to the Portal, continue managing state via the Portal deployment.

Save the returned deployment ID and use the Portal Publisher API to monitor it if your workflow requires automated status checks.

## 11. Migration Checklist

**Account and token**

- [ ] Signed in to Central Publisher Portal.
- [ ] Legacy namespace visible and account has publish permissions.
- [ ] Dedicated Portal user token generated.
- [ ] Token username/password stored in secret manager.
- [ ] Expiration and person responsible for rotation recorded.
- [ ] No job still uses legacy OSSRH tokens.

**Maven/Gradle configuration**

- [ ] Maven `server.id` matches `publishingServerId` or `serverId`.
- [ ] Settings uses Portal token via environment variables.
- [ ] Gradle property names match the plugin.
- [ ] Legacy endpoint replaced with Portal compatibility URL or direct Portal route.
- [ ] Maven-like Gradle publish includes manual upload endpoint if using compatibility API.
- [ ] Two publishing mechanisms are not running simultaneously for the same release.

**CI/CD and release**

- [ ] Secret granted only to protected release jobs.
- [ ] Token not committed or cached.
- [ ] Release runner maintains the same egress IP within one compatibility upload.
- [ ] POM, GAV, artifacts, checksums, and signatures verified.
- [ ] Deployment appears on Central Publisher Portal.
- [ ] `PUBLISHED` status confirmed and consumer resolves the artifact.
- [ ] Old token revoked after migration or immediately upon any sign of exposure.

## 12. Practical Exercise

A Java project previously published using `nexus-staging-maven-plugin`. In `settings.xml`, the project had server ID `ossrh` with legacy username/password. The POM pointed `nexusUrl` to `https://s01.oss.sonatype.org/`. CI used secrets `OSSRH_USERNAME` and `OSSRH_PASSWORD`. After switching to the Portal, publishing returns HTTP 401.

Determine:

1. Why does signing in to the Central Portal with the old account succeed while publishing still fails?
2. Where is a Portal user token generated and which values need to be saved?
3. Is it necessary to change server ID `ossrh` in every case?
4. What is the new compatibility endpoint?
5. If using Central Publishing Maven Plugin directly, which server ID must match in settings?
6. Why must you not use the Portal account password instead of a token?
7. If the project uses plain Gradle `maven-publish`, what extra step must be added for the deployment to appear on the Portal?

**Hint:** Account login and publishing token are two different credentials. Generate a Portal user token, replace username/password in the secret store, keep the server ID if the plugin still references `ossrh`, and update `nexusUrl` to `ossrh-staging-api.central.sonatype.com/service/local/`. If migrating to the Portal Maven plugin, use `publishingServerId` matching the server ID in settings. For Gradle `maven-publish`, call the manual upload endpoint after sending all artifacts.

Migration is complete when builds no longer use legacy OSSRH credentials or endpoints, the Portal user token is properly scoped, plugins retrieve the right username/password pair, and deployments appear in the Central Publisher Portal. **Replace the token and endpoint at the same time, verify the server ID per plugin, and track the deployment to PUBLISHED before considering the first post-migration release successful.**

## Official References

- [OSSRH Sunset](https://central.sonatype.org/pages/ossrh-eol/) — OSSRH shutdown date, namespace migration, and migration paths.
- [Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/) — generating tokens, setting name/expiration, and saving credentials.
- [Publish via the Central Publisher Portal Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — direct Maven plugin, server ID, and `settings.xml`.
- [Publish via the OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/) — compatible endpoint, Portal token authentication, and manual upload.
- [Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — Bearer authentication and deployment management API.
- [Publish via Gradle](https://central.sonatype.org/publish/publish-gradle/) — Gradle support status and migration options.
- [Central Support](https://central.sonatype.org/pages/support/) — support when namespaces or publish permissions are not transferred properly.
