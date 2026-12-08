# Pull Request Pipeline Permissions vs. Publishing Pipeline Permissions in Maven

## 1. Problem: Same CI Platform, Different Trust Levels

A repository hosts a Java project built with Maven. The team wants:
- Every pull request (PR) to automatically run compile, unit tests, and quality checks.
- When a maintainer releases `1.0.0`, CI to build the JAR and upload it to a Maven registry.
- External fork contributors to still submit PRs while **never receiving publishing tokens**.

If both cases share the same workflow, the same credentialed `settings.xml`, and the same repository write permissions, a contributor could edit `pom.xml` to bind a Maven plugin execution running arbitrary commands right at the `validate` phase. When the pipeline runs `mvn verify`, it is the contributor's code executing on the runner—**not merely passive config data being read**. If the runner holds `packages: write` or a Maven deploy secret, the PR author can attempt to extract and abuse them.

The most important boundary:

> **The PR pipeline tests unapproved code, so it must run in a low-privilege environment with zero release secrets. The publish pipeline performs high-impact actions, so it must run only on controlled code with conditional release privileges.**

This lesson belongs to **IDE and CI — Build Tool Maven**, illustrated with **Maven 3.9.x**, **Java 17**, **JUnit 5**, and GitHub Actions. Similar principles apply to GitLab CI, Jenkins, and Azure Pipelines, though token names, fork policies, and protected environments differ.

### Lesson Objectives

You will learn how to:
1. Distinguish trust levels across pull requests, merge branches, protected tags, and deployments.
2. Understand why `mvn clean verify` can execute a PR contributor's code.
3. Scope `GITHUB_TOKEN` using least privilege instead of defaulting to `write-all`.
4. Understand why forked PRs do not receive secrets in default GitHub configurations, plus dangerous exceptions.
5. Avoid misusing `pull_request_target` and `workflow_run` to run PR code with elevated privileges.
6. Author a PR workflow with `contents: read` and no `packages: write`.
7. Author a publish workflow triggered only on `release.published`, matching tag version, protected environment, and scoped registry token.
8. Align Maven `distributionManagement/repository/id` with `settings.xml/server/id`.
9. Use `actions/setup-java` to configure Maven server credentials from env vars without hardcoding tokens in the POM.
10. Understand when OIDC can replace static cloud credentials where supported by registries/IdPs, while noting not all registries use OIDC.
11. Recognize risks of cache poisoning, artifact poisoning, self-hosted runners, and action supply chains.
12. Build a runnable Java 17/JUnit 5 lab project and a pre-publish permission checklist.

## 2. Which Assets Need Protection?

### 2.1. Read Access and Write Access Are Not Equivalent

A test-only pipeline typically needs to:
- read source code from the repository;
- download dependencies from public Maven repositories or a **read-only** mirror;
- run Maven Compiler, Surefire, and static checks;
- report bounded test results.

A publishing pipeline may additionally need to:
- upload JAR/POM/sources/Javadoc to a Maven registry;
- sign artifacts with a signing key;
- generate release metadata or provenance;
- update tags/releases if that is an approved responsibility;
- access repository credentials/secrets or identity federation.

**Maven package upload permissions are unnecessary for reading source and running unit tests.** Separating permissions limits the blast radius if PR code or a build dependency is abused.

### 2.2. Trust Boundary Table

| Property | PR pipeline | Publishing pipeline |
| --- | --- | --- |
| Purpose | Check compile/tests/quality | Build and publish release artifact |
| Source | PR commit/merge ref, potentially external contributor | Approved commit/tag |
| Code trust | **Untrusted** until reviewed and merged | Trusted only after source/release controls |
| Minimum GitHub token | `contents: read` | `contents: read` + `packages: write` if publishing to GitHub Packages |
| Maven repository access | Public or scoped read-only | Write token scoped to target registry/repository |
| Signing keys | Not supplied | Supplied only in protected publish job |
| Cloud OIDC | Unneeded; disable on PRs | May grant `id-token: write` if federation needed |
| Environment | Isolated runner, zero production secrets | Protected release environment |
| Trigger | `pull_request` | `release: published` / protected tag / manual approval |
| Artifact output | Test reports, ephemeral JAR | Release JAR/POM plus checksums/signatures |
| Side effects | No publishing, no tag pushes | Remote upload; potentially irreversible |
| On failure | Report failing status to block merge | Halt publish, inspect staging/registry state |

This is a **recommended policy**, not a claim that every provider enforces this table by default. Repo/admin settings can weaken defaults, especially on private forks or self-hosted runners.

### 2.3. Why Is a PR's POM Considered Executable?

Maven parses `pom.xml` to determine plugins and goals. A PR can alter:
- `<build><plugins>` and `<executions>` bound to `validate`, `test`, or `package`;
- Maven profiles and extensions in `.mvn/extensions.xml`;
- scripts such as `mvnw` and `mvnw.cmd`;
- Java sources and unit tests;
- Surefire plugin configuration and forked JVM arguments;
- third-party plugins and their dependencies;
- download repository configs, annotation processors, or code generators.

When CI runs `mvn clean verify`, Maven can load plugin code and execute PR sources/tests. Thus **reviewing only the workflow YAML file cannot prevent code execution**. If the runner holds a deploy secret, PR code can attempt to read it long before the job reaches `deploy`.

The right rule is to **keep high-value secrets/tokens completely out of any environment running PR code**.

## 3. GitHub Actions: Events and Tokens by Code Origin

### 3.1. `pull_request`

A workflow:

```yaml
on:
  pull_request:
    types: [opened, synchronize, reopened]
```

runs when a PR is opened or updated. For forked PRs, GitHub by default:
- issues a **read-only** `GITHUB_TOKEN`;
- **withholds repository/organization secrets** (other than `GITHUB_TOKEN`);
- applies approval policies for first-time contributors;
- exposes certain admin settings for forked PRs/private repositories that can alter default behavior.

GitHub docs state that `GITHUB_TOKEN` on forked `pull_request` runs is normally read-only, yet admin settings like **Send write tokens to workflows from pull requests** or **Send secrets to workflows from pull requests** exist in supported scopes. **Never rely solely on defaults**; declare explicit `permissions` and lock repo/org policies.

For PRs from branches **in the same repository**, runners may have different privileges/secrets than forks depending on events, configuration, and actor permissions. Keep PR workflows low-privilege and free of release secrets even when all contributors are internal staff.

### 3.2. `pull_request_target`

`pull_request_target` differs from `pull_request`. It executes in the context of the **base repository**, typically for maintainer tasks like applying labels, managing issues, or posting verified comments.

Severe risk arises when a `pull_request_target` workflow:
1. Holds write permissions or repository secrets;
2. Checks out the **forked PR's head commit**;
3. Runs `mvn test`, shell scripts, or tools capable of executing PR code.

Untrusted code then runs alongside the base repo's secrets and write rights—the classic **pwn request** vulnerability. GitHub has added default protections in `actions/checkout@v7` against checking out fork code on privileged triggers, yet **never rely on checkout guards alone as your trust boundary**: workflow authors might fetch code via other commands or execute untrusted inputs in other ways.

**Rule:** never use `pull_request_target` to build/test PR code with secrets. If a workflow auto-labels PRs, process metadata strictly as data without running scripts from the PR head.

### 3.3. `workflow_run`

`workflow_run` triggers after another workflow finishes. A low-privilege "PR tests" workflow might upload an artifact, while a privileged "post-process" workflow downloads it to report results.

This crosses **a trust boundary**: PR-uploaded artifacts can be attacker-controlled. Never download a PR artifact and execute its binaries/scripts in a workflow holding deploy secrets or write tokens. If you only parse test results, treat them as untrusted data—defend against path traversal/zip slip, parser injection, workflow input interpolation, and cache poisoning.

If you need post-CI publishing, **never treat `workflow_run concluded success` from an untrusted source as authorization to release**. Publishing must independently verify the source commit/tag, reviewers/protections, registry version, and quality gates inside a trusted workflow.

### 3.4. `release` and Tag Pushes

A publish workflow may trigger on:

```yaml
on:
  release:
    types: [published]
```

or `push.tags` when release policy relies on protected tags. Yet the `published` event **alone does not prove the tag came from reviewed `main`**. Policies governing GitHub release/tag creation, tag protections/rulesets, branch protection, and release permissions must be configured outside YAML.

Even a publishing workflow should not be granted `contents: write` if it only **reads the tag and uploads a Maven package**. Every write scope must correspond to an explicit, justified action.

## 4. Using `permissions`: Minimal and Scoped

### 4.1. Which Scopes Does `GITHUB_TOKEN` Receive?

In GitHub Actions, `permissions` can be declared at workflow or job level. For example:

```yaml
permissions:
  contents: read
```

Per GitHub Workflow Syntax, once you specify one or more scopes, **all unlisted scopes default to `none`**. Thus the workflow above lacks `packages: write`, `id-token: write`, and `issues: write`.

In PR workflows, `contents: read` suffices for `actions/checkout`; some workflows request `checks: write` to post custom check runs, though **omit it unless needed**. Test results still appear via job status without granting Packages write access.

### 4.2. Job-Level Permissions Restricting Write Access

A workflow can set a baseline default:

```yaml
permissions:
  contents: read
```

and grant write access solely on the publish job:

```yaml
jobs:
  publish:
    permissions:
      contents: read
      packages: write
```

That job gains GitHub Packages write access (if package/registry policies permit). Never grant `write-all` to the entire workflow. Having `packages: write` **does not bypass package ACLs/registry policies**, nor does it provide a Central Portal publisher token.

### 4.3. `persist-credentials: false`

`actions/checkout` offers:

```yaml
with:
  persist-credentials: false
```

This prevents Git credentials from remaining saved on disk for later `git push` commands. In PR jobs, this is sound defense-in-depth. However:
- It does not make PR code "safe."
- It does not disable `GITHUB_TOKEN` if you explicitly inject it into the environment.
- It does not strip cloud/network privileges from a self-hosted runner.
- Publish workflows can still pass `GITHUB_TOKEN` specifically at the registry upload step.

### 4.4. Action Versions and Supply-Chain Risk

Examples below use `actions/checkout@v7` and `actions/setup-java@v6` per docs published in 2026, fitting GitHub-hosted runners supporting those runtimes. Major tags are **mutable references**. Under strict production supply-chain controls, pin third-party and first-party actions to **audited full commit SHAs**, updating via Dependabot or reviewed PRs. Never invent SHAs in tutorials.

On self-hosted runners, newer actions may require a minimum runner version. If a job reports Node/action runtime incompatibility, check docs and upgrade the runner rather than weakening security controls.

## 5. Java 17 Lab: Project with Both PR Verify and Publish Workflows

A compact example needing no database, HTTP server, or cloud to run unit tests. The point is seeing that **with the exact same Maven POM, CI permissions dictate whether a build can publish**.

### 5.1. Project Structure

```text
pr-publish-boundary-lab/
├── pom.xml
├── src/
│   ├── main/java/dev/example/pipeline/ReportFormatter.java
│   └── test/java/dev/example/pipeline/ReportFormatterTest.java
└── .github/
    └── workflows/
        ├── pr-verify.yml
        └── publish.yml
```

`pom.xml` configures the Maven build and a **sample** Maven registry destination. `pr-verify.yml` runs on PRs with zero credentials. `publish.yml` runs only from an approved GitHub release inside a protected environment.

### 5.2. Complete `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>pr-publish-boundary-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <name>PR and Publish Trust Boundary Lab</name>
    <description>Java 17 project for least-privilege Maven CI training</description>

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

    <!-- Replace OWNER/REPO before using an actual publish workflow. -->
    <distributionManagement>
        <repository>
            <id>github</id>
            <url>https://maven.pkg.github.com/OWNER/REPO</url>
        </repository>
    </distributionManagement>
</project>
```

This is a complete POM valid for **`mvn clean verify`** without registry credentials: Maven uploads nothing during `verify`. `OWNER/REPO` is a `distributionManagement` placeholder; **never run `mvn deploy` before replacing it with a real GitHub Packages repository and configuring publish permissions**.

Details:
- Initial version is `1.0.0-SNAPSHOT` for development. To publish release `v1.0.0`, the POM **at the tagged commit** must be `1.0.0`, without `-SNAPSHOT`.
- `maven.compiler.release=17` requires a supporting JDK.
- JUnit Jupiter is a `test` dependency.
- Compiler/Surefire/JAR/Deploy Plugin versions are pinned to avoid arbitrary plugin resolution.
- `distributionManagement/repository/id=github` must match the server ID `setup-java` writes into Maven `settings.xml`.
- The POM **contains no passwords or tokens**. The destination repo is declared in the POM while authentication is supplied separately to the release job.
- GitHub Packages enforces its own package/repository ACLs; the same `GITHUB_TOKEN` may be authorized in this repository while denied on another package.
- When targeting Maven Central, workflow and publisher credentials/protocols differ; never assume changing only the URL works with `GITHUB_TOKEN`.

### 5.3. `src/main/java/dev/example/pipeline/ReportFormatter.java`

```java
package dev.example.pipeline;

import java.util.Locale;

public final class ReportFormatter {

    private ReportFormatter() {
    }

    public static String format(String input) {
        if (input == null || input.isBlank()) {
            return "status:unknown";
        }
        return "status:" + input.strip().toLowerCase(Locale.ROOT);
    }

    public static void main(String[] args) {
        System.out.println(format(" Ready "));
    }
}
```

The app performs only string processing, making no network calls and reading no environment secrets. `Locale.ROOT` keeps lowercasing deterministic regardless of OS locale. `String.isBlank` and `strip` are available in Java 17. Tests run completely offline once Maven/JUnit plugins are cached.

### 5.4. `src/test/java/dev/example/pipeline/ReportFormatterTest.java`

```java
package dev.example.pipeline;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

final class ReportFormatterTest {

    @Test
    void normalizesStatus() {
        assertEquals("status:ready",
                ReportFormatter.format(" Ready "));
    }

    @Test
    void handlesBlankStatus() {
        assertEquals("status:unknown",
                ReportFormatter.format("   "));
    }

    @Test
    void handlesNullStatus() {
        assertEquals("status:unknown",
                ReportFormatter.format(null));
    }
}
```

There are **3 deterministic unit tests**. Maven Surefire discovers `*Test` classes by convention; JUnit Jupiter engine comes from `junit-jupiter`. If tests run = 0, never count that as a PASS for PR gates.

### 5.5. Running Locally with Zero Publish Permissions

```bash
mvn -version
mvn -B -ntp -C clean verify
java -cp target/classes dev.example.pipeline.ReportFormatter
```

With Maven 3.9.x, JDK 17+, and resolved dependencies, test logs summarize as:

```text
Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

This is an **expected Maven log summary**, not a verbatim console transcript. **Exact stdout** of the Java program:

```text
status:ready
```

`mvn verify` does not publish artifacts to any registry. `java -cp` launches the main class, whereas `java -jar target/pr-publish-boundary-lab-1.0.0-SNAPSHOT.jar` is not guaranteed to run since the POM omits `Main-Class` in the manifest.

## 6. PR Workflow: No Release Secrets and No Write Permissions

### 6.1. `.github/workflows/pr-verify.yml`

```yaml
name: Verify pull request

on:
  pull_request:
    types: [opened, synchronize, reopened, ready_for_review]

permissions:
  contents: read

jobs:
  verify:
    if: github.event.pull_request.draft == false
    runs-on: ubuntu-latest
    timeout-minutes: 20

    steps:
      - name: Check out PR source
        uses: actions/checkout@v7
        with:
          persist-credentials: false

      - name: Set up Java 17
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '17'

      - name: Verify Maven project
        run: mvn -B -ntp -C clean verify
```

**Key safeguards:**

1. Event is `pull_request`, not `pull_request_target`. The workflow runs on the PR ref/merge commit per GitHub semantics.
2. Token has only `contents: read`. Undeclared scopes, including `packages: write` and `id-token: write`, default to `none`.
3. Zero `secrets.MAVEN_DEPLOY_TOKEN`, `secrets.GPG_PRIVATE_KEY`, or credential injections in steps.
4. `persist-credentials: false` minimizes chances of PR code reusing persisted Git auth.
5. `ubuntu-latest` is an ephemeral GitHub-hosted environment in standard setups with no internal production mounts.
6. `mvn clean verify` runs compile, 3 unit tests, packaging, and verification—never `deploy`.
7. `-C` enforces strict checksum verification on Resolver dependency/plugin transfers; it does not verify every publisher signature.
8. Dependency caching (`cache: maven`) is omitted here to reduce variables; if added, enforce read/write policies and never leak PR artifacts into privileged caches.
9. The `if` skips draft PRs; it does not make a PR branch trustworthy and is not a release approval.
10. Because a PR can modify `pom.xml`, the job always runs **untrusted code**. Safety relies on the low-privilege runner, not on the sample Java file currently being benign.

**Required outside YAML:** configure `verify` as a required status check in branch protection/rulesets so merges cannot bypass tests. That does not grant release permissions either.

### 6.2. What If the PR Needs to Post Comments or Update Check Runs?

If a bot needs to comment on PRs, split that into a **metadata-only** workflow with appropriately scoped `pull-requests: write`—never run PR sources under a write token. You can use a scoped GitHub App token, a tightly controlled `pull_request_target`, or a separate API integration, without checking out/testing the fork head inside a privileged job.

Never grant `contents: write` or `packages: write` to the whole test workflow merely to post PASS/FAIL status; GitHub Actions reports job status automatically.

### 6.3. Forked PRs vs. Repository-Owned Branches

On forked PRs, GitHub usually strips write tokens and secrets, though admins have policy flags that can override defaults; inspect private repo settings carefully. On same-repo branches, authors may already hold broader repo trust/permissions; yet because unreviewed branch code is still **unapproved**, keep deploy credentials out of PR jobs.

**Safest practice is explicit deny-by-omission:** PR workflows declare only `contents: read`, and release secrets exist exclusively inside protected publish environments.

## 7. Publishing Workflow: Release Tags Only, Write Access Only on the Publish Job

### 7.1. Configuration Steps Outside the Workflow

Before enabling publishing:
1. Create the target GitHub Packages repository and verify package creator permissions.
2. Replace `OWNER/REPO` in the POM with your real org/user and repository.
3. Create a GitHub Environment named `maven-release`.
4. Configure deployment protection rules per your plan/repository: required reviewers, allowed branches/tags, and preventing self-review if policy demands.
5. Use branch/tag rulesets to restrict who can create/push `v*` tags and mandate code reviews and test gates before release.
6. Restrict GitHub release creation rights to approved maintainers/bots.
7. Verify `1.0.0` does not already exist in the registry; release versions should be immutable.
8. Verify runner, Maven/JDK versions, build reproducibility, and artifact signing if required by registry/policy.

**Availability note:** GitHub Environments and required-reviewer rules vary by plan, public/private/internal visibility, and organization settings. If your tier lacks reviewer protection, never claim this workflow has approval gates: enforce an organization-controlled deployment approval gate elsewhere.

### 7.2. `.github/workflows/publish.yml`

```yaml
name: Publish approved Maven release

on:
  release:
    types: [published]

permissions:
  contents: read

jobs:
  publish:
    if: github.event.release.prerelease == false
    runs-on: ubuntu-latest
    timeout-minutes: 30
    environment: maven-release

    permissions:
      contents: read
      packages: write

    steps:
      - name: Check out the published release tag
        uses: actions/checkout@v7
        with:
          ref: ${{ github.event.release.tag_name }}
          persist-credentials: false

      - name: Set up Java and Maven registry authentication
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '17'
          server-id: github
          server-username-env-var: GITHUB_ACTOR
          server-password-env-var: GITHUB_TOKEN

      - name: Ensure tag matches POM release version
        env:
          RELEASE_TAG: ${{ github.event.release.tag_name }}
        shell: bash
        run: |
          set -euo pipefail
          VERSION="$(mvn -q -DforceStdout org.apache.maven.plugins:maven-help-plugin:3.5.1:evaluate -Dexpression=project.version)"
          if [ "v$VERSION" != "$RELEASE_TAG" ]; then
            echo "Tag and Maven version differ"
            exit 1
          fi
          case "$VERSION" in
            *-SNAPSHOT)
              echo "A SNAPSHOT cannot be published as a release"
              exit 1
              ;;
          esac

      - name: Verify and upload approved artifact
        env:
          GITHUB_ACTOR: ${{ github.actor }}
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
        run: mvn -B -ntp -C clean deploy
```

**Why does this workflow require far fewer privileges than many legacy guides?**
- Top-level `permissions` grants only `contents: read`; only the `publish` job receives `packages: write`. `contents: write` is absent because the workflow creates no tags or commits.
- `GITHUB_TOKEN` is injected into the `deploy` step's environment, omitted from `Verify tag`. Still, **job-level permissions persist across the entire job**; actions can access the token via platform APIs if permitted, so never treat step-level env injection alone as a complete security boundary.
- `environment: maven-release` requires the configured protected environment, blocking uploads before policy approval.
- The `release.published` trigger restricts initiation to authorized release creators; **alone, it does not prove the Git tag points to reviewed `main`**.
- `actions/checkout` checks out `github.event.release.tag_name`, never an arbitrary PR head.
- The version guard compares `vVERSION` to the tag, blocking mismatches and `-SNAPSHOT`s. It **does not prove the tag was approved/immutable**; you still need tag protections, provenance, and repository policies.
- `setup-java@v6` writes `settings.xml` server `github` referencing **environment variable names**, keeping secrets out of `pom.xml`.
- `mvn clean deploy` runs tests before uploading in the default Maven lifecycle. **A POM edited by someone with release-creation rights can still execute plugin code**; hence trusted source tags are essential.
- `-C` enforces checksum checking, not signatures or SCA.
- The job does not request `id-token: write`, because GitHub Packages authenticates via `GITHUB_TOKEN`. Request OIDC only when a registry/cloud provider uses trust federation.

**Before real publishing:** the project POM sits at `1.0.0-SNAPSHOT` with placeholder `OWNER/REPO`. On the release commit, bump to `1.0.0` and set the real registry URL. Only then can the publish workflow pass the version guard and reach the registry. This is intentional: compile/test run immediately, while publishing requires explicit setup and real permissions.

### 7.3. Why Run `clean deploy` Instead of `skipTests`?

In the default lifecycle, `mvn deploy` runs compile, test, and package before uploading. With three unit tests, any test failure blocks deployment. Never add `-DskipTests` just to save a few minutes in an official release flow unless equivalent verification already ran on **the exact tagged commit**.

Large production pipelines can split build/verify and publish into separate jobs, provided verified/signed artifacts with provenance transfer cleanly across the boundary without rebuilding from untrusted PR data or sharing mutable caches. Splitting jobs must never break the verification chain.

### 7.4. GitHub Packages vs. Maven Central

This example uses `https://maven.pkg.github.com/OWNER/REPO` and `GITHUB_TOKEN`. For Maven Central today, you need **Central Portal Publishing** or a supported publisher integration, a verified namespace account, dedicated tokens, and required signatures/metadata. **Never copy `packages: write` and a GitHub Packages endpoint and claim you are publishing to Maven Central.**

## 8. Maven `settings.xml` and Server IDs: Where Do Secrets Live?

### 8.1. `distributionManagement` Declares the Destination, Not Passwords

In `pom.xml`:

```xml
<distributionManagement>
    <repository>
        <id>github</id>
        <url>https://maven.pkg.github.com/OWNER/REPO</url>
    </repository>
</distributionManagement>
```

`<id>github</id>` identifies the repository. To authenticate uploads, Maven Deploy Plugin looks for a `<server>` entry with the matching `id` in Maven `settings.xml`.

### 8.2. Maven Settings Generated by `setup-java`

Equivalent conceptual structure (illustrative only):

```xml
<settings>
    <servers>
        <server>
            <id>github</id>
            <username>${env.GITHUB_ACTOR}</username>
            <password>${env.GITHUB_TOKEN}</password>
        </server>
    </servers>
</settings>
```

**This fragment illustrates server credentials**, not a file to commit into the source repository. With `setup-java@v6`, `server-username-env-var` and `server-password-env-var` pass the **names** of environment variables referenced by settings, which the publish job supplies at runtime. `${env...}` represents Maven environment property syntax, distinct from GitHub expression syntax `${{ ... }}`.

Important points:
- A POM may be public, yet tokens must stay private.
- Never pass secrets via `-Dpassword=...` where logs or process lists expose them.
- Match server IDs accurately: `github` is not `releases`.
- GitHub Packages enforces separate package ACLs; missing package permissions cause 403 even with a valid token.
- For org/personal secrets, use properly scoped environment/repository secrets.
- Never pass a broad personal access token into PRs merely to resolve public dependencies.

### 8.3. How Does OIDC Differ from Static Secrets?

OpenID Connect lets a workflow with `id-token: write` request a short-lived identity JWT from GitHub and exchange it for cloud/registry credentials **when the provider supports federation**.

```yaml
permissions:
  contents: read
  id-token: write
```

This **fragment applies strictly to jobs authorized for OIDC**, never the PR workflow here. `id-token: write` alone **grants zero permissions on cloud resources**; the cloud IAM trust policy must constrain repository, ref/tag, environment, audience, and role scope. If a trust policy accepts any PR/fork or grants overly broad roles, OIDC can still be abused.

GitHub Packages in this lesson uses `GITHUB_TOKEN` (`packages: write`) and needs no OIDC. When integrating AWS/Azure/GCP or trusted-publishing registries, follow provider flows and minimize token lifetimes and scopes.

### 8.4. Secrets Are Normally Withheld from Forked PRs—With Policy Exceptions

GitHub withholds repository/organization secrets from forked `pull_request` workflows by default, yet org/repo admins can toggle settings for forked workflows. Security reviews must never stop at "GitHub is safe by default"—verify:
- repo/org Actions default permissions;
- workflow/job `permissions` blocks;
- fork PR policies;
- secret scopes and environment protection rules;
- self-hosted runner network/IAM privileges;
- workflow triggers and checkout refs.

**Explicit YAML configs and external repo/org policies are two complementary layers.**

## 9. Attack Scenarios and Mitigations

### 9.1. A PR Adds a Maven Plugin Running at `validate`

A PR edits `pom.xml` to bind a Maven plugin goal executing commands at `validate`. The pipeline invokes `mvn verify`, executing that goal **before unit tests even start**.

**If the PR runner holds a Maven publish secret:** the attacker can exfiltrate it.  
**If the PR runner holds only a read-only token, zero secrets, and restricted internal networking:** impact is much smaller, though the PR job could still abuse compute, alter its own workspace, influence caches, or read whatever resources the runner can reach.

Mitigations:
- keep publish credentials completely out of PR jobs;
- use ephemeral/isolated runners;
- never run external PRs on privileged self-hosted runners connected to production;
- review plugin executions and `.mvn/extensions.xml`;
- pin actions/toolchains and restrict egress per policy.

### 9.2. `pull_request_target` Checks Out PR Head and Runs Tests

An anti-pattern:

```yaml
on:
  pull_request_target:

permissions:
  contents: write

jobs:
  unsafe:
    runs-on: ubuntu-latest
    steps:
      # Intentionally DANGEROUS example — NEVER copy into real CI:
      - uses: actions/checkout@v7
        with:
          ref: ${{ github.event.pull_request.head.sha }}
          allow-unsafe-pr-checkout: true
      - run: mvn test
```

This snippet is **intentionally unsafe**, not a recommended workflow. `pull_request_target` is a privileged trigger; enabling `allow-unsafe-pr-checkout` and running PR Maven code with write permissions creates a pwn-request vulnerability. In checkout v7, that input name explicitly warns against misuse rather than making it safe.

**Proper handling:** use `pull_request` for building/testing. If you must use `pull_request_target` for labeling/commenting, keep the workflow **metadata-only**, least-privilege, and never execute code from the PR head.

### 9.3. `workflow_run` Downloads a PR-Produced Artifact

A PR pipeline uploads a ZIP containing test outputs or generated scripts. A privileged follow-up workflow downloads and extracts/executes it, assuming "CI PASSED."

Risks:
- The artifact may hold PR-controlled files or scripts.
- Paths may exploit archive traversal (zip slip) if extracted unsafely.
- Build results could be forged to look like PASS.
- Caches or build outputs could be poisoned to smuggle altered binaries into publishing.

Mitigations:
- Treat PR artifacts strictly as **untrusted data**;
- Never execute PR-supplied binaries/scripts in secret-bearing jobs;
- Never promote PR artifact files to release without verified commit/provenance and policy;
- Publish from a **trusted tag**, verifying version/hash and running verification inside the privileged release pipeline;
- Keep PR jobs and publisher jobs on isolated runners/workspaces.

### 9.4. Cache Poisoning

Maven caches like `~/.m2/repository` hold JARs and plugins. If an untrusted PR job can write into a cache later restored by a release job, an attacker can feed altered cached artifacts to the privileged job.

GitHub provides cache access scoping for low-trust triggers, yet you should still:
- forbid shared cache writes between PRs and releases in the same trust domain;
- never override `cache-mode: write` on low-trust triggers without review;
- scope keys and restore policies properly;
- sign/verify artifacts and enable strict checksums;
- never treat a PR-populated cache as an approved artifact source for releases.

The sample workflow **omits dependency caching** to minimize variables; production workflows can add caching after reviewing risks.

### 9.5. Self-Hosted Runners with Internal Cloud Privileges

Even with `GITHUB_TOKEN` set to `contents: read`, a self-hosted runner may:
- carry an IAM instance role or cloud credentials;
- mount the Docker socket;
- have SSH keys on its filesystem;
- reach internal registries, VPCs, or services;
- retain processes or caches from previous jobs.

Thus `permissions` is not a full sandbox. For untrusted PRs, prefer GitHub-hosted runners or **ephemeral** self-hosted runners that are network-isolated with zero privileged cloud roles. Never run public PRs on production-connected runners.

### 9.6. A Trusted Tag Can Still Point to Unreviewed Code

A maintainer pushes tag `v1.0.0` from an unmerged/unreviewed commit and publishes a release. A workflow listening to `release.published` with `packages: write` runs even though source review was bypassed.

Controls needed:
- branch protection and required checks;
- protected tag rules;
- restricted permissions to create tags/releases;
- optional commit ancestry checks against protected `main`;
- environment approvals and trusted reviewers;
- immutable package policies and provenance.

**A tag format guard does not replace source trust.** It only prevents POM version and tag name drift.

## 10. Auditing Permissions Inside YAML and Outside GitHub UI

### 10.1. Permissions to Verify Explicitly

| Item | PR verify | Publish job |
| --- | --- | --- |
| `contents` | `read` | `read` |
| `packages` | `none` | `write` if using GitHub Packages |
| `id-token` | `none` | `none` in example; `write` only if using OIDC |
| `pull-requests` | `none` | `none` |
| `issues` | `none` | `none` |
| `deployments` | `none` | Add only if workflow calls deployment API |
| Repository secrets | Never inject publisher secrets | Supply only approved secrets |
| Environment secrets | None | Only behind protection rules |
| Self-hosted privileged runner | No | Only per audited policy |
| Maven deploy | Strictly no | Only from trusted release sources |

When `permissions` lists specific scopes, GitHub sets remaining scopes to `none` per Workflow Syntax. However, **external credentials** (e.g., AWS instance roles, PATs, pre-placed Maven tokens in settings files) **are not automatically restricted** by GitHub's `permissions` block.

### 10.2. Branch Protection / Rulesets

A repository should require:
- minimum PR reviews before merging;
- required CI status check `verify`;
- blocks on force pushes and tag deletions;
- protection on release tags;
- CODEOWNERS review for `pom.xml`, `.mvn/`, `.github/workflows/`, and release scripts;
- independent approvers on publish environments where supported by plan.

Checking YAML inside a PR alone cannot stop a compromised maintainer, yet it prevents accidental privilege escalation.

### 10.3. Publisher Approvals and Race Conditions

If multiple publish jobs target the same GAV:
- configure the environment to allow only one valid release deploy at a time;
- use concurrency groups keyed by tag/version;
- verify the registry version does not already exist to avoid overwrites;
- verify tag/commit checksums and deployment state;
- after a timeout or HTTP 409, **never blindly retry the same version**.

In Maven Central, published artifacts are immutable. In GitHub Packages and internal registries, policies vary; organizations should still forbid overwriting the same GAV to preserve reproducibility.

### 10.4. Never Grant `write-all` Just to Fix a 403 Error

When `mvn deploy` returns 403, distinguish:
- missing `packages: write`;
- package registry denies writes from this repository;
- wrong `distributionManagement` URL;
- mismatched `settings.xml/server/id`;
- token scope/repo restriction;
- protected environment awaiting approval;
- registry requires different credentials (Maven Central vs. GitHub Packages);
- version already exists or violates immutability policy.

**Never fix it by granting `write-all` to PR and publish workflows.** Permission increases require explicit justification and minimal scope.

## 11. GitLab CI / Jenkins: Same Principles, Different Permission Names

### 11.1. GitLab CI

GitLab distinguishes merge request pipelines from tag/release jobs. Audit:
- `CI_JOB_TOKEN` permissions and allowlists (distinct from GitHub's `GITHUB_TOKEN`);
- protected branches/tags and protected CI/CD variables;
- protected environments and deployment approvals;
- `rules` restricting publish jobs to authorized tags/refs;
- forked merge request runner/variable policies, especially when running in the parent project.

**Illustrative routing fragment** (not sufficient for live deploy by itself):

```yaml
stages:
  - verify
  - publish

verify-mr:
  stage: verify
  script:
    - mvn -B -ntp -C clean verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

publish-tag:
  stage: publish
  environment:
    name: maven-release
  script:
    - mvn -B -ntp -C clean deploy
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'
```

**This fragment is unsafe to deploy as-is in production:** add vetted runner images/JDKs, protected tags, protected registry variables/credentials, approvals, and code verification. A tag matching a regex does not prove the source was reviewed.

### 11.2. Jenkins

Jenkins Multibranch Pipelines commonly build PRs from forks/branches. If Jenkins agents hold broad access to credential stores, Docker sockets, or internal networks, PR builds pose severe risk. Separate:
- PR verifier agents with zero publish credentials;
- trusted release branch/tag pipelines on controlled agents;
- Jenkins Credentials Binding scoped strictly to the publish stage, without sharing workspaces with PRs;
- locked resource/repository permissions;
- approvals and auditing.

Never place publisher tokens in the global environment of a `Jenkinsfile` editable by PRs. Treat PR-modified POMs and Jenkinsfiles as untrusted code when executing on agents.

### 11.3. IDEs Do Not Carry Production CI Privileges

Developers running `mvn verify` inside IDEs (IntelliJ IDEA, Eclipse, VS Code) use local settings, caches, and credentials. Never model PR runner permissions after a local IDE setup:
- an IDE may use `~/.m2/settings.xml` containing personal server tokens;
- the IDE may already be logged into private Maven mirrors;
- local workstations hold SSH keys;
- CI PRs need a dedicated, far more restricted credential policy.

If PRs must read private dependencies, consider a **scoped read-only token** for a proxy repository—never a publish token. Only supply it if policy accepts running untrusted code with read access to those packages, as private packages themselves can be sensitive.

## 12. Experiments to Test the Trust Boundary

### 12.1. Verify PRs Cannot Deploy

Open a sandbox fork PR containing the POM and Java files. Confirm the PR workflow:
1. Runs `mvn -B -ntp -C clean verify`.
2. Passes 3 tests.
3. Never runs `mvn deploy`.
4. Lacks `packages: write` and `id-token: write`.
5. Has zero release secrets.
6. Cannot push to Git or create tags.
7. Cannot access privileged self-hosted production runners.

**Never attempt actual token exfiltration to test controls.** Audit job permissions, environment configs, and logs for secret absence. Workflow linters/policy-as-code can verify configuration fields.

### 12.2. Prove `mvn verify` Needs No Deploy Credentials

On a fresh local machine or sandbox runner with only public dependency access, run:

```bash
mvn -B -ntp -C clean verify
java -cp target/classes dev.example.pipeline.ReportFormatter
```

Maven PASSES and Java prints `status:ready`. Even without `GITHUB_TOKEN`, the JAR builds cleanly. This demonstrates **testing requires no publish secrets**. Unauthenticated builds can still download public dependencies.

### 12.3. Test Tag/POM Version Mismatch

Suppose the tag is `v1.0.0` while the POM in that tag remains `1.0.0-SNAPSHOT`. The publish workflow evaluates the POM version with Maven Help Plugin and checks:
- `v1.0.0-SNAPSHOT` ≠ `v1.0.0`;
- the version guard step FAILS;
- `mvn deploy` never runs.

This guard prevents accidentally publishing a SNAPSHOT as a release. It **does not replace** code reviews, tag protections, or registry version checks.

### 12.4. Test Missing `packages` Permission

On a sandbox registry, if the publish job has `contents: read` without `packages: write`, `mvn deploy` to GitHub Packages is denied due to missing write permissions. That is the least-privilege policy working properly, **never a reason to grant write permission to PR jobs**.

Verify this only in an authorized sandbox repository; never intentionally trigger errors or publish junk artifacts in production.

### 12.5. Test the Reviewer / Environment Gate

If your GitHub environment supports required reviewers:
- Create a protected release tag in the sandbox.
- Trigger `release.published`.
- Confirm the publish job pauses awaiting approval.
- Before approval, no package upload occurs.
- Only after approval and verification does upload proceed.

Never confuse writing `environment: maven-release` in YAML with **having required reviewers configured**: environments may be auto-created without protection rules depending on the platform.

## 13. Pipeline Troubleshooting

| Symptom | Common cause | Proper fix |
| --- | --- | --- |
| Forked PR cannot read secret | GitHub intentionally withholds secrets | Design PRs without publisher secrets |
| Forked PR cannot post comments | Token is read-only | Metadata-only job or scoped bot; never grant write to test job |
| PR needs private dependency | Registry requires authenticated reads | Reviewed read-only proxy/token; never a deploy token |
| PR Maven test behaves suspiciously | PR edited POM/plugins/scripts | Treat code as untrusted; isolate runner |
| `pull_request_target` runs PR head | Pwn-request vulnerability | Switch to `pull_request`; never check out PR under secrets |
| `workflow_run` loads PR artifact | Artifact poisoning risk | Never execute PR artifacts in privileged jobs |
| Publish job restores PR cache | Cache poisoning risk | Isolate caches; read-only mode on low-trust triggers |
| Publish step gets 403 | Missing `packages: write`/ACL | Grant permission only in publish job, never PR |
| Publish step gets 401 | Wrong Maven settings credentials/server ID | Match `distributionManagement/id` and settings server |
| Publish gets 404 | Wrong repository URL or package scope denied | Check `OWNER/REPO` and ACLs |
| GitHub Packages returns conflict | Version exists / redeploy blocked | Check artifact state; bump version when needed |
| Maven Central rejects `GITHUB_TOKEN` | Different registry identity | Use Central publisher flow |
| Publish has `id-token: write` yet cloud fails | Wrong OIDC trust/audience/claims | Fix cloud IAM federation; never widen PR perms |
| Release tag mismatches POM | `-SNAPSHOT` or wrong tag | Block publish, cut proper release |
| Published from unreviewed code | Unprotected tags | Enforce branch/tag rulesets, approvals, provenance |
| Checkout/action runtime fails | Outdated self-hosted runner | Upgrade runner per action requirements |
| Java test passes locally, fails on CI | Different JDK/Maven/settings | Align toolchains and dependencies |
| Maven plugin install fails | Wrong repo/mirror/cache | Distinguish `repositories` vs. `pluginRepositories` |
| Upload step skipped tests | `-DskipTests` or wrong workflow condition | Never publish if gates didn't pass |
| Secret appeared in logs | Printed env or unsafe debug flags | Revoke token, restrict logs, improve masking |
| PR ran on self-hosted prod runner | High-privilege runner network/IAM | Separate runner pools with ephemeral isolation |
| Environment didn't wait for review | Protection rules unconfigured / unsupported plan | Add external protection gate beyond YAML |
| Two publish jobs run on same tag | Missing concurrency/idempotency | Lock tag/GAV and verify registry |
| Build ran `verify` thinking it uploaded | `verify` never runs `deploy` | Publish job needs explicit `deploy` |
| Write token still active on PRs | Loose repo/admin settings or secret leak | Tighten org policy, explicit permissions, audit |
| PR-built JAR entered release | Trust boundary crossed between jobs | Rebuild from trusted tag or enforce strong provenance |

## 14. Checklist for Designing Secure Maven CI

### PR Verify

- [ ] Trigger uses `pull_request` for testing PR code.
- [ ] Workflow/job specifies only `contents: read` unless more is justified.
- [ ] Never grant `packages: write`, `id-token: write`, or `contents: write`.
- [ ] Never pass repository/cloud/deploy signing secrets to PRs.
- [ ] Never use publisher `settings.xml` on PR runners.
- [ ] Never use `pull_request_target` to check out and execute PR code.
- [ ] Treat Maven plugins/POMs/scripts as executable code, not passive data.
- [ ] Use ephemeral or isolated runners with zero IAM/internal production access.
- [ ] Prevent PRs from writing cache entries consumed unverified by trusted publish jobs.
- [ ] Confirm tests run > 0 with no unauthorized skips.
- [ ] Require status checks to block merges on failure.
- [ ] Audit forked PR/admin settings to enforce least privilege.

### Publish

- [ ] Trigger uses approved releases or protected tags, never PRs directly.
- [ ] Source tag/commit was reviewed and passed required checks.
- [ ] Protected environments, required reviewers, or equivalent gates are genuinely configured.
- [ ] Only the publish job receives `packages: write` when targeting GitHub Packages.
- [ ] Omit `contents: write` unless the job must create Git releases/tags.
- [ ] Grant `id-token: write` only with a strict OIDC trust policy.
- [ ] `distributionManagement/repository/id` matches the Maven settings server ID.
- [ ] Registry tokens and signing keys never appear in POMs, sources, logs, or PR jobs.
- [ ] Release tag `vVERSION` matches a non-SNAPSHOT POM version.
- [ ] `mvn clean deploy` runs tests before upload (or promotes an equivalently verified artifact).
- [ ] Registry version does not yet exist; immutability/no-overwrite policies are honored.
- [ ] Signing, SBOM, SCA, provenance, and artifact metadata match policy.
- [ ] Untrusted PR artifacts/caches never enter secret-bearing jobs.
- [ ] CI logs, approvals, tag SHAs, and artifact checksums are retained for audit.
- [ ] Runbooks handle timeouts or partial publishes without blind retries.
- [ ] Publisher tokens carry the smallest scope and shortest lifetime practical.

## 15. Self-Check Questions

**Q1.** Why is `mvn verify` on a PR dangerous if deploy secrets are present? Because a PR can modify POMs/plugins/scripts/tests, executing contributor commands inside Maven long before `deploy`.

**Q2.** Do forked GitHub PRs receive repository secrets by default? No, normally not; `GITHUB_TOKEN` is read-only. However, check repo/org policy exceptions.

**Q3.** What does `permissions: contents: read` imply for `packages`? Unlisted scopes default to `none`; `packages: write` is absent.

**Q4.** Can `pull_request_target` be safe for adding labels? Yes, when processing metadata only without running PR head code under a privileged token.

**Q5.** Is `pull_request_target` checking out PR head and running `mvn test` with secrets safe? No; that creates a pwn-request vulnerability.

**Q6.** Why does the publish workflow need `packages: write`? Because Maven Deploy Plugin uploads artifacts to GitHub Packages; a read-only token is insufficient.

**Q7.** Is `contents: write` needed to publish a package from an existing tag? No; if the job only checks out and uploads to a registry, `contents: read` suffices.

**Q8.** When should `id-token: write` be granted? Only in jobs that request an OIDC JWT to exchange for cloud/registry access via a matching trust policy.

**Q9.** Does `id-token: write` automatically grant AWS Administrator rights? No; the cloud/IAM side enforces roles, trust policies, and scopes.

**Q10.** Does Maven read deploy credentials from POM `distributionManagement`? No; the POM declares repository URL/id, while credentials come from `settings.xml`/CI secrets.

**Q11.** If `distributionManagement/id=github` while the settings server ID is `central`, what happens? Maven fails to match credentials for that repo, and deployment typically fails with 401.

**Q12.** Why doesn't the PR job need a Maven deploy token to run the 3 tests? `verify` uploads no artifacts—it only compiles, tests, and packages.

**Q13.** What proves a publish source is trustworthy? Reviewed source commit/tag, protection rules, required CI checks, and approvals; a regex-matching tag name alone is insufficient.

**Q14.** Can `workflow_run` after a passing PR immediately execute a PR-built binary inside a publish job? No; that crosses the trust boundary unless the artifact is strongly verified.

**Q15.** Does `persist-credentials: false` block all ways of accessing `GITHUB_TOKEN`? No; it only prevents checkout from saving credentials on disk—it does not change job token permissions or env vars.

**Q16.** Should production workflows pin mutable major tags indefinitely? Prefer pinning audited full commit SHAs and updating through review.

**Q17.** If GitHub Environments lacks required reviewers on your plan/repo, is writing `environment: release` enough for approval? No; inspect the UI and enforce an equivalent supported gate.

**Q18.** A release triggers from tag `v1.0.0` while the POM says `1.0.0-SNAPSHOT`—should it deploy? No; fail the version guard and cut a valid release.

**Q19.** A PR CI job has only a read-only GitHub token, yet runs on a self-hosted runner with production IAM permissions. Is it safe? No; the runner and network form a separate trust boundary.

**Q20.** `mvn clean deploy` fails after an upload timeout—can you blindly retry the same GAV? Check registry state first to avoid partial double-publishing or overwrites.

## 16. Conclusion

Two Maven pipelines require two distinct **trust domains**:

```text
Pull request from contributor
         |
         v
Untrusted POM + code + tests
         |
         v
Read-only token, no publish secrets, isolated runner
         |
         v
mvn clean verify -> status check -> review/merge
         
Approved source / protected release tag
         |
         v
Environment and tag policy approval
         |
         v
Scoped registry credentials / packages: write
         |
         v
mvn clean deploy -> release artifact -> audit
```

**Rule of thumb:** a PR needs to be **verified**, not **authorized to publish**. A release needs **authorization to publish**, only after code and tags have been reviewed and tested. In GitHub Actions, pair `pull_request` + `contents: read` for PRs, and separate `release.published` + protected environments + `packages: write` for the Maven registry. Never let PR edits inherit write permissions, signing keys, or production secrets.

### Official References for Verification

- [GitHub Actions — Events that trigger workflows, PR from forks](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)
- [GitHub Actions — Workflow syntax and GITHUB_TOKEN permissions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)
- [GitHub Actions — Securely using pull_request_target](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target)
- [GitHub Actions — Compromised runners](https://docs.github.com/en/actions/concepts/security/compromised-runners)
- [GitHub Actions — Dependency caching security](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching)
- [GitHub — Managing environments for deployment](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)
- [GitHub — Publishing Java packages with Maven](https://docs.github.com/en/actions/tutorials/publish-packages/publish-java-packages-with-maven)
- [GitHub — Using OIDC in deployments](https://docs.github.com/en/actions/concepts/security/openid-connect)
- [GitHub — actions/checkout (v7)](https://github.com/actions/checkout)
- [GitHub — actions/setup-java (v6)](https://github.com/actions/setup-java)
- [Apache Maven — Deploy Plugin Usage, server ID and settings](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html)
- [Apache Maven — Deployment transport/security settings](https://maven.apache.org/guides/mini/guide-deployment-transports.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Sonatype Central — Immutability of published components](https://central.sonatype.org/publish/requirements/immutability/)
