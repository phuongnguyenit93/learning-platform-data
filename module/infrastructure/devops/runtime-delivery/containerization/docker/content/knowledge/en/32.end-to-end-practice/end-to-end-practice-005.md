# Verifying Build Secrets Do Not Remain in Image Contents

A team needs to download private libraries from a registry during `docker build`. They pass an access token via `--build-arg TOKEN=...`, use `RUN` to write the token into a config file, install dependencies, and then run `RUN rm -f ...`. The application starts properly, and inside the container the token file is gone. The team concludes the image is safe.

That conclusion can be **seriously wrong**. A Docker image typically consists of multiple immutable filesystem layers. If one `RUN` instruction created a file containing the token and *another* `RUN` deleted it, the earlier layer still holds the token's bytes. Docker only records a deletion marker (whiteout) in the later layer; anyone authorized to pull/read the image can inspect underlying layers. Beyond the filesystem, tokens can also linger in `ENV`, image history, build metadata/provenance, package manager logs, or CI logs.

The recommended solution is BuildKit `RUN --mount=type=secret`, yet even with proper syntax, you must **verify** the output and behavior of tools consuming the secret: a careless `cp`, `echo`, debug-logging plugin, or dependency cache can still leak the secret into a layer.

This lesson belongs to the **End-to-End Practice** chapter of the Docker module, combining Dockerfile/BuildKit, images/layers, supply-chain security, CI/CD, registries, and incident response. You will build two local images using a **completely fake marker**, observe what can leak, run multi-layer checks, and build a verification checklist for pipelines. **Never use real credentials in this lab.**

## Learning Objectives

After this lesson, you can:

1. Distinguish **build secrets**, **runtime secrets**, **build arguments**, **environment variables**, **secret mounts**, and **SSH mounts**.
2. Explain why **deleting a file in a later Dockerfile layer does not erase bytes from an earlier layer**.
3. Identify where secrets can appear: final rootfs, image config/ENV, layer tars, image history, Dockerfile, context, build cache, provenance/attestations, and logs.
4. Use BuildKit `RUN --mount=type=secret,id=...,required=true` with an appropriate secret file or environment source.
5. Design build commands that **never print secrets to the terminal** and never place secret values into `ARG`, `ENV`, `LABEL`, `RUN echo`, or `COPY`.
6. Verify images using `docker run`, `docker image inspect`, `docker history --no-trunc`, `docker save`, and scanning raw archives as well as individual layers.
7. Distinguish **absence of a marker** from **proof against all possible leaks**, recognizing limits of literal-string scanning.
8. Add CI gates to inspect built images, control caches/logs/provenance, handle false negatives, and keep appropriate evidence.
9. Practice contrasting a **bad image** and **good image** on a Docker sandbox using a fake sentinel, without pushing to registries or creating real secret files.
10. Outline a response plan when a real secret has been baked into a pushed image, including revocation, credential rotation, and exposure scoping.

## 1. Defining What a "Build Secret" Is

A **build secret** is sensitive data needed only while building an image, which must never be stored in the final image or distributed to image consumers. Examples:

- Tokens to access private package registries (npm, PyPI, Maven, NuGet).
- SSH agent/socket used for `git clone` of a private repository.
- Credentials accessing private source/package mirrors.
- Temporary API keys used to fetch artifacts from protected systems.
- Certificates/keys for a signing or decryption step **only when permitted by design**, after analyzing builder trust boundaries.

Unlike build secrets, a **runtime secret** is needed while the container runs—for example, a DB password or API token to call another service. Runtime secrets should be delivered via an appropriate secrets manager, Swarm secrets, volumes, or workload identity; never bake them into the image "for deployment convenience."

| Data | When is it needed? | Standard handling |
| --- | --- | --- |
| `NODE_ENV=production` | Non-sensitive build/runtime config | `ARG`/`ENV` per semantics |
| `APP_VERSION=1.4.0` | Recording release metadata | OCI label or non-sensitive `ARG` |
| Private registry read token | Only during a single `RUN` step | BuildKit secret mount |
| SSH key to clone private repo | Only during a build step | BuildKit SSH mount/agent forwarding and host trust |
| Production database password | When the application runs | Runtime secrets/secret manager, not `ENV` in image |
| Long-lived signing key | When signing artifacts | Prefer signing outside Dockerfile in a dedicated signing system |
| Git commit SHA | Traceability metadata | Can be recorded in label/provenance; **not a secret** |

**Core criterion:** never let secret values become part of a **shared artifact**. "We can delete the file after building" is not enough.

## 2. Threat Model: Who Can Inspect the Image?

An image may be:

- Pushed to an internal or public registry.
- Pulled by developers, CI runners, production nodes, and scanners.
- Stored on Docker Engine hosts, backups/registry mirrors, or caches.
- Extracted via `docker save` or OCI archive inspection tools.
- Scanned by security scanners/SBOM/provenance pipelines.
- Copied to sandbox, testing, or third-party vendor environments.

Anyone with permission to **pull the image** can usually inspect its manifests, image configuration, and layers. Never assume that lacking `docker exec` access to production containers prevents someone from reading bytes baked into the image.

### Trust boundaries to document

```mermaid
flowchart LR
  D["Developer / CI secrets store"] --> C["CI runner: receives scoped secret"]
  C --> B["BuildKit builder: temporary secret mount"]
  B --> R["OCI image/layers + metadata"]
  R --> G["Registry, scanner, mirror"]
  G --> P["Production nodes"]
  C --> L["CI logs/artifacts"]
  B --> K["Builder cache"]
  B --> A["Attestations/provenance"]
```

**Verification goal:** prevent **secret values** from flowing from CI/builder into published images, metadata, caches, or logs. Each arrow represents a path that must be evaluated.

### Questions before choosing an approach

1. Where does the secret originate? Vault, CI credential store, developer file, or SSH agent?
2. Where does the builder run? Local Engine, Docker Desktop Linux VM, Buildx `docker-container`, Kubernetes, or remote builder?
3. Who can access/read the builder, cache, and CI logs?
4. Which registry receives the final artifact? Are there image indexes, attestations, and exported caches?
5. Could commands inside `RUN` log the secret, copy it into artifacts, write caches, or exfiltrate it to third parties?
6. Do you need to protect against **build-time leaks** as well as the final image? In practice, evaluate both.
7. Is the secret short-lived and narrowly scoped? Can it be rotated immediately if exposure is detected?

## 3. Image Anatomy: Config, History, and Multiple Filesystem Layers

An image is not merely the directory tree visible when running `docker run`. An OCI/Docker image comprises configuration, manifests/indexes, and layers:

```text
Image reference / manifest (or multi-platform index)
    |
    +--> image config
    |      +--> Env, Cmd, Entrypoint, Labels, User, WorkingDir
    |      +--> history / build steps metadata
    |
    +--> filesystem layer L1: base OS
    +--> filesystem layer L2: copy/download/install
    +--> filesystem layer L3: delete/modify previous paths
    |
    +--> final: merged filesystem when creating a container
```

Runtime sees one merged filesystem. Yet the underlying layers remain separate objects inside the registry/image archive.

### Three completely different questions

| Question | Evidence source | Blind spot |
| --- | --- | --- |
| "Is the token file still in **final rootfs**?" | `docker run` checking file/path | Misses data masked/deleted in earlier layers |
| "Is the token value in **image configuration/history**?" | `docker image inspect`, `docker history --no-trunc` | Does not scan bytes inside filesystem layers |
| "Is the token value in **any layer tar**?" | `docker save`/OCI tooling, scanning extracted layers | Does not cover CI logs, exported cache, or encoded/transformed values |

Effective verification must check **all three tiers**, plus pipeline evidence if the image is built and pushed.

## 4. Whiteouts and Why `RUN rm` Cannot Fix an Earlier Layer

Consider this Dockerfile:

```dockerfile
FROM alpine:3.23
ARG TOKEN
RUN printf '%s' "$TOKEN" > /root/token.txt
RUN rm -f /root/token.txt
CMD ["sh"]
```

Layer logic:

```text
L0 base image
  |
L1 creates /root/token.txt, storing TOKEN in L1 bytes
  |
L2 deletes /root/token.txt via whiteout / deletion metadata
  |
Final merged FS: /root/token.txt is not visible
Yet L1 still holds TOKEN
```

### Why does this happen?

A layer is a unit of image distribution, not a mutable commit permitted to rewrite previously emitted layers. Deleting a file in a later layer adds a **whiteout** marker that hides the path in the merged filesystem. It does not overwrite or purge bytes in earlier layers.

Consequently:

- `docker run IMAGE test ! -e /root/token.txt` **can pass**.
- `docker save IMAGE` followed by scanning the image archive **can still find TOKEN**.
- Once pushed to a registry, deleting local tags does not guarantee the object vanishes from registries or mirrors.
- Multi-stage builds can avoid carrying a secret-bearing layer into the final stage **if** the final artifact neither copies sensitive data nor embeds it into metadata; however, intermediate stages/caches/CI logs still require controls.

**Rule:** never create a layer containing a secret in the first place. Do not try to fix it with `RUN rm` in another layer.

## 5. `ARG` and `ENV` Are Not Tools for Holding Secrets

| Dockerfile | Standard role | Why unsuitable for credentials |
| --- | --- | --- |
| `ARG FOO` | Build parameter | Can leak in image history/provenance, build traces/logs/cache, or commands |
| `ENV FOO=...` | Environment config for image and descendants | Value persists in `image.Config.Env` and containers created from the image |
| `LABEL ...` | Image metadata | Anyone with the image can read labels |
| `RUN echo "$FOO"` | Writes stdout or redirects variable into a file | CI logs/layers will contain the value |
| `COPY credentials.json ...` | Copies a file from build context | File contents are baked into a layer |
| `RUN curl -u user:pass ...` | Literal credential in Dockerfile/command | Leaks in commands/build logs/history/monitoring |
| `RUN --mount=type=secret,...` | Provides temporary secret to one RUN step | Designed to avoid storing secrets in layers, **provided consumer does not copy/log** |

### How does `ARG` differ from `ENV`?

`ARG` is mainly used during the build; `ENV` persists in image config and is inherited by running containers. Yet the fact that `ARG` does not automatically appear in `Config.Env` **does not mean** its value is safe: BuildKit/metadata/history and commands using it can still expose it.

An image with `ENV API_TOKEN=...` cannot be "scrubbed" by running `RUN unset API_TOKEN`: `unset` only affects that step's shell, **leaving the declared value in image config**.

## 6. Build Context and `.dockerignore`: Preventing Secrets from Reaching the Builder

If you run:

```bash
docker build -t myapp:dev .
```

the `.` defines the **build context**. Files in the context can be accessed by `COPY`/`ADD`; `COPY . .` is especially dangerous if the workspace contains:

```text
.env
.env.production
npm-debug.log
.npmrc
.pypirc
.aws/credentials
id_rsa
private-key.pem
config-with-token.json
```

### Defensive `.dockerignore` example

```dockerignore
.git
.env
.env.*
*.pem
*.key
id_rsa*
.npmrc
.pypirc
.aws
**/secrets/**
**/*-debug.log
**/.env
**/.env.*
```

This is a **starting example**, not a replacement for an actual audit. Tailor it to context—for instance, non-sensitive `.env.example` files used for docs may be intentional; consult pattern/negation rules and context structure.

**Two key points:**

1. `.dockerignore` blocks files from entering the build context; it **does not remove a secret already baked into an earlier layer or old registry image**.
2. `.dockerignore` **does not replace BuildKit secret mounts**, nor does it stop developers from using `ARG TOKEN`/`ENV TOKEN` or processes from logging tokens.

Combine: **minimal build context + proper denylist/allowlist + secret mounts + output scanning**.

### Copying an entire repo can smuggle secrets inside dependencies

Even without `.env`, built/copied dependency directories can hold hardcoded tokens inside generated files, `node_modules`/`.m2` caches, npm debug logs, test fixtures, or `dist`. Inspect the actual files entering the final artifact, not just filenames that look obviously sensitive.

## 7. BuildKit Secret Mounts: The Right Mechanism for Secrets in `RUN`

BuildKit supports:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23

RUN --mount=type=secret,id=my_token,required=true \
    test -s /run/secrets/my_token && \
    echo "Build step received secret" > /tmp/verification.txt

CMD ["cat", "/tmp/verification.txt"]
```

With the build command:

```bash
docker buildx build \
  --secret id=my_token,src=./my-token-file \
  --load \
  -t demo:local \
  .
```

Here:

- `id=my_token` is the logical secret identifier for the Dockerfile.
- `src=./my-token-file` is a **file on the client/builder per Buildx semantics** holding the secret; it is not automatically `COPY`'d into the image.
- `RUN --mount=type=secret` creates a mount **only for that specific RUN step**.
- By default, the file is readable at `/run/secrets/my_token`; `target=...` can override this.
- `required=true` causes the build to **fail** if the matching secret is omitted, avoiding insecure fallbacks.
- `--load` loads single-platform output into the Docker Engine image store; for multi-platform CI or attestations, verify compatible exporters/registries.
- The demo command writes a **non-sensitive** message without copying, hashing, or logging the secret value.

### Secret mounts do not exempt you from auditing

Code running inside `RUN` can read the secret. If untrusted, that code could:

- Exfiltrate the secret over the network to another endpoint.
- Print its contents to stdout/stderr, capturing it in CI logs.
- Copy it into an artifact or cache.
- Persist it in generated configs, lockfiles, or package manager state.
- Write a transformed version such as Base64/hex/hash; literal scans will miss it while sensitive data still leaks.

**BuildKit controls how the secret is mounted, not whether the consuming command behaves safely.**

## 8. File and Environment Secret Sources in Buildx

Buildx can read secrets from client files or environment variables:

```bash
# When a securely provisioned secret file exists:
docker buildx build --secret id=registry_token,src=/secure/path/token.txt ...

# When the CI provider already injected an environment variable:
docker buildx build --secret id=registry_token,type=env,src=CI_REGISTRY_TOKEN ...
```

`...` is a placeholder for build options/context, **not a complete command**. Buildx also supports shorter env syntax depending on version; prefer explicit `type=env` when distinguishing an env name from a file path.

### When to use a file?

- A build tool expects a specific config file, such as `/root/.npmrc` or `/root/.config/...`.
- CI supplies credentials via a temporary file with restricted permissions.
- File lifetime and cleanup are managed by policy.

### When to use an environment variable?

- The CI secret store injects environment variables scoped to the job.
- You want to avoid writing extra plaintext credentials to the client filesystem.
- The consuming tool can read a mounted temporary file even when sourced from an env variable.

**Never run `echo "$REAL_TOKEN"` to debug.** Real secrets can leak into shell history, debug tracing (`set -x`), process arguments, CI logs, or telemetry. Avoid printing even secret lengths or hashes if your organization treats fingerprints as sensitive.

## 9. Target Path, Permissions, and Mount Lifecycle

BuildKit secret mounts allow specifying the mount destination:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS deps
WORKDIR /app

COPY package.json package-lock.json ./

RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci --omit=dev

CMD ["node", "server.js"]
```

This is an **example explaining secret targets**, not a complete Dockerfile for a Node app: `server.js` is not copied, base image digests should be pinned, and non-root runtime, multi-stage, and dependency/log checks are needed before production use.

Key points:

- `target=/root/.npmrc` makes the secret appear where the tool expects it **strictly during that RUN step**.
- After `RUN` finishes, the mounted file is not committed into the layer merely because it existed.
- Tools might accidentally write tokens into `/root/.npm/_logs`, generated configs, lockfiles, or caches; **those files are not protected by the secret mount**.
- By default, secret mounts have ownership/permissions suited for root; if the build step runs non-root, `uid`/`gid`/`mode` may be needed. Grant least privilege; never `chmod 777` host credentials.
- Other build stages or `RUN` steps must declare the mount again; secrets do not persist "across the whole build" like `ENV`.

Never use `cat /root/.npmrc` inside a Dockerfile to debug, as output goes straight into logs. Check **existence/readability** without printing values, then inspect the final artifact.

## 10. `RUN --mount=type=ssh` for Private Source Repositories

Another common case is cloning a private Git repository via SSH:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23 AS source
RUN apk add --no-cache openssh-client git
RUN --mount=type=ssh,required=true \
    git clone git@code.example.org:team/private-module.git /src
```

Build command (when the environment has an SSH agent, repo access, and host key trust configured):

```bash
docker buildx build --ssh default --load -t example/private-build:dev .
```

**This is a conceptual example**, not meant to hit a real host. `--ssh` forwards SSH agent/socket access into the build step instead of `COPY`-ing a private key into the image. Still, the cloned repository contents remain internal data and will enter the image if that layer/stage is exported.

Controls required:

- Host key verification, `known_hosts`, and MITM protection.
- Least-privilege SSH agent/identity restricted to trusted build/CI workflows.
- Distinguish **keeping private keys out of the image** from **keeping private source code out of the image**; those are two separate requirements.
- Build cache, cloned files, and final image stage must be assessed separately.
- Never configure `StrictHostKeyChecking=no` or copy private keys into context as a shortcut.

## 11. Why Multi-Stage Builds Help Yet Do Not Replace Secret Mounts

A multi-stage build can use a builder stage to produce a binary, then copy only the runtime artifact in the final stage via `COPY --from=builder`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23 AS builder
RUN --mount=type=secret,id=download_token,required=true \
    test -s /run/secrets/download_token && \
    echo "build output (non-secret)" > /tmp/app.txt

FROM alpine:3.23 AS runtime
COPY --from=builder /tmp/app.txt /opt/app.txt
CMD ["cat", "/opt/app.txt"]
```

When exporting only the `runtime` final image, builder stage layers **do not become runtime image layers simply by being built**. However:

- The builder image/cache can still exist on CI/remote builders.
- If `COPY --from` pulls in sensitive logs/caches/configs, the final image leaks.
- If the build step writes the secret into a binary/config or embeds a token as a constant, the final image contains it.
- Exporting intermediate stages/caches via exporters or tagging/pushing them widens exposure.
- With provenance `mode=max` recording build args, metadata leaks can still happen outside the final filesystem.

**Strong pattern:** secret mounts + multi-stage + allowlisted `COPY` outputs + verifying images and exported artifacts.

## 12. Other Places Secrets Escape Even After the Mount Disappears

| Leak path | Example | Prevention |
| --- | --- | --- |
| stdout/stderr | Script `echo`s credential | Never log values; disable debug tracing |
| Package manager logs | npm/pip/Maven write auth headers/configs | Use secret mounts + log redaction; check caches/logs |
| Build argument | Token passed via `ARG` | Use `--secret`, not `ARG` |
| Image config | `ENV TOKEN=...`, `LABEL TOKEN=...` | Never embed credentials in config |
| Layer file | `COPY .npmrc` or `RUN cp /run/secrets/...` | Minimal context; never copy secrets |
| Deleted in later layer | `RUN rm /root/.npmrc` | Never put the file in a layer to begin with |
| Generated artifact | Binary/file embeds token string | Scan outputs; code-review generators |
| Build cache/local exporter | Intermediate layer exported | Restrict cache access; review `--cache-to` policy |
| Registry attestations | Provenance logs sensitive build args | Avoid secret args; check provenance mode |
| CI artifacts | Uploading build logs/`docker inspect`/env dumps | Log policies, redaction, access controls |
| Builder VM/worker | Temp files, process state, remote builder | Trusted builders, isolation, lifecycle cleanup |
| Network exfiltration | Dependency script posts secret externally | Egress policy, pin trusted endpoints, audit scripts |

An image whose "scanner found no sentinel" while CI logs printed the credential is still a **security incident**. Assess every artifact and every trust boundary.

## 13. Multi-Layer Verification Instead of a Single Command

We will collect **four groups of evidence**:

1. **Final filesystem:** no sensitive files/paths remain in the running container.
2. **Image configuration and history:** no secrets in `Config.Env`, `Labels`, `Cmd`, `Entrypoint`, or readable commands/metadata in `docker history`.
3. **Full image archive/layer bytes:** export via `docker save`, scan the marker in the tar and after extraction to inspect shadowed/deleted layers.
4. **Outside the image:** CI logs, Buildx metadata/provenance, exported caches, registry referrers, artifacts, source context, and release manifests.

```mermaid
flowchart TD
  B["Built candidate image"] --> F["Check final rootfs"]
  B --> H["Image config / history"]
  B --> L["docker save → all image layers"]
  B --> M["Build logs / cache / provenance"]
  F --> D{"Sensitive data detected?"}
  H --> D
  L --> D
  M --> D
  D -->|"Yes"| R["Block release + rotate/revoke if real secret"]
  D -->|"No"| P["Check scanner scope and supplementary controls"]
  P --> A["Approval / record evidence"]
```

**No findings found** only means checks across those inspected locations, formats, and variants **did not detect the marker**. It is not mathematical proof that the image contains zero secrets under arbitrary encodings, compression, or transformations.

## 14. Distinguishing Preventive Controls from Detective Controls

A solid pipeline combines:

- **Preventive controls:** forbid secrets in `ARG/ENV/LABEL/COPY`, mandate BuildKit secret mounts, enforce repository/build context hygiene.
- **Detective controls:** scan Dockerfiles, image layers/config/history, provenance, build logs (with proper access), and SBOM/outputs.
- **Corrective controls:** halt/pause releases, revoke/rotate credentials, purge artifacts per policy, fix Dockerfiles, rebuild, and re-verify.
- **Recovery controls:** pin images by digest, retain known-good releases, roll back or forward-fix when deployments are blocked.

### Why grepping the Dockerfile alone is insufficient

A secret might live in a file `COPY`'d from context, or be downloaded from the network and written to disk without any literal token in the Dockerfile. Conversely, seeing a variable name `TOKEN` in a Dockerfile does not prove a secret value leaked. Separate **sensitive string literals** from **data-passing mechanisms** and **actual runtime artifacts**.

### Why running Trivy/a secret scanner alone is insufficient

Scanners rely on common detection rules, so custom-formatted or encoded secrets may go unnoticed. Combine **controlled lab markers**, organization-specific rules, and manual audits of high-risk data flows. Never run untrusted scanners against full production secrets.

## 15. Controlled Contrast Lab Design: One Fake Sentinel, Two Local Images

This lab intentionally produces two opposite outcomes:

- The **bad** image passes a sentinel via `ARG`, writes a file in one `RUN`, and deletes it in the next `RUN`. The file disappears from the final rootfs while the marker remains in an earlier layer.
- The **good** image uses `RUN --mount=type=secret`, merely verifies the mount exists, and writes a non-sensitive message without placing the secret value into the image.
- We check **final runtime**, **image config/history**, **full archive from `docker save`**, and **extracted layer files**.
- All values are **completely fake**; real tokens, passwords, or private keys are neither needed nor permitted.

### Safety scope and conditions

- Use only a **sandbox** Docker Engine/Buildx permitted to build/run Linux containers; never use a production daemon or registry.
- Ability to pull `alpine:3.23` if uncached; no network is required by the runtime container.
- Do not publish host ports, mount the Docker socket, use `--privileged`, or push images.
- Names `local/secret-audit-005:bad` and `local/secret-audit-005:good` must **not already exist**. If present, use another namespace; **never delete someone else's images**.
- Use a dedicated empty directory for the fake marker file, image archives, and extracted outputs.
- Examples use **Bash on Linux/macOS/WSL** with heredocs and GNU grep or compatible tools; PowerShell requires adapting heredoc/grep syntax.
- Never print real credentials into CI logs, shell tracing, history, or chat.

**If no eligible sandbox is available, stop at the theoretical sections; do not run mutating steps on a shared Docker daemon.**

## 16. Preflight: Verify Context, Buildx, and Image Names

```bash
docker context show
docker version
docker buildx version
docker buildx ls
docker info --format 'daemon={{.Name}} os={{.OperatingSystem}} driver={{.Driver}}'
```

Confirm the Docker API works, the daemon is the intended sandbox, and Buildx has a builder supporting single-platform `--load`. Remote Buildx builders may have different credential/storage policies than local ones; never send real secrets to an untrusted builder.

From a safe test directory **containing no important data**:

```bash
mkdir build-secret-audit-005
cd build-secret-audit-005
pwd
```

If the directory already exists, pick a different name instead of `rm -rf`. Confirm the two lab tags do not exist yet:

```bash
docker image inspect local/secret-audit-005:bad
docker image inspect local/secret-audit-005:good
```

`No such image` for both is expected before starting. If either exists, **do not overwrite**; change tags or sandbox and update commands consistently.

### Completely fake sentinel string

```bash
LAB_MARKER='LAB_FAKE_BUILD_SECRET_NOT_A_CREDENTIAL_M4R53'
printf '%s\n' "$LAB_MARKER" > ./lab-fake-token.txt
test -s ./lab-fake-token.txt
```

`lab-fake-token.txt` holds only a dummy string, not a credential. **Never replace it with a real token.** If you open a new terminal, re-export `LAB_MARKER` with this exact dummy string before running checks; an empty marker renders checks meaningless.

## 17. Bad Dockerfile: `ARG` and Deleting File in a Later Layer

```bash
docker buildx build \
  --progress=plain \
  --no-cache \
  --load \
  --tag local/secret-audit-005:bad \
  --build-arg LAB_SECRET="$LAB_MARKER" \
  - <<'DOCKERFILE'
# syntax=docker/dockerfile:1
FROM alpine:3.23
LABEL training.scope="build-secret-audit-005"

ARG LAB_SECRET
RUN printf '%s\n' "$LAB_SECRET" > /tmp/private-build-token

# Intentionally deleted in a DIFFERENT layer: bytes in the earlier layer remain.
RUN rm -f /tmp/private-build-token

CMD ["sh", "-c", "test ! -e /tmp/private-build-token && echo final_filesystem_does_not_have_token_file"]
DOCKERFILE
```

This Dockerfile is **intentionally insecure for learning**, using only the fake marker:

- `--build-arg` feeds data into the build step, creating metadata/history risks.
- `RUN printf` creates a file containing the marker in one layer.
- `RUN rm` creates another layer hiding that path in the final filesystem.
- `--no-cache` avoids relying on prior cache so analysis is clear.
- `--load` produces a local image for inspection without pushing to a registry.
- `training.scope` is a label for ownership verification before cleanup.

If BuildKit emits a `SecretsUsedInArgOrEnv` warning, that static check is pointing in the right direction. This is **not** a method to supply secrets in production.

### Final rootfs of the bad image

```bash
docker run --rm --network none --read-only \
  local/secret-audit-005:bad
```

Expected:

```text
final_filesystem_does_not_have_token_file
```

**You cannot conclude the image is safe from this line.** It only confirms the file is no longer visible in the merged filesystem.

## 18. Inspect History/Config: An Independent Leak Vector

```bash
docker image inspect local/secret-audit-005:bad \
  --format 'id={{.Id}} label={{index .Config.Labels "training.scope"}}'

docker image inspect local/secret-audit-005:bad \
  --format 'env={{json .Config.Env}}'

docker history --no-trunc local/secret-audit-005:bad
```

`.Config.Env` may not contain `LAB_MARKER` because the example used `ARG`. However, `history` can expose build args/commands depending on BuildKit version, and the layer still contains the marker. **Absence of the marker in history does not prove filesystem layers are clean.**

With real secrets, `docker history --no-trunc`/`inspect` can print secrets to terminals/tickets; only run them under evidence-protection controls. The lab uses dummy values so inspection is safe.

## 19. `docker save` Exposes the Marker Hidden in the Older Layer

```bash
docker save -o ./bad-image.tar local/secret-audit-005:bad
ls -lh ./bad-image.tar

test -n "$LAB_MARKER"
if LC_ALL=C grep -aFq "$LAB_MARKER" ./bad-image.tar; then
  echo 'BAD_IMAGE: marker FOUND in raw image archive'
else
  echo 'BAD_IMAGE: marker not found; check build/archive and scanner assumptions'
fi
```

Expected:

```text
BAD_IMAGE: marker FOUND in raw image archive
```

Explanation of `grep` flags:

- `-F` searches for a literal string without parsing regex.
- `-q` returns only the exit status, **without printing** the matched line.
- `-a` treats the binary tar as text in GNU grep.
- `LC_ALL=C` suits the ASCII lab marker.
- `test -n` requires the marker to be non-empty.

**Finding the marker in the image archive is key positive evidence**: the file is absent from the final view, yet its bytes are still distributed inside the image. This is why you **cannot** rely on "COPY then RUN rm" for security.

## 20. Extract the Archive and Inspect Layers

```bash
mkdir ./bad-extracted
tar -xf ./bad-image.tar -C ./bad-extracted

tar -tf ./bad-image.tar | head -n 35

# Print filenames containing the marker; do not print the marker value.
grep -R -aF -l "$LAB_MARKER" ./bad-extracted
```

In the traditional `docker save` layout, you may see one or more `layer.tar` files. The marker may reside inside the layer that created `/tmp/private-build-token`, as well as in metadata/history depending on BuildKit.

You can list paths inside **a specific layer that actually exists**:

```bash
# REPLACE <PATH_TO_REAL_LAYER_TAR> with an observed path.
tar -tf '<PATH_TO_REAL_LAYER_TAR>' | head -n 35
```

Other OCI archives may use compressed blobs and different layouts, so do not assume every exporter creates `layer.tar` paths. For thorough production image scanning, tooling must handle compression and OCI formats rather than just grepping an outer tar and missing compressed blobs.

### Do whiteouts erase layers?

No. Whiteouts alter how the filesystem merges, **not the bytes of previously created immutable layers**. To remove a marker from an image, you must **fix the build design and build a fresh image that never put the marker into layers**, while also addressing any older images already distributed.

## 21. Good Dockerfile: Mount the Secret Only Inside a Single `RUN`

The fake sentinel file is already at `./lab-fake-token.txt`. Build the good image with:

```bash
docker buildx build \
  --progress=plain \
  --no-cache \
  --load \
  --tag local/secret-audit-005:good \
  --secret id=lab_token,src=./lab-fake-token.txt \
  - <<'DOCKERFILE'
# syntax=docker/dockerfile:1
FROM alpine:3.23
LABEL training.scope="build-secret-audit-005"

RUN --mount=type=secret,id=lab_token,required=true \
    test -s /run/secrets/lab_token && \
    printf 'secret_mount_was_available_without_copying_value\n' > /tmp/build-result.txt

CMD ["cat", "/tmp/build-result.txt"]
DOCKERFILE
```

**Core differences:**

1. No `ARG LAB_SECRET`, `ENV LAB_SECRET`, or `COPY lab-fake-token.txt`.
2. The secret exists at mount `/run/secrets/lab_token` **strictly inside one `RUN`**.
3. `required=true` fails the build if the expected secret is omitted.
4. `test -s` checks only that the mounted file is non-empty, **without printing its value**.
5. The resulting file holds a message containing no marker; it can be safely stored in the layer.
6. After `RUN`, the secret mount does not become a filesystem layer.

### Runtime check

```bash
docker run --rm --network none --read-only \
  local/secret-audit-005:good

docker run --rm --network none --read-only \
  local/secret-audit-005:good \
  sh -c 'test ! -e /run/secrets/lab_token && echo runtime_secret_mount_absent'
```

Expected:

```text
secret_mount_was_available_without_copying_value
runtime_secret_mount_absent
```

Note: this check alone **is insufficient**; you must run archive and history scans just like on the bad image.

## 22. Run the Same Verification Suite on the `good` Image

```bash
docker image inspect local/secret-audit-005:good \
  --format 'id={{.Id}} label={{index .Config.Labels "training.scope"}}'

docker image inspect local/secret-audit-005:good \
  --format 'env={{json .Config.Env}}'

docker history --no-trunc local/secret-audit-005:good
docker save -o ./good-image.tar local/secret-audit-005:good
```

Scan raw archive:

```bash
test -n "$LAB_MARKER"
if LC_ALL=C grep -aFq "$LAB_MARKER" ./good-image.tar; then
  echo 'GOOD_IMAGE: FAIL - literal marker found'
else
  echo 'GOOD_IMAGE: PASS - no literal marker found in raw archive'
fi
```

Scan after extraction:

```bash
mkdir ./good-extracted
tar -xf ./good-image.tar -C ./good-extracted

if LC_ALL=C grep -R -aFq "$LAB_MARKER" ./good-extracted; then
  echo 'GOOD_IMAGE: FAIL - extracted archive contains literal marker'
else
  echo 'GOOD_IMAGE: PASS - extracted archive has no literal marker'
fi
```

Expect the good image to `PASS` all checks. The precise conclusion statement: **the fake marker was not detected in final runtime, inspected image config/history, or raw/extracted archives within the scope of this test; the BuildKit mount was available without copying the secret value into the image**.

Do not conclude "any secret is always safe regardless of what the command does": a BuildKit secret mount **does not stop** an unsafe script from printing a token, copying it into an artifact, sending it over the network, or writing it to cache.

### Expected results table

| Check | Bad | Good | Interpretation |
| --- | --- | --- | --- |
| Final runtime lacks secret file | PASS | PASS | **Does not distinguish** the two designs |
| Image config `Env` lacks marker | May PASS | PASS | ARG does not necessarily appear in Env |
| Image history lacks marker | May FAIL | Expected PASS | Depends on builder/history |
| Raw `docker save` archive scan | **FOUND** | **NOT FOUND** | Bad's older layer still contains the marker |
| Extracted archive scan | **FOUND** | **NOT FOUND** | Additional evidence at file/layer level |
| Secret mount in RUN | No | Yes, required | Good supplies the secret temporarily |
| Real credentials used | No | No | Both use only a fake marker |

## 23. Lab Cleanup: Verify Ownership Before Deletion

Since both images were created purely for learning, clean up the exact tags after recording results. **Never delete someone else's images, shared caches, or the Alpine base image.**

### Check labels on both images

```bash
docker image inspect local/secret-audit-005:bad \
  --format '{{index .Config.Labels "training.scope"}}'

docker image inspect local/secret-audit-005:good \
  --format '{{index .Config.Labels "training.scope"}}'
```

Both must output:

```text
build-secret-audit-005
```

If either output differs, do not run cleanup. Only when these are tags you just created in the sandbox and no containers depend on them:

```bash
docker image rm \
  local/secret-audit-005:bad \
  local/secret-audit-005:good
```

Do not add `--force` to forcibly remove an image in use. Never run `docker builder prune`, `docker image prune -a`, or `docker system prune`, as they can impact other builds/projects.

### Files in the lab directory

`lab-fake-token.txt`, `bad-image.tar`, `good-image.tar`, and `bad-extracted`/`good-extracted` are **lab** evidence containing no real credentials. You may keep them for submission or remove them after verifying `pwd` points to your dedicated lab directory.

For individual files, remove only exact names created by the lab:

```bash
pwd
ls -ld ./lab-fake-token.txt ./bad-image.tar ./good-image.tar
```

If deleting extracted directories, **verify exact names/paths and run only inside the sandbox**. Never run `rm -rf .`, and never wipe a whole workspace or non-lab files.

### Do not confuse cleanup with remediating a real leak

Deleting the local `bad` image **does not revoke** a secret if it was exposed in a registry, shared cache, or logs. In a real incident, rotate the credential and handle copies according to incident procedures.

## 24. Does a Single `RUN` Make a Secret Safe?

Sometimes a `RUN` creates a token file and deletes it inside the **same** `RUN`, causing the final layer diff to omit that path under normal build behavior. Yet this is still not a recommended safeguard:

```dockerfile
# NOT recommended for real secrets:
ARG TOKEN
RUN printf '%s' "$TOKEN" > /tmp/token && \
    do-something-with-token && \
    rm -f /tmp/token
```

Why?

- The value still arrives via `ARG`, which can be captured in build metadata/history/provenance/cache or logs.
- Intermediate commands can copy or log the secret elsewhere.
- The build step could fail before cleanup runs.
- Temporary files/cache/backing builder may retain sensitive data during execution.
- The build environment/CI operator or third-party scripts could read the secret while it exists.

**Safer approach:** supply via `--secret`; keep the secret solely in a temporary mount during that exact `RUN`; ensure consuming tools only read and never store the value. Then verify the image and remaining metadata/cache/log paths.

This illustrates the trade-off; do not run `do-something-with-token`, as it is pseudocode.

## 25. Package Registry Example: Keep `.npmrc` and Logs Out of the Runtime Stage

Common problem: a Node app needs `npm ci` to fetch private packages using a CI-provided token. Good design uses a BuildKit secret mount for auth config and multi-stage builds to control output.

Guiding example:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS deps
WORKDIR /work

COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci --omit=dev --no-audit

FROM node:22-alpine AS runtime
WORKDIR /app

COPY --from=deps /work/node_modules ./node_modules
COPY package.json ./
COPY src ./src

USER node
CMD ["node", "src/server.js"]
```

**This is a teaching template, not a complete production image.** Verify architecture, base image provenance/digest, user/file permissions, app entrypoint, and whether dependencies are truly needed at runtime.

### Places to check after `npm ci`

- Does `node_modules` contain generated files with tokens, private endpoints, or auth headers?
- Does the lockfile contain literal private URLs/tokens?
- Do `postinstall` scripts print environment variables/credentials?
- Do `/root/.npm/_logs` or npm caches carry sensitive data?
- Does `COPY --from=deps` accidentally pull `/root` or `/work` containing secrets?
- Do build logs with `--progress=plain` expose sensitive debug commands/output?
- Is the builder stage/cache exported/shared to overly broad audiences?

In this template, `COPY --from=deps /work/node_modules` selects only dependencies and does not copy `/root/.npmrc`. Even so, **`node_modules` is not clean by default**. If a package contains an untrusted script, the secret could be written into `node_modules` or exfiltrated over the network.

### How build context and secret mounts work together

- `.dockerignore` excludes local `.npmrc` from context.
- `--secret id=npmrc,src=/secure/path/npmrc` provides the auth file from CI.
- `RUN --mount=type=secret,id=npmrc,target=/root/.npmrc` lets npm authenticate during dependency install.
- Multi-stage copies runtime output via an allowlist.
- Image scanning/policy inspects final layers/metadata/attestations, not merely `test ! -e /root/.npmrc`.

## 26. A Good CI Gate Prevents Upfront and Verifies Afterward

Architectural pattern:

```mermaid
flowchart TD
  S["Source + Dockerfile/lockfiles"] --> P["Static checks: no secret in ARG/ENV/COPY"]
  P --> B["BuildKit build; job-scoped secrets"]
  B --> I["Candidate OCI image/index + metadata"]
  I --> L["Inspect config/history and all relevant layers"]
  B --> M["Review build logs/cache/exported artifacts"]
  I --> A["Review provenance/SBOM/attestations"]
  L --> D{"Leak or policy violation detected?"}
  M --> D
  A --> D
  D -->|"Yes"| X["FAIL: stop promotion, investigate, rotate if real"]
  D -->|"No"| V["Verify signature/identity/test results"]
  V --> R["Promote same digest, record evidence"]
```

### Preventive (pre-build) checks

1. Block or warn on patterns like `ARG PASSWORD`, `ENV TOKEN`, `COPY .env`, `RUN echo "$TOKEN"`.
2. Enable pipeline-compatible Dockerfile build checks/linting.
3. Minimize build context and audit `.dockerignore`; reject private keys in the repository.
4. Separate privileged/secret-bearing builds from jobs executing untrusted PR code.
5. Use BuildKit `required=true`, clear secret IDs, and least-privilege scopes.
6. Pin dependencies, base images, and CI tooling per supply-chain policy.

### Post-build checks

1. Capture the **actual image digest** from build/push or the matching local digest to bind evidence.
2. Scan the final container filesystem, image config, and history.
3. Scan layers/OCI blobs after proper decompression, including per-platform variants.
4. Check metadata/provenance/attestations and exported artifacts.
5. Audit logs/caches via ACL-restricted sources; avoid copying credentials into tickets.
6. Run functional tests against the produced artifact.
7. Promote only **the exact passing digest**; never rebuild with a new tag in the deploy job.

### Gate example using only the lab's fake sentinel

```bash
set -eu
LAB_MARKER='LAB_FAKE_BUILD_SECRET_NOT_A_CREDENTIAL_M4R53'

if LC_ALL=C grep -aFq "$LAB_MARKER" ./good-image.tar; then
  echo 'FAIL: fake sentinel found in candidate archive'
  exit 1
fi

echo 'PASS: fake sentinel not found as literal bytes in test archive'
```

This is an **illustrative test**, not a full production gate. A real gate must detect secret types using appropriate tools/policies **without passing real secrets to `grep`, process argv, or logs**. If real credential exposure is suspected, prioritize **revoking/rotating the secret and investigating within a protected scope**.

## 27. How Far Does a Scanner `PASS` Result Go?

| Case | What a literal scan can tell | What it does NOT prove |
| --- | --- | --- |
| ASCII marker in raw uncompressed layer | Can find exact bytes | Does not detect transformed values |
| Base64-encoded secret | Original literal may not appear | No secret in the image |
| Token embedded in binary/compiled constants | Requires binary/strings/format-aware scanning | Cannot be guaranteed by tar grep alone |
| Code dynamically fetched at container runtime | Image scan may be completely clean | Runtime never downloads/writes secrets |
| Secret in exported build cache | Final image scan may pass | Cache/trusted builder contains no secrets |
| Provenance mode max logging build args | Layer scan may pass | Attestations hold no sensitive data |
| Multi-platform image | Local single-platform scan may pass | Remaining platforms also pass |
| Secret inside CI logs | Image scan may pass | Secret was never exposed |
| Compressed archive | Raw grep may miss original bytes | No bytes after decompression |
| File deleted in later layer | Final filesystem scan may pass | Older layers do not retain data |

### Confidence statements to record in reports

- **Artifact scope:** repository, digest/index digest, platforms, image exporter.
- **Content scope:** final rootfs, config/history, all layers, OCI referrers, which caches/logs.
- **Detector type:** literal sentinel, secret-pattern scanner, entropy, allow/deny rules, manual review.
- **Limitations:** encoded/compressed/compiled values, skipped paths, denied permissions, unknown old builds.
- **Evidence:** tool/version, timestamp, CI run ID, and result; never store real plaintext credentials in reports.
- **Decision:** pass/block, owner/approver, and release conditions.

A well-formed statement: **"In artifact digest X, platform Y, detectors A/B found no secrets under rules P; unscanned sources are explicitly listed."** Avoid declaring "proven to contain zero secrets" without tight scoping.

## 28. Build Cache: A Frequently Overlooked Place

BuildKit can retain intermediate build results and cache mounts to accelerate builds. Areas to distinguish:

- **Final image layers** that are loaded/pushed.
- **Intermediate stage layers** not exported to the final image yet retained in builder cache.
- **Exported cache** via `--cache-to`, potentially stored locally, in a remote registry, or in object storage per driver.
- **Cache mounts** like `RUN --mount=type=cache,target=/root/.cache` persisting across builds per cache semantics.
- **CI workspace artifacts/logs** storing outputs of build steps, distinct from Docker cache.

### Risks with secret mounts and cache

BuildKit secret mounts **do not automatically save secret contents as a layer**. However, if a package installation command writes an auth token into a cache mount, generated file, or build output, data can linger inside an exportable cache or layer.

Dangerous conceptual example:

```dockerfile
# BUG: reads and copies secret from mount into filesystem layer.
RUN --mount=type=secret,id=token \
    cp /run/secrets/token /tmp/token-copied
```

Never do this with real secrets. Even though the secret delivery mechanism was right, **the consumer copied it into the output**.

### Do not blindly prune cache when an incident is detected

- When suspecting a leak, identify builder IDs, cache exporters, registry mirrors, and identities with access.
- Containment/rotation must occur before assuming `docker builder prune` eliminated all risk.
- Cache may live on a remote builder/registry outside the daemon running the CLI.
- Pruning shared caches can disrupt builds or destroy forensic evidence; coordinate with owners and a change plan.
- Check whether the release was already signed/attested/pushed before clearing cache.

### Secret contents and build cache keys

Secret mount values **are not normally used as cache key inputs**. Consequently, rotating a secret in CI does not automatically force BuildKit to rerun `RUN` if other inputs remain unchanged.

This can be desirable when a token merely authenticates to fetch **the same pinned dependency version**. If output depends on the secret or its permission scope, design a **non-sensitive input** to control cache invalidation (e.g., dependency revision or release version) instead of placing sensitive tokens/fingerprints into `ARG`.

## 29. Provenance, SBOM, and Image Metadata: Check Beyond Layers

Buildx can generate provenance and SBOM attestations. In particular, when secrets are mistakenly passed via build args, verbose provenance modes can disclose **build argument values**.

Example build producing metadata output:

```bash
# Illustrative: use a valid registry/builder and only when authorized to publish.
docker buildx build \
  --provenance=mode=min \
  --sbom=true \
  --metadata-file build-metadata.json \
  --tag registry.example.org/team/app:release-id \
  --push \
  .
```

This is a **syntax example**, not a lab command to run against a real registry. In production builds, ensure Buildx/OCI registry stores attestations/referrers properly; `--load` into older image stores may drop attestations.

### Distinguishing metadata artifacts

| Object | What to check | What to avoid |
| --- | --- | --- |
| Image `Config.Env` | `docker image inspect` | ENV containing credentials |
| Build history | `docker history --no-trunc` | Tokens via ARG/expanded commands |
| Buildx metadata JSON | Review fields, scope, and storage ACLs | Uploading sensitive metadata publicly |
| SLSA provenance/attestation | Subject digest, builder, materials, build args mode | Using `mode=max` after passing secrets via ARG |
| SBOM | Components/dependencies of exact digest | Mixing up another release's SBOM or logs holding secrets |
| OCI index/referrers | Per-platform manifests + attached artifacts | Scanning one platform and assuming all are clean |
| Registry logs/audit | Who pulled/pushed/deleted and when | Logging credentials, improper retention |

**Do not blame "provenance leaking secrets" on provenance alone**: the risk starts when secrets pass through a non-secret build channel like `ARG`. BuildKit secret/SSH mounts and proper CI scoping are preventive controls; inspecting attestations is a detective control.

## 30. Multi-Stage, Multi-Platform, and Registries: Verify What Will Actually Ship

A final image built on an `linux/amd64` laptop can differ completely from the `linux/arm64` variant in a multi-platform release:

```text
registry.example.org/team/app@sha256:INDEX
    |
    +--> linux/amd64 manifest -> amd64 config + layers
    |
    +--> linux/arm64 manifest -> arm64 config + layers
    |
    +--> provenance / SBOM / signatures / other OCI referrers
```

Checking only a local amd64 image is **not enough** to prove arm64 layers contain no secrets. Track the release **OCI index digest** and every per-platform variant actually deployed.

A read-only command, with registry access:

```bash
docker buildx imagetools inspect \
  registry.example.org/team/app@sha256:<VERIFIED_INDEX_DIGEST>
```

This is a placeholder. In real workflows, use the complete release digest and appropriate tools to export/scan manifests, layers, and attestations per platform.

### Common conclusion errors

- `docker image inspect .Id` is a local image config digest, **not necessarily** a registry manifest/index digest.
- A current tag can move to a new digest; never use `latest` to prove what production ran earlier.
- `docker save` on a local image may omit multi-platform variants or registry referrers pushed by CI.
- `--cache-to` exports can carry intermediate content absent from the final image.
- Deleting a local tag does not delete already-published registry/mirror/backup artifacts.

**When verifying real releases, record exact digest/index, platform, registry, build run, and timestamp.** If any source is missing, state the uncertainty rather than declaring "completely clean."

## 31. When a Real Secret Appears in an Image: Incident-Response Runbook

Suppose a pushed image contains **a real credential**. Do not merely fix the Dockerfile and push a new tag and call it done: the credential may already have been pulled and cached by users or mirrors.

### 31.1. Prioritized containment and revocation

1. **Trigger the security incident process** and classify the secret: access token, deploy key, registry password, API key, or certificate.
2. **Revoke/rotate the credential at the source** as soon as safely possible. If the credential is being actively abused, prioritize containment.
3. Determine scope: credential permissions, exposure window, pipeline runs, image digests, tags, registries/mirrors, pullers, and cache exporters.
4. Preserve **minimal evidence in an access-restricted store**: build/deploy IDs, digests, log windows, audit events, detector findings. Never paste credentials into incident chat.
5. Block further promotion/deployment of affected digests; evaluate running containers and schedule rollouts of clean images.
6. Rebuild the artifact **without the secret** using BuildKit secret mounts or another approved flow; scan/verify before pushing/deploying.
7. Handle registry cleanup/retention/backups with owners and legal holds; do not delete evidence needed for investigation.
8. Monitor for unauthorized credential usage, rotate downstream credentials, and update preventive policies.
9. Document root cause, regression tests, and ownership.

### 31.2. Why deleting the tag or local image is not enough

- The registry may still retain the manifest by digest.
- Mirrors/caches/CI runners and developer machines may still hold the image.
- The credential may have been captured in build logs/provenance outside the image store.
- Someone may already have pulled/downloaded the archive before the tag was deleted.
- The same credential might still be used across other systems.

**Rotating or revoking the credential is what stops misuse of an exposed secret.** Deleting artifacts only limits further distribution and is subject to storage/retention policies.

### 31.3. Distinguishing confirmation levels

| Scenario | Conclusion | Action |
| --- | --- | --- |
| Secret scanner flags pattern without proof of a real token | Suspicious finding | Isolate, inspect in a secure environment, check false positive |
| Fake marker in lab bad archive | Dummy data baked into a layer | Study the mechanism; no credential rotation needed |
| Real credential found in image layer/config | Confirmed artifact exposure | Revoke/rotate, contain, audit pulls/deploys |
| Real credential found only in CI logs | Leak outside image | Revoke/rotate and remediate CI log retention/ACLs |
| Image scan negative yet pipeline uses `ARG TOKEN` | Exposure not ruled out | Check history/provenance/cache/logs; fix build method |
| Secret mount used properly yet tool `echo`d token | Confirmed log exposure | Revoke/rotate and fix consumer/logger |

Never turn "current token not found in the new image" into "the old token was never exposed."

## 32. Diagnostic Table for Common Symptoms

| Symptom | Hypothesis to check | Evidence / resolution |
| --- | --- | --- |
| Final image lacks secret file yet scanner still flags it | Secret in earlier layer | `docker save`, scan each layer, fix Dockerfile |
| `docker history` shows token | `ARG`/command/metadata leak | Stop passing secret via `ARG`, switch to mount, rebuild |
| `docker image inspect .Config.Env` shows token | `ENV` was used | Remove ENV secret, rebuild, rotate if real |
| Raw tar `grep` negative yet OCI scanner flags it | Compressed/encoded layer or another referrer | Scan properly decompressed blobs and metadata |
| Final image clean yet exported cache holds token | Intermediate stage or cache mount wrote secret | Audit builders/cache exporters and consumers |
| Secret mount build fails `not found` | Wrong `id`/`src`/env or secret not supplied | Match `--secret` to `RUN id`, `required=true` |
| Secret mount file exists yet tool cannot read it | Wrong target/uid/gid/mode | Check user/tool config, least-privilege permissions |
| Build passes yet private dependency returns 401 | Wrong credential scope/registry URL/cache config | Inspect redacted auth policies/logs and mount source |
| CI pipeline logs print `.npmrc` | Debug logging or package manager dumps auth | Disable debug, audit cache/logs, rotate if real |
| New image tag clean yet old registry digest still has secret | Old artifact still stored/pulled | Rotate, registry inventory, policy-based cleanup |
| Multi-platform registry image scanned only on amd64 | arm64 not checked | Scan all variants under the index digest |
| Buildx provenance `mode=max` shows build args | Sensitive data passed via args | Use secret mounts; inspect attestations and CI policy |
| Secret rotated yet build reuses stale cache | Secret content does not invalidate cache key | Pin dependency version, cache strategy, verify outputs |
| Scanner says "clean" yet binary holds encoded token | Detector doesn't recognize encoding/format | Audit code generators and run binary scanning |
| `docker save` lacks pushed attestations | Store/exporter doesn't include OCI referrers | Scan registry referrers/metadata separately |
| Docker Desktop lab differs from Linux CI | Different builder/OS/platform/exporter | Record builder version/platform and verify CI artifacts |
| Developer puts token in `LABEL` to debug | Metadata leaks it | Store only secret reference/version, never values |
| Real leak ongoing; operator about to run `docker system prune -a` | Blind deletion without revoking credential | Revoke/rotate first, preserve evidence, approved cleanup |

## 33. Pre-Push/Publish Image Verification Checklist

### 33.1. Dockerfile and build context

- [ ] No literal secrets in Dockerfile, `ARG`, `ENV`, `LABEL`, `CMD`/`ENTRYPOINT`.
- [ ] No secrets passed via `--build-arg` or shell command-line literals.
- [ ] Minimal build context; `.dockerignore` excludes sensitive files and unneeded folders.
- [ ] Never `COPY` `.env`, `.npmrc`, private keys, AWS credentials, or secrets directories.
- [ ] Secrets come from CI-managed sources and are passed via BuildKit `--secret`/`--ssh`.
- [ ] `RUN --mount=type=secret` specifies clear `id` and `required=true` when mandatory.
- [ ] Consuming tools never print, copy, or store tokens in files/caches/logs.
- [ ] Multi-stage copies only allowed outputs; build outputs are inspected.
- [ ] Base/dependencies pinned per policy; build scripts and package hooks vetted.
- [ ] Builder/CI runner/trust boundaries verified; untrusted jobs lack sensitive credentials.

### 33.2. Image and metadata

- [ ] Identified final image ref/image ID/registry digest/platform.
- [ ] Verified final runtime carries no secret files or credentials in app config.
- [ ] Checked image config: Env, Cmd, Entrypoint, Labels, exposed metadata.
- [ ] Checked build history; never publish history/logs containing real data.
- [ ] Scanned **all layers** using formats/compression/OCI exporters properly.
- [ ] Recorded detector results and limitations without overclaiming from PASS.
- [ ] Multi-platform releases verified on every deployable platform.
- [ ] Provenance/attestations/SBOM reviewed for the exact subject digest.
- [ ] Cache exporters/intermediate stages and CI artifacts controlled.
- [ ] Registry pull/push identities and retention restricted by policy.

### 33.3. Pipeline and evidence

- [ ] CI build never enables `set -x`/secret debugging during credential-bearing steps.
- [ ] Scanning/linting runs before push and before deployment promotion.
- [ ] Leak detection makes the pipeline **fail closed** (no silent gate bypasses).
- [ ] Revoke/rotate and security incident escalation procedures exist.
- [ ] No plaintext credentials or sensitive fingerprints stored in reports.
- [ ] Evidence logs commit, CI run, builder version, image digest/platform, tool/policy version.
- [ ] Runtime deployment uses **verified artifacts** via immutable digest.
- [ ] CI logs/evidence enforce ACLs, redaction, and retention.
- [ ] Tested with a fake lab marker to confirm the gate truly catches leaks in earlier layers.
- [ ] Reviewers acknowledge **unscanned** sources and residual risk.

### 33.4. Minimum deliverables for this lab

| Item to submit | Evidence without real secrets |
| --- | --- |
| Context/Buildx version | Context name, builder driver/version, platform |
| Bad final rootfs | Line `final_filesystem_does_not_have_token_file` |
| Bad archive | `BAD_IMAGE: marker FOUND...`, without printing the marker |
| Good runtime | Line `secret_mount_was_available_without_copying_value` |
| Good raw/extracted archive | `PASS` result against fake sentinel |
| Image labels | `training.scope=build-secret-audit-005` on both |
| Check limitations | Literal scan does not replace regex/entropy/metadata/log reviews |
| Key takeaway | Deleting in a later layer differs completely from never creating a secret layer |

## 34. Self-Check Questions and Exercises

**Exercise 1 — Image model.** A Dockerfile runs `RUN echo "$TOKEN" > /tmp/token` followed by `RUN rm /tmp/token`. Why doesn't the container runtime see the file while `docker save` can still contain the token?

**Exercise 2 — ARG vs ENV.** Why isn't `ARG TOKEN` safe in the sense of "guaranteed not to leak" even though ARG does not automatically appear in `Config.Env`?

**Exercise 3 — BuildKit secret.** How do `--secret id=api_key,src=...` on the CLI and `RUN --mount=type=secret,id=api_key,required=true` in the Dockerfile differ in role?

**Exercise 4 — `required=true`.** If someone forgets to pass the secret to the builder, should the build fail or fall back to downloading dependencies from an unprotected URL? Why?

**Exercise 5 — File sharing.** A developer has `.npmrc` containing a token in the build context while the Dockerfile uses `COPY . .`. Name at least three required changes.

**Exercise 6 — Secret mounts can still leak.** Does `RUN --mount=type=secret,id=token cp /run/secrets/token /tmp/token` bake the secret into the image? Why?

**Exercise 7 — Multi-stage.** If a secret existed only in the builder stage and the final stage did not copy it, can you conclude the intermediate cache is completely clean?

**Exercise 8 — History.** `docker history --no-trunc` shows no token. Why must you still scan filesystem layers?

**Exercise 9 — ENV.** An image has `ENV API_KEY=abc`; does `RUN unset API_KEY` in a later layer remove that value from `Config.Env`?

**Exercise 10 — CI logs.** The final image scan PASSES, yet a package manager printed the bearer token to CI logs. Is this a security incident, and what is the priority action?

**Exercise 11 — Sentinel.** In the lab, the marker was found in the bad archive even though the final file was deleted. What is the strongest supported conclusion?

**Exercise 12 — Scanner limits.** Raw tar scanning misses the marker because the build encoded the token in Base64 before writing it to a file. Why is the negative result false assurance?

**Exercise 13 — Build cache.** Why doesn't running `docker builder prune` on a laptop guarantee that remote registry caches and mirrored images no longer contain the secret?

**Exercise 14 — Provenance.** What can Buildx `--provenance=mode=max` expose if the pipeline passed a token via `--build-arg`? How do you avoid this?

**Exercise 15 — npm.** After mounting `.npmrc` with BuildKit, what files/logs outside the secret mount still need checking?

**Exercise 16 — SSH.** What is the difference between keeping private SSH keys out of the image versus keeping private source repository contents out of the image?

**Exercise 17 — Context.** What does `.dockerignore` help with, and what measures can it not replace?

**Exercise 18 — Registry.** A bad image was pushed with tag `latest`. An engineer deletes the tag and builds a new image. Why must the secret still be rotated?

**Exercise 19 — Multi-platform.** Local amd64 image scan is clean. What extra steps are needed before declaring a multi-platform OCI index clean within scope?

**Exercise 20 — Reporting.** Write an accurate post-`good`-lab verification conclusion without overclaiming.

**Exercise 21 — Trust boundary.** Does a BuildKit secret mount stop a malicious npm `postinstall` script from reading the token and sending it over the Internet? What controls must be added?

**Exercise 22 — Root cause.** Why does leak remediation require combining Dockerfile fixes, rotation, registry inventory, cache/log cleanup, and CI policies?

### Guided answers

1. `RUN rm` creates a whiteout/deletion marker in a later layer without erasing bytes in the earlier layer. The merged final filesystem does not reflect all underlying layers.
2. ARG can appear in history/provenance/build args/logs or be written into a layer by `RUN`. ENV persists in image config; neither is meant for secrets.
3. CLI provides the data source by secret ID; the Dockerfile specifies which RUN step mounts it, its target path, and whether it is required.
4. Fail closed: avoid building an invalid artifact or falling back to insecure authentication.
5. Exclude `.npmrc` from context/`COPY` via `.dockerignore`, use a BuildKit secret mount with the right target, audit npm logs/caches/generated artifacts, and avoid broad `COPY . .`.
6. Yes: the consumer explicitly copied the secret mount into filesystem output; BuildKit does not block that behavior.
7. No. Intermediate stages/caches/logs and exported build artifacts must still be inspected and access-controlled.
8. History is command metadata and does not scan bytes inside layer tars; you must export/scan layers.
9. No. `unset` affects only that RUN step's runtime shell; it does not alter declared image config ENV.
10. Yes, it is likely credential exposure. Revoke/rotate the token, restrict log access, determine scope, and fix logging.
11. The image contained the fake literal marker in an immutable content layer even though the file was absent at runtime. No real credentials are needed to prove this.
12. Literal detectors match only original bytes; encoded/compressed/compiled forms need appropriate decoders/detectors.
13. Caches/exporters/registries/mirrors/CI runners have independent lifecycles; local pruning neither recalls distributed artifacts nor revokes credentials.
14. Detailed provenance can disclose build argument values. Never use ARG for secrets; use secret/SSH mounts and review attestation modes.
15. `node_modules`/generated files, npm cache/`_logs`, stdout/stderr, postinstall scripts, lockfiles, builder cache, and CI artifact uploads.
16. SSH agent mounts do not copy keys by default, yet cloned source and output files can enter layers if a build stage exports/copies them.
17. Limits files sent in context; does not protect secrets passed via ARG/ENV, remove leaks from old images, or stop build scripts from logging/copying tokens.
18. Old digests/mirrors/CI/backups/pullers may already have saved the image and token; deleting the tag does not invalidate the exposed token.
19. Collect index digest and per-platform digests, export and scan every variant/layer, inspect registry attestations/referrers, CI logs, and scoped caches.
20. "For fake marker X, a BuildKit secret mount was provided in RUN; final runtime, config/history, and raw/extracted local image archives were checked with no literal string found; encoded/cache/log/provenance paths require separate verification in production."
21. No. Executing scripts can read the mount and exfiltrate it. Review/pin dependencies, restrict egress, use trusted builders, CI isolation, and auditing.
22. Fixing build design prevents recurrence, rotation blocks use of the exposed credential, inventory/cleanup limits spread, and CI gates catch issues early. No single step replaces the others.

## 35. References

- [Docker Docs – Build secrets](https://docs.docker.com/build/building/secrets/): secret mounts, environment/file sources, and SSH mounts.
- [Dockerfile reference – RUN --mount=type=secret](https://docs.docker.com/reference/dockerfile/#run---mounttypesecret): `id`, `target`, `required`, and `uid/gid/mode` syntax.
- [Docker Docs – Build variables](https://docs.docker.com/build/building/variables/): ARG, ENV, scope, and warnings against using them for secrets.
- [Docker Docs – Build checks](https://docs.docker.com/build/checks/): static Dockerfile checks, including sensitive patterns.
- [Docker Docs – SecretsUsedInArgOrEnv check](https://docs.docker.com/reference/build-checks/secrets-used-in-arg-or-env/): why ARG/ENV must not pass secrets.
- [Docker Docs – Build context](https://docs.docker.com/build/concepts/context/): build context sources and Dockerfiles from stdin.
- [Docker Docs – Dockerignore](https://docs.docker.com/build/building/context/#dockerignore-files): keeping sensitive files out of context.
- [Docker Docs – Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): carrying only needed runtime artifacts into the final stage.
- [Docker Docs – Cache](https://docs.docker.com/build/cache/): layer cache and cache mounts.
- [Docker Docs – Cache invalidation](https://docs.docker.com/build/cache/invalidation/): secret values do not directly participate in cache invalidation.
- [Docker CLI – docker buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): `--secret`, `--load`, metadata, and exporters.
- [Docker CLI – docker image save](https://docs.docker.com/reference/cli/docker/image/save/): saving image archives and layers.
- [Docker CLI – docker image history](https://docs.docker.com/reference/cli/docker/image/history/): inspecting build steps and history metadata.
- [Docker CLI – docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): image configuration.
- [Docker Docs – Build attestations](https://docs.docker.com/build/metadata/attestations/): provenance and SBOM attached to images.
- [Docker Docs – SLSA provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/): provenance levels and build argument disclosure.
- [Docker CLI – docker buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): inspecting image manifests/indexes by digest.
- [OCI Image Format Specification](https://github.com/opencontainers/image-spec): image config, manifest, and layer formats.
- [Docker Docs – Docker Scout](https://docs.docker.com/scout/): scanning images and supply-chain insights.

## Conclusion

**To verify build secrets do not reside in an image, never look only at the final filesystem.** A Docker image can retain credentials inside immutable layers even when the file was deleted in a later layer; additionally, inspect image config, history, registry manifests, attestations, exported caches, build logs, and artifacts produced during the build workflow.

The right approach starts with **never putting secrets into layers at all**: use BuildKit `RUN --mount=type=secret` or `--mount=type=ssh` for steps that genuinely require access, configure `required=true`, narrow the build context with `.dockerignore`, keep the runtime stage minimal, and verify consuming commands do not copy/print/log secrets. BuildKit solves how secrets are **provisioned**, not auditing the behavior of every script running inside the builder.

The contrast lab with a **fake marker** demonstrates clearly: the `bad` image has a "clean" final filesystem while its layer archive holds the marker, whereas the `good` image using a secret mount leaves no literal marker across the scanned sources. These results provide evidence over **the inspected scope**, not absolute safety across all encodings or platforms.

Before publishing a real image, bind verification results to **the exact digest, platform, builder, and CI run**, protect reports with ACLs, enforce leak-blocking policies, audit provenance/caches/logs, and promote only passing artifacts. If a **real credential** ever entered an image, prioritize **revoking/rotating and scoping exposure**; deleting tags or rebuilding a new image cannot recall already-distributed copies of the secret.
