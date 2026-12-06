# Reading the repository type support matrix for each format in Nexus Repository

## 1. Context and objectives

**Sonatype Nexus Repository** manages artifacts across build, test, and release pipelines: Maven libraries, npm packages, Docker/OCI images, Python wheels, Helm charts, and many other formats. To implement the **hosted / proxy / group** model properly, operators must answer two questions in order:

1. Does Nexus support the **artifact format** used by the package manager or CI/CD tool?
2. For that format, which **repository types** are supported: **Proxy**, **Hosted**, **Group**?

The answers live in the **format and repository type support matrix**. Each cell in the matrix represents a product capability, not necessarily that a repository already exists, is enabled, has permissions granted, or has been verified on your server.

This lesson belongs to the **Repository model** chapter. After studying it, you can accurately read matrix rows and columns, recognize unsupported combinations, cross-check against your running version and edition, design Maven/npm/Docker read and write paths, and explain why the matrix is an essential input for permissions, caching, retention, CI/CD integration, backups, and troubleshooting.

> **Matrix source:** [Sonatype Nexus Repository — Formats](https://help.sonatype.com/en/formats.html). The official table was recorded as updated on **2026-08-05** at the time of writing (**2026-11-30**). When deploying, recheck the latest documentation, release notes, and recipe list **on your actual Nexus version**.

## 2. Five concepts you must distinguish

| Concept | Question answered | Examples | Do not confuse with |
|---|---|---|---|
| **Format** | Which protocol, metadata, naming convention, and structure does the artifact use? | `maven2`, `npm`, `docker`, `pypi`, `raw` | Repository name or blob store name |
| **Repository type** | How does Nexus handle the artifact source? | Hosted, Proxy, Group | Format or edition |
| **Repository instance** | Which specific repository exists on the server? | `maven-releases`, `npm-proxy`, `docker-all` | Product capability of what can be created |
| **Version / edition / feature** | Which combinations are supported in the running release and license? | Nexus 3.x, edition, installed plugins | A static matrix true for every release |
| **Permissions and runtime status** | Can the user/CI access it, and is the repository online? | Roles `read`, `add`; upstream connectivity; TLS | A "Supported" checkmark in documentation |

The name `maven2` in Nexus Repository 3 is a **format identifier**; it does not mean the application is running Nexus Repository 2. Likewise, a `docker`-format repository does not share the same URL path or authentication flow as an `npm`-format repository.

### Three repository types

| Type | Purpose | Key characteristics | Typical use cases |
|---|---|---|---|
| **Hosted** | Nexus stores artifacts **published** by users/CI | Blob store, deploy/overwrite policies, write permissions, retention | Publishing internal JARs, private npm packages, team Docker images |
| **Proxy** | Reads and **caches** artifacts from an upstream registry | Remote URL, upstream auth, metadata/component caches, remote status | Caching Maven Central, npm registry, Docker Hub |
| **Group** | Combines multiple same-format repositories into **one read endpoint** | Ordered member list; can hold hosted, proxy, and compatible groups | `maven-public`, `npm-all`, `docker-all` |

Groups simplify client configuration; typically **CI publishes to Hosted**, while pipelines and developers **consume through Group**. Never use a Group as a publish target simply because it includes a Hosted member. Before using any alternative write mechanism, confirm version-specific documentation and APIs.

## 3. How to read the matrix: rows, columns, and symbols

In Sonatype's **Formats** table, each **row** corresponds to a format, and each **column** marks whether a repository type can be created:

| Format | Proxy | Hosted | Group |
|---|:---:|:---:|:---:|
| Maven | ✓ | ✓ | ✓ |
| npm | ✓ | ✓ | ✓ |
| APT | ✓ | ✓ | ✗ |
| Git LFS | ✗ | ✓ | ✗ |
| CocoaPods | ✓ | ✗ | ✗ |

**Legend:**

- **✓ (Supported):** product documentation states that repository type exists for the format. Still verify version milestones, deployment model, and configuration options.
- **✗ (Not supported):** that repository type is absent from the table at the time of inspection. Do not attempt to forge a "recipe" via API; pick a different architectural approach.
- **? (Not verified):** a marker used **in our internal audit checklists**, not an official support status. Used when confirmation is missing due to unknown version/edition, plugins, permissions, or test data.

Row-reading examples:

1. **Maven:** three ✓ checkmarks mean you can build internal publishing (Hosted), upstream caching (Proxy), and unified reading (Group).
2. **APT:** shows ✓ for Proxy and Hosted, but ✗ for Group; you can proxy/host Debian/Ubuntu packages, yet cannot configure a single APT Group endpoint like Maven. Clients must reference one or more supported sources individually.
3. **Git LFS:** only Hosted has ✓; you cannot assume Git LFS Proxy or Group works like Docker.
4. **CocoaPods:** only Proxy has ✓; you cannot infer internal package publishing via a CocoaPods Hosted repository in Nexus.

**Common reading mistake:** seeing ✗ in the Group column and concluding the format "is not supported by Nexus." More accurately, **the format may still be supported in one or both of the remaining repository types**. Read **across the entire row**, then map to real requirements.

## 4. Reference matrix for common formats

The table below selects entries from Sonatype's [Formats](https://help.sonatype.com/en/formats.html) page to practice reading; it **does not replace the official matrix** and does not guarantee older releases include every ✓. Column order matches the documentation: **Proxy → Hosted → Group**.

| Format | Proxy | Hosted | Group | Practical considerations |
|---|:---:|:---:|:---:|---|
| **Maven** (`maven2`) | ✓ | ✓ | ✓ | Release/snapshot policies; Gradle/Maven mirrors; member order |
| **npm** | ✓ | ✓ | ✓ | Scoped packages, `.npmrc`, tokens, and registry for `npm publish` |
| **Docker** | ✓ | ✓ | ✓ | Registry V2, hostname/port, TLS, and Docker auth realm |
| **OCI** | ✓ | ✓ | ✓ | Verify OCI tooling and artifact types; do not assume identical Docker pathing |
| **PyPI** | ✓ | ✓ | ✓ | `pip`/`twine`, index/simple API, credentials |
| **NuGet** | ✓ | ✓ | ✓ | V2/V3 feeds, NuGet clients, Nexus version |
| **Raw** | ✓ | ✓ | ✓ | Stores arbitrary files by path; **does not auto-generate** Maven/npm/Docker metadata |
| **Helm** | ✓ | ✓ | ✓ | Distinguish Helm chart repositories from Helm OCI flows |
| **Yum** | ✓ | ✓ | ✓ | RPM metadata, repo definitions, GPG/signatures |
| **Go** | ✓ | ✓* | ✓ | Self-hosted Hosted added in **3.93** |
| **Conda** | ✓ | ✓ | ✓* | Group added in **3.92** |
| **Terraform** | ✓ | ✓ | ✓* | Group added in **3.90** |
| **APT** | ✓ | ✓ | ✗ | No Group in matrix; configure separate sources |
| **CocoaPods** | ✓ | ✗ | ✗ | Proxy only |
| **p2 (Eclipse)** | ✓ | ✗ | ✗ | Proxy only |
| **Hugging Face** | ✓ | ✗ | ✗ | Proxy only in reference matrix |
| **Git LFS** | ✗ | ✓ | ✗ | Hosted only |

The **✓*** mark carries **version conditions**. For instance, a Nexus server prior to 3.90 may lack Terraform Group even though current overview docs show ✓. Never "back-infer" from the latest matrix that historical releases possessed the same capabilities.

Other formats also appear in newer documentation, such as **Alpine**, **Ansible**, **Composer**, **Conan**, **Pub/Flutter**, **R**, **RubyGems**, **Rust/Cargo**, and **Swift**. You do not need to memorize every cell: an operator's job is to **look up the exact row in the Formats page and cross-check the running server**. For R and other annotated formats, read **file-type and protocol caveats**, because a ✓ does not mean every package variant in an ecosystem is handled identically.

### Note on legacy formats

The Formats page notes **Bower** as legacy and incompatible with modern H2/PostgreSQL databases. Do not rely on format names from outdated docs when planning new repositories; evaluate **version, database compatibility, and sunset/legacy notices**. If a plugin previously introduced a custom format, verify plugin compatibility with your target Nexus release and support lifecycle before upgrading.

## 5. Product matrix vs. live server matrix

To avoid flawed designs, separate four layers of evidence:

| Layer | Source | What it proves | What it does **not** prove |
|---|---|---|---|
| **A. Product documentation** | Sonatype Formats, Create a Repository, release notes | Announced format/type combinations, version milestones, caveats | Whether your running server is updated or licensed/plugged in |
| **B. Available configuration** | Nexus UI **Create Repository**, instance API reference/Swagger | Which formats and types this instance currently lets you **create** | Whether repositories exist or clients can use them |
| **C. Configured repositories** | UI Repositories, REST `GET /service/rest/v1/repositories` | Names, formats, types, statuses, and URLs **currently existing** | All possible combinations or real CI access permissions |
| **D. End-to-end operation** | Maven/npm/Docker/apt/pip clients, logs, test credentials | Whether read/write flows work from actual client environments | Untested formats/types |

**Example:** the API lists `maven-releases` (Hosted) and `maven-public` (Group), but no `npm-group`. That result only tells you **`npm-group` has not been configured**. It is not enough to conclude your Nexus version lacks npm Group support. Check the **Create Repository** UI and the official matrix.

Conversely, a ✓ for Docker Group in docs does not guarantee pipelines can pull: the Registry V2 endpoint may have misconfigured ports, TLS, proxies, or permissions. Client testing is what confirms real usability.

### Version verification steps before reading the table

1. Record the actual **Nexus Repository version/build** from About/System Information or equivalent.
2. Record **edition/license**, plugins/extensions, and deployment model (native, container, Kubernetes).
3. Locate the format row at [Formats](https://help.sonatype.com/en/formats.html); read both ✓/✗ symbols and footnotes.
4. For version-dependent ✓ marks, check **release notes** and format-creation docs for your exact build line. 3.90, 3.92, and 3.93 are only examples; other formats also evolve across releases.
5. In the **instance UI**, open **Settings → Repositories → Create Repository** (Nexus One UI), select a format, and observe available types; Classic UI displays "recipes" differently.
6. If a type is missing, distinguish **unsupported**, **not installed/enabled**, **unlicensed**, **insufficient permissions**, and **not verified** rather than conflating them.

To list **already created** repositories using the version-appropriate REST API:

```bash
# Read-only config inspection; curl prompts interactively for the account password.
export NEXUS_BASE_URL="https://nexus.example.internal"
export NEXUS_USER="repo-auditor"

curl --fail --silent --show-error \
  --user "$NEXUS_USER" \
  "$NEXUS_BASE_URL/service/rest/v1/repositories"
```

Filter the output with `jq`:

```bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER" \
  "$NEXUS_BASE_URL/service/rest/v1/repositories" |
  jq -r '.[] | [.name, .format, .type, (.online | tostring), .url] | @tsv'
```

**Illustrative** output:

```text
maven-releases  maven2  hosted  true  https://nexus.example.internal/repository/maven-releases/
maven-central   maven2  proxy   true  https://nexus.example.internal/repository/maven-central/
maven-public    maven2  group   true  https://nexus.example.internal/repository/maven-public/
npm-private     npm     hosted  true  https://nexus.example.internal/repository/npm-private/
```

**Caution:** `/service/rest/v1/repositories` typically returns **existing repositories**, not the **matrix of creatable format/type pairs**. Fields and endpoints may vary by version and permission; consult the API documentation served by your **instance** before automating. Store passwords/tokens in secret stores; never embed them in commands or logs.

## 6. Turning a matrix row into a design decision

A ✓ checkmark is useful only when mapped to an **actionable need**:

| Business requirement | Column to check | If ✓ | If ✗ |
|---|---|---|---|
| CI pushes internal packages to Nexus | **Hosted** | Create hosted, grant publish rights, configure policies and storage | Select another supported repository type or publishing solution |
| Developers/CI download from external registries | **Proxy** | Configure upstream, networking, auth, caching, and TLS | Point clients to approved upstream or another distribution path |
| Single URL for internal and external packages | **Group** | Create group, add members, verify order | Configure multiple client endpoints or adjust design |
| Store arbitrary files only | **Raw Hosted** | Store binaries, scripts, or archives by path | Do not use Raw to emulate dedicated package managers |
| Distribute images for Kubernetes | **Docker/OCI Hosted** per client | Test push/pull, manifests, digests, auth, endpoints | Choose format/registry matching real client support |

### URL selection rule

Example of three URLs for the **same Maven format**:

```text
Read dependencies:
  https://nexus.example.internal/repository/maven-public/

Publish releases:
  https://nexus.example.internal/repository/maven-releases/

Publish snapshots:
  https://nexus.example.internal/repository/maven-snapshots/
```

Nexus does not force these exact names; this is a **design convention**. Maven uses `settings.xml` for mirror/group reads and `distributionManagement` for deploy targets. Publish CI needs write access on the **exact Hosted repository**; dependency resolution needs read access on the group.

### Conceptual diagram: hosted + proxy + group

```mermaid
flowchart LR
    CI["CI publish"] -->|push/upload| H["Hosted: internal artifacts"]
    DEV["Developer / CI resolve"] -->|download| G["Group: read endpoint"]
    G --> H
    G --> P["Proxy: upstream cache"]
    P -->|cache miss / refresh| U["Upstream registry"]
```

This diagram holds for **formats with ✓ across all three columns** and compatible repositories created. Do not apply this pattern verbatim to APT, Git LFS, or CocoaPods where the matrix shows ✗ in certain columns.

## 7. Maven example: reading three checkmarks

Requirement: an enterprise uses Maven Central for public libraries and publishes internal releases and snapshots.

**Matrix reading:** Maven has **Proxy ✓, Hosted ✓, Group ✓**.

**Recommended design:**

- `maven-central`: **Proxy** to Maven Central, caching per policy.
- `maven-releases`: **Hosted** for approved releases; prevent overwriting published releases.
- `maven-snapshots`: **Hosted** for CI snapshots; separate retention from releases.
- `maven-public`: **Group** reading member repositories in chosen order.

**Do not equate capability with configuration:** `maven-public` members only take effect when explicitly added to the group; member order affects resolution whenever identical coordinates exist across multiple repositories.

Example Maven client config reading through the group:

```xml
<settings>
  <mirrors>
    <mirror>
      <id>nexus-mirror</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

`mirrorOf` set to `*` is an **example**; projects using specialized registries need mirror exclusions so dependency resolution stays accurate. During smoke testing, verify Maven logs actually pull from Nexus rather than just checking build exit status.

**Matrix takeaway:** all three types support the "CI writes Hosted → consumers read Group → Proxy caches external" pattern; next, verify permissions, upstream connectivity, deployment policy, and retention.

## 8. npm example: three checkmarks, two registry flows

Requirement: web teams install public and internal packages while CI publishes packages under the company namespace.

**Matrix reading:** npm has **Proxy ✓, Hosted ✓, Group ✓**.

**Design:**

| Repository | Type | Role | Who is permitted |
|---|---|---|---|
| `npm-upstream` | Proxy | Caches packages from public registry | Developer/CI read rights |
| `npm-private` | Hosted | Holds internal packages | CI publish; developers typically read-only |
| `npm-all` | Group | Consolidated download endpoint | Developer/CI dependency-read |

Sample `.npmrc` for **install** with an illustrative URL:

```ini
registry=https://nexus.example.internal/repository/npm-all/
always-auth=true
```

When **publishing**, target the appropriate hosted repository, e.g.:

```bash
npm publish --registry=https://nexus.example.internal/repository/npm-private/
```

Jobs require valid credentials in the CI environment; the example above **omits tokens**. For scoped packages, verify `@scope:registry` and project `publishConfig.registry` to prevent accidentally publishing private packages to the public registry.

**Next verification steps:** test `npm view <package> version` and `npm install` via group, test publishing to a test hosted repo, and separate `401/403` (permission) errors from cache/upstream errors. Having three ✓ checkmarks does not configure group members, scopes, or tokens for you.

## 9. Docker/OCI example: ✓✓✓ in matrix, different endpoints from Maven/npm

Requirement: CI builds and pushes custom Docker images, clusters pull images via Nexus, and select base images come from upstream registries.

**Matrix reading:** Docker has **Proxy ✓, Hosted ✓, Group ✓**; OCI also appears in Sonatype's format table, though endpoints/protocols must be validated with real tooling.

Typical Docker design:

- Docker **Hosted** for CI `docker push` of internal images.
- Docker **Proxy** for caching images from approved registries (configuring remote and pull auth constraints).
- Docker **Group** as a consolidated `pull` endpoint, when supported and properly configured.

Docker clients speak the **Docker Registry HTTP API V2**; having an internal Nexus path `/repository/docker-hosted/` does not mean you can pass that literal URL to `docker login` or `docker push`. Depending on architecture, you need a **dedicated host/port connector or reverse proxy**, TLS/realm setup, and consistent hostnames. Example:

```bash
# Hostnames and image paths are staging examples only.
docker login registry-push.example.internal
docker push registry-push.example.internal/team/app:1.2.3
docker manifest inspect registry-pull.example.internal/team/app:1.2.3
```

Commands require an existing sample image/tag and appropriate credentials. `docker push` is a write operation—use only in authorized staging environments. Verify digests/manifests rather than relying solely on tags for reproducible deployments.

**Challenge question:** Since Docker has Group ✓, can you always push through the group? **No**. Groups typically serve consolidated pulls; CI publishes directly to Hosted. A ✓ in the Group column means the Group type exists, not that every group endpoint accepts writes.

## 10. Exception example: APT does not support Group

Requirement: mirror upstream Ubuntu/Debian packages and publish internal packages for Linux operations teams.

**Matrix reading:** APT has **Proxy ✓**, **Hosted ✓**, **Group ✗**.

**Design:**

- Create an APT Proxy for a compatible upstream and an APT Hosted repository for internally distributed packages (if supported by your release/server).
- Configure **multiple APT sources** on clients matching each repository rather than trying to create an `apt-all` Group.
- Verify `distribution`, components, architectures, signing keys, and metadata because they directly affect `apt update`/`apt install`.

**Illustrative** APT sources snippet—replace suites, components, and keys with real ones approved by your ops team:

```text
deb [signed-by=/usr/share/keyrings/company-archive.gpg] https://nexus.example.internal/repository/apt-internal/ stable main
deb [signed-by=/usr/share/keyrings/approved-upstream.gpg] https://nexus.example.internal/repository/apt-upstream/ stable main
```

Do not copy these lines verbatim into real Ubuntu/Debian hosts unless the repositories actually provide the `stable` suite and matching signing keys; follow your environment's APT repository and key guidelines.

**Lesson:** an ✗ in the Group column directly shapes **client configuration**. Never force Maven's Group topology onto formats that lack it.

## 11. Exception examples: Git LFS, CocoaPods, p2, and Hugging Face

| Scenario | Correct matrix reading | Design path |
|---|---|---|
| Store Git LFS binaries in Nexus | Git LFS **Hosted ✓**, Proxy ✗, Group ✗ | Configure Hosted endpoint, verify upload/download privileges and Git LFS tooling |
| Cache CocoaPods libraries | CocoaPods **Proxy ✓**, Hosted ✗, Group ✗ | Use proxy per format documentation; do not assume a CocoaPods Hosted repository |
| Eclipse IDE installs plugins from p2 sites | p2 **Proxy ✓**, Hosted ✗, Group ✗ | Choose p2 Proxy; do not assume publishing via p2 Hosted |
| Cache models from Hugging Face | Hugging Face **Proxy ✓**, Hosted ✗, Group ✗ | Check remote, credentials, large files, retention, bandwidth, and quotas |

When internal publishing is needed for a format marked Hosted ✗, adapt the **distribution method** or choose a supported tool, potentially using Raw for **generic file storage**. Storing a file in Raw does not provide Git LFS/CocoaPods/p2/Hugging Face APIs or metadata; only use Raw when clients can fetch by standard HTTP URLs.

## 12. Version milestones that change the meaning of ✓

A matrix updated today reflects **current product line capabilities**. Older releases may lack certain combinations:

| Case | Announced milestone | How to interpret on older servers |
|---|---|---|
| **Terraform Group** | Added in **Nexus Repository 3.90.0** | Servers on 3.89.x cannot infer Group support from today's table |
| **Conda Group** | Added in **3.92.0** | Instances on 3.91.x require a different design or tested upgrade |
| **Go Hosted** (self-hosted) | Added in **3.93.0** | Even with Go Proxy/Group present, Go Hosted is not automatically available on 3.92.x |

These milestones are documented in Sonatype's repository creation guides:

- [Create a Terraform Repository](https://help.sonatype.com/en/create-a-terraform-repository.html).
- [Create a Conda Repository](https://help.sonatype.com/en/create-a-conda-repository.html).
- [Create a Go Repository](https://help.sonatype.com/en/create-a-go-repository.html).

**How to record unknown versions:** instead of guessing ✗, mark `UNVERIFIED` in your assessment log; check release notes, the Create Repository UI, and admin permissions. Only mark `UNSUPPORTED` with evidence from the corresponding product version.

### Availability vs. operational readiness are two states

A combination such as `maven2-group` may be:

- **Supported** in docs, yet **not created** on the instance.
- **Configured** and online, yet missing the right group members.
- **Configured** properly, yet the CI account lacks `read`.
- **Configured** with permissions, yet the upstream Proxy suffers network/TLS failures.
- **Tested** end-to-end with Maven from a real runner and confirmed working.

Therefore, track at least two columns in audit records: **repository type support** and **operational test result**.

## 13. When development teams ask for "a single URL"

This request usually leads operations teams toward a Group, subject to three conditions:

1. **The format has Group ✓** in the current version.
2. Compatible **same-format** members can be added in the right order. Never put a Maven repository inside an npm group; package managers require format-matched endpoints.
3. Read/write policies, authentication, performance, and caching align. Groups serve aggregated reads, whereas publishing usually targets Hosted directly.

### Group member ordering

Suppose two repositories both hold Maven coordinate `com.example:lib:1.0.0` with different bytes. When the Group searches members in order, an application may resolve whichever comes first. Therefore:

- Order hosted and proxy members per approved policy.
- Avoid creating duplicate packages sharing identity/version with different checksums.
- Enforce scopes/namespaces and publish controls to mitigate **dependency confusion**.
- Verify caching/metadata and actual client resolution behavior.

### Group permissions vs. direct access permissions

Sonatype documents that privileges granted on a Group can permit access to member content **when requests go through the Group**, including nested members. That **does not automatically** grant direct access to each member's standalone URL. When testing RBAC:

- Test the **Group URL** with the dependency-read account.
- Test individual **Hosted** or Proxy URLs with the same account; behavior may differ by privilege.
- Test **publishing** to Hosted using a service account with `add/edit` rights, never `admin` credentials.

This is why the repository type matrix must be paired with access design rather than stopping at ✓ marks.

## 14. Operational capabilities outside the ✓/✗ cells

The format/type matrix answers **which repository types can be created**. The areas below still require **separate verification** by version, edition, configuration, and load:

| Topic | Hosted | Proxy | Group | What to verify |
|---|---|---|---|---|
| **Retention / cleanup** | Retain releases, purge old snapshots per policy | Purge caches/expired metadata per supported mechanisms | Groups generally aggregate only; data lives in members | Whether policies apply to the format/type and how deletion reclaims blob space |
| **Storage / blob store** | Stores CI-pushed artifacts | Stores cached artifacts/metadata | Never assume Group physically duplicates member data | Blob store, disk, backups, latency, quotas |
| **RBAC** | Publish per repository-specific privileges | Download per approved privileges | Read via Group; evaluate direct member privileges | `browse/read/add/edit/delete`, anonymous access, content selectors if used |
| **Network / TLS** | CI must connect and authenticate securely | Nexus must reach upstream | Clients need valid Group endpoints | DNS, reverse proxy, Docker V2 connector, truststore |
| **Backup / restore** | Protects artifacts and metadata | Assess whether cached data is reproducible | Protects member lists and group order | Database, blob store, and config captured in a consistent snapshot |
| **CI/CD** | Publish endpoint, credentials from secret store | Dependency caching for builds | Single consume endpoint if supported | Smoke tests with `mvn`, `npm`, `docker`, `pip` |

**Logical fallacy example:** "Docker Group ✓" does not mean you can attach a retention policy to the Group to automatically delete images inside a Hosted member. Verify cleanup rules and blob stores on the repositories **actually storing components**, ensuring rollback-critical data stays preserved.

## 15. When UI, docs, and API disagree

| Symptom | Common misconception | Correct investigation path |
|---|---|---|
| Docs show ✓, UI hides the type | "The matrix is wrong" | Check build, license, plugins, `nx-repository-admin` privileges, and UI/recipes on the running release |
| API does not list `npm-group` | "Nexus doesn't support npm Group" | The API lists **created repositories**; check **Create Repository** |
| Creating APT Group fails | "Wrong repository name" | APT Group is ✗ in the matrix: adjust client design |
| Docker Group created, pulls fail | "Docker format doesn't support Group" | Check hostname/port, TLS, Docker auth realm, member order, upstream |
| Maven misses internal artifact via Group | "Maven format bug" | Inspect group members, version policy, permissions, order, metadata/cache, and mirror URL |
| Installing Bower on H2/PostgreSQL shows no recipe | "Broken Nexus install" | Review legacy notices and supported databases |
| Conda/Go/Terraform missing a type on older build | "Admin misconfigured it" | Check version milestone introducing that format/type |
| CI reads Group fine, direct GET on Hosted returns 403 | "Role disappeared" | Check direct Hosted privileges; Group read does not equal direct member read |
| File exists in Raw, `npm install` fails | "Raw proxy hasn't cached yet" | Raw does not serve npm registry metadata or protocol |

When troubleshooting, record **Nexus version, format, type, repository name, URL, HTTP status, client version, timestamp, account role**, and sanitized logs. Never escalate to `nx-admin` or disable TLS "just to make it work"; doing so masks real root causes.

## 16. Lab exercise: reading the matrix and building a design

**Scenario:** A DevOps team is deploying Nexus Repository for:

- Java backend downloading from Maven Central and publishing internal JARs.
- Node.js frontend downloading public packages and publishing private npm packages.
- Kubernetes pulling internal Docker images and select upstream base images.
- Ubuntu hosts downloading approved Debian/Ubuntu packages and internal packages.
- Git LFS tooling needing storage for large binaries.

**Task A — complete the matrix:**

| Format | Proxy | Hosted | Group | Design direction |
|---|---|---|---|---|
| Maven | ? | ? | ? | Internal publish + Central cache + single read URL |
| npm | ? | ? | ? | Private publish + centralized install |
| Docker | ? | ? | ? | Internal push + consolidated pull |
| APT | ? | ? | ? | Upstream mirror + private releases |
| Git LFS | ? | ? | ? | Project binary storage |

**Task B — version compatibility check:**

1. Suppose the server runs Nexus Repository **3.89.x**. Was Terraform Group announced for this release?
2. Suppose the server runs **3.91.x**. Is Conda Group guaranteed to appear?
3. Suppose the server runs **3.92.x**. Can you assume Go Hosted is available without upgrading?

**Task C — live instance inspection:**

1. Record Nexus version/build, edition/license, and deployment environment.
2. Check [Formats](https://help.sonatype.com/en/formats.html) and release notes.
3. Open **Create Repository** UI and capture the list of **available formats/types** (redact sensitive data).
4. Call `GET /service/rest/v1/repositories` using a read-only account; compare **existing repositories** against **creatable capabilities**.
5. Pick one Maven, npm, or Docker flow; test **read** via Group (if available) with a real client, then run a controlled **publish** to staging Hosted.
6. Document findings using the Section 17 template, distinguishing `SUPPORTED`, `NOT_SUPPORTED`, `NOT_CONFIGURED`, `NOT_PERMITTED`, and `NOT_TESTED`.

### Suggested answers

- **Maven, npm, Docker:** reference matrix shows ✓ / ✓ / ✓. Use Hosted for publish, Proxy for upstream, Group for consolidated read.
- **APT:** ✓ / ✓ / ✗. Use Proxy + Hosted and configure individual sources on clients; do not plan an APT Group.
- **Git LFS:** ✗ / ✓ / ✗. Use Hosted as supported.
- **Terraform Group:** milestone 3.90.0, so **3.89.x is unsupported** per docs.
- **Conda Group:** milestone 3.92.0, so **3.91.x is unsupported** per docs.
- **Go Hosted (self-hosted):** milestone 3.93.0, so **3.92.x is unsupported** per docs.

**Completion criteria:** learners can explain **why** a type is chosen, identify unavailable types, spot version impacts, and distinguish "creatable," "created," "permitted," and "end-to-end tested."

## 17. Support matrix assessment template

Maintain this record as a table updated after each Nexus upgrade:

| Field | Sample entry |
|---|---|
| Environment | `staging` |
| Product / version | Nexus Repository 3.x — **enter actual build number** |
| Edition / license | **Enter verified status** |
| Target format | `maven2` |
| Documented capability: Proxy/Hosted/Group | ✓ / ✓ / ✓; doc link and date checked |
| Create Repository UI capability | ✓ / ✓ / ✓, screenshot or sanitized log |
| Configured repositories | `maven-central` (Proxy), `maven-releases` (Hosted), `maven-public` (Group) |
| Read/write permissions | Dev/CI read Group; CI publish Hosted |
| Client verification | Maven resolves dependencies via Group; CI publishes test JAR to Hosted |
| Related policies | Release policy, snapshot cleanup, upstream cache, blob store, backup |
| Final status | `SUPPORTED_AND_TESTED` / `SUPPORTED_NOT_CONFIGURED` / `NOT_SUPPORTED` / `BLOCKED` |
| Reviewer and date | Enter owner, timestamp, and deployment ticket |

### Quick checklist

- [ ] Know the exact **format** needed, without confusing it with repository name.
- [ ] Read **Proxy / Hosted / Group** columns accurately and understand ✓/✗.
- [ ] Review format footnotes, especially caveats and version milestones.
- [ ] Cross-check version/edition/license against **Create Repository** UI on the instance.
- [ ] Distinguish existing repositories from creatable format/type pairs.
- [ ] Choose **Hosted** for publish targets, **Proxy** for upstreams, and **Group** for unified reads where supported.
- [ ] Verify Group member order and avoid treating Groups as default upload targets.
- [ ] Configure repository-scoped read/publish permissions without using `admin` in CI.
- [ ] Test endpoints with actual package managers and separate troubleshooting from the matrix.
- [ ] Record evidence for comparison across upgrades, plugin changes, or retention/backup updates.

## 18. Official references

1. [Formats — Sonatype Nexus Repository](https://help.sonatype.com/en/formats.html): format/repository type matrix, technical notes, format statuses.
2. [Repository Types](https://help.sonatype.com/en/repository-types.html): Hosted/Proxy/Group mechanics, caching, member order.
3. [Creating Repositories](https://help.sonatype.com/en/creating-repositories.html): formats and types in Create Repository UI, creation prerequisites.
4. [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): meaning of format/type/name/URL and configuration fields.
5. [Repositories API](https://help.sonatype.com/en/repositories-api.html): endpoints for managing/viewing repositories and `format`/`type` fields.
6. [Create a Terraform Repository](https://help.sonatype.com/en/create-a-terraform-repository.html), [Create a Conda Repository](https://help.sonatype.com/en/create-a-conda-repository.html), [Create a Go Repository](https://help.sonatype.com/en/create-a-go-repository.html): examples of version-dependent capabilities.
7. [Nexus Repository Release Notes](https://help.sonatype.com/en/release-notes.html): verifying format/type capabilities on your actual release.

**Key takeaway:** The **format × repository type** matrix answers *"Does Nexus provide Proxy, Hosted, or Group for this format?"* Each ✓ requires follow-up verification across **version**, **edition**, **instance config**, **permissions**, and **real clients**. Reading the matrix properly helps organizations publish via Hosted, cache via Proxy, read cleanly via Group where supported, and avoid designing a repository type that the format does not support.
