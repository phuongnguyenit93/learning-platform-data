# Pulling Images and Reading Service Pull Policies

In the **Images and Registries** chapter of the **DEVOPS_DOCKER_COMPOSE** module, we need to distinguish two closely related actions that have different effects: **pulling an image onto the Docker Engine** and **creating/starting a container from that image**. Docker Compose allows you to perform the first operation with `docker compose pull`, while also declaring **`pull_policy` per service** to determine when Compose should look for a newer image from a registry.

This lesson applies to multi-container development or integration testing stacks where services share networks, databases use persistent volumes, configuration comes from environment variables/secrets, and healthchecks indicate readiness. Choosing the right pull policy helps control when registries are accessed, environment reproducibility, and behavior when the host lacks network connectivity.

## 1. Image, Registry, and Container Are Three Distinct Objects

- **Image** is a content-immutable package made of filesystem layers and metadata used to create containers. A tag like `postgres:16-alpine` can be updated to point to different image content over time.
- **Registry** is where images are distributed, such as Docker Hub or a private registry. The Docker Engine must be able to reach it and have access permissions if the image is private.
- **Container** is a runtime instance created from an image and configured with environment, networks, volumes, healthchecks, commands, and more. One image on a host can be used by multiple containers simultaneously.

Typical flow:

```mermaid
flowchart LR
    A["compose.yaml: image + pull_policy"] --> B["Docker Compose CLI"]
    B --> C{"Pull policy<br/>and image cache"}
    C -->|"Need to pull image"| D["Registry"]
    D --> E["Image in Docker Engine"]
    C -->|"Use existing image"| E
    E --> F["docker compose up: create/run container"]
    F --> G["Service + network + volume + healthcheck"]
```

**`docker compose pull` does not run containers.** It prepares images on the Docker Engine that Compose is connected to. To launch the application, you still use `docker compose up` or `docker compose up -d`. Likewise, pulling an image **does not prove** the container will start successfully: ports, volumes, secrets, dependencies, or healthchecks can still fail.

### Looking at a Minimal Configuration

```yaml
services:
  web:
    image: nginx:stable-alpine
    pull_policy: missing
```

Here:

- `image` is the **image reference** Compose needs to use for the `web` service.
- `pull_policy` describes the **condition for retrieving the image** from the registry during policy-evaluated execution.
- Having no `build` means Compose is not instructed to build this image from a Dockerfile.

`pull_policy` is not a bandwidth limit, does not mean downloading only specific layers, and does not replace container restart or healthcheck policies.

## 2. What Is `docker compose pull` Used For?

### Basic Syntax

```bash
docker compose pull
docker compose pull web
docker compose pull db adminer
```

- `docker compose pull` requests preparing images for the services considered in the Compose configuration.
- `docker compose pull web` targets the image of the `web` service.
- `docker compose pull db adminer` targets those two specified services.

The command operates against the **project, Compose files, environment variables, profiles, and Docker Engine** you currently select. If run against the wrong Docker context/Engine, images are pulled onto a different machine. If an image is already cached, whether the registry is queried depends on the policy and command flags; Docker can reuse already downloaded layers.

Several commonly useful options:

| Command | Purpose |
|---|---|
| `docker compose pull --quiet` | Reduces progress output when pulling images. |
| `docker compose pull --policy missing` | Only pulls images not yet available locally under CLI policy `missing`. |
| `docker compose pull --policy always` | Requests checking/pulling images from the registry under CLI policy `always`. |
| `docker compose pull --include-deps adminer` | Also pulls images of dependencies declared via service relationships (if any). |
| `docker compose pull --ignore-buildable` | Skips services that can be built via a `build` configuration when pulling. |

**Distinguish the two places policy can be set:** `pull_policy:` lives in `compose.yaml` and belongs to **one service**; `--policy` is a flag on a **single `docker compose pull` invocation**. In operations, read both the configuration and CLI flags rather than looking at only one.

The Docker Engine command `docker pull nginx:stable-alpine` pulls **an image reference** directly without reading a Compose file. Conversely, `docker compose pull web` looks up the image reference of **service `web`** in the active Compose configuration.

### Does Pulling Modify Running Containers?

**Not automatically.** For example:

```bash
docker compose pull web
docker compose ps
```

The local image may now be updated, yet the running `web` container is still the container created from the earlier image. To have Compose compare config/images and recreate containers if needed, run `docker compose up -d web`. Verify the image version and service state afterward; do not assume "pull succeeded" means the application was upgraded.

## 3. Reading Per-Service `pull_policy`

The Compose Specification supports the following options; your Compose CLI version must be recent enough to recognize specific values.

| `pull_policy` | Practical meaning | Things to note |
|---|---|---|
| `always` | Instructs Compose to pull/check the image at the registry every time the policy applies. | Requires registry reachability and access; the image/tag may still hold the same content so not every byte is necessarily downloaded again. |
| `missing` or `if_not_present` | Uses cached image if available; pulls from registry when missing. | **Important exception:** images tagged `latest` are still pulled under Compose rules, even with `missing`. |
| `never` | Does not pull from a registry; uses only images already present locally. | If the image is missing, startup fails; suited when cache is pre-populated and image provenance is tightly controlled. |
| `daily` | Checks/re-pulls the image if the previous pull was more than about a day ago. | Needs network/registry access when due. |
| `weekly` | Checks/re-pulls the image if older than about a week. | Refresh timing depends on pull history in that environment. |
| `every_<duration>` | Custom interval, e.g., `every_12h` or `every_30m`. | Must use a valid duration syntax supported by your Compose version. |
| `build` | Instructs building the image from the `build` configuration. | This is the **image build** path, not pulling an app image from a registry. |

### The Two Most Easily Confused Values: `missing` and `always`

Suppose a service specifies `image: nginx:stable-alpine`:

- **`missing`**: if the image is already on the Engine, Compose may use that local copy instead of contacting the registry. Because tags can change, the local copy is not necessarily the newest content on the registry.
- **`always`**: Compose requests checking/pulling the reference from the registry when policy applies, potentially updating the local image if the tag moved to a new digest. This **does not** force the running application to update itself.

If using `image: nginx:latest`, do not infer that `missing` always avoids network access: the `latest` tag has special handling in pull policy. For reproducible environments, **do not rely on `latest`** as a version-pinning strategy.

### `never` Does Not Mean "The Service Always Runs"

`pull_policy: never` only controls **image retrieval**. If the image is absent on the active Docker Engine, Compose cannot create a container from it. Even if the image exists locally, if the app lacks a secret, a port is occupied, or the healthcheck fails, the service can still fail to run.

### Are `daily`, `weekly`, and `every_<duration>` Suitable for CI?

Time-based policies refresh images periodically when running Compose in environments with long-lived shared caches. In CI where reproducible results are required, pull history timestamps across runners can differ; actively decide which images to check/update, pin versions or digests, and keep rules consistent across jobs.

## 4. Practice: PostgreSQL + Adminer Stack with Two Pull Policies

The following example uses:

- **`db`**: PostgreSQL with `pull_policy: missing` and a persistent named volume.
- **`adminer`**: administration UI with `pull_policy: always`.
- **`backend`**: internal network for the two services.
- **`db_password`**: secret mounted from a local file; the database reads it via `POSTGRES_PASSWORD_FILE`.
- **Healthcheck** on `db` and `depends_on` so Adminer waits for the DB to become ready on startup.

### Step 1. Create `compose.yaml`

In your practice directory, create `compose.yaml`:

```yaml
name: image-pull-lab

services:
  db:
    image: postgres:16-alpine
    pull_policy: missing
    environment:
      POSTGRES_DB: demo
      POSTGRES_USER: demo
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d demo"]
      interval: 5s
      timeout: 3s
      retries: 12

  adminer:
    image: adminer:4
    pull_policy: always
    ports:
      - "127.0.0.1:8087:8080"
    environment:
      ADMINER_DEFAULT_SERVER: db
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend

secrets:
  db_password:
    file: ./secrets/db_password.txt

volumes:
  db_data:

networks:
  backend:
```

Also create `secrets/db_password.txt` containing **one line with a strong password** of your choice; keep the path relative to `compose.yaml` and **do not commit secret files to Git**. In this example, `secrets` is a file mounted into the container by Compose, **not** an automatically encrypted secret store on the host. Do not use real passwords in exercise data.

### Step 2. Validate Configuration and Image List

```bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config --images
```

`--services` should output `db` and `adminer`; `--images` lists the image references parsed by Compose. `config --quiet` checks syntax and configuration interpolation; it **does not** verify pullability or application startup.

Avoid posting full `docker compose config` output to public logs if the app has `environment` entries containing passwords or tokens.

### Step 3. Pull Images Before Starting the Stack

```bash
docker compose pull
docker compose images
```

`docker compose pull` downloads needed images; if local images already exist, some layers may be reused. **`docker compose images` mainly shows images of containers created by Compose**; if you have never run `up`, this table may be empty even after a successful `pull`.

To check images present in Docker Engine:

```bash
docker image ls postgres
docker image ls adminer
```

Do not rely on a single display name to conclude that is the exact image running in a container; when investigating upgrade issues, compare actual tags/digests and image IDs.

### Step 4. Start and Observe

```bash
docker compose up -d
docker compose ps --all
docker compose logs --tail=50 db
```

Once the DB is healthy, open `http://localhost:8087`, choose PostgreSQL, server `db`, user `demo`, database `demo`, and the password you created. The Adminer container reaches the database via service DNS `db` on the `backend` network; there is no need to publish the PostgreSQL port to the host.

When `up` processes each service:

- `db` has `pull_policy: missing`, so it can use an image already present on the Engine.
- `adminer` has `pull_policy: always`, so Compose requests checking/pulling the image from the registry per policy.
- `depends_on` waits for the DB's initial healthcheck; it **does not** guarantee the DB connection stays healthy forever afterward. Applications must still support retries/backoff.

If you already ran `docker compose pull` earlier, or `up` does not replace containers because images did not change, actual network downloads may be minimal. Distinguish **checking the registry**, **downloading image layers**, and **recreating containers**.

### Step 5. Observe Behavior on Subsequent Runs

Try:

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=30 adminer
```

Next, pull only the Adminer image:

```bash
docker compose pull adminer
```

That last command does not immediately "restart" Adminer. When you want to run a new image, use an explicit update step such as `docker compose up -d adminer`, then verify the service and test DB access again.

When finished, tear down the stack while **preserving the data volume**:

```bash
docker compose down
```

**Do not use `docker compose down --volumes`** if you want to keep the database in named volume `db_data`. Local images are not removed by a normal `down`; subsequent runs can reuse images/volumes according to policy.

## 5. Comparing Policies Across Scenarios

| Scenario | Suitable policy/command to consider | Trade-offs to accept |
|---|---|---|
| Dev repeatedly running a tag-pinned image, wanting fewer registry hits | `pull_policy: missing` | May run an older local image if the registry tag changed. |
| Wanting to check for a new build of a mutable tag | `pull_policy: always` or explicit pull command | Depends on registry/network; still must check container recreation after pulling. |
| Air-gapped or offline environment after preloading images | `pull_policy: never` | If the image is missing on the **target Engine**, startup fails. |
| Dev machine with long-lived cache wanting periodic refresh | `daily`, `weekly`, `every_12h` | Pull history causes refresh times to differ across machines. |
| App built from a Dockerfile in the repo | `build:` and `pull_policy: build` where appropriate | Takes the local build path; Dockerfile base images have their own pull rules. |
| CI requiring the exact same artifact across test/staging/prod | Image referenced by digest and controlled promotion workflow | Content is more stable than dynamic tags; must choose the right target architecture/platform. |

**Do not choose `always` as a substitute for version pinning.** For instance, `image: myapp:stable` might point to a different digest the next day even with unchanged YAML. Meanwhile, a fixed digest reference points to specific content, reducing sensitivity to when the registry updates tags.

## 6. Tags, Digests, and Reproducibility

### Tags Are Readable but Mutable

```yaml
services:
  api:
    image: registry.example.com/team/api:1.4
    pull_policy: always
```

`:1.4` is a tag; the registry **may** allow pushing a different image to the same tag. The `always` policy makes Compose check the registry, yet does not guarantee every pipeline run uses the exact same content.

### Digests Identify Image Content

A digest reference looks like:

```text
registry.example.com/team/api@sha256:<actual-64-hex-digest>
```

That line is a **syntax template**, not a runnable image reference. Replace the bracketed portion with a real digest obtained from the registry. Digests support deploying identical image content across environments. For multi-architecture images, understand the difference between a manifest list / image index digest and a platform-specific manifest digest.

Practices for standardizing CI:

1. Build the image from source and attach human-friendly tags.
2. Push the image to the registry and record the published digest.
3. Use that exact digest in deployment configuration or image version tracking.
4. Verify `platform` architecture and pull permissions on every Docker Engine/runner.
5. Use `docker compose up -d` to apply the target config/image, and monitor services, logs, and healthchecks after updating.

## 7. What Does `pull_policy` Mean When Both `image` and `build` Are Present?

A service can declare both a target image and build instructions:

```yaml
services:
  api:
    image: registry.example.com/team/api:dev
    build:
      context: .
      dockerfile: Dockerfile
    pull_policy: build
```

With `pull_policy: build`, the intent is to **build the image from the Dockerfile context** whenever Compose handles the service image, even if that image tag already exists. Useful commands:

```bash
docker compose build api
docker compose up -d --build api
```

Those commands are examples for a project that **actually has a Dockerfile**. They cannot run against the PostgreSQL/Adminer stack in section 4 because that stack has no `build:`.

If **both `image` and `build` are declared without an explicit `pull_policy`**, the Compose Build Specification defines precedence rules for pull vs. build; therefore, do not assume Compose always builds fresh source. To control the outcome, specify an explicit policy or invoke intentional build/pull commands.

**Important distinction:** `docker compose pull` does not compile source code into an image. If a service has `build:` and its image does not exist on the registry, a pull command may fail reporting image not found; `--ignore-buildable` skips such services when preparing images from a registry.

Additionally, a Dockerfile build may pull **base images** (e.g., from `FROM` lines). That is separate from the `pull_policy` governing the resulting Compose service image.

## 8. Private Registries, Authentication, and Secrets

Private image example:

```yaml
services:
  api:
    image: registry.example.com/team/api:1.4
    pull_policy: missing
```

When pulling a private image, the Docker client/Engine requires credentials valid for the registry and an account authorized to read the repository. A typical workflow is:

```bash
docker login registry.example.com
docker compose pull api
```

Use your environment's secure login mechanism; in CI, prefer short-lived credentials and piping passwords via stdin or an appropriate credential manager. **Do not put tokens directly in `compose.yaml`, image references, Git, or logs**.

**Application secrets are not image pull credentials.** Declaring `secrets:` in Compose delivers secrets into a container at runtime; it does not grant Docker Engine permission to pull private images from a registry. Likewise, `environment:` configures the container process and does not replace registry authentication.

When receiving `pull access denied`, `unauthorized`, or `manifest unknown`, check the **image name, tag/digest, registry endpoint, and access permissions** before changing networks, volumes, or application healthchecks.

## 9. Common Pull Errors and How to Check Them

| Symptom | Likely causes to check | Remediation path |
|---|---|---|
| `pull access denied` / `unauthorized` | Private registry, missing login, or insufficient permissions; or mistyped repo name. | Verify full image reference and permissions; log in to the correct registry. |
| `manifest unknown` / `not found` | Tag/digest does not exist on registry or repo name is wrong. | Cross-check published tags/digests rather than guessing tags. |
| `no matching manifest for ...` | Image does not support the Engine's architecture/OS or requested `platform`. | Verify host platform and architecture manifests published by the registry. |
| `i/o timeout` / TLS error / rate limit | Network, proxy, certificates, DNS, or registry limits. | Check network path to registry, certificate/proxy config, and rate-limit policy. |
| `pull_policy: never` yet `up` reports missing image | Current Engine cache lacks the required image reference. | Pre-pull/pre-load the exact image on the **right Engine**, or change policy intentionally. |
| `docker compose pull` succeeded, yet service still runs old image | Containers created from the previous image are not replaced by pull alone. | Inspect container info and run `docker compose up -d SERVICE` to apply updates when ready. |
| `up` still fails even after image is pulled | Port in use, missing secret, volume permissions, wrong env, failing healthcheck, etc. | Check `docker compose ps --all` and `docker compose logs SERVICE`; pulling only solves image preparation. |

Diagnostic command set:

```bash
docker compose config --quiet
docker compose config --images
docker compose pull db
docker image ls postgres
docker compose ps --all
docker compose logs --tail=100 db
```

`ps`/`logs` only have data for containers that have been created. If `pull` fails before `up`, focus on registry/network/image reference errors; do not wait on healthchecks for a container that never started.

## 10. Workflows in Dev and CI Environments

For integration stacks, you can separate **image preparation** from **startup**:

```bash
docker compose config --quiet
docker compose pull
docker compose up -d
docker compose ps --all
# Run the project's integration tests and verify healthchecks here.
docker compose down
```

This snippet is illustrative; CI pipelines must ensure cleanup runs even when tests fail and should use distinct project names when multiple jobs run concurrently. Do not blindly add `down --volumes` if test data must be preserved. If CI builds images from source, run a dedicated build step and use `--ignore-buildable` when pulling remaining dependencies from a registry.

For offline runs or preloaded hosts, `never` can be appropriate. However, the image must exist on the **exact Engine Compose talks to**, with the right name/tag/digest and architecture. "I already pulled it on my laptop" does not put that image onto a remote Docker Engine.

When updating images in real production workloads, also check **application compatibility with existing volume data**, database migrations, secret rotation, and rollback capability. A successful pull is only the first step of deployment.

## 11. Practice Exercises and Self-Check Questions

**Exercise 1 — Observing `pull` and `up`:** Using the PostgreSQL/Adminer stack in section 4, run `docker compose pull`, then `docker image ls postgres` and `docker image ls adminer`. Explain why images can be present locally while `docker compose ps` shows no containers if you have not yet run `up`.

**Exercise 2 — Reading policies:** Service `db` uses `missing` and `adminer` uses `always`. If both images are already cached, which service requests a registry check when `up` evaluates policy? If `db`'s tag were `latest`, what changes in the `missing` rule?

**Exercise 3 — Preparing for offline environments:** Switch `pull_policy` on both services to `never`, ensure images are present, and run `up -d`. Try on a fresh Engine lacking the images (in an isolated test environment): why can't the command download images automatically? Restore appropriate policies afterward.

**Exercise 4 — Containers do not auto-update:** Suppose `adminer:4` changes digest on the registry after your first run. Why is `docker compose pull adminer` not enough to replace the running container? State the next step and how to verify it.

**Exercise 5 — Service with `build`:** An `api` service has `build: .` and `image: registry.example.com/team/api:dev`. You always want the image built from the checked-out source. Which policy and command should you choose? Why can't `docker compose pull` achieve this goal?

**Exercise 6 — Registry error:** CI reports `unauthorized` when pulling a private image, even though the service has `secrets:` containing an API key. Explain why a runtime secret does not resolve a pull error and what details need checking.

## 12. Key Takeaways

- **`docker compose pull` prepares images; it does not start or automatically replace running containers.** `docker compose up -d` creates/starts and can recreate services according to config/images.
- **`image` specifies which image to use; `pull_policy` decides when Compose evaluates pulling the service image.** `missing` prefers cache (with the `latest` exception), `always` checks the registry, `never` uses cache only; `daily`/`weekly`/`every_<duration>` control time-based checks.
- **`build` is the path to build images from source**; when both `image` and `build` are present, inspect or declare an explicit policy rather than guessing precedence.
- **Tags can change, while digests pin content.** In CI, use consistent images, the right Engine/architecture, and post-update verification.
- **Pull and runtime are separate layers**: registry credentials fetch images; Compose secrets, networks, volumes, environment, and healthchecks serve running containers.
