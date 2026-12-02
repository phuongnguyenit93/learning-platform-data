# Distinguishing Community Plugins from Tools Directly Supported by Sonatype

When using Gradle to release JVM libraries to Maven Central, teams often encounter several plugins with very similar names and configurations. Some plugins are developed by the community, some tools are maintained by Sonatype, and Gradle provides the built-in `maven-publish` plugin to send artifacts to a compatible Maven repository. These options do not share the same support owner, do not necessarily use the same API, and do not share the same release workflow.

The key point to establish before selecting a tool is **who is responsible for supporting the plugin, whether the plugin talks directly to the Central Publisher Portal or goes through a legacy compatibility layer, and who handles failures when a release breaks**. According to Sonatype documentation at the time of writing (November 30, 2026), Sonatype currently does not provide an official Gradle plugin to publish directly to the Central Publisher Portal. Sonatype publishes supported publishing methods such as the Maven plugin, Portal Publisher API, and bundle upload; it also maintains the OSSRH Staging API as a compatibility layer for certain existing plugins.

## 1. Three layers that are commonly confused

First, distinguish three concepts:

| Concept | Who maintains it? | Role |
| --- | --- | --- |
| Community Gradle plugin | Authors or organizations outside Sonatype | Creates publications, signs artifacts, communicates with the Central Portal or a compatible API |
| Tools/APIs directly provided by Sonatype | Sonatype | Receives deployments, authenticates, validates, publishes, and manages release state |
| Gradle `maven-publish` | Gradle | Creates publications and sends files over the Maven repository protocol; does not natively implement the full Central Portal workflow |

A community plugin may work well with the Central Portal, have good documentation, and be widely used. That still does not turn the plugin into a Sonatype-supported product. Conversely, a plugin may not be written by Sonatype yet use the OSSRH Staging API operated by Sonatype; in that case, support for the API compatibility layer must be separated from support for the plugin's own code.

## 2. Gradle support status according to Sonatype documentation

Sonatype's Gradle guide currently states explicitly that **there is no official Gradle plugin to publish to Maven Central through the Central Publishing Portal**. The page introduces JReleaser and a list of community-maintained options, while explicitly noting that projects on that list are not supported by Sonatype; when encountering issues with a plugin, users must contact the plugin's authors or maintainers.

That means:

- There is no official Gradle plugin released by Sonatype to be configured as an official Maven Central plugin.
- Sonatype still supports direct publishing interfaces such as the Portal Publisher API and bundle upload.
- Sonatype maintains an OSSRH Staging API compatibility service to help certain legacy workflows/plugins transition to the Portal.
- Community plugins may integrate the Portal API directly or use the compatibility layer; read the plugin's documentation to know the exact path.

This is the status per Sonatype documentation checked on November 30, 2026. Before starting a new project or upgrading a plugin, open the official Gradle guide page to confirm the latest status because Gradle support may change.

## 3. Publishing methods directly supported by Sonatype

Sonatype provides several documented methods with direct support channels:

| Method | How it works | When appropriate |
| --- | --- | --- |
| Central Publishing Maven Plugin | Official plugin creating a bundle from a Maven project and submitting it to the Portal for validation and publishing | Projects using Maven or able to use Maven as the release step |
| Portal Publisher API | CI or a custom client submits bundles, queries status, and publishes or drops deployments via API | Projects wanting workflow control inside Gradle or custom automation systems |
| Bundle upload via Central Portal | Build creates a ZIP/TAR.GZ in Maven Repository Layout; publisher uploads via the Portal UI | Release workflows needing manual review or with low release frequency |
| Portal OSSRH Staging API | Service partially compatible with the legacy Nexus Repository Manager 2 staging API | Projects wanting to keep using legacy Gradle/Nexus plugins while transitioning to the Portal |

### 3.1. Official Maven plugin

Sonatype provides `central-publishing-maven-plugin` with plugin coordinates:

~~~xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>YOUR_VERIFIED_VERSION</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
    </configuration>
</plugin>
~~~

This is a plugin for Maven, not a Gradle plugin. Maven uses a user token declared in `settings.xml`. When running the `deploy` lifecycle, the plugin builds a bundle and uploads it to the Portal for validation. The plugin is directly supported by Sonatype, but does not automatically create every prerequisite for a valid bundle: the project still needs to prepare POM metadata, source/Javadoc JARs, GPG signatures, and verify artifact contents.

If a project uses Gradle for compiling/testing but chooses Maven for the publish step, the team must clearly define how artifacts and the POM are handed over to the Maven publication. Do not run two publishing mechanisms in parallel for the same GAV.

### 3.2. Portal Publisher API

The Portal Publisher API is an HTTP interface documented by Sonatype. A client sends a deployment bundle to the upload endpoint, receives a deployment ID, polls status, and requests publish or drop according to granted permissions.

General flow:

~~~text
Gradle build
    |
    v
Generate JAR, POM, sources, Javadoc, signatures, and checksums
    |
    v
Package according to Maven Repository Layout
    |
    v
POST bundle to Portal Publisher API
    |
    v
Receive deployment ID and check status
    |
    v
Validation succeeds
    |
    v
Publish or require an administrator to publish on the Portal
~~~

The API uses a Central Portal user token. With the API, the token username/password pair is combined according to the authentication rules and sent in the `Authorization` header. Do not hard-code tokens into `build.gradle.kts` or committed scripts. The official API documentation is the authoritative reference for endpoints, headers, data types, and deployment states.

If a team writes its own Gradle task or client calling the API, the team is responsible for maintaining the client, handling network errors, retries, status polling, and updating when the API changes. Sonatype supports the API according to its documentation; Sonatype does not support custom Gradle client code written by the team.

### 3.3. Bundle upload

The Central Portal allows uploading an archive containing multiple components and accompanying files. The archive must follow the Maven Repository Layout, including group/artifact/version paths, POMs, artifacts, signatures, and checksums as required.

A ZIP bundle can be created by a Gradle task or pipeline. Publishers upload via the Portal UI; if automating, use the Publisher API with the appropriate publishing type. This approach does not require a specialized Gradle publishing plugin, but the project is responsible for constructing a properly structured bundle and inspecting all files before upload.

## 4. Community Gradle plugins: examples and support boundaries

Sonatype lists several community options in its Gradle documentation. The list and project activity levels may change; common examples include:

| Tool/plugin | Description | Support boundary |
| --- | --- | --- |
| Vanniktech Gradle Maven Publish Plugin | Automatically configures publications for Java, Kotlin, Android and integrates with the Central Portal | Community-maintained plugin; contact the authors for plugin issues |
| JReleaser | Release automation tool with Gradle integration and Central Publisher Portal support | The JReleaser project maintains the tool; not an official Sonatype Gradle plugin |
| Gradle Nexus Publish Plugin | Interacts with the Nexus staging API; can use the compatible Portal OSSRH Staging API | Community-maintained plugin; Sonatype supports the compatibility service within its documented scope |
| GradleUp NMCP and other Portal plugins | Community options connecting to the Central Portal or custom workflows | Check authors, releases, docs, license, and support channels for each project |

Sonatype's documentation may list a plugin under alternatives while simultaneously stating those plugins are **not supported by Sonatype**. Being listed only informs users that options exist; it is not a security certification, compatibility guarantee, or support commitment.

### 4.1. Vanniktech plugin example

The Vanniktech Gradle Maven Publish Plugin is a popular community option. The project's documentation guides configuration for the Central Portal, GPG signing, and POM metadata. Kotlin DSL example:

~~~kotlin
plugins {
    id("com.vanniktech.maven.publish") version "YOUR_VERIFIED_PLUGIN_VERSION"
}

mavenPublishing {
    publishToMavenCentral()
    signAllPublications()
}
~~~

Replace `YOUR_VERIFIED_PLUGIN_VERSION` with a concrete verified version. Do not use placeholders in real builds. The plugin can auto-detect certain project types and configure source/Javadoc publications; still read the guide for Java, Kotlin, Android, or Kotlin Multiplatform used by the project.

The plugin requires a Central Portal user token and a GPG signing key. The plugin's documentation recommends user-level Gradle properties or environment variables in CI. The publishing username/password are the user token created in the Central Portal, not the Portal login password.

Example property names:

~~~properties
mavenCentralUsername=TOKEN_USERNAME_FROM_SECRET_STORE
mavenCentralPassword=TOKEN_PASSWORD_FROM_SECRET_STORE
~~~

Real values must be loaded from a secret store or personal configuration outside Git. Never commit tokens or private keys into the repository. Consult the documentation of the pinned plugin version to confirm exact property names, signing setup, publishing behavior, and automatic release options.

### 4.2. JReleaser example

JReleaser is a standalone release tool with Gradle integration. Sonatype notes JReleaser in the community plugins section of its Gradle documentation and highlights its ability to publish through the Central Publisher Portal. This is an option when a team wants to manage multiple release steps beyond solely uploading Maven artifacts.

When evaluating JReleaser, check:

- Whether the Gradle plugin version and JReleaser core version are compatible.
- Whether the Central Portal configuration uses a user token or which authentication mechanism it uses.
- How bundles are prepared, artifacts are signed, and metadata is provided.
- How deployment status is checked and how manual/automatic release is selected.
- The project's issue channels, release notes, and license.

Sonatype supports the Portal API according to its documentation; errors in JReleaser configuration or integration code must be handled through JReleaser's support channels.

## 5. Gradle maven-publish does not imply Central Portal integration

Gradle includes the built-in `maven-publish` plugin to create `MavenPublication` and send artifacts to a Maven repository. This plugin is a Gradle component, not a community plugin. However, it **does not natively implement the full Central Publisher Portal workflow** such as creating deployments, managing states, validation, and publishing.

Example configuration for a standard Maven repository:

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("library") {
            from(components["java"])
        }
    }
    repositories {
        maven {
            name = "releaseRepository"
            url = uri("https://repo.example.org/maven/releases")
        }
    }
}
~~~

This snippet can publish to a compatible Maven repository. Replacing the URL with a legacy OSSRH endpoint does not make it a current Central Portal client. OSSRH reached end of life on June 30, 2025; legacy workflows must move to the Portal or a compatibility service published by Sonatype.

### Using maven-publish via the OSSRH Staging API

Sonatype maintains the Portal OSSRH Staging API as a service partially compatible with the Nexus Repository Manager 2 staging API. Sonatype's documentation lists Gradle `maven-publish` in the compatibility-tested group, though integration requires a manual step for deployments to be transferred into the Central Publisher Portal.

For “Maven-API-like” plugins that only send `PUT` requests against a Maven repository structure, the repository URL is replaced with the compatibility endpoint:

~~~kotlin
publishing {
    repositories {
        maven {
            name = "portalOssrhStaging"
            url = uri(
                "https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/"
            )
            credentials {
                username = providers.gradleProperty("centralTokenUsername").orNull
                password = providers.gradleProperty("centralTokenPassword").orNull
            }
        }
    }
}
~~~

Credentials must be a Central Portal user token. Legacy OSSRH tokens will not authenticate against this service and may receive HTTP 401. The property names in the example are project conventions; supply them via Gradle user properties or a secret store.

### Extra step for deployments to appear in the Portal

`PUT` commands following the Maven layout do not clearly tell the service when a deployment begins and ends. According to Sonatype documentation, for this type of API, the service currently isolates staging by IP. After uploading all artifacts, CI must call the OSSRH Staging API's manual upload endpoint from the **same IP** that performed the upload:

~~~text
POST /manual/upload/defaultRepository/<namespace>
~~~

Or use the repository search endpoint to obtain the repository key and send the corresponding upload request. Therefore, simply running `maven-publish`'s publish task may not be enough for the deployment to appear in the Portal. You must implement the deployment transfer step properly and check status in the Central Portal.

This is a limited compatibility path, not the direct Portal Publisher API. Read Sonatype's known limitations section before choosing this approach for distributed CI or multi-publisher setups.

## 6. Using the Gradle Nexus Publish Plugin via the compatibility layer

If a project already uses the Gradle Nexus Publish Plugin to manage staging repositories under the legacy OSSRH workflow, Sonatype documents how to switch endpoints to the Portal OSSRH Staging API.

Configuration example:

~~~kotlin
nexusPublishing {
    repositories {
        sonatype {
            nexusUrl.set(
                uri("https://ossrh-staging-api.central.sonatype.com/service/local/")
            )
            snapshotRepositoryUrl.set(
                uri("https://central.sonatype.com/repository/maven-snapshots/")
            )
        }
    }
}
~~~

This is an endpoint configuration example per Sonatype's documentation; credential properties and staging profiles may need additional configuration depending on the plugin version. When using the Nexus staging plugin, the repository is promoted into the Portal when the staging repository is closed. A Portal user token must be used instead of a legacy OSSRH token.

### Limitations to understand upfront

- The OSSRH Staging API is a **partial** compatibility implementation, not a full Nexus Repository Manager 2 instance.
- Staging repositories are scoped per user; multiple users writing to the same staging repository is not supported per published limitations.
- With the Maven-like API, staging repositories are isolated by IP.
- The repository must be closed or manually submitted to the Portal before it appears in Deployments.
- Once a deployment has been transferred into the Portal, its contents cannot continue to be modified like an old open staging repository; if errors occur, handle them via the drop/redeploy workflow.

Therefore, test with the exact plugin version, CI runners, and real network setup before switching production releases.

## 7. Distinguishing the direct Portal API from the OSSRH Staging API

Both interfaces are operated by Sonatype, but their goals and usage differ:

| Criterion | Portal Publisher API | Portal OSSRH Staging API |
| --- | --- | --- |
| Purpose | Direct publishing interface for the Central Publisher Portal | Compatibility layer supporting legacy Nexus staging plugins/workflows |
| Upload style | Submits a deployment bundle via API | Emulates part of the Maven/Nexus staging API |
| Deployment identification | API returns a clear deployment ID | Has request grouping rules; Maven-like API depends on IP |
| Status tracking | Uses the status endpoint by deployment ID | Has repository search endpoints and manual upload APIs |
| Best suited for | New clients or pipelines capable of building a bundle | Legacy plugins needing minimal-change migration |
| Limitations | Team must build and maintain its own client if not using an integrated plugin | Has known limitations regarding users, IP, staging, and Portal transfer steps |

When starting a new project and wanting Gradle automation, prioritize evaluating a community plugin that integrates the Portal API directly, or build a bundle yourself and call the Publisher API. Only choose the OSSRH Staging API when maintaining a legacy plugin or when its limitations fit your release infrastructure.

## 8. Criteria for choosing a community plugin

Because community plugins are not supported by Sonatype, the team must assess risk and maintainability itself.

### 8.1. Project health

- Are there recent releases and a clear changelog?
- Are there accountable maintainers and a security issue handling process?
- Are there unresolved issues related to Central Portal, signing, or Gradle compatibility?
- Is the plugin tested on the Gradle/JDK versions used by the project?
- Does the license align with the organization's policies?

### 8.2. Publishing path

- Does the plugin call the Portal Publisher API directly, use the OSSRH Staging API, or only publish to arbitrary Maven repositories?
- Does it generate bundles compliant with the Maven Repository Layout?
- Does it support deployment IDs, status polling, and release/drop?
- Does it support the new Central Portal user tokens?
- Does it distinguish between manual release and automatic release?
- Does it handle retries without creating duplicate deployments or sending incomplete artifacts?

### 8.3. Publication quality

- Does the POM include `name`, `description`, `url`, `licenses`, `developers`, and `scm`?
- Are source JARs and Javadoc JARs generated as appropriate for the project type?
- Are all artifacts signed as required?
- Are checksums and signatures generated for the exact final files?
- Do multi-module publications have accurate GAV, classifiers, and dependency metadata?

### 8.4. Support boundaries

Before putting a plugin into the release pipeline, document clearly:

| Component | Point of contact on failure |
| --- | --- |
| Community plugin, DSL, tasks, or plugin bugs | Plugin maintainers/authors |
| Portal Publisher API per API contract | Sonatype Central Support per API documentation |
| OSSRH Staging API compatibility service | Sonatype within service scope and known limitations |
| Organization-written Gradle build logic | The organization's build/release team |
| GPG keys, user tokens, CI secrets, and namespace permissions | The organization's release process owner |

Do not open a Sonatype ticket for logic bugs inside a community plugin merely because the plugin sends artifacts to Central. Sonatype's documentation directs users to contact plugin authors for community projects.

## 9. Testing a plugin before release

Do not test a plugin by immediately releasing a production version. Use a verified namespace and an appropriate test workflow to validate the entire flow.

1. **Pin the plugin version:** use a concrete version, never dynamic versions or `latest`.
2. **Pin Gradle/JDK:** use the Gradle Wrapper and JDK baseline that CI will run.
3. **Check credentials:** use a Central Portal user token in a secret store; never use legacy OSSRH tokens or Portal login passwords.
4. **Check signing:** configure a dedicated GPG key and verify signatures before uploading.
5. **Check the bundle:** confirm the POM, JAR, sources, Javadoc, signatures, and checksums follow the proper layout.
6. **Run a test publish:** choose manual release if you need to review the deployment before releasing.
7. **Monitor status:** inspect the deployment ID, validation errors, and status on the Central Portal.
8. **Verify artifacts post-publish:** re-download the POM/JAR/classifiers/signatures and verify in a clean environment.
9. **Record support owners:** document the plugin version, API URLs, maintainers, and incident handling process.

A successful build only proves the task finished. It does not by itself prove the deployment was received by the Portal, validation passed, or artifacts were published and synchronized to Maven Central.

## 10. Situational decision guide

| Context | Option to evaluate | Rationale |
| --- | --- | --- |
| New Gradle project wanting direct Central Portal operations | Community plugin supporting the Portal API, or custom bundle + Publisher API | No dependence on legacy OSSRH protocols |
| Java/Kotlin/Android project needing automated publication setup | Vanniktech plugin or JReleaser | Provides DSL support for project types and Central Portal; team must evaluate the plugin |
| Project already using Gradle Nexus Publish Plugin | Portal OSSRH Staging API | Has a compatibility migration path documented by Sonatype |
| Project using only Gradle `maven-publish` | Bundle + Publisher API, or OSSRH Staging API with manual upload step | Plain `maven-publish` does not manage Portal deployment lifecycles |
| Project able to use Maven as the publishing step | Central Publishing Maven Plugin | This is the Maven publishing plugin directly provided by Sonatype |
| Organization wanting tight control over the entire release client | Build bundle and use Portal Publisher API | Full control over upload, status, publish, and drop; in return, must maintain the client |

No single option fits every project. Decisions should be based on tolerance for community dependencies, automation requirements, client maintainability, and support boundaries the organization can assume.

## 11. Common errors and troubleshooting

| Symptom | Possible cause | Solution |
| --- | --- | --- |
| Thought Sonatype had an official Gradle plugin but could not find it | Current docs announce no official Gradle plugin for the Central Portal | Check Sonatype's Gradle page; choose a community plugin, bundle/API, or compatibility service |
| Vanniktech plugin publish fails and Sonatype declines plugin support | The plugin is a community project outside Sonatype's plugin support scope | Check Vanniktech docs/issues; only escalate Portal API issues to Sonatype with proper evidence |
| Gradle `maven-publish` upload succeeds but Portal has no deployment | Maven-like API was not manually transferred to Portal or requests were grouped by IP | Execute the manual upload endpoint per OSSRH Staging API guide, from the same IP |
| CI uses OSSRH token and receives HTTP 401 | Legacy OSSRH token does not work with the Central Portal compatibility service | Generate a Portal user token and update secrets |
| Nexus staging plugin fails to close repository | Endpoint still points to legacy OSSRH or plugin configuration is incompatible | Switch endpoint to OSSRH Staging API and check plugin version |
| Multiple runners submitting the same deployment get mixed up | Maven-like compatibility service isolates requests by IP | Keep upload and manual upload on the same runner/IP; or switch directly to the Portal API |
| Green build but artifact does not appear on Central | Deployment was only uploaded/validated, not yet published or synchronized | Check deployment status in Portal and publish step |
| Missing sources/Javadoc or signatures in bundle | Plugin did not generate all prerequisites or publication is misconfigured | Check archive tasks, Signing Plugin, and staged file list |
| Plugin version upgrade changes release behavior | Changes in plugin DSL, API, or defaults | Read changelog, test in staging, and pin version after verification |
| Unclear where to send support tickets | Confused support boundaries between plugin and service | Contact maintainers for community plugins; contact Central Support for Sonatype-provided APIs/services |

When investigating, record the Gradle version, plugin ID/version, API path, endpoint configuration, deployment status, and sanitized error messages with secrets removed. Never include user tokens, private keys, or passphrases in issue reports.

## 12. Practical exercises

### Exercise 1: Which plugin is supported by Sonatype?

A team sees the Vanniktech plugin listed on Sonatype's Gradle documentation page and concludes the plugin is officially supported by Sonatype.

**Question:** Is that conclusion correct?

**Answer:** No. Sonatype lists the plugin under community alternatives and explicitly states those plugins are not supported by Sonatype. The plugin is maintained by community authors; Sonatype supports its own services/APIs within documented scope.

### Exercise 2: Does Gradle maven-publish automatically publish to the Portal?

A project declares `maven-publish` and configures a repository URL. The publish task succeeds, yet no deployment appears in the Central Portal.

**Question:** Why could this situation happen?

**Answer:** `maven-publish` is a Gradle plugin for sending files via the Maven repository protocol; it does not manage Portal deployment lifecycles on its own. If using the OSSRH Staging API, the Maven-like workflow requires a manual upload step to the Portal per the guide, and requests may be isolated by IP.

### Exercise 3: Choosing a path for a new project

A team starts a new Gradle project, wants to publish directly to the Central Portal, and has no need to keep legacy OSSRH plugins.

**Question:** Which options should be evaluated first?

**Answer:** Evaluate community plugins with Portal API integration such as Vanniktech/JReleaser, or build a bundle following Maven Repository Layout and call the Portal Publisher API. Compare support owners, release notes, Gradle/JDK compatibility, signing, metadata, and deployment tracking capabilities. Do not assume an official Sonatype Gradle plugin exists.

### Exercise 4: Maintaining a legacy Nexus plugin

A project is currently using the Gradle Nexus Publish Plugin and wants to migrate off OSSRH.

**Question:** What migration mechanism does Sonatype provide and what must be changed?

**Answer:** You can use the Portal OSSRH Staging API compatibility service. Replace the legacy OSSRH endpoint with `ossrh-staging-api.central.sonatype.com` per documentation, replace the OSSRH token with a Central Portal user token, and test the repository close/upload workflow. Test the service's limitations before releasing.

### Exercise 5: Distinguishing support contacts

The Vanniktech plugin fails while generating the sources JAR; at the same time, the Portal Publisher API returns an HTTP error when uploading a bundle.

**Question:** Where should the two issues be routed?

**Answer:** The failure generating the sources JAR belongs to the plugin/build logic, so inspect Vanniktech's documentation and issues. The error communicating with the Portal Publisher API belongs to Sonatype's service/API; gather the request ID, status, and sanitized logs to contact Central Support.

### Exercise 6: Evaluating risk of the Maven-like API

Two CI runners on two different IP addresses upload artifacts together through the OSSRH Staging API using Gradle `maven-publish`. The deployment gets split or fails to appear as expected.

**Question:** What is the likely cause and how should it be resolved?

**Answer:** The Maven-like API currently isolates requests by IP because the `PUT` protocol does not explicitly describe deployment boundaries. Keep uploads and manual uploads on the same IP/runner, avoid splitting a single deployment across multiple runners, or switch directly to the Portal Publisher API to manage deployment IDs explicitly.

## Official references

- [Sonatype: Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/) — official Gradle plugin status and list of community options.
- [Sonatype: Portal OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/) — compatibility service, tested compatible plugins, endpoints, authentication, and limitations.
- [Sonatype: Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — Central Publishing Maven Plugin and credentials configuration.
- [Sonatype: Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — bundle upload, deployment polling, and publishing.
- [Sonatype: Publishing by Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/) — Maven Repository Layout and archive upload.
- [Vanniktech Gradle Maven Publish Plugin](https://github.com/vanniktech/gradle-maven-publish-plugin) — community plugin documentation.

When selecting a Gradle tool for Maven Central, clearly determine **who maintains the plugin, which API is invoked, and who provides support on failure**. Sonatype directly provides the Portal API, bundle upload, the Maven publishing plugin, and the OSSRH Staging API compatibility service; community Gradle plugins can connect to these services but remain the responsibility of their own maintainers. Distinguishing that boundary properly helps the team choose a release workflow that can be controlled, maintained, and troubleshot over the long term.
