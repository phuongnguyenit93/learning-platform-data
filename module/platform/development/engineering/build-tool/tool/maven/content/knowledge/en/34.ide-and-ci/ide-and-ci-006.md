# Provisioning `settings.xml` and Secrets to CI Scoped by Job Responsibility in Maven

## 1. Purpose and Security Boundaries of a CI Job

A Maven pipeline handles multiple tasks: testing pull requests, downloading private dependencies, building SNAPSHOTs, signing releases, deploying artifacts, and auditing published outputs. **No single job automatically needs every credential.** If you drop the same `settings.xml` containing admin-level tokens into every job, an untrusted Maven plugin, test class, or build script could extract the token.

~~~text
pull_request verify      -> public dependencies; NO deploy tokens
trusted internal build   -> private Maven read-only token only if truly needed
snapshot publish         -> snapshot repository write token
protected release        -> release repository write token, with approval
post-release audit       -> read-only token, verifying JAR/POM/checksums
~~~

**Core principle:** store secrets in a CI secret store/vault and supply them only to the **specific job or step** that needs them, using an identity/role with **least privilege**, expiration, revocation, and auditing. `settings.xml` is where Maven looks up credentials; it is never a reason to commit tokens into `pom.xml`.

This lesson uses Maven 3.9.x and Java 17. GitHub Actions examples use `actions/setup-java@v6` and `actions/checkout@v7` per current documentation. Jenkins and GitLab have different credential injection mechanisms, yet follow the same job/role separation principle.

## 2. What Is Configuration vs. What Is a Secret?

| Data | Can be stored in Git? | Explanation |
| --- | --- | --- |
| `groupId/artifactId/version`, Java release | Yes | Maven metadata, not a password |
| `distributionManagement.repository.id` | Yes | Just a lookup key name, e.g., `corp-release` |
| Public repo endpoint | Potentially | Check whether hostname/path is sensitive |
| Template `settings.xml` with only `${env.VAR}` | Conditionally | Must contain no literal credentials |
| Private package read token | **No** | Only for trusted jobs needing downloads |
| SNAPSHOT/release write token | **No** | Only for the matching repository publisher |
| GPG private key/passphrase | **No** | Only supplied to signing jobs if needed |
| OIDC short-lived token | Never stored | Issued dynamically per policy, expires rapidly |
| `settings-security.xml` master secret | **No** | Legacy Maven 3 encryption does not replace a secret manager |
| Unprivileged dummy test password | Conditionally | Must be clearly fake and never reused |

The `https://repo.example.invalid/` URLs below are **illustrative only**, with no live remote registry. Never publish to Maven Central with fake namespaces or URLs.

## 3. POM and `settings.xml` Have Distinct Roles

**The POM** describes the project, dependencies, plugins, GAV, and the publishing **destination**:

~~~xml
<distributionManagement>
    <repository>
        <id>corp-release</id>
        <url>https://repo.example.invalid/maven/releases/</url>
    </repository>
</distributionManagement>
~~~

**User settings** describe machine/user/CI-runner configuration: `servers`, `mirrors`, `profiles`, `activeProfiles`, `proxies`, and `localRepository`.

~~~xml
<servers>
    <server>
        <id>corp-release</id>
        <username>${env.MAVEN_REPO_USER}</username>
        <password>${env.MAVEN_REPO_TOKEN}</password>
    </server>
</servers>
~~~

Both blocks are **XML fragments**, not standalone files. The Maven Deploy Plugin reads `distributionManagement/repository/id` and looks up server credentials with the matching `id` in settings.

**Distinguish the three places URLs are declared:**

- `<repositories>`: where Maven downloads **project dependencies**.
- `<pluginRepositories>`: where Maven downloads **build plugins**.
- `<distributionManagement>`: where Maven **deploys project artifacts**.

`project.url` is project homepage metadata, **not** a remote deployment endpoint. The POM must never contain usernames or passwords, even when the repository URL is private.

## 4. Where Does Maven Look for `settings.xml`, and What Does `-s` Do?

Maven 3 uses global and user settings, typically:

~~~text
Global:  $MAVEN_HOME/conf/settings.xml
User:    $HOME/.m2/settings.xml
Custom:  mvn --settings /private/job/settings.xml verify
~~~

Global and user settings are merged; user settings take precedence where corresponding sections conflict per Maven rules. In CI, explicitly select per-job user settings:

~~~bash
mvn -B -ntp -s .ci/maven/settings-read.xml clean verify
~~~

Or in long form:

~~~bash
mvn -B -ntp --settings .ci/maven/settings-read.xml clean verify
~~~

`-gs` specifies alternate global settings when needed. `-s` **only selects a file**; it does not isolate the process: Java tests, build plugins, annotation processors, and subprocesses can still read files/env vars accessible to the runner OS user.

**Do not confuse:**

- `.m2/settings.xml`: typically machine/user/runner-specific, may hold credentials.
- `.mvn/maven.config`: project-level CLI options, normally committed, **never place tokens here**.
- `.mvn/jvm.config`: JVM options, **never place tokens here**.
- `.mvn/extensions.xml`: Maven extensions capable of executing code during builds; must be reviewed.

Maven 4 introduces project-settings support and rules that differ from Maven 3; do not copy Maven 3 credential instructions into `.mvn/settings.xml` and assume Maven 4 behaves identically.

## 5. Interpolation: Settings Using Environment Variables

Per the Maven Settings Reference, `${env.MAVEN_READ_TOKEN}` reads from the **Maven process's environment variables**:

~~~xml
<server>
    <id>corp-read</id>
    <username>${env.MAVEN_READ_USER}</username>
    <password>${env.MAVEN_READ_TOKEN}</password>
</server>
~~~

This is **not a literal token**. CI must supply `MAVEN_READ_USER` and `MAVEN_READ_TOKEN` when launching Maven. If a variable is missing or misspelled, authentication will fail.

Common mistakes:

- Settings expect `MAVEN_READ_TOKEN`, while YAML maps `MVN_READ_TOKEN`.
- The token has read access to repo A, while Maven selects repo B.
- Settings define server ID `corp-read`, while the selected repository/mirror has a different ID.
- The pipeline dumps the entire environment for debugging, leaking the token.
- The settings template is clean, yet a self-hosted runner retains `~/.m2/settings.xml` with admin rights from an earlier job.

**Important:** environment variables avoid hardcoding secrets on disk or in Git, yet they **do not protect secrets from code running in the same job**. Secret stores, runner isolation, and source code trust still define the risk boundary.

## 6. Complete `settings-read.xml` for a Trusted Build

Example `.ci/maven/settings-read.xml` containing **only env placeholders**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0
              https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <interactiveMode>false</interactiveMode>

    <servers>
        <server>
            <id>corp-read</id>
            <username>${env.MAVEN_READ_USER}</username>
            <password>${env.MAVEN_READ_TOKEN}</password>
        </server>
    </servers>

    <profiles>
        <profile>
            <id>ci-private-read</id>
            <repositories>
                <repository>
                    <id>corp-read</id>
                    <url>https://repo.example.invalid/maven/private/</url>
                    <releases>
                        <enabled>true</enabled>
                    </releases>
                    <snapshots>
                        <enabled>false</enabled>
                    </snapshots>
                </repository>
            </repositories>
        </profile>
    </profiles>

    <activeProfiles>
        <activeProfile>ci-private-read</activeProfile>
    </activeProfiles>
</settings>
~~~

Explanation:

1. `<server><id>corp-read</id>` binds credentials to the repository with the **same ID**.
2. `<repositories>` provides a source to download dependencies; it is not a deploy destination.
3. `<activeProfiles>` activates the defined settings profile.
4. `snapshots=false` is an **illustrative** policy for this repository; many organizations have a separate snapshot-read repo.
5. The CI token must carry **read permissions on the target namespace**. Naming a variable `MAVEN_READ_TOKEN` does not automatically make the token read-only.
6. Replace `example.invalid` with a real URL before use.
7. If build plugins live in a private repository, consider `<pluginRepositories>`; adding `<repositories>` does not automatically tell Maven where to fetch plugins.
8. This file contains no release/snapshot write credentials, fitting trusted jobs that only download private dependencies.

Do not use these settings on unreviewed public PRs if injecting a read token could expose private packages or secrets to untrusted code.

## 7. Mirrors Change Which ID Is Used for Authentication

When an organization proxies Maven Central and external repos through a mirror:

~~~xml
<mirrors>
    <mirror>
        <id>corp-mirror</id>
        <mirrorOf>external:*</mirrorOf>
        <url>https://repo.example.invalid/maven/public-proxy/</url>
    </mirror>
</mirrors>
~~~

If the mirror requires credentials:

~~~xml
<servers>
    <server>
        <id>corp-mirror</id>
        <username>${env.MAVEN_MIRROR_USER}</username>
        <password>${env.MAVEN_MIRROR_TOKEN}</password>
    </server>
</servers>
~~~

Maven picks the mirror and then uses the **mirror ID** to look up server credentials, not necessarily `central` or the original repository ID. This is a very common cause of HTTP 401 even when the XML contains a valid token.

`external:*` is a Maven mirror-matching pattern for applicable remote external repositories, **not a hostname security allowlist**. Mirror governance requires HTTPS, trusted endpoints, role scopes, access policies, egress controls, and repository metadata checks.

Never reuse a deploy-privileged token as a mirror read credential just because both use the same registry provider.

## 8. Separating Credentials for Snapshots, Releases, and Post-Audit

A POM can declare two publication targets:

~~~xml
<distributionManagement>
    <repository>
        <id>corp-release</id>
        <url>https://repo.example.invalid/maven/releases/</url>
    </repository>
    <snapshotRepository>
        <id>corp-snapshot</id>
        <url>https://repo.example.invalid/maven/snapshots/</url>
    </snapshotRepository>
</distributionManagement>
~~~

| Job | Server ID | Least privilege |
| --- | --- | --- |
| Download private dependencies | `corp-read` | Read packages in intended namespace |
| Publish `1.1.0-SNAPSHOT` | `corp-snapshot` | Write snapshot repository |
| Publish `1.1.0` | `corp-release` | Write release repository |
| Audit published artifact | `corp-read` or public read | Download/verify metadata, checksums |

The Maven Deploy Plugin picks `snapshotRepository` for `-SNAPSHOT` versions when configured; release versions use `repository`. Only the single `server.id` matching the **actual target** needs to be provisioned for that invocation.

Never use a shared generic admin token. The repository manager must enforce read/write permissions and release immutability; `settings.xml` only selects credentials and does not enforce artifact immutability by itself.

## 9. `settings-publish.xml` Exists Only in the Publish Context

For a POM with `distributionManagement.repository.id=corp-release`, the publisher job can use a settings file:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0
              https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <interactiveMode>false</interactiveMode>
    <servers>
        <server>
            <id>corp-release</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_TOKEN}</password>
        </server>
    </servers>
</settings>
~~~

No tokens need to be written into the file: `MAVEN_REPO_USER`/`MAVEN_REPO_TOKEN` are mapped in via the protected job/step. On the registry side, restrict the token to **the exact repository and namespace**. A token named "release" that actually holds super-admin permissions still violates least privilege.

**Critical boundary:** `mvn clean deploy` can run numerous plugins and tests **in the same process environment** as `MAVEN_REPO_TOKEN`. Therefore, only run it on trusted source refs, reviewed build extensions/plugins, properly scoped runners, and approved environments. Step-level secret injection does not automatically make code inside that step safe.

## 10. Maven 3, Java 17 Project Example Requiring No Secrets to Test

Structure:

~~~text
ci-maven-settings-demo/
├── pom.xml
├── src/main/java/org/example/ci/Greeting.java
└── src/test/java/org/example/ci/GreetingTest.java
~~~

The Java code uses no private dependencies, so the verify job only needs Maven Central/approved public repositories. The POM below includes an `.invalid` publish target to demonstrate **mapping**, so you **can run `mvn verify`** but **cannot run `mvn deploy`** until a real registry, user/permissions, and valid release version are configured.

## 11. Complete `pom.xml` for the Demo

File `ci-maven-settings-demo/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.ci</groupId>
    <artifactId>ci-maven-settings-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
    <name>CI Maven Settings Demo</name>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-deploy-plugin</artifactId>
                <version>3.1.4</version>
            </plugin>
        </plugins>
    </build>

    <distributionManagement>
        <repository>
            <id>corp-release</id>
            <url>https://repo.example.invalid/maven/releases/</url>
        </repository>
    </distributionManagement>
</project>
~~~

`GAV = org.example.ci:ci-maven-settings-demo:1.0.0`. The example omits `snapshotRepository` and declares only a release target so the CI publish sample has no mismatch. JUnit `test` does not leak into production runtime.

Maven plugin versions are pinned; `maven-deploy-plugin` does not run during `mvn verify`. Committing a `distributionManagement` URL does not mean CI holds a secret or has published anything. For real Maven Central publishing, sources/Javadoc/signatures and Central publisher policies are also required, so do not treat the demo POM as a complete Central upload template.

## 12. Java Code and Tests — Verifiable Without Credentials

File `src/main/java/org/example/ci/Greeting.java`:

~~~java
package org.example.ci;

public final class Greeting {
    private Greeting() {
    }

    public static String greet(String input) {
        String name = input == null ? "" : input.strip();
        if (name.isEmpty()) {
            name = "guest";
        }
        return "Hello, " + name + "!";
    }
}
~~~

File `src/test/java/org/example/ci/GreetingTest.java`:

~~~java
package org.example.ci;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class GreetingTest {
    @Test
    void trimsName() {
        assertEquals("Hello, Maven!", Greeting.greet(" Maven "));
    }

    @Test
    void defaultsToGuest() {
        assertEquals("Hello, guest!", Greeting.greet("   "));
        assertEquals("Hello, guest!", Greeting.greet(null));
    }
}
~~~

There are two JUnit test methods and three assertions. Java 17 supports `String.strip()`. Run:

~~~bash
mvn --version
java --version
mvn -B -ntp clean verify
~~~

Once Maven resolves plugins/JUnit and tests pass, Maven exits 0. Illustrating a **method call snippet**:

~~~java
System.out.println(Greeting.greet(" Maven "));
~~~

**Exact stdout of that call alone:**

~~~text
Hello, Maven!
~~~

Do not describe this API call snippet as a full `Main` class; the project is a library demo and has no executable JAR manifest for `java -jar`.

## 13. GitHub Actions `verify.yml`: No Deploy Token Provisioned

File `.github/workflows/verify.yml`:

~~~yaml
name: Verify Maven without secrets

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout
        uses: actions/checkout@v7

      - name: Configure JDK 17
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '17'
          cache: maven

      - name: Test
        run: mvn -B -ntp clean verify
~~~

There are no `secrets.*` in the YAML, no release server configured, and no `deploy` call. `permissions: contents: read` scopes the GitHub `GITHUB_TOKEN`; it **does not** automatically restrict an external Maven token if one were mistakenly supplied.

For untrusted fork PRs, keep secrets out of the job. Avoid `pull_request_target` combined with checking out the PR head and running Maven in a context carrying base-repo credentials.

`actions/checkout@v7` and `actions/setup-java@v6` are major tags per current GitHub docs; under strict supply-chain policies, pin Actions to reviewed commit SHAs and update via review. Hosted/self-hosted runners must support the corresponding action/runtime versions.

## 14. GitHub Actions `publish.yml`: Approved Release, Scoped Step

File `.github/workflows/publish.yml`:

~~~yaml
name: Publish Maven release

on:
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: maven-release
  cancel-in-progress: false

jobs:
  publish:
    if: github.ref == 'refs/heads/main'
    environment: maven-release
    runs-on: ubuntu-latest

    steps:
      - name: Checkout approved main
        uses: actions/checkout@v7
        with:
          persist-credentials: false

      - name: Set up JDK and Maven credentials template
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '17'
          server-id: corp-release
          server-username-env-var: MAVEN_REPO_USER
          server-password-env-var: MAVEN_REPO_TOKEN

      - name: Deploy approved release
        env:
          MAVEN_REPO_USER: ${{ secrets.MAVEN_REPO_USER }}
          MAVEN_REPO_TOKEN: ${{ secrets.MAVEN_REPO_TOKEN }}
        run: mvn -B -ntp clean deploy
~~~

**Mandatory configuration outside YAML:**

1. The GitHub repository must define an environment named `maven-release` protected by required reviewers and appropriate branch/tag restrictions per plan; adding `environment:` **does not enable an approval gate by itself**.
2. Secrets `MAVEN_REPO_USER` and `MAVEN_REPO_TOKEN` live on that environment, never in PR verify.
3. The registry grants the write-release token access strictly to **the target namespace/repository** and should forbid overwriting releases.
4. POM `distributionManagement.repository.id=corp-release` must match the server ID; replace `.invalid` with a real repo before running.
5. `main` must be a protected/trusted branch, POM/workflow edits must be reviewed, and release versions must not be re-published.
6. Maven `clean deploy` runs tests/plugins in a step holding secrets. Never run this workflow against an untrusted checkout.
7. After deploy, download and verify the POM/JAR/checksums from the target repository; `BUILD SUCCESS` alone is insufficient.

`workflow_dispatch` plus the `main` ref condition is one control layer; it **does not** replace branch protection or approvals. `concurrency` prevents concurrent deployments, not release mutability.

## 15. `setup-java@v6`: Passed Values Are **Variable Names**, Not Tokens

Per `actions/setup-java@v6` documentation, the newer inputs are:

~~~yaml
server-id: corp-release
server-username-env-var: MAVEN_REPO_USER
server-password-env-var: MAVEN_REPO_TOKEN
~~~

This generates a Maven server entry equivalent to:

~~~xml
<server>
    <id>corp-release</id>
    <username>${env.MAVEN_REPO_USER}</username>
    <password>${env.MAVEN_REPO_TOKEN}</password>
</server>
~~~

Distinguish:

- `${env.MAVEN_REPO_TOKEN}` is **Maven settings interpolation**.
- `${{ secrets.MAVEN_REPO_TOKEN }}` is a **GitHub expression** fetching the secret value into the step's environment.

Never pass the raw secret value directly into `server-password-env-var`: that parameter **expects the name of an env var**. Older `server-username`/`server-password` inputs are deprecated per current docs; prefer the new names in modern workflows.

`setup-java` offers `settings-path` and `overwrite-settings` to control the output path and whether existing settings are overwritten. If a job needs complex corporate proxies/mirrors, decide explicitly whether the action generates the file or you pass custom `-s`; do not silently overwrite runner settings.

## 16. Provision Secrets Only in the Required Step—While Understanding the Limits

**Workflow-level** `env` exposes tokens to multiple jobs; **job-level** `env` exposes them for the entire job; **step-level** `env` restricts them to subprocesses of that step. Step-level is preferred to minimize exposure.

However:

~~~text
step: mvn clean deploy (with MAVEN_REPO_TOKEN)
    validate -> compile -> test -> package -> verify -> deploy
    Maven plugins, Java tests, subprocesses all run in this step
~~~

All of them can read the process environment if permitted. Thus, step scoping **is not a plugin/test sandbox**. You still need reviewed source, protected checkouts, least-privilege tokens, and runner isolation. If a pipeline must build untrusted code, never put deploy secrets in the same process.

Never share a cache or workspace writable by an untrusted PR with a credentialed publisher unless strong artifact integrity/provenance verification is in place.

## 17. Generating Temporary Runtime Settings Without `setup-java`

On a Linux/GitHub runner using `RUNNER_TEMP`:

~~~bash
set -eu
umask 077
mkdir -p "$RUNNER_TEMP/maven-verify"
cat > "$RUNNER_TEMP/maven-verify/settings.xml" <<'XML'
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <interactiveMode>false</interactiveMode>
    <servers>
        <server>
            <id>corp-read</id>
            <username>${env.MAVEN_READ_USER}</username>
            <password>${env.MAVEN_READ_TOKEN}</password>
        </server>
    </servers>
</settings>
XML
chmod 600 "$RUNNER_TEMP/maven-verify/settings.xml"
mvn -B -ntp -s "$RUNNER_TEMP/maven-verify/settings.xml" verify
~~~

`<<'XML'` prevents the shell from expanding `${env.*}`; Maven reads the environment at runtime. This file **only holds server credentials** and does not declare the private repository URL; the URL must be provided by the POM, profile, or mirror.

On non-GitHub CI systems, replace `RUNNER_TEMP` with an appropriately permissioned temporary directory. Never upload temp/home directories as artifacts, never write literal tokens to disk, and never share temp paths between untrusted and release jobs.

When another tool forces rendering a raw token to disk, use restrictive permissions, avoid logs/backups/caches, and clean up immediately after the job. Never run `set -x` or `echo` tokens to debug.

## 18. Credential Origin and `server.id` Collision Risk

An untrusted POM or plugin could deliberately declare a different URL sharing the same server ID as a token held by the runner. In Maven 3.9.x, matching server credentials by ID **must not be treated as a host-bound security boundary**.

Current Maven Settings Reference notes that Maven **3.10.0+** adds credential-origin restrictions. Snippet **only for supporting versions**:

~~~xml
<server>
    <id>corp-release</id>
    <username>${env.MAVEN_REPO_USER}</username>
    <password>${env.MAVEN_REPO_TOKEN}</password>
    <repositoryOrigins>
        <repositoryOrigin>https://repo.example.invalid</repositoryOrigin>
    </repositoryOrigins>
</server>
~~~

This is an origin in scheme/host/port form, not a full repository path. In Maven 3.10+, `maven.repository.credentialScope` offers `origin`, `strict`, and `id` modes per documentation.

**Do not put `repositoryOrigins` into a Maven 3.9.x demo**: unsupported versions may warn on an unknown element and ignore it, creating a false sense of security. Origin restriction is defense-in-depth inside Maven Resolver; a plugin reading credentials or OS environment variables directly can still grab the token.

Foundational controls remain: trusted sources, least-privilege roles, protected environments, restricted network egress, ephemeral runners, and short token lifetimes.

## 19. Maven Password Encryption Does Not Replace a Secret Store

Maven 3 supports password encryption via `settings-security.xml` and a master secret. However, official Maven 3 docs describe this protection as **obfuscation-grade**, insufficient against an attacker able to read both files or execute code as the same user.

Never commit both:

~~~text
.m2/settings.xml
.m2/settings-security.xml
~~~

and claim "it's encrypted so it's safe." CI should pull secrets from a vault or protected CI environment, inject them only at job runtime, use short-TTL tokens, and revoke immediately upon exposure.

Maven 4 introduces a new password encryption mechanism; do not blindly apply Maven 3 steps to Maven 4 without reading the corresponding documentation.

## 20. OIDC and Short-Lived Tokens Where Supported by Providers

GitHub Actions supports OIDC to exchange an ID token with a cloud/identity provider for short-lived access tokens, avoiding long-lived cloud keys in GitHub:

~~~text
trusted CI job (repo/ref/environment claims)
             |
             v
GitHub OIDC ID token
             |
             v
provider validates trust policy and issues scoped role
             |
             v
short-lived token -> exact repository/cloud resource
~~~

The job only needs:

~~~yaml
permissions:
  contents: read
  id-token: write
~~~

**when actually using OIDC**. `id-token: write` allows requesting a token; it **does not grant cloud admin rights**. The provider must validate repository, ref/tag, environment, audience, and role scope.

Do not assume the Maven Deploy Plugin knows how to exchange an OIDC token for Maven registry credentials automatically. You need a provider-supported action/adapter/protocol that maps the resulting access token into settings. If your registry lacks federation support, a secret store with scoped tokens remains the practical path.

## 21. Why Avoid `pull_request_target` with PR Source and Secrets?

A PR can modify `pom.xml`, plugin executions, test sources, build scripts, and workflows—all of which can execute code during Maven builds. If `pull_request_target` has access to base repository secrets and checks out the PR `head` to build, the PR author can attempt code execution with sensitive CI privileges.

Proper flow:

1. PR verify has no deploy secrets and no write GitHub permissions.
2. Carefully review changes to POM/plugins/`.mvn/extensions.xml`/workflows/scripts.
3. Merge into a protected branch or create a trusted release tag per policy.
4. A protected release environment checks the ref, required reviewers, and target repository.
5. The publisher checks out the trusted ref and only then receives credentials.
6. Never consume executable artifacts from an untrusted job in a privileged context without verifying provenance.

For private dependencies, if untrusted PRs are denied read tokens, treat that as a security boundary solved via a trusted validation path rather than bypassing controls with a deploy token.

## 22. Secrets Can Leak Even with Automatic Log Masking

GitHub masks many secret values in logs, yet:

- A token can be exfiltrated over the network without ever appearing in logs.
- Encoded, base64-wrapped, or URL-transformed tokens may bypass masking.
- Plugins or tests can write tokens into JARs, Surefire reports, or build artifacts.
- `env`/`printenv` or shell `set -x` can dump environment variables.
- `mvn -X` debug output can reveal sensitive metadata or system properties.
- Self-hosted runners can leave behind settings files from prior jobs.
- Maven repo caches can retain private artifacts requiring access controls.

**NEVER do these in a secret-bearing job:**

~~~bash
echo "$MAVEN_REPO_TOKEN"
printenv
set -x
mvn -X deploy
~~~

These are listed as **anti-examples**, not commands to run. When debugging 401/403 errors, log only **the server ID, redacted repo URL if sensitive, Maven version, HTTP status, and env var name**—never the secret value.

Avoid passing tokens via `-Dpassword=...` on the CLI whenever possible: process arguments, shell history, and CI logs can capture the value.

## 23. Checking Effective Settings Without Exposing Passwords

Apache Maven Help Plugin provides:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-settings
~~~

With custom settings:

~~~bash
mvn -B -ntp -s .ci/maven/settings-read.xml org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-settings
~~~

Per documentation, `showPasswords` defaults to `false`. **Never enable `-DshowPasswords=true`** in CI or share effective outputs externally when secrets exist. Even with passwords masked, effective settings can expose URLs, proxies, and repo IDs, so use only in trusted debugging contexts.

This checks YAML/settings merging; it **does not** substitute for verifying actual token permissions against the registry.

## 24. Permissions and Rotation at the Repository Manager Level

Naming tokens is not enough. The registry must enforce:

- `corp-read` can only read packages/metadata in approved namespaces.
- `corp-snapshot` can only write snapshot artifacts to the approved repo.
- `corp-release` can only publish to approved release namespaces, with no admin/delete rights.
- GPG signing keys or cloud deploy identities are separate roles, never reusing Maven repo tokens.
- Tokens have expiration/rotation, auditing actor, CI run, repository, and operation.
- Release repositories should forbid overwriting the same version.
- Negative tests exist: read-only cannot deploy; snapshot roles cannot write releases.

When a token leaks, **deleting the secret from GitHub UI is insufficient**: revoke the token at the issuer, inspect audit logs, check artifacts/caches that may have captured the token, follow incident response, and issue a new credential under proper policy. Renaming a secret while keeping the same token value is not rotation.

Never use a generic admin token to "fix" `401`/`403` and leave it there permanently; verify authentication vs. authorization vs. repository immutability policies.

## 25. Common Failures Table

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| PR verify needs deploy token | Workflow shares publish settings/credentials | Split jobs; public or trusted read-only only |
| Maven 401 on private dependency | Wrong env var, server ID, mirror ID, expired token | Check names, scopes, target IDs; never print values |
| Maven 403 on deploy | Token lacks permissions or repo blocks overwrite | Check server-side roles and GAV |
| SNAPSHOT deploys to release endpoint | POM lacks `snapshotRepository` or wrong version | Check effective version / `distributionManagement` |
| Mirror auth fails despite `central` token | Selected mirror ID differs | Server credentials must match `mirror.id` |
| `setup-java` generates settings but token unused | `server-password-env-var` differs from step env key | Match env var name in action input and step |
| `setup-java` overwrites corporate mirror settings | `overwrite-settings` and default path | Configure `settings-path`/`overwrite-settings` intentionally |
| Protected job doesn't wait for reviewer | Environment rules not enabled in GitHub | Configure required reviewers / branch protection |
| Release token present during `mvn verify` | Secrets injected at workflow/job level | Inject only in publisher step/job |
| `-s` used yet tests still see token | Process environment is still shared | Isolate runners/jobs and trusted sources |
| GitHub logs mask secret yet artifacts leak it | Build script writes secrets to files | Halt/revoke, scan artifacts, fix pipeline |
| Maven 3.9 ignores `repositoryOrigins` | Config uses newer Maven feature | Use supporting Maven or drop tag while tightening perms |
| Fork PR cannot access private artifact | Security policy withholds secrets from untrusted PRs | Use trusted follow-up/read-only path, never grant deploy |
| Plugin downloaded from unexpected repo | Unmanaged mirrors/`pluginRepositories` | Restrict repositories/egress, pin plugins |
| Token deleted in CI still works | Not revoked at provider | Revoke and audit registry |
| Self-hosted runner retains prior job's `~/.m2/settings.xml` | Shared home / trust boundary | Ephemeral runners, cleanup, dedicated identities |

**Investigation order:** CI job type → event/ref trust → read vs. write repo need → ID matching → profile/mirror → env mapping → token role/status → Maven version/network/SSL → registry policy.

## 26. Practical Implementation Checklist

- [ ] Every job is classified as public-read, private-read, snapshot-write, release-write, or signing.
- [ ] Untrusted PR jobs have no deploy secrets or GPG private keys.
- [ ] Settings templates contain no literal credentials, only env interpolation.
- [ ] POM `distributionManagement` ID matches the publisher's settings server ID.
- [ ] Mirror ID and private repository ID match properly during resolution.
- [ ] Release and snapshot tokens/roles are never mixed.
- [ ] Protected environments actually enforce required reviewers and branch/tag restrictions.
- [ ] Secrets are injected only into the needed job/step, never blanket workflow env.
- [ ] Trusted sources are reviewed before Maven runs in a secret-bearing job.
- [ ] Build plugins/extensions and workflow actions are pinned/reviewed.
- [ ] Never upload/copy settings, `printenv`, private keys, or tokens into artifacts/caches.
- [ ] Runners never share home directories with untrusted jobs and clean up between runs.
- [ ] Maven 3.9 is not assumed to enforce Maven 3.10+ credential origin binding.
- [ ] OIDC is enabled only where needed, with strict provider trust claims.
- [ ] 401/403 issues are debugged without printing credentials or running `mvn -X`.
- [ ] Revocation/rotation plans and owner/security audit logs exist.
- [ ] Negative tests confirm read-only tokens cannot deploy and snapshot tokens cannot write releases.
- [ ] Release POM/JAR are verified from the target repository after deploy.
- [ ] CI run, source SHA, GAV, checksum, approver, and repo URL are recorded as evidence.

## 27. Self-Check Questions

1. **Should a POM contain usernames/passwords?** No; keep them in a CI secret store and runtime Maven settings.
2. **Is a server ID a token?** No; it is the key linking credentials to a repository or mirror.
3. **Is `${env.MAVEN_REPO_TOKEN}` an actual token value?** No; Maven resolves the value from the environment.
4. **Does `-s` isolate secrets from plugins?** No.
5. **Does mirror authentication require the `central` ID or the mirror ID?** Usually it must match the selected mirror's ID.
6. **Should SNAPSHOT and release share the same token?** No; separate roles and repositories.
7. **Can a PR job without tokens still build public dependencies?** Yes, if network/repositories and plugins are accessible.
8. **Is `actions/setup-java@v6` `server-password-env-var` a secret value or a variable name?** A variable name.
9. **Does `environment: maven-release` automatically require approval?** No; protection rules must be configured.
10. **Does `permissions: contents: read` restrict external Maven tokens?** No.
11. **Do secrets injected only in the deploy step protect against tests/plugins inside that step?** No.
12. **Does Maven 3 password encryption replace a CI vault?** No.
13. **Does Maven 3.9 support `repositoryOrigins` like Maven 3.10+?** Do not assume so.
14. **Does OIDC `id-token: write` automatically grant cloud admin rights?** No; cloud trust policies govern access.
15. **Is `pull_request_target` running PR code with secrets dangerous?** Yes.
16. **Should Maven 401 errors be debugged with `echo "$TOKEN"`?** No.
17. **Is deleting a token in CI enough after a leak?** No; revoke it at the issuer.
18. **Does multi-module `-pl` isolate credentials per module?** No.
19. **Is `BUILD SUCCESS` enough to prove an artifact published properly?** No; inspect the remote POM/JAR/GAV/checksums.
20. **How is least privilege proven?** Server-side role policies and negative permission tests.

## 28. Official Documentation

- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): user/global settings, servers, mirrors, profiles, env interpolation, and credential-origin restrictions in newer Maven.
- [Apache Maven — Configuring Maven](https://maven.apache.org/guides/mini/guide-configuring-maven.html): `distributionManagement` and settings server IDs.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): `repositories`, `pluginRepositories`, `distributionManagement`, build plugins.
- [Apache Maven — Password Encryption](https://maven.apache.org/guides/mini/guide-encryption.html): protection limits of Maven 3 `settings-security.xml`.
- [Apache Maven — Password Encryption Maven 4](https://maven.apache.org/guides/mini/guide-encryption-4.html): migration and new encryption mechanisms.
- [Apache Maven — Maven Deploy Plugin](https://maven.apache.org/plugins/maven-deploy-plugin/): deploy lifecycle and remote repositories.
- [Apache Maven Help Plugin — effective-settings](https://maven.apache.org/plugins/maven-help-plugin/effective-settings-mojo.html): viewing effective settings with passwords masked by default.
- [Apache Maven — Maven Wrapper](https://maven.apache.org/tools/wrapper/): pinning the Maven distribution when a project has a wrapper.
- [GitHub Actions — actions/setup-java](https://github.com/actions/setup-java): Java setup, Maven settings generation, and env vars in current versions.
- [GitHub Actions — setup-java advanced usage](https://github.com/actions/setup-java/blob/main/docs/advanced-usage.md): server IDs, generated settings, publishing.
- [GitHub Docs — Secrets](https://docs.github.com/en/actions/concepts/security/secrets): environment/repository/organization secrets.
- [GitHub Docs — Deployments and Environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments): protected environments and required reviewers.
- [GitHub Docs — OpenID Connect](https://docs.github.com/en/actions/concepts/security/openid-connect): short-lived identity tokens.
- [GitHub Docs — OIDC for Cloud Providers](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-cloud-providers): `id-token: write` and trust policies.
- [GitHub Docs — Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use): CI supply-chain hardening and untrusted inputs.

**Conclusion:** Maven CI needs a `settings.xml` **scoped to the job's responsibility**, not one file holding every credential. Use the POM to declare repositories and deploy targets, Maven settings to link server IDs to env-based secrets, protected CI environments to control when and on which ref secrets are issued, and the repository manager to enforce read/write scopes. Separate secret-free PR verify from trusted read-only builds, snapshot publishing, approved releases, and artifact auditing. On Maven 3.9.x, never treat server ID as a hostname security boundary; combine source trust, isolation, egress controls, short-lived credentials, and rotation. The goal is not merely `BUILD SUCCESS`, but ensuring **no job holds permissions beyond its scope**.
