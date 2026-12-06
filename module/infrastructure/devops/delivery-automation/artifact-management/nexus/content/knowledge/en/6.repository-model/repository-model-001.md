# Hosted: storing artifacts owned and published by the organization

> **Chapter:** Repository model. **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS` — operating Sonatype Nexus Repository to manage, distribute, and control artifacts across the build and release chain.

## 1. The problem: where and for whom are internal artifacts released?

Suppose an enterprise has three product teams. The platform team builds the Java library `com.acme:pricing-core:1.4.2`; the frontend team releases the npm package `@acme/ui-kit@2.1.0`; the backend team creates the Docker image `payment-api:1.8.0`. Multiple CI/CD pipelines and developer workstations need to download the exact release, yet these artifacts must not be published to public registries.

If you only send JARs over email, copy libraries into Git, or push images to an unmanaged registry without access control, the operations team struggles to answer: **who published this release, can its contents be overwritten, who is allowed to download it, which versions must be retained for rollback, and how are they recovered during system restoration?**

In Sonatype Nexus Repository, a **hosted repository** is a repository where the organization directly uploads content for storage and distribution. It serves as the official publishing destination for internal builds or third-party artifacts that the organization is authorized to store and distribute. A hosted repository does not reach out to public registries to look up dependencies when a client requests a package that is not present.

After this lesson, learners can design hosted repositories by format, route publishing pipelines to the right repository, configure overwrite controls and access permissions, and verify artifact downloadability and retention.

## 2. Where does Hosted fit in the Nexus repository model?

Nexus Repository uses three common repository types. They differ in **who supplies the content and how clients access it**:

| Type | Who puts artifacts in? | What does Nexus do? | Examples |
| --- | --- | --- | --- |
| **Hosted** | Development teams, pipelines, administrators with upload permission | Receives, stores metadata/binaries, and serves published artifacts | `maven-releases`, `npm-hosted`, `docker-hosted` |
| **Proxy** | Original content lives in an upstream registry; Nexus downloads it on client request | Fronts the upstream, caches content and metadata according to policy | `maven-central-proxy`, `npmjs-proxy` |
| **Group** | Not an independent content source; combines member repositories | Provides consumers with a single query endpoint | `maven-public`, `npm-group`, `docker-group` |

```mermaid
flowchart LR
    A["Source code + CI"] -->|"Build/test and publish"| H["Hosted: internal artifacts"]
    U["Public registry"] -->|"Fetch on demand"| P["Proxy: external cache"]
    H --> G["Same-format group"]
    P --> G
    G -->|"Resolve / pull"| C["CI consumer / Developer / Runtime"]
```

In a typical architecture, producers **publish directly to hosted**, and consumers **read from a group** if the group contains that hosted repository. Some editions/formats support a **writable group** routed to a designated hosted repository, such as an npm group in commercial editions; this is a separate configuration feature. For foundational design and clear authorization, treat hosted as the **final storage destination** for publish operations, whether producers access it through a writable group or directly.

**Hosted differs from Git:** Git stores source code and commit history; hosted stores build/packaging outputs so other applications can consume them without recompiling. **Hosted also differs from a blob store:** hosted is the repository configuration, format, and access policy; the blob store holds the binary data, while the database stores metadata and relationships. Multiple repositories can share a single blob store by design.

## 3. Which artifacts should go into hosted?

| Content type | Example | Common distribution method |
| --- | --- | --- |
| Internal Java library | `com.acme:pricing-core:1.4.2` | Maven hosted releases; consumers declare it in `pom.xml` |
| Java development build | `com.acme:pricing-core:1.5.0-SNAPSHOT` | Maven hosted snapshots; used for integration testing, with a shorter lifecycle |
| Shared npm package | `@acme/ui-kit@2.1.0` | npm hosted; clients run `npm install` or `npm ci` |
| Container image | `payment-api:1.8.0` and digest `sha256:...` | Docker hosted; runtime `docker pull` or Kubernetes image reference |
| Standalone release binary | `.zip`, `.tar.gz` files and checksums | Raw hosted or corresponding format if tooling supports it |
| Third-party artifact without a suitable proxy source | Vendor library licensed for internal distribution | Dedicated hosted repository with licensing, provenance, and access policies |

An artifact **can appear in hosted without being written by the organization**, such as a commercial library supplied by a vendor. Before uploading, verify licensing terms and preserve provenance. “Owned and published by the organization” here primarily refers to **control over the distribution channel**, not necessarily authorship of every binary in the repository.

Avoid turning hosted into a dumping ground for every temporary build file. Useful artifacts must have an identifier, version, owner, pipeline traceability, and retention rules aligned with the release lifecycle.

## 4. What makes up a hosted repository?

When creating a repository in the Nexus admin UI, an operator must specify at a minimum:

| Field / concept | Meaning | Example or note |
| --- | --- | --- |
| **Format** | Artifact protocol/structure | `maven2`, `npm`, `docker`, `raw`; format is selected before type |
| **Type = Hosted** | Nexus receives data uploaded by publishers | No `Remote Storage URL` like a proxy |
| **Name** | Repository identifier, appearing in the endpoint or routing | `maven-releases`, `npm-hosted` |
| **Blob store** | Backend storing binary files | Requires appropriate capacity, backup, and access permissions |
| **Deployment policy** | Allows new publishes, allows overwrites, or read-only | `Disable redeploy`, `Allow redeploy`, `Read-only` |
| **Version policy (Maven)** | Accepts only releases, only snapshots, or mixed as configured | Separate releases and snapshots for distinct governance |
| **Cleanup/retention** | Rules for keeping/deleting components | Matches rollback, compliance, and storage-saving requirements |
| **Repository privileges** | Dedicated permissions for consumers/publishers/admins | Scoped by exact format and repository name |
| **Access path** | URL/host/port or Docker routing | Maven/npm typically use `/repository/<name>/`; Docker requires client-compatible routing |

Example starter repository set:

```text
maven-releases        (maven2 hosted, release, Disable redeploy)
maven-snapshots       (maven2 hosted, snapshot, dev lifecycle policy)
maven-central-proxy   (maven2 proxy -> Maven Central)
maven-public          (maven2 group: releases + snapshots if allowed + proxy)

npm-hosted            (npm hosted, internal packages)
npmjs-proxy           (npm proxy -> npm registry)
npm-group             (npm group: hosted + proxy)

docker-hosted         (docker hosted, internal images)
dockerhub-proxy       (docker proxy, if needed)
docker-group          (docker group: hosted + proxy)
```

Nexus manages repositories **by format**; `maven-public` cannot directly combine Maven and npm under the same endpoint. Additionally, `maven-public` only sees the hosted/proxy repositories that an administrator actually adds to the group.

### 4.1. Deployment policy: why `Disable redeploy` matters

Nexus supports common deployment policies for hosted repositories:

| Policy | Behavior | When to use |
| --- | --- | --- |
| **Disable redeploy** | An existing component cannot be overwritten under the same identifier | Finalized releases for deployment/rollback; this is the common default |
| **Allow redeploy** | Allows overwriting an existing component | Test environments or certain snapshot workflows; must accept loss of immutability |
| **Read-only** | Accepts no further deployments | Freezing a repository for investigation, migration, or retirement |

A policy does not replace all controls: if a user has **delete** permission or an administrator changes the policy, data can still be deleted or replaced through another operation. Therefore, combine `Disable redeploy` with least-privilege permissions, backups, and release logs. For Docker, some versions offer a specific setting allowing redeploy of the `latest` tag even when redeploy is disabled; enable this only if mutable tags are acceptable and never use `latest` as a release identifier.

Maven `1.4.2` is a **release version**, whereas `1.5.0-SNAPSHOT` serves development and can be updated under a snapshot workflow. Choose snapshot policies based on how Maven generates snapshot metadata/timestamps and cleanup schedules rather than arbitrarily applying release policies to every repository.

## 5. Creating a hosted repository in the admin UI

With an account holding appropriate repository administration privileges, go to **Settings → Repositories → Create Repository** (menu names may vary slightly between Nexus One UI and Classic UI), then:

1. Select the **Format** (for example Maven, npm, Docker, or Raw) and choose **Hosted**.
2. Set a consistent **Name**, such as `maven-releases`; verify it does not collide with an existing repository.
3. Choose the **Blob store** and verify available storage space, backup strategy, and Nexus access.
4. Set the **Deployment policy** according to content lifecycle; for Maven, also set the **Version policy** (`Release` or `Snapshot`) and required format attributes.
5. If it is Docker, configure **routing** and TLS for the Docker CLI according to your Nexus version; verify the appropriate port/hostname or path.
6. Save the repository, record the endpoint that publishers/consumers must use, and create the corresponding read/write roles.
7. Perform a test publish in a lab and download the exact same artifact back, then verify metadata and permissions.

**Do not grant repository-admin roles to every pipeline** just so they can publish. The person who creates repositories and the pipeline that publishes artifacts are two different roles. Creating a repository requires `repository-admin` privileges; uploading artifacts uses `repository-view` privileges scoped to the specific repository.

### Permissions and responsibilities diagram

```mermaid
flowchart TD
    R["Repository admin"] -->|"Create and configure"| H["Hosted repository"]
    P["CI publisher with required add/edit"] -->|"Publish"| H
    H -->|"Files + metadata"| B["Database and blob store"]
    H --> G["Same-format group"]
    G -->|"Read"| C["CI consumer / developer"]
```

## 6. Maven hosted: publishing internal Java libraries

### 6.1. Separating `maven-releases` and `maven-snapshots`

Maven uses `groupId:artifactId:version` coordinates. For example:

```text
com.acme:pricing-core:1.4.2           -> maven-releases
com.acme:pricing-core:1.5.0-SNAPSHOT  -> maven-snapshots
```

Separating the two repositories allows releases to have immutability policies and longer retention while snapshots can be cleaned up frequently. If a producer attempts to publish version `1.4.2` to a snapshot-only hosted repository, it must fail rather than arbitrarily changing repository policies.

### 6.2. `pom.xml`: declaring the publish target

In the `pricing-core` project, an example configuration:

```xml
<project>
  <!-- Artifact build metadata -->
  <groupId>com.acme</groupId>
  <artifactId>pricing-core</artifactId>
  <version>1.4.2</version>

  <distributionManagement>
    <repository>
      <id>nexus-release-publisher</id>
      <url>https://nexus.example.internal/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
      <id>nexus-snapshot-publisher</id>
      <url>https://nexus.example.internal/repository/maven-snapshots/</url>
    </snapshotRepository>
  </distributionManagement>
</project>
```

This is an **illustrative snippet of the key POM sections**; a real project requires a valid POM with `modelVersion` and appropriate build configuration. The URL `nexus.example.internal` is a sample domain and must be replaced with your actual address.

In CI `settings.xml`, `server.id` must match `distributionManagement.repository.id` or `snapshotRepository.id`:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>nexus-release-publisher</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_TOKEN}</password>
    </server>
    <server>
      <id>nexus-snapshot-publisher</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_TOKEN}</password>
    </server>
  </servers>
</settings>
```

The `NEXUS_USER` account and `NEXUS_TOKEN` secret must be injected by CI from a secret store. Never commit tokens to Git, never print configurations containing tokens to logs, and never use the `admin` account for pipelines.

After running tests, the producer publishes:

```bash
mvn -B -s /path/to/ci-settings.xml clean deploy
```

The Maven deploy plugin uses `distributionManagement` to upload the JAR, POM, and appropriate metadata to hosted. Changing the version to `1.5.0-SNAPSHOT` makes Maven use `snapshotRepository`. A new artifact publishes successfully; attempting to push the same **release** again under `Disable redeploy` must be rejected.

### 6.3. Consumers downloading via a group

The `order-service` service only needs to declare the dependency:

```xml
<dependency>
  <groupId>com.acme</groupId>
  <artifactId>pricing-core</artifactId>
  <version>1.4.2</version>
</dependency>
```

On the runner, you can set a Maven mirror in `settings.xml` pointing to `maven-public`:

```xml
<mirrors>
  <mirror>
    <id>nexus-maven-public</id>
    <mirrorOf>external:*</mirrorOf>
    <url>https://nexus.example.internal/repository/maven-public/</url>
  </mirror>
</mirrors>
```

`external:*` mirrors repositories outside localhost/file; to mirror all repositories, you can use `*` after evaluating your workflow. The group must contain `maven-releases` and the necessary proxy; if consumers use snapshots, add `maven-snapshots` according to policy. When the read endpoint requires authentication, `<server>` ID must match the mirror ID `nexus-maven-public` and use **read-only credentials**.

## 7. npm hosted: publishing internal packages

A scoped package `@acme/ui-kit` can use `npm-hosted` as the publish target and `npm-group` as the dependency installation endpoint.

In the library's `package.json`:

```json
{
  "name": "@acme/ui-kit",
  "version": "2.1.0",
  "private": false,
  "publishConfig": {
    "registry": "https://nexus.example.internal/repository/npm-hosted/"
  }
}
```

Setting `private: false` means the npm CLI **allows publishing**, not that Nexus automatically exposes the package to the public Internet; privacy is controlled by registry/roles/network. Inspect what will be published with `npm pack --dry-run` before releasing to avoid bundling secrets, build junk, or `.env` files.

```bash
# Install packages from group for consumers (ensure lockfile matches the endpoint).
npm ci --registry=https://nexus.example.internal/repository/npm-group/

# Publish from the library project to hosted.
npm publish --registry=https://nexus.example.internal/repository/npm-hosted/
```

Configure npm authentication for the endpoint and npm client version in use. Per Sonatype documentation, one approach is enabling the **npm Bearer Token Realm** and logging in with `npm login --auth-type=legacy --registry=...`; another is configuring basic auth matching a user token. Pick **one approach** per organizational policy, protect `.npmrc`, and revoke tokens when jobs finish. Avoid using a write-capable token on dependency installation endpoints when unnecessary.

For consumers, `package-lock.json` may contain `resolved` URLs pointing to a previous registry. When migrating from npmjs to a group, inspect lockfiles and build traffic: changing `--registry` alone does not guarantee every tarball is fetched through Nexus. Do not use internal package names that easily collide with external packages; standardize scopes and resolution policies to mitigate dependency confusion.

## 8. Docker hosted: internal image registry

In Nexus, `docker (hosted)` serves as a private container registry. After building and testing an image, the pipeline pushes to hosted; deployment systems pull from hosted or a Docker group.

**Important note on Docker endpoints:** Docker CLI does not use standard HTTP paths like `/repository/docker-hosted/` as Maven/npm do. Starting in Nexus Repository **3.83.0**, Sonatype supports **path-based routing** (recommended), using image names like `nexus.example.internal/docker-hosted/<namespace>/<image>:<tag>` once routing is enabled. Older setups may use subdomains, reverse proxies, or port connectors; deploy only one mechanism suited to your version and infrastructure.

Example **with path-based routing, TLS, and permissions already configured**:

```bash
docker build -t payment-api:1.8.0 .
docker tag payment-api:1.8.0 nexus.example.internal/docker-hosted/team-payment/payment-api:1.8.0

docker login nexus.example.internal
docker push nexus.example.internal/docker-hosted/team-payment/payment-api:1.8.0

# Consumer pulls directly from hosted; if using a group, replace docker-hosted with
# the docker group name configured with the same routing mechanism.
docker pull nexus.example.internal/docker-hosted/team-payment/payment-api:1.8.0
```

For legacy port connectors, the URL looks like `registry.example.internal:5001/team-payment/payment-api:1.8.0` and the connector must point to `docker-hosted`; do not mix syntax across mechanisms. The paths/hosts above are illustrative only and **will not work without configured routing and valid certificates**.

**Tags are not content hashes:** `payment-api:1.8.0` can technically be reassigned depending on deployment policy, whereas a digest `sha256:...` identifies a specific manifest content. For production, capture the image digest during publishing, verify the digest on pull, and prefer deploying by `image@sha256:...` to avoid accidentally running a different image under an identical-looking tag. When using multi-platform images, clearly distinguish the manifest list digest from per-platform manifest digests during verification.

## 9. Controlling publishing with roles and privileges

Nexus separates view/download privileges from content modification privileges and configuration administration privileges. **Repository-view privileges** typically include these actions:

| Action | Meaning | Example subjects |
| --- | --- | --- |
| `browse` | View listings/content in the UI and appropriate browse/search capabilities | Developer, support |
| `read` | Download artifact content via client/API | CI consumer, runtime |
| `add` | Add content via corresponding requests, typically HTTP POST | CI publisher if required by format/flow |
| `edit` | Modify/push content via corresponding requests, typically HTTP PUT | CI publisher if required by client/format |
| `delete` | Delete content | Authorized operations team only, never granted by default |

**Example role for Maven hosted:** producers have `nx-repository-view-maven2-maven-releases-add`/`edit` and necessary read/browse privileges; consumers have `read` only via the specific group or hosted repository. Exact privilege names/strings must be verified inside the Nexus instance after the repository is created. Do not grant `nx-repository-view-*-*-*` or `nx-admin` across all CI pipelines because they span multiple formats/repositories and actions.

For **manual upload through the UI**, Sonatype additionally requires `nx-component-upload` along with appropriate repository privileges; you cannot assume UI upload works merely because credentials work with the Maven deploy plugin. API/CLI uploads and UI uploads may exercise different privileges/actions; always test with the actual tool used.

| Identity | Maven hosted | npm hosted | Docker hosted | Nexus admin privileges |
| --- | --- | --- | --- | --- |
| `ci-maven-publisher` | Publish `maven-releases` (and snapshots if assigned) | No | No | No |
| `ci-npm-publisher` | No | Publish `npm-hosted` | No | No |
| `ci-image-publisher` | No | No | Push `docker-hosted` | No |
| `ci-consumer` | Read via `maven-public` | Read via `npm-group` | Pull via `docker-group` | No |
| `nexus-repo-admin` | Scoped repository/policy configuration | Repository configuration | Repository configuration | Only strictly required permissions |

The **OS service account** running the Nexus process is a separate layer from Nexus application users. Running Nexus under the Linux user `nexus` does not grant pipelines permission to publish; pipelines must still authenticate with RBAC-authorized credentials/tokens. In production, store secrets in the CI secret manager, rotate tokens, enforce TLS, log access, and consider disabling anonymous read for restricted content.

## 10. Version identification, provenance, and immutability

Hosted stores artifacts, but **trustworthy content** also depends on how they are built and released:

1. **Assign explicit versions:** Maven release `1.4.2`, npm `2.1.0`, release-tagged Docker images; avoid dynamic versions for production.
2. **Build and test before publishing:** pipelines must block if required unit/integration tests, policies, or scans fail.
3. **Record provenance:** Git commit/tag, build ID, pipeline/job, approver, timestamp, build tools, and associated dependencies/lockfiles.
4. **Content integrity:** record file checksums and image digests; for stricter supply-chain requirements, sign artifacts and verify signatures using your chosen tooling.
5. **Publish releases once:** configure overwrite protection where appropriate to prevent altering binaries after publishing to shared environments.
6. **Promote the same artifact:** staging and production should consume the exact same approved binary/image rather than rebuilding from a mutable Git branch and producing different content.

Simple convention example:

```text
Release:  com.acme:pricing-core:1.4.2
Source:   git tag pricing-core/v1.4.2
Build:    ci/job/12458
Target:   maven-releases
SHA-256:  <sha256-of-jar-file>
Policy:   disable redeploy, retain per release lifecycle schedule
```

Nexus manages metadata and checksums, but not all provenance data required for audits is captured automatically. Pipelines should publish/store release records in an appropriate location. Also note that **a hosted repository does not inherently scan for vulnerabilities, validate licenses, or sign artifacts**. Those controls depend on edition, licensed features, or CI/CD-integrated tooling.

## 11. Capacity, retention, cleanup, and recoverability

Artifacts have different lifecycles: snapshots may only be needed for a few weeks, critical releases must be kept long-term for redeployment/rollback, and large images can fill blob stores. Sample policies:

| Repository | Example organization-recommended policy | What must be protected |
| --- | --- | --- |
| `maven-snapshots` | Keep actively used builds and purge snapshots not downloaded after a set period | Active integration builds or builds needed for bug reproduction |
| `maven-releases` | Restrict deletion; purge only after retention/rollback obligations expire | Production releases, versions subject to audit requirements |
| `npm-hosted` | Clean up prerelease/temporary builds; retain versions referenced by projects | `package-lock.json` and non-reproducible releases |
| `docker-hosted` | Delete based on release cycle, deployment state, and protected digests | Production images, rollback versions, multi-architecture manifests |

Actual retention days in live systems must be based on product, security, contractual, and capacity requirements; **no single threshold fits every organization**. Sonatype supports **cleanup policies** depending on edition and version; verify entitlements and supported policy criteria in your operating environment.

Operational points to keep in mind:

- **Preview before cleaning production:** use preview/report features where available; previews are point-in-time snapshots, and actual matching lists may change before the task runs.
- **Distinguish soft delete from space reclamation:** cleanup may mark components as soft-deleted; blob store compaction tasks are what reclaim physical storage according to supported procedures.
- **Never clean up by age alone:** review currently deployed versions/digests and retention commitments so rollback candidates are not deleted.
- **Monitor capacity:** total repository size, blob store usage, growth rate, write errors, and free-space thresholds; plan expansion before disks fill up.
- **Separate delete privileges:** publishing pipelines usually do not need delete permission; cleanup processes need a clear owner and observability.

**Backups must include both the database/metadata and the corresponding blob store.** The database holds references to components/assets and the blob store holds the bytes; backing up only one part can leave a restored system showing artifacts that fail to download. Schedule consistent backups, test restores in an isolated environment, and verify artifact checksums/digests. Backups do not replace overwrite-prevention policies, and HA does not replace backups.

## 12. CI/CD integration: designing publish and consume flows

A well-structured workflow for producers and consumers typically looks like this:

```mermaid
flowchart TD
    A["Commit / Merge / Tag"] --> B["Build + Test + Policy Scan"]
    B --> C{"Meets release criteria?"}
    C -- "No" --> X["Stop pipeline, log error"]
    C -- "Yes" --> D["Assign version + checksum/digest"]
    D --> E["CI publisher -> Hosted"]
    E --> F["Verify upload, save release record"]
    F --> G["Consumer -> Group/Hosted"]
    G --> H["Deploy same verified artifact"]
```

Responsibilities should not be collapsed into a single credential:

- **Build pipelines** are allowed to publish to the matching format and repository, without administrative or arbitrary delete privileges.
- **Deployment pipelines** only need download/pull privileges. If promotion requires an advanced workflow, grant dedicated permissions for promotion tasks per supported edition and API.
- **The Nexus admin team** maintains repository configs, permissions, retention, capacity, logs, backup/restore, and upgrades.
- **Library consumers** declare versions in Maven/npm manifests/lockfiles or image digests rather than manually copying binaries across teams.

To verify reproducible builds, run a consumer on a clean CI environment pointing strictly to authorized endpoints and compare checksums/digests against the release record. An artifact being "downloadable" is only part of success; verify version accuracy, permissions, and provenance.

## 13. Common errors and troubleshooting

| Symptom | Possible cause | Evidence-based troubleshooting steps |
| --- | --- | --- |
| `401 Unauthorized` on publish | Credentials not sent, invalid/expired token, realm not enabled | Check URL, Maven/npm/Docker client login mechanism, and CI secrets; avoid printing tokens to logs |
| `403 Forbidden` on publish | Identity valid but missing `add`/`edit` privileges or proper role | Verify `repository-view` privileges on the exact **hosted** repository, not read access on a group |
| `400 Bad Request` on Maven upload | Malformed package, version violates version policy, invalid metadata | Verify `groupId:artifactId:version`, release/snapshot target, and Nexus response |
| Second publish fails | `Disable redeploy` policy is protecting the release | Bump version to release changes; do not enable `Allow redeploy` just to bypass the error |
| Consumer gets `404 Not Found` | Not published yet, wrong endpoint, hosted not a group member, wrong declared version | Check Browse UI, repository URL, group members, artifact coordinates, and client logs |
| npm publish auth error | npm client/realm or `.npmrc` mismatches Nexus-supported auth | Check npm Bearer Token Realm, `--auth-type=legacy` when using matching login flow, and publish privileges |
| `docker push` returns `404`, `405`, or endpoint not recognized | Wrong hostname/path/port, routing disabled, or reverse proxy misrouting | Confirm path-based routing or connector/subdomain and TLS; test Docker registry `/v2/` API |
| Upload succeeds but file missing/unreadable | Blob store permission/capacity error, data and metadata out of sync | Inspect logs, blob store status, free space, backups, and supported recovery procedures |
| Large repo, cleanup runs without reducing disk immediately | Soft delete ran without blob store compaction | Check cleanup/compact tasks and blob store status; never delete blob files manually |

Distinguish **hosted errors** from proxy/group errors. For example, a `404` when a consumer queries `maven-public` may occur because `maven-releases` is missing from group members; re-uploading to hosted will not fix group membership. Similarly, with `403`, group read permission does not grant publish rights to hosted.

## 14. Lab exercise: controlled internal artifact publishing

**Lab scenario:** A team needs to publish `com.acme:pricing-core:1.4.2` to Nexus for `order-service` to consume, optionally extending to npm and Docker. The lab has Nexus running under an appropriate system account, with TLS and sufficient storage. Domain and package names below are examples.

### Preparation

1. Create `maven-releases` (maven2 hosted, `Release`, `Disable redeploy`) and `maven-snapshots` (maven2 hosted, `Snapshot`, development-appropriate policy).
2. Create `maven-central-proxy` and group `maven-public`, adding hosted/proxy members in the proper order and allowed scope.
3. Create user/role `ci-maven-publisher` with publish privileges only on the target hosted repositories; create `ci-maven-reader` with read-only access to the consumer endpoint.
4. Check blob store, repository URLs, TLS, capacity, and backup policy; ensure CI runners can connect.

### Steps and verification evidence

| Step | Action | PASS criteria |
| --- | --- | --- |
| 1 | Build and test `pricing-core`, record commit/tag/version | JAR/POM generated with expected version and pipeline tests pass |
| 2 | Run Maven deploy with publisher credentials | Artifact appears in `maven-releases` with correct path/version |
| 3 | Run consumer from clean runner via `maven-public` | `order-service` resolves dependency `1.4.2` |
| 4 | Compare checksum of consumed file vs published file | Both checksums match and release record exists |
| 5 | Attempt to re-publish the same version under overwrite protection | Nexus rejects overwrite; original artifact remains unchanged |
| 6 | Attempt to publish using consumer credentials | Rejected; consumer credentials can still download |
| 7 | Publish valid version `1.4.3` | Old version remains intact and new version is independently retrievable |
| 8 | Inspect cleanup policy via preview (if supported) | Does not inadvertently select active/rollback releases |
| 9 | Test backup restore into an isolated lab | `1.4.2` and `1.4.3` download with matching checksums |

**npm extension:** publish `@acme/ui-kit@2.1.0` to `npm-hosted`, install from `npm-group`, verify read/publish privileges and lockfile. **Docker extension:** push `payment-api:1.8.0` to `docker-hosted`, pull via consumer, verify digest, and test credentials without push privileges. Both extensions follow the same principles: hosted receives and stores; group serves as the consume endpoint; RBAC and policies enforce allowed operations.

### Self-check questions

1. Why must `pricing-core` be published to hosted instead of only proxying Maven Central?
2. Why should Maven release `1.4.2` use `Disable redeploy`, while snapshots may need a different policy?
3. Why does a `read` role on a group not equate to `add/edit` permission on hosted?
4. Does a Docker image tagged `1.8.0` always guarantee a single immutable content payload? What else must be verified?
5. If you backed up the blob store but forgot the database, why can you not assume all artifacts will be recovered?

Learners meet the criteria when they produce **a published artifact, a repeatable consume workflow, integrity evidence, tested overwrite protection, and verified publish/read separation**.

## 15. Official references

- [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html): definitions of hosted and default Maven release/snapshot repositories.
- [Sonatype — Creating Repositories](https://help.sonatype.com/en/creating-repositories.html) and [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): creating repositories, formats, blob stores, deployment policies.
- [Sonatype — Privileges](https://help.sonatype.com/en/privileges.html), [Browsing Repositories](https://help.sonatype.com/en/browsing-repositories.html), [Uploading Components](https://help.sonatype.com/en/uploading-components.html): read/write privileges, CLI/UI upload, and repository administration.
- [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): configuring `distributionManagement` and `settings.xml`.
- [Sonatype — Publishing npm Packages](https://help.sonatype.com/en/publishing-npm-packages.html) and [npm Security](https://help.sonatype.com/en/npm-security.html): publishing npm packages and authentication mechanisms.
- [Sonatype — Hosted Repository for Docker](https://help.sonatype.com/en/hosted-repository-for-docker.html) and [Docker Registry](https://help.sonatype.com/en/docker-registry.html): Docker hosted, tags/digests, and routing configuration.
- [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html), [Blob Stores](https://help.sonatype.com/en/blob-stores.html), [Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html): cleanup policies, storage, and data protection.
