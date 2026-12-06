# Diagnosing Container Push or Pull Targeting the Wrong Endpoint

When Docker or Podman fails to push or pull an image through Sonatype Nexus Repository, the cause often lies in the registry address used by the client, the repository's Docker routing mode, reverse proxy settings, or mixing up hosted, proxy, and group repositories. A hostname that opens the Nexus web UI is not necessarily a Docker endpoint; port `8081` serving the UI and management API is not automatically the registry port either.

This lesson guides you through tracing requests from `docker login`, `docker pull`, or `docker push` to the right Docker repository. You will identify the routing mode, verify DNS/TLS/port and `/v2/`, confirm hosted/proxy/group roles, and analyze symptoms such as `unauthorized`, `manifest unknown`, `connection refused`, wrong redirects, or stalled layer uploads. Examples use the placeholder domain `nexus.example.com`; substitute your environment's actual hostname and repositories.

## 1. Understand the Path of a Docker Request

The Docker Registry API uses the root endpoint `/v2/`. Clients send requests to the registry hostname and port; Nexus or a reverse proxy must route those requests to the intended Docker repository. The image reference additionally carries namespace, image name, and tag/digest.

```mermaid
flowchart TD
    C[Docker or Podman client] --> DNS[DNS resolves hostname]
    DNS --> TLS[TLS and registry port]
    TLS --> RP[Reverse proxy / connector]
    RP --> ROUTE[Docker routing mode]
    ROUTE --> REPO[Hosted, proxy, or group repository]
    REPO --> AUTH[Bearer token and repository permissions]
    AUTH --> API[Docker Registry API /v2/]
    API --> BLOB[Manifests and image layers]
```

There are three parts of an image reference to read separately:

- **Registry endpoint:** hostname and optional port, e.g., `nexus.example.com:18444`.
- **Repository path and image path:** depending on routing mode, the repository name may appear in the path; followed by namespace and image name.
- **Tag or digest:** e.g., `:1.4.2` or `@sha256:...`; defaults to `latest` if omitted.

If the registry hostname is missing at the start of an image reference, Docker typically interprets the image as belonging to Docker Hub. For example, `team/api:1.4` does not mean `nexus.example.com/team/api:1.4`; the client may be contacting `docker.io`.

## 2. Distinguish Hosted, Proxy, and Group Before Choosing an Endpoint

| Repository Type | Purpose | Typical Flow |
|---|---|---|
| Docker hosted | Stores images built and published by the organization | `docker push`; may also `docker pull` directly |
| Docker proxy | Caches images from upstream registries such as Docker Hub or other registries | `docker pull`; never push directly to a proxy repository |
| Docker group | Aggregates hosted/proxy members under one endpoint for client pulls | `docker pull`; Nexus Repository Pro can configure deployment to group for publishing via a group |

In a standard setup, pipelines push to a hosted repository while build/runtime hosts pull via a group repository to access both internal and upstream images. Never use a proxy endpoint as a push target. Nexus Repository Pro includes Deployment to Group Repositories for Docker and npm: when configured on a group, one hosted member is designated to receive published content. Use group-push flows only when that entitlement and configuration actually exist in your system.

Example topology:

```mermaid
flowchart LR
    CI[Build pipeline] -->|push| H[ docker-hosted ]
    R[Runtime / Kubernetes] -->|pull| G[ docker-group ]
    G --> H
    G --> P[ docker-proxy ]
    P --> U[Upstream registry]
```

Before changing DNS or permissions, confirm whether the target repository is `docker-hosted`, `docker-proxy`, or `docker-group`, and whether the request is intended to push or pull. Many "wrong endpoint" bugs are actually clients using the right hostname with the wrong repository type.

## 3. Four Ways to Route Docker in Nexus

Nexus Repository supports the following ways to expose Docker repositories. The names and URLs clients use depend on the routing mode enabled in repository settings.

| Routing Mode | Example Image Reference | How Nexus Selects the Repository |
|---|---|---|
| Path-based routing | `nexus.example.com/docker-group/library/alpine:3.20` | Repository name sits right after the hostname in the path |
| Port connector | `nexus.example.com:18443/library/alpine:3.20` | Port assigned to the Docker repository/group |
| Subdomain connector | `docker-group.nexus.example.com/library/alpine:3.20` | Subdomain mapped to the repository |
| Reverse proxy mapping | `docker.example.com/library/alpine:3.20` | Reverse proxy maps a port or hostname to the repository's base path |

### 3.1. Path-Based Routing

Path-based routing was introduced in Nexus Repository 3.83.0 and is Sonatype's preferred method. The repository name is placed in the image path. Example:

```bash
docker login nexus.example.com
docker pull nexus.example.com/docker-group/library/alpine:3.20
docker tag my-api:1.4.2 nexus.example.com/docker-hosted/payments/my-api:1.4.2
docker push nexus.example.com/docker-hosted/payments/my-api:1.4.2
```

In Docker client URLs, omit `/repository/`. For example, `nexus.example.com/docker-hosted/...` is path-based syntax; `nexus.example.com/repository/docker-hosted/...` is the standard repository context path and can break Docker authentication/routing. When Nexus proxies another Nexus, the Remote Storage URL field still requires the full standard repository URL including `/repository/{repository_name}/`.

Path-based routing is enabled per Docker repository when creating or editing its configuration. Verify each repository/group called by clients has the right routing mode selected. Nexus Repository Cloud supports only path-based routing; port connectors and subdomain connectors are not supported on Cloud.

### 3.2. Port Connector

With port connectors, each Docker repository or group gets its own HTTP/HTTPS port configured in Nexus. Example:

```bash
docker login nexus.example.com:18444
docker push nexus.example.com:18444/payments/my-api:1.4.2

docker login nexus.example.com:18443
docker pull nexus.example.com:18443/library/alpine:3.20
```

In this example, `18444` is the hosted repository connector and `18443` is the group repository connector. Use the exact port saved in Nexus configuration; the default UI port `8081` does not substitute for a connector. Ports must be opened in firewalls, published from containers/VMs, and routed properly by load balancers or NAT.

Port connectors are a legacy method. Sonatype recommends limiting instances to fewer than 20 connectors because each connector consumes resources to listen on a port. Starting in Nexus Repository 3.94.0, the UI can suggest an available port at check time; suggesting a port does not automatically configure firewalls, reverse proxies, load balancers, or Kubernetes Services.

### 3.3. Subdomain Connector

Subdomain connectors assign a dedicated subdomain to each Docker repository, for example:

```bash
docker login docker-hosted.nexus.example.com
docker push docker-hosted.nexus.example.com/payments/my-api:1.4.2

docker login docker-group.nexus.example.com
docker pull docker-group.nexus.example.com/library/alpine:3.20
```

DNS must resolve the subdomains to Nexus or the appropriate reverse proxy, and TLS certificates must be valid for those hostnames. In the Docker repository config, enable Allow Subdomain Routing and enter only the subdomain label, not the full FQDN. Subdomain connectors require an appropriate Nexus Repository entitlement and are unavailable in Nexus Repository Cloud.

### 3.4. Reverse Proxy Port or Hostname Remapping

A reverse proxy can map a port or hostname to a repository base path on Nexus. Example:

```text
https://nexus.example.com:8086
    -> http://nexus.example.com:8081/repository/docker-hosted-project

https://project-push.example.com
    -> http://nexus.example.com:8081/repository/docker-hosted-project
```

In this model, clients use the proxy-exposed hostname/port, and the reverse proxy internally prepends the base path. The repository does not need its own connector/subdomain configured for that remapping. This is reverse proxy configuration, not Nexus path-based routing.

The reverse proxy must forward all registry API requests, preserve methods/bodies and required headers, and never redirect `/v2/` to a web UI or HTML login page. For large layer uploads, check request buffering, timeouts, and body size limits. Forwarded host/proto/port must reflect the external URL so URLs returned in responses do not point to internal hostnames or schemes.

### Choose One Consistent Routing Mode

Sonatype explicitly states that only one routing method should be used at a time; do not mix routing styles in the same configuration scheme. When migrating from port/subdomain to path-based routing, create new repositories/groups using the same routing mode so clients can migrate gradually, or plan a controlled cutover. Never switch routing modes while pipelines and runtimes are still using old URLs.

## 4. `docker login` Must Target the Registry Root

For a port connector:

```bash
docker login nexus.example.com:18444
```

For a subdomain connector:

```bash
docker login docker-hosted.nexus.example.com
```

For path-based routing, log in to the root hostname:

```bash
docker login nexus.example.com
```

Never append a context path such as `nexus.example.com/repository/docker-hosted` to `docker login`. The Docker Registry API calls `/v2/` at the registry root; an invalid context path can route authentication requests to the wrong endpoint. Docker stores credentials in `~/.docker/config.json` and requires logging into each distinct repository/group endpoint when using separate ports or subdomains.

Nexus must have **Docker Bearer Token Realm** enabled under Settings → Realms for Docker Engine, Docker Desktop, or Podman to access Docker repositories. This realm is also required for anonymous pulls. If allowing anonymous pulls, verify both global anonymous access settings, per-repository/group settings, and corresponding `nx-view`/`read` permissions. Never enable global anonymous access merely to bypass pipeline authentication failures.

## 5. Client-to-Nexus Diagnostic Workflow

### Step 1: Record the Full Image Reference

Before changing settings, record verbatim:

- The exact `docker login`, `docker pull`, or `docker push` command run.
- Registry hostname, port, repository path, namespace, image name, and tag or digest.
- Docker Engine/CLI or Podman version and execution environment (dev workstation, CI runner, Kubernetes node).
- Timestamp, HTTP status/error message, and log snippet with credentials redacted.
- Intended target repository in Nexus and current routing mode.

For example, `docker push payments/api:1.4` may be pushing to Docker Hub because no registry hostname is present. The image reference must specify the registry:

```bash
docker tag payments/api:1.4 nexus.example.com:18444/payments/api:1.4
docker push nexus.example.com:18444/payments/api:1.4
```

### Step 2: Check DNS, Port, and TLS

From the exact host running the Docker daemon or CI runner, verify the hostname resolves to the expected IP and the port is reachable. On Linux, use `getent hosts`, `nslookup`, `nc -vz`, or `openssl s_client`; on Windows, use `Resolve-DnsName` and `Test-NetConnection`.

```powershell
Resolve-DnsName nexus.example.com
Test-NetConnection nexus.example.com -Port 18444
```

Inspect certificate chain, SAN/hostname, validity period, and the CA trust store used by the Docker daemon. If a proxy terminates TLS, the certificate must match the external hostname. If using an internal CA, install that CA into the trust store per OS/Docker Engine instructions. Do not treat opening the UI in a browser as proof that the Docker daemon trusts the same certificate.

### Step 3: Probe the `/v2/` Registry API

Call the root endpoint matching your routing mode:

```bash
# Port connector
curl -i https://nexus.example.com:18444/v2/

# Path-based routing: the Registry API still starts at /v2/ on the root hostname
curl -i https://nexus.example.com/v2/
```

A `200 OK` response can occur when the endpoint permits appropriate access. For repositories requiring authentication, `401 Unauthorized` with `WWW-Authenticate: Bearer ...` can be a normal challenge prompting the client to fetch a token. The following signs suggest requests are not reaching the right Docker endpoint:

- `404` with HTML or a Nexus web UI page: the proxy is routing `/v2/` to the web UI or miswriting paths.
- `301/302` to a login page or different hostname: check redirects, base URL, and forwarded headers.
- `502/504`: reverse proxy cannot reach upstream or timed out during upload/download.
- `connection refused`/timeout: port not opened, connector not listening, bad DNS, or network policy blocking traffic.
- Certificate error: hostname, CA chain, or TLS termination mismatch.

`curl` verifies the HTTP/TLS path; it does not replace testing `docker pull`/`push`, as Docker also performs token exchange, manifest operations, and blob uploads/downloads.

### Step 4: Match Routing Mode Against URL

Open Settings → Repositories and inspect the Docker repository/group the client is targeting. Confirm:

1. Whether routing mode is path-based, port connector, subdomain, or reverse proxy mapping.
2. Whether the repository/group has the right mode enabled and the exact port/subdomain value.
3. Whether the URL in Docker commands matches that mode without misplaced or omitted repository names.
4. Whether DNS, firewall, Kubernetes Service/Ingress, load balancer, and reverse proxy route requests to the right listener.
5. Whether stale URLs remain in pipeline variables, Helm values, Kubernetes Secrets, deployment manifests, or runner config caches.

If using a reverse proxy, confirm both `/v2/` and `/v2/<name>/...` paths forward to the same repository. Do not test only the initial request; subsequent manifest/layer requests may follow `Location` URLs returned in responses.

### Step 5: Check Repository Type and Permissions

- Pulling from a hosted repository or group requires appropriate read permissions.
- Pulling from a proxy repository requires the proxy to be Online, reachable remote URL/upstream, and `read` permission.
- Standard pushing requires a hosted repository and `add`/`edit` permissions per operation.
- Pushing through a group applies only when Nexus Repository Pro is configured with Deployment to Group Repositories and a hosted member is selected to receive artifacts.
- Docker Bearer Token Realm must be in Active Realms; anonymous pull requires matching global and repository-level settings.

If login succeeds yet push/pull is still denied, check user/service account, repository-view privileges, token challenges, and permissions on the repository actually receiving the request. `docker login` only proves credentials were accepted at authentication; it does not guarantee the user can read or write images.

### Step 6: Check Manifests, Tags, and Layers

If the endpoint responds yet pull reports `manifest unknown` or `not found`, check image name, namespace, tag/digest, and the member repository holding the image. Do not assume a tag exists solely because a component of that name appears in the UI.

If push begins uploading and fails on a layer or manifest:

- Check disk/blob store free space and whether Nexus logs show blob write errors.
- Check reverse proxy timeouts, request body buffering, upload size limits, and proxy-to-Nexus connectivity.
- Check whether the `Location` header in upload responses contains a hostname, scheme, and port reachable from the client.
- Check tag/deployment policy and `add/edit` permissions.
- If failures happen only with large images, compare upload duration and layer sizes to locate timeouts or body limits.

## 6. Practical Example: Separating Push and Pull Endpoints

Suppose self-hosted Nexus has two repositories:

- `docker-hosted`: where pipelines publish internal images, HTTPS connector port `18444`.
- `docker-group`: group containing `docker-hosted` and `docker-proxy`, HTTPS connector port `18443`.

Build and publish pipeline:

```bash
docker build -t payments-api:1.4.2 .
docker login nexus.example.com:18444
docker tag payments-api:1.4.2 nexus.example.com:18444/payments/payments-api:1.4.2
docker push nexus.example.com:18444/payments/payments-api:1.4.2
```

Runtime pull via group:

```bash
docker login nexus.example.com:18443
docker pull nexus.example.com:18443/payments/payments-api:1.4.2
docker pull nexus.example.com:18443/library/alpine:3.20
```

If the team uses path-based routing instead of port connectors, configure that routing mode on the repositories/groups and switch client URLs, for example:

```bash
docker login nexus.example.com
docker push nexus.example.com/docker-hosted/payments/payments-api:1.4.2
docker pull nexus.example.com/docker-group/payments/payments-api:1.4.2
docker pull nexus.example.com/docker-group/library/alpine:3.20
```

Do not mix both styles within the same repository configuration. When migrating from port connectors to path-based routing, update pipelines and runtime manifests in sync to the new endpoints.

If using Nexus Repository Pro Deployment to Group Repositories, configure the group so `docker-hosted` receives published content. One group endpoint can then serve both push and pull; verify entitlement and target writable repository before migrating pipelines.

## 7. Common Errors Matrix

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| Image pulled from Docker Hub instead of Nexus | Image reference lacks registry hostname | Check the start of the image reference; re-tag with full Nexus hostname |
| Nexus UI opens yet `docker login` fails | Using UI port instead of connector; Docker Bearer Token Realm disabled; TLS issue | Check port/mode, `/v2/` challenge, realm, and certificates |
| `404` or HTML returned when calling `/v2/` | Wrong URL/rewrite, request hits web UI, or repository path mismatch | Check routing mode, reverse proxy location, and base path |
| `unauthorized: authentication required` | Credentials not sent, wrong account, or token challenge incomplete | Log in to exact endpoint; check realm and Docker daemon credentials |
| `denied: requested access to the resource is denied` | Missing write permission, pushing to proxy, or wrong hosted/group endpoint | Check repository type, roles, and Deployment to Group if targeting a group |
| Pull reports `manifest unknown` | Wrong repository path, namespace, tag/digest, or image not yet published | Check Browse UI, image reference, and actual tags |
| `connection refused` | Connector not listening or port not published/opened | Check Nexus connector, firewall, container port mapping, and Service |
| `i/o timeout` | Wrong DNS/network route, upstream proxy timeout, or blocked port | Test from the exact runner/node; check proxy and network policy |
| `x509: certificate signed by unknown authority` | Docker daemon does not trust CA or missing intermediate cert | Install full CA chain in daemon trust store; verify SAN and hostname |
| Layer upload hangs or returns `502/504` | Timeout, buffering, body limit, or upstream disconnect | Check proxy timeout/buffering, `Location` header, and Nexus logs |
| Push succeeds yet pull via group cannot see image | Hosted repository is not a group member or wrong group endpoint | Check group member list, routing, and which repository holds the image |
| Some images pull while others fail | Different tag/namespace, manifest list/architecture, or proxy cache | Check manifest, tag, architecture, and remote proxy status |

## 8. Checklist to Confirm the Right Endpoint

- [ ] Recorded full Docker/Podman command and image reference.
- [ ] Confirmed target repository is hosted, proxy, or group.
- [ ] Confirmed routing mode and endpoint in Nexus configuration.
- [ ] `docker login` uses the exact hostname/port or subdomain; no invalid context path added.
- [ ] DNS resolves properly and port is reachable from the Docker daemon/CI runner.
- [ ] TLS certificate is valid and trusted by the Docker daemon.
- [ ] `GET /v2/` reaches the Registry API, not the web UI or another endpoint.
- [ ] Docker Bearer Token Realm is enabled; anonymous access is enabled only when required and scoped.
- [ ] Push targets a hosted repository or a group configured with Deployment to Group Repositories.
- [ ] Pull targets a group/proxy with right members and exact tag/digest.
- [ ] Reverse proxy preserves method/body/headers, does not misrewrite paths, and has sufficient timeouts for large layers.
- [ ] Pipelines, Helm charts, Kubernetes manifests, and runner variables all use the agreed endpoint.
- [ ] Verified pulls by tag and digest; tested pushing a small image before validating large images.

## 9. Endpoint Troubleshooting Report Template

| Field | Information to Record |
|---|---|
| Timestamp and environment | Time, CI runner/cluster/dev host, and client version |
| Image reference | Registry, repository path, namespace, image, tag/digest |
| Nexus repository | Name, hosted/proxy/group type, member list if group |
| Routing | Path-based, port, subdomain, or reverse proxy; client URL and upstream URL |
| Network/TLS | DNS/IP, port, certificate issuer/SAN/expiry, and connectivity result |
| Registry API | Status and headers of `GET /v2/`; redact tokens and sensitive info |
| Authentication | Realm, account/service account, and login outcome; never store passwords/tokens |
| Outcome | Push/pull, manifest, layer, duration, and final error |
| Root cause and fix | Misconfiguration, stale endpoint, permissions, proxy, TLS, or repository type |
| Post-fix verification | Pull by tag/digest, test push, and pipeline result |

An endpoint is confirmed working only when `/v2/` reaches the right Docker repository, the client completes challenge/token exchange, and actual pull/push operations finish for the intended image. Being able to open the Nexus web UI or having `docker login` report success does not by itself prove the entire registry flow works.

## References

- [Sonatype: Docker Registry](https://help.sonatype.com/en/docker-registry.html) — routing modes, path-based routing, port connectors, image URLs, and connector limits.
- [Sonatype: Docker Authentication](https://help.sonatype.com/en/docker-authentication.html) — Docker Bearer Token Realm, `docker login`, context paths, and anonymous pull.
- [Sonatype: Docker Reverse Proxy Strategies](https://help.sonatype.com/en/docker-repository-reverse-proxy-strategies.html) — port/subdomain mapping via reverse proxy and configuration examples.
- [Sonatype: Hosted Repository for Docker](https://help.sonatype.com/en/hosted-repository-for-docker.html) — hosted repository configuration and deployment policies.
- [Sonatype: Proxy Repository for Docker](https://help.sonatype.com/en/proxy-repository-for-docker.html) — Docker proxy repository configuration.
- [Sonatype: Pushing Images](https://help.sonatype.com/en/pushing-images.html) — tagging/pushing images, connector ports, and pulling via groups.
- [Sonatype: Nexus Repository Pro Features](https://help.sonatype.com/en/nexus-repository-pro-features.html) — Deployment to Group Repositories for Docker/npm.
- [Sonatype: Run Behind a Reverse Proxy](https://help.sonatype.com/en/run-behind-a-reverse-proxy.html) — forwarded headers and general reverse proxy configuration.
