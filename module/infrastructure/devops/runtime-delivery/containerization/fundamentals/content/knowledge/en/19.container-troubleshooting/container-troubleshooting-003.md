# Image Pull Failures Due to Invalid Name, Missing Permissions, or Registry Authentication Errors

In the **Common Container Troubleshooting** chapter, this lesson guides you through handling scenarios where Docker or Podman cannot download an image from a registry. Failures typically stem from an incorrect image reference, nonexistent tag or digest, private repository, expired credentials, insufficient pull permissions, request rate limits, or network/TLS issues. To resolve them quickly, operators must read the exact error message, identify the actual registry, verify the active account, and check the host performing the connection.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; distinguish containers from virtual machines; and practice building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. Pulling an image is the first step of the deployment lifecycle. Without identifying the correct image source and registry access rights, a build pipeline or runtime host cannot create containers from the intended image.

## Learning Objectives

After completing this lesson, learners will be able to:

- Break down an image reference into registry, namespace, repository, tag, and digest.
- Identify the default registry when an image name omits a hostname.
- Distinguish errors caused by wrong name, wrong tag, missing manifest, and authentication failure.
- Understand the difference between authentication and authorization.
- Log in to registries using Docker CLI or Podman CLI in a way that protects credentials.
- Handle pull permissions for public/private repositories and expired tokens.
- Recognize rate limits, quotas, and registry pull restrictions.
- Inspect Docker context, daemon host, proxy, DNS, TLS, and certificates.
- Troubleshoot manifest/platform mismatches when an image does not support the host architecture.
- Verify an image after pulling using `inspect`, digest, and metadata.
- Design a secure registry authentication workflow for developer workstations and CI/CD.

## 1. The Image Pull Flow

When running a pull command, the client resolves the image name, retrieves authentication credentials if required by the registry, and requests the manifest and layers. With Docker Engine, the Docker CLI communicates with the daemon, and the daemon downloads the content from the registry. Therefore, you must verify both client-side information and the network environment of the host running the daemon.

~~~mermaid
flowchart TD
    A["docker pull / podman pull"] --> B["Parse image reference"]
    B --> C["Identify registry and repository"]
    C --> D["Check credentials"]
    D --> E["Send request to registry"]
    E --> F{"Registry response"}
    F -->|200 / valid manifest| G["Download config and layers"]
    G --> H["Verify digest and store image"]
    F -->|401| I["Missing or invalid authentication"]
    F -->|403 / denied| J["Authenticated but lacks permission"]
    F -->|404 / not found| K["Wrong repository, tag, or manifest"]
    F -->|429| L["Rate limit / quota"]
    F -->|DNS / TLS / timeout| M["Check network and trust"]
~~~

General steps:

1. The CLI receives the image name from the command or a configuration's `image` field.
2. The client identifies the registry from the image reference.
3. The client checks stored credentials for that registry.
4. The registry returns a challenge or requests authentication if required.
5. The client/daemon sends a request for the manifest.
6. The registry returns the manifest and layer information.
7. The engine downloads the required blobs, verifies content, and stores the image.
8. The CLI reports completion or displays the error at the failing step.

A pull failure is not necessarily caused by the Dockerfile or application. Classify the failure by the step where it occurs before changing configuration.

## 2. Reading Image References Correctly

A fully qualified image reference generally takes the form:

~~~text
registry.example.com/team/service:2.4.1
~~~

Components:

| Component | Example | Meaning |
|---|---|---|
| Registry | `registry.example.com` | Registry server |
| Namespace | `team` | Owning organization or account |
| Repository | `service` | Image name |
| Tag | `2.4.1` | Version or variant label |
| Digest | `sha256:...` | Content identifier of the manifest |

A reference can use a tag or a digest:

~~~bash
docker pull registry.example.com/team/service:2.4.1
docker pull registry.example.com/team/service@sha256:<digest>
~~~

Tags are human-readable and convenient for operators. Digests pinpoint the exact approved artifact content. Both require the correct registry and repository.

### Default Registry When Hostname Is Omitted

If an image reference does not specify a registry, Docker typically defaults to Docker Hub. Example:

~~~bash
docker pull nginx:1.27
~~~

This short name is typically resolved as the official repository in the `library` namespace on Docker Hub. To avoid ambiguity, write it explicitly:

~~~bash
docker pull docker.io/library/nginx:1.27
~~~

An internal image might be named:

~~~bash
docker pull registry.example.com/platform/orders-api:2026.12
~~~

Never assume images sharing the same name across two registries are the same artifact. A repository may exist on Docker Hub but not on an internal registry, or vice versa.

### Namespaces and Separators

Repository names are usually lowercase and follow registry naming rules. A single typo, wrong namespace, or wrong hostname can route the request to a different repository or return `not found`.

Check each component:

- Does the hostname match the registry published by your organization?
- Does the namespace match the organization/team?
- Are the repository name and spelling exact?
- Has the tag been published yet?
- Was the tag deleted or affected by a retention policy?
- Was the full digest copied?

Avoid picking an image from search results simply because its name looks similar to a product. Verify the source via official documentation or websites before pulling.

## 3. Distinguishing Image Name, Tag, and Manifest Errors

Common errors may carry different wording depending on the registry:

| Common Message | Likely Cause | What to Check |
|---|---|---|
| `repository does not exist` | Wrong registry, namespace, or repository | Full image reference |
| `pull access denied` | Private repository, wrong name, or missing permission | Repository and credentials |
| `manifest unknown` | Tag or digest has no matching manifest | Tag, digest, platform |
| `not found` | Repository/tag does not exist or registry hides private repo | Name, namespace, and permissions |
| `no matching manifest for platform` | Image lacks a variant for the requested OS/architecture | Manifest list and platform |
| `invalid reference format` | Invalid image reference syntax | Characters, `:`, `@`, and slashes |

Messages are not always sufficient for a single conclusion. Some registries return `not found` to avoid disclosing private repositories. Therefore, if the name looks right yet access is still denied, check permissions and authentication.

### Checking Whether a Tag Exists

If you have registry access, inspect the tag list via the registry UI/API or an organization-approved registry tool. On Docker Hub, repository pages typically list tags. For private registries, use the registry's API or UI.

You can inspect a specific manifest:

~~~bash
docker manifest inspect registry.example.com/team/service:2.4.1
~~~

This command requires registry access and may require authentication. If the manifest does not exist, verify which tag or digest was published. Do not substitute `latest` in production just to "make it run", because `latest` may point to a different version.

### Checking Syntax Before Pulling

Invalid examples:

~~~text
docker pull registry.example.com:team/service:2.4.1
docker pull registry.example.com/team/service::
docker pull registry.example.com/team/service@sha256
~~~

Valid examples:

~~~text
docker pull registry.example.com/team/service:2.4.1
docker pull registry.example.com/team/service@sha256:<64-hex-digest>
~~~

When a hostname includes a port, the first colon after the hostname denotes the port; the next colon can separate the tag. Digests use the `@` symbol. When copying commands from CI or documentation, check for line breaks, quotes, and unset environment variables.

## 4. Authentication and Authorization Are Different

Two concepts are frequently confused:

- **Authentication:** the registry verifies who you are, via password, token, certificate, or another login mechanism.
- **Authorization:** the registry determines which actions that identity may perform on a repository, such as pull, push, delete, or tag management.

You can authenticate successfully yet still fail to pull a repository if the account lacks read permission. Conversely, an account with repository permissions will fail authentication if credentials are wrong or expired.

~~~text
Client
  |
  +--> Authentication
  |       |
  |       +-- valid credentials?
  |               |
  |               +-- No --> 401 / unauthorized
  |
  +--> Authorization
          |
          +-- Has pull permission on repository?
                  |
                  +-- No --> denied / 403
                  |
                  +-- Yes --> download manifest and layers
~~~

Some registries return combined messages like `pull access denied` or `requested access to the resource is denied`. When that happens, check the repository name, login identity, and pull permissions.

## 5. Logging In to a Docker Registry

Docker CLI supports logging in with:

~~~bash
docker login
docker login registry.example.com
~~~

The first command logs into Docker Hub by default. The second logs into the specified registry.

For accounts using a username and token, pass the token via `stdin` rather than putting it directly on the command line:

~~~bash
printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.com \
  --username "$REGISTRY_USER" \
  --password-stdin
~~~

`REGISTRY_TOKEN` and `REGISTRY_USER` should come from a secret manager or secure shell/CI environment. Never type tokens into shell history, commit them into scripts, or expose them in logs.

Verify login status by pulling an image the account is authorized to read. Docker CLI has no universal permission-check command across all repositories; an actual pull tests scoped access.

Logging out:

~~~bash
docker logout registry.example.com
~~~

For Docker Hub:

~~~bash
docker logout
~~~

Logging out removes stored credentials from the Docker CLI's storage mechanism. It does not revoke the token on the registry side. If a token is compromised, revoke/rotate it at the registry or identity provider.

## 6. Where Are Credentials Stored?

Docker CLI typically reads user configuration from the Docker config directory. On Linux this is usually:

~~~text
$HOME/.docker/config.json
~~~

On Windows it usually resides under the user profile directory in `.docker/config.json`. The `DOCKER_CONFIG` environment variable can override the config directory location.

The config file may contain references to a credential store or auth configuration. Without a credential helper/store, the `auth` field may simply be Base64-encoded data, not secure encryption. Never treat Base64 as secret protection.

Common credential storage mechanisms:

- `credsStore`: uses a default credential helper.
- `credHelpers`: selects a per-registry helper.
- `auths`: stores auth entries by registry; protection depends on the storage backend.
- Credential helper: delegates secret storage to a system backend such as a keychain or secret service.

Illustrative configuration example:

~~~json
{
  "credsStore": "desktop",
  "auths": {
    "registry.example.com": {}
  }
}
~~~

Do not copy this configuration blindly. Helper names depend on the operating system and installed tools. Do not share the entire `config.json`, as it may contain credentials or sensitive references.

### Docker Context and Credentials Have Different Scopes

A Docker context defines which daemon the CLI controls. Credentials are managed by the CLI under user config, while the daemon host connects to the registry to download images. When using a remote context, determine:

- Which account and Docker config is the CLI using?
- Which host is the daemon running on?
- Does the daemon host have proper DNS, proxy, and CA trust?
- Does the registry allow connections from the daemon host's network?

Check context:

~~~bash
docker context show
docker context ls
docker info
~~~

Do not assume pulls are happening locally if the context points to a remote daemon.

## 7. Using Tokens Instead of Passwords

Many registries recommend or require access tokens, personal access tokens, deploy tokens, or robot accounts instead of interactive passwords.

Tokens can carry scopes such as:

- Read/pull repository.
- Write/push repository.
- Delete artifacts.
- Manage projects or repositories.
- Read metadata.

Token issuance principles:

1. Use pull-only tokens if the workload only needs to download images.
2. Restrict access to specific repositories or projects.
3. Set expiration according to policy.
4. Maintain rotation and revocation procedures.
5. Do not use employee personal tokens as long-lived production credentials.
6. Use robot/service accounts for CI or runtimes when supported by the registry.
7. Monitor audit logs to see which tokens accessed repositories.

If `push` works while `pull` is denied, do not assume push permission always includes pull permission in every registry policy. Check the token's actual scopes.

## 8. Pulling Private Images from a Registry

A typical workflow:

~~~bash
docker login registry.example.com
docker pull registry.example.com/team/private-api:2.4.1
docker image inspect registry.example.com/team/private-api:2.4.1
~~~

For private repositories, the account needs read permission on the specific namespace/repository. An account with organization access may still be denied if it is not assigned to the target project.

Check:

- Is the logged-in account in the right organization?
- Is the repository private or requiring explicit membership?
- Does the token have read/pull scope?
- Is the token still valid and unrevoked?
- Does the registry enforce an IP allowlist or network restriction?
- Are the repository name case and namespace correct?
- Was the repository renamed, archived, or deleted?

If multiple accounts are used on the same machine, verify which credential is active for that registry. Re-logging in may overwrite the stored credential for the same hostname and affect other projects for that user.

## 9. Registries and Authentication Methods

Exact mechanisms depend on the service. The examples below illustrate command patterns; substitute your organization's actual region, tenant, project, and permissions.

### Docker Hub

~~~bash
docker login
docker pull docker.io/organization/image:version
~~~

Private repositories require an account or access token with read permissions. Docker Hub may enforce rate limits or pull quotas based on account tier and authentication state. Check the dashboard and registry messages if encountering `429` or quota notices.

### Amazon Elastic Container Registry (ECR)

ECR typically uses short-lived login tokens generated via the AWS CLI:

~~~bash
aws ecr get-login-password --region ap-southeast-1 |
  docker login \
    --username AWS \
    --password-stdin 123456789012.dkr.ecr.ap-southeast-1.amazonaws.com
~~~

Then pull:

~~~bash
docker pull 123456789012.dkr.ecr.ap-southeast-1.amazonaws.com/team/api:2.4.1
~~~

The AWS identity needs permission to fetch the authorization token and pull the corresponding layers/manifests. ECR login tokens expire; obtain a fresh token upon expiration. Verify account ID, region, repository URI, and IAM policy.

### Azure Container Registry (ACR)

You can log in via Azure CLI:

~~~bash
az acr login --name myregistry
docker pull myregistry.azurecr.io/team/api:2.4.1
~~~

The identity requires an appropriate pull role under the active ACR authorization model. Some registries use repository-level permissions or scoped tokens. Check tenant, subscription, registry name, and role assignments.

### Google Artifact Registry

Example configuring the credential helper:

~~~bash
gcloud auth configure-docker asia-southeast1-docker.pkg.dev
docker pull asia-southeast1-docker.pkg.dev/my-project/containers/api:2.4.1
~~~

The account needs artifact read permission in the project/repository. Verify the region hostname, project ID, repository name, and that the credential helper is configured for the right hostname.

### Self-Managed Registries

For Harbor, GitLab Container Registry, or private OCI registries, login typically looks like:

~~~bash
docker login registry.example.com
docker pull registry.example.com/project/image:tag
~~~

Depending on the platform, the username may be a personal username, deploy token, robot account, or service account name. The token needs registry/repository read permissions. Consult your instance's official documentation and avoid using admin-privileged tokens solely for pulling images.

## 10. Common Authentication Error Codes

### 401 Unauthorized

The registry has not accepted the identity or credentials. Common causes:

- Not logged in.
- Incorrect username or token.
- Token expired or revoked.
- Credential helper returning stale data.
- CLI sending credentials for a different hostname than the target registry.
- Registry requiring a token/challenge flow that the client cannot complete due to misconfiguration.

Resolution steps:

1. Confirm the registry hostname in the image reference.
2. Confirm the active Docker context and CLI user.
3. Log in to the exact hostname.
4. Use a fresh token with the required scope.
5. Test pulling a repository the account is known to have read access to.
6. Check clock skew if the registry uses time-bound tokens or certificates.

### 403 Forbidden or Denied

The identity may be authenticated, yet lacks permission for the action. Check roles, project membership, repository scopes, policies, and token permissions.

Some registries intentionally return `404` or `pull access denied` instead of `403` to avoid disclosing private repositories. Therefore, do not classify errors solely by HTTP status code.

### no basic auth credentials

The CLI found no matching credentials for the registry. You may not be logged in, the credential helper may be malfunctioning, `DOCKER_CONFIG` may point elsewhere, or a CI job may not be receiving secrets.

Verify config path:

~~~bash
echo "$DOCKER_CONFIG"
docker context show
~~~

If `DOCKER_CONFIG` is empty, Docker defaults to the user's standard config directory. Do not print the full config into CI logs for debugging, as that can expose credentials.

### incorrect username or password

Credentials were rejected. For token-based registries, verify the token is unexpired, of the correct type, and properly scoped. Avoid repeated retries with an old password if doing so could trigger account lockout.

## 11. Rate Limits, Quotas, and Pull Restrictions

Registries can throttle request counts or data transfer by IP, account, organization, or time window. Docker Hub and managed registries may apply different policies.

Common messages:

- `Too Many Requests`.
- `429 Too Many Requests`.
- `Rate limit exceeded`.
- `Quota exceeded`.
- `Pull rate limit`.

Mitigation:

- Authenticate with an authorized account instead of anonymous pulls when required by policy.
- Check account/organization quotas.
- Reduce repeated pulls using caching or a registry mirror.
- Avoid having every CI job re-download identical images when safe caching is available.
- Do not share an overly broad token just to bypass rate limits.
- Respect `Retry-After` headers when provided by the registry.
- Retry with bounded backoff instead of tight pull loops.

### Registry Mirrors and Caches

An internal mirror can offload upstream registries and make CI pulls more reliable. However, mirrors need synchronization procedures, digest verification, and update policies. Never use untrusted mirrors just to evade rate limits.

If pulling from a mirror fails, check whether the mirror has synced the tag/digest, whether its cache expired, and whether the mirror requires separate authentication.

## 12. DNS, Proxy, Timeout, and Registry Connectivity Errors

Messages like `connection timed out`, `no such host`, `temporary failure in name resolution`, or `connection reset` usually point to the network path from the pulling host to the registry.

Diagnostic checks:

~~~bash
nslookup registry.example.com
curl -I https://registry.example.com/v2/
~~~

The `/v2/` endpoint is commonly used to probe Registry API v2. A registry may respond with a `401` challenge when the endpoint is healthy and requires auth; a `401` here does not prove connectivity is broken.

Verify DNS and HTTPS from the daemon host, not just from inside a container shell. Docker Engine may run on another host if using a remote context or a Docker Desktop VM.

### Proxies

If the host requires an HTTP/HTTPS proxy to reach the internet, configure the proxy for the right components:

- Docker CLI or credential helpers if needed.
- Docker daemon host for pull operations.
- BuildKit builder if builds fetch base images.
- CI runners or deployment environments.

Shell proxy variables do not automatically apply to the Docker daemon. After changing daemon proxy settings, follow your system's reload/restart procedure and check daemon logs.

Never store proxy passwords in shared files or output. Use managed secret mechanisms and configuration controls.

### Firewalls and Allowlists

Some registries use separate hostnames for the API and blob storage/CDN. Allowlisting only the API hostname while blocking layer-download endpoints can allow manifest retrieval to succeed before failing on blob downloads. Consult the registry's networking documentation to configure complete allowlists, prefer HTTPS, and avoid unnecessarily broad outbound rules.

## 13. TLS and Certificate Errors

Errors such as `x509: certificate signed by unknown authority`, `certificate has expired`, or `certificate is valid for ...` generally point to the trust chain, hostname, or certificate validity.

Check:

- Does the hostname in the image reference match the certificate's SAN?
- Is the certificate unexpired?
- Does the daemon host trust the required internal CA?
- Is a TLS-inspecting proxy replacing certificates?
- Does the registry serve the full intermediate certificate chain?
- Is the system clock accurate?
- Which certificate directory is the Docker daemon reading?

For private registries using an internal CA, install the CA following your Docker Engine or runtime instructions on the daemon host. Do not disable TLS verification as a default fix. Configuring an insecure registry weakens endpoint verification and exposes credentials or images to interception/tampering.

Check the certificate from the host:

~~~bash
openssl s_client -connect registry.example.com:443 \
  -servername registry.example.com -showcerts
~~~

This requires OpenSSL. It shows the certificate chain and hostname handshake, though you must still cross-check the daemon's CA trust store.

## 14. Manifest and CPU Architecture Errors

An image may exist yet lack a manifest for the host's platform. For example, an image published only for `linux/amd64` on a `linux/arm64` machine.

Common message:

~~~text
no matching manifest for linux/arm64 in the manifest list entries
~~~

Check the host platform:

~~~bash
docker version
docker info --format '{{.OSType}}/{{.Architecture}}'
~~~

Inspect the manifest:

~~~bash
docker manifest inspect registry.example.com/team/service:2.4.1
~~~

If the image supports another platform, you can specify it on pull:

~~~bash
docker pull --platform linux/amd64 registry.example.com/team/service:2.4.1
~~~

Only select a different platform when the environment supports emulation or a compatible runtime and the application has been tested. Forcing `--platform` does not convert an `amd64` binary into `arm64`; it merely selects the corresponding manifest.

For multi-platform images, verify the manifest index and child platforms. If a registry mirror only caches one architecture, pulls may succeed on one machine and fail on another.

## 15. Docker Context, Daemon, and Where Pull Executes

One tricky root cause is when the CLI connects to a different daemon than the machine the operator is inspecting.

Check:

~~~bash
docker context show
docker context ls
docker info --format '{{.Name}}'
docker info --format '{{.DockerRootDir}}'
~~~

When the context targets a remote daemon:

- The daemon host must reach the registry over its own DNS/network.
- Proxy and CA trust must be configured on the daemon host.
- Pulled images are stored in that daemon's storage, not another local engine.
- Containers created from the image run on that daemon host.
- Credentials are supplied by the Docker CLI according to the version and client/daemon mechanism; inspect daemon logs if requests fail.

With Docker Desktop, the Linux daemon usually runs inside a Desktop-managed VM. Networking and certificate trust may differ from the Windows/macOS host shell. Use Desktop diagnostics and verify the active context.

## 16. Podman: Registry Login and Inspection

Podman provides comparable commands:

~~~bash
podman login registry.example.com
podman pull registry.example.com/team/service:2.4.1
podman images
podman image inspect registry.example.com/team/service:2.4.1
~~~

Podman credentials are usually stored per user via `containers-auth` configuration. Exact paths and behavior depend on version, `REGISTRY_AUTH_FILE`, and credential helper settings. Do not assume Podman shares Docker's config or credential store in all cases.

Logging out:

~~~bash
podman logout registry.example.com
~~~

With rootless Podman, storage and credential scope belong to the invoking user. Switching to `sudo podman` uses different storage and auth than rootless `podman`. Do not mix the two modes when troubleshooting missing images.

Check registry search/short-name resolution:

~~~bash
podman info --debug
~~~

Podman can apply short-name aliases and registry search configurations. For production, use fully qualified image references to prevent short names from resolving to unintended registries.

## 17. Pulling in CI/CD

In pipelines, pull failures often appear right before build or deploy steps. Causes include uninjected secrets, expired tokens, runners using the wrong context, or jobs lacking repository read access.

Example using secret environment variables:

~~~bash
printf '%s' "$REGISTRY_TOKEN" |
  docker login "$REGISTRY_HOST" \
    --username "$REGISTRY_USER" \
    --password-stdin

docker pull "$REGISTRY_HOST/$IMAGE_PATH:$IMAGE_TAG"
~~~

Variables must be sourced from the CI secret store. Never `echo` token values, never enable debug modes that print commands/environments containing secrets, and never save Docker configs with credentials as pipeline artifacts.

Best practices:

- Create dedicated service accounts or robot accounts for CI.
- Grant least-privilege pull access to build jobs and separate push access to release jobs.
- Set token expiration and rotate automatically.
- Use credential helpers or platform-supported secret injection.
- Clean up temporary credentials after jobs if runners are reused.
- Restrict runner access and protect caches.
- Pin base images by digest when reproducible builds are required.
- Record registry, repository, and digest in build metadata.
- Never allow external forks access to trusted pipeline secrets.

### Why Can My Laptop Pull While CI Fails?

Your workstation may already be logged in with credentials cached in the keychain. CI runners usually start from a clean environment. Verify that the login step runs before pull, secrets are injected into the specific job, and the token has scope for the target repository.

If the pipeline uses BuildKit or a remote builder, the builder may need proper credential forwarding to fetch base images or private dependencies. Verify the builder endpoint and its auth mechanism.

## 18. Distinguishing Pull Errors from Build Errors

Some errors appear during `docker build` even though the root cause is still failing to retrieve a base image:

~~~text
failed to solve: failed to resolve source metadata for ...
pull access denied
failed to authorize
failed to fetch anonymous token
~~~

Check the `FROM` line in the Dockerfile and test pulling the base image directly:

~~~bash
docker pull registry.example.com/team/base-runtime:2.4
~~~

If the standalone pull fails, focus on the image reference, registry access, and network. If standalone pull succeeds yet build still fails, check the BuildKit builder, build context, credential forwarding, platform, and builder proxy settings.

A successful `docker pull` on a host does not guarantee a remote builder shares the same credentials, DNS, or trust configuration.

## 19. Diagnostic Workflow by Error Message

~~~mermaid
flowchart TD
    A["docker pull fails"] --> B["Check full image reference"]
    B --> C{"Name and tag correct?"}
    C -->|No| D["Fix registry / namespace / repo / tag"]
    C -->|Yes| E["Identify context and daemon host"]
    E --> F{"Auth or permission error?"}
    F -->|401 / no credentials| G["Log in to right registry, check token"]
    F -->|denied / 403| H["Check repository scope and role"]
    F -->|404 / manifest unknown| I["Check tag, digest, and platform"]
    F -->|429| J["Check rate limit / quota / backoff"]
    F -->|DNS / TLS / timeout| K["Check network, proxy, and CA"]
    F -->|platform mismatch| L["Check manifest and architecture"]
    D --> M["Pull again and verify digest"]
    G --> M
    H --> M
    I --> M
    J --> M
    K --> M
    L --> M
~~~

Execution sequence:

1. Copy the exact pull command and complete error message.
2. Parse registry, namespace, repository, and tag/digest.
3. Confirm the Docker context and daemon host.
4. Check whether the image is public/private and verify repository status.
5. On `401`, log in to the right registry with valid, unexpired credentials.
6. On `denied`/`403`, verify pull permissions and scopes.
7. On `not found`/`manifest unknown`, verify tag, digest, and platform.
8. On `429`, check quotas, authentication, and backoff.
9. On DNS/TLS/timeout, check networking from the daemon host.
10. Pull again, record the digest, and inspect image metadata.

Do not change multiple layers at once. For instance, do not switch registries, disable TLS verification, and switch to an admin account in a single attempt; the result obscures the root cause and can degrade security.

## 20. Quick Error and Action Reference

| Error | Common Cause | First Action |
|---|---|---|
| `invalid reference format` | Invalid image name syntax | Check registry/repo/tag/digest |
| `repository does not exist` | Wrong namespace or repository | Cross-check official source |
| `manifest unknown` | Tag/digest does not exist | Verify tag and manifest |
| `pull access denied` | Private repository or missing permission | Log in and check pull permissions |
| `401 Unauthorized` | Missing/invalid/expired credentials | Re-login with a valid token |
| `403 Forbidden` | Disallowed by policy | Check role and scope |
| `no basic auth credentials` | No credentials for hostname | Check config/helper and login |
| `429 Too Many Requests` | Rate limit or quota exceeded | Check quota, backoff, caching |
| `no matching manifest` | Platform/architecture mismatch | Inspect manifest list |
| `no such host` | DNS resolution failure | Check daemon host resolver |
| `connection timed out` | Firewall, route, proxy, or slow registry | Check network and endpoint |
| `x509 certificate error` | Invalid CA/hostname/expiry | Fix trust chain, do not disable verify |
| `unexpected EOF / connection reset` | Network or proxy dropped connection | Check proxy, MTU, backend, and retry |
| `blob unknown / checksum mismatch` | Registry storage or transfer error | Retry cleanly and inspect registry |

## 21. Verifying After a Successful Pull

A successful pull only confirms the registry delivered an artifact matching the reference. Before using it in production, verify the exact digest and metadata.

List images:

~~~bash
docker image ls
~~~

Inspect image:

~~~bash
docker image inspect registry.example.com/team/service:2.4.1
~~~

View `RepoDigests`:

~~~bash
docker image inspect \
  --format '{{json .RepoDigests}}' \
  registry.example.com/team/service:2.4.1
~~~

Check architecture and OS:

~~~bash
docker image inspect \
  --format '{{.Os}}/{{.Architecture}}' \
  registry.example.com/team/service:2.4.1
~~~

When high integrity and provenance are required, verify the digest against release metadata, signatures, and provenance per policy. Do not rely solely on the tag shown by `docker image ls`.

## 22. Security Mistakes When Handling Credentials

Certain quick workarounds introduce greater risk than the original pull failure:

- Using an admin account instead of a pull-only service account.
- Placing tokens directly in a Dockerfile or image `ENV`.
- Passing passwords as CLI arguments that persist in shell history or process lists.
- Committing Docker config files containing auth into a repository.
- Printing the entire environment in CI logs.
- Using one non-expiring token across multiple environments.
- Disabling TLS verification or adding registries to `insecure-registries` without approval.
- Using untrusted credential helpers.
- Sharing tokens across developers, CI, and production.
- Failing to revoke tokens when personnel leave or runners are decommissioned.

If token exposure is suspected:

1. Revoke the token at the registry/identity provider.
2. Issue a new token with minimal scope.
3. Update the secret store and pipelines.
4. Remove old credentials from affected runners or machines.
5. Review registry audit logs.
6. Assess repositories and images for unauthorized pulls/pushes.
7. Document the incident according to organizational procedures.

## 23. Checklist Before Pulling Images in Deployment Environments

- [ ] Use a fully qualified image reference when the registry must be unambiguous.
- [ ] Double-check hostname, namespace, repository, and tag/digest.
- [ ] Verify the image source via official documentation or approved registries.
- [ ] Confirm the Docker context and daemon host performing the pull.
- [ ] Check the host's platform/architecture.
- [ ] Log in to the right registry before pulling private images.
- [ ] Use a token/service account with minimal pull-only permissions.
- [ ] Check token expiration and repository scope.
- [ ] Never pass credentials via command-line arguments or insecure logs.
- [ ] Verify the credential helper and Docker config path.
- [ ] Check rate limits, quotas, and retry policies.
- [ ] Verify DNS, proxy, firewall, and CA trust on the daemon host.
- [ ] Never disable TLS verification to bypass certificate errors.
- [ ] Verify manifest and digest after pulling.
- [ ] Record the digest in deployment metadata when reproducibility is required.

## Common Misconceptions

### "Pull access denied" always means a wrong password

It could be a private repository, wrong namespace, or an account lacking permissions. Check image reference, authentication, and authorization separately.

### Logging in successfully means permission to pull every repository

Login only authenticates identity. Pull permission also depends on organization, project, repository, and token scopes.

### Omitting the registry hostname lets Docker guess the right source

Docker defaults to its configured default registry. A short name can resolve to Docker Hub instead of an internal registry.

### 404 always means the repository does not exist

Registries may mask private repositories with `not found` errors. Verify permissions and repository names from official sources.

### Using `latest` fixes `manifest unknown`

`latest` may not exist or may point to an incompatible version. Choose a published tag and pin digests per policy.

### `docker login` always encrypts passwords securely

Without a credential helper/store, auth data in config may only be Base64-encoded. Use a proper credential helper or secret mechanism.

### If my local machine pulls fine, CI will definitely pull fine

CI may lack login, tokens, scopes, proxies, or credential forwarding to the builder. Verify the runner/builder's own environment.

### Adding an insecure registry is enough for TLS errors

Disabling TLS verification weakens endpoint authentication. Fix the CA trust, certificate chain, or hostname properly.

### 429 can be solved by retrying continuously

Aggressive retries can worsen quota exhaustion. Use backoff, authentication, caching, and check quotas.

### A successful pull proves the image is safe

Pull only confirms the artifact downloaded. Verify digests, signatures, provenance, SBOMs, and vulnerability scans per policy.

## Self-Check

1. What components make up a full image reference?
2. Why does `nginx:tag` typically resolve through Docker Hub?
3. How does authentication differ from authorization?
4. Why might a registry return `404` for a private repository?
5. What is the benefit of `docker login --password-stdin`?
6. What scope and lifetime should a pull token have?
7. How do `401`, `403/denied`, and `429` errors differ?
8. Why might credentials in Docker config not be securely encrypted?
9. When using a remote Docker context, which host's network and certificates must be checked?
10. What factors typically cause `no matching manifest`?
11. Why does a successful `docker pull` not guarantee a BuildKit remote builder can pull?
12. What should you check when encountering `x509: certificate signed by unknown authority`?
13. How can you reduce CI rate-limit hits while preserving control over image sources?
14. If a registry token is leaked, what steps must be taken?
15. Design a diagnostic workflow for a private-image pull failure in CI: verify reference, login, permissions, network, and digest.

By accurately classifying image name, authentication, authorization, quota, and connectivity errors, learners can restore pull workflows in a controlled manner, protect credentials, and ensure images come from the right registry before deploying containers.
