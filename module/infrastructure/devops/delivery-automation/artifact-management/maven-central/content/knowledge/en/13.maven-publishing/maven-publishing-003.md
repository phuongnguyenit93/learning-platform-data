# Linking publishingServerId to Credentials in settings.xml

When using Maven to publish a JVM library, the POM describes the **publishing destination** and the publishing plugin specifies which **server ID** to use. Maven retrieves the corresponding credentials from the user configuration file `settings.xml`. The link between these two places is the `id` value: the ID in the publication configuration must match the ID of the `<server>` element in settings verbatim.

If the two IDs do not match, Maven may build and package successfully yet fail during upload because it cannot find matching credentials, or send the wrong credentials to a repository. Putting usernames/passwords directly in the POM also creates risk because POMs are typically committed and published publicly. This lesson explains how to configure IDs, store credentials in the right place, and verify safe publishing.

This lesson belongs to the **Publishing with Maven** section of the JVM library distribution workflow to Maven Central. After this lesson, you can:

- Explain the roles of `publishingServerId`, repository ID, and `<server><id>`.
- Configure Maven settings to supply credentials for the deploy plugin or Central Publishing Maven Plugin.
- Distinguish Central Portal credentials from account passwords and OpenPGP signing keys.
- Use Maven profiles, mirrors, and separate settings for local/CI without putting secrets in source code.
- Diagnose authentication, permission, and ID-mismatch errors before releasing.

## 1. Three Configuration Places and the ID Link

When publishing, there are typically three components:

| Component | Where configured | Role |
|---|---|---|
Publication target | POM, typically in `<distributionManagement>` or plugin configuration | Specifies which repository/service receives artifacts |
Server ID | `<id>` of repository or `<publishingServerId>` of plugin | Selects the matching credential entry in Maven settings |
Credentials | `<servers><server>` in `settings.xml` | Supplies username/password or authentication mechanism supported by the plugin |

For example, if the POM/plugin uses ID `central-release`, Maven searches settings for a server element with the exact same ID:

```text
POM or publishing plugin
  publishingServerId = central-release
               |
               v
Maven settings.xml
  <server>
    <id>central-release</id>
    ...
  </server>
               |
               v
Credentials used when connecting to the publishing service
```

**The ID is the linking key**, not a URL, username, password, or account name. Preserve exact spelling and letter casing across both configurations; never change the ID on one side while forgetting to update the other.

## 2. Where Are Credentials Stored?

Maven has two main types of settings:

- **User settings:** typically at `${user.home}/.m2/settings.xml`, belonging to the user running Maven.
- **Global settings:** typically at `${maven.home}/conf/settings.xml`, applying at the Maven installation scope.

User settings are usually appropriate for storing personal credentials or job-scoped credentials provided by CI. A different settings file can be specified when invoking Maven using the `-s` option:

```sh
mvn -s /secure/path/release-settings.xml deploy
```

On Windows, the path can be an absolute path suitable for the build machine. Never commit settings files containing secrets into repositories. When using a dedicated settings file in CI, create it in a temporary workspace or controlled secret location, restrict read permissions, and delete it after the job.

### Structure of settings.xml

A minimal settings file can contain:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0
                              https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <servers>
        <server>
            <id>central-release</id>
            <username>USERNAME_FROM_SECRET_STORE</username>
            <password>PASSWORD_FROM_SECRET_STORE</password>
        </server>
    </servers>
</settings>
```

The username/password values here are **placeholders**, not usable credentials. In real configurations, obtain them from an organization-approved secret source. For Maven Central Portal, credentials are typically a username/password pair generated from a Portal **user token**; do not default to using the Portal account login password.

The POM should not contain username/password fields for deployment. The POM describes the artifact and build process; settings hold environment- and user-specific authentication details.

## 3. Case: Using Maven Central Publishing Plugin

In the current Maven Central Portal workflow, Maven projects typically use **Central Publishing Maven Plugin** to package publications and send them to Portal. In the plugin, the `publishingServerId` field specifies the server ID the plugin will use to retrieve credentials from settings.

Example configuration in `pom.xml`:

```xml
<properties>
    <central-publishing-maven-plugin.version>PLUGIN_VERSION_APPROVED_BY_PROJECT</central-publishing-maven-plugin.version>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.sonatype.central</groupId>
            <artifactId>central-publishing-maven-plugin</artifactId>
            <version>${central-publishing-maven-plugin.version}</version>
            <extensions>true</extensions>
            <configuration>
                <publishingServerId>central-release</publishingServerId>
                <autoPublish>false</autoPublish>
            </configuration>
        </plugin>
    </plugins>
</build>
```

`PLUGIN_VERSION_APPROVED_BY_PROJECT` is a placeholder: replace it with an explicit plugin version approved and pinned by the project. `autoPublish=false` in this example keeps the publication waiting for review/publish per the Portal workflow; whether to auto-publish depends on organizational release policy.

Matching credential section in `settings.xml`:

```xml
<settings>
    <servers>
        <server>
            <id>central-release</id>
            <username>PORTAL_TOKEN_USERNAME</username>
            <password>PORTAL_TOKEN_PASSWORD</password>
        </server>
    </servers>
</settings>
```

Here both `publishingServerId` and `server/id` are `central-release`. Username/password are the pair from a Central Portal user token. Generate the token per Portal instructions and store it in a secret manager; never use the account login password instead of a token when the workflow requires a token.

Run the publishing goal per the configured plugin and version:

```sh
mvn -s /secure/path/release-settings.xml clean deploy
```

The Central plugin creates the publication/bundle and sends it to Portal as configured. Afterward, inspect validation/publishing status in Portal; a Maven command finishing successfully does not mean the artifact has been verified and publicly synchronized on Maven Central.

**Do not confuse the two publishing approaches:** Central Publishing Maven Plugin uses `publishingServerId` to look up Portal credentials; traditional repository deploy configuration uses repository IDs in `distributionManagement`. Follow the instructions of the plugin in use, and never mix the two models merely because both use `<server>` tags in settings.

## 4. Case: Using Maven Deploy Plugin with distributionManagement

When deploying to a Maven repository supporting the standard deploy protocol, the POM can declare:

```xml
<distributionManagement>
    <repository>
        <id>internal-releases</id>
        <name>Internal Releases</name>
        <url>https://repo.example.org/maven-releases/</url>
    </repository>
    <snapshotRepository>
        <id>internal-snapshots</id>
        <name>Internal Snapshots</name>
        <url>https://repo.example.org/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
```

This is an example of an internal repository, not a URL for deploying directly to Maven Central. The release repository ID is `internal-releases`; the snapshot repository ID is `internal-snapshots`.

In `settings.xml`, configure the corresponding servers:

```xml
<settings>
    <servers>
        <server>
            <id>internal-releases</id>
            <username>RELEASE_USER_FROM_SECRET_STORE</username>
            <password>RELEASE_PASSWORD_FROM_SECRET_STORE</password>
        </server>
        <server>
            <id>internal-snapshots</id>
            <username>SNAPSHOT_USER_FROM_SECRET_STORE</username>
            <password>SNAPSHOT_PASSWORD_FROM_SECRET_STORE</password>
        </server>
    </servers>
</settings>
```

When running:

```sh
mvn -s /secure/path/release-settings.xml deploy
```

Maven selects the appropriate repository based on the project version: releases go to `repository`, while snapshot versions go to `snapshotRepository` if configured. Credentials are selected by matching the corresponding repository ID.

### Comparison Table of the Two Models

| Item | Central Publishing Maven Plugin | Traditional Maven Deploy Plugin |
|---|---|---|
ID used to look up credentials | `publishingServerId` | `<id>` of repository in `distributionManagement` |
Destination | Central Portal | Maven repository supporting deploy, e.g., Nexus/Artifactory |
Credentials | User token/credentials per Portal requirements | Credentials issued by the target repository |
Post-upload check | Check validation and publication status in Portal | Verify repository received artifact and consumers can download it |
Meaning of successful `mvn deploy` | Plugin completed submission per configuration; still check Portal status | Repository accepted deployment per server response |

If a project uses a different plugin, such as a staging plugin or a repository-vendor plugin, read that plugin's server ID configuration. Never assume every plugin names the field `publishingServerId`.

## 5. Using Environment Variables and Secrets in CI/CD

CI must never store tokens directly in POMs or committed settings files. A common approach is having a secret manager inject environment variables into the job, which settings then reference:

```xml
<settings>
    <servers>
        <server>
            <id>central-release</id>
            <username>${env.CENTRAL_TOKEN_USERNAME}</username>
            <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
        </server>
    </servers>
</settings>
```

Variable names are examples. Maven supports environment variable interpolation in settings; verify the variable names configured in CI and never print values to logs.

Typical CI flow:

```text
Protected release tag / approved release job
                  |
                  v
        CI secret manager
                  |
       token username/password
                  |
                  v
        Temporary settings.xml
                  |
                  v
       Maven Central publishing plugin
                  |
                  v
        Central Portal validation
                  |
                  v
          Review / publish
```

Protection principles:

- Only protected release jobs may read tokens.
- Never grant tokens to pull request builds from forks or untrusted code.
- Never enable debug mode if it could expose request headers, tokens, or authentication configs.
- Never echo environment variables or write settings contents with credentials to logs.
- Restrict token lifetime and scope if supported by the service; periodically rotate and revoke unused tokens.
- Delete temporary settings and workspaces holding credentials per CI policy after the job finishes.
- Separate permissions for who can edit release workflows and who can create release tags.

If jobs run in parallel across multiple projects, avoid sharing a single settings file with broad access. Create credentials scoped appropriately to the required project/namespace and runner.

### CI Maven Invocation Pattern

Once settings have been generated at a protected path:

```sh
mvn -B -s "$MAVEN_SETTINGS_FILE" clean deploy
```

`MAVEN_SETTINGS_FILE` is the path to the temporary settings prepared by CI. The command contains no username, password, or token. Never enable `-X` merely to diagnose authentication in a release job because debug logs can contain sensitive information.

## 6. Distinguishing Repository ID, Mirror ID, and Plugin ID

Maven settings can contain several types of IDs. They do not always point to the same configuration:

| ID | Where declared? | When used to look up server credentials? |
|---|---|---|
Deployment repository ID | `distributionManagement/repository/id` or `snapshotRepository/id` | When Maven deploys to that repository |
Central plugin server ID | `publishingServerId` in plugin | When Central Publishing Plugin connects to Portal |
Mirror ID | `mirrors/mirror/id` in settings | When requests route through a mirror and require mirror authentication |
Dependency download repository ID | `repositories/repository/id` | When accessing a dependency repository requiring authentication |

Mirror example:

```xml
<mirrors>
    <mirror>
        <id>company-mirror</id>
        <mirrorOf>*</mirrorOf>
        <url>https://repo.example.org/maven-all/</url>
    </mirror>
</mirrors>
<servers>
    <server>
        <id>company-mirror</id>
        <username>MIRROR_USER</username>
        <password>MIRROR_PASSWORD</password>
    </server>
</servers>
```

When Maven downloads dependencies through a mirror, credentials may need to bind to the **mirror ID** `company-mirror` rather than the original repository ID. Mirror configurations for dependency downloads do not automatically alter the Central plugin's `publishingServerId` or deploy repository IDs in the POM.

Therefore, when encountering authentication errors, do not search only for an ID string in the POM. Identify which plugin the request goes through, to which endpoint, and which ID is actually being used.

## 7. Selecting Profiles and Settings by Environment

A project may have different release and snapshot configurations. Use Maven profiles to activate environment-specific configurations if needed, while keeping credentials in settings:

```xml
<profiles>
    <profile>
        <id>release</id>
        <properties>
            <deployment.channel>release</deployment.channel>
        </properties>
    </profile>
    <profile>
        <id>snapshot</id>
        <properties>
            <deployment.channel>snapshot</deployment.channel>
        </properties>
    </profile>
</profiles>
```

Profiles can be activated with `-Prelease` or `-Psnapshot`, yet profiles themselves do not grant publishing rights. Ensure the plugin/repository ID is configured properly and the corresponding credentials exist in the job's settings.

For Central Portal, releases typically use Central Publishing Plugin and a Portal user token. Snapshots or internal repositories may have separate endpoints and credentials. Never put snapshot URLs or internal credentials into Central publication configurations if they do not belong to that release flow.

## 8. Inspecting Configuration Without Exposing Secrets

### Viewing the Effective POM

```sh
mvn help:effective-pom
```

Use this to confirm plugins, `publishingServerId`, profiles, and deploy configurations were merged by Maven as expected. Do not share unreviewed output if it contains internal URLs or sensitive metadata.

### Viewing Effective Settings

```sh
mvn help:effective-settings
```

This command displays settings after combining user/global settings, mirrors, profiles, and servers. When checking, avoid pasting credential contents into tickets, chat, or logs. To prove IDs match, record only the ID names and configuration status—never record usernames/passwords/tokens.

### Pre-Release Checks

1. Confirm the plugin matches the repository workflow in use.
2. Cross-check `publishingServerId` or repository ID against `<server><id>`.
3. Confirm the settings file path is exact and actually used by Maven.
4. Confirm the token is still valid and belongs to an account authorized for the namespace.
5. Verify the POM and artifacts are complete before the publish step.
6. Run the release from a protected job, then inspect Portal/repository status.

Never run a real publish command merely to test whether credentials are valid. Use a test environment or a provider-supported check workflow; if no test environment exists, verify configurations and permissions prior to running the official release.

## 9. Common Errors and Remediation

| Symptom | Possible cause | Remediation |
|---|---|---|
`401 Unauthorized` | Missing credentials, wrong/expired token, or mismatched ID | Match IDs in both places, verify token, and check which settings file Maven uses |
`403 Forbidden` | Account/token lacks permissions, namespace not bound to account, or policy denial | Check Portal permissions, namespace, and token scope |
Maven cannot find credentials | `publishingServerId` or repository ID lacks a matching `<server><id>` | Use the exact same ID, checking letter casing |
Local succeeds yet CI fails | CI uses different settings, missing secret, or environment variables not injected | Check `-s` path, secret names, and job permissions without printing values |
Dependency download credentials work yet deploy fails | Credentials are bound to download mirror/repository, not deploy ID | Separately inspect ID in `distributionManagement` or plugin |
Deployed to wrong endpoint | Wrong URL or wrong activated profile | Inspect effective POM/settings, check endpoint and profiles before re-running |
Token leaked in logs | Debug enabled or variables/settings printed | Revoke/rotate token, audit log history, and fix pipeline |
Central Portal received bundle yet publication is not public | Validation/review incomplete or auto-publish disabled | Check Portal status and complete publishing step per policy |

### ID-Mismatch Diagnostic Checklist

| Check | Example to compare |
|---|---|
Plugin in use | Central Publishing Plugin or Maven Deploy Plugin? |
ID required by plugin/repository | `publishingServerId=central-release` or `repository/id=internal-releases` |
ID in settings | Does `server/id` match verbatim? |
Settings file read by Maven | Default user settings or file passed via `-s`? |
Do profiles/mirrors alter endpoints/IDs? | Effective settings and effective POM |
Do credentials have proper rights? | Portal user token or authorized repository account |

## 10. Self-Check Exercises

**Exercise 1.** A POM has `<publishingServerId>central-release</publishingServerId>`, while settings has `<server><id>central</id>...</server>`. Will Maven automatically pair the two configurations?

**Answer:** No. The IDs must match. Change one side so both use `central-release` or another unified ID.

**Exercise 2.** Should Central Portal username/password be placed in `pom.xml` for all maintainers to share?

**Answer:** No. The POM is normally committed and published. Credentials belong in environment-specific settings or a secret manager; Central Portal should use user tokens per guidance.

**Exercise 3.** A project deploys to an internal repository using `distributionManagement` with ID `internal-releases`. Settings only has server ID `company-mirror`. Why might deploy lack credentials?

**Answer:** `company-mirror` serves requests routed through the mirror; it does not automatically supply credentials for a deployment repository with ID `internal-releases`. A server entry matching the ID used by the deploy plugin is needed.

**Exercise 4.** Maven finishes the deploy command to the Central plugin successfully. Is the artifact already public on Maven Central?

**Answer:** Not yet conclusive. Check the publication in Central Portal, validation results, review/publish step, and synchronization status to the public repository.

## 11. Standard Pre-Release Procedure

1. **Choose the right plugin and endpoint.** For Maven Central Portal, use the appropriate publishing plugin; for internal repositories, use the corresponding deploy configuration.
2. **Name the server ID clearly.** Choose a meaningful ID such as `central-release`, and use that exact value in `publishingServerId` or repository `id`.
3. **Place credentials in settings.** Create a `<server>` with the same ID and fetch tokens/passwords from a secret store.
4. **Configure environments.** Use user settings on developer machines or temporary settings generated by CI; never commit credentials.
5. **Inspect effective configuration.** Check effective POM/settings, profiles, mirrors, and endpoints Maven will use.
6. **Protect release jobs.** Grant secrets only to approved workflows, never print secrets to logs, and maintain a rotation/revocation process.
7. **Execute publication and verify output.** Confirm Portal/repository received artifacts, validation passed, and the release is published/synchronized.

Keeping the link exact between the **ID in POM/plugin** and the **ID in settings.xml** enables Maven to locate the right credentials for the right target. Separating credentials from the POM, managing tokens per environment, and verifying publication status after upload keeps JVM library releases to Maven Central secure and traceable.
