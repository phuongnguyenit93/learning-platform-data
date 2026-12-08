# mirrors, mirrorOf, and Routing Repository Access in Maven

## 1. The Problem to Solve

Maven needs to download **dependencies**, **plugins**, version metadata, and sometimes parent POMs from **remote repositories**. By default, a typical Maven project can access Maven Central. In companies, engineering teams usually want all downloads routed through an **internal repository manager** such as Nexus or Artifactory for caching, source control, policy enforcement, and centralized authentication.

A **mirror** is a rule in **settings.xml** telling Maven: when preparing to access a certain remote repository, use a different repository address instead of the original one. **mirrorOf** specifies **which repository ID** is replaced.

For example: the POM or Super POM provides a repository with **id=central** and URL **https://repo.maven.apache.org/maven2/**; `settings.xml` defines a mirror with **mirrorOf=central** pointing to the repository manager URL. Maven redirects download requests for repository **central** to the mirror URL; POM authors do not need to change dependency coordinates.

Three key points from the start:

1. **A mirror does not declare an extra candidate repository.** For a mirrored repository ID, Maven picks **one mirror** according to matching rules; if that mirror cannot serve the requested artifact, Maven does not automatically try other mirrors for the same repository.
2. **mirrorOf matches by the original repository's ID**, not by a dependency's `groupId`/`artifactId`, not by an arbitrary hostname, and not by the mirror's own ID.
3. **Mirrors apply to downloading/resolving artifacts**, and do not automatically redirect the **deploy** destination configured via **distributionManagement**.

This lesson focuses on the mirror mechanism, how `mirrorOf` works, the relationship between repository managers and settings, authentication, and diagnosing misrouted repository access.

## 2. Concepts and Access Flow

Distinguish the entities Maven commonly uses:

| Entity | Typical config location | Role |
| --- | --- | --- |
| **Remote repository** | POM, parent POM, profile, Super POM, or settings profile | Source Maven may use to resolve artifacts. Has **id** and **url**. |
| **Plugin repository** | **pluginRepositories** in POM/profile | Source for resolving Maven plugins and plugin dependencies. |
| **Mirror** | **mirrors** in **settings.xml** | Replaces URL/target for repositories matching **mirrorOf**. |
| **Repository manager** | Server software such as Nexus/Artifactory | Proxies/caches or merges multiple remote and hosted repositories behind one endpoint. |
| **Local repository** | Typically **~/.m2/repository/** | Artifact cache on the machine running Maven; **not** a remote mirror. |
| **Server** | **servers** in settings.xml | Username/password/token or auth settings to connect to a repository by **id**. |
| **Proxy** | **proxies** in settings.xml, if needed | Network-layer HTTP(S) proxy configuration; distinct from Maven repository mirror selection. |

Simplified flow:

~~~text
POM / parent / Super POM / settings profile
    |
    | provides repository id=central
    v
Maven needs to download a dependency or plugin
    |
    v
Maven evaluates the mirrors list in effective settings
    |
    +-- matching mirror? -- YES --> redirect to mirror URL
    |                               (if needed, use server credentials by mirror id)
    |
    +-- NO -----------------------> access original repository URL
    |
    v
Local repository caches resolved artifact
    |
    v
Compiler / test / package / plugin goal consumes artifact
~~~

A **repository manager** can sit behind a mirror; Maven itself **does not combine multiple repositories into one endpoint**. If one mirror needs to serve Central, third-party repositories, and company release/snapshot repositories, the repository manager endpoint must be configured to expose those sources.

## 3. Where Are Mirrors Declared?

In Maven 3.x, user settings typically resides at **~/.m2/settings.xml**; global settings belongs in the **conf/** directory of the running Maven distribution. Maven can be instructed to use a custom user settings file with **-s path/to/settings.xml**, or custom global settings with **-gs**. Both settings layers are merged by Maven per effective settings rules.

**The `mirrors` element is a direct child of `settings.xml`**, never placed in **pom.xml** and not a child element of a **profile**.

A minimal, structurally valid `settings.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <mirrors>
        <mirror>
            <id>corp-central</id>
            <name>Company proxy for Maven Central</name>
            <url>https://repo.example.com/repository/maven-central/</url>
            <mirrorOf>central</mirrorOf>
        </mirror>
    </mirrors>
</settings>
~~~

**https://repo.example.com/repository/maven-central/** is an **illustrative** URL, not a live repository service. In real deployments, replace it with a **real, trusted, managed** HTTPS endpoint. The illustrative sample cannot download dependencies if that URL does not exist on your network.

Field meanings:

- **id=corp-central**: new ID of the mirror, identifying the selected endpoint and used to look up credentials in **servers**.
- **url**: URL Maven will actually contact when the original repository matches.
- **mirrorOf=central**: selects this mirror only when the original repository has exact ID **central**.
- **name**: human-readable name, optional.

Do not give the mirror the same **id** as the original **central** repository. Keeping the mirror ID distinct avoids repository identity confusion and keeps server credential configuration clear.

**When to use this configuration?** When a team only wants to route Maven Central through a proxy while letting repositories with other IDs keep their original URLs.

## 4. Repository ID Is the Key to mirrorOf

In Maven, a repository has an **id** and a **url**. Example repository configured by a POM:

~~~xml
<repositories>
    <repository>
        <id>partner-releases</id>
        <url>https://packages.example.org/maven/releases/</url>
    </repository>
</repositories>
~~~

This is a **POM snippet** that belongs inside **project**. `packages.example.org` only illustrates another remote repository; actual downloads depend on a real server.

If `mirrorOf` is **central**, repository **partner-releases** is **not mirrored** because its ID does not match. If `mirrorOf` is **partner-releases**, Maven redirects that repository regardless of whether its hostname contains the word "central."

**Do not confuse repository IDs with artifact coordinates**:

- **groupId:artifactId:version** such as **org.apache.commons:commons-lang3:3.14.0** identifies an artifact.
- **repository id** such as **central** or **partner-releases** identifies an artifact source.
- **mirror id** such as **corp-central** identifies the replacement endpoint and acts as the join key with **servers/server/id** when authentication is required.

One mirror can affect downloading many different artifacts from the same repository, not just a single `groupId` or plugin.

## 5. Basic and Advanced mirrorOf Syntax

Maven supports both exact IDs and expressions matching multiple repositories:

| mirrorOf value | Meaning |
| --- | --- |
| **central** | Only the repository with **id=central**. |
| **partner-releases** | Only the repository with **id=partner-releases**. |
| **central,partner-releases** | Both repositories with the listed IDs. |
| ***** | All **remote repository IDs** considered by Maven, including `file:` or `localhost` URLs unless excluded. |
| **external:*** | Repositories **that are neither `localhost` nor `file:` URLs**. |
| **external:http:*** | **HTTP repositories outside localhost**; useful for identifying/blocking insecure HTTP sources. Supported since Maven 3.8.0. |
| ***,!corp-hosted** | All repositories **except** the repository with ID **corp-hosted**. |
| **external:*,!corp-hosted** | Only external repositories, while excluding **corp-hosted**. |
| **central,partner-releases,!corp-hosted** | Selects the listed IDs, excluding the ID after **!**. |

**Note:** in actual XML content, ***** patterns are written with normal ***** characters, not regular expressions. **!** excludes a repository ID, and commas separate expression parts. There are **no arbitrary regex rules** or free-form glob syntax for matching repository IDs.

In particular, avoid whitespace around tokens. Maven documentation gives this example:

- **<mirrorOf>!repo1,*</mirrorOf>**: matches every repository except **repo1**.
- **<mirrorOf>!repo1, *</mirrorOf>**: the space before ***** prevents the token from matching as intended and may cause the mirror **not to be selected**.

Therefore use **external:*,!corp-hosted** or ***,!corp-hosted**, without inserting spaces after commas.

### external Does Not Mean "Outside the Corporate Network"

In **external:***, **external** is based on how Maven classifies repository URLs: neither `localhost` nor **file:**. An internal repository with hostname **repo.company.internal** can still match **external:***. To avoid redirecting that repository, exclude it by **repository ID** using **!repo-id**.

For instance, repositories using **file:///...** for local testing or a server running on `localhost` are normally excluded from **external:***, yet can still be matched by ***** if no exclusion is configured.

### external:http:* for Controlling HTTP Repositories

The pattern **external:http:*** targets **HTTP repositories outside localhost**; it **does not** match HTTPS repositories in general. This is the pattern Maven uses in policies protecting against insecure HTTP. Do not use **external:http:*** when your actual goal is mirroring all HTTPS and HTTP repositories outside localhost; in that case consider **external:***.

## 6. Precedence When Multiple Mirrors Exist

For a given repository, Maven selects only **one mirror**. Important selection rules:

1. Maven prioritizes a mirror whose **mirrorOf matches the repository ID exactly** (for example **mirrorOf=central** for repository `central`).
2. If there is no direct match, Maven evaluates expressions/patterns such as **external:***, *****, lists, and exclusions; the **first matching mirror in declaration order** is chosen.
3. Exclusions such as **!corp-hosted** prevent a pattern from matching that repository.
4. If no mirror matches, Maven uses the original repository URL, subject to other effective settings policies/mirrors.

Example placing two mirrors in settings in this order:

~~~xml
<mirrors>
    <mirror>
        <id>company-all</id>
        <url>https://repo.example.com/repository/maven-public/</url>
        <mirrorOf>external:*</mirrorOf>
    </mirror>
    <mirror>
        <id>company-central</id>
        <url>https://repo.example.com/repository/maven-central/</url>
        <mirrorOf>central</mirrorOf>
    </mirror>
</mirrors>
~~~

Even though **company-all** appears first, repository ID **central** is still routed to **company-central** because **central is an exact match**. Another repository such as **partner-releases** matches **external:*** (if its URL is external) and goes to **company-all**.

If you replace the second mirror with another broad pattern like *****, both mirrors can match external repositories. Declaration order between patterns then matters. Do not assume Maven load-balances, tries multiple mirrors sequentially, or merges endpoint contents.

**Repository selection and mirror selection are two distinct layers:** Maven first has a set of candidate repositories that may provide artifacts, and then the mirror selector picks the replacement endpoint when accessing each repository. An original repository lacking an artifact does not magically turn into every other repository just by using *****.

## 7. Practical Example: Mirroring All External Repositories Through a Repository Manager

When a company operates an approved **repository manager group/proxy** serving permitted remote repositories, a common configuration is:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">

    <mirrors>
        <mirror>
            <id>company-maven</id>
            <name>Approved Maven repository manager</name>
            <url>https://repo.example.com/repository/maven-public/</url>
            <mirrorOf>external:*,!corp-hosted</mirrorOf>
        </mirror>
    </mirrors>

    <servers>
        <server>
            <id>company-maven</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_TOKEN}</password>
        </server>
    </servers>
</settings>
~~~

**This settings file illustrates the mechanism**; replace the endpoint with a real HTTPS repository manager and supply environment variables via your machine/CI's secure secrets mechanism. Never store real tokens in articles or commit settings files containing tokens to Git. If the repository manager permits unauthenticated reads, the **servers** section can be **omitted**.

In this example:

- Repository **central** is sent to **company-maven** because it matches **external:***.
- A repository with ID **thirdparty** using HTTPS outside localhost is also sent to **company-maven**.
- Repository ID **corp-hosted** is excluded by **!corp-hosted**, so it keeps its own repository URL unless another mirror matches it.
- Repositories using **file:** or **localhost** do not match **external:***.
- Username/token lookup uses **server id=company-maven**, i.e., **the mirror's ID**, not **central**.

**Important:** **corp-hosted** here is merely an excluded **repository ID**. For Maven to actually access that repository, it must be declared in the corresponding repository configuration (POM, profile, or another valid place). **!corp-hosted** does not create a repository by itself.

### Mirroring All Repositories with *

If the repository manager is the sole entry point and holds all artifacts for both libraries and plugins, you can use:

~~~xml
<mirror>
    <id>company-maven</id>
    <url>https://repo.example.com/repository/maven-public/</url>
    <mirrorOf>*</mirrorOf>
</mirror>
~~~

This choice is very broad, covering repositories using **file:** or `localhost` URLs by ID rules. It can break test workflows using local repositories and private sources that the repository manager does not proxy. Therefore **only use * when the team truly intends it and has checked exceptions**. To exclude one ID, use ***,!id**; to keep `file:`/`localhost`, consider **external:***.

### A Mirror Is Not a Fallback List

If mirror **company-maven** does not contain a plugin or dependency required by the project, Maven may fail to resolve the artifact. **Maven does not bypass the chosen mirror to try all other mirrors** for the same repository.

The fix is to configure the **repository manager** to proxy/aggregate the authorized sources, or adjust `mirrorOf` policies so repositories with needed IDs are accessed from the right places. Do not add duplicate mirrors with the same pattern hoping Maven will round-robin or load-balance automatically.

## 8. Which Repositories Do Mirrors Affect?

Maven distinguishes at least three flow types:

| Flow | Original configuration | Can mirrors affect it? |
| --- | --- | --- |
| **Dependency resolution** | **repositories** in POM/parent/profile/Super POM | **Yes**, by repository ID and `mirrorOf`. |
| **Maven plugin resolution** | **pluginRepositories** and plugin source configs | **Yes**, by repository ID and `mirrorOf`. |
| **Project artifact deployment** | **distributionManagement** or deploy plugin config | **Not by default**; mirrors do not replace the deploy URL. |

This is a frequent source of confusion: **mvn dependency:resolve** may download libraries cleanly while a new plugin goal still fails. Inspect **pluginRepositories** and the active mirror applied to plugin repositories. A mirror with **mirrorOf=central** typically redirects both dependencies and plugins fetched from repository ID **central**; however, **other IDs** must be matched explicitly.

Illustrative POM snippet declaring a repository and pluginRepository:

~~~xml
<repositories>
    <repository>
        <id>partner-releases</id>
        <url>https://packages.example.org/maven/releases/</url>
    </repository>
</repositories>
<pluginRepositories>
    <pluginRepository>
        <id>partner-plugins</id>
        <url>https://packages.example.org/maven/plugins/</url>
    </pluginRepository>
</pluginRepositories>
~~~

These are **two distinct repository IDs**, even though the host looks identical. **mirrorOf=partner-releases** does not automatically match **partner-plugins**. If policy requires redirecting both, use the list **partner-releases,partner-plugins** or an appropriate pattern.

For deployment, Maven typically reads the repository from **distributionManagement/repository** or **snapshotRepository** and authenticates using the server ID matching the deploy target. Do not edit **mirrorOf** to fix **mvn deploy** errors before verifying the deployment address and authentication setup for that flow.

## 9. Credentials, Server ID, and CI Environments

If a mirror requires authentication, **servers/server/id** must match the **mirror/id** Maven actually uses:

~~~xml
<mirrors>
    <mirror>
        <id>secured-mirror</id>
        <url>https://repo.example.com/repository/maven-public/</url>
        <mirrorOf>central</mirrorOf>
    </mirror>
</mirrors>
<servers>
    <server>
        <id>secured-mirror</id>
        <username>${env.MAVEN_REPO_USER}</username>
        <password>${env.MAVEN_REPO_TOKEN}</password>
    </server>
</servers>
~~~

This snippet goes inside **settings**; by itself it is **not a standalone XML file**. Maven Settings Reference supports environment variable interpolation in settings. In CI, set **MAVEN_REPO_USER** and **MAVEN_REPO_TOKEN** for the Maven process. If variables are missing or the token has expired, HTTP **401/403** can occur even when mirror selection is correct.

**Do not use the original repository's credentials to guess the mirror's server ID.** For example, when the original repo is **central** but Maven uses mirror **secured-mirror**, you need server ID **secured-mirror**. Similarly, if repository ID **corp-hosted** is excluded from mirroring, it may need its own **server id=corp-hosted** when accessed directly.

**Server credentials** differ from **HTTP proxy credentials**. If the corporate network enforces an HTTP proxy, check **proxies** in settings; if the repository manager requires login, check **servers**. A single build may require both.

**Information security:** use least-privilege tokens; provision secrets from CI/secret stores; never commit tokens to POM/settings; never publish **mvn -X** or **help:effective-settings** before reviewing sensitive data. Never let Maven download artifacts from an uncontrolled HTTP endpoint just to work around certificate errors.

## 10. external:http:*, blocked, and HTTPS Policy

Starting in the Maven 3.8.x line, Maven added a policy guarding against insecure HTTP repositories. Maven 3.8.1 introduced **maven-default-http-blocker** in the distribution's global settings, typically configured as:

~~~xml
<mirror>
    <id>maven-default-http-blocker</id>
    <mirrorOf>external:http:*</mirrorOf>
    <name>Pseudo repository to mirror external repositories initially using HTTP.</name>
    <url>http://0.0.0.0/</url>
    <blocked>true</blocked>
</mirror>
~~~

This **illustrates the blocking config** found in Maven 3.8.1+ distributions; check the exact contents and location in your running Maven version. The attribute **blocked=true** tells Maven to reject requests matching that mirror instead of sending download requests. **external:http:*** matches non-localhost HTTP repositories; it **does not mean every internet repository is blocked**.

When seeing an error like:

~~~text
Blocked mirror for repositories: [legacy-repo (http://...)]
~~~

understand that Maven rejected the original HTTP endpoint due to safety rules. **Do not fix this by blindly disabling the blocker.** The proper fix is migrating the repository to **trusted HTTPS**, configuring an approved HTTPS repository manager, or adjusting repository layout per approved policy.

If an **external:*** mirror is configured to route all repositories to an HTTPS repository manager, it can serve the appropriate access flow. Still, **verify effective mirror selection** when both the blocker and multiple patterns exist; never assume a broad pattern always beats another pattern.

**mirrorOfLayouts** is an advanced option filtering mirrors by **repository layout** alongside repository ID. For modern Maven repositories using the **default** layout, this normally needs no adjustment. When working with legacy or custom layouts, verify this setting against the Maven Settings Model of your version.

## 11. How to Verify Which Mirror Maven Actually Chooses

Verification should be systematic; do not delete the entire Maven cache just to "retry" before understanding the error.

### Step 1 — Confirm the Active Maven Version and Settings

~~~bash
mvn --version
mvn help:effective-settings
~~~

**help:effective-settings** shows the effective settings after Maven processes user/global configuration; check **mirrors**, **servers**, and proxies as needed. On another machine or CI, settings may come from files passed with **-s** or **-gs**, or Maven Wrapper may run a different distribution. Do not rely solely on **~/.m2/settings.xml** existing to conclude Maven is using that file.

To inspect a specific settings file:

~~~bash
mvn -s custom-settings.xml help:effective-settings
~~~

**custom-settings.xml** here is a valid file you provide; it is not bundled with Maven.

### Step 2 — Run a Goal That Actually Needs to Download Artifacts

A small POM running only **validate** may not download any dependencies, so **no mirror-selection line may appear** in the logs. Pick a goal that actually resolves dependencies or plugins, such as:

~~~bash
mvn -B -U -X dependency:resolve
~~~

Depending on Maven/plugin versions, debug logs typically contain a line like:

~~~text
Using mirror company-maven (https://repo.example.com/repository/maven-public/) for central (https://repo.maven.apache.org/maven2/).
~~~

This is an **illustrative example**, not guaranteed verbatim across all versions. It shows Maven selected **mirror ID** and **mirror URL** for **repository ID central**. If repositories or plugins are already cached, fewer downloads may happen; **-U** asks Maven to check updates per policy, does not delete the local repository, and does not guarantee every artifact re-downloads.

Use **-X** for diagnosis when needed and **never post raw logs publicly** because logs can expose internal addresses and environment details.

### Step 3 — Distinguish Selecting the Mirror from Downloading Successfully

Maven can pick the right mirror and still fail because:

- the repository manager does not proxy/host the needed artifact;
- credentials are wrong or missing;
- proxy, DNS, TLS/certificate, or firewall causes an error;
- repository policy disallows that snapshot/release;
- metadata or local cache holds stale state;
- a group repository has wrong member ordering or policies.

If the expected mirror line does not appear, review **mirrorOf**, **original repository ID**, pattern ordering, global/user settings, and whether plugin repositories have a different ID from dependency repositories.

## 12. Java 17 Project Example with a Dependency to Observe Download Flow

To practice without relying on a hypothetical internal URL, first create a standard Maven project using **Maven Central** with no custom mirror; then apply **your environment's accessible settings** and compare logs.

Structure:

~~~text
mirror-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/vn/example/mirror/Hello.java
    └── test/
        └── java/vn/example/mirror/HelloTest.java
~~~

### 12.1. Complete pom.xml

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>mirror-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The plugins and JUnit Jupiter have explicit versions. Maven must resolve these artifacts and their transitive dependencies; if a mirror is configured, the download path follows **mirrorOf** rules. The JDK must support **release 17**.

### 12.2. src/main/java/vn/example/mirror/Hello.java

~~~java
package vn.example.mirror;

public final class Hello {
    private Hello() {
    }

    public static String greeting(String name) {
        return "Xin chào, " + name + "!";
    }

    public static void main(String[] args) {
        System.out.println(greeting("Maven"));
    }
}
~~~

### 12.3. src/test/java/vn/example/mirror/HelloTest.java

~~~java
package vn.example.mirror;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class HelloTest {
    @Test
    void checksGreeting() {
        assertEquals("Xin chào, Maven!", Hello.greeting("Maven"));
    }
}
~~~

### 12.4. Building, Inspecting Artifacts, and Java Output

In an environment with Maven/JDK and access to Maven Central (or a properly configured mirror):

~~~bash
mvn -B clean verify
java -cp target/mirror-demo-1.0.0.jar vn.example.mirror.Hello
~~~

**Exact stdout of the second Java command alone**:

~~~text
Xin chào, Maven!
~~~

The build compiles Java, executes the JUnit tests, and packages the standard JAR. Do not run **java -jar** with this POM because **Main-Class** has not been added to the manifest; **java -cp** only needs the JAR containing the main Java class and does not need JUnit on the runtime classpath.

Once you have a **valid `settings.xml` pointing to a real repository manager**, you can compare:

~~~bash
mvn -s corp-settings.xml -B -U -X clean verify
~~~

**corp-settings.xml** is a configuration filename you create yourself. If you leave the illustrative URL **repo.example.com** unchanged, the command is not guaranteed to connect successfully. The goal here is **comparing repository selection logs**, not requiring every learner to share the same corporate infrastructure.

## 13. Common Routing Scenarios

### 13.1. Only Redirect Maven Central

Use **mirrorOf=central**. Repositories such as **partner-releases** or **corp-hosted** with other IDs are not matched by this mirror. Suitable when the company only caches Maven Central while other repositories must retain their own URLs.

### 13.2. Cache All Remote Sources Except Localhost Test Repositories

Use **mirrorOf=external:*** and configure a repository manager as the unified endpoint. It normally ignores `file:` and `localhost` repositories. **Do not confuse internal hostnames with localhost.**

### 13.3. Route Everything Through Company Except a Dedicated Hosted Repo

Use **mirrorOf=*,!corp-hosted** or **external:*,!corp-hosted**, depending on whether `file:`/`localhost` should be included. Ensure the repository with ID **corp-hosted** is declared separately; if it needs credentials, use **server id=corp-hosted**.

### 13.4. Block Insecure Public HTTP

Rely on Maven 3.8.1+'s default security mechanism or a managed **blocked=true** policy with **mirrorOf=external:http:***. Prefer migrating original sources to HTTPS or an HTTPS repository manager; do not remove the blocker yourself.

### 13.5. Want "Multiple Mirrors to Fail Over If One Fails"

**This is not what `mirrorOf` does.** Maven does not treat a list of mirrors in settings as failover or a load balancer for the same repository. Use a repository manager or infrastructure endpoint that supports caching, retries, high availability, or failover per system policy.

### 13.6. Deploying Artifacts to an Internal Repository

Configure **distributionManagement** and matching server credentials; do not assume **mirrorOf** replaces the deploy URL. For example, if the POM has **distributionManagement/repository** with ID **corp-deploy**, credentials normally live under **server id=corp-deploy**. Do not mistakenly reuse the download mirror's ID.

## 14. Common Errors and Fixes

| Symptom | Possible cause | Diagnostic action |
| --- | --- | --- |
| Still downloads from Maven Central instead of mirror | **mirrorOf** does not match real ID; settings not loaded; profile/repository ID differs from expected. | Check effective settings, repo ID, and **Using mirror ... for ...** log. |
| Dependencies download but plugins fail to download | **pluginRepositories** has a different ID, or repository manager does not proxy plugins/plugin dependencies. | Check plugin repo ID, mirror URL, and missing artifact. |
| 401 Unauthorized or 403 Forbidden | Server ID does not match mirror ID, token not passed, insufficient repository manager permissions. | Check **servers/server/id**, Maven process secrets, and account permissions. |
| 404 Not Found for artifact present elsewhere | Selected mirror endpoint does not host or proxy the needed source. | Check group repository, releases/snapshots policy, repository ID, and exclusions. |
| Blocked mirror for repositories | External HTTP blocked by policy. | Switch to HTTPS or an approved repository manager; do not disable protection casually. |
| Broad ***** mirror breaks localhost tests | ***** pattern matches `file:`/`localhost` repos too. | Use **external:*** or add appropriate ID exclusions. |
| Rule **!repo1, *** does not work | Whitespace inside `mirrorOf` list. | Fix to **!repo1,***. |
| Snapshot package not found | Repo manager/mirror lacks snapshots or policy allows releases only. | Check snapshot repository, profile, and group members. |
| CI differs from local despite same POM | Different user/global settings, Maven Wrapper, profiles, secrets, proxy, or DNS. | Compare Maven version, effective settings, and selected URL logs. |
| Edited `mirrorOf` but behavior unchanged | Local cache/metadata holds stale state; or no new download happened. | Read debug logs, check **-U** update requirements and relevant cache; do not wipe entire cache hastily. |
| Trying to fix deploy errors by changing mirror | Deploy uses `distributionManagement`/Deploy Plugin. | Check deployment URL, server ID, and write permissions. |
| TLS, PKIX, or certificate connection errors | JVM does not trust certificate, TLS proxy, or wrong hostname. | Check chain, truststore, HTTPS host; do not disable TLS verification as a permanent fix. |

**Do not equate "artifact not found" with "mirrorOf did not match."** Verify step by step: which original repository, which mirror was selected, which endpoint received the request, and whether that server actually holds the artifact.

## 15. Checklist Before Using Mirrors in a Project or CI

1. **Define artifact source policies:** Central, third-party repos, internal snapshots, plugin repositories, and deploy target. Separate downloads from uploads.
2. **Choose a trusted, managed endpoint:** prefer an HTTPS repository manager caching/proxying the right sources with clear access permissions.
3. **Place mirrors in `settings.xml`**, never credentials in POM; keep mirror IDs distinct from original repository IDs and set clear **mirrorOf** rules.
4. **Pick the tightest sufficient scope:** **central**, ID list, **external:***, or ***** with exclusions only when truly needed. Never put whitespace in expressions.
5. **Review mirror order:** exact ID matches take priority; with multiple patterns, declaration order decides which pattern wins.
6. **Configure `servers` by mirror ID;** supply CI secrets with proper names and scope, without logging tokens.
7. **Verify both dependencies and plugins** using a build that genuinely resolves artifacts; **mvn validate** alone may trigger no downloads.
8. **Inspect effective settings and debug logs** in authorized environments; compare selected mirror URLs against design and inspect 401/403/404 or TLS errors if any.
9. **Verify the repository manager** serves all required artifacts—releases, snapshots, and plugins; never use multiple mirrors as a fallback mechanism.
10. **Preserve Maven's HTTP safety policy;** when blocked, upgrade the source to HTTPS rather than bypassing the blocker.
11. **Test on CI from a controlled clean cache** to validate bootstrap capability without relying on stale artifacts in a local repository.
12. **Document policy in project docs:** required settings file, mirror IDs, excluded repository IDs, where secrets are provisioned, and troubleshooting steps.

**Remember:** **repositories/pluginRepositories** define which sources Maven may search for artifacts; **mirrors/mirrorOf** pick replacement endpoints **by repository ID** when Maven accesses those sources; **servers** supply authentication for the selected endpoint; the **repository manager** performs actual proxying/caching/grouping. Understanding these four roles keeps repository routing controlled and prevents hard-to-debug dependency/plugin download failures.

### Official Documentation

- [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — Settings Model: mirror, mirrorOfLayouts, blocked](https://maven.apache.org/ref/3-LATEST/maven-settings/settings.html)
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html)
- [Apache Maven — Guide to Configuring Plug-ins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Apache Maven — CVE-2021-26291 and Maven 3.8.1 release notes](https://maven.apache.org/docs/3.8.1/release-notes.html)
