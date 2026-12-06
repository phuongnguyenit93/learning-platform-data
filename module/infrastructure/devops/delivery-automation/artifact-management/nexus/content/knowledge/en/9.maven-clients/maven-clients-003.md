# Setting Credentials in server by Matching ID

## 1. Goal: Ensuring Maven Selects the Right Credentials for the Right Nexus Repository

A Sonatype Nexus Repository setup typically has three distinct Maven access points:

- `maven-public`: a **group** serving dependency downloads from hosted/proxy repositories.
- `maven-releases`: a **hosted** repository receiving released versions.
- `maven-snapshots`: a **hosted** repository receiving `-SNAPSHOT` versions.

For Maven to automatically download, build, and publish artifacts, every request must use the **right address** and **right credentials**. Maven does not pick a username/password because a URL "looks like" a repository name. It looks up **`<server><id>...</id></server>`** in `settings.xml`, matching the ID of the repository or mirror actually being accessed.

After this lesson in the **Maven client** chapter, you will be able to:

1. Identify which ID is used when downloading dependencies via `<mirrors>`, repositories, and plugin repositories.
2. Identify which ID is used when running `mvn deploy` to a hosted release or snapshot repository.
3. Write a secure `settings.xml` separating read accounts from publishing accounts.
4. Verify the exact settings file loaded by Maven on local machines and CI/CD runners.
5. Troubleshoot HTTP 401/403 errors, mismatched server IDs, wrong mirrors, and security changes in Maven 3.10+.
6. Understand why tokens should never be stored in `pom.xml` or Git repositories.

> **Key idea:** `server.id` is Maven's **credential lookup key**; it must match the **ID of the endpoint Maven uses**, not necessarily the username, hostname, or repository name in the Nexus UI.

## 2. Three Configurations: Addresses, Redirection, and Credentials

| Location | Role | Example ID | Should It Contain Secrets? |
|---|---|---|---|
| `pom.xml / distributionManagement / repository` | Target URL for publishing releases | `nexus-releases` | **No** |
| `pom.xml / distributionManagement / snapshotRepository` | Target URL for publishing snapshots | `nexus-snapshots` | **No** |
| `settings.xml / mirrors / mirror` | Replaces dependency resolution endpoints with a mirror | `nexus-public` | **No**, not in `<mirror>` itself |
| `settings.xml / profiles / repositories` | Declares remote repositories for dependencies | `company-repo` | Not in the repository definition |
| `settings.xml / profiles / pluginRepositories` | Declares download sources for Maven plugins | `company-plugins` | Not in the pluginRepository definition |
| `settings.xml / servers / server` | Credentials bound to a repository/mirror ID | `nexus-public`, `nexus-releases`, `nexus-snapshots` | **Yes**, but sourced from a secure secret or appropriate encryption mechanism |

In Maven, `<server>` is an object holding **username/password or supported authentication method**, **not a remote repository definition**. Meanwhile, `<mirror>` specifies an alternate endpoint when downloading dependencies or plugins; a mirror does not directly alter the publish destination in `distributionManagement`.

### 2.1. Credential Selection Mechanism

~~~mermaid
flowchart TD
  A["Maven needs to access a repository"] --> B{"Download artifact or publish?"}
  B -->|Download dependency/plugin| C{"Is a mirror selected?"}
  C -->|Yes| D["Use mirror.id as key to look up settings.servers"]
  C -->|No| E["Use id of the repository being accessed"]
  B -->|Publish release/snapshot| F["Use id in corresponding distributionManagement"]
  D --> G{"Matching server.id found and credentials allowed?"}
  E --> G
  F --> G
  G -->|Yes| H["Send credentials over appropriate connection when requested by server"]
  G -->|No| I["Request lacks matching credentials; may return 401"]
~~~

**Modern Maven note:** ID matching is the baseline requirement, but starting in **Maven 3.10.0** and supported Maven 4 releases, the resolver also restricts where credentials may be sent by **origin (scheme, host, port)**. Section 8 explains this mechanism.

### 2.2. An ID Is an Identifier String, Not a URL or Username

Example:

~~~text
Nexus username:       ci-publisher
Nexus hostname:       nexus.example.org
Hosted repository:    maven-releases
Maven repository.id:  nexus-release-deploy
Maven server.id:      nexus-release-deploy
~~~

The server ID **can differ** from the repository name in Nexus because it is an identifier chosen by the Maven project or administrator. What is mandatory is that the two IDs matched by Maven must **match exactly**.

A common mistake:

~~~xml
<!-- POM uses this id -->
<repository>
  <id>nexus-releases</id>
  <url>https://nexus.example.org/repository/maven-releases/</url>
</repository>
~~~

Yet in `settings.xml`:

~~~xml
<!-- WRONG: this id does not match the repository id above -->
<server>
  <id>maven-release</id>
  <username>ci-publisher</username>
  <password>EXAMPLE_ONLY</password>
</server>
~~~

Maven **does not auto-correct similar names**; when the server ID does not match, the request may carry no credentials and Nexus returns `401 Unauthorized`. Similar symptoms also appear when credentials are wrong, expired, or blocked by origin restrictions, so all three must be checked.

## 3. Two settings.xml Locations and How Maven Loads Configuration

Maven typically reads:

- **Global settings:** `${maven.home}/conf/settings.xml` in the Maven installation.
- **User settings:** `${user.home}/.m2/settings.xml` of the user running the Maven command.

User settings take higher precedence when configurations are merged. In CI, `${user.home}` is the HOME of the **runner/container service account**, not necessarily the home directory of the developer reading the logs.

You can select a specific user settings file:

~~~bash
mvn -s /run/secrets/maven-settings.xml -B -ntp verify
~~~

In this example, `-s` instructs Maven to use the specified file as user settings. `-gs` lets you specify a different global settings file when needed. Check which OS account the CI runner actually executes Maven under; the same workspace with a different `HOME` can load a different `settings.xml`.

**Maven 4** also supports project settings in `.mvn/settings.xml` but ignores sensitive entries such as **server credentials** in the project file. Therefore, **do not put tokens** in a version-controlled config file expecting Maven 4 to use them.

### 3.1. Why Not Put Passwords in pom.xml?

`pom.xml` is routinely committed, stored in registries, distributed alongside source code, or printed in build logs. Credentials in a POM can leak via:

- Pull requests, forks, repository history, and build artifacts.
- Build reports or configuration files attached during investigations.
- Developers who have read access to source code but should not have publish permissions.
- Copying a POM to another project.

Keep the POM focused on **coordinates, URLs, and build rules**. Keep credentials in **settings or a CI secret manager**, restrict file permissions, and protect logs.

## 4. Dependency Download Flow via a Nexus Group: Using mirror.id

Suppose developers and CI need to download libraries from Maven Central, plugins, and internal libraries. Nexus has a group:

~~~text
https://nexus.example.org/repository/maven-public/

maven-public (group)
  ├── maven-releases  (hosted)
  ├── maven-snapshots (hosted)
  └── maven-central-proxy (proxy to Maven Central)
~~~

`settings.xml` configuration using a mirror:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>external:*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>

  <servers>
    <server>
      <id>nexus-public</id>
      <username>${env.NEXUS_READ_USER}</username>
      <password>${env.NEXUS_READ_SECRET}</password>
    </server>
  </servers>
</settings>
~~~

This example assumes the runner is **supplied with two environment variables from a secret store**, without hardcoding credentials. If the organization permits anonymous reads, `<server>` may **not be needed** for the download path; an account is still required if the group/endpoint is protected.

ID breakdown:

~~~text
Original repository id: central          (from Maven super POM)
Mirror selector:        external:*       (matching remotes)
Mirror id:              nexus-public
Credentials key:        nexus-public     <-- MUST MATCH mirror.id
HTTP destination:       /repository/maven-public/
~~~

When Maven selects a mirror, credentials are looked up by the **mirror's ID**, **not** `central` or the original ID of the replaced repository. Therefore, a `<server><id>central</id>` entry will **not be used** for requests routed through the `nexus-public` mirror.

### 4.1. Distinguishing mirrorOf and mirror.id

| Field | Meaning | Example |
|---|---|---|
| `mirror.id` | Identity of the alternate endpoint; lookup key in `servers` | `nexus-public` |
| `mirror.mirrorOf` | Selects which original repositories the mirror applies to | `central`, `*`, `external:*` |
| `mirror.url` | Actual URL of the Nexus group | `https://nexus.example.org/repository/maven-public/` |
| `server.id` | Key to retrieve credentials | **`nexus-public`** |

`mirrorOf=*` replaces almost every repository Maven resolves; `external:*` excludes local/`file:` or localhost repositories according to Maven rules. For projects with special internal repositories, an exclusion list in `mirrorOf` may be required. Setting a global mirror must be tested against plugin repositories and integration workflows to avoid accidentally redirecting private sources.

### 4.2. When Not Using a Mirror

If settings/POM directly declares a repository:

~~~xml
<repositories>
  <repository>
    <id>company-libs</id>
    <url>https://nexus.example.org/repository/maven-releases/</url>
  </repository>
</repositories>
~~~

And **no mirror matches**, credentials need the ID `company-libs`:

~~~xml
<servers>
  <server>
    <id>company-libs</id>
    <username>${env.NEXUS_READ_USER}</username>
    <password>${env.NEXUS_READ_SECRET}</password>
  </server>
</servers>
~~~

If a mirror is selected for this repository, Maven uses `mirror.id` instead of `company-libs`. That is why you must inspect **effective settings and Maven logs** before wrongly changing credentials in Nexus.

### 4.3. Plugin Repositories Also Need Authentication

A Maven build can fail while downloading **plugins** even when dependencies have resolved cleanly. Plugins may be downloaded via `pluginRepositories`; a matching mirror selected for them also looks up credentials by `mirror.id`.

If dependencies from the Nexus group succeed but plugins fail to download, check:

1. Effective plugin repositories and whether a mirror applies.
2. Which endpoint ID was selected.
3. Read/browse permissions and repository format in Nexus.
4. Proxy cache, path to upstream, and plugin metadata.

## 5. Release/Snapshot Publish Flow: Using distributionManagement ID

The read flow and publish flow are separate. `mvn deploy` in the Maven lifecycle uses the target URL in `distributionManagement`. A mirror used for downloading **does not change** the publish target into a group.

Example `pom.xml` for a library:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.payments</groupId>
  <artifactId>payment-sdk</artifactId>
  <version>1.4.0</version>
  <packaging>jar</packaging>

  <distributionManagement>
    <repository>
      <id>nexus-releases</id>
      <url>https://nexus.example.org/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
      <id>nexus-snapshots</id>
      <url>https://nexus.example.org/repository/maven-snapshots/</url>
    </snapshotRepository>
  </distributionManagement>
</project>
~~~

Credentials in user `settings.xml`:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_PUBLISH_USER}</username>
      <password>${env.NEXUS_PUBLISH_SECRET}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_PUBLISH_USER}</username>
      <password>${env.NEXUS_PUBLISH_SECRET}</password>
    </server>
  </servers>
</settings>
~~~

In this example, one publisher is granted permissions on both hosted repositories; to separate privileges, use **two distinct accounts or tokens** for releases and snapshots. The `server.id` identifier matches the publish ID, not the URL or username.

~~~text
POM version = 1.4.0
  -> distributionManagement.repository.id = nexus-releases
  -> settings.servers.server.id = nexus-releases
  -> POST/PUT to /repository/maven-releases/ via Deploy Plugin

POM version = 1.5.0-SNAPSHOT
  -> distributionManagement.snapshotRepository.id = nexus-snapshots
  -> settings.servers.server.id = nexus-snapshots
  -> publish to /repository/maven-snapshots/
~~~

Common commands:

~~~bash
# Run Maven lifecycle, where deploy uploads artifacts to remote hosted repo:
mvn -B -ntp -s /run/secrets/maven-settings.xml clean deploy

# Install only into local repository; does not publish to Nexus:
mvn -B -ntp install
~~~

**Hosted** is the proper publish destination. A Maven **group** typically serves reads/downloads; a **proxy** caches an upstream. Do not point `distributionManagement` to `maven-public` or `maven-central-proxy` just because those URLs work for downloading dependencies.

### 5.1. Mapping Table for Review

| Action | Configuration Containing URL | ID Maven Looks Up for Credentials | Target Nexus Repo |
|---|---|---|---|
| Download dependency with mirror | `settings.mirrors.mirror` | **`mirror.id = nexus-public`** | Group `maven-public` |
| Download dependency directly, no mirror | `repositories.repository` | **`repository.id`** | Appropriate hosted/proxy |
| Download Maven plugin, with mirror | `pluginRepositories` and `mirror` | **`mirror.id`** | Group or proxy per mirror |
| `mvn deploy` release build | `distributionManagement.repository` | **`repository.id = nexus-releases`** | Hosted `maven-releases` |
| `mvn deploy` snapshot | `distributionManagement.snapshotRepository` | **`snapshotRepository.id = nexus-snapshots`** | Hosted `maven-snapshots` |
| `deploy:deploy-file` | Plugin parameter `-Durl` | **`-DrepositoryId`** | Specified hosted URL |

Note: You may assign the same ID for both release and snapshot **if** they share the same credentials intentionally, though separating IDs as shown clarifies responsibility boundaries, logging, and permissions.

### 5.2. deploy-file and Override Cases

When publishing a pre-built JAR without running the full lifecycle, Maven Deploy Plugin offers the `deploy-file` goal. Illustrative syntax example:

~~~bash
mvn -B -ntp deploy:deploy-file \
  -DrepositoryId=nexus-releases \
  -Durl=https://nexus.example.org/repository/maven-releases/ \
  -Dfile=payment-sdk-1.4.0.jar \
  -DpomFile=pom.xml
~~~

In the command above, `repositoryId=nexus-releases` is the lookup key in `settings.servers`. Omitting `repositoryId` causes the plugin to use a different default ID, so the intended credentials will not be selected. The `deploy-file` goal, parameter format, and upload constraints must be checked against the Maven Deploy Plugin version in use.

Some pipelines use `-DaltDeploymentRepository=id::url` from Maven Deploy Plugin. There, the **ID to the left of `::`** is the `server.id` lookup key. In Maven Deploy Plugin 3.x, the override format is `id::url`; the `id::layout::url` syntax belongs to older plugin versions and should not be copied blindly.

## 6. Complete Configuration Set for a Maven Client Using Nexus

An illustrative configuration combining **download** and **publish**, suitable when Nexus has the three repositories above:

**`pom.xml`** (contains only metadata and URLs; safe to commit):

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.org/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.org/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

**`settings.xml`** (generated specifically for a user/runner; credentials sourced from provisioned secrets):

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>external:*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>
  <servers>
    <server>
      <id>nexus-public</id>
      <username>${env.NEXUS_READ_USER}</username>
      <password>${env.NEXUS_READ_SECRET}</password>
    </server>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_RELEASE_USER}</username>
      <password>${env.NEXUS_RELEASE_SECRET}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_SNAPSHOT_USER}</username>
      <password>${env.NEXUS_SNAPSHOT_SECRET}</password>
    </server>
  </servers>
</settings>
~~~

**Explanation:**

- `nexus-public` is the ID of the **dependency download mirror**; credentials for the group can be a **read-only** account.
- `nexus-releases` is the **release** publish ID; credentials only have permission to add artifacts to the release hosted repo per policy.
- `nexus-snapshots` is the **snapshot** publish ID; the account can be distinct from release and have separate retention/permissions.
- URLs in the POM can be shared; **environment variable names and real values** are supplied by the CI secret manager.
- When a team uses Sonatype-format tokens (such as a user token name/pass pair), configure username/password fields **according to the actual Nexus version's mechanism**; do not assume all single-string tokens are entered the same way.

### 6.1. Conditions for the Example to Work

- Nexus already has the Maven hosted/proxy/group repositories and matching accounts/privileges.
- The Maven client can connect over HTTPS and trusts Nexus's TLS certificate.
- Environment variables are injected **before Maven starts** and are non-empty.
- The settings file is actually read by Maven; the `-s` path or user HOME is correct.
- `distributionManagement` in the effective POM retains the expected IDs, not overridden by a parent/profile/CI plugin.
- The target repository allows publishing the new artifact; rules forbidding release redeploy are not violated.

If using Maven older than 3.10 or early Maven 4 RCs without support for certain newer features, use the baseline `settings.xml` model first; the advanced `repositoryOrigins` feature is explained separately in section 8.

## 7. Supplying Credentials Securely Locally and in CI/CD

### 7.1. Local Developer

In a developer environment, `~/.m2/settings.xml` can reference environment variables provisioned from the company's secrets management tool:

~~~xml
<server>
  <id>nexus-public</id>
  <username>${env.NEXUS_READ_USER}</username>
  <password>${env.NEXUS_READ_SECRET}</password>
</server>
~~~

The user settings file should only be readable by the account owner:

~~~bash
# On Linux/macOS, restrict file permissions if using this file.
chmod 600 "$HOME/.m2/settings.xml"
~~~

Environment variables avoid storing literal secrets in XML and Git, **but do not automatically make values completely secret**: processes, debug environments, crash dumps, or plugins with sufficient access can still read them. Avoid passing tokens in command-line arguments, enabling shell tracing `set -x`, or printing them directly to logs.

### 7.2. CI Runner: Separating Read and Publish Permissions

An applicable strategy:

1. The **build/test** job receives only a read token for `maven-public`.
2. The **release** job runs only after passing tests/policy gates; that job receives a publish token scoped to the target hosted repo.
3. The runner stores user settings on a secret volume or generates a temporary file from the secret store; never commit files with real values.
4. Scope secret access by pipeline, branch/tag, and environment; revoke tokens when the runner or job ends if supported by the platform.
5. Before displaying logs or uploading artifacts, scrub/redact credentials and do not print effective settings containing secrets.

Pseudo-pipeline illustrating the configuration flow, **not complete YAML for a specific CI provider**:

~~~yaml
jobs:
  build:
    secrets:
      - NEXUS_READ_USER
      - NEXUS_READ_SECRET
    commands:
      - "mvn -B -ntp -s /run/secrets/maven-build-settings.xml clean verify"

  publish_release:
    only_after: ["build", "policy_gate"]
    secrets:
      - NEXUS_RELEASE_USER
      - NEXUS_RELEASE_SECRET
    commands:
      - "mvn -B -ntp -s /run/secrets/maven-publish-settings.xml deploy"
~~~

For the publish job, the settings file can contain both the mirror ID `nexus-public` and hosted ID `nexus-releases`, while the release secret should exist only in authorized runners/jobs.

### 7.3. Password Encryption: Distinguishing Maven 3 and Maven 4

**Maven 3** supports encrypting passwords stored in `settings.xml` using `${user.home}/.m2/settings-security.xml` and the commands `mvn --encrypt-master-password` and `mvn --encrypt-password`. This mechanism provides **obfuscation-grade protection only**; Maven documentation warns it is insufficient against an attacker who can read both the encrypted data and the key. Do not treat it as a replacement for a secrets vault, file permissions, and token rotation.

**Maven 4** features an upgraded encryption system with the `mvnenc` tool, such as `mvnenc init`, `mvnenc encrypt`, and `mvnenc diag`; the default security file is `~/.m2/settings-security4.xml`. Consult the appropriate Maven 4 documentation rather than applying the Maven 3 encryption workflow verbatim to Maven 4.

Principles that apply to both:

- Never pass real passwords in CLI options; shell history or process listings can record them.
- If a user does not need to publish, do not grant a publish token.
- For critical artifacts, prefer time-limited, least-privilege credentials with a rotation mechanism.
- When a token is revoked or rotated, re-check Maven runners; a 401 error may simply mean the token has expired.

## 8. Maven 3.10+ and Maven 4: Right ID, Credentials Still Rejected

Starting in **Maven 3.10.0** and modern Maven 4 releases, Maven Resolver adds credential protection by **repository origin**. An origin consists of **scheme, hostname, and port**, for example `https://nexus.example.org` or `https://nexus.example.org:8443`.

Rationale: previously, Maven bound credentials purely by `server.id`. An external POM could specify the same ID with a different host URL and trick Maven into sending the wrong credentials. The new protection restricts credentials to origins explicitly declared or authorized by the user.

### 8.1. Why Does This Affect Nexus?

Suppose:

~~~text
settings.xml:
  <server><id>nexus-releases</id> ... </server>
  mirror id "nexus-releases" points to https://mirror.example.org

pom.xml:
  distributionManagement.repository.id = nexus-releases
  distributionManagement.repository.url = https://nexus.example.org/repository/maven-releases/
~~~

In newer Maven versions, having the same ID with a **different origin** can cause Maven **not to send credentials** during deploy; logs warn about allowed origins and Nexus returns `401`.

Not every project hits an error: if an ID has no origins declared in settings, the default `origin` mode may preserve legacy behavior with a warning; in `strict` mode, however, the credentials are rejected. Additionally, an ID associated with multiple endpoints may need extra origins declared.

### 8.2. Configuring repositoryOrigins Properly

With **Maven 3.10.0+** or a supported Maven 4 release, you can declare origins under `<server>` in **user settings** using model 1.3.0:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.3.0">
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_RELEASE_USER}</username>
      <password>${env.NEXUS_RELEASE_SECRET}</password>
      <repositoryOrigins>
        <repositoryOrigin>https://nexus.example.org</repositoryOrigin>
      </repositoryOrigins>
    </server>
  </servers>
</settings>
~~~

`repositoryOrigin` holds the **origin**, not a full URL path like `/repository/maven-releases/`. If HTTPS uses a port other than 443, include the port. Declare only hosts genuinely authorized to receive the credentials; **do not broaden origins just to "make 401 go away" without verifying endpoints**.

**Compatibility:** Maven 3.9.16 and older do not understand `repositoryOrigins` and `aliases`; some early Maven 4 RCs also lack support. Check `mvn -version` and the schema version before applying. When supporting mixed Maven versions in an environment, keep a compatible settings file for older runners and another for newer Maven versions.

### 8.3. Credential Scope: Choosing a Safe Fix

Maven 3.10+ provides `maven.repository.credentialScope` modes:

| Mode | Behavior | Recommendation |
|---|---|---|
| `origin` (default) | Restricts to known origins; servers without declared origins may work with a warning | Configure origins explicitly |
| `strict` | Without a valid origin, credentials are not used | Suitable when declarations are complete |
| `id` | Falls back to ID-only credential lookup as in legacy behavior | Use only with clear compatibility justification and risk management |

Do not adopt `-Dmaven.repository.credentialScope=id` as a permanent fix. The better fix is to **choose sensible IDs, declare accurate URLs, and specify valid repositoryOrigins**.

### 8.4. Aliases for Multiple IDs Sharing Credentials

Modern Maven supports `<aliases>` to reuse one server credential across multiple IDs, yet **you should not assume release and snapshot share the same permission scope**. If you want separate users and auditing, creating distinct servers with separate tokens is clearer.

Maven versions prior to 3.10.0 do not recognize `aliases`; using them on older runners can cause 401 errors because alias IDs are not registered. This is an advanced feature and unnecessary for the core workflow.

## 9. Common Errors and Diagnosis

### 9.1. Quick Lookup Table

| Symptom | What to Check | How to Verify |
|---|---|---|
| `401 Unauthorized` when downloading via group | `mirror.id` differs from `server.id`, missing env secret, expired token | Inspect effective settings (passwords masked), Maven/Nexus logs |
| `401` on `mvn deploy` | `distributionManagement.repository.id` or `snapshotRepository.id` does not match `server.id` | Inspect effective POM and user settings |
| `401` after upgrading to Maven 3.10 | Credentials restricted by origin despite matching ID | Search for "Not using credentials ... origins" warning and declare `repositoryOrigins` |
| `403 Forbidden` on deploy | Account authenticated but lacks `add/edit` privilege or blocked by another policy | Check role, privileges on the hosted repo, and request logs |
| `405` or unsupported method error on deploy | URL points to group/proxy/read-only endpoint | Compare `distributionManagement.url` against hosted repo |
| `400`/conflict when deploying an existing release | Version already exists, deployment policy forbids redeploy | Check version and hosted repository rules |
| `404` when downloading dependencies | Wrong group/repository URL, GAV, classifier, negative cache | Check actual URL, Browse/Search, cache/upstream |
| Build passes locally but CI gets 401 | CI uses different HOME/settings; secret or scope not provisioned | `mvn -version`, `-s` path, runner environment |
| Dependencies download, Maven plugin fails | Mirror/`pluginRepositories`/privileges or plugin metadata | Inspect mirror selection and repository used by the plugin |
| `PKIX path building failed` | JVM does not trust TLS certificate | Fix trust chain/TLS; **do not** disable TLS verification to fix 401 |
| Timeout/502/503 | Network, reverse proxy, Nexus, upstream, or storage | Observe Nexus health and infrastructure logs |

An HTTP status code alone does not confirm a single root cause. For example, `403` may come from permissions or a policy layer, while `401` may come from missing credentials or a reverse proxy in front of Nexus requiring its own auth. Always cross-check actual requests and logs.

### 9.2. Step-by-Step Investigation Workflow

~~~mermaid
flowchart TD
  A["Maven fails with Nexus"] --> B{"Download or deploy?"}
  B -->|Download| C["Identify the mirror actually selected"]
  B -->|Deploy| D["Read id and url in effective distributionManagement"]
  C --> E["Compare ID with settings.servers"]
  D --> E
  E --> F{"Do IDs match?"}
  F -->|No| G["Fix ID in the configuration you manage"]
  F -->|Yes| H["Check Maven version, origin, env, and token"]
  H --> I{"Credentials present and allowed?"}
  I -->|No| J["Fix secret/origin/scope"]
  I -->|Yes| K["Check HTTPS, Nexus permissions, repository type/policy"]
  K --> L["Re-run and cross-check logs"]
~~~

**Step 1 — Identify which Maven version and settings are actually running:**

~~~bash
mvn -version
mvn -s /run/secrets/maven-settings.xml -B -ntp help:effective-settings
~~~

The `help:effective-settings` goal **masks passwords** by default; do not enable `-DshowPasswords=true` and do not post full outputs to public issues. In CI, custom properties and plugins may also expose sensitive data, so review logs before sharing.

**Step 2 — Check publish ID and URL in the effective POM:**

~~~bash
mvn -s /run/secrets/maven-settings.xml -B -ntp help:effective-pom
~~~

Inspect `distributionManagement` after inheritance/profiles are resolved, rather than reading only a single `pom.xml`. In multi-module or profile-based builds, a module or parent may alter the expected configuration.

**Step 3 — Check mirror selection:** Maven logs usually display which mirror was chosen or which repository was used for downloads. If mirror `nexus-public` replaced `central`, match `server.id` against `nexus-public`.

**Step 4 — Check credential availability and security scope:** is the token injected? Does Maven 3.10+ emit an origin warning? Is there a mismatch in hostname, scheme, port, or reverse proxy?

**Step 5 — Check Nexus:** does the account have permission to read the group or write to the hosted repo? Does the release version already exist? Is there a proxy/firewall/quarantine or TLS/access block?

**Step 6 — Retry in a controlled environment:** use test coordinates or a new version to avoid overwriting existing release artifacts; save redacted logs and before/after results.

## 10. Lab Exercise: Configuring Matching IDs and Intentionally Observing Errors

**Assumed lab environment:** Nexus Repository 3 with three repositories: `maven-public` (group), `maven-releases`, and `maven-snapshots` (hosted). Includes a read user, a publish user, and a test Maven project. Data, URLs, and accounts in examples are illustrative.

### Exercise A — Map Out IDs Before Writing Settings

Fill in the table:

| Item | Expected ID | URL | Credential |
|---|---|---|---|
| Dependency download mirror | `nexus-public` | `/repository/maven-public/` | Read-only |
| Release deploy | `nexus-releases` | `/repository/maven-releases/` | Release publisher |
| Snapshot deploy | `nexus-snapshots` | `/repository/maven-snapshots/` | Snapshot publisher |

Write `settings.xml` using the structure from section 6, substituting lab secrets. Run `mvn -s ... help:effective-settings` to verify all three server IDs; do not record secret values in documentation.

### Exercise B — Test Dependency Download

With valid settings:

~~~bash
mvn -B -ntp -s /run/secrets/maven-settings.xml \
  dependency:get -Dartifact=org.slf4j:slf4j-api:2.0.13
~~~

If Maven already cached the artifact in `~/.m2/repository`, success alone does not prove Nexus was contacted. Use a **separate local repository in the lab**, or inspect Nexus request logs, to prove the client downloaded from the expected endpoint. Never delete a shared cache in production CI just to test.

Next, in a **lab-only settings file**, intentionally change server ID `nexus-public` to `nexus-pubic` while keeping the mirror ID unchanged; if the Nexus group requires auth, the request will not find matching credentials and will typically return 401. Restore the right ID and re-test.

### Exercise C — Test Release and Snapshot Publishing

Using the test project with `distributionManagement` from section 5:

1. Set version to `0.1.0-SNAPSHOT` and run `mvn -s ... -B -ntp deploy` to the hosted snapshots repository.
2. Verify POM/JAR assets appear in `maven-snapshots` and can be downloaded by the read-only account.
3. Set a new release version `0.1.0` (not yet existing) and publish to `maven-releases`.
4. Remove or rename **only the server ID in the lab settings** from `nexus-releases` to `nexus-release`, keeping the POM URL intact. Run with a **new, unpublished lab version** and observe the authentication error if the hosted repo requires auth.
5. Restore the correct ID, verify publishing succeeds, and confirm a reader can retrieve the artifact.

Do not attempt to redeploy an existing production release just to trigger a 401 error: the deploy policy may return 400/403 due to version immutability and obscure the experimental cause.

### Exercise D — Maven 3.10+ (If Applicable)

On a Maven 3.10+ runner:

1. Inspect the origin of the mirror or server ID in settings; record the exact scheme/host/port.
2. If logs warn that credentials are skipped due to a differing origin, add `repositoryOrigins` to **user settings** using a supported schema version.
3. Retry with the exact approved origin; do not switch to `credentialScope=id` merely to pass the test.
4. Compare errors from missing ID, missing token, mismatched origin, and missing Nexus privilege.

### PASS Criteria

The lab passes when the learner can:

- Explain accurately why the **server ID for downloading through a mirror is `mirror.id`**.
- Identify the two keys **`distributionManagement.repository.id`** and **`snapshotRepository.id`** used during publishing.
- Distinguish errors caused by missing credentials, wrong origin, Nexus permissions, and inappropriate repo URLs.
- Demonstrate read/publish using the Maven client and redacted logs.
- Maintain a configuration that keeps credentials outside source code and scopes permissions per pipeline.

## 11. Checklist Before Rolling Out to CI/CD

| Item to Confirm | How to Verify |
|---|---|
| POM contains no passwords/tokens | Review `pom.xml`, Git diff, and CI templates |
| Correct ID for download mirror | `mirror.id == server.id` for the read group |
| Correct ID for release deploy | `distributionManagement.repository.id == server.id` |
| Correct ID for snapshot deploy | `distributionManagement.snapshotRepository.id == server.id` |
| Publish URL is hosted | Never use group/proxy URLs for uploads |
| Runner loads the intended settings | `-s` path, user HOME, effective settings |
| Secrets are secured | Secret manager, access scope, masking, rotation |
| Maven version documented | `mvn -version`; check `repositoryOrigins` if ≥ 3.10 |
| Nexus has proper privileges | Read user for group; publish user for hosted |
| End-to-end test evidenced | Resolve in clean environment, publish new lab version, re-download |
| Logs controlled | No leaked tokens, passwords, or effective settings with secrets |

## 12. Self-Check Questions

1. Maven uses mirror `nexus-public` for original repository `central`. Which `server.id` is used? **`nexus-public`**, because that is the ID of the selected mirror.
2. The POM declares release publishing with `<id>releases-prod</id>`, while the actual Nexus repository is named `maven-releases`. What is the ID in settings? **`releases-prod`**; the Maven ID does not need to match the Nexus repository name.
3. Why doesn't `mvn install` need a publish server? It writes to the **local Maven repository**; `mvn deploy` is what uses `distributionManagement` to write remotely.
4. Why might `mvn deploy` still return 401 even with a matching server ID after upgrading to Maven 3.10? The **origin of the deploy URL may not be within the allowed scope**; check warnings and `repositoryOrigins`.
5. Should a CI publish job be granted a Nexus admin account? **No**; grant least-privilege access to the target hosted repository.
6. Why shouldn't tokens be stored in the POM? POMs can be committed and distributed; secrets belong in user configuration or a CI secret store.
7. Maven downloads dependencies fine, but publishing a release returns 403. Do you need to fix the mirror? Not necessarily; check publisher permissions, the target hosted repo, its URL, and deployment policy.
8. Does Maven 3 password encryption in settings replace a secret vault? **No**; Maven 3 docs describe it as obfuscation-level, so files and secrets must still be protected.

## Official References

- [Apache Maven – Settings Reference](https://maven.apache.org/settings.html): `servers`, IDs, `mirrors`, interpolation, and credential origins.
- [Apache Maven – Guide to Mirror Settings](https://maven.apache.org/guides/mini/guide-mirror-settings.html): `mirrorOf`, `external:*`, mirror ID.
- [Apache Maven – Deployment and Security Settings](https://maven.apache.org/guides/mini/guide-deployment-security-settings.html): declaring security settings for deployment.
- [Apache Maven – Password Encryption (Maven 3)](https://maven.apache.org/guides/mini/guide-encryption.html): limitations of the encryption mechanism and `settings-security.xml`.
- [Apache Maven – Password Encryption (Maven 4)](https://maven.apache.org/guides/mini/guide-encryption-4.html): `mvnenc` and `settings-security4.xml`.
- [Apache Maven Help Plugin – effective-settings](https://maven.apache.org/plugins/maven-help-plugin/effective-settings-mojo.html): loading configuration and default password masking.
- [Apache Maven Deploy Plugin – Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html): `deploy-file` and `repositoryId`.
- [Sonatype Nexus Repository – Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): configuring mirrors, `distributionManagement`, and `settings.xml` with Nexus.
- [Sonatype Support – Maven 3.10 credentials not used on deploy (2026)](https://support.sonatype.com/hc/en-us/articles/56412784401043-Apache-Maven-3-10-Not-using-credentials-of-server-during-deploys-leading-to-401-server-response): `401` errors due to credential origins and how to configure `repositoryOrigins`.

*All hostnames, paths, GAVs, users, and environment variables in the examples are illustrative. For real deployments, use the exact Maven/Nexus versions, organizational RBAC policies, and CI/CD secret manager for your environment.*
