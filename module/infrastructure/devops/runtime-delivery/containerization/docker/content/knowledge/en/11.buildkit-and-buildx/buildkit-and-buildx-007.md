# Secret Mounts for Passing Secrets Without Baking Them into Layers

A Dockerfile may need to download dependencies from a private registry, call an internal API, or authenticate with an artifact store during the build. If you pass an access token via `ARG`, `ENV`, or `COPY`, the secret can be persisted in metadata, build history, image layers, or CI/CD outputs. Deleting a token file in a later `RUN` instruction **does not guarantee the token disappears from earlier layers**.

**BuildKit secret mounts** supply secrets **temporarily to the exact `RUN` step that needs them**, instead of making the secret part of the resulting filesystem layer. Combined with `docker buildx build --secret`, this mechanism is the foundation for authenticated image builds while reducing exposure risk.

This lesson belongs to the **BuildKit and Buildx** chapter in the Docker module covering Docker Engine, images, containers, Dockerfiles, BuildKit, Compose, build optimization, and supply-chain security. The goal is to understand secret injection syntax, verify secrets do not automatically persist in images, distinguish secret mounts from build arguments/caches/volumes, recognize critical security limits, and apply them in CI/CD.

## 1. The Problem: Secrets Needed at Build Time, Not in the Image

Suppose a project must install private libraries from a registry:

~~~text
Dockerfile
  |
  +-- Install dependencies from private registry
  |     +-- requires token at build time
  |
  +-- Copy application files
  +-- Produce final image
           |
           +-- runs in dev, staging, production
~~~

The token is needed only when contacting the registry. **The released image must not contain the token**: an image can be pushed to a registry, pulled onto many hosts, shared across teams, or inspected by scanners; anyone with read access to the image can extract filesystem layers and metadata.

Two principles:

1. **Secret inputs must reach only the step that requires them**, with least-privilege access and short lifetimes.
2. **Output artifacts must be independent of secret values**, except for authenticated contents intentionally chosen for the image.

Keeping the token out of layers is essential, yet **not sufficient on its own to declare a build pipeline safe**. A `RUN` command can still print the token to logs, copy it into an output file, exfiltrate it to an untrusted endpoint, or store it in a tool's cache. You must therefore review the commands that consume the secret.

### 1.1. Why Not Use ARG, ENV, or COPY?

| Secret-passing approach | Problem |
|---|---|
| `ARG ACCESS_TOKEN=...` or `--build-arg ACCESS_TOKEN=...` | Build args are not designed to hold secrets. Values can leak in metadata, provenance/history, or build tools depending on usage and configuration |
| `ENV ACCESS_TOKEN=...` | Environment variables are recorded in the image config of that stage; risk of exposure via `docker image inspect` or image extraction |
| `COPY .env /app/.env` | The file enters an image layer; deleting via `RUN rm` in a later layer does not remove the bytes from earlier layers |
| `RUN echo "$TOKEN" > /tmp/token` | If the token is already in the build environment, writing it can put it into layers, logs, or snapshots/caches |
| Hardcoding tokens directly in the Dockerfile | Tokens enter Git, source code, commit history, and build artifacts, making full revocation very hard |

An example **not to use**:

~~~dockerfile
# UNSAFE: shown only to identify the design flaw
FROM alpine:3.21
ARG ACCESS_TOKEN
RUN echo "$ACCESS_TOKEN" > /tmp/token \
    && wget -q -O /tmp/artifact "https://example.invalid/private"
RUN rm -f /tmp/token
~~~

Leaving aside that the URL here is fictional, the core flaw is that the token was written into an earlier filesystem layer and can affect metadata/cache. A later `RUN rm` merely hides/deletes the file in the final filesystem view; it **does not guarantee removal from layer history**.

## 2. How Does a Secret Mount Work?

BuildKit supports `RUN --mount=type=secret` to create a **temporary mount** holding a secret while executing a single build operation.

~~~mermaid
flowchart LR
    DEV["Dev machine / CI<br/>file or environment variable"] -->|"docker buildx build --secret"| BK["BuildKit builder"]
    BK -->|"Only during RUN step declaring mount"| SEC["/run/secrets/<id><br/>temporary mount"]
    SEC --> CMD["Install packages / fetch artifact"]
    CMD --> FS["Valid filesystem output<br/>of RUN"]
    FS --> IMG["Image layer / final image"]
    SEC -.->|"Mount not auto-committed to layer"| IMG
    BK --> CACHE["Build cache"]
    CMD -.->|"Must not write token to log/file/cache"| CACHE
~~~

Conceptual sequence:

1. The builder caller supplies the secret from a **file** or **environment variable** on the Docker CLI/Buildx side.
2. BuildKit receives the secret and mounts it into the environment of the **`RUN` step declaring the matching `id`**.
3. Commands in `RUN` read the secret from the mounted path or configured environment variable.
4. When the step finishes, the temporary mount is removed. **Mount contents never automatically commit to the filesystem layer.**
5. Other `RUN` steps **cannot automatically see** the secret unless they also declare a matching mount and the builder was supplied the secret.

Fundamental syntax:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=secret,id=build_token,required=true \
    test -s /run/secrets/build_token \
    && echo "secret-available-for-this-step"
~~~

`id=build_token` is the logical identifier matching the secret supplied by the build client to the mount in the Dockerfile. When `target` is omitted, the default path is **`/run/secrets/<id>`**. Setting `required=true` causes `RUN` to fail if a required secret is not provided; otherwise the secret mount is optional.

**A secret mount exists only when the `RUN --mount=type=secret` step actually executes.** It is not a Docker volume, not a file copied into the image, and does not exist inside containers started from the built image.

### 2.1. What Is Protected, and What Is Not

Secret mounts prevent **accidentally persisting the mounted file/value directly into a layer**. However:

- Running `cat /run/secrets/build_token` **prints the secret to build logs**; secret mounts do not prevent this.
- Running `cp /run/secrets/build_token /app/token` **explicitly copies it into the resulting filesystem**, leaking the token into the image.
- If a tool writes credentials into its own cache, config file, or artifacts, those copies **can still enter layers or build caches**.
- Malicious Dockerfiles, dependencies, or build scripts can read the secret and exfiltrate it over the network if `RUN` has network access.
- Administrators of the builder/host, CI system, or remote build machine hold a broader trust scope than someone merely reading the final image.

Consequently, **using a secret mount does not make an untrusted Dockerfile safe**. You must control who can modify Dockerfiles/CI, which builder receives connections, and which network destinations are permitted.

## 3. Two Secret Sources: Files and Environment Variables

### 3.1. Supplying a Secret from a Local File

Suppose a developer has a `.lab-secret` file on the machine invoking the build. From the project directory, the Buildx command can be:

~~~bash
docker buildx build \
  --secret id=build_token,src=.lab-secret \
  --tag secret-lab:1.0 \
  --load \
  .
~~~

Explanation:

- `--secret`: declares a **build-input** secret.
- `id=build_token`: matches `id` in the Dockerfile.
- `src=.lab-secret`: file **on the machine running the Docker CLI**, not a file automatically `COPY`ed into the image.
- `--tag secret-lab:1.0`: tags the resulting image.
- `--load`: loads a single-platform image result into the local image store on supporting builders; helpful with a `docker-container` builder to run `docker run` afterward.
- Trailing `.`: build context (current directory), **distinct from the secret source** passed via `--secret`.

On standard Docker BuildKit, `docker build --secret id=build_token,src=.lab-secret -t secret-lab:1.0 .` also works where supported. Do not assume every Docker/Buildx version shares identical behavior; inspect `docker buildx version` and `docker buildx build --help` if an option fails.

**There is no need to place secret files inside the build context.** Keep them listed in `.dockerignore` and your version-control ignore rules. `.dockerignore` reduces the chance that `COPY . .` pulls the file in accidentally; it **cannot protect a secret already committed to Git**.

### 3.2. Supplying a Secret from an Environment Variable

When CI provides credentials via job environment variables, Buildx can read the value directly:

~~~bash
export BUILD_TOKEN='demo-only-not-a-real-credential'
docker buildx build \
  --secret id=build_token,env=BUILD_TOKEN \
  -t secret-lab:env \
  --load \
  .
unset BUILD_TOKEN
~~~

`env=BUILD_TOKEN` on the **Buildx CLI side** means reading `BUILD_TOKEN` from the shell/CI invoking the build. `id=build_token` remains the ID that the Dockerfile reads. It **does not mean `ENV BUILD_TOKEN` is written into the final image**.

In PowerShell:

~~~powershell
$env:BUILD_TOKEN = 'demo-only-not-a-real-credential'
docker buildx build --secret id=build_token,env=BUILD_TOKEN -t secret-lab:env --load .
Remove-Item Env:BUILD_TOKEN
~~~

These examples use **dummy values**. For real tokens, never type them directly into shell history, paste them in chat, store them in unmanaged files, or print them to logs. Configure your CI platform's secret store or runtime environment to inject credentials just in time and rotate/revoke them per policy.

### 3.3. Secrets as File Mounts vs. Environment Variables Inside RUN

File mounts are widely compatible and easy to control:

~~~dockerfile
RUN --mount=type=secret,id=build_token,target=/run/secrets/build_token,required=true \
    test -s /run/secrets/build_token
~~~

Newer Dockerfile frontends also support exposing the secret directly as a **temporary environment variable solely within that `RUN` step** when using compatible syntax:

~~~dockerfile
# syntax=docker/dockerfile:1.10
FROM alpine:3.21
RUN --mount=type=secret,id=build_token,env=BUILD_TOKEN,required=true \
    test -n "$BUILD_TOKEN"
~~~

Notice `env` appears in two places with different meanings:

- `docker buildx build --secret id=build_token,env=BUILD_TOKEN`: **reads the secret from a source env var on the CLI side**.
- `RUN --mount=type=secret,id=build_token,env=BUILD_TOKEN`: **exposes the secret as a temporary env var inside `RUN`**, if the Dockerfile frontend supports it.

If your environment does not support `env` in `RUN --mount`, use a **file secret mount** via `target`. Either way, never promote the secret variable to a Dockerfile `ENV` or print it to output.

## 4. Attributes of `RUN --mount=type=secret`

| Attribute | Effect | Usage guidance |
|---|---|---|
| `id` | Identifier of the secret supplied to the builder | Pick a descriptive name like `pip_conf` or `repo_netrc`; **never use the token value as the ID** |
| `target` or `dst` | Mounted file path inside `RUN` | Place where the tool expects to read it, e.g., `/etc/pip.conf` |
| `required` | If `true`, `RUN` fails when the secret is absent | Use for steps requiring auth; avoid silently falling back to unauthenticated paths |
| `mode` | File permissions on the mounted file (typically defaults to `0400`) | Restrict read permissions; never widen to `0777` just to silence an error |
| `uid` | Owner UID of the mounted file | Set when `RUN` executes as a non-root user |
| `gid` | Owner GID of the mounted file | Coordinate with `uid` and `mode` |
| `env` | Env var name exposed inside `RUN` when supported by frontend | Avoid accidentally printing/passing the value into outputs, subprocess args, or files |

Building with a **non-root user**:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

USER 10001:10001
RUN --mount=type=secret,id=build_token,target=/run/secrets/build_token,required=true,uid=10001,gid=10001,mode=0400 \
    test -s /run/secrets/build_token \
    && echo "authorized-build-step"
~~~

If you leave default `0400` owned by root while `RUN` executes as UID 10001, the process cannot read the file. Adjust `uid`/`gid`/`mode` for **least privilege**, rather than switching the whole build back to root unnecessarily.

Remember this mount applies strictly to **that single `RUN` step**, not automatically to subsequent steps or other stages in the Dockerfile.

## 5. Lab A — Proving a Secret Exists at Build Time Without Entering the Image

This lab uses an Alpine image and a **dummy token**, requiring no external network access beyond pulling the base image if not cached. The goal is verifying three facts: the secret **is readable inside the `RUN` step**, **does not automatically appear in the next step**, and **does not exist when running a container from the image**.

### 5.1. Create the Directory and Files

In a new directory named `secret-mount-lab`, create three files:

~~~text
secret-mount-lab/
├── Dockerfile
├── .dockerignore
└── .lab-secret
~~~

Contents of `.lab-secret` (**example only, not a real token**):

~~~text
temporary-training-token-not-a-real-secret
~~~

Contents of `.dockerignore`:

~~~text
.lab-secret
.git
.env
.env.*
**/*.pem
**/*private*
~~~

These illustrative patterns lower the chance of pulling sensitive files into the build context. Tailor them to your project; overly broad ignores can exclude needed files. For real credentials, also enforce Git ignore policies and secure secret stores.

Create `Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

WORKDIR /opt/lab

# Secret is present only during this RUN step.
RUN --mount=type=secret,id=lab_token,required=true \
    test -s /run/secrets/lab_token \
    && printf '%s\n' 'secret-available-during-build' \
    && printf '%s\n' 'public-artifact-without-token' > /opt/lab/result.txt

# Another RUN step does not automatically inherit the secret mount.
RUN test ! -e /run/secrets/lab_token \
    && printf '%s\n' 'secret-not-mounted-in-next-step'

CMD ["sh", "-c", "test ! -e /run/secrets/lab_token && cat /opt/lab/result.txt"]
~~~

The Dockerfile merely verifies the secret file is **non-empty** and prints harmless messages. It **never prints the token, copies the secret file, or embeds the token value in an artifact**. The second `RUN` declares no mount, so it receives no secret.

### 5.2. Build Using the Secret File

Run from the directory containing the Dockerfile:

~~~bash
docker buildx build \
  --progress=plain \
  --secret id=lab_token,src=.lab-secret \
  -t secret-mount-lab:1.0 \
  --load \
  .
~~~

Expected output includes:

~~~text
secret-available-during-build
secret-not-mounted-in-next-step
~~~

BuildKit log lines may be abbreviated or show cache hits if built previously. On a fresh build, both `RUN` steps execute and print these lines. Do not assume from missing lines on a rebuild that secret mounting failed: **the `RUN` step may have hit cache and skipped execution**.

Run the resulting image:

~~~bash
docker run --rm secret-mount-lab:1.0
~~~

Expected output:

~~~text
public-artifact-without-token
~~~

The command in `CMD` asserts that `/run/secrets/lab_token` does not exist in the runtime container. `/opt/lab/result.txt` contains only the public string explicitly written by the Dockerfile.

### 5.3. Inspect Image Config and History

~~~bash
docker image inspect secret-mount-lab:1.0 --format '{{json .Config.Env}}'
docker image history --no-trunc secret-mount-lab:1.0
~~~

You will see Dockerfile instructions, mount names/IDs, and build command details; **the dummy token value should not be introduced by the mount mechanism**. Simply seeing no token in `docker history` does not guarantee an image is clean: a build tool could have copied the secret into an obscure file or artifact. This lab demonstrates the behavior of **this Dockerfile**, not every arbitrary Dockerfile.

With real secrets, never attempt to "verify" by printing the raw token to stdout. Audit configurations, `RUN` commands, released artifact contents, and secret-scanning policies, and rotate tokens immediately if exposure is suspected.

### 5.4. Testing a Missing Secret Scenario

To verify `required=true`, force `RUN` steps to re-execute instead of hitting builder cache:

~~~bash
docker buildx build \
  --no-cache \
  --progress=plain \
  -t secret-mount-lab:no-secret \
  --load \
  .
~~~

This time **`--secret` is omitted**, so the `RUN` step with `required=true` must fail when the builder attempts to mount the secret.

**Why pass `--no-cache`?** If an earlier build step is reused from cache, BuildKit skips running the step and therefore never needs the secret on that build. A cached build succeeding **does not prove the secret was passed correctly or that the token is still valid**. This is especially important for private dependency fetches.

### 5.5. Cleaning Up Lab Resources

~~~bash
docker image rm secret-mount-lab:1.0
~~~

`secret-mount-lab:no-secret` is normally not created because the build missing the secret failed. BuildKit may retain build cache; do not run `docker system prune -a --volumes` on a shared machine just to clean up an experiment. You can delete `.lab-secret` holding the dummy token afterward; if a real token was ever used accidentally, follow revocation/rotation procedures rather than merely deleting the file.

## 6. Lab B — Supplying a Secret from a CI Environment Variable

Reuse the Dockerfile from Lab A (it still reads mount `id=lab_token`). In CI/CD, credentials are often injected by the runner's secret manager without writing files into the build context.

Example from a shell with an environment variable:

~~~bash
export LAB_TOKEN='demo-only-from-ci-variable'
docker buildx build \
  --no-cache \
  --progress=plain \
  --secret id=lab_token,env=LAB_TOKEN \
  --tag secret-mount-lab:from-env \
  --load \
  .
unset LAB_TOKEN
docker run --rm secret-mount-lab:from-env
~~~

Application output remains solely:

~~~text
public-artifact-without-token
~~~

`--secret id=lab_token,env=LAB_TOKEN` is a **Buildx input**, not `ARG LAB_TOKEN` or `ENV LAB_TOKEN` baked into the image.

In real CI systems:

- Inject credentials only in the **specific build step/job** via CI secret storage, using least privilege.
- Use short-lived tokens scoped strictly to reading needed packages/artifacts, avoiding write/delete scopes unless required.
- Never enable shell tracing (`set -x`) or dump full environments. Avoid leaving credentials in command history or unprotected environment variables.
- Review build context and builder access permissions, especially when Buildx targets a **remote builder**; the secret supplied to `RUN` must travel to that builder.
- Do not let untrusted pull requests freely modify Dockerfiles/build scripts and run with production credentials, because malicious code can read secrets during `RUN`.

After testing:

~~~bash
docker image rm secret-mount-lab:from-env
~~~

## 7. Real-World Example: Configuring pip for Private Dependencies

A common case is `pip` needing access to an internal Python package index. Instead of:

~~~dockerfile
# DO NOT DO THIS: URL containing username/token can appear in layers,
# history, logs, or metadata.
ARG PRIVATE_INDEX_URL
RUN python -m pip install --index-url "$PRIVATE_INDEX_URL" -r requirements.txt
~~~

supply a **pip config file** via a secret mount:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt ./requirements.txt

# /etc/pip.conf is only a temporary mount for this RUN.
RUN --mount=type=secret,id=pip_conf,target=/etc/pip.conf,required=true \
    python -m pip install --no-cache-dir -r requirements.txt

COPY app.py ./app.py
USER 10001:10001
CMD ["python", "-u", "app.py"]
~~~

Buildx example:

~~~bash
docker buildx build \
  --secret id=pip_conf,src=/secure/location/pip.conf \
  -t internal-api:1.0 \
  --load \
  .
~~~

`/secure/location/pip.conf` is a **symbolic path**: replace it with the location of a real protected file outside the repository. The file holds index configuration including required credentials. **Never embed real configuration contents into docs, Dockerfiles, or Git.**

Additional checks:

1. `requirements.txt` pins dependency versions/hashes per policy, ideally managed with a reproducible lockfile or constraints file.
2. Package index URLs use HTTPS with valid verification; avoid unintentionally pulling dependencies from untrusted sources via index fallback/mixing.
3. pip and proxy logs do not emit URLs containing credentials. Verify logging modes, CI redaction/masking, and mirror policies.
4. Installed packages in the image are **intended released contents**, while the credential-bearing `pip.conf` stays out of image layers thanks to the mount.
5. If pip or an auxiliary tool writes tokens to a cache or config file outside the mount, reconfigure it or clean it up **within the same `RUN` step**; secret mounts do not clean up copies written by applications.

`--no-cache-dir` here keeps pip's package download cache out of the image layer. It **does not disable** Docker/BuildKit build cache. If you want to speed up package downloads across builds while keeping the secret isolated, you can pair it with a dedicated cache mount for **safe package data**, while evaluating whether the cache stores auth URLs/tokens or private artifacts and ensuring strict isolation.

### 7.1. Separating Cache Mounts and Secret Mounts

~~~dockerfile
RUN --mount=type=secret,id=pip_conf,target=/etc/pip.conf,required=true \
    --mount=type=cache,id=project-pip-cache,target=/root/.cache/pip \
    python -m pip install -r requirements.txt
~~~

In this step:

- **Secret mount**: provides credentials to `pip` without auto-committing to the layer.
- **Cache mount**: retains reusable downloaded artifacts, subject to pip settings and builder garbage collection.
- **Image layer**: holds installed dependencies in the image filesystem.

If a package manager cache can record authenticated URLs, sensitive metadata, or private packages, do not share it across untrusted projects/tenants. A cache mount is not a secret store. Isolate cache IDs/permissions and verify what actually gets cached.

## 8. Build Secrets vs. Runtime Secrets and Docker Volumes

A build secret exists **only during image building**. If the running application needs a database password, API key, or TLS certificate on startup, **build secrets do not automatically follow the container**.

| Mechanism | When is data present? | Role | Should it hold runtime app secrets? |
|---|---|---|---|
| BuildKit `RUN --mount=type=secret` | During an **image build `RUN` step** | Authenticate to pull dependencies/artifacts or run build tasks | **No**: secret exists only in the build step |
| Docker `--build-arg` | During build per `ARG` | **Non-sensitive** config parameters; can affect cache/metadata | **No** |
| Dockerfile `ENV` | Image config and running processes | **Non-sensitive** default configuration values | **No** if the secret requires protection |
| File bind mount at `docker run` | While container runs | Mount host file with configured permissions | Possible if host/file/permissions are tightly controlled |
| Compose service-level `secrets` | While **service container runs** | Mount secret into service, typically under `/run/secrets` | Yes, within the environment's supported scope and controls |
| Named volume | While container runs | Persist state across container replacements | Not a secret manager |
| BuildKit SSH mount | During `RUN` requiring SSH | Forward SSH agent/socket safely | Used for **build-time** SSH auth, not runtime secrets |

Key rule: **never bake runtime secrets into an image for "convenient deployment."** Images should be distributable artifacts; runtime secrets belong in the runtime environment via a secret manager or controlled mounts with access controls, rotation, and auditing.

### 8.1. Build-Time vs. Runtime Secrets in Compose

Compose can declare secrets for builds and secrets for runtime containers. Each mechanism must be configured in **its proper scope**.

Compose example **supplying a secret solely for building** (using Lab A's Dockerfile and `.lab-secret`):

~~~yaml
services:
  demo:
    build:
      context: .
      secrets:
        - lab_token
    image: secret-mount-lab:compose

secrets:
  lab_token:
    file: ./.lab-secret
~~~

Run:

~~~bash
docker compose config --quiet
docker compose build --no-cache demo
docker compose run --rm demo
~~~

`build.secrets` supplies the secret matching `RUN --mount=type=secret,id=lab_token` when the builder runs. **It does not supply a runtime secret** to service `demo`. Therefore, running the container from the image still produces `public-artifact-without-token`.

When the goal is passing secrets **at runtime**, use **service-level `secrets`**, e.g., another service:

~~~yaml
services:
  application:
    image: alpine:3.21
    command:
      - sh
      - -c
      - 'test -s /run/secrets/runtime_token && echo runtime-secret-available'
    secrets:
      - runtime_token

secrets:
  runtime_token:
    file: ./.runtime-secret
~~~

This is a **separate** example; do not paste it verbatim into Lab A's Compose file without creating `.runtime-secret` and considering whether real credentials belong in source control. Standalone Compose may implement this via host file bind mounts; do not equate it with encrypted/managed secret stores in Swarm or other orchestrators.

For both, verify your Compose/Buildx version support and read permissions on secret sources. The top-level `secrets` key looks identical, yet **`build.secrets` and `services.<name>.secrets` belong to two different phases**.

## 9. BuildKit SSH Mounts: Accessing Repositories Over SSH

Some builds need to `git clone` a private repository over SSH. BuildKit provides **SSH mounts** dedicated to forwarding an SSH agent/socket, distinct from passing a token file.

Dockerfile syntax example:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS source
RUN apk add --no-cache git openssh-client

# SSH host verification and trusted known_hosts setup
# must follow policy; never disable host-key checking.
RUN --mount=type=ssh,required=true \
    git clone git@github.com:example-org/example-private-repo.git /src
~~~

Buildx command on the workstation:

~~~bash
docker buildx build --ssh default -t ssh-example:lab --load .
~~~

This is **structural syntax illustration only**; the repository URL is not guaranteed reachable. The machine invoking the build must have an SSH agent/identity loaded; both the builder and Dockerfile must be trusted, and network/`known_hosts` settings must satisfy policy. Never set `StrictHostKeyChecking=no` to "quickly bypass" host verification failures.

Comparison:

- `--secret` + `type=secret`: passes secret data as a temporary file or env var for `RUN`.
- `--ssh` + `type=ssh`: forwards SSH authentication (typically via agent/socket), avoiding copying private keys into the image.

**Do not assume SSH mounts completely prevent privilege abuse:** malicious code inside a `RUN` step with an SSH agent socket can still ask the agent to sign challenges for any repository that key unlocks during that step. Restrict sources, repos, hosts, and CI scopes; attach SSH mounts only to the exact step that needs them.

## 10. Secrets and Cache: Why Rotating a Token Does Not Force `RUN` to Re-Run

BuildKit caches Dockerfile steps. **Secret values are not hashed into the `RUN` step's cache key the way ordinary input files are.** Consequently, if all other inputs to the step stay identical, the builder can **reuse results from an earlier build** even after the supplied secret changes.

This is intentional to prevent embedding secret material into cache keys, yet it has three consequences:

1. **Changing a token does not automatically force steps using that token to re-execute.**
2. A build cache hit **does not prove the current token is still valid**; the step may not have authenticated at all during that build.
3. If an external artifact fetched remotely changes without Dockerfile/lockfile changes, BuildKit **cannot know** and may reuse stale results.

When you intentionally need to re-run the step to validate credentials or refresh artifacts:

~~~bash
docker buildx build \
  --no-cache \
  --secret id=lab_token,src=.lab-secret \
  -t secret-mount-lab:refreshed \
  --load \
  .
~~~

`--no-cache` is straightforward for experiments or forced rebuilds, though it slows down the entire build. In large pipelines, a **non-secret `ARG`** can selectively bust cache on a single step:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
ARG REFRESH_MARKER=default
RUN --mount=type=secret,id=lab_token,required=true \
    printf '%s\n' "$REFRESH_MARKER" >/dev/null \
    && test -s /run/secrets/lab_token \
    && echo "refreshed-public-build-step"
~~~

CLI example:

~~~bash
docker buildx build \
  --build-arg REFRESH_MARKER=release-2026-11 \
  --secret id=lab_token,src=.lab-secret \
  -t secret-mount-lab:refresh \
  --load \
  .
~~~

`REFRESH_MARKER` is a **non-sensitive value** solely for cache busting/marking a build version; never pass a real token as a build arg. In practice, prefer **pinned dependency versions and artifact checksums/digests** as deterministic inputs, paired with scheduled updates and vulnerability scanning. Avoid merely forcing rebuilds that fetch "latest" artifacts uncontrollably.

### 10.1. Build Cache Export and Secrets

Buildx can export cache to a registry or CI backend. A secret mount's value **is not auto-committed as a layer**, yet any data that build tools **write to the filesystem or another cache** can end up in exported outputs/cached snapshots and be shared via cache.

Therefore:

- Never copy secrets into build output directories or long-lived cache mounts.
- Never write tokens into commands, logs, artifacts, test reports, or config files copied to later stages.
- Enforce strict trust permissions on remote caches; do not import/export caches from unauthorized sources.
- Scan artifacts and track dependency versions when publishing images; never treat secret mounts as a substitute for full supply-chain controls.

## 11. Pre-Release Security Verification Checklist

When releasing an image whose build requires authentication, verification should cover:

| Check | Question to answer |
|---|---|
| **Secret permissions** | Who can read the secret in CI? Which build step receives it? Is token scope minimal? |
| **Secret origin** | Does the secret come from a protected file/secret store, or is it sitting in Git/build context? |
| **Dockerfile** | Are there `COPY .env`, `ARG`/`ENV` holding credentials, or `RUN` commands printing/writing tokens? |
| **Mount** | Does `RUN --mount=type=secret` match `id`, `target`, `required`, and UID/GID/mode? |
| **Builder** | Is Buildx using a local or remote builder? Who manages the builder and transport path? |
| **Logs & outputs** | Do tools log URLs with tokens, print env vars, enable shell tracing, or leave temp files? |
| **Filesystem artifacts** | Does the final image contain secret configs, caches holding credentials, or copied tokens? |
| **Image metadata** | What data appears in `Config.Env`, `History`, and provenance/attestations? |
| **Cache** | Do layer caches or remote caches contain secondary artifacts derived from secrets? |
| **Runtime** | Does the running container need separate credentials via a secret manager or controlled volumes? |
| **Secret lifecycle** | Do tokens expire, rotate regularly, and get revoked upon suspected exposure? |

Commands to inspect the built image:

~~~bash
docker image inspect YOUR_IMAGE:TAG --format '{{json .Config.Env}}'
docker image history --no-trunc YOUR_IMAGE:TAG
docker inspect YOUR_CONTAINER --format '{{json .Config.Env}}'
~~~

Substitute real image/container names. Inspecting metadata **does not suffice to prove absence of secrets**: secrets can hide inside layers, dot-files, bundled assets, or separate published artifacts. Perform deeper content inspection in a secure environment, run secret scanners/policy checks, and review build code. Never print a real secret to a terminal to compare it.

## 12. Common Errors and Diagnostics

| Symptom | Common cause | Verification and fix |
|---|---|---|
| `RUN` step reports missing `/run/secrets/...` | `--secret` not passed or `id` mismatch | Compare `id` on CLI with `RUN --mount`; check source file and `required=true` |
| Build with invalid secret still succeeds | `RUN` step hit build cache so never read secret | Force controlled execution with `--no-cache`; verify real authentication |
| `--secret id=...,src=...` reports file not found | `src` is a path on the CLI host, not inside the container | Fix path, check working directory/shell and file read permissions |
| Secret mount exists yet `Permission denied` | `RUN` uses non-root user, mount owner/mode mismatched | Set `uid`, `gid`, `mode` with least privilege |
| Token leaks in CI logs despite secret mount | Tool logs URL/headers, script enables `set -x`, or `cat`s token | Disable tracing, suppress verbose output, fix tool, revoke exposed token |
| Secret file ends up inside the image | Dockerfile/script copied secret or build context included sensitive file | Fix Dockerfile/`.dockerignore`, scrub source; rotate leaked secrets |
| `RUN --mount=type=secret,env=...` syntax error | Dockerfile frontend too old or BuildKit lacks support | Use file mount via `target` or update frontend through approved change |
| Switched away from `--build-arg` yet secret remains exposed | Build args are not secret storage | Move to `--secret`, audit history/cache/provenance, rotate token |
| Compose build cannot see secret | Declared under service-level `secrets` instead of `build.secrets` | Check `build.secrets` and top-level `secrets`, validate with `docker compose config` |
| Runtime container cannot read `/run/secrets/...` | Secret supplied only at build time, no service runtime secret | Provide runtime secret separately via Compose/secrets manager |
| CI builds slow or re-pull packages despite secret | Secrets provide authentication, **not caching** | Consider secure BuildKit cache mounts/remote cache; check `CACHED` logs |
| Custom pip configuration is ignored | Wrong `target` path or pip reads another config location | Check pip config path/version and mount without printing credentials |
| Remote Buildx behaves differently from local | Builder, network, permissions, cache, and versions differ | `docker buildx ls`, `docker buildx inspect`, verify authorized endpoint/driver |
| SSH host verification error with `type=ssh` | Missing `known_hosts`/agent or mismatched host key | Verify fingerprint from trusted source; never disable host-key checking |
| Image contains token after multi-stage build | Tool wrote token into artifact, log/cache, or accidentally copied across stages | Review stage contents/copies, revoke secret, fix build pipeline |

### 12.1. Ordered Investigation Workflow

1. **Identify builder:** `docker buildx ls`, `docker buildx inspect`; check BuildKit and Dockerfile syntax.
2. **Identify secret source:** file or env on the CLI side? Correct name and permissions?
3. **Check receiver:** do `id`/`target`/`env`/`uid` in `RUN --mount` match?
4. **Check cache:** did `RUN` actually execute or report `CACHED`?
5. **Check consumer tool:** does it read the right path without logging values or caching credentials?
6. **Check outputs:** do image config, artifact files, and metadata contain sensitive data?
7. **Clarify where the secret is needed:** build-time only, or runtime too? Two phases require two separate mechanisms.
8. **If exposure is detected:** halt artifact release, revoke/rotate credentials, and remediate exposed logs/images/caches per incident response procedures.

Never fix a mount error by switching a token to `ARG` or `COPY` just to "make the build pass"; that converts a configuration error into a secret-leakage vulnerability.

## 13. Capstone Exercise and Completion Criteria

**Scenario:** A team releases an application using internal dependencies. CI needs a read-only token to pull private packages, while the built image will be pushed to a registry for multiple environments. The team previously passed the token via `ARG` and deleted `/tmp/token` in a later `RUN` step. Recently they rotated the token, yet builds continued succeeding even after the old token expired. Redesign the Dockerfile, pipeline, and verification checks.

| Step | Task | Question to explain |
|---|---|---|
| 1 | Identify risks of `ARG`, `ENV`, `COPY`, and deleting files in a later layer | Why does an empty final filesystem not prove layers are clean? |
| 2 | Migrate to `RUN --mount=type=secret,id=...` | Which step receives the secret, at which path, and for how long? |
| 3 | Supply secret via Buildx file or env | How do `id` and `src`/`env` on CLI differ from `target`/`env` in `RUN`? |
| 4 | Run Lab A with `required=true` and test building without secret using `--no-cache` | Why can a cache hit mask missing credentials? |
| 5 | Inspect image via `docker run`, inspect, and history | Why should the token not appear at runtime, and what are the limits of these checks? |
| 6 | Place an example private-index `pip.conf` in a secret mount | How do you keep tokens out of logs and package-manager caches? |
| 7 | Define CI and builder permissions | Who can edit the Dockerfile? How far does the secret manager pass the token? |
| 8 | Distinguish Compose `build.secrets` from service `secrets` | If the app needs a token at runtime, can it reuse the build secret? |
| 9 | Propose cache/rebuild and dependency patching workflow | Secrets do not affect cache keys; how do you refresh artifacts safely? |
| 10 | Complete pre-publish review checklist | How do you verify provenance, artifacts, cache, logs, and token revocation? |

**Self-assessment:**

- **Does a secret mount automatically write secrets into image layers?** No. Mount contents are temporary and not auto-committed; however, `RUN` commands can intentionally or accidentally copy/leak secrets.
- **How do `docker buildx build --secret id=x,src=...` and `RUN --mount=type=secret,id=x` relate?** The CLI supplies data under ID `x`; the Dockerfile requests a mount with matching ID inside that `RUN` step.
- **Why set `required=true`?** So an auth-dependent step fails clearly when the secret is missing and the step executes.
- **Does rotating a token automatically invalidate BuildKit cache?** Not necessarily. Secret values are not hashed into cache keys like normal input files.
- **Can `ARG` replace a secret mount if the `ARG` exists in only one stage?** No: `ARG` is not designed for credentials and risks leaking in metadata, history, or outputs.
- **Does `.dockerignore` replace secret mounts?** No. It only excludes files from the build context; it does not supply secrets to `RUN` and does not erase data already committed to Git.
- **Are cache mounts and secret mounts the same?** No. Cache mounts store reusable data, whereas secret mounts supply temporary sensitive credentials.
- **Are build-time secrets automatically present in running containers?** No. If needed at runtime, supply them through a separate runtime secrets mechanism.
- **Are secret mounts safe enough for Dockerfiles from untrusted pull requests?** No. A `RUN` step authorized to read the secret can deliberately exfiltrate it over the network or write it to outputs.
- **What must happen if a token appears in an image or log?** Treat it as an incident: revoke/rotate the token, quarantine/restrict affected artifacts, and purge exposed copies per policy.

When you understand **CLI/CI secret sources, temporary `RUN` mounts, build cache limitations, and release artifact lifecycles**, you can build authenticated Dockerfiles without baking credentials into images. Combining BuildKit secret/SSH mounts, builder governance, dependency security, Buildx, and Docker Compose within their proper boundaries keeps build pipelines fast, verifiable, and safer for the software supply chain.
