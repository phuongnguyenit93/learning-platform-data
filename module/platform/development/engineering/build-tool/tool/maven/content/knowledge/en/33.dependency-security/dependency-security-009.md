# Avoiding Token or Password Exposure Through POMs, Logs, and Reports in Maven

## 1. Why is credential protection part of dependency security?

In **Dependency Security**, Maven needs to connect to repositories to download dependencies, plugins, and occasionally to publish artifacts. Private Maven repositories (Nexus Repository, Artifactory, GitHub Packages, internal services...) typically require **usernames/passwords, access tokens, or short-lived credentials**.

If a credential is placed in the wrong location or printed to diagnostic output, it can leak through **three main paths**:

1. **POM and source control**: `pom.xml`, `.mvn/maven.config`, profiles, Git history, source JARs, resource files, or committed configuration.
2. **Maven, plugin, and CI logs**: Maven `-X` debug output, `-e` stack traces, commands with `-Dsecret=value`, process listings, shell history, HTTP URLs containing usernames/tokens, exceptions, `System.out.println`, or CI step logs.
3. **Reports and artifacts**: Surefire XML/text reports, HTML test/site reports, dependency or plugin outputs, SBOM/security reports, crash dumps, archived workspaces, screenshots, and ticket attachments.

**The goal is not merely "don't write passwords directly in the POM".** You must manage the entire secret lifecycle: **issue with least privilege → inject into the right job/tool → never print or package → protect logs/reports → revoke/rotate upon suspicion**.

Ideal flow:

```text
Private Maven repository
         ^
         | authenticated HTTPS
         |
Maven Resolver / Deploy Plugin
         ^
         | server id + credentials
         |
user/CI settings.xml  <---- CI secret store / short-lived credential
         ^
         | server <id> matches repository or mirror id
         |
POM contains only repository id and credential-free URL
         |
         +-- Git: only source and non-secret configuration
         +-- Log: only non-sensitive status
         +-- Report: secrets excluded before sharing
```

This lesson is based on Maven 3.9.x and Java 17, while explaining security improvements in Maven 3.10+/Maven 4. Examples **contain no real credentials** and do not require logging in or deploying to external systems.

## 2. Distinguishing which values are secrets

| Value | Usually a secret? | How to handle |
| --- | --- | --- |
| `repository id` such as `team-releases` | No, though it may reveal org structure | Keep in POM if allowed; do not treat as a token |
| URL `https://repo.example.invalid/maven/releases/` | Contains no credential; internal endpoints may be sensitive | Keep URL separate from tokens; review before sharing |
| Git commit SHA, Maven GAV | Not a secret by default | Log for traceability if policy allows |
| Deployment username | May be sensitive information | Do not print casually or hardcode |
| Password/token/API key | **Yes** | CI secret store/secret manager, least privilege, never print |
| `Authorization: Bearer ...` | **Yes** | Never log header in logs/reports |
| HTTP Basic Base64 of `username:token` | **Yes** | Base64 is encoding, not encryption |
| Password encrypted with Maven 3 mechanism | **Still must be protected** | Never commit or share as public data |
| Private SSH key/GPG signing key | **Yes** | Key store/agent, strict file permissions |
| Maven Central dependency version/checksum | Usually not | Typically public, yet source must still be verified |
| Clearly non-credential test fixture | No | Never accidentally use a real secret in tests |

**A string is safe only when it truly grants no access.** Never label a live token as a "sample token" and put it in documentation. In this lesson's examples, the `example.invalid` domain and JUnit fixture strings are **non-functional and represent no real tokens**.

## 3. Dangerous anti-pattern: secrets directly inside `pom.xml`

A configuration to avoid:

```xml
<!-- ANTI-PATTERN: do not use in real projects -->
<repositories>
    <repository>
        <id>private-libs</id>
        <url>https://account:DEMO_NOT_A_REAL_SECRET@repo.example.invalid/maven/</url>
    </repository>
</repositories>
```

`DEMO_NOT_A_REAL_SECRET` is strictly an **inert illustrative fixture**. The danger lies in **embedding credentials inside the URL**, not the specific placeholder string.

Risks include:

- The POM is committed, forked, reviewed, and stored in Git history and pull-request diffs.
- Some Maven artifacts include POM metadata, potentially distributing the secret with the artifact.
- Maven, debug logs, or errors may print the full URL or resolved URL.
- CI, scanners, and IDE plugins read, back up, and cache POMs.
- Git history retains the old value even after you delete the line in a new commit.

Also avoid:

```xml
<!-- ANTI-PATTERN: secret literal inside Maven properties -->
<properties>
    <internal.api.token>DEMO_NOT_A_REAL_SECRET</internal.api.token>
    <internal.repo.password>DEMO_NOT_A_REAL_SECRET</internal.repo.password>
</properties>
```

Never use `<properties>` as a secret vault. Maven property interpolation can carry the value into plugin configurations, generated resources, reports, or the effective POM.

### 3.1. Proper POM: keep only credential-free repository IDs and URLs

Download repository example:

```xml
<repositories>
    <repository>
        <id>team-private-read</id>
        <url>https://repo.example.invalid/repository/maven-group/</url>
        <releases>
            <enabled>true</enabled>
        </releases>
        <snapshots>
            <enabled>false</enabled>
        </snapshots>
    </repository>
</repositories>
```

Publication destination example (another section in the POM, **only for projects authorized to deploy**):

```xml
<distributionManagement>
    <repository>
        <id>team-releases</id>
        <url>https://repo.example.invalid/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
        <id>team-snapshots</id>
        <url>https://repo.example.invalid/repository/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
```

**Two distinct concepts**:

- `<repositories>` and `<pluginRepositories>` define where to **download** dependencies and plugins.
- `<distributionManagement>` defines the **upload/publish** target for Maven Deploy Plugin.
- `<mirrors>` in `settings.xml` can override download endpoints; mirrors do not automatically alter deployment targets.
- `<servers><server><id>...` links repositories or mirrors to credentials in the user/CI environment.

**A repository ID is not a token.** The ID lets Maven pick authentication configuration; the actual secret must be supplied elsewhere.

## 4. Using `settings.xml` for authentication

Maven supports user settings at `${user.home}/.m2/settings.xml`, typically `~/.m2/settings.xml` on Unix/macOS. This file belongs to **the environment/machine**, not project source code.

An example free of literal secrets:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <servers>
        <server>
            <id>team-private-read</id>
            <username>${env.MAVEN_READ_USER}</username>
            <password>${env.MAVEN_READ_TOKEN}</password>
        </server>
        <server>
            <id>team-releases</id>
            <username>${env.MAVEN_DEPLOY_USER}</username>
            <password>${env.MAVEN_RELEASE_TOKEN}</password>
        </server>
        <server>
            <id>team-snapshots</id>
            <username>${env.MAVEN_DEPLOY_USER}</username>
            <password>${env.MAVEN_SNAPSHOT_TOKEN}</password>
        </server>
    </servers>
</settings>
```

**This is a user/CI settings template**—do not commit it to Git. Environment variables must be supplied by a real secret manager when the job needs them.

### 4.1. IDs must match exactly

| Operation | ID in POM/settings config | Server config to match |
| --- | --- | --- |
| Download private dependency | `team-private-read` | `servers/server/id = team-private-read` |
| Deploy release | `team-releases` | `servers/server/id = team-releases` |
| Deploy SNAPSHOT | `team-snapshots` | `servers/server/id = team-snapshots` |
| Download via mirror | Effective mirror ID | Server ID usually must match the mirror ID used by Resolver |

If the repository URL is right yet the ID mismatches, Maven may **fail to pick up the credentials**, causing 401/403. Never "fix" this by moving passwords from settings into the POM.

### 4.2. Environment interpolation in settings

Maven Settings Reference supports interpolating environment variables via:

```text
${env.MAVEN_READ_TOKEN}
```

and Java system properties such as `${user.home}`. However, **properties defined in a `settings.xml` profile cannot be used to interpolate other parts of `settings.xml`** in that manner.

Actual values can be supplied by the shell or CI secret manager. If a variable is missing, the outcome may be resolution/authentication failure or an unsubstituted literal; diagnose inside a secure environment, **never echoing the value** to debug.

### 4.3. File permissions and paths

On Unix/macOS:

```bash
chmod 700 ~/.m2
chmod 600 ~/.m2/settings.xml
```

Apply only to **your own settings file** when it exists and policy allows. In CI, generate temporary config files readable only by the job and delete them securely per runner lifecycle.

On Windows, use NTFS ACLs to restrict read access; `chmod` has no equivalent mechanism in Windows PowerShell.

**Never commit `settings.xml` containing credentials to Git.** The Maven local repository directory is also not a long-term secret vault; plugins can write unexpected metadata/caches, so restrict access to build machines.

### 4.4. Maven 4 project settings: not a place for passwords

Maven 4 supports project-level `.mvn/settings.xml`, yet **ignores user-specific credentials in project settings**, per the Settings Reference. Do not use a repository-committed file to "share configuration with tokens" across the team. User/CI secret settings must still stay outside the source tree.

## 5. Maven 3 password encryption does not replace a secret manager

Maven 3.x provides password encryption via `--encrypt-master-password` and `--encrypt-password`, using `settings-security.xml`.

**However, official documentation describes this protection as obfuscation-grade**, not a substitute for secrets management or file permissions. Anyone able to read both encrypted values and the master material can decrypt them.

When using Maven 3:

1. Avoid passing passwords directly as command-line arguments to the encryption commands.
2. Use interactive input per supported versions.
3. Protect `settings.xml`, `settings-security.xml`, and any editor backups/history.
4. Never commit encrypted credentials or master configurations into a repository.
5. In CI, prefer short-lived tokens issued by a secret manager with ephemeral generated settings rather than treating encrypted literals as "safe to make public".
6. If a build machine is compromised, **Maven 3 encryption cannot prevent the active token from being extracted**.

Maven 4 introduces stronger password encryption and the `mvnenc` tool with dispatchers and master-key sources. Per Maven 4 documentation, commands include:

```bash
mvnenc init
mvnenc diag
```

These commands belong to Maven 4 and its encryption setup, **not Maven 3**. When migrating versions, consult Maven 4 docs for `settings-security4.xml` and master-key management.

**Rule:** encrypting values on disk is one defense layer, **not license to print them in logs, distribute settings files, or issue overly broad tokens**.

## 6. Never pass tokens via Maven CLI arguments

Anti-pattern:

```bash
# DO NOT RUN: can leak into shell history, process list, and CI logs
mvn deploy -Drepository.password=DEMO_NOT_A_REAL_SECRET
```

The placeholder grants no access. If replaced with a real token, risks include:

- Shell history records the full command line.
- Operating system process listings can expose arguments.
- CI records command parameters as logs/metadata.
- Maven and plugins may echo user properties in debug logs or exceptions.
- Maven Surefire may forward user/system properties into forked test JVMs.
- Commands pasted into issues/tickets/chat broaden exposure.

Also avoid `-Dtoken=...`, `-Dpassword=...`, or secrets inside `MAVEN_OPTS`, `JAVA_TOOL_OPTIONS`, `.mvn/maven.config`, or `.mvn/jvm.config`. Several `.mvn/*` files are committed with the project, and JVM command-line flags can be visible via process inspection.

**Alternative:** bind credentials to server IDs in **user/CI `settings.xml`**, pulling values from a CI secret manager via env interpolation. Plugins that do not use Maven server authentication should use their official secret mechanisms (credential provider, env var name, secret file), never turning tokens into POM properties.

### 6.1. Environment variables also need protection

Environment variables **are not a vault**:

- Child processes or code running in the same job can read env vars.
- Debuggers, crash dumps, telemetry, and malicious plugins can harvest env vars.
- If a shell prints variables or runs `env`/`printenv`, they leak.
- On shared runners, OS privileges and job isolation matter greatly.

Therefore **supply env vars only to the exact step needing them** on a trusted runner. Never pass secrets to untrusted pull-request jobs or attacker-controlled scripts.

### 6.2. Never embed credentials in URLs

Avoid:

```text
https://username:DEMO_NOT_A_REAL_SECRET@repo.example.invalid/repository/releases/
scm:git:https://username:DEMO_NOT_A_REAL_SECRET@git.example.invalid/team/repo.git
```

These URLs can be recorded in POMs, Git configs, process logs, exceptions, or reports. Use clean URLs and separate authentication mechanisms such as server settings, SSH agents, or SCM provider credential stores.

**Never send tokens in query strings** like `?access_token=...`; proxies, access logs, monitoring, and reports may log the full URL.

## 7. Maven logs: minimize data rather than relying solely on redaction

A log can inadvertently contain:

```text
[INFO] Downloading from team-private-read: https://repo.example.invalid/...
[ERROR] Authentication failed for server team-releases
[DEBUG] ... plugin configuration / system properties ...
```

These lines only **illustrate formatting**, not actual logs. URLs or server IDs might not be secrets themselves yet can still reveal internal topology.

### 7.1. Maven flags to distinguish

| Maven option | Effect | Security assessment |
| --- | --- | --- |
| `-B` / `--batch-mode` | Disables interactive prompts | Useful in CI; **does not hide secrets** |
| `-ntp` | Suppresses download transfer progress | Reduces noise; **not redaction** |
| `-q` | Quiet mode | Reduces logs; **does not guarantee no leaks** |
| `-e` | Error stack traces | Can expose plugin/config/path details |
| `-X` | Full debug logging | **Use only in controlled environments**; easily exposes sensitive config |
| `-s /path/settings.xml` | Selects settings file | Enables isolated CI settings; path may still print |
| `-D...` | Passes user property | Never use to carry secret values |

**Never treat `mvn -q` as sufficient protection to publish raw logs publicly.** Maven plugins and custom scripts can print whatever inputs they receive directly.

### 7.2. Debugging 401/403 without printing tokens

Reading errors:

- **401 Unauthorized**: missing/invalid credentials, auth challenge, or mismatched server ID config.
- **403 Forbidden**: account lacks permission or blocked by repository policy.
- **404/400/409**: wrong URL, version policy, conflict/redeploy forbidden, etc., depending on server.

Check in order:

1. Effective repository ID and URL **contain no userinfo/tokens**.
2. `settings.xml/servers/server/id` matches the required ID.
3. The CI job actually received the secret **in that exact step** (check variable presence without printing its value).
4. The token is unexpired and has the narrowest scope fitting the operation (read vs. publish).
5. The repository manager still exists, and snapshot/release policies and origin bindings match.
6. Share status codes, non-sensitive error codes, and sanitized log excerpts.
7. If deep debugging is required, run in an **ephemeral private runner**, never posting raw `-X` output publicly.

**Never ask a user to send their password/token so you can "help inspect it".** Even a screenshot with a manually blurred password can leak via another tab or clipboard; share configurations with secrets completely stripped instead.

## 8. `help:effective-settings` and `help:effective-pom`: useful but require control

Two common commands:

```bash
mvn help:effective-pom
mvn help:effective-settings
```

- `help:effective-pom` shows the POM after inheritance/profiles/interpolation and can contain URLs, plugin properties, or sensitive config values if secrets were misplaced.
- `help:effective-settings` shows merged settings; Maven Help Plugin **masks passwords by default**, yet still reveals servers, URLs, profiles, and proxy endpoints.
- Maven Help Plugin has a **`showPasswords=true`** option to reveal passwords. **Never enable it in CI or when preparing logs to share externally.**
- Other reports or older Maven plugin versions may not redact like Help Plugin, so never assume "Maven always masks every secret".

Lower-noise inspection commands:

```bash
mvn -B -ntp help:effective-pom
mvn -B -ntp help:effective-settings
```

**Run in a private environment and inspect the output before sharing.** Never assume stdout from these commands is automatically safe to attach to tickets, upload as CI artifacts, or paste into forums.

### 8.1. Subtle signs of leakage

A credential can appear in many forms:

- URL-encoded: special characters percent-encoded.
- Base64 HTTP Basic: trivially decoded.
- Prefixes/suffixes or truncated tokens in logs.
- JSON/XML-escaped strings.
- Authorization headers, cookies, or proxy credentials.
- Key-value pairs like `password=...` and `token=...`.
- Stack-trace exception messages containing request URLs.
- Artifact metadata or generated resources.
- Token hashes: rarely needed in logs and still risky if tokens are weak or correlated.

**Automated masking cannot catch every variant.** Prioritize **never writing credentials into logs in the first place** over trying to search-and-replace strings afterward.

## 9. Test reports: Surefire can carry secrets

Maven Surefire Plugin runs unit tests at `test` and typically writes:

```text
target/surefire-reports/
    TEST-dev.course.SafeDiagnosticsTest.xml
    dev.course.SafeDiagnosticsTest.txt
```

CI may archive, retain long-term, or attach these files to PRs. Depending on configuration and plugin version, reports can capture:

- Test case names, status, and duration.
- Captured `system-out` / `system-err` or console output.
- Exception messages and assertion expected/actual values.
- Failure stack traces.
- Test JVM properties and environment-derived config passed as system properties.
- Workspace paths, URLs, hostnames, classpaths, and other build metadata.

**Do not assume every env var automatically enters the XML**, yet **any secret forwarded into a system property, printed to stdout/stderr, or embedded in an exception can enter the report**.

### 9.1. Test log anti-patterns

Java anti-pattern:

```java
// ANTI-PATTERN, never use a real token here:
System.out.println(System.getenv("MAVEN_READ_TOKEN"));
```

And a dangerous Surefire configuration when the variable holds a secret:

```xml
<!-- ANTI-PATTERN: can leak secret into JVM properties/reports -->
<systemPropertyVariables>
    <access.token>${env.MAVEN_READ_TOKEN}</access.token>
</systemPropertyVariables>
```

**Even when Maven Resolver needs a token to download artifacts, unit tests rarely need that token.** Never pass repository read credentials into `systemPropertyVariables` of the test JVM without a valid requirement and strict report controls.

### 9.2. Uploading reports is not a harmless action

For example, if a workflow includes:

```yaml
- name: Upload test reports
  uses: actions/upload-artifact@v4
  with:
    name: surefire-reports
    path: target/surefire-reports/
```

the reports are stored and downloadable per artifact retention permissions. **Before uploading, ensure tests never write secrets into XML/txt files**, and apply proper access controls and retention. A failing CI job uploading reports for debugging does not make them public by itself, yet permissions must be configured explicitly per platform.

**Never add `-DtrimStackTrace=false` or enable debug logs in tests handling credentials and then upload full logs.** Minimize data at the source and review before sharing.

## 10. Java 17 example: diagnostics that do not print credentials

The lab goal is teaching **how to display safe status** instead of printing raw tokens, using runnable code and tests verifying that the fixture token never appears.

### 10.1. Maven project structure

```text
secret-hygiene-lab/
├── pom.xml
└── src/
    ├── main/java/dev/course/
    │   ├── SafeDiagnostics.java
    │   └── App.java
    └── test/java/dev/course/
        └── SafeDiagnosticsTest.java
```

**This project never logs into any real repository.** Maven downloads JUnit/plugins from repositories accessible in your environment, while the Java demo accepts only **synthetic values inside tests** to illustrate safe logging.

### 10.2. Complete `pom.xml`

Create `secret-hygiene-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.course</groupId>
    <artifactId>secret-hygiene-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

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
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.4.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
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
        </plugins>
    </build>
</project>
```

The project has no `<distributionManagement>` because the lab **never deploys**. There is no reason to provision publishing tokens for a lesson on preventing leaks.

### 10.3. `SafeDiagnostics.java`

Create `src/main/java/dev/course/SafeDiagnostics.java`:

```java
package dev.course;

public final class SafeDiagnostics {
    private SafeDiagnostics() {
    }

    public static String summary(
            String repositoryId,
            String username,
            String token) {
        if (repositoryId == null ||
                !repositoryId.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException(
                    "Repository identifier is invalid");
        }

        boolean hasCredentials =
                username != null && !username.isBlank()
                && token != null && !token.isBlank();

        return "Repository=" + repositoryId
                + "; credentialsConfigured=" + hasCredentials;
    }
}
```

Design notes:

- The method accepts username/token yet **never concatenates them into the output string** and never calls `toString()` on a credential object.
- It prints only the boolean status `credentialsConfigured`.
- Repository ID characters are constrained to prevent newline/control characters in output, reducing log injection on the ID.
- The invalid-ID error message does not echo the input.
- This is a **log hygiene demo**, not a full authentication client or redaction library.

Some organizations consider even "whether credentials are present" sensitive. In that case, log only a generic status such as `Repository connection configured` per policy, or omit logging entirely.

### 10.4. `App.java`

Create `src/main/java/dev/course/App.java`:

```java
package dev.course;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println(
                SafeDiagnostics.summary(
                        "demo-releases", null, null));
    }
}
```

Exact stdout:

```text
Repository=demo-releases; credentialsConfigured=false
```

The example's `main` does not read tokens from env vars, so stdout never depends on secrets present on the learner's machine.

### 10.5. `SafeDiagnosticsTest.java`

Create `src/test/java/dev/course/SafeDiagnosticsTest.java`:

```java
package dev.course;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

class SafeDiagnosticsTest {
    @Test
    void doesNotPrintFixtureSecret() {
        String syntheticValue = "FIXTURE_ONLY_NOT_A_REAL_CREDENTIAL";
        String output = SafeDiagnostics.summary(
                "team-releases", "fixture-user", syntheticValue);

        assertEquals(
                "Repository=team-releases; credentialsConfigured=true",
                output);
        assertFalse(output.contains(syntheticValue));
        assertFalse(output.contains("fixture-user"));
    }

    @Test
    void reportsMissingCredentials() {
        assertEquals(
                "Repository=demo-releases; credentialsConfigured=false",
                SafeDiagnostics.summary(
                        "demo-releases", null, null));
    }

    @Test
    void rejectsUnsafeRepositoryId() {
        assertThrows(
                IllegalArgumentException.class,
                () -> SafeDiagnostics.summary(
                        "bad\nid", "fixture-user", "fixture-only"));
    }
}
```

**There are 3 JUnit 5 tests.** The string `FIXTURE_ONLY_NOT_A_REAL_CREDENTIAL` is a test-only fixture granting access to no system whatsoever, not a real token. The test deliberately **never prints `syntheticValue` to stdout/stderr**. Never turn the fake-fixture pattern into embedding **real passwords** in test source code.

**Unit test limitation:** this test proves only that `summary` does not include the fixture value in its returned string. It **does not prove** that Maven, CI, third-party plugins, or HTTP clients in a real project have no other leak paths.

## 11. Running the example and inspecting reports

From the `secret-hygiene-lab` directory:

```bash
mvn -version
mvn -B -ntp clean verify
java -cp target/classes dev.course.App
```

With JDK 17+/Maven/JUnit plugins resolved successfully:

- Compiler creates `target/classes`.
- Surefire runs 3 tests with no failures or errors.
- Maven creates an ordinary JAR at `target/secret-hygiene-lab-1.0.0-SNAPSHOT.jar`.
- The application prints exactly one line:

```text
Repository=demo-releases; credentialsConfigured=false
```

Indicators in the Maven log:

```text
Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

This is an **abbreviated log**, not verbatim output of a specific run.

Typical reports:

```text
target/surefire-reports/TEST-dev.course.SafeDiagnosticsTest.xml
target/surefire-reports/dev.course.SafeDiagnosticsTest.txt
```

**Safety check:** inspect reports on a private machine/runner to confirm no **real credentials** exist before publishing. The fixture in this lesson grants no access. Never look solely at PASS status: a test can PASS while still printing a secret to console if test or production logging is flawed.

Running a JAR via `java -jar` requires a `Main-Class` manifest or dedicated plugin; this POM configures neither. The right command is `java -cp target/classes dev.course.App`.

## 12. Avoiding secrets in source/resources and packaged JARs

Another very real mistake is credentials in files bundled into artifacts:

```text
src/main/resources/
    application.properties
    config.yml
    service-account.json
    credentials.txt
```

Maven Resources Plugin copies resources into `target/classes`, and JAR Plugin packages them into the JAR. If they contain real tokens, **the secret becomes part of the artifact**.

Example configuration to avoid:

```properties
# ANTI-PATTERN; never write real tokens into resources
maven.repo.token=DEMO_NOT_A_REAL_SECRET
```

Solutions:
- Separate runtime secrets from packaged resources.
- Package only non-sensitive defaults/key names; retrieve secrets from a runtime secret store when truly needed.
- Never let build plugin resource filtering copy `${env.MAVEN_READ_TOKEN}` into output.
- Keep example template files non-secret (field names, descriptions), never granting credentials.
- If using Spring Boot or another framework, understand its externalized configuration rules and control where packages/scanners read from.
- Inspect **JAR/WAR/ZIP files after building**, not just source folders.
- Watch `-sources.jar`, site/report/Javadoc outputs, and Docker build contexts, which may include files excluded from the runtime JAR.

### 12.1. Inspecting artifact contents without leaking

List archive entries:

```bash
jar tf target/secret-hygiene-lab-1.0.0-SNAPSHOT.jar
```

This command does not print file payloads, though entry names/paths themselves can still be sensitive in real projects. If unexpected files appear, inspect contents in a private environment; **never attach the full archive to a public ticket**.

Key lesson: **`.gitignore` only stops Git from tracking untracked files; it does not stop Maven from packaging files inside `src/main/resources`**. Govern both Git and packaging.

## 13. `.gitignore` and Git history

An illustrative `.gitignore`:

```gitignore
# Build outputs and local secrets
target/
.env
.env.*
!.env.example
*.local.properties
.local-secrets/
*.log
```

This is only **preventive**. Not every project should ignore all `*.log` files if there are legitimate test fixtures/log examples; tailor to your repo structure.

**Important:** if a file containing a token **was ever committed**, adding it to `.gitignore` does not remove it from Git history, remote clones, CI caches, or mirrors. Proper response when a secret has leaked is covered in the incident response section.

Never create an `.env.example` containing a live "temporary shared" password. Example files should contain only **variable names, formats, and secret-store instructions**, never live access data.

### 13.1. Pre-commit checks

Review checklist:

- POM contains no credentials or URL userinfo.
- No literal `password`, `accessKey`, or `token` paired with real values.
- No private keys, certificate signing keys, or service-account JSONs in resources.
- `.mvn/maven.config` and `.mvn/jvm.config` contain no secrets.
- Git diff adds no local configuration files.
- Secret scanner executed on changes/history per policy.
- Post-build JAR/ZIP/sources/reports contain no credential-granting data.

**Never rely solely on searching for the keyword `token`**: variable names or values may avoid those words, be encoded, split, or read by another plugin.

## 14. CI/CD: injecting credentials into the right job without printing them

A GitHub Actions template for an **authorized release job** (never run on pull requests):

```yaml
name: Publish Maven release
on:
  push:
    tags:
      - 'v*'

permissions:
  contents: read

jobs:
  publish:
    runs-on: ubuntu-latest
    environment: release
    steps:
      - name: Checkout
        uses: actions/checkout@v7

      - name: Set up Java and Maven credentials
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '17'
          cache: maven
          server-id: team-releases
          server-username-env-var: MAVEN_DEPLOY_USER
          server-password-env-var: MAVEN_RELEASE_TOKEN

      - name: Verify and deploy
        env:
          MAVEN_DEPLOY_USER: ${{ secrets.MAVEN_DEPLOY_USER }}
          MAVEN_RELEASE_TOKEN: ${{ secrets.MAVEN_RELEASE_TOKEN }}
        run: mvn -B -ntp clean deploy
```

**This is an illustrative workflow, not an executed command.** It assumes:
1. The POM **already has a release version** and `distributionManagement/repository/id = team-releases` with a valid URL.
2. GitHub's `release` environment is configured with proper approval/protection policies.
3. Repository/environment secrets are provisioned securely.
4. Runner versions are compatible with the Actions referenced.
5. Required organizational plugins, signing, and quality gates exist in the Maven lifecycle/CI.

**Important `setup-java@v6` behavior:** `server-username-env-var` and `server-password-env-var` accept **environment variable NAMES**, not secret values. The action generates user settings referencing `${env.MAVEN_RELEASE_TOKEN}`; the secret value is injected only in the step running `mvn deploy`.

Never enable release secrets on fork/untrusted PR jobs. GitHub Actions normally withholds repository/environment secrets from fork PRs; **never write workarounds to pass secrets into untrusted PR checks**. Run a `mvn verify` job without publish credentials on PRs.

### 14.1. CI masking is only a safety net

CI platforms can mask known secrets in logs, yet masking is **not guaranteed** to catch:

- Tokens transformed via Base64 or URL encoding.
- Secrets split into multiple chunks.
- Prefixes/suffixes printed across lines.
- Exceptions, proxies, or downstream logs in external systems.
- Uploaded report files.
- Build tools writing secrets into artifacts or metadata.

GitHub provides `::add-mask::` for dynamically generated runtime values, which must be called **before any log prints the value**; even the masking step itself must be operated safely. Far better is **never printing tokens**, limiting debug verbosity, and granting only necessary privileges.

### 14.2. Least privilege and lifetime

- Dependency download token: **read-only** on required repositories.
- SNAPSHOT deploy token: writes only to the snapshot hosted repository.
- Release token: writes only to release/staging repositories after approval.
- Never reuse a single repository-manager admin account across all CI jobs.
- Prefer short-lived credentials and workload identity/OIDC where supported by target systems.
- Bind release secrets to protected environments; never use on arbitrary PRs.
- Never pass secrets to untrusted third-party build plugins or CI actions.
- Pin tool versions and review build extensions, since code running in CI with runner privileges can read env vars and settings.

**A secret manager cannot protect a token once you hand it to an untrusted process.** Protect the source, CI actions, and plugin supply chain simultaneously.

## 15. Maven 3.10+/4 repository origin binding

A subtle risk: a credential in `settings.xml/server/id` is used by Maven Resolver to access a repository. If repository/mirror configuration shifts the URL to an attacker-controlled host, credentials could be sent to the wrong destination under older configurations/versions.

Newer Maven versions add **repository credential origin binding**:

- Maven 3.10+ supports binding server credentials to known/configured origins.
- Maven 4 expands and updates rules in the Settings Reference; Maven 4 defaults to `maven.repository.credentialScope=origin`, also supporting `strict` or `id`.
- A server without an origin binding in strict mode can be ignored rather than blindly handed credentials.
- Plugins that **read settings server credentials directly** outside Resolver may not receive the same origin-binding protection as standard dependency download/deploy.

This is an **additional defense layer**, not a replacement for HTTPS/TLS validation, POM code review, repository allowlists, trusted plugin sources, secret rotation, and least privilege.

When designing a specific origin policy, consult the **Settings Reference for your exact deployed Maven version** and test behavior against a staging repository manager. Do not copy Maven 4 configuration tags into Maven 3.9.x expecting protection.

## 16. Dependency analysis, SBOM, and quality reports

Reporting tools like Maven Dependency Plugin, PMD, Checkstyle, SpotBugs, Surefire, JaCoCo, Dependency-Check, or SBOM generators serve different roles yet all **write data** to files or logs.

They do not necessarily print tokens; risk depends on configuration and the data they receive:

- Dependency graphs can reveal **internal coordinates, private repository URLs, and organizational identifiers**.
- Effective POM/settings can expose internal properties and endpoints.
- Exceptions can log URLs containing userinfo if misconfigured.
- Test reports can include stdout/stderr and assertion values.
- HTML site docs can embed filtered metadata/config.
- Scan debug dumps can contain headers/configurations and should be stored privately.
- SBOMs can list internal dependencies, licenses, and supply-chain metadata and are not automatically public documents.

**Before uploading reports** to GitHub artifacts, Sonar dashboards, security tickets, or third-party systems, verify:
1. Do contents include secrets, credentials, access tokens, private keys, or signed URLs?
2. Is there internal information that should not be public even if it does not grant direct access?
3. Do retention and access scopes match policy?
4. Are tools updated so error paths do not print secrets?
5. When filing an issue, can you send **redacted log excerpts with sufficient context** instead of a full dump?

A failing quality gate can still produce an artifact containing sensitive logs. **Diagnostic reports are also data requiring access control.**

## 17. Safe logging policy in Java and build plugins

Best rule: **log events, IDs, and status—never log raw requests, response headers, or configuration objects containing secrets**.

Safe example:

```java
System.out.println(
        "Repository authentication configured: true");
```

Unsafe example:

```java
// ANTI-PATTERN:
System.out.println(
        "Authorization: Bearer " + System.getenv("MAVEN_READ_TOKEN"));
```

Even when a logger masks certain fields automatically, `toString()` on a secret-bearing object or JSON serialization of config can still leak. A simple regex redaction helper **will not cover** Base64 variants, URL encoding, multiline secrets, or structured tokens.

**Prefer preventing secrets from ever entering logs at the source.** If redaction is unavoidable, use schema-aware APIs with unit tests and log pipeline policies, verifying error/exception paths as well as the happy path.

### 17.1. When a plugin demands `-Dsecret`

Some third-party Maven plugins expose interfaces accepting only `-Dpassword=...` or a POM property. Before using them:
- Check plugin docs for env var **name** support, settings server IDs, credential providers, secret file paths, or stdin.
- Prefer APIs that keep secrets out of command arguments.
- If truly unavailable, evaluate alternative plugins/versions or an authorized wrapper/service with tight process and log protection.
- Never use "CI masks logs" as an excuse to treat `-Dsecret=value` as safe.
- Report the risk to tool/security owners to establish a proper mitigation plan.

Never assume Maven core automatically masks any custom property containing the word `password`. Plugins can read and print that property directly.

## 18. Debug checklist and incident response when a secret leak is suspected

### 18.1. Pre-release check

- [ ] POM and repository URLs contain no userinfo, tokens, or passwords.
- [ ] Maven settings stay in user/CI secret scope, never inside project source.
- [ ] Maven server IDs match effective repositories/mirrors.
- [ ] CI provisions read/write credentials strictly per job role.
- [ ] No secrets in CLI args, shell history, `MAVEN_OPTS`, or `.mvn/*`.
- [ ] No `mvn -X`, `showPasswords=true`, or debug headers in public CI.
- [ ] Tests do not print env vars, system properties, or secret-bearing config objects.
- [ ] `target/surefire-reports`, site reports, and scanner reports contain no real credentials.
- [ ] JAR/WAR/sources JAR/Docker contexts do not package settings or private keys.
- [ ] CI artifact upload scopes and retention align with policy.
- [ ] Secret scanner checked Git diffs/history per policy.
- [ ] Credentials have rotation, expiration, and monitoring.

### 18.2. If a secret is found in a POM, log, or report

Follow damage-containment order rather than **merely deleting the line and calling it done**:

1. **Stop using the suspected compromised token; revoke or rotate it** via the repository manager or identity provider. If immediate revocation impacts availability, trigger the incident process, restrict scope/TTL, and set a replacement timeline.
2. **Assess exposure scope:** Git commits/tags/history, forks/clones, PR logs, CI artifacts, ticket attachments, scanners, backups, and log shipping.
3. **Cut off access to the exposed copy:** restrict or take down artifacts/logs/reports where possible, recognizing that anyone who already pulled them may retain copies.
4. **Investigate anomalous activity:** review server access/audit logs, scopes, IP/time/usage patterns; never assume a token went unused without evidence.
5. **Fix the root leak:** strip credentials from POMs/URLs/CLI, stop logging requests/configs, and fix CI secret injection.
6. **Perform Git history cleanup if needed** per platform guidance and in coordination with maintainers; rewriting history impacts commits, forks, and signed tags.
7. **Verify:** old token invalidated, new token least-privileged, secret scanners and report reviews PASS.
8. **Document the incident** and strengthen pre-commit and CI controls to prevent recurrence.

**Removing a token from the latest commit does not remove the old token from Git history.** Therefore **rotation/revocation is the first priority**, even if history is cleaned afterward.

Never post **the exposed secret value** in an issue asking for help; use a truncated token ID or safe timestamp/status metadata.

### 18.3. Quick diagnosis table

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Maven 401 against private repository | Wrong server ID or CI omitted env var | Match ID and scope; never print token |
| Maven 403 on deploy | Read-only token or policy block | Adjust role/pipeline via admin |
| Local build PASSES, CI FAILS 401 | CI lacks secrets or uses different settings | Inspect injection and CI environment |
| Fork PR lacks secrets | Proper CI protection behavior | Never grant secrets to untrusted PRs |
| Password appears in POM | Hardcoded property/URL | Revoke; scrub from source/history |
| Password appears in terminal | `-Dtoken=...` or shell `set -x` | Stop debug mode, rotate, fix delivery |
| Token appears in test XML | Tests/logs/assertions/system properties | Remove from forked test context; sanitize reports |
| Help Plugin prints password | `showPasswords=true` or wrong tooling | Remove option, restrict output, rotate if leaked |
| `-q` yet leak persists | Plugin prints stdout/errors independently | Fix logging at the source |
| Scanner report contains private URLs | Metadata content or debug enabled | Restrict access and minimize data before upload |
| JAR contains credentials file | Misconfigured resource packaging | Remove file, revoke, rebuild/publish new version |
| Token appears in Git history | Committed secret | Rotate first; handle history per policy |
| CI masks `***` yet other output leaks | Encoded/transformed secret | Never rely on masking; reduce logging |
| Maven 3 encrypted password copied | Encryption is not a vault | Protect files/master key; rotate as needed |
| Downloader sends credential to wrong host | Repo URL/mirror/origin policy | Check effective origins; upgrade Maven |
| Deploy cannot find auth | `server/id` differs from `distributionManagement` ID | Align IDs; never embed token in URL |

## 19. Practice exercises

1. Explain why a token in `pom.xml` is dangerous even when the Git repository is private.
2. Distinguish `<repositories>`, `<distributionManagement>`, and `settings.xml/servers`.
3. Show how to match `team-private-read`, `team-releases`, and `team-snapshots` to server IDs.
4. Explain `${env.MAVEN_READ_TOKEN}` syntax and why tokens should not be hardcoded.
5. Why is passing `-Dpassword=...` on the CLI insecure?
6. How can shell history and process listings become leak vectors?
7. Compare `-B`, `-ntp`, `-q`, `-e`, and `-X` in terms of log security.
8. Why does `help:effective-settings` still require review before sharing even though passwords are masked by default?
9. What happens if `help:effective-settings` runs with `showPasswords=true` in public CI?
10. Why doesn't Maven 3 password encryption replace a secret manager?
11. What improvements does Maven 4 introduce over Maven 3 for secret encryption?
12. When can a test report contain a token regardless of whether unit tests FAIL or PASS?
13. Why is forwarding a Maven token into Surefire's `systemPropertyVariables` risky?
14. Create the complete Java 17 project from the lesson and run `mvn -B -ntp clean verify`.
15. Confirm there are 3 tests and exact stdout `Repository=demo-releases; credentialsConfigured=false`.
16. Why doesn't `SafeDiagnostics.summary` echo back the raw token?
17. What does the `doesNotPrintFixtureSecret` test prove, and what are its limits?
18. How is `jar tf` helpful when checking for secrets packaged inside archives?
19. Why doesn't `.gitignore` delete a secret committed in the past?
20. How does passing an env var **name** to `setup-java` in a GitHub Actions workflow differ from passing a raw secret value?
21. Why shouldn't release tokens be granted to fork pull requests?
22. How do transformations like Base64 or URL encoding weaken log masking?
23. What risk does credential origin binding in Maven 3.10+/4 mitigate?
24. If a CI log leaks a token, should the first action be deleting the log or rotating/revoking the token?
25. Build a checklist permitting a Surefire/HTML report to be published only after secret checks.
26. Explain why a read-only token still requires protection.
27. For 401/403 errors, how can you debug while keeping tokens secret yet giving admins enough context?
28. What can a third-party plugin leak if it logs its entire configuration object?
29. Why doesn't a masked log guarantee server access logs and uploaded reports are clean?
30. If a token was committed months ago, how must Git history and forks be handled?

## 20. Summary

To avoid leaking tokens or passwords via Maven **POMs, logs, and reports**, protect the entire credential path:

- **POM:** store only non-sensitive IDs, URLs, and build metadata. Never store passwords, tokens, URL userinfo, or `-Dsecret` in committed files.
- **Authentication:** use user/CI `settings.xml/servers`, match `id` with repositories/mirrors, and supply real values via secret managers/env interpolation in trusted environments.
- **Logs:** restrict `-X`/`-e`, never print env vars/request headers, and never pass tokens via process arguments. `-q` and CI masking are insufficient defenses.
- **Reports/artifacts:** treat Surefire XML/text, scanner/site outputs, resources, and archive attachments as data requiring review and access control.
- **CI policy:** issue least-privilege, short-lived credentials scoped per step/environment; never grant release tokens to untrusted PRs.
- **If leaked:** prioritize revoking/rotating first, then investigate scope, clean up Git history/logs/artifacts, and fix the leak source.

The Java 17 example in this lesson has **3 JUnit tests**, a diagnostic function printing only non-sensitive status, and exact stdout:

```text
Repository=demo-releases; credentialsConfigured=false
```

**Most important rule:** **the safest secret in a log or report is the secret that was never put there.**

## 21. References

- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — Guide to Password Encryption (Maven 3)](https://maven.apache.org/guides/mini/guide-encryption.html)
- [Apache Maven — Password Encryption (Maven 4)](https://maven.apache.org/guides/mini/guide-encryption-4.html)
- [Apache Maven Help Plugin — help:effective-settings](https://maven.apache.org/plugins/maven-help-plugin/effective-settings-mojo.html)
- [Apache Maven Help Plugin — help:effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [Apache Maven Surefire Plugin — Reports](https://maven.apache.org/surefire/maven-surefire-plugin/)
- [Apache Maven Surefire Plugin — Using System Properties](https://maven.apache.org/surefire/maven-surefire-plugin/examples/system-properties.html)
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [GitHub Actions — Using Secrets](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets)
- [GitHub Actions — Secure Use Reference](https://docs.github.com/en/actions/reference/security/secure-use)
- [GitHub — actions/setup-java (publishing Maven packages)](https://github.com/actions/setup-java)
