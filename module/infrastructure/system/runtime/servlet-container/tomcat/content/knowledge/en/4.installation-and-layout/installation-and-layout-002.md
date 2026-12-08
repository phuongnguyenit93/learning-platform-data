# Distinguishing Version Branches, Features, and Patches

When choosing Apache Tomcat for a Java application, three distinct aspects must be identified: the **version branch** the system will follow, the **feature set and API specifications** that branch implements, and the **specific release** being installed. These three concepts are related but not interchangeable.

For example, `10.1.62` is a specific release belonging to the `10.1.x` branch. The `10.1.x` branch implements Servlet 6.0 and requires Java 11 or higher. Release `10.1.62` contains the source state, bug fixes, and changes integrated up to that release. When `10.1.63` arrives, the application remains on the `10.1.x` branch, but moves to a newer revision.

Choosing the right branch ensures the application stays compatible with Java, the Servlet API, and libraries in use. Tracking the exact release ensures the system receives bug fixes and security updates. Simply recording "running Tomcat 10" without noting the branch and release number is insufficient for assessing compatibility or operational risk.

## 1. How to Read Tomcat Version Numbers

### 1.1. The `X.Y.Z` Structure

Tomcat uses the `X.Y.Z` version format. According to the terminology in the project's official upgrade documentation, `X.Y` is the major version number, while `Z` is the revision number within that version.

Example:

```text
11.0.29
│  │  └── Z: revision/release within the 11.0 branch
│  └───── Y: component of the major version
└──────── X: component of the major version

Release branch: 11.0.x
Specific release: 11.0.29
```

The following examples illustrate upgrade types:

| Transition | Classification per Tomcat Docs | Meaning |
|---|---|---|
| `9.0` → `10.1` | Major upgrade | Moving to a different major version; must read migration guides and verify app/config compatibility |
| `10.1.20` → `10.1.21` | Minor upgrade | Upgrading within the same `10.1` major version, usually to get bug fixes and branch updates |
| `10.1.61` → `10.1.62` | Release upgrade within the same branch | Staying on `10.1.x`, moving to a newer revision |

Do not mechanically apply Semantic Versioning conventions from JavaScript or Maven libraries to interpret Tomcat version numbers. Tomcat documentation calls moving from `10.1` to `11.0` a major upgrade, and moving from `10.1.20` to `10.1.21` a minor upgrade. When planning, use Tomcat's own terminology and migration guides.

### 1.2. What is a Version Branch?

A version branch (release branch or release line) is a series of releases sharing the same `X.Y`, for example:

- `9.0.x`: releases `9.0.120`, `9.0.123`, `9.0.124` belong to the same branch.
- `10.1.x`: releases `10.1.60`, `10.1.61`, `10.1.62` belong to the same branch.
- `11.0.x`: releases `11.0.27`, `11.0.28`, `11.0.29` belong to the same branch.

A branch has its own API baseline, minimum Java level, default behaviors, and support policy. Subsequent `Z` releases update that branch as documented in its changelog. Thus, the branch is an architectural and long-term compatibility choice; the `Z` number is the specific update level requiring regular tracking.

### 1.3. Releases, Patches, and Source Patches

In operational discussions, the word "patch" is commonly used in two senses:

1. **Patch release / revision:** the `Z` part of the version number, such as upgrading from `10.1.61` to `10.1.62`.
2. **Source patch:** a specific source code change (diff or commit) fixing a bug or vulnerability.

These two concepts are different. Apache Tomcat does not normally issue separate binary patch files for individual vulnerabilities. To receive fixes in binary form, operators must upgrade to a Tomcat release containing that fix. The project may publish source patch/commit references so organizations can build custom Tomcat binaries, but applying and testing source patches is the organization's responsibility.

Do not look at the `Z` number and assume a release only contains security fixes. A release changelog can list bug fixes, security fixes, enhancements, features, default changes, and deprecated APIs. Read the branch changelog and relevant security advisories before deploying.

## 2. Version Branches Determine Feature and API Baselines

Tomcat is an implementation of a subset of Jakarta EE/Java EE technologies, focusing on Servlet, Pages (JSP), Expression Language, WebSocket, Annotations, and Authentication. Tomcat is not a full Jakarta EE application server. When choosing a version, verify the exact specifications your application requires.

### 2.1. Currently Supported Branches

**Table information** was cross-checked against the Apache Tomcat "Which Version Do I Want?" page on 2026-11-28. Latest release numbers change over time; re-verify before every installation or upgrade.

| Branch | Servlet | Pages (JSP) | EL | WebSocket | Authentication | Minimum Supported Java | Latest Release at Reference Date |
|---|---:|---:|---:|---:|---:|---:|---:|
| Tomcat `11.0.x` | 6.1 | 4.0 | 6.0 | 2.2 | 3.1 | Java 17 | `11.0.29` |
| Tomcat `10.1.x` | 6.0 | 3.1 | 5.0 | 2.1 | 3.0 | Java 11 | `10.1.62` |
| Tomcat `9.0.x` | 4.0 | 2.3 | 3.0 | 1.1 | JASPIC 1.1 | Java 8 | `9.0.124` |

Implications when choosing a branch:

- **Tomcat 11.0.x:** implements Jakarta EE 11 specifications. This is the current development branch in the support matrix, requiring Java 17 or higher, and is suitable when frameworks, libraries, and application code are compatible with Jakarta Servlet 6.1.
- **Tomcat 10.1.x:** implements Jakarta EE 10 specifications, requiring Java 11 or higher. This is the choice for applications needing a Jakarta EE 10 baseline or needing preparation time before moving to Tomcat 11.
- **Tomcat 9.0.x:** implements Java EE 8 specifications, requiring Java 8 or higher and still using the `javax.*` namespace for corresponding Java EE APIs. This branch is useful for legacy applications unable to migrate to Jakarta yet, though the end-of-support date for 9.0.x has been announced as 2027-03-31.

The Java numbers in the table represent the minimum Java levels according to the Tomcat project's support matrix, not a recommendation that every production application run on that exact minimum Java version. Organizations must also factor in Java vendor support policies, frameworks, drivers, libraries, and operating systems.

### 2.2. Tomcat 9 and Tomcat 10+ Differ in Namespace

The critical boundary between Tomcat 9 and Tomcat 10 is the transition from Java EE to Jakarta EE. Implemented APIs shifted their primary namespace from `javax.*` to `jakarta.*`.

Examples:

| API on Tomcat 9 / Java EE | API on Tomcat 10+ / Jakarta EE |
|---|---|
| `javax.servlet.Servlet` | `jakarta.servlet.Servlet` |
| `javax.servlet.http.HttpServlet` | `jakarta.servlet.http.HttpServlet` |
| `javax.servlet.Filter` | `jakarta.servlet.Filter` |
| `javax.servlet.ServletContext` | `jakarta.servlet.ServletContext` |
| `javax.websocket.Session` | `jakarta.websocket.Session` |

This is a change in package names and binary APIs. A class compiled to implement `javax.servlet.Servlet` does not automatically become an implementation of `jakarta.servlet.Servlet`. Consequently, a WAR running on Tomcat 9 generally cannot be copied as-is onto Tomcat 10 or 11 and expected to run normally.

Do not blindly replace every `javax` string with `jakarta`. Many `javax.*` packages belong to Java SE and remain unchanged, such as `javax.sql.DataSource`, `javax.naming.InitialContext`, `javax.crypto`, and `javax.net`. Convert only Java EE/Jakarta EE APIs whose namespaces changed, along with related dependencies, descriptors, and configurations.

Tomcat provides the Apache Tomcat Migration Tool for Jakarta EE to help convert applications. On Tomcat 10 versions supporting deployment-time conversion, Java EE applications can be placed in `$CATALINA_BASE/webapps-javaee` for Tomcat to convert and copy into `webapps`. While this reduces manual effort, it does not replace testing frameworks, libraries, reflection, XML configurations, serialized data, and external integrations.

### 2.3. Tomcat 10.0 and 10.1 Do Not Share the Same Support Status

Saying "Tomcat 10" is not specific enough. The `10.0.x` branch implements Jakarta EE 9 / Servlet 5.0, but reached end-of-life (EOL) on 2022-10-31. The `10.1.x` branch implements Jakarta EE 10 / Servlet 6.0 and is the supported branch in the current matrix.

When a system states "upgraded to Tomcat 10," verify precisely whether it is `10.0.x` or `10.1.x`. Do not select `10.0.x` for new deployments just because the major number starts with 10.

## 3. Support Lifecycle and Release Status

### 3.1. Supported, Superseded, Archived, and EOL

Apache's version page classifies supported branches and end-of-life branches. This status directly impacts the ability to receive bug-fix and security-fix releases.

| Branch | Status as of 2026-11-28 | Key Dates |
|---|---|---|
| `11.0.x` | Supported | Current development branch; Java 17+ |
| `10.1.x` | Supported | Jakarta EE 10; Java 11+ |
| `9.0.x` | Supported, end date announced | Planned/announced end of support: 2027-03-31 |
| `10.0.x` | Superseded, EOL | 2022-10-31 |
| `8.5.x` | Archived, EOL | 2024-03-31 |
| `8.0.x` | Superseded, EOL | 2018-06-30 |
| `7.0.x` | Archived, EOL | 2021-03-31 |

"Available for download" does not mean "still supported." Older releases may remain in archive repositories for recovery or research, but you must not assume the project continues issuing fixes for them.

For Tomcat 9, the project announced the end of support for `9.0.x` on 2027-03-31 and plans to offer extended support via a `9.1.x` branch after `9.0.x` ends. As of the reference date, do not treat `9.1.x` as an active stable branch if the versions page does not yet list it as supported. Check the latest announcements before long-term planning.

### 3.2. Alpha, Beta, and Stable

When a new major branch begins, releases may pass through different maturity levels:

- **Alpha:** under active development, subject to major changes, and unsuitable for production.
- **Beta:** more mature, but may still have incomplete features or bugs requiring fixes; should not be assumed production-stable by default.
- **Stable:** the release level targeted by the project for production use. Stable releases may still contain minor bugs and continue receiving subsequent updates.

Stable status does not mean the branch stops changing. A stable branch can still receive new releases for bug fixes, security updates, enhancements, or deprecating old APIs.

### 3.3. How Does EOL Affect Production?

When a branch reaches end of support:

1. The project may stop publishing official fixes for that branch.
2. New vulnerabilities may be fixed on supported branches without corresponding binaries for the EOL branch.
3. Security policies or compliance audits may mandate an upgrade.
4. New frameworks, libraries, and ecosystems may stop testing against the old branch.
5. Operations teams must bear the risk of maintaining it themselves or rely on third-party vendor support.

EOL does not automatically cause servers to stop running. Applications may continue working technically, but security risks and maintenance costs rise. Plan branch migrations before the EOL date instead of waiting until a vulnerability emerges or library support ends.

## 4. Branch Features and Per-Release Changes

### 4.1. Distinguishing Three Layers of Changes

When reading release notes, categorize contents into three layers:

| Layer | Examples | Typical Impact |
|---|---|---|
| Branch-level changes | Moving from Servlet 4.0 to 6.0; changing `javax.servlet` to `jakarta.servlet` | May require modifying source code, dependencies, descriptors, frameworks, and build pipelines |
| Features/enhancements in a release | Adding or improving connectors, TLS, HTTP/2, resource management, logging, or clustering | May require new configuration, compatibility testing, and performance evaluation |
| Bug fixes/security fixes in a release | Fixing request handling bugs, JDBC pool bugs, memory bugs, or security vulnerabilities | May require release upgrade, regression testing, and checking related behavior |

This distinction helps interpret information accurately. The branch typically defines the specification baseline and major API level. However, do not assume every feature only arrives in a new major branch: individual release changelogs can introduce features, enhancements, or deprecations within the same branch.

### 4.2. Features Can Depend on the Environment

A feature supported by a Tomcat branch does not automatically work in every setup. Availability may depend on:

- The Java runtime version and APIs provided by the JVM.
- The active Connector, such as NIO, NIO2, or specific protocol configurations.
- Native libraries such as Tomcat Native/OpenSSL if required by the feature or deployment.
- Configuration in `server.xml`, Context descriptors, and application settings.
- Proxies/load balancers, TLS termination, and protocols negotiated by clients.
- Framework versions, JDBC drivers, and third-party libraries.

For example, Tomcat 9 supports HTTP/2; starting from Tomcat 9.0.0.M18, Java 9+ or Tomcat Native can satisfy HTTP/2 deployment requirements. Similarly, using OpenSSL, JSSE, or a specific TLS protocol depends on the Connector, native libraries, and configuration. Therefore, when evaluating a feature, review the release notes, configuration documentation, and runtime environment together.

### 4.3. Deprecation Does Not Mean Immediate Removal

Marking an API or mechanism as deprecated means the project recommends migrating to an alternative and may remove it in a future version. During the transition period, the feature may continue working, but you should not build new functionality depending on it when an alternative exists.

When encountering a deprecated entry in a changelog:

1. Identify the exact deprecated component: API, class, configuration, connector, or security mechanism.
2. Read any notes regarding the planned removal version.
3. Find the project-recommended replacement.
4. Check whether applications or configurations use that component.
5. Plan a replacement before upgrading to a branch that may remove it.

For example, in the November 2026 Tomcat release announcements, JAAS Realm was marked deprecated and slated for removal in Tomcat 12. This information must be factored into upgrade plans if a system uses that Realm.

### 4.4. Example of Reading Release Notes

As of the reference date 2026-11-28, the latest releases announced by Apache on the three branches were:

| Branch | Latest Announced Release | Announcement Date on Project Page |
|---|---|---|
| `11.0.x` | `11.0.29` | 2026-11-13 |
| `10.1.x` | `10.1.62` | 2026-11-16 |
| `9.0.x` | `9.0.124` | 2026-11-13 |

These release announcements note items such as multiple fixes for `jdbc-pool`, deprecation of JAAS Realm, and deprecation of `EncryptInterceptor` in favor of TLS-PSK for cluster traffic encryption. The announcements also link to each branch's changelog for the full list of changes.

For example, if a system runs `10.1.61`, do not just read the headline "10.1.62 released" and deploy immediately. Open the changelog from `10.1.61` to `10.1.62`, check for fixes affecting JDBC pools, Realms, cluster encryption, or active configurations, and run appropriate tests.

## 5. Choosing a Tomcat Branch for a Java Application

### 5.1. Gather Prerequisites Before Choosing

Before deciding on a branch, obtain the following information:

| Aspect | Questions to Answer |
|---|---|
| Java runtime | Which Java does the app run? Can the JDK be upgraded to the new branch's minimum? |
| Servlet namespace | Does the source code use `javax.servlet` or `jakarta.servlet`? |
| Servlet/JSP specification | Which specification levels do the framework and app require? |
| Framework | Do Spring, Struts, JSF, or other frameworks support the target Tomcat branch? |
| Dependencies | Are drivers, auth libraries, logging, WebSocket, and integration libraries compatible? |
| Server config | Are there custom Connectors, Realms, custom Valves, JNDI, or cluster configs to migrate? |
| Support | Will the target branch remain Apache-supported over the desired operational lifespan? |
| Environment | Are there reverse proxies, native libraries, container images, or embedded Tomcat instances needing separate upgrades? |

Do not pick a branch solely based on the newest Java number or highest Tomcat number. Application compatibility and support lifespan must be evaluated together.

### 5.2. Illustrative Decision Matrix

| Scenario | Branch to Evaluate | Rationale and Action Items |
|---|---|---|
| New app, framework supports Jakarta Servlet 6.1 and Java 17+ | `11.0.x` | Choose the current development branch; verify dependencies and run integration tests |
| App needs Jakarta EE 10 / Servlet 6.0 or framework not ready for 11 | `10.1.x` | Stable branch supporting Servlet 6.0, Java 11+; monitor support schedule and prepare next step |
| Legacy app using `javax.servlet` unable to convert immediately | `9.0.x` during transition | Still supported at reference date but EOL announced for 2027-03-31; must have a Jakarta migration plan |
| System running `10.0.x` | Move to `10.1.x` or newer suitable branch | `10.0.x` is EOL; review migration guides and Jakarta EE 9 → 10 compatibility |
| System running `8.5.x` | Evaluate upgrade path through `9.0.x`, `10.1.x`, or `11.0.x` | `8.5.x` is EOL; read migration guides of intermediate branches and handle `javax` → `jakarta` if moving to 10+ |

For applications on Tomcat 9, continuing on `9.0.x` should only be a controlled transition measure if immediate migration is not feasible. The remaining time until end of support must be budgeted into release schedules and engineering plans.

### 5.3. Distinguishing Standalone Tomcat vs. Embedded Tomcat

Standalone Tomcat is usually upgraded by replacing the Tomcat distribution and adjusting configurations in `CATALINA_BASE`. Embedded Tomcat is packaged as a dependency inside the application or framework, so its version must be managed via build files, dependency management, or a BOM.

Example of an embedded dependency in Maven:

```xml
<dependency>
    <groupId>org.apache.tomcat.embed</groupId>
    <artifactId>tomcat-embed-core</artifactId>
    <version>10.1.62</version>
</dependency>
```

This illustrates a single artifact and version; real-world applications may use the Spring Boot BOM to coordinate multiple Tomcat modules consistently. Do not manually bump only `tomcat-embed-core` while leaving other embedded modules on incompatible versions. Inspect the dependency tree to confirm Tomcat artifacts align on the same release line.

Standalone Tomcat upgrade documentation does not fully cover upgrading embedded Tomcat. For embedded setups, consult framework documentation, dependency release notes, and application build configurations.

## 6. How to Read Changelogs and Security Advisories

### 6.1. Read the Correct Branch Changelog

Each branch has its own changelog. When running `10.1.61`, prioritize reading the Tomcat 10.1 changelog from your current version to the target version. When evaluating a branch transition, read the migration guides and changelogs for every involved version.

When scanning changelogs, look for keyword groups:

- **Security:** CVE, vulnerability, denial of service, information disclosure, authentication, authorization, request smuggling.
- **Connector/network:** HTTP, HTTP/2, TLS, OpenSSL, NIO, NIO2, AJP, WebSocket, proxy.
- **Runtime:** memory leak, thread, classloader, lifecycle, shutdown, startup.
- **Application APIs:** Servlet, JSP, EL, WebSocket, authentication, annotation, deprecation.
- **Resources:** JNDI, JDBC pool, session, clustering, logging, and resource management.

Do not read only the "Notable changes" section. That section typically summarizes highlights; the detailed changelog lists every change in the release.

### 6.2. Checking Security Advisories

The Apache Tomcat security page lists vulnerabilities addressed across supported and EOL branches. For each advisory, determine:

1. Affected versions or version ranges.
2. Exploitation conditions, such as required connectors, configurations, applications, or enabled features.
3. Severity and potential impact on your actual environment.
4. First version containing the fix on your active branch.
5. Temporary mitigations if immediate upgrade is not possible.

If a CVE is fixed in a specific release, check the advisory to confirm the fixed version. Do not assume installing a new release on a different branch will automatically be compatible with your current application.

### 6.3. Do Not Confuse Upstream Patches with OS Vendor Patches

Some operating systems or support vendors backport fixes into their packages without changing the upstream version string in an obvious way. Therefore, if Tomcat is installed via a package manager, check:

- The upstream version the package is based on.
- The vendor-specific package release/revision.
- Vendor security advisories and package changelogs.
- Support policies and fix delivery timelines for that package.

Do not compare only strings like `9.0.x` or `10.1.x` and conclude whether an OS package has or lacks a patch. Verify against the actual distribution source.

## 7. Upgrading Within the Same Branch

Upgrading from `10.1.61` to `10.1.62` stays on the `10.1.x` branch, yet still requires reviewing release notes and verifying post-deployment.

### 7.1. Before Upgrading

1. Document current Tomcat, Java, OS, connector, native library versions, and installation method.
2. Determine whether Tomcat is standalone or embedded.
3. Read changelogs from current to target version and recent security advisories.
4. Identify changes affecting configuration, dependencies, or application behavior.
5. Save the current artifact, customized configurations, secret references, and rollback plan.
6. Test in a staging environment matching production Java and configuration.

### 7.2. Upgrading Standalone Tomcat

In setups separating `CATALINA_HOME` and `CATALINA_BASE`, you can keep configuration data in `CATALINA_BASE` and update the distribution in `CATALINA_HOME` per organizational procedures. Verify the actual directory layout before replacing files.

Example version check on Linux:

```bash
"$CATALINA_HOME/bin/version.sh"
java -version
```

On Windows:

```bat
"%CATALINA_HOME%\bin\version.bat"
java -version
```

These commands verify the Tomcat and JVM versions used by the scripts. If the service is launched by a service wrapper, container image, or separate systemd unit, verify the exact paths and environment variables of the actual process.

After deploying the new version:

- Start Tomcat and inspect startup logs.
- Verify the correct Java runtime, Tomcat version, and Connectors.
- Confirm applications deployed and Contexts are running.
- Run health checks, smoke tests, and critical flow tests.
- Monitor access logs, exceptions, threads, connection pools, memory, and latency.
- Retain the old version and rollback config until the system stabilizes over the defined observation window.

### 7.3. Updating Packages or Container Images

If Tomcat is installed via a package manager, update following repository and vendor policies. Check package changelogs and security advisories to see which upstream fixes are included.

If running via container image, update the image tag or digest per build/deploy workflows. Do not use the `latest` tag as a production version control mechanism. Pin versions or digests, and verify base image, JDK, Tomcat, and entrypoint configs within the same release artifact.

### 7.4. When to Roll Back?

Roll back if the new release causes critical failures in startup, request routing, TLS, authentication, sessions, database access, or performance beyond operational thresholds. When rolling back, restore both the artifact and corresponding config/dependency changes; swapping only the binary while keeping modified configs may fail to restore the prior state.

Do not roll back a security fix to a vulnerable state without an approved risk decision. If the new release introduces an issue, look for a subsequent fixed release or suitable mitigation.

## 8. Upgrading Across Branches

Upgrading from Tomcat 9 to 10.1 or 11 is a major change because it switches branches and shifts the API platform from Java EE to Jakarta EE. Moving from 10.1 to 11 is also a major upgrade in Tomcat terminology, even though both use the `jakarta.*` namespace.

### 8.1. Do Not Copy Old Configurations Verbatim to a New Distribution

Upgrade documentation recommends starting from a fresh Tomcat installation (stock installation) and adjusting the new configuration files to suit the environment. `server.xml` is critical to review because structure and attributes can change across versions.

Files typically needing comparison and selective migration include:

- `conf/server.xml`
- `conf/web.xml`
- `conf/context.xml`
- `conf/tomcat-users.xml`
- `conf/logging.properties`
- `bin/setenv.sh` or `bin/setenv.bat` if present
- `conf/catalina.properties`
- `conf/catalina.policy`
- `conf/jaspic-providers.xml` if still used by the version and application

Distinguish default configurations of the new distribution from organizational customizations. Migrate only still-needed changes and check for removed, deprecated, or semantically altered attributes.

### 8.2. Read All Intermediate Migration Guides

If jumping across multiple branches, read the migration guides for all intermediate versions. For instance, moving from Tomcat 8.5 to Tomcat 10.1 requires reading the migration guides for Tomcat 9.0, Tomcat 10.0, and Tomcat 10.1. Moving further to 11.0 requires reading the 11.0 migration guide as well.

This is because changes may be introduced in an intermediate branch without the target version repeating every detail. Sequential reading helps uncover removed APIs, unsupported configs, default shifts, and new Java requirements.

### 8.3. Layers to Test When Switching Branches

| Area | Checks |
|---|---|
| Java runtime | Does the JDK meet the minimum and remain compatible with frameworks/drivers? |
| Servlet API | `javax.*` vs. `jakarta.*`; which dependencies need upgrading? |
| Build | Are compiler, Maven/Gradle plugins, BOM, and dependency tree consistent? |
| WAR | Do descriptors, annotations, web fragments, JSPs, and tag libraries run? |
| Security | Do Realms, authentication, authorization, TLS, and cookies/sessions behave correctly? |
| Connector | Do HTTP, HTTP/2, AJP, proxies, TLS, and timeouts work? |
| Resources | Do JNDI, DataSources, JDBC drivers, pools, and transactions work? |
| Logging/monitoring | Do access logs, JULI, JMX, metrics, and alerts still function? |
| Clustering/session | Are replication, routing, serialization, and failover compatible? |
| Operations | Are startup/shutdown, deploy/redeploy, health checks, backups, and rollbacks intact? |

### 8.4. Roadmap for Converting `javax` to `jakarta`

For applications currently on Tomcat 9:

1. Inventory all `javax.servlet`, `javax.websocket`, and related Java EE APIs across source code, dependencies, JSPs, and descriptors.
2. Verify that new framework versions support the corresponding Jakarta EE level.
3. Upgrade dependencies and build plugins to Jakarta-compatible versions.
4. Update packages/imports, annotations, XML descriptors, and integration configurations as needed.
5. Run the migration tool if appropriate, then inspect results via diff.
6. Recompile and run tests on Tomcat 10.1 or 11 depending on the target branch.
7. Test functionality, authentication, sessions, uploads/downloads, WebSockets, JNDI, and critical production flows.

The migration tool assists with converting some bytecode and configs, but cannot automatically resolve all behavioral differences, incompatible dependencies, or business logic issues. Always test the converted WAR on the exact target Tomcat version.

## 9. Tracking Versions After Deployment

### 9.1. Record Exact Versions

In an inventory or CMDB, record at minimum:

| Field | Example |
|---|---|
| Product | Apache Tomcat |
| Release line | `10.1.x` |
| Exact version | `10.1.62` |
| Java runtime | `17.0.x` |
| Install type | Standalone / OS package / Container / Embedded |
| Connector | NIO HTTP/1.1, HTTP/2, AJP if applicable |
| Native library | None / specific Tomcat Native version |
| Configuration baseline | Controlled config commit or artifact |
| Deployment date | Release deployment date |
| Support/EOL | Status and end-of-support date per Apache/vendor source |

This information helps cross-reference advisories, reproduce bugs, and plan upgrades. When using vendor packages, store both the upstream version and the package revision.

### 9.2. Monitor Official Information Sources

Follow these sources:

- **Which Version Do I Want?** page to know which branches are supported, minimum Java, and corresponding specifications.
- **Upgrading Apache Tomcat** page to distinguish major/minor upgrades and view configuration migration guidance.
- Branch-specific changelogs to review features, bug fixes, deprecations, and default changes.
- **Security** page to track CVEs, affected versions, and fixed releases.
- Branch migration guides when changing major versions.

Do not rely solely on old articles, blogs, or version numbers in an image tag. Support status and latest patches can change; Apache's project pages are the canonical source for upstream status.

### 9.3. Periodic Upgrade Cadence

An operational workflow can be divided into three rhythms:

1. **Monitor:** periodically check changelogs and security advisories for active branches.
2. **Assess:** classify changes by impact, determine if fixes apply to actual configurations, and prioritize security fixes.
3. **Deploy:** test in staging, roll out to production with monitoring, and save post-deploy version readback evidence.

Do not wait until major maintenance windows to check vulnerabilities. For critical security advisories, assess exposure and remediation timelines according to organizational incident response policies.

## 10. Walkthrough: Evaluating an Upgrade from `10.1.61` to `10.1.62`

Suppose an application runs standalone Tomcat `10.1.61`, Java 17, using Jakarta Servlet 6.0, a JDBC DataSource, and TLS at a reverse proxy.

**Step 1 — Record Baseline.** Verify the actual version via `version.sh`/`version.bat`, Java runtime, installation method, and `CATALINA_BASE` configuration.

**Step 2 — Check Branch.** Both `10.1.61` and `10.1.62` belong to `10.1.x`; this is an intra-branch upgrade, not a Java EE to Jakarta EE migration.

**Step 3 — Read Changelogs and Advisories.** Review changes from `10.1.61` to `10.1.62`, focusing on JDBC pool, Realm, cluster encryption, and newly announced security fixes. Verify whether the application uses any affected components.

**Step 4 — Prepare Test Build.** Use the `10.1.62` distribution with production-equivalent configuration. Keep Java and dependencies unchanged to isolate Tomcat's impact during the initial test pass.

**Step 5 — Test.** Start up, deploy the WAR, hit health endpoints, and verify database, session, authentication, proxy headers, TLS on relevant hops, access logs, and graceful shutdown.

**Step 6 — Controlled Rollout.** Update instance by instance or in small batches while watching startup errors, HTTP 5xx rates, latency, pool usage, and logs. Halt rollout if thresholds are exceeded.

**Step 7 — Verify and Update Inventory.** Re-run version checks on the actual running process, record `10.1.62`, deployment time, and smoke test results. Retain old artifacts for rollback during the observation period.

This case requires no `javax`-to-`jakarta` conversion because the app already runs on branch 10.1. Still, reading changelogs and testing remain mandatory because new releases can alter behavior or fix components the app relies on.

## 11. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "Tomcat 10" is enough to identify the version | Must distinguish EOL `10.0.x` from supported `10.1.x` as of reference date |
| `10.1.62` is a new branch | It is a specific release within the `10.1.x` branch |
| Patch releases only fix CVEs | Changelogs can include bug fixes, features, enhancements, deprecations, and security fixes |
| Upgrading Tomcat 9 to 10 only requires swapping installation files | Must address `javax` → `jakarta` namespace, frameworks, dependencies, descriptors, and configs |
| Stable Tomcat will no longer change | Stable branches continue receiving bug-fix releases and updates |
| Old versions being downloadable means they are supported | Archives preserve legacy artifacts; verify support/EOL status separately |
| Apache provides individual binary patches per CVE | Normally requires upgrading to a Tomcat release containing the fix; source patches may be published separately |
| All features are immediately available upon switching branches | Features also depend on Java, connectors, native libraries, configs, and clients |
| Embedded Tomcat can be upgraded like standalone | Embedded requires upgrading dependencies/BOM and testing with the framework |
| Every `javax` can be replaced with `jakarta` | Only Java EE/Jakarta EE APIs changed namespaces; many Java SE packages remain under `javax` |

## 12. Key Takeaways

- Tomcat branches follow `X.Y.x`; specific releases follow `X.Y.Z`. In Tomcat documentation, `X.Y` is the major version number and `Z` is the revision.
- The branch determines specification baselines, minimum Java, APIs, and support lifecycle; the `Z` release determines the installed fix/enhancement level.
- Tomcat `11.0.x` implements Servlet 6.1 and requires Java 17+; `10.1.x` implements Servlet 6.0 and requires Java 11+; `9.0.x` implements Servlet 4.0 and requires Java 8+.
- Tomcat 9 and earlier belong to Java EE using `javax` namespaces for relevant APIs; Tomcat 10+ belongs to Jakarta EE using `jakarta`.
- Tomcat `10.0.x` and `8.5.x` are EOL; Tomcat `9.0.x` has an announced end-of-support date of 2027-03-31.
- Changelogs and security advisories identify which release contains fixes; Apache generally requires full version upgrades rather than issuing standalone binary patches.
- Intra-branch upgrades still require reading changelogs and testing; cross-branch upgrades require reading migration guides and selectively migrating configs.
- Post-deployment, verify the running process's version and update inventory so future upgrades have reliable baseline data.

## Official References

Branch, specification, minimum Java, and latest release details in this article were cross-checked on **2026-11-28**. Version numbers and support statuses may change after this date.

- [Apache Tomcat — Which Version Do I Want?](https://tomcat.apache.org/whichversion)
- [Apache Tomcat — Upgrading](https://tomcat.apache.org/upgrading.html)
- [Apache Tomcat — Security](https://tomcat.apache.org/security.html)
- [Apache Tomcat 11.0 Changelog](https://tomcat.apache.org/tomcat-11.0-doc/changelog.html)
- [Apache Tomcat 10.1 Changelog](https://tomcat.apache.org/tomcat-10.1-doc/changelog.html)
- [Apache Tomcat 9.0 Changelog](https://tomcat.apache.org/tomcat-9.0-doc/changelog.html)
- [Apache Tomcat Migration Tool for Jakarta EE](https://tomcat.apache.org/download-migration.cgi)
