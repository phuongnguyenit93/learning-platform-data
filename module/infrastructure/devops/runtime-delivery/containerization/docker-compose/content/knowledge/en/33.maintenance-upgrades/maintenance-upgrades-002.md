# Pinning or Controlling Image Versions for Reproducible Environments with Docker Compose

## Learning Objectives

A `compose.yaml` file can remain unchanged for months, yet two `docker compose up` runs at different times can still launch **two different sets of binaries**. The cause is usually a mutable image tag, such as `:latest`, `:stable`, `:1.28-alpine`, or a pipeline silently rebuilding under the same tag name. Conversely, using an immutable digest specifies **which artifact** runs, but does not by itself guarantee consistency of configuration, CPU architecture, volumes, data, credentials, or external systems.

In the **Maintenance and Upgrades** chapter of the `DEVOPS_DOCKER_COMPOSE` module, this lesson covers how to **pin or control image versions** for multi-container applications so dev, CI, staging, and production environments know exactly what they are running, change on intentional releases, and recover to known artifacts when needed.

After this lesson, you will be able to:

1. Distinguish **image repository**, **tag**, **image ID**, **registry manifest digest**, **multi-platform image index**, **container ID**, and **Compose service definition**.
2. Explain why a tag that looks "version-pinned" can still be re-pushed by the publisher; why `image: nginx:latest` and `image: nginx:1.28-alpine` offer different levels of control yet **still fall short of digest pinning**.
3. Identify the limits of image pinning: tags/digests do not automatically lock Docker context, Compose version, environment, secrets, networks, host bind mounts, named volumes, or database state.
4. Use `docker image inspect`, `docker compose images`, `docker inspect`, and appropriate registry manifest inspection tools to verify that the **intended image** differs from **the image the container is actually running**.
5. Distinguish the effects of `docker build`, `docker compose pull`, `docker compose up -d`, `docker compose restart`, and pull policies.
6. Build a Compose lab with a Python API, Nginx gateway, named volume, healthchecks, and smoke tests; practice running v1/v2 images, changing tags, and capturing before/after image IDs and container IDs.
7. Design a pipeline that builds → tests → publishes → verifies digest → promotes the exact same artifact to staging/prod, rather than rebuilding per environment.
8. Establish a periodic image update policy balanced by security risk, compatibility, provenance, SBOM, CVEs, and rollback windows.
9. Diagnose environment "drift" caused by overwritten tags, image caches, pull/up ordering, differing platforms, variable interpolation, or different Docker daemons.
10. Write an evidence-backed release/rollback checklist: source commit, image digest/platform, effective Compose config, health/smoke results, volumes, and persistent data.

> **Scope note:** Public tags in the lab (`python:3.12-alpine`, `nginx:1.28-alpine`, and `alpine:3.22`) are examples so learners can build on an authorized Docker Engine. They are **not immutable digests** and are not guaranteed to always be the latest patched versions. Never copy tags or placeholder digests from this lesson into production without verifying the actual version, vulnerabilities, platform, and registry policies.

## 1. "Same Compose File" Does Not Mean "Same Environment"

Consider a service:

~~~yaml
services:
  gateway:
    image: nginx:latest
    ports:
      - "127.0.0.1:8080:80"
~~~

In week one, `nginx:latest` may return one image from the registry. After a new release, **the same tag** can point to a different image. If host A cached the old image and host B pulls the new image, the two hosts can run different binaries even though the YAML is identical.

Another case:

~~~yaml
services:
  gateway:
    image: nginx:1.28-alpine
~~~

This narrows the version stream more clearly than `latest`; you have bounded part of the update scope. However, the `1.28-alpine` tag can still be updated to receive patches and base image rebuilds within that branch. Thus **a version-structured tag is not proof of immutable image content**.

### Four Kinds of "Same" to Separate

| What Are You Checking? | Does Having the Same Value Prove the Image Is Identical? | Why? |
|---|---|---|
| Identical `compose.yaml` contents | **No** | Registry tags, env interpolation, and daemon cache may differ. |
| Same tag in `services.api.image` | **No** | The tag could have been reassigned to a different manifest/image. |
| Same `.Config.Image` string on two containers | **No** | That is typically the reference at creation time; the tag may have moved since. |
| Same `.Image`/image ID on two containers on the same arch/context | **Stronger** | Identifies the local image the container uses, though not full runtime/registry origin. |
| Verified registry digest + platform | **Strong for the image artifact** | Content-addressed reference to a manifest/index; still check child image indexes and runtime env. |
| Identical image digest + Compose config + runtime data | **Still does not guarantee identical app behavior** | Time, network, external APIs, host kernel, CPU, external data, and nondeterminism still matter. |

**Principle:** Know **which artifact is running** first, then assert reproducibility at the application level.

## 2. Docker Image Identifiers: Repository, Tag, Digest, and Image ID

### 2.1. Repository and Tag

An image reference typically looks like:

~~~text
registry.example.com/team/api:1.8.3
~~~

- `registry.example.com`: registry hostname.
- `team/api`: repository/namespace.
- `1.8.3`: tag, i.e., **a pointer name to an artifact** according to registry state at access time.

Different tags can point to the same image. A tag can also be updated or moved to another manifest if the registry does not enforce immutable tags/protected releases.

| Tag Style | Advantage | Risk |
|---|---|---|
| `:latest`, `:stable` | Convenient for discovering new builds. | Can change without notice; unclear which version ever ran. |
| `:main`, `:dev`, `:nightly` | Easy to track development environment branches. | Frequently overwritten on every build. |
| `:1`, `:1.28` | Intentionally stays within a major/minor branch. | Patches/base rebuilds can still alter contents. |
| `:1.28.3-alpine` | Describes a more specific release. | Registry can still reassign the tag; base/OS patches also affect it. |
| `:<commit-sha>` | Traces back to a source revision. | If CI allows overwriting tags, the same commit can build a different image. |
| Registry-enforced immutable tag | Reduces risk of anyone overwriting a published reference. | Still requires provenance, security scanning, platform, and retention. |
| `@sha256:<digest>` | Selects a manifest/index by verified content. | Must track which digest, which platform, and update process for CVEs. |

A good practice is to **record both human-readable tags and digests in release metadata**, while actual deployments reference approved digests rather than relying solely on display tags.

### 2.2. Image ID in Docker Engine

On a host with the image present:

~~~bash
docker image inspect nginx:1.28-alpine \
  --format 'image_id={{.Id}} tags={{json .RepoTags}} digests={{json .RepoDigests}}'
~~~

`.Id` is typically the digest of the image configuration in the local image store. It is very useful for identifying which artifact a container uses, but must not be mechanically confused with the **registry image manifest digest**, which points to a different object in the OCI/Docker image format.

If the image is not yet on the host, `docker image inspect` failing to find it is normal. With private registries, pulling requires authentication and network access; not every inspect failure means "manifest does not exist".

### 2.3. Manifest Digest and Pinning Syntax

A content-immutable deployment reference looks like:

~~~yaml
services:
  api:
    image: "registry.example.com/team/api@sha256:<VERIFIED_DIGEST>"
~~~

**This is a placeholder and cannot run directly.** `<VERIFIED_DIGEST>` must be retrieved from the built/pushed artifact, cross-checked against a trusted source and the target registry. Never invent a random 64-character string and call it a valid digest.

A registry can store per-platform manifests or an image index/manifest list covering multiple platforms. Therefore, an **index-level** digest can resolve to different images for `linux/amd64` and `linux/arm64`, both belonging to the same pinned index.

### 2.4. Platform Is Part of the Reproducibility Contract

Example:

~~~yaml
services:
  api:
    image: "registry.example.com/team/api@sha256:<VERIFIED_INDEX_DIGEST>"
    platform: linux/amd64
~~~

If the image supports `linux/amd64`, this setting specifies the selected platform. It may require emulation on an ARM host; performance and kernel/syscall compatibility must still be tested. Do not force all environments to run `amd64` merely for comparison if the organization actually releases ARM images and requires native execution.

**Key point:** An **index** digest locks the allowed set of manifests, whereas a **platform-specific manifest** digest locks the artifact for that specific platform. When reporting a release, specify which level the digest belongs to and which platform actually ran.

### 2.5. Container ID Is a Runtime Identifier, Not an Image

A recreated container gets a new `.Id`. The new container can use **the same image ID** if only environment, ports, or mounts changed.

Conversely, if someone builds/pulls a new image under the same tag **without recreating the container**, the image ID pointed to by the tag on the daemon may have changed while the old container keeps running the old image ID.

Before concluding an update succeeded, inspect both:

~~~bash
cid="$(docker compose -p your-project -f compose.yaml ps -q api)"

docker inspect --format \
  'container={{.Id}} image_id={{.Image}} image_ref={{.Config.Image}} created={{.Created}}' \
  "$cid"
~~~

`your-project` is an illustrative placeholder; replace it with the actual project being investigated. If `cid` is empty, check `ps -a` and service status before inspecting.

## 3. Tags Can Be Re-Pushed: The Change Chain Leading to Drift

~~~mermaid
sequenceDiagram
    participant CI as Build pipeline
    participant R as Image registry
    participant A as Host A
    participant B as Host B

    CI->>R: push team/api:stable → digest X
    A->>R: pull team/api:stable
    R-->>A: digest X
    Note over A: Container running from X
    CI->>R: re-push team/api:stable → digest Y
    B->>R: pull team/api:stable
    R-->>B: digest Y
    Note over B: New container runs from Y
    Note over A,B: Same Compose image tag<br/>but binaries may differ
~~~

In an organization, this is not necessarily a "Docker bug": the `stable` tag is intentionally used to receive new builds. The problem is **not documenting a clear policy**. If an environment requires stability, you must select a release ID/digest, control pulls, and audit. If an environment wants to track a floating tag automatically, you must accept and monitor drift, with clear testing/rollout/rollback procedures.

A typical incident:

1. CI pushes `company/api:staging` → digest X.
2. Staging server A is already running X.
3. CI re-pushes the same `staging` tag → digest Y.
4. A container on server B is created after a pull and runs Y.
5. Both servers report `image: company/api:staging`, yet behave differently.

**Countermeasure:** Record the digest or release artifact ID in deployment metadata, display version/digest in reports, inspect actual container state, and compare against the approved manifest.

## 4. What Does Docker Compose Do on build, pull, up, or restart?

| Command | Primary Effect | Automatically Updates Running Containers? |
|---|---|---|
| `docker build -t repo:tag ...` | Builds a local image and assigns a tag. | **No.** Old containers keep running the old image ID. |
| `docker compose build api` | Builds per `services.api.build` if declared. | **No.** Needs an appropriate recreate/`up` step. |
| `docker compose pull api` | Downloads the registry image for the service. | **No.** Only prepares the image. |
| `docker compose up -d` | Creates/reconciles desired model; may recreate services when image/config differs. | **Possibly.** Does not equate to zero-downtime. |
| `docker compose restart api` | Stops and restarts the existing container. | **Does not change the image or runtime env created earlier.** |
| `docker compose up --force-recreate ...` | Intentionally recreates even if unchanged by model. | **Yes.** Increases downtime/blast radius if used carelessly. |
| `docker compose up --no-recreate ...` | Keeps existing instances without recreating. | **Does not apply new images/configs** to old containers. |
| `docker compose down` | Removes project containers/networks; usually keeps named volumes. | Not a default safe deployment command. |
| `docker compose down -v` | May delete project-scoped named/anonymous volumes. | **Dangerous for data that must be preserved.** |

### 4.1. Why `pull` Alone Is Not Enough

When a host has a container running image ID X:

~~~bash
docker compose pull api
~~~

the registry may return image Y under the same tag, yet the old container still uses X. The required next command after reviewing the target model is usually:

~~~bash
docker compose up -d --no-build
~~~

If the effective image/config changed in a way Compose detects, Compose recreates the affected container. Verify `docker compose ps -a`, container `.Image`, and real smoke tests—**never trust exit code 0 alone**.

In the lab below, the API image is **locally built**. Do not run `docker compose pull api` for `imagepin-api:...` because it is not published to a registry; use `docker build` followed by `up --no-build`.

### 4.2. `pull_policy` and Policy Boundaries

Compose supports `pull_policy` in the service model, with values/modes depending on the Compose version, for example:

~~~yaml
services:
  gateway:
    image: nginx:1.28-alpine
    pull_policy: missing
~~~

`missing` generally downloads the image only when absent from the local cache; tags like `latest` may receive special handling depending on Compose version. `always` checks/pulls from the registry on every applicable invocation, while `never` uses only locally cached images and fails if missing.

**Core point:** `pull_policy: never` or an old local cache **does not make an image secure or patched against CVEs**. `pull_policy: always` **does not make a tag immutable either**; it can cause an environment to automatically pick up a new build under the same tag. Decide whether your goal is stability or updates before choosing a policy, and check support on your target Compose version.

CLI commands also have pull flags in certain versions; do not randomly mix file-level policies with `up --pull ...`/`pull` without checking documentation and effective behavior on the runner.

### 4.3. Having Both `image` and `build` Requires a Clear Strategy

A service may declare both:

~~~yaml
services:
  api:
    image: team/api:dev
    build: ./api
~~~

Compose may choose to pull or build depending on `pull_policy`, command, and version. For a dev lab building from source, explicitly call `docker compose build` or `up --build` with the appropriate config.

If you want production **to run only built and tested artifacts**, avoid declaring `build` in the production deployment model, use an approved digest reference, run `pull` explicitly, and run `up --no-build`. That way, there is no implicit rebuild on a production host running unverified code outside CI.

## 5. What Is "Good Enough Version Pinning" for Each Environment?

| Environment | Primary Goal | Risk-Based Recommended Policy |
|---|---|---|
| Dev laptop | Easy updates without surprises while debugging | Clear release tags or digests for sensitive dependencies; allow intentional updates. |
| Test/CI | Re-run exact source/artifact to reproduce failures | Build from known commit; record image ID/digest and runner platform; prefer digests for dependent services. |
| Staging | Verify **the exact artifact** destined for prod | Pull published digest, signed/scanned per policy; same image as prod, different runtime config. |
| Production | Minimize drift and enable fast rollback | Approved immutable digest, image provenance/scan, CI-controlled promotion, logs/metrics, and rollback window. |
| Disposable demo/workshop | Easy to learn, bounded risk | Specific version tag with note that immutability is not guaranteed; never use real secrets/data. |

There is no rule saying "once you pin a digest, you never need to update". Pinning controls **when and what changes**, but ignoring base image/dependency upgrade schedules leaves you running a digest with known vulnerabilities for too long.

### 5.1. Version Control Means Managing **Intentional Change**

A complete release policy includes:

- Source revision and CI job ID that built the image.
- Repository and immutable digest after push.
- Base image digest/OS packages and dependency locks at build time.
- Built/tested platform(s).
- SBOM, signatures/provenance, and relevant vulnerability scan results.
- Release notes covering behavior, env, secrets, networks, and migrations.
- Review/approval before staging → prod promotion.
- Registry retention so old images remain pullable for rollback.
- Rebuild cadence when base images/security patches change.
- Runtime evidence: container ID, image ID, and smoke/health checks.

An image digest is **an anchor for the artifact**, not the entire environment definition.

## 6. Structure of the Compose Lab to Verify Tags and Image IDs

We will build a multi-container stack **requiring no private registry or Docker socket mount**:

- `api`: Python HTTP server stamping `APP_RELEASE` at **image build time** and receiving `APP_CHANNEL` from **runtime environment**.
- `gateway`: Nginx HTTP reverse proxy targeting hostname `api` on the Docker network, publishing only a loopback host port.
- `seed`: one-shot Alpine job creating a marker in named volume `app_state`, run only when invoked.
- `smoke`: one-shot Python job verifying release, channel, and marker through the gateway; exits non-zero if assertions fail.
- `backend`: user-defined network.
- `app_state`: named volume for simulated data, read-only from the API.

### 6.1. File Tree

~~~text
compose-image-pinning-lab/
├── compose.yaml
├── .env.rel-001
├── .env.rel-002
├── .env.mutable-001
├── .env.mutable-002
├── .gitignore
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   └── server.py
├── nginx/
│   └── default.conf
├── tests/
│   └── smoke.py
└── artifacts/
~~~

**The `.env.*` files in this lab contain only non-sensitive demo values.** `artifacts/` is used solely to record lab output and contains no user data. In production, never store PATs, DB passwords, SSH keys, or full Docker configs in `.env` and commit them.

### 6.2. `.gitignore`

~~~gitignore
artifacts/
.env.local
.env.production
secrets/
__pycache__/
*.pyc
~~~

`.gitignore` cannot revoke a secret that was already committed; when a credential is exposed, rotate/revoke it per policy.

## 7. Python API Code for the Lab

### 7.1. `api/Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

ARG APP_RELEASE=rel-001

WORKDIR /app

ENV APP_RELEASE=${APP_RELEASE} \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY server.py /app/server.py

EXPOSE 8000
CMD ["python", "-u", "/app/server.py"]
~~~

**Intentional design:** `APP_RELEASE` is baked into the image at build time; `APP_CHANNEL` is absent from the image and passed by Compose at container creation. Thus two fields prove "which binary/image" versus "which runtime config".

`FROM python:3.12-alpine` is a mutable tag, **used only to illustrate local builds**. For real releases, resolve a verified base digest and enforce update policies, dependencies/provenance, and build platforms. Building the same commit on two different days against an updated base tag can still yield different artifacts.

Never use Dockerfile `ARG`/`ENV` to store secrets; build values can appear in metadata/cache/history.

### 7.2. `api/.dockerignore`

~~~dockerignore
__pycache__/
*.pyc
.env
.env.*
secrets/
artifacts/
~~~

The build command uses `api/` as context, so the ignore file must live at **`api/.dockerignore`**. Do not keep credentials inside the context even with an ignore file; someone could alter the Dockerfile/ignore in another build.

### 7.3. `api/server.py`

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
import json
import os

APP_RELEASE = os.environ.get("APP_RELEASE", "unknown")
APP_CHANNEL = os.environ.get("APP_CHANNEL", "unspecified")
RECORD_PATH = "/data/record.txt"


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path

        if path == "/healthz":
            self.send_json(200, {"status": "ready"})
            return

        if path == "/version":
            self.send_json(200, {
                "release": APP_RELEASE,
                "channel": APP_CHANNEL,
            })
            return

        if path == "/record":
            try:
                with open(RECORD_PATH, encoding="utf-8") as file:
                    marker = file.read().strip()
            except (FileNotFoundError, PermissionError):
                self.send_json(503, {"error": "record unavailable"})
                return

            self.send_json(200, {"marker": marker})
            return

        self.send_json(404, {"error": "not found"})

    def log_message(self, fmt, *args):
        print("api:", fmt % args, flush=True)


if __name__ == "__main__":
    print(
        f"API listening on :8000 release={APP_RELEASE}",
        flush=True,
    )
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

The API uses only the standard library, requiring no pip packages. The volume holds a static file so no live DB server is needed; this is an **image/version lab**, not a production database backup guide.

### 7.4. Endpoint Meanings

| Endpoint | What It Checks | What It Does Not Prove |
|---|---|---|
| `GET /healthz` | Process is serving HTTP. | Right image version, complete volume data, or correct business logic. |
| `GET /version` | Image `APP_RELEASE` and runtime `APP_CHANNEL` values. | That the artifact is signed or free of CVEs. |
| `GET /record` | Whether API can read the marker from the named volume. | Consistency of all business data/backups. |

`APP_RELEASE` is a lab label, not a security signature. A malicious image could self-report a fake release string. Therefore, alongside the response, verify the **image ID/digest** and provenance from a trusted source.

## 8. Nginx Gateway Using Docker DNS When API Is Recreated

`nginx/default.conf`:

~~~nginx
server {
    listen 80;
    server_name _;

    # Docker embedded DNS for the user-defined network.
    resolver 127.0.0.11 valid=5s ipv6=off;
    resolver_timeout 3s;

    location / {
        set $backend "api:8000";
        proxy_pass http://$backend;

        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_connect_timeout 3s;
        proxy_read_timeout 10s;
    }
}
~~~

Nginx is configured for dynamic name resolution to reduce the risk of caching an old IP when Compose recreates the API container. Because `proxy_pass` uses a variable without a new URI, it forwards the incoming request path to the API.

This makes it easy in the lab to observe **two consecutive updates** without manually reloading the gateway whenever the container IP changes. However, DNS refresh **does not guarantee zero downtime**: requests can still fail while the API is stopped/recreated/started, and the gateway may temporarily turn `unhealthy`.

## 9. Complete `compose.yaml`: Network, Volume, Healthchecks, and Tools

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?Set APP_IMAGE}"
    environment:
      APP_CHANNEL: "${APP_CHANNEL:?Set APP_CHANNEL}"
      PYTHONDONTWRITEBYTECODE: "1"
    user: "65534:65534"
    read_only: true
    tmpfs:
      - /tmp
    volumes:
      - type: volume
        source: app_state
        target: /data
        read_only: true
    networks:
      - backend
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 5s

  gateway:
    image: nginx:1.28-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
    networks:
      - backend
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/version || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 5s

  seed:
    image: alpine:3.22
    profiles: ["tools"]
    network_mode: none
    volumes:
      - app_state:/data
    command:
      - sh
      - -ec
      - |
        if [ -e /data/record.txt ]; then
          echo "STOP: record already exists" >&2
          exit 8
        fi
        printf '%s\n' 'DEMO-RECORD-001' > /data/record.txt
        chmod 644 /data/record.txt
        echo "SEED_OK"

  smoke:
    image: python:3.12-alpine
    profiles: ["tests"]
    networks:
      - backend
    environment:
      EXPECTED_RELEASE: "${EXPECTED_RELEASE:?Set EXPECTED_RELEASE}"
      EXPECTED_CHANNEL: "${APP_CHANNEL:?Set APP_CHANNEL}"
    volumes:
      - ./tests/smoke.py:/tests/smoke.py:ro
    depends_on:
      gateway:
        condition: service_healthy
    command: ["python", "-u", "/tests/smoke.py"]

networks:
  backend:

volumes:
  app_state:
~~~

**Per-service explanation:**

- `api` mounts `app_state` read-only, runs as an unprivileged UID, and uses a read-only filesystem. These constraints reduce privileges inside the container, **not** the privileges of someone controlling the Docker daemon.
- `gateway` is the only service publishing a host port, bound to loopback so the lab is not exposed externally.
- `seed` uses `network_mode: none`, writes the marker **once**, and refuses to overwrite; it is invoked intentionally via profile. Do not let it run by default on every deploy, because a seed command could mask a switched volume or changed project.
- `smoke` has its own image and test script. It receives `EXPECTED_RELEASE` from the env file, but **does not** alter `api.APP_RELEASE` baked into the API image.
- `app_state` is a project-scoped persistent named volume. When the API is recreated for a new image, there is no need to delete the volume. `down -v` remains dangerous because it can delete this data.
- **Even `gateway` and `smoke` use image tags.** For true production reproducibility, control digests of **every service image**, not just the API.

### Do Not Confuse Changing an Image with Changing Data

If `APP_IMAGE` changes from `rel-001` to `rel-002`, the API may need recreating. However, named volume `app_state` is not "version-upgraded" with the image, and the marker inside the volume remains. If a new image alters the data schema, a separate migration/backup/compatibility policy is needed.

## 10. Smoke Test Checking Image Release, Runtime Channel, and Volume

`tests/smoke.py`:

~~~python
import json
import os
from urllib.request import urlopen

EXPECTED_RELEASE = os.environ["EXPECTED_RELEASE"]
EXPECTED_CHANNEL = os.environ["EXPECTED_CHANNEL"]

with urlopen("http://gateway/version", timeout=8) as response:
    assert response.status == 200
    observed = json.load(response)

assert observed["release"] == EXPECTED_RELEASE, observed
assert observed["channel"] == EXPECTED_CHANNEL, observed

with urlopen("http://gateway/record", timeout=8) as response:
    assert response.status == 200
    record = json.load(response)

assert record["marker"] == "DEMO-RECORD-001", record

print(
    "SMOKE_OK",
    json.dumps(observed, ensure_ascii=False),
    flush=True,
)
~~~

Two assertions catch misdeployments:

1. The new image started, yet `APP_CHANNEL` still holds an old value.
2. Runtime config was recreated, yet the image ID/release is still old.

A passing smoke test proves only the endpoints and data checked by the test. It **does not** replace image signature verification, vulnerability scanning, or full business testing.

## 11. Four Env Files to Isolate What Changes

### 11.1. `.env.rel-001`

~~~dotenv
APP_IMAGE=imagepin-api:rel-001
APP_CHANNEL=dev-demo
EXPECTED_RELEASE=rel-001
WEB_PORT=8080
~~~

### 11.2. `.env.rel-002`

~~~dotenv
APP_IMAGE=imagepin-api:rel-002
APP_CHANNEL=dev-demo
EXPECTED_RELEASE=rel-002
WEB_PORT=8080
~~~

These two files change the **image reference**; they keep `APP_CHANNEL` and the host port fixed to isolate the cause of differences when updating the API.

### 11.3. `.env.mutable-001`

~~~dotenv
APP_IMAGE=imagepin-api:lab-current
APP_CHANNEL=mutable-lab
EXPECTED_RELEASE=rel-001
WEB_PORT=8080
~~~

### 11.4. `.env.mutable-002`

~~~dotenv
APP_IMAGE=imagepin-api:lab-current
APP_CHANNEL=mutable-lab
EXPECTED_RELEASE=rel-002
WEB_PORT=8080
~~~

In the mutable pair, **`APP_IMAGE` and `APP_CHANNEL` are identical**; only `EXPECTED_RELEASE` for the **smoke test** changes to reflect the expected release. We will **reassign the local tag `lab-current`** from image `rel-001` to image `rel-002` and observe whether Compose detects the new image ID and recreates the API.

Key detail: `EXPECTED_RELEASE` belongs to `services.smoke.environment`, not `services.api.environment`. Changing this variable only alters the one-shot `smoke` service model; **it does not change the API runtime model**. When the API recreates even though `api.image` has the exact same tag, the crucial evidence is that **the image ID/tag mapping changed**.

### Check Env Files Before Practicing

The directory tree in Section 6.1 lists all four files: `.env.rel-001`, `.env.rel-002`, `.env.mutable-001`, and `.env.mutable-002`. Using two separate mutable files lets you observe the same tag switching image IDs **without manually editing an env file between runs**.

When switching scenarios, always pass the right file in `--env-file` and check the effective `docker compose config` before calling `up`.

### Do Not Mix Env Files with Credential Stores

`--env-file` only supplies variables for Compose model interpolation; it is not a secret vault. The lab files contain no tokens. In real environments, registry authentication must be managed via Docker CLI/credential helpers/CI identity, while DB/API runtime secrets are granted separately to authorized services.

If the shell has already exported `APP_IMAGE` or `APP_CHANNEL`, shell values can **override** the env file per Compose precedence. Therefore, always inspect effective config during measurements and avoid polluted shell environments.

## 12. Build Two Release Images from the Same Source Code

Place your terminal in `compose-image-pinning-lab`, with all files created:

~~~bash
docker context show
docker version
docker compose version

docker build \
  --build-arg APP_RELEASE=rel-001 \
  -t imagepin-api:rel-001 \
  -f api/Dockerfile api

docker build \
  --build-arg APP_RELEASE=rel-002 \
  -t imagepin-api:rel-002 \
  -f api/Dockerfile api
~~~

Here:

- `-f api/Dockerfile` selects the Dockerfile.
- `api` at the end is the **build context**.
- `APP_RELEASE` is a public build arg giving the two images distinct `ENV APP_RELEASE` values.
- `-t imagepin-api:rel-001` and `:rel-002` are **local tags** used by the lab to choose images.
- There is no private Docker registry, so `docker login` and `push` are not needed.
- Network access may be needed for Docker to pull the base image the first time. Without Internet/registry access, the build can fail before the lab runs.

### Inspect Image IDs Instead of Only Trusting Tags

~~~bash
docker image inspect imagepin-api:rel-001 \
  --format 'rel-001 image_id={{.Id}}'

docker image inspect imagepin-api:rel-002 \
  --format 'rel-002 image_id={{.Id}}'
~~~

With the Dockerfile above and different build args, the two images normally have different image IDs. If the output does not show this, check the build command, Docker context, and whether `APP_RELEASE` actually entered the image environment.

**Experiment limitation:** Two images having different `APP_RELEASE` values does not prove source code changed. The purpose is only to create two easily distinguishable image artifacts; in production, release versions must tie to source revisions, test results, build provenance, and artifact digests.

### Base Tags Can Change on Rebuilds

Even with the exact same `APP_RELEASE=rel-001` and identical source, a later build can produce a different image because `python:3.12-alpine` was updated, the build environment differed, or tools changed.

In production pipelines, pin a verified base image digest or lock base resolution by policy; record output artifact digests and provenance. When security patches are needed, **intentionally update the digest**, rebuild/test, and promote the new build—do not allow unobserved drift.

## 13. Compose Wrapper Function and Before/After Snapshots

To always target the same project during a lab session, define a Bash function:

~~~bash
dc() {
  local env_file="$1"
  shift
  docker compose \
    -p imagepin-lab \
    --env-file "$env_file" \
    -f compose.yaml \
    "$@"
}
~~~

**Note:** `-p imagepin-lab` fixes the project/containers/volume for the lab session. On a Docker daemon shared with other projects, choose **dedicated** project and image tags, and never use the lab to overwrite an image tag used by another workload. If a project already exists from a previous run, inspect volumes/containers before seeding; do not delete resources just for a clean demo.

### Create the Artifacts Directory Only for Lab Results

~~~bash
mkdir -p artifacts
~~~

### Snapshot Function

~~~bash
snapshot() {
  local env_file="$1"
  local name cid

  echo "=== Compose snapshot: $env_file ==="
  dc "$env_file" ps -a

  for name in api gateway; do
    cid="$(dc "$env_file" ps -q "$name")"

    if [ -z "$cid" ]; then
      echo "$name: no running container"
      continue
    fi

    docker inspect --format \
      '{{.Name}} container_id={{.Id}} image_id={{.Image}} image_ref={{.Config.Image}} created={{.Created}} started={{.State.StartedAt}}' \
      "$cid"
  done
}
~~~

Explanation:

| Field | Observed Value | What Does It Indicate? |
|---|---|---|
| `container_id` | `.Id` | Changes if a new container instance was created. |
| `image_id` | `.Image` | The actual image used by this container. |
| `image_ref` | `.Config.Image` | Reference at creation time; the tag may later point to different content. |
| `created` | `.Created` | Timestamp when the container instance was created. |
| `started` | `.State.StartedAt` | Timestamp when the process most recently started, including restarts of the same container. |

Do not compare only `StartedAt` to conclude a container was recreated: a process restart changes start time while keeping the same container ID and image ID.

### Verify the Model Before Every `up`

~~~bash
dc .env.rel-001 config -q
dc .env.rel-001 config --images
dc .env.rel-001 config --services
~~~

`config -q` validates syntax/model after interpolation; `config --images` lists image references **without verifying current registry digests**; and `config --services` shows which services exist in the model.

In real systems, full `docker compose config` output may contain sensitive interpolated values. Do not automatically upload it to public CI logs.

## 14. Scenario A — Run Release rel-001 and Capture Evidence

### 14.1. Initialize the Volume Marker (Once)

~~~bash
dc .env.rel-001 --profile tools run --rm -T seed
~~~

Expected:

~~~text
SEED_OK
~~~

If `seed` reports `STOP: record already exists`, a volume from an earlier run **already holds data**. Do not run `docker compose down -v` to force `seed` to pass; instead, inspect the project/volume or pick a new lab project in a controlled manner.

### 14.2. Start the Stack

~~~bash
dc .env.rel-001 up -d --no-build
dc .env.rel-001 ps -a
dc .env.rel-001 logs --no-color --timestamps --tail=80 api gateway
~~~

Once gateway/API are healthy:

~~~bash
curl -i http://127.0.0.1:8080/version
curl -i http://127.0.0.1:8080/record

dc .env.rel-001 --profile tests run --rm -T smoke
snapshot .env.rel-001
~~~

Expected `GET /version`:

~~~json
{
  "release": "rel-001",
  "channel": "dev-demo"
}
~~~

And smoke output:

~~~text
SMOKE_OK {"release": "rel-001", "channel": "dev-demo"}
~~~

### 14.3. Record Container and Image IDs

~~~bash
api_001="$(dc .env.rel-001 ps -q api)"
gateway_001="$(dc .env.rel-001 ps -q gateway)"

docker inspect --format '{{.Image}}' "$api_001" \
  > artifacts/api-image-id-001.txt

docker inspect --format '{{.Id}}' "$api_001" \
  > artifacts/api-container-id-001.txt
~~~

`artifacts/` keeps evidence inside the lab workspace. Never save tokens/secrets or raw inspect JSON into publicly uploaded directories.

**Note:** Nginx and API naturally have different image IDs. The key observation in the next scenario is **API before/after**, while `gateway` acts as a control service to see whether it changes or not.

## 15. Scenario B — Switch to rel-002 with a Separate Image Tag

Before updating, check the model:

~~~bash
dc .env.rel-002 config -q
dc .env.rel-002 config --images

docker image inspect imagepin-api:rel-002 \
  --format '{{.Id}}'
~~~

Execute:

~~~bash
dc .env.rel-002 up -d --no-build

curl -i http://127.0.0.1:8080/version
dc .env.rel-002 --profile tests run --rm -T smoke
snapshot .env.rel-002
~~~

Expected response:

~~~json
{
  "release": "rel-002",
  "channel": "dev-demo"
}
~~~

### 15.1. Compare IDs

~~~bash
api_002="$(dc .env.rel-002 ps -q api)"
gateway_002="$(dc .env.rel-002 ps -q gateway)"

printf 'API recreated? %s\n' \
  "$([ "$api_001" != "$api_002" ] && echo yes || echo no)"

printf 'Gateway recreated? %s\n' \
  "$([ "$gateway_001" != "$gateway_002" ] && echo yes || echo no)"
~~~

**Expected in a standard lab:**

- The API container ID **changes** because the service's image reference changed.
- `api` uses the image ID of `imagepin-api:rel-002`, not v1.
- Gateway may **keep the same container ID** because its image/config did not change. Still, the gateway can return temporary HTTP errors while the API stops/recreates.
- Named volume `app_state` still holds marker `DEMO-RECORD-001`. Changing an image does not delete named volumes.
- Image `imagepin-api:rel-001` remains available locally or in the registry for rollback; do not auto-prune during the release window.

If the gateway was recreated, investigate causes outside the API change: Nginx image pulled an update, gateway config hash changed, `--force-recreate`/dependency restart flag, concurrent operations on the same daemon, or Compose version. **Runtime evidence takes precedence over assumptions.**

### 15.2. A New Image Does Not Guarantee a Healthy Application

An API image can contain a different binary yet fail to start, fail to read the volume, or be schema-incompatible. Seeing a different `image_id` alone is not enough to declare a deployment PASS; healthchecks and smoke tests are still required.

## 16. Scenario C — **Same Tag**, Different Local Image ID

This is the clearest demonstration of why tags alone are insufficient.

### 16.1. Assign Tag `lab-current` to Image rel-001

~~~bash
docker image tag imagepin-api:rel-001 imagepin-api:lab-current

docker image inspect imagepin-api:lab-current \
  --format 'before image_id={{.Id}}'
~~~

Move the same Compose project to the model using tag `lab-current`:

~~~bash
dc .env.mutable-001 config -q
dc .env.mutable-001 up -d --no-build

curl -i http://127.0.0.1:8080/version
dc .env.mutable-001 --profile tests run --rm -T smoke
snapshot .env.mutable-001
~~~

Expect the API to run `rel-001` with `APP_CHANNEL=mutable-lab`, as that is the image currently pointed to by `lab-current`.

Capture the facts:

~~~bash
api_mutable_before="$(dc .env.mutable-001 ps -q api)"

docker inspect --format \
  'container={{.Id}} used_image_id={{.Image}} image_ref={{.Config.Image}}' \
  "$api_mutable_before"
~~~

### 16.2. Reassign **the Same Tag** to Image rel-002

~~~bash
docker image tag imagepin-api:rel-002 imagepin-api:lab-current

docker image inspect imagepin-api:lab-current \
  --format 'after image_id={{.Id}}'
~~~

**Do not call `up` yet.** At this moment, local tag `imagepin-api:lab-current` points to the `rel-002` image ID, while the running `api` container still uses the `rel-001` image ID.

Verify that gap before recreating:

~~~bash
docker inspect --format '{{.Image}}' "$api_mutable_before"

curl -i http://127.0.0.1:8080/version
~~~

Expect the API to still return `rel-001` while `docker image inspect imagepin-api:lab-current` returns the `rel-002` image ID.

**This is drift between the current tag reference and the running container's artifact**, not Docker mutating a running process's binary on the fly.

### 16.3. Let Compose Reconcile on the Same Tag

~~~bash
dc .env.mutable-002 config -q
dc .env.mutable-002 up -d --no-build

curl -i http://127.0.0.1:8080/version
dc .env.mutable-002 --profile tests run --rm -T smoke
snapshot .env.mutable-002
~~~

Compare:

~~~bash
api_mutable_after="$(dc .env.mutable-002 ps -q api)"

printf 'API container changed? %s\n' \
  "$([ "$api_mutable_before" != "$api_mutable_after" ] && echo yes || echo no)"

docker inspect --format \
  'container={{.Id}} used_image_id={{.Image}} image_ref={{.Config.Image}}' \
  "$api_mutable_after"
~~~

**Expected with standard Compose v2:** The API is recreated because the image ID pointed to by `lab-current` changed, even though `api.image` and `APP_CHANNEL` stayed the same. After `up`, `/version` returns `rel-002` and the new smoke test passes.

Specific versions, commands, or pull policies can behave differently. If the container is not recreated, check `docker compose version`, effective image, image ID, and active flags; never conclude a tag is immutable just because one test run didn't change it.

### 16.4. Lesson Applied to Registry Tags

On a registry, the equivalent of reassigning a local tag is **pushing a new manifest to the same tag**. A host that has not pulled the update can keep running X, while a host that pulled and reconciled runs Y.

The difference: local `docker image tag` **does not push** an image to a registry. The lab demonstrates reference/tag mechanics and container image IDs on a single daemon; verifying real registry behavior requires an authorized test repository and push/pull auditing.

## 17. Rolling Back to a Known Artifact Without Deleting Volumes

In the lab, after `rel-002` or the mutable tag, switch back to the previously built `rel-001` reference:

~~~bash
dc .env.rel-001 config -q
dc .env.rel-001 up -d --no-build

curl -i http://127.0.0.1:8080/version
dc .env.rel-001 --profile tests run --rm -T smoke
snapshot .env.rel-001
~~~

Expected:

~~~json
{
  "release": "rel-001",
  "channel": "dev-demo"
}
~~~

The API container may be recreated again. `app_state` remains intact; never run `down -v` to roll back a release.

### Rolling Back by Old Tag Fails If the Tag Was Overwritten

In a production registry, if tag `release-001` used to point to digest X and was later overwritten with Y, switching Compose back to `release-001` will not reproduce artifact X.

**Therefore, a release manifest must keep immutable digest X and the matching runtime config revision.** Rollback means returning to **the exact image digest + the exact config**, not just changing the text of a tag.

### Binary Rollback Cannot Roll Back Data

If the new image ran a database migration or wrote state in a new schema, the old artifact may no longer read current data. Before rolling back, evaluate backward compatibility, migrations, backups/PITR, and business continuity requirements.

Because the lab only uses a read-only marker file, no schema migration occurs; that is an explicit limitation of the exercise.

## 18. Registry Digests: Where Do They Come From and How to Verify Them?

For a local image created by `docker build`, registry `RepoDigests` may **not exist yet**:

~~~bash
docker image inspect imagepin-api:rel-001 \
  --format 'id={{.Id}} repo_digests={{json .RepoDigests}}'
~~~

If `RepoDigests` is empty, **do not derive a registry digest from a local image ID**. Distinguish local image store output from the manifest digest returned by a registry after push/pull.

### 18.1. Registry Workflow for Release Artifacts

1. CI builds the image from an approved commit and runs unit/integration tests.
2. CI pushes the image to the registry with a **build ID/commit SHA tag** under a non-overwrite policy.
3. CI reads the **registry-confirmed digest** after push and records it in the release manifest along with platform(s).
4. CI/registry enforces image provenance/signatures/SBOM/vulnerability policies.
5. Deployments use `registry/repo@sha256:digest`, never guessing from tag names.
6. Before `up`, pull the exact digest and verify success.
7. After `up`, compare container `.Image`, effective model, and smoke/health checks to confirm the running artifact.
8. Retain previous digests in the registry long enough for rollback.

### 18.2. Example Registry Manifest Inspection

When you have a real authorized registry/repository/image tag, you can use a tool capable of inspecting manifests, such as:

~~~bash
docker buildx imagetools inspect \
  registry.example.com/team/api:release-001
~~~

This is **illustrative syntax**, not a command guaranteed to run against a placeholder repository. `buildx imagetools` requires a supporting Docker CLI plugin, the registry may require login, and output depends on the manifest/index.

For a pulled Docker image, you can inspect:

~~~bash
docker image inspect \
  registry.example.com/team/api:release-001 \
  --format 'id={{.Id}} repo_digests={{json .RepoDigests}}'
~~~

The second command works only if the local Engine has an image under that reference. `RepoDigests` links the repository to known digests, but **is not independent proof** that a running container uses that artifact without inspecting the container itself.

### 18.3. Never Fabricate Digests from Tags or Release Names

A serious mistake is writing:

~~~dotenv
APP_IMAGE=registry.example.com/team/api@sha256:some-release-name
~~~

This syntax is **invalid** because the digest must be a real hash in the standard format. Another mistake is taking a Git source commit hash and appending it to `@sha256:...` as though a commit hash were a manifest digest. **Git commit SHA, image config ID, and registry manifest digest identify completely different objects.**

### 18.4. Digest Pinning Does Not Mean Skipping Scans or Updates

If digest X has a security vulnerability, do not mutate X in the registry as a fix. Build a new image Y from updated base/dependencies, test/scan/approve it, replace X with Y in the release config, roll it out, and retain a rollback path per policy.

Digest pinning makes changes **controlled**; it must never become an excuse to delay vulnerability patching.

## 19. Use **One Artifact**, Never Rebuild per Environment

A common anti-pattern:

~~~text
Dev build  -> dev tag
Staging rebuilds from source -> staging tag
Production rebuilds from source -> prod tag
~~~

Even if all three jobs check out the **same commit**, each build can pick up different base images, dependency mirrors, package versions, compilers, filesystem timestamps, or builders. Thus "same source commit" **does not guarantee** three identical image artifacts.

### A Better Promotion Flow

~~~mermaid
flowchart TD
    A["Approved commit"] --> B["CI builds one release artifact"]
    B --> C["Unit/integration tests + security checks"]
    C --> D["Push immutable release to registry"]
    D --> E["Capture verified manifest/index digest"]
    E --> F["Staging pulls digest + tests"]
    F --> G{"Staging passes policy?"}
    G -->|Yes, approved| H["Production pulls that exact digest"]
    G -->|No| I["Halt promotion, fix, and build new release"]
    H --> J["Health, smoke, metrics, and evidence"]
    J --> K["Retain old digest for rollback"]
~~~

Meaning:

- **Build once, deploy many** using the exact same artifact digest per platform.
- Dev/test/staging/prod can use **different runtime configs** and different data while knowing the exact binary running.
- An image update is **a release with metadata**, not "pull latest until errors stop".
- Rollback must use **the corresponding digest and config revision**, not just re-typing a tag that might have been re-pushed.

### 19.1. Sample Release Manifest

~~~yaml
release_id: example-release-001
source_commit: "<reviewed-commit>"
compose_revision: "<reviewed-config-commit>"
images:
  api:
    ref: "registry.example.com/team/api@sha256:<verified-api-digest>"
    platform: linux/amd64
  gateway:
    ref: "docker.io/library/nginx@sha256:<verified-gateway-digest>"
    platform: linux/amd64
tests:
  integration: passed
  supply_chain_policy: reviewed
rollback:
  previous_release_id: example-release-000
~~~

This is **illustrative metadata**, not an existing file in the lab. Values in `<...>` are unverified placeholders.

In production, also record Docker context/host name, service versions, data/migration state, secret revision metadata (never secret contents), and approval timestamps. Never place DB passwords or registry PATs in release manifests.

### 19.2. Sample Production Compose Referencing Digests

~~~yaml
services:
  api:
    image: "${API_IMAGE:?Approved immutable API image required}"
    platform: "${API_PLATFORM:-linux/amd64}"
    environment:
      APP_CHANNEL: "${APP_CHANNEL:?Environment required}"
    networks:
      - backend
    # healthcheck, volumes, and runtime secrets per actual service.

  gateway:
    image: "${GATEWAY_IMAGE:?Approved gateway digest required}"
    networks:
      - backend

networks:
  backend:
~~~

A release env file might contain:

~~~dotenv
API_IMAGE=registry.example.com/team/api@sha256:<verified-api-digest>
GATEWAY_IMAGE=docker.io/library/nginx@sha256:<verified-nginx-digest>
APP_CHANNEL=staging
API_PLATFORM=linux/amd64
~~~

**Do not run the snippet above verbatim**: the image placeholders do not exist, and `gateway` lacks real application ports/proxy config/healthchecks. It illustrates only **immutable reference structure per service**.

### 19.3. Pinning Only One Service Is Not Enough

A stack where the API pins a digest while Redis, DB, message broker, or gateway stay on `:latest` can still suffer drift when a dependency updates. A release plan must control **all images in the effective model**, including one-shot migrations, test tools, and sidecars that affect data or the environment.

A release intended to update the API should not silently update the DB image. If a CVE forces a DB update, place it in a separate release scope with backup, compatibility, and migration reviews.

## 20. Example CI Build/Publish Returning a Digest

An **illustrative** GitHub Actions workflow using a hypothetical organization's GHCR repository. Trigger manually only on trusted branches/workflows, and never grant publish tokens to unreviewed pull request code.

~~~yaml
name: Publish immutable Compose API image

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  publish:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write

    outputs:
      image_digest: ${{ steps.build.outputs.digest }}

    steps:
      - uses: actions/checkout@v4

      - uses: docker/setup-buildx-action@v3

      - uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Build and push approved image
        id: build
        uses: docker/build-push-action@v6
        with:
          context: ./api
          push: true
          tags: ghcr.io/example-org/imagepin-api:${{ github.sha }}
          build-args: |
            APP_RELEASE=${{ github.sha }}
          platforms: linux/amd64

      - name: Record registry digest
        run: |
          echo "Digest output is available for the release manifest."
          test -n "${{ steps.build.outputs.digest }}"
~~~

Constraints before using in a real project:

- Replace `example-org` with an **approved** registry namespace formatted per registry rules.
- `GITHUB_TOKEN` must have publish permissions on the target package/repository. `packages: write` in the workflow is insufficient if registry/package access policies disallow it.
- `build-push-action` outputs the pushed artifact digest; record the full `registry/repo@sha256:...` reference and manifest/index type for deployment.
- This workflow demonstrates build/push only. **It does not yet run integration tests, SBOM/signing, CVE gates, or deploy**; add appropriate jobs/gates before production promotion.
- Real CI should pin GitHub Actions by **verified commit SHA** per supply-chain policy and maintain a dependency/action update plan. `@v3`/`@v6` tags keep the example readable, not immutable guarantees.
- Never grant production Docker daemon credentials to a job that only publishes images.
- For multi-platform artifacts, build every supported platform and test each critical platform; do not assume the same index digest means the same binary architecture.

### 20.1. A Deploy Job Needs Different Permissions

The publisher job needs `push` to the right repository; staging/prod deploy jobs typically need only `pull` plus **separately granted** access to the target Docker daemon/context. Do not share one registry admin token across CI tests, publishing, and production.

If using a robot token on the CLI, a safer login method than `-p <password>` is:

~~~bash
printf '%s' "$REGISTRY_READ_TOKEN" |
  docker login registry.example.com \
    --username "$REGISTRY_READ_USER" \
    --password-stdin
~~~

This is a syntax example; there is no real token in this lesson. Never enable `set -x`, print secret variables to logs, or mount Docker client credentials into app containers. `docker logout` removes local credentials depending on the store/helper, but **does not revoke** an exposed server-side token.

### 20.2. Verify the Manifest Digest After Publishing

If the digest published by CI is recorded in the release manifest, staging/prod must pull **that exact digest**. Never rely on "just run `docker compose pull` on `:staging` and see if anything updates" as proof of running the same artifact.

When a pipeline needs to reproduce a bug from last month, the registry must still hold the released digest; registry retention/pruning is therefore part of rollback policy.

## 21. Verification Script for Images and Smoke Tests in the Lab

Optionally create `ops/verify-release.sh` (the `ops/` folder sits outside the minimal tree; create only if you want to run it). This script does not rebuild, does not pull an unpublished local tag, and does not delete named volumes. Its goal is to **capture image ID + container ID evidence** while preserving the original exit code if config/up/test fails.

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail

env_file="${1:-.env.rel-002}"

case "$env_file" in
  .env.rel-001|.env.rel-002|.env.mutable-001|.env.mutable-002)
    ;;
  *)
    echo "Only approved lab env files are accepted" >&2
    exit 2
    ;;
esac

mkdir -p artifacts

compose=(
  docker compose
  -p imagepin-lab
  --env-file "$env_file"
  -f compose.yaml
)

on_exit() {
  local original_rc="$1"
  trap - EXIT

  if [ "$original_rc" -ne 0 ]; then
    "${compose[@]}" ps -a \
      > artifacts/failed-ps.txt 2>&1 || true

    "${compose[@]}" logs --no-color --timestamps --tail=100 \
      > artifacts/failed-services.log 2>&1 || true
  fi

  # Do not down: learners need to inspect IDs after the scenario.
  exit "$original_rc"
}

trap 'on_exit "$?"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

"${compose[@]}" config -q \
  > artifacts/config-check.log 2>&1

"${compose[@]}" up -d --no-build \
  > artifacts/up.log 2>&1

cid="$("${compose[@]}" ps -q api)"
test -n "$cid"

docker inspect --format \
  'container={{.Id}} image_id={{.Image}} image_ref={{.Config.Image}} created={{.Created}}' \
  "$cid" > artifacts/api-runtime.txt

"${compose[@]}" --profile tests run --rm -T smoke \
  > artifacts/smoke.log 2>&1

cat artifacts/smoke.log
echo "VERIFICATION_PASS env=$env_file"
~~~

Run:

~~~bash
mkdir -p ops artifacts
# Save the script above into ops/verify-release.sh.
bash ops/verify-release.sh .env.rel-002
~~~

### Script Breakdown

- `set -Eeuo pipefail` ensures mandatory command failures are not silently ignored.
- `trap EXIT` saves diagnostics on failure and preserves `original_rc`, avoiding replacing a failed test exit code with the 0 exit code of `logs` or `up`.
- `docker inspect --format` extracts only necessary fields, without dumping full environment/labels/mount credentials.
- `run --rm -T smoke` runs a one-shot container; stdout/stderr is captured in `smoke.log` before the container is removed.
- There is no `down -v`, because that destroys volume data and removes the containers we need to inspect.
- Fixed artifact filenames can be overwritten across runs; real CI must isolate workspaces/run IDs.
- The script checks only local lab images; **it is not an image provenance validator** or security scanner.

For production, add context/registry preflight, image digest allowlists, backup/migration, secrets, RBAC, rollout, read-only business smoke tests, and approvals. Never copy a lab script verbatim into an environment holding user data.

## 22. Periodic Maintenance: Pin Digests While Still Patching Vulnerabilities

An environment can be reproducible yet poorly maintained if it pins an old image forever. Separate two objectives:

- **Reproducibility:** knowing clearly which artifact is running for investigation/rollback.
- **Patch management:** deciding when to swap the artifact to pick up security fixes and bug fixes.

These two objectives do not conflict. **Create new digests intentionally** through your pipeline rather than letting a floating tag change unreviewed in production.

### 22.1. Managed Image Lifecycle

| Phase | Activity | Evidence |
|---|---|---|
| Discover | Monitor upstream base images/dependencies and relevant CVEs/advisories. | Reports, severity, affected versions. |
| Triage | Evaluate exploitability, exposure, and real workload impact. | Prioritization decision, owner, policy deadline. |
| Build | Update base/dependencies, build new artifact. | Source commit, build inputs, image digest. |
| Verify | Unit/integration/security/compatibility tests. | CI results, SBOM/scan/provenance. |
| Stage | Pull exact digest, test networks/secrets/volumes/migrations. | Staging config, health, smoke. |
| Promote | Approval and bounded production rollout. | Release manifest, logs, runtime image IDs. |
| Observe | Monitor errors, latency, restarts/OOM, business functions. | Dashboards, alerts, and rollback decision. |
| Retire | Retire unused images once the rollback window closes. | Registry retention/audit, no blind pruning. |

### 22.2. Do Not Equate a CVE Automatically with a Mechanical Upgrade

An advisory may affect an installed library that the application never uses, or a critical flaw may sit directly on an exposed path in the workload. Policy decisions must weigh impact, exploit conditions, mitigations, SLAs, and scanner confidence.

Conversely, a scan reporting "zero CVEs" **does not prove an image is completely secure**. Provenance, signatures, dependency integrity, unprivileged runtime configuration, and network policies remain essential.

### 22.3. Update Cadence for Stable Environments

Illustrative principles (not an SLA for every organization):

- Security-critical: emergency path based on risk assessment.
- Periodic maintenance: review updated base dependencies/image digests on a team cadence.
- Runtime/database major upgrades: require separate compatibility, migration, backup, and rollback plans.
- Dev experiments: may allow more fluid tags, as long as you know which image ID is running.
- Prod: never run `pull latest` during peak hours hoping all services stay compatible.

Every digest change must have release evidence and an appropriate rollback path.

## 23. Why Digest Pinning Still Does Not Yield an "Identical Environment"

These layers can still differ even with an unchanged image digest:

| Layer | Example Drift | How to Record / Control |
|---|---|---|
| Docker Engine/Compose CLI | Different versions, differing merge/pull behavior. | Record Engine/Compose versions, test model on target runtime. |
| CPU/platform | AMD64 vs ARM64; index picks a different child manifest. | Record `platform` and matching manifest digest. |
| Host kernel/OS security | Kernel, cgroups, seccomp/AppArmor/SELinux. | Document host baseline and runtime policies. |
| Compose interpolation | `APP_CHANNEL` differs because shell env overrides `--env-file`. | Inspect effective model and variable sources. |
| Secrets/configs | Password, certificate, or feature flag rotated. | Version/identity metadata, never store plaintext secrets. |
| Bind mounts | Source file changed on the daemon host. | Control source/config revisions; limit production bind mounts. |
| Named volumes | DB data, Redis cache, migration state changed. | Backup/recovery points, schema version, migration tests. |
| Networks and external services | DNS, latency, third-party API behavior. | Integration tests, service contracts, metrics. |
| Resources | CPU/RAM, disk quota, OOM, filesystem permissions. | Resource policies, metrics, and platform checks. |
| Time/inputs | Clocks, random seeds, test data. | Synthetic datasets, deterministic test assumptions. |

**Conclusion:** Digest pinning is a strong condition for **artifact reproducibility**, whereas **environment reproducibility** requires controlling the model, runtime, data, and external dependencies.

### 23.1. Configuration Is Not Pinned by the Image

For instance, two deployments using the same digest X with:

~~~dotenv
APP_CHANNEL=staging
~~~

and:

~~~dotenv
APP_CHANNEL=production
~~~

are two different runtime environments. Usually that is intentional. The goal is not to make every variable identical, but to **clearly know and review permissible differences**.

### 23.2. Volumes Can Retain Old Schemas or Newer Data

Updating a database image from digest X to Y does not mean data inside the named volume is automatically compatible. For database upgrades, assess format/schema, migrations, backups, and downgrade feasibility. An image rollback does not erase committed transactions.

### 23.3. Do Not Overuse Bind Mounts in Production

If an image is digest-pinned yet executable source code is bind-mounted from the host over `/app`, the code running in the container may **differ** from the code inside that image. In release environments, avoid bind-mounting development source code and control external config files by revision/approval.

## 24. Troubleshooting When an Environment Cannot Be Reproduced

| Symptom | Hypothesis to Check | Priority Evidence / Commands |
|---|---|---|
| Two hosts share a tag yet behave differently | Tag updated between pulls; different cache. | `docker image inspect`, container `.Image`, registry manifest digest. |
| `docker compose pull` succeeds yet app stays old | Container was not recreated. | `docker inspect .Image`, `compose up`/`ps -a`. |
| `docker compose restart` still serves old version | Restart does not change container image/config. | Container ID, `.Image`, `.Created`, `.StartedAt`. |
| Two builds of same commit yield different digests | Base tag/dependency/toolchain/platform/build metadata drift. | Build logs, base digest, lockfiles, provenance. |
| `APP_IMAGE=rel-002` yet app returns `rel-001` | Wrong env precedence/context/project, tag points to old image, not recreated. | `config`, `image inspect`, `ps -q`, `inspect .Image`. |
| Same image tag, API ID suddenly changes | Tag moved image ID, config changed, or force flag used. | Before/after image IDs, effective model, Compose events. |
| `manifest unknown` when pulling digest | Wrong reference, manifest purged from registry, or provider policy. | Release manifest, registry audit/retention, exact repo+digest. |
| `no matching manifest` for platform | Image index lacks required architecture. | Manifest/index inspect, `platform`/host arch. |
| `unauthorized`/`denied` | Missing Docker CLI credential or registry scope. | Registry host, repository grant, `DOCKER_CONFIG`, login identity. |
| CI pulls fine, production fails | Different principal, token scope, platform, registry network, or digest. | CI/prod identity and exact image ref; do not over-grant permissions. |
| `config -q` passes yet image does not exist | `config` neither pulls nor verifies manifests. | `pull` exact reference, check registry access. |
| Digest pinned yet app behaves differently | Different runtime env, secrets, volume data, external APIs, CPU/kernel. | Config diff, platform/host metadata, data/schema, smoke. |
| Nginx 502 after API recreate | API not ready yet, stale DNS cache/upstream IP. | Gateway/API logs, DNS resolver, and healthchecks. |
| `image inspect` RepoDigests empty | Local build has no registry manifest digest yet. | Registry publish flow; do not treat local ID as manifest digest. |
| Prod unexpectedly upgrades DB when deploying API | Stack-wide `pull` with floating tag changed DB image. | Release scope, pinned digests for all services. |
| Rollback tag does not restore old binary | Old tag overwritten or artifact deleted. | Old digest in manifest, registry retention, backups. |
| Smoke passes yet security scanner fails | Code works but artifact fails security gate. | Policy, advisories/provenance, and image dependencies. |
| Volume data missing after update | Wrong project/context, wrong mount, or `down -v`. | `docker volume inspect`, `container .Mounts`, audit, backups. |

### Short Diagnostic Sequence

1. Record **timestamp**, source commit, Docker context, and Compose project.
2. Read effective `docker compose config` using **the exact** `--env-file` and `-f` of the invocation.
3. Inspect each service's `image` reference and expected registry digest.
4. Check the image ID the container actually uses with `docker inspect .Image`.
5. Compare against the image ID of the current local tag; if different, the image may have been pulled/built without replacing the container.
6. Check platform, image manifest/index, and registry/credential scope if pull fails.
7. Review `ps -a`, healthchecks, service logs, and smoke tests to verify the release serves properly.
8. Inspect runtime environment/volumes/state; never delete data just because a binary version is wrong.
9. If failing, collect evidence before re-rolling out or performing a controlled rollback.

## 25. Anti-Patterns in Image Version Management

### A — Writing Only `:latest` in Compose

Easy for quick prototyping, hard to identify artifacts during an incident. **Fix:** Use explicit version tags in dev, and digests/release manifests in environments requiring stability.

### B — Running `docker compose pull` on Everything Then `up` in Production

Can unintentionally upgrade the gateway, database, or sidecars due to moving tags. **Fix:** Lock image digests for the whole release, control the exact set of services changing, and prepare compatibility/backups.

### C — Trusting `restart` to Apply a New Image

`restart` does not change a container's image ID. **Fix:** Build/pull → review effective model → `up` as needed → inspect IDs → health/smoke.

### D — Using Commit SHA Tags While Allowing Overwrites

Tag names look immutable, yet the registry still accepts re-pushes. **Fix:** Enable immutable tag policies, capture the registry digest, and deploy by digest.

### E — Rebuilding Source Separately on Staging/Prod

Can pull different base/dependencies than when CI ran tests. **Fix:** Build a single artifact with provenance, promote the same digest, and change only reviewed runtime configs.

### F — Pinning Digests Forever Without Patching CVEs

Great reproducibility, neglected security maintenance. **Fix:** Track advisories, intentionally build new digests, test, and release.

### G — Pinning Only the API While Ignoring DB and Gateway

Dependency images can drift, breaking the API even with unchanged source. **Fix:** Record manifests for the entire stack and maintain a compatibility matrix.

### H — Pinning Digest While Bind-Mounting Host Source Over `/app`

The running binary/code can be shadowed by host bind mounts. **Fix:** Never mount dev code in production, and control external config revisions.

### I — Recording a Digest Without Recording Platform

An index digest can resolve different manifests on AMD64 vs ARM64. **Fix:** Record the platform and test on the target runtime.

### J — Running `docker image prune -a` Immediately After Rollout

Can delete local rollback artifacts or impact other images on a shared daemon. **Fix:** Manage retention/cleanup by ownership and rollback window, never prune indiscriminately.

### K — Printing Full `docker inspect` or Configs to Public Artifacts

Can expose environment variables, host mounts, or tokens. **Fix:** Log only allowlisted fields (IDs, status, release metadata) and keep credentials private.

## 26. Practice Exercises

### Exercise A — Separate Tag, Image ID, and Container ID

From `rel-001`, capture the image ID via `docker image inspect` and container ID/image ID via `docker inspect`. Explain what each ID represents.

**Pass criteria:** Do not call a local image ID a registry manifest digest without push/pull evidence.

### Exercise B — Build Does Not Replace Running Processes

While the stack runs `rel-001`, build image `rel-002` without calling `up`. Check `/version`.

**Pass criteria:** The new image exists locally while the old API container continues serving the old release.

### Exercise C — Two Separate Release Tags

Switch from `.env.rel-001` to `.env.rel-002` using `up -d --no-build`. Compare container IDs, image IDs, and smoke output.

**Pass criteria:** The API recreates and uses the new image; the named volume marker remains intact.

### Exercise D — Reassign the Same `lab-current` Tag

Sequentially run `tag rel-001 -> lab-current`, run, `tag rel-002 -> lab-current`, then inspect the container before `up` and after `up`.

**Pass criteria:** Prove the tag name stayed identical while the target image ID changed; the old container did not update automatically upon retagging alone.

### Exercise E — Explain Why Version Tags Can Still Be Mutable

Compare `nginx:latest`, `nginx:1.28-alpine`, an unprotected commit SHA tag, and a verified digest. Rank their artifact control strength and note limitations.

### Exercise F — Local Image Lacks `RepoDigests`

Build the lab image and inspect `RepoDigests`. Why can't `.Id` be used to reliably deduce a registry manifest digest?

### Exercise G — Two CPU Architectures

A release pins an index digest, but host A is AMD64 and host B is ARM64. What can differ? What metadata must be recorded and what tests are needed to claim support for both?

### Exercise H — `pull_policy: always` vs `never`

Describe behavior when registry tag `stable` updates, an older local image exists, and the daemon is offline. Which favors freshness, and which favors cache usage? Why does neither replace digest pinning or maintenance policies?

### Exercise I — Diagnose Pull Done Yet App Still Old

A CI log shows image Y pulled successfully, yet `/version` and container `.Image` still show X. Propose the diagnostic command sequence and the right reconciliation step.

### Exercise J — Promote One Artifact

Design a pipeline to build/test/push once, capture the registry digest, test in staging, and pull the exact digest in production. Specify separate registry permissions for publisher and deployer.

### Exercise K — CVE in a Pinned Image

An old production digest contains a dependency with a critical vulnerability. Design the flow for updating to a new digest, security gates, compatibility tests, and rollback window.

### Exercise L — Pin API While Dependencies Drift

Gateway and Redis still use floating tags. A single pull/up upgrades both services. Design a new release manifest and ways to minimize blast radius.

### Exercise M — Same Digest Yet Different Behavior

Two API containers use the exact same digest, yet `APP_CHANNEL`, volume markers, and external API endpoints differ. Why can't these be called identical runtimes?

### Exercise N — Rollback Does Not Revert Schema

Image v2 ran a data migration; rolling back to image v1 fails. Specify the compatibility/backup/PITR/expand-contract preparations needed before release.

### Exercise O — Protecting Secrets and Image Provenance

A pipeline passes a registry token via build arg and stores only `tag:stable`. List the risks and propose registry identities, secret mounts, digests, and artifact provenance.

### Exercise P — CI Script Preserving Exit Code

In `ops/verify-release.sh`, suppose `smoke` fails while `logs` captures output cleanly. Why must the job exit code remain smoke's failure rather than 0 from `logs`?

### Exercise Q — Shared Daemon and Project Names

Two jobs with different project names both build `imagepin-api:lab-current` on the same Docker daemon. What can happen? Propose per-job tags/isolated runners and full metadata.

### Exercise R — Deciding Image Cleanup After Rollback Window

After several releases, the image store/registry holds many old digests. Design retention suited to RTO and security incidents without broad pruning on a shared daemon.

## 27. Review Questions

1. Why can a container's binary change even when the Compose file does not?
2. How does `:latest` differ from `:1.28-alpine` in release selection granularity?
3. Why are both tags still mutable?
4. At what object level does an image ID differ from a registry manifest digest?
5. Can a container's `.Config.Image` stay identical even when `.Image` differs?
6. How can an image index digest lead to different platform binaries?
7. Why must `linux/amd64`/`linux/arm64` be recorded when managing multi-platform releases?
8. Does `docker compose config -q` prove an image digest exists in the registry?
9. Why does `docker compose pull` not automatically update an existing container process?
10. Does `docker compose restart` change a container's image ID?
11. When can `up` recreate a container even though the YAML `image` keeps the same tag?
12. When is `up --no-recreate` inappropriate for a new image release?
13. Does `pull_policy: always` make a tag immutable?
14. Does `pull_policy: never` patch CVEs in a cached image?
15. When both `image` and `build` are present, what must be controlled before production deployment?
16. Why can building the same source commit at two different times yield different artifacts?
17. Why does `APP_RELEASE` differ from `APP_CHANNEL` in the lab?
18. Why is the named volume not automatically deleted when the API image is recreated?
19. Why does an unchanged gateway ID not mean zero downtime?
20. Why can a commit-SHA tag still be overwritten if the registry does not enforce immutable tags?
21. How does releasing by digest make rollback more accurate than by tag?
22. In CI, who needs registry push permissions and who needs only pull?
23. What risk does `docker login --password-stdin` avoid?
24. Why shouldn't the Docker socket be mounted into the API just to pull private images?
25. Why doesn't digest pinning replace image provenance/signatures?
26. Why doesn't an image scan showing "no CVEs" prove a system is secure?
27. How should security patches be managed when images are digest-pinned?
28. Why must versions of Redis, gateway, and test tools in the stack also be recorded?
29. If you pin an image yet bind-mount dev source code, how is reproducibility compromised?
30. What roles do Docker context and project name play in verifying the right container?
31. Which fields distinguish a newly pulled image from the image a running container uses?
32. Does an image rollback automatically roll back database data/schemas?
33. When can image store pruning interfere with rollback?
34. What minimal attributes should a release manifest record?
35. Under what conditions can two environments claim to run the same artifact with approved runtime config differences?

## 28. Checklist for Controlled Image Upgrades in Docker Compose

| Verification Point | Evidence / Output |
|---|---|
| Right host/daemon/context? | `docker context show`, approved server identity. |
| Right project name and Compose files? | `-p`, `-f`, and merge order/working directory. |
| Controlled interpolation sources? | `--env-file` and shell precedence; do not print secrets. |
| Which images belong to this release? | Clearly scoped list of services/image refs. |
| Mutable or immutable tag per registry policy? | Registry policy, audit, and release history. |
| Digest retrieved from real registry artifact? | CI push output/manifest inspect, not guessed from tag name. |
| Is digest an index or platform manifest? | Platform/architecture metadata. |
| Image provenance/scan/SBOM pass policy? | Supply-chain/security gate results and approvals. |
| Dependency images controlled too? | Redis/DB/gateway/tool images, not just API. |
| Effective config valid? | `docker compose config -q` with exact invocation. |
| No unintended rebuild on production? | No `build` in deploy model, `--no-build`, and approved artifact. |
| Least-privilege registry credentials? | Separate publisher write; separate deployer pull. |
| Runtime secrets separated from build/registry auth? | Per-service grants/identities, no hardcoding. |
| Data volumes and schemas planned? | Backups, migration/compatibility, restore tests. |
| Baseline IDs/digests captured before deploy? | Container IDs, image IDs, release manifest. |
| Pull/build completed before reconciliation? | Pulled exact digest or built local lab image. |
| Clear blast radius for `up` command? | Flags, dependency graph, release plan. |
| Post-deploy readiness/smoke passing? | Health + version/channel/data assertions. |
| Runtime containers using expected image? | Verified `docker inspect .Image`/manifest mapping. |
| Monitoring errors/latency/restarts after rollout? | Logs/metrics and observation window. |
| Old digest retained long enough for rollback? | Registry retention, pull credentials, config revision. |
| CVE tracking and digest update cadence active? | Security maintenance cadence, owner, and gates. |
| Evidence captured on failure before rollback? | Logs, ps, filtered inspect, test results. |
| No careless prune/`down -v`? | Ownership and data retention policy. |
| Release recorded reproducibly? | Commit, registry digest, platform, config revision, CI run ID. |

**Key takeaway:** **A tag name is a reference, not proof of an immutable image.** To make Docker Compose environments reproducible, manage all image references, verify **registry digests/platforms** at release time, and measure **the image ID containers actually run** after `pull/build → up`. `docker compose restart` does not update an image; `docker compose up` recreates services as needed, but guarantees neither zero downtime nor data rollback. Build/test/push a single artifact, promote that exact digest through staging/prod, keep runtime configs/volumes/secrets controlled, and proactively update to new digests for security fixes. **Reproducibility and security maintenance must go hand in hand.**
