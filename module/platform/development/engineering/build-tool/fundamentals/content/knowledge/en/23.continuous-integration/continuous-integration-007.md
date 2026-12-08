# Managing Environment Variables, Secrets, and Repository Access

Builds in CI often need to read dependencies from an organization's private Maven or Gradle repositories. Repositories may require usernames/passwords, access tokens, or workload identities. CI also needs configuration variables such as JDK, endpoints, profiles, and paths. If these values are mismanaged, builds can fail due to missing permissions, or worse, expose credentials in source code, logs, artifacts, or caches.

The core principle is separating **configuration**, **secrets**, and **access permissions**. Environment variables supply configuration to the build process. The CI secret store holds sensitive values and injects them when needed. Repository credentials determine who can read or publish artifacts. Each job should receive only the exact permissions and duration it needs.

## 1. What Are Environment Variables in a CI Build?

An environment variable is a name/value pair passed by a parent process to a child process upon launch. CI runners can set environment variables before invoking Gradle, Maven, shell scripts, or other tools.

Example on Linux/macOS:

```bash
export JAVA_TOOL_OPTIONS="-Xmx2g"
export APP_ENV="test"
./gradlew test
```

PowerShell example:

```powershell
$env:JAVA_TOOL_OPTIONS = "-Xmx2g"
$env:APP_ENV = "test"
.\gradlew.bat test
```

Gradle, Maven, and child processes can read these variables. They suit values that vary by runtime environment, such as:

- Environment name: `APP_ENV=test`.
- Cache or workspace paths.
- Internal repository URLs.
- Repository username.
- Short-lived access tokens.
- JVM configuration such as `JAVA_TOOL_OPTIONS`.

Not every environment variable is a secret. `APP_ENV` or `JAVA_HOME` are ordinary configuration; `PRIVATE_REPO_TOKEN` is an authentication credential that must be protected.

### Environment Variables Are Scoped to Processes

When CI sets a variable for a step, processes launched from that step can read the value. Actual scope depends on the platform:

- Some CI platforms allow declarations at workflow/pipeline, job, or step levels.
- Some CI platforms distinguish protected, masked, environment-scoped, or deployment-scoped variables.
- Variables exported in one shell typically do not persist to the next independent shell unless the platform saves and passes outputs explicitly.
- Child processes generally inherit the parent process's environment, so variables can propagate to the Gradle daemon, Maven plugins, test workers, or invoked scripts.

Therefore, supply variables at the narrowest possible scope: only the step needing a credential should receive that credential.

## 2. Distinguishing Ordinary Configuration from Secrets

Do not put every configuration setting into the secret store. Classify values before deciding where to store them.

| Value Type | Examples | Suitable Management Location |
|---|---|---|
| Public configuration | Profile name, test feature toggle | Config file or ordinary CI variable |
| Non-sensitive path/endpoint | Public repository URL | Build script or CI variable |
| Identity info | Service account username | Secret store or identity provider per policy |
| Credential | Password, access token, API key | Secret store, credential provider |
| Private key | Artifact signing key or deploy key | Secret manager/HSM/KMS or remote signing service |
| Short-lived token | OIDC/workload token | Dynamically issued per job, never stored long-term |

An internal repository URL might not be a secret, whereas the username/password used to access it is. Do not confuse "non-public" with "secret": internal endpoints can still appear in build config if policy allows, while credentials must be protected separately.

### Never Commit Secrets to the Repository

Never put tokens or passwords directly in:

- `build.gradle` or `build.gradle.kts`.
- `pom.xml`.
- `settings.gradle` or `settings.gradle.kts`.
- Committed `gradle.properties`.
- Committed `settings.xml`.
- `Dockerfile` or build scripts.
- `.env` files containing credentials.
- Test fixtures, logs, or documentation.

Once a secret has been committed, deleting that line in a later commit does not remove the secret from Git history, forks, clones, caches, or logs. You must revoke/rotate the exposed credential and remediate history according to organizational procedures.

## 3. How Does a CI Secret Store Work?

A secret store is where the CI platform holds sensitive values and lets workflows reference them at runtime. Examples include repository secrets, project/group variables, or an integrated secret manager.

Typical flow:

```text
Administrator stores credential in secret store
                 |
                 v
CI determines which jobs may receive the secret
                 |
                 v
Runner launches step with required scope
                 |
                 v
Secret is injected into environment or temp file
                 |
                 v
Gradle/Maven uses credential to read repository
                 |
                 v
Step finishes, credential leaves scope
```

A secret store avoids hardcoding credentials in source code. However, it does not protect secrets if a job is allowed to run untrusted code. A build script or test can read the environment and exfiltrate values if the process is granted secrets.

Therefore, grant secrets only to code and runners trusted by the organization, in the exact job, with least privilege.

### Masking Is Not a Security Boundary

CI platforms often attempt to mask secret values in logs. For example, a token might render as `***`. This is a helpful safeguard against accidental leaks, not an absolute guarantee.

Masking can fail to recognize:

- Encoded or transformed values.
- Substrings of a token printed individually.
- Secrets concatenated with other strings.
- Values written into artifact files.
- Secrets sent over the network or process outputs.
- Logs produced by tools outside CI's masking mechanism.

Never intentionally print secrets expecting CI to mask them. Never use masking as an excuse to grant credentials to untrusted jobs.

## 4. Rules for Protecting Secrets in Scripts and Logs

Never print secrets:

```bash
# Never do this
echo "$PRIVATE_REPO_TOKEN"

# Only check that the variable is set, without printing its value
if [ -z "$PRIVATE_REPO_TOKEN" ]; then
  echo "Missing repository token"
  exit 1
fi
```

PowerShell:

```powershell
if ([string]::IsNullOrWhiteSpace($env:PRIVATE_REPO_TOKEN)) {
    throw "Missing repository token"
}
Write-Output "Repository credential is configured"
```

Key principles:

- Never run `echo`, `Write-Host`, `printenv`, or `env` across the entire environment in jobs holding secrets.
- Avoid `set -x` or shell tracing when executing commands with credentials.
- Limit Gradle `--debug` and Maven `-X` in jobs with secrets; enable only when necessary and inspect logs before sharing.
- Never embed secrets into URLs like `https://user:token@repo.example.com`.
- Never pass tokens as command-line arguments when environment/file/credential-provider mechanisms exist; process lists or logs can expose arguments.
- Never put secrets into task names, test assertions, exception messages, or build scan tags.
- Never upload config files containing credentials as artifacts.
- Never store secrets in caches that other jobs or untrusted pull requests can restore.

### Checking Presence Without Printing Values

In CI, simply confirm the variable exists:

```bash
test -n "$PRIVATE_REPO_USER"
test -n "$PRIVATE_REPO_TOKEN"
echo "Repository credentials are available"
```

If you need to verify token validity, call the authentication endpoint or access a required artifact and print only success/failure status. Never print response bodies if they may contain sensitive details.

## 5. Repository Permissions Should Be Split by Purpose

Not every build job needs the same permissions.

| Task | Typically Needed Permissions |
|---|---|
| Resolve dependencies from public repositories | No separate credentials needed |
| Read private packages | Read/download packages |
| Read internal plugins | Read package/plugin repository |
| Publish snapshots | Write/publish to snapshot repository |
| Publish releases | Write/publish to release repository, usually gated by approval |
| Deploy artifacts | Deployment permissions to target environment |
| Sign artifacts | Permission to use signing keys or signing service |

Separate read credentials from write credentials. A job running only unit tests typically needs only private dependency read access. It does not need permission to publish releases or deploy to production.

### Least Privilege

Least privilege means:

- Tokens read only the specific repository or package namespace needed.
- Do not grant package-delete rights if a job only downloads dependencies.
- Never grant publish rights to all pull requests.
- Credentials have short lifetimes and narrow scopes.
- Separate credentials across development, staging, and production environments.
- Use dedicated CI service identities instead of personal accounts.
- Revoke permissions when a job, project, or owner no longer needs them.

If a repository supports package-scoped read-only tokens, use those for compile/test jobs. If only broader tokens exist, restrict jobs and grant durations, and evaluate the risk of excess permissions.

## 6. Reading Dependencies and Publishing Artifacts Are Separate Concerns

A pipeline might contain these jobs:

```text
Pull request validation
  |
  +--> Resolve private dependencies (read-only)
  +--> Compile and test
  +--> No publish/deploy credential

Main branch build
  |
  +--> Resolve dependencies (read-only)
  +--> Compile and test
  +--> Package artifact

Release job
  |
  +--> Verify release candidate
  +--> Publish artifact (write permission)
  +--> Sign/deploy (separate permission)
```

Do not grant one all-powerful token to the entire pipeline simply because the publish step needs it. Place write credentials in a dedicated publish job, after branch, tag, approval, and test conditions are met.

Separating jobs reduces how many processes can read write credentials. If a test job executes pull request code, that job must not have publish or deploy permissions.

## 7. Accessing Private Maven Repositories in Gradle

Gradle supports credentials in Maven repository declarations. Repository URLs and credentials should be separated.

Groovy DSL example:

```groovy
repositories {
    maven {
        name = 'companyReleases'
        url = uri('https://repo.example.com/maven/releases')

        credentials {
            username = providers.environmentVariable('PRIVATE_REPO_USER').getOrElse('')
            password = providers.environmentVariable('PRIVATE_REPO_TOKEN').getOrElse('')
        }
    }
}
```

In this example:

- The repository URL is declared in build config.
- Username and token are read from the environment.
- Tokens are absent from source code.
- CI supplies variables to jobs that need to read the repository.

Variable names are illustrative. Follow your project's naming conventions.

### Validating Required Variables

`getOrElse` with an empty string lets the build script configure when variables are absent, yet the private repository may fail later with confusing authentication errors. For jobs needing private dependencies, validate variables upfront or use mandatory providers so errors surface clearly.

Provider reading example:

```groovy
def repoUser = providers.environmentVariable('PRIVATE_REPO_USER')
def repoToken = providers.environmentVariable('PRIVATE_REPO_TOKEN')

repositories {
    maven {
        name = 'companyReleases'
        url = uri('https://repo.example.com/maven/releases')
        credentials {
            username = repoUser.getOrElse('')
            password = repoToken.getOrElse('')
        }
    }
}
```

This snippet still needs pairing with a CI job variable check. Never print values for debugging.

### Passing Gradle Project Properties via Environment

Gradle supports mapping environment variables prefixed with `ORG_GRADLE_PROJECT_` to project properties. Example:

```bash
export ORG_GRADLE_PROJECT_repoUser="ci-reader"
export ORG_GRADLE_PROJECT_repoPassword="$PRIVATE_REPO_TOKEN"
./gradlew test
```

The build script can read properties via providers:

```groovy
def repoUser = providers.gradleProperty('repoUser')
def repoPassword = providers.gradleProperty('repoPassword')
```

This is useful when convention plugins or build logic standardize reading Gradle properties. Never put real tokens in repository `gradle.properties`. If using `~/.gradle/gradle.properties` on personal machines, protect file permissions and exclude it from shared CI caches/artifacts.

## 8. Private Maven Repositories: Credentials Live in settings.xml

Maven separates repository metadata in POMs from authentication credentials in `settings.xml`.

POMs can declare repositories without passwords:

```xml
<repositories>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.com/maven/releases</url>
    </repository>
</repositories>
```

In `settings.xml`, declare a server with the matching ID:

```xml
<settings>
    <servers>
        <server>
            <id>company-releases</id>
            <username>${env.PRIVATE_REPO_USER}</username>
            <password>${env.PRIVATE_REPO_TOKEN}</password>
        </server>
    </servers>
</settings>
```

Maven matches server entries by `id`. If a repository in the POM has ID `company-releases` while the server in settings uses a different ID, Maven will fail to locate the corresponding credentials.

### Location of settings.xml

Maven typically reads user settings from:

```text
~/.m2/settings.xml
```

You can specify a custom settings file using `-s`:

```bash
mvn -s "$RUNNER_TEMP/settings.xml" verify
```

This path is an example for Unix CI environments. On Windows runners, use the corresponding temporary directory variable. The settings file can be generated by a CI setup step or mounted from a secret store. Never commit files containing credentials to the repository or upload them as artifacts.

### Distinguishing Repository and Server IDs

- `repository` `id` identifies the repository in the POM.
- `server` `id` in settings links credentials to the corresponding repository or server.
- `url` specifies the endpoint.
- Username/password authenticates access.

Consistent IDs keep configuration easy to verify and prevent `401 Unauthorized` errors caused by unmatched credentials.

## 9. Never Put Credentials in POMs or URLs

Never write:

```xml
<repository>
    <id>company</id>
    <url>https://user:token@repo.example.com/maven/releases</url>
</repository>
```

URLs can appear in logs, effective POMs, error messages, process outputs, or build artifacts. Credentials in URLs are also hard to rotate and easily copied elsewhere.

Nor should passwords be written directly in committed POMs or settings files. Instead, have `settings.xml` reference environment variables or use a platform-supported credential provider.

Maven can encrypt passwords in settings using a master password mechanism, yet local encryption does not replace a secret manager and does not make committed settings files safe. For CI builds, inject credentials from the secret store at runtime.

## 10. Supplying Environment Variables in GitHub Actions

GitHub Actions supports repository, organization, and environment secrets. Secrets can be passed to `env` at the job or step level.

Example step needing only read access to private dependencies:

```yaml
jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Compile and test
        run: ./gradlew test
        env:
          PRIVATE_REPO_USER: ${{ secrets.PRIVATE_REPO_USER }}
          PRIVATE_REPO_TOKEN: ${{ secrets.PRIVATE_REPO_READ_TOKEN }}
```

This illustrates passing secrets to a step. In real workflows, scope secrets as narrowly as possible. If other steps do not need the token, do not declare it at the job or workflow level.

### Secret Scope and Protected Environments

GitHub Environments can enforce required reviewers, branch/tag deployment rules, and environment-specific secrets. For release jobs, require approvals before supplying publish or deploy credentials.

### Never Grant Secrets to Code from Untrusted Forks

Pull requests from forks can contain modified build scripts, tests, or plugin code. If a workflow exposes secrets to processes running that code, the code can read and exfiltrate those secrets.

Normally, secrets are withheld from `pull_request` workflows triggered from forks. Never bypass this restriction by switching to `pull_request_target` and then checking out and executing untrusted pull request code with secrets or write tokens.

A safer model:

- Untrusted pull request workflows run only steps requiring no secrets.
- Jobs needing private package reads run only in trusted code and runner contexts, with read-only permissions.
- Publish/deploy jobs run only on protected branches/tags and after policy-required approvals.
- If a fork using private dependencies must be tested, design a dedicated approval workflow; never run untrusted code in a job holding secrets.

## 11. Supplying Variables in GitLab CI/CD

GitLab supports CI/CD variables at multiple scopes, such as project, group, and instance. Variables can be configured as Masked, Protected, and Environment-scoped depending on variable type and GitLab version.

Example `.gitlab-ci.yml`:

```yaml
verify:
  image: gradle:8.10.2-jdk21
  script:
    - ./gradlew test
```

Credentials should not be written directly in YAML. Configure them in GitLab's CI/CD Variables settings so jobs receive variables according to scope and policy.

You can check variable presence without printing values:

```yaml
verify-private:
  script:
    - test -n "$PRIVATE_REPO_USER"
    - test -n "$PRIVATE_REPO_TOKEN"
    - ./gradlew test
```

Masked helps prevent exposure in logs. Protected restricts variables to protected branches/tags per project settings. Environment scope ensures variables are injected only into matching environments.

Carefully audit runner permissions and pipelines from forks/merge requests. Runners with broad internal network access or secrets can be abused if they execute untrusted code.

## 12. Using Secret Files When Tools Require Credential Files

Some tools require a configuration file rather than environment variables. For instance, Maven reads `settings.xml`; a signing tool may need a key file or provider config.

In such cases:

- Create the file in the runner's temporary directory.
- Restrict file read permissions to the user running the job.
- Never place the file in a workspace directory uploaded as an artifact.
- Never print file contents.
- Never cache the file alongside dependency caches.
- Delete the file after use if the platform does not automatically destroy the workspace.
- Never bake secret files into Docker image layers.

Linux example:

```bash
umask 077
mkdir -p "$RUNNER_TEMP"
# CI setup step creates settings.xml in the temp path from the secret store.
mvn -s "$RUNNER_TEMP/settings.xml" verify
rm -f "$RUNNER_TEMP/settings.xml"
```

This example illustrates the file lifecycle. Creating the file must use the CI platform's safe secret injection mechanism, avoiding unsafe string interpolation or printing secrets in shell traces.

On Windows, use the runner's temp directory and appropriate ACLs; delete the file with the appropriate command once the job completes.

## 13. Secrets Can Leak via Child Processes

When CI launches Gradle or Maven with an environment containing tokens, the build process and child processes inherit that environment. This includes:

- Gradle daemon.
- Compiler or test workers.
- Annotation processors.
- Maven plugins.
- Shell scripts and external tools.
- Test code.

A malicious plugin or test can read environment variables and send them externally. Thus, scoping a secret to one step still carries risk if that step executes untrusted code.

Reduce risk by:

- Granting secrets only to jobs that truly need them.
- Using read-only tokens.
- Never running untrusted PR code in jobs holding secrets.
- Separating private dependency resolution from tests if architecture permits and safety holds.
- Using isolated, ephemeral runners and never reusing workspaces containing credentials.
- Revoking tokens once no longer needed.
- Restricting runner network egress if supported by policy.

No way of setting environment variables makes secrets invisible to processes granted access to them. Code execution privileges and secret access must be evaluated together.

## 14. Short-Lived Tokens and OIDC/Workload Identity

Long-lived credentials can leak and remain usable for extended periods. When supported by the system, prefer short-lived tokens issued per job.

Workload identity model:

```text
CI job starts
     |
     v
CI issues identity token with restricted audience/subject
     |
     v
Cloud or repository identity provider verifies token
     |
     v
Issues short-lived credential with specified permissions
     |
     v
Gradle/Maven reads private packages
     |
     v
Token expires after job or TTL
```

OIDC lets CI prove workflow identity to clouds or federation-supporting services without storing long-lived cloud secrets in CI. Providers typically verify claims such as repository, branch, environment, workflow, or audience.

Configure strict trust policies:

- Accept only the exact issuer.
- Restrict audience.
- Restrict repository/project.
- Restrict branch/tag/environment.
- Restrict assumable service accounts and roles.
- Grant package read permissions if only downloading dependencies.
- Use the shortest TTL that satisfies the workload.

Not every Maven repository supports OIDC directly. An identity broker, cloud artifact registry, or credential helper may be needed to exchange workload identity for a short-lived token.

## 15. Private Repository Credentials on Developer Machines

Personal machines also need access to private repositories, yet personal credentials must never be shared in source code or team-shared files.

Options:

- Sign in via SSO or an organization credential helper.
- Use expiring personal read-only tokens if policy allows.
- Store credentials in user-level Gradle properties or Maven settings.
- Use environment variables in the terminal for the needed session.
- Use the OS or organization secret management tool.

Example user-level Gradle properties:

```properties
repoUser=developer-account
repoPassword=token-from-secure-store
```

This file typically lives in Gradle User Home, such as `~/.gradle/gradle.properties`, outside the repository. Protect it with OS file permissions and never include it in shared caches/artifacts.

Example Maven user settings:

```text
~/.m2/settings.xml
```

Never send this file over chat, pull requests, or commits. When requesting help with authentication errors, share only repository IDs, redacted error messages, and variable names (not values).

## 16. Managing Read and Write Permissions by Repository

Design permissions according to repository type:

| Repository | Read Job | Write Job |
|---|---|---|
| Public dependency proxy | May need no secret | Not needed |
| Internal release dependencies | Read-only token | Not needed in verify jobs |
| Internal snapshots | Read-only token | Dedicated snapshot publisher |
| Release repository | Read-only in consumer builds | Protected release publisher |
| Container registry | Pull permission | Push permission solely for image build/publish |
| Signing service | Not needed for compile/test | Release signing job only |
| Deployment environment | Not needed for build validation | Dedicated deploy job |

A single token carrying read/write/delete across all repositories amplifies blast radius if exposed. Split tokens by function and repository namespace.

### Never Use Personal Credentials as Long-Term CI Credentials

Personal accounts can be locked, change roles, or leave the organization. Service accounts or workload identities with clear ownership and scoped permissions are far better suited for pipelines.

If a personal token must be used temporarily, enforce a short expiration, clear owner, minimal permissions, and a replacement plan.

## 17. Credential Rotation and Revocation

Secrets need a lifecycle:

1. Create credentials with least privilege.
2. Store in the secret store.
3. Grant to required jobs.
4. Monitor usage and expiration.
5. Rotate before expiration or on schedule.
6. Update secret store and confirm pipelines work.
7. Revoke old credentials.
8. Investigate if exposure is suspected.

If token exposure is suspected:

- Revoke the token or disable the credential immediately per incident procedures.
- Create a new token with minimal scope.
- Update the secret store.
- Inspect audit logs of the repository and package registry.
- Check which jobs/artifacts/logs/caches might have contained the token.
- Delete or restrict access to exposed copies per procedure.
- Verify the old token no longer works.

Simply deleting a secret from CI variables does not revoke the token on the repository side. Revoke it at the token-issuing system.

## 18. Be Careful with CI Caches and Artifacts

Caches are often shared across runs to speed up builds. However, caches can hold more data than expected if the entire user home or workspace is persisted.

Avoid caching:

- `~/.m2/settings.xml` containing credentials.
- `~/.gradle/gradle.properties` containing tokens.
- Sensitive `.env` files.
- Private key files.
- Temporary files created by secret injection.
- Debug logs that may contain requests or authentication headers.

Prefer caching only required dependency/artifact directories and explicitly excluding credential config files. Carefully inspect globs/paths in artifact upload steps; broad patterns like `**/*` can accidentally bundle secret files into artifacts.

Do not upload the entire Gradle user home or Maven local repository without auditing contents and access permissions. Treat caches as data restorable by other jobs, so include only what is safe to share.

## 19. Repository Credentials in Docker Builds

When building Java inside Docker, never pass secrets via `ARG` or `ENV` that bake them into image layers.

Avoid:

```dockerfile
ARG REPO_TOKEN
ENV REPO_TOKEN=$REPO_TOKEN
RUN ./gradlew build
```

Build arguments and environment variables in images can appear in image metadata/layers or persist unintentionally.

If using Docker BuildKit, secret mounts let you supply a secret temporarily to a build step without writing it to image layers:

```dockerfile
# syntax=docker/dockerfile:1.7
FROM gradle:8.10.2-jdk21 AS build
WORKDIR /workspace
COPY . .
RUN --mount=type=secret,id=repo_token \
    PRIVATE_REPO_TOKEN="$(cat /run/secrets/repo_token)" \
    ./gradlew build
```

This is a conceptual example. Pass secrets via the appropriate BuildKit flag from CI and ensure the build command prints no values. Secret mounts exist only for the specified step; never write tokens into output files or caches. For Docker builds without BuildKit, use the platform's appropriate secret mechanism instead of embedding credentials into images.

## 20. Distinguishing Secrets, Variables, and Artifacts in CI

| Concept | Examples | Should It Be Stored in Git? |
|---|---|---|
| Non-sensitive CI variable | `APP_ENV=test` | Possible, if stable configuration |
| Secret variable | `PRIVATE_REPO_TOKEN` | No |
| Secret file | `settings.xml`, signing config | No |
| Build artifact | JAR, test reports | Per artifact policy |
| Cache | Dependency cache, task output cache | Per cache policy |
| Build metadata | Commit SHA, JDK version, build number | Usually safe to store |
| Credential audit record | Token ID, actor, issuance time | Store in audit system, never store token value |

An artifact might contain internal details without necessarily being a secret. Conversely, a seemingly harmless log file might contain a token. Classify data inside before sharing.

## 21. Common Repository Authentication Errors

### HTTP 401 Unauthorized

Possible causes:

- Missing username/token.
- Expired or revoked token.
- Maven server ID does not match repository ID.
- Secret variable not granted to current branch/job.
- Wrong token type or wrong audience.
- Gradle/Maven not reading credentials from the expected variable name.

Verify variable presence without printing values, confirm token scope and permissions, then inspect repository/server IDs.

### HTTP 403 Forbidden

Credentials may be valid yet lack permission to read the package/repository. Check token scopes, project/package access, and repository policies.

### HTTP 404 Not Found

Coordinates or URL may be wrong, the repository lacks the artifact, or the repository intentionally returns 404 when the caller lacks permission. Check group/artifact/version, repository endpoint, and read permissions.

### Build Runs Locally Yet Fails in CI

Common causes:

- Local `settings.xml` or Gradle properties hold credentials absent in CI.
- CI secrets apply only to protected branches.
- Jobs triggered from forks do not receive secrets.
- Variable names differ in casing.
- CI uses a different Maven/Gradle user home.
- Runner lacks network/repository access.
- Certificates or proxies differ from the local environment.

Never copy personal credentials into source code to make CI pass. Configure the secret store or service identity properly.

## 22. Debugging Authentication Without Exposing Secrets

A safe workflow:

1. Check that variable names are configured and present in the step.
2. Confirm the job/branch/environment is authorized to receive the secret.
3. Verify the repository URL and matching ID.
4. Confirm the token is active and scoped for package reads.
5. Check that the runner reaches the endpoint over HTTPS.
6. Use normal log levels to view HTTP status codes and rejected modules.
7. Enable debug logging only in a controlled environment after understanding what logs may capture.
8. Redact data before sharing logs.

Never ask others to send tokens for diagnostics. Sufficient troubleshooting info usually consists of variable names, token type, repository ID, status codes, and error messages stripped of URL queries or sensitive data.

## 23. GitHub Actions Example: Reading Private Packages, Separate Publishing

A pipeline should separate verification and publishing jobs. Verification jobs need only dependency read permissions; publish jobs receive write credentials only after branch/tag and approval checks pass.

Structural example:

```yaml
name: Java build

on:
  pull_request:
  push:
    branches: [main]

jobs:
  verify-pr:
    if: github.event_name == 'pull_request'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Test without repository secret
        run: ./gradlew test

  verify-main:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Test with read-only package access
        run: ./gradlew test
        env:
          PRIVATE_REPO_USER: ${{ secrets.PRIVATE_REPO_USER }}
          PRIVATE_REPO_TOKEN: ${{ secrets.PRIVATE_REPO_READ_TOKEN }}
```

This example intentionally runs pull requests in a job without secrets; the job using a read-only token runs only on pushes to `main`. In real projects, a separate workflow for release tags may be needed, placed in a protected environment requiring approvals before granting publish permissions. Adjust triggers, approvals, permissions, and branch conditions per actual policy. Never check out and execute untrusted fork code in jobs holding secrets.

## 24. Example Maven Settings Generated in CI

CI can supply `PRIVATE_REPO_USER` and `PRIVATE_REPO_TOKEN`. A temporary settings file references the environment:

```xml
<settings>
    <servers>
        <server>
            <id>company-releases</id>
            <username>${env.PRIVATE_REPO_USER}</username>
            <password>${env.PRIVATE_REPO_TOKEN}</password>
        </server>
    </servers>
</settings>
```

Then invoke:

```bash
mvn -s "$RUNNER_TEMP/settings.xml" -B -ntp verify
```

Do not upload `settings.xml`. If the job uses multiple repositories, each server ID must match its corresponding repository ID. If generating the settings file from a template, control escaping and never print the file to logs.

## 25. Never Put Credentials in Build Scans or Test Reports

Build Scans, test reports, and build logs may be shared with a wider audience than the secret store. Before publishing or uploading, verify:

- Build scan custom values/tags do not contain tokens or sensitive usernames.
- Test failures do not print request headers or configs.
- Maven debug logs do not contain URL queries or server configurations.
- Gradle debug logs do not print requests or environments.
- Reports do not save real request/response fixtures.
- Artifacts do not contain `settings.xml`, `.env`, or key files.

Never attach secrets to build scan tags or custom values. Use non-sensitive IDs like commit SHA, job number, or environment name.

## 26. Repository Access and Runner Networking

Valid credentials are still not enough if the runner lacks a network path to the repository.

Check:

- DNS resolution.
- HTTPS/TLS certificate chain.
- Proxy configuration.
- Firewall and egress rules.
- Repository allowlist.
- Runner network segment.
- Repository availability.
- Authentication gateway or SSO policy.

Never disable TLS certificate validation to solve connection errors. If the environment uses internal certificates, install the proper trust chain into the runner/JDK per administrative guidelines.

Runners with broad internal network access also need protection. If executing untrusted code, attackers may probe internal services even without secrets. Isolating runners and restricting network egress reduces blast radius.

## 27. Safe Credential Operations Workflow

A workflow for private repositories:

1. Create a dedicated CI service identity or workload identity.
2. Grant read-only permissions scoped to the exact repository/package namespace.
3. Store credentials in the secret store or configure federation.
4. Pass credentials solely to jobs needing private dependency resolution.
5. Configure Gradle/Maven to read credentials from the environment or a temporary settings file.
6. Never print, cache, upload, or commit files holding credentials.
7. Separate publish/deploy jobs with distinct write permissions.
8. Restrict which branches/tags/environments can receive credentials.
9. Monitor expiration and audit logs.
10. Rotate/revoke when no longer needed or if exposure is suspected.
11. Confirm builds keep working after rotation.
12. Periodically audit permissions and remove unused tokens.

## 28. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Putting a token in an environment variable makes it automatically safe | Child processes can read the environment; grant only to trusted code and jobs. |
| CI masking guarantees secrets cannot leak | Masking only mitigates accidental log leaks; it cannot stop code from exfiltrating secrets. |
| A read token can be used for publishing | Read and write permissions should be separated. |
| A private repository URL is enough to authenticate | URLs locate endpoints; credentials and permissions govern access. |
| Maven server IDs can differ arbitrarily from repository IDs | Server IDs must match repository IDs so Maven links credentials. |
| Gradle/Maven should hold passwords in build files | Build files only reference variables or providers; secrets come from outside. |
| Secret absent from logs means it cannot be stolen | Code running in the job can read the secret and send it over the network or via artifacts. |
| Secrets can be given to fork PRs if CI masks logs | Untrusted PR code can still read and exfiltrate secrets. |
| Deleting a token from CI variables revokes the token | It must be revoked at the repository/identity provider. |
| Caching the entire user home is always safe | User home may contain settings, properties, or credential files. |
| Using a long-lived personal token for CI is most convenient | Service identities or workload identities provide clearer ownership and scope. |

## 29. Checklist Before Enabling Private Repositories in CI

- Repository URL uses HTTPS and points to the right endpoint.
- Repository ID and Maven server ID match.
- Gradle/Maven reads credentials from outside source code.
- Secrets are stored in the secret store or issued via an identity provider.
- Tokens have read-only access scoped to needed packages.
- Credentials are granted only to jobs that need them.
- Pull requests from forks do not receive secrets.
- Jobs running untrusted code lack publish/deploy permissions.
- No `echo`, `printenv`, shell tracing, or debug logs leak secrets.
- Credentials do not appear in URLs, POMs, build scripts, or Docker layers.
- Temporary settings/credential files are neither uploaded nor cached.
- Runners have proper network access and trusted certificates.
- A rotation/revocation procedure and responsible owner exist.
- CI artifacts/caches contain no sensitive files.
- Shared logs have been reviewed and redacted.

## 30. Checklist for Repository Access Failures

When a build returns 401, 403, or artifact-not-found:

1. Is the job authorized to receive the secret?
2. Are environment variable names spelled accurately?
3. Are variables present in the exact step, verified without printing values?
4. Is the token still valid and scoped to the right audience?
5. Does the token have read rights to the exact package/repository?
6. Are Gradle repository credentials reading from the right provider?
7. Does the Maven server ID match the repository ID?
8. Are URL, group, artifact, and version correct?
9. Can the runner reach the host and verify TLS certificates?
10. Are proxies/firewalls or repository policies blocking traffic?
11. Is a local cache masking new errors or serving stale results?
12. Do logs/artifacts accidentally contain credentials?

## 31. Practical Application Principles

Environment variables pass configuration to build processes; secret stores protect sensitive values when supplied to CI; repository permissions dictate which jobs may read or publish which artifacts. These three parts must be designed together.

With Gradle, declare repositories and read credentials via providers/environment variables. With Maven, let POMs describe repositories while keeping credentials in user settings or a temporary settings file matched by server ID. In CI, use read-only credentials for verification jobs, separate write permissions for publishing, restrict secrets by branch/environment, and never grant secrets to untrusted code.

Masking, caching, and temporary files are strictly supporting layers. Real protection comes from least privilege, runner/job isolation, code trust, short-lived credentials, rotation, and keeping secrets out of source code, logs, caches, and artifacts. When these principles are applied consistently, builds can access private repositories while maintaining control and traceability.
