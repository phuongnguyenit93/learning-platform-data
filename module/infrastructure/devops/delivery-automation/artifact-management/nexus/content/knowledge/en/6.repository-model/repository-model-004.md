# Distinguishing repository format from hosted, proxy, or group type

> **Chapter:** Repository model  
> **Module scope:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learning to operate Sonatype Nexus Repository to manage, distribute, and govern artifacts across the build and release chain; covering hosted/proxy/group, Maven, npm, Docker registry, retention policies, access control, CI/CD integration, backups, and troubleshooting.

## Learning objectives

After this lesson, you can:

1. Distinguish the two attributes **format** and **repository type (type/recipe)** in Nexus Repository.
2. Correctly explain the roles of `hosted`, `proxy`, and `group` without confusing them with `maven2`, `npm`, `docker`, or other package formats.
3. Design a baseline repository set for Maven, npm, and Docker covering **internal artifact publishing**, **upstream dependency downloads**, and **providing a unified read endpoint**.
4. Recognize constraints on protocols, URLs, group membership, permissions, caching, and naming.
5. Diagnose errors commonly caused by picking the wrong format or type, especially in CI/CD workflows.

## 1. Two independent questions when creating a repository

In Sonatype Nexus Repository, a repository is defined along **at least two conceptual dimensions**:

- **Format:** *Which ecosystem does the artifact/package belong to, and what protocol does the client use to access it?* Examples: Maven 2, npm, Docker, PyPI, NuGet, Raw.
- **Type:** *What role does this repository serve in storing or distributing artifacts?* Examples: hosted, proxy, or group.

One way to read a repository definition is:

> `maven2 (format) + hosted (type) = repository storing internal Maven artifacts`

Or:

> `npm (format) + proxy (type) = access/cache point for npm packages from an upstream registry`

**Administrator-chosen names do not determine format or type.** For instance, renaming a repository to `docker-public` does not turn a Maven repository into a Docker registry. When creating a repository in the Nexus UI, administrators select a recipe matching a **format + type pair** supported by their running version/edition, then assign a name and configure parameters.

| Question | Attribute to check | Example answer |
| --- | --- | --- |
| I will publish JAR/POM files using Maven `deploy`? | **Format** | `maven2` |
| Those JARs are published by our own CI? | **Type** | `hosted` |
| I want to cache packages from the public npm registry? | **Format + Type** | `npm` + `proxy` |
| I want one URL to pull both internal images and upstream images? | **Format + Type** | `docker` + `group`, with compatible Docker members |
| Can I put `maven2` and `npm` inside the same group? | **Format constraint** | No: a group aggregates **same-format** repositories as supported by that format |

**Note:** Not every format offers all three types across every Nexus version or edition. This lesson focuses on the typical hosted/proxy/group triad for Maven, npm, and Docker; when expanding to other formats, inspect the recipes actually available in your organization's Nexus version.

## 2. What is format? Protocols and rules of each ecosystem

**Format** governs how clients identify packages, query metadata, upload, and download assets. It encompasses naming conventions, versioning, path structures, content types, and APIs required by the corresponding package manager. Format is not merely a file extension.

| Format in Nexus | Common clients | Typical objects/identifiers | Key points to remember |
| --- | --- | --- | --- |
| **Maven 2 (`maven2`)** | Maven, Gradle | `groupId:artifactId:version`, POM, JAR, WAR | Clients require Maven metadata and repository layout; releases/snapshots have separate policies |
| **npm (`npm`)** | npm, yarn, pnpm | `@scope/package@version`, tarballs, package metadata | Uses npm registry API, tokens, and registry settings; scope is part of the package name |
| **Docker (`docker`)** | Docker Engine, containerd, OCI-compatible tools | `registry/namespace/image:tag` or digest | Uses Docker Registry HTTP API; needs proper registry endpoint/connector/reverse proxy |
| **PyPI (`pypi`)** | pip, twine | Python distribution name and version | Clients work with index listings and corresponding upload mechanisms |
| **NuGet (`nuget`)** | dotnet/NuGet client | Package ID, version, metadata | Endpoints and behavior follow NuGet protocol per supported version |
| **Raw (`raw`)** | HTTP clients, curl, internal tools | Arbitrary path/filename conventions | Stores/distributes generic files; **does not automatically provide** Maven, npm, or Docker metadata/APIs |

For example, consider the same `inventory-service-2.1.0.jar`:

- Uploading the file to **Raw hosted** over HTTP makes it downloadable via a raw URL. However, a standard Maven build **will not** automatically resolve the coordinate `com.example:inventory-service:2.1.0` from it.
- Publishing the proper POM/JAR into **Maven 2 hosted** under Maven coordinates enables Maven/Gradle access through Maven repository mechanisms.
- To deploy a container running this service, you must build an image and push it to **Docker hosted**, because the Docker client expects Registry APIs and manifests/layers rather than a bare JAR file.

Thus, **a single artifact may participate in multiple distribution workflows**, but the repository format must match the consuming tool.

### Distinguishing format from file type and blob store

Three easily confused concepts:

| Concept | Question it answers | Examples |
| --- | --- | --- |
| **File / artifact** | What is the actual output? | `.jar`, `.tgz`, image manifest/layer |
| **Repository format** | Which protocol and package metadata do client and Nexus speak? | Maven 2, npm, Docker |
| **Blob store / storage backend** | Where are the repository's binary bytes stored? | File-based blob store or configured/supported backend |

One blob store can hold data for multiple repositories as configured; doing so does **not** give those repositories the same format. Conversely, two `maven2` repositories sharing the same format can use different blob stores for capacity or governance strategies.

## 3. What is type? Hosted, proxy, and group

Once the format is determined, select the repository's **role**.

### 3.1. Hosted: where the company publishes its own artifacts

A **hosted repository** holds artifacts actively published by teams or pipelines. Depending on format and configuration, CI runs Maven deploy, npm publish, or Docker push to an appropriate hosted repository.

Examples:

- `maven-releases`: holds Maven release artifacts, such as `1.2.3`.
- `maven-snapshots`: holds Maven snapshot artifacts, such as `1.2.4-SNAPSHOT`.
- `npm-internal`: holds npm packages developed by internal teams.
- `docker-internal`: holds container images built by CI.

Both reading and writing are possible on hosted repositories **if the user/service account holds appropriate permissions**. Choosing hosted does not automatically grant publish permissions. Set release/snapshot policies, overwrite controls, and retention rules properly.

### 3.2. Proxy: fronting an upstream registry and caching content

A **proxy repository** points to a **remote/upstream registry** of the same format. Clients query Nexus; Nexus fetches or validates data upstream according to cache policy and serves it to clients.

Examples:

- `maven-central-proxy` pointing to Maven Central.
- `npmjs-proxy` pointing to the public npm registry.
- `dockerhub-proxy` pointing to an approved Docker registry source.

Common benefits include centralizing outbound access, reducing redundant downloads, simplifying registry governance, and improving download speeds on valid cache hits.

**Proxy is an upstream read source; it is not where CI pushes internal artifacts.** Cached items can expire, be cleaned up, or never have been fetched yet. Proxies **do not guarantee** all dependencies stay available if Internet access drops. Metadata caching, negative caching, and upstream checks can delay visibility of a newly released remote package in Nexus; handle via TTL/cache policies when appropriate.

### 3.3. Group: providing one read endpoint across multiple repositories

A **group repository** combines **same-format** member repositories into one endpoint serving read requests.

For example, group `maven-public` contains:

1. `maven-releases` (hosted)
2. `maven-snapshots` (hosted)
3. `maven-central-proxy` (proxy)

When Maven requests a dependency, the client calls the `maven-public` URL; Nexus searches across members according to group resolution rules. Developers and CI pipelines avoid configuring three separate URLs per project.

Similarly, an npm group can combine `npm-internal` and `npmjs-proxy`. A Docker group can combine Docker hosted and Docker proxy so clients pull images from a single configured registry endpoint.

**Typical operational rule:** developers/CI use **groups to read**; pipelines **publish to the targeted hosted repository**. Never assume groups support publishing or push forwarding by default. If your product or version offers special write features, verify version-specific documentation and configuration.

### 3.4. Viewing one format across three roles

| Type | Where does data originate? | What do clients typically do? | Maven 2 format example |
| --- | --- | --- | --- |
| **Hosted** | Pipelines or authorized users publishing to Nexus | Upload/deploy and download | CI pushes `library:1.0.0` to `maven-releases` |
| **Proxy** | Upstream registry; Nexus caches per policy | Download/resolve from external source | Maven downloads `junit` through `maven-central-proxy` |
| **Group** | Aggregates hosted/proxy members | Download/resolve via shared URL | Maven gets both internal and public packages from `maven-public` |

~~~mermaid
flowchart LR
    CI["CI build / publish"] -->|write internal artifacts| H["Maven hosted"]
    U["Maven Central"] -->|upstream| P["Maven proxy"]
    H --> G["Maven group"]
    P --> G
    D["Developer / CI consumer"] -->|read dependencies| G
    subgraph N["Nexus Repository (all Maven 2 format)"]
        H
        P
        G
    end
~~~

Arrows between the group and its members depict **content sources** for the group. They do not imply the group permanently copies all artifacts into a new hosted repository.

## 4. Two-dimensional matrix: format × type

Think of **format as rows** and **type as columns**. Each cell represents a repository with a distinct responsibility.

| Format | Hosted — internal publish | Proxy — upstream access | Group — unified read endpoint |
| --- | --- | --- | --- |
| **Maven 2** | `maven-releases`, `maven-snapshots` | `maven-central-proxy` | `maven-public` |
| **npm** | `npm-internal` | `npmjs-proxy` | `npm-all` |
| **Docker** | `docker-internal` | `dockerhub-proxy` | `docker-all` |

These are **illustrative names**, not pre-created or mandatory Nexus repositories. Whether each cell can be created depends on supported recipes, configuration, and organizational policy.

An environment might run:

- Three `maven2` repositories with different types.
- Two `hosted` repositories with different formats (`npm` and `docker`).
- Multiple Maven hosted repositories for releases, snapshots, or separate teams.
- A group containing only required read sources; not every hosted/proxy repository has to join.

**Two statements never to confuse:**

1. **Same format does not mean same type.** `maven-releases` (hosted) and `maven-central-proxy` (proxy) are both Maven 2.
2. **Same type does not mean same format.** `npm-internal` (hosted) and `docker-internal` (hosted) serve two different client protocols.

### Each repository has its own URL and policies

For Maven or npm, URLs typically take the form:

~~~text
https://nexus.example.com/repository/maven-public/
https://nexus.example.com/repository/maven-releases/
https://nexus.example.com/repository/npm-all/
https://nexus.example.com/repository/npm-internal/
~~~

These URLs are examples of **repository paths** when Nexus is exposed under a hostname. Never use `.../repository/maven-public/` as a Docker registry endpoint simply because both live on the same Nexus host.

For Docker, clients normally require a registry hostname/port or dedicated reverse-proxy route, for example:

~~~text
registry.example.com/team/inventory-api:2.1.0
~~~

Nexus Docker hosted, proxy, and group repositories may use separate connectors, ports, or virtual hosts. TLS, reverse proxies, Docker Bearer Token Realm/permissions, and endpoint choice must be tested against actual configuration.

## 5. Designing artifact paths: three scenarios

### 5.1. Maven: internal releases, public dependencies

**Requirement:** CI builds the library `com.example:pricing-core:2.3.0`; projects consume it alongside libraries from Maven Central.

**Design:**

| Purpose | Repository | Format | Type |
| --- | --- | --- | --- |
| CI uploads `pricing-core:2.3.0` | `maven-releases` | Maven 2 | Hosted |
| CI uploads `2.4.0-SNAPSHOT` | `maven-snapshots` | Maven 2 | Hosted |
| Nexus fetches public dependencies | `maven-central-proxy` | Maven 2 | Proxy |
| Build clients use one shared URL | `maven-public` | Maven 2 | Group |

In `pom.xml`, the project's `distributionManagement` points to the two hosted repositories:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.com/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.com/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

Client `settings.xml` example with a mirror resolving dependencies through the group:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.com/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

The server ID used to authenticate publishing must be configured in CI `settings.xml` with secrets from a secure store; never commit passwords/tokens in `pom.xml` to Git.

**Key distinction:** `distributionManagement` defines the **hosted upload target**; `mirror` resolves dependencies through the **group read endpoint**. Pointing Maven deploy at `maven-public` fails because the group is not a publish target.

### 5.2. npm: group for install, hosted for publish

**Requirement:** Frontend installs public packages and internal package `@acme/ui-kit@1.6.0`.

- `npm-internal` (**npm hosted**) stores CI-published internal packages.
- `npmjs-proxy` (**npm proxy**) connects to the approved upstream.
- `npm-all` (**npm group**) is the standard endpoint for `npm ci`.

Example:

~~~bash
npm ci --registry=https://nexus.example.com/repository/npm-all/
npm publish --registry=https://nexus.example.com/repository/npm-internal/
~~~

Both commands use **npm format** but target different **repository types/endpoints**. Configure appropriate authentication/tokens for hosted, protect tokens in CI secrets, and inspect `.npmrc`/lockfiles. A `package-lock.json` containing locked registry URLs can affect downloads even if `--registry` changes.

Common mistake: creating a Maven hosted repository named `npm-internal` and configuring npm to publish to it. The name cannot make a Maven endpoint speak the npm registry protocol.

### 5.3. Docker: hosted registry for image push, group for pull

**Requirement:** CI builds image `inventory-api:2.1.0`; production needs to pull the exact verified image.

- `docker-internal` (**Docker hosted**) receives pushed images from CI.
- `dockerhub-proxy` (**Docker proxy**) provides upstream images as configured.
- `docker-all` (**Docker group**) provides a unified pull endpoint if required by the organization.

Assuming Docker hosted is exposed via `docker-push.example.com` and the group via `docker-pull.example.com` (both hostnames properly routed via reverse proxy/connectors):

~~~bash
docker build -t inventory-api:2.1.0 .
docker tag inventory-api:2.1.0 docker-push.example.com/team/inventory-api:2.1.0
docker login docker-push.example.com
docker push docker-push.example.com/team/inventory-api:2.1.0

docker login docker-pull.example.com
docker pull docker-pull.example.com/team/inventory-api:2.1.0
~~~

These domains and paths **are not runnable configs** without actual DNS, HTTPS, connectors/reverse proxies, and authentication. Without a Docker group, CD can pull directly from the hosted registry.

**Tags are not an immutability guarantee** if policy permits re-tagging: CI/CD should record the digest after pushing and prefer deploying via `image@sha256:...` to pin exact content. This is an artifact identification concern, independent of choosing hosted, proxy, or group.

## 6. Rules for choosing the right format and type

Ask two sequential questions:

~~~mermaid
flowchart TD
    A["What is the client?"] --> B{"Which protocol?"}
    B -->|Maven / Gradle| M["Maven 2 format"]
    B -->|npm / pnpm| N["npm format"]
    B -->|Docker / OCI client| D["Docker format"]
    B -->|Simple HTTP files| R["Raw format if suitable"]
    M --> T{"Access requirement?"}
    N --> T
    D --> T
    R --> T
    T -->|Internal publishing| H["Choose hosted if format supports it"]
    T -->|Fetch/cache from upstream| P["Choose proxy if format supports it"]
    T -->|Single URL reading multiple sources| G["Choose group if format supports it"]
~~~

**Practical design steps:**

1. Identify the **client and protocol**: Maven deploy/resolve, npm install/publish, or Docker pull/push?
2. Identify the **artifact origin**: produced by internal CI or fetched from an upstream registry?
3. Identify the **endpoint purpose**: upload, remote proxy, or aggregated read?
4. Pick the matching `format + type` recipe in your actual Nexus version.
5. Name repositories cleanly, e.g. `<format>-<purpose>-<type>`, while **verifying the actual recipe in configuration**.
6. Configure upstream URLs, blob stores, group members, version policies, and role-based permissions.
7. Validate with real clients: `mvn deploy`/`mvn dependency:resolve`, `npm publish`/`npm ci`, `docker push`/`docker pull`.

### Quick decision table

| Requirement | What to choose | What to avoid |
| --- | --- | --- |
| Store CI-built release JARs | `maven2` + `hosted` | Publishing into a Maven proxy |
| Cache Maven Central | `maven2` + `proxy` | Putting an npm upstream URL into a Maven proxy |
| Developers read internal and public JARs | `maven2` + `group` | Mixing `maven2` and `npm` inside one group |
| Publish internal npm packages | `npm` + `hosted` | Assuming Maven hosted accepts `npm publish` |
| Cache Docker Hub per enterprise policy | `docker` + `proxy` | Pointing Docker clients at a Maven URL |
| Pull internal and upstream images from one endpoint | `docker` + `group` | Treating group as the default push target |
| Store zip/tar files for HTTP download without package metadata | `raw` + supported type | Expecting Raw to emulate npm/Maven/Docker APIs |

## 7. Attributes not to confuse with format and type

Format and type govern **how clients communicate and where data originates**. They do not automatically handle the operational policies below.

### 7.1. Access permissions and authentication

- Developer/CD accounts normally need **read** access on the appropriate read endpoint.
- CI publish accounts need **write** permissions on the specific hosted repository, not full Nexus admin access.
- Accounts configuring proxies/groups need management privileges per admin roles.
- Docker requires coordinating client auth with the Docker registry endpoint; npm and Maven likewise require per-client tokens/credentials.
- A repository being hosted does not automatically make it public or private; access is determined by roles/privileges, anonymous access settings, reverse proxies, and organizational policy.

### 7.2. Blob store, quotas, and cleanup

- **Blob store** determines which storage backend holds data; repositories can be assigned across different blob stores.
- **Cleanup policy** determines how stale items are identified and purged per supported features; it does not define format or type.
- Proxies have cache policies and may require cleanup; hosted stores organization-published artifacts and typically needs dedicated retention.
- Maven snapshots can expire faster than releases; Docker images may have tags/digests running in production; npm releases may remain active dependencies for other apps.

Never delete an artifact merely because the repository is a proxy or snapshot repository. Check dependencies, running versions, rollback requirements, and your organization's cleanup procedures.

### 7.3. Releases, snapshots, tags, and versions

`release`/`snapshot` are typically **version policies** within Maven hosted, not a fourth repository type alongside hosted/proxy/group.

- `maven-releases` and `maven-snapshots` can both be **Maven 2 hosted**, differing only in version policy.
- One npm hosted repository can hold multiple package versions obeying npm publish rules.
- Docker hosted can hold multiple tags and image digests; tags and digests are not repository types.

### 7.4. Backups and data migration

Nexus must keep **metadata/database** and **blob content** consistent. Multiple hosted, proxy, and group repositories can store data in one or more backends; changing type/format does not create backups. Recovery requires a plan aligned with Nexus version, blob store locations, and database.

**Converting a repository from Maven to npm or from proxy to hosted** must not be viewed as renaming a repository. Structural changes generally require creating the target repository with the proper recipe, updating client URLs, migrating/republishing data via supported procedures, and validating before retiring the old endpoint.

## 8. Design mistakes and diagnostics

| Symptom | Likely confusion | What to check first |
| --- | --- | --- |
| `npm publish` fails even though URL contains `npm` | Name looks right, but format is not npm, or target is group/proxy | Check `npm + hosted` recipe, URL, and publish permissions |
| Maven fails to download JAR even though file exists in Raw | Confusing a `.jar` file with Maven repository format | Check POM, `groupId:artifactId:version` coordinates, layout, and `maven2` repository |
| Maven `deploy` to `maven-public` fails | Group is for reading | Point `distributionManagement` to the right hosted repository |
| Public dependency returns `404` through group | Bad upstream proxy, missing group member, negative cache, or wrong coordinates | Inspect each member, remote URL, cache policy, and logs |
| Group returns unexpected package when names/versions collide | Duplicate coordinates across group sources; member order/resolution logic affects outcome | Inspect member order, publish policies, and source of each artifact |
| Docker client reports registry API/TLS errors | Wrong Docker endpoint or reverse proxy misforwarding requests | Check Docker connector/virtual host, TLS, `/v2/`, authentication |
| `401 Unauthorized` or `403 Forbidden` | Missing authentication or insufficient permissions | Check realms, tokens, roles/privileges, and logs; never change format to fix permission errors |
| After creating a proxy, builds still hit public registries directly | Clients still point to old upstream URLs | Check Maven `settings.xml`, `.npmrc`, Docker registry config, and proxy URLs |
| CI publish succeeds, but CD pulls a different artifact | Version/tag overwritten, different read endpoint, or group resolves another source | Verify coordinates, checksum/digest, hosted source, and deployed version |

**Ordered troubleshooting path:** capture the exact command and URL the client called → check format → check type → check members/upstream/connectors → check permissions → check versions and metadata/cache → inspect logs and retry. Randomly changing URIs or granting admin rights to CI hides root causes and introduces risk.

## 9. Lab exercise: designing repositories for a CI/CD platform

**Context:** A company runs three product groups:

- Java backend packaged as Maven JARs, consuming dependencies from Maven Central.
- Node.js frontend using public npm packages and internal package `@example/design-system`.
- Services deployed as Docker images, sometimes built on public registry base images.

Requirements: CI can publish internal artifacts; developers and CD only need read access; public dependencies flow through Nexus whenever possible; releases must be traceable.

### Task A — fill in format and type

Pick a suitable repository for each requirement:

| Requirement | Format | Type |
| --- | --- | --- |
| CI uploads `backend-core:1.8.0` in Maven format | ? | ? |
| CI downloads dependencies from Maven Central via Nexus | ? | ? |
| Developers use one URL for internal and public Maven artifacts | ? | ? |
| Frontend CI publishes `@example/design-system@3.0.0` | ? | ? |
| Frontend builds install npm packages via a unified endpoint | ? | ? |
| CI pushes internal Docker images | ? | ? |
| CD pulls Docker images from hosted/proxy via a shared endpoint | ? | ? |

### Task B — traffic path diagrams

Sketch three short flows, each showing **client → read endpoint or publish target → actual source**:

1. Maven deploying `backend-core:1.8.0`.
2. npm installing a public package from a group.
3. Docker pulling an internal image through a Docker group (if the organization configures groups).

For each flow, mark which step contacts upstream; avoid treating the group itself as an independent registry storing permanent copies of every package.

### Task C — permissions and verification

Define who gets **read**, who gets **publish**, and who gets **admin**. Pick one test artifact per format; upload, download, compare checksums/digests, and verify CI/CD uses the right endpoints. Record `repository name`, `format`, `type`, `URL`, `upstream/group members`, `blob store`, and retention policy.

### Suggested answers for Task A

| Requirement | Recommended format + type |
| --- | --- |
| Maven internal publish | `maven2 + hosted` |
| Maven Central through Nexus | `maven2 + proxy` |
| Maven one read endpoint | `maven2 + group` |
| npm internal publish | `npm + hosted` |
| npm consolidated download | `npm + group` (typically containing npm hosted and npm proxy) |
| Docker internal push | `docker + hosted` |
| Docker consolidated pull | `docker + group` (if supported/configured) |

## 10. Self-check questions

1. Can a repository named `npm-proxy` created with the `maven2 (proxy)` recipe serve as a standard npm registry? Why or why not?
2. Can a group repository combine a Maven hosted repository and an npm proxy repository?
3. What is the difference between using a `maven2 hosted` repository to publish and using a `maven2 group` to resolve dependencies?
4. Why are `maven-releases` and `maven-snapshots` examples of **version policy** separation rather than a new format/type pair?
5. Why does having data in a proxy cache not guarantee every public artifact stays available during an upstream outage?
6. Why does Docker registry access usually require its own endpoint/connector or reverse proxy instead of reusing a Maven URL?
7. If CI gets `401` when publishing, should you immediately create a repository of another type? What should you check?
8. One blob store can hold data for multiple repositories; does that mean those repositories share a package protocol?

## 11. Key takeaways

**Format answers "which ecosystem/protocol does the package belong to?"; type answers "what role does the repository serve?"** In Nexus Repository, these are two distinct attributes working together to provide functional endpoints:

- **Maven 2 / npm / Docker** are **formats**; clients must speak the matching protocol and adhere to its metadata layout.
- **Hosted / proxy / group** are **types**: storing team-published artifacts, accessing/caching upstream, or aggregating same-format read sources.
- Pipelines normally **publish to hosted** and **read from group**; proxies front upstreams. Never mix different formats inside one group.
- **Name, URL, permissions, blob store, cleanup, and version policies** are additional settings; they do not alter a repository's format or type.
- When troubleshooting errors, check both dimensions first before diving into caching, authentication, metadata, or CI/CD failures.
