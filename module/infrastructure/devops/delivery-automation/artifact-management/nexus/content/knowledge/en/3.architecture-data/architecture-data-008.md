# Defining the Responsibility Boundaries Between Nexus, Build Tools, and CI

## Lesson Objectives

Sonatype Nexus Repository, build tools, and CI platforms all participate in software delivery, yet they hold **three distinct scopes of responsibility**:

- **Nexus Repository** stores, proxies/caches, authorizes, maintains metadata, manages lifecycle, and distributes artifacts/dependencies through repositories.
- **Build tools / package managers** (Maven, Gradle, npm, Docker/BuildKit, etc.) read project configuration, resolve dependencies, compile, test, package, and generate publishable outputs.
- **CI (Continuous Integration)** decides **when, where, and under what conditions** build, test, scan, and publish actions run; supplies configuration/secrets securely, collects outputs, and orchestrates workflows.

This lesson in the **Architecture and Data** chapter helps you design artifact flows across hosted/proxy/group repositories, divide ownership among DevOps, developers, and release teams, and pinpoint where to troubleshoot when pipelines fail.

After this lesson, you will be able to diagram dependency and artifact flows in Maven/npm/Docker, construct a responsibility matrix, design access/retention/backup boundaries, and explain why “build succeeded” does not yet mean “the artifact was stored in Nexus” or “deployed.”

## 1. Architectural Big Picture

Suppose a team has a Java application: source code and build config live in Git; GitLab CI or GitHub Actions runs Maven; Maven reads dependencies from Nexus; the tested JAR is published to Nexus; a CD job pulls that release to deploy.

~~~mermaid
flowchart TD
    Git["Git: source, POM, Dockerfile, pipeline config"] -->|Commit/PR/tag| CI["CI: trigger, runner, gate"]
    CI -->|Runs commands and provides credentials| Build["Maven / npm / Docker"]
    Build -->|Resolve| Group["Nexus group: read endpoint"]
    Group --> Hosted["Hosted: internal packages"]
    Group --> Proxy["Proxy: external dependency cache"]
    Proxy <-->|Upstream request| Public["Public registries"]
    Build -->|Test/package| Artifact["JAR, npm package, image"]
    Artifact -->|Publish to hosted| Release["Nexus hosted: releases"]
    CI -->|Deploy gates passed| CD["CD: select release/rollout"]
    CD -->|Fetch by version/digest| Release
    CD --> Runtime["Kubernetes / VM / runtime"]
~~~

**Principle:** Build tools *produce* and *consume* artifacts; Nexus *retains and distributes* artifacts; CI *orchestrates creation, testing, and publication* of artifacts. For CD, deployment and rollback belong to the deployment workflow and target platform, not automatic Nexus behavior.

### One Package Can Be Both an Artifact and a Dependency

The JAR `com.example:payments-core:1.2.0` uploaded by Team A’s pipeline to hosted is A’s **output artifact**. When Team B adds those coordinates to its POM, the exact same file is B’s **input dependency**. Nexus stores and serves one package; the term artifact vs. dependency depends on each pipeline’s perspective.

Nexus also does not replace Git. Source code, commit history, and reviews live in SCM; Nexus holds packages, images, and repository metadata per format. CI may store artifacts **temporarily** between jobs, whereas a shared release artifact repository has dedicated requirements for traceability, access control, retention, and recovery.

## 2. Responsibility Matrix

| Task | Nexus Repository | Build tool / package manager | CI / CD |
|---|---|---|---|
| Select dependencies and versions | Supplies data via repositories | **Reads manifests/lockfiles, decides packages to fetch** | Checks out exact commit and passes client config |
| Resolve/download packages | **Serves data from hosted, proxy/cache, group**; enforces permissions | **Issues download requests, checks versions/metadata** | Provides network, runner, URLs, read secrets |
| Compile, lint, test | Does not perform builds | **Executes** lifecycle, scripts, or Docker builds | **Triggers, evaluates pass/fail**, archives test reports |
| Create artifacts | Does not compile source code | **Packages JAR/WAR, npm tgz, OCI images...** | Selects toolchain, parameters, timing |
| Publish releases | **Authenticates and stores** artifacts in hosted | **Uploads** via appropriate plugin or client | **Enforces gates:** branch/tag/approval and write credentials |
| Manage hosted/proxy/group | **Configures and operates repositories** | Uses the right endpoints | Distributes standard configs to runners |
| Repository authorization | **Enforces roles/privileges** | Sends token on connection | **Injects secrets to right jobs and scopes** |
| Security policy | Can control content per enabled features and integrations | Generates SBOMs, checksums, signatures, or runs scanner tools | **Blocks downstream steps when policy/tests fail** |
| Retention and cleanup | **Executes** cleanup policies and manages blobs | Not a store for release history | May invoke tasks per approved workflow |
| Nexus backup/restore | Metadata, databases, blob stores must be protected | Does not hold authoritative repository copies | May schedule jobs; **Nexus ops team** owns strategy and drills |
| Deploy/rollback | Serves specific artifact versions | Can generate manifests/configs | **CD governs** environments, rollout, rollback, and deployment state |

These are boundaries between **technical components**. In organizations, Platform/DevOps teams often own Nexus and runners, developers own build scripts, and release/SRE teams own deploy policies. Team names vary; what matters is having clear ownership and well-defined input/output contracts for every task.

## 3. Hosted, Proxy, and Group Boundaries

The three repository types directly shape how build tools interact with Nexus:

| Type | Nexus responsibility | What must build tools/CI do? |
|---|---|---|
| **Hosted** | Stores internally published artifacts, provides read/write URLs per privileges | Build tool packages and uploads; CI restricts which jobs hold write access |
| **Proxy** | Connects to external registries, manages cache, serves metadata and packages per config | Resolver requests dependencies via proxy/group URL; project declares versions |
| **Group** | Aggregates members per format, provides single read URL and priority order | Clients use unified read endpoint; do not publish to groups by default |

Maven read path example: `https://nexus.example.org/repository/maven-public/` is a group combining `maven-releases`, `maven-snapshots` if applicable, and `maven-central-proxy`. Maven release writes go to hosted `https://nexus.example.org/repository/maven-releases/`.

A common design mistake is treating a group like a “folder containing packages.” A group is an **aggregated access point**; real data resides in hosted/proxy members. Member ordering and upstream sources must be governed to reduce pulling colliding coordinates or falling victim to dependency confusion.

Nexus may route Docker/OCI through dedicated registry hostnames, ports, and TLS connectors; **do not infer Docker endpoints** from Maven/npm URL structures. Each format and group-write capability has deployment-specific behavior that must be verified rather than applying one configuration across all clients.

### Responsibility When Upstream Fails

If Maven requests a package during an upstream outage, the Nexus proxy can serve cached content depending on cache state and policies. If the package is not cached, resolution may fail. Nexus cannot fabricate missing dependencies. CI should apply bounded timeouts/retries; Platform monitors upstream, DNS, TLS, cache, and Nexus health; project teams verify package coordinates, versions, and dependency choices.

## 4. Artifact Lifecycle: Who Owns Each Step?

### Step 1 — Declare and Lock Inputs

Developers declare dependencies and versions in `pom.xml`, `build.gradle`, `package.json`/`package-lock.json`, Dockerfiles, or corresponding manifests. Build tools resolve dependencies using those declarations and repository configuration. Nexus **does not alter versions to make a build pass**.

For instance, npm uses `npm ci` to install from lockfiles; Nexus npm proxy/group supplies requested packages. For Maven, `groupId:artifactId:version` and dependency graphs are resolved by Maven. For Docker, base images can be pinned by tag or digest, while the registry returns matching manifests/layers.

If reproducible builds are required, control **dependency versions, lockfiles, toolchains, base images, build flags, and environments**. Storing a JAR in Nexus lets you reuse a built artifact, yet does not automatically make fresh rebuilds byte-for-byte identical.

### Step 2 — Run Build and Tests

CI receives commit/PR/tag events, checks out the revision, selects runners/containers, supplies Java/Node versions, and runs commands:

~~~bash
# Project-specific command examples
mvn -B -ntp verify
npm ci
npm test
npm run build
docker build -t registry.example.org/team/payments:1.4.0 .
~~~

These commands are **per-workflow examples**, not a sequential script for every project. Maven/npm/Docker execute the build; CI inspects exit codes, collects logs and test reports, and decides whether subsequent stages run.

Nexus does not own unit tests, replace build runners, or trigger pipelines on Git commits. If compilation or tests fail after dependencies download cleanly, inspect source code, build commands, and runner environments first.

### Step 3 — Publish Using a Dedicated Identity

CI enforces publish conditions—such as allowing writes to `maven-releases` only from jobs on protected release tags. Maven Deploy Plugin, `npm publish`, or `docker push` act as clients uploading content to Nexus; Nexus checks authorization and persists data.

Use two separate identities: **read-only** for PRs/builds and **publish-only to specific hosted repos** for releases. Never put a Nexus admin token inside all runners. Tokens should be fetched from a secret store, masked from logs, never committed to Git, and rotated periodically.

Releases need unambiguous identifiers: immutable versions for Maven/npm, image digests for OCI. Allowing overwrites under the same name/version lets an old job cause production to pull new content under an old label; enable overwrite protection where format and repository support it.

### Step 4 — Verify, Distribute, and Deploy

CI can record build IDs, commit SHAs, test reports, checksums, SBOMs, and signatures/attestations where supported by organizational tooling. Nexus stores and distributes published artifacts/metadata; **verifying signatures and provenance** must occur at consumption stages per policy. Having a package in a repository **does not mean it passed security checks**.

CD receives approved artifact identifiers, pulls from Nexus, and deploys to Kubernetes/VMs. The **build once, deploy many** principle promotes deploying the exact tested binary/image across staging and production. CD owns approvals, rollouts, health checks, and rollbacks; Nexus simply serves artifacts.

## 5. Maven Example: Read Endpoint Differs from Write Endpoint

### POM Defines Where to Publish

In a Maven project, declare `distributionManagement` for releases:

~~~xml
<project>
  <!-- groupId, artifactId, version, and other build settings -->
  <distributionManagement>
    <repository>
      <id>nexus-releases</id>
      <url>https://nexus.example.org/repository/maven-releases/</url>
    </repository>
  </distributionManagement>
</project>
~~~

If releasing snapshots, also configure `snapshotRepository` pointing to snapshot hosted and grant matching privileges. Never put passwords/tokens in `pom.xml`.

### Runner Uses Dedicated `settings.xml`

~~~xml
<settings>
  <mirrors>
    <mirror>
      <id>nexus-read</id>
      <mirrorOf>external:*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_TOKEN}</password>
    </server>
  </servers>
</settings>
~~~

`NEXUS_USER` and `NEXUS_TOKEN` are supplied by CI from secrets; `id` under `servers` must match `distributionManagement.repository.id` when publishing. Test-only jobs can use settings without write credentials. Verify mirror behavior with any project-specific plugin or dependency repositories.

**PR flow:**

~~~text
CI receives PR → checkout commit → generate read settings
→ run mvn -B -ntp -s settings.xml verify
→ collect test reports → determine pass/fail
~~~

**Release flow:**

~~~text
CI receives protected tag → checkout approved revision
→ inject write credentials scoped only to maven-releases
→ run mvn -B -ntp -s settings.xml deploy
→ verify release coordinates and upload logs
→ record commit/version/checksum, revoke temporary credentials
~~~

`mvn verify` **is not responsible for uploading releases**; `mvn deploy` executes the required lifecycle and invokes the publish plugin. If separating `verify` and `deploy` into distinct jobs, note that `deploy` may rerun build phases: define an explicit strategy to preserve the already-tested artifact (such as promoting/uploading the built artifact) instead of accidentally recompiling a different build.

## 6. npm and Docker Examples

### npm — Install via Group, Publish to Hosted

~~~bash
npm config set registry https://nexus.example.org/repository/npm-all/
npm ci
npm test
npm run build
~~~

The project owns `package.json`, lockfile, and `version`. CI runs the build, while Nexus provides the npm group/cache. When publishing internal packages, configure the **npm hosted** URL and write token separately; do not assume a group accepts uploads. Review `.npmrc` precedence, scoped registries, and permissions; never commit tokens into `.npmrc` stored with source code.

### Docker — Build and Push Images

Assuming `registry.example.org` is configured as Nexus’s Docker hosted endpoint with valid TLS:

~~~bash
docker build -t registry.example.org/team/payments:1.4.0 .
printf '%s' "$NEXUS_DOCKER_TOKEN" |
  docker login registry.example.org \
    --username "$NEXUS_DOCKER_USER" --password-stdin
docker push registry.example.org/team/payments:1.4.0
~~~

Docker/BuildKit builds and pushes the image; Nexus receives manifests/layers; CI restricts push commands to protected release jobs; CD deploys the image. Record the **digest** after push and deploy by digest to avoid mutable tag drift. For external base images, design appropriate proxy/cache registry flows and control outbound Internet access.

## 7. Security, Retention, and Recovery Boundaries

### Who Protects What?

| Objective | Owner | Example measures |
|---|---|---|
| Repository read/write permissions | Nexus admin + identity admin | RBAC, service accounts, privileges on hosted/group |
| Which jobs receive write tokens | CI/Release owner | Protected tags, approvals, scoped secrets |
| Safe, licensed dependencies | Security/Platform + developers | Scanning, policy gates, Firewall/IQ per license and config |
| Artifact trustworthiness | Developer/Build + Security | Testing, checksums, signing, attestations, SBOMs |
| Repository retention/recovery | Platform/Nexus owner + release owner | Retention, consistent DB and blob backups, restore drills |
| Release traceability in production | CD/Release owner | Pin versions/digests, deployment audits, rollbacks |

**Nexus does not scan and block all risky packages by default.** Policy intake/quarantine requires corresponding features and integrations (such as Repository Firewall/IQ, edition-dependent), configured on the right repositories. CI can run standalone scans and halt workflows on failures; developers still fix dependencies or process exceptions through governance workflows.

**Build cache differs from repository cache.** Runners may cache `~/.m2`, npm caches, or Docker layers to speed up single jobs; Nexus proxy/caches packages at a central distribution point. Runner caches can disappear when ephemeral runners recycle, while Nexus retains metadata/content per policy. Never treat runner caches as Nexus backups.

**HA differs from backup.** Even with multiple Nexus nodes or replication, accidental deletions, metadata errors, or corruption can affect the entire system. Backups must cover consistent metadata/databases and blobs, include recovery runbooks, test RPO/RTO, and align release retention with rollback needs. CI may schedule jobs, yet Nexus operations owns restore outcomes.

**Cleanup must align with release lifecycles.** The Nexus team manages cleanup policies and storage, while application teams define which versions remain active in production, needed for rollback, or kept for compliance. A job deleting everything “older than 30 days” can strip CD of rollback targets; review retention requirements with release owners before enabling cleanup tasks.

## 8. Finding the Right Place to Fix Pipeline Failures

When a pipeline fails, locate the **first failing boundary**. A single HTTP status can have multiple causes; the table guides investigation rather than replacing logs.

| Symptom | Check first | Owning team/component |
|---|---|---|
| Dependency does not exist | Name/version, manifest/lockfile, group members/order, upstream | Developer + Nexus |
| `401 Unauthorized` | Did CI inject token, token expired, client config, endpoint URL | CI/Secret owner + Nexus |
| `403 Forbidden` on publish | Write role/privilege on hosted, repo type, publish gate | Nexus + Release |
| `404 Not Found` on download | Package coordinates, path, group members, proxy upstream, permissions | Developer + Nexus |
| `5xx` or timeout | Nexus health, DB/blob, network/DNS/TLS, upstream rate limits | Platform/Nexus + Network |
| Compile/test fails after successful package download | Compiler/test logs, toolchain, build config, runner | Developer / Build |
| CI green yet no JAR in Nexus | Did `deploy` run, hosted URL, and publish logs? | CI + Build + Nexus |
| Image pushed yet runtime keeps running old version | CD manifest, version/tag/digest, rollout status | CD/Runtime owner |
| Nexus out of disk or huge cache | Blob stores, cleanup tasks, retention, proxy usage | Platform/Nexus |
| Cannot roll back due to missing artifact | Is version still in repository, cleanup, backup, release retention | Release + Nexus |

**Scenario A:** A Maven pipeline reports `401` during dependency resolution, before reaching `compile`. Inspect `settings.xml`, mirrors, read permissions, and tokens, then check Nexus logs. Fixing unit tests or adding runner CPU will not resolve authentication.

**Scenario B:** `mvn verify` passes yet Nexus has no new JAR. That may be expected behavior if only `verify` ran. Confirm whether CI runs a publish step, `distributionManagement` points to hosted, and publish credentials have sufficient permissions.

**Scenario C:** Docker push succeeds, yet Kubernetes does not update the image. Inspect CD rollout, image reference/digest, manifest config, and runtime status. Nexus successfully storing an image does not mean the system deployed it.

### Collecting Evidence Consistently

1. Record **commit SHA, job ID, version/digest, timestamp**, repository name, and failing pipeline stage.
2. Extract relevant logs (resolver, build/test, upload, CD), redacting tokens/passwords before sharing.
3. Test the exact endpoint and service identity rather than testing with an admin token.
4. Correlate CI logs with Nexus access/server logs and upstream status when needed.
5. Assign the remediation owner, document root cause, and add alerts or runbooks afterward.

## 9. Integration Contract and Deployment Checklist

An operable design should explicitly document **interface contracts** between components:

| Boundary | Details to agree upon |
|---|---|
| Build → Nexus read | Group/registry URLs, format, mirrors/`.npmrc`, TLS, credentials, retry/timeout |
| Build → Nexus write | Hosted URLs, versions/digests, overwrite rules, publish roles, and checksums |
| CI → Build | Runner image/toolchain, commands, networking, caches, secrets, test/artifact outputs |
| CI → Release/CD | Protected branches/tags, approvals, artifact IDs/digests, SBOM/provenance, rollback |
| Platform → Consumer teams | Repository owners, SLOs, capacity, retention, backup/restore, and incident channels |

Checklist before opening a production pipeline:

- [ ] Hosted/proxy/group match formats and sources; member order has been reviewed.
- [ ] Runners and developers fetch packages through controlled endpoints without accidentally bypassing Nexus.
- [ ] PR jobs hold read-only access; publish jobs write only to designated hosted repos and only on eligible releases.
- [ ] Build scripts, lockfiles, and toolchains have clear owners; artifacts are identified by version/digest.
- [ ] Builds/tests/reports and scan/policy gates run with defined handling for blocked packages.
- [ ] CD deploys only approved releases, reproducibly and with rollback capability.
- [ ] Cleanup, backup/restore, capacity monitoring, and upstream failure handling have been tested.
- [ ] Runbooks name the responsible team at every handoff: Git, CI, build, Nexus, and CD.

## 10. Hands-On Exercise

Suppose **Service A** is built with Maven and publishes an internal JAR. **Service B** depends on A’s JAR and builds a Docker image. The company wants CI builds to avoid direct access to public registries.

Complete these steps:

1. Diagram Maven reads for A/B via group (hosted + proxy), publishing A’s JAR to Maven hosted, and pushing B’s image to Docker hosted.
2. Define owners for POM, Dockerfile, pipeline, repository members, retention, backup, and release approvals.
3. Draft a permission matrix for PR runners, integration runners, and release runners: who reads, who publishes, and who holds admin access?
4. Choose which metadata CI must hand off to CD so the exact image can still be deployed 30 days later even after the `latest` tag moves.
5. Service B’s pipeline fails to resolve A’s JAR even though the JAR appears in hosted. List the investigation order: coordinates/version, group members, mirror, read permissions, resolver logs, and Nexus logs.

**Suggested solution:** application teams own dependencies and build configs; Nexus owns hosted/proxy/group, permissions/retention/backups; CI owns run conditions and credentials; CD must receive the image identified by digest or an approved immutable artifact mechanism. If B cannot resolve A’s JAR, inspect both **where the JAR was published** and **the endpoint B reads from**, since they may be two different repositories/URLs.

## References

- [Sonatype Nexus Repository — Official Documentation](https://help.sonatype.com/en/sonatype-nexus-repository.html): repository administration, formats, permissions, and operations.
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): `verify` and `deploy`.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): mirrors and server credentials.
- [npm CLI — npm ci](https://docs.npmjs.com/cli/commands/npm-ci): using lockfiles in CI.
- [Docker — Image digests](https://docs.docker.com/dhi/core-concepts/digests/): identifying images by digest.
- [SLSA — Supply-chain Levels for Software Artifacts](https://slsa.dev/): provenance and artifact origin assurance.
