# Authenticating Private Repositories Using External Secrets Outside Source in Gradle

## 1. Context and Objectives

Within Gradle's **Repositories** topic, a Java project may need to download internal JARs from a Nexus/Artifactory/Maven-compatible repository, resolve private Gradle plugins, or publish artifacts to a corporate repository. Those repositories require authentication using a username/password, personal access token, service account, or HTTP header. If credentials are written directly inside `build.gradle.kts`, `settings.gradle.kts`, a committed `gradle.properties`, or a URL containing `user:password`, secrets risk leaking into Git, forks, CI logs, backups, and build analytics systems.

The right design is to **keep the repository name, HTTPS URL, and authentication method in source code, while supplying secret values from a source outside the repository**. Gradle supports resolving credentials from Gradle project properties and environment variables based on the repository name, eliminating manual secret-reading code.

After this lesson, you will know how to:

1. Locate the right repository needing authentication: project dependencies, plugin resolution, or publishing.
2. Securely declare Maven repositories with `PasswordCredentials` in Kotlin DSL and Groovy DSL.
3. Explain how `name = "corpMaven"` establishes the `corpMavenUsername` / `corpMavenPassword` convention.
4. Supply secrets from a private file in Gradle User Home, `ORG_GRADLE_PROJECT_*` environment variables, or a CI secret manager.
5. Use HTTP header tokens via `HttpHeaderCredentials` and `HttpHeaderAuthentication` when servers do not use Basic auth.
6. Filter allowed groups to mitigate internal dependency name leakage and dependency confusion.
7. Distinguish library-reading credentials from publishing, plugin repository, Gradle Wrapper, and proxy credentials.
8. Troubleshoot 401/403/404/407, TLS errors, and missing properties without printing credentials.
9. Design least-privilege permissions, token rotation, and CI workflow protection.

**Important:** `https://repo.example.invalid/...` and `org.example.internal:shared-utils:1.2.3` in the examples are **placeholder addresses and artifacts for documentation**, not a repository you can log into. The Gradle script snippets are structurally valid, but will only resolve once replaced with real endpoints, groups, artifacts, and versions provided by your administrator alongside valid, securely supplied credentials.

## 2. Distinguish Repository Scopes Before Configuring

| Need | Configuration Block | Effect |
| --- | --- | --- |
| Download dependencies for source/tests | `repositories {}` in `build.gradle.kts` or `dependencyResolutionManagement.repositories` in Settings | Resolves Maven/Ivy modules, JARs, POMs, metadata |
| Download plugins used in `plugins {}` | `pluginManagement.repositories` in `settings.gradle.kts` | Resolves Gradle plugin markers and implementations |
| Upload artifacts to a server | `publishing.repositories` when using `maven-publish` | Uploads JAR/POM/Gradle metadata |
| Legacy buildscript classpath | `buildscript.repositories` | Resolves libraries for legacy buildscripts |
| Download Gradle Wrapper distribution | `gradle/wrapper/gradle-wrapper.properties` and Wrapper mechanism | Downloads Gradle itself, before evaluating project scripts |

A `plugins { id("org.example.internal.plugin") }` failure will not necessarily be fixed by adding a repository in `build.gradle.kts`. Plugin resolution has **its own scope**. Similarly, a build that reads dependencies fine yet fails to publish may have a publishing repository using a different token that typically requires write access.

The logical workflow is to **identify what operation Gradle is performing**, then select the right repository and credential name.

### 2.1. Flow Diagram

~~~text
Gradle Wrapper
   +--> distributionUrl (Wrapper authentication if needed)

settings.gradle.kts
   +--> pluginManagement.repositories (plugins)
   +--> dependencyResolutionManagement.repositories (libraries)

build.gradle.kts
   +--> repositories (project dependencies, if not centralized in Settings)
   +--> publishing.repositories (artifact upload)
~~~

These are **four separate locations**. Secrets managed via environment variables or Gradle user properties may come from the same secret store, yet should have **separate identities and permissions**.

## 3. Core Principle: Keep Secrets Out of Source

For private repositories, a sound configuration must satisfy all of the following:

- Source contains only the HTTPS URL, repository name, authentication type, and content filtering rules.
- Secrets are never committed, never embedded in URLs, never printed via `println`/logging, and never written to task outputs.
- Credentials are passed to Gradle through supported mechanisms, such as Gradle User Home `gradle.properties` or `ORG_GRADLE_PROJECT_*` env vars.
- Tokens **hold only minimum required permissions**, following a read-only model for builds and a separate read/write model for releases.
- CI never exposes secrets to jobs running untrusted code, such as unreviewed fork PRs.
- Repositories must use HTTPS with trusted TLS certificates; never disable transport security to bypass errors.
- Only query the appropriate repository for appropriate artifact groups; avoid exposing internal package coordinates to public repositories.
- Maintain a process to revoke and rotate credentials upon exposure.

**Outside source does not mean encrypted.** A `~/.gradle/gradle.properties` file is plaintext if filled in manually. It avoids committing to Git, but must still be protected by OS file permissions and device security policies. On CI, use the platform's secret store.

## 4. Recommended Mechanism: Named `PasswordCredentials`

Gradle supports `credentials(PasswordCredentials::class)` to automatically look up two project properties based on the **repository name**.

Example:

~~~kotlin
maven {
    name = "corpMaven"
    url = uri("https://repo.example.invalid/maven/releases")
    credentials(PasswordCredentials::class)
}
~~~

When a repo has `name = "corpMaven"`, Gradle looks for:

~~~text
corpMavenUsername
corpMavenPassword
~~~

Values can be supplied via:

- `~/.gradle/gradle.properties`, or more precisely `$GRADLE_USER_HOME/gradle.properties`.
- `ORG_GRADLE_PROJECT_corpMavenUsername` and `ORG_GRADLE_PROJECT_corpMavenPassword` in Gradle's environment.
- Other supported Gradle project property sources, avoiding command-line `-P`/`-D` flags that put secrets into process arguments.

This mechanism differs from hardcoding:

~~~kotlin
// ANTI-PATTERN: never put credentials in source.
credentials {
    username = "real-user"
    password = "real-password-or-token"
}
~~~

With the recommended approach, **no username or password exists in the build script**. Gradle uses specific property names to require values only when the repository is needed.

### 4.1. Property Names Are Case-Sensitive

If you rename the repository from `corpMaven` to `corp-maven`, the automatic credential property naming changes accordingly. Choose stable names that map cleanly to properties or environment variables. Across a project, standardize names like `corpMaven`, `corpPlugins`, and `corpPublish` rather than changing names inconsistently across files.

### 4.2. Credentials Are Only Required When Needed

Typed named credentials do not necessarily require username/password to be present when running a task that **does not use that repository**. For example, `./gradlew help` can succeed even without private Maven repository credentials if no plugin or dependency needs access. When a task requires accessing the repository, Gradle can detect missing properties **before running task actions** and report the missing property names.

Hence, `BUILD SUCCESSFUL` on `help` **does not prove** server authentication succeeded; verify with an actual resolution step once valid endpoints and artifacts are configured.

## 5. Complete Kotlin DSL Example for a Private Dependency

**settings.gradle.kts**

~~~kotlin
rootProject.name = "private-repository-demo"
~~~

**build.gradle.kts**

~~~kotlin
import org.gradle.api.credentials.PasswordCredentials
import org.gradle.authentication.http.BasicAuthentication

plugins {
    `java-library`
}

repositories {
    mavenCentral {
        content {
            // Do not query the public repository for internal groups.
            excludeGroup("org.example.internal")
        }
    }

    maven {
        name = "corpMaven"
        // Placeholder address. Replace with a real HTTPS URL.
        url = uri("https://repo.example.invalid/maven/releases")

        // Gradle automatically reads corpMavenUsername / corpMavenPassword
        // from Gradle project properties outside source.
        credentials(PasswordCredentials::class)

        // Query this repository only for the internal group.
        content {
            includeGroup("org.example.internal")
        }

        // Use HTTP Basic when the server supports it and requires
        // preemptive credentials (without waiting for a challenge).
        authentication {
            create<BasicAuthentication>("basic")
        }
    }
}

dependencies {
    // Placeholder coordinates, not real.
    implementation("org.example.internal:shared-utils:1.2.3")
}
~~~

**Key points:**

1. `java-library` creates the `implementation` dependency configuration.
2. `mavenCentral` is filtered so `org.example.internal` is never resolved from the public source.
3. The private repository is restricted to receiving only the internal group, avoiding sending public coordinates to an unnecessary server.
4. `PasswordCredentials` uses the `corpMaven` name to locate the two properties without custom env-reading code.
5. `BasicAuthentication` causes Gradle to send credentials **preemptively**. Some servers return HTTP 404 instead of 401 when the Basic header is absent; explicit configuration can be required for such servers. If the server does not use Basic auth, pick the matching scheme instead of sending the wrong header.
6. All URLs, groups, and artifacts are **placeholders** to replace per organizational guidelines; never put secrets in scripts.

### 5.1. Directory Layout and Verification Commands

~~~text
private-repository-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
~~~

Assume a valid Gradle Wrapper is present. On Linux/macOS:

~~~bash
./gradlew help --console=plain
~~~

On PowerShell:

~~~powershell
.\gradlew.bat help --console=plain
~~~

If the script is compatible with the Wrapper, `help` can configure the build successfully **without downloading the private library**. After substituting a real URL and real dependency, test with:

~~~bash
./gradlew dependencies --configuration compileClasspath --console=plain
~~~

Gradle will then need to access metadata for `shared-utils`. If the module, endpoint, or credentials are invalid, resolution fails; there is no "standard" authenticated stdout for the placeholders in the example.

**Do not run `./gradlew build` on the unedited placeholder template** expecting Java compilation of a fake dependency. This lesson teaches **secure configuration**; testing real HTTP authentication requires a valid repository and account.

## 6. Supplying Credentials on a Personal Machine

### 6.1. Placing in Gradle User Home

With default settings:

- macOS/Linux: `~/.gradle/gradle.properties`.
- Windows: `%USERPROFILE%\.gradle\gradle.properties`.
- If `GRADLE_USER_HOME` is set, the file is **`$GRADLE_USER_HOME/gradle.properties`**.

**Illustrative** contents of the file residing **outside the Git working tree**:

~~~properties
# Store only on authorized machines; never add this file to Git.
corpMavenUsername=private-user-from-secret-manager
corpMavenPassword=private-read-token-or-password
~~~

The values after the equals sign are *placeholders*, not issued credentials. In practice, obtain credentials from your organization's approved internal portal/secret manager. Never paste secrets into chat or documentation.

On Unix-like OSes, after creating the file:

~~~bash
chmod 600 "$HOME/.gradle/gradle.properties"
~~~

This restricts file read permissions to the owner. On Windows, use ACLs, a dedicated machine account, device security, and avoid shared folders; do not assume `chmod` applies on NTFS.

### 6.2. Why Not Commit Project `gradle.properties`?

Gradle also reads `gradle.properties` at the project root, but if you put:

~~~properties
corpMavenPassword=some-secret
~~~

into a Git-tracked file, the secret lands in the current commit and Git history. **Adding `.gitignore` after committing does not remove the secret from history.** If exposed, revoke/rotate the token, audit access logs, and rewrite/clean repository history per organizational procedures.

You may keep **non-sensitive configuration** such as repository URLs, environment names, or feature flags in source; credentials must stay separate.

## 7. Supplying Credentials via Environment Variables

Gradle maps variables prefixed with `ORG_GRADLE_PROJECT_` into project properties.

For the `corpMaven` repository:

~~~text
ORG_GRADLE_PROJECT_corpMavenUsername -> corpMavenUsername
ORG_GRADLE_PROJECT_corpMavenPassword -> corpMavenPassword
~~~

### 7.1. Linux/macOS

Assuming `REPO_USER` and `REPO_PASSWORD` **have already been** provided by a secret manager or trusted environment:

~~~bash
export ORG_GRADLE_PROJECT_corpMavenUsername="$REPO_USER"
export ORG_GRADLE_PROJECT_corpMavenPassword="$REPO_PASSWORD"

./gradlew dependencies --configuration compileClasspath
~~~

Scoped to a single process:

~~~bash
ORG_GRADLE_PROJECT_corpMavenUsername="$REPO_USER" \
ORG_GRADLE_PROJECT_corpMavenPassword="$REPO_PASSWORD" \
./gradlew dependencies --configuration compileClasspath
~~~

These commands **do not create credentials**; if source variables are unset, target variables may be empty. Never echo source values or enable `set -x` in jobs containing secrets.

### 7.2. Windows PowerShell

Assuming `$env:REPO_USER` and `$env:REPO_PASSWORD` are securely set:

~~~powershell
$env:ORG_GRADLE_PROJECT_corpMavenUsername = $env:REPO_USER
$env:ORG_GRADLE_PROJECT_corpMavenPassword = $env:REPO_PASSWORD

.\gradlew.bat dependencies --configuration compileClasspath
~~~

After finishing the test terminal session:

~~~powershell
Remove-Item Env:ORG_GRADLE_PROJECT_corpMavenUsername
Remove-Item Env:ORG_GRADLE_PROJECT_corpMavenPassword
~~~

If the variables are already absent, `Remove-Item` may report not found; that is not a Gradle error. Never use `Write-Host` to inspect passwords.

### 7.3. Project Property Precedence

Build-level Gradle project property sources follow a typical **high -> low** precedence order:

1. `-PpropertyName=value` on the CLI.
2. System property `-Dorg.gradle.project.propertyName=value`.
3. `ORG_GRADLE_PROJECT_propertyName`.
4. Gradle User Home `gradle.properties`, then build root, then Gradle installation per applicable rules.

Consequently, CI environment variables can override local configuration when running on a runner. **Never use `-P`/`-D` for secrets** despite their high precedence: command lines can be captured in shell history, process listings, pipeline logs, or monitoring tools.

Environment variables still carry risks on untrusted machines/runners, so restrict which processes can inspect the environment. Nonetheless, they are the proper channel for CI to pass secrets from a secret manager **without editing source**.

## 8. HTTP Header Tokens Instead of Username/Password

Some servers require headers such as:

~~~text
Private-Token: <token>
~~~

or:

~~~text
Authorization: Bearer <token>
~~~

When a server specifies this scheme, use **`HttpHeaderCredentials`** paired with **`HttpHeaderAuthentication`**, rather than assuming HTTP Basic always works.

**build.gradle.kts — alternative repository snippet replacing Basic:**

~~~kotlin
import org.gradle.api.credentials.HttpHeaderCredentials
import org.gradle.authentication.http.HttpHeaderAuthentication

repositories {
    maven {
        name = "corpHeader"
        url = uri("https://repo.example.invalid/maven/token")

        // Gradle automatically looks up two properties:
        // corpHeaderAuthHeaderName
        // corpHeaderAuthHeaderValue
        credentials(HttpHeaderCredentials::class)

        authentication {
            create<HttpHeaderAuthentication>("header")
        }

        content {
            includeGroup("org.example.internal")
        }
    }
}
~~~

This snippet must be placed properly in a build script or Settings and requires a real repository before use; do not keep two repositories serving overlapping groups without reason.

Property names:

~~~text
corpHeaderAuthHeaderName
corpHeaderAuthHeaderValue
~~~

**Illustrative** Gradle User Home file:

~~~properties
corpHeaderAuthHeaderName=Authorization
corpHeaderAuthHeaderValue=Bearer <private-access-token>
~~~

In CI, the environment variables are:

~~~text
ORG_GRADLE_PROJECT_corpHeaderAuthHeaderName
ORG_GRADLE_PROJECT_corpHeaderAuthHeaderValue
~~~

Linux example when the secret is already in `REPO_TOKEN`:

~~~bash
export ORG_GRADLE_PROJECT_corpHeaderAuthHeaderName="Authorization"
export ORG_GRADLE_PROJECT_corpHeaderAuthHeaderValue="Bearer ${REPO_TOKEN}"

./gradlew dependencies --configuration compileClasspath
~~~

**Important:** Header `Name` and `Value` depend on the server's API contract. If the server expects `Private-Token`, use `Private-Token` with the raw token value rather than prepending `Bearer`. If the server expects `Authorization: Bearer ...`, the value must include the `Bearer ` prefix. Never print `AuthHeaderValue`.

**Distinction:**

- `PasswordCredentials` uses username/password. Some servers accept **username + token as the password**.
- `HttpHeaderCredentials` uses a header name/value, commonly for tokens or OAuth bearer auth.
- `HttpHeaderAuthentication` registers the matching scheme so the client actually sends the header.
- A Gradle property named `token` by itself **does not tell Gradle how to authenticate**.

## 9. Can You Read Credentials Directly via the Provider API?

Yes, especially when an organization's environment variable names do not follow `ORG_GRADLE_PROJECT_`. Example:

~~~kotlin
import org.gradle.api.credentials.PasswordCredentials

repositories {
    maven {
        name = "customNamingRepo"
        url = uri("https://repo.example.invalid/maven/another")

        credentials(PasswordCredentials::class) {
            username = providers.environmentVariable(
                "INTERNAL_REPO_USERNAME"
            ).orNull

            password = providers.environmentVariable(
                "INTERNAL_REPO_PASSWORD"
            ).orNull
        }
    }
}
~~~

This repository configuration snippet is **syntactically valid** and requires a real endpoint/variables. `.orNull` can return null if the property is missing; errors upon access may be less clear than with automatic credential lookup. Unless special integration is required, prefer:

~~~kotlin
name = "corpMaven"
credentials(PasswordCredentials::class)
~~~

so Gradle checks automatically and reports missing property names when the repository is used.

**Never `println(providers.environmentVariable(...).get())`** or log values to Gradle output to check whether they were received. Verify via an actual resolution operation once the endpoint and permissions are ready.

## 10. Plugin Repositories Must Be Configured in Settings

When code states:

~~~kotlin
plugins {
    id("org.example.internal.convention") version "1.2.3"
}
~~~

Gradle may need to download the plugin marker and implementation **before the project script is evaluated**. Repositories in `build.gradle.kts` `repositories` do not resolve this plugin.

**settings.gradle.kts**:

~~~kotlin
pluginManagement {
    repositories {
        maven {
            name = "corpPlugins"
            url = uri("https://repo.example.invalid/gradle-plugins")
            credentials(PasswordCredentials::class)

            authentication {
                create<BasicAuthentication>("basic")
            }
        }

        gradlePluginPortal()
    }
}

rootProject.name = "plugin-repository-demo"
~~~

Property names:

~~~text
corpPluginsUsername
corpPluginsPassword
~~~

CI env:

~~~text
ORG_GRADLE_PROJECT_corpPluginsUsername
ORG_GRADLE_PROJECT_corpPluginsPassword
~~~

When a real plugin is applied in the build, even `./gradlew help` may need to contact the plugin repository, so missing credentials can fail the build **before any task actions run**.

If `Plugin ... was not found` occurs despite valid username/password, check plugin ID, version, plugin marker module, Gradle plugin implementation dependencies, URL, and repository order. Do not assume every 404 means a wrong password.

### 10.1. Legacy `buildscript`

Older projects may use:

~~~kotlin
buildscript {
    repositories {
        maven {
            name = "legacyBuildRepo"
            url = uri("https://repo.example.invalid/gradle-buildscript")
            credentials(PasswordCredentials::class)
        }
    }
}
~~~

`buildscript.repositories` serves the buildscript classpath, distinct from both `pluginManagement` and application dependencies. If a project already uses the modern `plugins {}` block, prefer its mechanism rather than mixing both unnecessarily.

## 11. Centralizing Repository Declarations in `settings.gradle.kts`

With multiple subprojects, having every module declare URLs/credentials is hard to audit and error-prone. Gradle supports `dependencyResolutionManagement` in Settings.

**settings.gradle.kts — standalone template configuration**:

~~~kotlin
import org.gradle.api.initialization.resolve.RepositoriesMode

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        mavenCentral {
            content {
                excludeGroup("org.example.internal")
            }
        }

        maven {
            name = "corpMaven"
            url = uri("https://repo.example.invalid/maven/releases")
            credentials(PasswordCredentials::class)

            authentication {
                create<BasicAuthentication>("basic")
            }

            content {
                includeGroup("org.example.internal")
            }
        }
    }
}

rootProject.name = "multi-project-demo"
include(":app")
~~~

**app/build.gradle.kts**:

~~~kotlin
plugins {
    java
}

dependencies {
    implementation("org.example.internal:shared-utils:1.2.3")
}
~~~

With `FAIL_ON_PROJECT_REPOS`, Gradle rejects project repositories that subprojects (or plugins) attempt to add outside Settings. This is a useful control for builds with strict repository policies; if an existing plugin declares a project repository, adjust your strategy rather than disabling protection arbitrarily.

### 11.1. Why Are Group Filters Needed?

A build with **unfiltered** Maven Central and a private repo can query the public repo for internal modules. This leaks package names and increases dependency confusion risk. Two meaningful filters:

~~~kotlin
// Public repository:
content {
    excludeGroup("org.example.internal")
}

// Private repository:
content {
    includeGroup("org.example.internal")
}
~~~

If the organization has subgroups like `org.example.internal.tools`, `includeGroup` matches only exact groups, not subgroups automatically. On Gradle 8.1+, consider `includeGroupAndSubgroups("org.example.internal")` and its corresponding exclude filter. If internal artifacts **must route only to a single repository**, read about `exclusiveContent` in the Gradle documentation.

### 11.2. HTTPS Is Mandatory by Design

Modern Gradle versions reject insecure HTTP repositories by default. Do not enable `isAllowInsecureProtocol = true` as a "quick fix" when transmitting credentials: a network attacker could steal tokens or tamper with downloaded JARs/POMs. If an internal network only has HTTP, request configuring a TLS endpoint/reverse proxy with a system-trusted certificate.

## 12. Publishing Needs a Separate Repository and Write Token

Reading internal dependencies typically uses a read-only token; publishing JARs/POMs requires write permissions.

**build.gradle.kts — example of a Java library project authorized to publish:**

~~~kotlin
import org.gradle.api.credentials.PasswordCredentials
import org.gradle.authentication.http.BasicAuthentication
import org.gradle.api.publish.maven.MavenPublication

plugins {
    `java-library`
    `maven-publish`
}

group = "org.example.internal"
version = "1.0.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }

    repositories {
        maven {
            name = "corpPublish"
            url = uri("https://repo.example.invalid/maven/releases")
            credentials(PasswordCredentials::class)

            authentication {
                create<BasicAuthentication>("basic")
            }
        }
    }
}
~~~

Property names:

~~~text
corpPublishUsername
corpPublishPassword
~~~

CI env:

~~~text
ORG_GRADLE_PROJECT_corpPublishUsername
ORG_GRADLE_PROJECT_corpPublishPassword
~~~

This **is not a command telling you to publish artifacts immediately**. Run publishing jobs only with a real repo URL, valid namespace/version, release policy, approval, and an appropriately scoped write token. You can list tasks to verify structure:

~~~bash
./gradlew tasks --all --console=plain
~~~

With this example, Gradle typically generates a task named like `publishMavenJavaPublicationToCorpPublishRepository`; the exact name depends on the publication/repository names. `publishToMavenLocal` writes only to the local Maven repo and does not prove remote publishing is authenticated.

**Recommendation:** use distinct names for read vs. write repos (`corpMaven` vs. `corpPublish`) and separate token scopes. Never expose publishing tokens to routine PR check builds.

## 13. CI/CD: Passing Secrets to Gradle Without Putting Them in Source

Model:

~~~text
CI secret manager
        |
        v
Trusted job, least privilege
        |
        | ORG_GRADLE_PROJECT_corpMavenUsername
        | ORG_GRADLE_PROJECT_corpMavenPassword
        v
Gradle named PasswordCredentials
        |
        v
HTTPS private Maven repository
~~~

Example **GitHub Actions** workflow triggered only manually, never granting secrets automatically to fork PRs.

**.github/workflows/gradle.yml**:

~~~yaml
name: Build with private dependencies

on:
  workflow_dispatch:

jobs:
  build:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    env:
      ORG_GRADLE_PROJECT_corpMavenUsername: ${{ secrets.PRIVATE_REPO_USER }}
      ORG_GRADLE_PROJECT_corpMavenPassword: ${{ secrets.PRIVATE_REPO_READ_TOKEN }}

    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
      - name: Build
        run: ./gradlew build --console=plain
~~~

**Note:** `PRIVATE_REPO_USER`/`PRIVATE_REPO_READ_TOKEN` must exist in GitHub Actions secrets with proper permissions. Action versions in the example are illustrative; organizations may require pinning actions by commit SHA, restricting network egress, or custom runner policies. Never run unreviewed code on runners holding secrets.

### 13.1. Why Not Use `-P` for Passwords?

Avoid running:

~~~bash
# ANTI-PATTERN: strictly never do this with real secrets.
./gradlew build -PcorpMavenPassword=SECRET_HERE
~~~

Values can leak via shell history, process listings, pipeline logs, or tools recording command lines. Likewise, never use URLs containing `user:password@host`.

Supplying env vars from a secret manager still requires isolating runners, avoiding debug logs, and avoiding `env`, `printenv`, `set -x`, or dumping the full process environment.

### 13.2. Grant Secrets Only to Jobs That Need Them

A job running a formatter or linting Markdown files may not need repository credentials. A job reading dependencies needs only a read-only token. Publishing jobs need a separate write token and likely manual approval. If a pipeline runs code from untrusted PRs, never pass publishing tokens "for convenience".

Even when CI platforms mask secrets, a malicious script can exfiltrate a token to an external endpoint. Protecting **code execution rights on the runner** is just as important as log masking.

## 14. HTTP Authentication and Why Servers Return 401/403/404

| HTTP status / symptom | Possible cause | Resolution |
| --- | --- | --- |
| 401 Unauthorized | Wrong/expired token, credentials not sent, mismatched auth scheme | Check credential type, property names, token, and endpoint |
| 403 Forbidden | Token may be authenticated but lacks read/write access for the artifact group | Check ACLs, scope, namespace, and server policy |
| 404 Not Found | Wrong coordinates/URL, or server hides private resources behind 404 | Check repository path, Maven layout, group/artifact/version, and auth mechanism |
| 407 Proxy Authentication Required | Proxy requires its own auth | Check CI/JVM proxy config; do not confuse with repository username |
| TLS handshake / PKIX | JDK does not trust CA, or proxy performs TLS inspection | Install CA properly per policy, check truststore; never disable HTTPS |
| Missing `<repo>Username`/`Password` | Gradle cannot find project properties | Check repo name, casing, env var presence in process, and Gradle User Home |
| Internal plugin fails to resolve | Private repo only declared in dependency repositories | Add to `pluginManagement.repositories` and verify plugin marker |
| Dependencies resolve, publish returns 403 | Publish credentials differ or lack write permissions | Check `publishing.repositories`, `corpPublish` name, token permissions |
| Personal machine works, CI fails | Local has user `gradle.properties`; CI lacks secrets/network/JDK | Compare non-sensitive configs; never print credentials |

Do not treat HTTP status codes as sole proof. Some servers intentionally return 404 to hide the existence of artifacts an account is unauthorized to view. Some use a reverse proxy or SSO, placing the failure outside the Gradle script.

### 14.1. Preemptive HTTP Basic

By default, Gradle may wait for a server's authentication challenge (401) before sending credentials for some schemes. If a server does not send a standard challenge and server docs confirm Basic auth, declare:

~~~kotlin
authentication {
    create<BasicAuthentication>("basic")
}
~~~

to make Gradle send Basic credentials upfront. Apply only to trusted HTTPS endpoints. If the server requires `Authorization: Bearer ...` or `Private-Token`, Basic is not the solution; choose `HttpHeaderAuthentication`.

### 14.2. Wrong Repo Name or Variable Name

A variable `ORG_GRADLE_PROJECT_corpMavenPASSWORD` is **not equivalent** to `ORG_GRADLE_PROJECT_corpMavenPassword`. The prefix must match exactly, and the property part must match the exact repo name plus `Username`/`Password` or `AuthHeaderName`/`AuthHeaderValue`.

If the file sits in a different Gradle User Home than the running process uses, Gradle will not see the values either. Check `GRADLE_USER_HOME` and file permissions **without displaying file contents**.

### 14.3. Wrong Scope and Lifecycle

Error appears while applying a plugin? -> check Settings `pluginManagement`.
Error when running `compileJava`, `test`, or `dependencies`? -> check project/dependency repositories.
Error when running `publish`? -> check publishing repositories and write token.
Error immediately when running `./gradlew` before Gradle starts? -> likely Wrapper distribution/proxy/TLS.

Do not change every repository block at once; address the scope where the error originates first.

## 15. Gradle Wrapper Authentication Is a Separate Mechanism

The Gradle Wrapper downloads the distribution from `distributionUrl` in `gradle/wrapper/gradle-wrapper.properties` **before Gradle evaluates any project build script**. Therefore, declaring:

~~~kotlin
repositories {
    maven {
        credentials(PasswordCredentials::class)
    }
}
~~~

does not supply credentials for the Wrapper to download the Gradle distribution.

If an organization self-hosts the Wrapper distribution requiring HTTP Basic, Gradle documentation describes dedicated system properties such as `gradle.wrapperUser` and `gradle.wrapperPassword`. Supply them via an approved secret channel, avoiding `user:password` inside `distributionUrl`. When downloading the Wrapper through a proxy or internal repo, also protect TLS and verify the distribution.

Distinguish:

~~~text
Wrapper credential != Maven dependency credential
Plugin credential  != project dependency credential
Publish credential != read-only credential
Proxy credential   != repository credential
~~~

They may be managed by the same organization, yet should not arbitrarily share long-lived secrets.

## 16. Verifying Without Displaying Credentials

### 16.1. Verifying Scripts and Plugin Configuration

~~~bash
./gradlew help --console=plain
~~~

For builds with internal plugins in `plugins {}`, this command may already require the plugin repository. For unused dependency repositories, `help` may **not exercise** authentication.

### 16.2. Resolving a Real Configuration

Once real private URLs and modules are configured:

~~~bash
./gradlew dependencies --configuration compileClasspath --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat dependencies --configuration compileClasspath --console=plain
~~~

This works only if the project has a matching `compileClasspath` configuration and an accessible module. The output shows the dependency graph or resolution error, not confirmation that all publish permissions are valid.

### 16.3. Inspecting Why a Dependency Was Selected

~~~bash
./gradlew dependencyInsight \
  --dependency shared-utils \
  --configuration compileClasspath \
  --console=plain
~~~

The dependency name is an example; replace with an actual module. `dependencyInsight` helps explain version selection, not verify access rights for an unused artifact.

### 16.4. Avoid Uncontrolled Debug Logs

`--info`, `--debug`, `--scan`, network traces, or third-party plugin logs can expose internal details, paths, URLs, and in some cases sensitive values. Never print:

~~~kotlin
// ANTI-PATTERN: strictly never put in a build script.
println(providers.gradleProperty("corpMavenPassword").get())
~~~

If logs must be sent to technical support, inspect and redact them per organizational process. Never assume a plugin always masks all secrets automatically.

## 17. Equivalent Groovy DSL Example

In `build.gradle` using Groovy, the same named credentials mechanism applies:

~~~groovy
import org.gradle.api.credentials.PasswordCredentials
import org.gradle.authentication.http.BasicAuthentication

plugins {
    id 'java-library'
}

repositories {
    mavenCentral {
        content {
            excludeGroup 'org.example.internal'
        }
    }

    maven {
        name = 'corpMaven'
        url = uri('https://repo.example.invalid/maven/releases')
        credentials(PasswordCredentials)
        authentication {
            basic(BasicAuthentication)
        }
        content {
            includeGroup 'org.example.internal'
        }
    }
}

dependencies {
    implementation 'org.example.internal:shared-utils:1.2.3'
}
~~~

This corresponds to project properties `corpMavenUsername` and `corpMavenPassword`; use Gradle User Home or `ORG_GRADLE_PROJECT_*` as appropriate. Groovy DSL does not make hardcoding secrets any safer.

If the server uses a header token, the Groovy equivalent is `credentials(HttpHeaderCredentials)` and `authentication { header(HttpHeaderAuthentication) }`, with the corresponding imports. Do not mix Basic and header auth unless the server genuinely supports both and you understand the chosen scheme.

## 18. Common Errors Classified

| Configuration Mistake | Consequence | Fix |
| --- | --- | --- |
| Password/token in source | Secret enters Git and can be duplicated | Move to user properties/CI secrets and rotate exposed token |
| Only adding `.gitignore` after committing secret | Secret remains in Git history | Revoke secret, assess exposure scope, clean Git history per policy |
| Passing `-Ppassword=value` | Secret may appear on process command line | Use `ORG_GRADLE_PROJECT_*` or user `gradle.properties` |
| Private repo configured with `http://` | Risk of eavesdropping and artifact tampering | Switch to HTTPS with trusted truststore |
| Using Basic for Bearer-only endpoint | HTTP 401/404 | Use `HttpHeaderCredentials`/`Authentication` per docs |
| Wrong casing in env var | Gradle reports missing property | Match exact `name` and property suffix |
| Project deps repo missing from `pluginManagement` | Plugin resolution fails | Declare plugin repository in Settings |
| Using read credential to publish | Usually lacks write permission | Separate publish token, least privilege |
| Not filtering internal group | Internal artifact names may be queried on public Maven | Filter group or use `exclusiveContent` |
| Overusing `--debug`/env dumps | Can expose credentials in logs | Diagnose safely, redact, restrict log access |
| `help` succeeds so assuming auth works | Private repository might not have been hit yet | Test resolving an actual module |
| Expired token | CI builds fail suddenly | Establish rotation and expiration monitoring |
| Overly broad token permissions | Amplifies impact of compromise | Separate read/write tokens per job |
| Using public cache holding secret config files | Risk of secret leaking via cache | Never cache secret files; audit paths/permissions |
| Exposing production tokens on fork PRs | Untrusted code can steal tokens | Protected jobs/environments and withhold secrets |
| Weakening TLS verification to fix PKIX | Loses transport security | Fix CA, truststore, and proxy properly |

## 19. Self-Check Exercises

**Q1:** A repo declares `name = "corpArtifacts"` and `credentials(PasswordCredentials::class)`. Which properties does Gradle look up?

**Answer:** `corpArtifactsUsername` and `corpArtifactsPassword`. In CI, use `ORG_GRADLE_PROJECT_corpArtifactsUsername` and `ORG_GRADLE_PROJECT_corpArtifactsPassword`.

**Q2:** If you have a token, must you always use `HttpHeaderCredentials`?

**Answer:** No. If the server accepts the token as the password in HTTP Basic, use `PasswordCredentials`. If the server requires `Authorization: Bearer ...` or `Private-Token`, use `HttpHeaderCredentials` in the right format.

**Q3:** Downloading dependencies with project `repositories` works, yet an internal plugin reports not found. Why?

**Answer:** Plugin resolution uses Settings `pluginManagement.repositories`, not project dependency repositories.

**Q4:** Should you put passwords in the repo root `gradle.properties` and add the file to `.gitignore`?

**Answer:** No. If the file is tracked or ever committed, `.gitignore` does not remove secrets from history. Use Gradle User Home or a CI secret store.

**Q5:** Does `./gradlew help` succeeding prove private Maven auth works?

**Answer:** Not necessarily. `help` might not resolve the private library. Test an actual configuration/module once the endpoint and permissions are ready.

**Q6:** Gradle reports 403 when publishing while downloads work. Should you switch to a full-admin token?

**Answer:** No. Check policies/ACLs and issue a minimal write token for the publishing job, separate from the read token.

**Q7:** Why can simply putting `mavenCentral()` before a private Maven repo cause issues?

**Answer:** Some requests for internal artifacts can send dependency names to the public repo, increasing dependency confusion and information leakage. Use content filters or `exclusiveContent`.

**Q8:** Is `ORG_GRADLE_PROJECT_corpMavenPASSWORD` correct?

**Answer:** No. For repo `corpMaven`, the suffix must be `Password`: `ORG_GRADLE_PROJECT_corpMavenPassword`.

**Q9:** A repository only has HTTP and requires a token. Should you enable `isAllowInsecureProtocol`?

**Answer:** No. Use a trusted HTTPS/TLS endpoint rather than sending tokens over plaintext HTTP.

**Q10:** The Gradle Wrapper gets 401 downloading a private distribution. Does adding `PasswordCredentials` to project repositories help?

**Answer:** No. Wrapper download occurs before project build scripts are evaluated; it has its own authentication mechanism.

## 20. Project Application Checklist

1. Identify whether you are resolving project dependencies, plugins, publishing, or the Wrapper.
2. Use HTTPS URLs and stable repo names in source, e.g., `corpMaven`.
3. Choose `PasswordCredentials` or `HttpHeaderCredentials` per the server's scheme.
4. Keep secret values outside source: user `gradle.properties` with proper file permissions or a CI secret store.
5. With named credentials, verify exact property names matching the repo name.
6. Never log secrets and never pass them directly via `-P`, `-D`, URLs, or command lines.
7. Use group filters/`exclusiveContent` when needed to avoid querying the wrong repository.
8. Issue separate read and write tokens, restricting which CI jobs/branches/environments use them.
9. Run the Gradle Wrapper, verify configuration, and test resolving a real dependency.
10. On errors, classify by HTTP status, repo scope, group/version, certs/proxy, and token rights.
11. Audit caches/logs/artifacts to ensure no credentials are present; rotate tokens if exposure is suspected.
12. Check documentation matching your exact Gradle Wrapper version before changing APIs or security settings.

**Quick cheat sheet:**

~~~text
Source:      HTTPS URL + repository name + credentials(TYPE) + filters
Secret:      GRADLE_USER_HOME/gradle.properties or CI secret store
Basic:       <repoName>Username + <repoName>Password
HTTP Header: <repoName>AuthHeaderName + <repoName>AuthHeaderValue
CI:          ORG_GRADLE_PROJECT_<propertyName>
Never do:    hardcode secrets / echo tokens / pass tokens via -P
~~~

## 21. Official References

- Gradle — Securing Repositories: https://docs.gradle.org/current/userguide/securing_repositories.html
- Gradle — Supported Repository Protocols / HTTP(S) Authentication: https://docs.gradle.org/current/userguide/supported_repository_protocols.html
- Gradle — Build Environment Configuration / Project Properties: https://docs.gradle.org/current/userguide/build_environment.html
- Gradle — Declaring Repositories: https://docs.gradle.org/current/userguide/declaring_repositories_basics.html
- Gradle — Centralizing Repository Declarations: https://docs.gradle.org/current/userguide/centralizing_repositories.html
- Gradle — Maven Publish Plugin: https://docs.gradle.org/current/userguide/publishing_maven.html
- Gradle — Dependency Verification: https://docs.gradle.org/current/userguide/dependency_verification.html
- Gradle — PasswordCredentials API: https://docs.gradle.org/current/kotlin-dsl/gradle/org.gradle.api.credentials/-password-credentials/
- Gradle — HttpHeaderCredentials API: https://docs.gradle.org/current/kotlin-dsl/gradle/org.gradle.api.credentials/-http-header-credentials/
- Gradle — Configuration Cache Requirements: https://docs.gradle.org/current/userguide/configuration_cache_requirements.html

These `current` links reflect the latest Gradle version at the time of access. For real repositories, always check your **Gradle Wrapper version** and the requirements of your repository manager/CI in use.
