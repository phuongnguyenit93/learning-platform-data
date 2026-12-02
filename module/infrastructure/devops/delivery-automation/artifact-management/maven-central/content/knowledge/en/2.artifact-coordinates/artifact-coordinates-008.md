# Choosing Stable Coordinates and Avoiding Assumptions That a Release Can Be Renamed

When preparing to publish a JVM library to Maven Central, the development team must decide on **artifact coordinates** before the first release. This decision directly impacts how hundreds or thousands of other projects declare dependencies, upgrade versions, trace incidents, and evaluate library provenance.

For instance, after publishing `io.github.sampleteam:currency-parser:1.0.0`, a team renames the Git repository from `currency-parser` to `money-tools`. **Renaming the repository, display name, or JAR filename does not change the coordinates of the published release on Maven Central.** If the team wants to publish `io.github.sampleteam:money-tools:1.1.0`, it is creating an artifact with a different identity; applications using the old coordinates do not automatically switch to the new artifact.

This lesson belongs to the **Artifact Identification** chapter, focusing on choosing long-lived `groupId` and `artifactId` values, managing `version` consistently, and performing controlled identity changes in Maven, Gradle, and CI/CD ecosystems.

## 1. Why Are Coordinates Part of the Public Interface?

Maven and Gradle do not look up libraries by Git project name or company name shown on a website. They resolve dependencies using **module coordinates**, commonly expressed as **GAV**:

~~~text
groupId:artifactId:version

io.github.sampleteam:currency-parser:1.0.0
└────── groupId ──────┘ └ artifactId ┘ └ version ┘
~~~

| Component | Example | Role | When changed |
|---|---|---|---|
| `groupId` | `io.github.sampleteam` | Namespace for a group of artifacts, tied to publishing rights | Consumers must switch to a new module identity if group changes |
| `artifactId` | `currency-parser` | Name of one artifact/module in the group | Consumers must change dependency declarations if name changes |
| `version` | `1.0.0` | Identifies a specific release of the same `groupId:artifactId` | Consumers select a newer release of the existing module |
| `classifier` | `sources`, `javadoc` | Denotes a variant/companion file of the same version | Normally does not mean changing the module |
| `extension` / packaging type | `jar`, `pom` | Specifies file format to fetch | Depends on artifact structure and release layout |

The module identity is the **GA** pair (`groupId:artifactId`). Adding `version` gives GAV. Individual files in a repository can also be identified by classifier and extension; those components do not turn one module into another.

For the example module, a Maven repository normally maps GAV to a path like:

~~~text
io/github/sampleteam/currency-parser/1.0.0/
  currency-parser-1.0.0.pom
  currency-parser-1.0.0.jar
  currency-parser-1.0.0-sources.jar
  currency-parser-1.0.0-javadoc.jar
  ... signatures and related verification files
~~~

These paths matter to dependency resolvers. Changing only `artifactId` to `money-tools` also changes the module path and corresponding metadata. The new library **does not automatically appear under the old path**.

> The names `io.github.sampleteam`, `currency-parser`, and `money-tools` in this lesson are illustrative only. They do not imply any real namespace or artifact is registered on Maven Central.

### GAV Is Not Filename, Package Name, or Git URL

A single library may have:

- Git repository: `github.com/sampleteam/currency-parser`.
- Product name: **Currency Parser SDK**.
- Java package: `dev.sampleteam.currency`.
- Maven coordinates: `io.github.sampleteam:currency-parser:1.0.0`.
- Main artifact file: `currency-parser-1.0.0.jar`.

These values are often aligned for clarity yet **are not required to be identical**. Changing a repository URL, product label, or Java package are separate changes managed according to their own needs; none of those changes automatically updates already-published dependency GAVs.

Conversely, changing Java packages can break consumer source code even when keeping GAV unchanged. Therefore, **coordinate stability** and **API compatibility** are related responsibilities that must be verified independently.

## 2. Choosing a Long-Lived `groupId`

`groupId` represents a namespace. When publishing publicly on Maven Central, owning or verifying rights to use a namespace is part of artifact governance and publishing.

### 2.1. Prefer Namespaces With Clear Ownership Control

A team can consider two common patterns:

- A namespace based on an organization-managed domain, such as `com.example.platform`, provided ownership can be verified.
- A namespace supported by Maven Central tied to a developer or organization identity on a code hosting service, such as `io.github.<account>`, depending on current verification rules.

You cannot infer publishing rights merely because you can type a `groupId` into `pom.xml`. Teams must confirm an eligible namespace and complete ownership verification required by Central Publishing Portal before putting releases into pipelines.

When choosing, ask:

1. **Who owns the namespace?** An individual, an organization account, or a company? Can publishing rights be handed over when personnel change?
2. **Is the namespace tied too tightly to a short-lived brand?** A product may rebrand, whereas a public identifier should stay stable if possible.
3. **Can the organization maintain access long-term?** Domains can expire; personal user accounts can be renamed or lose access.
4. **Will planned modules share the same owner and release strategy?** If so, a consistent group namespace simplifies governance.

For example, if a company controls an appropriate domain and expects to maintain the library for years, an organization-tied namespace avoids dependence on individual accounts. There is no absolute rule forcing one form; **ownership, verifiability, and maintainability** are the core criteria.

### 2.2. One `groupId` Does Not Replace Identifying Each Artifact

A `groupId` can hold multiple modules:

~~~text
com.example.platform:client-core:2.1.0
com.example.platform:client-http:2.1.0
com.example.platform:client-testkit:2.1.0
~~~

All three lines are three distinct modules even when sharing group and version. Keeping `groupId` consistent helps consumers recognize libraries from the same ecosystem, without causing Maven/Gradle to treat different artifactIds as the same dependency.

## 3. Choosing `artifactId` After a Stable Technical Role

`artifactId` is the name consumers write in build scripts. It should reflect **the module's long-term functional purpose**, rather than an organizational detail prone to change.

Helpful principles:

| Consideration | Risky design | More stable alternative |
|---|---|---|
| Named after campaign/launch | `payment-v2-launch` | `payment-client` |
| Named after internal team | `team-blue-utils` | `json-validation` if that is its true function |
| Version embedded in name | `sdk-v3` then changing to `sdk-v4` each major | `sdk-core`, incrementing version per policy |
| Overly generic | `utils`, `common` | `http-retry` or `schema-validator` |
| Tied to uncertain architecture | `monolith-adapter` | `service-client` if the core role is stable |

These names are directional examples, not mandatory rules. Since `artifactId` is part of the public interface, a poor initial naming choice requires announcements, dependency migrations, and testing across every consumer whenever changed.

**Do not automatically change `artifactId` merely because a repository is renamed.** You can keep the old dependency name while updating display names, documentation, and SCM URLs to preserve usability. Conversely, if an old name causes severe confusion or the module's responsibility shifted, a new GAV may be justified; in that case, prepare a migration plan.

### Multi-Module Structure

For a modularized JVM library, consistent suffixes clarify roles:

~~~text
com.example.tools:parser-core:1.4.0
com.example.tools:parser-json:1.4.0
com.example.tools:parser-cli:1.4.0
~~~

Before publishing, decide whether modules share one version or version independently. This is a product/build policy; Maven Central does not automatically guarantee modules in the same group remain mutually compatible.

## 4. Managing `version` Without Confusing It With Renaming a Module

In GAV, `version` answers **"which release of the same module?"**. `groupId` and `artifactId` answer **"which module?"**.

Example:

~~~text
com.example.tools:parser-core:1.0.0   # Same module, version 1.0.0
com.example.tools:parser-core:1.1.0   # Same module, version 1.1.0
com.example.tools:parser-core:2.0.0   # Same module, version 2.0.0

com.example.tools:parser-engine:2.0.0 # Different module
~~~

Changing `artifactId` is not equivalent to bumping a major version. Consumers declaring `parser-core` do not automatically switch to `parser-engine` merely because both bear version `2.0.0`.

### 4.1. Establish a Clear Versioning Policy

A project can follow [Semantic Versioning](https://semver.org/) for public libraries:

- **MAJOR** for incompatible API changes per SemVer commitments.
- **MINOR** for backward-compatible feature additions.
- **PATCH** for backward-compatible bug fixes.

This is a **team-chosen convention**, not an automatic guarantee enforced by Maven Central. When using SemVer, clearly define public API boundaries and how JVM ABI/API compatibility is checked. Prior to `1.0.0`, change policies may vary by project.

In build systems, avoid letting consumers depend unintentionally on unvetted versions through dynamic selectors like `1.+` or "fetch latest." Pin explicit versions or apply controlled dependency locking and management for build reproducibility.

### 4.2. Distinguishing Release From `SNAPSHOT`

`1.1.0-SNAPSHOT` typically denotes a mutable development build on a snapshot-enabled repository. A public release on Maven Central must be treated as **immutable**: the same GAV must refer to the same published release.

If a bug in `1.1.0` needs fixing, create `1.1.1` or a new version per policy and guide consumers to upgrade. **Never plan to overwrite contents of an old release.** Removing or taking down a release in exceptional cases—if a support process even applies—is still not a release-renaming operation.

## 5. What Actually Happens If You Rename a Release?

Suppose you already published successfully:

~~~text
com.example.legacy:parser-core:1.8.0
~~~

After rebranding, the team wants users to reference:

~~~text
com.example.platform:parser-engine:2.0.0
~~~

These are **two modules with different coordinates**. Maven Central does not provide a generic "rename release" operation that migrates all published GAVs and edits every consumer's build script automatically.

~~~mermaid
flowchart LR
    A["Old release<br/>com.example.legacy:parser-core:1.8.0"]
    B["Consumer using old GA"]
    C["New release<br/>com.example.platform:parser-engine:2.0.0"]
    D["Consumer migrated dependency"]

    A --> B
    C --> D
    B -. "Requires updating declarations and testing" .-> D
~~~

Distinguish four types of renaming:

| Action | Creates a new GAV? | Do old consumers update automatically? |
|---|---|---|
| Renaming Git repository | No, if still publishing under the same `groupId:artifactId` | No GAV change needed, though doc/SCM URLs may need updating |
| Changing `name` or `description` in POM of a **later release** | No, if keeping `groupId:artifactId` | Consumers can keep using the same GA |
| Incrementing `version` within the same GA | Creates a new GAV version of the old module | Not implicitly; must select new version or use update policies |
| Changing `groupId` or `artifactId` | Yes, that is a different GA | Not implicitly; requires executing migration |

Notably, **the POM of a published release is itself part of the release content**. Teams cannot edit display names, modify POMs, or alter repository paths of an old release to morph that GAV into new coordinates.

### 5.1. Why "Just Rename and Re-Push" Is Wrong

An already-published GAV may sit in Maven/Gradle caches, organizational repository mirrors, or customer builds. If content at the same coordinates changes depending on download time, two "identical" builds can receive two different outputs. This undermines reproducibility, checksum/signature verification, and incident investigations.

Release immutability is part of the contract between publisher and consumer. Therefore, **an identity change must be handled as publishing a new module and migrating users**, not editing an existing file in place.

## 6. Migration Workflow When `groupId` or `artifactId` Must Change

Sometimes changing GA is unavoidable, such as losing control of an old namespace, splitting a library into new modules, or severe confusion caused by an old name. In that case, execute a plan following these steps.

### Step 1. Finalize New Coordinates and Verify Namespace Rights

First verify that the new `groupId` belongs to a namespace the organization is genuinely authorized to publish on Maven Central. Name `artifactId` after the long-term technical responsibility. Check for naming collisions and lookalike coordinates to avoid confusing consumers.

### Step 2. Publish the New Version as an Independent Release

Build from a specific commit, prepare a complete POM, primary artifact, sources/Javadoc, and signatures per current Central requirements; publish and verify the new GAV. You may keep Java packages/APIs identical to the old version if aiming for smoother transitions, yet carefully inspect the consequences when both artifacts appear on the same classpath.

Example scenario:

~~~text
Old: com.example.legacy:parser-core:1.8.0
New: com.example.platform:parser-engine:2.0.0
~~~

The new version in the example illustrates planning only; actual numbers must follow the library's compatibility policy.

### Step 3. Guide Consumers to Update Dependency Declarations

In Maven, consumers switch from:

~~~xml
<!-- Before: old module -->
<dependency>
    <groupId>com.example.legacy</groupId>
    <artifactId>parser-core</artifactId>
    <version>1.8.0</version>
</dependency>
~~~

to:

~~~xml
<!-- After: new module -->
<dependency>
    <groupId>com.example.platform</groupId>
    <artifactId>parser-engine</artifactId>
    <version>2.0.0</version>
</dependency>
~~~

In Gradle Kotlin DSL:

~~~kotlin
dependencies {
    // Before:
    // implementation("com.example.legacy:parser-core:1.8.0")

    // After:
    implementation("com.example.platform:parser-engine:2.0.0")
}
~~~

Afterward, rebuild, run tests, and inspect the dependency graph. Transitive dependencies may still pull in the old module, causing both to appear simultaneously. If APIs, packages, or classes overlap, evaluate collision and duplicate-class risks rather than checking only the edited build script.

### Step 4. Mark Old Coordinates Deprecated and Publish Guidance

Update READMEs, release pages, upgrade guides, code examples, and dependency catalogs/BOMs if used by the project. Clearly state:

- Old and new coordinates.
- Recommended new release version.
- Rationale for the change and impact on source/binary compatibility.
- Instructions to swap dependencies, inspect dependency graphs, and roll back if needed.
- Support timeline for the old branch or end-of-maintenance roadmap, if decided.

**Never assume an old artifact "vanishes" the moment development stops.** Many applications will continue consuming old releases for a long time, even after the team stops publishing new versions under those coordinates.

### Step 5. Consider Relocation Metadata Cautiously

The Maven ecosystem provides **POM relocation**, whereby a POM at old coordinates can point to the new module location. This is a migration aid in suitable cases, yet carries critical limitations:

- You cannot add or edit POM relocation by overwriting an already-published release on Maven Central.
- To publish a relocation POM at old coordinates, the team must still hold publishing rights to that namespace and pick **a new unpublished GAV**, as permitted by the repository.
- Different consumer tools handle relocation and upgrade warnings differently; test Maven, Gradle, and any mirrors/proxies in use separately.
- Relocation does not rewrite source code, guarantee API compatibility, or automatically upgrade build scripts pinned to older versions.

Do not hinge the entire migration plan on assuming POM relocation automatically moves all consumers. Guiding explicit dependency declaration updates remains the most verifiable and controllable approach.

### Step 6. Test and Monitor in CI/CD

A safe transition workflow must prove:

1. The new GAV resolves from Maven Central via configured repositories without relying on locally installed artifacts in `~/.m2`.
2. The POM and transitive dependencies resolve in a clean build environment.
3. Signatures/checksums and release metadata verify per project policy.
4. Sample Maven and Gradle consumers build, pass tests, and do not pull both old and new modules unintentionally.
5. If applications deploy, builds using the new GAV are monitored separately across staging/production rollouts.

## 7. Publisher Configuration: Inspecting GAV Before Uploading

GAV must be declared explicitly in publishing configurations. Renaming a working directory or Git repository does not replace reviewing this metadata.

### 7.1. Maven

Example identity section in a library project's `pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.platform</groupId>
    <artifactId>parser-core</artifactId>
    <version>1.4.0</version>
    <packaging>jar</packaging>

    <name>Parser Core</name>
    <description>Core parsing utilities for JVM applications</description>
</project>
~~~

This is only an **excerpt illustrating identification**; a configuration eligible for Maven Central publishing also needs project info, licenses, SCM, developers, artifact signing, and appropriate publishing plugins/workflows.

Check final values after inheritance from parent POMs and profiles:

~~~bash
mvn help:effective-pom
~~~

When noticing a repository was renamed while `groupId` and `artifactId` remain unchanged in the effective POM, decide intentionally whether to keep the old coordinates or initiate a migration workflow. Never change GAV accidentally just to make names look uniform.

### 7.2. Gradle Kotlin DSL

Example in `build.gradle.kts` for a Java library project:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.example.platform"
version = "1.4.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "parser-core"
        }
    }
}
~~~

In Gradle, `group` and `version` typically help determine the publication's group/version; `artifactId` can be set explicitly in `MavenPublication`. It is entirely possible for a project directory to be renamed while the publication still sets `artifactId = "parser-core"`.

The configuration above shows only sample identification and publication; real Maven Central publishing still needs metadata configs, signing, and appropriate upload plugins/methods. Before publishing, inspect generated POMs and artifact files to confirm the actual GAV matches expectations.

### 7.3. Verifying GAV in the Release Pipeline

Pipelines should retain the following values in logs and release records:

| Property | Example | Purpose |
|---|---|---|
| Source commit/tag | `a1b2c3d`, `v1.4.0` | Traces source code of the build |
| Published GAV | `com.example.platform:parser-core:1.4.0` | Public dependency identifier |
| Publisher namespace | `com.example.platform` | Checks ownership rights when publishing |
| Artifacts and metadata | `.jar`, `.pom`, sources, Javadoc | Verifies release file set |
| Signatures/checksums | Per publication policy | Verifies integrity and signing origin |
| Central status | Accepted/published and resolvable | Distinguishes build success from publish success |

Pre-publish checks can be enforced: reject uploads if GAV mismatches release config, version is unapproved, namespace permissions are missing, or the release collides with an existing version. This prevents a Git refactor from accidentally becoming an identity change on Maven Central.

## 8. Illustrative Scenarios and Appropriate Decisions

**Scenario A — Rebrand while API stays unchanged.** Repository `json-tools` is renamed to `data-kit`. GAV `com.example:json-tools:2.2.0` already has many consumers. The team wants to publish the next patch release.

A sensible decision may be keeping `com.example:json-tools` and releasing `2.2.1`, updating only display name, description, and SCM URL in the **new version**. That minimizes consumer migration cost. Change `artifactId` only if the team genuinely needs a public identity change.

**Scenario B — Splitting modules.** Library `com.example:client-sdk` gains an HTTP module and a JSON module. The team creates `client-http` and `client-json` under the same group while deciding whether `client-sdk` remains a wrapper/aggregator or is retired. Each new module needs clear GAVs and announcements; never assume existing consumers automatically discover new modules.

**Scenario C — Changing namespace due to ownership transfer.** An individual maintainer hands a library over to an organization and wants to move from a personal namespace to the company namespace. The organization must verify the new namespace, publish new coordinates, provide upgrade guides, and consider how to support old coordinates within remaining publish rights.

**Scenario D — Bug discovered right after publish.** Version `com.example:parser-core:1.4.0` has a Unicode handling bug. Fix the code, test, and release `1.4.1` (or an appropriate new version) under the **same GA**, notifying consumers to upgrade; never overwrite the JAR and POM of `1.4.0`.

## 9. Practice Exercise: Evaluating a Naming Proposal

Suppose a team is preparing to publish an API connectivity library codenamed **Phoenix 2026**, the Git repository is currently `phoenix-sdk-2026`, and the company name may change next year. The team proposes:

~~~text
com.currentbrand.phoenix:phoenix-sdk-2026:1.0.0
~~~

Before confirming, explain:

1. Who can verify the `com.currentbrand.phoenix` namespace, and can the team retain those rights after the brand changes?
2. Does `phoenix-sdk-2026` describe the library's long-term role or just a campaign name?
3. What must consumers change if it is renamed to `client-core` six months later? How will older releases be handled?
4. If only the Git repository name changes, is there any mandatory technical reason to change `groupId` or `artifactId`?
5. Which details must the pipeline check to ensure published coordinates match approved coordinates?

**Hint:** A choice less tied to dates or campaign names, such as `<owned-namespace>:api-client:1.0.0`, can reduce the likelihood of future GA changes. However, a namespace can be finalized only after confirming usage rights and verifying through the Maven Central process.

For a public JVM library, treat `groupId:artifactId` as **the address consumers already wrote into their build systems**. New versions of the same module ship under new `version`s; changing the address requires an explicit migration process. By picking GAV early and deliberately and keeping releases immutable, teams can publish with Maven, Gradle, and CI/CD while preserving provenance traceability and consumer upgradability.
