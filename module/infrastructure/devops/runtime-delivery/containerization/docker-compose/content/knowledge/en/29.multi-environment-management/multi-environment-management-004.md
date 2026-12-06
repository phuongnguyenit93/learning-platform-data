# Using Verified Images Instead of Uncontrolled Rebuilds per Environment

> **Chapter:** Multi-environment Management  
> **Module:** DEVOPS_DOCKER_COMPOSE — Use Docker Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks; practice building reproducible development or integration-testing stacks, and handling dependencies, secrets, persistent data, and runtime issues.

A development team has three environments: **development**, **staging**, and **production**. All three run the same API service via Docker Compose. If each environment independently runs `docker compose up --build` from available source, they can accidentally run **three different images** even when all three carry the same version label. Changes in build context, dependencies fetched at different times, base image tags moving to newer releases, cache differences, or pipelines checking out the wrong commit can all alter the artifact.

When staging passes tests, yet production **builds from scratch**, staging results are no longer reliable proof that **the exact artifact** production is about to run has been tested. To reduce this risk, separate:

1. **Build:** produce an image from a controlled commit/source.
2. **Verify:** test that image, scan for vulnerabilities, verify provenance/policy, and approve **the artifact identity**.
3. **Publish:** push the image to a managed registry and record the immutable digest of the image content.
4. **Promote:** dev/staging/prod run **the exact approved image**, without rebuilding from source at each destination.
5. **Configure:** change host, URL, secrets, resource limits, networks, volumes, and replicas per environment **without modifying binaries/code inside the image**.
6. **Observe/rollback:** confirm which image is actually running and be able to revert to a previous artifact if needed.

This is the **build once, deploy many** principle. It does not guarantee every environment behaves identically — data, kernels, CPU architectures, configuration, and external dependencies can still differ — but it eliminates a major variable: **drift from uncontrolled rebuilds**.

This lesson covers Docker image IDs vs. registry digests, using `image`/`build` in Compose, per-environment configuration, promotion pipelines, secret management, and rollback. The self-contained lab demonstrates **building a single Python image**, running it across two Compose projects with different runtime configs, and proving both containers use **the same image ID on the same Docker Engine**.

## 1. Objectives and Prerequisites

After this lesson, you can:

1. Explain why "same Dockerfile" or "same tag" **does not** prove two environments are running the same artifact.
2. Distinguish **source commit**, **image tag**, **local image ID**, **registry manifest digest**, and **multi-platform index digest**.
3. Design a pipeline that builds once, tests and approves, and then promotes **the same image digest** to staging/production.
4. Write a Compose deployment with `image:` and **without `build:`**, distinguishing `up --build`, `up --no-build`, `--pull`, and `docker compose pull`.
5. Use `--env-file`, `environment`, and override files in a controlled way without baking secrets or environment URLs into the image.
6. Inspect `docker compose config --images`, `docker image inspect`, `docker inspect .Image`, and registry digests at the proper layer.
7. Run a two-project isolated lab, understanding why **identical image IDs** yield different HTTP responses due to environment variables.
8. Recognize failures caused by mutable tags, cache/build context, architecture, env precedence, profiles, persistent volumes, and database migrations.
9. Recommend controls for artifact provenance, scanning/signing, registry permissions, promotion approvals, and safe rollback.

**Prerequisites:** Running Docker Engine or Docker Desktop, Docker Compose V2, terminal, editor, and ability to pull the base image:

```bash
docker compose version
docker version
docker context show
```

The lab uses `python:3.12-alpine` to build **once only**. No private registry or push permissions are needed for the lab. Registry examples later in the lesson are **deployment scenarios** where placeholders must be replaced with real verified registries/digests if applied.

## 2. Why Building Separately per Environment Is Uncontrolled

### 2.1. One Dockerfile can produce different results

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY src/ ./src/
CMD ["python", "-m", "src.main"]
```

This is an architectural example, **not yet runnable**, as `requirements.txt`/`src.main` are not provided in this section. Suppose the image is built three times:

```text
Git commit C
      |
      +-- Dev runner ----- docker build -----> IMAGE A
      |
      +-- Staging runner - docker build -----> IMAGE B
      |
      +-- Prod runner ---- docker build -----> IMAGE C

                A, B, C are NOT AUTOMATICALLY identical
```

Differences can arise from:

- `FROM python:3.12-alpine` is a **tag that can move** over time unless pinned by digest.
- Packages installed over the network can change due to loose lockfiles or upstream package changes.
- `COPY` pulls build context from different directories/commits; untracked files in Git may slip in.
- Build args, build timestamps, toolchains, CPU architectures, locales, or build environment variables differ.
- CI runners use different BuildKit/cache/network/mirror setups.
- One environment built from a new Git tag while another still uses an older commit.
- A Dockerfile downloads scripts/artifacts without checksums/provenance.

**Do not inversely conclude that separate builds must inevitably differ:** fully reproducible builds *can* yield the same digest when all inputs are locked. However, operating under "each environment just rebuilds" neither **proves nor enforces** that. Building once and promoting by digest significantly shrinks the surface for divergence.

### 2.2. Same tag name does not guarantee same content

```text
registry.example.com/team/api:1.0.0
```

A tag is a **named reference** to a manifest; a registry may allow overwriting tags. Today `:1.0.0` points to digest D1; tomorrow someone pushes again and it points to D2. If staging pulls D1 while production pulls D2, matching version labels **do not prove** identical artifacts.

Labels like `stable`, `latest`, and `main` are updated even more frequently. Even a tag containing a commit SHA is only a naming convention; registry policies are needed to block overwrites and **verify the actual digest**.

### 2.3. Key condition for a test run to hold value

To say "production is running the image that passed staging," you must be able to trace:

```text
Approved commit/source
       |
       v
Build job (with lockfile, build args, deterministic toolchain)
       |
       v
Image artifact + image/manifest digest
       |
       v
Functional tests + security checks + approval
       |
       v
STAGING runs the exact artifact
       |
       v
PRODUCTION receives the exact approved digest
       |
       v
Observe image/runtime, canary, rollback
```

If production builds anew, the link from staging tests to the production artifact is broken.

## 3. Properly Understanding Image ID, Tag, and Digest

### 3.1. Four common identifiers

| Identifier | Example | Question it answers | What to remember |
|---|---|---|---|
| **Source commit** | Git commit SHA | What was the source at release time? | Does not fully describe base image, dependencies, build args |
| **Image tag** | `team/api:1.0.0` | Convenient name to reference an image? | Can be moved to point to a different artifact |
| **Local image ID** | `sha256:...` from `docker image inspect .Id` | Which image config/object does the local Docker Engine know? | Suitable for comparing on the **same daemon/same platform** |
| **Registry digest** | `registry.example.com/team/api@sha256:...` | What manifest/index content is fetched via the registry? | Content-addressed; must select/verify the right object and registry |

Do not equate a local image ID with a manifest digest. An Image ID typically corresponds to the hash of the **image configuration**, whereas a registry digest corresponds to a **manifest** or **multi-platform index**, which also describes layers/platforms.

### 3.2. Why digests are preferred for promotion

```text
By TAG:
  api:release-42 -> today D1, tomorrow maybe D2

By DIGEST:
  api@sha256:D1 -> references manifest/index content D1
```

Referencing by digest lets Docker/registry verify that the returned content matches that identifier. If an artifact's bytes change, the digest changes; it cannot silently swap to another manifest while keeping the same digest under hashing mechanisms.

**A digest does not guarantee the artifact is trustworthy functionally or security-wise.** An image containing malware or CVEs still has a valid digest. Provenance, signatures/verification policies, vulnerability scanning, functional tests, and approvals are still required.

### 3.3. Multi-platform images: same release, image IDs may differ

A release can be pushed as an **image index** containing manifests for `linux/amd64` and `linux/arm64`:

```text
team/api@sha256:INDEX_DIGEST
           |
           +-- linux/amd64 -> AMD64 manifest -> image config ID A
           |
           +-- linux/arm64 -> ARM64 manifest -> image config ID B
```

Two hosts with different architectures can pull **the same index digest** yet create containers using **two different image config IDs**. That can be completely normal. On each host, inspect the platform, index/manifest digest, and actual image; do not enforce a rule that "every architecture must share the same local `.Image`."

For a lab using **one Docker Engine, one local image, and one platform**, comparing local image IDs is appropriate evidence.

### 3.4. Using both tag and digest in release records

A release manifest should record both a **human-readable tag** and the **approved digest**:

```yaml
# Release documentation example, not a runnable Compose deploy.
source_commit: "<real commit>"
image_tag: "registry.example.com/team/api:release-42"
image_reference: "registry.example.com/team/api@sha256:<real digest>"
platforms:
  - linux/amd64
  - linux/arm64
approval: "<test/approval ID>"
```

These placeholders **are not valid digests to pull**. When deploying, use **values provided by the verified pipeline**; do not manually compute/guess hashes and do not copy `<real digest>` literally.

## 4. Distinguishing Build-Time Configuration from Runtime Configuration

### 4.1. What belongs in the image

Typically an image contains:

- Application code/compiled artifacts of a release.
- Runtime and dependencies built in a controlled manner.
- Default command/entrypoint, libraries, static assets.
- **Shared non-sensitive** configuration used by every artifact.

An image should not contain database passwords, access tokens, private keys, environment-specific secret URLs, or source workspaces that exist only on a laptop.

### 4.2. What belongs to the runtime environment

| Content | Example | How should it be supplied? |
|---|---|---|
| DB/cache/broker hostname | `db`, `cache`, `broker` | `environment`/runtime config |
| Internal service port | `5432`, `6379`, `5672` | Runtime config |
| Feature flag/timeout | `REQUEST_TIMEOUT=3` | Validated runtime config |
| Published host port | `127.0.0.1:18080:8000` | Per-environment Compose overlay/env |
| Replicas/resources | `--scale`, `mem_limit` | Compose deployment config |
| Credentials | DB password/token | Secret manager/Compose secrets per policy |
| Persistent data | DB volumes, uploads | Separate storage/backup/migration |
| Release image | `api@sha256:...` | Verified, approved artifact |

**"Same image" does not mean "same secrets/DB/ports."** Staging and production should use distinct identities and data per policy while keeping the application artifact identical.

### 4.3. Avoid using `ARG`/`ENV` to bake environment-specific values

```dockerfile
ARG API_ENDPOINT
ENV API_ENDPOINT=$API_ENDPOINT
```

If each environment rebuilds just to change `API_ENDPOINT`, the resulting images can differ. If the value is also a secret, it risks appearing in metadata/layers/build history. For ordinary runtime variables, pass via `environment` or config files. For secrets, use proper secret mechanisms.

Build arguments remain useful for inputs that **truly belong to the build artifact** (target platform, approved compile-time features), but any change to a build argument affecting the artifact must be treated as **a different build/release**, requiring re-testing and re-identification.

## 5. Role of `build` and `image` in Docker Compose

### 5.1. Development Compose may include `build`

```yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
    image: team/api:dev
```

This configuration is helpful when a developer intentionally builds an image from source. However, if staging/prod are deployed with a file containing `build` and someone runs `docker compose up --build`, Compose can build a new image directly in that environment.

Do not assume having `image` alongside `build` means the artifact is "frozen." `image` acts as an output or input name/tag depending on workflow and pull policy; know which command is being executed.

### 5.2. Deployment Compose should reference released images

```yaml
services:
  api:
    image: "${APP_IMAGE:?APP_IMAGE must be an approved image reference}"
    environment:
      APP_ENV: "${APP_ENV:?APP_ENV required}"
```

This is a structural example. **There is no `build:`**, so the Compose deployment has no directive to build the application image from source in this service. `APP_IMAGE` must be supplied from a verified release.

For critical environments, the source providing `APP_IMAGE` should be constrained by policy/approval so nobody can arbitrarily point to another tag. Allowing users to freely override `APP_IMAGE` can bypass all prior testing.

### 5.3. Commands with different semantics

| Command | Can build? | Can pull image? | When to use? |
|---|---|---|---|
| `docker compose build` | **Yes**, for services with `build` | May fetch base/build dependencies | Controlled build jobs |
| `docker compose up --build` | **Yes**, builds image before starting | Depends on config/pull policies | Local development, **not** default for promotion |
| `docker compose up --no-build` | **Does not build service images** | **Can still pull** if needed by policy | Deploying from existing/pulled images |
| `docker compose pull` | Does not build app | **Yes**, pulls service images | Preparing artifacts from registry |
| `docker compose up --no-build --pull never` | No build | Does not pull from registry in this command | **Offline lab** with local image already present; not production default |
| `docker compose up -d` | Depends on model and image/build policy | Depends on image/pull policy | Needs review; do not assume "no build" |

**Note:** `--no-build` does not guarantee an image is **verified**; it only stops Compose from running `build` during `up`. If referencing a mutable tag, Compose can still pull a new manifest or use a local image with the same tag but different content.

A safe deployment requires an **approved image reference**, a non-building command, controlled pull steps, and post-deploy verification of the actual artifact.

### 5.4. `pull_policy` and version selection

Compose has a `pull_policy` field describing when to fetch images from a registry (such as `always`, `missing`, `never`; additional policies depend on version). If referencing a mutable tag, `pull_policy: always` only makes you **more likely to receive a newer version**, rather than making the tag immutable.

With digest-pinned images, pulling at deployment time fetches **the exact approved content**; this requires registry credentials/availability and signature/provenance verification capability. For labs with local-only images, `--pull never` avoids unnecessary registry lookups.

## 6. Designing Directories and Multi-Environment Overlays

### 6.1. One base Compose and multiple configuration sources

```text
release-repository/
  compose.yaml             # image ref + shared service topology
  compose.dev.yaml         # local-development-only items
  compose.staging.yaml     # approved staging differences
  compose.prod.yaml        # approved production differences
  env/
    dev.env                # ONLY non-sensitive values
    staging.env
    prod.env
```

This is a **workflow** diagram, not lab files. Environment files containing real secrets must not be committed to Git; `.env.example` can hold keys and safe placeholders.

### 6.2. The `-f` order is part of the deployment artifact

```bash
docker compose \
  -f compose.yaml \
  -f compose.staging.yaml \
  --env-file env/staging.env \
  config --quiet
```

Compose merges files in order and applies merge rules; an override can replace `image`, add `build`, or alter `ports` or mounts. Therefore:

- Review the **resolved model output**, not just raw files.
- Never let prod accidentally receive `compose.dev.yaml` with source bind mounts or `build`.
- Do not assume a `ports` list in an override completely replaces prior `ports`; Compose has specific item-merging rules.
- Verify normalized paths: relative paths in multi-file Compose are usually resolved relative to the base project/file per Compose rules, not automatically to each override's directory.

### 6.3. Keep exact same inputs between audit and deploy

```text
CI config audit:
  files = [compose.yaml, compose.prod.yaml]
  env   = env/prod.env
  image = app@sha256:APPROVED
  profile = production

Deploy:
  MUST use the same files, env, image, and profile
```

If you review a dev model but deploy a different prod model, the check misses critical changes. Secret values do not need to be printed to logs for verification: verify source names, allowlists, and required bindings only.

### 6.4. Same image, networks/ports can still differ

For example, dev publishes HTTP on loopback while production sits behind a reverse proxy and private network; two environments do not have to share identical topologies. Prove **identical artifact** and **intentional configuration differences**, rather than treating different networks or healthchecks as errors.

## 7. Lab: Build One Image, Run Two Environments Without Rebuilding

The lab lets you directly observe three things:

1. **Same image**: both containers share the same image config ID on one Docker Engine.
2. **Different runtime config**: `dev` and `staging` environments return different environment names/greetings.
3. **No rebuild**: only a single `docker build` command. Both `docker compose up` commands only run the existing image with `--no-build --pull never`.

No PostgreSQL, data volumes, secrets, or runtime host mounts are used. Two projects use two distinct loopback host ports to avoid collisions. This is an **offline promotion simulation** using local image IDs; promotion across multiple real daemons should use **registry digests** as described in section 10.

### 7.1. Directory structure

```text
compose-image-promotion-lab/
  Dockerfile
  .dockerignore
  app.py
  compose.yaml
  env/
    dev.env
    staging.env
```

On Bash/WSL:

```bash
mkdir -p compose-image-promotion-lab/env
cd compose-image-promotion-lab
```

In PowerShell, you can create the folder with `New-Item -ItemType Directory -Force compose-image-promotion-lab/env` then `Set-Location compose-image-promotion-lab`. The ID-checking commands below use Bash syntax; PowerShell can run each `inspect` command manually with retrieved container IDs.

### 7.2. `app.py` — code packaged into the image

```python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


# Change this constant only when creating a new release and re-testing the image.
BUILD_MARKER = "release-1"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/ready":
            payload = {"status": "ready"}
        elif self.path in ("/", "/info"):
            payload = {
                "build_marker": BUILD_MARKER,
                "environment": os.environ.get("APP_ENV", "unset"),
                "greeting": os.environ.get("GREETING", "unset"),
            }
        else:
            self.send_error(404, "Not Found")
            return

        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    print("SERVER_STARTED build_marker=" + BUILD_MARKER, flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

`BUILD_MARKER` is a constant **inside the image**. `APP_ENV` and `GREETING` are read from the container environment **at runtime**, so two containers running the same code produce different responses.

### 7.3. `Dockerfile` — used only during the build step

```dockerfile
FROM python:3.12-alpine

WORKDIR /app
COPY app.py /app/app.py

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

USER 65534:65534
EXPOSE 8000
CMD ["python", "/app/app.py"]
```

The image uses the Python standard library and needs no `pip install`. In real systems, pin the base image by approved digest with an update process; `python:3.12-alpine` tag is used in the lab to reduce setup for learners.

### 7.4. `.dockerignore`

```gitignore
.git/
.env
.env.*
env/
secrets/
__pycache__/
*.pyc
.venv/
```

`env/` is excluded from the build context because runtime values do not need to exist inside the image. The lab holds only non-secret values, yet this rule builds the habit of **never copying environment-specific configs/secrets into images**.

### 7.5. `compose.yaml` — image reference only, no build

```yaml
services:
  web:
    image: "${APP_IMAGE:?APP_IMAGE is required}"
    environment:
      APP_ENV: "${APP_ENV:?APP_ENV is required}"
      GREETING: "${GREETING:?GREETING is required}"
    ports:
      - "127.0.0.1:${HOST_PORT:?HOST_PORT is required}:8000"
    read_only: true
    user: "65534:65534"
    cap_drop:
      - ALL
    security_opt:
      - "no-new-privileges:true"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready',timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 3s
    restart: "no"
```

**Key observation:** Service `web` **has no `build`**. Each run must supply `APP_IMAGE` via Compose interpolation. There is no source code bind mount and no application state volume; the container always runs code from the image it uses.

### 7.6. `env/dev.env`

```dotenv
APP_IMAGE=compose-promotion-lab:1.0.0
APP_ENV=dev
GREETING="Xin chào từ dev"
HOST_PORT=18081
```

### 7.7. `env/staging.env`

```dotenv
APP_IMAGE=compose-promotion-lab:1.0.0
APP_ENV=staging
GREETING="Xin chào từ staging"
HOST_PORT=18082
```

**Intentional design:** Both files have the **exact same** `APP_IMAGE`, while runtime values differ. `HOST_PORT` is separated to avoid colliding on one Docker host. This is demo data; in real products, hostnames, DB credentials, and environment secrets must be provisioned via managed mechanisms.

### 7.8. The single permitted build step in the lab

In `compose-image-promotion-lab`:

```bash
docker build -t compose-promotion-lab:1.0.0 .
docker image inspect --format '{{.Id}}' compose-promotion-lab:1.0.0
```

Save the printed image ID. Format example (not an actual hash):

```text
sha256:...
```

`docker build` uses the Dockerfile and current build context. The next two `up` steps **do not build another image**. On the same Docker daemon and without overwriting the tag, both apps run from the same local image ID.

**Do not treat the local `:1.0.0` tag as immutably locked.** Anyone with Docker permissions can still rebuild with the exact same tag and change what it points to. Production must use registry digests/push policies and artifact verification.

## 8. Running Dev and Staging in Two Separate Compose Projects

### 8.1. Review dev configuration first

```bash
docker compose \
  -p promotion-dev \
  --env-file env/dev.env \
  -f compose.yaml \
  config --quiet

docker compose \
  -p promotion-dev \
  --env-file env/dev.env \
  -f compose.yaml \
  config --images
```

The expected selected image is `compose-promotion-lab:1.0.0`. `config --quiet` does not check whether the image has passed tests; we retain evidence from the build step.

### 8.2. Start dev without building or pulling

```bash
docker compose \
  -p promotion-dev \
  --env-file env/dev.env \
  -f compose.yaml \
  up -d --no-build --pull never
```

`--no-build` instructs Compose not to build services; `--pull never` avoids fetching images from a registry during this `up`. **These two options are suitable only for an offline lab where the image is already built locally.** In production, digest-pinned images should be pulled from an authorized registry.

To inspect status:

```bash
docker compose -p promotion-dev --env-file env/dev.env -f compose.yaml ps -a
curl -fsS http://127.0.0.1:18081/info
```

Expected equivalent JSON:

```json
{"build_marker":"release-1","environment":"dev","greeting":"Xin chào từ dev"}
```

If `curl` runs too early, the container may not have opened its listener yet; check `ps` and healthcheck before retrying. In PowerShell, you can use `Invoke-RestMethod -Uri http://127.0.0.1:18081/info`.

### 8.3. Start staging with the same existing image

```bash
docker compose \
  -p promotion-staging \
  --env-file env/staging.env \
  -f compose.yaml \
  config --quiet

docker compose \
  -p promotion-staging \
  --env-file env/staging.env \
  -f compose.yaml \
  config --images

docker compose \
  -p promotion-staging \
  --env-file env/staging.env \
  -f compose.yaml \
  up -d --no-build --pull never

curl -fsS http://127.0.0.1:18082/info
```

Expected:

```json
{"build_marker":"release-1","environment":"staging","greeting":"Xin chào từ staging"}
```

Up to this point **no additional `docker build` command was run**. The two responses differ because of Compose `environment`, not because source was recompiled/repackaged.

### 8.4. Compare the actual image IDs of both containers

In Bash:

```bash
local_image="$(docker image inspect --format '{{.Id}}' compose-promotion-lab:1.0.0)"

dev_container="$(docker compose -p promotion-dev --env-file env/dev.env -f compose.yaml ps -q web)"
staging_container="$(docker compose -p promotion-staging --env-file env/staging.env -f compose.yaml ps -q web)"

test -n "$dev_container" && test -n "$staging_container"

dev_image="$(docker inspect --format '{{.Image}}' "$dev_container")"
staging_image="$(docker inspect --format '{{.Image}}' "$staging_container")"

printf 'local=%s\ndev=%s\nstaging=%s\n' \
  "$local_image" "$dev_image" "$staging_image"

test "$local_image" = "$dev_image"
test "$dev_image" = "$staging_image"
echo "PASS: both Compose environments use the SAME local image ID"
```

In this lab on **the same Docker Engine**, all three IDs are expected to match. If not:

- Did someone rebuild/retag `compose-promotion-lab:1.0.0`?
- Was an old container not recreated?
- Are the two Compose commands pointing to the same Docker context?
- Was `APP_IMAGE` interpolated from a shell variable different from `env/dev.env`?
- Are you comparing containers/replicas from the wrong project?

**Do not use this local image ID comparison to conclude that two `amd64` and `arm64` hosts share the same artifact at the multi-platform index level**; section 3 explained the difference.

### 8.5. Clean up both separate environments

```bash
docker compose -p promotion-dev --env-file env/dev.env -f compose.yaml down
docker compose -p promotion-staging --env-file env/staging.env -f compose.yaml down
```

Both commands target only **the two lab Compose projects**. The local image may remain in cache, and there is no need to delete it. Do not run `docker system prune -a --volumes` on a shared Docker daemon. The lab defines no named data volumes.

## 9. Correctly Interpreting Lab Results

### 9.1. What has been proven

| Observation | Permitted conclusion |
|---|---|
| Only one `docker build` command | The lab did not intentionally rebuild before starting staging |
| `compose.yaml` has only `image:` | The deploy service defines no build step |
| Two `up --no-build --pull never` runs | Both startups did not auto-build/pull an image |
| Both containers have equal `.Image` | Same local image config ID on that Docker Engine |
| Two `/info` calls show different `environment` | Runtime configuration differs while the code artifact stays unchanged |
| Both `build_marker` values are `release-1` | Code packaged in the initial build is being executed |

### 9.2. What the lab has **not** proven

- That the image was CVE-scanned, digitally signed, or approved.
- That a registry digest is valid and available across multiple machines.
- That the image behaves identically on `amd64`, `arm64`, or other OSes.
- That production runtime secrets/DB/networks are correct and secure.
- That a local tag can never be overwritten.
- That database schemas can be safely rolled back.
- Zero-downtime or HA rollout mechanisms.

The lab is intentionally small to highlight **artifact uniformity**, not a complete production blueprint.

### 9.3. What if the second environment needs different source?

If staging needs a different commit from dev, that is **a different release candidate**. Build a new artifact, assign a new identifier, test it independently, and promote the exact approved artifact. Do not edit source directly inside staging containers or use bind mounts to shadow the image and create an "untraceable version."

## 10. Real Promotion Using Registry Digests

### 10.1. Build and publish flow

A single CI build job should:

1. Check out the exact reviewed Git commit/tag.
2. Select Dockerfile/build context, base image digest, lockfiles, and build args.
3. Build the image using Docker Build/Buildx on a controlled runner.
4. Run unit/integration tests against **that image artifact**, not just host source code.
5. Scan vulnerabilities, record SBOM/provenance, and verify signatures per policy.
6. Push to the organization registry and capture the registry digest **after publishing**.
7. Record a release manifest containing digest, commit, platforms, tests, and approval.

**Conditional deployment framework** Bash example — run only if registry/auth are configured and placeholders replaced:

```bash
# WORKFLOW DEMO: replace REGISTRY/REPO/VERSION with real approved values.
IMAGE="registry.example.com/team/api:release-42"

# A CI build job authorized to push and supporting required platforms:
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag "$IMAGE" \
  --push \
  .

# Inspect index/manifest digest after push; do not infer digest from tag.
docker buildx imagetools inspect "$IMAGE"
```

This snippet is **not runnable as-is**: `registry.example.com` is only an example hostname, and dual architectures require a supporting builder and registry login. In real pipelines, check the **exit code of build, test, scan, and push**; do not mark approved until all gates pass.

### 10.2. Why the post-push digest is a critical fact

A release image can be represented as:

```text
registry.example.com/team/api@sha256:<real multi-platform digest>
```

That digest must come from trusted registry/build output and be bound to verification results. Some registries/copy steps can convert manifest media types or index structures; when copying between two registries, **do not assume the destination digest always matches**. Verify digest/signature/provenance at **the final registry used for deployment**.

### 10.3. Pulling and running the exact digest in Compose

Compose for deployment:

```yaml
services:
  api:
    image: "${APP_IMAGE:?approved digest is required}"
    environment:
      APP_ENV: "${APP_ENV:?environment required}"
```

A release configuration source should hold **the real identifier**:

```dotenv
# ILLUSTRATIVE, do not use the placeholder literally.
APP_IMAGE=registry.example.com/team/api@sha256:<real-approved-digest>
APP_ENV=staging
```

Once real values are in place and permissions/registry verified:

```bash
docker compose --env-file env/staging.env -f compose.yaml config --quiet
docker compose --env-file env/staging.env -f compose.yaml config --images
docker compose --env-file env/staging.env -f compose.yaml pull
docker compose --env-file env/staging.env -f compose.yaml up -d --no-build
```

These commands are a **deployment template**, not runnable with the lab files because the lab env uses a local image and only has service `web`; substitute the actual filenames/model in a real system. In production:

- Use the exact approved `APP_IMAGE`; **do not substitute an arbitrary tag**.
- If the registry requires auth, supply it via a managed CI/runner mechanism.
- If the image digest is rejected/missing, **halt deployment**; do not fall back to `latest` or building from source.
- Verify containers actually run the image per the release manifest and pass health/smoke tests.

### 10.4. Is re-tagging with a "promote tag" enough?

Not necessarily. A system may add tags like `staging-approved` or `prod` to a tested image. Yet if that tag can be overwritten, it remains a **mutable reference**. A reliable policy is **promotion by approved digest**, keeping tags as convenient metadata only.

If using artifact registry promotion/copying across regions/registries, enforce policies preventing rebuilds and verify the transferred object rather than copying tag names alone.

## 11. Properly Testing the Artifact Before Promotion

### 11.1. Must test the actual image, not just source

A pipeline running `pytest` on the host before building the image is testing **a different Python environment**: dependencies, OS libraries, entrypoint, UID, filesystem permissions, and runtime flags can differ from the production image.

Testing should span multiple layers:

| Test | Example | Does it prove the image is ready to promote? |
|---|---|---|
| Unit tests on source | Logic functions | Useful but insufficient |
| Image build | Valid Dockerfile, image builds | Does not test the running application |
| Container smoke test | Start image, call `/ready` | Confirms basic entrypoint/runtime |
| Compose integration test | App + PostgreSQL + Redis + broker | Confirms service DNS/config/dependencies |
| Security scan/SBOM | Packages/base image/known CVEs | Partial supply-chain control |
| Staging acceptance | Queries/HTTP/messages with staging config | Primary pre-prod evidence, though data/config differ |
| Approval/provenance check | Digest, signer, commit, policy | Verifies artifact origin and release decision |

**Dependency order:** If a scanner or test runs on image A, but the tag is overwritten with B before deploy, the gate has been bypassed. Therefore test/scan/approval results must be **bound to the digest**, not only to a tag name.

### 11.2. Preserving the test job exit code

In a Compose test stack, use:

```bash
docker compose up --abort-on-container-exit --exit-code-from tests
```

to capture the result of a one-shot test service, if the Compose model has an appropriate `tests` service. Do not treat `docker compose up -d` returning 0 as proof that all tests passed: a test container can exit with an error afterward. In CI, collect logs/artifacts before cleanup and preserve the test exit code.

### 11.3. Proving the image remained intact after testing

If test results are tied only to a tag, an actor with registry permissions could overwrite the tag between testing and release. The pipeline should record:

```text
Release ID: release-42
Commit:    <source commit SHA>
Registry:  <approved registry/repo>
Digest:    sha256:<verified content digest>
Tests:     passed against that digest
Scan:      passed/exception approved against that digest
Approver:  <authorized identity>
```

Do not publish a vague approval such as "`api:latest` passed"; it does not bind subsequent deployments to the exact artifact.

## 12. Secrets and Environment Config Must Not Travel With the Image

### 12.1. Why not commit `.env` containing passwords?

Compose `.env`/`--env-file` is an interpolation variable source mechanism, **not a secret vault**. Placing passwords in `environment` can expose them in `docker compose config`, inspect, or process environments. An immutable image does not protect secrets if the pipeline still prints secrets to logs.

For production, use a secret manager or proper secret-mounting mechanism, least privilege, rotation, and verify credentials are granted only to the intended services. When using local Compose `secrets`, note that it typically mounts files and **does not automatically provide encryption/rotation/centralized auditing**.

### 12.2. Separating shared config and sensitive variables

| Category | Example | Handling |
|---|---|---|
| Artifact | `APP_IMAGE=repo@sha256:...` | Provided by pipeline/approval, not arbitrarily mutable |
| Non-secret runtime | `APP_ENV`, timeouts, service DNS | Validated config/`environment` |
| Sensitive secrets | DB password, broker token | Secret store / runtime injection |
| Persistent state | DB/broker volumes | Storage management and backup/restore |
| Security perimeter | Host ports, networks, privileges | Compose config audit + runtime inspect |

Staging should not hold production secrets. In the lab, we grant no secrets in order to focus on image promotion.

### 12.3. Inspecting interpolation without leaking information

`docker compose config --images` displays only image references and is useful for verifying the right digest. `docker compose config --quiet` checks validity. If reading `config --format json`, filter out needed fields inside a secure runner; do not dump full environments/secrets to artifacts or tickets.

When running from two different terminals, an `APP_IMAGE` variable in the shell can take interpolation precedence over the passed env file, depending on Compose mechanics and version. If `config --images` output does not match the release manifest, **halt deployment** and locate the overriding variable source.

## 13. Docker Compose Profiles, Overrides, and Accidental Build Risks

### 13.1. Profiles are not a security boundary

A `debug` service containing `build: .` or mounting the Docker socket may not start in the default profile, yet an operator can still enable `--profile debug` or target the service name directly. If a deploy pipeline activates an unexpected profile, it can introduce unreviewed functionality into a critical environment.

Audit:

```bash
docker compose --profile debug config --services
docker compose --profile debug config --images
```

These commands make sense only when the Compose model has a `debug` profile; **the promotion lab does not have this profile**. The intent is to show how to inspect selectable services before deploying a real stack.

### 13.2. Development overrides must not leak into production

Dev example:

```yaml
services:
  api:
    build:
      context: .
    volumes:
      - ./src:/app/src
```

This is a dev live-reload fragment, **not used in lab or production deployments**. If a dev override gets merged into prod:

- `build` can allow unapproved rebuilds.
- A host source bind mount can **shadow** the code packaged inside the image.
- Source code on the production host may differ from the tested image.
- Mount write permissions and data secrets may violate policy.

Therefore prod policy should verify **no `build` on deploy services**, no source bind mounts outside allowlists, and all `image` values are approved digests.

### 13.3. Docker Compose `config --images` is necessary but insufficient

It helps view image references in the model, but does not prove there are no dangerous `build` blocks or bind mounts, does not prove digests are signed/approved, and does not check what image the daemon used to create containers. Combine full (redacted) model review with runtime inspection.

## 14. Versioning, Traceability, and Release Auditing

### 14.1. What belongs in a release manifest?

| Attribute | Purpose |
|---|---|
| Release ID | Identifies the deployment decision |
| Git commit | Traces source |
| Base image digest | Pins build foundation, limits drift |
| Build toolchain/args | Explains inputs affecting the artifact |
| Image index/manifest digest | Primary key of the release artifact |
| Platform list | Shows supported `amd64`/`arm64`/OS targets |
| SBOM/scan/provenance/signature | Supply-chain evidence |
| Test result ID | Test results bound to the artifact |
| Approval | Who authorized promotion? |
| Rollback digest | Retained prior version known to be compatible |
| Runtime config revision | Shows where dev/staging/prod differences lie |

Internal company details do not need to be public; store them in a release/audit system with proper access control.

### 14.2. Observing image ID, digest, and tag in the right place

On a Docker Engine:

```bash
docker image inspect --format '{{.Id}}' IMAGE_REFERENCE
docker inspect --format '{{.Image}}' CONTAINER_ID
```

These two commands reconcile local image config IDs. When checking a **registry digest**:

```bash
docker buildx imagetools inspect REGISTRY/REPOSITORY:TAG
```

Placeholders `IMAGE_REFERENCE`/`CONTAINER_ID`/`REGISTRY/REPOSITORY:TAG` must be replaced with real values. Do not record a local image ID as a "registry digest" without verifying the corresponding object.

### 14.3. Multi-stage Dockerfiles and reproducibility

A multi-stage Dockerfile can compile a binary in a builder stage and copy it into a runtime image. This shrinks the artifact but does not automatically guarantee reproducibility. When using build cache, fetching packages over the network, or embedding timestamps/build metadata, digests can differ between builds from identical source. Even when a pipeline builds only once, still manage dependency lockfiles, base digests, and provenance to **reproduce/investigate** when needed.

## 15. Re-Deployment After Incidents and Rollback

### 15.1. Proper rollback means reverting to the prior digest

```text
Production running DIGEST_A
        |
        v
Promote DIGEST_B
        |
        +-- Healthy -> keep B and monitor
        |
        +-- Error -> consider rolling app back to DIGEST_A
                   and verify compatible config/state
```

If you only record "rollback tag `stable`" yet that tag was overwritten, rolling back may pull the broken image again. Retain **specific digests** and older artifacts in the registry per retention policy.

### 15.2. Compose does not automatically roll back database schemas

Scenario:

1. Image B runs a migration adding/altering columns.
2. Some data is written under the new schema.
3. App B fails and you switch the image back to A.

App A may be **incompatible** with the new schema/data. Therefore rollback requires forward/backward migration strategies, expand–migrate–contract, backups, data consistency, and testing; not `docker compose down -v` followed by running image A.

**Do not delete named volumes** to "clean the environment" after a production rollout. Data persistence has a lifecycle separate from the app image.

### 15.3. Changing the image can recreate containers

When the `image` reference changes, `docker compose up -d --no-build` can recreate containers to apply the new image. This can interrupt requests, change container IPs, reset connections, and lose data stored only in the writable layer. Design healthchecks, graceful shutdown, reverse proxies, database retries, and persistent volumes accordingly.

Local Compose **does not natively provide multi-host zero-downtime rolling deployments**. For systems requiring HA, consider platforms/orchestrators with explicit rollout/traffic-distribution strategies.

## 16. CI/CD Promotion: Recommended Structure

### 16.1. A pipeline that does not rebuild in staging/prod

```text
Stage 1 — Build
    Checkout commit
    Build image
    Push candidate
    Capture digest
         |
         v
Stage 2 — Verify
    Unit/integration/smoke tests using image digest
    Scan/SBOM/signature/provenance
    Fail if any gate fails
         |
         v
Stage 3 — Staging
    APP_IMAGE=repo@sha256:<APPROVED_DIGEST>
    Pull (NO BUILD)
    Compose up --no-build
    Readiness + acceptance
         |
         v
Stage 4 — Approval
    Owner approves exact digest
         |
         v
Stage 5 — Production
    SAME digest
    Prod secrets + runtime config
    Pull (NO BUILD)
    Controlled rollout, smoke test
         |
         v
Stage 6 — Observe & rollback
    Verify running image/platform
    Monitor, retain prior digest
```

**Critical test step:** If CI tests source before building the image, and the image is only created after all tests, add tests against **the final pushed image**. Final results must bind to the artifact digest actually deployed.

### 16.2. Restricting permissions between stages

| Stage | Commonly needed permissions | Should not be granted by default |
|---|---|---|
| Build | Read source, push candidate to registry | Production Docker daemon, production DB secrets |
| Verify | Pull candidate digest, test isolated services | Push/overwrite approved tags, production credentials |
| Staging | Pull approved candidate, staging secrets | Prod write access |
| Approval | Record release decision | Arbitrary image modification rights |
| Production deploy | Pull approved digest, apply prod config | Build/push new code, edit source in production |
| Rollback | Select old digest per policy | Delete data volumes/registry artifacts without approval |

Avoid mounting the production Docker socket into untrusted test runners. Building container images may require privileges or dedicated builders; design isolation and registry access according to code trust level.

### 16.3. Pipeline gates must preserve exit status

Never use `|| true` on test/scan commands so a pipeline proceeds with promotion. When integration tests fail, block promotion to the next stage (or explicitly mark only candidate pushed, **not approved**). Collect logs/artifacts per policy and clean up Compose resources even on test failure/cancellation while preserving the test exit code.

## 17. Observation and Common Incidents

| Symptom | Possible cause | How to check and fix |
|---|---|---|
| Dev and prod share `:1.0.0` yet code differs | Tag was overwritten, or separate per-env builds | Compare registry digest and image ID/platform; pin approved digest |
| Staging passes, prod fails right after deploy | Different prod image; different config/secrets/DB; different platform | Compare digest first, then config and dependencies |
| `up --no-build` still fetches a new image | Command skips build but pull is still allowed | Check pull policy and image reference; use digest |
| Running lab `--pull never` says image not found | Not built locally or different tag/daemon | Check `docker image inspect`, Docker context, `APP_IMAGE` |
| `config --images` differs from env file | Shell var takes interpolation precedence, or wrong `--env-file` | Verify `APP_IMAGE` source and resolved model |
| Two lab containers have different image IDs | Tag rebuilt, old container, different daemon/context | Inspect IDs and recreate with the right image when needed |
| Two hosts have different local image IDs | Multi-platform image/config differs by architecture | Compare index digest, platform manifests, and image IDs at right layer |
| Edited Dockerfile yet staging lacks new code | Staging intentionally uses pre-built image | Build a **new** candidate, test, then promote |
| `docker compose up -d` accidentally builds | Deploy service still has `build` or `--build` was used | Separate deploy Compose, policy blocks `build` |
| Source code inside container differs from image | Dev bind mount shadows image code | Inspect mounts, exclude source binds from prod |
| Service fails to start after digest change | Unsupported platform, image pull/auth failure, entrypoint failure | Check registry/platform, logs, healthcheck |
| App rollback hits schema error | Incompatible migration | Follow data migration/rollback plan |
| Prod cannot pull old digest | Registry retention deleted artifact | Retention policy for release/rollback digests |
| Image scan passes yet vulnerabilities remain | Incomplete scanner/database or different threat model | Update scans, SBOM, patches, and runtime controls |
| CI runs two jobs mixing data | Shared project name/volumes/ports | Give each job separate project/volumes/secrets |
| App image digest matches yet credentials leak | Bad config/secrets/runtime logs | Review secret injection, redaction, TLS, least privilege |
| Docker Desktop differs from production | VM/CPU architecture/resources/network | Test on representative platform/runtime |

### 17.1. Order of checks when suspecting drift between environments

```text
Dev/Staging/Prod behave differently?
    |
    +-- (1) Are the supplied image references/digests identical?
    |        |
    |        +-- No -> STOP: check artifact source/approval
    |        |
    |        +-- Yes -> (2) Which platform manifest was selected?
    |                      |
    |                      +-- (3) Actual image/ID in container?
    |                      |
    |                      +-- (4) Different runtime config/secrets?
    |                      |
    |                      +-- (5) Different network/DB/data/schema?
    |                      |
    |                      +-- (6) Host/kernel/resources/timezone?
    |
    +-- Collect redacted logs/metrics; do not dump credentials
```

### 17.2. Appropriate observation command set

```bash
docker context show
docker compose version
docker compose config --quiet
docker compose config --images
docker compose ps -a
docker compose images
docker compose logs --no-color --tail=100
```

When using multiple files/envs, **re-add the exact flags** `-p`, `-f`, `--env-file`, `--profile` to each command; the set above shows only the general structure. Full `docker compose config` can expose secrets, so prefer `--images`/`--quiet` or filtered output.

## 18. Misconceptions to Avoid

### 18.1. "Same Dockerfile means same image"

No. Builds also depend on base image, context, dependencies, toolchain, args, and platform. Verify the built artifact.

### 18.2. "Same tag means production runs the exact staging version"

No. Tags are mutable; digest pinning plus recorded provenance/approval provides strong evidence.

### 18.3. "Using `--no-build` guarantees the image will not change"

No. `--no-build` only prevents Compose from building; images can still be pulled/changed according to tag and pull policy. To control the artifact, use the exact approved digest.

### 18.4. "Using `--pull never` is the best production practice"

No. `--pull never` is useful only when the image is already local, as in an offline lab; if missing it fails, and local tags can be overwritten. Production normally pulls digests from a trusted registry and verifies them.

### 18.5. "Same digest means every container has the same image ID"

Not necessarily across multiple architectures; a multi-platform index can resolve to different manifests/configs. Distinguish index digest from per-platform image ID.

### 18.6. "An immutable image means no need to manage environment"

No. Runtime config, secrets, DB schemas, volumes, networks, and hosts can still cause app failures or insecurity.

### 18.7. "Having a digest eliminates image scanning"

No. A digest proves identity/content, not absence of CVEs or malware. Scanning/provenance/signatures and policies remain necessary.

### 18.8. "Rollback only needs changing `APP_IMAGE` back to the prior version"

Insufficient. Data/migrations, config compatibility, persistent volumes, and active traffic can make rollback unsafe.

### 18.9. "A deployment Compose file with `build` is fine if people remember not to build"

Unreliable. Deployment configs should omit `build` and enforce policy gates blocking dev overrides to reduce operator error risk.

### 18.10. "The app runs from a verified image, so every test run is reproducible"

No. If tests use stale shared DBs, different cloud credentials, or mutable upstreams, results can still diverge. Control state and service dependencies separately.

## 19. Checklist for Deploying Approved Artifacts

- [ ] I identified the exact source commit, Dockerfile/build context, and build inputs.
- [ ] Base image/dependencies/toolchain are pinned or policy-managed; not blindly relying on mutable tags.
- [ ] I build the image **once in the release pipeline**, never rebuilding in staging/prod.
- [ ] I have test results executed against **the final image**, not just source on the build machine.
- [ ] Vulnerability scan/SBOM/provenance/signature and approval are bound to the **actual digest** per policy.
- [ ] I distinguish Git commit, tag, local image ID, per-platform manifest digest, and index digest.
- [ ] The release manifest records the exact registry/repository, digest, platforms, version, tests, and approver.
- [ ] The registry has push/immutability/retention policies capable of fetching prior rollback digests.
- [ ] The deployment Compose file uses an approved `image:`, with no unintended `build:`.
- [ ] I do not run `up --build` in critical environments just to "update a version."
- [ ] I understand `--no-build` does not lock an image, and `--pull never` is only for already-present images like labs.
- [ ] `config`, `pull`, and `up` commands use **the exact same `-f`/`--env-file`/`-p`/profiles combination**.
- [ ] `docker compose config --images` output matches the approved digest/allowlist before deployment.
- [ ] Runtime config such as host/port, feature flags, memory, networks, and replicas is separated from the image.
- [ ] Secrets are not baked into Dockerfile/`ARG`/`ENV`/build context and do not leak via CI output.
- [ ] Staging/prod use separate secrets and data stores with proper access control.
- [ ] Source bind mounts and optional debug profiles are not accidentally enabled in production.
- [ ] I verify the actual image on the daemon, platform, and health/smoke tests after deployment.
- [ ] I do not delete named volumes to roll back; compatible migration/backup/restore plans are in place.
- [ ] Prior rollback digest, retention, monitoring, and approver are defined.
- [ ] If copied between registries, **the destination digest** and provenance/signature were verified.
- [ ] Parallel CI jobs have isolated project names, ports, volumes, and test data.
- [ ] All logs/artifacts have appropriate redaction/retention/ACL without exposing sensitive environments or secrets.

**Self-Check Questions**

1. Why can building the same Dockerfile across three environments at different times produce three different images?
2. How do the tag `team/api:1.0.0` and `team/api@sha256:...` differ in reference stability?
3. Why does local `docker image inspect .Id` not inherently equal the registry manifest digest?
4. Can a multi-platform index digest be identical on `amd64` and `arm64` even though image IDs differ?
5. Does `docker compose up --no-build` prevent pulling an image from a mutable tag?
6. Why is `--pull never` suitable for an offline lab but not a universal production deployment policy?
7. If a Compose service defines both `build` and `image`, what needs to be reviewed in deployment commands?
8. In the lab, why do both `/info` responses have different `environment` values while sharing the same image ID?
9. Why is checking only `config --images` without inspecting mounts/overrides insufficient?
10. In what ways can adding `compose.dev.yaml` to production break artifact immutability?
11. If staging tests image D1 yet production builds image D2, which conclusions from staging become invalid?
12. What evidence must be stored to prove production runs the exact tested artifact?
13. Why must permission to modify `APP_IMAGE` be controlled even when Docker Compose has no `build`?
14. Why does pinning a digest not replace image security scanning?
15. Why can rolling back to an older digest still fail after a database migration?
16. If an image is copied from registry A to registry B, what must be verified at B?

## 20. Official References

- [Docker Compose — Using Compose in production](https://docs.docker.com/compose/how-tos/production/)
- [Docker Compose — Use multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/)
- [Compose Specification — Build](https://docs.docker.com/reference/compose-file/build/)
- [Compose Specification — Services: image](https://docs.docker.com/reference/compose-file/services/#image)
- [Compose Specification — Services: pull_policy](https://docs.docker.com/reference/compose-file/services/#pull_policy)
- [Docker Compose CLI — docker compose build](https://docs.docker.com/reference/cli/docker/compose/build/)
- [Docker Compose CLI — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose CLI — docker compose pull](https://docs.docker.com/reference/cli/docker/compose/pull/)
- [Docker Compose CLI — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Compose — Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker Compose — Environment variable precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/)
- [Docker Compose — Use secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Build — Build context](https://docs.docker.com/build/concepts/context/)
- [Docker Build — Build cache](https://docs.docker.com/build/cache/)
- [Docker Build — Multi-platform images](https://docs.docker.com/build/building/multi-platform/)
- [Docker Buildx — imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/)
- [Docker Engine — Image digests](https://docs.docker.com/dhi/core-concepts/digests/)
- [Docker Scout — Image vulnerability analysis](https://docs.docker.com/scout/)
- [Docker Engine CLI — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/)
- [Docker Engine CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)

**Key Takeaway:** **Build once, test that exact image, bind results and approvals to the registry digest, then promote that exact digest across environments.** Staging/prod Compose should use verified `image` references, **never arbitrarily rebuild**; environments, secrets, networks, volumes, and resources are provisioned independently. `--no-build` only prevents building, tags are not inherently immutable, and local image IDs are not registry index digests. Always compare the resolved model and running containers against the release manifest, check data compatibility on rollback, and retain approved images for recovery.
