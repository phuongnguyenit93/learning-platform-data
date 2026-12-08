# Configuring SCM and Access Permissions Required for the Maven Release Process

> This topic belongs to the **Release Process** group of **Build Tool Maven**. The lesson distinguishes declaring the Git source in the POM, **Git read/write** permissions for commit/tag operations, and **artifact publishing** permissions to the Maven repository. Release examples use `example.invalid` hostnames (illustrative only); do not run real release commands until your organization grants permissions and approval.

## 1. Why Does a Release Need More Permissions Than a Regular Build?

A `mvn clean verify` command usually needs only **read access to checked-out source** and **dependency/plugin download access**. It compiles, runs tests, and packages outputs in the local workspace.

By contrast, a traditional Maven Release Plugin workflow may:

1. Check that the Git working tree is clean and there are no disallowed SNAPSHOT dependencies.
2. Change the POM from `1.0.0-SNAPSHOT` to `1.0.0`.
3. Run preparation goals/tests.
4. **Commit** the release POMs to the development branch.
5. **Create a Git tag** representing the released version.
6. Change the POM on the development branch to `1.0.1-SNAPSHOT` and commit.
7. **Push** those commits/tags to the Git remote (depending on configuration/provider).
8. Check out code from that tag in a separate working directory.
9. Build and **deploy JAR/WAR/POM** to the Maven artifact repository.
10. Optionally deploy a site if `perform` is configured or the POM has a site destination.

Consequently, **an account with clone-only permission** usually **cannot complete `release:prepare`**. And a credential that can push to Git **is not necessarily** allowed to upload to Nexus/Artifactory/Maven repositories.

```text
                      Source Git repository
                               |
              Git fetch/clone | read permission
                               v
                        CI/workspace
                               |
                   mvn clean verify
                               |
            mvn release:prepare (SCM write)
               |       |       |
               v       v       v
             commit  create   commit next
             release  tag     development
               |       |       |
               +-------+-------+
                       |
                   push to Git
                       |
           mvn release:perform (read tag)
                       |
           checkout tag -> build -> deploy
                                      |
                              Maven repository
                              write credentials
```

**Three separate boundaries** must be confirmed before release: (a) **SCM read/write** permissions, (b) **Maven artifact publish** permissions, (c) additional permissions such as **signing, site publication, staging approval** if required by policy. Do not lump all three into a single "Maven token."

### Behaviors to State Explicitly

- `release:prepare` is an operation that **modifies Git/POM**, not merely a "check."
- `release:perform` uses the **prepared tag** and usually runs `deploy` in a fresh checkout.
- `mvn deploy` belongs to the **default lifecycle** and publishes Maven artifacts; it does not replace Git commits/tags.
- `release:prepare -DdryRun=true` is a safer way to check before granting write permissions; it is not a completed release.
- The full hands-on commands below must only be used with **repositories and permissions belonging to your organization**, not someone else's repo.

## 2. Where Does Maven Declare SCM?

The POM has an `<scm>` section so Maven and plugins know which VCS manages the project and where to find the source.

```xml
<scm>
    <connection>scm:git:https://git.example.invalid/team/release-scm-demo.git</connection>
    <developerConnection>scm:git:git@git.example.invalid:team/release-scm-demo.git</developerConnection>
    <url>https://git.example.invalid/team/release-scm-demo</url>
    <tag>HEAD</tag>
</scm>
```

The `git.example.invalid` hostnames and paths above are **placeholders**, not live Git servers. Before running a real release, replace them with the real authorized repository.

### Meaning of Each Element

| POM Element | Role | What to Verify |
| --- | --- | --- |
| `scm.connection` | SCM URL for source access (typically read), e.g. Git HTTPS | Correct repo/path, `git` provider, fetch access |
| `scm.developerConnection` | SCM URL for developer/release tasks, especially **commit and tag** | Push-capable transport, right credentials, not a read-only URL |
| `scm.url` | Repository website URL for humans to browse source | Not a Git SCM provider URL; insufficient for commit/tag |
| `scm.tag` | Revision/tag name reported by the project; usually `HEAD` in development | Release Plugin can update this in the tagged POM to point to the release tag |

**Maven Release Plugin requires at least a valid `developerConnection`** along with plugin/version configuration. `connection` cannot substitute for a write-capable URL if it only allows cloning.

### Why Is the `scm:git:` Prefix Needed?

Maven SCM uses the pattern:

```text
scm:<provider-id>:<provider-specific-url>
```

- `scm:git:...`: Git provider using the Git executable.
- `scm:jgit:...`: JGit provider, Java Git implementation.
- `scm:svn:...`: SVN provider, with different URL syntax/tag workflow.

Do not put a bare `https://...git` URL in `developerConnection` when a goal needs an SCM provider. Maven must distinguish a **Git URL** from a **Maven SCM URL**. Git also supports `|` as a delimiter when URLs contain colons that complicate parsing; see the Maven SCM URL guide.

### Valid Git URL Examples

**HTTPS:**

```text
scm:git:https://git.example.invalid/team/release-scm-demo.git
```

**Common SCP-like SSH:**

```text
scm:git:git@git.example.invalid:team/release-scm-demo.git
```

**SSH URL with scheme:**

```text
scm:git:ssh://git@git.example.invalid/team/release-scm-demo.git
```

Real Git servers may require different paths/ports/users. Do not add colons or slashes by guesswork. Test with native `git ls-remote` and `git clone` using the **actual Git URL** (without the `scm:git:` prefix) before putting it into the POM.

## 3. Configuring `developerConnection` Does Not Grant Permissions

Filling in the right URL in the POM only answers **"Where should Maven connect?"** Actual permissions still depend on:

- Git identity and credentials: **SSH key/agent**, Git credential helper, or **HTTPS token**.
- Repository permissions: read access, push branches, **create/push tags**.
- Branch policies: protected branches, required pull request approvals, required status checks, signed commits, bot/service account restrictions.
- Tag protection: restricting who can create, update, or delete `v*` tags.
- Network: DNS, proxy, firewall, SSH port, host key trust, CI runner access.
- Git toolchain: Git executable installed, compatible version, `user.name` and `user.email` for commits.
- CI checkout: not stuck in an unsuitable detached HEAD, no shallow/incomplete history preventing branch/tag lookup, valid Git remote.

**A successful `git clone` only proves read permission.** It does not prove you can commit to a protected branch or push `refs/tags/v1.0.0`.

### Distinguishing Permissions

| Action | Conceptual Minimum Permission | Example |
| --- | --- | --- |
| `git fetch`/`clone` | Read repository | CI building a PR |
| Local `git commit` | Working tree and Git author config | Updating release POM in workspace |
| `git push` branch | Repository write + branch policy allows | Release Plugin pushing version-bump commit |
| `git push` tag | Repository write + tag policy allows | Publishing `v1.0.0` |
| Checkout tag in `perform` | Read repository/tag | Creating clean checkout to build |
| `mvn deploy` | Artifact repository publish permission | Uploading JAR/POM to release endpoint |
| `site-deploy` if configured | Website/docs publish permission | Transferring HTML site |
| Signing release | Permission to use signing key/service | GPG/Sigstore per policy |

**Never grant full Git or repository manager admin rights just to release.** A least-privilege, auditable service identity protected by branch/tag rules is much safer.

## 4. Default Flow of Maven Release Plugin

The two main goals of Maven Release Plugin **3.3.1**:

### 4.1. `release:prepare` — Preparing and Recording the Release in SCM

In a standard release, the plugin typically:

1. Checks the working tree has **no uncommitted changes**.
2. Checks SNAPSHOT dependencies against release rules.
3. Selects release version and next development version (interactively or via batch properties).
4. Transforms POMs to the release version and updates SCM tag.
5. Runs preparation goals, defaulting to `clean verify` (per config).
6. Commits the release version state.
7. Creates an SCM tag like `v1.0.0` (if tag format is configured).
8. Changes branch POMs to next development version `1.0.1-SNAPSHOT`.
9. Commits development state and performs SCM push per provider/configuration.
10. Saves release session info such as `release.properties` for `perform`.

```text
Before prepare:
main -> commit A (pom.xml: 1.0.0-SNAPSHOT)

After prepare succeeds:
main -> commit B (pom.xml: 1.0.0 release)
         |
         +--- tag v1.0.0
         |
         v
       commit C (pom.xml: 1.0.1-SNAPSHOT)
```

The diagram shows the logical branch flow; it does not guarantee identical SHA/task ordering across every Git SCM provider/version. Protected branch policies can block the plugin from pushing two commits even if local build/tests succeed.

### 4.2. `release:perform` — Building/Publishing from the Tag

`release:perform` typically:

1. Reads tag/SCM info from `release.properties` generated by `prepare` (or uses `connectionUrl` and `tag` provided via plugin mechanism).
2. Checks out source **at the release tag**, normally under `target/checkout`.
3. Forks a new Maven invocation inside the checkout.
4. Runs publishing goals: typically `deploy`, or also `site-deploy` if the project has site distribution config and does not override goals.
5. Uploads Maven artifacts/POM corresponding to the release version to the repository.

**Permission consequence:** `perform` needs **Git read** to check out the tag and **artifact repository write** to upload. It does not edit branch versions like `prepare`, though it may need signing/site permissions if release goals use those features.

### 4.3. Why Build from the Tag, Not "the Current Working Tree"?

A source tree after prepare is typically already at the next `-SNAPSHOT`. If you immediately run `mvn deploy` in that directory, you can publish a **snapshot** instead of the binary for the release tag. `release:perform` checks out the exact tag to prevent mixing up source/revisions.

Therefore, **the tag must actually exist and be fetchable** in the environment where `perform` runs. A local-only unpushed tag can cause another CI job to fail with `Could not checkout tag`.

### 4.4. `release.properties` and Intermediate State

`release.properties` is a local release descriptor created by the plugin containing info needed to resume/perform a release. Do not treat it as a source file to commit. When the plugin fails mid-way, it can use the descriptor to **resume**. Cleaning the descriptor before analyzing the failure can destroy recovery context.

Files like `pom.xml.releaseBackup`, `pom.xml.tag`, `pom.xml.next`, and `release.properties` may appear depending on plugin version/dry-run mode. Review/snapshot per process; **do not push these temporary files to Git merely because they were generated in the workspace**.

## 5. Complete Maven Java 17 Example for Release Preparation

Use a standalone project named `release-scm-demo`. **The Java code and Maven build can run immediately** in the created project; **a real release cannot run** until you replace placeholder URLs, initialize a real Git repository, and obtain permissions.

### 5.1. Requirements

- JDK 17+.
- Maven 3.9.x (or a version compatible with Maven Release Plugin 3.3.1).
- Git executable installed and accessible from terminal/CI agent.
- Maven able to download plugins/JUnit from Maven Central or an organizational mirror.
- Real Git repository with a process granting commit/tag permissions.
- Real release/snapshot Maven repositories with separate publish permissions if running `perform`.
- Never put tokens/passwords into the POM file or Git URLs.

### 5.2. File Tree

```text
release-scm-demo/
├── pom.xml
├── .gitignore
└── src/
    ├── main/java/dev/lesson/release/ReleaseApp.java
    └── test/java/dev/lesson/release/ReleaseAppTest.java
```

### 5.3. Complete `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.lesson</groupId>
    <artifactId>release-scm-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <name>Release SCM Demo</name>
    <description>Java 17 project for studying Maven SCM release permissions</description>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <scm>
        <connection>scm:git:https://git.example.invalid/team/release-scm-demo.git</connection>
        <developerConnection>scm:git:git@git.example.invalid:team/release-scm-demo.git</developerConnection>
        <url>https://git.example.invalid/team/release-scm-demo</url>
        <tag>HEAD</tag>
    </scm>

    <!-- Replace placeholder endpoints only with approved destinations. -->
    <distributionManagement>
        <repository>
            <id>release-artifacts</id>
            <url>https://repo.example.invalid/repository/releases/</url>
        </repository>
        <snapshotRepository>
            <id>snapshot-artifacts</id>
            <url>https://repo.example.invalid/repository/snapshots/</url>
        </snapshotRepository>
    </distributionManagement>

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
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>dev.lesson.release.ReleaseApp</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-release-plugin</artifactId>
                <version>3.3.1</version>
                <configuration>
                    <tagNameFormat>v@{project.version}</tagNameFormat>
                    <preparationGoals>clean verify</preparationGoals>
                    <goals>deploy</goals>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

**Explanation of release sections:**

1. `<version>1.0.0-SNAPSHOT</version>` is the development version. Release Plugin can propose release `1.0.0` and next dev `1.0.1-SNAPSHOT`, though later examples **explicitly pass** those values to avoid depending on version policy defaults.
2. `scm.connection` uses a read URL; `scm.developerConnection` uses an SSH write URL. Both point to `.invalid` hosts and must be replaced before releasing.
3. `scm.url` displays the project source; it does not replace `developerConnection`.
4. `scm.tag=HEAD` represents the development state; the tagged POM during prepare will be updated to match the tag.
5. `distributionManagement.repository.id=release-artifacts` must match `settings.servers.server.id` with release artifact upload permissions.
6. `snapshotRepository` uses a different server ID to separate SNAPSHOT permissions. Never let a release build accidentally upload to a snapshots endpoint.
7. Plugin version **3.3.1** is pinned, avoiding `LATEST` magic or machine-default release plugin versions.
8. `tagNameFormat=v@{project.version}` uses **`@{...}`**, not `${project.version}`. The plugin defers interpolation until the **release version** is known. For example, it creates `v1.0.0`.
9. `preparationGoals=clean verify` ensures a Maven QA step runs before SCM modifications are considered release-ready.
10. `goals=deploy` ensures `perform` only runs Maven artifact deploy in the example, avoiding unintentional `site-deploy`.
11. No GPG signing/staging configuration is in the POM: the learning example **is not yet a complete production release configuration**.
12. No real credentials are in the source.

**Replace URLs without altering Java APIs/versions to run the local build.** If a corporate project has a custom parent POM, module versions, or build profiles, adapt the configuration to that system.

### 5.4. `src/main/java/dev/lesson/release/ReleaseApp.java`

```java
package dev.lesson.release;

public final class ReleaseApp {

    private ReleaseApp() {
    }

    public static int sum(int a, int b) {
        return Math.addExact(a, b);
    }

    public static void main(String[] args) {
        System.out.println("SCM RELEASE DEMO: 2+3=" + sum(2, 3));
    }
}
```

`Math.addExact` throws `ArithmeticException` if `int` addition overflows; this provides standard Java 17 behavior for unit tests to verify.

### 5.5. `src/test/java/dev/lesson/release/ReleaseAppTest.java`

```java
package dev.lesson.release;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ReleaseAppTest {

    @Test
    void addsTwoNumbers() {
        assertEquals(5, ReleaseApp.sum(2, 3));
    }

    @Test
    void rejectsOverflow() {
        assertThrows(
                ArithmeticException.class,
                () -> ReleaseApp.sum(Integer.MAX_VALUE, 1)
        );
    }
}
```

The suite has **two tests** and requires no network/SCM to run. This is a minimal example of a pre-release quality gate; real projects need coverage matching requirements, security checks, integration tests, and dedicated governance.

### 5.6. `.gitignore`

```gitignore
target/
release.properties
pom.xml.releaseBackup
pom.xml.tag
pom.xml.next
pom.xml.backup
release-pom.xml
```

This is an **illustrative `.gitignore` file**, not a command. `.gitignore` must be committed **before** running the Release Plugin; if temporary files were already tracked earlier, adding them to `.gitignore` alone does not remove them from the Git index.

Do not ignore `pom.xml` or Java sources, as those are what the release plugin needs to commit/tag.

## 6. Local Java Build: Confirming Code Before Touching SCM

At the project root:

```bash
mvn -version
java -version
git --version
mvn -B -ntp clean verify
```

When dependencies/plugins resolve and tests pass, notable outputs include:

```text
target/release-scm-demo-1.0.0-SNAPSHOT.jar
target/surefire-reports/
```

Run:

```bash
java -jar target/release-scm-demo-1.0.0-SNAPSHOT.jar
```

**Exact stdout of `ReleaseApp.main`:**

```text
SCM RELEASE DEMO: 2+3=5
```

You can also test Java directly without Maven:

```bash
javac --release 17 -d target/manual-classes src/main/java/dev/lesson/release/ReleaseApp.java
java -cp target/manual-classes dev.lesson.release.ReleaseApp
```

Stdout remains:

```text
SCM RELEASE DEMO: 2+3=5
```

**State warning:** a passing Java/Maven build **does not** prove Git write access or Maven repository deploy access. Those permissions must be verified separately using the exact identity used by the pipeline.

## 7. Pre-Release Git Checks Using Read-Only Commands

Check out the approved branch/repo. At the project root:

```bash
git status --porcelain
git branch --show-current
git remote -v
git log -n 3 --oneline
git config --get user.name
git config --get user.email
```

Interpretation:

- Empty `git status --porcelain` usually means the working tree/index is clean. If changes exist, review/commit properly first; do not casually run `git reset --hard` and wipe someone else's data.
- `git branch --show-current` should indicate a valid branch. If empty, CI may be checking out a **detached HEAD**.
- `git remote -v` shows fetch/push URLs. **Check URLs before sharing logs** because some insecure environments embed tokens in URLs.
- `git log` shows the current commit, helping tie the release to a source revision.
- `user.name`/`user.email` must match an identity authorized to sign/commit per repo policy.

Check remote Git read access (use the real Git project URL/remote):

```bash
git ls-remote --heads origin
git ls-remote --tags origin
```

If the command succeeds, Git can query refs; **it does not yet prove push permission**.

### Duplicate Tag Preflight

Before releasing planned version `1.0.0`:

```bash
git tag -l v1.0.0
git ls-remote --tags origin refs/tags/v1.0.0
```

If the tag already exists locally or remotely, **do not delete or overwrite it**. Check the owner, tag commit, published release artifact, and version policy. Reusing tags breaks traceability.

### How to Safely Check Write Permissions

- Prefer checking Git hosting **repository permissions, branch rules, and tag rules** within the organization.
- Use an **authorized test repo/branch**, never test pushing to a production branch.
- `git push --dry-run` only checks part of the client/server interaction; **it does not guarantee a real push will pass branch protection/rules or hooks**.
- Do not confuse permission to open a PR with permission to push directly.
- If the main branch requires PRs, the default Release Plugin strategy may not fit; design a release workflow using a dedicated bot/branch or controlled policy adjustment rather than **turning off branch protection** just to make it run.

## 8. Dry-Run of `release:prepare` — What Does It Do?

**Safer test step** after cleanly committing the POM and setting real SCM URLs:

```bash
mvn -B -ntp release:prepare -DdryRun=true -DreleaseVersion=1.0.0 -DdevelopmentVersion=1.0.1-SNAPSHOT -Dtag=v1.0.0
```

Per Maven Release Plugin documentation:

- Checks preparation preconditions such as status and dependencies per configuration.
- Computes release/next development versions and simulates SCM changes.
- May create temporary POMs suffixed `.tag`/`.next` to preview diffs.
- Runs configured preparation goals/tests, which can take time/download dependencies.
- **Does not actually commit/tag SCM** and does not intend to switch the original checkout to a release state.
- Does not publish artifacts via `release:perform` when only doing a prepare dry-run.

**Dry-run does not perfectly simulate remote push permissions or artifact upload permissions.** It catches most POM/version/model errors before allowing real side effects.

After dry-run, inspect temporary output files/logs per review process; when ready to clean plugin-created files:

```bash
mvn -B -ntp release:clean
```

`release:clean` cleans working-copy release files; **never** use it to "undo changes already pushed to remote." For a real run that pushed to Git, audit and roll back based on actual current state.

### When to Use `-Dresume=false`

If a previous `prepare` failed, the plugin can **resume** from `release.properties`. If you want to start the workflow from scratch after carefully inspecting Git/remote state, you can pass:

```bash
mvn -B -ntp release:prepare -Dresume=false
```

Do not use this mechanically as error recovery. If a tag/commit was already created previously, restarting without checking can cause duplicate tags or conflicts. Assess which step completed before deciding on resume, rollback, or approved manual Git actions.

## 9. Real Prepare: Side Effects Requiring Approval

**This command snippet is instructional documentation, not an action executed in the lesson.** Run only when branch/tag permissions have been verified and the organization has approved:

```bash
mvn -B -ntp release:prepare -DreleaseVersion=1.0.0 -DdevelopmentVersion=1.0.1-SNAPSHOT -Dtag=v1.0.0
```

The command can:

- Modify POMs and run `clean verify`.
- Write the release commit, tag `v1.0.0`, and next-development commit.
- Push commits and tag to the Git remote per provider/config.
- Write `release.properties` and temporary release files.

Before running for real, answer all of these:

1. What are the current repository and branch?
2. Is anyone else releasing this version?
3. Does the service account have **commit/push branch** and **create/push tag `v1.0.0`** permissions?
4. Is the tag blocked by protection rules or required signing?
5. Do POM changes affect downstream modules/BOM/parents?
6. Do preparation goals/test suites meet release policy?
7. Do we plan to **publish artifacts immediately after prepare** or via staging/approval?
8. If the release fails after tagging, what is the recovery and team communication procedure?

### Post-Prepare Verification

Only once prepare has succeeded:

```bash
git status --porcelain
git log -n 4 --oneline
git tag -l v1.0.0
git show v1.0.0:pom.xml
git ls-remote --tags origin refs/tags/v1.0.0
```

Logically expected results:

- Working copy is back to next development version `1.0.1-SNAPSHOT`.
- Tag `v1.0.0` points to a POM with `<version>1.0.0</version>`.
- Remote has the matching tag if push succeeded.
- SCM commits are recorded with proper identity/metadata per governance.

These are **conditions to verify**, not fixed verbatim output across every Git host/provider.

## 10. Real Perform: Git Checkout Then Deploy Maven Artifact

After `prepare` succeeds and artifact repository credentials are ready:

```bash
mvn -B -ntp release:perform
```

In the demo POM, `<goals>deploy</goals>` is explicitly set so `perform` does not automatically invoke site deployment. The plugin checks out the tag, forks a Maven build, and deploys the Maven artifacts.

### Specific Conditions for `perform`

- Git **read access** to the tag, even if running on a different worker/runner than the prepare job.
- If `release.properties` is not transferred to the other job, `perform` may need explicit `connectionUrl` and tag, or the publish job must check out the tag per workflow design. Never assume files from a laptop exist on a new CI runner.
- The Maven repository URL must be the right **release repository**, not a snapshot staging URL.
- `settings.xml`/credential store must hold the upload token matching `distributionManagement.repository.id`.
- The forked Maven process must use compatible JDK/Maven distribution and profiles, with access to dependencies.
- Signing keys/staging credentials may be required if the project has extra release profiles/goals.
- Do not use `-DskipTests` just to push a release without QA.

### Distinguishing the Two Repositories

**Git repository** holds:

```text
Git branch: main
Git tag:    v1.0.0
Files:      pom.xml, src/main/java/..., src/test/java/...
```

**Maven artifact repository** holds a layout like:

```text
dev/lesson/release-scm-demo/1.0.0/
    release-scm-demo-1.0.0.jar
    release-scm-demo-1.0.0.pom
    ...checksums/metadata depending on repository
```

The presence of a remote Git tag **does not** prove the artifact was uploaded. A JAR file in `target/checkout/target` (or workspace) also does not prove consumers can download it.

### Which Exact Publish Goal Runs?

Per Release Plugin 3.3.1 parameters, `release:perform` uses `goals`; the default is usually `deploy`, or also `site-deploy` if the POM has `distributionManagement.site`, depending on version/config.

The demo POM declares **`<goals>deploy</goals>`** to ensure artifact publishing intent. If an organization wants a site released alongside, explicitly configure `goals` and the site destination, and grant **separate site credentials**. Do not grant web-hosting permissions to every job just for Maven repository deploy.

## 11. Two Authentication Systems — Git and Maven Artifact Repository

### 11.1. Git SCM Authentication

With `developerConnection=scm:git:git@host:...`, the Git provider usually uses **native Git + SSH**.

Components:

- A private SSH key provisioned to the automation identity (not stored in POM/Git).
- SSH agent or Git/SSH client configured to use the right key.
- Host key trust managed securely; do not disable host key verification with an uncontrolled global flag.
- Account/service key granted **branch read/write and tag creation** per policy.
- CI runner has network access to the Git host without firewall/proxy blocking SSH.
- Git `user.name`/`user.email` matching the commit identity.

With HTTPS, the Git executable can use a credential helper/CI token with appropriate scopes. **Never embed tokens in `scm:git:https://user:token@host/...`** — the URL can leak through POMs, logs, Git config, and process lists.

**Important warning:** Maven `settings.xml` has `servers`, but **the Git executable provider does not necessarily pull credentials the same way as Maven Deploy Plugin**. Release Plugin 3.2.0+ has `serverId`/`project.scm.id` to look up SCM credentials in settings by provider; however, how credentials are actually used by the Git/SSH executable depends on provider and environment. Before production, verify the exact mechanism (native credential helper/SSH agent or Maven SCM authentication) rather than assuming any `<server>` entry lets Git push.

### 11.2. Maven Artifact Repository Authentication

The POM declared:

```xml
<distributionManagement>
    <repository>
        <id>release-artifacts</id>
        <url>https://repo.example.invalid/repository/releases/</url>
    </repository>
    <snapshotRepository>
        <id>snapshot-artifacts</id>
        <url>https://repo.example.invalid/repository/snapshots/</url>
    </snapshotRepository>
</distributionManagement>
```

`release-artifacts` and `snapshot-artifacts` are **server IDs**. For Maven Deploy Plugin, Maven settings credentials are matched by **id**, **not** by arbitrary hostname.

Example **`settings.xml` structure containing no secrets**:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <servers>
        <server>
            <id>release-artifacts</id>
            <username>ci-release-publisher</username>
        </server>
        <server>
            <id>snapshot-artifacts</id>
            <username>ci-snapshot-publisher</username>
        </server>
    </servers>
</settings>
```

This file **only illustrates ID mapping**, not a complete login configuration. For real repositories, CI must supply passwords/tokens securely via organizational mechanisms (encrypted settings, CI secret store, short-lived tokens, credential providers, etc.) and ensure secrets are not written to source or console.

### 11.3. Separating Credentials by Purpose

| Secret/Identity | Used Only In | Purpose |
| --- | --- | --- |
| Git SSH key/HTTPS credential | `release:prepare` and `perform` Git checkout | Fetch, commit/tag/push per permissions |
| Maven repository publisher token | Maven `settings.xml` for `deploy` | Upload JAR/POM to release repository |
| GPG/signing key | Release-signing execution if any | Sign artifacts/tags per policy |
| Site publishing credential | Site Plugin if `site-deploy` is enabled | Upload HTML docs |
| CI runner identity | Pipeline orchestration, artifact metadata | Link commit/tag, audit/approval |

Do not reuse the same full-privilege token across Git, repository manager, site host, and signing when policy allows separating permissions.

## 12. `project.scm.id` and SCM Credential Lookup in Release Plugin

An advanced case: Release Plugin supports the `serverId` parameter (since 3.2.0), user property `project.scm.id`, to select a `<server>` in Maven settings. If unset, the plugin has logic to infer a server ID from the SCM host/port.

**Conceptual** syntax example:

```bash
mvn -B -ntp -Dproject.scm.id=git-release-credentials release:prepare -DdryRun=true
```

This **does not create credentials automatically**. You still need a matching server ID in `settings.xml`, and you must verify how the SCM provider consumes credentials. With Git executable/SSH, many real systems rely on `ssh-agent` or a Git credential helper rather than assuming every provider reads passwords from Maven settings.

**Do not pass `-Dpassword=...` in logs or shell history.** If using HTTPS tokens, prefer native CI credential integration and limit lifetime/permissions. Never treat disabling security hooks/branch protections as a normal practice.

## 13. CI: Why Do Protected Branches/Tags Make `prepare` Fail?

A common Git server setup:

- `main` branch requires a Pull Request and 2 reviewers, blocking direct pushes even from developers.
- `v*` tags can only be created by a release bot or administrators.
- Commits require signatures or status checks before acceptance.
- Service accounts only get `contents:read` when CI runs on a PR.

`release:prepare` in its traditional strategy wants to **commit directly to the branch** and create a tag. When the branch disallows direct pushes, the plugin can fail at the SCM push step even though POM/tests are completely valid.

**Do not jump to "just missing username/password."** Check policies on the Git host. Appropriate approaches include:

1. Using an explicitly authorized and monitored **release bot** with predefined exceptions/policies rather than turning off repository-wide protection.
2. Switching to **PR-based version bumps**: a person or bot opens a PR updating release/next versions, and tags are applied after approvals; do not use default `release:prepare` if it conflicts with governance.
3. Using an organization-controlled **tag-driven release pipeline** that builds from an immutable tag and publishes artifacts after approval, instead of requiring the plugin to commit to the branch.
4. Separating version preparation from Git tag creation if policy demands independent signatures/approvals.
5. Testing all permissions on an authorized sandbox repository/branch first.

**Key takeaway:** The plugin is an automation tool, **not authorized to override Git permissions/hook policies**. If the organization prohibits direct pushes to `main`, design the release flow to respect that rule.

### Special CI Checkout Considerations

Most CI systems check out a PR/commit SHA into a **detached HEAD**, possibly with `depth=1` or without fetching tags. Meanwhile, Release Plugin needs a branch to push commits and determine tags/versions.

Preflight:

```bash
git status --porcelain
git branch --show-current
git remote -v
git fetch --tags
git tag -l v1.0.0
```

`git fetch --tags` reads the Git remote and updates local refs; run it only when the repo/runner is an authorized workspace. It **does not push** or create a remote release, though it may require authentication. Across Git hosts/CIs, creating non-detached checkouts and fetching full history differs; configure per platform.

**Never design a release inside an untrusted pull request that has deploy permissions.** A PR can edit POM/plugins, causing a job holding secrets to execute untrusted code.

## 14. Safe CI Scenario Across Two Permission Levels

### Job A — Verify / Dry-Run (No Publish Permission)

```text
Trigger: Pull Request or trusted branch
Credentials:
    - Git read-only
    - Maven dependency download permissions
Actions:
    - checkout commit
    - mvn -B -ntp clean verify
    - check POM/SCM config, reports
    - optional release:prepare -DdryRun=true on trusted branch
Outputs:
    - build/test reports
    - review comments, proposed versions/tags
Forbidden:
    - real release:prepare
    - real release:perform
    - git push/tag
    - remote artifact deploy
```

If `dryRun` still needs the Git provider to read a private repo, supply read-only credentials. Never grant production repository publisher tokens to this job.

### Job B — Release (After Approval)

```text
Trigger: Protected tag or release approval from trusted branch
Credentials:
    - Git identity authorized to create/push tags and (if prepare) branch commits
    - Artifact repository publisher token
    - Signing key if required by policy
Actions:
    - checkout full history / correct branch
    - verify clean tree, no duplicate version/tag
    - mvn release:prepare (if workflow uses Release Plugin prepare)
    - verify remote tag/SCM commits
    - mvn release:perform or approved publish-from-tag
    - verify artifact repository and consumer resolution
Outputs:
    - Git tag + commit SHA
    - Release artifact GAV/checksums
    - CI build id, audit trail, signer/approver
Forbidden:
    - modifying protected branch policy itself
    - publishing from an unreviewed PR
    - writing secrets into POM/logs
```

**This pseudo-workflow only describes steps and permissions**; it is not complete YAML for a specific CI provider. Do not copy/paste it into GitHub Actions/GitLab/Jenkins without checking corresponding rules, syntax, secrets, and checkout mechanisms.

### Avoid Write Permissions in Jobs Running Untrusted Code

Maven lifecycle/plugin executions can execute code during build/test. If a job runs source/POM from an unreviewed PR with a publisher token in the environment, secrets risk exposure. Separate jobs/agents and protect release secrets with environment approvals/branch restrictions/credential scoping.

## 15. Multi-Module Releases and Version Coordination

A Maven reactor:

```text
platform-parent/
├── pom.xml               # parent + aggregator
├── api/pom.xml
└── cli/pom.xml
```

If all modules share the same version, Release Plugin can be configured with `autoVersionSubmodules=true` to avoid entering each version individually. In Maven Release Plugin:

```xml
<configuration>
    <autoVersionSubmodules>true</autoVersionSubmodules>
    <tagNameFormat>v@{project.version}</tagNameFormat>
</configuration>
```

This is a **plugin configuration fragment** placed in the parent POM's Maven Release Plugin section, not a full POM file.

Notes:

- `release:prepare` typically runs at the reactor root/aggregator.
- Parent, child modules, and intra-reactor dependencies may need synchronized version updates.
- If BOMs, parent POMs, or `dependencyManagement` use different version policies, review generated release POMs before committing.
- For non-interactive releases with distinct module versions, Maven docs support properties like `project.rel.<groupId>:<artifactId>` and `project.dev.<groupId>:<artifactId>`; these usually require proper shell quoting.
- CI-friendly versions (`${revision}`, `${sha1}`, `${changelist}`) have dedicated rules; do not assume traditional release prepare and Flatten Plugin automatically work together in every POM. Test in a sandbox before switching a project to CI-friendly versions.
- `release:perform` checks out the entire tag, so every module and external parent/BOM/dependency must resolve in a **clean checkout**, without relying on artifacts existing only in a developer's local repository.

### Tag Naming and Immutability

If using `v1.0.0`, standardize clearly:

- Prefix/case/version format; avoid mixing `release-1.0.0` and `v1.0.0`.
- Tags are created once; never force-push once artifacts are published.
- Tags must point to the exact release commit/SHA and have an audit record.
- Protected tags, signed tags if required by policy.
- The release repository must forbid overwriting the same version.

A tag **is not an artifact**. Verify both the Git tag SHA and Maven artifact checksum/provenance to maintain release traceability.

## 16. Common Errors and How to Pinpoint the Source of Failure

| Symptom | Common Cause | Diagnosis/Fix |
| --- | --- | --- |
| `No SCM URL was provided` | Missing `developerConnection`, wrong SCM URL | Check `<scm>` in effective POM |
| `No such SCM provider` | URL missing `scm:git:` or unsupported provider | Check Maven SCM URL syntax/provider |
| `git clone` works but `release:prepare` cannot push | Read permission present but no branch/tag write | Check Git hosting permissions and branch/tag rules |
| `Permission denied (publickey)` | Wrong SSH key/agent/`known_hosts` or account lacks rights | Check SSH identity and host key trust |
| `Authentication failed` over HTTPS | Wrong/expired/under-scoped token, bad credential helper | Check CI secret mapping and token scope |
| `protected branch hook declined` | Git host blocks direct push | Design approved PR/release-bot workflow |
| `tag v1.0.0 already exists` | Version/tag already created | Do not delete blindly; audit existing tag/artifact/version |
| `Working copy has modifications` | Edited/uncommitted files, tracked generated files | `git status --porcelain`; review/commit or clean properly |
| `Cannot prepare ... SNAPSHOT dependency` | External SNAPSHOT dependency unresolved per policy | Choose a released/approved dependency version |
| `Git author identity unknown` | Missing `user.name`/`user.email` | Configure appropriate CI release bot identity |
| `release:prepare` passes locally, CI perform fails checkout | Tag local-only/unpushed, wrong remote/auth, shallow fetch | Check remote tag with `git ls-remote` |
| `release:perform` fails though prepare passed | Missing repository deploy credentials or clean checkout fails resolution | Check deploy server ID, forked Maven logs, dependencies |
| `401 Unauthorized` on deploy | Wrong/expired credentials in settings | Match `distributionManagement.repository.id` with `settings.servers` |
| `403 Forbidden` on deploy | Account lacks publish permission or repository policy forbids | Check ACL/version immutability |
| `release:perform` uses wrong Maven/JDK | Forked invocation has different environment | Pin toolchain/Maven Wrapper, inspect runtime logs |
| `release:perform` runs `site-deploy` unexpectedly | POM has site distribution and default goals | Declare explicit `<goals>deploy</goals>` if not publishing site |
| `release:rollback` does not delete remote tag | Rollback limitations and remote state | Audit state, follow approved remediation rather than assuming full revert |
| `mvn deploy` publishes SNAPSHOT instead of release | Run from next-development working tree instead of tag checkout | Use perform/tag checkout and verify `project.version` |
| `release.properties` unexpectedly in `git status` | Temp file not ignored, or tracked | Adjust `.gitignore` appropriately; never commit secrets |
| Git remote URL leaks token in logs | Token embedded in URL | Rotate/revoke token and switch to credential helper |
| CI runs PR with publisher secret | Secret scope does not isolate trust boundary | Restrict to trusted branches/environments and access controls |

### Debug Commands That Do Not Modify the Git Remote

```bash
mvn help:effective-pom
mvn -B -ntp clean verify
git status --porcelain
git branch --show-current
git remote -v
git ls-remote --tags origin
```

`git ls-remote` queries the remote without pushing. `mvn help:effective-pom` shows the SCM URL, plugin versions, and `distributionManagement`. Before sharing logs, **redact internal repository hostnames, URLs containing tokens, and secret environment values**.

When you need to inspect goal targets and parameters:

```bash
mvn -B -ntp release:help -Ddetail=true -Dgoal=prepare
mvn -B -ntp release:help -Ddetail=true -Dgoal=perform
```

Do not debug with a real `mvn -X release:prepare` on a protected branch without approval; that goal **can create Git commits/tags** even if you only wanted logs. With safe permissions, use `-DdryRun=true` first.

## 17. Error Recovery: Rollback Is Not a System-Wide "Undo" Button

### 17.1. Failure Before Commit/Tag

If `prepare` fails early on a dirty working tree or missing SCM URL, the remote likely has no changes. Inspect logs and `git status`. Fix the configuration and dry-run again after review.

### 17.2. Failure After Release Commit/Tag But Before Next-Dev Commit

The remote may have received partial commits or the tag. Before taking any other action:

```bash
git status --porcelain
git log -n 5 --oneline
git tag -l v1.0.0
git ls-remote --tags origin refs/tags/v1.0.0
```

Do not blindly rerun prepare, and do not force-push/delete the remote tag without knowing who may rely on it. `release:rollback` can revert some changes from prepare, but **does not guarantee deleting uploaded artifacts or undoing all remote side effects**; formal recovery requires specific review of plugin/provider state.

### 17.3. Failure After Artifact Upload

A published release JAR/POM may already be cached by mirrors/CDNs/consumers. Do not treat "deleting the Git tag" as rolling back an artifact. With an immutable release repository, you typically need to **publish a new fix version** or perform repository-administrator-approved recovery, rather than overwriting `1.0.0` with different bytes.

### 17.4. Role of `release:clean`

`release:clean` removes temporary release-related files in the working copy; it **does not automatically delete/undo Git tags, commits, or remote Maven repository uploads**. Do not confuse it with the Maven `clean` lifecycle (which deletes `target`) or with `release:rollback`.

## 18. Comprehensive Permissions Checklist Before a Production Release

- [ ] Project builds with `mvn clean verify` using policy-approved JDK/Maven.
- [ ] Working tree/index is clean with no unexpected tracked generated files.
- [ ] Source commit/branch is correct; no unhandled detached HEAD.
- [ ] Remote `origin` and `scm.developerConnection` point to **the same approved repository**.
- [ ] `<scm>` has a valid `scm:git:` provider prefix.
- [ ] `connection` read path and `developerConnection` write path are clear.
- [ ] Git identity/SSH agent/credential helper provided via CI secrets, not in the POM.
- [ ] CI bot has read, push branch commit, and create/push protected tag permissions per policy.
- [ ] Branch protection, tag protection, and required approvals verified.
- [ ] Tag/version does not already exist in Git or the release repository.
- [ ] `releaseVersion`, `developmentVersion`, `tagNameFormat` are consistent.
- [ ] Release Plugin version is pinned; `release:help` checked on the exact plugin.
- [ ] `release:prepare -DdryRun=true` tested in an appropriate environment before first release.
- [ ] Preparation goals/tests actually run, no unapproved `-DskipTests`.
- [ ] `distributionManagement.repository.id` matches the Maven `settings.xml` server ID.
- [ ] Release repository token has least-privilege upload rights and SNAPSHOT credentials are not used to publish releases.
- [ ] If site/other goals are used, separate permissions are granted and reviewed.
- [ ] `release:perform` checks out a tag fetchable from remote; does not rely on local-only tags.
- [ ] Toolchain and Maven profiles in the forked checkout match requirements.
- [ ] CI grants secrets only to trusted release jobs; arbitrary PRs cannot run code with secrets.
- [ ] Concrete fail/retry/rollback plan exists; no force-pushing or deleting releases arbitrarily.
- [ ] After prepare, Git commit/tag and tagged POM version are verified.
- [ ] After perform, Maven artifact GAV/POM/checksums/consumer resolution are verified.
- [ ] Release has an audit record: Git SHA, tag, CI run, approver, package versions, signatures if required.

**Key takeaway:** Release Plugin handles **the workflow**, while the Git server and artifact repository **enforce permissions**. A valid release must both record tags/commits per SCM policy and publish the exact artifacts from the tag to the target repository, not merely show `BUILD SUCCESS`.

## 19. Self-Check Questions

**Question 1.** Does a successful `mvn clean verify` prove `release:prepare` will push to Git successfully?

**Answer:** No. Regular builds do not need branch/tag write access; prepare has SCM side effects and is subject to branch/tag policies.

**Question 2.** How do `scm.connection` and `scm.developerConnection` differ?

**Answer:** `connection` is the SCM URL for accessing source (usually read). `developerConnection` must work for developer/release operations, especially commit/tag; it cannot be just a web URL.

**Question 3.** Is `<url>https://git.example.invalid/team/repo</url>` inside `scm` enough for Maven to know to use the Git provider?

**Answer:** No. Release Plugin needs an SCM URL in `scm:git:...` format in `developerConnection`; `scm.url` is mainly for display.

**Question 4.** Does the Release Plugin generate Git credentials automatically from `pom.xml`?

**Answer:** No. Credentials/identity and remote permissions must be provisioned separately through appropriate SSH/Git/Maven SCM mechanisms.

**Question 5.** Why can `git clone` succeed yet fail with `protected branch hook declined`?

**Answer:** Clone requires read access, whereas direct push/tag is governed by branch/tag protections and write authorization.

**Question 6.** How do `release:prepare` and `release:perform` differ?

**Answer:** Prepare handles versions/SCM commits/tags; perform checks out the tag and builds/publishes Maven artifacts. They have different permission requirements.

**Question 7.** What should you do if `release:perform` is missing `release.properties` on a new CI runner?

**Answer:** Pass the release descriptor from the prepare job or supply SCM URL/tag via goal parameters and verify the exact release commit. Never assume local files from an earlier job are present.

**Question 8.** Artifact deploy hits 401. Is editing `<scm><developerConnection>` the right fix?

**Answer:** Usually no. Check `distributionManagement.repository.id` against `settings.xml` and Maven artifact repository tokens/ACLs.

**Question 9.** Does Git tag `v1.0.0` mean release `1.0.0` was uploaded to the Maven repository?

**Answer:** No. A tag is an SCM reference; you must verify `release:perform`/`deploy` and the artifact repository.

**Question 10.** Can `release:prepare -DdryRun=true` reliably verify Git push permissions?

**Answer:** No. Dry-run simulates SCM changes and checks POM/versions; branch/tag permissions are verified only by policy or an authorized operation.

**Question 11.** When the main branch forbids direct pushes, should you turn off protection so the plugin can run?

**Answer:** No. Design an approved release bot exception or a governance-compliant PR/tag-driven workflow.

**Question 12.** Does `release:rollback` automatically delete published Maven artifact `1.0.0` and revoke tags on all mirrors?

**Answer:** It cannot be assumed to do so by default. Rollback has limits; audit Git/repository state and follow release/repository policy.

## 20. Conclusion and Official Documentation

**SCM configuration for releases has two layers:** (1) the POM describes the Git source/release destination via `<scm>`, especially `developerConnection`; (2) the Git server/CI actually grants **identity and commit/push/tag permissions**. Publishing artifacts requires **a third layer**, `distributionManagement` and repository publisher credentials via `settings.xml`. `release:prepare` handles versions, Git commits, and tags; `release:perform` checks out the tag and runs Maven deploy. Do not merge them into a single permission, put secrets in the POM, or assume a release succeeded until **both the Git tag and the artifact repository** have been verified.

### References

- [Apache Maven Release Plugin 3.3.1 — Usage](https://maven.apache.org/maven-release/maven-release-plugin/usage.html)
- [Apache Maven Release Plugin — Prepare a Release](https://maven.apache.org/maven-release/maven-release-plugin/usage/prepare-release.html)
- [Apache Maven Release Plugin — Perform a Release](https://maven.apache.org/maven-release/maven-release-plugin/usage/perform-release.html)
- [Apache Maven Release Plugin — Non-interactive Release](https://maven.apache.org/maven-release/maven-release-plugin/usage/non-interactive-release.html)
- [Apache Maven Release Plugin — release:prepare Parameters](https://maven.apache.org/maven-release/maven-release-plugin/prepare-mojo.html)
- [Apache Maven Release Plugin — release:perform Parameters](https://maven.apache.org/maven-release/maven-release-plugin/perform-mojo.html)
- [Apache Maven — SCM URLs](https://maven.apache.org/pom-scm-urls.html)
- [Apache Maven — Release Guide](https://maven.apache.org/guides/mini/guide-releasing.html)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven Deploy Plugin — Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html)

*Java/POM examples are written for JDK 17 and Maven Release Plugin 3.3.1. The `example.invalid` addresses and settings accounts are non-functional examples; this lesson performs no actual Git commit/tag/push or artifact deployment. When applying to a real repository, verify the plugin version, SCM provider, branch/tag protection, secrets, and repository permissions of that specific environment.*
