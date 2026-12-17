# Publishing and Consuming Maven Packages from a Java Workflow

## 1. Objectives, Real-World Scenario, and Scope

A Java team develops a `checkout-contracts` library containing DTOs, enums, or interfaces shared across multiple microservices. Previously, teams might have copied library source code, created Git submodules, or dropped `.jar` files onto a shared folder. Those approaches make **version traceability difficult**, risk mismatched dependencies, lack access governance, and obscure which commit/build produced an artifact.

**Bitbucket Cloud Packages** supports an **Apache Maven registry**: you can create a Maven package linked to a Git repository, publish artifacts with `mvn deploy`, and consume them in another Java project via `groupId:artifactId:version` coordinates. This workflow connects code reviews, Git tags, Bitbucket Pipelines, the package registry, permissions, build statuses, and team releases.

This lesson belongs to the **Packages and Releases** chapter of the **COLLABORATION_BITBUCKET** module—learning collaborative development on Bitbucket across workspaces, repositories, Git branches, pull requests, code reviews, merge checks, Pipelines, webhooks, runners, and security.

After this lesson, you will be able to:

1. Distinguish a **Git repository**, **Maven artifact**, **Maven package registry**, and **Pipelines build artifact**.
2. Check eligibility for Bitbucket Packages, **pre-create the package** with the right `groupId`, `artifactId`, and linked repository.
3. Choose **Private** or **Internal** and explain Admin/Write/Read permissions on packages.
4. Configure `pom.xml` with `distributionManagement`, build a Java JAR, and publish via `mvn deploy`.
5. Authenticate using an **Atlassian API token** locally and via **`BITBUCKET_PACKAGES_USERNAME` / `BITBUCKET_PACKAGES_TOKEN`** in Pipelines.
6. Configure a consumer project with `repositories` and `dependencies` to pull packages from `https://maven.apkg.io/<workspace-slug>`.
7. Design CI so **PRs only verify**, while publishing runs only from approved versions/commits; ensure Git tags match Maven versions.
8. Distinguish **release** from **SNAPSHOT**, understand caching pitfalls, version collisions, cross-repository permissions, and tracing artifacts back to pipelines.
9. Diagnose HTTP 401/403/404 errors, mismatched `settings.xml` server IDs, uncreated packages, mis-scoped credentials, and unresolvable artifacts.
10. Complete a safe hands-on exercise with a small Java library and a consuming application.

> **Scope:** Intended for **Bitbucket Cloud**, not Bitbucket Data Center or Nexus/Artifactory endpoints. Atlassian announced Maven and npm support in Bitbucket Packages in **April 2026**. Workspaces, repos, Maven coordinates, and versions in this guide are **hypothetical**, not pre-existing packages. Never run `mvn deploy` against a real registry without owner authorization.

## 2. Four Components to Distinguish

| Component | Where Is It Managed? | Primary Function |
| --- | --- | --- |
| **Git repository** | Bitbucket Cloud repository. | Stores Java source, `pom.xml`, scripts, `bitbucket-pipelines.yml`, and commit/PR history. |
| **Maven coordinates** | `pom.xml`: `groupId`, `artifactId`, `version`, `packaging`. | Uniquely identifies an artifact within the Maven ecosystem. |
| **Bitbucket Maven package** | Bitbucket **Packages** at workspace/project/repository level; **linked to one repository**. | Holds base versions/versions and enables upload/download via the Maven registry. |
| **Pipelines artifacts** | Build files stored by a Pipeline step for passing/downloading. | Supports short-term step/build needs; **does not automatically become a Maven package version** usable as a `dependency` by other services. |

Hypothetical example:

~~~text
Workspace slug: team-learning
Source repository: checkout-contracts
Maven registry URL: https://maven.apkg.io/team-learning

groupId:    vn.example.checkout
artifactId: checkout-contracts
version:    1.2.0
packaging:  jar

Maven coordinate:
  vn.example.checkout:checkout-contracts:1.2.0

Local Maven build output:
  target/checkout-contracts-1.2.0.jar
~~~

**Do not confuse:** `target/checkout-contracts-1.2.0.jar` is a local build output; it becomes a consumable version in **Bitbucket Packages** only after **successfully publishing** to the registry and being stored/served there.

~~~mermaid
flowchart LR
    SRC["Bitbucket repository<br/>Source + pom.xml"] --> PR["Pull request<br/>Review + test"]
    PR --> MERGE["Approved commit/tag"]
    MERGE --> CI["Bitbucket Pipelines<br/>mvn verify → mvn deploy"]
    CI --> REG["Bitbucket Packages<br/>Maven registry"]
    REG --> CON["Consumer service<br/>Maven dependency"]
    CI --> TRACE["Pipeline run / Commit SHA"]
    TRACE --> REG
~~~

Sources: [Atlassian — Bitbucket Packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/) and [Atlassian — Apache Maven registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/).

## 3. Prerequisites and Permission Model

### 3.1. Check Availability Before Writing YAML

Per Atlassian docs, Bitbucket Packages is currently available to workspaces on **Standard or Premium** plans with plan-based storage/bandwidth limits. Atlassian's Maven/npm launch post noted **monthly paid workspaces** and excluded **personal workspaces** from Packages onboarding at announcement time. Organizations should verify activation status, entitlements, and actual pricing in workspace administration before adopting.

Steps:

1. Open your team's Bitbucket Cloud workspace and verify plan/Packages availability.
2. Identify the repository that will own the source/package and its responsible owner.
3. Verify the **Packages** section appears at the workspace/project/repository level.
4. If Packages is missing, check plan eligibility and activation state; **do not assume** Bitbucket's Maven registry exists on every Free/personal workspace.
5. Plan for storage/network limits and lifecycle policies, especially if pipelines generate many SNAPSHOT versions.

### 3.2. A Package Is Linked to **One Repository**

Bitbucket Packages uses a **workspace** namespace; each package is **linked to one repository**, and package permissions derive from that repository's permissions. Per documentation:

| Role on Linked Repository | Package Actions |
| --- | --- |
| **Admin** | Can **create a package** attached to the repository and delete the entire package, alongside other roles. |
| **Write** | Can **publish** and delete versions per permissions. |
| **Read** | Can **consume** published packages. |
| **No permission** | Cannot read private packages by default. Requires explicit permission or admin-configured Internal mode. |

**Creating the package is a separate step before uploading versions.** Adding `distributionManagement` and running `mvn deploy` does not substitute for registering the package name under the right repository in the Bitbucket UI.

### 3.3. Private and Internal Differ

| Mode | Who Can Consume? | Who Retains Publish/Delete Rights? |
| --- | --- | --- |
| **Private** (default) | Users with access to the linked repository. | Per repository Write/Admin roles. |
| **Internal** | Workspace members can view/download the package **without needing access to the source repository**. | Write permissions are not expanded: still requires appropriate repository permissions. |

**Internal does not mean public on the Internet.** External users outside the workspace cannot download it merely because a package is marked Internal. This mode fits libraries shared across teams within the **same workspace** when consumers shouldn't have Read access to sensitive source repositories.

**Separate read and write clearly:** Consumers only need to read packages, not publish. Avoid using Admin credentials to run `mvn dependency:resolve`.

### 3.4. Repository Scope Limitation of Pipelines Tokens

Atlassian injects default variables into every Bitbucket Pipeline step:

~~~text
BITBUCKET_PACKAGES_USERNAME
BITBUCKET_PACKAGES_TOKEN
~~~

They authenticate **natively** with Bitbucket Packages and are **scoped strictly to packages linked to the repository running the pipeline**. If a consumer sits in **another repository**, do not assume the consumer's native token can read the publisher repository's packages—even in the same workspace. Use an identity/API token with **read scope and actual access permissions** matching Private/Internal mode.

Sources: [Atlassian — Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/) and [Atlassian — Pipelines variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/).

## 4. Creating a Maven Package in the Bitbucket UI

Suppose the team wants to publish:

~~~text
Workspace: team-learning
Repository: checkout-contracts
Group ID: vn.example.checkout
Artifact ID: checkout-contracts
Access: Private
~~~

Official steps:

1. On the Bitbucket Cloud navigation bar, click **Create**.
2. Select **Package**.
3. Under **Package type**, select **Maven**.
4. Enter the exact **Group ID**: `vn.example.checkout`.
5. Enter the exact **Artifact ID**: `checkout-contracts`.
6. Under **Repository**, select `checkout-contracts` as the owning repository.
7. Choose **Private** to restrict access to repository members; choose **Internal** only after evaluating workspace-wide consumers.
8. Click **Create**, open the new package, and verify name/type/linked repository/visibility.

Once created, the workspace's Maven registry endpoint is:

~~~text
https://maven.apkg.io/team-learning
~~~

The endpoint path uses the **workspace slug**; do not append `/repository-slug` or Maven artifact path structures in `distributionManagement`. The Maven client constructs request paths from coordinates and Maven repository layout.

**Package name must match `pom.xml`.** If you create `vn.example.checkout:checkout-contracts` yet publish a Maven project with `groupId=vn.example.payment` or `artifactId=checkout-sdk`, do not expect them to route to the same package. Check coordinates, pre-created packages, and write permissions.

### 4.1. Viewing Packages and Versions

Per Atlassian, Packages can be viewed at **workspace**, **project**, or **repository** levels. Open a Maven package name to list **base versions**, then click a base version to inspect specific versions (especially SNAPSHOTs). When debugging a build issue, record the **version, publish timestamp, linked repository, and pipeline/build if shown**, not just a screenshot saying "Package exists."

## 5. Preparing a Java/Maven Library to Publish

### 5.1. Minimal Directory Structure

~~~text
checkout-contracts/
├── pom.xml
├── bitbucket-pipelines.yml
├── ci/
│   └── settings-packages.xml
└── src/
    └── main/
        └── java/
            └── vn/example/checkout/
                └── OrderState.java
~~~

The example library contains just an enum to avoid external dependencies:

~~~java
package vn.example.checkout;

public enum OrderState {
    CREATED,
    PAID,
    CANCELLED
}
~~~

The Java file must sit in the directory path matching `package vn.example.checkout`; Maven's `artifactId` **does not have to** match the Java package name. Real projects have multiple classes and tests; this lab uses a minimal example to focus on the artifact flow.

### 5.2. Publisher Library `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example.checkout</groupId>
    <artifactId>checkout-contracts</artifactId>
    <version>1.2.0-SNAPSHOT</version>
    <packaging>jar</packaging>
    <name>Checkout Contracts</name>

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
            <id>bitbucket-packages</id>
            <name>Bitbucket Packages</name>
            <url>https://maven.apkg.io/team-learning</url>
        </repository>
    </distributionManagement>
</project>
~~~

This is a Java 17 project; local/CI environments need **JDK 17+** and a compatible Maven version. `team-learning` is purely a hypothetical workspace. Pinning `maven-compiler-plugin` to a specific version keeps the example stable and **does not imply it is the newest release**. In production repos, pin plugin/dependency versions per security and compatibility policies.

**Why use `distributionManagement`?** It tells Maven **where to publish** when running `mvn deploy`. The `<repositories>` tag (shown in the consumer section) tells Maven **where to search for dependencies to download**. Both serve distinct roles.

### 5.3. Verifying the Local Build Before Publishing

~~~bash
java -version
mvn -version
mvn -B -ntp clean verify
ls -l target/checkout-contracts-1.2.0-SNAPSHOT.jar
~~~

`verify` runs the build/test/verification phases of the Maven lifecycle **without uploading to Bitbucket Packages**. `mvn install` places the artifact into your **local Maven repository** (typically `~/.m2/repository`); **it does not publish to the remote registry**. Only `mvn deploy` triggers the deploy phase and **uploads** per `distributionManagement`.

| Command | Key Outcome |
| --- | --- |
| `mvn compile` | Compiles Java source code. |
| `mvn test` | Runs configured unit tests. |
| `mvn package` | Builds the JAR/WAR per `packaging`. |
| `mvn verify` | Runs up to the verify phase without publishing packages. |
| `mvn install` | Installs the artifact into local `~/.m2/repository`. |
| `mvn deploy` | Publishes artifact and POM/metadata to the configured **remote repository**. |

**CI rule:** Unapproved PRs/pushes typically run `verify`, not `deploy`. Here, `deploy` means **Maven artifact publishing**, not deploying an application to production servers.

Sources: [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html) and [Atlassian — Working with Apache Maven registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/).

## 6. Authentication and Credential Protection

### 6.1. Local Machines: Scoped Atlassian API Tokens

Per Bitbucket Packages documentation:

1. Open the Atlassian API tokens management page for an authorized account.
2. Create an **API token with scopes**, setting a name and expiration date.
3. Select `read:package:bitbucket` to **consume**.
4. If the user is authorized to **publish**, add `write:package:bitbucket`.
5. Confirm the account holds **Read/Write/Admin on the linked repository**, or read access under Internal mode.
6. Store the token in a secret manager/secure environment variable; **never commit it** to `pom.xml` or Git.

An API token **cannot elevate privileges** beyond the account/repository permissions. A write-scoped token on an account lacking Write permission cannot publish. Conversely, Admin accounts should still use **Read-only** tokens for consumers.

When used with a Maven repository, Maven sends the Atlassian API token via HTTP authentication configured in `settings.xml` (username is the **Atlassian email**, password is the **API token**), rather than arbitrary `Bearer` headers. If the token expires or lacks scopes, Maven reports 401/403.

### 6.2. Local `settings.xml`: Server IDs Must Match

Never put real tokens in committed files. On a local machine, configure `~/.m2/settings.xml` (with restricted file permissions) using **Maven environment variable interpolation**:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <servers>
        <server>
            <id>bitbucket-packages</id>
            <username>${env.BB_PACKAGES_USER}</username>
            <password>${env.BB_PACKAGES_TOKEN}</password>
        </server>
    </servers>
</settings>
~~~

Before running Maven, supply both variables via an organization-approved shell/secret tool:

~~~bash
# Shell environment pseudocode; never copy real tokens into docs.
# BB_PACKAGES_USER  = Atlassian email with package access
# BB_PACKAGES_TOKEN = API token with required scopes
test -n "$BB_PACKAGES_USER"
test -n "$BB_PACKAGES_TOKEN"
mvn -B -ntp -s "$HOME/.m2/settings.xml" clean verify
~~~

Here `test -n` only verifies **variables are set**, without printing values. The `settings.xml` sample contains **env reference placeholders**, not literal tokens. Maven resolves credentials from the process environment at runtime; if unset, publish/consume fails.

**Match IDs exactly:**

~~~text
settings.xml:
    <server><id>bitbucket-packages</id>...</server>

publisher pom.xml:
    <distributionManagement><repository><id>bitbucket-packages</id>...

consumer pom.xml:
    <repositories><repository><id>bitbucket-packages</id>...
~~~

If IDs differ, Maven will not attach the credentials to registry requests, even if the token and URL are valid.

### 6.3. Bitbucket Pipelines: Prefer Native Authentication

In **Bitbucket Pipelines of the package's linked repository**, Atlassian provides:

~~~text
BITBUCKET_PACKAGES_USERNAME
BITBUCKET_PACKAGES_TOKEN
~~~

These form the **authentication pair for Bitbucket Packages**, distinct from `BITBUCKET_STEP_OIDC_TOKEN` and Git clone tokens, and **do not automatically grant access to other repositories**.

A `ci/settings-packages.xml` file can be **safely committed when it contains only env references and zero real secrets**:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <servers>
        <server>
            <id>bitbucket-packages</id>
            <username>${env.BITBUCKET_PACKAGES_USERNAME}</username>
            <password>${env.BITBUCKET_PACKAGES_TOKEN}</password>
        </server>
    </servers>
</settings>
~~~

Pipelines resolves the variables **when Maven runs**, avoiding storing tokens in Git. Never print values in logs, never copy substituted settings files into artifacts, and never embed secrets in URLs or command arguments.

### 6.4. Dangerous "Debugging" Practices

**Never** do the following:

~~~text
Print the entire environment via printenv/env.
Enable shell tracing or Maven -X with live tokens without log controls.
Put API tokens into https://username:token@... URLs and commit them.
Put tokens inside pom.xml, bitbucket-pipelines.yml, or Gradle build.gradle.
Save a settings.xml containing real tokens in Pipelines artifacts/cache.
Paste tokens into PR comments, Jira, Slack, or screenshots.
Use an Admin account token just for a consumer to download a JAR.
~~~

If exposure is suspected, **revoke the token and generate a new one in Atlassian Account**; merely editing CI variables/files does not invalidate an old token. Also audit logs, artifacts, caches, repo permissions, and apps that held the token.

Sources: [Atlassian — Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/), [Apache Maven — Settings Reference](https://maven.apache.org/settings.html).

## 7. Publishing Packages with Maven

### 7.1. Controlled Publishing Sequence

Once the **package exists** in Bitbucket and the actor holds Write permission:

1. Verify `groupId`/`artifactId` in `pom.xml` match the created package.
2. Verify `distributionManagement.repository.url` is `https://maven.apkg.io/<workspace-slug>`.
3. Verify `settings.xml` has `server.id` matching `bitbucket-packages` without leaking credentials.
4. Run `mvn -B -ntp clean verify` and review test, vulnerability, and licensing checks.
5. Only when authorized to publish, run:

~~~bash
mvn -B -ntp -s "$HOME/.m2/settings.xml" clean deploy
~~~

6. Open **Bitbucket → Packages → package → base version/version** and verify the version appeared.
7. Record the source commit SHA, Maven version, and Pipeline run/build ID if published via CI.
8. Use an independent consumer to download **that exact version** and verify its class API; never trust exit code 0 from upload alone.

`clean deploy` executes the build lifecycle and then uploads. Never unconditionally rerun `deploy` for the same release version merely as a "check" if policy requires **immutable artifact versions**.

### 7.2. Which Files Are Typically Published?

For standard `packaging=jar` projects, `mvn deploy` uploads at least the JAR artifact alongside its POM and Maven repository layout metadata. Depending on plugins/configuration, **sources JARs, Javadoc JARs, and checksums/signatures** may also be included. Local `target/*` files are not uploaded automatically in bulk; configure attachments/classifiers only when genuinely needed.

**Maven coordinates differ from repo names:** Maven resolves by `groupId` + `artifactId` + `version` plus optional classifier. If you rename `artifactId` in `pom.xml`, consumers pinned to the old coordinates **will not automatically pick up the new library**.

### 7.3. Release Versions vs. SNAPSHOTs

| Type | Example | Meaning |
| --- | --- | --- |
| **Snapshot** | `1.2.0-SNAPSHOT` | Under active development; can publish multiple builds as timestamped snapshot versions. |
| **Release** | `1.2.0` | Stable version that consumers can pin deterministically. |
| **Git tag** | `v1.2.0` | Marks an approved Git commit; **does not auto-publish Maven artifacts**. |
| **Bitbucket package version** | `1.2.0` or specific snapshot version. | Stored object in the package registry; publish actions can be traced. |

Bitbucket's Maven registry groups versions under **base versions**, especially for `-SNAPSHOT`. Maven also caches metadata/snapshots; consumers may need `-U` or appropriate snapshot update policies to fetch newer builds.

**Recommended policy:** Never overwrite or upload different bytes under the same **release version**. Even if the UI permits deleting a version, deletion **does not prove** immutability enforcement; treat published releases as fixed and bump the version for fixes.

Sources: [Atlassian — Working with the Apache Maven registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/) and [Apache Maven — POM Reference](https://maven.apache.org/pom.html).

## 8. Consuming a Maven Package from Another Java Project

### 8.1. Consumer Scenario

Suppose service `checkout-api` wants to use the `OrderState` enum from the published package:

~~~text
Publisher repo: checkout-contracts
Consumer repo:  checkout-api
Package:        vn.example.checkout:checkout-contracts:1.2.0
Registry:       https://maven.apkg.io/team-learning
~~~

**Prerequisite:** Version `1.2.0` must **actually be published** and the consumer must have download permissions. If only `1.2.0-SNAPSHOT` was published while the dependency specifies `1.2.0`, Maven **will not automatically fall back to SNAPSHOT**.

### 8.2. Consumer `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example.service</groupId>
    <artifactId>checkout-api</artifactId>
    <version>0.1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <repositories>
        <repository>
            <id>bitbucket-packages</id>
            <name>Bitbucket Packages</name>
            <url>https://maven.apkg.io/team-learning</url>
            <releases>
                <enabled>true</enabled>
            </releases>
            <snapshots>
                <enabled>true</enabled>
            </snapshots>
        </repository>
    </repositories>

    <dependencies>
        <dependency>
            <groupId>vn.example.checkout</groupId>
            <artifactId>checkout-contracts</artifactId>
            <version>1.2.0</version>
        </dependency>
    </dependencies>
</project>
~~~

`<repositories>` tells Maven **where to find the artifact**. `<dependencies>` tells Maven **the exact coordinate/version** to resolve. Having `server.id=bitbucket-packages` in `settings.xml` tells Maven which credentials to authenticate with.

**Important:** Consuming projects usually **do not need `distributionManagement`** to download dependencies. Accidentally adding `distributionManagement` to a consumer and running `mvn deploy` could unintentionally try to publish `checkout-api` to an unauthorized registry package.

### 8.3. Authentication While Consuming

Locally, use `~/.m2/settings.xml` from Section 6.2 with a **read-only** API token:

~~~bash
test -n "$BB_PACKAGES_USER"
test -n "$BB_PACKAGES_TOKEN"
mvn -B -ntp -s "$HOME/.m2/settings.xml" -U dependency:tree
mvn -B -ntp -s "$HOME/.m2/settings.xml" test
~~~

`-U` instructs Maven to check for snapshot/metadata updates more frequently; it does not make changing an old release version valid. In production builds, **pin release versions** and rely on provenance/checksums/retention rather than forcing updates on unstable SNAPSHOTs.

### 8.4. Using Classes from the Library

Once resolved, the consumer can write:

~~~java
package vn.example.service;

import vn.example.checkout.OrderState;

public final class CheckoutDemo {
    public static void main(String[] args) {
        OrderState state = OrderState.CREATED;
        System.out.println("Current order state: " + state);
    }
}
~~~

**Proper verification:** Source imports the class, Maven builds cleanly, and `dependency:tree` reports `vn.example.checkout:checkout-contracts:jar:1.2.0`. Never assume a package was downloaded from the remote registry simply because `mvn test` passes: the artifact may already sit in the **local Maven cache** from a prior `mvn install`. Use a clean machine/runner or an isolated local Maven repository when proving remote downloads.

### 8.5. Clearing Cache Traps

A misleading scenario:

~~~text
Developer ran mvn install on checkout-contracts version 1.2.0.
checkout-api declares dependency 1.2.0.
Maven finds the artifact right inside ~/.m2/repository.
Build goes green even though Bitbucket Packages never received version 1.2.0.
~~~

To verify publish/consume in a lab, **use a clean runner**, or specify an isolated local Maven repo for a single run (only when authorized and networked):

~~~bash
mvn -B -ntp \
  -Dmaven.repo.local="./target/m2-consumer-lab" \
  -s "$HOME/.m2/settings.xml" \
  dependency:tree
~~~

The local repo path in that command is a lab directory holding downloaded dependencies. Never upload it as an artifact if it contains sensitive configs/credentials. If using an internal mirror or proxy, log actual download paths rather than assuming every request hits `maven.apkg.io` directly.

### 8.6. Fixed Versions vs. Dynamic Versions

| Dependency Declaration | Trade-Off |
| --- | --- |
| `<version>1.2.0</version>` | Explicit, reproducible builds; **recommended for releases**. |
| `<version>1.3.0-SNAPSHOT</version>` | Picks up newer development builds; requires update policies and source governance. |
| Version ranges or dynamic versions | Makes builds depend on metadata/cache timing; unsuitable for repeatable releases. |
| `dependencyManagement`/BOM | Aligns versions across Maven modules; still requires trusted sources and provenance. |

Never use `LATEST`/`RELEASE` as a substitute for intentional version management; specify exact approved versions for deployment.

Sources: [Atlassian — Maven registry: installing](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/) and [Apache Maven — Introduction to Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html).

## 9. Equivalent Gradle Workflow (for Gradle Java Teams)

Bitbucket's Maven registry **does not force every project to use the Maven CLI**: Atlassian also supports **Gradle** clients. Even when built with Gradle, the package still carries Maven `groupId:artifactId:version` coordinates.

### 9.1. Gradle Groovy DSL — Publish

Example Gradle library with Java source and pre-created package:

~~~groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'vn.example.checkout'
version = '1.2.0'

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifactId = 'checkout-contracts'
        }
    }
    repositories {
        maven {
            name = 'BitbucketPackages'
            url = uri('https://maven.apkg.io/team-learning')
            credentials {
                username = System.getenv('BB_PACKAGES_USER') ?:
                           System.getenv('BITBUCKET_PACKAGES_USERNAME')
                password = System.getenv('BB_PACKAGES_TOKEN') ?:
                           System.getenv('BITBUCKET_PACKAGES_TOKEN')
            }
        }
    }
}
~~~

With Groovy DSL, Gradle can read read/write credentials from environment variables supplied by the shell or Pipelines. Never commit API tokens into `build.gradle` or `gradle.properties` inside the source repo.

~~~bash
./gradlew test
./gradlew publish
~~~

**Run `publish` only when authorized and release checks are complete**; it uploads artifacts similarly to `mvn deploy`. If the project lacks a Gradle Wrapper, use an organization-approved Gradle installation and record the toolchain version.

### 9.2. Gradle Groovy DSL — Consume

~~~groovy
repositories {
    mavenCentral()
    maven {
        name = 'BitbucketPackages'
        url = uri('https://maven.apkg.io/team-learning')
        credentials {
            username = System.getenv('BB_PACKAGES_USER') ?:
                       System.getenv('BITBUCKET_PACKAGES_USERNAME')
            password = System.getenv('BB_PACKAGES_TOKEN') ?:
                       System.getenv('BITBUCKET_PACKAGES_TOKEN')
        }
    }
}

dependencies {
    implementation 'vn.example.checkout:checkout-contracts:1.2.0'
}
~~~

In Kotlin DSL, use `maven("https://maven.apkg.io/team-learning")` and `credentials { username = ...; password = ... }` in Kotlin syntax. Maven and Gradle consumers share the **same registry URL** while storing dependency/credential settings in their respective tool formats.

**Cross-repo caution:** The native `BITBUCKET_PACKAGES_*` pair only covers packages linked to **the repo running the pipeline**. When Gradle in a consumer repo needs a private/internal package from another repo, supply an authorized read-only actor/API token; never assume native tokens suffice.

Source: [Atlassian — Maven registry: Gradle Groovy/Kotlin publishing and installing](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/).

## 10. Automating Publishing with Bitbucket Pipelines

### 10.1. Separating Verification CI from Release Pipelines

Teams should separate:

| Stage | Example Trigger | Command | Writes to Registry? |
| --- | --- | --- | --- |
| **Pull request** | `pull-requests: '**'`. | `mvn verify`. | **No.** |
| **Push to dev branch** | `branches: develop` (if needed). | `mvn test/verify`, optional SNAPSHOT build per policy. | Not by default. |
| **Approved release** | Git tag `v1.2.0` or custom/manual release process. | Verify tag/version/commit, `mvn deploy`. | **Yes**, with publish permissions. |
| **Consumer CI** | PR/branch/tag of consuming repository. | `mvn verify` with read-only auth. | **Downloads only**, never publishes. |

**Why not publish on every PR?** PRs are iterated frequently, may come from untrusted contributors, or contain unreviewed code. If PR pipelines hold registry write permissions, a contributor could release bad versions or exhaust quotas. Enforce reviews, merge checks, branch restrictions, and dedicated release actors.

### 10.2. CI Maven Settings File Referencing Only Env Vars

In the **publisher repository**, create `ci/settings-packages.xml` as in Section 6.3. Verify the file contains only:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>bitbucket-packages</id>
      <username>${env.BITBUCKET_PACKAGES_USERNAME}</username>
      <password>${env.BITBUCKET_PACKAGES_TOKEN}</password>
    </server>
  </servers>
</settings>
~~~

You do not need to create duplicate repository secured variables with those names just to use **native** authentication inside the publisher repo itself. Those default variables are injected by Bitbucket per Packages docs and scoped strictly to the current repository; **never treat them as workspace-wide credentials**.

### 10.3. Sample `bitbucket-pipelines.yml`: Verify PR, Publish on Tag Push

~~~yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  pull-requests:
    '**':
      - step:
          name: Verify Java pull request
          caches:
            - maven
          script:
            - mvn -B -ntp clean verify

  tags:
    'v*':
      - step:
          name: Publish approved Maven release
          caches:
            - maven
          script:
            - test -n "$BITBUCKET_TAG"
            - test -n "$BITBUCKET_PACKAGES_USERNAME"
            - test -n "$BITBUCKET_PACKAGES_TOKEN"
            - VERSION=$(mvn -q -DforceStdout help:evaluate -Dexpression=project.version)
            - test "v$VERSION" = "$BITBUCKET_TAG"
            - mvn -B -ntp -s ci/settings-packages.xml clean deploy
~~~

**Prerequisites before real-world use:**

1. The registry and package `vn.example.checkout:checkout-contracts` have been created in the target workspace.
2. The repository running the pipeline **is the repository linked to the package**.
3. `pom.xml` specifies `distributionManagement.repository.url` for the right workspace.
4. `ci/settings-packages.xml` is committed **with env references only**, no real API tokens.
5. Tag `v1.2.0` must point to a commit whose POM has `<version>1.2.0</version>`; the example uses `help:evaluate` to verify they match.
6. Developers permitted to create/push Git tags must fall under **release governance**, not allowing "anyone who pushes `v*` to publish."
7. JDK/image, Maven plugins, and dependency versions have been vetted. Never treat `maven:3.9-eclipse-temurin-21` as an immutable pinned image; production should pin/approve images per policy.
8. If other CI triggers or `default`/`branches` pipelines exist, check for overlapping triggers so `deploy` does not run twice.

**Protection level of this example:** `test "v$VERSION" = "$BITBUCKET_TAG"` checks **naming consistency**, **not whether the tag points to a reviewed commit from `main`**, nor does it stop someone with tag push access from pushing a malicious tag. Production repos require approvals, controlled tag creation actors, commit provenance, and vetted release jobs; you may prefer a **manual custom pipeline** with verified parameters/tags rather than automatic tag publishing.

### 10.4. Why Use `clean deploy` in the Release Step?

The Maven lifecycle compiles/tests/packages the project before deploying the artifact. If tests fail, publishing **does not complete**. Add security/license/compatibility checks where required by team release policy; **exit code 0 from `mvn deploy` does not replace security checks**.

**Caution with tag pipelines:** `BITBUCKET_TAG` exists only in tag-triggered contexts; never rely on `BITBUCKET_BRANCH` to guess which branch a tag came from or assume every tag is an approved release.

### 10.5. Tracing Versions Back to Pipelines

Atlassian explicitly notes: **When a version is published using Bitbucket Pipelines native package authentication**, the package version screen can display the **pipeline that published the version**. This aids investigation:

~~~text
Maven coordinate: vn.example.checkout:checkout-contracts:1.2.0
Registry: https://maven.apkg.io/team-learning
Source repo: checkout-contracts
Tag: v1.2.0
Commit SHA: <approved full SHA>
Pipeline run/build number: <actual run ID>
Package version detail: <Bitbucket Packages UI link>
Checksums/SBOM/provenance: <if maintained by organization>
~~~

**Do not equate a pipeline link with an artifact integrity certificate.** Operators must still inspect commits/tags, build logs, test outputs, publish permissions, dependency sources, and—for high-risk apps—sign/verify artifacts per policy.

Sources: [Atlassian — Working with Apache Maven registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/), [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/), [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/).

## 11. Consumers in **Another Repository**: Adjusting Authentication

### 11.1. Why Are Native Tokens Usually Insufficient?

Suppose:

~~~text
Publisher: team-learning/checkout-contracts
Consumer:  team-learning/checkout-api

Package:  vn.example.checkout:checkout-contracts:1.2.0
Visibility: Private
~~~

`checkout-api`'s pipeline has `BITBUCKET_PACKAGES_TOKEN`, yet that native token **is scoped only to packages linked to `checkout-api`**, not packages of `checkout-contracts`. Consequently, `mvn test` in the consumer can receive 401/403/404 when trying to download the JAR, even though the publisher pushed fine with its native token.

**Do not fix this by granting Write/Admin on the publisher repo just to download packages.** Instead:

1. If **Private** is required, grant **Read on the publisher repository** to an approved consumer identity.
2. If the library is shared widely across the **workspace**, a repository admin may consider **Internal**, allowing workspace members to download the package without reading source code.
3. Issue that consumer identity an **Atlassian API token with `read:package:bitbucket`** matching permissions/visibility.
4. Store the email and token in **secured variables** of the consumer repo, e.g., `BB_PACKAGE_READ_USER` and `BB_PACKAGE_READ_TOKEN`.
5. Create a settings file using **env interpolation**, containing no real credentials.

### 11.2. `settings.xml` for Cross-Repository Consumers

Example `ci/settings-consumer.xml` inside `checkout-api`:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <servers>
        <server>
            <id>bitbucket-packages</id>
            <username>${env.BB_PACKAGE_READ_USER}</username>
            <password>${env.BB_PACKAGE_READ_TOKEN}</password>
        </server>
    </servers>
</settings>
~~~

Consumer Bitbucket Pipelines YAML:

~~~yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  pull-requests:
    '**':
      - step:
          name: Verify service with shared Maven dependency
          caches:
            - maven
          script:
            - test -n "$BB_PACKAGE_READ_USER"
            - test -n "$BB_PACKAGE_READ_TOKEN"
            - mvn -B -ntp -s ci/settings-consumer.xml clean verify
~~~

**Important:** An API token in a secured variable can still be read by **code executing inside the step**. If PRs arrive from untrusted contributors, never expose tokens that read private packages to unreviewed scripts. Isolate code sources, triggers, scopes, and CI execution rather than relying solely on log masking.

### 11.3. Does Switching to Internal Give Native Tokens Cross-Repo Access?

**Do not draw that conclusion.** Internal grants **workspace members** read permissions under Bitbucket's model, whereas native Pipelines credentials retain their **own repository scope**. Those are two distinct mechanisms. When a consumer in another repo downloads an Internal library, it still requires **valid authentication and an actor with workspace read access**, such as a read-only API token of a suitable identity.

### 11.4. Consumers Outside the Workspace?

Private/Internal in Bitbucket Packages is not meant for public Internet package distribution. If external customers/partners outside the organization need access, evaluate sharing, licensing, governance, and registry capabilities; use an **organization-approved registry/distribution channel** instead of setting Internal and hoping outsiders can access it.

## 12. SNAPSHOT, Release, and Version Governance

### 12.1. Suggested Lifecycle for a Java Library

~~~mermaid
flowchart TD
    FEAT["Feature branch"] --> PR["PR: mvn verify"]
    PR --> REVIEW["Review + merge checks"]
    REVIEW --> MAIN["Main: approved source"]
    MAIN --> SNAP{"Publish SNAPSHOT per policy?"}
    SNAP -- "Yes" --> DEV["1.3.0-SNAPSHOT: for development environments"]
    SNAP -- "No" --> TAG["Prepare release"]
    DEV --> TAG
    TAG --> V["Pin pom version = 1.3.0"]
    V --> GT["Tag v1.3.0 on approved commit"]
    GT --> DEP["CI mvn deploy"]
    DEP --> REG["Bitbucket Maven package 1.3.0"]
    REG --> USE["Consumer pins 1.3.0"]
~~~

**Actual release steps** depend on your versioning strategy and policy. This diagram does not imply every merge to `main` must publish, nor should every feature branch write to the registry.

### 12.2. When to Use `-SNAPSHOT`?

SNAPSHOTs help services test development builds prior to release. However:

- Multiple timestamped artifacts/metadata can accumulate under the same base version.
- Consumers depending on `1.3.0-SNAPSHOT` can receive different artifacts on subsequent builds.
- Maven local caches and update policies affect which build a consumer sees.
- Proliferating SNAPSHOT versions consumes storage/network; establish retention ownership.
- Never promote unreviewed SNAPSHOTs to production if release policy requires pinned versions.

To pick up new SNAPSHOTs in a lab, `mvn -U` forces metadata updates; **never** treat it as a valid way to mutate a fixed release version.

### 12.3. Release / Semantic Versioning Conventions

Example team convention:

| Library Change | Version Example | Notes |
| --- | --- | --- |
| Compatible bug fix | `1.2.1` | Consumers still need regression tests. |
| Backward-compatible API addition | `1.3.0` | API documentation and migration notes. |
| Incompatible API change | `2.0.0` | Requires release notes and migration plan. |
| Development build | `1.4.0-SNAPSHOT` | Not for stable release usage. |

**Semantic Versioning is a team-chosen convention**, not a rule Bitbucket automatically validates. A `1.2.1` release can still introduce breaking changes if the team skips compatibility testing; reviewers must understand API/ABI and data contracts.

### 12.4. Versions Can Be Deleted, but Never Abuse Deletion

Per Atlassian documentation:

- Users with **Write/Admin** on the linked repository can delete **versions** or **base versions** where allowed.
- Users with **Admin** can delete the **entire Maven package**.
- Deletion has **no direct Undo button**; deleted versions become unfetchable and can break consumer builds.

Once a package is used across services, delete only after evaluating dependencies, retention/legal holds, vulnerability response, rollbacks, storage, and notifying consumer owners. **Never delete an old release merely to reuse the same version number for different code.**

### 12.5. Multiple Maven Modules in One Repository

A Java monorepo may look like:

~~~text
checkout-parent/         pom packaging
├── checkout-contracts/  jar packaging
├── checkout-client/     jar packaging
└── checkout-bom/        pom packaging
~~~

Each module has its own **`groupId` + `artifactId`**; verify that every corresponding package has been pre-created in Bitbucket before publishing those modules. Running `mvn deploy` at the root can deploy multiple modules (including `pom` aggregators/BOMs), not just one JAR. If permissions or package entries are missing for any module, deployment can fail partway through and cause a **partial publication**.

**Recommendation:** Inventory all packages/versions before running reactor deploys; maintain tests, deployment ordering, and remediation plans for partial module failures. Never assume a multi-artifact deploy is an atomic transaction.

Sources: [Apache Maven — Versioning](https://maven.apache.org/pom.html) and [Atlassian — Maven package versions](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/).

## 13. Supply-Chain Security and Release Traceability

### 13.1. "Published Version" Does Not Equal "Safe Artifact"

A Maven artifact can succeed in `mvn deploy` yet carry risks:

- Built from an unreviewed commit or untrusted Git tag.
- Bundles dependencies with CVEs or unapproved licenses.
- Pulls dependencies from uncontrolled Maven mirrors/repositories.
- Untrusted Maven scripts/plugins execute with publish tokens.
- Secrets or customer data packaged into JARs/POMs/sources.
- Overwrites or deletes versions depended upon by consumers.
- Publishes an artifact different from what PR/release CI tested.
- Sets Internal registry access broader than data-sharing policy allows.

A release pipeline should verify **source code, actor, package coordinates/version, toolchain, dependencies, test results, registry permissions, and artifact contents** prior to publishing. For stricter requirements, apply SBOMs, checksums/signatures, build provenance, and policy enforcement tools.

### 13.2. Four Links to Record

| Information | Why It Matters |
| --- | --- |
| **Git commit SHA/tag** | Pinpoints exact source code behind the artifact, unlike moving branch names. |
| **Pipelines run/build ID** | Identifies exact job, toolchain, logs, and test execution. |
| **Maven coordinates + registry version** | Identifies exact JAR/POM downloaded by consumers. |
| **Checksums/signatures/SBOM (if present)** | Supports verifying artifact integrity, composition, and origin. |

Atlassian supports linking a **package version to its publishing pipeline** when using native Pipelines authentication. However, a pipeline link does not replace **hash or signature verification**. Someone with Write/Admin can still modify package/version states per registry capabilities; governance and auditing must operate alongside the UI.

### 13.3. Maven Dependency Confusion and Repository Precedence

If identical coordinates exist across multiple registries, `repositories`/mirrors configurations can make Maven pull artifacts from an **unexpected source**. To mitigate:

1. Consistently use organization-owned `groupId` namespaces.
2. Audit Maven `settings.xml`, `mirrors`, repository URLs, and proxies.
3. Avoid publishing the same `groupId:artifactId:version` with **different contents** across registries.
4. Restrict publish access on internal registries; review changes to POM/Gradle repository configs.
5. Pin dependencies/versions and verify checksums/signatures per policy.
6. In labs, use clean local Maven repos and verify exact registry responses.

Never claim **Maven always prefers Bitbucket Packages just because its URL appears first**: Maven applies mirrors, repository resolution order, dependency management, and caches; inspect the effective configuration in your target environment.

### 13.4. Secrets in Publishing Pipelines

| Leak Vector | Countermeasure |
| --- | --- |
| `BITBUCKET_PACKAGES_TOKEN` printed via `env`/`set -x` | Never dump environment; keep logs minimal. |
| Personal API token committed in POM/Gradle | Use Maven env interpolation / secured variables; revoke leaked tokens. |
| `settings.xml` containing real token enters artifact/cache | Commit **value-free templates**; never upload credentialed files. |
| Untrusted PR receives publish permissions | Separate PR verification from approved release/tag publishing. |
| Malicious build plugin or dependency | Review versions/sources; restrict permissions and egress. |
| Self-hosted runner holds production secrets | Isolate runners, restrict host/network access, wipe sensitive state. |
| Cross-repo consumer uses writer token | Replace with a **read-only** API token for the right actor. |
| Old release version accidentally overwritten/deleted | Enforce version governance, audits, and tight Write/Admin access. |

**Distinguish OIDC:** `BITBUCKET_STEP_OIDC_TOKEN` is an identity token exchanged for credentials with OIDC-supporting **resource servers**; it **cannot directly replace** `BITBUCKET_PACKAGES_USERNAME` / `BITBUCKET_PACKAGES_TOKEN` for the Maven registry. Do not drop a JWT into `settings.xml` expecting Bitbucket's Maven registry to accept it.

## 14. Operating the Package Registry and Release Permissions

### 14.1. Who Should Be Allowed to Publish?

A sample team model:

| Role | Responsibilities | Recommended Permissions |
| --- | --- | --- |
| **Library developers** | Create branches/PRs, update APIs/tests/POMs. | Git write per workflow; no default permission to publish releases. |
| **Reviewers** | Review compatibility, tests, dependency risks, and version bumps. | PR review/approval per branch policy. |
| **Release maintainer** | Decide tags/versions and approve publishes. | Permissions needed to trigger release workflows. |
| **CI publisher** | Run `mvn deploy` from approved commits. | Write on linked repo; native token if in same repo. |
| **Consumer CI** | Download dependencies to build other services. | Read only; no publish/delete needed. |
| **Repository admin** | Create packages, adjust visibility, govern lifecycle. | Controlled Admin; never used for routine builds. |

**Never treat Git push access as automatic authorization to publish production artifacts.** Review tag rules, triggers, actors, and audits; controls like branch restrictions and merge checks vary by plan and configuration.

### 14.2. Release Checklist for Maven Version and Git Tag

Example preparing `1.2.0`:

~~~text
1. Feature PR tests + code review: PASS
2. pom.xml version: 1.2.0
3. Package pre-created: vn.example.checkout:checkout-contracts
4. Registry target: team-learning
5. Git commit: <approved full SHA>
6. Git tag: v1.2.0 -> exactly approved commit
7. CI release run: <actual pipeline ID>
8. mvn clean deploy: PASS
9. Packages UI version: 1.2.0
10. Consumer download/compile: PASS
11. Release notes & ownership: recorded
~~~

If `pom.xml` has `1.2.0-SNAPSHOT` while the tag is `v1.2.0`, **halt publishing** instead of editing the tag or mutating the version on the fly in CI without review. If the tag points to a different commit than the main release commit, verify the source before letting the registry accept a new build.

### 14.3. SNAPSHOT Cleanup and Accidental Deletion

In the Packages UI, authorized users can delete **versions**, **base versions**, or **entire packages** according to their role. Check beforehand:

- Which versions are actively used by consumers, and do deployments depend on them?
- Do retention policies or rollback needs require keeping older releases?
- Would deleting a version break reproducibility of older builds?
- Are excessive SNAPSHOT versions exhausting storage quotas?
- Are criteria separated for releases, development builds, and flagged vulnerable packages?
- Do deletions or visibility changes require internal notifications and auditing?

**Never delete packages outside lab scope.** During practice, you can simply **describe** the delete buttons and roles without clicking Delete to prove understanding.

### 14.4. How Deleting Repositories/Workspaces Affects Packages

Atlassian warns that deleting a repository causes packages **linked to that repository to become inaccessible**; temporary retention and billing can continue under platform policies. Deleting a workspace also makes its packages inaccessible. Before migrating or deleting a repository, **inventory consumers and version history**, rather than backing up only the Git repository.

**A package registry is not Git commit history.** Backing up Git source does not automatically back up binary artifacts, registry metadata, or consumer dependency availability.

## 15. Publisher and Consumer Troubleshooting Table

| Symptom | Common Cause | Check / Fix |
| --- | --- | --- |
| **Packages** missing in UI | Workspace/plan lacks or hasn't enabled Packages; insufficient view permissions. | Verify Standard/Premium, workspace eligibility, and plan docs. |
| Cannot create Maven package | Lacks Admin role, invalid package name/coordinates, wrong linked repo. | Check Admin rights and enter exact group/artifact. |
| `mvn deploy` returns 401 | Wrong/expired token, wrong credential type, `server.id` mismatch, unset env vars. | Align settings ID, auth, and account without printing tokens. |
| `mvn deploy` returns 403 | Actor/token lacks `write:package:bitbucket` or repo Write permission. | Verify both API token scope **and** repo write access. |
| 404 on publish | Package not **pre-created**, wrong workspace URL, group/artifact mismatch, missing resource, or masked permissions. | Check Packages UI for package and linked repository. |
| POM has `distributionManagement` yet publish fails | Server credentials unconfigured; wrong URL/ID. | Distinguish publish config from settings auth. |
| Ran `mvn install` yet Packages stays empty | `install` writes only to the local repository. | When authorized, run `mvn deploy` and check the UI. |
| `mvn deploy` runs when PR opens | Overly broad trigger (`default` or `pull-requests`) or flawed script. | Separate verification CI from release triggers; restrict publish actors. |
| Tag `v1.2.0` uploads `1.2.0-SNAPSHOT` | POM version not finalized or script skipped version comparison. | Enforce Maven version matching Git tag before deploy. |
| Registry rejects existing version | Release version collision or registry rule; concurrent publishers. | Halt reruns, inspect versions/jobs; never overwrite releases arbitrarily. |
| Consumer reports `Could not find artifact` | Package/version unpublished, wrong coordinates, wrong registry URL, Maven metadata/cache. | Check Packages UI, POM version, settings, cache, and permissions. |
| Consumer gets 401 though publisher succeeded | Consumer lacks read-only token or wrong ID in consumer settings. | Provision consumer auth with `read:package:bitbucket`. |
| Cross-repo consumer fails with native token | `BITBUCKET_PACKAGES_TOKEN` is scoped only to consumer repo. | Use an API token with Read permission matching package visibility/owner. |
| Internal package still returns 403 to outsider | Internal is restricted to **workspace members**. | Verify workspace membership/credentials; Internal is not Public. |
| Consumer works locally yet fails in CI | Local machine has `~/.m2/settings.xml`/cache; CI lacks credentials or repo access. | Compare environments and use a CI settings template. |
| CI green yet registry lacks new version | Pipeline ran only `verify`/`package` or `install`; publish job didn't run. | Inspect release job logs, tag/trigger, and actual `mvn deploy`. |
| Consumer still gets old code after SNAPSHOT publish | Maven local cache or update policy. | Check resolved artifact, test `-U` in lab; never overwrite releases. |
| Cache creates false-positive publish check | Stale local artifact from `mvn install` or prior job. | Test with a clean local repo/runner and real registry path. |
| `maven.apkg.io` unreachable | DNS, TLS/proxy/firewall issue, or wrong workspace slug. | Verify HTTPS URL and networking; never disable TLS verification. |
| Multi-module Maven project publishes only some modules | Not all packages pre-created, differing module permissions/IDs, one module failed. | Inspect reactor logs, pre-create valid packages, handle partial publishes. |
| Gradle `publish` fails while Maven `deploy` works | Gradle repo/auth/publication name/credentials differ from Maven POM. | Inspect Gradle DSL, `maven-publish`, and env variables. |
| Pipeline link exists without known source SHA | Tag/commit/provenance omitted from release records. | Cross-check pipeline run metadata and actual Git SHA. |
| Unable to re-download old release | Version/package/repo/workspace deleted, or permissions/visibility changed. | Check lifecycle history and restore per artifact backup policy. |
| HTTP 429 / quota or storage limits | Rate limits, plan package bandwidth/storage, excessive snapshots. | Measure usage, backoff/retry per response, perform controlled cleanup. |
| Token accidentally printed in logs | Verbose/debug flags, env echo, exposed Maven settings, untrusted scripts/pipes. | Halt job, revoke token, audit artifact/log copies and root cause. |

**Interpreting HTTP status codes in context:** 401 usually indicates authentication; 403 usually indicates authorization; 404 can mean either missing resource **or hidden access**. Never conclude "package does not exist" solely from a 404 without checking permissions, coordinates, and URLs. For unusual errors, log metadata only—never paste access tokens into tickets.

## 16. Lab Exercise: Publishing a Library and Consuming It from a Service

### 16.1. Preparation and Safety Boundaries

Hypothetical environment:

~~~text
Workspace (Standard/Premium, Packages enabled): team-learning
Publisher repo: checkout-contracts
Consumer repo: checkout-api
Maven package type: Maven
Group ID: vn.example.checkout
Artifact ID: checkout-contracts
Version: 1.2.0-SNAPSHOT (lab) / 1.2.0 (simulated release)
Registry: https://maven.apkg.io/team-learning
~~~

**Never** run against production repos/packages. If you lack a Standard/Premium workspace, package-creation rights, or tokens, complete the lab by authoring the sample POM/YAML and documenting expected outcomes; record **`NOT RUN`** for unauthorized steps rather than fabricating publish results.

Instructors should provide a lab repository authorized for Packages testing; never ask learners to use company production Admin rights or personal secrets.

### Part A — Create Package with Exact Coordinates

1. Verify the workspace has Packages and the creator holds **repository Admin**.
2. Choose **Create → Package → Maven**.
3. Enter groupId `vn.example.checkout`, artifactId `checkout-contracts`.
4. Link publisher repo `checkout-contracts`.
5. Choose **Private** and explain why consumers need Read.
6. Open package details and record **non-secret metadata** (coordinates, repo, access).
7. To simulate workspace-wide sharing via Internal, switch visibility only with owner approval and document the read-permission impact.

### Part B — Build the Java Library

1. Create the directory structure from Section 5.1 and `OrderState.java`.
2. Create `pom.xml` in the publisher repo from Section 5.2, updating the workspace slug.
3. Check the Java/Maven runtime.
4. Run `mvn -B -ntp clean verify`; confirm `target/checkout-contracts-1.2.0-SNAPSHOT.jar`.
5. Commit source and POM, open a PR to `main`, and request review per team workflow.
6. **Do not publish from the PR**: this step prepares the package.

### Part C — Configure Credentials for Publishing

If the publisher repo uses Bitbucket Pipelines:

1. Commit `ci/settings-packages.xml` with **env references** per Section 6.3.
2. Create `bitbucket-pipelines.yml` with a PR verification step (or adapt Section 10 and run only authorized stages).
3. Verify native `BITBUCKET_PACKAGES_USERNAME`/`BITBUCKET_PACKAGES_TOKEN` are used in the step **without printing values**.
4. For lab snapshot/manual publishing, an authorized user runs `mvn -s ci/settings-packages.xml deploy` on a reviewed commit via the team-approved release flow.
5. If publish permissions are unavailable, record `NOT RUN — publisher permission unavailable`.

If publishing from an authorized **local machine**:

1. Create an API token with `read:package:bitbucket` and `write:package:bitbucket` per docs.
2. Place username/email and token in env/secret manager.
3. Configure `~/.m2/settings.xml` with references, no literal values.
4. Run `mvn -B -ntp -s "$HOME/.m2/settings.xml" clean deploy` strictly against the **lab package** and right version.

### Part D — Verify the Package Appeared in the Registry

1. Open Packages inside the publisher repo.
2. Locate `vn.example.checkout:checkout-contracts`.
3. Open base version `1.2.0-SNAPSHOT` or the authorized release version.
4. Record timestamped versions if SNAPSHOT and the publishing pipeline link (if native).
5. Cross-check Git commit/build ID/source against version metadata.
6. Never declare success based solely on the local file in `target/`.

### Part E — Consume from Another Java Repository

1. Create consumer repo/project `checkout-api` with `pom.xml` from Section 8.
2. Specify the **exact published version**; if the lab published only `1.2.0-SNAPSHOT`, adjust the dependency accordingly.
3. Grant the consumer actor **Read** or workspace Internal read access per policy.
4. Use a **read-only API token** in local settings or consumer CI secured variables.
5. Create `CheckoutDemo.java` importing `vn.example.checkout.OrderState`.
6. With a clean Maven local cache, run `mvn -s ... dependency:tree` and `mvn test`.
7. Record the resolved artifact coordinate, registry URL, build result, and credential mechanism (name only, **never values**).

### Part F — Verify Common Failure Modes (Paper Exercise if Unauthorized)

| Hypothetical Change | Expected Outcome | Explanation |
| --- | --- | --- |
| Consumer specifies `<version>1.2.0</version>` when only SNAPSHOT exists | Release not found. | Release and SNAPSHOT are distinct coordinates. |
| Consumer uses `<repository><id>wrong-id</id>` | Maven skips `bitbucket-packages` credentials. | Settings server ID must match repository ID. |
| Publisher changes `groupId` without updating Bitbucket package | Upload fails or mismatches package. | Must create a new package matching the new coordinates. |
| Repo B uses native token to read Private package linked to repo A | Cross-repo access denied by default. | Native Pipelines token belongs solely to repo B. |
| Run `mvn install` on publisher | Local JAR built; registry untouched. | Only `deploy` publishes remotely. |
| PR runs `mvn deploy` with writer credentials | Risk of releasing unreviewed code. | Separate publish from verify; protect triggers. |
| Rerun tag `v1.2.0` on different code | Release collision / integrity risk. | Never reuse release versions; bump version. |

Do not intentionally spam bad credentials or floods of requests at real registries to satisfy the lab. If you ran a valid negative test, record observed HTTP/error details; otherwise record **EXPECTED ONLY**.

### Part G — Clean Up Environment and Write Report

1. Do not delete versions/packages if other labs still depend on them.
2. Revoke lab API tokens when no longer needed, or ensure expiry/ownership are set.
3. Remove temporary secret-bearing files from source/build directories if any exist.
4. Verify no `settings.xml` containing real passwords was committed.
5. Write a report comparing source, package, registry, and consumer.

### 16.2. Report Template

~~~text
Workspace / plan / Packages enabled: ...
Publisher repository: ...
Consumer repository: ...
Maven coordinates: groupId:artifactId:version
Publisher source commit SHA: ...
PR review/merge checks: PASS / FAIL / NOT RUN
POM distributionManagement URL and server ID: ...
Package created with correct coordinates: PASS / FAIL / NOT RUN
Package visibility: Private / Internal
Publish actor role: Write / Admin / NOT RUN
Credential mechanism: native Pipelines / API token
Publish pipeline run/build ID: ...
mvn verify: PASS / FAIL / NOT RUN
mvn deploy: PASS / FAIL / NOT RUN
Bitbucket Packages version shown: YES / NO / NOT RUN
Consumer registry/dependency coordinates: ...
Consumer authorization: Read / Internal membership / NOT RUN
Consumer dependency:tree: PASS / FAIL / NOT RUN
Consumer Java compile/test: PASS / FAIL / NOT RUN
Dependency cache fresh verification: YES / NO / NOT RUN
Version/tag/commit consistency: ...
Security/token visibility check: PASS / FAIL / NOT RUN
Incidents or blockers: ...
Owner and action next: ...
~~~

### 16.3. Completion Criteria

| Criterion | Passed When |
| --- | --- |
| **Package identity** | Created exact Maven package with group/artifact and linked repository. |
| **Build lifecycle** | Distinguished `verify`, `install`, and `deploy`; never publishes from PRs. |
| **Auth** | Knows API token scopes and native Pipelines token scope; server IDs match. |
| **Publish** | Has registry version evidence, not just a local JAR. |
| **Consume** | Cross-repo consumer resolves exact coordinate/version with read-only access. |
| **Versioning** | Understands release, SNAPSHOT, Git tag, cache, and release immutability. |
| **Governance** | Reviewers/merge checks and release policies govern who can publish. |
| **Security** | No printed tokens, no committed credentials, no writer tokens for consumers. |
| **Traceability** | Records source SHA, Pipeline ID, and Packages version; marks NOT RUN honestly. |

## 17. Production Publishing Checklist

- [ ] Workspace supports **Bitbucket Packages Maven** with adequate quotas.
- [ ] Maven package **was pre-created** with exact `groupId`, `artifactId`, and linked repo.
- [ ] **Private/Internal** visibility approved by owner.
- [ ] `pom.xml` defines version, packaging, and `distributionManagement` with right workspace registry URL.
- [ ] `settings.xml` uses `server.id=bitbucket-packages`; contains no real tokens in Git.
- [ ] Publishers hold **Write/Admin**; consumers hold Read/membership per policy.
- [ ] API tokens carry exact scopes or native Pipelines tokens run in the owning repository.
- [ ] PR passed code review, lint/tests, and merge checks per policy.
- [ ] Git tag and Maven version match; source SHA is an approved commit.
- [ ] Release pipeline runs only on authorized events/actors, never auto-publishing every PR.
- [ ] Maven `verify` passed; required security/compatibility checks passed.
- [ ] No collision of `groupId:artifactId:version` against previously published releases with different content.
- [ ] No tokens, secret-bearing settings, customer data, or PII inside artifacts or logs.
- [ ] Version appears in Bitbucket Packages, with build/pipeline link if native auth was used.
- [ ] Consumer in a clean-cache environment resolves the exact version and passes Java tests.
- [ ] Release notes, owner, and artifact provenance/SHA/checksums recorded per policy.
- [ ] No unintentional use of snapshots in place of stable releases.
- [ ] Runbooks exist for publish failures, partial multi-module deploys, or rollbacks.
- [ ] Quotas/storage/network/retention reviewed and active versions protected from deletion.

## 18. Key Takeaways

- **Bitbucket Cloud Packages** provides a Maven registry at `https://maven.apkg.io/<workspace-slug>` for eligible workspaces; it is a **package registry**, distinct from Git repositories or temporary Pipeline artifacts.
- To publish a Maven package, **create the package in Bitbucket first** with the right `groupId`/`artifactId` and linked repository.
- Packages default to **Private**, while **Internal** gives workspace members read access without opening publish rights or source repository read access.
- Maven **`distributionManagement` + `mvn deploy`** is for publishing; **`repositories` + `dependencies`** is for consuming. `mvn install` installs only to the local machine.
- Maven `settings.xml` needs a `server.id` matching the repository ID; Atlassian API tokens need `read:package:bitbucket` plus `write:package:bitbucket` if publishing, alongside actual repository permissions.
- Inside the **publisher repo's Pipelines**, prefer `BITBUCKET_PACKAGES_USERNAME`/`BITBUCKET_PACKAGES_TOKEN`; **native credentials are scoped to the current repository**.
- **Cross-repository** consumers need valid read access and typically a **read-only API token**, even when the library has Internal visibility.
- **PR pipelines only run `verify`**, publishing only on approved commits/tags; Git tags and Maven versions must match.
- **Releases** should be treated as content-immutable. **SNAPSHOTs** serve development and are affected by Maven metadata/caching.
- Final verification must confirm both the **Bitbucket Packages version and the consumer Java build**, backed by source SHA/pipeline ID and zero leaked credentials.

## Official References

- [Atlassian — Working with the Apache Maven registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/)
- [Atlassian — Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/)
- [Atlassian — Bitbucket Packages supports Maven and npm (April 2026)](https://www.atlassian.com/blog/bitbucket/bitbucket-packages-now-supports-maven-and-npm)
- [Atlassian — Variables and secrets in Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Atlassian — Get started with Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Settings Reference and environment interpolation](https://maven.apache.org/settings.html)
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Deploy Plugin](https://maven.apache.org/plugins/maven-deploy-plugin/)
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html)
