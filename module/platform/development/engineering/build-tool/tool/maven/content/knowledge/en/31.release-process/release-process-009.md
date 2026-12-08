# Handling Failed Releases or Re-Releasing with a New Version in Maven

## 1. Problem Statement: At Which Step Did the Release Fail?

You are releasing a Java library:

```text
com.example.training:release-recovery-lab:1.4.0
```

Maven already created the Git tag `release-recovery-lab-1.4.0`, yet `release:perform` failed during upload. One colleague suggests "re-running the release from scratch," another suggests "rolling back," and a third wants to change the version to `1.4.1`. Which option is right?

**You cannot decide based solely on the `BUILD FAILURE` line.** You must determine three independent layers of state:

1. **SCM/Git:** Were the release commit and tag created/pushed? Which commit does the tag point to? Has it already been referenced downstream?
2. **Build:** Did tests/packaging of the release version run? Did `release:perform` check out the tag into `target/checkout`?
3. **Artifact repository:** Was nothing uploaded, partially uploaded, currently in staging, or already published? Were some modules published before the job failed?

A failing Maven command **does not mean all side effects were undone**. Release Plugin **does not provide an atomic transaction spanning Git, CI, staging, Maven Central, and production deployments**. Once a release version has appeared publicly, the fix is typically to **ship the fix in a new version** rather than replacing artifacts at the same coordinates.

This lesson uses **Apache Maven Release Plugin 3.3.1**, Maven **3.9.x**, Java **17+**, Git, and a complete JUnit 5 example. The focus is practical failure handling across `release:prepare`, `release:perform`, `release:rollback`, `release:clean`, `-Dresume`, and the workflow for releasing a replacement version.

### After This Lesson, You Will Be Able To

- Explain the phases of Maven Release Plugin and the files/commits/tags created.
- Distinguish resume, retry, rollback, clean, and starting a new attempt.
- Investigate failures before tagging, after tagging, during perform, or in staging/public repositories.
- Understand why Git tags, Maven GAVs, and artifact bytes must remain immutable.
- Choose a new version when an old artifact is already published, even if the first release had a bug.
- Inspect state via Git, `release.properties`, build logs, and repository portals.
- Compile/test a real Java 17 project with Maven 3.9/JUnit 5.
- Run a safe dry-run before touching SCM.
- Control CI retries, multi-module builds, credentials, signatures, and approvals.
- Avoid tag/commit deletion or redeploy commands that make releases hard to audit.

## 2. Maven Release Plugin: `prepare` and `perform` Are Two Different Stages

### 2.1. `release:prepare`

Maven Release Plugin prepares the release version and SCM source. Starting from:

```xml
<version>1.4.0-SNAPSHOT</version>
```

typical workflow:

```text
Working copy version 1.4.0-SNAPSHOT
   |
   v
Check Git clean, project/dependency SNAPSHOTs
   |
   v
Change POM to release version 1.4.0
   |
   v
Run preparation goals (default clean verify)
   |
   v
Commit release-version POM
   |
   v
Create Git tag release-recovery-lab-1.4.0
   |
   v
Switch development POM to 1.4.1-SNAPSHOT
   |
   v
Commit development-version POM
```

The sequence covers updating SCM metadata, running goals, committing, tagging, and bumping the development version. **Any step can fail**, so when `prepare` stops mid-way, Git may already hold one or more commits/tags. Never conclude the tag is absent solely from `BUILD FAILURE`.

`release:prepare` is not responsible for uploading the release JAR to Maven Central. Existing Git tag `1.4.0` only proves source was marked, **not that the artifact was published**.

### 2.2. `release:perform`

`release:perform` typically:
1. Reads release descriptor `release.properties` for SCM connection/tag.
2. Checks out source **from the Git tag**, defaulting to `target/checkout`.
3. Forks a Maven process and runs perform goals.
4. For production releases, goals are usually `deploy`, or `deploy site-deploy` if website deployment is configured.
5. Uploads, stages, or publishes through the corresponding repository.

**Common confusion:** after `prepare`, the development branch has advanced to `1.4.1-SNAPSHOT`; `perform` still builds `1.4.0` source from the **tag**, not newer changes on `main`. Fixing a bug on `main` and merely rerunning `perform` **will not put the bug fix into the tagged release**.

### 2.3. `release:rollback` and `release:clean`

| Goal | Purpose | Limitations |
| --- | --- | --- |
| `release:prepare` | Prepares POM, SCM commits/tag, next development version | Does not prove artifact was deployed |
| `release:perform` | Checks out tagged source and builds/deploys | Does not roll back remote automatically on mid-upload failure |
| `release:rollback` | Restores POM/SCM changes from prepare based on descriptor/backups | Does not remove published artifacts |
| `release:clean` | Deletes descriptor and POM backups in working copy | Does not revert Git tags/commits or Maven repository state |
| `release:update-versions` | Updates POM versions | Does not turn a published release into a new version |

Rollback documentation for version 3.3.1 notes that it can delete tags/branches created by prepare (available since 3.0.0-M1) **when the SCM provider and permissions allow**. On Git with protected tags, code reviews, and server hooks, that step may fail. **Never use rollback as a way to delete an already published release.**

### 2.4. Traces to Preserve

A `prepare` run may create the following artifacts:
- `release.properties`: release descriptor holding parameters/phase status for resume or perform.
- `pom.xml.releaseBackup` in the root and POM modules.
- `pom.xml.tag`, `pom.xml.next`, or draft files during dry-run.
- Git commits for the release-version POM and next-development-version POM.
- Local Git tag, and potentially a remote Git tag.
- Test logs, CI job ID, and source SHA.
- `target/checkout` during perform.

**Do not manually delete or commit release state files before classifying the failure.** Backup/descriptor data may be required for rollback. If `release:clean` already deleted them, rollback lacks the information needed to work normally.

## 3. Decision Matrix Before Recovery

| Actual State | What to Do | What to Avoid |
| --- | --- | --- |
| No commit/tag yet, nothing published | Fix root cause and rerun `prepare` properly | Deleting source without inspecting |
| Prepare stopped mid-way, descriptor intact | Check phases, consider `resume` or `rollback` | Running `-Dresume=false` as a reset button |
| Prepare complete, tag valid, nothing published | Fix environment and run `perform` from tag | Re-preparing and colliding with the tag |
| Perform failed due to toolchain/network, no upload | Fix environment and retry `perform` from same tag | Editing tagged source inside checkout |
| Perform failed during upload, staging unpublished | Check deployment ID, drop/retry per policy | Blindly retrying against repository |
| Artifact already published yet contains a bug | Fix and release a **new version** | Overwriting the same GAV |
| Multi-module published only some artifacts | Inventory every module/GAV; plan new release as needed | Treating the whole release as "non-existent" |
| Tag is signed/protected or consumed | Preserve history, new version | Force-moving the tag |
| `release.properties`/backups already deleted | Investigate via Git/repository records, dedicated recovery workflow | Promising rollback will work |
| Repository state cannot be verified | Halt side-effecting operations, ask repository owner | Assuming nothing was published |

**GAV** stands for `groupId:artifactId:version`; an artifact also has extension/classifiers (JAR, POM, sources, Javadoc, signatures). For multi-module releases, inspect **every GAV**, not just one JAR file.

## 4. Read-Only Inspection Runbook Before Invoking Any Side-Effecting Goal

### 4.1. Git and Maven Runtime

From the exact project root:

```bash
mvn -version
git status --short
git branch --show-current
git log -n 8 --oneline --decorate
git remote -v
```

These tell you:
- Actual Maven/JDK running.
- Whether the working tree has uncommitted changes.
- Branch and commits created by Release Plugin.
- Which remote Git repository is referenced.

**Do not** start with `git reset --hard`, `git clean -fd`, `git push --force`, `git tag -d`, or deleting `release.properties`. Those commands destroy data or evidence, rather than providing read-only diagnostics.

### 4.2. Local and Remote Tags

For tag `release-recovery-lab-1.4.0`:

```bash
git tag --list "release-recovery-lab-1.4.0"
git ls-remote --tags origin "refs/tags/release-recovery-lab-1.4.0"
git show --no-patch --decorate release-recovery-lab-1.4.0
git show release-recovery-lab-1.4.0:pom.xml
```

The last two `git show` commands only work if the tag exists locally. Not seeing the tag locally **does not mean** the remote tag does not exist. If `ls-remote` fails due to permissions/network, record the status as **unverified**, not "tag free."

Annotated Git tags have distinct tag-object SHAs and commit SHAs. Verify the actual tagged source commit rather than confusing the object hashes. Check the POM **at the tag commit** for version `1.4.0`, instead of only opening the development POM already bumped to `1.4.1-SNAPSHOT`.

### 4.3. `release.properties` and Repository State

If descriptor and backups remain in the working copy, keep them untouched until a resume/rollback decision is made. Never post these files to public issues unreviewed, as SCM URLs and release metadata can be sensitive.

In the repository/portal, check:
- coordinates `com.example.training:release-recovery-lab:1.4.0`;
- staging deployment state (`open`, `validated`, `published`, `dropped`);
- checksums/signatures if present;
- which POM/JAR/sources/Javadoc/classifiers exist;
- upload history, HTTP responses, CI job, and timestamps;
- whether the version is already accessible to consumers.

**A file in `target/` does not prove the remote received the artifact.** Conversely, an upload timeout does not prove the server failed to receive the file.

## 5. Sample Java 17/JUnit 5 Project: Runnable Build, Sandbox-Only Release

This lab avoids production side effects:
- Java project runs via `mvn clean verify`.
- Maven Release Plugin 3.3.1 is pinned.
- `perform` is configured to run **`verify` instead of `deploy`** solely to test tagged source.
- `<scm>` contains `git.example.invalid` clearly marked as a **placeholder**, not a real repository; before running a real `prepare`, replace it with an authorized Git sandbox having commit/tag/push rights.

### 5.1. Directory Structure

```text
release-recovery-lab/
├── pom.xml
├── .gitignore
└── src/
    ├── main/java/com/example/releaselab/ReleaseCheck.java
    └── test/java/com/example/releaselab/ReleaseCheckTest.java
```

### 5.2. Complete `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.training</groupId>
    <artifactId>release-recovery-lab</artifactId>
    <version>1.4.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <name>Release Recovery Lab</name>
    <description>Safe release recovery tutorial for Maven 3</description>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <!-- Placeholder: replace with a real authorized Git SANDBOX. -->
    <scm>
        <connection>scm:git:https://git.example.invalid/training/release-recovery-lab.git</connection>
        <developerConnection>scm:git:https://git.example.invalid/training/release-recovery-lab.git</developerConnection>
        <tag>HEAD</tag>
    </scm>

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
                <artifactId>maven-release-plugin</artifactId>
                <version>3.3.1</version>
                <configuration>
                    <tagNameFormat>@{project.artifactId}-@{project.version}</tagNameFormat>
                    <preparationGoals>clean verify</preparationGoals>
                    <!-- Tutorial mode: never publish artifacts. -->
                    <goals>verify</goals>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

**Configuration analysis:**
- `version=1.4.0-SNAPSHOT` is the initial development state.
- `scm` is the Git source used to create tags; the `.invalid` URL does not work, forcing the learner to set up a verified Git sandbox before executing a release.
- `<tag>HEAD</tag>` is the SCM value in the development POM; Release Plugin sets the tag during prepare.
- `tagNameFormat` uses the special syntax `@{project.artifactId}`, not Maven `${...}` property interpolation. Expected tag is `release-recovery-lab-1.4.0`.
- `preparationGoals=clean verify` is pinned, matching plugin 3.3.1's default: running tests **before** committing/tagging the release.
- `goals=verify` means `release:perform` tests checking out/building from the tag **without deploying**. In production, the release owner must switch to `deploy` or approved release goals, and configure repository and credentials.
- Compiler Plugin 3.13.0 with Java release 17 requires a compatible JDK; Surefire 3.5.2 supports JUnit Jupiter.
- The project needs no Spring Boot, database, HTTP, Docker, or license server to run the sample code.
- No `distributionManagement` because this is a sandbox tutorial; production must configure a dedicated deploy destination.

**Important:** This POM is **immediately runnable for Java build/test**. Real release commands are not runnable until you set up a Git sandbox remote/SCM and a clean working tree. Do not treat the placeholder URL in the example as an existing Git host.

### 5.3. `src/main/java/com/example/releaselab/ReleaseCheck.java`

```java
package com.example.releaselab;

/**
 * A deterministic runtime smoke-test for Maven release training.
 */
public final class ReleaseCheck {

    private ReleaseCheck() {
    }

    public static String result(int input) {
        return "release-ready=" + (input * 2);
    }

    public static void main(String[] args) {
        System.out.println(result(21));
    }
}
```

Output does not depend on network, locale, timezone, or external configs. `ReleaseCheck.result(21)` returns `"release-ready=42"`.

### 5.4. `src/test/java/com/example/releaselab/ReleaseCheckTest.java`

```java
package com.example.releaselab;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

final class ReleaseCheckTest {

    @Test
    void doublesPositiveInput() {
        assertEquals("release-ready=42", ReleaseCheck.result(21));
    }

    @Test
    void handlesZero() {
        assertEquals("release-ready=0", ReleaseCheck.result(0));
    }
}
```

Two tests verify the code. If either fails, `prepare` will not complete by default because `preparationGoals` runs `verify`.

### 5.5. `.gitignore`

```gitignore
target/
release.properties
pom.xml.releaseBackup
pom.xml.tag
pom.xml.next
pom.xml.backup
*.releaseBackup
```

This enforces the policy **not to commit temporary release state** into Git. That **does not permit deleting them from the working copy** when needed for resume/rollback. Actual files vary by plugin version and multi-module structure.

### 5.6. Build/Test Check and Stdout

From the `release-recovery-lab` root:

```bash
mvn -version
mvn -B -ntp clean verify
java -cp target/classes com.example.releaselab.ReleaseCheck
```

With Maven 3.9.x, JDK 17+, and downloadable dependencies, expect:

```text
Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

This is a **Maven log summary**, not line-by-line verbatim stdout. Meanwhile, the **exact stdout of the Java program** is:

```text
release-ready=42
```

Do not run `java -jar target/release-recovery-lab-1.4.0-SNAPSHOT.jar` expecting main to run: the POM does not configure manifest `Main-Class`. `java -cp` is the explicit way to run it here.

## 6. Dry-Run and Sandbox Release: Distinguishing Trial Runs from Real Actions

### 6.1. Preconditions Before `release:prepare`

A real prepare requires:
- Git repository with committed source/POM and clean working tree.
- `<scm>` containing **real** Git `connection`/`developerConnection` pointing to an authorized sandbox.
- Remote, branch, and commit/tag/push permissions per policy.
- Tag `release-recovery-lab-1.4.0` **does not yet exist** on the remote.
- Compatible Maven 3.9.x/JDK 17+.
- No disallowed SNAPSHOT dependencies; Maven `clean verify` PASSes.
- Version `1.4.0` not yet published in the target release repository.
- Release owner and CI concurrency lock established.

**Never use a production repo for your first test.** A real `prepare` can create and push commits/tags before encountering an error.

### 6.2. Dry-Run Without Committing/Tagging SCM

With a properly configured Git sandbox:

```bash
mvn -B org.apache.maven.plugins:maven-release-plugin:3.3.1:prepare -DdryRun=true -DreleaseVersion=1.4.0 -DdevelopmentVersion=1.4.1-SNAPSHOT -Dtag=release-recovery-lab-1.4.0
```

Per plugin 3.3.1 docs, `dryRun=true` does not check in/tag or modify the Git checkout like a real release, yet can **create draft POMs alongside originals**, check versioning, and run verification goals. Thus the command is not completely side-effect-free on the filesystem.

Observe:
- Planned release version is `1.4.0`.
- Planned tag name is `release-recovery-lab-1.4.0`.
- Next development version is `1.4.1-SNAPSHOT`.
- Preparation verification runs as configured.
- No new Git commits/tags from dry-run.
- Clean temporary files only after confirming which attempt they belong to.

To clean only a dry-run's state when **no real attempt needs rolling back**:

```bash
mvn org.apache.maven.plugins:maven-release-plugin:3.3.1:clean
```

Caution: `clean` deletes descriptor/backups. **Never run it on a working copy that might still need rollback.**

### 6.3. Real Prepare (Sandbox Only, Approved)

```bash
mvn -B org.apache.maven.plugins:maven-release-plugin:3.3.1:prepare -DreleaseVersion=1.4.0 -DdevelopmentVersion=1.4.1-SNAPSHOT -Dtag=release-recovery-lab-1.4.0
```

Maven Release Plugin has `pushChanges=true` by default on distributed SCMs like Git. Therefore the command can **commit/push to Git and create a tag**. It is not a read-only trial. Upon success, verify remote Git tag/version, `release.properties`, and development branch. Never infer "release published" just because prepare succeeded.

### 6.4. Safe Perform for the Lab

The sample POM sets `goals=verify`, so after sandbox prepare succeeds and the descriptor remains:

```bash
mvn -B org.apache.maven.plugins:maven-release-plugin:3.3.1:perform -Dgoals=verify
```

This checks out the Git tag and builds/tests/packages from the tag **without uploading artifacts**. It is a production-like verification of the tagged source, **not a real publish step**. Production release `perform` typically uses `deploy` and requires repository/credentials.

## 7. Failing Before Commit/Tag: Handling by Root Cause

### 7.1. Dirty Git Working Tree

When prepare reports uncommitted changes:
1. Run `git status --short`.
2. Classify changes to keep, build files, or release files from a prior attempt.
3. Commit reviewed changes or stash intentionally on the right branch.
4. Do not run `git reset --hard` discarding unknown changes.
5. If SCM-writing phases were never entered, fix and re-run prepare.

Do not run `rollback` merely upon seeing `BUILD FAILURE`: the plugin may not have created any descriptor/backups to roll back.

### 7.2. Blocked by SNAPSHOT Dependency

Release Plugin checks SNAPSHOT dependencies and generally requires resolving them before release. For example, a module uses `com.example:common-api:2.0-SNAPSHOT`. Proper changes:
- pick a published and tested release version of `common-api`;
- update POM/BOM/`dependencyManagement` accurately;
- run `mvn clean verify` on the source with the release dependency;
- commit and rerun prepare.

Do not casually enable `ignoreSnapshots` or `autoResolveSnapshots` to skip versioning decisions, as mutable SNAPSHOTs undermine release reproducibility. If policy allows an exception, document it and verify provenance.

### 7.3. Test Failure in `preparationGoals`

Because `preparationGoals=clean verify`, a JUnit failure halts prepare. In the sample project, you can **simulate a build failure without releasing** by temporarily changing the assertion:

```java
assertEquals("release-ready=41", ReleaseCheck.result(21));
```

and running:

```bash
mvn test
```

Actual output is `release-ready=42`, so the assertion fails. Then restore:

```java
assertEquals("release-ready=42", ReleaseCheck.result(21));
```

and run `mvn clean verify` to PASS.

**To test a real prepare failure in the Git sandbox**, the test failure must exist in a **committed commit**; if you edit the file without committing, prepare fails on `dirty working copy` before running tests. Never commit broken code to a protected production branch just for a demo.

### 7.4. Plugin or SCM Bootstrap Failure

Errors like `PluginResolutionException`, missing parent POM, Git executable not found, network/TLS, or JDK mismatch can occur before any tag exists. Capture the real error, Maven/JDK/settings, remote, token scope, and fix at the right layer. Never bump release versions or delete tags to work around an undownloadable Maven plugin.

## 8. Prepare Fails Mid-Way: Resume, Rollback, Clean, or Start Again?

### 8.1. Resume When Descriptor Matches the Same Attempt

`release:prepare` defaults to `resume=true`. When a run stops mid-way through its phase sequence, it can continue based on `release.properties`.

```bash
mvn org.apache.maven.plugins:maven-release-plugin:3.3.1:prepare
```

Resume only if:
- the descriptor truly belongs to the same release/version/attempt;
- Git branch and tag have been checked;
- source/working copy did not change unexpectedly;
- the error was resolved without needing to alter tagged source;
- no concurrent release job is running;
- no conflicting artifact/repository publication occurred.

`resume` is not "undo and redo." It continues according to the state saved by the plugin, which may no longer reflect reality if someone modified Git or the repository out-of-band.

### 8.2. Rolling Back an Unpublished Attempt

If preparation halted mid-way and you decide to **cancel the attempt**, while backups/descriptor still exist:

```bash
mvn org.apache.maven.plugins:maven-release-plugin:3.3.1:rollback
```

Per docs, the plugin attempts to restore pre-prepare POMs in the working copy and SCM if the release was committed; newer versions support removing created branches/tags. However:
- rollback can be blocked by Git protected tags or permissions;
- specific SCM providers may have distinct behavior;
- rollback never recalls a Maven Central artifact;
- others may have already fetched or referenced the tag;
- rollback is a side-effecting action requiring owner/approval on shared SCMs.

**Never use rollback post-publish to try changing bytes under the same GAV.** Once a tag or artifact is public, prefer preserving history and issuing a new version.

### 8.3. Clean Only Deletes Recovery Data

```bash
mvn org.apache.maven.plugins:maven-release-plugin:3.3.1:clean
```

Per docs, this deletes `release.properties` and POM backups **without reverting SCM changes**. If you run clean first and then want to roll back, the plugin usually lacks the state needed for automatic recovery.

### 8.4. `-Dresume=false` Is Not a Reset Button

```bash
mvn org.apache.maven.plugins:maven-release-plugin:3.3.1:prepare -Dresume=false
```

requests starting a fresh prepare attempt, **without guaranteeing old tags vanish or commits are reverted**. If tag `release-recovery-lab-1.4.0` already exists on the remote or the development branch is already at `1.4.1-SNAPSHOT`, the new run can fail with tag conflicts or wrong release versions. Reconcile the previous attempt's state intentionally before using it.

**Rules of thumb:**
- Same attempt and descriptor intact → consider `resume`.
- Want to cancel an unpublished prepare → consider `rollback`.
- Clean metadata only after a decision is finalized → `clean`.
- Want a brand-new attempt → resolve old state first, not just `resume=false`.

## 9. Tag Already Exists: Do Not Delete or Retag Reflexively

`git tag --list` and `git ls-remote --tags origin` must be checked separately. An "already exists" tag can result from:
- Prepare created a local tag, then push failed.
- Remote tag was pushed, while the next-development commit was not yet created.
- Another CI job already published the release.
- Tag belongs to an earlier attempt with a colliding name.
- Tag is signed/protected or already used by consumers.

If the tag points to the right source version and nothing is published yet, you may **not need to prepare again**: recover `perform` from the valid tag. If the tag is already public, keep it immutable. **Never** run `git tag -f`, `git push --force`, or delete/recreate a remote tag just to change the source SHA.

Signed tags use a tag-object SHA distinct from the commit SHA. When auditing, record the commit SHA the tag points to, the POM version at the tag, artifact checksums/signatures, and the CI job. Identical version names **do not prove** identical artifact bytes.

## 10. Prepare Completed Yet Perform Failed

### 10.1. SCM Checkout from Tag Fails

Symptoms:
- `release:perform` cannot check out `target/checkout`;
- wrong repository URL/auth/SSH keys;
- Git remote tag not visible;
- new CI runner lacks `release.properties`;
- proxy/network/branch permissions block SCM.

Investigation:
1. Check the remote tag with read-only Git.
2. Inspect `release.properties` and POM SCM URL (without leaking tokens).
3. Verify Maven 3.9.x, Release Plugin 3.3.1, Git executable, and credentials.
4. Fix connection/permissions on the proper sandbox/production repo.
5. Rerun perform **if the release tag is valid and repository upload state is safe**.

Never edit source inside `target/checkout` and assume the Git tag was updated. That folder is a temporary SCM build workspace.

### 10.2. Perform Checks Out Successfully Yet Tests Fail

When perform builds from the Git tag, distinguish:
- **Environment error:** different JDK, missing settings/mirror, external test service down, wrong toolchain. Fix environment and retry from the same tag when safe.
- **Error in tagged source:** code bug, broken test, or incompatible dependency version. Fix on a reviewed branch and **release a new tag/version** if the release/tag is already public or protected.
- **Flaky test:** gather evidence and fix determinism; never bypass testing with `-DskipTests` to ship when release validation is untrustworthy.

`mvn clean verify` on the development branch the next day may PASS, yet `perform` still pulls yesterday's tag code. Compare **the exact commit SHA** to draw valid conclusions.

### 10.3. Testing Perform with `goals=verify`

The lab POM specifies:

```xml
<goals>verify</goals>
```

You can invoke explicitly:

```bash
mvn -B org.apache.maven.plugins:maven-release-plugin:3.3.1:perform -Dgoals=verify
```

If the tagged source checks out properly and tests PASS, this proves **building from the tag** works, though **no artifact is published**. Never call this a successful production release.

### 10.4. Deploy Fails with 401/403/409/Timeout

Do not guess:
- **401:** missing/wrong credentials or expired token.
- **403:** insufficient permissions, repository policy/allowlist, or protected deployment.
- **409:** version/GAV already exists, repository rejects overwrites, or staging conflict.
- **Timeout/5xx:** the server may have received part or all of the files before the CLI lost connection.

**Checklist to verify before retrying:**
1. Does the remote already hold `G:A:V`?
2. Are JAR/POM/sources/Javadoc/checksums/signatures complete?
3. Is this a snapshot, unpublished staging, private release, or public Maven Central?
4. What is the staging deployment ID and state (`open`/`validated`/`published`/`dropped`)?
5. Is another CI job releasing the same version?
6. Can consumers already download that version?
7. Which tag/commit do the artifact bytes correspond to?
8. Does the repository owner permit replaying the same version?

Only when you confirm **no conflicting artifact was published** and staging policy permits should you consider retrying from **the same tag**. If the repository already accepted a release GAV and bytes must change, use a **new version**.

## 11. Why Must an Already Published Artifact Get a New Version?

### 11.1. Maven Central Is Immutable

Sonatype Central stipulates that published release components **cannot be edited, deleted, or updated**. If `1.4.0` has a bug, the right fix is publishing `1.4.1` (or the next policy-compliant version) and instructing consumers to upgrade.

Technical reason: Maven Resolver and build tools cache release artifacts by GAV. If `1.4.0` suddenly gets new bytes, user A keeps the old cache while user B downloads the new build, despite both declaring the same dependency version. That breaks reproducibility and makes debugging/security audits untrustworthy.

### 11.2. Unpublished Staging vs. Public Release

An unpublished staging deployment can be dropped when validation fails, per repository policy. **Dropping unpublished staging** is not deleting a published release. If staging is unpublished and all artifacts can be cleanly removed, a new staging deployment from the same source tag can be prepared per policy. Once `1.4.0` is public, however, do not modify artifacts at the same version.

### 11.3. Private Release Repositories Should Also Avoid Overwrites

Some internal repositories technically allow redeploying the same version. Even so, good policy is **disable redeploy for releases** to prevent cache/provenance mismatches. Only the repo owner can verify state and policy. Never treat a "Delete" button in a UI as authorization to delete an artifact consumers already depend on.

### 11.4. When a Multi-Module Release Publishes Partially

Suppose:
```text
parent:1.4.0    published
core:1.4.0      published
api:1.4.0       failed
app:1.4.0       skipped
```

Never say "release 1.4.0 does not exist." Already-public artifacts may not be deletable/editable. Inventory every GAV/classifier, assess what consumers can currently resolve, and plan a **coordinated new version** across all modules per the project's compatibility strategy.

## 12. Re-Releasing `1.4.1` After a Bug in `1.4.0`

### 12.1. Pick the Right Source Branch

If after `prepare 1.4.0` the development branch is at `1.4.1-SNAPSHOT` with appropriate changes, branch a fix from there and merge/review. If `main` has already moved to `1.5.0-SNAPSHOT` with changes you do not want to backport, create a maintenance branch from commit/tag `1.4.0`, cherry-pick or fix the bug cleanly, and prepare patch release `1.4.1`.

Preserve intact:
- old tag `release-recovery-lab-1.4.0`;
- old artifact `release-recovery-lab:1.4.0` and checksums;
- CI/issue history of the old version.

Never delete or force-move the old tag.

### 12.2. Verify Build Before Releasing the New Version

On the fix branch, with development POM `1.4.1-SNAPSHOT` and updated tests:

```bash
mvn -B -ntp clean verify
git status --short
git log -n 5 --oneline
```

Source must be committed/reviewed and the working tree clean before prepare. For multi-module builds, check parent/child versions, `dependencyManagement`, SCM tag naming, included modules, and release profiles.

### 12.3. Dry-Run the New Version

Only in the Git sandbox or an authorized environment:

```bash
mvn -B org.apache.maven.plugins:maven-release-plugin:3.3.1:prepare -DdryRun=true -DreleaseVersion=1.4.1 -DdevelopmentVersion=1.4.2-SNAPSHOT -Dtag=release-recovery-lab-1.4.1
```

Cross-check:
- new tag does not already exist;
- release version has no `-SNAPSHOT`;
- next development version makes sense;
- checks PASS and SCM connection points to the right repository;
- repository does not already contain GAV `1.4.1`.

### 12.4. Prepare the New Release with Approval

Once verified and authorized to modify release SCM:

```bash
mvn -B org.apache.maven.plugins:maven-release-plugin:3.3.1:prepare -DreleaseVersion=1.4.1 -DdevelopmentVersion=1.4.2-SNAPSHOT -Dtag=release-recovery-lab-1.4.1
```

**This command can push real commits/tags.** Never run it on a production repo merely because a tutorial shows an example. After prepare, record the commit SHA of the new tag and the next-development commit.

### 12.5. Verify from the Tag Before Publishing

With the lab POM:

```bash
mvn -B org.apache.maven.plugins:maven-release-plugin:3.3.1:perform -Dgoals=verify
```

This checks out the new tag and runs tests without deploying. Production release pipelines replace `verify` with goals including `deploy` after target repository, signing, security/quality gates, and approvals are verified.

**Never use `1.4.1` if that version already exists in the repository.** Pick the next free version per version policy; `releaseVersion`/`developmentVersion` must never be guessed from a branch name.

## 13. SCM Repository and Artifact Deployment Are Two Separate Configurations

### 13.1. SCM URL

The POM has:
```xml
<scm>
    <connection>scm:git:https://git.example.invalid/training/release-recovery-lab.git</connection>
    <developerConnection>scm:git:https://git.example.invalid/training/release-recovery-lab.git</developerConnection>
    <tag>HEAD</tag>
</scm>
```

This is only a placeholder for where source/tags live. For real releases, replace with real connections and verify Git permissions per policy, never storing Git tokens in the POM.

### 13.2. Artifact Repository URL

For `release:perform` to actually deploy, a production POM also needs configuration such as:

```xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.invalid/repository/maven-releases</url>
    </repository>
    <snapshotRepository>
        <id>company-snapshots</id>
        <url>https://repo.example.invalid/repository/maven-snapshots</url>
    </snapshotRepository>
</distributionManagement>
```

**This fragment is illustrative; the URLs do not exist.** Credentials belong in protected Maven `settings.xml`/CI secret managers keyed to the matching server ID—never put passwords in the POM.

- `<scm>` selects Git source/tags.
- `distributionManagement` selects where Maven deploys artifacts.
- `release:prepare` mainly updates SCM/POMs.
- `release:perform` runs build/deploy from the SCM tag per configured goals.

If Git push fails, fix Git permissions; if artifact deploy returns 401, fix repository server ID/credentials; never edit the wrong configuration.

### 13.3. Testing Perform vs. Real Deploy

The lab POM deliberately sets:

```xml
<goals>verify</goals>
```

To actually publish an **approved** release, production config must use goals with `deploy` and a valid target repository. Example to distinguish behavior—**do not run automatically**:

```bash
mvn -B org.apache.maven.plugins:maven-release-plugin:3.3.1:perform -Dgoals=deploy
```

This command can upload real artifacts. Use only when tag/version/repository/staging and permissions are verified. When publishing to Maven Central, a dedicated publisher/staging portal mechanism may apply rather than deploying directly with plain Maven Deploy Plugin.

## 14. Multi-Module and Release Version Consistency

A parent reactor with:

```text
root-parent (pom)
├── common-lib (jar)
├── api-lib (jar, depends common-lib)
└── app (jar, depends api-lib)
```

Release Plugin can set versions per module. `autoVersionSubmodules=true` makes modules follow the parent version when unified versioning is desired. With differing multi-module versions, non-interactive releases use properties formatted as:

```text
project.rel.<groupId>:<artifactId>=<releaseVersion>
project.dev.<groupId>:<artifactId>=<nextDevelopmentVersion>
```

In shells, you may need to quote/escape `:` in property names when passing them to Maven; docs provide clear examples. Never change only `<version>` independently while forgetting:
- parent references inside modules;
- inter-module dependency versions;
- `dependencyManagement` BOM/versions;
- module inclusion/exclusion;
- remaining snapshot dependencies;
- tag naming and release staging artifacts.

**Partial multi-module publishing** is especially hazardous: one GAV may become public while another GAV on the same release line is missing. Inventory every module, artifact/checksum manifest, and consumers before choosing a coordinated new version. Never blindly retry when the repository forbids redeploys.

## 15. CI Release: Checkpoints and Idempotency

### 15.1. Pipeline Design

```text
Preflight: Git SHA, clean branch, toolchain, tag/GAV free
    |
    v
Tests: mvn clean verify, security/license/SBOM checks
    |
    v
Prepare: version, commit, tag, next development commit
    |
    v
Verify tagged source: checkout + clean verify
    |
    v
Stage/upload: repository deployment under scoped credentials
    |
    v
Validate/approve/publish
    |
    v
Post-release: checksums, provenance, changelog, notify
```

`prepare` runs `preparationGoals` itself, though many CI pipelines also run an independent test stage beforehand. What matters is that **tagged source is properly tested** and releases never proceed to publish with failures.

### 15.2. Preventing Concurrent Jobs

Before a publish job runs:
- lock by project + version + target repository;
- verify the remote tag and published GAV are not already claimed by another job;
- record attempt ID, CI build URL, and commit SHA;
- persist release descriptor/metadata per security policy;
- separate Git tag/push rights from artifact repository deploy rights;
- block automatic retries after timeouts while publish state remains unverified.

An idempotency key can include:

```text
project=com.example.training:release-recovery-lab
version=1.4.1
tag=release-recovery-lab-1.4.1
commit=<actual-git-sha>
repository=<approved-release-repository>
```

Values in angle brackets represent **actual read values**, not placeholders to place in an artifact manifest. If the key is already published, the job must not republish. If state is unknown, halt to inspect before retrying.

### 15.3. Permissions and Secrets

Git tokens need only required SCM permissions; artifact deploy tokens should be scoped solely to the target repository. With protected Git tags, rollback operations may be blocked, which **never justifies force-pushing**. If signed tags or artifact signing is required, provision keys properly. Never copy secrets into CLI logs, POMs, chat, or public HTML reports.

### 15.4. Never Use Skip Flags to Fix Failed Releases

`-DskipTests`, `-Dmaven.test.skip=true`, disabling Enforcer, turning off signing, or slapping on `-Dresume=false` are not cures for a failed release. They hide defects or launch a new attempt while old tags/GAVs persist. Proper releases test the actual artifact and preserve complete evidence of source, checksums, and approvals.

## 16. Maven Release Plugin Error Table and Resolution

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Working copy has local modifications | Dirty Git tree | Check status, commit/stash intentionally |
| SNAPSHOT dependencies found | Unreleased dependency used | Pin release dependency and retest |
| SCM connection missing | POM lacks `<scm>`/invalid URL | Configure real Git repository |
| Git tag already exists | Prior attempt or existing release | Check local/remote/repo state |
| Git push rejected | Protected branch/tag, under-scoped token | Coordinate with repository owner |
| Prepare failed mid-commits | Release descriptor intact | Consider `resume` or `rollback` after inventory |
| `release:prepare -Dresume=false` keeps failing | Old tag/commit side effects unresolved | Do not treat as a reset |
| After `release:clean`, cannot roll back | Backups/descriptor deleted | Investigate Git, plan manual reviewed recovery |
| `release:rollback` does not delete tag | Provider/permission/policy | Stop, inspect tag and owners |
| Perform cannot check out tag | SCM URL/auth/remote tag error | Check `ls-remote` and descriptor |
| Perform builds old source | Checked out old tag accurately | New version/tag if source must change |
| Local `main` passes, tag build fails | Source/JDK/profiles differ | Compare SHA/JDK/config on the exact tag |
| Deploy HTTP 401 | Wrong auth credentials | Check Maven server ID/secret |
| Deploy HTTP 403 | Insufficient permissions or repo policy | Contact repo owner; never bypass |
| Deploy HTTP 409 | Version/GAV already exists | Do not overwrite; consider new version |
| Deploy timeout/5xx | Server may have partial upload | Query server state before retrying |
| Staging validation fails | Missing signature/POM metadata | Fix before publish, drop/recreate staging per policy |
| One module published, another missed | Partial multi-module release | Inventory every GAV/classifier |
| Bug in Maven Central version | Artifact is immutable | Release patch/new version + advisory |
| CI retry creates duplicate release | Missing lock/idempotency | Lock by version/tag, check remote first |
| Perform `goals=verify` SUCCEEDS yet repo empty | Lab does not deploy | Production needs deploy/publisher stage |
| Local JAR exists, remote missing | Package ≠ deploy | Inspect repository state; do not rely on `target` |
| Tag and source checksum differ from expected | Release metadata mismatch | Halt publish, audit commit/manifest |
| CI credentials leaked in logs | Poor secret handling | Revoke token, fix pipeline, do not post raw logs |

## 17. Self-Assessment Exercises

**Exercise 1.** `release:prepare` fails on a JUnit test before commit/tag. Must you bump the release version? **Not necessarily**—if nothing was published/tagged yet, fix the test, inspect descriptor/state, and prepare again appropriately.

**Exercise 2.** `release:prepare` succeeded, Git tag `1.4.0` exists, `perform` has not run yet. What should you do? **Run `perform` from the tag**, rather than preparing again and colliding on the tag.

**Exercise 3.** Does `release:rollback` delete a Maven Central artifact? **No.** It is not a rollback transaction for remote releases.

**Exercise 4.** Does `release:clean` undo Git commits/tags? **No.** It deletes descriptors/backups in the working copy.

**Exercise 5.** Does `-Dresume=false` automatically delete an old remote tag? **No.** Classify side effects first.

**Exercise 6.** Does a deploy timeout guarantee the remote never received the JAR? **No.** Query server/repository state instead of retrying blindly.

**Exercise 7.** `1.4.0` is already public yet has a bug. Can you upload new bytes to `1.4.0` on Maven Central? **No**, a new version is required.

**Exercise 8.** You fix code on `main` and rerun perform on tag `1.4.0`. Does the fix enter the artifact? **No**, perform checks out the old tag.

**Exercise 9.** Staging is unpublished and validation failed. Can you drop/recreate the same version? **Possibly**, if policy and repo state confirm it is safe; do not confuse this with an already public artifact.

**Exercise 10.** `core:1.4.0` published yet `app:1.4.0` failed. Can you say the release does not exist? **No**, inspect each GAV individually.

**Exercise 11.** Why does the sample POM set `goals=verify`? So perform from the tag **does not upload artifacts** in the lab.

**Exercise 12.** What are the non-interactive parameters to prepare `1.4.0`? `releaseVersion=1.4.0`, `developmentVersion=1.4.1-SNAPSHOT`, `tag=release-recovery-lab-1.4.0`.

**Exercise 13.** Why must you never force-move an already released Git tag? Because tag, source SHA, artifact checksum, caches, and audit records would diverge.

**Exercise 14.** Git push fails with 403 while artifact deploy credentials are valid. Where should you fix it? **SCM permissions/branch policy**, not `distributionManagement`.

**Exercise 15.** `1.4.0` is public, a fix is reviewed, and the branch is at `1.4.1-SNAPSHOT`. What is the logical next version? **`1.4.1`** if free and policy-compliant, with a new tag and next development `1.4.2-SNAPSHOT`.

**Exercise 16.** `release.properties` exists yet someone modified the Git tag externally. Should you resume immediately? **No**, the descriptor may diverge from real state; inspect/audit first.

**Exercise 17.** Does `mvn clean verify` passing on `main` prove `perform` from the tag will PASS? **No**, `main` and the tag may be different commits.

**Exercise 18.** What evidence confirms a successful release? Tag + commit SHA, Maven build/tests, artifact manifest/checksums/signatures, repository publish state, approvals/changelog.

## 18. Real-Project Application Checklist

- [ ] Determined whether failure occurred in prepare, perform, staging, or post-publish.
- [ ] Captured Maven/JDK/Git versions and logs from the exact failed attempt.
- [ ] Identified source branch/commit SHA, local and remote Git tags.
- [ ] Inspected `release.properties` and POM backups **before running clean**.
- [ ] Verified repository publish state for every relevant GAV/classifier.
- [ ] Verified the tag points to source/POM at the exact release version.
- [ ] Avoided reflexive force pushes, tag deletions, hard resets, or redeploys.
- [ ] Resumed prepare only when descriptor state matches the real attempt.
- [ ] Rolled back only when authorized to cancel prepare and backups remain.
- [ ] Ran clean only after confirming rollback/resume is unnecessary.
- [ ] Retried perform only after verifying partial publish/staging state.
- [ ] For already public versions, picked a **new version**, preserving old tag/artifact.
- [ ] Fixed, tested, and reviewed source on the proper branch/maintenance line.
- [ ] Verified the new tag/GAV does not already exist.
- [ ] Ran dry-run prepare when appropriate and locked release/development versions.
- [ ] Tested source from the tag, not just `main`.
- [ ] For multi-module builds, synchronized parent/dependency versions with no missed artifacts.
- [ ] CI enforces lock/idempotency, scoped deploy secrets, and publish approvals.
- [ ] Signatures/checksums/provenance/SBOM satisfy policy if required.
- [ ] Communicated changelog/advisory and upgrade steps to consumers.
- [ ] Preserved evidence to audit both the failed attempt and the replacement release.

## 19. Final Decision Flowchart

```text
Release command failed
         |
         v
Read Git tag/commit + release.properties + repository status
         |
         v
Is any release artifact already PUBLIC?
    | YES                                | NO / UNKNOWN
    v                                    v
Preserve old GAV/tag                 Inspect staging and tag
Fix source and NEW VERSION                |
    |                             +------+--------+
    v                             |               |
new prepare/tag/perform      prepare incomplete  prepare complete
                              |                     |
                        resume/rollback        retry perform
                        if safe                if safe
                              |                     |
                              +----------+----------+
                                         |
                                         v
                               Verify repo state again
```

The **UNKNOWN** branch does not grant permission to retry immediately. Verify server/staging/publisher state before taking any new action.

**Conclusion:** Handling a failed Maven release depends on **which side effects have already occurred**. `release:prepare` may have committed/tagged; `release:perform` may have partially or fully uploaded; `release:rollback` does not recall public artifacts; `release:clean` only deletes descriptors/backups. Resume/retry the same version only once state is proven safe; if an artifact is already public and code or bytes must change, **publish a new version** and keep history immutable.

### Official Documentation

- [Maven Release Plugin 3.3.1](https://maven.apache.org/maven-release/maven-release-plugin/)
- [Prepare a Release](https://maven.apache.org/maven-release/maven-release-plugin/usage/prepare-release.html)
- [Perform a Release](https://maven.apache.org/maven-release/maven-release-plugin/usage/perform-release.html)
- [Rollback a Release](https://maven.apache.org/maven-release/maven-release-plugin/usage/rollback-release.html)
- [Clean a Release](https://maven.apache.org/maven-release/maven-release-plugin/usage/clean-release.html)
- [Non-interactive Release](https://maven.apache.org/maven-release/maven-release-plugin/usage/non-interactive-release.html)
- [Update POM Versions](https://maven.apache.org/maven-release/maven-release-plugin/usage/update-versions.html)
- [release:prepare parameters](https://maven.apache.org/maven-release/maven-release-plugin/prepare-mojo.html)
- [release:perform parameters](https://maven.apache.org/maven-release/maven-release-plugin/perform-mojo.html)
- [Apache Maven Guide to Releasing](https://maven.apache.org/guides/mini/guide-releasing.html)
- [Sonatype Central: Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/)
- [Sonatype Central: Can I change published artifacts?](https://central.sonatype.org/faq/can-i-change-a-component/)
