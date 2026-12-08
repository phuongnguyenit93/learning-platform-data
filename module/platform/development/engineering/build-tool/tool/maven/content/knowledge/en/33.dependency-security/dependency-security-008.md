# Restricting Read, Publish, and Signing Permissions for Artifacts in Maven

> **Maven Build Tool · Dependency Security**  
> This lesson uses Maven 3.9.x, Java 17, and common CI/CD components. The focus is **least privilege** across three very different actions: **reading/downloading dependencies**, **publishing artifacts**, and **signing artifacts**. Examples include a self-contained Java 17 POM, two JUnit tests, `settings.xml` configurations for read-only and publisher roles, Maven Deploy Plugin 3.1.4, Maven GPG Plugin 3.2.8, a SHA-256/signature verification workflow, and an incident response checklist.

## 1. The problem: the same Maven repository, yet very different privileges

A developer opens a project and runs:

```bash
mvn -B clean verify
```

normally needing only to **read** Maven dependencies, parent POMs, plugins, and metadata from valid repositories. Building successfully does not require an account permitted to upload new binaries to the repository.

Conversely, a release pipeline running:

```bash
mvn -B clean deploy
```

may need **write permission** to a target repository. If artifacts must be signed, the signing step also requires **permission to use a trusted signing key**. Signing authority is permission to wield a cryptographic identity, not an ordinary upload permission.

Three distinct capabilities:

```text
READ (consume)
  Maven Resolver -> GET metadata/POM/JAR/plugin
                |
                v
      controlled dependency download

PUBLISH
  Maven Deploy Plugin -> write POM/JAR/metadata
                       to release/snapshot repository

SIGN
  Maven GPG Plugin or signing service
     -> use private key to produce detached signature
     -> consumer uses public key to verify
```

**Security principle:** an account that only needs to read must not have publish rights; an account allowed to publish must not automatically hold the signing key; a repository administrator should not by default hold the release signing key. In real deployments, authorization is enforced **at the repository server, IAM, and signing service**, not merely via the POM.

### 1.1. Why does this belong to "dependency security"?

If a read-only dependency-downloading account is leaked while also holding publish permissions, an attacker could attempt to **replace an artifact** or upload a malicious version into a namespace consumed by other projects. If a signing key is leaked, an attacker could sign forged artifacts under a trusted identity.

Confusing just one privilege can expand the **blast radius** from a single project to many consumers:

```text
A compromised CI job
          |
          +-- read-only --------> leaks private artifacts/metadata
          |
          +-- publish rights ---> uploads malicious artifact / overwrites release
          |
          +-- private key ------> creates signatures with trusted identity
          |
          +-- admin ------------> alters policies, accounts, deletes, retention
```

Actual risk depends on the repository manager, permission model, overwrite rules, and consumer verification. Never assume every system prevents release overwrites by default; **explicitly disable and test that protection**.

## 2. Distinguishing authentication, authorization, and integrity

- **Authentication:** the system knows who the principal is—such as a service account, token, or job identity.
- **Authorization:** what the principal is permitted to do on which repository/namespace/channel.
- **Integrity:** downloaded files match expected bytes, e.g., via SHA-256 comparison.
- **Authenticity:** the creator/signer genuinely matches a trusted identity.
- **Provenance:** tying an artifact digest to a source commit, builder, and build process.
- **Approval:** organizational sign-off permitting an artifact to release to a target environment.

A `<server>` entry in Maven `settings.xml` **only supplies authentication credentials**; it does not create an ACL on the repository. A `gpg --verify` check can confirm a signature matches a public key, yet without verifying that public key under a trust policy, the artifact is not established as safe.

### 2.1. Reference role matrix

This is a **suggested policy design**, not built-in Maven roles:

| Principal | Read artifact | Publish SNAPSHOT | Publish RELEASE | Sign release | Edit ACL / delete artifact |
| --- | --- | --- | --- | --- | --- |
| Developer / local build | Yes, only needed repos | Not by default | No | No | No |
| PR CI / test job | Yes, read-only | No | No | No | No |
| Snapshot publisher | Yes | Yes, exact SNAPSHOT namespace | No | No | No |
| Release publisher | Yes | No, unless specifically needed | Yes, exact version namespace | Not by default | No |
| Signing identity/job | Reads exact approved artifact | No | No | Yes, exact key and policy | No |
| Release approver | Reads evidence | No | Approval right, not upload token | Not by default | No |
| Repository administrator | Per operations | Per admin scope | Per admin scope | **Not by default** | Yes, audited and controlled |
| Production consumer | Yes, exact artifacts | No | No | No | No |

**Separation of duties** does not require every organization to create exactly eight roles. The core principle is knowing **which person, token, or job holds which permission**, over which resources, for how long, and how it could be abused.

### 2.2. Scoping dimensions to consider

Do not restrict solely by `read/write`:

- **Repository:** releases, snapshots, staging, mirror, hosted, or proxy.
- **Namespace:** `groupId`, package prefix, or owned project/tenant.
- **Version:** SNAPSHOT vs. release; whether overwriting the same GAV is allowed.
- **Action:** read, list, upload, overwrite, delete, update metadata, promote, sign.
- **Identity:** individual user, bot, GitHub/GitLab/Jenkins workflow, workload identity.
- **Environment:** development, test, protected release, production.
- **Time:** token TTL, rotation/revocation capability, audit history.
- **Network:** which hosts the runner is permitted to reach.
- **Approval:** signed tag, review, release manager, or protected environment.

Write access to a repository should **not** imply permission to delete existing releases or alter all ACLs. Where a server lacks granular namespace/action ACLs, use **separate repositories, proxy/promotion flows, or more restricted accounts** to achieve the same goal.

## 3. With what permissions does Maven fetch dependencies?

During a build, Maven Resolver downloads inputs such as:

```text
Parent POM
Imported BOM
Project dependency POM/JAR
Transitive dependency POM/JAR
Maven plugins and plugin dependencies
Build extensions
maven-metadata.xml / checksums
```

Inputs can come from Maven Central, private repositories, mirrors configured in `settings.xml`, or the local cache.

- Public artifacts usually **require no credentials**.
- Private artifacts may require a **read-only token**.
- When credentials are needed, Maven uses `<servers>` in `settings.xml` matching repository or mirror IDs.
- The local repository cache is local machine state, **not server access authorization**. Having a cached copy does not mean the principal currently holds remote read permission.

### 3.1. Why never put tokens in `pom.xml`?

`pom.xml` is usually committed to Git and can be published alongside artifacts. Placing tokens in the POM exposes secrets through source code, published POMs, build logs, effective POMs, or files shipped to consumers.

**Proper practice:** the POM declares required GAVs and repository locations, while credentials live in an **external `settings.xml`** or platform-supported credential helper/provider; CI injects secrets from a secret manager into the exact job needing them.

### 3.2. `repositories` differs from `pluginRepositories`

```xml
<repositories>
    <repository>
        <id>private-dependencies</id>
        <url>https://repo.example.invalid/maven/dependencies</url>
    </repository>
</repositories>
```

`<repositories>` handles dependency resolution; `<pluginRepositories>` handles Maven plugin resolution. Either may require read credentials depending on the environment.

The snippet above is an **illustrative fragment**; `example.invalid` is intentionally non-functional and does not appear in the runnable POM below. Builds using only Maven Central do not need private URLs.

### 3.3. Mirrors can change the actual authenticated endpoint

```xml
<mirrors>
    <mirror>
        <id>company-read-mirror</id>
        <mirrorOf>*</mirrorOf>
        <url>https://repo.example.invalid/maven/public-group</url>
    </mirror>
</mirrors>
```

When a mirror applies, the mirror becomes the actual endpoint and Maven can look up credentials by **mirror ID**. The server entry must match the ID of the endpoint actually contacted; do not look only at `<repository><id>` in the POM and guess.

`mirrorOf=*` is a **broad routing rule**; it does not isolate namespaces or grant permissions. Enforce **server-side ACLs** on the repository manager, secure the network, and vet proxied upstreams.

## 4. Consumer `settings.xml`: read-only and without signing keys

A **template for a private company mirror**, non-runnable until real URLs, accounts/tokens, and scopes are supplied:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0
                              https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <mirrors>
        <mirror>
            <id>company-read-mirror</id>
            <mirrorOf>*</mirrorOf>
            <url>https://repo.example.invalid/maven/public-group</url>
        </mirror>
    </mirrors>
    <servers>
        <server>
            <id>company-read-mirror</id>
            <username>${env.MVN_READ_USER}</username>
            <password>${env.MVN_READ_TOKEN}</password>
        </server>
    </servers>
</settings>
```

Maven Settings Reference supports **environment variable** interpolation via `${env.VAR_NAME}`. Here, `MVN_READ_USER` and `MVN_READ_TOKEN` must be supplied by CI **from a secret manager**; never copy a real token into the repository.

**Important:** placing `MVN_READ_TOKEN` in settings **does not make the token read-only**. Administrators must issue a credential with a **read-only ACL on the repository manager**. If the underlying credential actually has publish rights, Maven can still upload with it if a job or plugin invokes a write action.

### 4.1. Verifying read-only permissions non-destructively

Before granting to PR CI:

1. Inspect the principal's permissions in the dashboard/IAM/repository manager.
2. Attempt to download an authorized private artifact using a **read-only test account**.
3. Attempt to access an unauthorized namespace; expect denial.
4. Against a **dedicated test repository**, perform a negative publish test with a canary version and expect **403/unauthorized**; never test writes blindly against a production release repository.
5. Check server audit logs to confirm action and principal match.
6. Ensure `delete`, `overwrite`, and `role management` are not granted to read-only tokens.

HTTP 401 typically indicates missing/invalid authentication; HTTP 403 typically indicates authenticated yet forbidden by policy. Repository providers may vary in exact responses; consult server logs and repository-hiding behavior.

### 4.2. Which jobs can use a read-only token?

- Local developers authorized to read internal libraries.
- CI build/test jobs on protected branches per organizational rules.
- Runtime dependency downloaders/production deployments if reading approved artifacts.
- SBOM/license/vulnerability scanners needing only to fetch artifacts.

For **untrusted fork pull requests**, avoid supplying private credentials to the job. If a build requires private dependencies while source comes from an untrusted fork, use isolation, caching/proxying, or review policies instead of elevating PR job privileges just to turn builds green.

## 5. Publishing artifacts: `distributionManagement` differs from `<repositories>`

Maven Deploy Plugin uses **`distributionManagement`** to decide where to upload artifacts during the `deploy` phase. Read dependency repositories are declared via `<repositories>`/`pluginRepositories` and settings, not `distributionManagement`.

Example release/snapshot destinations:

```xml
<distributionManagement>
    <repository>
        <id>release-write</id>
        <url>https://repo.example.invalid/maven/releases</url>
    </repository>
    <snapshotRepository>
        <id>snapshot-write</id>
        <url>https://repo.example.invalid/maven/snapshots</url>
    </snapshotRepository>
</distributionManagement>
```

This is an **illustrative fragment**; `.invalid` is intentionally undeployable to avoid triggering real publishing actions in the lesson.

### 5.1. `id` is a credential lookup key, not a permission

Example publisher job `settings.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <servers>
        <server>
            <id>release-write</id>
            <username>${env.MVN_PUBLISH_USER}</username>
            <password>${env.MVN_PUBLISH_TOKEN}</password>
        </server>
    </servers>
</settings>
```

`release-write` **must match** `<distributionManagement><repository><id>` if Maven Deploy Plugin needs that credential.

**However:** the ID is a **local configuration label**, not a Maven-enforced role, and it does not restrict the server to release-write only. Real permissions must be enforced on the repository manager:

```text
identity:  release-publisher
actions:   read + upload ONLY
scope:     approved release repository / approved groupId
deny:      snapshots unless needed; delete; overwrite; manage permissions
```

The `actions` names above are a **policy model**, not universal ACL syntax across Nexus/Artifactory/Central Portal. Each platform has its own permission UI/APIs.

### 5.2. Difference between `mvn install` and `mvn deploy`

```bash
mvn -B clean install
```

typically builds, tests, and copies artifacts into the **local Maven repository**. This needs no remote publisher token.

```bash
mvn -B clean deploy
```

runs the default lifecycle through `deploy`, where Maven Deploy Plugin uploads the artifact, POM, attached artifacts, and metadata to the **remote repository**.

`mvn deploy` **does not publish to Maven Central by default**; it pushes to the **configured destination** and only when credentials/permissions/network allow. For the modern Central Portal, publishing may require a **provider-specific plugin/API** instead of assuming every repository uses classic Maven Deploy Plugin. Check your publisher's documentation before designing the job.

### 5.3. Why shouldn't the publisher job hold signing authority?

If a publisher token is leaked, an attacker can attempt unauthorized artifact uploads. If that same job also holds the private signing key, the attacker can sign forged artifacts under a trusted identity, magnifying the incident.

For higher assurance, design:

```text
Build/test job  --artifact SHA-256-->  Signer job/service
    read-only                           signing-only identity
                                             |
                                             v
                                   signatures + attestation
                                             |
                                             v
                                    Publisher/promotion job
                                   publish-only token + approval
```

Each job must verify **the exact same artifact digest** passed from the preceding step. Never re-run `mvn package`, which could inadvertently produce different JAR bytes before signing or publishing.

## 6. Signing artifacts: a signature is not a deploy password

For Maven artifacts, a traditional mechanism is **Maven GPG Plugin**, creating OpenPGP **detached signatures** (typically `.asc` files) for the JAR, POM, and attached artifacts. Consumers verify using a trusted public key.

- **Public keys** can be shared for verification.
- **Private signing keys** must remain secret.
- **Passphrases** protect stored/entered private keys, yet a passphrase is not a repository upload password.
- **Signing authority** governs which key is allowed to sign which release.
- **Publishing authority** governs which principal can upload artifacts to which repository.

`GPG Plugin:sign` does not grant `mvn deploy` permission; `mvn deploy` does not automatically create signatures if signing is unconfigured or skipped.

### 6.1. GPG signatures and SHA-256 have distinct responsibilities

| Mechanism | Answers | Does not answer on its own |
| --- | --- | --- |
| JAR SHA-256 | Do file bytes match the expected digest? | Who created, signed, or whether it is trusted |
| OpenPGP `.asc` signature | Is the signature valid for the matching public key? | Whether that public key is the trusted release key |
| Maven GAV/version | How the artifact is named in the repository | Whether the bytes match the approved release |
| Git signed tag | Which Git signing key signed the tag object | Whether the JAR artifact was built faithfully from that tag |
| Provenance/attestation | Ties artifact digest to source/build/builder | Trust policy is only satisfied once signers are verified |
| Repository ACL | Who can upload/read per server policy | Whether the artifact is safe at runtime |

A signature **valid** under a public key **does not mean that key is trusted**. Check the fingerprint/identity against a list of trusted release keys, and check expiration, revocation, rotation, and policy.

### 6.2. GPG detached signatures differ from `jarsigner`

Maven GPG Plugin typically creates **detached signature files alongside the artifact**. `jarsigner` embeds Java JAR signatures as entries inside the ZIP/JAR itself. The two approaches differ in packaging, verification tools, and trust policies.

In this lesson, **signing artifacts** refers to detached OpenPGP signatures for artifacts/POMs, **not** JARs signed with `jarsigner` for Java runtime verification.

### 6.3. Who may use the signing key?

A sound model:

```text
Release signing key
    |
    +-- usable only by a protected signer job/service
    +-- only after verifying artifact digest and approval
    +-- private key never exposed to PR/test jobs
    +-- audits every signing operation and caller identity
    +-- rotated/revoked per policy
```

Where an HSM/KMS or signing service supports your required format, have CI **invoke a signing operation** instead of pulling the private key onto the runner. **Do not assume every HSM/KMS generates OpenPGP `.asc` signatures compatible with GPG Plugin**; verify provider integration. If using a software GPG key, minimize exposure via isolated runners, secret injection, and controlled cleanup of ephemeral key material after the job.

## 7. `Maven GPG Plugin 3.2.8`: configuration and safe usage

Maven GPG Plugin provides the goal:

```text
org.apache.maven.plugins:maven-gpg-plugin:3.2.8:sign
```

Official docs describe `gpg:sign` as signing the project artifact, POM, and attached artifacts, typically bound to `verify`.

Example **strictly inside a `release-sign` profile**, avoiding forcing local developers to hold keys:

```xml
<profiles>
    <profile>
        <id>release-sign</id>
        <build>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-gpg-plugin</artifactId>
                    <version>3.2.8</version>
                    <configuration>
                        <bestPractices>true</bestPractices>
                    </configuration>
                    <executions>
                        <execution>
                            <id>sign-release-artifacts</id>
                            <phase>verify</phase>
                            <goals>
                                <goal>sign</goal>
                            </goals>
                        </execution>
                    </executions>
                </plugin>
            </plugins>
        </build>
    </profile>
</profiles>
```

This is a **POM fragment**; in the complete lab below it sits inside `<project>`.

`bestPractices=true` instructs the plugin to reject insecure passphrase-passing patterns it recognizes (since 3.2.0). On workstations, use **GPG agent** to prompt/cache passphrases. In non-interactive CI, use plugin-supported secret delivery such as **`MAVEN_GPG_PASSPHRASE` injected by a secret manager**, never hardcoded in the POM or CLI command.

### 7.1. Practices to avoid

**Never** run:

```bash
mvn deploy -Dgpg.passphrase=actual-secret
```

Command-line arguments can leak via shell history, process tables, and logs. Maven GPG Plugin now warns/deprecates this parameter; with `bestPractices=true`, unsafe patterns can fail the job.

**Never** place private keys or passphrases in:

```text
pom.xml
src/main/resources
src/test/resources
forgotten-.gitignore-secret-file
CI logs/artifact bundles
container image layers
shared cached home directories
```

`.gitignore` cannot rescue a secret once committed; revoke/rotate it and scrub history per policy. A weakly "encrypted" secret stored right beside its decryption key is no longer secure either.

### 7.2. Verifying a detached signature

Suppose a publisher provides:

```text
artifact-privilege-lab-1.0.0.jar
artifact-privilege-lab-1.0.0.jar.asc
```

and you have imported the **right public key** into your keyring after independently verifying its fingerprint:

```bash
gpg --verify artifact-privilege-lab-1.0.0.jar.asc artifact-privilege-lab-1.0.0.jar
```

`gpg --verify` should exit cleanly for a valid cryptographic signature. Then **inspect the fingerprint** and compare it against the trusted signer identity through a reliable channel:

```bash
gpg --list-keys --fingerprint
```

If the signature is cryptographically valid yet belongs to an unfamiliar or unauthorized key, **do not** mark the release trustworthy. If `.asc` files from Maven GPG Plugin reside elsewhere, pick up the exact signatures from `target/`, build outputs, or repository publish outputs without guessing fixed paths.

### 7.3. Comparing digests before and after signing

A detached signature does not alter the signed JAR bytes. You can compute:

```bash
sha256sum target/artifact-privilege-lab-1.0.0.jar
```

before and after signing to confirm **the JAR hash stays unchanged**. The signature file has its own hash if recorded.

If any repacking, shading, or artifact transformation happens **after signing**, the signature will no longer match the final JAR. The proper order is **finalize bytes first, then sign**, or re-sign the exact transformed and approved bytes.

## 8. Complete Java 17 POM: runs normally without needing publish/sign

The lab project pins exact plugin versions. The release repository URL in `distributionManagement` uses `.invalid` to **prevent accidentally publishing to a real destination**. Builds and tests work normally via Maven Central or an approved mirror; only **`deploy`** attempts the illustrative URL.

### 8.1. Directory tree

```text
artifact-privilege-lab/
├── pom.xml
└── src/
    ├── main/java/org/example/security/ReleaseApp.java
    └── test/java/org/example/security/ReleaseAppTest.java
```

Requires **Maven 3.9.x**, **JDK 17+**, and network/mirror access sufficient to resolve public test dependencies and plugins. No GPG private key or remote publisher token is needed to run `mvn clean verify`.

### 8.2. `pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>artifact-privilege-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
    <name>Artifact Privilege Lab</name>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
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
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.6.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.5.1</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>org.example.security.ReleaseApp</mainClass>
                        </manifest>
                    </archive>
                </configuration>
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
            <id>release-write</id>
            <url>https://repo.example.invalid/maven/releases</url>
        </repository>
        <snapshotRepository>
            <id>snapshot-write</id>
            <url>https://repo.example.invalid/maven/snapshots</url>
        </snapshotRepository>
    </distributionManagement>

    <profiles>
        <profile>
            <id>release-sign</id>
            <build>
                <plugins>
                    <plugin>
                        <groupId>org.apache.maven.plugins</groupId>
                        <artifactId>maven-gpg-plugin</artifactId>
                        <version>3.2.8</version>
                        <configuration>
                            <bestPractices>true</bestPractices>
                        </configuration>
                        <executions>
                            <execution>
                                <id>sign-artifacts</id>
                                <phase>verify</phase>
                                <goals>
                                    <goal>sign</goal>
                                </goals>
                            </execution>
                        </executions>
                    </plugin>
                </plugins>
            </build>
        </profile>
    </profiles>
</project>
```

**Three distinct behaviors from the same POM:**

1. `mvn clean verify`: builds and tests **without signing**, never touching remote deployment.
2. `mvn -Prelease-sign clean verify`: builds/tests, then **signs** at `verify` when a valid GPG signer/key is configured.
3. `mvn -Prelease-sign clean deploy`: builds/tests/signs, then **attempts to publish** to the `distributionManagement` URL with matching credentials and server permissions.

**Designed-in safety:** the signing profile is **inactive by default**; repository URLs are intentionally fake. **Do not run the `deploy` example verbatim expecting success.** Real publishing requires replacing destinations, configuring ACLs, provisioning signing identities, CI approvals, and verifying uploaded artifacts.

### 8.3. `src/main/java/org/example/security/ReleaseApp.java`

```java
package org.example.security;

public final class ReleaseApp {
    private ReleaseApp() {
    }

    public static String message() {
        return "ARTIFACT PRIVILEGES: SEPARATE";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

With no runtime dependencies outside the JDK, the JAR runs via `java -jar` thanks to the `Main-Class` manifest entry configured in Maven JAR Plugin.

### 8.4. `src/test/java/org/example/security/ReleaseAppTest.java`

```java
package org.example.security;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ReleaseAppTest {
    @Test
    void textIsDeterministic() {
        assertEquals("ARTIFACT PRIVILEGES: SEPARATE",
                     ReleaseApp.message());
    }

    @Test
    void textMentionsPrivileges() {
        assertTrue(ReleaseApp.message().contains("PRIVILEGES"));
    }
}
```

JUnit Jupiter 5 supports package-private test classes/methods; `ReleaseAppTest` matches Surefire conventions, so Surefire Plugin 3.6.1 runs both tests once dependencies resolve.

### 8.5. Running locally or in read-only PR CI

From the root directory:

```bash
java -version
javac -version
mvn -version
mvn -B clean verify
```

Expected outputs:

```text
target/classes/org/example/security/ReleaseApp.class
target/test-classes/org/example/security/ReleaseAppTest.class
target/surefire-reports/TEST-org.example.security.ReleaseAppTest.xml
target/artifact-privilege-lab-1.0.0.jar
```

**Expected summary line** for the two tests:

```text
Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
```

Running the JAR:

```bash
java -jar target/artifact-privilege-lab-1.0.0.jar
```

**Exact program stdout**:

```text
ARTIFACT PRIVILEGES: SEPARATE
```

This is a **complete runnable program**: proper package, proper `main` signature, `Main-Class` in the JAR, and Java 17-compatible JUnit tests.

It **does not mean** building against public Central needs a `settings.xml` containing secrets. When only reading public dependencies/plugins, Maven resolves through Central by default without a token.

### 8.6. Performing a safe dry-run without a real repository

You can inspect the POM, tests, JAR, and artifact digest with:

```bash
mvn -B clean verify
jar tf target/artifact-privilege-lab-1.0.0.jar
```

Read the manifest:

```bash
unzip -p target/artifact-privilege-lab-1.0.0.jar META-INF/MANIFEST.MF
```

`unzip -p` requires `unzip` to be installed; on Windows, inspect the JAR with a ZIP tool. You do not need to run `deploy` to test compilation and unit tests. If `unzip` is absent, `jar tf` still lists entry names without printing manifest contents.

Compute the hash on Linux/macOS:

```bash
sha256sum target/artifact-privilege-lab-1.0.0.jar
```

or Windows PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 .\target\artifact-privilege-lab-1.0.0.jar
```

The hash has **no fixed value to copy into a README**, since it depends on actual JAR bytes. Use the output from your built file and record it in release records when publishing.

### 8.7. Signing profile needs a real key, never committed with source

Once an authorized signer is configured:

```bash
mvn -B -Prelease-sign clean verify
```

generates signatures for the project artifacts and POM. This command is **strictly for configured signing environments**; without a key, the job fails, which is **the intended policy** rather than signing with an unverified key.

`bestPractices=true` does not generate GPG keys or enforce user ACLs; it checks secret-handling patterns recognized by the plugin. Private key access must be enforced by **the signing service, GPG home, and runner policy**.

## 9. Boundaries between build, sign, and publish in CI

There are two distinct design levels.

### 9.1. Basic level: a release job using a Maven signing profile

```text
Protected release tag + approval
         |
Maven clean verify with release-sign profile
         |
Signature files + JAR + POM
         |
Maven deploy to release repository
```

Pros: familiar and simple with Maven GPG Plugin. Cons: **if the private key is injected from the start of the job**, build plugins, test code, or scripts in that job could access the secret. Thus this level **does not achieve complete signer isolation**.

**Also required:** protected runners/branches, approvals, plugin/dependency trust, runner isolation, never running untrusted PR code with secrets, short-lived tokens, and auditing.

### 9.2. High-isolation level: signer separated from builder

```text
Untrusted/ordinary build job
    - reads dependencies only
    - compile + tests
    - no signing key / publisher token
             |
             v
Immutable build artifact + SHA-256 + tests
             |
             v
Release approval/verify source and digest
             |
             v
Isolated signer
    - fetches only vetted files
    - does not execute Maven project/scripts from source
    - signing key held in protected HSM/KMS/agent
    - outputs detached .asc
             |
             v
Publisher
    - uploads only exact approved bytes/signatures/POM
    - namespace-scoped write token
    - holds no signing key
```

In this model, a signing service or GPG CLI operates on the **securely transferred JAR file**, without re-executing Maven goals from a potentially modifiable POM. When calling `gpg` directly with a pre-configured key:

```bash
gpg --armor --detach-sign \
    --output artifact-privilege-lab-1.0.0.jar.asc \
    artifact-privilege-lab-1.0.0.jar
```

This illustrates signing **inside the signer environment**, not automated publishing. The signer job must receive the **expected SHA-256 from the approval record** and verify it before signing. POMs and attached artifacts require separate signatures per release policy; signing **just one JAR** does not sign all Maven publication files.

### 9.3. Why is artifact promotion better than rebuilding in the publish job?

Suppose:

```text
Job A: mvn clean verify -> JAR A -> tests PASS -> hash A
Job B: mvn clean deploy -> Maven rebuilds -> JAR B
```

If Job B produces different JAR bytes, the released artifact **is not** artifact A that was tested. Better practice is to **promote exact approved bytes** from an immutable staging artifact store, or prove `hash A = hash B`.

Differences between JARs can arise from timestamps, SNAPSHOT dependencies, plugin/JDK versions, embedded build IDs in resources, code generation, or other files. This ties directly into **dependency security and supply-chain integrity**.

## 10. Access boundaries in CI: where secrets are permitted

CI typically spans at least four contexts:

| Job | Source trust | Network/data access | Secrets granted |
| --- | --- | --- | --- |
| PR build | Potentially untrusted | Public/approved read-only deps | No publisher token or GPG private key |
| Protected branch build | Better controlled | Private read-only if needed | Minimal read-only token |
| Release signer | Trusted approval/artifact | Artifact store + signing service | Specific signing right; no admin repo token |
| Release publisher | Trusted release gate | Repository release endpoint | Scoped publisher credential; no GPG private key |

**Job privileges must depend on the trigger's trust level**, not merely the workflow name. A PR from a fork, a user-input-driven event, or a workflow modifiable by contributors must never access release secrets.

### 10.1. Protected tags and environment approvals

Build releases strictly from **the exact approved commit or tag**:

```bash
git rev-parse --verify HEAD
git rev-parse --verify "refs/tags/v1.0.0^{commit}"
```

Both commit IDs must match per release policy. `refs/tags/v1.0.0^{commit}` peels an annotated tag to its commit. If the organization requires **signed tags**, verify with `git tag -v` against a trusted signing key policy. Signing a Git tag is still **distinct** from signing Maven artifacts.

Release jobs should run exclusively from protected refs and protected environments with required approvals. Never decide token issuance using an environment variable freely set by a PR author.

### 10.2. Short-lived, narrowly scoped tokens—one credential per job

Per OWASP Secrets Management guidance, prefer secrets with **short TTLs**, rotation/revocation support, restricted scope, and attribution. Where repository providers support OIDC/workload identity or token exchange, long-lived credentials can be minimized; **do not assume every Maven repository supports OIDC directly**.

Where a provider uses user tokens or API keys, still enforce:

- Dedicated publisher identity for CI.
- Scoped to specific repositories/namespaces and upload rights.
- Stored in protected environment secrets or a secret manager.
- Never reuse personal admin tokens.
- Rotate tokens when roles/jobs/policies change or exposure is suspected.
- Never issue tokens to untrusted PRs, test jobs, or untrusted reusable workflows.
- Revoke tokens and inspect audit logs immediately during an incident.

### 10.3. Do not treat `masking` as the sole protection

CI secret masking has limits; tokens can be transformed, encoded, split, printed in exceptions, or exfiltrated over the network. A job able to read environment variables can typically wield that token directly.

**Never rely on the assumption "since logs mask the token, malicious code cannot steal it".** Restrict job access, network egress, token scope/TTL, and execution of untrusted code.

## 11. Protecting `settings.xml` and GPG credentials

### 11.1. Common locations

Maven uses user settings:

```text
~/.m2/settings.xml
```

and global settings:

```text
${maven.home}/conf/settings.xml
```

Users can specify alternate settings via:

```bash
mvn -s path/to/settings.xml clean verify
```

This **does not** automatically secure the file path holding secrets. CI should generate per-job settings, apply restrictive file permissions, wipe them upon completion per policy, and never upload them as build artifacts.

### 11.2. Secret injection with environment variables

Maven Settings Reference supports interpolating `${env.MVN_READ_TOKEN}` and similar variables. This avoids committing literal tokens, yet **environment variables remain readable by processes inside the same job**.

A **read-only** job should receive only required `MVN_READ_*` env vars. Only a **publish-only** job receives `MVN_PUBLISH_*`. Only the **signer** step holds access to keys/passphrases or the signing service; never inject all secrets as workflow-wide global variables.

### 11.3. Maven 3 password encryption is not a secret vault

Apache Maven 3.x includes password encryption using `settings-security.xml`, yet Maven docs explicitly describe its protection as **obfuscation-grade**, not resilient against an attacker who can read both ciphertext and master material.

Therefore:

- Never treat a Maven 3-encrypted password as safe to commit to Git.
- Never store `settings.xml` and `settings-security.xml` together in a shared workspace.
- Enforce restrictive file permissions and use a proper secret manager/CI secrets.
- Govern user permissions and credential lifecycles.
- Maven 4 uses a different encryption mechanism; do not apply Maven 4 assumptions to Maven 3.

### 11.4. Do not pass secrets as Maven properties

Commands such as:

```bash
mvn -Drepository.password=actual-secret deploy
```

can leak via process arguments, logs, and history. In CI, use secure settings injection or supported credential providers; never put credentials in `.mvn/maven.config` or `pom.xml`.

Likewise for GPG passphrases: **never** use `-Dgpg.passphrase=...`. Use `gpg-agent` or securely injected CI environment variables per Maven GPG Plugin docs, and ensure key material is never written to logs or artifacts.

## 12. Repository manager permissions: policies must be tested server-side

A repository manager may serve:

```text
maven-public-group    read dependencies
maven-snapshots       upload SNAPSHOTs
maven-releases        upload immutable releases
quarantine            vet external artifacts
staging               review before promotion
```

Names in this diagram are **organizational examples**; Maven does not create these repositories itself.

### 12.1. Read-only policy

- Permits reading POMs/JARs/metadata within required namespaces.
- Disallows upload, overwrite, delete, or ACL modifications.
- Restricts access to private artifacts/sources where required.
- Audits anomalous access behavior.
- Enforces TLS and restricts repository URLs/egress.

### 12.2. Snapshot publisher policy

- Allows uploads solely to the SNAPSHOT repository.
- Restricted to namespaces owned by the project/team.
- Where multiple snapshots share a version, enforce retention, quotas, and auditing.
- Disallows uploading or deleting releases.
- Holds no release signing key.

### 12.3. Release publisher policy

- Uploads only approved release coordinates.
- Prohibits overwriting an existing release GAV.
- No delete or ACL-modification permissions by default.
- Ties CI identity, source commit, artifact digest, and approval record together.
- Verifies signatures/provenance per policy if the repository supports it; otherwise a separate gate enforces it.
- Uses short-lived tokens where supported by the provider.

### 12.4. Signer policy

- Permitted to sign only artifacts belonging to approved projects/versions/commits.
- Private key never leaves to worker nodes if a signing service can be used.
- Holds no arbitrary repository publish permissions.
- Creates audit records linking artifact digest, key ID/fingerprint, caller, and timestamp.
- Maintains revocation/rotation procedures and compromise response.

### 12.5. Admin is not signer

A repository admin manages users/ACLs, repository configs, retention, and staging. Yet **an admin should not automatically be granted the private release signing key**. If one account holds server admin, publisher, and signer simultaneously, the blast radius of compromise is massive.

## 13. Bypasses to watch for when designing publish permissions

### 13.1. `deploy:deploy-file`

Besides `deploy:deploy`, Maven Deploy Plugin offers:

```text
deploy:deploy-file
```

This goal can publish **any caller-specified file**, not necessarily built from the current Maven project. Consequently, restricting a pipeline script to `mvn deploy` **is not a security boundary** if the credential permits arbitrary uploads.

**Real defense:** server-side namespace ACLs, release immutability, approvals, and auditing of all uploads.

### 13.2. `-DaltDeploymentRepository`

Maven Deploy Plugin provides parameters to target a different deployment repository than the POM when supported by the goal/version. Someone controlling the command line can try redirecting uploads elsewhere.

If a credential is overly broad, swapping the URL enables unauthorized publishing. **Never** treat a fixed `distributionManagement` in the POM as a strong barrier; protect destinations and identities at the repository and CI policy layers.

### 13.3. Arbitrary plugins and build extensions

A POM can declare Maven plugins or extensions that execute code during the build. If the CI runner holds secrets, plugin scripts or test code in the same process/job can read them.

Therefore, build and tests must run **before** release secrets are provisioned in an isolated environment. Never mix untrusted plugin goals with signing keys in the same job when high isolation is required. Allow only approved plugins/repositories, pin versions, and track dependency provenance.

### 13.4. Repository proxy/namespace confusion

If a private dependency shares a `groupId:artifactId` with an artifact in a public repository, the resolver can download from the wrong source when mirror/repo policies are weak or internal artifacts are mismanaged. This supply-chain risk is known as **dependency confusion**.

Mitigations include: unifying behind a repository manager, controlling upstreams, prioritizing and isolating internal namespaces per policy, locking versions/digests, and blocking unauthorized publishing into organizational `groupId`s. **Read-only client credentials do not eliminate dependency confusion.**

### 13.5. SNAPSHOT overwrites

In many repository managers, SNAPSHOT artifacts can be updated frequently. Hence snapshot publisher tokens **must never be used for release publication**. Release consumers must not depend on unlocked/unattested SNAPSHOTs.

SNAPSHOT upload rights should stay within project sandboxes or dedicated repositories with auditing and retention. Immutable release repositories require separate policies.

## 14. Verifying signed artifacts before consumer use

A consumer can perform:

1. Resolve **the exact approved GAV**, classifier, and repository.
2. Download the **JAR/POM** and corresponding signatures via a controlled channel.
3. Compute the SHA-256 of the actual JAR file.
4. Compare the SHA-256 against a trusted release record or attestation.
5. Run `gpg --verify` on both the JAR and POM signatures per policy.
6. Match the signer fingerprint against a trust list and check key status.
7. Inspect provenance linking source commit, builder, and artifact digest.
8. Check vulnerability and license policies for dependencies.
9. Promote/deploy **only the exact bytes** that were tested, signed, and approved.

**Never equate a valid signature with harmless software.** Signing binds a key identity to bytes; it does not scan for malware or prove code is vulnerability-free.

### 14.1. Example fields to record

```text
groupId=org.example
artifactId=artifact-privilege-lab
version=1.0.0
packaging=jar
sourceCommit=<full Git object ID of approved run>
ciRunId=<CI-assigned ID>
artifactSha256=<actual hash of final JAR>
signerFingerprint=<verified fingerprint>
testResult=<verified CI test summary>
repository=<verified destination URL>
approval=<release approval record>
```

This is an **illustrative schema template**, not a real data file; placeholder values in angle brackets must be replaced with **real system-verified data**. Never treat these as "evidence" unless linked to actual file digests and CI runs.

### 14.2. Negative tests: wrong permissions must be denied

An ACL test plan on a **dedicated test/staging repository**:

| Test | Identity used | Action | Expected |
| --- | --- | --- | --- |
| 1 | Reader | GET permitted artifact | Succeeds |
| 2 | Reader | Upload canary artifact | Denied |
| 3 | Reader | Delete canary artifact | Denied |
| 4 | Snapshot publisher | Upload to SNAPSHOT sandbox | Succeeds |
| 5 | Snapshot publisher | Upload to release sandbox | Denied |
| 6 | Release publisher | Upload new approved release version | Succeeds |
| 7 | Release publisher | Overwrite same release GAV | Denied |
| 8 | Release publisher | Delete/modify ACL | Denied |
| 9 | Signer | Sign approved digest | Succeeds |
| 10 | Signer | Use key to sign out-of-policy digest | Denied |
| 11 | PR/test job | Read publisher/signing secrets | Not provisioned |
| 12 | Consumer | Verify signature with right key | PASS |
| 13 | Consumer | Verify artifact altered by one byte | FAIL |

Prerequisite: test in an **explicitly authorized test environment**. Never run canary uploads or deletions against a production release repository or real secrets without rollback and approval controls.

## 15. Signing key lifecycle policy

### 15.1. Initialization

- Select algorithm, key size, and expiration per policy.
- Generate the key in a trusted environment, preferring hardware-backed keys where suitable.
- Separate signing identities by project, organization, or sensitivity tier.
- Record the public key fingerprint and verify it via an independent channel.
- Define who may request signing and which artifacts/digests qualify.

### 15.2. Storage and usage

- Private keys never belong in Git repositories or public artifact registries.
- Never send private keys via chat, issue trackers, or plain email.
- Use `gpg-agent` or a signing service to avoid exposing raw keys.
- Grant signing access strictly inside a protected signer job post-approval.
- Never execute untrusted source scripts inside a key-access environment.
- Audit every signature operation and alert on unusual signing volumes.

### 15.3. Rotate, revoke, recover

- Establish a rotation schedule aligned with risk/policy.
- Record old/new fingerprints and transition windows.
- Upon key compromise: halt releases, revoke/disable the key, rotate credentials, notify consumers, and assess artifacts signed during the suspected window.
- Never allow a revoked private key to continue signing new releases.
- Separate **revocation** from **deletion**: consumers may still need to verify historical artifacts against policy and signing timestamps even after a key is retired.

### 15.4. Distinguishing three compromise levels

| Compromised | Potential impact | Response priority |
| --- | --- | --- |
| Read token | Unauthorized access to private dependencies/metadata | Revoke token, investigate downloads, review data exposure |
| Publish token | Unauthorized uploads/overwrites if ACLs are weak | Revoke, freeze repository, audit uploads, verify digests |
| Private signing key | Signing forged binaries under trusted identity | Halt signing, revoke/rotate key, audit signatures/publications |

Never respond to a compromised private signing key merely by changing a publisher password; those are two independent authorities.

## 16. Common errors and misconceptions

| Symptom / misconception | Cause or limitation | Resolution |
| --- | --- | --- |
| Reader token can still upload | Server-side token permissions too broad | Fix repository ACL; issue new token |
| POM/settings `<server>` creates permissions | `<server>` only supplies credentials | Configure ACLs on server/IAM |
| `mvn verify` fails expecting a GPG key | Signing profile unintentionally active | Activate profile only on trusted release jobs |
| Deploy returns 401 | Missing/wrong/expired credential | Check server ID and secret injection |
| Deploy returns 403 | Principal lacks action/repo permission | Check ACL; do not widen permissions blindly |
| Can deploy snapshots but not releases | Account scoped per repository | Use proper release publisher identity post-approval |
| Deploys to a different repository | `altDeploymentRepository` or altered job config | Lock targets and server-side namespace scopes |
| GPG "Good signature" with unfamiliar key | Cryptographic validity ≠ trust | Compare fingerprint against allowlist |
| JAR `.asc` fails verification | Altered file or mismatched signature/file/key | Verify exact bytes and signing key |
| `-Dgpg.passphrase` rejected | `bestPractices` blocks weak secret handling | Use agent or platform-injected env secrets |
| Encrypted `settings.xml` still leaks secrets | Maven 3 encryption is only obfuscation | Use secret manager and file permissions |
| CI PR can use publisher token | Secret provisioned across wrong trust boundary | Protected environments and job isolation |
| GPG private key baked into container image | Layers/images/caches can be extracted | Never embed keys in images |
| GPG key sits on shared runner | Compromised runner or cross-job read | Ephemeral signer runner/service |
| Snapshot token can overwrite releases | Overly broad ACL | Separate repositories and permissions |
| Release repository allows overwriting same GAV | Immutability disabled | Disable overwrites; audit changes |
| Tests PASS yet deployed artifact hash differs | Rebuilt between sign and publish jobs | Promote exact approved bytes |
| Signed JAR yet unsigned POM | Signing workflow processed only the JAR | Sign POM and attached artifacts per policy |
| Valid signature yet wrong version | Missing GAV/commit approval gate | Match source tag, version, and digest |
| `mvn deploy` sends credentials to wrong host | Modified mirror/server/URL | Allowlist endpoints, review config, restrict egress |
| Consumer trusts checksum from tampered channel | Both artifact and hash were modified | Use trusted digests/attestations |
| One service account shared across 5 teams | No namespace scoping | Separate service accounts per repo/team |
| Admin token injected into every build | Excessive privilege and blast radius | Least-privilege roles and secret broker |
| `gpg --verify` PASS ⇒ clean software | Signatures do not scan vulnerabilities | Scan/QA source, binaries, and provenance |
| Central Portal publish rejects direct `mvn deploy` | Provider flow/API/plugin differs from legacy | Read provider docs; do not guess repo capabilities |
| Opening private repo broadly to public PRs | Untrusted workflows requesting secrets | Use review, isolation, and least privilege |

### 16.1. Runbook when credential exposure is suspected

1. **Halt jobs holding sign/publish permissions** and revoke suspected compromised tokens/keys.
2. Preserve audit logs, CI run IDs, and repository upload histories.
3. Identify the compromised credential type: read, publish, sign, or admin.
4. Determine repo/namespace scope, token TTL, and which workflows received it.
5. Compare SHA-256/signatures of recently published artifacts against approved release records.
6. For signing keys: identify anomalous signing timestamps and revoke/rotate per policy.
7. Restore releases from trustworthy artifact bytes rather than merely bumping version text.
8. Rotate related secrets and tighten server ACLs and protected environments.
9. Audit untrusted CI triggers, `settings.xml`, POM plugins, and runner egress.
10. Write a post-incident review and add negative permission tests.

**Never respond to an incident by immediately deleting logs or overwriting JARs**: that destroys forensic evidence and prevents consumers from knowing which builds were affected.

## 17. Designing policies for organizations of different sizes

### 17.1. Small team, single repository manager

Minimum model:

- `read-only` token for developers and CI tests.
- `snapshot-publisher` token for development pipelines, restricted to SNAPSHOT namespaces.
- `release-publisher` token for protected release workflows.
- Signing key used only in a protected release environment, never in PR workflows.
- Immutable release repository with approvals and auditing.
- CI builds first, uploading the exact artifact that passed tests.

If resources do not yet permit a completely separate signer job, at minimum use a protected runner and inject the key only after trust gates pass—**documenting this as a lower isolation tier**.

### 17.2. Multi-team / multi-tenant organization

- ACLs scoped by team namespace and repository.
- No "company-wide" publisher tokens.
- Separation of duties across source owners, release approvers, and registry admins.
- HSM/signing service enforcing policies by artifact digest and project.
- Repository manager allowlisting upstreams and quarantining unknown artifacts.
- Release audits linking Git commit, CI run, GAV, SHA-256, and signer fingerprint.
- Controlled promotion from staging to release instead of unverified rebuilds.

### 17.3. Open-source project publishing to Maven Central

Beyond general principles:

- Register and govern the organization's namespace.
- Use **credentials/tokens scoped to that exact namespace** per provider capabilities.
- Sign according to current publisher format/workflow requirements.
- Do not assume Maven `<distributionManagement>` + `mvn deploy` is the only publishing mechanism for newer infrastructure.
- Verify the latest **Sonatype Central Portal** or provider docs regarding tokens, bundle/upload flows, publishing plugins, and signature requirements.
- Store secrets in a CI protected environment; never publish from untrusted PRs.

**Never paste a real Central Portal token example into docs** because tokens bind to specific accounts/namespaces and publishing mechanisms evolve per provider.

## 18. Self-check questions

**1.** Does `<server><id>release-write</id>` in `settings.xml` grant upload permission?  
**Answer:** No. The ID is a credential lookup key; permissions live in the repository/IAM.

**2.** Does a developer running `mvn verify` need a release publisher token?  
**Answer:** No, if only reading needed dependencies.

**3.** Should a publisher token also sign artifacts?  
**Answer:** Not by default; signing identity is a separate authority.

**4.** How does `distributionManagement` differ from `repositories`?  
**Answer:** One defines upload destinations; the other defines read sources for dependencies.

**5.** Why scope publisher tokens by namespace?  
**Answer:** Reduces the risk of uploading forged packages into another project or team's namespace.

**6.** Can a leaked read-only token still expose sensitive information?  
**Answer:** Yes; it can download private artifacts and metadata within its granted scope.

**7.** Must a public key stay secret?  
**Answer:** No, it is used for verification; however, its fingerprint and trusted origin must be verified.

**8.** Should a private signing key ever be present on a PR runner?  
**Answer:** No.

**9.** To which phase is Maven GPG Plugin `sign` commonly bound?  
**Answer:** Often `verify`, signing artifacts/POMs prior to `deploy`.

**10.** Does `bestPractices=true` replace role ACLs?  
**Answer:** No; it checks secret-handling patterns recognized by the plugin.

**11.** Does `mvn deploy` sign JARs automatically?  
**Answer:** No, unless signing configuration/goals are present and executed.

**12.** Does a valid `.asc` prove the key is trustworthy?  
**Answer:** No; verify the fingerprint against your trust policy.

**13.** Why isn't Maven 3 password encryption a secret vault?  
**Answer:** Its protection is obfuscation-grade; a secret manager and file permissions are still required.

**14.** Why avoid `-Dgpg.passphrase`?  
**Answer:** It can leak through process arguments, shell history, and logs.

**15.** What is the risk of one release job holding both the Maven build and the signing key?  
**Answer:** Plugins or test code in the same job can access the secret.

**16.** How is an isolated signing job better?  
**Answer:** It receives only verified final artifacts without running untrusted Maven POMs or scripts.

**17.** Does `mvn install` upload remote artifacts?  
**Answer:** No; it installs into the local repository by default.

**18.** Can `deploy:deploy-file` publish a file not built by the project?  
**Answer:** Yes; therefore enforce protection via server-side ACLs.

**19.** Why prohibit overwriting release GAVs?  
**Answer:** Prevents swapping binary bytes while keeping version/coordinates unchanged.

**20.** Do SHA-256 and signatures replace testing and security scanning?  
**Answer:** No; they verify integrity/identity, not whether code has vulnerabilities.

**21.** A read job uses a mirror read token—is it guaranteed read-only?  
**Answer:** Only when the token is restricted server-side and verified with permission tests.

**22.** If a private key leaks, is changing the repository password enough?  
**Answer:** No; revoke/rotate the key and audit artifact/signature history.

**23.** What should `gpg --verify` do on an artifact altered by one byte?  
**Answer:** Detached signature verification must fail if the signed content changed.

**24.** Can the lab's `mvn -Prelease-sign clean deploy` command actually publish as-is?  
**Answer:** Not verbatim: the URL uses `.invalid`, and real publishing requires a trusted signing/publisher setup.

**25.** Who should have permission to modify repository ACLs?  
**Answer:** Dedicated administrative principals, never routine read, publish, or sign jobs.

**26.** Why do provider-specific publishing docs matter?  
**Answer:** Some registries use Central Portal/API/plugin workflows differing from basic Maven Deploy Plugin.

**27.** Does a signed Git tag mean the JAR is GPG-signed?  
**Answer:** No; those are two separate objects and workflows.

**28.** What is the core principle when governing Maven artifact privileges?  
**Answer:** **Reading, publishing, and signing must be restricted as three separate capabilities**, scoped by repo, namespace, job, time, and approval.

## 19. Pre-release privilege review checklist

- [ ] Read-only principals hold only required access on appropriate repositories.
- [ ] No publisher tokens or secret signing keys exist in PR builds.
- [ ] Snapshot publishers cannot write to release repositories.
- [ ] Release publishers write only to approved namespaces/versions and cannot delete or overwrite.
- [ ] Repository ACLs verified **server-side**, not merely assumed from the Maven POM.
- [ ] No credentials in Git, POMs, `.mvn/maven.config`, logs, or artifacts.
- [ ] `settings.xml` uses proper IDs; mirror IDs are not overlooked.
- [ ] Environment variables and secret managers scoped per job.
- [ ] Tokens have TTLs, rotation/revocation, and sufficient auditing.
- [ ] Protected release tags and environments require approvals.
- [ ] Releases build strictly from verified commits/tags.
- [ ] GPG private keys never reside on untrusted builders.
- [ ] GPG `bestPractices=true` or equivalent secret protections applied per environment.
- [ ] Passphrases never passed via CLI arguments.
- [ ] Signer fingerprints, trust lists, and rotation policies maintained.
- [ ] **Final JAR/POM/attached artifacts** signed per policy.
- [ ] `.asc`, SHA-256, and provenance verified on the exact bytes being published.
- [ ] No unverified rebuilds after QA without comparing artifact digests.
- [ ] Release GAV overwrites blocked; retention and rollback defined.
- [ ] Negative tests verify readers cannot upload and publishers cannot delete.
- [ ] `deploy-file`/alternate destinations governed by repository policy.
- [ ] Public dependency origins, private namespaces, and mirrors reviewed.
- [ ] Maven 3 settings encryption not treated as secure secret storage.
- [ ] Audit logs cover uploads, signing, ACL changes, and token issuance.
- [ ] Freeze/revoke/rotate and consumer notification runbook ready for key/token leaks.
- [ ] Central Portal or provider-specific publishing workflows verified where applicable.

## 20. Official references

1. [Apache Maven — Settings Reference](https://maven.apache.org/settings.html) — `servers`, `mirrors`, environment interpolation, credentials.
2. [Apache Maven — Security and Deployment Settings](https://maven.apache.org/guides/mini/guide-deployment-security-settings.html) — server IDs, credential placement.
3. [Apache Maven Deploy Plugin — Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html) — `distributionManagement`, `deploy`, `deploy-file`.
4. [Apache Maven Deploy Plugin — Plugin Details](https://maven.apache.org/plugins/maven-deploy-plugin/plugin-info.html) — requirements and plugin goals.
5. [Apache Maven GPG Plugin — Usage](https://maven.apache.org/plugins/maven-gpg-plugin/usage.html) — signing project artifacts and POMs.
6. [Apache Maven GPG Plugin — gpg:sign](https://maven.apache.org/plugins/maven-gpg-plugin/sign-mojo.html) — goal, `bestPractices`, GPG signer.
7. [Apache Maven GPG Plugin — Deploy Signed Artifacts](https://maven.apache.org/plugins/maven-gpg-plugin/examples/deploy-signed-artifacts.html) — release signing workflow, agent/env.
8. [Apache Maven — Password Encryption (Maven 3)](https://maven.apache.org/guides/mini/guide-encryption.html) — limits of password protection in settings.
9. [Apache Maven — POM Reference](https://maven.apache.org/pom.html) — `distributionManagement`, repositories, and profiles.
10. [Sonatype Central — Publish Portal API](https://central.sonatype.org/publish/publish-portal-api/) — provider-specific authentication and publishing.
11. [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — least privilege, lifetime, rotation, CI secrets.
12. [GitHub Actions — Using Secrets](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets) — job/environment secrets, fork PRs, and OIDC where supported.
13. [Git — git-tag](https://git-scm.com/docs/git-tag) — protected/signed release tag concepts.
14. [GnuPG — Documentation](https://gnupg.org/documentation/) — detached signing, verification, key management.

**Conclusion:** In Maven, **reading** means resolving/downloading dependencies from approved sources; **publishing** means uploading artifacts/POMs/metadata into repositories within the right namespace; **signing** means wielding a private signing identity to produce cryptographic evidence for the final bytes. Separate these three capabilities across **identity, job, repository, namespace, timing, and approval**. `settings.xml` merely supplies credentials, the POM merely describes deployment targets, and GPG Plugin merely performs signing; **actual authorization must be enforced at the repository server, CI secret boundary, and signing service**.
