# Pushing an Image to a Registry and Re-Running by Digest

In development environments, developers frequently run `docker build -t my-api:latest .` and then `docker run my-api:latest`. Yet when moving an image from the build machine to a deployment machine, using the same **tag** does not guarantee running the same artifact: the tag can be pushed again, the registry can hold a new manifest, the destination host may use a different cache, or it may select a manifest for a different CPU architecture. When a release fails, "reverting to the old tag" likewise fails to guarantee retrieving the exact image that was tested.

This exercise belongs to the **End-to-End Practice** chapter of the Docker module covering Docker Engine, images/containers, Dockerfiles, BuildKit, registries, Compose, networking, supply-chain security, and operations/recovery. We will walk through **build → tag → push → identify manifest digest → pull by digest → re-run → prove tags can move → deploy and roll back with evidence**.

The main lab uses a small Python API and a Docker Registry running **strictly on the loopback interface of a sandbox Docker Engine**. No cloud account or push to a public namespace is needed. Extended sections cover authenticated HTTPS registries, multi-platform images, Compose, and production release workflows.

**Learning outcomes:** learners obtain two distinct manifest digests (`D1` for v1 and `D2` for v2), prove that the `:demo` tag points to v2 after re-pushing, yet running `repository@D1` still yields v1 as long as the old manifest remains available. Learners distinguish registry manifest/index digests from local image IDs, verify push/pull permissions, and plan artifact retention for rollback.

> **Principle:** A tag is a **mutable reference name**; a digest is a **content-addressed identifier for a manifest/index**. Pinning a digest selects the exact object in the registry, yet still requires trusted sources, platform compatibility, signatures/provenance, retention policies, and compatible runtime data.

## 1. Problem to Solve: Same Tag Does Not Guarantee Same Image

Suppose pipeline A builds v1 and pushes:

~~~text
registry.example.com/team/api:release
    └── sha256:D1
~~~

Then pipeline B pushes v2 to the **same tag**:

~~~text
registry.example.com/team/api:release
    └── sha256:D2
~~~

One deployment host pulling `:release` before the v2 push and another pulling afterward can end up running two different images. Conversely:

~~~text
registry.example.com/team/api@sha256:D1
~~~

requests the exact manifest/index with digest `D1` as long as the registry still serves it, without automatically shifting to `D2` when the tag moves.

~~~mermaid
flowchart LR
    B1["Build v1"] --> M1["Manifest D1"]
    B2["Build v2"] --> M2["Manifest D2"]
    TAG["Tag :release"] -->|"Before v2 push"| M1
    TAG -.->|"After v2 push"| M2
    PIN["Reference @sha256:D1"] --> M1
    M1 --> R1["Container v1"]
    M2 --> R2["Container v2"]
~~~

The diagram depicts **different points in time**, not a tag pointing to two objects simultaneously.

### 1.1. Distinguishing Identifiers

| Concept | Target object | Note |
|---|---|---|
| Registry hostname | Image registry server/endpoint | DNS/TLS and identity must be valid |
| Repository `team/api` | Storage namespace for artifacts | Has distinct push/pull permissions |
| Tags `:v1`, `:demo`, `:latest` | Reference name for manifest/index | Can be retargeted if policy permits |
| `@sha256:<64 hex>` | Manifest or OCI index digest | Content change changes digest; subject to retention |
| Image ID from `docker image inspect .Id` | Hash of local Engine's image config | **Does not automatically equal** manifest digest |
| OCI image index | List of manifests per platform | Index digest differs from platform manifest digest |
| Layer digest | Layer blob content | Distinct from manifest/index digest |
| Container ID | Specific running instance | Changes on recreate |
| Compose image reference | Intended image selection | Does not prove which digest an instance actually ran |

**Never paste a local image ID into `repository@sha256:...` without verifying it is a registry manifest digest.** Both use SHA-256 yet identify different objects.

### 1.2. Why Use Digests?

- **Reproducibility:** `@sha256` references select identical manifest/index content.
- **Auditability:** ties exact artifacts to source commits, builders, SBOMs, scans, signatures, and approvals.
- **Promotion:** avoids rebuilding for production where bytes could drift.
- **Rollback:** stores v1's reference to request the exact previous manifest.
- **Diagnostics:** compares release records against actual images on the Engine.
- **Supply chain:** signs and verifies approved artifacts before deployment.

A digest **does not lock** the runtime environment, data volumes, DB schema, DNS, host kernel, secrets, or CPU/RAM configuration. Choosing the right image is necessary yet insufficient for rolling back an application.

## 2. Lab Objectives and Permitted Scope

### 2.1. Environment Requirements

- Docker Engine running Linux containers, Docker CLI, and ability to build images from a Dockerfile.
- Ability to pull `python:3.12-alpine` and `registry:2` from an approved source, or already provisioned legitimately.
- Permission to create a registry container, one lab named volume, and two API containers on a **dedicated sandbox Engine**.
- Host loopback ports **5005, 18091, and 18092** unused; if occupied, pick different ports and update consistently.
- Docker CLI, the registry container, and push/pull commands must target **the exact same sandbox Engine**, able to access the registry via `127.0.0.1:5005`.
- On Windows/macOS Docker Desktop, verify local VM/WSL port forwarding. With remote Docker contexts, laptop `localhost` and the daemon host **differ**.
- A fresh directory containing only lab files, with no production code or secrets.

### 2.2. Actions Not to Take

- Do not push images to Docker Hub or corporate registries without authorization.
- Do not edit Docker daemon `insecure-registries` to expose an HTTP registry network-wide.
- Do not disable TLS verification on real HTTPS registries.
- Do not put registry tokens into Dockerfiles, build-args, command history, images, or Git.
- Do not use `--privileged`, host networking, or Docker socket mounts to fix push/pull issues.
- Do not delete artifacts, volumes, or containers outside verified lab names.
- Do not overwrite mutable tags in production repositories governed by immutable-tag policies.
- Do not run `docker system prune -a --volumes` for cleanup.

### 2.3. Why Loopback HTTP?

In many configurations, Docker Engine treats registries on **127.0.0.0/8** as insecure registries for local development. The lab registry is published strictly on:

~~~text
127.0.0.1:5005 (Docker host) → registry container:5000
~~~

This is **not** a production registry setup. If your sandbox Engine rejects loopback HTTP, **stop or switch to an authorized HTTPS registry**; never modify production daemon policies or bind port 5005 to all interfaces.

## 3. Build, Push, and Digest-Based Pull Flow

~~~mermaid
flowchart TB
    SRC["app.py + Dockerfile"] --> BUILD["docker build / BuildKit"]
    BUILD --> LOCAL["Local repo:demo"]
    LOCAL --> PUSH["docker push"]
    PUSH --> REG["Loopback registry 127.0.0.1:5005"]
    REG --> TAG["Tag :demo → D1 or D2"]
    REG --> PULL["docker pull repo@sha256:D1"]
    PULL --> RUN["docker run --pull=always @D1"]
    RUN --> HTTP["curl 127.0.0.1:18091"]
    REG --> CD["Compose pinned image@digest"]
~~~

- `build` creates the artifact in the builder/Engine; `tag` attaches a local reference name.
- `push` uploads blobs/manifest and updates the tag according to registry policy.
- `pull` fetches the manifest/layers onto the target Engine (potentially reusing cached blobs).
- `run` creates a container instance from the image.
- `repository@sha256` selects a manifest/index, not a local image ID.
- `docker compose up` can recreate containers to apply a different image/config; `restart` does not swap images.

## 4. Creating the Lab Application Code

Inside a dedicated directory named `docker-registry-digest-lab`, create two files:

~~~text
docker-registry-digest-lab/
├── app.py
└── Dockerfile
~~~

Never place production data, `.env` files containing secrets, SSH keys, or credentials inside the build context.

### 4.1. `app.py`

~~~python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = os.environ.get("APP_VERSION", "unset")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/healthz"):
            self.send_error(404)
            return

        body = json.dumps(
            {"status": "ok", "version": VERSION},
            separators=(",", ":"),
        ).encode("utf-8") + b"\n"

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    print(f"listen=0.0.0.0:8080 version={VERSION}", flush=True)
    server.serve_forever()
~~~

Endpoints `/` and `/healthz` return JSON with a `version` field. The API uses no DB, secrets, volumes, or external dependencies. Python `http.server` is strictly for internal lab use, not a production HTTP server.

### 4.2. `Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

ARG APP_VERSION=v1
ENV APP_VERSION=${APP_VERSION} \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

USER 10001:10001
EXPOSE 8080

HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz',timeout=2).close()"

STOPSIGNAL SIGTERM
CMD ["python", "-u", "/app/app.py"]
~~~

- `APP_VERSION` is non-sensitive data used to produce two image versions v1/v2. Never pass passwords via `ARG`/`ENV`.
- `COPY --chown` and `USER` enable non-root execution.
- `EXPOSE 8080` is metadata only; it does not publish a host port.
- `HEALTHCHECK` tests container local loopback and **does not prove** ingress or registry health.
- `STOPSIGNAL` sets the stop signal; the demo server has no production traffic draining.
- The base image uses a tag for learning convenience; production should vet and pin the base digest.

### 4.3. Build Context Must Be Inspected

`docker build .` sends the build context to the active builder; here it contains only two files. Real projects should include a `.dockerignore` excluding `.git`, logs, keys, `.env`, artifacts, and unneeded data. `.dockerignore` trims data sent to the builder yet does not replace secret management.

## 5. Preflight Engine, Names, and Host Ports

~~~bash
docker context show
docker version
docker info --format 'name={{.Name}} os={{.OperatingSystem}} arch={{.Architecture}}'
docker ps -a
docker volume ls
~~~

Confirm **nobody else's resources** collide with the expected names:

~~~text
Container: digest-lab-registry
Container: digest-lab-v1
Container: digest-lab-v2
Named volume: digest-lab-registry-data
Repository: 127.0.0.1:5005/digest-lab/api
Host ports: 5005, 18091, 18092
~~~

If names collide, choose a new namespace and update every command; never delete containers or volumes that aren't yours.

Check loopback before starting the lab registry:

~~~bash
# Expected to fail before the lab registry is created.
curl -i --connect-timeout 2 http://127.0.0.1:5005/v2/
~~~

If an existing registry responds, **do not create another registry on this port**. On a remote Engine, run checks from the **Docker host** perspective rather than assuming laptop localhost.

## 6. Start the Registry on Loopback Only

On the verified sandbox Engine only:

~~~bash
docker run -d \
  --name digest-lab-registry \
  --restart no \
  --publish 127.0.0.1:5005:5000 \
  --volume digest-lab-registry-data:/var/lib/registry \
  registry:2
~~~

This creates a registry container and dedicated named volume. The volume retains blobs/manifests across tag updates or registry restarts; it is **not an off-host backup**.

### 6.1. Verify the Registry Is Working

~~~bash
docker ps --filter name=digest-lab-registry
docker logs --tail 30 digest-lab-registry
docker port digest-lab-registry 5000
curl -i --connect-timeout 3 http://127.0.0.1:5005/v2/
~~~

A healthy V2 registry typically returns HTTP 200 for `GET /v2/` with `{}` or an empty body depending on distribution. If there is no response, check Engine, host, and network first. In PowerShell use `curl.exe` if `curl` aliases to a cmdlet.

### 6.2. Do Not Expose the HTTP Registry Externally

The local lab registry **has no authentication and no HTTPS**. Mapping is therefore loopback-only:

~~~text
HOST_BIND_IP=127.0.0.1
HOST_PORT=5005
CONTAINER_PORT=5000
~~~

Never change it to `0.0.0.0:5005:5000` to connect from another laptop or over a LAN. Docker Desktop/remote Engines can differ in port forwarding; if unreachable, stop and adjust lab topology **within permitted bounds**, never exposing an unauthenticated image upload service to the Internet.

If `docker push` prints something like `http: server gave HTTP response to HTTPS client`, the Engine may disallow HTTP on that endpoint. **Never add insecure-registries CIDRs on production**. Use an appropriate sandbox or an administrator-provided HTTPS registry.

## 7. Build v1 and Tag the Target Image

Inside the directory holding `Dockerfile` and `app.py`. On Linux/macOS Bash/WSL:

~~~bash
REPO="127.0.0.1:5005/digest-lab/api"
REF="${REPO}:demo"

docker build --build-arg APP_VERSION=v1 -t "${REF}" .
docker image inspect "${REF}" \
  --format 'local_image_id={{.Id}} platform={{.Os}}/{{.Architecture}}'
~~~

`docker build` creates a local image without uploading anything to the registry. `APP_VERSION=v1` is baked into the image environment so the API reports v1 when run.

On **Windows PowerShell**, substitute variable assignment with:

~~~powershell
$ref = "127.0.0.1:5005/digest-lab/api:demo"
docker build --build-arg APP_VERSION=v1 -t $ref .
docker image inspect $ref --format '{{.Id}} {{.Os}}/{{.Architecture}}'
~~~

Both create an image with the full reference:

~~~text
registry endpoint: 127.0.0.1:5005
repository path:  digest-lab/api
tag:              demo
~~~

### 7.1. Local Tagging Differs From Pushing

`docker image ls` only displays image references stored on that Engine. `docker tag SOURCE TARGET` attaches another alias to **the same image** in the local store without creating any manifest on the registry.

Standalone technical example:

~~~bash
# Only works if local image digest-lab-api:v1 actually exists:
docker tag digest-lab-api:v1 127.0.0.1:5005/digest-lab/api:demo
~~~

This lab builds directly with the full reference, so re-tagging is unnecessary. To upload the artifact to the server, **you must run `docker push`**.

### 7.2. Builder Note When Using Buildx

With `docker buildx build` using a `docker-container` builder, build output may stay inside builder cache without **automatically loading into the local image store**. Choose the right output option, such as `--load` for a single-platform image or `--push` when direct pushing is authorized. Never mistake "BuildKit build success" for proof that the image exists on the registry.

## 8. Push v1 and Record Manifest Digest D1

Bash:

~~~bash
docker push "${REF}"
~~~

PowerShell:

~~~powershell
docker push $ref
~~~

In the `docker push` output, find the summary line like:

~~~text
demo: digest: sha256:<D1_IS_64_REAL_HEX_CHARACTERS> size: <MANIFEST_BYTES>
~~~

That is only an **output template**. A real digest consists of prefix `sha256:` followed by **64 hex characters**; take it directly from your own push/registry output rather than copying any placeholder.

Record sheet:

~~~text
Repository: 127.0.0.1:5005/digest-lab/api
Tag: demo
Build arg: APP_VERSION=v1
Registry manifest digest D1: sha256:<64-hex-from-push-output>
Build platform: <linux/amd64-or-linux/arm64>
Build time / source revision: [fill in]
Docker context / Engine identity: [fill in]
~~~

### 8.1. RepoDigests as Cross-Check Evidence

~~~bash
docker image inspect "${REF}" --format '{{json .RepoDigests}}'
~~~

Output may contain:

~~~text
["127.0.0.1:5005/digest-lab/api@sha256:<digest>"]
~~~

`RepoDigests` lists digest-qualified references known to the Engine. The same image can hold **multiple** RepoDigests after being pushed/pulled across different repositories. Pick the entry matching the exact registry/repository; never blindly take the first entry.

### 8.2. Inspecting the Digest via the Registry HTTP API

On a host authorized to reach the loopback registry:

~~~bash
curl -sSI \
  -H 'Accept: application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json, application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.list.v2+json' \
  http://127.0.0.1:5005/v2/digest-lab/api/manifests/demo
~~~

The `Docker-Content-Digest: sha256:...` header returned by the registry gives the digest of **the selected manifest/index representation**. Registry behavior, `Accept` media types, or manifest conversions can alter the digest when querying another manifest type. Always record **both the request media types and response** when comparing.

If a real Docker Registry API is protected by auth/TLS, follow its token/challenge flow; **never** bypass authentication just to inspect manifests.

### 8.3. Verify the v1 Reference Before Continuing

~~~text
[ ] Push exited with code 0
[ ] Repo path matches the lab registry
[ ] D1 is sha256 followed by 64 hex characters
[ ] Expected app version is v1
[ ] Registry still serves manifest/index D1
[ ] Pull permission verified from sandbox Engine
~~~

Without a real `D1`, **stop** — do not proceed to `@sha256` runs using a local image ID or a placeholder digest.

## 9. Pull and Run v1 **by Digest D1**

### 9.1. Assign the Exact Observed Digest

On Bash/WSL/macOS, **replace the placeholder with the real D1**:

~~~bash
D1="sha256:REPLACE_WITH_EXACT_64_HEX_DIGEST_V1"
PIN_V1="${REPO}@${D1}"
printf 'pinned_v1=%s\n' "${PIN_V1}"
~~~

On PowerShell:

~~~powershell
$d1 = "sha256:REPLACE_WITH_EXACT_64_HEX_DIGEST_V1"
$pinV1 = "127.0.0.1:5005/digest-lab/api@" + $d1
Write-Output $pinV1
~~~

After replacement, it must match:

~~~text
127.0.0.1:5005/digest-lab/api@sha256:0123...(64 hex)
~~~

**Note:** `:demo` does not need to appear in a pinned reference. When keeping both tag and digest, OCI/Docker references also allow `repository:tag@sha256:...`, where the digest acts as the authoritative content selector when supported by the resolver; this lab uses `repository@sha256` to avoid confusion.

### 9.2. Pull the Specific Artifact

Bash:

~~~bash
docker pull "${PIN_V1}"
~~~

PowerShell:

~~~powershell
docker pull $pinV1
~~~

If it succeeds, Docker resolved the exact manifest/layers from the registry or verified matching blobs in the local content store. Layers already cached may not re-download; **that does not diminish digest-based manifest selection**.

### 9.3. Run v1 via the Pinned Reference

Bash:

~~~bash
docker run --pull=always -d --rm \
  --name digest-lab-v1 \
  --publish 127.0.0.1:18091:8080 \
  "${PIN_V1}"
~~~

PowerShell:

~~~powershell
docker run --pull=always -d --rm --name digest-lab-v1 -p 127.0.0.1:18091:8080 $pinV1
~~~

`--pull=always` tells Docker to check/pull the reference from the registry before creating the container, making the check clearer than simply running a cached local image. Depending on the Engine/registry, content verification may still reuse cached blobs.

### 9.4. Check HTTP and Runtime Evidence

From the Docker host with the published port:

~~~bash
docker ps --filter name=digest-lab-v1
docker logs --tail 20 digest-lab-v1
curl -i http://127.0.0.1:18091/healthz
~~~

Expect JSON containing:

~~~json
{"status":"ok","version":"v1"}
~~~

The app may not be immediately ready when `docker run -d` returns; inspect logs/health and retry with a bound. On PowerShell use `curl.exe -i ...`.

Cross-check the reference the container was created from:

~~~bash
docker inspect digest-lab-v1 \
  --format 'requested_image={{.Config.Image}} image_config_id={{.Image}}'
~~~

`Config.Image` is usually the image reference passed at container creation; `.Image` is the **image configuration ID**. Never interpret `.Image` as registry manifest digest D1. A sound conclusion links **pinned reference + registry evidence + actual container**.

### 9.5. Defining "Re-Run"

Two different operations exist:

- **Restarting the same container:** `docker restart digest-lab-v1` stops/starts the existing instance; it **neither re-pulls the tag nor switches images**.
- **Recreating from a pinned image:** stop the container, then `docker run --pull=always ... repo@D1` (or Compose recreate with a pinned image) creates a new instance targeting the exact manifest.

In this exercise, "re-running by digest" means **recreating from an explicit digest-pinned reference**, not merely restarting an existing container.

## 10. Build v2 and Intentionally Move Mutable Tag `:demo`

### 10.1. Change Image Content via Build Arg

In the same app/Dockerfile directory, keep the source identical and rebuild with `APP_VERSION=v2`:

~~~bash
docker build --build-arg APP_VERSION=v2 -t "${REF}" .
docker push "${REF}"
~~~

On PowerShell:

~~~powershell
docker build --build-arg APP_VERSION=v2 -t $ref .
docker push $ref
~~~

**This demonstrates tag mutability on the lab registry**; it is not a recommendation to overwrite production release tags. Registries with tag immutability reject such overwrites — a strong protective control.

### 10.2. Record Digest D2

Read the digest from the second `docker push` output:

~~~text
demo: digest: sha256:<D2_IS_64_REAL_HEX_CHARACTERS> size: <MANIFEST_BYTES>
~~~

On Bash:

~~~bash
D2="sha256:REPLACE_WITH_EXACT_64_HEX_DIGEST_V2"
PIN_V2="${REPO}@${D2}"
printf 'D1=%s\nD2=%s\n' "${D1}" "${D2}"
~~~

Expect `D1 != D2` because changing `APP_VERSION` from `v1` to `v2` alters the image config and manifest; if they match, inspect `Dockerfile`, build args, builder output, and before/after registry state rather than assuming the test passed.

PowerShell:

~~~powershell
$d2 = "sha256:REPLACE_WITH_EXACT_64_HEX_DIGEST_V2"
$pinV2 = "127.0.0.1:5005/digest-lab/api@" + $d2
Write-Output $d1
Write-Output $d2
~~~

### 10.3. Verify the Tag Now Points to v2

~~~bash
# Manifest digest for registry tag 'demo' is expected to be D2.
curl -sSI \
  -H 'Accept: application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json' \
  http://127.0.0.1:5005/v2/digest-lab/api/manifests/demo
~~~

After the v2 push, tag `demo` **points to the v2 artifact**. On real registries, tag mutation may be blocked by policy, or caching/content negotiation may apply; inspect the HTTP response and push log before concluding.

### 10.4. Run a New Container Using the Mutable Tag

Bash:

~~~bash
docker run --pull=always -d --rm \
  --name digest-lab-v2 \
  --publish 127.0.0.1:18092:8080 \
  "${REF}"
curl -i http://127.0.0.1:18092/healthz
~~~

PowerShell:

~~~powershell
docker run --pull=always -d --rm --name digest-lab-v2 -p 127.0.0.1:18092:8080 $ref
curl.exe -i http://127.0.0.1:18092/healthz
~~~

Expect body:

~~~json
{"status":"ok","version":"v2"}
~~~

### 10.5. Compare Both Containers Running Side by Side

~~~bash
curl -s http://127.0.0.1:18091/healthz
curl -s http://127.0.0.1:18092/healthz
~~~

Expect v1 and v2 respectively, even though tag `demo` has already moved to v2. An already running v1 container does not switch images simply because the registry tag changed. **A running container does not periodically poll tags to self-update.**

## 11. Re-Run v1 via D1 **After the Tag Has Moved**

This is the pivotal step of the lab.

### 11.1. Confirm v1 Evidence Is Saved

Before stopping `digest-lab-v1`, save its `curl` response, digest D1, and reference. Then stop only that lab container:

~~~bash
docker stop digest-lab-v1
~~~

Because the container was created with `--rm`, Docker removes it upon stopping. The registry container and named volume holding manifest D1 **are not removed**.

### 11.2. Recreate From the Exact Pinned Reference D1

Bash:

~~~bash
docker run --pull=always -d --rm \
  --name digest-lab-v1 \
  --publish 127.0.0.1:18091:8080 \
  "${PIN_V1}"

curl -i http://127.0.0.1:18091/healthz
~~~

PowerShell:

~~~powershell
docker run --pull=always -d --rm --name digest-lab-v1 -p 127.0.0.1:18091:8080 $pinV1
curl.exe -i http://127.0.0.1:18091/healthz
~~~

**Expect v1**, even though `:demo` currently points to v2. If the registry deleted or garbage-collected manifest D1 or revoked pull permissions, pulling D1 fails; pinning a digest **does not guarantee the artifact stays retained forever**. That is precisely why retention of rollback artifacts must be verified before release.

### 11.3. Required Result Table

| Point in time / URL | Image reference used | Expected |
|---|---|---|
| Before v2 push, `:demo` | `repo:demo` → D1 | v1 |
| After v2 push, `:demo` | `repo:demo` → D2 | v2 |
| After v2 push, `@D1` | `repo@sha256:D1` | **v1** |
| After v2 push, `@D2` | `repo@sha256:D2` | **v2** |
| Restart old v1 container | Existing container instance | Does not auto-switch to v2 |
| Recreate with `@D1` | New instance from manifest D1 | v1 while digest remains retrievable |

### 11.4. Do Not Confuse Content Addressing With Cryptographic Signatures

A matching digest proves **the manifest bytes match consistently**. It does not answer who built it, whether the base image is safe, whether the image contains backdoors, or whether the source came from an approved commit. Separate signatures, attestations, provenance, and trust policies are required.

## 12. Putting Digests Into Docker Compose and Verifying Recreate

`docker run` demonstrates single images; in projects combining APIs, databases, and reverse proxies, **pinned references belong in versioned deployment configuration**. Compose supports `image: repository@sha256:digest` instead of mutable tags.

### 12.1. Stop the v2 Demo Container to Free Host Port 18092

The previous step created container `digest-lab-v2` on port 18092. After saving evidence, stop **that exact lab container** before starting a Compose service on the same port:

~~~bash
docker stop digest-lab-v2
~~~

Do not stop `digest-lab-registry`: Compose will pull the artifact from the registry at `127.0.0.1:5005`. You may leave `digest-lab-v1` running on port 18091 for comparison.

### 12.2. Create `compose.pin.yaml`

In the same lab directory, create a third file:

~~~yaml
name: digest-lab-compose

services:
  api:
    image: "${IMAGE_BY_DIGEST:?IMAGE_BY_DIGEST must be an approved repository@sha256 reference}"
    pull_policy: always
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    ports:
      - "127.0.0.1:18092:8080"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz',timeout=2).close()"
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s
~~~

The Compose project is named `digest-lab-compose`, separate from the registry container started with `docker run`. If the project name collides with existing resources, rename it first.

**Why `pull_policy: always`?** In the lab we want to verify Compose contacts the registry for the selected reference. In production, pull/cache policies must weigh networking, availability, and digest pinning rather than blindly setting `always` for every offline-capable workload. Nor does it verify the publisher or image signature.

### 12.3. Create `.env.pin` Holding the Reference, Not Secrets

Write one line using the **real D1 you collected**:

~~~dotenv
IMAGE_BY_DIGEST=127.0.0.1:5005/digest-lab/api@sha256:REPLACE_WITH_EXACT_64_HEX_DIGEST_V1
~~~

This is **not** a runnable literal digest as written. The file holds a non-secret image reference. In production, never store passwords or tokens in `.env.pin` and never commit env files holding secrets into source repositories.

### 12.4. Validate the Model Before Running

~~~bash
docker compose -f compose.pin.yaml --env-file .env.pin config --quiet
docker compose -f compose.pin.yaml --env-file .env.pin config --images
docker compose -f compose.pin.yaml --env-file .env.pin config --services
~~~

`config --images` must print `127.0.0.1:5005/digest-lab/api@sha256:D1` with your real 64 hex digits. `config --quiet` checks model/interpolation only; it **does not** prove the registry still holds the image or that pull permissions work. Never paste full `docker compose config` output into tickets if real environment variables or secrets are present.

### 12.5. Start Compose With Pinned Digest v1

~~~bash
docker compose -f compose.pin.yaml --env-file .env.pin up -d
docker compose -f compose.pin.yaml --env-file .env.pin ps
curl -i http://127.0.0.1:18092/healthz
~~~

Once the app is ready and while D1 remains in the registry, expect JSON `"version":"v1"`, even though `:demo` already moved to D2. Compose syntax never mutates an image digest according to a tag: it deploys the exact **pinned reference** chosen by the operator.

### 12.6. Upgrade D1 to D2 as a Controlled Release

In `.env.pin`, change only the value to:

~~~dotenv
IMAGE_BY_DIGEST=127.0.0.1:5005/digest-lab/api@sha256:REPLACE_WITH_EXACT_64_HEX_DIGEST_V2
~~~

Verify and apply:

~~~bash
docker compose -f compose.pin.yaml --env-file .env.pin config --images
docker compose -f compose.pin.yaml --env-file .env.pin up -d
docker compose -f compose.pin.yaml --env-file .env.pin ps
curl -i http://127.0.0.1:18092/healthz
~~~

Expect API v2. Because the image reference changed, Compose **recreates** the container to match the new model. `docker compose restart` merely restarts the current container; it **does not reload D2 to swap the container image** like an upgrade.

### 12.7. Roll Back v2 → v1 by Digest

Restore `IMAGE_BY_DIGEST` from D2 back to **D1**, re-run `config --images`, and then `up -d`. If the registry still holds D1 and app/data remain compatible, HTTP on port 18092 returns v1 again.

**Important note:** rolling back an image does not roll back database migrations, persistent volumes, secrets, external requests, or DNS/ingress changes. The stateless Python lab avoids a database and is simpler than production in that respect.

### 12.8. Why Avoid `latest` in Compose Release Records?

Tags like `latest` or `demo` can move while the Compose file stays untouched. If a pipeline records only `image: repository:latest`, audits require extra steps to determine which manifest was actually deployed at that moment. With `@sha256`, the target artifact is recorded explicitly and can be compared across staging and production — though release configs, signatures, platforms, and registry availability must still be maintained.

## 13. Real Registries: Namespaces, Push/Pull Permissions, and HTTPS/TLS

The local lab registry has no login; **never treat it as a production security model**.

### 13.1. Pre-Checks Before Pushing to a Real Registry

| Item | Required check |
|---|---|
| Registry hostname | Correct DNS and certificate, never confusing staging/prod |
| Namespace/repository | Authorized team/org path; avoid accidental public visibility |
| Registry policy | Tag immutability/mutability, retention, quota, rate limits, vulnerability gate |
| Push identity | CI identity scoped to authorized repos only, with audit trail |
| Pull identity | Deployer/Engine limited to pulling needed repos |
| Credentials | Short-lived tokens via secret store / credential helper, never logged |
| Artifact | Exact commit/platform/digest, scan/SBOM/provenance |
| Transport | Trusted HTTPS/TLS without skipping CA/SAN verification |
| Rollback | D1 retained and pullable by digest |
| Approval | Release/security owner approves artifact promotion |

### 13.2. Logging In Safely

For a human operator on an authorized registry:

~~~bash
docker login registry.example.com
~~~

Depending on the provider, Docker CLI may use device flow, username/password, or a personal access token. In CI/CD, use **dedicated, narrowly scoped, short-lived tokens with rotation**, piped into `docker login --password-stdin` from a trusted secret store; never embed literal tokens in command lines or image metadata.

A credential helper or keychain avoids storing easily decoded auth material in `~/.docker/config.json`. Base64 inside that config file **is not secret encryption**.

### 13.3. Re-Tagging for a Real Registry Only When Authorized

Illustrative pattern — **do not run verbatim or push to an unauthorized namespace**:

~~~text
SOURCE_IMAGE=127.0.0.1:5005/digest-lab/api:demo
TARGET_IMAGE=registry.example.com/approved-sandbox/team/api:training-v2
~~~

Technically:

~~~bash
# ILLUSTRATION ONLY for a sandbox registry you own.
docker tag SOURCE_IMAGE TARGET_IMAGE
docker push TARGET_IMAGE
~~~

In the shell, substitute `SOURCE_IMAGE` and `TARGET_IMAGE` with real references. Pushing to a **different repository** can yield a different manifest digest depending on registry recompression or media-type representation, even with the same image config ID; always capture **the digest from the destination registry** instead of copying D2 from the lab registry as "production evidence."

### 13.4. Pulling From Another Engine and Credential Propagation

A deployment host needs its own registry auth; `docker login` on a laptop does not distribute credentials to CI runners or remote deployment hosts.

- Docker CLI typically forwards registry auth with pull/push requests; the remote Engine still needs DNS/network/TLS access to the registry.
- Compose, schedulers, and Swarm have distinct auth distribution mechanisms and scopes; never assume a developer's `~/.docker/config.json` exists on every worker.
- Never mount Docker client configs holding tokens into application containers.
- When using Docker Swarm `docker service create/update` or `docker stack deploy`, evaluate `--with-registry-auth` according to privilege/risk and version, and **never print secrets to logs**.
- If a registry returns `401`/`403`, inspect identity/repo scope, token expiration, and policy; never switch indiscriminately to an admin token.

### 13.5. Never Use Insecure Registries Just to "Make Push Work"

Production registries require HTTPS, valid certificate chains, matching hostnames/SANs, and sound certificate lifecycle management. If a certificate isn't trusted, install the right CA for the daemon/client instead of disabling verification. Our loopback HTTP lab registry is a **bounded educational exception**, never a pattern for deploying private registries on a LAN.

## 14. Multi-Platform Images and Two Digest Layers to Know

### 14.1. Single-Platform Manifest

The main lab runs `docker build` for the lab Engine's platform. `repository@sha256:D1` typically points to an **image manifest** for one platform, such as `linux/amd64`. The manifest references the image config and layer blobs.

~~~mermaid
flowchart TD
    TAG["repo:demo"] --> M["Image manifest D1"]
    M --> CONFIG["Image config digest C1"]
    M --> LAYER1["Layer digest L1"]
    M --> LAYER2["Layer digest L2"]
~~~

`docker image inspect .Id` typically corresponds to config digest C1, **distinct** from manifest D1.

### 14.2. Multi-Platform Image Index

A registry tag can point to an OCI image index or Docker manifest list:

~~~mermaid
flowchart TD
    TAG["repo:1.0.0"] --> IDX["Image index digest I"]
    IDX --> A["Manifest digest M-amd64"]
    IDX --> R["Manifest digest M-arm64"]
    A --> ACFG["Config + layers amd64"]
    R --> RCFG["Config + layers arm64"]
~~~

Both Linux AMD64 and ARM64 pull **the same index digest I**, yet resolve **different child platform manifests** matching their host platform. Therefore "same index digest" guarantees the same index content and platform mapping, **not that both architectures execute identical binary/layer bytes**.

### 14.3. Inspecting Manifest/Index on an Authorized Registry

~~~bash
# Example using an organization-approved reference; substitute real repo/tag:
docker buildx imagetools inspect registry.example.com/team/api:1.0.0
~~~

This displays the top-level digest, media type, and per-platform child manifests. Without Buildx, install/provision the approved plugin rather than inferring multi-platform metadata from `docker image ls`.

### 14.4. Multi-Platform Builds Are an Advanced Exercise

With a builder providing native workers or proper emulation, you can use:

~~~bash
# TEMPLATE FOR AN AUTHORIZED REGISTRY/REPO AND MULTI-PLATFORM BUILDER.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/approved-sandbox/team/api:1.0.0 \
  --push .
~~~

**Do not run verbatim**: the registry path is an example, and you need compatible Dockerfile dependencies, a configured builder, push access, and security approval. Never assume Docker Desktop or the current host automatically supports cross-platform builds.

After pushing, inspect the index digest, child manifests, and per-platform signatures/provenance. On deployment hosts, verify `linux/amd64` or `linux/arm64` matches the host; `docker run --platform` only picks among available platforms and may require emulation when differing from native.

### 14.5. Risks of Recording the Wrong Digest

- Recording `image config ID` instead of `manifest/index digest`: the pull reference may not exist in the registry.
- Recording the child AMD64 manifest and deploying to ARM64: `no matching manifest/platform` or execution failure.
- Recording an index digest while verifying only one child platform: issues in sibling child platforms can slip past.
- Copying a digest from a **source registry** for a destination registry after representation changes: never assume equality; inspect the destination registry.
- Relying on mutable tags after approval: a different artifact can be deployed once the tag moves.

## 15. Verifying Supply-Chain Evidence Against the Exact Digest

A digest solves **content identification**. Image security assurance also demands evidence of **origin and suitability**.

### 15.1. Verification Layers

| Evidence | Answers | Does NOT prove |
|---|---|---|
| SHA-256 manifest/index digest | Exact manifest content selected | That the publisher is trustworthy |
| Registry TLS/identity | Connection reached trusted server | That image code is benign |
| Digital signature | Artifact signed by policy-trusted key/identity | Absence of CVEs or runtime exploits |
| Provenance attestation | Source commit, workflow, and builder used | Automatic safety of all dependencies |
| SBOM | Recorded inventory of software components | That every dependency is safe |
| Vulnerability scan | CVEs against DB/policy at scan time | Absence of zero-day flaws |
| Runtime hardening | UID/capabilities/seccomp/resource limits | That the digest is the latest release |
| Registry immutability/retention | Reduces tag drift, retains old artifacts | Application data backups |

### 15.2. Pre-Release Control Chain

~~~mermaid
flowchart LR
    SRC["Reviewed source commit"] --> BUILD["CI/BuildKit: build artifact"]
    BUILD --> DIGEST["Record digest + platform"]
    DIGEST --> SCAN["SBOM / scan / secret checks"]
    SCAN --> VERIFY["Verify signature + provenance policy"]
    VERIFY --> GATE{"Artifact approved?"}
    GATE -->|"No"| HOLD["HOLD"]
    GATE -->|"Yes"| PROMOTE["Promote same artifact"]
    PROMOTE --> DEPLOY["Deploy by repository@digest"]
    DEPLOY --> RUNTIME["Verify running instance + SLO"]
~~~

**Never claim signature or provenance verification passed without running actual verification tools and trust policies.** This lab focuses on digest semantics and does not sign images. Real pipelines may use OCI signatures/attestations, Cosign, or an organization-chosen mechanism where **trust roots and identity policies are centrally governed**.

### 15.3. Why Separate Signing/Trust Policies From Tags?

If a policy approves `repo:release` and the tag changes afterward, approval can inadvertently cover an unvetted artifact. Approvals must bind **digest and platform**. With a multi-platform index, validate both the index and the relevant child manifests under policy.

## 16. Registry Retention, Garbage Collection, and Rollback

### 16.1. Immutable Digests Do Not Guarantee Eternal Availability

Registries enforce retention, deletion, garbage collection, quotas, cleanup jobs, account locks, or permission changes. Once tag `demo` shifts D1→D2, manifest D1 can be retained or garbage-collected depending on registry configuration and cleanup schedules.

Thus rolling back to D1 **works only as long as the registry or an approved mirror still serves D1** and the Engine has compatible platform and pull permissions.

### 16.2. Rules for Retaining Release Artifacts

- Record **D1/D2 + registry/repo + platform** in the release manifest.
- Enable retention locks, immutable release tags, or equivalent repository policies.
- Test `docker pull repository@D1` directly from an authorized recovery environment.
- Maintain a vetted registry mirror or offsite copy if RTO demands it.
- Store signatures, provenance, SBOM, and scan evidence keyed by exact digest.
- Never delete blobs/repos merely because a tag moved on to D2.
- When revoking a malicious artifact, follow quarantine/revocation procedures **and establish a separate safe rollback target**.

### 16.3. Container Rollback Differs From Data Restore

Because the lab has no database, changing the Compose reference from D2 back to D1 suffices. In production:

~~~text
Image v2  ──> DB schema v2
    |
    └── Roll back image → v1
           └── May fail to read DB schema v2
~~~

You need backward-compatible schema plans (expand–migrate–contract), consistent backups, defined RPO/RTO, versioned configs/secrets, and traffic rollback. **Never treat manifest digests as database backups.**

### 16.4. When Rollback Candidate v1 Has a CVE

An earlier approved image v1 can later gain a newly disclosed CVE or have a signing key revoked. Before rolling back, weigh security exposure against business risk per incident policy. If unsafe, the right move may be **fix-forward** or rolling back to a different vetted artifact rather than blindly reverting to D1.

## 17. Automating Digest-Based Build–Push–Deploy in CI/CD

The lab ran every step manually to expose each reference type. In CI/CD, automate the pipeline without losing **evidence of which exact artifact was approved**.

~~~mermaid
flowchart TD
    SRC["Reviewed source commit"] --> BUILD["BuildKit build / tests"]
    BUILD --> PUSH["Push to authorized registry"]
    PUSH --> CAP["Capture registry-returned digest"]
    CAP --> VERIFY["Scan / SBOM / signature / provenance"]
    VERIFY --> GATE{"Meets release policy?"}
    GATE -->|"No"| HOLD["HOLD"]
    GATE -->|"Yes"| PROMOTE["Promote exact digest"]
    PROMOTE --> DEPLOY["Deploy repo@digest"]
    DEPLOY --> SMOKE["Business smoke + runtime verification"]
    SMOKE -->|"Fail"| REC["Rollback/repair via runbook"]
    SMOKE -->|"Pass"| RECORD["Save deployment evidence"]
~~~

### 17.1. Sample Release Record

~~~yaml
release_id: DIGEST-LAB-EXAMPLE
environment: sandbox
source_revision: REPLACE_WITH_COMMIT
registry: 127.0.0.1:5005
repository: digest-lab/api
requested_tag: demo
approved_manifest_digest: sha256:REPLACE_WITH_REAL_64_HEX_DIGEST
platform: linux/amd64
builder_identity: REPLACE_WITH_REAL_BUILDER
signature_status: NOT_VERIFIED_IN_LAB
sbom_status: NOT_GENERATED_IN_LAB
target_engine: REPLACE_WITH_ENGINE
compose_project: digest-lab-compose
runtime_reference: REPLACE_WITH_REPO_AT_DIGEST
smoke_test_status: NOT_RUN
rollback_digest: sha256:REPLACE_WITH_PREVIOUS_DIGEST
decision: HOLD
~~~

Never mark `signature_status: PASS` or `smoke_test_status: PASS` simply because documentation lists expected results. Fields are **placeholders for verified evidence**, not self-filling proof.

### 17.2. Build Once and Promote the Exact Artifact

Rebuilding in staging and production from the same commit can pull updated base images, build tools, or dependencies, producing two different digests. Therefore **build once and promote the exact validated artifact** whenever possible. If copying, mirroring, or rebasing generates a new manifest, re-verify the digest and artifact evidence **at the destination registry** before deploying.

### 17.3. Critical Release Gates

| Gate | Evidence | If missing/invalid |
|---|---|---|
| Source/build identity | Commit, builder, and workflow | HOLD |
| Digest | Push output / registry manifest, exact repo | HOLD |
| Platform | Matching OS/arch, index/child manifests as needed | HOLD |
| Publisher | Registry trust, signature/provenance | HOLD |
| Security | SBOM, CVE/secret/license checks | HOLD |
| Registry access | Scoped CI push, CD pull, TLS | HOLD |
| Runtime target | Docker context/Engine/Compose image reference | HOLD |
| Data | Secrets, volumes, DB schema/backups | HOLD |
| Rollback | Previous digest still pullable, RPO/RTO | HOLD |
| Business tests | HTTP/end-to-end/metrics meeting SLO | HOLD |

**No single `docker push` or `docker compose config` command substitutes for the full set of gates.**

### 17.4. Keep CI Credentials Out of Images and Logs

Separate CI push identities from CD pull identities. Use narrowly scoped, short-lived tokens managed through a secret manager or credential helper. Never run `docker login -p PASSWORD_LITERAL`, dump `~/.docker/config.json` to logs, embed secrets in `ARG/ENV`, or mount the Docker socket into untrusted application containers.

## 18. Layer-by-Layer Troubleshooting for Push/Pull/Deploy

| Error / symptom | Likely failing layer | Verification and remediation |
|---|---|---|
| `Cannot connect to Docker daemon` | Context/socket/SSH | Verify Engine identity and permissions |
| Registry `/v2/` connection refused | Network/registry process | Check registry container and host port 5005 |
| HTTP registry queried over HTTPS | Transport policy | Use HTTP only on authorized localhost sandbox; real registries require TLS |
| `x509 unknown authority` | PKI/trust chain | Supply the proper CA; never disable TLS verify |
| `401 unauthorized` | Unauthenticated / expired token | Issue credentials per policy |
| `403 denied` | Repository scope or policy | Check namespace permissions; avoid ad-hoc admin tokens |
| `manifest unknown` | Wrong repo/tag/digest, deleted, or GC'd | Check registry manifest and retention |
| Tag overwrite rejected | Immutable tag policy | Use a new release tag rather than bypassing policy |
| `no matching manifest for linux/arm64` | Platform | Build for the target platform or multi-arch index |
| Local image ID differs from D1 | Wrong SHA object compared | Distinguish config ID from manifest digest |
| Tag pull fetches v2 yet container runs v1 | Runtime not recreated | Inspect running container and Compose model |
| `docker compose restart` stays on v1 | Lifecycle | Run `up` to apply the updated image reference |
| D1 pull fails after tag overwrite | Retention, deletion, or auth | Check D1 on registry/mirror |
| Push succeeds yet app HTTP fails | Runtime config/port/secret/DB/cgroup | Inspect logs and business health |
| Host curl fails on remote Engine | Localhost on wrong machine | Test from daemon host; never expose HTTP registry on network |
| Host port 18092 already in use | Port conflict | Stop the conflicting lab container or pick another port |

### 18.1. Read-Only Checks Before Changing Anything

~~~bash
docker context show
docker ps -a
docker images
docker logs --tail 50 digest-lab-registry
docker port digest-lab-registry 5000
curl -i http://127.0.0.1:5005/v2/
~~~

In a Bash shell with `REF` set:

~~~bash
docker image inspect "${REF}" --format '{{json .RepoDigests}}'
~~~

For Compose:

~~~bash
docker compose -f compose.pin.yaml --env-file .env.pin config --quiet
docker compose -f compose.pin.yaml --env-file .env.pin config --images
docker compose -f compose.pin.yaml --env-file .env.pin ps
~~~

`docker compose config --quiet` validates the model only; it does not check image signatures, registry certificates, or runtime responses. Never paste logs, configs, or inspects containing real credentials into public tickets.

### 18.2. A Successful Push Does Not Mean a Successful Deploy

`docker push` uploads an artifact to the registry; it neither creates nor recreates application containers. `docker pull` stages an artifact on the Engine; it does not ensure the app is listening or healthy. `docker compose up` or an orchestrator performs runtime changes; **real client smoke tests and metrics** are still required before declaring the service healthy.

### 18.3. Pulling the Exact Digest Does Not Prove Image Safety

An image can be cleanly pushed yet contain malware, an EOL base image, or vulnerable dependencies. A manifest digest only guarantees content identity; security policy still requires inspecting source, provenance, signatures/SBOM/scans, and runtime privileges for that exact artifact.

## 19. Digest-Based Release and Rollback Runbook

### 19.1. Pre-Release

1. Verify target Docker context/Engine and authorized registry/repository.
2. Record commit, Dockerfile/base image, builder, and platform.
3. Build/test and scan the image per policy; keep secrets out of build context.
4. Push and record the **registry-returned manifest digest**.
5. Verify approved digest, signature/provenance, and retention.
6. Confirm the target Engine can pull `repo@digest`.
7. Check Compose/config/secrets/volumes/DB schema/backups/ingress.
8. Save the previous digest, pull source, pre-release config, and rollback authorization.
9. Transition from HOLD to APPROVED only once mandatory gates pass.

### 19.2. During Release

1. Deploy using `repository@digest`, never mutable tags as the source of truth.
2. Confirm the rendered Compose model or orchestrator spec holds the exact digest.
3. Compare the running container reference against the approved artifact and platform.
4. Test HTTP/business endpoints from the right client and check errors, latency, logs, and metrics.
5. On failure, halt rollout and classify the fault (image/config/network/data).
6. Roll back or repair following the approved runbook without deleting volumes.
7. Preserve both before and after evidence.

### 19.3. Post-Release

~~~text
Release ID: [fill in]
Registry/repository: [fill in]
Approved digest: [fill in]
Deployed reference: [fill in]
Platform: [fill in]
Docker Engine/context: [fill in]
Container/service IDs: [fill in]
Config/secret versions: [references only]
Database schema/backup: [fill in]
Smoke test: PASS / FAIL / NOT_RUN
Performance/SLO: PASS / FAIL / NOT_RUN
Previous digest pullable: YES / NO / UNKNOWN
Owner/approver: [fill in]
~~~

If not yet measured, leave `NOT_RUN`/`UNKNOWN`; never copy PASS from examples.

## 20. Lab Acceptance: Three Independent Properties

| Property | Required evidence |
|---|---|
| **Registry holds real artifacts** | `docker push` of v1 and v2 with D1/D2, not just `docker image ls` |
| **Mutable tag moved** | `repo:demo` originally D1 then D2; updated tag serves HTTP v2 |
| **Digest pin preserves exact version** | After tag shifts to D2, recreating `repo@D1` still serves HTTP v1 |

Result sheet:

| Test | Expected | Learner evidence |
|---|---|---|
| Docker context | Exact sandbox Engine | [fill in] |
| Loopback registry | `GET /v2/` HTTP 200 | [fill in] |
| Build v1 | Image version v1 | [fill in] |
| Push v1 | Valid 64-hex D1 | [fill in] |
| Pull/run D1 | HTTP v1 on 18091 | [fill in] |
| Push v2 to same `:demo` | D2 differs from D1 | [fill in] |
| Run updated tag | HTTP v2 on 18092 | [fill in] |
| Recreate from D1 | HTTP **v1** even after tag moved to v2 | [fill in] |
| Compose pin D1 | `config --images` shows D1; HTTP v1 | [fill in] |
| Compose pin D2 | Image D2; HTTP v2 | [fill in] |
| Compose rollback D1 | Image D1; HTTP v1 | [fill in] |
| Security | No public HTTP registry, no privileged containers | [fill in] |

If loopback HTTP registries are prohibited by policy, tags are immutable, or Engine permissions prevent creating the registry container, record `SKIPPED/BLOCKED` with redacted commands and errors; **never fabricate PASS outputs**.

## 21. Safe Cleanup and Protecting D1/D2 Evidence

Clean up only after completing the lab and saving **digests D1/D2, push logs, before/after HTTP responses, and Compose pinned references**. Clean up based on an **explicit inventory**, never an Engine-wide prune.

### 21.1. Verify the Exact Engine/Project

~~~bash
docker context show
docker ps -a
docker volume ls
docker images
~~~

Clean up only after confirming those `digest-lab-*` resources were created by you and aren't shared. With a remote Docker context, containers and volumes reside on the **remote Engine host**. If any name matches a non-lab resource, stop and verify ownership with an administrator.

### 21.2. Stop the Compose Service First

Inside the directory containing `compose.pin.yaml`:

~~~bash
docker compose -f compose.pin.yaml --env-file .env.pin down
~~~

This manages only the `digest-lab-compose` project, not the standalone registry container launched via `docker run`. Never add `--volumes` to routine cleanup.

### 21.3. Stop Both API Containers If Still Running

~~~bash
docker ps -a --filter name=digest-lab-
~~~

Only for lab containers still present:

~~~bash
docker stop digest-lab-v1
docker stop digest-lab-v2
~~~

Because the API containers used `docker run --rm`, stopping them removes those instances. `docker stop` reporting "no such container" if `digest-lab-v2` was stopped earlier is normal; never escalate to `docker rm -f` on non-lab container names.

### 21.4. Remove the Registry Container, **Keep the Named Volume by Default**

~~~bash
docker stop digest-lab-registry
docker rm digest-lab-registry
docker volume inspect digest-lab-registry-data
~~~

After `docker rm`, the named volume holding manifests D1/D2 still persists, letting you replay the lab later by starting a fresh registry container attached to the same volume. **Keeping a volume does not create an off-host backup**; losing the host still loses the lab registry.

### 21.5. Remove the Volume Only Once Confirmed No Longer Needed

Only when certain `digest-lab-registry-data` belongs exclusively to this lab, holds nothing worth keeping, has no containers mounting it, and all evidence has been saved:

~~~bash
# DELETES LAB REGISTRY DATA — run only when authorized.
docker volume rm digest-lab-registry-data
~~~

Afterward D1/D2 may **no longer be pullable** from the deleted lab registry; that is expected. Never run `docker volume prune`, `docker image prune -a`, or `docker system prune -a --volumes` to sweep away unrelated host resources.

### 21.6. Do You Need to Delete Images on the Engine?

Not required. Docker may retain v1/v2/base images in local cache. Image cleanup requires disk/retention policies and checks for containers referencing each image; never delete images used by other services just because they share layers with the lab.

## 22. Production Scenario: Same Tag, Different Digest, and Wrong Platform

**Context:** CI builds a Java API using BuildKit on Linux AMD64 and pushes `registry.example.com/team/api:stable`. Staging deploys at 08:00 when the tag points to `D1`. Another pipeline overwrites `:stable` at 09:00 with `D2` without an approval record. Production pulls `:stable` at 09:30 and ends up running a different image from staging. Meanwhile an ARM64 worker fails with `no matching manifest` because the artifact was AMD64-only. When production errors spike, an operator tries rolling back via `docker compose restart` and finds the API still broken. Registry retention already purged manifest D1 after the tag moved away from it.

### 22.1. Decomposing the Incidents

| Incident | Cause to inspect | Impact |
|---|---|---|
| Staging v1, production v2 | Mutable tag drifted D1→D2 | Tested artifact differs from deployed artifact |
| ARM64 pull fails | Missing ARM64 image index/child manifest | Worker fails to start |
| Restart keeps failing | Restart does not change image or container config | Cannot roll back via restart |
| D1 cannot be pulled | Retention/GC removed manifest | Digest was fixed yet artifact is gone |
| Unapproved D2 release | Missing supply-chain/change-control gate | Cannot verify author, builder, or image validity |
| App rollback may not fix all | Config/DB schema may also have changed | Full-system recovery plan required |

### 22.2. Proposed Recovery Sequence

1. Halt rollout, preserve logs/manifest evidence, and do not wipe caches or volumes.
2. Check which digest `:stable` currently resolves to, capturing media type/index/platform.
3. Check whether D1 still exists in the registry, mirror, or backup; **never fabricate D1 from a config ID**.
4. Identify the running image version and actual platform on every container.
5. If D1 remains available and approved, deploy `repo@D1` via controlled recreate.
6. If D1 is gone, decide between fix-forward or another **vetted** rollback artifact; never pull an unverified image at random.
7. Establish same-digest artifact promotion between staging and production.
8. Build/test multi-platform or constrain scheduling to supported platforms.
9. Enable immutability/retention on release artifacts, record signatures/provenance, and monitor.
10. Validate business SLOs, data/DB schema, and rollback readiness before closing the incident.

### 22.3. Never Confuse Image Backups With Data Backups

Keeping manifest D1 lets you retrieve image v1, yet **it does not undo database transactions or schema migrations**. Those require dedicated backup/restore/RPO/RTO procedures; if DB v2 is incompatible with v1, rolling back the image alone can trigger new failures.

### 22.4. Minimum Fields for an Incident Record

~~~text
Release/incident ID: [fill in]
Expected digest + platform: [fill in]
Observed tag digest before/after: [fill in]
Actual container references and IDs: [fill in]
Registry response + media type: [fill in]
Signature/provenance approval result: [fill in]
Previous manifest still pullable?: [fill in]
DB schema/config/secret versions: [fill in]
Business error and SLO: [fill in]
Root cause, corrective action, rollback result: [fill in]
~~~

## 23. Assignments and Evaluation Rubric

### 23.1. Mandatory Tasks

Learners execute the lab steps **on a sandbox Engine** and submit:

1. `Dockerfile` and `app.py` for the v1/v2 API.
2. Evidence of running a loopback registry without exposing it to LAN/Internet.
3. v1 push log showing `D1` and the exact repository.
4. Pulling/running `repository@D1`, with HTTP returning v1.
5. v2 push to the same mutable `:demo` tag, with log showing `D2` differing from D1.
6. HTTP from a container running the moved tag returning v2.
7. Recreating `repository@D1` after the tag moved, with HTTP still returning v1.
8. Compose pinning for D1 and D2, followed by rolling back to D1 with `up` rather than `restart`.
9. A table distinguishing local image ID, manifest digest, and index digest.
10. A design for authenticating to a real registry over TLS using pull-only / push-scoped identities and retention.
11. A diagnostic table for registry 401, TLS errors, manifest unknown, and platform mismatch.
12. Cleanup strictly limited to lab resources, without Engine-wide pruning.

### 23.2. 100-Point Rubric

| Criterion | Max points | Passing condition |
|---|---:|---|
| Sandbox, context, safe scope | 10 | Correct Engine, loopback-only, zero production impact |
| Dockerfile/app and v1 build | 10 | Image runs non-root, returns JSON version v1 |
| Push + accurate D1 capture | 15 | Real manifest digest from the registry |
| Pin/pull/run v1 by D1 | 15 | Valid reference and HTTP v1 |
| Mutable tag v1→v2 | 10 | D2 != D1, tag pull returns v2 |
| Recreate D1 after tag moves | 10 | HTTP stays v1 with evidence |
| Compose pin/rollback | 10 | D1→D2→D1 via up/recreate, not just restart |
| Image/config/index/platform distinction | 5 | Local image ID not confused with manifest digest |
| Registry auth, supply chain, retention | 10 | HTTPS/IAM/approval, rollback artifact retention |
| Cleanup and before/after reporting | 5 | No deletion of non-lab volumes/images |
| **Total** | **100** | Genuine evidence, never self-filling PASS |

If policy forbids loopback HTTP registries or Engine permissions prohibit creating a registry container, record `BLOCKED/SKIPPED` with evidence and propose a plan using an authorized HTTPS sandbox registry. Never lower security controls merely to score full marks.

### 23.3. Extension Exercises

**A. Two distinct machines:** using an HTTPS sandbox registry and two authorized Engines, build/push on Engine A, pull `repo@D1` on Engine B, verify version v1, and explain whether layer cache on Engine B alters the digest selector.

**B. Two CPU architectures:** publish an OCI image index for `linux/amd64` and `linux/arm64`, record the index digest and both child manifest digests, and analyze why having the same index digest does not mean identical executable bytes.

**C. Retention:** design a policy retaining at least three approved releases, verify pullability of each digest, run a tabletop simulation of registry GC removing D1, and reconcile with RTO/RTO requirements.

**D. Supply-chain approval:** define gates checking publisher identity, signature, provenance, SBOM, CVEs, secrets, platform, and previous-digest pullability. Explain when a release must HOLD even after `docker push` succeeds.

## 24. Self-Check Questions

- **Do tag and digest have the same semantics?** No; a tag can be retargeted, whereas a digest identifies manifest/index content.
- **Does `docker tag` upload an image to the registry?** No, `docker push` is required.
- **Does `docker image ls` prove the registry received the image?** No.
- **Is a D1 taken from `docker image inspect .Id` guaranteed right?** No; `.Id` is normally the config ID, different from the manifest digest.
- **Can `RepoDigests` hold multiple values?** Yes; you must select the entry for the exact repository.
- **Does a successful `docker push` prove the app is deployed?** No.
- **When `:demo` moves to D2, does a container already running D1 switch to v2?** No.
- **Does `docker restart` pull a new tag?** Not in the sense of recreating with a new image.
- **After v2 is pushed, which image does `repository@D1` select?** Manifest D1, provided the registry still serves it.
- **Can you pull by digest if the registry already deleted D1?** Not guaranteed; retention or mirroring is required.
- **Can recreating from D1 still break if the environment or DB changed?** Yes.
- **Does a digest replace signatures and provenance?** No.
- **Does an HTTPS registry replace vulnerability scanning?** No.
- **Should you disable TLS verification to push to a real registry?** No.
- **Should you bind the lab HTTP registry on `0.0.0.0`?** No.
- **Does a registry 401/403 always mean a wrong digest?** No; it can be credentials or IAM scope.
- **If an immutable tag rejects an overwrite, should you disable immutability?** No; use a new release tag per policy.
- **Does a multi-platform index digest equal a child platform manifest digest?** No.
- **Can `docker run --platform` always run foreign host architectures?** No; manifests or emulation may be unavailable.
- **Why can the same index digest yield different executable bytes on AMD64 vs ARM64?** Because the index points to different child platform manifests.
- **Does `docker compose restart` apply a newly edited `image: repo@D2`?** No; `up`/recreate is required.
- **Does `docker compose config --images` prove the image has been pulled?** No; it only prints references from the model.
- **Does `pull_policy: always` verify image signatures automatically?** No.
- **Does an image rollback undo schema migrations or external writes?** No.
- **Does sharing a digest between staging and prod guarantee identical runtime config?** No.
- **What should be retained for audits?** Repo/digest/platform, commit/build, signatures, registry, target, runtime reference, data/config, approval, and smoke test results.
- **In this lab, should you delete the named volume while still intending to test D1?** No; the volume stores the registry manifests.
- **Can example `sha256:<...>` placeholders be treated as real digests?** No.
- **Which result proves the core objective?** After the tag moves to D2, recreating from `repo@D1` still serves v1.

**Conclusion:** Pushing an image to a registry and re-running by digest involves **two contracts to verify**: the registry genuinely retains the exact manifest/index content, and the deployment environment explicitly selects the approved `repository@sha256:<digest>`. Tags are human-friendly yet mutable; digests preserve content identity as long as the artifact persists. The v1→D1, v2→D2, and post-tag-move D1-recreate flow proves that difference. In production, reproducibility also relies on **platform compatibility, signatures/provenance, IAM/TLS, registry retention, data/config management, and verified rollbacks**; a digest alone neither creates HA nor guarantees application safety.

## Official References

- [Docker Docs — Docker image push](https://docs.docker.com/reference/cli/docker/image/push/): image references and pushing.
- [Docker Docs — Docker image pull](https://docs.docker.com/reference/cli/docker/image/pull/): pulling images by tag or digest.
- [Docker Docs — Docker image tag](https://docs.docker.com/reference/cli/docker/image/tag/): attaching local reference names.
- [Docker Docs — Docker container run](https://docs.docker.com/reference/cli/docker/container/run/): creating containers from image references.
- [Docker Docs — Docker login](https://docs.docker.com/reference/cli/docker/login/): registry authentication and credential helpers.
- [Docker Docs — Docker Buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): inspecting registry manifests and indexes.
- [Docker Docs — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): multi-architecture images and indexes.
- [Docker Docs — Build attestations](https://docs.docker.com/build/metadata/attestations/): provenance and SBOMs.
- [Docker Docs — Dockerfile best practices](https://docs.docker.com/build/building/best-practices/): build security and reproducibility.
- [Docker Docs — Docker Compose image/service reference](https://docs.docker.com/reference/compose-file/services/): `image` and `pull_policy`.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): interpolation and model validation.
- [Docker Docs — Docker Compose up](https://docs.docker.com/reference/cli/docker/compose/up/): creating and recreating services from the model.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): targeting exact local/remote Engines.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): manifest, index, config, and layer content descriptors.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): Registry API and manifest/blob content.

Exact outputs and semantics can depend on Docker Engine/Compose/Buildx versions, registry distribution, platform, backend networking, and retention policies. For real systems, **verify against the exact authorized Engine/registry, record the real digest from the registry, and validate runtime evidence** rather than treating placeholders or expected sample outputs as proof of successful deployment.
