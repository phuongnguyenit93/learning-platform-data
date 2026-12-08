# Controlling Repository Access and Protecting Authentication Credentials

Build tools need to access repositories to download dependencies, plugins, and sometimes to publish artifacts. Repositories can be public or internal, hosting release libraries, snapshots, experimental packages, or artifacts restricted to a specific project team. When a repository requires authentication, the build must supply appropriate credentials.

If access permissions are granted too broadly or credentials are stored in the wrong place, a build can become a channel that leaks organizational tokens, passwords, or publish rights. Users who only need to read dependencies do not necessarily need publish permissions; jobs running from external pull requests should not receive release credentials either. Therefore, repository access control must combine **least privilege**, **secure credential storage**, **just-in-time credential injection**, **log protection**, and **artifact source verification**.

This lesson focuses on Maven/Gradle repositories, authentication setups on developer machines and in CI, limiting read/write permissions, token lifecycles, protecting sensitive information, and common issues when builds access repositories.

## 1. What Access Permissions Does a Repository Have?

A package repository typically supports several distinct actions:

| Permission | Meaning | Examples of Users/Processes Needing It |
|---|---|---|
| Read/browse | View metadata and download artifacts | Developers, CI builds, consumer applications |
| Publish/write | Upload new packages and metadata | Release CI, authorized maintainers |
| Overwrite/delete | Replace or delete stored packages | Repository administrators or release managers in special procedures |
| Admin/configure | Create repositories, edit policies, users, and permissions | Repository administrators |
| Promote | Move packages between staging/release or change approval status | Release automation/authorized maintainers |

Not every repository uses these exact permission names. Nexus, Artifactory, GitHub Packages, GitLab Package Registry, and other services have their own role/permission models. When designing pipelines, map actual requirements onto the permissions provided by your platform.

### 1.1. Separate Read and Write Permissions

Most developers and validation jobs only need to read dependencies. Only trusted release jobs need write permission for release artifacts.

Example privilege separation:

```text
Developer laptop
  └── Read: internal dependencies
      No release publish permission by default

Pull request from fork
  └── Read: approved public/cache sources only
      No repository write token

Trusted CI verification
  └── Read: dependencies and plugins
      No release publish permission

Trusted release job
  └── Read: dependencies
      Write: designated release repository

Repository administrator
  └── Manage users, roles and repository policy
```

Separating permissions limits damage if a job, developer machine, or dependency is compromised. A read-only token cannot be used to alter release packages if the repository properly enforces permissions.

### 1.2. Access Permissions Must Bind to Specific Repositories

Avoid granting broad permissions like "all repositories, all packages, all operations" when only a subset of libraries is needed. Roles can be scoped for:

- Release repository groups.
- Snapshot repository groups.
- A team's or product's packages.
- A staging/test publishing environment.
- A proxy/cache repository used for downloading dependencies.

The more specific the permissions, the easier auditing and revocation become. Also account for permissions inherited from groups, projects, or organizations; a token might inherit broader rights than those directly assigned.

## 2. Distinguishing Dependency Read Credentials from Publish Credentials

A build typically has two distinct access flows:

1. **Dependency resolution:** Gradle/Maven sends requests to repositories to read metadata and download JARs/POMs/module metadata.
2. **Publication:** the build uploads JARs/WARs, POMs, Gradle Module Metadata, checksums, or attached files to a target repository.

The two flows can use different URLs and credentials. Never use an admin token merely to download a private dependency.

Example:

| Operation | Repository | Appropriate Credential |
|---|---|---|
| Download internal libraries | `internal-maven-read` | Read-only token |
| Download internal plugins | `internal-plugin-proxy` | Separate read-only token or scoped read access |
| Publish snapshots | `team-snapshots` | Snapshot write token |
| Publish releases | `company-releases` | Release token issued only to release jobs |
| Delete or modify repositories | Repository admin | Dedicated admin account, never used in routine builds |

Some organizations use the same endpoint for reads and writes while still issuing distinct tokens. Permissions are enforced server-side, not solely based on URLs in build scripts.

## 3. What Are Credentials and Which Types Must Be Protected?

Credentials are data proving identity or authorization. In build workflows, they can include:

- Usernames and passwords.
- Access tokens or personal access tokens.
- Deploy tokens/service account tokens.
- API keys.
- SSH private keys.
- Client certificates and private keys.
- Credentials for cloud identities or workload identities.
- Credentials for signing artifacts, images, or provenance.

These values must not be treated as ordinary configuration. If exposed, unauthorized parties can download internal packages, publish spoofed packages, delete artifacts, access registries, or abuse service account privileges.

### 3.1. Do Not Place Credentials in Source Code

Never write passwords/tokens directly inside `build.gradle`, `build.gradle.kts`, `pom.xml`, `settings.gradle`, committed `gradle.properties`, or startup scripts stored in the repository.

Unsafe example:

```groovy
repositories {
    maven {
        url = uri('https://repo.example.com/maven')
        credentials {
            username = 'build-user'
            password = 'secret-token-value'
        }
    }
}
```

Even in a private repository, anyone with read access to source or Git history can retrieve the credential. Removing the token in a new commit does not remove it from Git history, forks, clones, or archived logs.

Store only variable/property names in build scripts and supply actual values from a secure environment at build time.

### 3.2. Do Not Put Credentials in URLs

Avoid URLs such as:

```text
https://user:password@repo.example.com/maven/releases
```

Credentials can appear in logs, exceptions, process metadata, proxy logs, or shared configurations. Use Maven/Gradle's native authentication mechanisms or the platform's credential helper.

### 3.3. Do Not Pass Secrets via Command Line If Better Options Exist

Command-line arguments can be captured in shell history, process listings, or CI logs. Avoid:

```bash
mvn deploy -Drepo.password=secret-token-value
```

Prefer the CI secret store, protected environment variables, or a settings file generated in a temporary workspace with appropriate file permissions. Specific mechanisms depend on the runner and platform.

## 4. Maven: Declaring Dependency Read Repositories

Maven can declare repositories in `pom.xml`:

```xml
<repositories>
  <repository>
    <id>company-internal</id>
    <url>https://repo.example.com/maven/public</url>
  </repository>
</repositories>
```

`id` identifies the repository in Maven's configuration. `url` is the access endpoint. The snippet above only declares a dependency read source; it supplies no credentials and declares no publish target.

For plugins, there may be a separate `<pluginRepositories>` block. If the repository manager provides a group/virtual repository combining Maven Central and internal repos, prefer the organization-managed endpoint to apply centralized proxying, auditing, and policies.

## 5. Maven: Storing Credentials in `settings.xml`

Maven uses `settings.xml` for user- or environment-specific configuration, usually located at:

```text
Linux/macOS: ~/.m2/settings.xml
Windows:     %USERPROFILE%\.m2\settings.xml
```

Example for a repository whose `id` is `company-internal`:

```xml
<settings>
  <servers>
    <server>
      <id>company-internal</id>
      <username>${env.MAVEN_REPO_USER}</username>
      <password>${env.MAVEN_REPO_TOKEN}</password>
    </server>
  </servers>
</settings>
```

Maven matches `<server>`'s `id` against the `id` of the accessed repository. Thus, the two values must match exactly. Environment variables act as placeholders; supply them from a protected environment.

Do not commit personal `settings.xml` files if they contain credentials. If CI needs a custom settings file, generate it from the secret store inside the job and ensure it is never uploaded as an artifact.

### 5.1. Credentials for Deploy Repositories

In `pom.xml`, declare publish targets:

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

In `settings.xml`, configure matching credentials:

```xml
<settings>
  <servers>
    <server>
      <id>company-releases</id>
      <username>${env.RELEASE_REPO_USER}</username>
      <password>${env.RELEASE_REPO_TOKEN}</password>
    </server>
    <server>
      <id>company-snapshots</id>
      <username>${env.SNAPSHOT_REPO_USER}</username>
      <password>${env.SNAPSHOT_REPO_TOKEN}</password>
    </server>
  </servers>
</settings>
```

Separating the two server IDs allows issuing distinct tokens and permissions. Snapshot jobs do not need a release token when uploading only snapshots.

### 5.2. Mirrors and Credentials

Maven can configure mirrors in `settings.xml` to route repository requests through another endpoint:

```xml
<mirrors>
  <mirror>
    <id>company-mirror</id>
    <mirrorOf>*</mirrorOf>
    <url>https://repo.example.com/maven/group</url>
  </mirror>
</mirrors>
```

If the mirror requires authentication, credentials are usually declared under `<servers>` with the mirror's `id`. When troubleshooting 401/403 errors, inspect the effective repository after mirror resolution and the corresponding server ID, not just the `id` in the POM.

An overly broad `mirrorOf` can route plugin/dependency requests through an endpoint that does not support that artifact type. Configure mirrors to align with the organization's repository policies.

## 6. Maven: Password Encryption and Its Limitations

Maven supports password encryption in `settings.xml` via `settings-security.xml` and commands such as `mvn --encrypt-master-password`/`mvn --encrypt-password` in supported versions.

The goal of this mechanism is to avoid storing plaintext passwords in settings files. However, Maven password encryption does not replace a secret manager or filesystem access controls. Anyone able to read both the encrypted file and the corresponding master password can decrypt or use the credentials in that environment.

Principles:

- Keep `settings-security.xml` and the master password secure.
- Never commit personal settings/security files to the source repository.
- Protect file read permissions on developer machines and runners.
- Do not treat encrypted passwords in Maven settings as safe if both files are stored in the same public location.
- In CI, prefer injecting credentials from a secret store and generating temporary settings inside the job.

If using password encryption, follow documentation for the exact Maven version running; formats and workflows can differ across major versions.

## 7. Gradle: Declaring Credentials Without Putting Secrets in Build Scripts

Gradle can read project properties or environment variables to configure repositories.

Groovy DSL example:

```groovy
repositories {
    maven {
        name = 'companyInternal'
        url = uri('https://repo.example.com/maven/public')
        credentials {
            username = providers.gradleProperty('repoUser')
                .orElse(providers.environmentVariable('REPO_USER')).orNull
            password = providers.gradleProperty('repoPassword')
                .orElse(providers.environmentVariable('REPO_PASSWORD')).orNull
        }
    }
}
```

Kotlin DSL example:

```kotlin
repositories {
    maven {
        name = "companyInternal"
        url = uri("https://repo.example.com/maven/public")
        credentials {
            username = providers.gradleProperty("repoUser")
                .orElse(providers.environmentVariable("REPO_USER")).orNull
            password = providers.gradleProperty("repoPassword")
                .orElse(providers.environmentVariable("REPO_PASSWORD")).orNull
        }
    }
}
```

These property/environment variable names are examples. When using private repositories, credentials must be supplied before Gradle sends requests. Never put real values in build scripts.

### 7.1. Gradle Project Properties

Gradle can receive project properties from multiple sources, for example:

- `gradle.properties` in Gradle User Home.
- Project-level `gradle.properties`.
- Command line `-P`.
- Environment variables following the `ORG_GRADLE_PROJECT_<propertyName>` convention.

For personal secrets, a file in Gradle User Home is generally more appropriate than a committed project file:

```properties
# ~/.gradle/gradle.properties
repoUser=developer-read-user
repoPassword=token-value-from-secret-store
```

This file is an example location; protect OS user file permissions and never sync it to the repository. In CI, environment variables can be set:

```text
ORG_GRADLE_PROJECT_repoUser
ORG_GRADLE_PROJECT_repoPassword
```

Actual values must be configured as secrets in the CI platform. Never print them to logs.

### 7.2. Do Not Commit Secrets in `gradle.properties`

A project may have a `gradle.properties` file for non-sensitive settings such as memory options or build flags. Once a file contains passwords/tokens, it is no longer suitable to commit.

You should:

- Put credentials in `~/.gradle/gradle.properties` or CI secret injection.
- Use property names in build scripts, never real values.
- Ensure personal files are never added to Git.
- If a project uses a separate local file, add appropriate ignore rules and verify Git tracking.
- Never include Gradle User Home in shared artifacts or logs.

## 8. Gradle: Separating Dependency Read Repositories and Publish Repositories

Gradle uses two distinct configuration blocks:

- `repositories { ... }` to resolve dependencies.
- `publishing.repositories { ... }` to define where publications are uploaded.

Read repository example:

```kotlin
repositories {
    maven {
        name = "internalRead"
        url = uri("https://repo.example.com/maven/public")
        credentials {
            username = providers.gradleProperty("readRepoUser").orNull
            password = providers.gradleProperty("readRepoToken").orNull
        }
    }
    mavenCentral()
}
```

Publish repository example:

```kotlin
publishing {
    repositories {
        maven {
            name = "internalReleases"
            url = uri("https://repo.example.com/maven/releases")
            credentials {
                username = providers.gradleProperty("publishRepoUser").orNull
                password = providers.gradleProperty("publishRepoToken").orNull
            }
        }
    }
}
```

Using separate properties allows granting read and write permissions separately. Build/test jobs need only read credentials; only release jobs receive publish credentials.

## 9. Restricting Source Repositories to Reduce Dependency Confusion Risks

If Gradle/Maven searches dependencies across multiple uncontrolled repositories, a package with the same coordinates or a look-alike name may be fetched from an unintended source.

Measures:

- Use an internal repository manager to proxy public sources when organizational policy dictates.
- Restrict which groups/modules may be fetched from each repository.
- Do not arbitrarily add repositories inside individual subprojects.
- Govern repository declarations in `settings.gradle` or appropriate build conventions.
- Check dependency coordinates, versions, and resolved origins.
- Protect publish rights for internal packages so outsiders cannot claim the namespace.

### 9.1. Gradle Content Filtering

Gradle allows restricting the content a repository can provide:

```kotlin
repositories {
    maven {
        name = "companyInternal"
        url = uri("https://repo.example.com/maven/internal")
        content {
            includeGroup("com.example.internal")
            includeGroupByRegex("com\\.example\\.platform(\\..*)?")
        }
    }

    mavenCentral {
        content {
            excludeGroup("com.example.internal")
        }
    }
}
```

This example lets the internal repository serve the specified groups and excludes the internal group from Maven Central. Regexes must be tailored to real namespaces.

Content filters restrict resolution sources; they do not replace authentication, checksum verification, or dependency locking.

### 9.2. Centralized Repository Mode

In multi-project builds, dependency repositories can be managed in `settings.gradle`:

```kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven {
            name = "companyGroup"
            url = uri("https://repo.example.com/maven/group")
        }
        mavenCentral()
    }
}
```

This mode prevents projects from adding repositories outside the centralized configuration per chosen policy. It helps reviewers know where dependencies can come from.

## 10. TLS and Verifying Repository Servers

Credentials are only protected when transmitted over an appropriate channel. Private repositories should use HTTPS with valid certificates.

Do not:

- Use unencrypted HTTP to send passwords/tokens over the network.
- Disable certificate validation as a "quick fix" for TLS errors.
- Trust arbitrary certificates or add unknown CAs to truststores.
- Put tokens in URLs or query strings.

If a repository uses an internal CA, configure the truststore following the organization's IT/security process. Never disable TLS verification via a blanket workaround in build scripts.

TLS errors can stem from expired certificates, hostname mismatches, untrusted CAs, TLS inspection proxies, or differing JDK truststores. Capture the exact error and fix the trust chain in a managed environment.

## 11. CI: Supplying Credentials to the Right Job at the Right Time

CI platforms usually provide secret stores or masked variables. Credentials should be supplied only to the jobs that need them, with appropriate scopes and lifetimes.

A pipeline can be separated:

```text
Pull request job
  - build/test
  - no publish credential

Main branch verification job
  - build/test/scan
  - read-only repository credential

Release job after approval
  - download verified artifact
  - short-lived publish credential
  - publish/promote release
```

### 11.1. Never Provide Secrets to Pull Requests from Forks

Code in a pull request can modify build scripts, plugins, tests, or tasks. If a job running untrusted code has read access to secrets, that code can print or exfiltrate them.

This is especially dangerous when a workflow:

- Runs build scripts modified by contributors.
- Allows tasks/plugins to execute arbitrary shell commands.
- Grants tokens with publish/admin permissions.
- Uploads logs or artifacts containing credential config files.

For pull requests from forks, use jobs without secrets or with only permitted public read credentials. Grant write credentials only in release jobs running from trusted branches/tags/revisions and after required approvals.

### 11.2. Scoping by Job, Environment, and Branch

If CI supports environment protection, branch restrictions, or deployment approvals, use them to restrict when release credentials are issued.

Example policy:

- Dependency read tokens can be granted to internal build jobs.
- Snapshot tokens are granted only to snapshot publish jobs from permitted branches.
- Release tokens are granted only to reviewed tag/release jobs.
- Admin tokens are never granted to ordinary build pipelines.

Avoid storing credentials in global variables if the platform allows scoping by environment/job.

### 11.3. Prefer Short-Lived Tokens or Workload Identity

When supported by the platform, use short-lived job-scoped tokens or workload identity instead of long-lived personal access tokens. Short-lived tokens shrink the exploitation window if logs or runners are exposed.

If a long-lived token must be used:

- Choose minimal scope.
- Tie the token to a dedicated service account.
- Set an expiration and rotation schedule.
- Do not share tokens across unrelated pipelines.
- Maintain an emergency revocation procedure.

## 12. Protecting CI Logs, Build Scans, and Artifacts

A credential omitted from source code can still leak via logs or output files.

Common leak vectors:

- `--debug`/`-X` printing request headers or URLs.
- Scripts using `set -x` or PowerShell verbose output displaying environment variables.
- Build tasks printing entire repository configurations.
- Exceptions containing URLs with userinfo.
- `settings.xml` or `gradle.properties` files uploaded by mistake.
- Build Scans capturing environment variables or build properties.
- Docker layers retaining credential files deleted in a subsequent layer.

### 12.1. Masking Is Not an Absolute Security Boundary

CI masking helps hide registered values in logs. However, masking can fail if a secret is encoded, split, transformed, or printed in another format. Never rely on masking to allow untrusted code access to secrets.

The best principle is not providing secrets to jobs that do not need them, while avoiding printing full environments or configs.

### 12.2. Inspect Uploaded Files

Before uploading diagnostics/artifacts, confirm they do not contain:

- `settings.xml` with credentials.
- Personal `gradle.properties`.
- `.env` or token files.
- SSH private keys/client certificates.
- Docker configs or registry auth files.
- Logs that printed secrets.

Upload only files needed by downstream steps. Use a file allowlist rather than uploading the entire workspace unnecessarily.

## 13. Credential Rotation, Expiration, and Revocation

Credentials require a clear management lifecycle:

1. Create a token/service account for a specific purpose.
2. Assign minimal scope and permissions.
3. Store in a secret manager or protected credential store.
4. Provide to the right user/job at the right time.
5. Monitor usage and audit logs if supported by the platform.
6. Rotate on schedule or upon signs of exposure.
7. Revoke the old token after migrating to the new token.
8. Verify pipelines use the new credential and no longer rely on the old token.

If token exposure is suspected:

- Revoke or disable the token immediately via the repository/identity provider process.
- Create a replacement credential with minimal scope.
- Inspect audit logs for abnormal operations.
- Check for unauthorized published/modified/deleted packages.
- Check Git history, CI logs, artifacts, and archived config files.
- Clean up or replace affected artifacts per release policy.
- Update secret stores and pipelines.

Removing a token string from current files is not enough if the token remains active or exists in history/logs. The token must be revoked at the issuing provider.

## 14. Service Accounts and Machine Identities

Do not use personal developer accounts for publishing pipelines. Using service accounts or workload identities dedicated to CI helps:

- Separate human actions from automation.
- Assign permissions to a specific pipeline/repository.
- Audit which identity/job performed a publish.
- Rotate/disable credentials without disrupting personal accounts.
- Restrict permissions by branch, environment, or release workflow.

Service account names should describe their purpose, such as `ci-order-service-read` or `release-order-service-publish`. Avoid a single `admin-build` account holding administrative permissions across all repositories for every project.

If using cloud workload identity/OIDC, prefer federation with the CI provider to issue ephemeral tokens scoped by job claims instead of storing long-lived cloud secrets in CI variables.

## 15. Dependency Verification and Package Source Protection

Authentication verifies who may access a repository. It does not prove a downloaded artifact is the right artifact or has not been altered.

You can add:

- Dependency locking to control selected versions.
- Dependency verification/checksums to confirm artifact contents.
- Signature verification where supported by the ecosystem/package.
- Repository allowlists/content filters.
- SBOMs and vulnerability scans.
- Review workflows when adding new repositories or dependencies.
- Immutable release version policies.

With Gradle, dependency verification can be configured with verification metadata and checksums/signatures per project policy. With Maven, use checksums/signatures, repository policies, and appropriate verification plugins/tools.

Do not treat a read-only token as sufficient supply-chain protection. A misconfigured repository or spoofed dependency can still be downloaded using valid read credentials.

## 16. Do Not Use `mavenLocal()` or Personal Repositories as Default Release Sources

Maven local repository and Gradle `mavenLocal()` are handy in local development, but introduce machine-specific state. A developer can accidentally use an outdated locally installed JAR or one whose contents differ from the remote artifact at the same coordinates.

For CI/releases:

- Use centrally managed repositories.
- Do not depend on artifacts existing only in one person's local repository.
- Avoid placing `mavenLocal()` before release repositories in production builds unless there is an explicit reason.
- Verify origins and checksums of critical dependencies.
- Use immutable versions for releases.

To test a local library, use a consumer project and a temporary repository created specifically for testing rather than using it as a shared dependency source for release pipelines.

## 17. Authentication Errors and Troubleshooting

| Error | Possible Cause | Remediation |
|---|---|---|
| HTTP 401 Unauthorized | Missing, wrong, expired credential, or mismatched server ID | Check variable names, Maven server ID/Gradle properties, and token expiration |
| HTTP 403 Forbidden | Valid identity lacks permission for the operation | Check roles, repository scope, and read/write permissions |
| HTTP 404 when downloading private package | Wrong URL, package does not exist, or server hides access info | Check coordinates, repository path, and read permissions |
| Maven deploy reports authentication failure | `distributionManagement.id` does not match `<server><id>` | Match IDs across POM/settings and verify provided credentials |
| Gradle does not send credentials | Property/environment variable not read or repository uses wrong credentials type | Check property names and repository configuration |
| TLS handshake/certificate error | Mismatched CA/hostname/certificate/JDK truststore | Check certificate chain and truststore; do not disable validation |
| Developer can download, CI cannot | CI missing secret, mirror, or network access | Compare repository URLs, server identity, and network policy |
| Only publish fails | Token only has read permission or wrong release repository | Use publish token with proper scope and check server policies |
| Credential leaked in logs | Debug/trace output or script printing config | Revoke token, redact logs, and fix secret injection |
| Dependency comes from unexpected repository | Repository order/filter/mirror uncontrolled | Inspect dependency graph and content filtering |
| Token rejected after rotation | Pipeline still uses old secret or environment secret not updated | Check scope/expiry and update the exact secret binding |

### 17.1. Diagnosing Without Printing Secrets

You can check:

- Whether environment variables exist, printing only set/unset status.
- Whether the Maven server ID matches the repository/mirror ID.
- Whether Gradle property names are recognized, without printing values.
- Whether the token is unexpired and has needed scopes via the provider's UI/audit logs.
- Whether the repository URL and path are accurate.
- Whether the job runs in an authorized branch/environment.

Never run `env`, `printenv`, `set`, `Get-ChildItem Env:`, or dump full Gradle/Maven settings in CI logs if they may contain secrets.

## 18. Conceptual Example of a Secure Pipeline

A Java pipeline can be structured as:

```text
Pull request
  |
  +--> Build + unit tests
  |      - public dependency sources
  |      - no publish credential
  |
  +--> Optional private read dependency
         - read-only token if trusted policy permits

Trusted main branch
  |
  +--> Full verification
  |      - read-only repository token
  |      - no release write token
  |
  +--> Artifact inspection and smoke test

Approved release
  |
  +--> Download exact verified artifact
  +--> Verify checksum/provenance
  +--> Inject short-lived publish credential
  +--> Publish immutable release version
  +--> Record audit evidence
```

Separating build jobs and publish jobs shrinks the window in which write credentials exist. The publish job does not need to re-run all source code if it can receive the already built and verified artifact from the preceding job.

### 18.1. CI Should Avoid Passing Secrets to Steps That Do Not Need Them

If CI supports per-step secret declarations, bind secrets only to the step accessing the repository. Pure compile/test steps that do not need publish credentials should not receive them.

In multi-job workflows, scoping secrets by environment/release approval is generally better than global variables present in every job.

## 19. Repository Permission Design Checklist

When creating a repository or service account for a project, answer:

1. Which groups/packages does the build need to read?
2. Which repository are artifacts published to?
3. Who needs read permissions?
4. Which jobs need write permissions?
5. Do snapshots and releases need separation?
6. Is overwrite/delete permitted?
7. Is the token scoped by repository/package?
8. Does the token have expiration/rotation?
9. Can jobs from forks receive secrets?
10. Does the repository enforce TLS and audit logging?
11. Are content filters/mirror policies configured?
12. Are dependency verification/checksums/signatures enabled?
13. Could credentials appear in CI logs or artifacts?
14. Is there a revocation process upon suspected exposure?

Access permissions should be reviewed periodically. When a project changes owners, a pipeline is deleted, or a service account is retired, revoke associated credentials and roles.

## 20. Incident Procedure When a Credential Is Exposed

If a token/password is discovered in Git, logs, or artifacts:

1. Identify the credential type and issuing system.
2. Revoke/disable the credential at the repository or identity provider.
3. Inspect audit logs during the window when the credential may have been exposed.
4. Create a replacement credential with minimal scope and appropriate lifetime.
5. Update secret stores, CI environments, and necessary developer configs.
6. Confirm pipelines use the new credential without printing its value.
7. Delete or restrict access to logs/artifacts containing the secret per policy.
8. Address Git history/forks/caches if needed, without treating history rewriting as a substitute for revoking the credential.
9. Check whether packages/releases were published or modified without authorization.
10. Document the incident and preventive controls.

The top priority is disabling the exposed credential and auditing usage. Removing the string from source later only cleans up one copy; the old token can still be abused until revoked.

## 21. Principles to Remember

- Separate read, publish, delete, and admin permissions; grant least privilege to each user/job.
- Never place passwords/tokens in source code, URLs, command lines, or committed files.
- Maven uses `settings.xml` and `<server><id>` matching repository/mirror or `distributionManagement` IDs.
- Gradle reads credentials from project properties/environment variables/secret providers; never hard-code values.
- Use separate credentials for dependency reading and artifact publishing.
- Pull requests from forks must never receive publish credentials; only trusted release jobs hold write tokens.
- Prefer service accounts, short-lived tokens, or workload identities over long-lived personal credentials.
- Use HTTPS and valid truststores; never disable TLS validation to bypass errors.
- Protect logs, Build Scans, settings files, and CI artifacts; masking does not replace withholding secrets.
- Rotate and revoke credentials per lifecycle; when exposure is suspected, revoke first and clean source/logs afterward.
- Restrict repository sources via mirrors/content filters and enforce dependency verification.
- Inspect POM/Gradle metadata, dependency graphs, and audit logs when access issues occur.

Secure repository control starts with knowing exactly what a build must read, which job must write, and which credentials suffice for those actions. When permissions are scoped by repository and job, secrets are injected from protected stores, logs do not leak data, and tokens follow a clear lifecycle, builds can access internal packages without turning pipelines into credential storage or distribution vectors.
