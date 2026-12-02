# Removing Internal Paths, Local Coordinates, and Non-Publicly Accessible Information

A JVM library can build and run successfully inside the development team's repository yet still fail when users download it from Maven Central. A common cause is that the **published POM contains information valid only in an internal environment**: `file:/...` paths, dependencies manually installed into `~/.m2`, an unpublished parent POM, repositories accessible only over VPN, or SCM URLs requiring internal accounts.

For example, the team's application builds because developers' machines have `com.acme.internal:company-codec:1.0.0` in their local Maven repository. The public library's POM declares that dependency, yet the artifact exists only in a local cache or an externally inaccessible corporate repository. Users downloading the public JAR still fail to complete dependency resolution. **A published POM must describe dependencies and resources that consumers can actually access through a supported mechanism.**

This lesson belongs to the **Publication POM** chapter, focusing on auditing consumer-facing POMs, removing internal/local references, ensuring parents and dependencies are resolvable, providing accurate public metadata, and verifying the POM/JAR set after publishing.

## 1. The Published POM Is a Contract with Consumers

The POM (Project Object Model) is metadata Maven uses to identify a module, describe dependency relationships, and provide project information. For a public library, the POM distributed alongside the artifact becomes part of the contract between publisher and consumer.

A POM can contain multiple categories of information:

| Category | Examples | What do consumers need it for? |
|---|---|---|
| Identification | `groupId`, `artifactId`, `version`, `packaging` | Identifying the exact module and version |
| Dependencies | `dependencies`, `scope`, `optional`, `exclusions` | Constructing the dependency graph and classpath |
| Version management | `dependencyManagement`, BOM, `properties` | Choosing appropriate dependency versions |
| Parent | `parent` with GAV | Inheriting metadata and configuration used by the Maven model |
| Repositories | `repositories`, `pluginRepositories` | Locating dependencies or plugins when needed |
| Project description | `name`, `description`, `url` | Understanding the library and finding documentation |
| Source code | `scm`, `issueManagement` | Accessing source code and issue-tracking channels |
| License and owners | `licenses`, `developers`, `organization` | Evaluating usage terms and publication origin |
| Build/release config | `build`, `profiles`, `distributionManagement` | Serving the publisher or build; some details are unnecessary for consumers |

Not every configuration present in a project's POM is suitable to ship verbatim in a public POM. The published POM must retain sufficient meaningful metadata for consumers while not relying on the publisher's private files, servers, credentials, or internal systems.

### 1.1. Distinguishing the Source POM from the Published POM

In the source repository, a POM may contain an internal parent POM, aggregator modules, Maven plugin configurations, CI-specific profiles, internal repository URLs, build properties supplied by the pipeline, and local paths for testing.

That content can be useful when **building source inside the organization**. However, the POM downloaded by Maven consumers needs metadata resolvable in the consumer environment.

~~~mermaid
flowchart TD
    A["Source pom.xml<br/>parent, profile, plugin, CI config"] --> B["Build and standardize POM"]
    B --> C["Inspect consumer-facing POM"]
    C --> D["POM + JAR + sources/Javadoc"]
    D --> E["Sign and submit to release workflow"]
    E --> F["Maven Central"]
    F --> G["Clean consumer downloads GAV and dependency graph"]
~~~

Do not read only the `pom.xml` file in source and conclude the published POM is clean. Flatten plugins, profiles, parent inheritance, and CI properties can make the packaged POM differ from the source file. Inspect **the exact POM inside the release bundle or the POM re-downloaded from the repository**.

## 2. Internal Paths and Local Coordinates Cannot Accompany a Public Artifact

### 2.1. Do Not Reference Absolute Paths on Developer Machines

Example of a non-portable configuration:

~~~xml
<dependency>
    <groupId>com.acme.local</groupId>
    <artifactId>legacy-parser</artifactId>
    <version>1.0</version>
    <scope>system</scope>
    <systemPath>C:\Users\developer\libs\legacy-parser.jar</systemPath>
</dependency>
~~~

`systemPath` points to a file on the machine running the build. The path `C:\Users\developer\...` does not exist on a consumer's Linux machine, another CI runner, or a customer's workstation. Using `/opt/company/lib/...`, `/home/build/...`, UNC paths, or similar paths creates the same problem.

`system` scope is a special mechanism and is unsuitable for distributing regular dependencies. Such dependencies are not managed as Maven artifacts downloadable by GAV from remote repositories, nor do they establish a portable dependency contract for consumers.

**Resolution:** publish that library to an artifact repository consumers are permitted to access, assign stable coordinates, provide an appropriate POM, and declare the dependency by GAV. If you lack distribution rights for the library, resolve usage rights before publishing a library that depends on it.

### 2.2. Do Not Rely on Artifacts Only Installed in `~/.m2`

Example:

~~~xml
<dependency>
    <groupId>com.acme.internal</groupId>
    <artifactId>company-codec</artifactId>
    <version>1.0.0</version>
</dependency>
~~~

The declaration looks normal. Yet if `company-codec:1.0.0` was only installed via `mvn install` on the author's machine and does not exist in a remote repository accessible to consumers, Maven will fail to find the dependency.

`mvn install` writes the artifact into the local repository of the environment running the command. It does not upload artifacts to Maven Central and does not synchronize `~/.m2` across machines.

Before publishing, verify every dependency in the POM:

1. Does the artifact exist in the expected repository?
2. Is the GAV accurate and is the version a published release?
3. Do consumers have read access to that repository?
4. Does the dependency's POM itself reference another internal parent, repository, or dependency?
5. Is the dependency compatible with the license and distribution rights of the public library?

A public direct dependency that pulls in an internal transitive dependency will also cause external consumers to fail.

### 2.3. Do Not Use `file:` Repositories in the Publication POM

Example unsuitable for a public POM:

~~~xml
<repositories>
    <repository>
        <id>developer-libs</id>
        <url>file:///C:/Users/developer/.m2/repository</url>
    </repository>
</repositories>
~~~

A `file:` repository can be useful for local experiments or a controlled build workflow, yet that path exists only on the author's machine. Other consumers cannot use it. A path like `file:///home/build/repository` is likewise non-portable.

For public artifacts, dependencies should be distributed via repositories accessible per consumer policy—typically Maven Central or a clearly documented public repository. Do not include a developer's local repository in a published POM.

## 3. Internal Repositories and Organization-Only URLs

### 3.1. Auditing `<repositories>`

A POM can declare where Maven searches for dependencies:

~~~xml
<repositories>
    <repository>
        <id>corp-release</id>
        <url>https://nexus.corp.example/repository/releases/</url>
    </repository>
</repositories>
~~~

The example URL above is an internal endpoint. If this POM is published publicly, external consumers may be unable to resolve the hostname, lack VPN or network routing to the repository, lack an account/read permissions, or encounter errors when Maven attempts to query that endpoint during dependency resolution.

For libraries published publicly to Maven Central, do not let the consumer-facing POM depend on a private repository. If a dependency truly exists only in a corporate repository, determine whether the library is actually eligible for public release. You may need to replace the dependency, publish that dependency to an appropriate repository per usage rights, or provide a dedicated variant for internal consumers.

**Not every repository URL is wrong.** Another public repository can be used if it is a supported and documented distribution source. The key question is whether consumers can reach it and whether relying on that endpoint is intentional.

### 3.2. Distinguishing Read Repositories from Publishing Targets

| Configuration | Purpose | Should internal endpoints stay in a public POM? |
|---|---|---|
| `<repositories>` | Where consumers search for dependencies | No, if public consumers cannot access them |
| `<pluginRepositories>` | Where the build downloads Maven plugins | Usually unnecessary for a library's consumers; avoid exposing private endpoints |
| `<distributionManagement>` | Publish target per traditional Maven Deploy Plugin | Inspect carefully; do not expose internal endpoints without a public reason |

Server authentication credentials are configured in `settings.xml`; never write passwords/tokens into the POM. However, omitting credentials from the POM does not make a private URL public.

With the Maven Central Publishing Portal, publishing tools may use a separate upload/bundle mechanism. Do not assume `distributionManagement` containing a corporate repository URL is what consumers need to download the library from Central.

### 3.3. Do Not Embed Internal Mirrors in Consumer Metadata

Mirror configuration usually lives in the build environment's `settings.xml`:

~~~xml
<mirrors>
    <mirror>
        <id>corp-mirror</id>
        <mirrorOf>*</mirrorOf>
        <url>https://nexus.corp.example/repository/maven-public/</url>
    </mirror>
</mirrors>
~~~

An internal mirror may be how an organization manages dependency sources and caching for employees. That is environment configuration, not information to package into a public POM. External consumers must be able to configure repositories according to their own policies.

## 4. Parent POM Must Be Resolvable Externally

A child POM may inherit from a parent:

~~~xml
<parent>
    <groupId>com.acme.build</groupId>
    <artifactId>company-parent</artifactId>
    <version>5.2.0</version>
</parent>
~~~

In the source repository, Maven can find the parent via `relativePath`, typically defaulting to `../pom.xml`, or by GAV from local/remote repositories. Yet when consumers download a public library's POM, relative paths from the publisher's workspace do not exist on the consumer's machine.

If the parent exists only in an internal repository or was only installed into the publisher's `~/.m2`, consumers may fail to construct the effective model for the library.

### 4.1. Two Common Solutions

**Approach 1: Publish the parent POM where consumers can access it.**

- The parent has stable GAV coordinates.
- The parent POM is published and resolvable.
- Any ancestor parents above it must also be reachable.
- No longer relies on files in a workspace or private local repository.

**Approach 2: Generate a flattened/standardized consumer-facing POM.**

If the parent serves only internal build governance, use a POM standardization workflow to inline necessary values into the publication POM and strip unnecessary inheritance. Inspect the output POM, especially dependencies, versions, license, SCM, and mandatory metadata fields.

You cannot simply delete `<parent>` manually without ensuring inherited dependencies/versions have been resolved. If removing the parent strips needed `dependencyManagement` or properties from the POM, consumers may no longer be able to resolve dependencies.

### 4.2. `relativePath` Is Not a Parent Distribution Mechanism

Example:

~~~xml
<parent>
    <groupId>com.acme.build</groupId>
    <artifactId>company-parent</artifactId>
    <version>5.2.0</version>
    <relativePath>../build/parent/pom.xml</relativePath>
</parent>
~~~

`relativePath` helps Maven locate the parent POM in the filesystem when building source under a matching directory layout. It does not upload the parent to Maven Central and does not help a consumer on another machine access `../build/parent`.

For public POMs, ensure the parent GAV is published where consumers can reach it, or release a standardized POM that no longer depends on an internal parent.

## 5. Dependencies Must Have Resolvable Versions and Metadata

### 5.1. Do Not Make Versions Depend on CI-Only Properties

A POM can declare a dependency version using a property:

~~~xml
<properties>
    <codec.version>3.4.1</codec.version>
</properties>

<dependencies>
    <dependency>
        <groupId>com.example.common</groupId>
        <artifactId>codec</artifactId>
        <version>${codec.version}</version>
    </dependency>
</dependencies>
~~~

This is valid if the property resides in the POM consumers actually receive and resolves properly. Risk arises when a version uses a property injected only in CI, inherited from an unpublished internal parent, or left as an unresolved placeholder in the published POM.

The published POM must allow Maven consumers to determine the actual version. Do not rely on a shell variable, private configuration file, or profile existing only on the publisher's machine.

### 5.2. Maven CI-Friendly Versions Must Be Standardized

Maven supports several placeholders for project version, such as `revision`, `sha1`, and `changelist`. Example:

~~~xml
<version>${revision}${changelist}</version>

<properties>
    <revision>2.1.0</revision>
    <changelist></changelist>
</properties>
~~~

During the build, the publisher can pass values from CI. However, if the published POM still contains placeholders consumers have no mechanism to resolve, the POM may fail to resolve as expected.

Inspect the final POM to ensure the version has been standardized into a concrete release value, such as `2.1.0`. If using `flatten-maven-plugin` or a similar tool to handle CI-friendly versions, verify the plugin configuration and the actual POM file installed/deployed.

Do not assume every Maven property is automatically substituted in every context. What matters is that the POM consumers receive contains enough information to resolve cleanly.

### 5.3. Avoid Release Dependencies Pointing to SNAPSHOTs or Uncontrolled Versions

A public release library should not inadvertently depend on a `-SNAPSHOT` existing only in a development repository:

~~~xml
<dependency>
    <groupId>com.example.common</groupId>
    <artifactId>codec</artifactId>
    <version>3.5.0-SNAPSHOT</version>
</dependency>
~~~

Consumers may lack access or the corresponding snapshot repository. Snapshots can also change over time, making builds hard to reproduce.

For public releases, prefer concrete published and tested release versions. Version ranges or dynamic selection can also cause the same POM to resolve to different dependencies over time; if used, establish clear policies and appropriate testing.

## 6. URL, SCM, Issue Tracker, and Metadata Must Be Accessible

Public POMs usually include project descriptive fields. They should help users find real information rather than leading to resources confined to a corporate network.

### 6.1. `<url>` Must Point to an Appropriate Project Page

~~~xml
<url>https://github.com/example-team/order-client</url>
~~~

This is an illustrative URL. It can point to a project page, documentation, or official website. Do not leave `http://jira.corp.local/browse/SDK`, `http://intranet/project/123`, or an inaccessible staging address in a public POM.

### 6.2. SCM Connection Should Use a Readable Address

Example SCM metadata:

~~~xml
<scm>
    <connection>scm:git:https://github.com/example-team/order-client.git</connection>
    <developerConnection>scm:git:ssh://git@github.com/example-team/order-client.git</developerConnection>
    <url>https://github.com/example-team/order-client</url>
    <tag>order-client-2.1.0</tag>
</scm>
~~~

Consumers often need a path to inspect source, tags, or release history. If the repository is private, public users may be unable to access it. An SSH URL requiring private access does not prove the source code is publicly readable.

When a project is public, prefer read-only SCM connections and URLs accessible without personal credentials. If the source repository cannot be made public, accurately document the policy and avoid fake links or false details.

### 6.3. License, Developers, and Issue Tracker Must Be Accurate

~~~xml
<licenses>
    <license>
        <name>Apache License, Version 2.0</name>
        <url>https://www.apache.org/licenses/LICENSE-2.0</url>
        <distribution>repo</distribution>
    </license>
</licenses>

<developers>
    <developer>
        <id>example-team</id>
        <name>Example Team</name>
    </developer>
</developers>

<issueManagement>
    <system>GitHub Issues</system>
    <url>https://github.com/example-team/order-client/issues</url>
</issueManagement>
~~~

License names and URLs in the example are illustrative only. Publishers must declare the actual license applying to the source and artifact. Do not pick Apache-2.0 or any license just because it is popular.

Do not place personal emails, internal usernames, private ticket links, or unauthorized organizational information in metadata. Use public team/contact details if appropriate under project policy.

## 7. Do Not Put Credentials or Secrets into the POM

POMs can be stored on Maven Central, mirrors, caches, and consumer machines. Therefore, all content in a published POM must be treated as **public**.

Never write directly:

- repository usernames/passwords;
- access tokens, API keys, private keys, or signing passphrases;
- URLs with embedded credentials like `https://user:password@repo.example`;
- employee or runner home directory paths;
- internal hostnames, IPs, internal project names, or sensitive operational details;
- properties containing secrets injected from CI.

Publishing credentials should be stored in the release environment's `settings.xml` or a CI/CD secret store, bound to an appropriate server ID. Signing keys and passphrases must also be managed through dedicated protection mechanisms. Never put secrets into `pom.xml`, `distributionManagement`, profiles, or packaged properties files.

### 7.1. Do Not Search Only for `<password>` Tags

Secrets can enter the POM via properties or URLs:

~~~xml
<properties>
    <internal.repo.token>example-token-value</internal.repo.token>
</properties>

<repositories>
    <repository>
        <id>private-repo</id>
        <url>https://user:secret@example.org/repository/maven/</url>
    </repository>
</repositories>
~~~

This uses dummy data, yet demonstrates that searching simply for the word `password` can miss tokens or credentials inside URLs/properties. Audit values, URLs, domains, paths, and CI-injected values alike.

If a secret is found in a public POM, treat it as a secret exposure incident: revoke/rotate the credential per organizational policy and assess where the artifact was downloaded. Deleting the secret from the source repository is insufficient because the old POM may already have been distributed and cached.

## 8. Standardizing the Publication POM with Flatten Maven Plugin

Some projects have an internal parent, CI-friendly versions, profiles, or build configurations that need not appear in consumer POMs. You can use `flatten-maven-plugin` to generate a standardized POM for install/deploy.

This plugin helps produce a consumer-facing POM, yet **do not enable a mode and assume every sensitive element has been automatically stripped**. Choose a mode matching the project model, configure the plugin explicitly, and inspect the output POM.

Illustrative configuration example for a project needing a flattened POM:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.codehaus.mojo</groupId>
            <artifactId>flatten-maven-plugin</artifactId>
            <version>1.6.0</version>
            <configuration>
                <flattenMode>oss</flattenMode>
                <updatePomFile>true</updatePomFile>
            </configuration>
            <executions>
                <execution>
                    <id>flatten</id>
                    <phase>process-resources</phase>
                    <goals>
                        <goal>flatten</goal>
                    </goals>
                </execution>
                <execution>
                    <id>flatten-clean</id>
                    <phase>clean</phase>
                    <goals>
                        <goal>clean</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

This is an illustrative configuration, not a mandatory setup for every library. Plugin version, `flattenMode`, execution phases, and POM update behavior must be verified against the project's actual Maven/plugin versions. Some projects may need to retain or strip different metadata.

After running the appropriate lifecycle, inspect the POM selected for install/deploy. Specifically:

- Has the internal parent POM been removed or replaced with a resolvable public parent?
- Are dependency versions concrete values that can be downloaded?
- Do `repositories`, `pluginRepositories`, or `distributionManagement` contain private endpoints?
- Do properties/URLs contain machine paths, tokens, or internal domains?
- Are `licenses`, `scm`, `developers`, and `url` still accurate and complete?
- Can an independent Maven consumer read the POM and resolve the dependency graph?

Flattening is a POM model transformation tool. It does not publish parents, create missing dependencies, grant repository permissions, or verify licenses. Inspecting actual contents remains the publisher's responsibility.

## 9. Checking the POM Before Release

A solid pre-publish workflow should include layered checks.

### 9.1. Inspecting the Project's Effective POM

~~~bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
~~~

The effective POM shows the result of parent inheritance, profiles, and active Maven configurations. This file is useful for spotting inherited properties, repositories, plugins, and versions.

However, **the effective POM is not necessarily identical to the final POM packaged after flattening**. It is one view of the Maven model at build time. Also inspect the actual POM in the publish staging/bundle directory or re-download it from the repository after release.

### 9.2. Scanning for Internal and Local Traces

A manual audit can search for indicators:

~~~text
C:\
D:\
/Users/
/home/
/opt/company/
/root/
/.m2/repository
file:
localhost
.corp
.local
intranet
SNAPSHOT
systemPath
<scope>system</scope>
~~~

This is a suggestive list, not an exhaustive filter. An internal URL might not contain any of these strings; conversely, `localhost` might appear in unpublished example documentation. Evaluate context and the final POM result.

You can combine XML checks using scripts or CI policies, yet avoid blindly stripping every URL or `repositories` block without understanding its role. The goal is a resolvable public POM with accurate metadata.

### 9.3. Checking the Dependency Graph in a Consumer

Use a separate consumer project:

~~~xml
<dependency>
    <groupId>com.example.sdk</groupId>
    <artifactId>order-client</artifactId>
    <version>2.1.0</version>
</dependency>
~~~

Once the release is ready in the repository:

~~~bash
mvn -Dmaven.repo.local=./.m2-public-check dependency:tree
mvn -Dmaven.repo.local=./.m2-public-check clean verify
~~~

On the first run, Maven needs access to public repositories to download plugins and dependencies. Ensure the runner does not have manually `install`ed artifacts or mirrors pointing to private repositories unavailable to public consumers.

If the build only succeeds when using an internal `settings.xml`, identify precisely why: the consumer may rely on a corporate mirror, private parent, or private dependency. Resolve that before declaring the library ready for public use.

### 9.4. Inspecting the POM Downloaded from Maven Central

After publishing, download the POM by GAV from the repository consumers will use and inspect it directly:

~~~text
com/example/sdk/order-client/2.1.0/
  order-client-2.1.0.pom
  order-client-2.1.0.jar
~~~

Compare that POM against the approved POM in the release bundle. Check dependencies, parent, version, URLs, and metadata. You can also verify signatures/checksums of the artifact set per release policy.

Do not merely confirm that Central accepted the bundle. A bundle can contain a syntactically valid POM that still has dependencies unreachable from a consumer environment.

## 10. CI/CD Pipeline: Blocking Non-Portable POMs Before Publish

You can add a `pom-audit` step into the pipeline:

~~~mermaid
flowchart TD
    A["Checkout source + tag"] --> B["Build effective/flattened POM"]
    B --> C["Audit paths, URLs, GAV, and secrets"]
    C --> D{"Consumer-facing POM passes?"}
    D -->|"No"| E["Fail job, fix configuration"]
    D -->|"Yes"| F["Build JAR and run tests"]
    F --> G["Inspect POM + artifact + signatures"]
    G --> H["Publish via Central Publishing"]
    H --> I["Create clean consumer, resolve dependencies"]
    I --> J["Store results and provenance"]
~~~

Recommended checks:

| Gate | Content | On failure |
|---|---|---|
| Metadata | GAV, version, packaging, license, SCM, URL | Fix project metadata |
| Portability | No local paths, `systemPath`, file repositories, or unresolvable parents | Replace with portable artifacts/repositories or controlled flatten |
| Dependencies | Every transitive dependency has valid GAV/version and download source | Publish missing dependencies or replace dependency |
| Public access | SCM/docs/repository URLs work per public commitment | Fix URL or clearly document limitations |
| Secret scan | No tokens, passwords, keys, or credentials in POM/bundle | Stop release, handle secret exposure |
| Consumer test | Clean Maven consumer downloads and builds | Fix POM/bundle; create a new release if already published |

An audit step can inspect XML and detect risky URL/path patterns, yet needs reviewed exceptions for legitimate cases. In particular, do not automatically strip `distributionManagement` from the source POM before publishing if that exact configuration is used for publishing to an internal repository; instead, explicitly identify the final consumer-facing POM and publishing method.

## 11. Common Scenarios

### Scenario A: Developer Build Succeeds, Public Consumer Reports Missing Artifact

The public POM depends on `com.acme.internal:company-codec:1.0.0`. The developer's machine has the artifact in `~/.m2`; external users lack access to the corporate repository.

**Cause:** Local install masked an un-distributed public dependency.

**Resolution:** Confirm distribution rights, publish the dependency to a consumer-accessible source, or replace with an appropriate public dependency. Build the consumer with a fresh local repository to confirm.

### Scenario B: Child POM Has an Internal Parent

The source POM inherits `com.acme.build:company-parent:5.2.0`. The monorepo build succeeds, yet consumers cannot resolve the parent.

**Cause:** The parent exists only in the workspace or private repository.

**Resolution:** Publish the parent and required parent chain to an accessible repository, or standardize the publication POM so needed values are fully represented. Inspect the actual POM after flattening.

### Scenario C: POM Contains a Corporate Repository URL

External consumers download the JAR, yet Maven tries to access `https://nexus.corp.example/...` for transitive dependencies and fails.

**Cause:** The published POM contains an internal-only repository.

**Resolution:** Remove the private endpoint from the consumer-facing POM if it is not a supported consumer source; ensure dependencies are published in an appropriate location and re-test from a clean environment.

### Scenario D: POM Has No Obvious Secret Tag Yet Exposes a Token in a URL

A repository URL looks like `https://user:token@repo.example/...`. The secret can be stored in the public POM and caches.

**Resolution:** Stop the release, revoke/rotate the token, assess exposure scope, and fix the pipeline so credentials live only in the publisher's secret store/`settings.xml`. If the artifact is already published, do not assume deleting it from the source POM removes downloaded copies.

### Scenario E: Using CI-Friendly Versions Yet Public POM Retains Placeholders

The source build uses `revision` passed from CI. The published POM still leaves `${revision}` while consumers lack the corresponding property.

**Resolution:** Standardize the version in the publication POM, inspect the POM inside the bundle, and confirm consumers resolve the right GAV. Do not rely solely on checking the publisher's build logs.

## 12. POM Audit Exercise

Suppose a team is preparing to publish `com.example.sdk:order-client:2.1.0`. The source POM contains these details:

~~~xml
<parent>
    <groupId>com.acme.build</groupId>
    <artifactId>company-parent</artifactId>
    <version>5.2.0</version>
    <relativePath>../build/parent/pom.xml</relativePath>
</parent>

<repositories>
    <repository>
        <id>corp</id>
        <url>https://nexus.corp.example/repository/public/</url>
    </repository>
</repositories>

<dependencies>
    <dependency>
        <groupId>com.acme.internal</groupId>
        <artifactId>company-codec</artifactId>
        <version>1.0.0</version>
    </dependency>
</dependencies>
~~~

Determine:

1. Can the parent POM be resolved by public consumers? Why is `relativePath` insufficient?
2. What impact can the `nexus.corp.example` endpoint have when consumer Maven resolves dependencies?
3. Does `company-codec:1.0.0` existing in the publisher's local repository prove consumers can download it?
4. If the parent serves only build governance, what approach can the team use to produce a consumer-facing POM?
5. Beyond the three items above, which fields must be audited to catch internal info or secrets?
6. How can you prove the final POM on Central works independently?

**Hint:** Check the parent GAV in public repositories; publish the parent or flatten/standardize the POM. `relativePath` only helps Maven locate the parent in the source build's filesystem. Internal repositories may be unreachable by public consumers. Local install is not publishing. Audit `systemPath`, `file:` repositories, `distributionManagement`, SCM, URLs, properties, credentials, and version placeholders. Finally, download the POM from Central and build an independent consumer with a clean local repository.

For public JVM libraries, treat the publication POM as a **distribution contract that can be downloaded and used independently**. The POM must accurately identify the artifact, describe resolvable dependencies, point to appropriate documentation and source code, and never rely on local paths, private parents, or publisher credentials. Inspecting the actual standardized POM and testing a clean consumer before publishing prevents the scenario where a JAR exists on Maven Central yet users cannot consume it.
