# Managing Secrets Without Putting Them in Source or Logs in Gradle

## 1. Goal and Problem to Solve

A Gradle project may need a username/password to download libraries from a private Maven repository, a token to publish artifacts, a signing key for releases, or credentials to run deployment tasks. A **secret** is sensitive data that must be protected, such as a password, access token, API key, private key, or passphrase.

Core principle: **source code describes where to obtain a secret, while only an authorized environment supplies the actual value**. Never write secret values in `build.gradle`, `build.gradle.kts`, `settings.gradle(.kts)`, committed configuration files, test fixtures, or documentation. Also never print values to the terminal, CI logs, reports, artifacts, or build metadata.

Protecting secrets requires examining the entire pipeline:

~~~text
Developer / CI secret store
      |
      v
Gradle User Home / environment variables
      |
      v
Gradle Provider API / repository credentials API
      |
      v
Repository authentication / publishing / signing
      |
      +--> log, cache, report, artifact: MUST NOT contain secret
~~~

A secret kept out of Git can still leak if a task uses `println`, an HTTP client logs request headers, a CI command enables shell tracing, or a plugin writes values into outputs. Therefore you must understand **where secrets are stored**, **how they are supplied**, **how they are consumed**, and **what gets emitted**.

## 2. What Can and Cannot Be Placed in Source

| Data | Safe to Commit? | Reason |
| --- | --- | --- |
| Plugin IDs, Gradle Wrapper version, dependency coordinates | Yes | Information needed for reproducible builds |
| Repository names and URLs without credentials | Usually yes | Configuration data, provided URLs contain no secrets |
| Property names like `internalRepoUsername` | Yes | Reference keys only, not values |
| Internal usernames | Follow organizational policy | May reveal account/identity information |
| Passwords, tokens, private keys, passphrases | No | Can grant unauthorized access if exposed |
| Project `gradle.properties` with only non-secret settings | Yes | Supports shared configuration |
| `GRADLE_USER_HOME/gradle.properties` containing personal credentials | No | User-specific configuration, kept outside Git |
| `.env` files containing secrets | No | Easily committed/copied by mistake, and Gradle does not auto-read `.env` |
| Logs containing `Authorization` headers or tokens in URLs | No | Records are stored, shared, or uploaded |

Do not place tokens in repository URLs using `username:password` format, query parameters, or request details printed on errors. Do not pass secrets directly as values of `-Ppassword=...` or `-Dtoken=...`, because shell history, process listings, and CI logs can record the full command line.

## 3. Gradle User Home Structure and `gradle.properties`

Gradle commonly uses two identically named files with different scopes:

~~~text
my-project/
├── build.gradle.kts
├── settings.gradle.kts
├── gradle.properties                 # Project configuration; commit non-secret values only
├── gradlew
├── gradlew.bat
└── gradle/wrapper/...

<GRADLE_USER_HOME>/
├── gradle.properties                 # Private user configuration; may hold credentials
├── caches/
├── daemon/
└── wrapper/dists/
~~~

Default Gradle User Home is usually `$HOME/.gradle` on Linux/macOS and the `.gradle` directory inside the Windows user profile. Its location can be changed via the `GRADLE_USER_HOME` environment variable or the `--gradle-user-home` CLI option. **`project/.gradle` is project-local state/cache, not `GRADLE_USER_HOME`.**

On a developer machine, `GRADLE_USER_HOME/gradle.properties` is a sensible place to configure Gradle-property secrets. Gradle reads this file without needing a copy inside the project; because it resides outside the working tree, you avoid accidentally committing it with source code.

When using this file:

1. Create or manage the file with approved tools, granting read permissions only to the necessary account/process.
2. Set properties under the **names** expected by the build; retrieve **values** from your actual secret provisioning system. Never paste values into issues, public chats, READMEs, or screenshots.
3. Do not use cloud sync, artifact uploads, or copying the entire `GRADLE_USER_HOME` folder as a way to distribute credentials.
4. Separate accounts and permissions by need: an account that only downloads dependencies does not need publish permissions.
5. When rotating or revoking a token, update the issuing service and purge old copies across affected environments.

Among `gradle.properties` files, user-level in Gradle User Home takes precedence over project-level and installation-level. However, Gradle also accepts project properties from CLI, system properties, and environment variables; do not rely on key collisions to implicitly "override" secrets. Defining one clear configuration source per environment is far easier to control.

## 4. Using Gradle's Credentials API for Maven Repositories

Gradle provides an API to declare a repository's **credential type**. With `PasswordCredentials`, Gradle automatically looks up username/password from project properties matching the repository's identity. This avoids fetching the password manually in script code just to assign or log it.

### 4.1. Kotlin DSL

The snippet below is an example `build.gradle.kts`. It adds an internal repository only when the non-secret `internalRepoUrl` property provides an actual URL:

~~~kotlin
import org.gradle.api.credentials.PasswordCredentials

repositories {
    mavenCentral()

    val internalUrl = providers.gradleProperty("internalRepoUrl")
    if (internalUrl.isPresent) {
        maven {
            name = "internalRepo"
            url = uri(internalUrl.get())
            credentials(PasswordCredentials::class)
        }
    }
}
~~~

When the repository has identity name `internalRepo`, Gradle looks up:

- `internalRepoUsername`
- `internalRepoPassword`

Those are **property names**, not secrets hardcoded in the script. Their values must be supplied via `GRADLE_USER_HOME/gradle.properties` or a supported project property source such as CI environment variables. When a build genuinely needs credentials and none are supplied, Gradle can report a credentials error before running dependent tasks.

`internalUrl.get()` only reads the **non-sensitive** URL setting. Do not copy this `get()` pattern onto passwords and pass them to `println`. The URL must be a trusted HTTPS endpoint for the target system; never disable TLS verification to work around login failures.

### 4.2. Equivalent Groovy DSL

Example `build.gradle`:

~~~groovy
import org.gradle.api.credentials.PasswordCredentials

def internalUrl = providers.gradleProperty('internalRepoUrl')

repositories {
    mavenCentral()

    if (internalUrl.isPresent()) {
        maven {
            name = 'internalRepo'
            url = uri(internalUrl.get())
            credentials(PasswordCredentials)
        }
    }
}
~~~

Both examples use the same repository identity and credential names, differing only in DSL syntax. To download real dependencies, you must add internal artifacts/dependencies and a valid URL. This is a **credentials configuration example**; it does not create a Maven repository or user account on its own.

### 4.3. Matching Authentication Type to Credential Type

| Type | Required Data | Use Case |
| --- | --- | --- |
| `PasswordCredentials` | `Username` + `Password` | Username/password or a token accepted by the server as a password |
| `HttpHeaderCredentials` | `AuthHeaderName` + `AuthHeaderValue` | Server uses a custom HTTP authentication header |
| `AwsCredentials` | `AccessKey` + `SecretKey`; session token when applicable | Repository uses the matching AWS authentication mechanism |

Suffixes derive from the repository's identity. For example, name `internalRepo` plus `Username` becomes `internalRepoUsername`. If the server expects a header token, do not embed the token into the URL; use `HttpHeaderCredentials` and the authentication scheme supported by the repository per its documentation.

### 4.4. Downloading and Publishing Have Different Scopes

`repositories { }` is for dependency resolution, whereas `publishing { repositories { } }` belongs to `maven-publish` plugin configuration for pushing artifacts to a server. You can declare identity-based credentials for a publish repository in the same way, yet you should use **separate accounts and tokens** with least privilege. A script with a maven repository does not automatically create full publishing tasks: you need the plugin, publications, and a real target repository.

## 5. `ORG_GRADLE_PROJECT_`: Supplying Secrets from the Environment

Gradle allows mapping an environment variable to a project property using the pattern:

~~~text
ORG_GRADLE_PROJECT_<propertyName>
~~~

To supply credentials for the `internalRepo` example, the variable names are:

~~~text
ORG_GRADLE_PROJECT_internalRepoUsername
ORG_GRADLE_PROJECT_internalRepoPassword
~~~

Gradle maps them to properties `internalRepoUsername` and `internalRepoPassword`, allowing credentials lookup to consume them. This fits CI well because secrets can be injected into the Gradle process at runtime without creating plaintext files in the repository.

To use a project property with a different name, the Kotlin DSL API is `providers.gradleProperty("propertyName")`; to read an unprefixed environment variable directly, use `providers.environmentVariable("ENV_NAME")`.

**Do not confuse Gradle project properties with OS environment variables:** `providers.gradleProperty("internalRepoPassword")` can read a property supplied via `ORG_GRADLE_PROJECT_internalRepoPassword`, whereas `providers.environmentVariable("DEPLOY_TOKEN")` reads the `DEPLOY_TOKEN` variable directly from the environment.

To avoid mismatches, preserve exact property casing; never casually turn `internalRepoPassword` into `INTERNALREPOPASSWORD`.

### 5.1. Limitations of Environment Variables

Environment variables are not automatically encrypted. The Gradle process and child processes can read them; debuggers or scripts/plugins running under the same privileges can access them. Therefore:

- Supply secrets only to the job or step that genuinely needs them.
- Never dump the entire environment to stdout or upload it as an artifact.
- Never run untrusted code or plugins inside a process that has access to secrets.
- Consider short-lived tokens, vaults/secret managers, and workload identity/OIDC where supported.
- Revoke/rotate tokens on any sign of exposure; unsetting a variable in a shell does not erase copies already written to logs.

## 6. Example CI Configuration Without Hardcoding Values in YAML

In a GitHub Actions job already configured with checkout, Java, Gradle Wrapper, and a publish plugin, you can supply credentials **only during the publish step** with the snippet:

~~~yaml
- name: Publish artifacts
  env:
    ORG_GRADLE_PROJECT_internalRepoUsername: ${{ secrets.INTERNAL_REPO_USERNAME }}
    ORG_GRADLE_PROJECT_internalRepoPassword: ${{ secrets.INTERNAL_REPO_PASSWORD }}
  run: ./gradlew publish --console=plain
~~~

`secrets.INTERNAL_REPO_USERNAME` and `secrets.INTERNAL_REPO_PASSWORD` are **references to secret names** managed in the CI system; the YAML holds no actual values. This snippet is not a standalone workflow: it requires the publish plugin, publications, repository URL, and appropriate permissions.

For responsible deployment:

1. Inject secrets only into the publish step, not pre-loaded into every build/test job.
2. Audit who has permission to modify workflows, Gradle scripts, plugins, or shell steps in the job.
3. Restrict workflows triggered by untrusted pull requests/forks from running with publish credentials.
4. Use protected CI environments and release approvals where required by workflow policy.
5. Never use `echo`, `env`, `printenv`, shell tracing `set -x`, or command logging that can print secrets.
6. Do not rely completely on CI automatic masking: encoded or transformed forms of a token in logs may go unmasked.
7. Never upload secret files, Gradle User Home, Configuration Cache containing sensitive info, or raw debug logs.

You can adapt this principle to other CI systems: a permissioned secret store injects scoped environment variables, Gradle consumes them through the credentials API, and logs record only necessary outcomes.

## 7. Provider API: Using and Checking Without Printing Secrets

The `Provider` API lets you reference environment configuration lazily, yet **Provider is not an encryption mechanism**. Once `get()` is called to obtain a secret value, calling code receives the raw string and bears responsibility for protecting it.

In Kotlin DSL, you can combine two sources:

~~~kotlin
val tokenFromGradle = providers.gradleProperty("deployToken")
val tokenFromEnv = providers.environmentVariable("DEPLOY_TOKEN")
val tokenProvider = tokenFromGradle.orElse(tokenFromEnv)
~~~

`orElse` prefers the first source when present. This is a precedence order **defined by your code**, not a universal default rule for all project properties.

### 7.1. Runnable Experiment That Checks Presence Only

Minimal `build.gradle.kts`:

~~~kotlin
val hasToken = providers.environmentVariable("DEPLOY_TOKEN").isPresent

tasks.register("checkSecretPresence") {
    group = "verification"
    description = "Check whether a token is configured"

    doLast {
        if (hasToken) {
            println("DEPLOY_TOKEN is configured")
        } else {
            println("DEPLOY_TOKEN is missing")
        }
    }
}
~~~

Run from the directory containing the Gradle Wrapper:

~~~bash
./gradlew -q checkSecretPresence
~~~

Or on Windows PowerShell:

~~~powershell
.\gradlew.bat -q checkSecretPresence
~~~

If `DEPLOY_TOKEN` does not exist yet, the task stdout is:

~~~text
DEPLOY_TOKEN is missing
~~~

If the variable exists, the line changes to `DEPLOY_TOKEN is configured`. The code **never reads or prints the token's value**; it reduces presence to a Boolean. Still, checking presence **does not prove the token is valid**, unexpired, or granted sufficient permissions. To verify real authentication, a task/plugin must perform a controlled request without logging credentials or request headers.

When designing custom tasks that handle secrets, avoid passing `tokenProvider.get()` to `println`, command-line arguments, reports, or outputs. Prefer dedicated plugin APIs, managed properties/providers, and consuming values only when needed; pay close attention to Configuration Cache rules and publish task side effects.

## 8. Preventing Secrets from Leaking into Logs and Artifacts

Leakage vectors extend well beyond source control:

| Potential Exposure Vector | Cause | Risk Mitigation |
| --- | --- | --- |
| `println` / `logger.lifecycle` / `logger.debug` | Build script or plugin logs raw string | Never log secrets; log neutral status messages |
| `--info` / `--debug` / `--stacktrace` | Plugin or HTTP client prints arguments, headers, exceptions | Use only in trusted contexts; inspect logs before sharing |
| Shell history / command line | Passing `-Ppassword=...`, `-Dtoken=...`, or invoking tools with tokens in args | Supply via secret store/proper env vars; keep raw tokens out of args |
| GitHub Actions logs | Shell trace, env dump, command echo | Scope steps, avoid printing, verify masking without relying on it solely |
| Build scans / telemetry | Custom tags/values, environment capture, plugin reporting | Review captured data scope and access control; never publish secrets |
| Unit test / integration test reports | Tests print env, URLs, or requests | Keep tokens out of test stdout or stacktraces |
| HTTP URLs / exceptions | Password in URL, query token, or error containing headers | Use credentials API and TLS; forbid logging raw requests |
| `build/`, JAR, ZIP, Docker image | Task copies credentials file into output | Never package secrets; use runtime injection/secret mounts where appropriate |
| Remote Build Cache | Task output with plaintext secret gets cached | Never produce outputs containing secrets; restrict cache by trust boundary |
| Configuration Cache | Task configuration/state holding secrets gets serialized | Use proper APIs, avoid serializing plaintext, and protect caches/keys |

Do not assume `--quiet` is enough to hide a secret: it suppresses Gradle's own logs, while `println` inside a task still prints. Nor should you trust every plugin to redact any token-looking string automatically.

When sending logs for support, **inspect and redact** them before sharing. Beyond tokens, scan for `Authorization` headers, cookies, usernames, private keys, URLs with credentials, and personal data. Avoid posting raw logs onto public issue trackers; log copies can linger long after an issue closes.

## 9. Git and `.gitignore`: Avoiding Accidental Commits and Responding to Exposure

A project `.gitignore` can exclude common local files:

~~~gitignore
.gradle/
**/build/
.env
.env.local
secrets.local.properties
~~~

These are illustrative local filenames; Gradle **does not automatically read** `.env` or `secrets.local.properties` without custom build logic or a plugin. `GRADLE_USER_HOME/gradle.properties` resides outside the project by default and thus does not depend on the project's `.gitignore`.

**Important:** adding a file to `.gitignore` after Git has already tracked it **does not remove the file from the index or Git history**. If credentials were ever committed, the proper response is:

1. Treat the secret as compromised for everyone and every system with access to that commit or any copy.
2. **Revoke or rotate** the token/password at the issuing service as soon as possible.
3. Remove the value from the current source tree and untrack/clean the tracked file.
4. Audit Git history, pull requests, forks, CI logs, artifacts, mirrors, backups, and caches as far as possible.
5. Coordinate history cleanup if needed; rewriting Git history impacts other contributors and **does not replace revoking the secret**.
6. Add secret scanning locally/in CI without uploading real tokens to unapproved scanning tools.

Never take screenshots of configuration containing passwords, and never paste tokens into issues just to help someone reproduce an error.

## 10. How Configuration Cache and Build Cache Relate to Secrets

**Configuration Cache** stores processed configuration state and the task graph for reuse. If a secret is resolved early and stored in serialized task state, that value can enter a cache entry. Gradle supports encrypting the Configuration Cache on disk, yet that is no excuse to share cache entries and encryption keys publicly.

According to Gradle guidance, for **repository credentials**, use the Gradle credentials API and user-level `GRADLE_USER_HOME/gradle.properties`. User-level properties contents are not automatically serialized into the Configuration Cache merely by serving as a source; however, a task/plugin that stores plaintext into its own state still creates risk. Review access permissions on `project/.gradle/configuration-cache`, encryption keys in Gradle User Home, and CI cache policies.

**Build Cache** is a separate system: it stores outputs of cacheable tasks. If a task output includes a credentials file or token, the Build Cache can retain or distribute that file. Never create artifacts/cached outputs containing secrets; for deployment/publish tasks with external side effects, never rely on caching to replace business execution.

**Gradle User Home** also holds caches, daemon logs, and wrapper distributions; never upload the whole directory as a build artifact or share it across untrusted runners. Official tool caches should have tightly controlled access permissions and contents.

## 11. Typical Troubleshooting Scenarios

| Symptom | Possible Cause | Right Action |
| --- | --- | --- |
| Reports missing `internalRepoUsername` | Repo name/identity or property mismatch | Verify repo name, property name, and supply source; never hardcode |
| Local build downloads dependencies, CI fails | Developer has user `gradle.properties`, CI lacks secret | Inject secret into the right CI step; never copy user file into Git |
| CI reports 401/403 | Token expired, insufficient permissions, or wrong auth type | Check repository URL/TLS, permissions, and rotation |
| `providers.gradleProperty` reports missing | Property not supplied or wrong name | Verify name and source; check presence without logging value |
| Task prints token under `--debug` | Script/plugin logs credentials | Stop sharing logs, rotate token, fix logging |
| Gradle build scan contains internal data | Plugin/custom value sends too much metadata | Strip sensitive data; audit scan scope and access controls |
| Secret committed, later added to `.gitignore` | Git history still contains the secret | Rotate and clean history/copies per incident process |
| CI caches a directory containing secret files | Task wrote secrets to output or saved User Home indiscriminately | Fix outputs, scope cache, revoke exposed credentials |
| Configuration Cache concerns | Secret may be serialized via task state | Use credentials API and avoid capturing plaintext; protect caches/keys |
| Token works only on one machine | Token is scoped by IP/role/host or expired | Provision environment-appropriate credentials; do not pass personal tokens around |

Operational documentation should record **the property names to configure**, the target environment, minimum permissions, and the provisioning source—never actual values. Anyone running the build can verify secret provisioning through the organization's management tools.

## 12. Checklist Before Opening a PR or Running a Release

- [ ] No passwords/tokens/keys in build scripts, committed files, test fixtures, documentation, or URLs.
- [ ] Credential names are clear; `PasswordCredentials` or appropriate API is used instead of hardcoding.
- [ ] Local secrets are stored outside the project in `GRADLE_USER_HOME`/secret manager with proper file permissions.
- [ ] CI supplies secrets only to the appropriate job/step, never exposed to untrusted code.
- [ ] Tokens follow least privilege, have bounded lifetimes, and have a revocation process.
- [ ] Secrets are never passed as CLI arguments, echoed, or dumped via environment/headers.
- [ ] Logs, stacktraces, test reports, build scans, and artifacts are reviewed before sharing.
- [ ] Task outputs, caches, and Docker images contain no secret files.
- [ ] If exposed, tokens are rotated and Git history, CI logs, caches, and copies are handled.
- [ ] Onboarding docs specify property names and provisioning steps, never plaintext secrets.

## 13. Self-Check Exercises

**Exercise 1.** A repository declares `name = "internalRepo"` and `credentials(PasswordCredentials::class)`. Which properties does Gradle read?  
**Answer:** `internalRepoUsername` and `internalRepoPassword`.

**Exercise 2.** To supply `internalRepoPassword` through a CI environment variable, which variable name do you use?  
**Answer:** `ORG_GRADLE_PROJECT_internalRepoPassword`.

**Exercise 3.** Does `GRADLE_USER_HOME/gradle.properties` live inside `project/.gradle`?  
**Answer:** No. Those are two separate areas; Gradle User Home defaults to the user's home directory.

**Exercise 4.** Does `providers.environmentVariable("DEPLOY_TOKEN").isPresent` confirm the token is valid?  
**Answer:** No. It only checks whether the environment variable has a value at that moment.

**Exercise 5.** Does using `Provider<String>` automatically protect a token from all logs or caches?  
**Answer:** No. Providers are lazy, yet downstream code can still resolve plaintext and leak it.

**Exercise 6.** Does `--quiet` prevent `println(token)` from printing?  
**Answer:** You should not rely on `--quiet`; code explicitly printing values can still expose them.

**Exercise 7.** A token is in an older commit; is deleting the line in a new commit enough?  
**Answer:** No. You must revoke/rotate it, clean history, and audit copies.

**Exercise 8.** Why should credentials for downloading dependencies differ from credentials for publishing?  
**Answer:** Principle of least privilege; a build that only downloads needs no write permissions.

**Exercise 9.** Can an encrypted Configuration Cache be made public?  
**Answer:** No. The cache may contain sensitive state; both the cache and its key must be protected.

**Exercise 10.** When a secret manager can inject environment variables into a CI job, why avoid passing passwords via `-P...`?  
**Answer:** CLI args, command history, and logs can expose values; properly configured CI secret injection reduces those exposure paths.

## 14. Official References

- [Gradle — Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html): `gradle.properties`, project properties, environment, and Provider API.
- [Gradle — Supported Repository Protocols / Handling credentials](https://docs.gradle.org/current/userguide/supported_repository_protocols.html): credentials lookup by repository identity.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): cache entries, protecting credentials, and trusted configuration.
- [Gradle — Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html): constraints on task state, providers, and secrets.
- [Gradle — Securing the Build Tool](https://docs.gradle.org/current/userguide/securing_build_tool.html): guidance on securing the build tool.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): publish repositories, publications, and authentication.
- [GitHub Actions — Using secrets](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets): configuring secrets for CI.

**Conclusion:** source code should contain only property names and Gradle logic; **values** come from User Home or a controlled environment/secret store; logging, caches, artifacts, and release workflows must keep secrets from spreading.
