# Avoiding Secrets in `ARG`, Image Layers, and Build Context

> **Chapter:** Image Builds  
> **Module:** DEVOPS_DOCKER_COMPOSE — declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks; build reproducible development and integration testing stacks.

When an application must pull libraries from a private registry, access a private Git repository, or use internal certificates during build, teams often need to supply credentials to the image build process. Simple shortcuts like putting tokens in `ARG`, writing passwords into `ENV`, or running `COPY . .` on the entire project directory can embed secrets into **metadata, image history, layers, build caches, images pushed to registries, or remote build services**. Removing the file later via `RUN rm` does not reliably purge data already written to an earlier layer.

This lesson examines the boundaries between the **build context**, **build steps**, and the **final image**, how Docker Compose forwards build secrets to BuildKit, and a hands-on lab proving a secret is present only inside a single `RUN` step. This material is especially useful when building API, worker, and test-runner images within the same Compose stack, where both build and runtime may require sensitive data at **different times**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify leak paths when using `ARG`, `ENV`, `COPY`, `ADD`, `RUN`, logs, and caches.
2. Distinguish Dockerfile/image layers from the build context and explain why `.gitignore` does not protect the build context.
3. Write `.dockerignore` scoped properly to the build context to prevent sensitive files from reaching the builder.
4. Use **BuildKit secret mounts** via `build.secrets` in Docker Compose instead of build arguments containing tokens.
5. Distinguish **build-time** secrets from **container runtime** secrets, and know when to use SSH mounts instead of secret files.
6. Inspect configurations and built images, understand inspection limitations, and respond appropriately if a secret has already leaked.

**Prerequisites before practicing:** A working Docker Engine or Docker Desktop installation, Docker Compose V2, and a terminal. Verify:

```bash
docker compose version
docker version
docker buildx version
```

`docker version` should display both Client and Server. Build secrets rely on **BuildKit** features; modern Docker installations generally bundle BuildKit/Buildx. If your environment uses an older builder or custom CI policies, verify compatibility before running the examples.

## 2. Tracing Data Paths During a Build

```text
Developer machine / CI runner
   |
   +-- Build context directory (.)
   |     +-- Source code, Dockerfile, package metadata
   |     +-- Risks: .env, private keys, token files, .git/...
   |     +-- .dockerignore filters out paths that shouldn't be sent
   |
   +-- Build arguments (ARG)
   |     +-- Appropriate: non-sensitive VERSION, TARGET_ENV
   |     +-- Risks: tokens appearing in history/provenance/build logs
   |
   +-- BuildKit secrets / SSH agent forwarding
         +-- Scoped specifically to the RUN step that needs them
         +-- Do not automatically become image layers or ENV
                  |
                  v
            Builder (local or remote)
                  |
                  +-- FROM, COPY, RUN steps create layers/cache
                  |
                  v
            Final image -> Registry -> Container runtime
                  |
                  +-- If a secret leaked into layers/metadata:
                      anyone receiving the image can extract it
```

| Concept | Nature | Associated Risk |
|---|---|---|
| **Build context** | Set of files available to the builder during `docker build` or Compose `build.context` | Sensitive files sent to the builder; risk of being `COPY`ed into layers |
| **`ARG`** | Build-time parameter; unlike runtime environment | Sensitive values can leak via metadata/history/provenance, logs, or `RUN` usage |
| **`ENV`** | Environment variable stored in image configuration | Value persists in the image and derived containers; easily inspected |
| **Image layer** | Filesystem diff stored as part of the image/cache | Deleting a file in a later layer does not erase its copy in an earlier layer |
| **Build cache** | Intermediate results reused to speed up builds | Layers holding secrets can persist in cache or get exported/shared elsewhere |
| **BuildKit secret mount** | Secret file/variable mounted temporarily for a single `RUN` instruction | Safer provided the command does not copy or print the secret into the image or logs |
| **Runtime secret** | Sensitive data received by a service when its container runs | Uses a separate mechanism from build secrets; does not solve pull/build auth |

**Principle:** Secrets needed for the **build** should exist only in the build step that genuinely requires them. Secrets needed for **runtime** should be supplied only when the container runs, with least privilege. Non-sensitive config values like `APP_VERSION` do not need secret mounts.

## 3. Why `ARG` and `ENV` Are Unsuitable for Secrets

### 3.1. Unsafe Pattern: Putting Tokens in `ARG`

**Do not apply this pattern with real tokens:**

```dockerfile
FROM alpine:3.20
ARG PRIVATE_REPO_TOKEN
RUN echo "Token in build: $PRIVATE_REPO_TOKEN" > /tmp/build-note
```

And in Compose:

```yaml
services:
  app:
    build:
      context: .
      args:
        PRIVATE_REPO_TOKEN: "DO-NOT-USE-REAL-TOKEN"
```

This anti-pattern demonstrates why it must be avoided:

- `ARG` provides no security boundary. Build arguments can appear in build history, metadata/provenance, logs, or operational tooling depending on usage and builder configuration.
- `PRIVATE_REPO_TOKEN` in `compose.yaml` can be committed to Git, copied into CI logs, or exposed when inspecting configuration.
- The `RUN` command wrote the secret to a file in the image filesystem; the image/layer holds that copy even though the secret is no longer an environment variable.
- Renaming `PRIVATE_REPO_TOKEN` to an obscure key does not eliminate the risk.

Never use `--build-arg TOKEN=...`, `build.args`, or Dockerfile `ARG` as a credential transport channel. `ARG` belongs to **non-sensitive** parameters such as application version, build optimization flags, package labels, or architecture selectors.

### 3.2. `ENV` Persists Values in Image Configuration

**Unsafe example:**

```dockerfile
FROM alpine:3.20
ENV API_TOKEN="DO-NOT-USE-REAL-TOKEN"
```

`ENV` writes the value into the image config. Containers started from that image inherit it by default, and anyone authorized to pull the image can inspect its metadata. Running `RUN unset API_TOKEN` in a later build step **does not erase** the `ENV` value from the image. Fix the build design rather than trying to hide values inside the Dockerfile.

For non-sensitive runtime defaults, `ENV` may be suitable. For tokens, private keys, DB passwords, or signing keys, use an appropriate **runtime** secret mechanism instead of baking them into the image.

### 3.3. Embedding Tokens in URLs, Shell Commands, or Logs Is Also Risky

Another mistake is writing commands like:

```dockerfile
# ANTI-PATTERN example: never replace the placeholder with a real token.
RUN git clone https://user:DO-NOT-USE-REAL-TOKEN@example.invalid/private/repo.git
```

Sensitive values can end up in the Dockerfile, command history, log lines, tool-printed URLs, or saved Git config files. Quoting strings, assigning shell variables, or adding `set +x` only reduces some logging surfaces; it **does not make passing credentials via ARG/URL safe**.

Better approach: supply credentials via BuildKit secret mounts/SSH mounts and configure tools to read credentials from files/agents per official documentation. Never print secrets, never enable `set -x` shell tracing around authentication, and never write tokens to output artifacts.

## 4. Image Layers: Deleting a File After `COPY` Does Not Fix a Leak

### 4.1. Unsafe Dockerfile

Suppose a project directory accidentally contains `private-key.pem`:

```dockerfile
FROM alpine:3.20
WORKDIR /app
COPY . .
RUN rm -f private-key.pem
CMD ["sh", "-c", "echo app ready"]
```

`COPY . .` puts `private-key.pem` into an image layer. `RUN rm` records a deletion in the **subsequent layer**, hiding the file from the final filesystem view while leaving the original copy inside the earlier layer and cache. Anyone able to inspect layers or image archives can recover that data.

**Common mistake:** Running `docker run image ls /app`, seeing no file, and concluding the image contains no secrets. Absence from the final filesystem **does not prove** earlier layers are clean.

### 4.2. Leak Sources Beyond `COPY . .`

- Directly baking files via `COPY credentials.json /app/` or `ADD backup.tar.gz /app/`.
- `RUN` commands creating `~/.npmrc`, `pip.conf`, `.netrc`, or SSH keys from secret variables and leaving the files behind.
- Package managers writing tokens into local config files or caches inside the image.
- `RUN` outputs leaving tokens in reports, artifacts, or build logs.
- Multi-stage builds with intermediate stages that handled secrets; while the final image may omit those layers, **caches and intermediate artifacts** remain exposed if shared or pushed to a registry.
- Exporting build caches to a registry or granting others access to a remote builder widens the blast radius.

When credentials are needed to fetch private dependencies, prefer temporary secret mounts scoped strictly to the download step, keeping only **credential-free outputs** in artifacts/images.

### 4.3. Multi-Stage Builds Shrink Images Without Automatically Scrubbing Secrets

Multi-stage builds help copy only necessary build outputs into the final stage:

```dockerfile
# Illustrates multi-stage structure only; contains no tokens.
FROM alpine:3.20 AS builder
WORKDIR /src
COPY . .
RUN mkdir -p /out && printf '%s\n' 'ok' > /out/result.txt

FROM alpine:3.20
COPY --from=builder /out/result.txt /app/result.txt
CMD ["cat", "/app/result.txt"]
```

However, if the `builder` stage held a private key, that secret can still reside in intermediate layers/caches or logs. And if copied into `/out`, the final stage **still leaks it**. Multi-stage builds are an artifact-control and size-optimization technique; they do not replace secret management.

## 5. Build Context: Which Files Are Sent to the Builder?

### 5.1. Context Is the Path Specified by the Build Command

In Compose:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
```

`context: .` sets the current project directory as the **build context root**. Inside the Dockerfile, `COPY . .` can copy any context file not filtered out by `.dockerignore`. If the project contains `.env`, `id_rsa`, DB dumps, or token files, those files risk being sent to the builder even when the application has no use for them.

With `docker build -f deploy/Dockerfile .`, the context is still the trailing `.`, not automatically `deploy`. With Compose, `build.context` determines the scope of files entering the build; `dockerfile` merely points to the build instructions file.

When using a **remote builder**, context data leaves the developer workstation for the build host. Excluding unneeded files from the context both speeds up transfers and minimizes exposure.

### 5.2. `.gitignore` Is Different from `.dockerignore`

| File | Purpose | Do Not Confuse |
|---|---|---|
| `.gitignore` | Tells Git to ignore untracked paths | Does not automatically stop Docker from sending files in the build context |
| `.dockerignore` | Excludes paths from the build context sent to the builder | Does not automatically stop Git from committing secrets |
| `compose.yaml` | Declares build context, Dockerfile, services, and secret sources | Should never hold real tokens in `build.args` or interpolated variables |

A file already in Git history remains exposed even if added to `.gitignore` later. Likewise, a file ignored by Git will still be picked up by `COPY . .` unless excluded from the build context via `.dockerignore`.

### 5.3. Minimal `.dockerignore` Example

Create `.dockerignore` **at the build context root**:

```dockerignore
.git
.env
.env.*
!.env.example
build-token.txt
**/*.pem
**/id_rsa
**/id_rsa.*
node_modules
coverage
*.log
```

Explanation:

- `.git`, `.env` files, tokens, keys, and logs should never reach the builder.
- `!.env.example` allows a non-sensitive template file inside the context.
- `node_modules`/`coverage` are local dev artifacts that typically shouldn't be copied if the image installs/builds dependencies itself.
- `!` creates exceptions, and **rule order** can re-include files into the context. Review `!` lines carefully so secrets are never re-included by accident.

Tailor rules to each project. Keep non-sensitive `.env.example` files as templates while keeping real `.env` files outside both Git **and** the build context. When using Dockerfile-specific ignore files per Docker's convention, ensure you edit the **right** ignore file for the active build.

**Limitations of `.dockerignore`:** It filters the normal build context; it does not revoke credentials committed to Git, does not filter secrets intentionally downloaded inside `RUN`, and does not stop you from passing secrets via `ARG`. Pair it with proper secret delivery and artifact checks.

## 6. BuildKit Secrets: Temporary Access for a Single `RUN` Step

### 6.1. Why Secret Mounts Are Better Than `ARG`

BuildKit lets you declare secrets **from sources outside the build context** and mount them temporarily during a specific `RUN` step. By default, file-based secret mounts appear at `/run/secrets/<id>`; they do not automatically become `ENV` variables or persist in resulting filesystem layers.

Conceptual flow:

```text
Secret source on build host / CI secret store
       |
       v
Docker Compose build.secrets / BuildKit
       |
       v
RUN --mount=type=secret,id=repo_token
       |
       +-- /run/secrets/repo_token available only inside this RUN
       +-- Dependency downloader reads the credential
       +-- Do not copy/print credential into image, artifacts, or logs
       |
       v
Subsequent RUN steps and final image have no secret mount automatically
```

**Scope warning:** Secret mounts prevent secrets from automatically baking into layers. If the `RUN` command itself runs `cp /run/secrets/repo_token /app/token.txt`, prints it to logs, saves it in package-manager configs, or embeds it in artifacts, the data **still leaks**. Control how build programs handle secrets.

### 6.2. Compose File Using `build.secrets`

A service built from a Dockerfile:

```yaml
services:
  app:
    build:
      context: .
      dockerfile: Dockerfile
      secrets:
        - repo_token
    image: myapp:dev

secrets:
  repo_token:
    file: ./repo-token.txt
```

In this example:

- `build.secrets` allows the **build step** of service `app` to access the secret named `repo_token`.
- Top-level `secrets` declares the `./repo-token.txt` file source from the environment running Compose.
- `repo-token.txt` should be excluded from both the build context and Git, and provisioned via an appropriate secret source (local dev or CI).
- `services.app.secrets` is omitted, so this secret is **not automatically mounted when the container runs**.

In CI environments, secret files can be materialized temporarily in a secure location from a secret store for the job's lifecycle. Never commit token files or inline file contents into Compose YAML.

### 6.3. Dockerfile Reading a Secret via Mount

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20

RUN --mount=type=secret,id=repo_token,required=true \
    sh -eu -c 'test -s /run/secrets/repo_token; \
               echo "Secret mounted in RUN (value not printed)"'

CMD ["sh", "-c", "echo Image built"]
```

`required=true` enforces that the secret must be supplied; if absent, the build fails rather than silently proceeding without credentials. `test -s` only checks for a non-empty file; this example **never prints or copies the secret value**. In real builds, replace the check with a private dependency fetcher consuming credentials from the mount.

Some tools support reading configuration files directly from the secret path. **Conceptual pattern** (use only when supported by your tool and registry):

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN apk add --no-cache curl

# /run/secrets/curl_config holds curl authentication options.
# The URL below is a placeholder only and will not run without a real endpoint.
RUN --mount=type=secret,id=curl_config,required=true \
    curl --fail --silent --show-error \
      --config /run/secrets/curl_config \
      https://packages.example.invalid/private/archive.tar.gz \
      -o /tmp/archive.tar.gz
```

In real builds, also inspect downloaded archives: **artifacts must not contain credentials**. Avoid passing tokens as CLI arguments where possible (such as `curl -H "Authorization: Bearer TOKEN" ...`), since process lists and logs can expose arguments. Never enable `set -x` around authentication steps.

### 6.4. Using Secret Files and Secret Environment Variables as Sources

When invoking Buildx directly, secrets can come from files or environment variables:

```bash
# Example ID matching RUN --mount=type=secret,id=repo_token.
docker buildx build --secret id=repo_token,src=./repo-token.txt .
```

CI environment variables can also act as sources via Buildx secret-env syntax; in both cases, the mechanism is **`--secret`**, not `--build-arg`. With Docker Compose, `build.secrets` and `secrets` declarations are the right interface when running `docker compose build`.

If a token originates from an environment variable, remember the secret already resides in the CI process environment; restrict read access strictly to authorized users/processes. Never dump unfiltered `env` or `printenv` in pipelines handling secrets.

## 7. Distinguishing Build-Time Secrets from Runtime Secrets in Compose

Two similarly named features operate at different lifecycle stages.

| Field | When Used | Delivery Path |
|---|---|---|
| `services.app.build.secrets` | During **image build**, inside matching `RUN --mount=type=secret` steps | From build secret source to the builder |
| `services.app.secrets` | When **container runs** | Secret is mounted into the runtime service/container |
| `build.args` | During build, for normal parameters | **Never use for secrets** |
| `environment`/`env_file` | Runtime env variables; some values also feed Compose interpolation | Does not replace secrets mechanisms for passwords/tokens |

Combined example (independent build and runtime sources):

```yaml
services:
  api:
    build:
      context: .
      secrets:
        - build_repo_token
    secrets:
      - runtime_db_password

secrets:
  build_repo_token:
    file: ./build-repo-token.txt
  runtime_db_password:
    file: ./runtime-db-password.txt
```

This snippet illustrates secret scoping only, not a standalone runnable stack (requires valid Dockerfile and API/DB config). `build_repo_token` serves the build step; `runtime_db_password` serves the container created afterward. Avoid reusing one overly broad token for both purposes.

**Important note on `docker compose config`:** This command displays the Compose model, yet it is not an audit tool for all leak vectors. If you put a secret into `build.args` or an interpolated variable, output or logs may reveal the value; never share rendered configs containing sensitive data.

## 8. Hands-On Lab: Building an Image Without Embedding Lab Tokens

This exercise intentionally uses a **dummy string, not a real credential**. We create a harmless secret file, exclude it from context and Git, mount it with BuildKit solely inside a `RUN` step, and inspect the built image. No private registry access is needed.

### 8.1. Directory Structure

Create a dedicated directory `compose-build-secret-lab` with these files:

```text
compose-build-secret-lab/
  compose.yaml
  Dockerfile
  .dockerignore
  .gitignore
  build-token.txt      # dummy secret file, do not commit
```

Create `build-token.txt` containing a single line:

```text
demo-only-not-a-secret
```

This is a **safe illustrative value**, not a real password/token. In real projects, obtain secrets from an authorized secret store or credential provisioning workflow.

### 8.2. Create `Dockerfile`

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20

RUN --mount=type=secret,id=build_token,required=true \
    sh -eu -c 'test -s /run/secrets/build_token; \
               echo "Build secret mount: OK (value hidden)"'

CMD ["sh", "-c", "echo Container started"]
```

The secret is checked during `RUN` without being written to layers, logs, or artifact files. The Dockerfile contains no `ARG build_token`, `ENV build_token`, or `COPY build-token.txt`.

### 8.3. Create `compose.yaml`

```yaml
name: compose-build-secret-lab

services:
  app:
    build:
      context: .
      dockerfile: Dockerfile
      secrets:
        - build_token
    image: compose-build-secret-lab:local

secrets:
  build_token:
    file: ./build-token.txt
```

Here `build_token` matches across top-level `secrets`, `build.secrets`, and the Dockerfile `id`. The service has **no** runtime `secrets`, so after building, the token does not automatically appear at `/run/secrets/build_token` inside containers.

### 8.4. Create `.dockerignore` and `.gitignore`

`.dockerignore`:

```dockerignore
build-token.txt
.env
.env.*
!.env.example
.git
**/*.pem
```

`.gitignore`:

```gitignore
build-token.txt
.env
.env.*
!.env.example
```

**Why can BuildKit still read the file?** `.dockerignore` only prevents `build-token.txt` from being sent as a **file inside the build context**. Compose supplies its contents through the separate **build secret channel** when processing `build.secrets`. That is the key boundary: you cannot `COPY build-token.txt` from an ignored context, yet `RUN --mount=type=secret` can read a properly supplied secret.

### 8.5. Build and Inspect

From the lab directory:

```bash
docker compose config --quiet
docker compose build app
docker image inspect --format '{{json .Config.Env}}' compose-build-secret-lab:local
docker history --no-trunc compose-build-secret-lab:local
```

Expected:

1. `docker compose config --quiet` succeeds, proving Compose accepts the configuration.
2. Build finishes and logs `Build secret mount: OK (value hidden)` **without containing file contents**.
3. `docker image inspect` does not show `build_token` as an environment variable defined by the lab.
4. `docker history` shows the `RUN --mount=type=secret...` instruction, yet does not contain `demo-only-not-a-secret` because the lab never embedded that string into the Dockerfile or command.

Distinguish **evidence** from **verification limits**: `inspect` and `history` help catch certain mistakes, yet alone they **cannot prove conclusively that an image and all caches contain zero secrets**. Real assurance requires reviewing the Dockerfile, context, secret handling in every `RUN`, artifacts, logs, and exported caches.

### 8.6. Verify Container Runtime

```bash
docker compose run --rm app
docker compose run --rm app sh -c 'test ! -e /run/secrets/build_token && echo "Build secret not mounted at runtime"'
```

The second command launches a new container for `app` without `services.app.secrets`, so the build secret file does not exist at runtime. If the lab were altered to mount runtime secrets, this check's outcome would differ—evaluate any modified config accordingly.

### 8.7. Controlled Failure Test

After a successful build, temporarily **move** `build-token.txt` outside the lab directory, then try:

```bash
docker compose build --no-cache app
```

Because the top-level secret source file is gone, Compose or BuildKit reports an error reading/supplying the secret. Restore `build-token.txt` and rebuild. To test `required=true` independently, run a build where the mount is not provided; perform such experiments in an isolated test setup without altering real projects.

Never use a real token to "test whether it leaks." This lab suffices to trace build secret flow without risking production credentials.

## 9. SSH Mounts and Building from Private Git

When fetching source or dependencies over SSH, BuildKit supports **SSH mounts**, letting a build step access an authorized SSH agent/socket without `COPY`ing private keys into the image.

Abbreviated Compose example:

```yaml
services:
  app:
    build:
      context: .
      ssh:
        - default
```

Illustrative Dockerfile for an SSH-dependent step:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN apk add --no-cache git openssh-client
RUN --mount=type=ssh \
    git clone git@github.com:example/private-repo.git /tmp/private-source
```

This is a **structural example** and will not run without a valid repository and SSH agent. The build host needs an active SSH agent, the builder must be allowed to use it, and SSH host keys must be verified through a trusted method; **never** disable host key verification just to get a build passing. Also check whether the cloned repository itself contains secrets or files that must not end up in the image.

SSH mounts and secret mounts handle two different auth styles:

- SSH mounts fit Git/SSH workflows when an agent/key is available.
- Secret mounts fit tokens, certificates, or config files read by build tools.

If Docker needs to fetch a **remote Git build context** before executing the Dockerfile, authentication may require BuildKit's pre-flight Git auth secrets/SSH support. Do not assume `RUN --mount=type=secret` inside a Dockerfile can authenticate fetching the remote context **that happens before** the Dockerfile runs.

## 10. Caching, Provenance, and Less Obvious Leak Paths

### 10.1. Caching of Secret-Using Steps

BuildKit deliberately excludes **secret contents** from automatically invalidating build cache keys. If a token changes while the Dockerfile and other build inputs remain unchanged, a secret-using `RUN` step may be served from cache rather than calling the registry again with the new token.

When a private-system interaction must re-run because credentials or remote contents changed, choose a proper invalidation strategy—such as an uncached test build or a **non-sensitive** cache-busting parameter. **Never put real secret values into `ARG` just to force cache invalidation.**

### 10.2. Build Cache and Image Provenance

Pipelines may push images, caches, or build attestations to registries. Build arguments, source details, and metadata can surface in attestations depending on configuration, builder, CI environment, and export policies. This is yet another reason to keep secrets out of `ARG` even when the final image sets no matching `ENV`.

With remote builders or shared CI runners, also restrict read access to caches, logs, and artifacts. Deleting a file from a developer laptop does not purge copies already pushed to remote caches or registries.

### 10.3. Prevent Pipelines from Printing Secrets During Debugging

Avoid these practices around authentication steps:

- Dumping the entire environment with `env`/`printenv` in jobs holding secrets.
- Enabling shell tracing (`set -x`), verbose HTTP headers, or verbose package-manager flags where tools might print tokens.
- Posting `docker compose config` containing interpolated sensitive values to public logs.
- Placing real credentials in error messages, URLs, filenames, or build arguments.
- Saving intermediate caches/artifacts containing `.npmrc`, `.netrc`, or keys without tight access controls.

Log only success/failure states, necessary status codes, and masked values; never print secret contents just to confirm a file exists.

## 11. What to Do If a Secret Entered an Image or Git

If a real token appears in `ARG`, `ENV`, context files, layers, or logs, treat it as a **credential exposure incident** until blast radius is verified.

1. **Stop using the old credential** and revoke/rotate the token, API key, or private key through your authorization provider. Deleting the file from an image does not invalidate an exposed credential.
2. **Trace dissemination paths:** Git commits/history, CI logs, build caches, image registries, backups, artifacts, remote builders, and authorized viewers.
3. **Remove the root cause in Dockerfile/Compose/context:** switch to BuildKit secret/SSH mounts, configure `.dockerignore` and `.gitignore`, and stop passing secrets via `ARG`/`ENV`.
4. **Rebuild and distribute clean images** with the new credential; audit retained artifacts and revoke/purge images or caches containing sensitive data per organizational policy.
5. **Audit Git history** if the secret was committed. Deleting it in a new commit does not clean history or existing clones; remediate per security procedures with repository administrators.
6. **Monitor usage of the old credential** and assess impacted permissions, especially if the token had write or admin scope.

Never run destructive cache/volume prune commands on shared builders without knowing which projects depend on them. In production, handle credential incidents under your organization's secret management and auditing workflows.

## 12. Troubleshooting by Symptom

| Symptom | Common Cause | Resolution |
|---|---|---|
| `RUN --mount=type=secret` unrecognized | Builder/Dockerfile frontend lacks support or BuildKit isn't enabled properly | Check `docker buildx version`, Dockerfile syntax directive, and active Compose builder |
| `secret build_token: not found` or read error | Missing `build.secrets`, mismatched `id`, or missing source file | Match `RUN id`, `build.secrets`, top-level `secrets`, and file path |
| File is ignored, yet secret mount still works | **Expected** behavior: mounts use a separate channel | Keep `.dockerignore`; do not `COPY` secrets |
| `COPY .env` fails because file isn't in context | `.dockerignore` excluded it as intended | Do not un-ignore to bake secrets into images; use secret mounts or proper runtime design |
| Secret still appears in history/logs | Token interpolated into command, written to file, printed by shell/tool, or passed via ARG | Remove that channel, rotate real credentials, audit Dockerfile and pipeline |
| Token changed, yet build didn't re-hit registry | `RUN` step cache remained valid | Invalidate via non-sensitive input or uncached build when needed |
| Build succeeded, runtime container lacks `/run/secrets/id` | Secret granted only via `build.secrets` | If needed at runtime, configure separate runtime secrets |
| Build context huge or holds sensitive files | `context` covers whole repo; `.dockerignore` missing/incomplete | Narrow context, fix ignore rules, review `!` exceptions |
| Remote Git build fails before any `RUN` | Missing credentials to fetch remote context | Use proper remote context auth / SSH pre-flight mechanism |
| Final image shows no secret, yet leak suspected | Secret may reside in layers/cache/provenance/artifacts | Audit entire pipeline and rotate secret if real credentials were used |

## 13. Pre-Build and Pre-Push Checklist

- [ ] No `ARG`/`ENV` in Dockerfiles holds tokens, passwords, private keys, or private certificates.
- [ ] No `build.args` in Compose holds credentials, token-embedded URLs, or secrets interpolated into build commands.
- [ ] `build.context` is narrowly scoped; `.dockerignore` excludes `.env`, keys, tokens, dumps, caches, and unnecessary files.
- [ ] `.gitignore` also excludes credential files; do not assume a newly added ignore rule erases committed history.
- [ ] Secrets are supplied strictly via `build.secrets` or SSH mounts for required steps; `RUN` never prints or copies secrets into outputs.
- [ ] Build scripts/package managers create no credential-bearing artifacts or logs; repo/token permissions follow least privilege.
- [ ] Build secrets and runtime secrets are declared separately at their respective lifecycle stages.
- [ ] Inspected `docker compose config`, `docker image inspect`, `docker history`, and reviewed layers/caches/provenance per risk profile.
- [ ] CI/builder/registry restricts read access to build logs, images, caches, and artifacts to authorized principals.
- [ ] Understand BuildKit caching when credentials rotate; never use tokens as cache-busting ARGs.
- [ ] If real secret exposure occurs, revoke/rotate credentials and remediate copies per incident response procedures.

**Self-Check Questions**

1. Why shouldn't `ARG PRIVATE_TOKEN` pass build tokens even though `ARG` differs from runtime `ENV`?
2. Why can `COPY . .` followed by `RUN rm .env` still leave secret traces in the image?
3. If `.env` is in `.gitignore` but omitted from `.dockerignore`, can the builder see it?
4. Why can `build-token.txt` still be read by `RUN --mount=type=secret` when excluded from the build context?
5. At which stage do `services.api.build.secrets` and `services.api.secrets` differ in granting access?
6. When changing a token inside a secret file, why might a build step still hit cache?
7. If a token was pushed inside a registry image and later deleted from the Dockerfile, why must the credential still be rotated?
8. When using a private Git remote context, why can a `RUN` secret mount arrive too late?

## Official References

- [Docker Build — Build secrets](https://docs.docker.com/build/building/secrets/)
- [Docker Build — Build variables: ARG and ENV](https://docs.docker.com/build/building/variables/)
- [Docker Build — Build context and .dockerignore](https://docs.docker.com/build/concepts/context/)
- [Docker Compose — Build specification: secrets](https://docs.docker.com/reference/compose-file/build/#secrets)
- [Docker Compose — Use secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Build — Build cache invalidation](https://docs.docker.com/build/cache/invalidation/)
- [Docker Build checks — SecretsUsedInArgOrEnv](https://docs.docker.com/reference/build-checks/secrets-used-in-arg-or-env/)
- [Docker Build — Build attestations](https://docs.docker.com/build/metadata/attestations/)
- [Docker CLI — docker image history](https://docs.docker.com/reference/cli/docker/image/history/)

**Key takeaway:** Keep secrets **out of `ARG`/`ENV`**, **out of the build context**, and **out of layers/images/caches/artifacts**, supplying them strictly to the step that needs them via **BuildKit secret or SSH mounts**. Judge a build not merely by whether its container starts, but by whether the image and its artifacts are safe to store, share, and reproduce.
