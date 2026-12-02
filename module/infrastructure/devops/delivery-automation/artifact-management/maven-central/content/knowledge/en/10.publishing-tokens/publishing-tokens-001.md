# Distinguishing Portal Login from Tool Credentials

When publishing a JVM library to Maven Central, a person can sign in to the Central Portal with their account to manage namespaces, monitor releases, and administer access permissions. Meanwhile, Maven, Gradle, or a CI/CD pipeline needs an appropriate way to authenticate when submitting artifacts automatically. These two activities are related, yet **they do not use the same type of credentials**.

The Central Portal uses account login credentials to authenticate a person interacting with the UI. Publishing tools should use a **user token** generated for automation purposes, typically consisting of a token username and token password pair. Never put the Portal login password into a POM, settings.xml, Gradle build file, or CI environment variable.

## 1. Two Types of Credentials Serving Two Purposes

| Aspect | Central Portal Login | User Token for Tools |
| --- | --- | --- |
| User or component | Maintainer interacting directly in a browser | Maven, Gradle, publishing plugin, or CI/CD |
| Purpose | Managing account, namespaces, permissions, and release status | Authenticating publish operations from authorized tools |
| Form | Portal account and configured login method, possibly with SSO/MFA | Token username and token password pair issued by the Portal |
| Where used | Browser login session | Secret store, Maven settings, or protected plugin/Gradle configuration |
| Should it be put in source code? | No | No |
| Interchangeable? | No; the Portal password is not a publishing token | No; a token is not meant for logging into the Portal UI |

**A user token is not a new Portal account.** A token is a credential for tools, operating within the scope of permissions granted to the account or publishing principal. Generating a token does not automatically verify a namespace, grant domain ownership, or expand publish permissions beyond what is authorized.

A person may sign in to the Portal successfully yet still lack permission to publish to the required namespace. Conversely, CI can use a valid token to perform a release without opening a browser or logging into the Portal during the build.

## 2. Other Secrets That Must Not Be Confused Either

A release workflow may involve several types of sensitive information:

| Type | What Is It Used For? | What Is It Not Used For? |
| --- | --- | --- |
| Portal password/SSO | Signing in to the administration UI | Not set as username/password for publishing plugins |
| User token username/password | Authenticating publishing tools with Central | Not logging into the Portal UI, not replacing signing keys |
| OpenPGP/GPG private key and passphrase | Signing artifacts so recipients can verify signatures | Not authenticating the Central Portal account |
| Internal repository credentials | Reading or writing artifacts in Nexus/Artifactory/private repo | Does not grant Maven Central publishing rights by default |
| DNS challenge or proof of identity | Proving namespace usage rights during verification | Not a publishing token for submitting artifacts |

These steps solve different problems: **identity verification**, **access authorization**, **tool authentication**, and **artifact content signing**. No single type of secret can replace all the remaining steps.

## 3. Creating and Managing User Tokens

The Central Portal provides a mechanism to generate user tokens for tools to use when publishing. Menu names, button locations, and UI presentation may change across Portal updates; follow the instructions currently displayed in your organization's account at the time of creation.

General workflow:

1. A maintainer signs in to the Central Portal using an organization-managed account.
2. Open the user token management section following Portal instructions.
3. Create a token for publishing needs, giving it an identifiable name if the Portal supports labels.
4. Save **both the token username and token password** securely. Some interfaces only display the full secret values at creation time; if lost, you may need to create a new token.
5. Store both values in the secret store of the environment that needs to publish.
6. Test authentication through a controlled release workflow and verify namespace permissions.
7. Record the owner, intended purpose, storage location, and rotation/revocation schedule for the token.

Do not take screenshots, send via chat, record in public tickets, or paste tokens into documentation. Documentation should record only **secret names** or environment variable names, never token values.

### Does a Token Grant Publishing Permissions?

A token is a credential of an already authorized principal. If the account is not yet permitted to publish to a namespace or the operation is not authorized by administrators, creating a token will not fix that on its own. When encountering permission errors, check the namespace and account permissions before generating more tokens.

## 4. Configuring Maven to Use a User Token

Maven typically reads credentials from a server element in the settings.xml file. The publishing plugin references the server by an ID to know which username/password pair to use.

Example configuration in settings.xml:

~~~xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username>INJECT_CENTRAL_TOKEN_USERNAME_AT_RUNTIME</username>
            <password>INJECT_CENTRAL_TOKEN_PASSWORD_AT_RUNTIME</password>
        </server>
    </servers>
</settings>
~~~

The two placeholders in the example are replaced with the **user token values** issued by the Portal when settings are supplied to the Maven process. Never commit a settings file populated with secrets to the repository.

The publishing plugin in pom.xml must reference the exact server ID:

~~~xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>YOUR_APPROVED_PLUGIN_VERSION</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
    </configuration>
</plugin>
~~~

Replace YOUR_APPROVED_PLUGIN_VERSION with the plugin version chosen and pinned by the project. The publishingServerId value must match the id in settings.xml. Specific plugins may have additional settings for staging, auto-publish, or wait timeouts; check the documentation for the version in use.

### Server ID Is Not the Token

Three values serve different roles:

- Server ID such as central is a **reference name** linking POM/plugin and settings.xml.
- Username is the token username part issued by the Portal.
- Password is the corresponding token password part.

If the POM uses publishingServerId central while settings.xml only has a different server ID, Maven will not find credentials for that reference. Do not fix this by writing the token directly into the POM.

### Location of settings.xml

Maven normally reads user settings from .m2/settings.xml in the user's home directory, or a file specified via the -s option. CI can create a temporary settings file inside a protected workspace or supply it via a secret file. Never commit a file containing tokens to the repository; never print settings contents to logs.

## 5. Supplying User Tokens to Gradle and CI/CD

Gradle has multiple ways to publish, including maven-publish to a Maven repository and dedicated plugins integrating with the Central Portal. How credentials are configured depends on the plugin, but the general principle remains the same: **supply the user token pair where the plugin expects username/password**, never the Portal password.

### Example of Reading Credentials from Environment Variables

For a Maven repository using username/password authentication, Gradle Kotlin DSL can read values from the environment:

~~~kotlin
publishing {
    repositories {
        maven {
            name = "releaseRepository"
            url = uri("https://repo.example.org/maven/releases")
            credentials {
                username =
                    providers.environmentVariable("CENTRAL_TOKEN_USERNAME").orNull
                password =
                    providers.environmentVariable("CENTRAL_TOKEN_PASSWORD").orNull
            }
        }
    }
}
~~~

This is an example of supplying credentials to a standard Maven repository. The example URL is a hypothetical repository; this configuration snippet does not turn that repository into the Central Portal. When using a dedicated plugin to publish to the Central Portal, place the two token values in the exact properties specified by that plugin. Do not assume the maven-publish block above replaces the Central plugin's configuration.

### Where to Store Credentials for Gradle

Tokens can be provided via:

- CI/CD secrets or protected variables.
- Gradle user-level properties in the user's home directory, outside the Git repository.
- An organizational secret manager, retrieved by the job at runtime.

Never place real values in gradle.properties inside the repository, build.gradle.kts, settings.gradle.kts, or shared config files. If using Gradle properties, include only property names in configuration and supply values from an appropriate secret store.

### Example of Mapping Secrets into a CI Job

A pipeline can declare environment variables from a secret store:

~~~yaml
steps:
  - name: Publish release
    env:
      CENTRAL_TOKEN_USERNAME: <secret-reference-for-token-username>
      CENTRAL_TOKEN_PASSWORD: <secret-reference-for-token-password>
    run: ./mvnw -B deploy
~~~

This is an illustrative structure, not the exact secrets syntax of any specific CI platform. On a real platform, use that platform's secret-referencing mechanism. Ensure the job runs only on approved release branches/tags, restrict who can modify workflows, and do not enable command tracing or environment printing that exposes tokens.

Never pass tokens on the command line such as -Dpassword=... because arguments can be recorded in shell history, process lists, or logs. Also avoid debug commands that might print the entire environment.

## 6. Separating Portal Operations from Pipeline Execution Permissions

An organization should clearly define who needs to sign in to the Portal and which components need tokens:

| Role | Responsibility | Appropriate Credentials |
| --- | --- | --- |
| Namespace owner | Manage namespace usage rights and maintain verification evidence | Organization or authorized principal's Portal account |
| Release maintainer | Prepare, review, and monitor releases | Authorized Portal account; token only when running tools |
| CI/CD publisher | Run approved publish jobs | User token stored in a secret store |
| Library consumer | Download public dependencies from Maven Central | Usually needs neither a publishing token nor a Portal account |
| Artifact signer | Manage signing keys and perform signing | Separately protected private key/passphrase |

In particular, **reading public artifacts and publishing artifacts are two distinct actions**. Applications can typically download public libraries from Maven Central without needing a user token. Do not require every developer on the team to hold publishing tokens just to build or run tests.

A sound governance model is:

1. Maintainers use the Portal to manage namespaces, verify status, and monitor releases.
2. An authorized account or group manages user tokens for CI.
3. CI receives tokens only in publishing jobs, from a controlled secret store.
4. Reviewers inspect changes to POM, versions, and workflows before a job is allowed to publish.
5. When personnel or pipelines change, related tokens are reviewed and revoked if no longer needed.

## 7. Protecting, Rotating, and Revoking Tokens

A user token can authorize publishing actions within the principal's permissions. If a token leaks, someone else can use it to send authenticated requests to the publishing service. Therefore, protect tokens as secrets capable of impacting the software supply chain.

### Protection Principles

- **Never commit:** never put tokens into Git, POMs, build scripts, Docker images, sample files, or documentation.
- **Never share over ordinary channels:** avoid chat, unprotected email, issue trackers, or logs.
- **Restrict usage scope:** only release jobs may read tokens; pull request jobs from forks or untrusted code must not access secrets.
- **Minimize exposure lifetime:** load tokens only during the publish step, without exporting the entire environment to other build steps.
- **Mask logs:** avoid echoing variables, dumping Maven/Gradle configs, or running debug modes that could reveal credentials.
- **Review periodically:** check that tokens are still used, owners remain appropriate, and namespace permissions remain accurate.

### When to Rotate Tokens

Rotate tokens when reaching the organization's review cycle, when administrators change, when migrating CI systems, when access policies change, or when there are signs a token is no longer secure.

General procedure:

1. Generate a new token in the Portal under an authorized principal's permissions.
2. Store the new value pair in the secret store with a manageable name/version.
3. Update the pipeline or environment configuration to the new secret.
4. Run a controlled publishing verification, confirming authentication and operational permissions.
5. Revoke the old token once the cutover is confirmed successful.
6. Record the timestamp, operator, and updated systems; do not record secret values.

If a token is suspected of being leaked, revoke or disable the affected token as soon as possible, audit access logs and release history, and then issue a new token. Do not merely delete the token from the current file because copies may still exist in Git history, logs, or build artifacts.

## 8. Distinguishing Authentication Errors from Permission Errors

When a publish job fails, do not keep creating new tokens before identifying the root cause.

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| HTTP 401 or authentication failed message | Used Portal password instead of user token, wrong token, missing half of token pair, revoked token, or environment variable not supplied | Check secret mapping, username/password pair, and token status in the Portal |
| HTTP 403 or permission denied message | Account/token authenticates but lacks permission for the namespace or requested operation | Check verified namespace, principal permissions, and publish permissions |
| Plugin reports server credentials not found | publishingServerId does not match server id in settings.xml or settings not loaded | Compare server IDs, settings file, and Maven arguments in use |
| Maven/Gradle reports empty username/password | Secret not provided to job, wrong variable name, or job running in a context without secret access | Check secret names and workflow permissions; do not print secret values |
| Portal login succeeds but CI publish fails | A Portal UI session does not prove CI's token is valid | Separately check the user token and tool configuration |
| CI publish succeeds but user cannot log in to Portal | Tokens and UI login sessions are two separate mechanisms | Check Portal account, SSO/MFA, and account status |
| Downloading public dependency fails | Repository, network, mirror, or dependency-reading config error | Check repository source; do not add a publishing token to dependencies just to test |

HTTP status codes are diagnostic hints, not the sole conclusion. Services may return different messages depending on endpoint, account state, or information masking. Always cross-check error messages, secret-free logs, and actual account permissions.

## 9. Checklist Before Enabling Publish in CI

Before allowing a pipeline to publish, confirm:

1. The target namespace is verified and the owning account has publish permissions.
2. A user token was created specifically for tool usage; the Portal password is not used.
3. Both token username and token password are stored in the secret store.
4. POM/plugin or Gradle publishing plugin references the right secrets per its version's documentation.
5. Server ID in Maven settings matches the plugin's publishingServerId.
6. Release jobs run only on approved branches/tags and events.
7. Jobs from forks or untrusted code cannot read secrets.
8. Logs do not print the environment, tokens, settings, or configs containing secrets.
9. Someone is responsible for token rotation and revocation.
10. Artifact signing keys and passphrases are protected separately, not shared with publishing tokens.

Do not grant publishing tokens to build/test steps that only download public dependencies. Separate quality-verification pipelines from release pipelines to reduce the number of jobs and people able to access tokens.

## 10. Hands-On Exercises

### Exercise 1: Portal Login Succeeds, Maven Deploy Fails

A maintainer signs in to Central Portal normally. When running Maven deploy, the server returns an authentication error.

**Question:** Should they replace the token in settings.xml with the Portal password to test?

**Answer:** No. Check whether settings.xml uses the user token username/password pair, whether secrets are loaded into the Maven environment, and whether publishingServerId matches the server ID. The Portal password is not a publishing token.

### Exercise 2: Identifying Credential Types

A team has four values: a Portal password, a user token username/password, a GPG private key, and internal Nexus credentials.

**Question:** Which value is for Central publishing tools, which is for signing artifacts, and which is only for the internal repository?

**Answer:** The user token username/password pair is for Central publishing tools; the GPG private key and passphrase are for signing artifacts; Nexus credentials are for the internal repository. The Portal password is for UI login sessions per the account login method.

### Exercise 3: CI Reports Missing Server Credentials

The Maven plugin declares publishingServerId as central, yet settings.xml only has server ID maven-central.

**Question:** Where does it need to be fixed?

**Answer:** Synchronize the server ID name in settings.xml and publishingServerId in the plugin. Either can be changed to the same value, for example central. Never write tokens directly into the POM.

### Exercise 4: Do Consumers Need Tokens?

A developer only wants to add a public dependency from Maven Central and run tests on their personal machine.

**Question:** Do you need to generate a publishing token for that developer?

**Answer:** Typically no. Downloading public artifacts is a read operation; publishing tokens are for publishing operations. Only people or jobs that actually need to publish should be granted such credentials.

### Exercise 5: Token Exposed in Logs

A pipeline accidentally printed a token in the logs of a release job.

**Question:** Is simply deleting the log line or fixing the workflow enough?

**Answer:** No. You must revoke/disable the exposed token, review logs and release history to detect unauthorized usage, issue a new token, update the secret store, and fix the pipeline to prevent recurrence. Deleting logs where controllable is an additional step, not a substitute for revoking the token.

### Exercise 6: CI Authenticates Yet Lacks Namespace Permission

The token loads properly and the service authenticates successfully, yet publishing is rejected due to namespace.

**Question:** Should you create more tokens from the same account?

**Answer:** You should not. A new token does not automatically grant namespace permissions. Check whether the namespace is verified, whether the account principal has publish permission, and whether the GAV coordinates fall within the permitted scope.

A secure workflow clearly separates **Portal accounts, tool user tokens, namespace permissions, and artifact signing keys**. When each type of credential is stored in the right place, granted to the right people, and backed by rotation/revocation procedures, teams can automate Maven Central releases while preserving control and library provenance traceability.
