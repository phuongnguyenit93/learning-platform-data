# Authenticating Private Repositories and Managing Access Credentials

In a Java project, libraries and plugins are typically downloaded from artifact repositories such as Maven Central, the Gradle Plugin Portal, or an organization's internal repository. An internal repository may host unpublished libraries, private plugins, snapshots, or releases intended solely for the development team. To access these repositories, the build tool must authenticate its identity and hold appropriate permissions.

Credentials typically consist of a username/password, an access token, or another credential format supported by the repository system. Because builds run on developer machines and in CI, how credentials are stored and supplied must ensure authorized people or jobs can access them while keeping secrets out of source code, logs, and artifacts.

This lesson focuses on how Gradle and Maven connect to private repositories, how credentials map to the right repository, how secrets are provided in CI, and how to troubleshoot authentication failures.

## 1. Private Repositories and Two Types of Access Permissions

An **artifact repository** is a place for storing and distributing build components such as JARs, WARs, POMs, Gradle Module Metadata, plugins, sources JARs, and published artifacts.

An organization may use a repository manager such as Nexus Repository, JFrog Artifactory, or another Maven-compatible service. Private repositories are commonly used to:

- Distribute internal libraries across projects.
- Host plugins or convention plugins developed by the organization.
- Store snapshots and unpublished releases.
- Proxy/cache external repositories to govern dependency download sources.
- Receive artifacts published by CI pipelines.

When working with repositories, distinguish two primary flows:

| Flow | Activity | Typical Permissions Needed |
|---|---|---|
| Read (resolve/download) | The build tool searches metadata and downloads dependencies or plugins. | Read or pull. |
| Write (publish/deploy) | The build tool uploads artifacts, metadata, and checksums to the repository. | Deploy or write. |

A test pipeline usually needs only read permissions for dependencies. A release pipeline needs write permissions for the release repository. Never distribute a single token with full administrative rights to every developer machine and every CI job.

### 1.1. Dependency Repositories vs. Plugin Repositories

Gradle has distinct repository configuration areas:

- `repositories {}` in a project or `dependencyResolutionManagement.repositories` in settings resolves application dependencies.
- `pluginManagement.repositories` in settings resolves plugins declared in `plugins {}`.
- `publishing.repositories` in a build script publishes artifacts.

All three areas can point to the same repository server, yet each serves a distinct purpose and may require different permissions or configurations.

Maven likewise distinguishes repositories used for dependencies, `pluginRepositories` used to locate Maven plugins, and `distributionManagement` used as the artifact deploy target. `settings.xml` provides corresponding server entries for these repositories.

Do not assume that declaring credentials for a dependency repository automatically applies to the plugin repository or publishing destination. Identify which area the failing request is targeting.

## 2. Authentication and Authorization Are Two Separate Things

**Authentication** answers the question: which user or system is making the request? **Authorization** answers the question: what is that identity allowed to do on a given repository or artifact group?

For example, CI might authenticate successfully using a token yet still fail to publish to a release repository because the token only holds read permissions. Similarly, a username/password might be valid, while the account's access to a specific repository has been revoked.

| Result | Common Interpretation |
|---|---|
| Authenticated and authorized | Can read or publish according to granted permissions. |
| `401 Unauthorized` | Missing, incorrect, expired, or server-rejected credentials. |
| `403 Forbidden` | The server recognizes the identity, yet the identity lacks permission to perform the operation, depending on server implementation. |
| `404 Not Found` | The artifact or repository does not exist; some systems also return 404 to avoid disclosing restricted resources. |
| `407 Proxy Authentication Required` | The network proxy requires separate authentication. |

HTTP status codes are clues only. Some repository managers return different messages based on security policies. Inspect the URL, repository ID, token scopes, account status, and repository permissions.

## 3. Common Credential Formats

A repository may support one or more authentication mechanisms:

| Format | Description | Common Use Cases |
|---|---|---|
| Username and password | Account name paired with a password. | Internal repositories or service accounts. |
| Username and access token | A token substituting for a password, usually scoped and time-limited. | CI, service accounts, repository managers. |
| HTTP Basic Authentication | Credentials sent via the Basic scheme over HTTP requests. | Supported by many Maven-compatible repositories. Should be used over HTTPS. |
| HTTP header/token authentication | A token sent in a repository-specified header, such as a custom header or bearer token. | Artifact services supporting token-based authentication. |
| Client certificate or SSO mechanisms | Identity verified via certificates or organizational infrastructure. | Enterprise environments with centralized authentication policies. |

Gradle supports credential types and authentication schemes according to repository configuration. Maven typically pulls credentials from server entries in `settings.xml`, while how they are transmitted over HTTP depends on Maven's transport and repository support.

Do not guess header names, token types, or token-issuing endpoints. Follow the documentation from your repository manager or system administration team.

## 4. Principles for Storing and Using Credentials

Credentials are operational secrets. Once leaked, unauthorized parties may read internal code, download unpublished artifacts, or publish spoofed artifacts depending on the token's permissions.

Key principles:

1. **Never commit secrets to Git.** Do not place passwords, access tokens, private keys, or `settings.xml` files containing secrets in the repository.
2. **Use a secret store or environment variables.** Retrieve secrets from the operating system's keychain, CI secret store, or the organization's secret management platform.
3. **Apply least privilege.** Use read-only tokens for jobs downloading dependencies; grant publish permissions only to release pipelines.
4. **Separate tokens by environment and purpose.** Local tokens, CI dependency-reading tokens, and CI publishing tokens should have appropriate scopes and be independently revocable.
5. **Set expiration and rotate tokens.** Revoke tokens when personnel or pipelines no longer need access; rotate tokens per security policy.
6. **Never print secrets to logs.** Avoid `println`, `echo`, `Write-Host`, dumping full environments, or enabling sensitive logging when credentials are injected.
7. **Use HTTPS and verify certificates.** Never disable TLS validation to bypass certificate errors.
8. **Avoid passing secrets on the command line when safer options exist.** Command-line arguments can be saved in shell history or visible in process listings depending on the environment.
9. **Never package credentials inside artifacts.** JARs, POMs, manifests, and container images must never contain repository access tokens.

Even a configuration file outside Git requires appropriate OS file permissions. For example, `~/.gradle/gradle.properties` or `~/.m2/settings.xml` may store credentials on personal machines; restrict file read permissions and avoid syncing them into source repositories.

## 5. Configuring Private Repositories in Gradle

Gradle lets you declare Maven repositories inside `repositories {}`. The following example illustrates an internal repository used strictly for reading dependencies:

```groovy
repositories {
    maven {
        name = 'companyReleases'
        url = uri('https://repo.example.com/maven/releases')

        credentials(PasswordCredentials)
    }
    mavenCentral()
}
```

Declaring `credentials(PasswordCredentials)` tells Gradle this repository uses username/password credentials. Naming the repository `companyReleases` also enables Gradle to look up project properties for the username and password.

### 5.1. Supplying Credentials via Gradle Properties

For a repository named `companyReleases`, Gradle can resolve two properties:

```text
companyReleasesUsername
companyReleasesPassword
```

On a personal machine, these properties can be saved in the user-level file:

```text
<GRADLE_USER_HOME>/gradle.properties
```

Normally Gradle User Home resides at `~/.gradle` on Linux/macOS or the `.gradle` directory under the user profile on Windows. Example property layout:

```properties
companyReleasesUsername=your-account
companyReleasesPassword=your-token
```

These values are placeholders only. Substitute organization-issued credentials and make sure this file is never inside the repository. If a different location is needed, Gradle supports configuring Gradle User Home per environment.

In CI, project properties can be supplied via environment variables following the `ORG_GRADLE_PROJECT_` convention:

```text
ORG_GRADLE_PROJECT_companyReleasesUsername
ORG_GRADLE_PROJECT_companyReleasesPassword
```

The values of both variables must come from the CI secret store. Never hardcode tokens directly in pipeline YAML or build scripts.

### 5.2. Explicit Credential Configuration

In some builds, you want to specify the exact source of secrets. Values can be read from Gradle properties or environment variables via the Provider API:

```groovy
def repoUser = providers.gradleProperty('companyRepoUser')
    .orElse(providers.environmentVariable('COMPANY_REPO_USER'))

def repoToken = providers.gradleProperty('companyRepoToken')
    .orElse(providers.environmentVariable('COMPANY_REPO_TOKEN'))

repositories {
    maven {
        name = 'companyReleases'
        url = uri('https://repo.example.com/maven/releases')

        credentials {
            username = repoUser.get()
            password = repoToken.get()
        }
    }
}
```

This snippet illustrates fetching secrets from providers; when run in an environment lacking the corresponding property or environment variable, `get()` will have no value to supply, so credentials must be configured before accessing the repository. Configuration checks matching project requirements can be added to report clear error messages.

For repositories accessible publicly locally yet requiring authentication in CI, separate configurations per environment or use a repository manager permitting public reads. Never put dummy or empty tokens in configuration and assume every server handles them the same way.

### 5.3. Restricting Artifact Groups a Repository May Serve

Gradle supports content filtering to limit which groups are searched in a repository:

```groovy
repositories {
    maven {
        name = 'companyReleases'
        url = uri('https://repo.example.com/maven/releases')
        credentials(PasswordCredentials)

        content {
            includeGroupByRegex('com\\.example(\\..*)?')
        }
    }

    mavenCentral()
}
```

Content filters avoid sending requests for modules outside the internal repository's scope. This clarifies resolution configuration, eliminates unnecessary requests, and helps prevent internal dependencies from mistakenly being searched in public repositories.

The repository manager can also be configured to proxy or serve only specific groups of artifacts. Align rules across both client and server to prevent dependency confusion—where the same module coordinates might be resolved from an unintended source.

### 5.4. Separating Release and Snapshot Repositories

Many organizations separate release and snapshot repositories. Gradle can restrict repository contents:

```groovy
repositories {
    maven {
        name = 'companyReleases'
        url = uri('https://repo.example.com/maven/releases')
        credentials(PasswordCredentials)
        mavenContent {
            releasesOnly()
        }
    }

    maven {
        name = 'companySnapshots'
        url = uri('https://repo.example.com/maven/snapshots')
        credentials(PasswordCredentials)
        mavenContent {
            snapshotsOnly()
        }
    }
}
```

`releasesOnly()` and `snapshotsOnly()` tell Gradle which module version types should be searched in each repository. These rules must align with server policies and versioning conventions.

## 6. Authenticating Gradle Plugin Repositories

If plugins are hosted in a private repository, declare that repository inside `pluginManagement.repositories` in `settings.gradle`:

```groovy
pluginManagement {
    repositories {
        maven {
            name = 'companyPlugins'
            url = uri('https://repo.example.com/gradle-plugins')
            credentials(PasswordCredentials)
        }
        gradlePluginPortal()
    }
}
```

For a repository named `companyPlugins`, Gradle can read the corresponding properties:

```text
companyPluginsUsername
companyPluginsPassword
```

In CI, they can be injected via:

```text
ORG_GRADLE_PROJECT_companyPluginsUsername
ORG_GRADLE_PROJECT_companyPluginsPassword
```

The plugin DSL typically requires plugin marker artifacts to map plugin IDs to implementations. If the internal repository stores only implementation artifacts without markers, the build may need `pluginManagement.resolutionStrategy` to map IDs to implementation modules per the plugin's instructions. A plugin-not-found error may be a marker or plugin mapping issue rather than a username/password failure.

If a build uses `buildscript { repositories { ... } }` for a legacy build script dependency, that is a separate classpath requiring repository/credentials configuration inside the `buildscript` block itself. Do not assume project dependency repositories apply automatically to the buildscript classpath.

## 7. Publishing Artifacts to a Private Repository with Gradle

To publish a Java component, the `maven-publish` plugin is commonly used:

```groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.example.orders'
version = '1.4.0'

publishing {
    publications {
        create('mavenJava', MavenPublication) {
            from components.java
        }
    }

    repositories {
        maven {
            name = 'companyReleases'
            url = uri('https://repo.example.com/maven/releases')
            credentials(PasswordCredentials)
        }
    }
}
```

Because the repository is named `companyReleases`, Gradle uses `companyReleasesUsername` and `companyReleasesPassword` for credentials. The publishing pipeline needs a token with deploy permission on the release repository. Do not reuse a dependency-reading token if it lacks write access; likewise, do not grant write permissions to every test build.

The publish command is typically:

```bash
./gradlew publish
```

The publish task can generate and upload the POM, primary artifact, sources, or additional metadata depending on the publication. Verify the target repository, version, and write permissions before running a release pipeline.

## 8. Configuring Private Repositories in Maven

Maven uses `pom.xml` to declare repositories or deploy destinations, while credentials usually reside in `settings.xml`. The two files have separate responsibilities:

- `pom.xml` is project configuration committed alongside source code, containing non-secret repository URLs/IDs and build rules.
- `settings.xml` is environment- or user-specific configuration, containing server credentials, mirrors, proxies, and machine-specific settings.

### 8.1. Declaring Repositories to Download Dependencies

In `pom.xml`:

```xml
<repositories>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.com/maven/releases</url>
        <releases>
            <enabled>true</enabled>
        </releases>
        <snapshots>
            <enabled>false</enabled>
        </snapshots>
    </repository>
</repositories>
```

The ID `company-releases` is the identifier Maven uses to match this repository with the corresponding server configuration in `settings.xml`.

### 8.2. Declaring Credentials in `settings.xml`

Example configuration in a user's `settings.xml`:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <servers>
        <server>
            <id>company-releases</id>
            <username>${env.REPO_USER}</username>
            <password>${env.REPO_TOKEN}</password>
        </server>
    </servers>
</settings>
```

Maven matches server entries to repositories by `id`. In the example, the ID in `<server>` must match `company-releases` in the POM. The placeholders `${env.REPO_USER}` and `${env.REPO_TOKEN}` read values from the Maven process environment.

On personal machines, the user file is typically `~/.m2/settings.xml` or Maven's configured location. In CI, generate or supply the settings file from a secret store inside a temporary workspace with restricted permissions, then delete it after the job according to runner security practices.

Never commit a `settings.xml` containing credentials to a repository. If providing a template for the team, commit only a secret-free template clearly documenting required environment variable names.

### 8.3. Publishing Artifacts with the Maven Deploy Plugin

In `pom.xml`, declare the deploy destination:

```xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.com/maven/releases</url>
    </repository>
    <snapshotRepository>
        <id>company-snapshots</id>
        <url>https://repo.example.com/maven/snapshots</url>
    </snapshotRepository>
</distributionManagement>
```

In `settings.xml`, there can be two server entries:

```xml
<servers>
    <server>
        <id>company-releases</id>
        <username>${env.REPO_RELEASE_USER}</username>
        <password>${env.REPO_RELEASE_TOKEN}</password>
    </server>
    <server>
        <id>company-snapshots</id>
        <username>${env.REPO_SNAPSHOT_USER}</username>
        <password>${env.REPO_SNAPSHOT_TOKEN}</password>
    </server>
</servers>
```

Maven selects server credentials by the target repository's ID. Releases and snapshots can use separate tokens to limit permissions. Typical deploy command:

```bash
./mvnw deploy
```

This command runs the lifecycle through deploy per POM configuration. Verify the version, repository URL, and publish permissions before running in a release pipeline.

### 8.4. Repository Mirrors and Server IDs

Maven can route all requests or a set of repositories through a mirror declared in `settings.xml`:

```xml
<mirrors>
    <mirror>
        <id>company-mirror</id>
        <mirrorOf>*</mirrorOf>
        <url>https://repo.example.com/maven/group</url>
    </mirror>
</mirrors>
```

When requests pass through a mirror, credentials generally must be declared for the ID of the active mirror—here `company-mirror`. This is a common reason why the original server ID entry stops being used as expected after adding a mirror.

Mirrors help organizations centralize control over dependency sources, caching, and auditing. However, configure `mirrorOf` carefully so you do not inadvertently redirect publish repositories or plugin repositories under an inappropriate policy.

### 8.5. Plugin Repositories and Credentials in Maven

Maven uses `<pluginRepositories>` to declare repositories distributing plugins:

```xml
<pluginRepositories>
    <pluginRepository>
        <id>company-plugin-releases</id>
        <url>https://repo.example.com/maven/plugins</url>
    </pluginRepository>
</pluginRepositories>
```

If the plugin repository requires authentication, add a `<server>` with ID `company-plugin-releases` in `settings.xml`. Plugin dependencies and application dependencies resolve through separate flows; match the exact repository ID when investigating plugin download failures.

## 9. Protecting Credentials in CI

CI usually needs to download internal dependencies on every build. Only release pipelines need repository write credentials. Fetch secrets from the CI secret manager and supply them strictly to jobs that need them.

Conceptual example with GitHub Actions:

```yaml
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Build with private repository access
        env:
          ORG_GRADLE_PROJECT_companyReleasesUsername: ${{ secrets.REPO_USER }}
          ORG_GRADLE_PROJECT_companyReleasesPassword: ${{ secrets.REPO_READ_TOKEN }}
        run: ./gradlew clean build
```

This example passes repository read credentials strictly to the build step. In real pipelines, use the appropriate Java setup action or toolchain mechanism for your project and configure secrets per organizational policy.

For publish jobs, use a separate write-enabled token and provide it only on trusted release branches/tags or workflows. Never grant publish tokens to arbitrary pull requests.

### 9.1. Do Not Expose Secrets to Pull Requests from Forks

A pull request from a fork or untrusted source could modify build scripts, plugins, tests, or workflows to read environment variables and exfiltrate data. Therefore:

- Never grant publish secrets to jobs running untrusted code.
- Restrict who can trigger workflows with repository write permissions.
- Separate pull request verification builds from release publish jobs.
- Provide secrets only after approval steps or under appropriate branch protection conditions.
- Scope tokens down to required repositories, packages, and operations.

Log masking is a helpful layer of defense, yet it does not replace restricting where secrets are exposed. A malicious script can encode or transform a secret before printing, bypassing log masking.

### 9.2. Separating Read Tokens and Write Tokens

A common model:

| Job | Required Permissions | Recommended Token |
|---|---|---|
| Internal pull request build | Read private dependencies | Read-only token, scoped to required repositories. |
| Trusted branch build | Read dependencies and run checks | Read-only token. |
| Release pipeline | Read dependencies and publish artifacts | Publish token with write access strictly to the release repository. |
| Repository admin job | Create repositories, alter permissions, manage users | Dedicated admin account, never used in routine builds. |

Separating tokens lets you revoke or investigate incidents per workflow. If a read token leaks, an attacker should not gain permissions to overwrite release artifacts.

## 10. Maven Password Encryption and Local Config Files

Maven supports encrypting passwords in `settings.xml` using a master password and `settings-security.xml`. This helps avoid storing plaintext passwords in certain scenarios, but should not be treated as a secret vault or protection against someone who already compromises the OS user account.

If using password encryption:

- Protect `settings-security.xml` and the master password as sensitive information.
- Restrict read permissions on configuration files.
- Never commit files containing passwords or master passwords.
- In CI, prefer secret stores and platform-native credential injection.
- Verify how your Maven version handles encrypted passwords before designing pipelines around it.

Local password encryption only addresses part of the storage problem. If the Maven process can decrypt and use the password, someone controlling that process or account may be able to extract the corresponding credential.

## 11. TLS, Proxies, and Repository Certificates

Private repositories should be accessed over HTTPS with valid server certificates. If the build reports certificate or PKIX errors, check:

- Does the URL use the exact hostname and HTTPS scheme?
- Is the certificate unexpired and signed by a CA trusted by the JDK?
- Does the runner have a trust store containing the internal CA?
- Does a corporate proxy intercept TLS and require configuring a separate trust store?
- Does the JDK running Gradle/Maven use a different trust store than the JDK on a personal machine?

In corporate environments, an internal CA may need to be installed into the appropriate trust store for the JDK or runner per administrator instructions. Never fix errors by disabling hostname checks or skipping certificate validation. Doing so lets an attacker spoof the repository and supply malicious artifacts.

Proxy authentication is a separate layer from repository credentials. If a proxy returns `407`, configure the proxy according to environment instructions; do not rotate repository tokens when the fault actually lies with the proxy.

## 12. Troubleshooting Repository Authentication Errors

When dependency downloads or publishing fail, determine which request failed before altering credentials.

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| Gradle cannot download internal dependency | Wrong repository URL, missing/wrong credentials, expired token, or missing read permission | `repositories`, repository name, Gradle properties, and CI secrets. |
| Gradle cannot find internal plugin | Incorrect `pluginManagement`, missing plugin marker, or wrong plugin repository credentials | `settings.gradle`, plugin ID/version, and plugin repository. |
| Maven reports 401 when downloading dependencies | Server ID does not match repository or credentials were not loaded | `pom.xml`, `settings.xml`, repository/mirror `id`, and environment. |
| Maven deploy reports 401/403 | Expired token, wrong server ID, or account lacks write permission | `distributionManagement`, `<servers>`, and deploy permissions. |
| Maven downloads through mirror, fails authentication | Server entry uses original repository ID instead of mirror ID | `settings.xml` `<mirrors>` and `<servers>` sections. |
| Local build succeeds, CI fails | Local machine has credentials in user home/cache; CI lacks secret or uses a different token | Secret mappings, runner identity, and repository permissions. |
| Build fails only on one JDK/runner | Different TLS trust store or proxy | Actual JDK, CA trust store, and proxy config. |
| Publish succeeds, yet artifact is missing from expected repository | Wrong URL, repository ID, or release/snapshot target | Publish logs and destination configuration. |
| 404 on a private artifact | Wrong coordinates or server hides unauthorized resources | Group/artifact/version, classifier, and read permissions. |

### 12.1. Gradle Troubleshooting Steps

1. Identify the failing task: dependency resolution, plugin resolution, or publishing.
2. Check repository URL, repository name, and configuration scope.
3. Confirm Gradle receives the required properties without printing secret values.
4. Verify the token is unexpired, properly scoped, and holds read or publish permission.
5. Inspect logs with just enough detail to identify the host, repository, and error type; avoid sharing logs containing headers or credentials.
6. If suspecting TLS, check the JDK and trust store rather than disabling validation.

Useful commands to inspect configuration and dependencies:

```bash
./gradlew repositories
./gradlew dependencies --configuration runtimeClasspath
./gradlew build --info
```

The `repositories` task is not guaranteed to exist by default in every Gradle project; if absent, inspect repositories in settings/build scripts and use resolution logging. `--info` can expose operational details, so do not publish unreviewed logs publicly.

### 12.2. Maven Troubleshooting Steps

1. Identify whether the failing request is downloading dependencies, plugins, or deploying artifacts.
2. Compare the repository ID in the POM with the server ID in `settings.xml`.
3. If a mirror is active, verify the server ID of the mirror replacing the repository.
4. Check environment variables visible to the Maven process and ensure the token has the right permissions.
5. Check `distributionManagement` when deploying, rather than looking only at `<repositories>` used for downloading dependencies.
6. If debug logs are needed, save and share them only after scrubbing sensitive information.

Helpful commands:

```bash
./mvnw help:effective-settings
./mvnw help:effective-pom
./mvnw dependency:tree
```

`help:effective-settings` displays merged settings, so be careful because its output may include sensitive configuration details depending on environment and plugins. Do not paste raw output into public issues or chats without reviewing first.

## 13. Avoiding Dependency Confusion and Wrong Artifact Sources

An internal module might have coordinates identical or similar to a public module. If the build tool searches for that module in an unintended repository, the application could download the wrong artifact.

For example, a company uses group `com.example.internal` for internal libraries. If the internal repository is misconfigured, the build may look up the module elsewhere or fail. A more severe risk occurs if an attacker publishes a package with matching coordinates or names in a repository with higher priority or unexpected resolution policies.

Risk-mitigation measures:

- Use a controlled internal group namespace.
- Restrict groups via content filters or repository routing.
- Use a repository manager as a governed proxy source.
- Restrict adding arbitrary repositories to build scripts.
- Control repository order and release/snapshot policies.
- Verify checksums, signatures, or provenance for critical artifacts.
- Never let release builds depend on uncontrolled dynamic versions.

In Gradle, `content { includeGroup(...) }` or `includeGroupByRegex(...)` limits which module groups a repository serves. In Maven, mirrors and repository managers can centralize download sources. Server-side policies must still be configured properly; client-side filters do not replace authentication or server access controls.

## 14. Complete Example: Local and CI Accessing a Private Repository Together

Suppose a company operates a Maven-compatible repository:

```text
https://repo.example.com/maven/releases
```

A Gradle project needs to download an internal dependency. Build script:

```groovy
repositories {
    maven {
        name = 'companyReleases'
        url = uri('https://repo.example.com/maven/releases')
        credentials(PasswordCredentials)
        content {
            includeGroupByRegex('com\\.example(\\..*)?')
        }
    }
    mavenCentral()
}

dependencies {
    implementation 'com.example.orders:order-api:2.1.0'
}
```

On developer machines, credentials are stored in Gradle User Home, outside the project. In CI, the secret store supplies:

```text
ORG_GRADLE_PROJECT_companyReleasesUsername
ORG_GRADLE_PROJECT_companyReleasesPassword
```

Build jobs use a read-only token. Release jobs target a separate publish repository and use a token restricted to deploying to that repository.

If the project uses Maven, the POM declares repository ID `company-releases`; local or CI `settings.xml` provides `<server>` with the same ID and reads username/token from the environment. When publishing, the POM declares `distributionManagement` with the target ID and Maven uses the matching server entry.

Because URLs/IDs live in the project and secrets live in the environment, local machines and CI can follow the exact same repository rules while each uses its own credentials.

## 15. Common Misconceptions

### "Repository URLs and passwords can be committed with the build script for convenience"

Repository URLs are usually not secrets, whereas passwords and tokens are secrets. Commit non-sensitive configuration and supply credentials from user home or a CI secret store.

### "Having a token means the token can do everything"

Tokens carry specific scopes and permissions. A dependency-read token may not be allowed to publish; an expired or revoked token will also fail builds.

### "Declaring credentials on the dependency repository covers plugins and publishing"

Gradle has separate repository areas for dependencies, plugins, and publishing. Maven has repositories, pluginRepositories, and distributionManagement. Configure the right request path and ID.

### "Maven server IDs can be named arbitrarily"

Server entries must match the repository or mirror ID that Maven actually uses. If IDs mismatch, Maven will not pick the intended credentials.

### "401 and 403 mean the same thing"

401 typically indicates an authentication issue; 403 typically indicates an authorization issue. However, repository managers may return alternative responses to conceal restricted resources. Check logs and actual permissions.

### "TLS errors can be solved by skipping certificate checks"

Never do this. Install trusted CAs and configure the trust store properly. Disabling TLS checks exposes builds to downloading artifacts from spoofed servers.

### "Secrets are masked in CI logs so they can be exposed to all pull requests"

False. Untrusted pull request code can read environment variables and exfiltrate secrets in ways that evade log masking. Only expose secrets to trusted jobs and code sources.

## 16. Practice: Configuring a Private Repository Securely

In a test Gradle or Maven project, perform the following steps with a test repository provided by your organization:

1. Identify the repository URL and the operation needed: downloading dependencies, downloading plugins, or publishing.
2. Create or obtain a read-only token dedicated to downloading dependencies.
3. Declare the URL and repository name/ID in build configuration.
4. Configure credentials in Gradle User Home or Maven `settings.xml`, keeping secrets out of the project.
5. Run a build command to confirm dependencies download properly.
6. Test an under-privileged or expired token in an authorized test environment to observe authentication and authorization errors.
7. If using a pipeline, store the token in the secret store and expose it only to jobs requiring access.
8. Create a separate publish token for the test repository and verify write access using a non-critical artifact.
9. Inspect logs to confirm no tokens or passwords appear.
10. Revoke test tokens once no longer needed.

With Gradle, observe the differences between `repositories`, `pluginManagement.repositories`, and `publishing.repositories`. With Maven, inspect `<repositories>`, `<pluginRepositories>`, `<distributionManagement>`, and matching IDs in `<servers>`.

After practicing, verify you can answer:

- How do authentication and authorization differ?
- Why might dependency, plugin, and publish repositories need separate credentials?
- How does Gradle resolve credentials for a named repository?
- Why must Maven `<server><id>` match the repository or mirror ID?
- When should you use a read-only token vs. a publish token?
- Why should secrets never be exposed to pull request jobs from forks?
- What troubleshooting directions do 401, 403, 404, 407, and TLS errors suggest?
- How do content filtering and repository managers reduce dependency confusion risks?

## 17. Conclusion

Private repositories require authentication to identify users or jobs and authorization to govern read or write operations. Gradle configures dependency, plugin, and publishing repositories in separate areas; credentials can be supplied via Gradle properties or CI-managed environment variables. Maven declares URLs and repository IDs in the POM while mapping credentials via server entries in `settings.xml`; when mirrors are used, check the ID of the active mirror.

Store secrets outside the repository, enforce least privilege, separate read and write tokens, restrict which jobs receive secrets, use HTTPS with a valid trust store, and prevent credentials from appearing in logs or artifacts. When builds fail, identify which repository the request is hitting, check the URL/ID, token scopes, permissions, and TLS before changing configuration. This approach enables both developer machines and CI to access internal artifacts safely and consistently.
