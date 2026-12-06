# Checking Wrong Endpoints or Hosted, Proxy, and Group Mix-Ups

When Maven fails to download dependencies, npm reports a package not found, or Docker cannot pull/push an image, a common cause is that the client is calling the wrong endpoint or using the wrong repository type. A URL may look valid yet still be inappropriate for the operation: a hosted endpoint receives internal artifacts, a proxy accesses external sources through Nexus, and a group provides a single shared address for reading from multiple member repositories.

In the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS** module, choosing the right endpoint is part of artifact management and distribution. You must simultaneously identify three factors: what operation the client is performing, what type the target repository is, and the actual URL the tool is using.

## 1. Distinguish Hosted, Proxy, and Group

| Repository Type | Role | Appropriate Client Operations | What to Check |
|---|---|---|---|
| **Hosted** | Stores artifacts created or managed directly by the organization. | Read internal artifacts; publish or deploy artifacts when policy permits. | Format, version policy, deployment policy, and write permissions. |
| **Proxy** | Represents a remote source and caches content fetched from it. | Read packages or images through Nexus. | Remote Storage URL, remote connectivity status, cache, and read permissions. |
| **Group** | Aggregates multiple compatible repositories under one endpoint for unified client lookup. | Read artifacts from member repositories. | Member list, member order, format, and read permissions. |

For example, with Maven, a setup might have **maven-releases** and **maven-snapshots** as hosted repositories, **maven-central** as a proxy, and **maven-public** as a group containing the repositories needed to resolve dependencies. Actual names depend on your Nexus configuration; do not infer a repository's type from its name alone.

A useful operational rule of thumb:

- **Reading dependencies or packages:** typically use a group endpoint so clients have one stable address covering both internal artifacts and external sources.
- **Pushing internal artifacts:** use the hosted endpoint matching the artifact type and release policy.
- **Accessing external sources through Nexus:** the client points to a proxy or a group containing that proxy. Nexus is the component connecting to remote storage.

Groups simplify artifact reads, but they are not the default deploy target. Proxies are also not where you publish project artifacts. If a write command is pointing to a group or proxy, recheck the hosted repository designated for writes.

## 2. Confirm the Right Endpoint Before Editing Configuration

For Maven and npm, a Nexus Repository 3 repository endpoint usually looks like:

~~~text
https://nexus.example.com/repository/<repository-name>/
~~~

Where:

- **https** is the protocol clients must use.
- **nexus.example.com** is a hostname clients can resolve and reach.
- **repository-name** must match the exact repository name configured in Nexus.
- Port and context path, if used in your environment, must match the reverse proxy or Nexus configuration.

Do not invent names like **maven-group**, **npm-public**, or **docker-hosted** and assume those repositories exist. Open the Nexus admin UI, go to the Repositories list, and verify the repository's exact name, format, type, and status. Then compare against the URL configured in the client tool.

Docker Registry routes differently. For Docker, the endpoint is usually bound to a connector port or hostname exposed by Nexus or a reverse proxy. Clients call the registry at the hostname root and hit the API at **/v2/**; do not append **/repository/<repository-name>/** as with Maven or npm.

For example, if a Docker hosted repository is bound to a connector on port **18443**, an image can be referenced as:

~~~text
docker.example.com:18443/team/service:1.2.0
~~~

If using a dedicated hostname behind a reverse proxy, such as **docker.example.com**, the client endpoint still starts at that hostname. Mapping the hostname or port to a specific Docker repository is configured on Nexus or the reverse proxy. Verify the repository's exact connector port before changing **docker login**, **pull**, or **push** commands.

When a reverse proxy is in front, verify that it forwards the correct hostname, scheme, port, and path to Nexus. Misconfiguration can cause redirects to an internal hostname, downgrade HTTPS to HTTP, drop the context path, or prevent Docker from reaching the authentication endpoint. For Docker, prefer a dedicated hostname or connector for the registry; path-prefix proxy rules require careful handling of the **/v2/** API and auth flow.

## 3. Endpoint Isolation Workflow

Follow this order to avoid changing multiple configurations at once.

### Step 1: Identify the Operation and Actual URL Called by the Client

Record the tool, operation, repository URL, and full error message. Clearly distinguish:

- Whether Maven is resolving dependencies or running **deploy**.
- Whether npm is installing packages or running **publish**.
- Whether Docker is running **pull** or **push**, along with the registry hostname and port.

Inspect the tool's effective configuration. For example, npm can take its registry from CLI flags, project config, user config, or defaults. Maven can be affected by **settings.xml**, **pom.xml**, and mirrors. Docker uses the registry specified in the image name and daemon configuration. Do not inspect just one config file if the tool has higher-precedence configuration sources.

### Step 2: Check Connectivity, TLS, and Redirects

You can use curl to observe connectivity and HTTP responses:

~~~bash
curl -v "https://nexus.example.com/repository/maven-public/"
~~~

This checks DNS, TCP connection, TLS, redirects, and the endpoint response. If authentication is needed, test with an authorized account and avoid recording passwords or tokens in docs, shared logs, or shell history.

For Docker Registry:

~~~bash
curl -i "https://docker.example.com/v2/"
~~~

A **401 Unauthorized** response with a **WWW-Authenticate** header when probing **/v2/** can be normal Docker Registry behavior: the registry is challenging the client to perform the next authentication step. Inspect the hostname in the challenge, the auth realm, and reachability of the indicated URL. Do not conclude the endpoint is wrong based solely on this **401**.

If the response includes a redirect, check the target URL. Clients need the external hostname, scheme, and path published by Nexus. Redirects to an internal address or unresolvable hostname usually indicate misconfigured reverse proxy or base URL settings.

### Step 3: Cross-Check the Endpoint Against the Nexus Repository

In the Nexus Repositories list, verify:

1. The repository exists and is online/active.
2. The format is Maven, npm, Docker, or the format matching the client.
3. The repository type is hosted, proxy, or group as appropriate for the operation.
4. The repository name matches the URL the client is calling.
5. If it is a group, all required member repositories are included and ordered properly.
6. If it is a proxy, the Remote Storage URL points to the intended source and Nexus can connect to it.
7. If it is Docker, the connector port or hostname is assigned to the right Docker repository.

If a group repository does not return an artifact, inspect both the group and its member repositories. A missing package can occur because the proxy cannot reach upstream, the group does not include that repository, or the artifact does not exist at the configured source.

### Step 4: Check Permissions and Policies

After confirming the URL and repository type, check the account's permissions. Read/browse permissions and add/update permissions may be granted per repository. A user who can read a group does not necessarily have permission to deploy to a hosted repository.

For hosted repositories, also check version policy (release, snapshot, or mixed) and deployment policy. For instance, a repository may reject overwriting an existing release even when the endpoint is completely correct. For proxies, check remote status and cache policies. For groups, verify read permissions on the group endpoint and member repositories per security policy.

### Step 5: Retry One Exact Operation

After fixing the URL or permissions, rerun the exact original operation and save the outcome. If the error occurs during deploy, try reading a known artifact from the group endpoint to separate write errors from general connectivity failures. If the error occurs during read, inspect member repositories and remote storage to determine whether the issue lies in the group, the proxy, or the external source.

## 4. Reading HTTP Codes to Guide Investigation

| Code or Symptom | Common Causes | What to Check |
|---|---|---|
| **200** | The endpoint responded successfully to the current request. | Confirm the returned content matches the right format and repository; **200** on a root page does not prove a publish operation will succeed. |
| **301** or **302** | HTTP/HTTPS, hostname, context path, or reverse proxy redirect. | Follow the target URL; fix the client endpoint or URL configuration in front of Nexus. |
| **400** | Request incompatible with the endpoint, protocol, or connector configuration. | Verify format, path, scheme, and connector port; for Docker, check whether requests reach the Registry API. |
| **401** | Missing or invalid credentials. | Check account, token, how the client sends credentials, and challenge headers. Note that Docker **/v2/** can return **401** as a normal challenge step. |
| **403** | Account was recognized but lacks permission for the operation, or a policy blocks it. | Check read/write privileges, content selectors, repository permissions, and deployment policy. |
| **404** | Wrong hostname/path/repository name, missing artifact, or content absent from member sources. | Confirm repository exists, format matches, group membership, artifact coordinates, and proxy status. |
| **405** | HTTP method not supported by the endpoint or client sent an inappropriate request type. | Check read/write operation and repository type; especially avoid targeting a group/proxy for deploy. |
| **407** | Intermediate network proxy requires authentication. | Check outbound proxy settings on the client machine or Nexus server, depending on where the request originates. |
| **502** or **503** | Reverse proxy, Nexus, or upstream unavailable; proxy repository may fail to connect to remote storage. | Identify which layer returned the error, check Nexus/reverse proxy logs, and test connectivity from Nexus to remote storage. |

HTTP codes are only initial indicators. The same code can originate at multiple layers, so always correlate the response code with the final URL, headers, client logs, and repository state in Nexus.

## 5. Tool-by-Tool Verification

### Maven: Use Group for Downloads and Hosted for Deploy

A common setup uses the **maven-public** group to download dependencies, while two separate hosted repositories receive releases and snapshots. Names in these examples are illustrative; substitute your actual repository names.

In **settings.xml**, a mirror can route dependency download requests to the group:

~~~xml
<settings>
  <mirrors>
    <mirror>
      <id>nexus-maven-group</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.com/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

In **pom.xml**, the deploy target configuration uses hosted repositories:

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

If Maven cannot download dependencies, check the mirror URL and group repository. If **mvn deploy** is rejected, check the URL in **distributionManagement**, matching server ID in **settings.xml**, write permissions, and hosted repository deployment policy. Inspect **mvn -X** logs to find the repository URL Maven actually used, mirror resolution lines, and upload destination.

Do not change the deploy URL to a group just to share one dependency-download URL. These two flows serve different purposes and usually require separate endpoints.

### npm: Use Group for Install and Hosted for Publish

Set the package read registry in npm configuration:

~~~ini
registry=https://nexus.example.com/repository/npm-group/
~~~

For scoped packages, you can configure a dedicated registry:

~~~ini
@company:registry=https://nexus.example.com/repository/npm-group/
~~~

Verify the effective registry and reachability:

~~~bash
npm config get registry
npm ping --registry=https://nexus.example.com/repository/npm-group/
npm view lodash version --registry=https://nexus.example.com/repository/npm-group/
~~~

When publishing internal packages, explicitly specify the hosted repository:

~~~bash
npm publish --registry=https://nexus.example.com/repository/npm-hosted/
~~~

If **npm install** returns **404**, verify the registry points to a group containing the required npm proxy and npm hosted repositories. If **npm publish** is rejected, confirm the command targets npm hosted, the account is logged into the right registry, and it has publish permissions. Inspect **.npmrc** at project and user levels to catch stale settings overriding the intended registry.

### Docker: Check Connector and Registry API

For Docker, the registry name in the image must include the hostname and port published by Nexus:

~~~bash
docker login docker.example.com:18443
docker pull docker.example.com:18443/team/service:1.2.0
docker push docker.example.com:18443/team/service:1.2.0
~~~

In this example, port **18443** must be configured as the connector for the corresponding Docker repository. If pulling from multiple sources, configure a Docker group with its own connector; when pushing internal images, use the Docker hosted connector.

Points to cross-check:

- The hostname and port in **docker login** must match the hostname and port in the image name.
- The TLS certificate must be valid for the external hostname used by the Docker client.
- Requests to **/v2/** must be routed to the Docker Registry API of the right repository.
- If using a reverse proxy, auth headers and challenges must advertise a reachable external URL.
- Image path, namespace, and tag must be exact; **manifest unknown** usually indicates the requested image or tag does not exist in that registry.

The message **server gave HTTP response to HTTPS client** typically indicates the client is using HTTPS while the connector is exposed over HTTP, or TLS termination/reverse proxy is misconfigured. Prefer proper HTTPS configuration on the registry-facing layer. Only configure insecure registries in controlled test environments and in accordance with organizational security policy.

## 6. Common Scenarios

**Scenario A — Maven downloads dependencies but deploy fails.**  
Maven uses a group to download dependencies, yet **distributionManagement** also points to the group. Check the upload log and change the deploy target to the appropriate hosted release or snapshot repository. Then verify server ID, write permissions, and deployment policy.

**Scenario B — npm installs internal packages but cannot find public npm packages.**  
The client may be pointing directly to a hosted repository or a group that does not include the npm proxy. Check the effective registry, open the group configuration, and inspect the proxy member and Remote Storage URL. Test connectivity from the Nexus server to upstream if the proxy cannot fetch metadata.

**Scenario C — Docker login succeeds but image pull fails.**  
A successful login only verifies part of the authentication flow. Check image reference, hostname/port, namespace, image name, and tag. If the endpoint is a Docker group, confirm the group contains the repository holding the image; if using hosted, confirm the image was pushed to the right repository.

**Scenario D — Docker returns 401 when probing /v2/.**  
Inspect the **WWW-Authenticate** header. If the challenge points to a realm with an internal hostname, wrong scheme, or unreachable URL from the client, fix the reverse proxy configuration and Nexus public URL. Then retry **docker login** and pull.

## 7. Checklist Before Concluding It Is a Nexus Bug

- [ ] Confirmed whether the client is reading or writing artifacts.
- [ ] Obtained the effective URL from logs or actual client configuration.
- [ ] Hostname, port, scheme, context path, and repository name are all accurate.
- [ ] Repository exists, has the right format, and is the right hosted/proxy/group type.
- [ ] Read flows use an appropriate group or proxy; write flows use hosted.
- [ ] Group has all required members; proxy has a valid Remote Storage URL and upstream connectivity.
- [ ] Docker connector and **/v2/** path are forwarded properly.
- [ ] Account has required permissions and the operation complies with deployment policy.
- [ ] Redirects, TLS certificates, and auth headers do not expose internal hostnames or wrong URLs.
- [ ] Retried the exact operation and recorded the updated URL and response.

To reduce recurring errors, maintain an official endpoint catalog by format and purpose: group endpoints for reads, hosted endpoints for publish/deploy, and Docker endpoints paired with connector hostnames/ports. Whenever renaming a repository, connector, or reverse proxy rule, update client configs and CI/CD documentation together. This practice makes it fast to distinguish endpoint misconfiguration from permission, storage policy, or upstream connectivity incidents.
