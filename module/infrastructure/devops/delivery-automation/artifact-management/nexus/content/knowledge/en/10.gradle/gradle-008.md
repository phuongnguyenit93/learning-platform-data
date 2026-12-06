# Passing Credentials via Environment Variables or Private Configuration When Using Gradle with Nexus Repository

## 1. Objectives and Scenario

**Sonatype Nexus Repository** typically serves as the central hub where teams download dependencies and CI/CD pipelines publish artifacts. When using **Gradle** to build JVM applications, Maven libraries, or internal plugins, two access flows must be protected:

- **Reading** dependencies from a **Maven Group** (combining Hosted and Proxy repos); developers, CI, and build environments need appropriate `browse/read` privileges.
- **Publishing** outputs from `maven-publish` into a **Maven Hosted** repository; only release/publish jobs should receive `add`/`edit` privileges per Nexus policy.

In the **Gradle** chapter, this lesson answers: **How do you pass a username/password or user token to Gradle without hard-coding secrets in `build.gradle(.kts)` or Git?** This applies to Nexus `maven2` repositories; npm or Docker require their respective client/registry authentication mechanisms.

After completing this lesson, you will be able to:

1. Distinguish repository URLs **safe to commit** from credentials **that must stay private**.
2. Use Gradle's `PasswordCredentials` mechanism to look up credentials from project properties by **repository name**.
3. Supply project properties via `ORG_GRADLE_PROJECT_...` environment variables or a user's `gradle.properties`.
4. Configure **Kotlin DSL** and **Groovy DSL** for reading a Maven Group and publishing to Maven Hosted.
5. Structure secret injection in CI/CD, scope permissions, troubleshoot `401/403`, and verify with real accounts.
6. Explain risks of leaking tokens in logs, shell commands, config files, build scans, or shared runners.

> **Principle:** The Nexus `admin` account is never a build credential. Use dedicated accounts/tokens for **read** and **publish**, store them in controlled locations, and never print values to logs. Examples follow standard Gradle APIs/DSL; verify against your running Gradle Wrapper and Nexus versions.

## 2. Distinguishing URLs, Identities, and Secrets

Suppose an internal setup provides these repositories (illustrative URLs):

| Target | Type | URL | Permissions |
|---|---|---|---|
| `maven-public` | Group | `https://nexus.example.internal/repository/maven-public/` | Read-only for builds/developers |
| `maven-releases` | Hosted | `https://nexus.example.internal/repository/maven-releases/` | CI release publishing |
| `maven-snapshots` | Hosted | `https://nexus.example.internal/repository/maven-snapshots/` | CI snapshot publishing |
| `maven-central` | Proxy | Included inside Group | Nexus upstream cache, never a CI publish target |

Different types of data require different handling:

| Data | Example | How to Manage |
|---|---|---|
| Repository URL, repo identifier | `maven-public` | Safe to place in project Gradle files, review, and commit |
| Service account username | `gradle-ci-publisher` | May be treated as sensitive per org policy; manage with secrets if needed |
| Password or Nexus user token | Vault-issued value | Supply solely via protected Gradle user home or CI environment variables |
| Build version and GAV | `com.acme:orders-client:1.4.2` | Safe to commit per release process |
| Roles/permissions | Read Group, Add/Edit Hosted | Configured in Nexus under least privilege |

**A Group is not a default `publish` target.** A build may resolve dependencies cleanly through `maven-public` yet fail with `405/403` when trying to push artifacts to the Group; configure the Hosted URL separately with write rights.

### Credential Data Flow

```mermaid
flowchart LR
    VAULT["Vault / CI secret store"] --> ENV["ORG_GRADLE_PROJECT_*"]
    LOCAL["Gradle User Home: gradle.properties"] --> PROPS["Gradle project properties"]
    ENV --> PROPS
    PROPS --> DSL["PasswordCredentials by repository name"]
    DSL --> READ["Nexus Maven Group: READ"]
    DSL --> WRITE["Nexus Maven Hosted: PUBLISH"]
```

The diagram shows two independent configuration sources; operators should not duplicate the same secret into both places. Group read accounts and Hosted publish accounts should be separate, each read by its **own repository name**.

## 3. Recommended Approach: `credentials(PasswordCredentials)`

Gradle lets you declare a **credential type** and **repository name** to resolve values automatically without putting usernames/passwords inside build scripts. Kotlin DSL example:

```kotlin
import org.gradle.api.credentials.PasswordCredentials

repositories {
    maven {
        name = "nexusRead"
        url = uri("https://nexus.example.internal/repository/maven-public/")
        credentials(PasswordCredentials::class)
    }
}
```

From the name `nexusRead`, Gradle looks up two **project properties**:

```properties
nexusReadUsername=<username-or-token-user>
nexusReadPassword=<password-or-token-secret>
```

For a repository named `nexusPublish`, the pair becomes `nexusPublishUsername` and `nexusPublishPassword`. Casing and spelling of the **repository name** must match consistently. Gradle supports this convention for both resolution repositories and `maven-publish` repositories.

Advantages of this pattern:

- Secrets never appear in `settings.gradle(.kts)` or `build.gradle(.kts)`.
- Gradle validates credential presence when a task actually accesses the protected repository; if missing, it reports missing configuration before running that task.
- Properties can be supplied through any official Gradle source: user `gradle.properties`, project-property environment variables, or integrated secret stores.
- Avoids custom password-handling code that could accidentally leak secrets in exceptions or logs.

**Requirement:** repositories must be given an **explicit `name`**. Renaming `name = "nexusRead"` to `"internal"` changes the required properties to `internalUsername` / `internalPassword`. Never rely on auto-generated names like `Maven` when stable control is needed.

Per [Gradle Supported Protocols — Handling credentials](https://docs.gradle.org/current/userguide/supported_repository_protocols.html), typed lookups derive their prefix from the repository name. [Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html) recommends keeping secrets outside build scripts and centralizing repository declarations.

## 4. Passing via Environment Variables: CI/CD Usage

Gradle converts environment variables formatted as **`ORG_GRADLE_PROJECT_<propertyName>`** into project properties. For our chosen property pairs:

| CI Secret Source | Environment Variable Passed to Gradle | Resulting Property |
|---|---|---|
| Secret read username | `ORG_GRADLE_PROJECT_nexusReadUsername` | `nexusReadUsername` |
| Secret read password/token | `ORG_GRADLE_PROJECT_nexusReadPassword` | `nexusReadPassword` |
| Secret publish username | `ORG_GRADLE_PROJECT_nexusPublishUsername` | `nexusPublishUsername` |
| Secret publish password/token | `ORG_GRADLE_PROJECT_nexusPublishPassword` | `nexusPublishPassword` |

Gradle does not arbitrarily read a variable named `NEXUS_PASSWORD` when using `credentials(PasswordCredentials)`. If you must use that name, either wire `providers.environmentVariable("NEXUS_PASSWORD")` explicitly or map the secret inside the runner into `ORG_GRADLE_PROJECT_nexusPublishPassword`.

### Example Environment Variables Injected by a CI Secret Store

A Linux/macOS job might receive:

```text
ORG_GRADLE_PROJECT_nexusReadUsername=<injected-read-username>
ORG_GRADLE_PROJECT_nexusReadPassword=<injected-read-token>
ORG_GRADLE_PROJECT_nexusPublishUsername=<injected-publish-username>
ORG_GRADLE_PROJECT_nexusPublishPassword=<injected-publish-token>
```

**This is a variable-name mapping**, not commands to copy real passwords into shell history. Pipelines should pull secrets directly from the **CI secret manager** or vault and inject them into the **exact Gradle step's** environment for the shortest lifetime possible. Never enable shell tracing (`set -x`), run `printenv`/`env`/`echo` on tokens, or archive environment files as CI artifacts.

When running manually, use secret-injection interfaces or managed terminals. Never pass real usernames/passwords in commits, `-P...` flags, or `-D...` flags; command-line arguments leak into process lists, job logs, and shell history.

### Illustrative GitHub Actions Example

The snippet below maps **existing CI secrets** into Gradle environment variables for an authorized publish job. Trigger publish jobs solely on approved branches/tags, environments, and events:

```yaml
jobs:
  publish:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - name: Publish to Nexus Hosted
        env:
          ORG_GRADLE_PROJECT_nexusReadUsername: ${{ secrets.NEXUS_READ_USER }}
          ORG_GRADLE_PROJECT_nexusReadPassword: ${{ secrets.NEXUS_READ_TOKEN }}
          ORG_GRADLE_PROJECT_nexusPublishUsername: ${{ secrets.NEXUS_PUBLISH_USER }}
          ORG_GRADLE_PROJECT_nexusPublishPassword: ${{ secrets.NEXUS_PUBLISH_TOKEN }}
        run: ./gradlew publish --no-daemon
```

Java 21 is illustrative for the **runner JDK**—choose a JDK supported by your **Gradle Wrapper and project**; the JDK running Gradle need not match the JDK running the Nexus server. In production, pin/review action versions and scope secrets to protected branches/tags or deployment environments. **Never expose publish secrets to untrusted pull requests**, as build scripts and plugins can execute arbitrary code.

Avoid placing credentials at workflow-wide scope if only one step needs them. Gradle daemons, tests/plugins, or build subprocesses can read process environment variables; CI runners should be short-lived and isolated.

## 5. Passing via Personal `gradle.properties`

On developer workstations, Gradle reads project properties from **Gradle User Home**:

```text
Linux/macOS: ~/.gradle/gradle.properties
Windows:      %USERPROFILE%\.gradle\gradle.properties
```

`GRADLE_USER_HOME` can override the default directory; the file lives in the **active Gradle user home** of the user running Gradle. Sample **local, uncommitted** contents:

```properties
nexusReadUsername=<my-read-username>
nexusReadPassword=<my-read-token-from-vault>
```

Add `nexusPublishUsername/Password` only on machines or accounts genuinely authorized to publish. Restrict file permissions:

```bash
chmod 600 ~/.gradle/gradle.properties
```

This applies on Unix systems; on Windows, configure user-only ACLs. **Because `gradle.properties` stores values in plaintext**, it separates secrets from Git rather than encrypting them. On shared machines, prefer credential managers/vaults or short-lived injection, and audit processes running under the same OS user.

### Distinguishing Three Frequently Confused Files

| Path | Purpose | Should It Store Secrets? |
|---|---|---|
| `<repo>/gradle.properties` | Shared project configuration | **Never** store passwords/tokens; safe for non-sensitive properties |
| `~/.gradle/gradle.properties` | Personal / CI agent settings | Usable if protected by strict ACLs, though still plaintext |
| `<repo>/gradle/wrapper/gradle-wrapper.properties` | Gradle Wrapper version & distribution URL | **Not** a place for Nexus credentials |

Never place secrets in `settings.gradle.kts`, `build.gradle`, `gradlew`, `gradlew.bat`, or version catalogs. If a secret was ever committed, revoke and rotate it immediately; removing it in a later commit does not erase it from Git history.

Gradle accepts project properties from `-P`, system properties `-Dorg.gradle.project...`, env vars `ORG_GRADLE_PROJECT_...`, and `gradle.properties` files. Precedence rules are strict—check [Build Environment Configuration](https://docs.gradle.org/current/userguide/project_properties.html) for your Gradle version. A stray `-P` flag or property in user home **can override** the intended CI environment variable, which is a frequent cause of CI authenticating as the wrong user.

## 6. Kotlin DSL: Configuring Dependency Reads from a Group

For modern Gradle projects, centralize repositories in **`settings.gradle.kts`** so modules cannot register unapproved endpoints:

```kotlin
import org.gradle.api.credentials.PasswordCredentials
import org.gradle.api.initialization.resolve.RepositoriesMode

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven {
            name = "nexusRead"
            url = uri("https://nexus.example.internal/repository/maven-public/")
            credentials(PasswordCredentials::class)
        }
    }
}
```

For this to work, supply `nexusReadUsername` and `nexusReadPassword` via environment variables or user `gradle.properties`. When `./gradlew dependencies`, `test`, or `build` fetches artifacts from the Group, Gradle uses the read credentials. `repositoriesMode = FAIL_ON_PROJECT_REPOS` raises an error if a module tries to add its own repository in `build.gradle(.kts)`, keeping routing transparent in settings.

**Plugin resolution is a separate path.** If builds pull Gradle plugins from a private repo, configure `pluginManagement.repositories` in `settings.gradle.kts` with its own URL and name—for example `nexusPlugins` with `nexusPluginsUsername/Password`. `dependencyResolutionManagement` does not replace `pluginManagement`, and a Maven Group holding runtime libraries does not automatically serve Gradle Plugin Marker artifacts.

If a repository intentionally allows **anonymous reads**, omit `credentials(PasswordCredentials::class)` on that public repository. Declaring typed credentials causes Gradle to require the properties **whenever the build uses that repository**, so do not attach credential blocks to unauthenticated repos.

## 7. Kotlin DSL: Separate Publishing to Maven Hosted

For a Java library, `maven-publish` defines `MavenPublication`. In **`build.gradle.kts`**:

```kotlin
import org.gradle.api.credentials.PasswordCredentials
import org.gradle.api.publish.maven.MavenPublication

plugins {
    `java-library`
    `maven-publish`
}

group = "com.acme.platform"
version = "1.4.2"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
    repositories {
        maven {
            name = "nexusPublish"
            val target = if (project.version.toString().endsWith("-SNAPSHOT")) {
                "maven-snapshots"
            } else {
                "maven-releases"
            }
            url = uri("https://nexus.example.internal/repository/" + target + "/")
            credentials(PasswordCredentials::class)
        }
    }
}
```

This snippet configures library publishing; Gradle resolves `nexusPublishUsername` and `nexusPublishPassword` when publishing tasks execute. `nexusRead*` serves dependency resolution only. Even on the same server, avoid reusing the same token when roles can be separated.

Notes:

1. Project `group` and `version` determine default GAV; `artifactId` defaults to project name unless overridden on the publication.
2. `maven-publish` uploads the POM and artifacts attached to the publication. For sources/Javadoc, configure `java { withSourcesJar(); withJavadocJar() }` per project needs.
3. `-SNAPSHOT` routes to Hosted snapshots; releases route to Hosted releases. Nexus version/deployment policies must align.
4. `publish` may execute **multiple publications/repositories** if more than one target is configured. To target a single destination, invoke the specific task such as `publishMavenJavaPublicationToNexusPublishRepository` and review the task graph.
5. Before publishing to production, verify with `publishToMavenLocal` or an authorized Hosted staging repo; `publishToMavenLocal` does not test Nexus credentials or network access.

Official guide: [Gradle Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html), covering release/snapshot publishing and the `MavenPublication` model.

## 8. Equivalent Groovy DSL Configuration

Legacy or Groovy-first projects use `settings.gradle` and `build.gradle` instead of `.kts`. Repository and property naming conventions remain identical.

### Reading a Maven Group — `settings.gradle`

```groovy
import org.gradle.api.credentials.PasswordCredentials
import org.gradle.api.initialization.resolve.RepositoriesMode

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories {
        maven {
            name = 'nexusRead'
            url = uri('https://nexus.example.internal/repository/maven-public/')
            credentials(PasswordCredentials)
        }
    }
}
```

### Publishing to Maven Hosted — `build.gradle`

```groovy
import org.gradle.api.credentials.PasswordCredentials
import org.gradle.api.publish.maven.MavenPublication

plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.acme.platform'
version = '1.4.2'

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
        }
    }
    repositories {
        maven {
            name = 'nexusPublish'
            def target = project.version.toString().endsWith('-SNAPSHOT')
                ? 'maven-snapshots'
                : 'maven-releases'
            url = uri('https://nexus.example.internal/repository/' + target + '/')
            credentials(PasswordCredentials)
        }
    }
}
```

Across both DSLs, **repository names `nexusRead`/`nexusPublish`** govern project property names—not the URL or publication name. If you rename a repo in one script, update the corresponding environment variables or user `gradle.properties` keys.

## 9. When Custom Environment Variable Names Are Mandatory

Some organizations have legacy secret stores or CI templates exposing variables like `NEXUS_READ_USER`, `NEXUS_READ_TOKEN`, or `NEXUS_PUBLISH_TOKEN`. When CI naming cannot be changed, two options exist:

1. **Map in CI**: copy the vault variable into `ORG_GRADLE_PROJECT_nexusReadUsername/Password` and `ORG_GRADLE_PROJECT_nexusPublishUsername/Password`. Build scripts keep using typed credentials without knowing source secret names, making multi-repo standardization easier.
2. **Explicitly read via Gradle's Provider API**; use only with controlled variable names when typed lookup is impractical.

Kotlin DSL example reading `NEXUS_READ_USER` and `NEXUS_READ_TOKEN`:

```kotlin
repositories {
    maven {
        name = "nexusRead"
        url = uri("https://nexus.example.internal/repository/maven-public/")
        credentials {
            username = providers.environmentVariable("NEXUS_READ_USER").orNull
            password = providers.environmentVariable("NEXUS_READ_TOKEN").orNull
        }
    }
}
```

This configures **explicit username/password properties** rather than typed `credentials(PasswordCredentials::class)`. When variables are absent, `orNull` evaluates to `null`, causing 401 errors or unauthenticated requests. To catch missing secrets safely, validate presence **without printing secret values**, or prefer typed lookup so Gradle reports missing properties automatically when tasks need the repository.

Avoid reading secrets with `System.getenv(...)` followed by `println`, `logger.lifecycle`, or embedding in exception messages. `providers.environmentVariable(...)` integrates cleanly with Gradle configuration and configuration caching, yet **does not make secrets safe automatically** if your code passes them into logs, task inputs, artifacts, or telemetry.

### Fallback Between Property and Environment Variable

For projects that must support both naming schemes:

```kotlin
val readUser = providers.gradleProperty("nexusReadUsername")
    .orElse(providers.environmentVariable("NEXUS_READ_USER"))
val readSecret = providers.gradleProperty("nexusReadPassword")
    .orElse(providers.environmentVariable("NEXUS_READ_TOKEN"))

repositories {
    maven {
        name = "nexusRead"
        url = uri("https://nexus.example.internal/repository/maven-public/")
        credentials {
            username = readUser.orNull
            password = readSecret.orNull
        }
    }
}
```

Here, **the project property wins** if both are set; do not confuse that with Gradle's own project property precedence order. Standardize on **one convention** across the organization so builds never accidentally read username from one source and password from another.

## 10. Distinguishing Gradle Configuration Scopes

A Nexus-backed Gradle project can download artifacts in multiple places, not all sharing `repositories`:

| Location | Purpose | Appropriate Secret |
|---|---|---|
| `settings.gradle(.kts)` → `pluginManagement.repositories` | Resolves Gradle plugins in `plugins` block | Plugin repository read credentials (potentially a separate repo) |
| `settings.gradle(.kts)` → `dependencyResolutionManagement.repositories` | Resolves module dependencies | Maven Group read credentials |
| `build.gradle(.kts)` → `repositories` | Resolves dependencies when not centralized in settings | Group read credentials, subject to `repositoriesMode` |
| `build.gradle(.kts)` → `publishing.repositories` | Publishes `maven-publish` outputs | **Hosted write** credentials |
| `buildscript.repositories` | Resolves legacy buildscript dependencies | Dedicated credentials if actually used |

**Two common misconfigurations:**

- Declaring `nexusRead` in `dependencyResolutionManagement`, yet `com.example.plugin` fails to resolve because **`pluginManagement` uses a separate repository list**.
- Declaring `nexusPublish` in `publishing`, yet runtime dependencies fail to download because no **read** `repositories` exist.

For multi-project builds, centralize routing in settings and enable `RepositoriesMode.FAIL_ON_PROJECT_REPOS` to catch modules adding extra repos. To isolate internal namespaces, consider **repository content filters / `exclusiveContent`** per Gradle documentation. Read configuration affects **dependency confusion** exposure: internal coordinates colliding with upstream packages can resolve from an unintended source if ordering/filters are misconfigured.

**Do not confuse Gradle plugin markers with regular JARs.** A Maven Group proxying Central without proxying plugin markers will fail `plugins { ... }` even though `implementation("group:artifact:version")` works. Test each flow with the right task.

## 11. Aligning Nexus Privileges with Issued Secrets

Credential security depends both on storage and on **the actual permissions** a token holds in Nexus:

| Identity | Target | Privileges to Grant | What to Exclude |
|---|---|---|---|
| Developers or dependency-read jobs | Maven Group `maven-public` | `read/browse` | Publish, delete, repository admin |
| Release publish jobs | Maven Hosted `maven-releases` | `add`; `edit` only if workflow/policy truly requires it | System-wide Nexus administration |
| Snapshot publish jobs | Maven Hosted `maven-snapshots` | Write rights scoped to snapshots | Deleting production releases |
| Audit jobs | Authorized repo API/UI | Read/browse or needed inspection privileges | Access to publish vaults when unnecessary |
| `admin` account | Administration & emergency recovery | Protected admin use only | Never appears in Gradle or CI |

In Nexus, edition, roles, content selectors, and privilege definitions govern whether `add` or `edit` is enforced. **Test real publishes to a Hosted staging repo** with the exact service credentials before enabling production. On `403`, fix privileges and deployment policies rather than handing `nx-admin` to CI.

### User Tokens and HTTP Authentication

Nexus offers **user tokens** in supported configurations/editions. When using user tokens with **Basic authentication** on Maven repositories, Gradle's `PasswordCredentials` still accepts the token username and token secret issued by Nexus. Never assume an arbitrary token works as a regular password with your login username: consult **token documentation for your specific Nexus instance**. If an endpoint genuinely uses Bearer/header authentication, Gradle provides `HttpHeaderCredentials`, though choosing it must match the **authentication mechanism configured on Nexus**, not just the word "token."

Enforce trusted HTTPS and manage secret lifecycles: issuance, expiration, rotation, revocation when staff/CI jobs change, permission audits, and monitoring failed logins. Clean up temporary credentials from build machines when finished.

## 12. Testing Without Exposing Credentials

Verify configuration and permissions layer by layer:

### 12.1. Pre-Network Checks

1. Run the project's official Gradle Wrapper (`./gradlew --version`, or `gradlew.bat --version` on Windows) to verify runner Gradle/JDK versions.
2. Verify **only variable names** injected by CI—never print values. For example, diagnostic scripts may log `nexusReadPassword configured: yes/no` safely without outputting the secret.
3. Confirm the Gradle repository `name` in DSL matches property prefixes—watch for typos like `nexusReadPassword` vs. `nexusReaderPassword`.
4. Confirm the account/token holds the right Nexus privileges and the URL uses **https**.
5. Check whether stale user `gradle.properties` or `-P` flags **override** environment variables, especially on shared runners.

Never run Gradle with `--debug` just to inspect passwords. Verbose logs leak internal URLs and build data; sanitize hosts, headers, and users/tokens per company policy before sharing.

### 12.2. Testing the Read Flow

In a project with Nexus dependencies:

```bash
./gradlew --refresh-dependencies :app:compileJava --info
```

`:app:compileJava` is an example task—substitute a real module/task that **resolves dependencies**. `--refresh-dependencies` tells Gradle to re-check metadata/artifacts, though valid caches may still be reused; a **fresh runner with a clean cache** or isolated `GRADLE_USER_HOME` reflects real network access better. Remember that isolating `GRADLE_USER_HOME` **skips your existing user `gradle.properties`**, so pass test credentials via CI env vars during that run.

Expected result: expected dependency coordinates resolve from **`maven-public`** using the read account. Verify HTTP statuses and repository URLs in sanitized logs or inspect Nexus access logs to confirm requests hit the right repository.

### 12.3. Testing the Publish Flow

List project tasks:

```bash
./gradlew tasks --all
```

With publication `mavenJava` and repository `nexusPublish`, Gradle normally generates:

```text
publishMavenJavaPublicationToNexusPublishRepository
```

Preview task wiring without uploading:

```bash
./gradlew publishMavenJavaPublicationToNexusPublishRepository --dry-run
```

**`--dry-run` only prints the task graph**; it does not verify networking, passwords, write privileges, or Nexus availability. After setting up an authorized **Hosted staging** target, run the real publish task, inspect POM/JAR/Gradle module metadata and checksums, and verify the artifact appears under the expected `groupId:artifactId:version`. Never test writes against production Hosted releases just to "check credentials."

If publishing succeeds yet consumers fail to download, verify the Group contains the Hosted target and the consumer has Group read access rather than changing publish credentials.

### 12.4. Negative Permission Boundary Testing

In a staging environment, verify:

- `nexusRead` resolves dependencies via the Group yet **cannot** publish to Hosted.
- `nexusPublish` writes only to its assigned Hosted repository and cannot alter roles, delete repos, or upload to other projects' Hosted repos.
- Missing or revoked credentials fail authentication cleanly without falling back to anonymous access when policy forbids it.

Run these tests in staging with redacted logs. Never embed real passwords in request URLs or commit test files containing credentials.

## 13. Diagnosing Authentication and Configuration Errors

| Symptom | Primary Hypothesis | Diagnostic Steps |
|---|---|---|
| `Missing value for ...Username/Password` or Gradle reports unconfigured credentials | Wrong repo `name`, typo/case mismatch in `ORG_GRADLE_PROJECT_...`, secret not injected | Compare repo name to property name; inspect runner and config sources |
| Passes on dev laptop, CI returns `401` | Laptop uses `~/.gradle/gradle.properties`; CI lacks env secrets | Inject `ORG_GRADLE_PROJECT_nexusRead*` in CI |
| Updated env var yet still logs in as old user | Overridden by `-P`, system property, or user `gradle.properties` | Check Gradle precedence and remove stale local sources if appropriate |
| Gradle download receives `401 Unauthorized` | Invalid username/token, realm, or auth challenge | Verify Nexus auth and credentials for the target Group |
| Gradle download receives `403 Forbidden` | Read user lacks Group rights or blocked by content selector | Inspect roles/privileges; test with the intended account |
| Publish receives `403` | Publish job lacks `add/edit` or wrong Hosted target | Check `publishing.repositories`, roles, and repo policy |
| Publish receives `400/409` | Duplicate release, version/snapshot policy, or invalid artifact | Read HTTP response and deployment policy; do not enable redeploy blindly |
| Publish receives `405` or no artifact appears | Publishing to Group/Proxy or wrong API URL | Target Maven Hosted and verify publish endpoint |
| `PKIX path building failed` / SSL handshake error | Runner JVM does not trust CA or invalid server cert | Fix truststore/CA, hostname/TLS; never skip cert verification |
| `407 Proxy Authentication Required` | Corporate HTTP proxy requires auth | Check network proxy settings; keep proxy creds separate from Nexus |
| `Plugin [id: ...] was not found` | `pluginManagement` missing private plugin repo/marker | Check settings plugin repositories, plugin group/markers, and privileges |
| `Could not resolve ...` with HTTP 404 | Wrong GAV/version/path, or Group missing Hosted member | Browse Nexus, inspect Group members and metadata/cache |
| `publishToMavenLocal` passes, Nexus publish fails | Local publish bypasses Nexus network and credentials | Test remote publish task against staging |
| Password appears in build logs | Script/plugin prints env or secret passed via CLI | Stop sharing logs, revoke secret, fix script/plugin and log retention |
| Credentials valid yet task hits external repo | Overlapping `repositoriesMode`/`pluginManagement`/init script configs | Inspect effective repository routing and Gradle version |

When filing an incident ticket, capture **Gradle Wrapper version, JDK version, Nexus version, repo URL/type, username or service account ID (if permitted), action, HTTP code, timestamp, CI job ID**, and sanitized logs. Never attach passwords, user tokens, `Authorization` headers, userinfo URLs, or copies of `gradle.properties` containing secrets.

## 14. Essential Security Controls

Keeping **secrets out of Git** is only one requirement. Other exposure vectors must be controlled as well:

| Risk | Example | Mitigation |
|---|---|---|
| Accidental commit | `password = "abc123"` in `build.gradle.kts` | Typed credentials, secret scanning, pre-merge review |
| Shell history / process list | `./gradlew -PnexusPublishPassword=... publish` | Env injection from secret manager, never CLI flags |
| Logs / build scans | Task runs `println(System.getenv())` | Never print env; use typed APIs and audit plugins/build scripts |
| Readable personal config | Plaintext `~/.gradle/gradle.properties` | Strict file ACLs, machine hardening, prefer vault on shared hosts |
| Shared multi-project runner | Another job reads env/files | Isolated runners, per-job secret scoping, ephemeral teardown |
| Over-privileged token | Both read and publish use `nx-admin` | Separate accounts/roles, least privilege per repo, periodic reviews |
| Lingering active token | Staff departure or leaked CI logs | Rotation, revocation, and Nexus auditing |
| Untrusted transport | HTTP or disabled TLS on cert errors | HTTPS, trusted CA, valid hostname/TLS |
| Dependency confusion | Internal coordinates resolve from external upstream | Content filtering, Group member ordering, publish controls |

Gradle's [Securing the Build Tool](https://docs.gradle.org/current/userguide/securing_build_tool.html) highlights that user `gradle.properties` is plaintext and recommends Gradle's credentials API; [Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html) caches evaluated configuration with protection mechanisms, yet cache directories and keys still require access controls. Never assume build caches or build scans scrub secrets that your own scripts or plugins print.

If a secret is committed or leaked in CI logs, the top priority is to **revoke and rotate the secret in Nexus**, then scrub code and manageable logs/artifacts and assess blast radius. Editing only the latest Git commit leaves leaked secrets exposed in Git history and archived logs.

## 15. Lab: Migrating a Gradle Project to Secure Credentials

**Context:** a team uses Nexus Repository for a Java application whose current config hard-codes credentials:

```groovy
repositories {
    maven {
        url = uri('https://nexus.example.internal/repository/maven-public/')
        credentials {
            username = 'old-ci-user'
            password = 'example-hardcoded-password'
        }
    }
}
```

This is an **anti-pattern for analysis**—the placeholder string is not a real secret. In a real project where passwords leaked into Git, revoke and reissue them.

### Task A — Refactor Configuration

1. Move the dependency repository into `settings.gradle(.kts)` with `name = "nexusRead"` and `credentials(PasswordCredentials...)`.
2. Apply `maven-publish` in the library module; define publication `mavenJava` and Maven Hosted target `name = "nexusPublish"`.
3. Route Hosted snapshot/release URLs by version; never publish to a Group.
4. Confirm Git holds only **URLs, repository names, and publishing structure**, with zero secrets.

### Task B — Configure Credential Sources

1. On a dev machine, test user `~/.gradle/gradle.properties` containing only `nexusReadUsername` and `nexusReadPassword` with restricted ACLs.
2. In CI, inject the four `ORG_GRADLE_PROJECT_nexusReadUsername/Password` and `ORG_GRADLE_PROJECT_nexusPublishUsername/Password` variables from a secret manager.
3. Scope roles so the read account cannot write Hosted repos and the publish account has no admin rights.
4. Ensure publish secrets appear only in approved release jobs, never in untrusted PR builds.

### Task C — Test and Collect Evidence

1. Run the Gradle Wrapper on a task that resolves dependencies from the Maven Group using an isolated cache; capture sanitized URLs/HTTP results.
2. Run `tasks --all` and `--dry-run` to inspect publish wiring; **do not treat this as proof of remote permissions**.
3. Against an authorized Hosted staging repo, execute a real publish task and verify GAV/POM/JAR in Nexus.
4. Intentionally supply the read account for a staging publish operation and confirm it is rejected.
5. Omit `ORG_GRADLE_PROJECT_nexusPublishPassword` in a test publish job and record the missing-credential failure without printing token values.

### Sample Deliverable Matrix

| Criterion | Passing Evidence |
|---|---|
| Project build scripts | Zero literal passwords/tokens; typed credentials used |
| Local user config | User `gradle.properties` has restricted ACLs, uncommitted |
| CI secret injection | Exact four env vars matching repository names |
| Dependency reads | Resolves via Maven Group with read account |
| Publishing | `MavenPublication` publishes cleanly to Hosted staging |
| Separation of duties | Read cannot publish; publish writes only to approved targets |
| Zero secret leaks | Logs contain no passwords/tokens; nothing passed via `-P` |
| Recovery | Token rotation/revocation procedure and owner documented |

**Pass criteria:** explain clearly the chain **vault/Gradle User Home → Gradle properties → repository credentials → Nexus**, prove real tasks access the proper Group/Hosted repos with least privilege, and ensure zero secrets appear in committed files, CLI commands, or logs.

## 16. Pre-Production Checklist

- [ ] **Read Maven Group** and **publish Maven Hosted** are separated by role.
- [ ] Every authenticated repository has a stable explicit name like `nexusRead` or `nexusPublish`.
- [ ] `PasswordCredentials` or controlled Provider API is used with zero hard-coded values.
- [ ] `ORG_GRADLE_PROJECT_*` variable names match `<repoName>Username/Password` exactly.
- [ ] Zero credentials committed in `build.gradle`, `settings.gradle`, project `gradle.properties`, or Wrapper files.
- [ ] User `gradle.properties` has strict ACLs; CI prefers secret injection scoped to the required job/step.
- [ ] Publish tokens are never granted to untrusted PRs, multi-tenant shared runners, or unrelated accounts.
- [ ] `pluginManagement`, `dependencyResolutionManagement`, and `publishing` are each configured for their respective roles.
- [ ] Tested reads through the Group with a Gradle consumer and writes against an authorized Hosted staging repo.
- [ ] Checked HTTP statuses, Nexus privileges, metadata, and version policies on errors.
- [ ] HTTPS, trusted CAs, token rotation/revocation, and access auditing are in place.
- [ ] Tokens are never printed in `--debug`, build scans, logs, artifacts, test reports, or custom exceptions.

## 17. References

1. [Gradle — Supported Protocols, Handling Credentials](https://docs.gradle.org/current/userguide/supported_repository_protocols.html): typed repository credentials, property names, and validation rules.
2. [Gradle — Build Environment Configuration](https://docs.gradle.org/current/userguide/project_properties.html): `ORG_GRADLE_PROJECT_*`, `gradle.properties` files, and precedence order.
3. [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): centralized routing, HTTPS, content filters, and typed `PasswordCredentials`.
4. [Gradle — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): publications, publish tasks, snapshot/release URLs, and repository config.
5. [Gradle — Securing the Build Tool](https://docs.gradle.org/current/userguide/securing_build_tool.html): keeping secrets outside Git, Gradle User Home, and plugin/script implications.
6. [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): cache protection, Gradle credentials API, and environment handling.
7. [Gradle — Declaring Repositories](https://docs.gradle.org/current/userguide/declaring_repositories.html): Maven repository DSL and HTTPS usage.
8. [Sonatype Nexus Repository — Repository Types](https://help.sonatype.com/en/repository-types.html): Hosted/Proxy/Group and read/write paths.
9. [Sonatype Nexus Repository — Privileges](https://help.sonatype.com/en/privileges.html): repository permissions by action, format, and user.
10. [Sonatype Nexus Repository — User Tokens](https://help.sonatype.com/en/user-tokens.html): evaluating token features and supported usage on your instance.

**Key takeaway:** to authenticate Gradle with Nexus safely, declare repositories with fixed `name`s and `credentials(PasswordCredentials)`, and supply `<repoName>Username/Password` via **CI `ORG_GRADLE_PROJECT_*` variables** or **protected personal `gradle.properties`**. Separate **Group read** credentials from **Hosted publish** credentials, verify with real tasks, and never let secrets enter Git, shell history, logs, or over-privileged admin tokens.
