# Configuring Registry Authentication and Verifying Docker Bearer Token Realm in Nexus Repository

## 1. Problem Statement: Successful Docker Login Does Not Guarantee Pull/Push Works

An operations team runs **Sonatype Nexus Repository** to store and distribute container images for CI/CD. A pipeline builds **billing-api:2.4.0** and publishes it to a Docker hosted repository; Kubernetes nodes and developers pull images through a read endpoint. When running:

~~~bash
docker login docker.example.internal
docker pull docker.example.internal/platform/billing-api:2.4.0
~~~

The Docker client may receive a **401 Unauthorized** response on the very first request to the registry. That is not necessarily an error: with Docker Registry HTTP API V2, the registry typically uses a **Bearer Token authentication challenge** to direct the client to fetch a token with the appropriate scope. If Nexus does not have the required realm enabled, the token service is unreachable, the role lacks privileges, or a reverse proxy alters the challenge URL, the client cannot complete the workflow.

This lesson belongs to the **Container** chapter in the **Sonatype Nexus Repository** operations module for managing, distributing, and controlling artifacts across build/release pipelines. Its direct topic is **configuring registry authentication and verifying the Docker Bearer Token Realm**. The content connects Docker hosted/proxy/group repositories, access permissions, TLS, connectors, CI/CD, and troubleshooting.

After this lesson, you will be able to:

1. Explain the role of the Docker Bearer Token Realm in Docker Registry V2 authentication on Nexus.
2. Analyze the 401 challenge, `WWW-Authenticate: Bearer`, token issuance, and `Authorization: Bearer` request flow.
3. Enable/verify the realm in Nexus security configuration and recognize when the Docker CLI fails to obtain a token.
4. Distinguish Docker client → Nexus authentication from Nexus proxy → upstream registry authentication.
5. Assign pull/push permissions by repository and service account rather than granting broad admin rights.
6. Verify HTTPS, registry connectors, reverse proxies, hostnames, Docker CLI, and credential stores.
7. Isolate 401, 403, 404, TLS, token scope, and wrong endpoint errors using concrete evidence.

> Hostnames, repository names, ports, and images in this lesson are examples. UI locations, exact privilege names, token service URLs, and how connectors are exposed depend on the Nexus Repository 3 version, security realm configuration, and reverse proxy architecture. Observe the actual challenge returned by the registry instead of guessing a fixed token endpoint. Changes to realms or connectors on shared services must follow the organization's change control process.

## 2. What Are Docker Registry V2 and Bearer Tokens?

Docker Registry HTTP API V2 defines the protocol clients use to inspect the registry, look up manifests, and transfer layers. When the registry requires authentication, it can return a challenge in the response header:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="https://docker.example.internal/token",
                  service="docker.example.internal",
                  scope="repository:platform/billing-api:pull"
~~~

This is an abbreviated example to illustrate the structure. Actual `realm`, `service`, and `scope` values are returned by the registry; Nexus may advertise a token service URL depending on configuration and version.

| Component | Meaning |
| --- | --- |
| 401 Unauthorized | Registry requires client authentication or an appropriate token |
| WWW-Authenticate | Challenge header describing the authentication scheme and related endpoint |
| Bearer | Token type the client presents in requests to the registry |
| realm | URL the client contacts to obtain a token |
| service | Identifier of the registry service the token is issued for |
| scope | Permissions required for the resource, e.g., repository and pull/push actions |
| Authorization: Bearer | Header sent by the client when continuing requests after obtaining a token |

The **Docker Bearer Token Realm** in Nexus provides the built-in mechanism for Nexus's registry and token service to perform this authentication flow. It is a **Nexus security realm**, not a repository name, a Docker connector, or a separate Docker Registry.

### 2.1. Why Can the First Request Normally Be a 401?

A client without a token yet may send:

~~~http
GET /v2/ HTTP/1.1
Host: docker.example.internal
~~~

The registry responds with a challenge so the client knows how to obtain a token. If the client follows the flow properly, it obtains the token and retries. Therefore, seeing a 401 on the first request alone is not sufficient to conclude login failed.

Distinguish between:

- **Valid challenge:** the `WWW-Authenticate` header has an appropriate Bearer `realm`/`service` and the client can proceed to fetch a token.
- **Invalid credentials:** the token service rejects the credentials or issues a token lacking the needed scope.
- **Insufficient permissions:** the token does not grant pull/push actions on the target repository.
- **Wrong challenge URL:** `realm` points to a hostname/path unreachable by the client.
- **Proxy alters headers:** the reverse proxy strips or rewrites headers/URLs, preventing the client from completing the flow.

### 2.2. A Bearer Token Is Not the Same as a Password

The password/token provided to `docker login` is the user's authentication credential. The Bearer token issued after the challenge is a credential used for a specific request or set of operations with a defined scope and lifetime per the token service mechanism.

Do not treat an issued Bearer token as a permanent password, and never log tokens. The Docker CLI typically stores credentials via a credential helper/store; do not manually copy tokens from debug output for reuse.

## 3. Three Endpoints in a Docker/Nexus Architecture

A system might expose:

~~~text
Docker hosted (push):
docker-push.example.internal

Docker group (internal pull):
docker-read.example.internal

Docker proxy (upstream/cache pull):
docker-proxy.example.internal
~~~

These hostnames are **public registry endpoints** routed by a reverse proxy or Docker connector to the corresponding repositories. Inside Nexus, repositories still have internal names such as `docker-hosted`, `docker-group`, and `docker-hub-proxy`.

| Layer | Role | Example |
| --- | --- | --- |
| Docker Registry endpoint | Hostname/port the Docker CLI connects to | docker-push.example.internal |
| Nexus repository | Hosted/proxy/group inside Nexus | docker-hosted |
| Docker Bearer Token Realm | Security/token challenge mechanism | Enabled in Security Realms per Nexus version |
| Nexus role/privilege | Governs pull/push to repositories | Publisher or consumer role |
| Upstream registry | External source for Docker proxy | Docker Hub or private registry |
| Reverse proxy/ingress | Routes TLS traffic to Docker connectors/Nexus | Host-based routing or supported config |

### 3.1. Hosted, Proxy, and Group

~~~mermaid
flowchart LR
  CI["CI build/publisher"] -->|"docker push"| H["docker-hosted"]
  D["Developer / cluster"] -->|"docker pull"| G["docker-read (group)"]
  G --> H
  G --> P["docker-hub-proxy"]
  P --> U["Upstream Registry"]
~~~

- **Hosted:** receives internal images pushed by CI.
- **Proxy:** fetches and caches images from upstream.
- **Group:** aggregates same-format Docker repositories to provide a single pull endpoint.
- **Publishers** push to a specific hosted repository.
- **Consumers** pull via the group or published read endpoint.

Do not publish to a group. A group is a read path; push support and member routing must align with repository types and version features. A safe design separates publish and pull endpoints so consumer credentials cannot upload.

### 3.2. Docker Connectors and Registry V2 Paths

Docker clients use the Registry V2 API, typically probing:

~~~text
https://docker-read.example.internal/v2/
~~~

Do not take a Maven/npm URL like `/repository/name` and use it as a Docker image hostname. Nexus Docker connectors can use dedicated ports; a reverse proxy can expose hostnames on HTTPS 443 and forward requests to backend connectors. The exact mapping must follow the Docker repository configuration and reverse proxy guidance for the deployed Nexus version.

## 4. Configuring Docker Bearer Token Realm in Nexus

### 4.1. Checking Current Realms

In Nexus Repository 3, an authorized account can inspect the security administration area, typically under **Administration → Security → Realms** or the version-equivalent menu.

Procedure:

1. Log in with an authorized administrator account.
2. Open the **Security Realms** configuration.
3. Locate the realm named **Docker Bearer Token Realm**.
4. Confirm this realm is placed in the **Active/Selected Realms** list in the order and manner supported by the Nexus version.
5. Save changes if needed, following change control.
6. Test the Docker Registry V2 endpoint from a client after configuration.
7. Record the timestamp, operator, and test results.

Some Nexus versions show realms in Available/Active lists; merely seeing the name in the available list **does not prove the realm is active**. Check the saved configuration and the actual challenge response.

### 4.2. What Does Enabling the Realm Affect?

This realm enables Nexus to participate in issuing/validating Bearer tokens for the Docker Registry API. When changing active realms, understand the impact on other authentication flows in Nexus. Do not toggle realms in bulk based on generic guides without reviewing the authentication mechanisms currently in use on the instance.

After enabling, verify:

- Whether the challenge includes `WWW-Authenticate: Bearer`.
- Whether the `realm` URL has the right hostname/path and is reachable from Docker clients.
- Whether the token service responds properly for a test user.
- Whether pull/push scopes are restricted to the right repositories/actions.
- Whether clients can run `docker login`, `docker pull`, or `docker push` according to their roles.
- That Maven/npm flows and UI/API logins are not unexpectedly affected.

### 4.3. Realm Order and General Authentication

Nexus has multiple security realms for different authentication mechanisms. Active realm settings are system-wide, so evaluate overall impact and version-specific guidance. Docker Bearer Token Realm does not replace user databases/LDAP/SSO; it works alongside Nexus's authentication/authorization system to grant appropriate Docker permissions.

If a user can log into the UI via LDAP but the Docker CLI fails to obtain a token, that alone does not prove the LDAP realm is broken. Separately inspect the challenge, token service, authenticated identity, and repository permissions.

## 5. End-to-End Authentication Flow

### 5.1. Challenge and Token

~~~mermaid
sequenceDiagram
  participant D as Docker CLI
  participant R as Nexus Docker Registry
  participant T as Nexus Token Service
  participant A as Nexus Authentication/RBAC
  D->>R: GET /v2/
  R-->>D: 401 + WWW-Authenticate: Bearer realm/service
  D->>T: Request token per challenge
  Note over D,T: Credentials supplied per login/config mechanism
  T->>A: Authenticate identity and check scope
  A-->>T: Identity/permissions result
  T-->>D: Bearer token with granted scope
  D->>R: Manifest/layer request + Authorization: Bearer
  R->>A: Verify token and permissions
  A-->>R: Allow or deny
  R-->>D: Manifest/layer or error
~~~

This is a conceptual model. Exact endpoints, headers, token caching, and requests may vary by client/version; always inspect the live challenge.

### 5.2. Step-by-Step Analysis

**Step 1: Docker client connects to the registry.** The client hits `/v2/` or a manifest endpoint. Without a valid token, the registry requires authentication.

**Step 2: Registry sends a challenge.** The `WWW-Authenticate` header tells the client the scheme, realm, service, and scope for the requested resource.

**Step 3: Client requests a token.** The client contacts the token service at the `realm` URL and supplies credentials per client support. If not logged in, the client may prompt the user or error out.

**Step 4: Nexus authenticates the identity.** Nexus identifies the user/service account via the appropriate realm and credentials.

**Step 5: Nexus evaluates permissions.** The token service checks pull/push permissions for the repository/action. A user with pull permission does not automatically have push permission.

**Step 6: Token is issued.** The token only carries permitted scopes per the token service mechanism and typically has an expiration.

**Step 7: Client sends requests with the Bearer token.** The registry validates the token and permissions before returning manifests/layers or accepting uploads.

If the token is rejected, determine whether the failure is at the token endpoint or the registry resource endpoint. Those two endpoints may have different hostnames/paths in a reverse proxy setup.

### 5.3. Pull and Push Require Different Actions

Example Registry V2 style scopes:

~~~text
repository:platform/billing-api:pull
repository:platform/billing-api:pull,push
~~~

These are illustrative scope representations, not values to manually enter into Nexus. Clients/registries construct scopes in challenges; the token service grants actions based on the user's actual privileges.

| Operation | Typical Action Involved | Requirement |
| --- | --- | --- |
| Pull image | pull | Read/pull privilege on repository |
| Push image | push, often requires related read/metadata checks | Upload/push privilege per Nexus config |
| Inspect manifest | Pull/read | Read permission on image path |
| Upload layer/manifest | Push/write | Exact hosted endpoint and write permission |
| Delete image | Delete | Dedicated privilege, not granted to publishers by default |

Exact privilege names can vary by version and format. Check the privilege list inside Nexus instead of guessing from scope strings or inventing non-existent role names.

## 6. Creating Roles and Assigning Least Privilege

### 6.1. Separating Consumers and Publishers

| Identity/Role | Endpoint | Permissions |
| --- | --- | --- |
| docker-consumer | Docker group/read | Pull |
| ci-billing-publisher | Docker hosted/push | Push to assigned image namespace |
| ci-platform-publisher | Docker hosted/push | Push to corresponding Platform namespace |
| nexus-operator | Nexus Administration | Administer connectors, realms, repositories, and troubleshoot per duties |
| docker-auditor | Endpoint/logs/reports | Read-only or approved audit permissions |

Do not use an admin account for Docker CLI in CI. A pipeline building `billing-api` does not need permissions to delete another team's images or modify the Docker Bearer Token Realm.

### 6.2. User/Role Configuration Workflow

Depending on the identity system (Nexus local users, LDAP, SSO, or service accounts), the general workflow is:

1. Identify the user or service account for the consumer/publisher.
2. Create a role or group bound to the appropriate Docker privileges.
3. Scope privileges by repository/format and supported boundaries.
4. Assign the role to the identity.
5. Verify the consumer account can pull permitted images.
6. Verify the consumer cannot push.
7. Verify the publisher can push to the assigned hosted repository.
8. Verify the publisher lacks delete/admin permissions if unnecessary.
9. Document the owner and review date.

Role names like `docker-pull-platform` or `docker-push-billing` are purely internal naming conventions. Creating a role requires attaching actual Nexus privileges.

### 6.3. Anonymous Access

If anonymous access is enabled, some pull requests may work without `docker login`. This may suit registries containing only public artifacts, but poses high risk if a group contains internal images.

When testing, distinguish between:

- Pull succeeds without login because the endpoint allows anonymous read.
- Pull succeeds because the Docker credential store already holds an identity.
- Push is denied because the user only has read permissions.
- Token challenge still appears, but an anonymous scope is granted per policy.

If internal images must be private, check anonymous permissions on the repository/group. Do not assume `docker login` succeeding means the endpoint is private: the image might still be pullable anonymously.

## 7. Inspecting the Challenge with curl

### 7.1. Sending a Request to /v2/

For the illustrative HTTPS registry:

~~~bash
curl -sS -D - -o /dev/null https://docker-read.example.internal/v2/
~~~

Inspect these fields:

- HTTP status, commonly `200` if anonymous access is permitted or `401` when a challenge is required.
- `WWW-Authenticate`: scheme and Bearer parameters.
- `Docker-Distribution-Api-Version` if advertised by the registry.
- `Location` if redirected; redirect targets can affect TLS/auth.

Sample challenge:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="https://docker-read.example.internal/service/token",
                  service="docker-read.example.internal",
                  scope="repository:platform/billing-api:pull"
Docker-Distribution-Api-Version: registry/2.0
~~~

The values above are illustrative only. **Do not hardcode this realm/service URL into static configurations**. Read the actual response headers; the token endpoint may be exposed by Nexus under a different path.

### 7.2. Reading Headers Safely

The command above sends no password/token. However, when sharing output, check whether sensitive internal information appears in hostnames or headers. Never run `curl -v` with real credentials in public logs.

Do not use a `curl GET /v2/` returning `401` as the sole failure criterion. If the challenge header is valid, it may simply be the initial step of the authentication flow.

### 7.3. Checking Token Realm Reachability

After reading the challenge, confirm the hostname in `realm` resolves and is reachable over HTTPS from the Docker client environment. If it is an internal URL behind a reverse proxy, DNS and TLS certificates must match the advertised hostname.

Do not manually append credentials to the token endpoint URL or replay tokens from debug output. Let the Docker CLI execute the flow via `docker login` with a protected credential store.

## 8. Verifying with Docker CLI

### 8.1. Logging into the Registry

Use a test account granted appropriate permissions:

~~~bash
docker login docker-read.example.internal
~~~

Docker CLI prompts for username/password or token per client setup. In CI, supply secrets from a secret store via non-interactive mechanisms, ensuring passwords never appear in process arguments, shell history, or build logs.

If the system supports a Docker credential helper, configure the helper so Docker does not write plaintext credentials to config files. Never commit `~/.docker/config.json` containing credentials to Git.

### 8.2. Pulling a Permitted Image

~~~bash
docker pull docker-read.example.internal/platform/billing-api:2.4.0
~~~

If the image is private and the consumer is permitted to pull, the command should complete after the challenge/token exchange. Record the image reference, test identity, timestamp, and result.

You can inspect image metadata:

~~~bash
docker image inspect docker-read.example.internal/platform/billing-api:2.4.0
~~~

`image inspect` shows client-side metadata, not full proof of which Nexus member served the image. Cross-check Nexus/group logs and digests/manifests.

### 8.3. Pushing from a Publisher

Log into the published hosted/push endpoint:

~~~bash
docker login docker-push.example.internal
docker tag billing-api:2.4.0 docker-push.example.internal/platform/billing-api:2.4.0
docker push docker-push.example.internal/platform/billing-api:2.4.0
~~~

Do not push to the group/read hostname. If a single registry hostname serves multiple repositories via ports/paths, use the exact endpoint provided by the operator.

After pushing, verify the image can be pulled via the read endpoint:

~~~bash
docker pull docker-read.example.internal/platform/billing-api:2.4.0
~~~

Consumers can pull only when the group contains the hosted member and read permissions allow it.

### 8.4. Negative Testing

To prove access segregation:

| Test | Identity | Action | Expected |
| --- | --- | --- | --- |
| A | Consumer | Pull permitted image | Succeeds |
| B | Consumer | Push to hosted | Denied |
| C | Publisher Billing | Push image in assigned namespace | Succeeds |
| D | Publisher Billing | Push to out-of-scope repository/namespace | Denied if permissions are scoped |
| E | Anonymous | Pull private image | Denied |
| F | Not logged in | GET /v2/ | Challenge or response per anonymous policy |

Run tests with authorized lab accounts; never use an admin account to test consumer permissions.

## 9. TLS, Docker Daemon, and Reverse Proxies

### 9.1. HTTPS Is Essential

Registry endpoints should use HTTPS with certificates trusted by the Docker daemon. The Docker CLI talks to the Docker daemon, and the daemon performs the network operations. Installing a CA in a client shell while the daemon runs on another host/VM/container may fail to establish trust.

Verify the certificate covers the registry hostname; the full chain includes the appropriate CA; the hostname in the Docker image reference matches the certificate; machine/runner clocks are accurate; the token realm hostname also has a trusted certificate; and the reverse proxy does not serve a certificate from another virtual host.

### 9.2. Docker Daemon Certificate Trust

On Linux Docker Engine, CAs for internal registries are typically configured in a certificate directory named for the registry hostname/port, depending on the Docker installation. After installing the CA, verify the Docker daemon picked up the new configuration per platform operational procedures.

Do not enable `insecure-registries` as a default fix. It weakens TLS protection and can expose credentials/images over unverified connections. If an isolated lab requires testing HTTP, restrict it to environments with no secrets and never apply it to production.

### 9.3. Reverse Proxies Must Preserve Challenges and Headers

If Nexus sits behind Nginx/ingress/load balancer, the proxy must:

- Forward the exact Docker Registry API paths to the right connector.
- Preserve key authentication headers such as `WWW-Authenticate` and `Authorization` securely.
- Not rewrite `realm` to an internal hostname unreachable by Docker clients.
- Preserve the proper HTTPS scheme in URLs advertised by Nexus.
- Allow large request bodies and uploads, with timeouts suited to layers.
- Forward host/proto per Nexus guidance and application config.

A common error: Nexus UI runs at `https://nexus.example.internal`, while the challenge sends clients to `http://nexus-node:8081/...` External Docker clients cannot reach that backend hostname. Check the public base URL, connector/reverse proxy, and host/proto headers Nexus uses to construct challenges.

### 9.4. Port Connectors and Hostnames

Nexus Docker connectors can bind to dedicated ports per repository. A reverse proxy can map hostnames:

~~~text
docker-push.example.internal:443 -> Nexus Docker hosted connector
docker-read.example.internal:443 -> Nexus Docker group connector
~~~

Backend ports are examples; do not assume `5001`/`5002` or any specific port is the default. Operators must clearly provide external endpoints, mappings, and certificates. If the Docker CLI uses a hostname with a non-443 port, image references and certificates must match that exact `hostname:port`.

## 10. Token Scope and Permissions by Image Namespace

### 10.1. Repository/Action Scoped Tokens

Example:

~~~text
repository:platform/billing-api:pull
repository:platform/billing-api:pull,push
~~~

Actual scopes are constructed from requests and policies. Do not request broad publisher tokens if CI only publishes to one namespace. Restricting to specific paths depends on Nexus privilege/repository capabilities; if path-level separation within one repository is not supported as desired, establish appropriate repository or identity boundaries.

### 10.2. Docker Image Path Differs from Nexus Repository Name

A Docker image reference:

~~~text
docker-push.example.internal/platform/billing-api:2.4.0
~~~

Here, the hostname is the registry endpoint; `platform/billing-api` is the image repository path; `2.4.0` is the tag. The Nexus repository might be named `docker-hosted`. These three concepts must not be conflated when creating roles or reading scopes.

### 10.3. Separating Delete Permissions

Deleting manifests/tags/images can break running deployments referencing them. Do not grant delete permissions to publishers just because they need push. Separate pull-only consumers, push-limited publishers, authorized cleanup/operators, and Nexus administrators. If the organization uses cleanup tasks, verify how tasks delete data by tag/age/size. Publish permission does not equate to repository cleanup permission.

## 11. Distinguishing Nexus Bearer Realm from Upstream Registry Authentication

A Docker proxy may fetch images from Docker Hub or private registries. There are two distinct authentication flows:

~~~mermaid
flowchart LR
  D["Docker client"] -->|"Bearer token from Nexus"| N["Nexus Docker proxy"]
  N -->|"Upstream token/auth if needed"| U["Docker Hub / private registry"]
~~~

**Flow 1 — Client → Nexus:** Docker Bearer Token Realm enables Nexus to perform challenge/token authentication with Docker clients. Consumer/publisher accounts are evaluated via Nexus security and privileges.

**Flow 2 — Nexus → Upstream:** The proxy may require upstream credentials, Docker Hub index settings, or handling external registry token challenges. These settings belong to the proxy repository/HTTP client per format and version.

Enabling Docker Bearer Token Realm **does not automatically provide Docker Hub credentials to Nexus proxies**. Conversely, valid upstream account settings do not automatically allow consumers to log into the Nexus Docker endpoint.

### 11.1. Docker Hub Proxy Example

~~~text
Nexus repository: docker-hub-proxy
Type:             docker / proxy
Upstream:         Docker Hub (configured per Nexus version template)
Consumer:         docker-read.example.internal
~~~

Docker Hub has specific token mechanisms, pull limits, and index configurations. Follow the Docker Hub proxy setup supported by the Nexus version, test cache misses with uncached images, and monitor quotas/429s. Do not use a cached pull request to conclude upstream credentials are still valid.

## 12. Troubleshooting: From Challenge to Manifest/Layer

| Symptom | Causes to Check | Evidence |
| --- | --- | --- |
| GET /v2/ returns 401 + Bearer challenge | May be normal challenge | `WWW-Authenticate`, realm/service/scope |
| No proper WWW-Authenticate | Realm inactive, proxy stripped header, or wrong endpoint | Security Realms, direct vs. ingress response |
| Token realm URL unreachable | Wrong advertised host/proto/path, DNS/TLS, or reverse proxy | URL in challenge, status/token-service logs |
| `docker login` fails | Wrong credentials, realm/token service, or endpoint | Client output, challenge, and Nexus auth logs |
| Login works but pull 403 | Identity lacks pull privilege or scope restricted | Roles, repository privileges, token scope |
| Login works but push 403 | Lacks push privilege or using wrong endpoint/group | Hosted endpoint, publisher role |
| Pull 404 | Wrong image path/tag, group missing member, or manifest missing | Browse, group members, manifest requests |
| Push returns 404/405 | Wrong Docker connector or host route | Repository connector, proxy mapping |
| TLS certificate error | Docker daemon does not trust CA or hostname mismatch | Certificate chain, daemon trust config |
| /v2/ returns HTML/UI page | Hostname points to Nexus UI instead of Docker connector | Reverse proxy route and connector |
| Have token but next request still 401 | Token service/scope/service mismatch or header not reaching registry | Challenge and `Authorization` forwarding (do not log token) |
| Layer upload timeout/413/502 | Body limit, buffering, or proxy/backend timeout | Ingress logs, request size, Nexus logs |
| Cache hit pulls, cache miss fails | Nexus outbound/upstream auth, DNS/TLS, or rate limit | Proxy remote config and upstream response |
| Docker Hub 429 | Upstream rate limit/quota | Response headers, concurrency, and upstream account |
| Consumer pulls private image without login | Anonymous read too broad or different endpoint | Anonymous role, test from clean client |
| Token realm works on hosted but fails on group | Scope/repository path or group endpoint misconfigured | Challenge per hostname/repository |

Do not use a single HTTP status code to conclude root cause. A 401 at the registry may be a valid challenge; a 403 at the token service differs from a 403 when fetching a manifest; a 404 may be a wrong tag or missing group member.

### 12.1. Layered Investigation Checklist

1. **Endpoint:** Does the hostname/port point to the Docker connector?
2. **TLS:** Do the Docker daemon and token realm trust the certificates?
3. **Challenge:** Does the `/v2/` response contain a valid `WWW-Authenticate`?
4. **Realm:** Is the Docker Bearer Token Realm active and saved?
5. **Token service:** Is the `realm` URL reachable and returning tokens for the test identity?
6. **Identity:** Is the user/service account authenticated as expected?
7. **Scope:** Is the token requesting pull or push on the right image repository?
8. **RBAC:** Does the role have the appropriate privileges?
9. **Repository:** Is hosted/proxy/group Online, with the right members and connectors?
10. **Upstream:** On a proxy cache miss, can Nexus reach the upstream?
11. **Proxy:** Does the reverse/forward proxy preserve headers, host/proto, body size, and timeouts?
12. **Client state:** Is the Docker credential store using stale accounts/tokens?

## 13. Observing Logs and Protecting Authentication Data

When investigating authentication, logs are very useful but can contain sensitive data.

### 13.1. Data to Record

| Data | Should Store? | Notes |
| --- | --- | --- |
| Timestamp and request path | Yes | Establishes challenge/token/manifest sequence |
| Repository/image path | Yes per policy | Aids routing and ownership |
| HTTP status | Yes | Classifies errors |
| Username/service account identifier | Per policy | Do not record passwords |
| Token scope/action | Can record if no token included | Identifies pull/push |
| Full Bearer token | **No** | Secret could be replayed during lifetime |
| Password or Authorization Basic header | **No** | Authentication secret |
| Certificate/host/proxy mapping | Yes | Useful for investigating TLS and routing |
| Image digest/tag | Yes | Artifact traceability |

Do not enable broad debug logging in production without assessing the risk of logging tokens/headers. When sharing logs, redact `Authorization` values, tokens, cookies, and sensitive info.

### 13.2. Testing Tokens Without Exposing Tokens

Docker CLI is the preferred test method because it executes the challenge/token flow. Use `docker login`, `docker pull`, `docker push`, and redacted logs. If inspecting the token endpoint, look at status, non-sensitive headers, and scope; do not print response bodies or tokens into reports if exposure is possible.

### 13.3. Credential Rotation and Revocation

When a token or account is compromised:

1. Revoke or rotate the credential in the identity system/Nexus.
2. Identify affected CI runners, developer machines, and registry hosts.
3. Audit access logs for suspicious requests.
4. Recreate the secret in the secret manager and update pipelines.
5. Test pull/push with the new credential and confirm proper permissions.
6. Remove old credentials from Docker credential stores per supported procedures.
7. Monitor 401/403 errors after rotation to detect clients still using old credentials.

Bearer tokens typically have a lifetime, and revoking an account or rotating credentials does not necessarily invalidate all already-issued tokens immediately if the token mechanism honors TTL. Evaluate token lifetimes and revocation/rotation behavior on the Nexus version; do not assume logging out on one machine clears all tokens.

## 14. Production Operations: Backup, Retention, and Availability

### 14.1. Docker Endpoints Are a Contract with Workloads

Registry hostnames may appear in CI Docker build/tag/push steps; Kubernetes Deployment/StatefulSet image references; Kubernetes `imagePullSecrets`; Helm values, Kustomize manifests, and GitOps repositories; Docker daemon trust configs and network allowlists; and runner/cluster secret stores.

Changing a hostname, port, or token realm route requires a controlled migration. If the token challenge advertises an old hostname, updating image references alone without fixing the reverse proxy/base URL can still break login/pull.

### 14.2. Retention and Manifest Digests

A tag like `2.4.0` may be referenced by deployments. Do not purge images/tags simply due to lack of recent pulls; account for running workloads, rollbacks, release support, and audit requirements.

For production environments, pinning image digests ensures targeting a specific manifest:

~~~text
docker-read.example.internal/platform/billing-api@sha256:<manifest-digest>
~~~

`<manifest-digest>` is a placeholder to replace with a verified value. Retain referenced digests and ensure consumers still have permission to pull that image.

### 14.3. Backup and Restore

Nexus backup plans must ensure consistency across **database/metadata, blob store, and repository/security configuration** per version and deployment model. Docker images require verifying manifests and layers, not just names/tags in the UI.

After restore:

- Docker hosted/group/proxy and connectors are properly configured.
- Security Realms and identity integrations are restored per plan.
- Challenge realm/service points to hostnames reachable from clients.
- TLS certificates are valid for the registry and token service.
- Consumers can pull a test digest.
- Publishers can push a lab image to the right hosted repo if within test scope.
- Anonymous, pull, push, and delete permissions match policy.

Restore testing does not require publishing a new production image; use a test image and a clearly scoped account.

## 15. Practical Exercise: End-to-End Docker Bearer Token Realm Verification

### 15.1. Lab Context

A Nexus lab has:

~~~text
docker-hosted : Docker / hosted
docker-proxy  : Docker / proxy
docker-group  : Docker / group
~~~

Published endpoints:

~~~text
docker-push.example.internal -> docker-hosted connector
docker-read.example.internal -> docker-group connector
~~~

Two identities exist:

~~~text
ci-billing-publisher : push to assigned hosted
billing-consumer     : pull from group
~~~

Confirm that Docker Bearer Token Realm is configured as active per the Nexus version's guide and that certificates for the registry/token realm are trusted by the Docker daemon.

### 15.2. Part A — Observe the Challenge

From an authorized client environment:

~~~bash
curl -sS -D - -o /dev/null https://docker-read.example.internal/v2/
~~~

Record HTTP status; presence of `WWW-Authenticate`; Bearer scheme if present; `realm` host/path; `service` and `scope` (do not record tokens/secrets); TLS certificate and hostname.

Explain why an initial 401 can be a normal challenge.

### 15.3. Part B — Test Pull

With consumer:

~~~bash
docker login docker-read.example.internal
docker pull docker-read.example.internal/platform/billing-api:2.4.0
~~~

Verify the image is pulled from the right endpoint. If anonymous access is enabled, run an additional test from a clean Docker credential store to determine whether the endpoint actually requires login.

### 15.4. Part C — Test Push and Negative Cases

With publisher:

~~~bash
docker login docker-push.example.internal
docker tag billing-api:2.4.0 docker-push.example.internal/platform/billing-api:2.4.0
docker push docker-push.example.internal/platform/billing-api:2.4.0
~~~

Then test per matrix:

| Identity | Pull from Group | Push Hosted |
| --- | --- | --- |
| billing-consumer | Succeeds | Denied |
| ci-billing-publisher | Per granted permissions | Succeeds in assigned namespace |
| Anonymous | Per anonymous policy | Denied |
| Unrelated publisher | Per read policy | Cannot push out of scope |

Do not grant elevated privileges just to make a test pass. If a negative test succeeds unexpectedly, fix the role/privileges in the lab and repeat.

### 15.5. Part D — Safe Failure Simulation

In the lab, analyze each case:

1. Realm not active: observe a challenge differing from expectations or token flow failure.
2. Wrong token realm hostname: client receives an unreachable URL.
3. TLS CA untrusted: Docker daemon rejects HTTPS to registry or token service.
4. Consumer lacks pull privilege: token/scope or manifest request denied.
5. Publisher lacks push privilege: login may succeed, but upload is denied.
6. Reverse proxy drops headers: challenge/token flow cannot complete.
7. Hosted/group connector mixed up: `/v2/` returns HTML UI or wrong route.
8. Anonymous read too broad: private image pulled without login.
9. Upstream Docker proxy error: cached image pull succeeds, uncached image fails.

Never disable TLS, open anonymous read, or enable admin as a troubleshooting workaround in production.

### 15.6. Evidence Form Template

~~~text
Nexus version:
Docker client/daemon version:
Registry endpoint:
Nexus repository name/type:
Connector or reverse-proxy route:
Docker Bearer Token Realm active:
GET /v2/ status:
WWW-Authenticate scheme:
Token realm hostname/path (do not record token):
TLS issuer/hostname verification:
Test identity/role:
Requested action/scope:
docker login result:
docker pull/push result:
Manifest digest:
Nexus/auth log evidence (secrets redacted):
Root cause:
Corrective change:
Retest result:
Reviewer/owner:
~~~

### 15.7. Acceptance Checklist

| Item | Pass Evidence |
| --- | --- |
| Correct Docker endpoint | Registry V2 `/v2/` reaches published connector/group |
| Realm active | Security Realms and live challenge |
| Valid Bearer challenge | `WWW-Authenticate` has appropriate realm/service/scope |
| Token service reachable | DNS, TLS, and valid auth response |
| Identity recognized | Consumer/publisher login per policy |
| Proper scope | Pull and push grant only required actions |
| Proper RBAC | Consumer cannot push; publisher lacks arbitrary admin/delete |
| Valid HTTPS | Docker daemon trusts registry/token realm certificates |
| Proper reverse proxy | Preserves host/proto/headers and V2 API routes |
| Hosted/group separated | Push to hosted, pull via read endpoint |
| Upstream auth separated | Client→Nexus and Nexus→upstream do not mix credentials |
| Logs leak no secrets | No Bearer tokens/passwords/`Authorization` recorded |
| Rotation plan exists | Owner, secret manager, and credential revocation |
| Restore tested | Realm/connector/certificates/image digests work after restore |

## 16. Self-Assessment Questions

1. Why might Docker Registry return 401 on a `GET /v2/` request without necessarily being an error?
2. What information does `WWW-Authenticate: Bearer` provide to the client?
3. What role does the Docker Bearer Token Realm in Nexus play compared to LDAP or a user database?
4. What is the difference between the credentials used in `docker login` and the Bearer token issued after a challenge?
5. Why might a user be able to pull an image but fail to push even though `docker login` succeeded?
6. Why must token scopes be restricted by repository and action?
7. If the Nexus UI loads fine but Docker `/v2/` returns HTML, which component needs inspection?
8. Why might the Docker daemon fail to trust a CA even though a browser on the developer's machine opens HTTPS normally?
9. Does the Docker Bearer Token Realm automatically provide credentials for a Nexus Docker proxy to access Docker Hub?
10. How do you detect that anonymous read is allowing pulls of an image intended to be private?
11. If a reverse proxy rewrites `realm` to an internal backend hostname, what issue will external clients encounter?
12. After modifying security realms, which flows must be verified to avoid impacting Maven/npm or user authentication?

**Completion criteria:** learners can explain the Docker Registry V2 Bearer challenge, verify and configure the Docker Bearer Token Realm per Nexus version, assign least-privilege pull/push permissions, validate TLS/connectors/reverse proxies, and demonstrate end-to-end verification with Docker CLI along with challenge/log evidence without exposing tokens.
