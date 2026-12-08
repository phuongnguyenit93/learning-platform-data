# Never Put Tokens, Passwords, or Signing Keys in Git and Artifacts in Gradle

## Lesson Objectives

A Gradle build can succeed and still cause a severe incident when a **token, repository password, private signing key, or passphrase** accidentally ends up in Git, a JAR/ZIP, POM, test report, log, Build Scan, or CI artifact. This is not merely a `.gitignore` mistake: you must control the **storage location**, **usage permissions**, **lifecycle**, **transmission path**, and **outputs** of a secret.

This lesson in **Build Security** helps you:

1. Distinguish secrets from public metadata, public keys, signatures, and checksums.
2. Understand why deleting from `HEAD` does not remove a token from Git history/forks/clones.
3. Use `.gitignore` and secret scanning for their proper roles without overconfidence.
4. Avoid hardcoding secrets into Java classes/resources, Gradle scripts, or test fixtures.
5. Supply private Maven credentials via **Gradle PasswordCredentials** and **`ORG_GRADLE_PROJECT_*`**.
6. Use Gradle User Home, Providers, and CI secrets stores in a controlled way.
7. Use the Signing Plugin, **`useInMemoryPgpKeys`**, or `gpg-agent` instead of committing private keys.
8. Understand risks from Gradle Build Cache/Configuration Cache, remote caches, logs, and reports.
9. Design GitLab/Jenkins release jobs that never allow untrusted PRs/MRs to read signing/publishing secrets.
10. Run a **Java 17** lab producing a public report, distribution ZIP, and entry-name audit inside JAR/ZIP archives.
11. Detect and respond to an exposure incident via revoke/rotate, artifact quarantine, history cleanup, and review.

All examples use **synthetic data with no real tokens/passwords/private keys**. URLs under **example.invalid** are illustrative only. The hands-on exercises use Gradle Groovy DSL alongside Kotlin DSL, Java 17, Linux/macOS, and Windows PowerShell.

---

## 1. What Is a Secret?

| Data Type | Keep Secret? | Risk If Exposed |
| --- | --- | --- |
| Git PAT, CI token, deploy token | Yes | Impersonate identity and call APIs per scopes |
| Maven read password | Yes | Download private modules |
| Maven deploy password/token | Yes | Publish or overwrite packages |
| Cloud access/session token | Yes | Call cloud APIs until expiration/revocation |
| SSH private key | Yes | Impersonate user/service |
| OpenPGP private signing key | Yes | Sign forged artifacts |
| Signing passphrase | Yes | Use an exposed private key |
| Keystore `.p12`/`.pfx` with private key | Yes | Impersonation or signing |
| OpenPGP public key | No | Verify signatures |
| Artifact signature `.asc` | Usually no | Public signature |
| SHA-256 checksum, commit SHA | No | Integrity and version identifiers |
| Maven username | Depends on policy | Can reveal internal metadata |
| Repository hostname/path | Depends on policy | Can expose internal topology |

**Do not rely on file extensions alone.** An `.asc` file can be a public signature or an ASCII-armored *private* key; a `.pem` file can be a public certificate or a private key. Classify by content.

**Least privilege:** Tests needing a read-only artifact token must never receive a deploy/admin token. Create separate scopes for dependency read, publishing, deployment, and signing; prefer short-lived credentials, rotation, and audit logs.

---

## 2. Three Security Boundaries of a Gradle Build

~~~text
CI secret manager / developer private store
                 |
                 v
           Gradle process
          /       |       \
 Maven auth    signing   app/build tasks
      |           |           |
      +-----------+-----------+
                  |
            Leakage points
       +----------+-----------+
       |          |           |
   Git/history   logs       JAR/ZIP/POM
   forks/clones   scans     test reports
                  |           |
              CI cache    CI artifacts
                  |           |
              external consumers/mirrors
~~~

Evaluate each boundary separately:

- **Git boundary:** which files/bytes are tracked, committed, and pushed?
- **Execution boundary:** which `build.gradle`, `settings.gradle`, `buildSrc`, init scripts, included builds, and plugins are permitted to read env and Gradle User Home?
- **Artifact boundary:** which files/bytes go into JARs, ZIPs, POMs, test reports, container images, and registries?

**Gradle build logic does not run in a sandbox.** Plugin/build script code runs with the permissions of the Gradle process's OS user. Therefore **do not provide release credentials when running untrusted PR build logic**, even if the token is not inside the source code.

A `.env` file ignored by `.gitignore` can still be packaged into an artifact by `Zip.from(projectDir)`. A secret not printed to the console can still end up inside a JAR. A CI system masking passwords in console logs does not automatically redact JUnit XML or generated ZIPs.

---

## 3. Preventing Git Commits and History Leaks

### 3.1. Sample `.gitignore`

~~~gitignore
.env
.env.*
!.env.example
.local-secrets/
secrets.local/

*.p12
*.pfx
*.keystore
id_rsa
id_ed25519

.gradle/
build/
out/
~~~

`.env.example` should store only **variable names and dummy values with no real privileges**. Key-file patterns can false-positive on public fixtures and need review; do not ignore `gradle/wrapper/` because the Wrapper is a versioned build file that should be committed.

### 3.2. `gradle.properties` Can Be Committed If It Contains Only Public Configuration

~~~properties
org.gradle.caching=true
org.gradle.jvmargs=-Xmx1g
org.gradle.warning.mode=summary
~~~

Do not place tokens/passwords/private keys in a tracked project-root `gradle.properties`. For developer credentials, prefer an OS keychain/secret manager or user-level `GRADLE_USER_HOME/gradle.properties` outside Git with restricted permissions.

### 3.3. Checking Whether Paths Are Tracked by Git

~~~bash
git status --short
git ls-files -- .env
git ls-files -- gradle.properties
git ls-files -- '*.p12' '*.pfx' '*.keystore'
git check-ignore -v .env
~~~

These commands only check filenames/rules without printing secret values. Note that **`.gitignore` does not stop Git from continuing to track an already-committed file**.

### 3.4. Deleting a File from a New Commit Does Not Remove It from History

~~~text
Commit A: contains token in .env
Commit B: deletes .env
Current HEAD: file absent
History: Commit A still contains the token
~~~

`git rm --cached -- .env` removes the file from the index while keeping the local file, but **does not revoke the token, delete old blobs, or purge forks/clones/backups**.

When a real token is found committed:
1. Notify security/repository owners.
2. **Revoke/disable** the token as soon as possible.
3. Rotate to a new token with narrower permissions and update the secret manager.
4. Investigate Git history, branches/tags, forks, logs, CI artifacts, and mirrors.
5. Coordinate history cleanup with admins; do not unilaterally force-push/rewrite history on a team repo.
6. Rescan sources and outputs to prevent recurrence.

**History rewriting does not replace revocation.** Copies outside your control may still hold the secret.

### 3.5. Multi-Layer Secret Scanning

Scan pre-commit/push, PRs/MRs, protected branches, history per policy, and **actual build artifacts**. A scanner can miss encrypted/split tokens in binaries or false-positive on public certs; findings must be reviewed and redacted rather than copying raw secrets into public issues.

---

## 4. Do Not Hardcode in Java, Groovy, Kotlin, or Resources

### 4.1. Gradle Anti-Pattern

~~~groovy
// Anti-pattern — this is a dummy string only, never replace with a real secret.
repositories {
    maven {
        url = uri('https://repo.example.invalid/private')
        credentials {
            username = 'demo'
            password = 'DUMMY_NOT_A_REAL_SECRET'
        }
    }
}
~~~

If a real password is committed to `build.gradle`, Git history and PR diffs already store it. Exposure does not wait for the build to run.

### 4.2. Java `private` Modifier Does Not Protect a Secret from Someone with the JAR

~~~java
public final class BadConfig {
    private static final String TOKEN =
            "DUMMY_NOT_A_REAL_SECRET";
}
~~~

Compiled classes can contain string constants. Anyone receiving the JAR can decompile it or run a binary string scanner. **`private`** is Java visibility, not encryption. Obfuscation does not make a hardcoded production token safe either.

### 4.3. Resource Packaging

If a secret is stored under:

~~~text
src/main/resources/application.properties
src/main/resources/.env
src/main/resources/private-key.asc
~~~

it can flow through `processResources → jar → distZip` and Maven artifacts. Application resources may hold **public defaults**, whereas production secrets must be injected at runtime or deploy time, never placed in source/resources.

Generated sources/resources, JAR manifests, POMs, `sourcesJar`, `javadocJar`, and shaded JARs must also be checked. Never carelessly use `from(projectDir)` in `jar`/`zip` tasks.

### 4.4. Test Fixtures and Reports

Tests can log HTTP Authorization headers, cookies, production snapshots, or exception messages holding tokens or internal certificates. JUnit XML/HTML can retain stdout. CI console masking **does not sanitize test report files**. Use synthetic fixtures and redact at the source.

---

## 5. Gradle User Home and the Provider API

### 5.1. `GRADLE_USER_HOME` Is Not a Public Artifact

Default is `~/.gradle` on Unix and `.gradle` in the user profile on Windows. It can contain:
- User `gradle.properties`.
- Gradle Wrapper distributions.
- Init scripts in `init.d`.
- Daemon logs.
- Dependency and Build Caches.
- Key/configuration state.

User-level `gradle.properties` is typically **plain text**, not an encrypted secret vault. For files owned by the current user on Linux/macOS:

~~~bash
chmod 700 ~/.gradle
chmod 600 ~/.gradle/gradle.properties
~~~

Windows must use NTFS ACLs. Never share a Gradle User Home across trust domains or upload the entire directory as a public CI artifact.

### 5.2. Environment Injection via CI Secret Store

GitLab CI/CD Variables, Jenkins Credentials, Vault, or workload identity can grant credentials only in authorized jobs. Avoid placing actual values in `.gitlab-ci.yml`, `Jenkinsfile`, root `gradle.properties`, or shell history.

Env variables can still be read by processes running as the same OS user/privileged code; hence **trusted runner isolation** and least privilege are just as critical as hiding console output.

### 5.3. Gradle Project Properties from Environment

Gradle maps environment variable names formatted as:

~~~text
ORG_GRADLE_PROJECT_myProperty
~~~

to project property `myProperty`. For repository identity `privateReleases`, CI uses:

~~~text
ORG_GRADLE_PROJECT_privateReleasesUsername
ORG_GRADLE_PROJECT_privateReleasesPassword
~~~

There are no real credentials in these variable names.

### 5.4. Provider API

~~~groovy
def channel = providers.gradleProperty('releaseChannel')
    .orElse('snapshot')

def endpoint = providers.environmentVariable('PUBLIC_ENDPOINT')
    .orElse('https://api.example.invalid')
~~~

This is an example of **public config**. Providers enable lazy resolution, but `println provider.get()` on a password or placing a secret into task outputs still leaks it. For Maven credentials, prefer Gradle's typed credentials API.

### 5.5. Do Not Pass Secrets on the Command Line

~~~bash
# Anti-pattern: dummy string, never use a real password.
./gradlew publish -PreleasePassword=DUMMY_NOT_A_REAL_SECRET
~~~

Real secrets in `-P`/`-D`, `user:token@host` URLs, or shell commands with literal Authorization values can appear in process listings, shell history, and logs. Switch to a secret store/environment or Gradle credential providers.

---

## 6. Gradle PasswordCredentials: Matching the Repository Identity

### 6.1. Groovy DSL for a Dependency Repository

~~~groovy
repositories {
    maven {
        name = 'privateDependencies'
        url = uri('https://repo.example.invalid/maven')
        credentials(PasswordCredentials)
    }
}
~~~

Gradle uses repository name `privateDependencies` as a prefix and automatically looks up:
- `privateDependenciesUsername`
- `privateDependenciesPassword`

CI can provide them via:

~~~text
ORG_GRADLE_PROJECT_privateDependenciesUsername
ORG_GRADLE_PROJECT_privateDependenciesPassword
~~~

The `example.invalid` URL is not a real server to reach.

### 6.2. Groovy DSL for a Publishing Repository

The project must apply `maven-publish` first:

~~~groovy
publishing {
    repositories {
        maven {
            name = 'privateReleases'
            url = uri('https://repo.example.invalid/releases')
            credentials(PasswordCredentials)
        }
    }
}
~~~

Looked up by:
- `privateReleasesUsername`
- `privateReleasesPassword`

Never put password values in the build script. **Read-only** dependency repository identities and **write** publishing identities must be separated. Credentials may only be requested when a task actually needs the private repository.

### 6.3. Kotlin DSL Equivalent

~~~kotlin
repositories {
    maven {
        name = "privateDependencies"
        url = uri("https://repo.example.invalid/maven")
        credentials(PasswordCredentials::class)
    }
}

publishing {
    repositories {
        maven {
            name = "privateReleases"
            url = uri("https://repo.example.invalid/releases")
            credentials(PasswordCredentials::class)
        }
    }
}
~~~

The `publishing` block is only valid in a project applying `maven-publish`. Typed Gradle credentials enable lookup/redaction in Gradle-managed diagnostics, yet a malicious plugin can still read env under OS permissions; it is not a sandbox.

### 6.4. HTTP Header Authentication

Some repositories use an HTTP header token instead of Basic username/password. Gradle supports `HttpHeaderCredentials`/`HttpHeaderAuthentication`. Choose the matching server API rather than stuffing tokens into URL queries or userinfo. Prefer short-lived identity/OIDC when supported by the provider.

---

## 7. Private Signing Keys and the Gradle Signing Plugin

### 7.1. Signatures Do Not Encrypt JARs

A digital signature lets consumers verify that an artifact is bound to a signing identity and has not been modified after signing per the trust model; it **does not hide file contents**. An artifact with a hardcoded password is still exposed even with a valid signature.

- **Private keys** and **passphrases** must stay secret.
- **Public keys/fingerprints** can usually be distributed for verification.
- An artifact's **`.asc` signature** is normally a public output.
- An `.asc` file can contain an armored private key; classify by content.

### 7.2. Signing Publications from Environment

In a Java project:

~~~groovy
plugins {
    id 'java'
    id 'maven-publish'
    id 'signing'
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
        }
    }
}

signing {
    def privateKey =
        providers.environmentVariable('SIGNING_KEY').orNull
    def passphrase =
        providers.environmentVariable('SIGNING_PASSWORD').orNull

    useInMemoryPgpKeys(privateKey, passphrase)
    sign publishing.publications.mavenJava
}
~~~

CI must supply the ASCII-armored private key and passphrase from a protected secrets store in the release stage. Never commit them to Git, write a private keyring into `build/`, or archive credentials.

### 7.3. Fail Closed When Release Requires Signatures

Do not write logic like "if key is absent, skip signing and publish unsigned" when release policy mandates signed artifacts. In a release script supplied with secrets:

~~~bash
test -n "$SIGNING_KEY"
test -n "$SIGNING_PASSWORD"
./gradlew --no-configuration-cache \
    publishMavenJavaPublicationToPrivateReleasesRepository
~~~

This fragment only runs when a real Maven publication, protected repo, signing, and CI credentials exist. Running `--no-configuration-cache` can be reasonable for a release whose configuration state is unaudited; it does not remove the key from JVM process memory.

### 7.4. `gpg-agent` and Subkeys

Gradle also supports:

~~~groovy
signing {
    useGpgCmd()
    sign publishing.publications.mavenJava
}
~~~

Requires GnuPG, `gpg-agent`, key selection, and a trusted machine. Using a signing subkey instead of the master private key narrows compromise impact and simplifies revocation/rotation. In-memory signing does not guarantee another plugin cannot capture secrets; the Gradle process must still be isolated.

---

## 8. Artifacts, Logs, and Caches: Inspect Actual Outputs

### 8.1. Do Not Package the Entire Project Root

~~~groovy
// Dangerous anti-pattern:
tasks.named('jar') {
    from(projectDir)
}
~~~

This configuration can pull local configs, `.env`, and key files into the JAR. Prefer outputs from Java `sourceSet`s and an explicit allowlist. `exclude` globs reduce filename mistakes but cannot stop Java class constants or secrets inside normally named files.

### 8.2. Scope to Audit

- `build/libs` JARs, application distribution ZIP/TARs.
- `sourcesJar`, `javadocJar`, shaded artifacts.
- POM/Gradle Module Metadata/manifests.
- Generated resources.
- Test XML/HTML, coverage reports, log files.
- Docker build context and image layers.
- CI artifacts and Maven registry publications.

Scan **actual bytes before uploading**, not only Git diffs. A public artifact can hold a secret that never appeared on the console.

### 8.3. Logs/Build Scans

Never `println` tokens, nor log credentials via `logger.lifecycle`, error messages, request dumps, or test assertion outputs. GitLab/Jenkins masking only reduces leaks matching certain console patterns; it does not scan reports/binaries. Build Scans can publish metadata/logs/custom values to an external service: verify access control, redaction, and retention.

### 8.4. Gradle Build Cache

The Build Cache stores task outputs. A cacheable task producing a file containing a token causes local/remote caches to store and redistribute that token. Never write secrets into `@OutputFile`/`@OutputDirectory`; never mark secret-bearing side-effect tasks as cacheable.

### 8.5. Configuration Cache

The Configuration Cache can store sensitive configuration/task graph state. Gradle encrypts it in modern versions, yet the directory/key/Gradle User Home must still be protected and never placed into a shared untrusted CI cache. Review plugins that capture secrets at configuration time; consider disabling the cache for releases unless audited.

### 8.6. Remote Cache Trust

Untrusted PR builds must not have push access to a trusted remote Build Cache, because cache poisoning can supply fake outputs. Use ACLs, authentication, and separate trusted/untrusted cache namespaces.

---

## 9. Complete Java 17 Lab: Building a Public Artifact

This lab uses no real tokens/passwords/keys. It generates a **public report**, verifies its text, and builds a distribution ZIP to show the difference between source inputs and actual outputs.

### 9.1. File Tree

~~~text
safe-artifact-demo/
├── settings.gradle
├── build.gradle
├── .gitignore
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── src/main/java/demo/SafeRelease.java
└── tools/ArchiveNameAudit.java
~~~

The Gradle Wrapper must be created from a trusted Gradle installation or taken from a verified repository; never hand-craft `gradle-wrapper.jar`. Use JDK 17 and a compatible Wrapper.

### 9.2. settings.gradle

~~~groovy
rootProject.name = 'safe-artifact-demo'
~~~

### 9.3. build.gradle

~~~groovy
plugins {
    id 'application'
    id 'maven-publish'
}

group = 'demo.security'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
    options.encoding = 'UTF-8'
}

application {
    mainClass = 'demo.SafeRelease'
}

def reportFile = layout.buildDirectory.file(
    'reports/public-release.txt'
)

tasks.register('createPublicReport', JavaExec) {
    group = 'verification'
    classpath = sourceSets.main.runtimeClasspath
    mainClass = 'demo.SafeRelease'
    args reportFile.get().asFile.absolutePath
    outputs.file(reportFile)
}

tasks.register('verifyPublicReport') {
    group = 'verification'
    dependsOn tasks.named('createPublicReport')
    inputs.file(reportFile)

    doLast {
        def actual = reportFile.get().asFile.getText('UTF-8')
        def expected =
            'component=safe-artifact-demo\nversion=1.0.0\n'

        if (actual != expected) {
            throw new GradleException(
                'Public report does not match approved content'
            )
        }
        println 'PUBLIC_REPORT_VERIFIED'
    }
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
        }
    }
}
~~~

**`application`** provides the Java source set, runtime classpath, and `distZip`; **`maven-publish`** provides a local publication without remote credentials. `createPublicReport` only generates public metadata, and `verifyPublicReport` checks the canonical content.

### 9.4. src/main/java/demo/SafeRelease.java

~~~java
package demo;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class SafeRelease {
    private SafeRelease() {
    }

    public static void main(String[] args)
            throws IOException {

        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: SafeRelease <output-file>"
            );
        }

        Path output = Path.of(args[0])
                .toAbsolutePath().normalize();
        Path parent = output.getParent();

        if (parent != null) {
            Files.createDirectories(parent);
        }

        String text =
                "component=safe-artifact-demo\n"
                + "version=1.0.0\n";

        Files.writeString(
                output,
                text,
                StandardCharsets.UTF_8
        );

        System.out.println("PUBLIC_REPORT_CREATED");
    }
}
~~~

**Java 17 runnable**, reads no env secrets, and does not write the absolute output path into public file content.

### 9.5. `.gitignore`

~~~gitignore
.gradle/
build/
out/
.env
.env.*
!.env.example
.local-secrets/
*.p12
*.pfx
*.keystore
~~~

### 9.6. Gradle Run Commands

Linux/macOS:

~~~bash
chmod +x ./gradlew
./gradlew clean verifyPublicReport distZip
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat clean verifyPublicReport distZip
~~~

In a clean run, stdout printed by the code and task action:

~~~text
PUBLIC_REPORT_CREATED
PUBLIC_REPORT_VERIFIED
~~~

Gradle also prints task logs/`BUILD SUCCESSFUL`. After the first run, Gradle may mark `createPublicReport` `UP-TO-DATE`, omitting the action's line.

File:

~~~text
build/reports/public-release.txt
~~~

exact content:

~~~text
component=safe-artifact-demo
version=1.0.0
~~~

Typical application distribution:

~~~text
build/distributions/safe-artifact-demo-1.0.0.zip
~~~

The ZIP contains start scripts/JARs and does not automatically include every file under `build/`. Only audit the files that will actually be uploaded.

### 9.7. Running Java Standalone with `javac`

Linux/macOS:

~~~bash
mkdir -p out
javac --release 17 -encoding UTF-8 \
    -d out src/main/java/demo/SafeRelease.java
java -cp out demo.SafeRelease out/public-release.txt
cat out/public-release.txt
~~~

Stdout:

~~~text
PUBLIC_REPORT_CREATED
component=safe-artifact-demo
version=1.0.0
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 17 -encoding UTF-8 -d out src\main\java\demo\SafeRelease.java
java -cp out demo.SafeRelease out\public-release.txt
Get-Content out\public-release.txt
~~~

### 9.8. Maven Local

~~~bash
./gradlew publishToMavenLocal
~~~

Publishes the publication to **`~/.m2/repository`** or the corresponding Maven local path, without calling remote publishing APIs or needing secrets. Local publishing does not replace checking binaries before releasing.

---

## 10. Java 17 Entry-Name Check Inside JAR/ZIP

The tool below checks for certain **dangerous entry names** without reading contents. It is only an auxiliary heuristic, **does not replace a professional secret scanner**, and does not detect tokens inside `.class` files, nested JARs, or normally named files.

File **tools/ArchiveNameAudit.java**:

~~~java
import java.io.IOException;
import java.util.Enumeration;
import java.util.Locale;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

public final class ArchiveNameAudit {
    private ArchiveNameAudit() {
    }

    public static void main(String[] args)
            throws IOException {

        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: ArchiveNameAudit <jar-or-zip>"
            );
        }

        boolean suspicious = false;

        try (ZipFile archive = new ZipFile(args[0])) {
            Enumeration<? extends ZipEntry> entries =
                    archive.entries();

            while (entries.hasMoreElements()) {
                String name = entries.nextElement()
                        .getName()
                        .replace('\\', '/')
                        .toLowerCase(Locale.ROOT);

                if (name.equals(".env")
                        || name.contains("/.env")
                        || name.endsWith("gradle.properties")
                        || name.endsWith(".p12")
                        || name.endsWith(".pfx")
                        || name.endsWith(".keystore")
                        || name.endsWith("/id_rsa")
                        || name.endsWith("/id_ed25519")) {
                    suspicious = true;
                }
            }
        }

        if (suspicious) {
            throw new IllegalStateException(
                    "Disallowed archive entry name detected"
            );
        }

        System.out.println("ARCHIVE_NAME_AUDIT_OK");
    }
}
~~~

Compile and run after building:

~~~bash
javac --release 17 -encoding UTF-8 -d out \
    tools/ArchiveNameAudit.java

java -cp out ArchiveNameAudit \
    build/libs/safe-artifact-demo-1.0.0.jar

java -cp out ArchiveNameAudit \
    build/distributions/safe-artifact-demo-1.0.0.zip
~~~

With the lab layout, each audit prints:

~~~text
ARCHIVE_NAME_AUDIT_OK
~~~

If an entry name matches a rule, it throws `IllegalStateException` without dumping secret content. Passing a filename check alone does not prove an artifact is free of secrets. Production requires scanning binary contents, nested archives, manifests/POMs, and reports with redaction and size/depth limits.

---

## 11. Kotlin DSL Equivalent

Java files are unchanged. `settings.gradle.kts`:

~~~kotlin
rootProject.name = "safe-artifact-demo"
~~~

`build.gradle.kts`:

~~~kotlin
plugins {
    application
    id("maven-publish")
}

group = "demo.security"
version = "1.0.0"

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 17
    options.encoding = "UTF-8"
}

application {
    mainClass = "demo.SafeRelease"
}

val reportFile = layout.buildDirectory.file(
    "reports/public-release.txt"
)

val createPublicReport = tasks.register<JavaExec>(
    "createPublicReport"
) {
    group = "verification"
    classpath = sourceSets.main.get().runtimeClasspath
    mainClass = "demo.SafeRelease"
    args(reportFile.get().asFile.absolutePath)
    outputs.file(reportFile)
}

tasks.register("verifyPublicReport") {
    dependsOn(createPublicReport)
    inputs.file(reportFile)

    doLast {
        val actual = reportFile.get().asFile.readText(
            Charsets.UTF_8
        )
        val expected =
            "component=safe-artifact-demo\nversion=1.0.0\n"
        if (actual != expected) {
            throw GradleException(
                "Public report does not match approved content"
            )
        }
        println("PUBLIC_REPORT_VERIFIED")
    }
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}
~~~

Do not keep both Groovy and Kotlin settings/build files with conflicting definitions. Kotlin release signing fragment:

~~~kotlin
plugins {
    id("maven-publish")
    signing
}

signing {
    val key =
        providers.environmentVariable("SIGNING_KEY").orNull
    val passphrase =
        providers.environmentVariable("SIGNING_PASSWORD").orNull
    useInMemoryPgpKeys(key, passphrase)
    sign(publishing.publications["mavenJava"])
}
~~~

Requires the `mavenJava` publication and a protected signing stage.

---

## 12. GitLab: Protected Variables Instead of YAML Plaintext

Create variables in GitLab CI/CD Variables or a secret manager:

~~~text
ORG_GRADLE_PROJECT_privateReleasesUsername
ORG_GRADLE_PROJECT_privateReleasesPassword
SIGNING_KEY
SIGNING_PASSWORD
~~~

Only the variable names are documented; actual values are provisioned by admins, using appropriate protected/masked/file-type options. Never grant release credentials to fork MRs or untrusted code.

Release job fragment:

~~~yaml
release_maven:
  stage: release
  image: eclipse-temurin:17-jdk
  rules:
    - if: '$CI_COMMIT_TAG'
      when: manual
    - when: never
  script:
    - chmod +x ./gradlew
    - ./gradlew --no-daemon --no-configuration-cache publishMavenJavaPublicationToPrivateReleasesRepository
~~~

Requires pipeline stages, trusted runners/protected tags, a real repository, publication, and permission policy. `when: manual` does not replace server-side protection. Do not use artifact paths covering the entire repo or cache the entire `GRADLE_USER_HOME` containing secrets.

---

## 13. Jenkins: `withCredentials` + Isolated Agent

Jenkins admin creates credential ID **private-repo-release** of type username/password. Declarative Pipeline fragment:

~~~groovy
pipeline {
    agent { label 'trusted-release-linux' }

    stages {
        stage('Verify') {
            steps {
                sh './gradlew --no-daemon check'
            }
        }

        stage('Release') {
            when {
                buildingTag()
            }
            steps {
                withCredentials([
                    usernamePassword(
                        credentialsId: 'private-repo-release',
                        usernameVariable:
                            'ORG_GRADLE_PROJECT_privateReleasesUsername',
                        passwordVariable:
                            'ORG_GRADLE_PROJECT_privateReleasesPassword'
                    )
                ]) {
                    sh '''
                        set +x
                        ./gradlew --no-daemon --no-configuration-cache publishMavenJavaPublicationToPrivateReleasesRepository
                    '''
                }
            }
        }
    }
}
~~~

Requires a Linux shell, Jenkins Pipeline/Credentials plugins, JDK/Wrapper, SCM tag context, Maven publication, and protected permissions. Windows agents must use `bat`/`gradlew.bat`. Single-quoted Groovy `sh` prevents secrets from being interpolated into the command string before the shell receives it. **`withCredentials` masking does not stop a malicious plugin from reading env, does not scan artifact contents, and does not replace runner isolation.**

---

## 14. Release Quality Gate

~~~text
Untrusted pull/merge request
   -> Checkout + Gradle Wrapper validation
   -> Compile/Test/Check
   -> Build actual JAR/ZIP
   -> Scan source + archives + reports
   -> No signing/publishing credentials

Protected release tag
   -> Checkout verified commit
   -> Test/Check/Build
   -> Scan real artifact bytes
   -> Acquire short-lived scoped credentials
   -> Sign/Publish
   -> Public signature, checksum, provenance
   -> Cleanup runner and expire credentials
~~~

Use an artifact allowlist; never archive the entire project root or Gradle User Home. To publish **the exact bytes that were tested**, use artifact handoff with checksums/provenance rather than casually rebuilding and assuming identical outputs. Signatures guarantee integrity/identity per trust policy; they do not scan for secrets.

---

## 15. Incident Response

When a token/password/private key is discovered in Git or an artifact:

1. **Immediately notify security/release owners.**
2. **Revoke/disable the credential** per policy without waiting for Git history cleanup.
3. **Rotate** to a new credential with narrower scopes.
4. **Investigate scope:** commits, forks, tags, logs, Build Scans, CI artifacts/caches, package registries/mirrors, downloads.
5. **Fix the build source**, resource processing, packaging, logging, and permissions.
6. **Coordinate history rewriting** with admins if needed; never unilaterally force-push shared repos.
7. **Quarantine/purge** controllable artifacts/caches, and release a fixed version with provenance.
8. **Audit misuse** and forged signatures if a signing key was exposed.
9. **Retest with synthetic data** and run scanners against actual outputs.
10. **Conduct a post-incident review** to prevent recurrence.

If a private signing key leaks, revoke/retire the key/subkey, update consumers' trusted public keys, and audit suspect signatures/artifacts. **Deleting a key file from `HEAD` does not restore trust.**

---

## 16. Troubleshooting

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Maven auth fails | Wrong repo name/env prefix | Check property names; never print values |
| Tests require publish password | Credential lookup happens too early | Require only on publish tasks |
| `.env` is ignored yet ZIP contains it | Task copies project root | Allowlist inputs; scan artifacts |
| Token deleted from Git `HEAD` yet still present | Commit history | Revoke, coordinated cleanup |
| JAR contains token | Java constant/resource | Rotate, remove source, rebuild and scan |
| Signing Plugin cannot find key | Missing CI bindings/`gpg-agent` | Check presence and permissions |
| Release unsigned despite requirement | Missing fail-closed gate | Block publish if key is absent |
| JUnit XML contains Authorization | Test logging lacks redaction | Sanitize at source, purge files |
| Build Scan contains token | Logger/custom values leak | Restrict scans, rotate |
| Jenkins secret in command | Groovy interpolation/trace | Single-quoted `sh`, `set +x` |
| GitLab masked var still leaks | Binary artifact/encoded output | Scan actual files, rotate |
| Build Cache contains secret | Sensitive task outputs | Purge, fix task, revoke |
| Configuration Cache sensitive | Plugin captures secret | Isolate storage/key and audit plugin |
| Filename audit PASSES yet scanner FAILS | Token inside binary/nested JAR | Use a content scanner |
| Gradle User Home archived | Overly broad CI glob | Restrict paths, clean up |
| PR has publish rights | Misconfigured CI trust policy | Protected refs/runners/credentials |
| Signing key exposed | Key compromise | Revoke/rotate and audit signatures |

---

## 17. Exercises with Answers

### Exercise 1. Can a `.gitignore`d `.env` file end up inside a ZIP?

**Answer:** Yes. A Gradle task can read untracked files. Scan actual archives.

### Exercise 2. Commit A has a token; commit B deletes it. Is revocation needed?

**Answer:** Yes. The token remains in Git history/forks/clones.

### Exercise 3. Which property names does `privateReleases` `PasswordCredentials` look up?

**Answer:** `privateReleasesUsername` and `privateReleasesPassword`.

### Exercise 4. Which environment variable names must be set?

**Answer:** `ORG_GRADLE_PROJECT_privateReleasesUsername` and `ORG_GRADLE_PROJECT_privateReleasesPassword`.

### Exercise 5. Is `~/.gradle/gradle.properties` automatically encrypted?

**Answer:** No; it is normally plain text, so use ACLs/secret stores.

### Exercise 6. Can root `gradle.properties` be committed?

**Answer:** Yes, if it contains only public settings and policy allows it.

### Exercise 7. Does Java `private static final TOKEN` hide it from someone holding the JAR?

**Answer:** No; class bytecode can be decompiled.

### Exercise 8. Is an OpenPGP public key a secret?

**Answer:** No; the private key/passphrase are secrets.

### Exercise 9. Does signing encrypt an artifact?

**Answer:** No; a signature does not hide bytes.

### Exercise 10. Does `useInMemoryPgpKeys` keep the key out of process memory?

**Answer:** No; it is literally how the key is supplied in process memory.

### Exercise 11. What if a release is missing the signing key when policy mandates signing?

**Answer:** Fail closed; do not publish unsigned.

### Exercise 12. Does a GitLab masked variable redact JUnit XML?

**Answer:** Not automatically; sanitize files before uploading artifacts.

### Exercise 13. Why should Jenkins `sh` use a single-quoted Groovy string?

**Answer:** To prevent Groovy interpolation of secrets into command arguments.

### Exercise 14. Can the Gradle Build Cache contain a token?

**Answer:** Yes, when a task output contains a token; never cache secret-bearing outputs.

### Exercise 15. Does an encrypted Configuration Cache mean it can be publicly archived?

**Answer:** No; storage/key/ACLs still require protection.

### Exercise 16. Does `ArchiveNameAudit` PASS mean all tokens are safe?

**Answer:** No; the tool only inspects entry filenames.

### Exercise 17. What stdout does the Java lab print?

**Answer:** `PUBLIC_REPORT_CREATED`; `verifyPublicReport` prints `PUBLIC_REPORT_VERIFIED`.

### Exercise 18. What does the public report in the lab contain?

**Answer:** Two lines: `component=safe-artifact-demo` and `version=1.0.0`.

### Exercise 19. Does `publishToMavenLocal` need a remote password?

**Answer:** No in the lab. It only writes to the Maven local repository.

### Exercise 20. Should an untrusted PR receive publish credentials?

**Answer:** No. Separate trusted release jobs and apply least privilege.

### Exercise 21. Does rewriting history replace rotation?

**Answer:** No. Forks/backups may still hold the secret and the credential remains active.

### Exercise 22. Can a Docker image contain a key even if Git is clean?

**Answer:** Yes, if the build context/layers copied a private file.

### Exercise 23. Are production secrets appropriate in test fixtures?

**Answer:** No. Use synthetic data with no real privileges.

### Exercise 24. What if a signing private key leaks?

**Answer:** Revoke/retire it, issue a new key, update trust, and audit signatures.

### Exercise 25. What should be checked before publishing?

**Answer:** Tests, source scan, actual artifact/report content scan, provenance, signing credentials, and release permissions.

---

## 18. Pre-Merge/Pre-Release Checklist

- [ ] No unhandled tokens/passwords/private keys in Git diff/history?
- [ ] Appropriate `.gitignore` without ignoring the Gradle Wrapper?
- [ ] No hardcoded credentials in Java/Gradle scripts/resources?
- [ ] Test fixtures do not use production credentials?
- [ ] `GRADLE_USER_HOME`/`gradle.properties` have private ACLs?
- [ ] Maven repositories use HTTPS and typed credentials?
- [ ] Read-only dependency credentials separated from publish identities?
- [ ] CI secret store supplies credentials only during protected releases?
- [ ] Untrusted PRs/MRs do not run on agents holding production keys?
- [ ] Signing key/passphrase absent from Git/logs/artifacts?
- [ ] Signing requirement fails closed?
- [ ] Real secrets never passed via `-P`/`-D`/URL or `echo`?
- [ ] JAR/ZIP/`sourcesJar`/`javadocJar`/POM/test reports scanned?
- [ ] Entire project root or Gradle User Home never archived?
- [ ] Build Cache/Configuration Cache protected from secret-bearing data?
- [ ] Remote cache trusted writers and untrusted readers isolated?
- [ ] Keys never printed via `--debug`, Build Scans, or test reports?
- [ ] Artifacts carry commit/version/checksum/provenance?
- [ ] Release runs only after test/security gates?
- [ ] Incident response ready: revoke, rotate, cleanup, and audit?

## 19. Official Documentation

- [Gradle — Securing the Build Tool](https://docs.gradle.org/current/userguide/securing_build_tool.html): Wrapper, plugins, Gradle User Home, credentials, and caches.
- [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): repository policy.
- [Gradle — Supported Repository Protocols](https://docs.gradle.org/current/userguide/supported_repository_protocols.html): `PasswordCredentials`, lookup by repository name.
- [Gradle — Build Environment](https://docs.gradle.org/current/userguide/build_environment.html): `ORG_GRADLE_PROJECT_*`, `gradle.properties`, and Provider API.
- [Gradle — Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html): `useInMemoryPgpKeys`, `gpg-agent`, and signed publications.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): sensitive configuration state.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): task outputs and remote cache.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): publication metadata/artifacts.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): `distZip`.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): version pinning/verification.
- [GitLab — CI/CD Variables](https://docs.gitlab.com/ci/variables/): masked/protected variables.
- [GitLab — Job Artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/): artifact permissions and retention.
- [Jenkins — Credentials Binding](https://www.jenkins.io/doc/pipeline/steps/credentials-binding/): `withCredentials` and shell interpolation caveats.
- [Jenkins — Pipeline Syntax](https://www.jenkins.io/doc/book/pipeline/syntax/): protected release stages.
- [GitHub — Removing Sensitive Data](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository): history cleanup and risk.

**Conclusion:** Not committing secrets is only the first layer. Supply credentials from a **secret store**, use **typed Gradle credentials** and a signing backend with clear trust boundaries; keep secrets out of **Git history, resources, JARs/ZIPs, reports, logs, Build Scans, and caches**. Scan the exact outputs you upload, and grant signing/publishing rights only to protected release jobs. If exposed, **revoke/rotate first**, handle artifacts/history, and strengthen policies to prevent recurrence.
