# Mapping Tokens to a Maven Server ID or Gradle Plugin Configuration

When releasing a library to Maven Central through the Central Publisher Portal, the build tool must authenticate with a Sonatype account authorized to publish. Sonatype provides a **user token** consisting of a dedicated username/password pair for publishing. With Maven, this pair is placed in the server section of **settings.xml** and linked via **publishingServerId** of the Central Publishing Maven Plugin. With Gradle, community plugins use dedicated Gradle properties, commonly **mavenCentralUsername** and **mavenCentralPassword**.

This lesson belongs to the **Publishing Tokens** chapter in the JVM library distribution workflow. The goal is to place the right credential pair into the right tool mechanism so CI/CD can upload deployments without putting secrets into source code, POMs, build scripts, or logs.

After this lesson, learners will be able to:

- Generate a user token on the Central Publisher Portal and distinguish it from the account login password.
- Map the token to a Maven server ID and configure the corresponding publishingServerId.
- Configure tokens for Gradle plugins publishing to Central Portal using Gradle properties or environment variables.
- Distinguish Sonatype Central credentials from GPG/PGP keys and Gradle Plugin Portal API keys.
- Diagnose authentication errors and set up secure secrets for release pipelines.

## 1. What Is a User Token Used For?

The Central Publisher Portal requires using a **user token** to authenticate when publishing artifacts. Tokens are generated from the Central Portal account's token management page, not the password users enter to sign in to the UI.

Token creation steps:

1. Sign in to the Central Publisher Portal.
2. Open the [User Tokens](https://central.sonatype.com/usertoken) page.
3. Select **Generate User Token**.
4. Set a display name to identify the usage purpose and choose a token expiration.
5. Save both username and password values displayed in the secure dialog.

Sonatype displays token details only at creation time; after closing the dialog, old values cannot be retrieved again. If lost, generate a replacement token. Therefore, save the token immediately into a password manager or secret manager approved by your organization.

| Information | Meaning | Where Used? |
| --- | --- | --- |
| Central Portal account | Account to sign in to the UI and manage namespaces | Logging into the website, managing permissions and tokens |
| User token username | Username string generated for the token | Username field in Maven/Gradle |
| User token password | Password string generated for the token | Password field in Maven/Gradle |
| GPG/PGP private key | Key to sign artifact contents | Process of signing POM/JAR and release files |
| Gradle Plugin Portal API key | API key to publish plugins to Gradle Plugin Portal | Gradle Plugin Portal plugin publishing |

**Do not replace the user token with the Central Portal login password.** A user token is a credential pair for publishing tools; this username and password can be completely different from web login credentials.

A token is not a signing key either. Authentication indicates who is permitted to submit deployments to the Portal; GPG/PGP signatures let recipients verify the authenticity and integrity of signed files. The two mechanisms solve two separate problems.

## 2. Mapping Tokens in Maven with a Server ID

Central Publishing Maven Plugin reads credentials from **settings.xml**. In the POM, the **publishingServerId** setting tells the plugin which server ID's username/password pair to retrieve.

Example plugin in pom.xml:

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
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

The value **central** is the ID the plugin looks up in settings. Sonatype documentation currently sets the default value of publishingServerId to central; declaring it explicitly makes the credential link clear to readers.

In Maven's user settings file, usually in USER_HOME/.m2/settings.xml, create a server with a **matching ID**:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <servers>
        <server>
            <id>central</id>
            <username>USER_TOKEN_USERNAME</username>
            <password>USER_TOKEN_PASSWORD</password>
        </server>
    </servers>
</settings>
~~~

Replace the two placeholders with the generated user token values. Never put a settings file with credentials into Git or package it into artifacts.

### Relationship Between the Two Configurations

| POM | Maven settings | Result |
| --- | --- | --- |
| publishingServerId = central | server id = central | Plugin finds the server holding the token |
| publishingServerId = sonatype-release | server id = sonatype-release | Plugin uses the custom server ID |
| publishingServerId = central | Only server id = sonatype-release exists | Mismatch; plugin fails to find credentials for the requested ID |

**The ID names must match exactly.** This ID is only a key linking credential configuration between the plugin and Maven settings; it is not a GAV, namespace, username, or repository URL.

If you want to use an ID other than central, change it in both places. Example:

~~~xml
<!-- pom.xml -->
<configuration>
    <publishingServerId>sonatype-release</publishingServerId>
</configuration>
~~~

~~~xml
<!-- settings.xml -->
<servers>
    <server>
        <id>sonatype-release</id>
        <username>USER_TOKEN_USERNAME</username>
        <password>USER_TOKEN_PASSWORD</password>
    </server>
</servers>
~~~

Maven user settings typically reside in USER_HOME/.m2/settings.xml; Maven also has global settings in its installation directory. User settings are merged with global settings and take higher precedence. If the build is invoked with the -s parameter, check whether Maven is reading a different settings file.

Do not place tokens in pom.xml. A POM is a project file normally committed and published alongside artifacts; credentials belong to the build runner's environment configuration.

## 3. Using Environment Variables in Maven settings.xml

To avoid writing tokens directly into local files or creating settings files containing secrets in a CI workspace, Maven supports environment variable interpolation in settings. Apache Maven Settings Reference allows referencing environment variables via property expressions prefixed with env.

Example:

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

In the Maven runtime environment, supply the two variables CENTRAL_TOKEN_USERNAME and CENTRAL_TOKEN_PASSWORD from a secret store. These are illustrative variable names. In CI/CD, configure them as secrets/secure variables of the pipeline platform. Never put real values into pipeline YAML, committed scripts, logs, or visible command-line arguments.

This configuration cleanly separates three layers:

- pom.xml holds plugin configuration and publishingServerId.
- settings.xml holds server structure and environment variable name references.
- The CI secret manager holds the actual token values.

Maven reads environment variables when building effective settings. If a variable is unset, misspelled, or absent from the Maven process, credentials will not resolve properly and the publish request may be rejected.

### Settings Locations and Maven 4 Notes

| Location | Purpose | Should Tokens Be Stored Here? |
| --- | --- | --- |
| USER_HOME/.m2/settings.xml | User settings for the Maven runner | Usable, but protect file permissions or reference environment variables |
| MAVEN_HOME/conf/settings.xml | Global settings for the Maven installation | Use only when intentionally administering build machines; restrict read scope |
| .mvn/settings.xml | Project settings supported by Maven 4 for certain project configs | Do not use to store server credentials; Maven 4 ignores credentials in project settings |

In CI, you can generate temporary user settings from a secret store or provide a securely managed settings file. Ensure temporary files are not uploaded as artifacts and are cleaned per runner policy after the job ends.

## 4. Mapping Tokens in Gradle

Sonatype currently notes **there is no official Gradle plugin** to publish via the Central Publisher Portal. Sonatype lists community-built options, including JReleaser and other plugins. A popular choice is **com.vanniktech.maven.publish**; this is a community plugin, not a plugin officially supported by Sonatype.

The example below uses the configuration style of Vanniktech's Gradle Maven Publish Plugin. Select a plugin version compatible with Gradle and your project; current documentation illustrates version 0.37.0.

In build.gradle.kts:

~~~kotlin
plugins {
    id("com.vanniktech.maven.publish") version "0.37.0"
}

mavenPublishing {
    publishToMavenCentral()
    signAllPublications()
}
~~~

Or Groovy DSL in build.gradle:

~~~groovy
plugins {
    id "com.vanniktech.maven.publish" version "0.37.0"
}

mavenPublishing {
    publishToMavenCentral()
    signAllPublications()
}
~~~

The plugin uses Gradle properties named:

- **mavenCentralUsername**: username of the Central Portal user token.
- **mavenCentralPassword**: password of the Central Portal user token.

These two values are not the Central Portal web login username and password.

### Configuring in Gradle User Properties

On a developer machine, you can place them in the user-level ~/.gradle/gradle.properties file:

~~~properties
mavenCentralUsername=USER_TOKEN_USERNAME
mavenCentralPassword=USER_TOKEN_PASSWORD
~~~

On Windows, the Gradle user directory is typically under %USERPROFILE%\.gradle\gradle.properties. On Linux/macOS, it is typically ~/.gradle/gradle.properties.

This file sits outside the project repository. Do not put tokens in gradle.properties in the project root directory if that file is committed to Git. If an organization centrally manages Gradle User Home, restrict read permissions on files containing tokens to the build execution account.

### Configuring via Environment Variables in CI/CD

Gradle supports mapping environment variables prefixed with ORG_GRADLE_PROJECT_ to project properties. The Vanniktech plugin can read credentials via two variable names:

~~~text
ORG_GRADLE_PROJECT_mavenCentralUsername=<user-token-username>
ORG_GRADLE_PROJECT_mavenCentralPassword=<user-token-password>
~~~

In the pipeline, declare these two values using protected secrets. Gradle will receive the mavenCentralUsername and mavenCentralPassword properties when the process runs.

Variable names must match both the prefix and the property name. For example, CENTRAL_USERNAME does not automatically become mavenCentralUsername without a corresponding mapping step in the pipeline.

### Differences Between Gradle Plugins and Maven Server ID

| Mechanism | Where Token Is Placed | Linking Key |
| --- | --- | --- |
| Maven Central Publishing Maven Plugin | settings.xml inside server | publishingServerId ↔ server id |
| Vanniktech Gradle Maven Publish Plugin | Gradle user gradle.properties or environment variables | mavenCentralUsername and mavenCentralPassword |
| JReleaser Gradle integration | JReleaser credential configuration | Per JReleaser configuration, does not use Maven's publishingServerId |

Do not copy settings.xml configuration verbatim to Gradle. Gradle plugins do not look up server IDs in Maven settings the way Central Publishing Maven Plugin does.

## 5. Do Not Confuse Maven Central Tokens with Gradle Plugin Portal API Keys

There are two distinct publishing ecosystems:

- **Maven Central:** distributes Maven/JVM libraries and artifacts through the Central Publisher Portal.
- **Gradle Plugin Portal:** distributes Gradle plugins so other builds can find and apply plugins via the plugins DSL.

Gradle plugins published to the Gradle Plugin Portal use their own API keys, typically gradle.publish.key and gradle.publish.secret or the environment variables GRADLE_PUBLISH_KEY and GRADLE_PUBLISH_SECRET.

Those are **not** Sonatype Central credentials. For the Vanniktech Maven Central publishing plugin, the property names are mavenCentralUsername and mavenCentralPassword. If you mistakenly copy Gradle Plugin Portal API keys into these two properties, Central Portal authentication will fail.

Similarly, a Central token is not a GPG/PGP private key. A pipeline publishing to Central may need all of:

1. A user token to authenticate with the Portal.
2. A private key and passphrase to sign artifacts.
3. Verified namespace/publish permissions on the Portal.

Each piece serves a separate purpose and needs to be stored, authorized, and rotated independently.

## 6. Distinguishing Tokens from Publisher API HTTP Basic Authentication

When configuring Maven or Gradle plugins, you typically supply token username and password in two separate properties per plugin documentation. Do not manually Base64-encode them and paste the resulting string into the password field.

If building a custom client calling the Portal Publisher API directly, API documentation requires HTTP Basic authentication: join username and password with a colon, then Base64-encode the joined string to form the Authorization header value. This is the HTTP header format; it does not change how settings.xml or Gradle properties are configured.

Illustrative diagram of the structure, containing no real tokens:

~~~text
username:password
        |
        v
Base64("username:password")
        |
        v
Authorization: Basic <encoded-value>
~~~

Only implement a custom API client when there is a clear need and follow Publisher API documentation. For routine release workflows, prefer the Maven plugin or a community Gradle plugin chosen and controlled by the project.

## 7. Separating Tokens and Signing Keys in Release Configuration

A common configuration mistake is declaring only the token and expecting publishing to succeed. The token only solves authentication; artifact signing requirements still need independent configuration.

With Maven, signing is typically done via Maven GPG Plugin and a GPG/PGP key. With the Vanniktech Gradle plugin, signAllPublications() enables publication signing; signing key details are passed via Gradle Signing Plugin properties or an in-memory signing key per plugin instructions.

Example Gradle properties illustrating credential separation:

~~~properties
# Central Portal user token
mavenCentralUsername=USER_TOKEN_USERNAME
mavenCentralPassword=USER_TOKEN_PASSWORD

# GPG signing - values are separate from the Portal token
signing.keyId=GPG_KEY_ID
signing.password=GPG_KEY_PASSPHRASE
signing.secretKeyRingFile=/secure/path/to/secring.gpg
~~~

In CI, an in-memory key can be used instead of a keyring file if supported by the plugin and pipeline. A private key is a high-sensitivity secret; never print key contents to logs, never store it in the source repository, and do not share the same default access permissions as tokens if policy requires separation.

Do not use the user token's password as the GPG passphrase. Also do not use a GPG fingerprint or key ID as the token username.

## 8. Setup Workflow from Developer Machine to CI/CD

### On a Developer Machine

1. Generate a user token in the Central Portal and save username/password in a password manager.
2. Choose a publishing tool: Maven Central Publishing Maven Plugin or a community Gradle plugin.
3. If using Maven, put the token in ~/.m2/settings.xml or reference environment variables from settings.
4. If using Gradle Vanniktech, put the token in ~/.gradle/gradle.properties.
5. Configure the signing key separately and confirm the public key is distributed as required.
6. Check GAV, namespace, POM, sources/Javadoc, and bundle before uploading.
7. Run the publish task only when actively performing a release; the commands below submit a deployment to the Portal rather than merely checking configuration.

Maven:

~~~bash
mvn deploy
~~~

Gradle with Vanniktech:

~~~bash
./gradlew publishToMavenCentral
~~~

Depending on auto-publish settings, the deployment may require a manual Publish confirmation step on Central Portal after validation succeeds. Do not equate upload/validation success with the artifact already being published and downloadable from Maven Central.

### In CI/CD

The pipeline should retrieve tokens from the CI platform's secrets store:

| Step | Maven | Gradle |
| --- | --- | --- |
| Store secrets | Secret variables such as CENTRAL_TOKEN_USERNAME, CENTRAL_TOKEN_PASSWORD | Secret variables used to set ORG_GRADLE_PROJECT_mavenCentralUsername and ORG_GRADLE_PROJECT_mavenCentralPassword |
| Where mapped | settings.xml references CENTRAL_TOKEN_USERNAME and CENTRAL_TOKEN_PASSWORD variables | Gradle receives project properties from environment variables |
| Build config | publishingServerId matches server id | Vanniktech mavenPublishing and credentials properties |
| Sign artifacts | GPG Plugin and appropriate secret/keyring | Gradle Signing Plugin or in-memory key |
| Run publish | mvn deploy | ./gradlew publishToMavenCentral |
| Check results | Central Publisher Portal, validation/published state | Central Publisher Portal, validation/published state |

Measures to apply:

- Grant secrets only to trusted release workflows/branches; never give tokens to pull requests from forks or jobs running untrusted code.
- Use CI secret masking and never print environment variables, settings, or Gradle properties to logs.
- Avoid passing tokens with -D... arguments on the command line because they can appear in process lists or logs.
- Restrict which users and runners can read secrets; set token lifetimes aligned with release schedules and rotation plans.
- Never cache or upload files containing tokens as build artifacts.
- Separate authentication tokens from artifact signing private keys and key passphrases.
- When a token is lost, expired, or suspected of exposure, create a replacement token and update the secret store; check the token management page to handle the old token per account policy.

## 9. Diagnosing Credential Mapping Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Maven reports credentials not found for server ID | publishingServerId does not match server id | Compare the two ID strings exactly |
| Maven reports 401 Unauthorized | Used login password instead of user token; token wrong/expired; environment variable has no value | Create/check new token, confirm environment variables are passed to the Maven process |
| Maven keeps using a different settings file | Maven was invoked with -s or a different user home | Check invocation arguments, Java user.home, global/user settings, and actual file paths |
| Gradle reports missing mavenCentralUsername or mavenCentralPassword | Wrong property name, missing ORG_GRADLE_PROJECT_ prefix, or CI did not supply secret | Check property names and job environment without printing secret values |
| Gradle reports 401 | Used Gradle Plugin Portal credentials, web account credentials, or invalid token | Replace with Central user token username/password pair |
| Gradle uploads yet signing fails | Token exists but GPG key/passphrase unconfigured or wrong | Check signing properties and corresponding public key |
| 403 Forbidden | Account/token lacks namespace publishing rights or deployment rejected by policy | Check namespace permissions and Portal validation messages |
| Works locally yet fails in CI | Token only in personal file, not supplied to CI; runner runs under different user home | Configure CI secrets and confirm environment variables on the exact job |
| Publish to old OSSRH endpoint fails | Using legacy config instead of current Central Publisher Portal | Switch to Central Publishing Maven Plugin or a Gradle solution supporting the current Portal |

### How to Inspect Safely

- With Maven, confirm the plugin reports reading credentials from the expected server ID. Do not share full debug logs if logs might contain token-identifying info or internal paths.
- With Gradle, confirm property names are passed to the process; never run commands that print all project properties in CI because that could expose secrets.
- If settings need inspection, you can view the server ID structure, but mask username/password before sending logs to others.
- When authentication succeeds yet deployment validation fails, read the validation errors on Central Portal. Do not keep rotating tokens when the actual cause lies in the POM, signature, namespace, or bundle.

## 10. Hands-On Exercise: Matching Server ID and Gradle Properties

This exercise uses placeholders; do not put real tokens into documentation or chat.

### Part A — Maven

1. In pom.xml, set publishingServerId to central-release.
2. In user settings.xml, create a server with id central-release.
3. Replace literal username/password with references env.CENTRAL_TOKEN_USERNAME and env.CENTRAL_TOKEN_PASSWORD.
4. Verify those two variable names are declared in the Maven runtime environment.
5. Try changing only the ID in the POM to central while keeping the settings ID as central-release. Predict the error and explain why credentials are not found.
6. Change the IDs back to match. Do not run mvn deploy without an approved release, as that command can upload a real deployment.

### Part B — Gradle

1. In build.gradle.kts, apply the Vanniktech plugin and configure publishToMavenCentral() along with signAllPublications().
2. Create Gradle user properties mavenCentralUsername and mavenCentralPassword using placeholders.
3. Simulate CI using the two variables ORG_GRADLE_PROJECT_mavenCentralUsername and ORG_GRADLE_PROJECT_mavenCentralPassword.
4. Explain why CENTRAL_TOKEN_USERNAME and CENTRAL_TOKEN_PASSWORD do not automatically map to Gradle properties without the prefix or a conversion step.
5. Configure the signing key separately; do not use the token password as the GPG passphrase.

### Self-Check Questions

1. Why must publishingServerId match server id?
2. Is a user token the same as the Central Portal account password?
3. Which two properties does the Vanniktech plugin receive the token through?
4. Why do GRADLE_PUBLISH_KEY and GRADLE_PUBLISH_SECRET not replace the Sonatype user token?
5. If Maven reports 401 yet GAV and POM are valid, which points in the credential chain must be checked?
6. Which two different requirements do a token and a GPG private key solve?

## 11. Checklist Before Enabling Publish in CI

- [ ] Token is generated from Central Publisher Portal and does not use the web login password.
- [ ] Token username and password are stored in a secret manager or secure user-level location.
- [ ] Maven publishingServerId matches the server ID in settings.xml exactly.
- [ ] Maven settings use user settings or managed credential sources, without committing secrets.
- [ ] If using Maven environment variables, variable names are referenced accurately.
- [ ] If using Gradle Vanniktech plugin, mavenCentralUsername and mavenCentralPassword are supplied properly.
- [ ] Gradle CI variables have the exact ORG_GRADLE_PROJECT_ prefix.
- [ ] Central tokens are not confused with Gradle Plugin Portal API keys.
- [ ] GPG/PGP signing key and passphrase are configured separately.
- [ ] Namespace and account have publishing permissions.
- [ ] Pipeline grants secrets only to trusted release jobs.
- [ ] Logs, caches, and build artifacts contain no tokens or private keys.
- [ ] Expiration, rotation, and replacement plan exists for tokens when needed.
- [ ] Deployment validation/published states are checked on Central Portal.

## Official References

- [Sonatype Central — Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/): creating user tokens, setting expiration, and saving credentials.
- [Sonatype Central — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): publishingServerId, settings.xml, server IDs, and how the plugin uses user tokens.
- [Sonatype Central — Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/): Gradle support status and community plugin list.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): user settings, servers, IDs, and environment variable interpolation.
- [Vanniktech — Gradle Maven Publish Plugin: Maven Central](https://vanniktech.github.io/gradle-maven-publish-plugin/central/): mavenCentralUsername, mavenCentralPassword, and Gradle environment variables.
- [Gradle — Supported Repository Protocols and Credentials](https://docs.gradle.org/current/userguide/supported_repository_protocols.html): credential mechanisms and Gradle properties.
- [Gradle — Publishing Plugins to the Gradle Plugin Portal](https://docs.gradle.org/current/userguide/publishing_gradle_plugins.html): API keys specific to the Gradle Plugin Portal.
- [Sonatype Central — Publisher API](https://central.sonatype.org/publish/publish-portal-api/): HTTP Basic authentication when integrating the Publisher API directly.
