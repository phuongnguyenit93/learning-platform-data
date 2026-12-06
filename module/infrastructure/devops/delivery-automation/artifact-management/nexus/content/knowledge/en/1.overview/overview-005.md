# The Role of Nexus in the Software Supply Chain

> **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`
> **Scope:** Operating Sonatype Nexus Repository to manage, distribute, and control artifacts across the build and release chain; from hosted/proxy/group repositories for Maven, npm, and Docker to access permissions, retention policies, CI/CD integration, backups, and troubleshooting.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why the software supply chain needs a centralized artifact repository and locate Nexus within the flow from source code to runtime environments.
2. Distinguish between **hosted**, **proxy**, and **group repositories**; select the right repository type for publishing or downloading dependencies.
3. Describe how Maven, npm, and Docker use Nexus in CI/CD; recognize the differences among versions, tags, and digests.
4. Identify the controls Nexus supports for access permissions, consistency, retention, and traceability; distinguish them from controls that must be implemented in other tools.
5. Propose a deployment and operational model for Nexus that supports recovery, observability, and handling common errors.

## 1. Where Does Nexus Sit in the Software Supply Chain?

The **software supply chain** encompasses all components, systems, and activities that turn source code into deployed software: internal source code, external libraries, build tools, CI pipelines, generated artifacts, verification processes, distribution mechanisms, and runtime environments. At every step, questions arise regarding provenance, versioning, modification rights, and reproducibility.

An **artifact** is an output or input that can be stored and distributed in that process. Examples include `.jar` files, `.pom` files, `.tgz` npm packages, Docker/OCI images with manifests and layers, `.zip` archives, or raw release assets. An artifact is described by ecosystem-specific coordinates or identifiers, such as Maven's `groupId:artifactId:version`, npm's `@scope/package@version`, or a container image's `registry/team/app@sha256:...`.

**Sonatype Nexus Repository** is an artifact repository manager. Nexus creates standard endpoints for build tools to **fetch dependencies**, for pipelines to **publish build outputs**, and for deployment systems to **download the exact selected artifact**. Nexus also provides a single point to enforce access permissions, repository configuration, retention policies, and operational controls across multiple development teams.

```mermaid
flowchart LR
    DEV["Developers / Git"] --> CI["CI: build, test, check"]
    UP["Upstream registries: Maven Central, npm, registries"] --> PROXY["Nexus proxy: fetch and cache"]
    PROXY --> GROUP["Nexus group: read endpoint"]
    HOST["Nexus hosted: internal artifacts"] --> GROUP
    GROUP -->|dependencies| CI
    CI -->|publish artifacts| HOST
    HOST -->|approved artifacts| CD["CD / deployment system"]
    CD --> RUN["Runtime environment"]
```

The diagram illustrates the logical flow and does not require every ecosystem to share a single endpoint. For instance, Docker typically needs a separate connector port or reverse proxy. Services for signing, vulnerability scanning, SBOM management, or release approval can sit alongside Nexus and exchange results with CI/CD.

### Why Not Fetch Every Package Directly from the Internet or Store Builds on CI Machines?

When every pipeline downloads directly from public registries, the enterprise struggles to track which project uses which source, becomes dependent on upstream availability, and faces disruption when packages are removed or external registries have outages. If build outputs live only on CI runners, artifacts can disappear when runners are cleaned up; redeploying older versions and investigating incidents becomes difficult.

Nexus establishes a **shared distribution hub**: dependencies can be cached via proxies, internal artifacts are stored in hosted repositories, applications download via stable endpoints, and access permissions are granted by role. Concrete benefits include fewer direct Internet connections, reuse of cached content, standardized distribution, and easier auditing. However, **caching does not guarantee safety or perpetual availability**: malicious packages can still be cached, and previously uncached packages still require upstream access on a cache miss.

## 2. Three Core Repository Types

| Type | Primary function | Who writes content? | When to use? |
| --- | --- | --- | --- |
| **Hosted** | Stores organization-managed artifacts for publishing and downloading | Pipelines or users granted publish permission | Storing internal JARs, private npm packages, company-built Docker images |
| **Proxy** | Represents an external repository; looks up, downloads, and caches content per config | Nexus fetches from upstream on demand when policy permits | Accessing Maven Central, npm registry, or container registries through an intermediary |
| **Group** | Combines multiple repositories **of the same format** into one read endpoint; defines search priority order | Not a normal artifact publish target | Providing one URL for internal and public dependencies |

Maven example:

```text
maven-releases       (hosted) : internal release versions
maven-snapshots      (hosted) : internal development/test versions
maven-central        (proxy)  : proxy to public Maven repository
maven-public         (group)  : releases + snapshots + central
```

Applications can configure `maven-public` to **read** dependencies, while CI publishes releases to `maven-releases` and `-SNAPSHOT` versions to `maven-snapshots`. Version/redeploy policies and write permissions must be configured properly for each hosted repository. Do not treat a group repository as a publish target.

For npm, you can create `npm-hosted`, `npm-proxy`, and `npm-group`; for Docker, `docker-hosted`, `docker-proxy`, and `docker-group`. **Do not combine Maven, npm, and Docker into the same group**, as each format has its own API rules and metadata.

**Member order in a group matters:** if multiple repositories contain components with matching coordinates/names, search order can affect the returned result. Establish internal namespace conventions, control which repositories are included in a group, and assess *dependency confusion* risk (an attacker publishing a public package with the same name as an internal one). Group configuration alone does not eliminate all of this risk.

## 3. How Nexus Contributes at Each Development and Release Stage

| Stage | Artifact/activity | Nexus role | Controls still needed from other systems |
| --- | --- | --- | --- |
| **Planning and coding** | Declare dependencies, choose versions | Provides unified package download endpoints | Library selection rules, code reviews, and lockfiles |
| **Build** | Maven/npm fetch libraries; Docker pulls base images | Proxies/caches upstream content; distributes internal artifacts | Trusted CI runners, tool versions, checksum/signature verification where applicable |
| **Testing and evaluation** | Build creates JAR, package, image; run tests/scans | Stores or serves the tested artifact so stages use the same build | Testing, SCA, secret scanning, SBOM generation, approval rules |
| **Publish** | Push a versioned build output | Hosted repository holds and distributes the artifact; write permissions controlled | Artifact signing, provenance recording, pipeline and version controls |
| **Release / promotion** | Select exact version eligible for release | Provides storage/read endpoints per designed release flow | Approval decisions, status transitions, checksum/digest verification |
| **Deploy and rollback** | CD pulls a selected artifact | Serves the identical artifact across environments; helps retain old versions | Deployment configs, rollback strategy, verifying allowed artifacts |
| **Operations and audit** | Incident investigation, lifecycle management | Metadata, access control, cleanup, logs, and backups per installation capabilities | Centralized auditing, monitoring, risk governance, and recovery testing |

### The "Build Once, Deploy Many" Principle

A sound pipeline builds **once** for a commit and assigns an identity to the output. Once the artifact passes tests/scans, CD uses **that exact artifact** in staging and then production. Rebuilding in each environment can produce different bytes because dependencies, toolchains, or build timestamps change. For containers, a **digest** identifies specific content more reliably than a tag; for Maven/npm, maintain policies against overwriting released versions and record checksums or signatures when needed.

For example, building commit `8a21f0d` produces `orders-api:1.7.3` and digest `sha256:...`. The pipeline records the approved digest. Deployment environments reference the recorded digest rather than rebuilding or automatically picking `latest`. If a defect surfaces, CD switches back to the previous digest still retained and permitted for use.

Moving from `candidate` to `approved` can be organized using release metadata, read permissions across separate hosted repositories, or copy/authorization workflows executed by the pipeline. **Nexus does not automatically approve, sign, or verify artifact quality** merely because an artifact was published.

## 4. Three Integration Examples by Ecosystem

URLs and account names in the examples are illustrative; replace them with your actual system's hostnames, HTTPS, repository policies, and secret management.

### 4.1. Maven: Download Dependencies via Group, Publish to Hosted

A CI `settings.xml` configuration can route all Maven requests to a group repository:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-group</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_PASSWORD}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

In `pom.xml`, the project declares its corresponding publish destinations:

```xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.internal/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.internal/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

The pipeline runs `mvn -B -s settings.xml deploy` after configuring secrets. Maven selects `snapshotRepository` when the version ends with `-SNAPSHOT` and `repository` for release builds. The `<id>` values in `distributionManagement` must match `<server><id>` to pick up the corresponding credentials. Never commit real passwords or tokens to Git; a `settings.xml` containing sensitive configuration should be generated/injected via CI secret mechanisms.

**Checkpoints:** deploy permissions belong only to the appropriate CI account; release versions cannot be overwritten; `-SNAPSHOT` versions have their own cleanup policy. Inspect Maven logs to distinguish auth errors, missing dependencies, and proxy-blocked requests.

### 4.2. npm: Install via Group, Publish via Hosted

Example `.npmrc` configuration for **installing packages**:

```ini
registry=https://nexus.example.internal/repository/npm-group/
```

An internal package can specify its publish endpoint in `package.json`:

```json
{
  "name": "@acme/orders-client",
  "version": "1.7.3",
  "publishConfig": {
    "registry": "https://nexus.example.internal/repository/npm-hosted/"
  }
}
```

When the pipeline runs `npm ci`, the lockfile pins the version set within npm and registry capabilities; Nexus serves packages through the group endpoint. When running `npm publish`, the publish configuration points to hosted. Appropriate credentials must be supplied for both the read endpoint and the publish-enabled endpoint; tokens are injected by CI and not stored in the repository.

Using scope conventions like `@acme/*`, protecting internal package names, and managing group membership reduce the chance of resolving a public package by mistake. Nexus serves package content; checking for malicious dependencies requires appropriate security tools/workflows.

### 4.3. Docker: Distributing Images via a Registry Endpoint

Suppose a reverse proxy or Docker connector is configured so hostname `registry.example.internal` routes to the Docker hosted repository. A pipeline can run:

```bash
docker login registry.example.internal
docker build -t registry.example.internal/team/orders:1.7.3 .
docker push registry.example.internal/team/orders:1.7.3
docker pull registry.example.internal/team/orders:1.7.3
```

After pushing, save the **actual digest** of the published image and use the `registry.example.internal/team/orders@sha256:<digest>` reference format for deployment. Tags like `1.7.3` are mutable reference names if policy permits overwrites; digests bind to content and ensure CD selects the verified build. When using multi-architecture images, understand both the image index/manifest digest and target platform digest for accurate traceability.

The Docker Registry API routes differently from Maven/npm: do not assume a URL like `https://nexus.example.internal/repository/docker-hosted/` works directly in `docker login`/`docker push`. You must configure a Docker connector, port, and/or reverse proxy according to your Nexus deployment, with TLS and authentication policies. If using hosted, proxy, and group, design **pull** and **push** endpoints separately for the appropriate repository types.

## 5. Protecting Integrity and Reducing Supply Chain Risk

Nexus manages **where artifacts live, how they are accessed, and their lifecycle**; that is critical, yet insufficient on its own to prove an artifact is safe. Distinguish three layers of control:

1. **Provenance:** know where dependencies came from, which pipeline built the artifact, and which commit was built. Record provenance, build metadata, and SBOMs in the pipeline or release management system.
2. **Integrity:** prove downloaded content matches the approved build. Use checksums, digests, and digital signatures/appropriate verification methods; for Docker, prefer deploying by digest.
3. **Permissions and policies:** who can view, publish, edit configuration, or delete artifacts; when a version is released or cleaned up. Enforce least privilege, approvals, and deliberate retention.

| Risk | Controls applied at/via Nexus | Additional controls required |
| --- | --- | --- |
| Leaked CI credentials | Dedicated service accounts, write permission limited to format-specific hosted repo, restricted admin access | CI secret store, token rotation, runner and log protection |
| Upstream package contains vulnerabilities/malware | Restrict to approved proxies, source control, optional integration with edition-dependent policy/scanning products | SCA, vulnerability scanning, dependency evaluation, CVE handling workflow |
| Dependency confusion | Clear namespaces/scopes, sensible group membership and ordering, repository separation | Dependency pinning, lockfiles, package name reservation, and review process |
| Overwriting release artifacts | Appropriate deploy/redeploy policies and permissions, restricted delete permissions | Artifact signing, checksum/digest verification, pre-deploy verification |
| Premature artifact deletion | Cleanup/retention exemptions for running and rollback versions | Inventory of active releases, lifecycle-aligned retention approvals |
| Nexus data loss or outage | Metadata + blob store backups, monitoring storage and service health | Restore testing, RPO/RTO targets, failover plan, and monitoring |

**Feature note:** the degree of inspection, blocking of risky components, and security reporting depends on the product/version/edition and additional Sonatype services deployed (such as dependency control products). Do not assume a base Nexus Repository installation automatically scans, signs, attests provenance, or blocks every dangerous component.

## 6. Designing Repositories and Permissions Across an Organization

An organization with multiple development teams should clearly separate **format**, **intended purpose**, **trust level**, and **write permissions**. Reference starter model:

| Repository | Type / format | Primary permissions | Suggested use |
| --- | --- | --- | --- |
| `maven-releases` | Hosted / Maven | Release CI can publish, apps can read | Stable releases, restrict redeploy |
| `maven-snapshots` | Hosted / Maven | Build CI can publish, devs can read | Development builds, shorter retention |
| `maven-central` | Proxy / Maven | Read through Nexus | Approved public dependencies |
| `maven-public` | Group / Maven | Read | Shared build endpoint across appropriate Maven repos |
| `npm-hosted`, `npm-proxy`, `npm-group` | Hosted/proxy/group / npm | Separate publish and read permissions | Internal and public JavaScript packages |
| `docker-hosted`, `docker-proxy`, `docker-group` | Hosted/proxy/group / Docker | Push to hosted; pull from appropriate endpoint | Internal images and base images |

Implementation principles:

- **Dedicated service accounts per pipeline or pipeline group:** grant only needed read, publish, and repository permissions; do not use admin accounts in CI.
- **Separate development and release channels:** test builds, approved releases, and production-eligible artifacts need clear conventions. You can partition via separate hosted repositories, access permissions, and release system policies.
- **HTTPS/TLS and secret management:** protect credentials during push/pull; store tokens in a secret store, sanitize logs; configure certificates and reverse proxies properly for Maven, npm, and Docker.
- **Control overwrites and deletions:** favor stable release versions and disallow arbitrary overwrites; allow very few people/processes to delete. Do not confuse applying a new tag with guaranteeing the underlying content is unchanged.
- **Deliberate group and upstream governance:** do not add unapproved public registries; document upstream sources and resolution behavior when the same name/version appears in multiple members.
- **External labels and traceability:** record the `commit → pipeline run → artifact/version/digest → deploy environment` chain in CI/CD or the release system for end-to-end auditing.

### Artifact Retention Policies and Storage Capacity

Retention is always a balance among **rollback capability**, **audit requirements**, and **storage cost/capacity**. Keep key releases for long periods, clean up snapshots or test builds earlier, and protect versions referenced by live environments. The thresholds below are **examples that must be tuned**:

- Unused snapshots older than 30 days: eligible for cleanup review.
- Releases currently used by production or rollback plans: excluded from automatic cleanup.
- Images no longer referenced by deployments/rollbacks: review for cleanup per lifecycle policy.

In Nexus, distinguish **policies defining eligible components** from **tasks executing cleanup**. Logical deletion does not necessarily reclaim physical disk space immediately; reclaiming space and compacting blob stores depend on the backend/version and maintenance tasks. Always test policies on a small scope, estimate impact, and verify recoverability before broad rollout.

## 7. Full Scenario: Releasing the Orders Service

Suppose the team developing the Orders application uses Maven for the backend, npm for the frontend, and Docker for application packaging. Goal: production only runs verified artifacts and supports rollback.

| Step | Activity | Traceability to record |
| --- | --- | --- |
| **1. Lock inputs** | Commit source code, pin dependencies via `pom.xml`/lockfile, configure registries to Nexus | Commit SHA, build configuration, dependency versions |
| **2. Build** | CI pulls dependencies from group/proxy; builds JAR and Docker image | Build ID, JAR coordinates, image tag/digest |
| **3. Verify** | Run unit/integration tests, policy scans, generate SBOM/provenance if supported | Test/scan results, SBOM, approval status |
| **4. Publish** | CI with scoped credentials pushes `orders-api:1.7.3` to hosted and image to Docker hosted | Repository URL, version, checksum/digest, publisher user/pipeline |
| **5. Release** | Responsible party confirms artifact meets criteria; release record references exact artifact | Release ID, approved artifact, approver, and approval timestamp |
| **6. Deploy** | CD downloads exact version/digest to staging then production; no rebuilds | Environment, deployment ID, running version/digest |
| **7. Rollback** | On failure, CD switches back to the retained previous released artifact | Previous digest/version, rollback reason, verification result |

To test whether the workflow is reliable, try answering: "Which digest is currently running in production?", "Which pipeline and commit produced that digest?", "Does it differ from the digest verified in staging?", "Can the previous version still be downloaded if external Internet upstreams are unreachable?" Nexus is an essential link for answering these, paired with CI/CD and release data.

## 8. Operating and Troubleshooting Nexus

### What to Monitor

Monitor endpoint availability, HTTP error rates, download/push latency, disk/blob store and metadata database usage, scheduled task status, access/application logs, and upstream connectivity stability. For proxies, distinguish **cache hit** from **cache miss** when investigating package download errors; set up corresponding metrics if supported by your environment/edition. Also monitor TLS certificates, secret expiration, request size limits, and reverse proxy routing.

### Quick Diagnostic Table

| Symptom | Causes to check | Initial remediation |
| --- | --- | --- |
| Maven/npm reports `401 Unauthorized` | Missing/invalid credentials, expired token, endpoint requires login | Verify user/token, client config, and repository URL; check credential injection |
| Client reports `403 Forbidden` | Account authenticated but lacks privilege or is blocked by policy | Compare roles/privileges, repository type, required read/publish/delete permissions |
| Dependency reports `404 Not Found` | Wrong group/format/coordinates/version, proxy uncached, or missing upstream | Verify URL, group members, lookup order, upstream status, and Nexus logs |
| Docker login/push/pull fails | Wrong registry hostname/port, Docker connector/reverse proxy, TLS, or permissions | Verify Registry API endpoint, certificates, port mapping, and push/pull rights |
| Pushing large image reports `413`/`502` | Request limit, timeout, or reverse proxy config; overloaded backend | Inspect proxy and Nexus logs, body/timeout limits, storage, and resources |
| Release publish fails | Version overwrite blocked, mismatched version policy, or missing permission | Check hosted policy, release/snapshot type, and existing coordinates/version |
| Downloads are very slow | Repeated cache misses, slow upstream, I/O/network bottleneck, insufficient resources | Measure timing per hop; inspect proxy cache, network, storage, background tasks |
| Disk stays full after cleanup | Appropriate cleanup task not run; physical storage not reclaimed; referenced versions | Check policy and task results, backend-appropriate compact/reclaim steps, capacity plan |

**Investigation note:** do not edit blob stores or the metadata database directly for a "quick cleanup." Such actions can desynchronize metadata and binary data. Collect logs, metrics, and backups before performing risky recovery operations.

### Backup and Recovery

Nexus backups must include **relevant metadata/databases** and **blob stores containing artifact contents**, along with configurations, secrets/certificates, and setup documentation needed to restore the service. Components must be captured in a **consistent** state using backup mechanisms supported by your version and backend; copying pieces piecemeal while the system continues writing can render the backup unrecoverable.

Define **RPO** (maximum acceptable data loss) and **RTO** (maximum recovery time), run scheduled backups, practice restores in a test environment, and verify that critical artifacts can be downloaded cleanly after restore. Prepare plans for when DNS/TLS/reverse proxy changes or when upstream registries are temporarily unreachable. For artifacts requiring long-term rollback, retention must reflect that window.

## 9. What Does Nexus Solve and What Doesn't It Solve?

| Tool/stage | Primary responsibility |
| --- | --- |
| **Git/SCM** | Stores, reviews, and tracks source code change history |
| **CI** | Executes builds, tests, scans, generates outputs, and publishes artifacts |
| **Nexus Repository** | Stores, distributes, caches dependencies/artifacts, organizes repositories, and enforces corresponding access control |
| **SCA, SBOM, signing, policy engine** | Analyzes components, records inventories, verifies integrity, evaluates policy compliance |
| **CD, orchestrator** | Decides when, where, and which version is deployed; executes rollouts/rollbacks |
| **Monitoring and backups** | Detects errors, protects data, validates system recoverability |

Nexus is an **artifact control and distribution point**; it does not replace testing systems, security verification, or release decisions. A well-organized repository makes the supply chain easier to govern, yet ultimate trustworthiness depends on the entire path from source to runtime.

## 10. Checklist for Integrating Nexus into CI/CD

- [ ] Inventoried Maven, npm, and Docker artifacts/dependencies and named hosted/proxy/group repositories per format.
- [ ] Pipelines read dependencies through controlled endpoints and publish to the proper **hosted** repository.
- [ ] Defined approved upstreams, group ordering, and namespace conventions to prevent internal/public package collisions.
- [ ] CI/CD accounts follow least privilege; tokens are managed in a secret store; endpoints enforce TLS.
- [ ] Release versions have overwrite-restriction policies; deployments reference exact approved versions/checksums/digests.
- [ ] CI/CD records the `commit → build → artifact → release → deployment` trace and required test/evaluation results.
- [ ] Retention protects active deployments, rollback targets, and audit-required artifacts.
- [ ] Monitoring covers storage, logs, endpoint errors, scheduled task status, and upstream connectivity.
- [ ] Designed consistent backups for both metadata and blob stores and **performed real restore tests** against RPO/RTO.

**Key takeaway:** Placing an artifact in Nexus does not automatically make it safe or approved for production. Nexus's core value is providing a unified repository and distribution hub; achieving a trustworthy supply chain requires pairing it with verification, attestation, authorization, operations, and traceable deployments.
