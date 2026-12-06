# Handling Missing Images, Access Denied, and Network Errors

## 1. Three Error Categories to Distinguish When Compose Retrieves Images

When operating a multi-container application with **Docker Compose**, `docker compose up` or `docker compose pull` can fail before the API, database, or cache ever starts. Common messages include:

```text
manifest unknown
pull access denied for ...
repository does not exist or may require 'docker login'
unauthorized: authentication required
denied: requested access to the resource is denied
lookup registry.example.com: no such host
context deadline exceeded
x509: certificate signed by unknown authority
You have reached your pull rate limit
```

These messages fall into three main root-cause categories:

1. **Image not found**: wrong registry/repository/tag/digest, CI has not pushed the image yet, image exists only on another Engine, or image does not support the target architecture.
2. **Authentication/authorization**: account not logged in, invalid/expired token, missing `pull/read` permission on the namespace/repository, or credentials absent on the runner.
3. **Network/infrastructure**: DNS, firewall, proxy, TLS/CA, timeout, registry outage, or rate limits.

This lesson belongs to the **Images and Registries** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The goal is to resolve image errors in development and integration testing stacks—which include services, networks, volumes, environment variables, healthchecks, secrets, and persistent data—without fixing the wrong layer or accidentally deleting resources.

> **Diagnostic principle:** image retrieval errors occur at the **registry/build** layer, prior to **runtime** errors inside containers. Do not alter `healthcheck`, `depends_on`, or delete volumes if the primary issue is that Compose has not yet pulled or built the image.

## 2. Understanding Image References and Where Pulls Execute

Example service using an image from a private registry:

```yaml
services:
  api:
    image: registry.example.com:5000/team/catalog-api:1.4.0
    pull_policy: missing
```

Breakdown:

```text
registry.example.com:5000/team/catalog-api:1.4.0
└───── Registry host ───┘ └ repository ┘ └tag
```

| Part of image ref | Example | What to verify |
|---|---|---|
| Registry host and port | `registry.example.com:5000` | Correct active registry address, DNS, TCP port. |
| Namespace/repository | `team/catalog-api` | Correct team name and repository path; permissions apply to the right namespace. |
| Tag | `1.4.0` | Tag has been published, not merely built in CI. |
| Digest | `@sha256:<real-digest>` | Digest matches a tested artifact present in that repository. |
| Platform | `linux/amd64`, `linux/arm64` | Whether the registry has a manifest matching the Engine's OS and architecture. |

When omitting the registry host, Docker typically resolves common names like `nginx:alpine` via Docker Hub. When omitting tag/digest, Docker typically defaults to `latest`; **`latest` is neither a guarantee of the newest release nor an immutable build**.

One way to pin an image to a released artifact is using an actual digest:

```yaml
services:
  api:
    image: registry.example.com/team/catalog-api@sha256:<actual-digest>
```

Use this template only after replacing the placeholder with a **real digest**. For multi-architecture images, the digest may point to a manifest index; runtime outcome still depends on the selected platform.

### Who Actually Connects to the Registry?

```mermaid
flowchart TD
    User["User or CI"]
    Compose["Docker Compose<br/>compose.yaml, image, pull_policy"]
    Engine["Selected Docker Engine<br/>image store, runtime"]
    Reg["Registry<br/>manifest, blobs, auth"]
    App["API/DB/cache containers"]
    User --> Compose
    Compose -->|"Pull/run request"| Engine
    Engine -->|"HTTP(S), DNS, TLS, auth"| Reg
    Reg -->|"Image or error code"| Engine
    Engine -->|"Once image is present"| App
```

If `docker context` points to a remote staging Engine, the image store on your laptop is **not** staging's image store. Proxy, DNS, CA certificates, and network routes on the Engine/builder side can differ from the terminal where you type commands.

## 3. Initial Non-Destructive Inspection Workflow

Run in the directory containing `compose.yaml`:

```bash
docker context show
docker info --format 'Server={{.Name}} | OS={{.OperatingSystem}}'
docker compose version
docker compose config --quiet
docker compose config --images
docker compose ps -a
```

Questions to answer:

- **Target Engine:** `docker info` confirms the daemon actually responds. Check `DOCKER_HOST`, `DOCKER_CONTEXT`, or `--context` for overrides.
- **Compose file:** `config --quiet` catches syntax, schema, and many interpolation errors; it does not prove images exist on the registry.
- **Image ref:** `config --images` prints resolved images if supported by your Compose version; otherwise run `docker compose config` and inspect `image` fields. Never share output containing sensitive configuration.
- **Containers:** `ps -a` shows deployed project container status, not direct registry auth results.

If service `api` is configured to **pull**:

```bash
docker compose pull api
```

This contacts the registry and downloads the image, but **does not recreate containers**. Distinguish services built from source, where `docker compose build api` may be the right step instead.

Check whether the image already exists on the Engine:

```bash
docker image ls
docker image inspect registry.example.com/team/catalog-api:1.4.0
```

The private reference here is an **example** only; `image inspect` fails if that image is absent from the Engine. Local presence of an image does not prove the registry still holds that tag, or that another Engine has the image.

### Diagnostic Flowchart

```mermaid
flowchart TD
    Start["docker compose pull/up fails"]
    Verify["Verify context and image ref"]
    Kind{"Error group?"}
    NotFound["manifest/name unknown<br/>repo, tag, digest, platform"]
    Access["unauthorized/denied<br/>token, account, scope"]
    Net["DNS, timeout, x509<br/>proxy, route, CA"]
    Limits["429 or HTTP 5xx<br/>rate limit or registry error"]
    Finish["Test pulling one service<br/>then up/ps/logs"]
    Start --> Verify --> Kind
    Kind --> NotFound --> Finish
    Kind --> Access --> Finish
    Kind --> Net --> Finish
    Kind --> Limits --> Finish
```

**Note:** some registries conceal private repositories when a client lacks permissions. Therefore, `repository does not exist or may require docker login` is **not enough** to conclude the repository was deleted.

## 4. Image Not Found: Fixing Name, Tag, or Build Source

### 4.1. Distinguishing `manifest unknown` from `name unknown`

Under the Docker Registry HTTP API V2:

- `MANIFEST_UNKNOWN`: the registry cannot find a manifest for the requested tag/digest in that repository.
- `NAME_UNKNOWN`: the registry does not recognize that repository.
- `NAME_INVALID`: the repository name is invalid.

Illustrative error output:

```text
manifest for nginx:tag-does-not-exist not found: manifest unknown
```

Possible causes:

1. Typing `catalog-api:1.4.0` when CI only pushed `catalog-api:1.4.0-rc1`.
2. Missing the `team/` namespace or pointing to the wrong registry host/port.
3. CI ran `docker build` without `docker push`; the image sits only on the builder machine.
4. The registry deleted the tag under a retention policy, or the tag was never published.
5. Using a Docker context pointing to an Engine without preloaded images.
6. The image has manifests, but none for the current host's platform.

### 4.2. Tracing Interpolated Image References

A configuration may depend on environment variables:

```yaml
services:
  api:
    image: "${REGISTRY_HOST:?Set registry}/team/api:${IMAGE_TAG:?Set tag}"
    pull_policy: always
```

In CI, `REGISTRY_HOST` or `IMAGE_TAG` may differ from your laptop. Run:

```bash
docker compose config --quiet
docker compose config --images
```

`config --quiet` catches missing required variables, while `config --images` reveals the actual resolved image ref. Compare this ref against the artifact/tag/digest **successfully pushed by the pipeline**. Do not guess a different tag just because it looks plausible.

### 4.3. Testing Pulling the Exact Image

After verifying registry/repository/tag and access permissions:

```bash
docker pull registry.example.com/team/catalog-api:1.4.0
```

This is an illustrative command; use it only when you own or have access to the repository. If logging in succeeds yet you still get `manifest unknown`, publish the right artifact or fix the reference. Re-logging in cannot create a manifest that was never published.

After fixing the configuration:

```bash
docker compose config --quiet
docker compose pull api
docker compose up -d api
docker compose ps
```

`pull` downloads the image; `up` applies it to the container (creating or recreating as needed).

### 4.4. Build Source or Pull from Registry?

If the application **is built inside the current repository**, use this pattern to make intent clear:

```yaml
services:
  api:
    build:
      context: ./api
    image: local-api:dev
    pull_policy: build
```

```bash
docker compose build api
docker compose up -d api
```

When a service has both `image` and `build` without `pull_policy`, Compose may **try pulling first** and build only if no matching image is found. If you want to run your edited source code, explicitly use `pull_policy: build` or `docker compose up --build`. Building may still require registry access to pull **base images in the Dockerfile**.

### 4.5. Image Exists, Wrong Platform

Illustrative output:

```text
no matching manifest for linux/arm64/v8 in the manifest list entries
```

The image/tag may exist, yet have no artifact compatible with the Engine's architecture. Inspect:

```bash
docker info --format 'OSType={{.OSType}} | Architecture={{.Architecture}}'
docker buildx imagetools inspect registry.example.com/team/catalog-api:1.4.0
```

`imagetools inspect` requires Buildx and registry access. Prefer images that support your target platform natively. Only set `platform: linux/amd64` when an AMD64 variant exists, the host supports running it, and you have evaluated emulation impact; forcing `platform` is not a universal fix.

## 5. Access Denied: Logging In and Checking Scopes

### 5.1. Meaning of `UNAUTHORIZED` and `DENIED`

```text
unauthorized: authentication required
denied: requested access to the resource is denied
pull access denied for team/api, repository does not exist or may require 'docker login'
```

- `UNAUTHORIZED` typically means unauthenticated, invalid credentials, expired token, or credentials rejected by the registry.
- `DENIED` typically means the account/token lacks permission for that operation on the repository.
- `pull access denied` can stem from **wrong repository name** or **missing permissions**; investigate both.

Common causes include: dev credentials missing on the CI runner, token lacking pull/read scope, logged into the wrong registry host, org permissions changed, token expired/revoked, or wrong service identity.

### 5.2. Log In to the Right Registry Host

```bash
docker login registry.example.com
```

For registries using a custom port:

```bash
docker login registry.example.com:5000
```

Do not include the repository path in the login address: `docker login registry.example.com/team/api` is not the right way to specify the server. For Docker Hub, bare `docker login` may trigger browser/device-code authentication depending on CLI version.

In CI, when the system provides a secret token securely, e.g., in **Bash**:

```bash
printf '%s' "$REGISTRY_TOKEN" |
  docker login registry.example.com \
    --username "$REGISTRY_USER" \
    --password-stdin
```

`REGISTRY_TOKEN` and `REGISTRY_USER` must come from CI/secret management, never hard-coded. Avoid enabling `set -x` around commands handling sensitive data; never use `--password <token>` because it can leak via command history or logs.

`docker login` succeeding **does not prove** the account can read every repository. After login, test pulling the exact image and verify `pull/read` scope, namespace, membership, and service account permissions with your registry administrator.

### 5.3. Where Do Credentials Live?

The Docker CLI may use a credential store/helper; config is normally in `~/.docker/config.json` or the directory specified by `DOCKER_CONFIG`. Docker Desktop typically integrates with the OS credential manager. Without a helper, credentials may sit in `config.json` in Base64—**not secure encryption**.

When CI gets denied while your laptop can pull, check:

1. Are the CI job and laptop using the **exact same registry host and repository**?
2. Which account is CI running under, and does it have a valid token?
3. Are `DOCKER_CONFIG` and credential helpers configured properly on the runner?
4. Does the token have image read scope and is it unexpired?
5. Do org/registry policies enforce SSO or additional restrictions?

Never copy developer credential files into images, Git, or logs. `docker logout registry.example.com` only clears locally saved credentials for that registry; it does not revoke the token at the provider.

### 5.4. Registry Auth Differs from Compose Runtime Secrets

These secrets serve different purposes:

| Secret type | Stage used | Example |
|---|---|---|
| Registry credentials | **Before container runs**, to pull/push images | Token supplied to `docker login`. |
| Compose `secrets` | **During container runtime**, read as files by the app | PostgreSQL `/run/secrets/db_password`. |
| Build secrets | **During image build**, when Dockerfile accesses private sources | BuildKit secret mount for package registry tokens. |

Adding `secrets:` to a service **does not fix unauthorized pull errors**. Conversely, registry login does not provide database passwords to the application. Never fix permission errors by making private repositories public or disabling registry protection.

## 6. Network, DNS, Proxy, and TLS Errors

### 6.1. Categorizing by Exact Error Message

| Message | Area to inspect | Common causes |
|---|---|---|
| `lookup ... no such host` | DNS | Typo in host, daemon DNS, VPN, or internal DNS zone unreachable. |
| `connection refused` | TCP | Registry host/port not listening, or service/LB down. |
| `i/o timeout` / `context deadline exceeded` | Network | Firewall, proxy, routing, or slow registry response. |
| `407 Proxy Authentication Required` | Proxy | Proxy requires credentials or daemon misconfigured. |
| `x509: certificate signed by unknown authority` | TLS | Docker daemon does not trust internal CA or proxy certificate. |
| `certificate has expired` / hostname mismatch | TLS | Expired cert, missing SAN for host, or wrong hostname. |
| `unexpected EOF` / `connection reset by peer` | Connection | Proxy/firewall/registry terminated connection mid-transfer. |
| HTTP `502/503/504` | Registry/upstream | Target service or reverse proxy failing/overloaded. |
| HTTP `429` | Rate limit | Too many pulls/requests or registry quota exceeded. |

These clues help narrow down the issue, yet are **not strict one-to-one mappings**. Inspect full logs after redacting tokens, signed URLs, or sensitive values.

### 6.2. Safely Testing the Registry Endpoint

In an environment with appropriate network access:

```bash
nslookup registry.example.com
curl -I https://registry.example.com/v2/
```

The registry here is a placeholder host. HTTP **200** or **401** from `/v2/` usually indicates the Registry V2 API endpoint was reached. HTTP **401 can be a normal authentication challenge**, not inherently a network error, and does not guarantee pull permissions on a repository.

Docker Hub example:

```bash
curl -I https://registry-1.docker.io/v2/
```

Do not bypass TLS verification with `curl -k` to "fix" certificate errors. Never embed tokens in URLs or logged debug commands.

**Important:** `curl` on your laptop tests only **your laptop's network**. If the Docker Engine runs on a remote host, a Docker Desktop VM, or a remote builder, the host pulling images may have different proxies, DNS, and trust stores. Check networking on the **exact daemon/builder downloading the image**.

### 6.3. Proxies Belong to the Daemon, Not Service Environment

Setting:

```yaml
services:
  api:
    environment:
      HTTP_PROXY: http://proxy.example.com:3128
```

only passes variables into the API container; it **does not configure outbound registry routing for the Docker daemon**.

For Linux Docker Engine managed via daemon configuration, an example partial proxy block looks like:

```json
{
  "proxies": {
    "http-proxy": "http://proxy.example.com:3128",
    "https-proxy": "http://proxy.example.com:3128",
    "no-proxy": "registry.internal.example.com,.internal.example.com"
  }
}
```

This is **illustrative only**, not a replacement for existing `daemon.json` content. Administrators must merge settings, verify policy, and apply/restart the daemon appropriately. On **Docker Desktop**, configure proxies via Desktop Settings; Docker documentation notes that `proxies` in `daemon.json` is not used the same way by Docker Desktop.

Some systems rely on `HTTP_PROXY`, `HTTPS_PROXY`, and `NO_PROXY` in the **daemon startup environment**. Internal registries may require an accurate `NO_PROXY` entry. Do not guess proxy settings when you do not own the host infrastructure configuration.

### 6.4. TLS CA Errors

When encountering:

```text
x509: certificate signed by unknown authority
```

check the certificate chain, hostname, CA, expiration, and the Docker daemon's trust store. For internal registries using a private CA, install the certificate per Docker administration docs and organizational policy. **Do not** add the registry to an insecure-registries list or disable TLS verification merely to bypass the error; doing so weakens protection for both images and credentials.

### 6.5. 429 vs. 5xx

Docker Hub may return HTTP `429` when pull rate limits or abuse rate limits are exceeded. Longer messages mentioning quota increases usually reflect pull rate limits, whereas short `Too Many Requests` errors may reflect abuse throttling. Limits depend on provider, account tier, and timing.

Handle this by authenticating properly, reducing redundant pulls, using a managed cache/registry mirror, and retrying **with backoff**. Avoid tight retry loops that worsen throttling.

For HTTP `5xx`, check the registry or proxy status page/logs, retry carefully, and contact system owners if persistent.

## 7. Check `pull_policy` Before Deciding What to Fix

`pull_policy` changes when Compose contacts a registry:

| Policy | Primary behavior | Impact on diagnostics |
|---|---|---|
| `always` | Attempts to pull whenever policy is applied | Exposes new network/auth errors immediately; tags still do not guarantee reproducibility. |
| `missing` / `if_not_present` | Uses local image if present, pulls if absent; `latest` has an exception | A broken registry may stay hidden if cached images exist; stale images may be used. |
| `never` | Never pulls, requires local image | Fails if missing on the target Engine even when the registry is healthy. |
| `build` | Builds from `build:`, may use BuildKit cache | Builds can still require pulling base images or network dependencies. |
| `daily`, `weekly`, `every_<duration>` | Checks registry when interval elapses (if supported by Compose) | Not a background scheduler that auto-updates running containers. |

Example dev environment prioritizing source:

```yaml
services:
  api:
    build: ./api
    image: my-api:dev
    pull_policy: build
```

Example offline environment with pre-staged images:

```yaml
services:
  api:
    image: approved-api:stable
    pull_policy: never
```

`never` **does not copy images from your laptop to a remote Engine**. Stage images on the target Engine using `docker load`, an internal registry, or an approved deployment workflow.

## 8. Lab: Separating Registry Errors from Runtime Errors

This lab uses two public services, **Nginx** and **Redis**, which is enough to observe image resolution, networks, volumes, healthchecks, and cleanup. No private registry credentials are needed.

### 8.1. Create `compose.yaml`

In a separate lab directory, create:

```yaml
name: registry-triage-lab

services:
  web:
    image: nginx:1.27-alpine
    pull_policy: missing
    ports:
      - "127.0.0.1:18080:80"
    depends_on:
      cache:
        condition: service_healthy

  cache:
    image: redis:7.4-alpine
    pull_policy: missing
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  cache_data: {}
```

`web` and `cache` join the default Compose network. Redis uses named volume `cache_data` for persistence. The healthcheck runs `redis-cli ping` in the Redis container; Nginx waits for Redis to be healthy on startup, though this example **does not build HTTP logic connecting to Redis**. The two illustrative image tags may evolve over release lifecycles; for long-lived labs, pick supported versions or digests.

### 8.2. Verify the Engine, Then Pull Each Service

```bash
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose config --images
docker image ls

docker compose pull web
docker compose pull cache
```

Once pulling succeeds:

```bash
docker compose up -d
docker compose ps
curl http://127.0.0.1:18080/
```

Nginx should return a successful HTTP response on localhost. In PowerShell:

```powershell
(Invoke-WebRequest -Uri 'http://127.0.0.1:18080/').StatusCode
```

If your context points to a remote Engine, `127.0.0.1:18080` is on **that Engine's host**, not your laptop's loopback.

### 8.3. Reproduce a Missing-Tag Error Using an Override

Create an additional file `compose.bad-image.yaml` in the same lab directory:

```yaml
services:
  web:
    image: nginx:tag-does-not-exist-demo
    pull_policy: always
```

Run:

```bash
docker compose -f compose.yaml -f compose.bad-image.yaml config --quiet
docker compose -f compose.yaml -f compose.bad-image.yaml pull web
```

The pull command should fail in the **non-existent tag/manifest** group; the wording may be `manifest unknown` or `not found` depending on CLI/registry. Never break another environment's images just to simulate an error.

Remove the override and try again with the original config:

```bash
docker compose pull web
docker compose up -d
```

**Lesson:** a missing tag error does not require deleting database containers, deleting volumes, or changing healthchecks.

### 8.4. Private Registry Scenario (Template, Requires Real Permissions)

When you have a team-owned repository:

```bash
docker login registry.example.com
docker pull registry.example.com/team/catalog-api:1.4.0
```

If login succeeds yet pulling is denied, check `pull/read` scope; if `manifest unknown` persists after confirming permissions, cross-check the pushed tag/digest. This lab does not require creating a private registry or altering permissions on any repository.

### 8.5. Stop the Lab and Understand Data Scope

```bash
docker compose down
```

This stops/removes project containers and networks while preserving the `cache_data` named volume by default. When intentionally wiping all lab data on the exact Engine/project:

```bash
docker compose down -v
```

`down -v` deletes volume data; never run it on databases/caches with valuable data just because a pull failed.

## 9. Real-World Scenarios in Dev, CI, and Staging

### Scenario A — CI Build Succeeded, Staging Cannot Pull

CI reports build success; staging reports `manifest unknown`.

Check: **was it pushed**, to **which registry/namespace/tag**, and does deployment reference the exact **digest of the tested artifact**? `docker build` does not automatically push images. A tag like `1.4.0-ci-327` differs from `1.4.0` even from identical source.

Sustainable fix: pipeline builds/tests/pushes, records the real digest, and staging/production reference that exact approved artifact.

### Scenario B — Developer Can Pull, Runner Gets Denied

The developer logged in with a personal account; the CI runner uses another user/token or lacks a credential helper. Check registry host, runner identity, token expiry, scope, and repository permissions. Never copy personal credentials into repos or images.

### Scenario C — Laptop Has Internet, Docker Engine Times Out

`curl` works on the laptop while `docker compose pull` times out. The Engine may run inside a VM/remote host with different DNS, proxy, or CA settings. Verify `docker info`, inspect daemon/Docker Desktop configuration, and test networking from the actual host pulling images.

### Scenario D — Pull Succeeds, DB Is Unhealthy

Once the image is pulled and containers start, troubleshooting moves to **runtime**:

```bash
docker compose ps
docker compose logs --tail=100 db
docker compose config --quiet
```

Inspect healthchecks, environment variables, secrets, mount permissions, named volumes, and networks. Do not reflexively change tags or repeat logins if evidence points inside the container.

### Scenario E — Concurrent CI Pulls Hit 429

Multiple jobs behind a shared NAT IP can hit registry pull or abuse rate limits. Check error text, pull frequency, authenticated tokens, and caching strategy. Use retries with backoff, concurrency limits, and a managed registry mirror; avoid tight pull loops.

## 10. Quick Reference Table

| Symptom | First question | Remediation path |
|---|---|---|
| `manifest unknown` | Does that tag/digest actually exist in the chosen repo? | Cross-check release/push logs, fix image ref, or publish the right artifact. |
| `name unknown` | Does the registry recognize that repository? | Check host, namespace, repo, and permissions. |
| `pull access denied` | Wrong repo **or** missing permissions? | Verify name and token; do not assume the repo was deleted. |
| `unauthorized` | Did the registry receive valid credentials? | Log in to the right host; check expiry and credential helper. |
| `denied` or `403` | Does the account have `read/pull` scope? | Grant repository permissions per policy. |
| `no matching manifest` | Does the image have a variant for the target platform? | Check manifests/architecture; publish multi-platform builds if needed. |
| `no such host` | Can the daemon's DNS resolve the registry name? | Check DNS, VPN, domain, and proxy. |
| `connection refused` | Correct host/port and is the registry listening? | Check registry service, LB, and firewall. |
| `timeout` or `unexpected EOF` | Did network/proxy/registry drop the connection? | Check routes, proxy, service health, and retry appropriately. |
| `x509 unknown authority` | Does the daemon trust the CA/TLS chain? | Install valid CA certs; do not disable TLS verification. |
| HTTP `429` | Too many pulls or rate limit reached? | Authenticate, cache, add backoff, reduce requests. |
| HTTP `5xx` | Is the registry/proxy experiencing an outage? | Check logs/status, retry carefully. |
| Image exists on laptop, missing remotely | Is the context pointing to a different Engine? | Check `docker info` and the target Engine's image store. |
| Pull finished, container still runs old image | Did you run `up` to update the container? | Run `docker compose up -d <service>`, verify `ps`/`images`. |

## 11. Non-Destructive Diagnostic Checklist

Before touching the stack:

1. **Right Engine and project:** which context/endpoint/CI runner is active?
2. **Right image ref:** how did Compose resolve registry/repository/tag/digest?
3. **Right strategy:** should the service pull or build? Is `pull_policy` appropriate?
4. **Right error category:** not found, auth, platform, DNS/TLS/proxy, or 429/5xx?
5. **Registry/CI evidence:** was the image pushed, does the token have scope, is the registry healthy?
6. **Test one service:** run `docker compose pull <service>` or `docker pull <image>` as appropriate.
7. **Apply and observe:** `docker compose up -d`, `ps`, `logs`, healthchecks.
8. **Protect data:** never delete volumes, disable TLS, make private repos public, or run broad prunes just to fix a pull error.

When reporting an issue to your team, include timestamps, Engine/context, Compose version, non-sensitive image ref, and the **verbatim error with secrets redacted**. Never paste tokens, Docker credential files, signed URLs, or password environment variables into logs.

## 12. Self-Check Exercises

**Question 1.** CI pushed `registry.example.com/team/api:2.1.0-rc3`, while Compose requests `:2.1.0` and fails with `manifest unknown`. What should you do?

**Answer:** Use the tag/digest that was actually published, or publish tag `2.1.0` through the proper workflow. Logging in again cannot create a missing manifest.

**Question 2.** `docker login registry.example.com` succeeded, yet pulling `team/api:stable` returns `denied`. Can you conclude permissions are valid?

**Answer:** No. Login only validates credentials with the registry; check `pull/read` scope for the exact namespace/repository.

**Question 3.** `curl -I https://registry.example.com/v2/` returns HTTP 401. Does that prove a registry network error?

**Answer:** No. 401 can be a normal authentication challenge. Test pulling with appropriate credentials/scope from the Engine itself.

**Question 4.** `team/api:dev` exists locally, yet running Compose against `staging` with `pull_policy: never` says the image does not exist. Why?

**Answer:** The staging Engine's image store is separate from your laptop. Check `docker --context staging image inspect team/api:dev`, then preload or choose an appropriate policy.

**Question 5.** When encountering `x509: certificate signed by unknown authority`, should you add an insecure registry entry?

**Answer:** No. Verify hostname, chain, and CA; install the CA certificate for the Docker daemon per policy to preserve TLS verification.

**Question 6.** `docker compose pull db` succeeded, yet PostgreSQL is unhealthy. Should you keep troubleshooting the registry?

**Answer:** There is no basis to do so. Move to `docker compose ps`, `logs db`, healthcheck, data permissions, and secrets to investigate runtime.

**Question 7.** Why does `pull_policy: missing` sometimes work even during a registry outage?

**Answer:** If the specific image tag already sits in the Engine's image store, Compose usually uses the local image; `latest` is a pull exception. That does not guarantee the image is the newest version or that the entire stack needs no network.

---

## References

- [Docker Docs — Docker image pull](https://docs.docker.com/reference/cli/docker/image/pull/)
- [Docker Docs — docker login and credential store](https://docs.docker.com/reference/cli/docker/login/)
- [Docker Docs — Compose pull_policy](https://docs.docker.com/reference/compose-file/services/#pull_policy)
- [Docker Docs — Compose Build Specification](https://docs.docker.com/reference/compose-file/build/)
- [Docker Docs — Configure the daemon to use a proxy](https://docs.docker.com/engine/daemon/proxy/)
- [Docker Docs — Troubleshoot Docker Hub](https://docs.docker.com/docker-hub/troubleshoot/)
- [CNCF Distribution — Registry HTTP API V2 and error codes](https://distribution.github.io/distribution/spec/api/)

**Remember:** when `docker compose pull` or `up` fails to retrieve an image, check **context/Engine → image ref and build/pull policy → auth/permissions → DNS/TLS/proxy/rate limits**. A `pull access denied` message alone does not distinguish a missing tag from missing permissions. Only once the image is retrieved and containers start should you move to the healthcheck, network, secrets, and volume data layers. Separating these layers fixes the real root cause and keeps Docker Compose stacks reproducible.
