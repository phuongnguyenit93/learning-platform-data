# Maven Settings: servers and Binding Authentication Credentials by ID

## 1. Why Does Maven Need `<servers>`?

A Maven project typically downloads dependencies and plugins from **remote repositories**, or publishes artifacts to a shared repository. Some repositories are public, while others require an account or token.

**Repository location** information and **login** information serve different roles:

- `pom.xml` can declare **repository IDs, URLs, and policies** used to download artifacts, or `distributionManagement` describing where artifacts are published.
- `settings.xml` holds **environment/user configuration**, including `<servers>` with private credentials for repositories that require authentication.
- Maven selects a `<server>` entry by matching **`<id>`** against the ID of the repository or mirror Maven actually connects to.

This is the fundamental mechanism: **repository ID is the logical join key, while URL is the connection address**.

For instance, a POM has a deploy repository with ID `team-releases`, and `settings.xml` has `<server><id>team-releases</id>...`. Maven can then associate the matching credentials when uploading artifacts to that repository.

Never place passwords or tokens directly in a `pom.xml` committed to Git. A POM must be safe to share with others without accidentally distributing secrets. `settings.xml` files containing sensitive information should have restricted permissions and be managed per environment.

## 2. Where Is `settings.xml` Located and When Is It Used?

Two common locations:

| Settings type | Common location | Scope |
| --- | --- | --- |
| User settings | `~/.m2/settings.xml` on Unix-like systems; usually `%USERPROFILE%\.m2\settings.xml` on Windows | Dedicated to the account running Maven |
| Global settings | `${maven.home}/conf/settings.xml` inside the Maven installation | Shared settings for that Maven installation |

Maven merges global and user configuration when running; user settings values take precedence during the corresponding merge. When using Maven Wrapper, the Maven distribution selected by the Wrapper also reads settings per Maven rules, unless the command specifies an alternative file.

To explicitly specify a user settings file for a single run, use `-s` or `--settings`:

~~~bash
mvn -B -ntp -s path/to/settings.xml clean verify
~~~

On Windows, replace `path/to/settings.xml` with a valid path, wrapped in double quotes if it contains spaces. `-gs` or `--global-settings` specifies a separate global settings file when genuinely required. **Settings files used in CI should be provisioned from a secret store or created inside a secure workspace**, never stored with secrets inside the source repository.

Check the active Maven/JDK:

~~~bash
mvn -version
~~~

Behavior around credential encryption and additional security rules depends on the Maven version; check your actual version before applying encryption instructions.

## 3. Main Elements of `<servers>`

Each `<server>` is a connection and authentication record identified by `<id>`.

| Element | Meaning | When needed |
| --- | --- | --- |
| `<id>` | Key Maven uses to match the server entry with a repository/mirror | Essential for Maven to attach the right credentials |
| `<username>` | Login account name | Repository requires a username and password/token |
| `<password>` | Password, access token, or value encrypted per Maven's mechanism | Depends on repository authentication method |
| `<privateKey>` | Path to private key for suitable SSH transports | When transport uses SSH public-key authentication |
| `<passphrase>` | Passphrase protecting the private key | If the private key has a passphrase |
| `<filePermissions>`, `<directoryPermissions>` | File/directory permissions when transport supports file creation flags | Certain filesystem/SCP upload methods; not common for HTTP |
| `<configuration>` | Additional transport/plugin-supported configuration | Only when required by the transport documentation |

`id` **is not a username**. For example, `team-releases` is the logical ID, while `ci-publisher` is the login username. Maven does not infer accounts merely from a URL string or `artifactId`.

Maven can use the same style of server entry to authenticate both **downloads** and **uploads**; the difference is mainly where the repository is declared and which operation is running. Declaring a server entry does not automatically enable a repository or grant upload rights: the repository must be configured and reachable, and the account must have permissions.

**Note:** When authenticating with a private key, do not simultaneously populate `<password>` in a way that causes the transport to prefer password auth and ignore the key. Details depend on the transport; for common HTTPS repository managers, username/token configuration is usually clearer.

## 4. The ID-Matching Rule: The Most Important Concept

A basic pair of declarations:

**In `pom.xml`** — inside `<project>`:

~~~xml
<distributionManagement>
    <repository>
        <id>team-releases</id>
        <url>https://repo.example.org/repository/releases</url>
    </repository>
</distributionManagement>
~~~

**In `settings.xml`** — inside `<settings>`:

~~~xml
<servers>
    <server>
        <id>team-releases</id>
        <username>${env.MAVEN_REPO_USER}</username>
        <password>${env.MAVEN_REPO_TOKEN}</password>
    </server>
</servers>
~~~

In both snippets above, both IDs are `team-releases`. The environment variables `MAVEN_REPO_USER` and `MAVEN_REPO_TOKEN` are just example variable names; they must be populated with real values by a trusted environment. **Never use real tokens in tutorials, POMs, screenshots, or public logs.**

Incorrect example:

~~~xml
<!-- settings.xml: ID does NOT match POM -->
<server>
    <id>release-storage</id>
    <username>${env.MAVEN_REPO_USER}</username>
    <password>${env.MAVEN_REPO_TOKEN}</password>
</server>
~~~

If the POM specifies ID `team-releases` while settings uses `release-storage`, Maven will not use that entry just because the two URLs appear to belong to the same company. The result may be an authentication failure or Maven omitting credentials. A valid URL, correct token, and sufficient repository permissions cannot substitute for **matching IDs**.

Distinguish these fields:

~~~text
groupId / artifactId / version   → artifact coordinates
repository URL                   → repository server address/path
repository/mirror id             → key linking to <servers><server><id>
username/token                   → authentication identity and secret
~~~

The ID is not responsible for encrypting the password. **Matching the ID alone does not guarantee successful access**: host, permissions, repository policies, TLS, proxy, token validity, and credential scope limits in modern Maven must also align.

## 5. Complete Example: Java 17 Application Published to a Repository

Let us build a minimal JAR project, then configure the publish destination and server credentials **separately**.

Structure:

~~~text
publish-demo/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── example/
                └── Hello.java
~~~

Complete `pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example</groupId>
    <artifactId>publish-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </build>

    <distributionManagement>
        <repository>
            <id>team-releases</id>
            <url>https://repo.example.org/repository/releases</url>
        </repository>
        <snapshotRepository>
            <id>team-snapshots</id>
            <url>https://repo.example.org/repository/snapshots</url>
        </snapshotRepository>
    </distributionManagement>
</project>
~~~

`https://repo.example.org/...` is an **example URL, not a live Maven repository**. Replace it with the repository URL provisioned by your organization for real deployments. The POM may describe the publish destination, but **must not contain a username or password**.

`src/main/java/example/Hello.java`:

~~~java
package example;

public final class Hello {
    private Hello() {
    }

    public static void main(String[] args) {
        System.out.println("Hello Maven settings");
    }
}
~~~

Build commands run from `publish-demo`:

~~~bash
mvn -B -ntp clean package
java -cp target/classes example.Hello
~~~

When JDK 17+ and Maven are properly installed, `mvn clean package` builds `target/publish-demo-1.0.0.jar`; the separate Java command prints **exactly**:

~~~text
Hello Maven settings
~~~

The `java` command needs no credentials because it only reads locally compiled classes. `mvn package` may need repository access to download plugins/dependencies on the first run, but it does not use `distributionManagement` to upload artifacts.

### 5.1. User Settings Containing Credentials for Two Publish Targets

Example user `~/.m2/settings.xml`:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <servers>
        <server>
            <id>team-releases</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_TOKEN}</password>
        </server>
        <server>
            <id>team-snapshots</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_TOKEN}</password>
        </server>
    </servers>
</settings>
~~~

Maven supports `${env.NAME}` interpolation in `settings.xml` to read environment variables from the Maven process. In the example, both endpoints use the same account/token **for illustration only**; in practice, use two separate credentials if policy requires separated permissions. Settings can be centrally managed in CI instead of requiring developers to place tokens in local files.

- When the version is `1.0.0` (release), Maven Deploy Plugin uses `<distributionManagement><repository>`: ID `team-releases`.
- If the version is changed to `1.0.1-SNAPSHOT`, Maven normally uses `<snapshotRepository>`: ID `team-snapshots`.
- Both repository URLs can reside on the same hostname, yet **both IDs stay distinct** for mapping and permission separation. Maven chooses the repository by version type; it does not inspect server names to guess release vs. snapshot.
- An artifact upload may still be rejected if the server forbids redeploying an existing release or the token is read-only. Matching IDs does not bypass repository manager policies.

### 5.2. Building and Publishing Are Two Separate Steps

After all required tests and quality gates pass, the Maven lifecycle command to publish is:

~~~bash
mvn -B -ntp deploy
~~~

`deploy` executes preceding phases and then uses `distributionManagement` and the matching server entry to upload the artifact/POM. With the example URL `repo.example.org`, **the deploy command cannot publish successfully until you replace the URL with a real repository and supply valid credentials**. Do not test an upload command against infrastructure you are not authorized to access.

Also distinguish `mvn install`, which installs the artifact into `~/.m2/repository` on the local machine and **needs no server credentials to install locally**, from `mvn deploy`, which requires a configured remote repository and potentially authentication. Deploying to an artifact repository **is not the same as** starting an application on Tomcat, Kubernetes, or production.

## 6. Using `<servers>` to Download Dependencies from Private Repositories

`<servers>` is not only for deployment. A project may need to download dependencies or plugins from an internal repository that requires login.

Example snippet inside `<project>` in the POM:

~~~xml
<repositories>
    <repository>
        <id>team-dependencies</id>
        <url>https://repo.example.org/repository/internal</url>
    </repository>
</repositories>
~~~

Matching user settings:

~~~xml
<servers>
    <server>
        <id>team-dependencies</id>
        <username>${env.MAVEN_READ_USER}</username>
        <password>${env.MAVEN_READ_TOKEN}</password>
    </server>
</servers>
~~~

In this example, the repository ID for downloading dependencies is `team-dependencies`, **not** `team-releases`. Maven picks the ID of the repository being connected to. For plugins fetched from a private repository, there is also `<pluginRepositories><pluginRepository>...</pluginRepository></pluginRepositories>`, using the same ID mechanism.

**Not every URL needs credentials.** Maven Central and public repositories typically do not require username/password; avoid creating unnecessary server entries or sending credentials to untrusted endpoints. Also do not confuse Maven's local repository `~/.m2/repository` with a remote repository: the local repository is a local cache/artifact store, not an HTTP endpoint needing a `<server>`.

In team projects, repositories can be configured via a profile in `settings.xml` instead of hardcoding internal endpoints in the POM. Regardless of where the repository is defined, the ID and authentication rules of the actual connection must match.

## 7. When Mirrors Are Present: Credentials Must Match the Mirror's ID

Mirrors are the most common point of confusion. Maven can redirect a repository to a mirror URL according to `<mirrorOf>` rules. In that case, **the repository Maven actually connects to** is the mirror, so server credentials are typically looked up by the **mirror's ID**, not the original repository ID.

Example settings with a mirror for Maven Central:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <mirrors>
        <mirror>
            <id>team-mirror</id>
            <mirrorOf>central</mirrorOf>
            <url>https://repo.example.org/repository/maven-proxy</url>
        </mirror>
    </mirrors>

    <servers>
        <server>
            <id>team-mirror</id>
            <username>${env.MAVEN_READ_USER}</username>
            <password>${env.MAVEN_READ_TOKEN}</password>
        </server>
    </servers>
</settings>
~~~

Meaning:

- `<mirrorOf>central</mirrorOf>`: rule stating that the mirror replaces repository ID `central`.
- `<mirror><id>team-mirror</id>`: identifier of the mirror endpoint.
- `<server><id>team-mirror</id>`: corresponding credentials **for logging into the mirror**.

If `<servers>` only has ID `central`, while actual requests route through `team-mirror`, `central` credentials are not automatically used for the mirror. `mirrorOf` is **a rule selecting which repository is replaced**, not the ID used to look up passwords.

The mirror in the example uses a placeholder URL. With a real repository manager, verify that the mirror URL actually serves the required artifacts; a broken mirror can prevent even public dependencies from resolving.

### Three-Scenario Cheat Sheet

| Goal | ID of destination Maven connects to | `<server>` ID to match |
| --- | --- | --- |
| Upload release | `distributionManagement.repository.id = team-releases` | `team-releases` |
| Upload snapshot | `distributionManagement.snapshotRepository.id = team-snapshots` | `team-snapshots` |
| Download dependencies through mirror | `mirrors.mirror.id = team-mirror` | `team-mirror` |
| Download from unmirrored private repository | `repositories.repository.id = team-dependencies` | `team-dependencies` |

**Do not use URLs as the credential lookup key.** Two repositories with different IDs may share a hostname; two identical IDs targeting different hosts require careful security review.

## 8. Restricting Credential Scope by Origin in Newer Maven

Historically, Maven matched server credentials primarily by **repository ID**. This mechanism carried a risk: an external POM could declare a repository with the same ID as a sensitive server while pointing to another hostname, risking credentials being sent to the wrong place.

Per the current Settings Reference, **starting with Maven 3.10.0 and Maven 4.0.0**, server credentials are additionally bound to the **origin** (scheme, host, port) of repositories/mirrors known to Maven at startup. This reduces the chance of credentials being sent to another origin merely because IDs collide.

Practical consequences:

1. **The ID still must match**, but a matching ID alone **is not enough** if the URL's origin is outside the scope approved by Maven.
2. Maven may only know repositories/mirrors declared in settings at startup; a repository introduced later by a POM or an unactivated profile may require additional configuration.
3. Newer Maven versions may emit warnings or, under `maven.repository.credentialScope=strict`, refuse to send credentials outside valid origins.
4. `repositoryOrigins` in server settings can declare additional organization-approved origins, **not arbitrary URL lists to bypass protection**.

Example **only for Maven versions supporting this element**, placed inside `<server>` when clearly justified:

~~~xml
<server>
    <id>team-releases</id>
    <username>${env.MAVEN_REPO_USER}</username>
    <password>${env.MAVEN_REPO_TOKEN}</password>
    <repositoryOrigins>
        <repositoryOrigin>https://repo.example.org</repositoryOrigin>
    </repositoryOrigins>
</server>
~~~

`repositoryOrigin` is an **origin**, not a full path such as `/repository/releases`. Only list trusted hostnames managed by your infrastructure team; avoid blindly widening credential scope. If builds run on older Maven 3.x, check that exact version's documentation; do not copy new syntax to unsupported versions assuming it will be enforced.

**For beginners:** prioritize remembering the ID-matching mechanism first, then check the URL/host and Maven version when debugging authentication. Origin scope is an extra protection layer, not a reason to skip token/permission management.

## 9. Do Not Confuse `<servers>`, `<mirrors>`, `<proxies>`, and `<repositories>`

These configurations often appear near each other, yet **do not replace one another**:

| Configuration | Question answered | Example |
| --- | --- | --- |
| POM `<repositories>` | Which repository to download dependencies from? | `team-dependencies` and URL |
| POM `<pluginRepositories>` | Where to download Maven plugins? | Private plugin repository |
| POM `<distributionManagement>` | Where to publish artifacts? | `team-releases`, `team-snapshots` |
| settings `<mirrors>` | Which repo is replaced by which mirror endpoint? | `central → team-mirror` |
| settings `<servers>` | Which credentials/transport config to use for the connected ID? | `team-mirror → user/token` |
| settings `<proxies>` | Which proxy should outbound connections traverse? | Proxy host/port and separate proxy credentials |

Proxy credentials normally live inside `<proxies><proxy>` in settings and are not automatically matched via a repository's `<servers><server><id>`. When diagnosing network errors, distinguish **HTTP 407 Proxy Authentication Required** from **HTTP 401** returned by a repository requesting login.

If Maven uses multiple mirrors, verify which ID was selected by `mirrorOf` rules. A server entry valid for the original repository may go unused once requests are redirected through a mirror. With a repository manager hosting both proxy and hosted repositories, infrastructure teams may assign a distinct ID and URL per role.

## 10. Viewing Effective Settings Without Exposing Secrets

Before concluding Maven read the right `settings.xml`, check the command executed and the specified settings file.

Maven Help Plugin provides the goal:

~~~bash
mvn help:effective-settings
~~~

It prints the merged settings configuration to aid diagnosis. You can write output to a file in a private environment:

~~~bash
mvn help:effective-settings -Doutput=effective-settings.xml
~~~

Help Plugin has a `showPasswords` parameter defaulting to `false` in relevant documented versions; **that does not mean the entire output is safe to publish**. The file can still expose internal URLs, usernames, paths, profiles, and metadata that require protection. Do not enable `showPasswords=true` to capture screenshots or evidence.

When using custom settings, pass the same `-s` flag when inspecting:

~~~bash
mvn -s path/to/settings.xml help:effective-settings
~~~

To inspect connection behavior, you can pass `-e` for exceptions or `-X` for debug logs in a controlled environment, but **debug logs can reveal endpoints, paths, settings, or secrets printed by plugins**. Review and redact data before opening issues or asking for help.

A safe verification workflow:

1. Confirm `mvn -version` and the actual settings file used.
2. Compare IDs in `distributionManagement`, `repositories`, or `mirrors` against `servers.server.id`.
3. Verify that environment variables are supplied by CI/terminal **without printing secret values**.
4. Check origin/host, TLS, proxy, and account permissions on the real endpoint.
5. Only run commands capable of uploading in authorized environments. For dependency download issues, run a normal build/resolve and inspect the error code and repository ID.

## 11. Passwords, Tokens, and Encryption in Maven 3 vs. Maven 4

Maven supports storing encrypted server credentials, but **setup differs between generations**:

- **Maven 3:** Password Encryption documentation describes creating a master password and encrypting values for `settings.xml`, involving `settings-security.xml`. The legacy mechanism has security limitations, so never treat an encrypted string in an exposed file as unrecoverable.
- **Maven 4:** introduces a redesigned encryption mechanism with the `mvnenc` tool, supporting multiple master key/dispatcher sources. Per official documentation, setup, diagnostics, and encryption use `mvnenc init`, `mvnenc diag`, and `mvnenc encrypt`. Maven 4 security configuration typically lives in `settings-security4.xml`.
- **Both:** protect the settings file, key storage, CI accounts, OS permissions, and logs. Encryption/obfuscation **does not replace** least-privilege permissions, secret rotation, and TLS.

In CI, inject tokens from a secret manager into the process or generate a properly permissioned temporary settings file and delete it per runner policy, rather than committing credentials to the repo. When using a token in the password field, a repository manager may require a specific username or accept the token as the password; always follow the authentication contract of your repository system.

Strictly avoid quick workarounds like passing `-Dpassword=...TOKEN...` on the command line, since shell history, process lists, and automation logs can record it. When sharing logs or configs, redact real tokens, including URL-encoded forms or headers.

## 12. Authentication Errors and How to Diagnose Them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `401 Unauthorized` on download/upload | Missing credentials, wrong server ID, expired or invalid token | Check connected ID, whether env vars exist, credentials, and repository auth scheme |
| `403 Forbidden` | Account recognized but lacks permissions, or server/policy denies action | Check read/write/deploy permissions, release/snapshot policies, and CI account |
| `407 Proxy Authentication Required` | Proxy requires authentication | Check `<proxies>` instead of changing server ID alone |
| `Could not find artifact` or HTTP 404 | Wrong coordinates/version, repository URL, policy, mirror, or unpublished artifact | Verify active repository and whether artifact exists |
| Deploy reports missing `distributionManagement` | POM does not declare upload target, or command lacks valid target | Declare `repository`/`snapshotRepository` per release process |
| Maven tries unexpected endpoint | `<mirrors>` or profile/repository ordering | Check mirror ID and `mirrorOf` rules |
| Settings ID matches but newer Maven rejects credentials | Origin not allowed or repo only learned later from POM | Check Maven version, repository origin scope, and exact allowlist config |
| `PKIX path building failed` | Untrusted TLS trust chain/certificate | Check certificate, Java truststore, and TLS infrastructure; do not disable TLS verification |
| SSH authentication failure | Mismatched private key, passphrase, agent, or transport | Check SSH mechanisms supported by plugin/transport and key file permissions |
| Release upload blocked despite valid token | Repository forbids overwriting released versions or staging policy | Check artifact version and immutability policy; do not over-privilege account |
| `mvn package` OK but `mvn deploy` FAILS | Package does not upload; deploy needs target and write permission | Check `distributionManagement`, ID, URL, and deploy permissions |
| Dependency download works but deploy fails | Read credentials differ from write credentials or endpoints differ | Verify exact ID and permissions for each operation |

**Do not infer a single root cause from HTTP status codes alone.** For example, a repository manager may return 404 when a user lacks permission to view an artifact, so combine logs, repository admin guidance, and current permissions.

Diagnostic guidelines:

- **Do not randomly change IDs across multiple files at once.** First determine which repository/mirror Maven connects to, then make one targeted fix.
- **Do not enable `-X` and post raw logs publicly.** Share only the goal name, ID, HTTP code, non-sensitive URL portion, and redacted message.
- **Do not disable TLS verification** to "make it run" in production pipelines. TLS failures indicate configuration/security issues that must be resolved properly.
- **Do not use admin credentials** when a read-only or deploy-only token suffices.

## 13. Practical Flow: From ID to Request

In the example above, we can trace the chain:

~~~text
POM: distributionManagement.repository.id = team-releases
                           |
                           v
Maven runs deploy phase and selects release repository
                           |
                           v
Endpoint https://repo.example.org/repository/releases
                           |
                           v
Look up server id = team-releases in effective settings
                           |
                           v
Verify origin, transport type, and credential values
                           |
                           v
If valid, send upload request to repository
                           |
                           v
Repository authenticates + checks permissions + policies
                           |
                           v
Success or diagnosable error response
~~~

If the same project also needs to download a private dependency during the build, that is a **separate** chain using the dependency repository's or mirror's ID and URL. It can use read-only credentials, while `deploy` uses write-only credentials. The goal is **separation of duties** and limiting blast radius if a token leaks.

In multi-environment CI:

1. Use a secret-free `settings.xml` template and store it with appropriate permissions.
2. Supply user/token via a secret store scoped to authorized **jobs and environments**.
3. When publishing, confirm the version/repository ID matches release or snapshot; confirm sources/artifacts passed verification gates.
4. Execute with explicitly selected settings via `-s` if CI uses a dedicated file.
5. Collect non-sensitive diagnostics (repository ID, build run ID, artifact coordinates, status) instead of dumping full settings or request headers.
6. Revoke/rotate secrets upon suspected exposure; apply proper retention for logs and ephemeral runners.

Even with these steps, deployment will still fail if the repository manager has not granted permissions. **Maven only sends a properly configured request; the repository system decides whether to allow or deny it.**

## 14. Common Mistakes to Avoid

**Mistake 1 — "Username is the server ID."** Wrong. `id` links Maven to the repository/mirror; `username` is the login identity.

**Mistake 2 — "If the URL matches, Maven finds the right password automatically."** Wrong. Binding relies on **ID**; modern Maven also enforces origin constraints to protect credentials.

**Mistake 3 — "Declaring `<servers>` tells Maven which repository to download from."** Wrong. `<servers>` holds credentials, while repos/mirrors must be defined in the appropriate sections. Without a valid repository definition, a server entry alone creates no endpoint.

**Mistake 4 — "With `<mirrorOf>central</mirrorOf>`, the server ID must be `central`."** Wrong when Maven actually accesses `team-mirror`; credentials must match the selected mirror's ID.

**Mistake 5 — "If the POM has `distributionManagement`, running `package` uploads automatically."** Wrong. Packaging and deployment are distinct phases.

**Mistake 6 — "Once passwords are encrypted, `settings.xml` and the master key can be committed to Git."** Wrong. Protecting files, keys, and tokens remains mandatory.

**Mistake 7 — "`mvn install` needs repository server passwords."** Not for installing artifacts into the local repository. However, **earlier** dependency/plugin download steps may still require credentials if fetching from private sources.

**Mistake 8 — "HTTP 403 is always fixed by changing the password."** Not necessarily. It may mean missing deploy permissions or a policy blocking publishing that artifact/version.

## 15. Self-Check Exercises

1. A POM declares `<repository><id>private-libs</id>...</repository>`. Settings has `<server><id>private-libs</id>`. **What does Maven match credentials by?** By repository ID `private-libs`, along with applicable security/transport rules.
2. A POM publishes with ID `team-releases`, while settings only has ID `team-dependencies`. **What is wrong?** The ID does not match the deploy endpoint, so that server entry is not looked up for release deployment.
3. A mirror has `id=team-mirror`, `mirrorOf=central`. **Which server entry authenticates to the mirror?** `<server><id>team-mirror</id>`.
4. Can you commit a token in `pom.xml` and simply restrict Git read access? **No.** Tokens can leak via history, forks, logs, and backups, increasing exposure risk.
5. `mvn package` succeeds, but `mvn deploy` receives HTTP 401. **What should you check first?** The `distributionManagement` repository ID, server ID, active settings file, token/env vars, and actual endpoint.
6. `<snapshotRepository><id>team-snapshots</id>` is declared. Which server ID will version `1.0.0-SNAPSHOT` use? **`team-snapshots`** when the deploy plugin selects the snapshot repository.
7. What role does `<repositoryOrigins>` play in newer Maven? It **restricts origins** permitted to receive credentials; it does not store passwords or artifact URLs.
8. `settings.xml` has `<server><id>team-releases</id>` without a URL. Does Maven automatically know where to deploy? **No**; the deploy URL comes from `distributionManagement` or appropriate deploy configuration.
9. Is `mvn help:effective-settings` safe to post publicly? **Not by default**; even though passwords can be masked, other details may still be sensitive.
10. What is the authentication difference between `install` and `deploy`? **Install** writes artifacts locally; **deploy** requires a remote destination and upload permissions, though both may still require credentials during dependency resolution from private sources.

## 16. Checklist for Secure `<servers>` Configuration

- [ ] Identified the exact purpose: dependency download, plugin download, or artifact upload.
- [ ] Repository or mirror is declared with a valid URL and clear ID.
- [ ] `servers.server.id` matches the **ID of the endpoint Maven actually connects to**, not the username or `artifactId`.
- [ ] If using a mirror, verified `mirrorOf` and the mirror's ID.
- [ ] If using a Maven version with origin binding, credentials are scoped to trusted origins only.
- [ ] Username/token or SSH key follows the principle of least privilege.
- [ ] Passwords/tokens do not appear in `pom.xml`, Git commits, logs, screenshots, or public shell commands.
- [ ] CI injects secrets via a secret manager and manages temporary settings file lifecycles.
- [ ] Verified `mvn -version` and user/global settings or `-s`.
- [ ] If using encryption, followed the exact Maven 3 or Maven 4 guide; never share decryption keys.
- [ ] Build/verification passed before attempting deployment.
- [ ] On 401/403/407/TLS errors, investigated the exact endpoint, permissions, and network layer.
- [ ] After publishing, verified the artifact/POM is retrievable at the expected coordinates rather than just checking command completion.

## Official Documentation

- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): user/global settings, `servers`, `mirrors`, interpolation, and origin binding.
- [Apache Maven — Security and Deployment Settings](https://maven.apache.org/guides/mini/guide-deployment-security-settings.html): matching `distributionManagement` IDs with server credentials.
- [Apache Maven — Deploying over HTTP, FTP and SSH](https://maven.apache.org/guides/mini/guide-deployment-transports.html): configuring upload endpoints and transport-specific authentication.
- [Apache Maven — Password Encryption (Maven 3)](https://maven.apache.org/guides/mini/guide-encryption.html): master password model and `settings-security.xml`.
- [Apache Maven — Password Encryption (Maven 4)](https://maven.apache.org/guides/mini/guide-encryption-4.html): `mvnenc` and dispatcher/master key sources.
- [Apache Maven Help Plugin — effective-settings](https://maven.apache.org/plugins/maven-help-plugin/effective-settings-mojo.html): viewing effective settings and password-masking options.

**Conclusion:** Maven keeps login credentials out of the POM so projects do not carry passwords around. The POM/settings determines **which repository or mirror is used**, while `<servers><server><id>` binds that endpoint to appropriate authentication. **Matching the ID is step one; matching origin, proper permissions, and secret protection are mandatory for secure access.**
