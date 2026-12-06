# Pull Failures Caused by Image Name, Authentication, Network, or Certificates

## 1. A Single `docker pull` Failure Message Can Mask Many Causes

In a Docker workflow, image retrieval usually happens before creating a container: directly via `docker pull`, indirectly when running `docker run`/`docker compose up`, or while BuildKit processes a `FROM` instruction. If the image cannot be pulled, the entire deployment halts before the application runs a single line of code.

For example:

```bash
docker pull registry.example.com/team/orders-api:1.4.2
```

The error message can originate from one of several layers:

- **Image name/reference:** invalid syntax, registry, namespace, repository, tag, or digest; nonexistent manifest; no matching platform variant.
- **Authentication and authorization:** not logged in, expired token, missing repository read permission, or denied by registry policy.
- **Network:** DNS resolution failure, proxy/firewall block, wrong routing/VPN, timeout, or unreachable registry mirror.
- **TLS and certificates:** untrusted CA, expired certificate, hostname mismatch, missing intermediate certificate, or TLS-inspecting proxy.
- **Other causes:** rate limiting, registry outage, full local disk, unreachable builder/daemon, policy denial, or incompatible manifest format.

Important point: **an error that looks like "pull access denied" does not prove the password is wrong**. A registry may return a vague message to avoid disclosing whether a private repository exists. Conversely, an HTTP `401` during the *auth challenge* step is often normal Registry API behavior, not a final conclusion that the pull failed.

```mermaid
flowchart TD
    A["docker pull IMAGE"] --> B["Parse image reference"]
    B --> C["Resolve registry / DNS / endpoint"]
    C --> D["TLS handshake and CA trust"]
    D --> E["Registry auth challenge / token"]
    E --> F["Authorize repository pull"]
    F --> G["Resolve tag/digest and platform"]
    G --> H["Download blobs/layers"]
    H --> I["Verify content, store in image store"]
    B -.->|"Invalid name"| X["Pull error"]
    C -.->|"DNS, proxy, timeout"| X
    D -.->|"x509"| X
    E -.->|"Login / token"| X
    F -.->|"Access denied"| X
    G -.->|"manifest unknown / platform"| X
    H -.->|"429, 5xx, disk / transfer"| X
```

**Learning objective:** diagnose with evidence rather than random trial-and-error; distinguish name/tag/digest, authentication vs. authorization, Docker daemon network vs. client network, and certificate errors; know the read-only inspection commands and safe runbooks for development, Docker Compose, BuildKit, and CI/CD.

## 2. Understand the Exact Image Reference Before Debugging the Network

A Docker image reference typically has the form:

```text
registry.example.com/team/orders-api:1.4.2
└─── registry ───┘└── repository ──┘└tag┘
```

Or by digest:

```text
registry.example.com/team/orders-api@sha256:<64-hex>
```

In practice, replace `<64-hex>` with the actual digest published by the registry. You cannot pull using a placeholder string.

| Component | Example | Meaning | Common mistakes |
|---|---|---|---|
| Registry hostname | `registry.example.com` | OCI/Docker Registry server to reach | Wrong host, nonexistent DNS, wrong port |
| Registry port | `registry.example.com:5000` | Registry service port if non-default | Forgot port, wrong scheme, or blocked by firewall |
| Repository path | `team/orders-api` | Namespace and repository name | Wrong org, typo, missing permission |
| Tag | `1.4.2` | Label pointing to a manifest/index | Tag not pushed yet, wrong case, mutated tag |
| Digest | `sha256:...` | Content-hash reference | Mistyped digest or repo lacks matching manifest |
| Platform | `linux/amd64`, `linux/arm64` | Platform selected from manifest/index | No image built for target architecture |

### 2.1. When Omitting Registry or Tag

Example:

```bash
docker pull alpine:3.20
docker pull docker.io/library/alpine:3.20
```

Normally, `alpine:3.20` is interpreted by Docker against Docker Hub and the official image default namespace. In contrast, `registry.example.com/team/alpine:3.20` asks Docker for an **entirely different repository**.

When no tag is specified, Docker defaults to `latest`. **`latest` is just a tag name**; it does not guarantee the newest, safest, or even an existing version. Some repositories only publish explicit version tags and have no `latest` tag at all.

### 2.2. Do Not Confuse Registry Port with Application Container Port

In:

```text
registry.example.com:5000/team/api:1.4.2
```

`5000` is the registry port Docker Engine connects to. It is **not** the HTTP port the API listens on inside the container. Pulling the image does not directly depend on the container's future `ports: "8080:80"` configuration.

### 2.3. Repository Names and Tags Have Strict Syntax Rules

Reasons a reference is rejected right at parsing:

- Whitespace or misplaced quotes concatenated into the reference.
- `/`, `:`, or `@` in invalid positions.
- Uppercase letters in the repository name when Docker requires lowercase.
- Putting `https://registry.example.com/team/api:1.0` where an image name goes; a URI with a scheme is not a valid Docker image reference.
- Leaving a trailing `:` (empty tag), or copying a trailing period/comma from documentation.

```bash
# Valid syntax example:
docker pull registry.example.com/team/api:1.4.2

# INVALID illustrative examples; DO NOT run:
# docker pull "https://registry.example.com/team/api:1.4.2"
# docker pull "Team/API:1.0"
```

`invalid reference format` is a sign to inspect the **actual image string** before investigating firewalls or certificates.

### 2.4. Nonexistent Tag Differs from Login Error

`manifest unknown`, `manifest not found`, or similar messages usually suggest the registry cannot find a manifest for the requested reference, though registry policy can still influence this. Conversely, `pull access denied` can mean the repository does not exist **or** you lack read permission.

To tell them apart, check the registry catalog/tags via an authorized tool or UI, verify the full name, and check login status. Never rely solely on one English error sentence to conclude "I must log in again."

## 3. Symptom-Based Error Identification

| Signal in message | Primary hypothesis | Next verification |
|---|---|---|
| `invalid reference format` | Reference syntax error | Path, characters, `:`/`@`, Compose variable |
| `repository name must be lowercase` | Repository path has uppercase | Normalize repository name per rules |
| `manifest unknown` / `manifest not found` | Tag/digest missing or unresolvable | Repo name, pushed tag, registry, permissions |
| `no matching manifest for linux/arm64` | Registry lacks a manifest for that platform | Check manifest list/index and `--platform` |
| `pull access denied` / `repository does not exist or may require 'docker login'` | Wrong repo or missing read permission | Login to right registry, permissions, repo path |
| `unauthorized: authentication required` | Missing/unused credentials | Auth flow, token, credential helper, registry host |
| `denied: requested access to the resource is denied` | Authenticated, but insufficient perms or policy block | `pull` scope, group membership, policy |
| HTTP `401` | May be initial auth challenge or final auth error | Inspect full exchange and token; don't conclude from one code |
| HTTP `403` | Usually authorization/policy denial | RBAC, repo visibility, network allowlist |
| HTTP `404` | Tag/repo absent or hidden by registry when unauthorized | Reference and registry policy |
| `toomanyrequests` / HTTP `429` | Rate limit/quota/policy or excessive requests | Registry account/quota, CI concurrency, retries |
| `lookup ... no such host` | Daemon/builder DNS cannot resolve hostname | Resolver, proxy, host, and Docker context |
| `i/o timeout` / `context deadline exceeded` | Network/proxy/registry slow or unreachable | DNS, TCP/TLS, firewall, registry status |
| `connection refused` | Target IP/port has no listening service | Registry endpoint and proxy routing |
| `proxyconnect tcp` / `407 Proxy Authentication Required` | Proxy unreachable or missing proxy auth | Daemon proxy, proxy credentials, allowlist |
| `x509: certificate signed by unknown authority` | CA chain not trusted by the connecting client | Registry/proxy CA, daemon trust store |
| `x509: certificate is valid for ..., not ...` | Certificate hostname/SAN mismatch | DNS, registry FQDN, certificate SAN |
| `certificate has expired or is not yet valid` | Cert expired/not yet valid or system clock wrong | NotBefore/NotAfter, NTP, chain |
| `unexpected EOF` / `TLS handshake timeout` | Connection dropped, proxy/MTU/TLS/registry error | Failure step, network, proxy, registry logs |
| `no space left on device` | Image store/host out of space or inodes | Docker Root Dir, disk, quota; do not prune blindly |
| HTTP `500`/`502`/`503` | Registry/mirror/proxy error | Registry health and upstream logs, retry with backoff |

**This table provides hypotheses, not a 1-to-1 error-to-cause map.** For instance, `context deadline exceeded` could happen during DNS, TLS handshake, layer download, proxy, or registry itself; find the **last step that succeeded**.

## 4. First 5 Minutes: Collect Evidence Before Fixing

A safe workflow starts with **reading state and bounded reproduction**.

### 4.1. Confirm the Exact Command and Reference

Record (redacting sensitive values):

1. Full command **without passwords/tokens**.
2. Registry hostname, repository path, tag, or digest.
3. Target OS/architecture and platform.
4. Timestamp, error message, and request ID if returned by the registry.
5. Whether the command originated from `docker pull`, `docker compose pull`, or `docker buildx build`.

In pipelines, inspect the **image reference after variable interpolation**. An empty variable like `IMAGE_TAG` can turn `repo:<tag>` into `repo:` and cause a syntax error unrelated to networking.

### 4.2. Verify Which Docker Engine Is Actually Used

```bash
docker context show
docker context ls
docker version
docker info --format 'Engine={{.Name}} OS={{.OSType}} Architecture={{.Architecture}}'
```

If `docker version` shows no Server or fails to connect to the daemon, that is a **Docker Engine connection error** to resolve before blaming the registry.

Critical when using a remote Docker context:

- Docker CLI runs on the laptop, but Docker Engine may reside on a server.
- `docker pull` instructs the **target Engine** to download the image; network, CA trust, and proxy at the daemon/builder may differ from your laptop.
- Docker Desktop typically runs its Engine inside a Desktop-managed Linux/VM environment.

Never use the fact that your laptop browser opens the registry URL as proof that a remote daemon can pull from it.

### 4.3. Compare a Known Public Image vs. the Target Image

```bash
# If you have Internet/registry access and permission to pull:
docker pull docker.io/library/alpine:3.20

# Replace with the actual reference being debugged:
docker pull registry.example.com/team/orders-api:1.4.2
```

Diagnostic comparison:

| Public Alpine | Target image | Investigation hint |
|---|---|---|
| Pull succeeds | Fails `unauthorized` | Likely credentials/repository/policy for target registry |
| Pull succeeds | Fails `manifest unknown` | Check tag/digest and repo name; host DNS is probably not broken |
| Both fail DNS/timeout | Both unreachable | Check daemon networking/proxy/DNS/egress |
| Alpine fails `429` | Private registry still pulls | Likely Docker Hub-specific rate limit |
| Both fail `x509` | Possible TLS inspection proxy/CA issue on Engine | Check certificate chain per registry |

This is only an **isolation signal**, not absolute proof. Two registries may have different routing, proxies, ACLs, and availability.

### 4.4. Keep Configuration Unchanged Until the Cause Is Clear

In the first 5 minutes, **do not**:

- Add the registry to `insecure-registries` just to bypass x509.
- Edit `/etc/docker/daemon.json` or restart a production daemon without a change plan.
- Run `docker system prune -a` hoping to fix login or timeout errors.
- Pass passwords on the command line or post error logs containing tokens publicly.
- Switch to a similarly named registry/image without verifying its publisher.

Prefer a **reversible** investigative path that minimizes system changes.

## 5. Branch A — Wrong Image Name, Tag, Digest, or Platform

When the reference is wrong, fixing networking or logging in repeatedly will rarely help. Start by asking: **"Are this registry and repository the exact ones published by the pipeline?"**

### 5.1. Compare References Between Build and Deploy

A release might be built with:

```bash
# Example pipeline syntax; do not actually push without authorization.
docker buildx build \
  -t registry.example.com/team/orders-api:1.4.2 \
  --push .
```

Yet the Compose file specifies:

```yaml
services:
  api:
    image: registry.example.com/teams/orders-api:1.4.2
```

`team` and `teams` are **two different repository paths**. The error may appear as not-found or login-required, yet changing passwords cannot fix a typo. Likewise, `orders-api:1.4.2` on Docker Hub is not `registry.example.com/team/orders-api:1.4.2`.

Comparison checklist:

1. Are registry hostname and port exact?
2. Is the namespace/team/organization right?
3. Are repository spelling and hyphens exact?
4. Was the tag pushed successfully, or did CI stop before pushing?
5. Are there tag suffix conventions for environment, branch, commit, or platform?
6. Which variables interpolate into the reference, and could one be empty or malformed?

### 5.2. Distinguish Mutable Tags from Digests

```text
registry.example.com/team/orders-api:1.4.2
registry.example.com/team/orders-api@sha256:<ACTUAL_DIGEST>
```

A tag is a label pointing to an image manifest/index in the registry at lookup time; it can be retargeted if policy permits. A `sha256:...` digest identifies the content of a manifest or image index, though it **does not by itself verify the publisher**.

If the pipeline records the digest of a tested artifact, deploying by digest reduces the risk of a tag shifting between build and deploy:

```yaml
services:
  api:
    image: registry.example.com/team/orders-api@sha256:<VERIFIED_DIGEST>
```

This is a template; the digest must come from release metadata/registry and be verified per policy. `manifest unknown` when pulling by digest can happen because the digest was mistyped, the repository lacks that object, the artifact was deleted/garbage-collected, permissions differ, or a registry/mirror altered storage.

### 5.3. Inspect Manifest/Index on the Registry

If Docker Buildx is available:

```bash
# Requires registry access; replace with actual tag.
docker buildx imagetools inspect \
  registry.example.com/team/orders-api:1.4.2
```

This can reveal the digest and platform manifests returned by the registry. If it fails with `unauthorized`, you cannot conclude the tag is missing yet; fix permissions first. If output shows only `linux/amd64`, you have evidence of platform coverage.

Do not equate `docker image inspect .Id` with a registry manifest/index digest. `.Id` normally represents the image config digest in the local store, whereas the manifest/index digest represents a different object. `RepoDigests` also depends on local image store state and how the image was pulled.

### 5.4. `no matching manifest` Is an Architecture Problem

Suppose the Engine runs `linux/arm64` while the registry only hosts a `linux/amd64` image. A default pull can fail with:

```text
no matching manifest for linux/arm64/v8 in the manifest list entries
```

Check the Engine:

```bash
docker info --format 'OS={{.OSType}} Arch={{.Architecture}}'
```

Check platforms on the registry via `imagetools inspect` (if available and permitted), then decide:

- **Preferred:** publish an image for the actual platform via a tested multi-platform pipeline.
- **Experimental:** specify `docker pull --platform linux/amd64 ...` if that manifest exists. Being able to pull **does not guarantee it will run** on arm64 without compatibility/emulation support.
- **Not a fix:** `--platform` cannot synthesize a manifest the registry lacks, nor guarantee cross-architecture binary correctness.

```bash
# Only when the registry actually has a linux/amd64 image.
docker pull --platform linux/amd64 \
  registry.example.com/team/orders-api:1.4.2
```

### 5.5. Avoid "Fixing" by Switching to an Arbitrary Image

If `api:1.4.2` does not exist, do not blindly swap in `api:latest` just to make deployment succeed. You might run an untested build or one incompatible with the database schema.

The right path is checking the release pipeline, approved tag/digest, registry permissions, and artifact retention; if the release was never pushed, complete the release workflow.

## 6. Branch B — Registry Authentication and Authorization

**Authentication** answers "who are you?" **Authorization** answers "is that identity allowed to `pull` this repository?" An identity can log in successfully and still be denied access to a private image.

### 6.1. Distinguish `docker login` from `docker pull`

```bash
# Private registry, may prompt interactively for username/password/token:
docker login registry.example.com

# Registry on a custom port:
docker login registry.example.com:5000
```

`docker login` authenticates against the **registry host**, without an `https://` scheme or `/team/orders-api` path. For Docker Hub, CLI versions and account policies may support browser login or username/token flows.

A successful login only proves credentials were accepted for that flow; it **does not prove read access to every repository** in the registry.

### 6.2. Tokens and Least Privilege

Registries may use:

- Personal accounts or service/robot accounts.
- Access tokens / personal access tokens.
- Short-lived tokens exchanged via CI/OIDC.
- OAuth/OIDC/SSO or repository-scoped registry tokens.

In the standard Registry HTTP API model, a token can carry a scope like:

```text
repository:team/orders-api:pull
```

A token with only `push` or access only to `team/another-api` may fail to pull `team/orders-api`. Expired, revoked, missing package-read permissions, or missing team membership also cause failures.

**Principle:** grant `pull` permission on the exact repository to the deploy identity; reserve `push` for release pipelines that need write access. Never grant broad admin/owner rights just to clear `unauthorized`.

### 6.3. Never Put Passwords/Tokens on the Command Line or in Logs

For automation, Docker supports `--password-stdin`:

```bash
# TEMPLATE: secret file/pipe must be provisioned securely by a secret manager.
# Never commit, print, or place tokens in command-line arguments.
cat /secure/runtime/registry-token |
  docker login registry.example.com \
    --username ci-pull-bot \
    --password-stdin
```

The path `/secure/runtime/registry-token` is an **illustrative placeholder**; replace it with your CI's real secret mechanism. Using stdin keeps tokens out of command arguments visible in process lists or shell history, though credentials must still be protected wherever stored/provisioned.

Avoid:

```text
docker login -u admin -p MY_SUPER_SECRET_PASSWORD registry.example.com
```

This is an anti-pattern, **not a command to run**. If a token appears in CI logs, chat, or tickets, follow your organization's revoke/rotate procedure—do not just delete the log line and assume it is safe.

### 6.4. CLI Credentials and Daemon Networking Are Two Separate Layers

Docker CLI typically manages registry authentication in client config and a **credential helper/store** under the caller's profile, such as `~/.docker/config.json` or the path in `DOCKER_CONFIG`.

When User A logs in, User B or a different CI runner **does not automatically share A's credentials**. Similarly:

- Running `docker login` under a personal shell account does not automatically help a CI service using a different user's `DOCKER_CONFIG`.
- Running `sudo docker pull` can use a different credential lookup path than non-sudo `docker pull`, depending on how CLI and environment are invoked.
- A remote daemon performs the network request while credentials are sent by the Docker client per API mechanics; inspect both client auth context and daemon networking.
- Buildx may use a separate builder; registry auth also depends on the build client/session, builder, and driver.

Never read aloud or share an entire client config file if it holds decodable tokens or credential helper details. In a ticket, state only **whether a credential is present and whether the registry host matches**, without revealing secrets.

### 6.5. Why Authorization Still Fails After Login

If `docker login registry.example.com` succeeds yet pull still fails:

1. **Wrong repository path**: account has `team-a` access while pulling `team-b`.
2. **Wrong registry hostname/port**: logged into `registry.example.com` while pulling `registry.example.com:5000`; those can be separate auth scopes/entries.
3. **Token lacks `pull` scope**: has push or metadata access but lacks repository read.
4. **Namespace/package visibility policy**: repository exists privately and requires team membership or explicit grant.
5. **CI uses a different identity**: deploy job and build job use different service accounts.
6. **Additional registry policies**: IP allowlists, tag restrictions, vulnerability gates, geo rules, quotas, or organization state.
7. **Credential helper failure**: CLI cannot retrieve saved credentials or the helper fails in a headless runner.

Diagnose by **host + repo + identity + scope + policy**, rather than retrying `docker login` with ever-higher privileged passwords.

### 6.6. HTTP 401 Can Simply Be the First Step of the Registry API

In Docker Registry v2, a client may request `/v2/` and receive `401 Unauthorized` with a `WWW-Authenticate` header telling it where to obtain a scoped token. The client then requests a token for that scope and retries authenticated.

Therefore:

```bash
# Inspect HTTP headers/TLS only; DO NOT send credentials.
curl -I https://registry.example.com/v2/
```

Receiving `401` with a valid auth challenge can confirm the **registry endpoint is responding**, not that the registry is broken. If `docker pull` still ultimately fails `unauthorized`, inspect the token, scope, and policy.

### 6.7. 403, 404, and Repository Concealment

One registry may return `403 Forbidden` when an authenticated identity lacks read rights. Another registry may return `404 Not Found` for private resources so it does not disclose their existence.

Do not treat the distinction between HTTP 403 and 404 as a technique to enumerate other people's repositories. In an authorized troubleshooting case, check with the owner/pipeline to confirm the exact repository/tag and `pull` permission.

## 7. Branch C — DNS, Routing, Proxy, Firewall, and Registry Mirrors

Network errors must be investigated from the location **actually sending requests to the registry**, not solely from the operator's terminal.

### 7.1. Different Network Paths Are Possible

```mermaid
flowchart LR
    U["Laptop / CI CLI"] -->|"Docker API"| D["Docker Engine host"]
    D -->|"DNS/TCP/TLS"| R["Registry"]
    U -->|"docker buildx build"| B["Separate Buildx builder"]
    B -->|"DNS/TCP/TLS"| R
    D --> P["Corporate proxy / registry mirror"]
    P --> R
```

`docker pull` typically connects to the registry from the daemon/Image service. BuildKit can run inside the daemon or in a `docker-container`/remote builder, so `FROM` can fail in the builder even when direct `docker pull` succeeds.

**An unrelated application container having working DNS does not prove the daemon's DNS works.** Adding `dns: 8.8.8.8` to a Compose service usually cannot fix an error occurring when the daemon pulls an image **before the container even exists**.

### 7.2. Test Name Resolution on the Right Host

On the **Linux host of the Docker Engine**, or the corresponding host/builder if authorized:

```bash
# Read-only commands. Run where the connection to the registry actually originates.
getent hosts registry.example.com
nslookup registry.example.com
```

Not every host has both `getent` and `nslookup`. Compare results against DNS policy, private DNS zones, VPNs, and approved proxies. On Windows, you can use `Resolve-DnsName` and `Test-NetConnection` in PowerShell.

If a hostname only resolves over VPN, verify whether the **Engine host/builder uses that VPN or private DNS**. Private registry names are often unknown to public DNS.

### 7.3. Test HTTP/TLS Endpoint and Interpret Output Correctly

```bash
# Run from the connecting host; do not send tokens.
curl -I --connect-timeout 5 https://registry.example.com/v2/
```

Interpret results carefully:

- `200 OK` or `401` with `WWW-Authenticate` can be evidence the registry API is responding.
- `Could not resolve host` points to DNS/endpoint.
- `Connection timed out` can be firewall/routing/proxy, not only a down registry.
- `SSL certificate problem` leads to the certificate trust branch.
- HTTP `407` points to proxy authentication.
- `301`/`302` requires checking whether the redirect target is legitimate or modified by a proxy—do not automatically forward credentials to an unfamiliar host.

A single HTTP request from the host still **does not test the entire pull flow**: blobs may be downloaded from a CDN/redirect endpoint requiring separate firewall egress.

### 7.4. Docker Daemon Proxy Differs from Terminal Proxy

In corporate networks, your laptop may have `HTTPS_PROXY` set, while the Docker daemon is a separate service with its own environment and proxy settings.

Possible configuration locations:

- Daemon proxy settings via the Engine version's supported configuration.
- Service manager environment, such as a systemd drop-in on rootful Linux.
- Docker Desktop proxy settings.
- Dedicated configuration for a BuildKit builder or CI runner.

If the proxy requires authentication, never place passwords directly into tickets, public `daemon.json` files, or debug output. Use secret storage and appropriate operational controls.

`NO_PROXY` must accurately reflect **internal registries**, service endpoints, and how tools parse hostnames/domains; overly broad entries can misroute traffic. Never bypass an enterprise proxy simply because a `curl` from your laptop succeeds.

### 7.5. Registry Mirrors and Machine-to-Machine Differences

A Docker daemon can configure mirrors for certain pull paths, such as Docker Hub. When a mirror has an outage or stale content, pulls can fail even while the upstream registry is healthy. Docker Desktop and CI builders may also use different pull paths.

Check:

```bash
docker info
```

Inspect sections on registry mirrors, HTTP/HTTPS proxies, and Docker Root Dir if shown. **Review and redact sensitive info** before sharing output. Do not modify `registry-mirrors` or restart the daemon during triage without change approval.

### 7.6. Timeouts, MTU, and Layer Downloads

Identify which phase failed:

1. Resolving the registry hostname.
2. TCP connection to 443/custom port.
3. TLS handshake.
4. Fetching token/manifest.
5. Downloading layer blobs, potentially from another CDN/redirect.

If the manifest succeeded yet layer downloads hang or hit `unexpected EOF`, investigate firewalls, proxy body-size/idle timeouts, CDN egress, VPN MTU, packet loss, disk, or rate limiting. Do not conclude "DNS is broken" just because the command eventually returned `context deadline exceeded`.

### 7.7. Scoped, Rollback-Ready Network Fixes

Changing host-wide DNS, daemon proxy config, or firewall rules affects all containers. Therefore:

- Record before/after hostnames, IPs, latency, and error messages.
- Confirm which registry/auth/CDN endpoints the host/builder needs egress to.
- Test broad changes in a controlled environment first.
- Have config backups, an approver, and a rollback plan.
- Never use `network_mode: host` or `--privileged` on containers just to experiment with pull fixes.

## 8. Branch D — TLS, x509, and Certificate Chains

An HTTPS registry proves server identity via certificates and a **CA trust chain**. If the TLS handshake fails trust checks, Docker stops before verifying tokens or manifests.

### 8.1. Key TLS Error Categories

| Message | Suspicion | Proper fix |
|---|---|---|
| `x509: certificate signed by unknown authority` | Internal/proxy CA not trusted or missing intermediate | Install proper CA chain from trusted PKI on Engine/builder |
| `certificate is valid for X, not Y` | Registry hostname missing from SAN | Fix hostname or issue cert with matching SAN |
| `certificate has expired or is not yet valid` | Cert expired/not yet active or clock skewed | Check NTP time and renew cert/chain |
| `remote error: tls: handshake failure` | Incompatible TLS policy/version/cipher/certificate | Check server/proxy and daemon/client logs |
| `server gave HTTP response to HTTPS client` | Plain HTTP endpoint where HTTPS expected, or misconfigured proxy | Fix endpoint/TLS; do not disable verification |
| `tls: first record does not look like a TLS handshake` | Returned traffic is not valid TLS | Check scheme, port, reverse proxy, and firewall |

**Never use `curl -k`, `--insecure`, or `insecure-registries` as a default "fix."** They disable or weaken TLS verification, opening the door to registry spoofing/MITM and pulling untrusted images.

### 8.2. Inspect the Certificate and Hostname at the Real Endpoint

If OpenSSL is available and you are authorized to inspect:

```bash
# Inspect the certificate chain served by the real endpoint.
openssl s_client \
  -connect registry.example.com:443 \
  -servername registry.example.com \
  -showcerts
```

Check `subjectAltName`, issuer, validity dates, intermediate chain, and verification status. `-servername` is critical when the registry uses SNI and one IP serves multiple hostnames.

You can test against a specific CA obtained through trusted channels:

```bash
# CA path is an example: use your organization's official CA file.
curl --cacert /path/to/corporate-root-ca.crt \
  -I https://registry.example.com/v2/
```

If it returns HTTP 401, TLS likely succeeded and the Registry API is requesting authentication. That differs from an `x509` failure; do not confuse HTTP authentication with TLS trust.

### 8.3. Providing a CA for a Registry on Linux Docker Engine

For HTTPS registries using a private CA, Linux Docker Engine supports per-registry CA configuration by hostname/port, for example:

```text
/etc/docker/certs.d/registry.example.com:5000/ca.crt
```

This path **illustrates the directory structure**; no real file exists in the lab. The folder name must match the registry endpoint the daemon uses; for default HTTPS ports, naming rules can differ from endpoints with custom ports.

Proper process:

1. Obtain the valid **CA certificate** and chain from the PKI/registry owner over an authenticated channel; never blindly download a cert from an untrusted endpoint and mark it trusted.
2. Identify where Docker Engine is pulling: Linux rootful, rootless, Desktop VM, or a separate builder.
3. Install the CA into the corresponding trust store/config path **per your Engine version's documentation**.
4. Verify hostname/SAN, expiry, permissions, and chain.
5. Restart/reload only if the platform requires it and a change plan is approved.
6. Re-pull the verified image name and permissions without lowering TLS verification.

Docker Desktop and rootless Docker may have their own trust mechanisms, file locations, and restart steps; **never blindly copy** rootful Linux paths onto macOS/Windows or another user account.

### 8.4. Distinguish Docker API TLS from Registry TLS

Two separate connections:

```text
CLI ── (Docker API TLS/SSH, if configured) ──► Docker daemon
Docker daemon / builder ── (registry HTTPS/TLS) ──► Registry
```

If `docker version` reports a TLS error reaching the Docker API, check `DOCKER_HOST`, context, and CLI–daemon certificates. If `docker version` works yet `docker pull` reports `x509` accessing `registry.example.com`, inspect the **TLS chain to the registry**.

`tlscacert` options in Docker daemon/client endpoint configs do not automatically trust private CAs for arbitrary registries. Know **which connection failed verification**.

### 8.5. TLS-Inspecting Proxies Can Alter the Issuer

On some networks, HTTPS traffic passes through an enterprise TLS inspection proxy. The client may receive a certificate issued by an internal CA rather than the registry's public CA. If policy permits this setup, Docker Engine/builders must have a valid trust chain for that CA.

Never trust an unfamiliar issuer just because the proxy "looks corporate." Confirm with the security/network team, verify the thumbprint or CA via official channels, and apply audited certificate management.

## 9. Branch E — Rate Limits, Registry Errors, and Local Disk Space

Not every pull error belongs to the first four branches. Even with valid naming, auth, DNS, and TLS, you still need to analyze request/layer transfers or local image store state.

### 9.1. HTTP 429 Is a Quota/Policy Issue

A registry may rate-limit pulls by account, IP, token, service tier, or policy. CI runners sharing one public IP can hit quotas even if each pipeline pulls only a few times.

Sound measures:

- Read quota messages/`Retry-After` if provided; identify **which identity or IP** is being limited.
- Use authorized identities rather than creating multiple accounts to bypass quotas.
- Reduce redundant pulls, use policy-approved caching/mirrors, and manage concurrency.
- Use retries with **exponential backoff, jitter, and an overall deadline** for properly classified transient errors.
- Upgrade/provision approved quotas/tiers when workload demand requires it.

Avoid looping:

```text
while pull fails:
    immediately retry forever
```

That pattern creates retry storms, worsens registry/mirror overload, and hides quota root causes.

### 9.2. HTTP 5xx, 502/503, and Registry Outages

`500`, `502`, and `503` usually call for checking the registry service, reverse proxy, object storage, or upstream cache. Record:

- Registry hostname, **token-redacted** request path, timestamp, and correlation/request ID.
- Whether multiple repositories/namespaces are affected.
- Whether the manifest request succeeded while blob downloads failed.
- Mirror/registry status and recent infrastructure changes.

During provider outages, proper image retention and **availability of already-released digests** reduce pressure to fall back to unverified tags.

### 9.3. Local Image Store Out of Disk or Inodes

`docker pull` downloads manifests/layers and writes them into the image store. `no space left on device` can come from disk space, quotas, inodes, or filesystem/container runtime limits—not a registry fault.

Observation commands:

```bash
docker system df
docker info --format 'DockerRootDir={{.DockerRootDir}} Driver={{.Driver}}'

# Only on a Linux host with permission to read the corresponding filesystems:
df -h
df -i
```

`docker system df` gives an overview of Docker object usage, not total host disk usage. **Never run `docker system prune -a --volumes`** on a shared machine: it can delete critical image caches, containers, and volumes. Use retention policies, inventories, and backups before cleanup.

### 9.4. Layer Transfer Failure vs. Digest Verification Failure

Under OCI content-addressing, blobs are identified by digest. When downloaded content differs from the expected digest, the runtime rejects the artifact. Causes include transfer corruption, proxy/cache content modification, or registry/storage faults.

**Never "fix" this by disabling digest verification.** Inspect registry storage, CDN/proxy, mirror, and error logs; when retrying, use a trusted delivery path and verified release digest reference.

## 10. Why `docker pull` Succeeds While Compose or BuildKit Fails

The root difference is **execution environment, credentials, image reference, or builder**.

### 10.1. Docker Compose Interpolates Images Differently Than Expected

Example Compose:

```yaml
services:
  api:
    image: registry.example.com/team/api:1.4.2
  worker:
    image: registry.example.com/team/worker:1.4.2
```

Another environment might use Compose overrides, `.env`, or CI variables to swap versions, registries, or image names. Always inspect the **final resolved result**:

```bash
# In the exact project directory, with the same -f / -p flags as the real command:
docker compose config

# Compose versions supporting this option:
docker compose config --images
```

`docker compose config` can display interpolated values including sensitive environment variables, so **never share raw output containing secrets**.

After verifying the image:

```bash
# Pull only the api service of the current project:
docker compose pull api
```

If `docker pull registry.example.com/team/api:1.4.2` succeeds while `docker compose pull api` fails, compare the effective Compose config, Docker context, credential/environment differences, and per-request responses. Do not conclude Compose "doesn't support private registries."

### 10.2. `docker compose up` Can Trigger Unexpected Pulls

`docker compose up` may pull missing images or pull according to configured pull policy; it may also build images when a service defines `build`. Thus a pull failure during `up` must be traced to **which service, which image, and whether it was a pull or a build**.

```yaml
services:
  web:
    build:
      context: .
      dockerfile: Dockerfile
    image: team-web:local
```

Even when `team-web:local` is a local build output, the Dockerfile might have `FROM python:3.13-alpine`, requiring BuildKit to resolve/pull the **base image**. Failing while resolving `FROM` does not mean the registry hosting `web`'s final image is broken.

### 10.3. BuildKit May Run on a Separate Builder

With Buildx:

```bash
docker buildx ls
docker buildx inspect
```

These inspect the currently selected builder. If the builder runs in a container or remote host, its DNS, proxy, CA trust, and registry reachability can differ from the default Docker daemon.

Example BuildKit log:

```text
failed to solve: failed to resolve source metadata for
docker.io/library/python:3.13-alpine
```

Still classify along branches A–E: wrong tag/platform, auth, DNS, TLS, rate limit, or registry outage. `failed to solve` is the **build pipeline** message, not the root cause without the underlying error lines.

**Do not create or bootstrap new builders on production** just to observe; commands with `--bootstrap` can spin up builder resources. Read existing state first and use a test environment when switching builders.

### 10.4. `Dockerfile FROM` and Base Image Policy

```dockerfile
FROM python:3.13-alpine
WORKDIR /app
COPY app.py /app/app.py
CMD ["python", "/app/app.py"]
```

This Dockerfile is a **structural example** requiring `app.py` to build. If BuildKit fails to pull the base image, check Docker Hub access, platform, builder credentials, and mirrors. Do not blame Python source code before the base image resolves.

For critical releases, pin base images to an approved digest:

```dockerfile
# Template: replace digest with a real, verified value.
FROM python:3.13-alpine@sha256:<ACTUAL_DIGEST>
```

Digest pinning reduces the risk of mutable tags shifting, but **it does not grant pull permissions**, install CAs, or fix networking.

### 10.5. CI Runners and Operators Use Different Credentials

A successful `docker login` on your personal machine does not guarantee:

- The CI runner has credentials in the right user/`DOCKER_CONFIG`.
- The CI token is still valid when the job runs.
- Both deployment and build runners have repository permissions.
- A remote Buildx builder can reach the registry/private CA.
- The registry service account has been granted access to a new package.

A pipeline should explicitly verify: **which job identity**, **which registry endpoint**, **which repository**, **which token scope**, and **where the builder/Engine runs**.

### 10.6. Never Use "Ignore Pull Errors" as a Production Fix

Some Compose/automation options allow ignoring pull failures or continuing when an image cannot be downloaded. While useful in narrow cases, that **never resolves the root cause** and can leave deployments running stale cached images or missing services.

Release pipelines should fail clearly when an approved image digest cannot be fetched or provenance/permissions fail, unless an explicitly designed and approved fallback procedure exists.

## 11. Safe Lab: Induce Controlled Errors and Isolate Them

This lab is intended for a personal Docker Engine or development environment. **Do not modify `daemon.json`, restart the daemon, alter registry policies, delete images/volumes, or enter secrets.**

Some examples may fail for different reasons if your machine lacks Internet access or has special proxy/DNS rules. Reading the **actual error** and comparing it against hypotheses—rather than forcing exact verbatim strings—is the goal.

### 11.1. Preflight

```bash
docker context show
docker version
docker info --format 'OS={{.OSType}} Arch={{.Architecture}}'
```

If Docker Engine is unreachable, stop the lab here; do not analyze registries while the CLI–daemon link is down.

### 11.2. Exercise A — Invalid Reference

```bash
# Intentionally INVALID: https:// scheme is not valid image reference syntax.
docker pull 'https://registry.example.com/team/api:1.0'
```

Expected: rejected during reference parsing (or equivalent error depending on CLI/version). This is an **image string fix**, not a DNS or registry permissions issue.

### 11.3. Exercise B — Nonexistent Tag in a Public Repository

```bash
# Illustrative tag chosen to avoid colliding with real releases.
docker pull docker.io/library/alpine:tag-lab-does-not-exist-999999
```

When the registry is reachable and not rate-limited/policy-blocked, expect an error like `manifest unknown` or tag not found. If you get `no such host`, `x509`, `429`, or `unauthorized`, address that layer **before concluding the tag is missing**.

Do not substitute an arbitrary private organizational repository just to "check if it exists."

### 11.4. Exercise C — Intentionally Invalid Registry Hostname

```bash
# .invalid is a reserved top-level domain for invalid examples.
docker pull registry.example.invalid/lab/demo:1.0
```

Normally, name resolution fails, leading to `no such host` or equivalent. In environments with special DNS/proxies, symptoms may vary. Either way, the lab shows that a **wrong registry hostname** fails before auth and manifest lookup.

Never alter host-wide DNS settings just because `.invalid` fails to resolve: that failure is **intentional**.

### 11.5. Exercise D — A Pull Expected to Succeed

```bash
docker pull docker.io/library/alpine:3.20
docker image inspect docker.io/library/alpine:3.20 \
  --format 'ImageID={{.Id}} RepoDigests={{json .RepoDigests}}'
```

If it succeeds, you have evidence this Engine can reach Docker Hub and store images. If it fails, classify the message using Section 3's table—do not assume the environment is broken just because the lab says "expected to succeed."

`docker image inspect` reads **local metadata**; it does not replace verifying image signatures/provenance.

### 11.6. Exercise E — Platform Different from the Engine Platform

With a multi-platform image that has the corresponding manifest:

```bash
# Specify platform for testing; does not require running the image.
docker pull --platform linux/amd64 docker.io/library/alpine:3.20
```

This demonstrates that pull can select a specific architecture's manifest. Pulling a `linux/amd64`-only image onto a `linux/arm64` Engine via `--platform linux/amd64` **does not guarantee it can execute** without runtime emulation support. To check available platforms, use `docker buildx imagetools inspect` when available and permitted.

### 11.7. Self-Check Results Instead of Random Fixes

| Experiment | Target fault category | What NOT to change |
|---|---|---|
| Reference with `https://` | Image name syntax | Login, CA, firewall |
| Nonexistent illustrative tag | Manifest/tag lookup | Clearing Docker cache or changing credentials blindly |
| `.invalid` hostname | DNS/endpoint | Disabling TLS verification |
| Valid Alpine | Ability to reach and store images from Docker Hub | Assuming every private registry also works |
| `--platform linux/amd64` | Platform selection | Claiming it runs natively on every CPU |

This lab does not require cleanup via prune. Successfully downloaded images can stay cached; if cleanup is needed, use approved local cleanup procedures and never delete other people's data.

## 12. Four Real-World Investigation Scenarios

### 12.1. Case A — Dev Pulls Successfully, CI Reports `pull access denied`

**Symptom:** A developer runs:

```bash
docker pull registry.example.com/team/orders-api:1.4.2
```

successfully on a laptop. Yet the deployment pipeline runs the same reference and gets `pull access denied`.

**Top hypotheses:**

1. Laptop uses a personal account while CI uses a different robot/service account.
2. CI job lacks package-read permission or its token lacks `pull` scope.
3. CI logged into a different registry host or port than the image reference.
4. Runner uses a different `DOCKER_CONFIG` or its credential helper fails.
5. Tag/repository access is restricted to certain orgs or environments.
6. An empty CI variable makes the effective registry/repository differ from the developer's command.

**Diagnostic sequence:**

```text
Verify interpolated reference in CI
        ↓
Identify pulling identity (never print token)
        ↓
Check registry host + repository + pull scope
        ↓
Check credential store in the exact job context
        ↓
Retry with the authorized CI identity
```

**Remediation:** grant least-privilege `pull` to the CI service account on the right repository and fix the login/secret-injection step. Never copy personal credentials into pipelines, use shared admin tokens, or switch to a public image of the same name.

### 12.2. Case B — Laptop Reaches Registry, Remote Docker Engine Times Out

**Symptom:** The laptop browser reaches `https://registry.example.com`, yet `docker pull` via a remote context fails with `i/o timeout`.

**Explanation:** Browser and daemon do not necessarily share a network path. The remote daemon may lack VPN/private DNS, corporate proxy config, or firewall egress to the registry/CDN.

**Check:**

```bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
```

Then **ask the daemon host administrator** to check DNS, TCP/TLS, proxy, and firewall on that server; do not use laptop `curl` output to claim the remote host has no network issue.

**Remediation:** provide valid network route/egress and DNS/CA to the Engine host; edit daemon proxy or network rules only via change control. If using a remote Buildx builder, check that exact builder, not only the Engine.

### 12.3. Case C — Private Registry with Internal Certificate, Docker Reports x509

**Symptom:**

```text
x509: certificate signed by unknown authority
```

**Questions to answer:**

- Does the registry endpoint match the exact host/port represented by the certificate?
- Which CA issued the certificate? Is it your organization's PKI?
- Is the chain missing an intermediate certificate or has a cert expired?
- Is the Engine pulling via Linux rootful, rootless, Docker Desktop, or a separate builder?
- Is there corporate TLS inspection? If so, has that CA been verified by the security team?

**Remediation:** fix the certificate chain or install the trusted CA into the right daemon/builder trust store, then re-test connectivity and image reference. **Never use `insecure-registries` or disable TLS verification** just to silence the warning.

### 12.4. Case D — Multi-Platform Pipeline Missing Manifest

**Symptom:** `orders-api:1.4.2` runs on `amd64` machines, yet an `arm64` node reports `no matching manifest`.

**Investigation:**

```bash
docker info --format 'OS={{.OSType}} Arch={{.Architecture}}'
docker buildx imagetools inspect \
  registry.example.com/team/orders-api:1.4.2
```

If the registry contains only a single-platform manifest, the fix is to **build/publish the missing platform image** or adjust the deployment target per design. Do not assume setting `platform: linux/amd64` in Compose magically produces an ARM binary. If relying on emulation, evaluate support and performance separately.

## 13. Runbook for Handling `docker pull` Failures in Production

A production incident requires clear roles and preserved evidence. Never change multiple settings at once, or you will not know which change fixed it.

| Step | Action | Evidence/output |
|---|---|---|
| **1. Assess impact** | Which deployment is blocked, which services are healthy? | Environment, project, disruption scope |
| **2. Lock reference** | Record approved registry/repo/tag or digest | Full reference, zero secrets |
| **3. Capture raw error** | Record final error line and failing stage | Error class, timestamp, request ID |
| **4. Locate execution** | Identify CLI, Engine, Buildx builder, and platform | `docker context show`, `docker info`, `buildx ls` |
| **5. Isolate layer** | Classify name/auth/network/TLS/other | Testable hypothesis |
| **6. Control comparison** | Compare public vs. target image, authorized endpoint | Last successful step, deltas |
| **7. Safe verification** | Inspect registry metadata, IAM scope, DNS, TLS chain, proxy | No unnecessary config edits |
| **8. Fix root cause** | Fix reference/permissions/route/CA per owner | Reviewed change, bounded blast radius |
| **9. Controlled retry** | Pull exact approved digest/reference | Verified success, no leaked tokens |
| **10. Post-check** | Verify digest/platform, start service, run smoke tests | App state and logs/metrics |
| **11. Prevent** | Update pipeline, access, alerts, or runbooks | Assigned action items |

### 13.1. A Decision Flowchart Instead of Guessing Fixes

```mermaid
flowchart TD
    A["Image pull fails"] --> B{"Can CLI connect to Engine?"}
    B -->|"No"| C["Fix Docker context / daemon connection"]
    B -->|"Yes"| D{"Is reference syntax valid?"}
    D -->|"No"| E["Fix registry/repository/tag/digest name"]
    D -->|"Yes"| F{"DNS/TCP/proxy/timeout error?"}
    F -->|"Yes"| G["Check network at Engine or builder"]
    F -->|"No"| H{"TLS/x509 error?"}
    H -->|"Yes"| I["Check CA, SAN, expiry, clock; do not disable TLS"]
    H -->|"No"| J{"Auth denied / 401 / 403?"}
    J -->|"Yes"| K["Login identity, token scope, repo policy"]
    J -->|"No"| L{"Missing manifest/platform?"}
    L -->|"Yes"| M["Verify published repo/tag/digest/platform"]
    L -->|"No"| N{"429 / 5xx / disk / layer transfer?"}
    N -->|"Yes"| O["Quota/registry health/disk/backoff"]
    N -->|"No"| P["Collect logs, request ID, escalate with evidence"]
```

Note that branch order does not mean every request strictly fails in that sequence. An auth failure can mask whether a tag exists; a TLS error can block before any HTTP status is returned. **Conclude only after the preceding layer has sufficient evidence.**

### 13.2. Information to Send to the Registry/Network Team

A good ticket includes:

- Docker Engine OS/architecture and version (you don't need to dump all of `docker info`).
- Docker context/builder kind and affected host (using appropriate internal IDs).
- Registry FQDN/port, repository path, tag/digest **without credentials**.
- Timestamp with timezone, exact sanitized error message.
- Whether failure occurred during manifest resolution, auth challenge, blob download, or unpack.
- DNS result and connection path (VPN/proxy/mirror), without network secrets.
- If x509: issuer, SAN, validity dates, and chain fingerprint per policy; never send private keys.
- If 401/403: service account/role identity and expected scope, **never send tokens**.
- Registry request ID/correlation ID if available.
- Changes tried, rollbacks performed, and current impact.

With this data, the receiving team can triage far faster than "Docker pull isn't working, please help."

### 13.3. Stop and Rollback Criteria

Stop trying new changes if:

- You are having to weaken TLS verification or grant admin rights just to pull an image.
- Changing daemon config risks disrupting other workloads without approval.
- Investigation requires access to networks/registries outside your authorized scope.
- Registry returns 429 or outage errors; retrying faster will only worsen the incident.
- Evidence suggests the registry/digest is compromised or the artifact is not an approved release.
- Disk or Docker data-root shows signs of corruption; safe cleanup is impossible.

In those cases, keep healthy existing workloads running if appropriate, halt the impacted rollout, and escalate to the authorized owner. **Never switch to another image tag as a fallback without verified release provenance and compatibility.**

## 14. Prevention in Docker Image Delivery

### 14.1. Standardize Naming Conventions in CI/CD

Enforce consistent rules for:

- Official registry FQDN and namespace.
- Lowercase repository names.
- Tags tied to release versions or commits, never ad-hoc.
- Digest retrieved from registry after push and recorded in release metadata.
- Required platform manifests built and tested.

Pipelines should print the **secret-free reference** and published digest rather than printing only a tag name and skipping verification.

### 14.2. Use Dedicated Identities and Least-Privilege Scopes

CI build/push and deploy/pull environments should use separate appropriate identities:

| Role | Recommended permission | Should NOT receive by default |
|---|---|---|
| Build/publish pipeline | Push/pull on target release repository | Admin across all registries |
| Deployment runner | Pull on target repository/digest | Push/delete/retag |
| Scanner/SBOM processor | Read required images and metadata | Permission to alter release tags |
| Local developer | Team/project-scoped permissions | Long-lived production robot tokens |
| Registry operator | Administration under approved changes | Shared credentials used by all apps |

Manage token expiry, rotation, revocation, and auditing. When using OIDC short-lived credentials, ensure workflow identity/issuer claims are validated and scopes stay tight.

### 14.3. Maintain Registry Trust and Network Allowlists

For private registries:

- Certificates have accurate hostname SANs and valid chains.
- CAs are distributed via trusted channels with rotation plans and expiry alerts.
- Egress paths from Docker Engine **and BuildKit builders** to registry, token service, and mirrors/CDNs are explicitly defined.
- Daemon and builder proxy/`NO_PROXY` configs are tested.
- Registry uptime, storage capacity, and rate limits are monitored.

You do not need to alter business container networks to fix daemon pull paths; fix the right layer from the start.

### 14.4. Pin and Verify Images While Maintaining Security Updates

`image@sha256:digest` reduces the risk of tags being retargeted, but does not verify the publisher/source code by itself. Pair it with signatures, provenance/SBOM, and release policies as required, and proactively update digests when patches land.

Registry retention and backup/mirroring must preserve **manifests, layers, and verification metadata** long enough for rollouts and rollbacks. A pinned digest cannot be pulled if the repository garbage-collected the artifact.

### 14.5. Manage Caching and Retries with Discipline

Caching reduces pull counts, yet:

- Never treat an unverified cached image as a substitute for a release digest.
- Avoid bulk cache deletion during active production deployments.
- Never retry indefinitely on auth failures, invalid tags, or x509 errors; those require fixing config/permissions.
- For transient timeouts/HTTP 5xx/429, use bounded retries with backoff, jitter, and log correlation.

**Non-transient errors** must fail fast with clear diagnostics; **transient errors** may retry under controlled limits.

## 15. Troubleshooting Checklists by Error Type

### 15.1. Before Diagnosing

1. Recorded the **exact image reference**, without unapproved registry/tag edits?
2. Verified reference syntax has no `https://` scheme or whitespace?
3. Distinguished registry hostname/port from repository name/tag?
4. Verified the Docker context and Engine actually performing the pull?
5. If using Buildx, identified the builder/driver and where the builder runs?
6. Checked the Server section of `docker version` to avoid confusing Docker API errors with registry errors?
7. Identified OS/architecture/platform and manifest/index type?
8. Recorded timestamp, request ID, and verbatim sanitized error?
9. Checked whether pipeline/Compose interpolates or overrides the image reference?
10. Avoided bulk deletions or unapproved daemon restarts?

### 15.2. On Name or Manifest Errors

1. Was the right namespace/repository published by CI?
2. Was the tag actually pushed and is it still retained in the registry?
3. Does `latest` actually exist, or was it assumed by default?
4. Was the digest taken from the registry repo/index/manifest rather than local image ID?
5. Does the registry contain the platform requested by the node?
6. Is an authorization error masking manifest lookup results?
7. Checked release metadata instead of switching to an arbitrary tag?

### 15.3. On `unauthorized`/`denied` Errors

1. What identity is used by the **exact job/process**?
2. Logged into the exact registry hostname and port?
3. Is the token valid, unrevoked, and scoped for `pull` on that repository?
4. Did the registry owner grant membership/package access?
5. Do credential helpers/`DOCKER_CONFIG` in CI differ from the laptop?
6. Are account, IP, namespace, or environment policies blocking the pull?
7. Kept secrets out of logs and command arguments?
8. Were permission grants reviewed and scoped to least privilege?

### 15.4. On Network or Proxy Errors

1. Was DNS tested **on the Engine/builder host** rather than only the laptop?
2. Does the registry require VPN/private DNS?
3. Does egress firewall allow the registry, auth service, and blob CDN?
4. Are daemon/builder proxies and `NO_PROXY` configured properly?
5. Is there HTTP 407 or proxy timeout?
6. Did failure happen at resolution, token fetch, manifest fetch, or blob download?
7. Is a mirror in the path, and is the mirror healthy?
8. Do network rule/daemon config edits have a change window and rollback?

### 15.5. On Certificate Errors

1. Does the certificate SAN match the registry FQDN and valid port route?
2. Are NotBefore/NotAfter validity and system clocks accurate?
3. Is an intermediate missing or a corporate CA untrusted?
4. Is a TLS inspection proxy changing the issuer, and was that CA verified securely?
5. Is the CA installed in the **right daemon/builder trust store**?
6. Confused Docker API TLS with registry TLS?
7. Rejected solutions that disable verification or add `insecure-registries` carelessly?

### 15.6. After Remediation

1. Pull of the **approved image reference/digest** succeeds?
2. Digest/platform matches release metadata?
3. No credentials/tokens leaked in logs or tickets?
4. If daemon config changed, other containers/workloads remain healthy?
5. Docker Compose/BuildKit used the right builder/context and image?
6. Post-deploy smoke tests pass, not just pull exit code 0?
7. Registry owner/network/security teams documented the change?
8. Root cause, evidence, and preventive actions recorded in the runbook?

## 16. Self-Check Questions

1. What main categories of causes can make `docker pull` fail?
2. Why does `pull access denied` not guarantee the password is wrong?
3. If a command reports `invalid reference format`, what should you inspect before touching the network?
4. Why is `https://registry.example.com/team/api:1.0` not a standard Docker image reference?
5. In `registry.example.com:5000/team/api:1.0`, what do the two `:` characters mean?
6. Why can `alpine:3.20` and `registry.example.com/team/alpine:3.20` be completely different images?
7. If you specify `app` instead of `app:1.0`, which tag does Docker usually look up? Is it guaranteed to exist?
8. How do `manifest unknown` and `unauthorized` differ as initial hypotheses?
9. Why might a private registry return 404 even when the repository exists?
10. Does HTTP 401 from `curl -I .../v2/` always mean the registry is broken?
11. How do authentication and authorization differ for `repository:team/api:pull`?
12. Why does logging in successfully as a personal user not guarantee a CI runner can pull?
13. Why should automation use `docker login --password-stdin`?
14. Does a `push` token automatically grant `pull` across all repositories?
15. Why does Docker context matter so much when a laptop connects to a remote Docker Engine?
16. Why does `curl` working on your laptop not prove a BuildKit builder can pull the image?
17. Will setting `dns` on a Compose service usually fix daemon DNS errors while pulling the image before the service exists?
18. If `docker pull` reports `no matching manifest for linux/arm64`, what should you check?
19. Does `--platform linux/amd64` create a new ARM image or guarantee native execution on ARM?
20. What does a digest pin? Does it prove the image was built by a legitimate CI run?
21. Why can't `docker image inspect .Id` always substitute for the registry manifest digest?
22. How do HTTP 429 and HTTP 503 differ in diagnosis and retry planning?
23. Why can unbounded immediate retries worsen a registry incident?
24. If the manifest request succeeds yet blob download fails with `unexpected EOF`, which layers should you inspect?
25. Are Docker daemon proxy settings and terminal proxy environment variables always identical?
26. If `docker pull` fails with `x509: certificate signed by unknown authority`, what is the safe solution?
27. Why shouldn't you automatically add a registry to `insecure-registries` on an x509 error?
28. For a certificate hostname mismatch, is installing another root CA enough to fix it?
29. Can Docker Desktop, Linux rootful, rootless, and remote builders differ in where CA/proxy settings live?
30. Why shouldn't a Docker Engine reporting `no space left on device` be "fixed" immediately with `docker system prune -a --volumes`?
31. Why should `docker compose config` be checked before concluding Compose pulled the wrong image?
32. Can a Dockerfile with `FROM` on a private image fail inside BuildKit even if the final image is tagged locally?
33. After fixing registry permissions, what criteria show the incident is truly resolved?
34. In a registry support ticket, what information is helpful and what must never be sent?
35. If you cannot verify the publisher/provenance of a fallback image, should you switch to that tag just to keep the rollout going?

### Reference Hints

- **Q1–5:** Main layers are reference, auth, network, TLS; the registry port belongs to the endpoint, the second `:` is the tag separator. `invalid reference format` requires fixing syntax first.
- **Q6–10:** Registry and repository form distinct identities; `latest` is just a tag; registries may hide private repositories. An HTTP 401 auth challenge can be normal operation.
- **Q11–14:** Authentication establishes identity; authorization limits scope. CI has its own credential context; use stdin and a secret manager, never grant blanket admin rights.
- **Q15–19:** Engine/builder determines the network needed to reach the registry. Application container DNS does not replace daemon DNS. Multi-platform requires matching manifests, not just `--platform`.
- **Q20–23:** Digest identifies content, not origin. 429 usually relates to quota/rate; 5xx points to server/upstream; retries need backoff, jitter, and a deadline.
- **Q24–29:** Blob downloads can go through CDNs/proxies; daemon proxies differ from terminal proxies. X509 requires trusting the right CA/chain/hostname; never disable TLS; CA paths depend on Engine/builder.
- **Q30–35:** Never prune blindly because shared data/cache can be lost. Inspect Compose config and Dockerfile `FROM`; verify remediation with the exact digest/platform, leak no secrets, and avoid unapproved fallback images.

## 17. Summary: Fix the Right Layer Without Weakening Security

| First question | Non-destructive verification | Resolution |
|---|---|---|
| Is the image name right? | Read reference after interpolation, check CI and registry | Fix repository/tag/digest |
| Does an image exist for the CPU/OS? | `docker info`, manifest/index metadata | Build/publish supported platform |
| Who is pulling and do they have access? | Check client/CI identity and repository scope | Grant minimal `pull`, fix credential flow |
| Can the Engine/builder reach the registry? | Docker context, DNS/TCP/HTTPS from the right host | Fix route, firewall, scoped proxy/mirror |
| Can TLS verify the registry? | Check SAN, issuer, chain, expiry, and CA trust | Install/renew trusted CA/cert; never disable TLS |
| Do registry and host have resources? | 429/5xx, registry status, `docker system df` | Quotas, backoff, storage/availability plan |
| Did the pipeline deploy the right image? | Compose config, digest/platform, and smoke test | Pin/verify release artifact, controlled rollout |

**Conclusion:** When `docker pull` fails, start with the **exact image string**, the **Docker Engine or builder actually performing the pull**, and then systematically check **registry permissions**, **network/proxy paths**, and **TLS certificates**. Distinguish tag/manifest issues from auth errors; distinguish HTTP 401 auth challenges from final authentication failures; distinguish terminal networking from Docker daemon and BuildKit networking. An evidence-based diagnostic workflow, bounded retries, least privilege, and proper certificate trust restore image delivery without sacrificing supply-chain security or disrupting other containers.
