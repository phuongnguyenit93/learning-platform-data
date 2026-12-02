# Creating and Using a Portal User Token According to Current Guidelines

## 1. What Is a Portal User Token Used For?

When publishing a JVM library to Maven Central through the **Central Publisher Portal**, the build system needs credentials to prove requests come from an account authorized to publish. Sonatype requires using a **Portal user token** for this publishing workflow.

A user token is generated from a Central Portal account and provided as a credential pair:

- **Username**: the token's username.
- **Password**: the token's corresponding password.

These are credentials for build machines or publishing clients. They are distinct from the Central Portal account login password. Do not use your normal login email/password as a substitute for the token pair.

For example, a Maven pipeline retrieves the credential pair from CI secret variables and supplies it to Maven via `settings.xml`. When the publishing plugin calls the Portal, Maven uses the configured server ID to look up the token.

In the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, the token is part of a release chain with clear provenance: an account authorized for the namespace, a token authenticating the request, a PGP signature verifying the artifact, and the Portal validating the deployment before publishing.

### Learning Objectives

After this lesson, learners will be able to:

1. Create a Portal user token from the Central Publisher Portal interface following the current workflow.
2. Distinguish token username/password from account passwords and PGP signing keys.
3. Store tokens safely on developer machines and in CI/CD.
4. Configure the Maven plugin to use the token via `settings.xml`.
5. Explain how the Portal Publisher API uses the token in the HTTP Authorization header.
6. Identify current Gradle support limitations and handle authentication, namespace permission, and token expiration errors.

## 2. Prerequisites Before Creating a Token

Before creating a token for publishing, you need:

- An account able to sign in to the Central Publisher Portal.
- Publishing permission on the account for the intended namespace.
- The namespace verified following Sonatype's process.
- Knowledge of where the pipeline will use the token: developer machine, repository CI, organization CI, or a client calling the Publisher API.
- An appropriate secret storage location, such as a CI secret manager or user-level secret store.

**Having a token does not mean the account has permission to publish any groupId.** The Portal still checks account permissions and namespace status. If the account lacks permission for the namespace, generating a new token will not resolve the authorization error.

### User Tokens Do Not Replace PGP Signatures

| Component | Purpose | Where Used |
| --- | --- | --- |
| Portal user token | Authenticate the account submitting a deployment or calling the Portal API | Maven settings, CI secrets, HTTP Authorization |
| PGP/GPG private key | Sign artifacts so consumers can verify signatures | Signing plugin during the build |
| Verified namespace | Prove publishing rights under an identifier scope | Central Publisher Portal |
| GAV | Identify the exact artifact and version | POM, Gradle publication, repository |

Do not put a PGP private key into the token's username/password fields. Also do not use a token as an artifact signature.

## 3. Creating a Portal User Token in the Current UI

Following Sonatype's instructions, perform these steps:

1. Sign in to the **Central Publisher Portal** at https://central.sonatype.com/.
2. Open the user token management page at https://central.sonatype.com/usertoken.
3. Select **Generate User Token**.
4. Enter a display name to identify the token and choose an *expiration* date.
5. Confirm token creation.
6. Save both displayed **Username** and **Password** values completely.

The display name should indicate where the token is used, for example:

~~~text
telemetry-core-release-ci
telemetry-core-maintainer-workstation
central-publisher-staging-pipeline
~~~

These are naming examples, not pre-existing token names. If you have multiple pipelines or environments, use distinct names to easily recognize each token's purpose and expiration.

### Important Note When Saving Tokens

**The Portal displays credentials only at the moment of creation. Once you close the dialog, the token cannot be retrieved from that dialog again.** Therefore, before closing:

- Save both username and password in an approved secrets manager.
- Verify both values were saved completely, without missing characters or trailing spaces.
- Record the display name and expiration date in your token lifecycle tracker, never writing secret values into documentation.
- Do not take screenshots, send over chat, email, or record in issue trackers where credentials could be exposed.

If you closed the dialog without saving the credentials, generate a replacement token in the Portal UI and update where it is used. You cannot recover the old token by reopening the dialog.

## 4. Storing Tokens Safely

A token is a secret that can authorize publishing actions under the account's permissions. Treat it like a write-capable credential:

- Never commit tokens to Git, POMs, Gradle build files, READMEs, release notes, or shared scripts.
- Never place tokens directly in Maven/Gradle commands in a terminal where commands can be saved in shell history or logs.
- Never print tokens, Base64 tokens, or HTTP Authorization headers to logs.
- Grant tokens only to pipelines and personnel who need to perform publishing work.
- Prefer separate tokens per pipeline/environment instead of sharing a single token indiscriminately.
- Set an expiration matching your operational cycle; avoid leaving tokens valid indefinitely when unnecessary.
- Never send tokens to support personnel. Sonatype states explicitly that Central Support will never ask for your username/password or publishing token.

### Developer Machine

With Maven, user settings typically reside at:

~~~text
~/.m2/settings.xml
~~~

This is a personal configuration file and should not be placed in a source directory and committed. If you need to share configuration with a team, share only the XML structure with placeholders; each person or CI provides their own credentials.

### CI/CD

In CI, store token username and password as **two separate secrets**. Example secret names:

~~~text
CENTRAL_TOKEN_USERNAME
CENTRAL_TOKEN_PASSWORD
~~~

These names are chosen by your team. Repository-level or organization-level secrets may be used depending on CI policy. Restrict which jobs can read secrets, especially for workflows running from external pull requests or untrusted code.

Do not place tokens in build artifacts, shared caches, test output files, or logs. If the pipeline creates a temporary settings file, place it in a location with restricted permissions and clean it up after the job finishes.

## 5. Using a Portal User Token with Maven

Sonatype supports publishing directly via `central-publishing-maven-plugin`. The plugin retrieves credentials from `settings.xml` through the ID configured in `publishingServerId`.

### Plugin Configuration

Example POM:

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

Version `0.12.0` is an example per Sonatype plugin documentation at the time of writing. Before using in a real project, verify the current version and compatibility with the Maven version you are running.

`publishingServerId` has the value `central`. This ID must match `<server><id>` in Maven settings exactly.

### Configuring Credentials in settings.xml

Example settings using environment variables:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <servers>
        <server>
            <id>central</id>
            <username>${env.CENTRAL_TOKEN_USERNAME}</username>
            <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
        </server>
    </servers>
</settings>
~~~

Maven supports environment variable interpolation using `env.NAME` syntax in `settings.xml`. The developer machine or CI must provide the two corresponding variables before running Maven. The value pair supplied is the **username/password of the Portal user token**, not the Portal account login credentials.

If you want to use another ID, such as `central-release`, change it in both places:

- `<publishingServerId>central-release</publishingServerId>` in the plugin.
- `<id>central-release</id>` in the `<servers>` section.

### Performing the Publish

Once configuration is ready, the command:

~~~bash
mvn deploy
~~~

invokes the project's build/deploy process and the Central plugin creates the bundle and uploads it to the Portal. With `autoPublish=false`, the deployment by default requires a manual Publish action after validation passes. The build command finishing successfully or the bundle being uploaded **does not mean the artifact has appeared publicly on Maven Central yet**.

If you want CI to automatically publish after validation, the plugin supports `autoPublish=true`. Enable this only when release policy permits automatic publication and pre-publish checks are properly controlled. A token only authenticates requests; it does not decide whether a deployment is manual or automatic.

### Illustrative CI Configuration

The pipeline needs to:

1. Retrieve `CENTRAL_TOKEN_USERNAME` and `CENTRAL_TOKEN_PASSWORD` from the secret store.
2. Supply them as environment variables to the Maven process.
3. Generate or provide a `settings.xml` with a server ID matching `publishingServerId`.
4. Run build, tests, artifact signing, and `mvn deploy` per the release workflow.
5. Check the deployment in the Portal, handle validation, and confirm publish status.

Do not print settings contents or environment variables to logs to “check” the token. If authentication fails, inspect the server ID, token status, and namespace permissions before modifying configuration.

## 6. Using a Token with the Portal Publisher API

If integrating a custom client or needing to call the API directly, the Portal Publisher API uses an HTTP Authorization header.

Suppose the token has two values:

~~~text
username = CENTRAL_TOKEN_USERNAME
password = CENTRAL_TOKEN_PASSWORD
~~~

Per Sonatype documentation, the client joins the two values with a colon:

~~~text
username:password
~~~

and then Base64-encodes them. The recommended standard header looks like:

~~~http
Authorization: Bearer <BASE64(username:password)>
~~~

**Base64 is not security encryption.** Anyone with the Base64 string can decode it to recover the username and password; protect this string like the original token.

The Portal API also previously accepted the non-standard `UserToken` scheme, yet Sonatype recommends the standard `Bearer` scheme and may remove legacy support in future API versions.

### Generating the Header in Shell

On Unix-like environments with the `base64` command:

~~~bash
AUTH_B64="$(printf '%s:%s' "$CENTRAL_TOKEN_USERNAME" "$CENTRAL_TOKEN_PASSWORD" | base64 | tr -d '\r\n')"
~~~

The `AUTH_B64` variable contains the Base64-encoded credential pair. Do not print this variable to the console, do not enable shell tracing (`set -x`) when running requests, and do not save it to logs.

Example structure of a bundle upload request:

~~~bash
curl --fail-with-body --request POST \
  --header "Authorization: Bearer ${AUTH_B64}" \
  --form "bundle=@central-bundle.zip" \
  "https://central.sonatype.com/api/v1/publisher/upload?publishingType=USER_MANAGED"

unset AUTH_B64
~~~

`central-bundle.zip` is a bundle prepared per requirements. The example uses `publishingType=USER_MANAGED` so the deployment waits for a user to publish after validation. The API also supports `AUTOMATIC`; choose according to your organization's release policy. Do not run test upload requests with a real release before publication is authorized.

### Checking Deployment Status

After uploading, the API returns a deployment ID. You can check status via the status endpoint:

~~~text
POST https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
Authorization: Bearer <BASE64(username:password)>
~~~

Possible statuses:

| Status | Meaning |
| --- | --- |
| `PENDING` | Deployment uploaded and waiting for validation processing |
| `VALIDATING` | Portal is checking the bundle |
| `VALIDATED` | Validation passed, awaiting manual Publish if using USER_MANAGED |
| `PUBLISHING` | Syncing/publishing to Maven Central |
| `PUBLISHED` | Successfully published to Maven Central |
| `FAILED` | Deployment encountered an error; response may include error details |

The upload/status API is a low-level integration approach. If you only need to publish a Maven project library, Sonatype recommends considering the Maven plugin to reduce client code you must maintain yourself.

## 7. Using Tokens in a Gradle Workflow

Gradle can create Maven publications with the `maven-publish` plugin, yet you must distinguish **generating Maven metadata** from **submitting a deployment to the Central Publisher Portal**.

According to current Sonatype documentation, **there is not yet an official Gradle publishing plugin provided by Sonatype for the Central Publisher Portal**. Sonatype lists community solutions such as JReleaser and other plugins, noting explicitly that those solutions are not directly supported by Sonatype. Read the documentation for your chosen plugin to learn how to pass tokens, sign artifacts, and handle deployment states.

Do not assume that declaring `maven-publish` with Maven Central's `url` implements the Portal protocol properly. `maven-publish` is a Maven repository publishing plugin; the Portal Publisher API has its own bundle upload and deployment management workflow.

### Example of Gradle Using a Token to Test a Validated Deployment

The Portal API allows downloading the contents of a validated deployment to test consumers prior to publishing. This is a **consumption testing flow**, not a publishing Gradle plugin configuration.

Groovy DSL example per Portal API documentation:

~~~groovy
repositories {
    maven {
        name = "centralManualTesting"
        url = uri("https://central.sonatype.com/api/v1/publisher/deployments/download/")
        credentials(HttpHeaderCredentials) {
            name = "Authorization"
            value = providers.gradleProperty("centralManualTestingAuthHeaderValue").get()
        }
        authentication {
            header(HttpHeaderAuthentication)
        }
    }
    mavenCentral()
}
~~~

In a user-specific `gradle.properties` or a configuration file generated by CI from secrets:

~~~properties
centralManualTestingAuthHeaderValue=Bearer <BASE64(username:password)>
~~~

Never commit a real header value to the project's `gradle.properties`. The Base64 header value can be decoded, so protect it like a token. Consumers can declare dependencies from the validated deployment by artifact coordinates to test before the releaser clicks Publish.

If using Gradle to **publish**, select a community plugin or integrate the Portal Publisher API directly per current documentation. Do not mix consumer repository configurations with upload endpoints.

## 8. Managing Lifecycle, Expiration, and Rotation

The Portal lets you set an **expiration** when generating a user token. Choose a lifetime matching your release cycle and your team's operational capacity. Tokens used for a specific pipeline can be given distinct names so administrators recognize the usage source.

A rotation workflow may include:

1. Identifying tokens approaching expiration or needing replacement.
2. Creating a new token with an identifiable display name and appropriate expiration.
3. Saving the new username/password pair in the secret store.
4. Updating secret variables or settings used by the pipeline.
5. Performing an authentication check in a controlled process; do not publish an accidental release just to test a token.
6. After confirming pipelines use the new token, handling the old token via the Portal's token management features and organizational policy.
7. Updating operational records: token name, environment, responsible owner, creation date, and expiration date; never record secret values.

If a token leaks:

- Treat the token as compromised and stop using it in related pipelines.
- Replace the token, update secrets everywhere it was used, and handle the old token via the Portal's management/revocation mechanism.
- Audit job history, logs, and places where the token may have been copied.
- Check for unexpected deployments in the Portal and notify namespace administrators.
- If assistance is needed to revoke or manage access, contact Central Support through official channels; never send tokens or PGP private keys to support.

Do not wait until a token expires to start rotation. If a token expires, jobs depending on it may fail until new credentials are updated.

## 9. Common Errors When Using Portal User Tokens

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| HTTP `401 Unauthorized` | Wrong token, missing half, expired, or replaced | Check the exact Portal token username/password; create a new token if needed |
| Maven plugin reports credentials not found | `publishingServerId` does not match server ID in settings | Compare the two IDs character by character |
| Maven has matching server ID yet still gets 401 | Environment variables not supplied or settings failed to interpolate | Check variable names, how settings are generated, and job config; do not print secrets |
| HTTP `403 Forbidden` | Account lacks namespace permission or namespace not verified | Check signed-in account, organization, namespace, and publisher permissions |
| API reports error even though Maven plugin works | Header format wrong or Base64 generated incorrectly | Join username:password, Base64-encode, use `Bearer` |
| Header rejected | Used old scheme or wrong token format | Use `Authorization: Bearer ...` per current documentation |
| Old pipeline works, new pipeline fails | Secret not added to new environment or workflow permission not granted | Check secret scope and job secret read access |
| Token unusable after closing dialog | Credentials were not saved at creation time | Generate a new token, update secrets |
| Old OSSRH Portal token does not work | OSSRH credentials and Portal credentials are two different types | Generate a new Portal user token and update workflow |

### Note on OSSRH

OSSRH was sunset on **30/06/2025**. Portal tokens generated for Central Publisher Portal are the credentials required in today's Portal workflow; do not assume legacy OSSRH tokens work as replacements. Projects migrating from OSSRH must update endpoints and authentication per migration/Portal documentation.

## 10. Checklist Before Allowing a Pipeline to Publish

- [ ] Can sign in to Central Publisher Portal with the right account.
- [ ] Namespace is verified and the account has publishing permission.
- [ ] Portal user token was generated from the current user tokens page.
- [ ] Username and password were saved safely before closing the dialog.
- [ ] Token is unexpired and the secret store holds both exact values.
- [ ] Maven server ID matches `publishingServerId`, or the API client uses the exact Bearer header.
- [ ] Token does not appear in POM, Gradle build files, Git, artifacts, or logs.
- [ ] PGP/GPG signing keys are managed separately from Portal user tokens.
- [ ] Bundle contains POM, artifacts, signatures, and checksums as required.
- [ ] Deployment validation and publish states are verified.
- [ ] Independent consumers can resolve the exact GAV after release publication.

A valid token only solves the authentication step. It does not replace checking metadata, signatures, namespace permissions, validation, or post-publish verification.

## 11. Self-Check Questions

**1. Is a Portal user token the same as the Central Portal login password?**

*Answer:* No. A token is a separate username/password pair generated from the user tokens page for publishing workflows and APIs.

**2. After closing the token dialog, can you reopen it to view the password?**

*Answer:* No. Sonatype states explicitly that tokens cannot be retrieved once the dialog closes; save credentials immediately upon creation or generate a replacement token.

**3. Why must `publishingServerId` match `<server><id>`?**

*Answer:* The plugin uses that ID to look up credentials in `settings.xml`. If they differ, the plugin cannot retrieve the token.

**4. With the Publisher API, does Base64 make the token safe to write into logs?**

*Answer:* No. Base64 only encodes representation and is easily decoded; the Bearer header remains a secret and must never be logged.

**5. Does a token replace a PGP signature?**

*Answer:* No. A token authenticates the request sender; a PGP key signs artifacts to support verifying authenticity and integrity.

**6. Does using Gradle `maven-publish` mean you have published through the Portal?**

*Answer:* No. Sonatype does not currently provide an official Portal Gradle publishing plugin; a community solution or Publisher API integration per documentation is required.

**7. If a token is valid yet the namespace is not verified, can the pipeline publish?**

*Answer:* You cannot rely on a token to bypass namespace conditions. The account must have publishing rights for a verified namespace.

## 12. Official References

- Sonatype — Generating a Portal Token for Publishing: https://central.sonatype.org/publish/generate-portal-token/
- Sonatype — Publishing by Using the Maven Plugin: https://central.sonatype.org/publish/publish-portal-maven/
- Sonatype — Publishing by Using the Portal Publisher API: https://central.sonatype.org/publish/publish-portal-api/
- Sonatype — Publishing by Using a Gradle Plugin: https://central.sonatype.org/publish/publish-portal-gradle/
- Sonatype — Central Publisher Portal Guide: https://central.sonatype.org/publish/publish-portal-guide/
- Sonatype — OSSRH Sunset: https://central.sonatype.org/publish/publish-maven/
- Apache Maven — Settings Reference: https://maven.apache.org/settings.html

**Key takeaways:** a Portal user token is generated on the Central Publisher Portal's user tokens page, has a display name and expiration, and credentials are visible only immediately upon creation. Maven uses a username/password pair in `settings.xml` with a server ID matching the plugin; Publisher API uses `Authorization: Bearer` with Base64 of `username:password`. Protect tokens as secrets, manage expiration/rotation, and clearly distinguish authentication tokens from PGP artifact signing keys.
