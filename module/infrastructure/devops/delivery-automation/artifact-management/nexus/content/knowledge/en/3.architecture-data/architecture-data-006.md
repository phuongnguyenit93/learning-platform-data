# Identifying the Admin UI Port and Repository Protocol Endpoints

## 1. Objectives and Architectural Context

When deploying **Sonatype Nexus Repository 3** for build and release systems, operations teams frequently receive two questions that look similar at first glance:

- “Which port do we use to log in to the Nexus admin UI?”
- “Which endpoint must Maven, npm, and Docker use to download or publish artifacts?”

The two answers are related, yet **not identical**. Nexus has an **application web port** serving the UI, REST API, and many HTTP-based repository protocols; each repository also has its own **path and role**. Docker Registry follows the **Docker Registry HTTP API V2** endpoint convention and is commonly exposed via a dedicated **Docker connector or reverse proxy**.

In the **Architecture and Data** chapter, accurately identifying ports and endpoints is the first step toward building a shared artifact service: developers hit the right repositories, CI publishes to hosted repositories, deployment tools pull exact versions, and operations can restrict UI access while monitoring data flows.

After this lesson, you will be able to:

1. Distinguish **port**, **base URL**, **repository path**, and **protocol endpoint**.
2. Identify Nexus’s default web port and the effective ports behind proxies, containers, or Kubernetes.
3. Build an endpoint mapping table for **Maven, npm, and Docker**, separating **download** and **publish**.
4. Test each endpoint with the appropriate client/protocol, distinguishing network errors, authentication failures, and wrong repositories.
5. Design maintainable URLs when Nexus serves multiple teams over HTTPS.

> Hostnames, repository names, and connector ports in this lesson are **illustrative examples**, not the existing configuration of any specific environment. Always inspect actual configuration from Nexus and your deployed network layer before publishing endpoints to users.

## 2. Distinguishing Four Key Concepts

### 2.1. Port and Endpoint

A **Port** is the TCP port number on which a process or network layer accepts connections. For instance, a Nexus Repository 3 installation typically serves its HTTP UI on the default application port **8081**.

The **Base URL** is the root address seen by users or clients, potentially including scheme, hostname, port, and context path. Examples:

~~~text
http://nexus-lab.internal:8081/
https://nexus.example.internal/
~~~

In the second example, the client connects to the default HTTPS port **443**, while a reverse proxy forwards traffic to Nexus port **8081** on the internal network. Thus, you cannot conclude “users must open port 8081” simply because the Nexus process listens on 8081.

A **Repository path** identifies a package store, usually following the pattern:

~~~text
https://nexus.example.internal/repository/<repository-name>/
~~~

A **Protocol endpoint** is the address understood by a specific tool to speak its protocol. Maven and npm can use the repository path above; Docker clients need an endpoint conforming to the **Docker Registry API V2**, such as `https://docker-push.example.internal/v2/`.

### 2.2. One Service with Multiple Access Surfaces

| Surface | Example public URL | Target consumers |
| --- | --- | --- |
| Web UI | `https://nexus.example.internal/` | Authorized users, administrators |
| Nexus REST API | `https://nexus.example.internal/service/rest/v1/...` | Automation tools, operations; authentication required depending on API |
| Maven group for downloads | `https://nexus.example.internal/repository/maven-public/` | Maven, Gradle, and CI |
| Maven hosted for publishing | `https://nexus.example.internal/repository/maven-releases/` | Release pipelines |
| npm group for installs | `https://nexus.example.internal/repository/npm-group/` | npm clients, runners |
| npm hosted for publishing | `https://nexus.example.internal/repository/npm-hosted/` | Package release pipelines |
| Docker group for pulls | `https://docker-read.example.internal/v2/` | Docker/OCI clients |
| Docker hosted for pushes | `https://docker-push.example.internal/v2/` | Docker/OCI publishers |

The REST API path **is not** where Maven deploys or npm publishes. Likewise, opening the Nexus web page successfully **does not prove** all package endpoints and publish permissions work.

## 3. Default Port 8081 vs. External Ports

### 3.1. Nexus Application Port

In standard **Nexus Repository 3** setups, the web application listens by default on TCP **8081**. This port serves the UI, APIs, and HTTP repository paths supported by Nexus.

In direct host installations, `nexus.properties` resides in the deployment’s data/config area; a common setting is:

~~~properties
application-port=8081
~~~

Configuration location and management vary by version, package, or container model. Do not deduce the running port from defaults if the service was customized. Inspect both actual configuration and active listening ports.

In container deployments, distinguish:

- **Container port:** the port the Nexus process listens on inside the container, typically 8081.
- **Host port:** the port published by the container runtime to the host network, which may be 8081 or another number.
- **Public port:** the port clients actually connect to, commonly 443 behind an HTTPS reverse proxy or ingress.

For example, mapping `127.0.0.1:8081 → container:8081` is reachable only from the host itself; external machines require a suitable network route or reverse proxy. In Kubernetes, **Service port/targetPort** and **Ingress/Gateway** add two more layers to the path.

### 3.2. Why Use HTTPS 443 When Nexus Listens on 8081?

In production operations, a common topology is:

~~~mermaid
flowchart LR
    Dev["Developer / CI / CD"] -->|"HTTPS :443"| LB["DNS + reverse proxy / ingress"]
    LB -->|"Internal HTTP :8081"| NX["Nexus Repository 3"]
    NX --> DB["Metadata / database"]
    NX --> BS["Blob stores"]
    NX -->|"HTTPS outbound"| UP["Upstream registries"]

    DockerC["Docker / OCI client"] -->|"HTTPS :443"| DR["Registry reverse proxy"]
    DR -->|"HTTP :5001 or :5002 (example)"| NX
~~~

The diagram uses **5001/5002 as examples of administrator-created Docker connectors**, not pre-enabled default ports. The proxy may sit on the same host as Nexus or a separate host. If traffic between proxy and Nexus crosses an untrusted network, design TLS encryption for the internal hop as well rather than defaulting to plain HTTP.

This topology provides stable external addresses, centralized TLS certificate management, and lets you change backend ports without forcing every project to modify pipelines.

### 3.3. The UI Port Is Not a Dedicated “Admin Port”

When people say “admin UI port,” remember it is simply the **entry point to the web interface**. Users load the same UI, while visible features vary by account/permissions. HTTP port 8081 **is not inherently admin-only**; without a proxy or separate configuration, Maven/npm clients can also fetch packages via repository paths on that same port.

To restrict administrative access, evaluate network paths, authentication, authorization, and how UI/APIs are exposed externally. Simply changing port 8081 to another number should not be treated as sufficient security.

## 4. Hosted, Proxy, and Group Determine Read and Write URLs

Before compiling endpoints, know **each repository’s type** and **format**:

| Repository type | Function | How should clients use it? |
| --- | --- | --- |
| **Hosted** | Stores internal artifacts released by teams | Publish here; can be read directly if authorized |
| **Proxy** | Caches content from an external upstream | Typically accessed by consumers through a group |
| **Group** | Combines multiple repositories **of the same format** into one read endpoint | Use as unified endpoint to resolve/pull; not a publish target |

Maven example:

~~~text
maven-releases   (hosted) ──┐
maven-snapshots  (hosted) ──┤
maven-central    (proxy)  ──┼──> maven-public (group: READ)
                           │
CI deploy release ─────────> maven-releases (WRITE)
CI deploy snapshot ────────> maven-snapshots (WRITE)
~~~

Both `maven-releases` and `maven-snapshots` are hosted; `maven-public` is a group. A group does not expose a Maven publish API equivalent to hosted. For npm and Docker as well, separate **reading via group** from **writing to hosted**.

Names like `maven-public`, `maven-releases`, and `docker-read` are **naming conventions**. Nexus allows administrators to choose different names; endpoints must use the exact configured **repository name**.

## 5. Designing a Port and Endpoint Mapping Table

Suppose an organization chooses UI URL `https://nexus.example.internal/` and two dedicated Docker hostnames. An initial design table might look like:

| Purpose | Client-facing URL | Target repository | Internal Nexus port |
| --- | --- | --- | --- |
| Access UI | `https://nexus.example.internal/` | Application UI | 8081 |
| Use REST API | `https://nexus.example.internal/service/rest/v1/...` | Application API | 8081 |
| Maven resolve | `https://nexus.example.internal/repository/maven-public/` | maven-public (group) | 8081 |
| Maven release deploy | `https://nexus.example.internal/repository/maven-releases/` | maven-releases (hosted) | 8081 |
| Maven snapshot deploy | `https://nexus.example.internal/repository/maven-snapshots/` | maven-snapshots (hosted) | 8081 |
| npm install | `https://nexus.example.internal/repository/npm-group/` | npm-group (group) | 8081 |
| npm publish | `https://nexus.example.internal/repository/npm-hosted/` | npm-hosted (hosted) | 8081 |
| Docker pull | `https://docker-read.example.internal/` | docker-group | 5002, **example connector** |
| Docker push | `https://docker-push.example.internal/` | docker-hosted | 5001, **example connector** |

Every HTTPS URL in the table uses **public port 443** when the client omits a port. Docker connectors and port numbers must be declared in repository configuration and linked to proxies and firewalls; if undeclared, they **do not exist**.

An endpoint handoff sheet should record at minimum: `environment`, `scheme`, `hostname`, `publicPort`, `path` or `registryHost`, format, repository type, read/write permissions, reverse proxy layer, backend port, owner, and verification method. That spares application teams from guessing URLs from UI screenshots.

## 6. How to Identify Actual Ports and URLs on a System

Do not rely on a single configuration value as the final answer. Verify from **Nexus outward to the client**:

### Step 1: Confirm the Active UI Address

From an admin workstation or authorized browser, open the published service hostname. Record the scheme and port explicitly:

~~~text
http://nexus-lab.internal:8081/
https://nexus.example.internal/
~~~

When accessed via `https://...` without an explicit port, clients default to 443. If the application is served under a custom context path, record that prefix and verify consistency through the proxy. Remaining examples in this lesson assume Nexus is served at root `/`.

### Step 2: Cross-Check Nexus Configuration

In Nexus’s **Repositories** admin screen, inspect the repository list, **format**, **type**, **name**, and corresponding URL/connector. For Maven and npm, verify URLs follow `/repository/<name>/`. For Docker, check whether each repo uses an **HTTP/HTTPS connector** or is exposed via reverse proxy under a specific hostname.

Also verify deployment-level configuration: Nexus application port, host/container port mappings, and proxy/ingress settings. Do not point directly to a Docker connector that has not been opened in the firewall and assume external clients can reach it.

### Step 3: Inspect the Network Layer

Depending on your environment, these read-only status commands help locate actual ports, though they do not replace testing from a client:

~~~bash
# On Linux: check processes listening on TCP.
ss -lnt

# If running in a Docker container: inspect ports published to the host.
docker ps --format "table {{.Names}}\t{{.Ports}}"

# In Kubernetes: check how the Service maps port/targetPort.
kubectl get svc -n <namespace>
kubectl get ingress -n <namespace>
~~~

`<namespace>` is a placeholder to replace with your actual namespace; exact Kubernetes resources vary by environment. Modern Kubernetes clusters may also use Gateway/HTTPRoute instead of Ingress. On Windows or other platforms, use the corresponding listener and service inspection tools.

### Step 4: Test from the Actual User Location

Reach the URL from at least one CI runner and one client workstation sharing the network conditions of intended users. Verify DNS, TCP connectivity, TLS handshake, HTTP response, and repository permissions. Testing only on the Nexus host itself can miss firewall, proxy, SNI, or truststore issues.

### Step 5: Document and Publish the Source of Truth

Record the **public client-facing URLs** as the officially supported configuration, alongside verification date and owner. Backend port 8081 or Docker connector ports are operational details; include them in infrastructure docs only if teams manage them. When changing backend ports, use the reverse proxy to keep public URLs stable wherever possible.

## 7. Maven Endpoints: Mirror for Downloads, Hosted for Releases

### 7.1. Maven URL Forms

Maven uses paths under `/repository/<repository-name>/`. Examples:

~~~text
GET https://nexus.example.internal/repository/maven-public/
PUT https://nexus.example.internal/repository/maven-releases/
PUT https://nexus.example.internal/repository/maven-snapshots/
~~~

`GET`/`PUT` indicate read/write roles, **not direct HTTP calls to the repository root**. Maven constructs file paths from `groupId:artifactId:version`. For:

~~~text
org.apache.commons:commons-lang3:3.14.0
~~~

the corresponding POM path in a Maven repository is:

~~~text
/repository/maven-public/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom
~~~

This path lets you verify cleanly whether a group repository can retrieve a valid artifact; visiting `/repository/maven-public/` and seeing 404/403 is insufficient to conclude all packages in the repo are broken, as root endpoints may not offer directory listings.

### 7.2. Maven Settings: Read URL

Abbreviated example in `settings.xml`:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

`mirrorOf=*` is only appropriate when the Nexus group/proxy covers every repository projects need; for specialized repos or custom routing requirements, adjust mirror patterns and repository configuration. If the group requires authentication, define a `<server>` whose **ID matches the mirror ID**, sourcing secrets from your machine/CI secure store.

### 7.3. Maven POM: Write URL

In the producer’s `pom.xml`:

~~~xml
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
~~~

Maven selects `snapshotRepository` for versions ending in `-SNAPSHOT` and `repository` for releases. Declare server credentials with IDs `nexus-releases` and `nexus-snapshots` in Maven settings / CI secrets. Never store passwords in `pom.xml` or Git repositories.

**Common error:** placing the group URL `maven-public` into `distributionManagement`. Pipelines must deploy to **hosted** because groups are read endpoints, and release/snapshot policies apply to their respective hosted repositories.

## 8. npm Endpoints: Read Registry and Publish Registry

npm also uses Nexus’s standard repository path URLs, speaking the npm Registry protocol rather than Maven:

~~~text
https://nexus.example.internal/repository/npm-group/
https://nexus.example.internal/repository/npm-hosted/
~~~

Example `.npmrc` for dependency resolution:

~~~ini
registry=https://nexus.example.internal/repository/npm-group/
~~~

To publish internal packages, specify the hosted registry and the npm authentication mechanism configured for CI:

~~~bash
npm publish --registry=https://nexus.example.internal/repository/npm-hosted/
~~~

A separate registry can be configured for an internal package scope when separating public and private artifacts. Tokens and credentials must be injected via supported mechanisms such as restricted secret variables/files; never commit real tokens into `.npmrc`.

If `npm install` works while `npm publish` fails, check the **hosted** URL, publish permissions, and auth setup; the two commands target different repositories.

## 9. Docker Registry: Connector Ports and `/v2/` Paths

### 9.1. Why Does Docker Differ from Maven/npm?

Docker clients expect a registry reference of the form:

~~~text
docker-push.example.internal/team/billing-api:1.2.3
~~~

The client contacts the registry API at:

~~~text
https://docker-push.example.internal/v2/
~~~

Docker does not accept a Maven-style URL such as:

~~~text
https://nexus.example.internal/repository/docker-hosted/
~~~

as a standard registry name in `docker login`, `docker push`, or `docker pull`. That is a very common cause of “the web UI works, yet Docker throws errors.”

### 9.2. Two Ways to Expose Docker Repositories

**Option A — Dedicated Docker connector:** on each Docker repository, enable an HTTP or HTTPS connector with non-overlapping ports—such as `5001` for `docker-hosted` and `5002` for `docker-group`. Proper network paths and container/host port mappings must exist. When clients connect directly via published port, the URL may be `registry.internal:5001`.

**Option B — Hostname-based reverse proxy:** clients use `docker-push.example.internal:443` and `docker-read.example.internal:443`; the reverse proxy routes each hostname to the right Docker connector or backend endpoint supported by your Nexus version. Example:

~~~text
Client                                       Nexus Backend (illustrative)
docker-push.example.internal:443  -------->  docker-hosted  connector :5001
docker-read.example.internal:443  -------->  docker-group   connector :5002
nexus.example.internal:443        -------->  web UI / Maven / npm :8081
~~~

Ports 5001/5002 here are administrator choices. Without configuring ports, Nexus will not automatically listen on those numbers. In containers, if the connector listens on `5001` without publishing the port or routing through a proxy, external clients cannot connect.

A Docker group is typically used to **pull** images from hosted/proxy; pipelines **push** to Docker hosted. With multiple Docker repositories or environments, separating hostnames/connectors helps prevent confusion between permission groups and routing.

### 9.3. Docker Login, Push, Pull

Assuming `docker-push.example.internal` has valid TLS and routes to Docker hosted:

~~~bash
docker login docker-push.example.internal
docker tag billing-api:1.2.3 docker-push.example.internal/team/billing-api:1.2.3
docker push docker-push.example.internal/team/billing-api:1.2.3
~~~

Consumer hosts can pull via the Docker group exposed on another hostname, provided the group includes hosted and the account has read permission:

~~~bash
docker login docker-read.example.internal
docker pull docker-read.example.internal/team/billing-api:1.2.3
~~~

Docker registries commonly use a **Bearer token challenge** when authentication is required. Nexus needs an appropriate realm enabled, such as the **Docker Bearer Token Realm** per your release’s documentation. When calling `GET /v2/`, a **401 response with `WWW-Authenticate`** can be a normal authentication handshake rather than a misconfiguration. Running `docker login` and actual pull/push operations tests the full authentication cycle.

### 9.4. HTTPS, Certificates, and Reverse Proxy

Docker clients are particularly strict about hostnames, schemes, and TLS certificates. Ensure certificates cover the registry name and clients trust the CA chain. The reverse proxy must forward `Host`, scheme/forwarded headers properly, allow large request bodies, and use adequate timeouts for layer uploads. Adjust proxy upload size limits for large images; inspect both proxy and Nexus logs when failures occur.

In production, prefer HTTPS rather than forcing every client to configure `insecure-registries`. Do not weaken security settings across all developer machines and runners just to bypass certificate issues fixable on the server.

## 10. One Connectivity Diagram Covering All Three Ecosystems

~~~mermaid
flowchart TB
  subgraph C["Clients"]
    Browser["Browser / Admin"]
    Maven["Maven / Gradle"]
    Npm["npm"]
    Dock["Docker / OCI"]
    Pipe["CI publisher"]
  end

  subgraph Edge["Public HTTPS entrypoints"]
    Main["nexus.example.internal:443"]
    Read["docker-read.example.internal:443"]
    Push["docker-push.example.internal:443"]
  end

  subgraph NX["Nexus Repository 3"]
    Web["Nexus application :8081"]
    MR["maven-public / releases / snapshots"]
    NR["npm-group / npm-hosted"]
    DG["Docker group connector :5002"]
    DH["Docker hosted connector :5001"]
  end

  Browser --> Main
  Maven --> Main
  Npm --> Main
  Pipe --> Main
  Dock --> Read
  Pipe --> Push

  Main --> Web
  Web --> MR
  Web --> NR
  Read --> DG
  Push --> DH
~~~

This diagram emphasizes that **external hostnames and ports** form the user communication contract; **backend ports and repository types** are internal architectural decisions. When changing proxies or Nexus packaging, keep the external contract as stable as possible.

## 11. Testing Endpoints Layer by Layer

Replace hostnames with real addresses and run tests from the actual consumer/CI network. Never embed real credentials in commands that may be saved in shell history or CI logs.

### 11.1. Testing DNS, HTTPS, and UI

~~~bash
curl -I https://nexus.example.internal/
~~~

HTTP `200`, `301`, or `302` indicates the server is responding; inspect redirect targets, HTTPS scheme, and certificates. HTTP `401/403` may come from authentication/ACL layers; verify with an authorized account rather than concluding Nexus is down. DNS errors, TCP timeouts, or TLS handshake failures are not Maven coordinate errors.

### 11.2. Testing Maven Using an Existing File

~~~bash
curl -I "https://nexus.example.internal/repository/maven-public/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom"
~~~

If the group includes a working Maven Central proxy with read access allowed, you typically receive `200`. If a private repo enforces authentication, `401` alone does not prove it is broken; repeat using your environment’s secure auth mechanism. `404` requires checking path, name, version, group members, and proxy upstream connectivity. For Maven clients, the final confirmation test is a project **building successfully** with the provided settings.

### 11.3. Testing the npm Registry

~~~bash
npm ping --registry=https://nexus.example.internal/repository/npm-group/
~~~

Depending on policy and version, this check may require credentials; a realistic test should use `npm view <package>@<version>` or `npm install` on a package known to exist. When testing publish, use the hosted endpoint and publisher account; a successful `npm ping` **does not prove publish permission**.

### 11.4. Testing Docker V2

~~~bash
curl -i https://docker-read.example.internal/v2/
~~~

Outcomes to distinguish:

| Response | Possible meaning | Next step |
| --- | --- | --- |
| `200 OK` | V2 endpoint responded without requiring a challenge at this step | Test pulling a real image |
| `401 Unauthorized` + `WWW-Authenticate` | Registry requires authentication flow | Run `docker login`/pull with appropriate permissions |
| `404 Not Found` | Proxy points to wrong upstream/path or has not reached Docker registry | Check hostname routing, connector, and `/v2/` URL |
| `502/504` | Gateway cannot reach backend or timed out | Check proxy logs, backend listeners, timeouts |
| TLS/certificate error | Invalid hostname/CA/certificate | Fix certificate, trust chain, or SNI |

If a request to `/v2/` returns Nexus UI HTML instead, the Docker hostname is likely being routed to the web/UI endpoint rather than the Docker connector.

### 11.5. Testing Publish Separately from Download

An acceptance test checklist should cover at least four paths:

1. **Maven read** from group: Maven resolves artifacts.
2. **Maven write** to hosted: CI publishes releases/snapshots to the right place.
3. **npm install/publish**: read via group, write to hosted.
4. **Docker pull/push**: pull images via group endpoint, push images to hosted endpoint.

Also test a **read-only** account to confirm it cannot write, and verify publisher accounts lack write access to unintended repositories. Being able to open a hostname only confirms network connectivity, not permissions or protocol compliance.

## 12. Root-Cause Error Analysis

| Symptom | Initial assessment | Priority checks |
| --- | --- | --- |
| UI works on `:8081`, yet HTTPS URL fails to open | Reverse proxy/ingress, DNS, firewall, or TLS | Client → proxy → backend:8081 |
| UI opens, Maven returns `404` | Wrong repository path, group name, version, or missing group member | Real URL in Nexus and path to a known POM |
| Maven downloads work, yet deploy returns `400/405/409` | Pointing at a group or rejected by hosted policy | `distributionManagement`, version policy, redeploy policy |
| `npm install` works, yet `npm publish` is rejected | Publishing to group or missing permission | Hosted registry, token, upload privileges |
| Docker `/v2/` returns HTML/404 | Request hits UI or routes to wrong connector | DNS/hostname, proxy rules, Docker connector |
| Docker `/v2/` returns `401` | May be a normal auth challenge | `WWW-Authenticate`, Docker realm, `docker login` |
| Docker push hits `413` or timeout | Body size limit, proxy timeout, or resource exhaustion | Proxy error/access logs, Nexus logs, disk capacity |
| Docker push succeeds, yet pull from read hostname fails | Docker group lacks hosted member, missing read permission, or bad routing | Members, read endpoint, image path/tag |
| CI receives `403` | Account lacks required privileges | Role/privilege on the exact repo; do not casually elevate to admin |
| Public URL redirects to `http://...:8081` | Scheme/Host/base URL/forwarded headers misconfigured inconsistently | Reverse proxy forwarding and Nexus URL settings |
| Container exposed port, yet remote hosts time out | Port bound to loopback, firewall, or wrong network path | Host bind address, port mapping, ACL, load balancer |

When errors occur, record **client**, timestamp, hostname, public port, HTTP status, repository format/type, artifact or image name, and authentication mechanism. Before sharing logs, strip tokens, cookies, and `Authorization` headers. Separating DNS/TCP/TLS, HTTP routing, repository policy, and RBAC avoids blind configuration changes.

## 13. Security and Long-Term Maintainability

A shared Nexus service must distinguish **entry path** from **permitted actions**:

- **TLS:** prefer `https://` for UI, Maven, npm, and Docker; verify certificates from real runners.
- **Least privilege:** consumers read-only, CI publishers write-only to assigned hosted repos, separate admin accounts.
- **Do not expose internal ports unnecessarily:** e.g., route users via proxy 443 and restrict direct access to port 8081 and connectors per network design.
- **Access logs:** capture enough info to trace which request hit which URL without logging secrets.
- **Limits and timeouts:** size appropriately for Maven/npm/Docker uploads and CI concurrency.
- **Endpoint monitoring:** web UI health does not guarantee Docker push / Maven deploy health; run smoke tests for critical protocols.
- **Change management:** changing hostnames, ports, group members, or connectors can break builds; document owners and test clients before and after changes.
- **Backup and restore:** when migrating hosts, restore metadata, blob stores, and network/endpoint configurations per deployment architecture; keep client-facing URLs stable if possible.

Verify supported features for your **Nexus version and edition**, particularly regarding Docker connectors, realms, auth methods, and advanced admin capabilities. This guide focuses on endpoint identification methodology; it does not assert the live state or configuration of any particular Nexus host.

## 14. Practice Scenario: Publishing an Endpoint Table for Three Teams

**Context:** an organization runs an internal Nexus Repository. The Java team uses Maven, the frontend team uses npm, and the backend team deploys Docker images. Nexus listens on web port 8081; infrastructure plans to expose HTTPS 443 externally. Administrators configured Maven releases/snapshots/group, npm hosted/group, and Docker hosted/group.

**Requirement:** build a handoff-ready endpoint table for each team containing these exact columns:

| Column to fill | Content |
| --- | --- |
| Client/purpose | Browser admin, Maven read/deploy, npm install/publish, Docker pull/push |
| Host + public port | Domain name and port the client actually connects to |
| Protocol/path | `/repository/<name>/` or Docker `/v2/` |
| Repository | Name, format, and hosted/proxy/group |
| Backend | App port 8081 or Docker connector, relevant service/ingress |
| Permissions | Anonymous read, read user, publisher, admin, or actual mechanism |
| Verification test | Command/path and expected HTTP response or build outcome |
| Owner | Team responsible for endpoint changes |

**Reference design solution:**

~~~text
Browser      https://nexus.example.internal/                              -> UI :8081
Maven read   https://nexus.example.internal/repository/maven-public/       -> group :8081
Maven write  https://nexus.example.internal/repository/maven-releases/     -> hosted :8081
npm read     https://nexus.example.internal/repository/npm-group/          -> group :8081
npm write    https://nexus.example.internal/repository/npm-hosted/         -> hosted :8081
Docker pull  docker-read.example.internal                                  -> group connector :5002
Docker push  docker-push.example.internal                                  -> hosted connector :5001
~~~

Add `maven-snapshots` for snapshot producers. Both Docker hosts in the example are accessed publicly over **HTTPS 443**, while 5001/5002 are backend ports **chosen and configured by the administrator**.

**Verification:** from a CI runner, test resolving a Maven POM, installing a known npm package, running Docker login/pull on a known image, then publishing test packages/images to the right hosted repos with dedicated accounts. Record responses and outcomes in a controlled manner; delete test artifacts only under approved repository management policies.

### Self-Assessment Questions

1. If the Nexus process listens on 8081 yet users visit `https://nexus.example.internal/`, which TCP port does the client connect to?
2. Why does a Maven group repository have URL `/repository/maven-public/` yet should not be the target of `mvn deploy`?
3. Why can you not place `/repository/docker-hosted/` directly into a Docker image name when running `push`?
4. Does HTTP `401` on `GET /v2/` always prove the Docker registry is broken? What else must be checked?
5. An npm client installs packages fine yet fails to publish: in what order would you check endpoint, permissions, and tokens?
6. When changing Nexus’s backend port, how can you avoid making dozens of team pipelines update their URLs?

**Lesson completion criteria:** learners can map **public URL → network layer → Nexus application/connector → exact repository**, maintain separate read/write tests for Maven, npm, and Docker, and distinguish port errors from protocol endpoint or permission errors.
