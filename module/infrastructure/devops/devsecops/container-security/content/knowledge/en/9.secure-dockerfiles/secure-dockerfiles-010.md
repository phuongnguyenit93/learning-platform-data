# Avoiding Secrets in ARG, ENV, and Build Commands

> **Context:** This lesson belongs to the **Secure Dockerfiles** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. The module builds container security practices across image design/builds, vulnerability scanning and SBOMs, registry protection, Linux privilege restriction, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. Here, the focus is **keeping passwords, tokens, and private keys out of places recorded or distributed with the image during builds**.

**Guiding Principle:** `ARG` and `ENV` are build/runtime configuration mechanisms, **not secret channels**. A secret placed in a Dockerfile, build argument, image history, layer, cache, log, build attestation, or CI workspace can outlive expectations and be read by unauthorized parties. When builds genuinely require authentication, prefer **single-operation BuildKit secret/SSH mounts**, paired with CI identities, least privilege, trusted inputs, output inspection, and credential revocation.

## 1. Learning Objectives

After this lesson, learners can:

1. Spot secrets across `ARG`, `ENV`, `RUN`, `COPY`, build context, Docker history, layers, caches, provenance, and CI logs.
2. Explain why deleting files in a later layer, using multi-stage builds, or scoping variables to builder stages **does not guarantee removing all traces of a secret**.
3. Select BuildKit `RUN --mount=type=secret` or `--mount=type=ssh` for fetching private packages/code instead of passing credentials via `--build-arg`.
4. Combine `.dockerignore`, allowlisted `COPY`, file permissions, short-lived tokens, and build runner isolation to reduce exposure.
5. Distinguish **build-time secrets**, **runtime secrets**, and **non-secret metadata**; deliver runtime secrets to containers/Kubernetes without baking them into images.
6. Audit artifacts safely without leaking secrets: build checks, image inspect/history, scanners, SBOMs, and provenance reviews.
7. Draft response plans when secrets have been baked into images, pushed to registries, logged, or cached.

## 2. Opening Scenario: Token Gone from Final Filesystem, Yet Still Exposed

Suppose a team builds `orders-api` using a private package registry. Initial Dockerfile:

~~~dockerfile
# UNSAFE EXAMPLE: do not use in real systems.
FROM node:22-bookworm-slim
ARG NPM_TOKEN
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm config set //registry.example.invalid/:_authToken=$NPM_TOKEN \
    && npm ci
RUN npm config delete //registry.example.invalid/:_authToken
COPY . .
CMD ["node", "server.js"]
~~~

Pipeline runs:

~~~bash
# WRONG PATTERN: passing credentials via build argument.
docker build --build-arg NPM_TOKEN="$NPM_TOKEN" -t orders-api:lab .
~~~

The author assumed the token was safe because the second `RUN` deleted the config. Multiple flaws remain:

- `ARG` names/values can surface in build details, history, or provenance depending on builder and metadata export settings; never treat them as confidential.
- Package managers write auth configs into the **first `RUN`'s filesystem layer**, even though the later `RUN` deletes them from the merged filesystem view.
- Logging/build error tools can print partial commands/configs to stdout/stderr.
- `COPY . .` can drag `.npmrc`, `.env`, or credentials into another layer.
- Builder/CI caches and pushed images can persist long after source code gets fixed.

**Conclusion:** “Token isn't visible when running `ls` inside the final container” **never** proves the token stayed out of images/caches/logs. Govern the **entire build pipeline and all emitted artifacts**, not solely the visible final filesystem.

## 3. Classifying Data Properly: What Counts as a Secret?

| Data | Secret? | Proper Handling |
|---|---|---|
| Private registry access token | **Yes** | Secret mount or credential helper with minimal scope/TTL |
| Database/Redis password | **Yes** | Normally needed only at **runtime**, fetched from secret manager |
| SSH private key | **Yes** | Never `COPY`/`ARG`; consider controlled SSH agent forwarding if builds clone Git |
| Cloud access key, bearer token | **Yes** | Prefer short-lived workload/CI identities; keep out of images/history |
| TLS private key or private-keyed client cert | **Yes** | Deliver via secret channel with tight permissions and rotation |
| API hostname, project name | Not necessarily | Config metadata, though still classify internal sensitivity |
| Public CA certificate | Usually not secret | Can reside in image if matching chain/trust policy |
| Public certificate **without private key** | Usually public | Verify audience and internal cert metadata if sensitive |
| Source commit SHA, version, build timestamp | Usually not secret | Suitable for `ARG`/`LABEL`, provenance; omit unneeded details |
| `NODE_ENV=production` or `APP_PORT=8080` | Usually not secret | `ENV` fits when keeping default config in image |
| `.env` holding real tokens | **Yes** | Exclude from build context and commits; use secret management |

**Distinguish clearly:** configuration strings may not be secrets while still remaining sensitive internal data under corporate policy. Not all URLs are public. Conversely, **do not label every env var a secret**—focus on **whether the value requires confidentiality**.

### 3.1. Three Distinct Moments Requiring Secrets

1. **Build-time authentication:** pulling private packages, cloning authorized repositories, or reading internal artifact registries.
2. **Runtime authentication:** app calling databases, cloud APIs, queues, or payment gateways after startup.
3. **Operational credentials:** CI signing images, pushing to registries, or updating deployments. These credentials belong **solely on the runner**, never passed into `docker build`.

Never blindly feed all three classes into Dockerfiles. Ask: *Which command truly needs credentials? Can it move before/after build? Are short-lived read-only identities available?*

## 4. Where Secrets Can Linger

~~~mermaid
flowchart TD
    A["CI secret / token"] --> B{"How passed to build?"}
    B -->|"ARG / ENV / inline RUN"| C["Build commands / metadata"]
    B -->|"COPY credential file"| D["Layer filesystem"]
    B -->|"BuildKit secret/SSH mount"| E["Temporary mount in RUN"]
    C --> F["History / config / attestation / logs"]
    D --> G["Image blob / registry / cache"]
    E --> H{"Does build command copy/print secret?"}
    H -->|"Yes"| F
    H -->|"Yes"| G
    H -->|"No"| I["Mount vanishes after RUN"]
    F --> J["Anyone permitted to read artifact/logs"]
    G --> J
~~~

Surfaces to audit:

- **Source repo and build context:** `.env`, `.npmrc`, `pip.conf`, SSH keys, kubeconfigs, cloud credentials, `settings.xml`, pre-build generated files.
- **Dockerfile/build options:** `ARG`, `ENV`, inline `RUN` strings, `COPY`, `ADD`, misused build secret mounts.
- **Image config/history/layers:** metadata and earlier layers persist even when final merged views look clean.
- **Builder caches:** local/shared/remote caches, cache exports, cache mounts, intermediate stages.
- **Build logs/artifacts:** shell debug tracing, package-manager outputs, CI artifacts, pipeline summaries, build provenance.
- **Runtime/deployments:** container environments, Pod specs, Secret volumes, logs, crash dumps, metrics/traces.
- **Registries and target nodes:** pushed/mirrored/cached images, backups, scanner copies, tar exports.

**No single tool** guarantees scanning every surface. Combine build policies, scanners, artifact checks, and data access controls.

## 5. `ARG` Is Not a Secret Store

### 5.1. What Is `ARG` For?

`ARG` declares build-time variables; e.g.:

~~~dockerfile
ARG TARGETOS
ARG TARGETARCH
ARG APP_VERSION
RUN echo "Building version: $APP_VERSION"
~~~

`ARG` follows Dockerfile stage/build scoping and lifetime. Some `ARG` values never reach final `ENV`, yet **never assume their values stay confidential**. Anyone viewing build logs, history, provenance, or builder metadata can recover values depending on build setup.

### 5.2. Insecure Token Pattern

~~~dockerfile
# UNSAFE.
ARG PRIVATE_TOKEN
RUN git clone "https://token:$PRIVATE_TOKEN@git.example.invalid/team/private.git"
~~~

Risks:

- Tokens appear in **command/process arguments**, shell traces, Git logs, remote URLs, or history.
- Never embed tokens inside URLs; credentials persist in stored remote URLs or error traces.
- Passing credentials via `ARG` skips temporary secret mount isolation.

### 5.3. Using `ARG` for Non-Secret Data

~~~dockerfile
ARG APP_VERSION
ARG SOURCE_REVISION
LABEL org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${SOURCE_REVISION}"
~~~

Versions/revisions belong in metadata for traceability, **though these labels remain claims needing provenance reconciliation**. Never pass tokens in build args even if `ARG` isn't referenced directly inside `RUN`.

### 5.4. Ask Before Adding `--build-arg`

| Question | Decision Rule |
| --- | --- |
| Is the value a secret? | If yes, **never use `ARG`** |
| Needed at build or runtime? | Deliver runtime secrets at launch |
| Expressible as public version/digest? | Use non-secret `ARG`, verify input |
| Risk of appearing in provenance/history? | Treat `ARG` as observable |
| Replaceable by identity or short-lived token? | Prefer scoped permissions and short TTL |

## 6. `ENV` Persists Values in Image Configuration

### 6.1. Convenient Configuration, Never Confidential

~~~dockerfile
# Appropriate for non-secret settings.
ENV NODE_ENV=production
ENV APP_PORT=8080
~~~

`ENV` sets environment variables for subsequent instructions and persists in **image configuration** on published images. Anyone allowed to pull/inspect the image reads these config fields. At runtime, process environments expose additional inspection vectors per OS/runtime privileges.

### 6.2. Insecure Pattern

~~~dockerfile
# UNSAFE: values become part of image metadata.
ENV DATABASE_PASSWORD="replace-with-real-secret"
ENV PAYMENT_API_TOKEN="replace-with-real-token"
~~~

Do not attempt to “fix” with:

~~~dockerfile
# STILL UNSAFE: copying from ARG to ENV does not make it secret.
ARG TOKEN
ENV PAYMENT_API_TOKEN=$TOKEN
~~~

Here, the token lands in image config and metadata. Even clearing it later with `ENV PAYMENT_API_TOKEN=` still leaves **metadata/layer history and builder/cache records** across stages to audit.

### 6.3. Runtime Environment Variables Are Not Perfectly Secret Either

Injecting secrets via env **at container runtime** differs from baking into Dockerfiles by keeping them out of image artifacts. Still, env vars surface in process environments, runtime inspect, debug outputs, crash reports, and Kubernetes/CRI APIs.

For real secrets, prefer appropriate runtime secret/identity options:

- Secrets managers or workload identities where services support them.
- Secrets mounted as permissioned files/volumes rather than in-image data.
- Environment variables only when apps strictly require them, paired with tight Pod/metadata RBAC and rotation.

**Kubernetes Secrets are not securely encrypted merely because manifests use base64.** Enforce RBAC, encryption at rest per corporate policy, restricted read/exec, node hardening, and secret lifecycles.

## 7. `RUN` with Inline Secret Strings: Leaking to History and Logs

### 7.1. Anti-Patterns to Eliminate

~~~dockerfile
# UNSAFE: secret hard-coded directly in Dockerfile.
RUN curl -H "Authorization: Bearer hard-coded-token" \
    https://packages.example.invalid/private/archive.tgz \
    -o /tmp/archive.tgz

# UNSAFE: token passed through ARG and shell command.
ARG REPO_TOKEN
RUN curl -H "Authorization: Bearer $REPO_TOKEN" \
    https://packages.example.invalid/private/archive.tgz \
    -o /tmp/archive.tgz

# UNSAFE: writing credentials into image layer file.
RUN printf '%s\n' 'password=hard-coded-password' > /root/.config/auth
~~~

Issues include:

- Secrets embedded in Dockerfiles/source or code review history.
- Commands appearing in build history, logs, or provenance depending on builder.
- Shell expansion exposing tokens in child process command-line arguments.
- HTTP clients, package managers, or scripts saving credentials to configs, logs, or caches.
- Tokens sent to wrong endpoints if URLs redirect or lack TLS verification.

**Never rely on suppressing output** (like redirecting all stderr) to keep secrets safe. Security rests on how credentials are **supplied, used, and revoked**, not on clean-looking logs.

### 7.2. Shell Tracing Risk

In CI, `set -x` or debug modes print expanded commands. Some CI platforms mask registered secrets, yet masking fails on encodings, substrings, formatting shifts, tool errors, and unexpected outputs.

Limit debug verbosity around credentials, enforce proper redaction, lock down log readers, and **never trust log masking as a sole defense**.

## 8. Deleting Files After `COPY` Never Erases Earlier Layers

### 8.1. Common Mistake

~~~dockerfile
# UNSAFE.
FROM alpine:3.21
COPY .env /tmp/.env
RUN ./configure-private.sh /tmp/.env
RUN rm -f /tmp/.env
~~~

`COPY` writes a filesystem diff into its layer; `RUN rm` in a later layer hides the file from the merged filesystem without removing bytes from the **earlier layer** inside distributed images/blobs.

Similarly:

~~~dockerfile
# UNSAFE.
COPY id_ed25519 /root/.ssh/id_ed25519
RUN git clone git@example.invalid:team/private.git /src/private
RUN rm -f /root/.ssh/id_ed25519
~~~

**Never copy real SSH private keys** into shared build stages, image layers, or registries just to clone source.

### 8.2. Is Cleaning Inside the Same `RUN` Good Enough?

If a secret touches a **temporary file created and deleted inside one `RUN`**, it may avoid landing in that instruction's final filesystem diff in some scenarios, yet risks remain via **commands/history, logs, cache mounts, failure artifacts, process args, and build tools**. It **never replaces** BuildKit secret mounts.

Instead of trying to “scrub thoroughly,” design builds so **secrets never enter image filesystem layers at all**.

### 8.3. Multi-Stage Builds Do Not Remove Every Risk

Multi-stage builds keep builder tools and intermediate files out of the **final runtime image** when copying only required outputs. However:

- Build caches can preserve intermediate layers/stages.
- Build logs/attestations can record misconfigured parameters or claims.
- Artifacts copied via `COPY --from=build` can **carry secrets** if tools embedded tokens into outputs.
- Users with build cache/runner access may read intermediate stage data depending on setup.

**Never treat moving `ARG TOKEN` into a builder stage as sufficient remediation.** Adopt secret mounts, restrict outputs, and audit final artifacts/CI caches.

## 9. BuildKit Secret Mounts: Choosing the Right Secret Channel

### 9.1. Principle

BuildKit supports:

~~~dockerfile
RUN --mount=type=secret,id=repo_credential,required=true \
    ./fetch-dependency.sh /run/secrets/repo_credential
~~~

The build client supplies secrets by ID; BuildKit provides a **temporary mount scoped to that exact `RUN`**. By default without `target`, the secret appears at `/run/secrets/<id>`. It is **not committed to image layers** just from being mounted, nor hashed into cache keys by default.

Explicit requirements:

1. **Secret must exist** at build time; use `required=true` to fail loudly if absent.
2. Process inside `RUN` must hold read rights on the mount target without needing excess root privileges.
3. Build command **must never copy, print, or bake the token into artifacts or logs**.
4. Command must reach trusted endpoints, verifying TLS/SSH host keys and package integrity.
5. Secrets need read-only scopes and short lifetimes matching the task.
6. Post-build, scanners/reviewers inspect final images and exported artifacts.

**Secret mounts do not sandbox malicious build code.** Commands inside `RUN` holding secret access can deliberately exfiltrate over network or write into layers; supply credentials strictly to trusted pipelines and vetted dependencies/tooling.

### 9.2. Two Ways Build Clients Supply Secrets

From an existing runner credential file provisioned via approved channels:

~~~bash
# Credential file exists prior to build; never commit or print contents.
docker buildx build \
  --secret id=repo_credential,src=/path/to/secure/credential-file \
  --tag orders-api:lab .
~~~

From a controlled CI environment variable:

~~~bash
# REPO_TOKEN supplied by CI; never echo or print to build logs.
docker buildx build \
  --secret id=repo_credential,env=REPO_TOKEN \
  --tag orders-api:lab .
~~~

`/path/to/secure/credential-file` is a placeholder; never fabricate or copy production files manually. Depending on Docker/Buildx versions, `--secret` supports `type=file`/`type=env` and `src`/`env` fields. Check exact version docs and verify secrets **never appear as literal values in build CLI arguments**, only via ID references.

### 9.3. Mount Path and Lifecycle

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build
WORKDIR /work
COPY ./scripts/fetch-dependency.sh ./fetch-dependency.sh
RUN --mount=type=secret,id=repo_credential,target=/run/secrets/repo_credential,required=true \
    ./fetch-dependency.sh /run/secrets/repo_credential
~~~

Syntax example **relying on a hypothetical script**. The script must govern outputs, log zero credentials, avoid writing credentials into URLs/configs persisted to layers, and verify endpoints/artifacts. Mount paths exist solely inside `RUN`; other instructions cannot access them. If the script writes credential-bearing files to the stage filesystem, those files **still commit to layers**.

### 9.4. Secret Mounts Do Not Automatically Bust Caches

BuildKit normally **excludes secret contents from cache keys**. Rotating a token while keeping identical Dockerfile/source inputs can reuse cached layers without re-running the secret-reading command. This works when secrets only **authenticate** fetching lockfile/digest-pinned contents, yet can surprise if outputs vary by account or repository ACLs.

Controls:

- Pin fetched artifacts with verifiable lockfiles/digests.
- Decouple credential identity from content selection.
- When forced re-execution is truly needed, use builder-supported cache invalidation **without embedding secrets in cache keys/logs**.
- Never assume credential rotation automatically rebuilds dependent layers.

## 10. npm Example: Private Registry Without Baking `.npmrc`

### 10.1. Anti-Pattern

~~~dockerfile
# UNSAFE.
ARG NPM_TOKEN
RUN echo "//registry.example.invalid/:_authToken=$NPM_TOKEN" > /root/.npmrc
RUN npm ci
RUN rm -f /root/.npmrc
~~~

The token traverses `ARG` and writes a file into a filesystem layer. Removing it in a later layer never guarantees scrubbing image blobs/caches.

### 10.2. Using Secret Mounts

On the CI runner, a temporary `npmrc` holding registry credentials is provisioned per policy. Dockerfile:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim AS build
WORKDIR /src
COPY package.json package-lock.json ./

# Credential-bearing .npmrc mounted solely for installing dependencies.
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci

COPY ./src ./src
COPY ./tsconfig.json ./tsconfig.json
RUN npm run build
RUN npm prune --omit=dev

FROM node:22-bookworm-slim AS runtime
ENV NODE_ENV=production
WORKDIR /app
COPY --from=build /src/package.json ./package.json
COPY --from=build /src/node_modules ./node_modules
COPY --from=build /src/dist ./dist
USER 10001:10001
EXPOSE 8080
CMD ["node", "dist/server.js"]
~~~

Build client:

~~~bash
# Run only on authorized runners with npmrc generated via secret store.
docker buildx build \
  --secret id=npmrc,src=/path/to/temporary/npmrc \
  --tag orders-api:lab .
~~~

**Conditions of this example:**

- `package.json`, `package-lock.json`, `src`, and `tsconfig.json` exist; build script produces `dist/server.js`.
- Use organization-supported Node/base versions, pin digests, and scan images; tags above are illustrative.
- `npm ci` runs lifecycle install scripts; dependency scripts can read secret mounts during **that same `RUN`**. Vet dependency provenance, restrict scripts as needed, and audit the supply chain.
- npm or faulty scripts may write credentials into metadata/caches/logs or generated artifacts; inspect outputs and never copy `.npmrc` to final.
- If `npm prune` or `COPY` carries token-bearing files into final, secret mounts **cannot stop it**. Audit `node_modules`/`dist` and package scripts.
- Final images may lack native runtime libraries or volume write permissions; test non-root execution on the real final image.
- Ensure CI secret files stay outside build context and artifact exports.

### 10.3. Never Copy the Entire Home Directory

Never run `COPY /root/.npm /app/.npm` or `COPY --from=build /root /root` “to save time.” Builder home directories accumulate npm caches, credentials, SSH data, and tool configs. Copy only allowlisted runtime artifacts and scan everything entering final.

## 11. Python/pip Example: Private Indexes via Mounted Secret File

### 11.1. Anti-Pattern

~~~dockerfile
# UNSAFE.
ARG PIP_INDEX_URL
RUN pip install --index-url "$PIP_INDEX_URL" -r requirements.txt
~~~

If `PIP_INDEX_URL` holds username/password/token, it is a **secret** exposed in build args, logs, process argv, and pip configs. Never pass credentials inside URLs/build args assuming HTTPS shields local metadata.

### 11.2. Installing via Temporarily Mounted `pip.conf`

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim-bookworm AS wheels
WORKDIR /build
COPY requirements.txt .
RUN --mount=type=secret,id=pipconf,target=/etc/pip.conf,required=true \
    python -m pip wheel --no-cache-dir \
      --wheel-dir /wheels -r requirements.txt

FROM python:3.13-slim-bookworm AS runtime
WORKDIR /app
COPY requirements.txt .
# Bind-mount wheels from prior stage solely during RUN rather than committing
# a wheel cache layer and deleting it in the next layer.
RUN --mount=type=bind,from=wheels,source=/wheels,target=/wheels,ro \
    python -m pip install --no-index --no-cache-dir \
      --find-links=/wheels -r requirements.txt
COPY ./app ./app
USER 10001:10001
CMD ["python", "-m", "app"]
~~~

Build command:

~~~bash
docker buildx build \
  --secret id=pipconf,src=/path/to/temporary/pip.conf \
  --tag python-app:lab .
~~~

**Explanation and limits:**

- Builder reads private index credentials at `/etc/pip.conf` strictly inside that `RUN`. Credentials stay out of `ARG` and visible URLs.
- pip commands/dependency setup scripts still run with secret access during that step; review package sources, hashes/lockfiles, and build-time code.
- Output wheels **must contain zero credentials**. Scan artifacts and protect CI caches.
- Native wheels must match Python version, platform, ABI/glibc, and final runtime libraries.
- BuildKit bind mounts require compatible Dockerfile frontend/BuildKit versions; alternate versions may structure stages differently while keeping secrets out of layers.
- Maintain governed `requirements.txt` and `app` module. In production, lock dependencies and hashes/integrity per tooling capability.

### 11.3. Never Mix Runtime Secrets with Dependency Auth

Private package index tokens are needed only while installing dependencies and **must not exist when the Python app runs**. Deliver runtime database passwords via a dedicated secret manager/mounted Secret rather than pip configs or images.

## 12. Git/SSH: Forwarding Agent Access Instead of Copying Private Keys

### 12.1. Insecure Pattern

~~~dockerfile
# UNSAFE.
COPY id_ed25519 /root/.ssh/id_ed25519
RUN git clone git@git.example.invalid:team/private-lib.git /work/private-lib
RUN rm -f /root/.ssh/id_ed25519
~~~

The private key lingers in earlier layers and build context. Never pass private keys via `ARG` or `SSH_PRIVATE_KEY` written out in `RUN`.

### 12.2. BuildKit SSH Mount

Dockerfile:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS fetch
RUN apk add --no-cache git openssh-client
WORKDIR /work

# SSH host key must already be pinned/verified per corporate policy.
COPY ./trusted-ssh-known-hosts /etc/ssh/ssh_known_hosts
RUN --mount=type=ssh,id=default,required=true \
    git clone git@git.example.invalid:team/private-lib.git ./private-lib
~~~

Build client on a CI runner holding an authorized SSH agent:

~~~bash
docker buildx build --ssh default --tag private-build:lab .
~~~

**Effect:** BuildKit forwards supported SSH agent/socket access strictly for that `RUN` step without copying private keys into layers. This **does not eliminate controls**:

- Agent identities/keys should hold read-only access scoped to the exact repository with short lifetimes.
- Supply and pre-verify `trusted-ssh-known-hosts`; never auto-fetch and trust unverified host keys on first connect.
- Never use `StrictHostKeyChecking=no` or disable Git server identity checks to bypass errors.
- Cloned untrusted code can still run malicious build scripts; pin commits/tags and verify dependencies.
- Never copy `.git`/Git configs holding sensitive metadata into runtime images.
- SSH agent forwarding lets authorized processes **ask the agent to sign/authenticate** within that key's scope—isolate builders and never run untrusted code concurrently.

### 12.3. When SSH Agents Are Unnecessary

For public repos or dependencies shipping signed/digest-pinned releases, prefer fetching public artifacts and checking integrity. For private repos, if short-lived read-only repository tokens work over proper secret channels, choose what fits your threat model. Never turn runtime containers into `git clone` runners just to skip image builds.

## 13. `.dockerignore`, Build Context, and `COPY` Scope

### 13.1. Why Build Context Is Hazardous

When building from a directory, builders ingest the **build context** governed by ignore rules. With:

~~~dockerfile
# DO NOT USE if context is ungoverned.
COPY . /app
~~~

Context can accidentally contain:

- `.env` or `.env.production` holding DB/API tokens.
- `.npmrc`, `pip.conf`, `settings.xml`, `gradle.properties` holding repo credentials.
- `.aws/credentials`, `.docker/config.json`, kubeconfigs, SSH private keys.
- `.git` history, Git remote URLs, or files that once held secrets.
- Logs/test artifacts, caches, backups, developer scratch files.
- Generated outputs holding keys/credentials absent from original source.

`COPY .` copies far more than runtime requires. Files dropped from the final stage yet copied into the builder stage still linger in build caches/intermediate artifacts.

### 13.2. `.dockerignore` Should Exclude Sensitive Paths by Default

Reference template—tailor per repository:

~~~dockerignore
.git
.env
.env.*
**/.env
**/.env.*
.aws
.ssh
id_rsa
id_ed25519
*.pem
*.key
*.p12
*.pfx
.npmrc
**/.npmrc
pip.conf
**/pip.conf
kubeconfig
**/kubeconfig
.docker/config.json
test-results
coverage
*.log
tmp
~~~

Notes:

1. `.dockerignore` only **trims context data**; it is not a secret store. Pattern/path semantics vary by tool, Dockerfile-specific ignores, and context type—test thoroughly.
2. Never commit real private keys assuming ignore makes them safe: scrub Git history per playbook and rotate exposed keys.
3. Public certificates or lockfiles may be required; never apply overly broad rules breaking builds silently without investigation.
4. For remote Git/URL/additional contexts, audit how builders ingest contexts and credentials per source.
5. **Allowlisted `COPY`** is safer than relying solely on denylists.

### 13.3. Prefer Selective Partial Copies

~~~dockerfile
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY ./src ./src
COPY ./public ./public
~~~

Illustrates `COPY` scope only; if dependencies require private registries, add a **secret mount** on `npm ci`. Never run with private credentials without mounts. Adapt exact paths per project rather than assuming `public` always contains safe public files.

## 14. Build Caches and Cache Exports Outlive Single Build Commands

### 14.1. Where Caches Can Live

| Type | Role | Risk If Build Wrote Secrets |
|---|---|---|
| Local builder cache | Reuses intermediate layers and `RUN` outputs | Can retain layers/files holding credentials |
| CI runner filesystem | Workspaces, homes, temp credential files | Readable by subsequent jobs sharing that principal |
| Shared/remote cache | Shares build speed across runners/builds | Exposes intermediate artifacts to cache readers |
| Registry cache | Cache metadata/layers exported via backend | May preserve intermediate contents from faulty builds |
| Package manager cache mounts | Stores downloaded packages/configs | Tools may write auth metadata/credentials |
| Build logs/artifacts | Supports debugging/auditing | One log line leaks tokens despite a clean image |

**Do not assert** every Docker build exports all intermediate layers; that depends on BuildKit, exporters, cache modes, and config. Still, once a secret enters a layer, **audit every plausible storage location** instead of merely deleting the final tag.

### 14.2. `--mount=type=cache` Does Not Replace `type=secret`

~~~dockerfile
# Package cache reusable across builds.
RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip wheel -r requirements.txt -w /wheels
~~~

Cache mounts optimize **speed** and persist across builds; they are not secure credential channels. If a package manager writes tokens into cache, cache becomes a leak vector. When combining caches and secrets:

- Keep secrets in **separate secret mounts**.
- Audit cache contents and permissions, especially on shared builders.
- Export zero credentials into artifacts; verify package integrity.
- For multi-tenant/untrusted builds, partition builders/caches by trust boundary.

### 14.3. Handling Caches After Secret Exposure

After detecting a secret written into layers:

1. **Revoke/rotate credentials first**—never treat cache pruning as immediate abuse prevention.
2. Identify builders, cache exporters, registry repos, and CI artifacts potentially holding data.
3. Freeze sharing of suspected caches while preserving required evidence.
4. Purge per each backend's runbook after confirming rollback/retention plans.
5. Rebuild clean artifacts and verify fresh digests, signatures, SBOMs, and provenance.

Never run `docker builder prune -a` or `docker system prune -a --volumes` on shared/production runners without approval: that destroys unrelated caches and breaks workloads/rollbacks.

## 15. Build Provenance, Image History, and Logs Are Long-Lived Metadata

### 15.1. Why Build Args and History Must Be Treated as Readable

Docker/BuildKit records Dockerfile commands, build options, material metadata, or attestations depending on version and config. Valuable for provenance audits, these records leak credentials if secrets flow through `ARG`/`ENV`/inline shell.

**Do not claim** secrets always appear in every history/provenance field of every builder. The sound rule is: **mechanisms exist that record those fields, so never pass secrets through fields not engineered for confidentiality**.

### 15.2. Inspecting Image Metadata (Handle Output Carefully)

In a lab VM with controlled dummy images:

~~~bash
# Replace <image-lab> with an authorized image.
docker image inspect <image-lab> \
  --format '{{json .Config.Env}}'

docker image inspect <image-lab> \
  --format '{{json .Config.Labels}}'

docker history --no-trunc <image-lab>
~~~

**Warning:** inspect/history output can display the very secret under investigation. Never paste raw output into chats, tickets, terminal recordings, or public CI logs. Report **affected field, leak class, evidence location, and redacted fingerprint**—never raw tokens.

### 15.3. Auditing Build Logs and Attestations

Check:

- Do verbosity/tracing flags print env vars or expanded commands?
- Do package managers print credentialed URLs or auth file contents?
- Does CI masking miss encoded, partial, or chunked output?
- Do attestations/provenance store unredacted build arguments or URLs?
- Are artifacts exported alongside logs/tars/caches, and who has read/retention rights?

Never disable provenance/SBOMs/logs to hide leaks—that blinds traceability. **Exclude secrets from metadata streams by design** while keeping redacted logs and controlled retention.

## 16. Hardening CI Runners: Secret Mounts Are Only as Strong as Their Host

### 16.1. Trust Boundaries to Evaluate

| Component | Review Question | Protection Direction |
|---|---|---|
| Repository/PR | Who can edit Dockerfiles/CI workflows? | Protected branches, code review, isolated release jobs |
| Runner | Do trusted and untrusted jobs share OS users/hosts? | Ephemeral/isolated runners, workload identities |
| Builder daemon | What permissions does BuildKit/socket hold? | Restrict owner/socket access; avoid shared rootful daemons |
| Secret provider | Who issues tokens; what scope and TTL? | Short-lived, read-only package/repo tokens, dynamic creds |
| Package registry | Are TLS, package names, hashes/digests verified? | Trusted indexes, lockfiles, signatures/checksums per policy |
| Cache | Which projects/tenants share caches? | Partition caches by trust boundary, audit exporters |
| Network | Where can build commands send secrets? | Egress policies/proxies, dependency allowlists |
| Logging | Who reads logs/artifacts/provenance? | Redaction, ACLs, retention |
| Signing/push | Are signing/push creds exposed inside `RUN`? | Keep outside Docker builds; dedicated release jobs |

### 16.2. Untrusted Pull Requests Must Never Receive Real Secrets

If a PR author edits a Dockerfile while the pipeline still mounts a private registry token, they can add a `RUN` step reading the BuildKit secret mount and posting it externally. **Temporary mounts cannot stop intentional exfiltration by build code permitted to read the secret.**

Design solutions:

1. Untrusted PR builds **receive zero real secrets** or only sandboxed dummy credentials.
2. Only reviewed workflows on protected refs access release secrets/builders.
3. Release pipelines never build unreviewed PR Dockerfiles using production signing/push credentials.
4. Code running inside `npm ci`, `pip install`, and install hooks counts as **code execution inside secret-bearing steps**.
5. Align builder egress and cache/artifact read permissions with your threat model.

### 16.3. Prefer Short-Lived Identities

Where supported, CI authenticates to artifact registries via workload identity/federation or short-lived tokens rather than static long-lived passwords. Even then, an active token remains a **secret while valid**; keep it out of Dockerfiles, history, and URLs, scoped strictly to reading specific packages or pushing/signing authorized releases.

### 16.4. Never Mount Docker Sockets into Routine Build Containers

Docker daemon sockets—especially rootful—provide near-root host APIs. Mounting sockets into containers running untrusted code grants broad image/volume/host control. **Rootless daemon sockets also require protection** as callers wield the host account managing that daemon.

Adopt organization-approved builder architectures, split build and release privileges, and never open socket mounts broadly just “to make CI work.”

## 17. Runtime Secrets: Never Solve Runtime Needs by Baking Secrets into Images

### 17.1. Example: App Needing Database Credentials at Runtime

If `orders-api` needs a database password only after starting, the Dockerfile must contain **no** real `ARG DATABASE_PASSWORD` or `ENV DATABASE_PASSWORD`.

~~~dockerfile
# Runtime image carries zero database credentials.
FROM gcr.io/distroless/static-debian12:nonroot
COPY --chown=0:0 ./dist/orders-api /orders-api
USER 65532:65532
ENTRYPOINT ["/orders-api"]
~~~

On Kubernetes, mount a policy-provisioned Secret:

~~~yaml
# Pod spec snippet: Secret already exists; never embed values in YAML.
spec:
  automountServiceAccountToken: false
  containers:
    - name: app
      image: registry.example.invalid/team/orders-api@sha256:<approved-digest>
      volumeMounts:
        - name: db-credential
          mountPath: /run/secrets/orders
          readOnly: true
  volumes:
    - name: db-credential
      secret:
        secretName: orders-api-db
~~~

**Illustrative snippet only**, not a standalone deployable manifest. Verify Secret existence, RBAC/namespace isolation, **non-root UID/GID file readability**, mount paths, rotation, and app reload logic. `automountServiceAccountToken: false` fits apps not calling the Kubernetes API; otherwise bind minimal ServiceAccount/RBAC scopes.

### 17.2. Mounted Secrets Are Not Magic

Any process permitted to read a Secret file can exfiltrate it if compromised. Enforce:

- Tight identity/service-account, RBAC, and Pod/container controls.
- Preventing secrets from printing in logs/traces or exceptions.
- Rotation support (app reload/restart hooks).
- Restricted network egress and external API scopes.
- Secrets managers / workload identities where architecture supports them.

**Never bake runtime secrets into Docker images** to simplify deployment; that forces every environment to share frozen credentials and blocks clean rotation.

### 17.3. Runtime `ENV` Has Valid Cases, Requiring Risk Review

Some software accepts secrets strictly via environment variables. When interfaces cannot change, runtime secrets may populate container env per policy—understanding who can inspect Pod/process metadata, read runtime envs, or capture logs. **Moving from image `ENV` to runtime env** keeps secrets out of image artifacts without granting total secrecy. Never treat Kubernetes Secret base64 encoding as encryption.

## 18. Build Checks, Scans, and Safe Verification

### 18.1. Inspecting Dockerfiles with Linters/Build Checks

Modern Dockerfile/BuildKit versions include checks like `SecretsUsedInArgOrEnv` flagging `ARG`/`ENV` keys whose names suggest secrets. Examples flagged:

~~~dockerfile
ARG AWS_SECRET_ACCESS_KEY
ENV API_TOKEN="hard-coded-value"
~~~

Notes:

- Checks rely on naming/syntax heuristics, causing **false positives** or **missing** harmless-sounding variable names hiding secrets.
- Never rely solely on linters, as `COPY .`, install scripts, package managers, and artifacts still leak secrets.
- Depending on Docker/Buildx version, use `docker build --check .` or CI linters after verifying support before gating.
- Combine secret scanning across source, dependency locks, images/layers, and CI artifacts under strict access/retention controls.

### 18.2. Three-Layer Verification Ladder

| Layer | What to Verify | Evidence | Limitation |
|---|---|---|---|
| **Source/build config** | Zero credentials in Dockerfile, `ARG`, `ENV`, `COPY`, build args | Code review, Dockerfile checks, `.dockerignore` | Does not inspect runtime script behavior |
| **Artifacts/build outputs** | Image config/history/layers, builder caches, logs, attestations clean | Redacted scanner/reviewer reports | Scanners may miss encodings/binaries |
| **Runtime** | Secrets injected per identity, absent from image, rotated | K8s/CRI audits, secret-manager logs, runtime policy | Compromised processes can still read granted secrets |

Never use real secrets to prove a scanner works; use **explicitly prefixed dummy values** in a lab VM and purge cleanly afterward.

### 18.3. Checking Layer History Before Pushing

~~~bash
# For lab artifacts; output may be sensitive—inspect only in secure environments.
docker history --no-trunc <image-lab>
docker image inspect <image-lab> --format '{{json .Config.Env}}'
docker image inspect <image-lab> --format '{{json .Config.Labels}}'
~~~

For BuildKit images, also inspect build attestations, exported caches, CI logs, and filesystem contents with approved scanners. **Never post raw history/config outputs when credentials are detected.**

### 18.4. Acceptance Criteria

Never mark PASS solely because a token is absent from `docker history`: it may still reside in layer blobs, caches, source, artifacts, logs, or encoded forms. Pass only when **secret delivery uses proper mounts/identities, build inputs are governed, artifacts pass scans/reviews, builders/CI are trusted, and credentials are managed**.

## 19. When Secrets Leak: Credential Lifecycle Response

### 19.1. Simulated Timeline

~~~text
08:00 Developer commits Dockerfile with ARG PRIVATE_TOKEN.
08:05 CI builds and pushes image digest A to internal registry.
08:10 CI log/history shows token exposure.
08:30 Another runner pulls digest A.
09:00 Security detects it; source is patched, yet tag still points to A.
~~~

**Never conclude the token is safe just because source was fixed.** Digest A may remain in registries, node caches, or scanner copies; build history, CI logs, caches, and Git history can still retain copies.

### 19.2. Priority Response Sequence

1. **Classify the credential:** token type, issuer, permissions, TTL, target systems, read/write/delete scope.
2. **Revoke or rotate immediately per playbook** to invalidate the leaked value. Replace long-lived keys with short-lived identities/tokens.
3. **Contain further spread:** halt pushes/rollouts of affected images, quarantine artifacts, tighten ACLs on logs/caches/artifacts without wiping forensic evidence.
4. **Trace leak path:** source commits/history, Dockerfiles, `ARG`/`ENV`/`RUN`, layer blobs, intermediate images, local/remote caches, CI logs, provenance, package manager configs, registry mirrors.
5. **Map exposure:** who holds pull rights on images/caches/logs, and which nodes/workloads pulled affected digests?
6. **Assess abuse:** inspect registry/cloud audits, access patterns, anomalies, and touched data/services—never assume “no logs means no access.”
7. **Fix root cause:** switch to BuildKit secret/SSH mounts or CI identities, fix `.dockerignore` and `COPY`, audit build scripts, harden workflows.
8. **Rebuild and ship clean digest:** emit fresh SBOM, scan, provenance/signature; verify clean across all inspection layers.
9. **Manage retention:** retire/quarantine old digests and purge caches/artifacts per policy once evidence is preserved and rollback impact checked.
10. **Postmortem:** add CI gates, alerts, owners, rotation checks, and dummy-data drills.

### 19.3. Deleting Images Does Not Revoke Credentials

**Never rely** on “deleting the tag/digest from registry” as sole remediation. Others may have pulled bytes, mirrored caches, or archived logs. Once exposed, **treat the secret as untrusted**, revoke/rotate across scope, and audit usage.

### 19.4. When Leaked Secrets Are Signing Keys or Cloud Credentials

Impact can span far beyond one repo: signing keys let attackers sign malicious artifacts looking authentic; cloud keys reach infrastructure outside CI. Playbooks must address **key revocation/identity trust policies, all artifacts signed during the exposure window, cloud API audits, blast radius, and required notifications**. Never silently purge signing logs or ignore released artifact versions.

## 20. Two Authentication Flows Often Confused: Git Context vs. `RUN`

### 20.1. Build Context Fetches Before Dockerfile Steps Run

When Docker builders fetch an authenticated **remote Git context**, BuildKit versions support pre-flight secrets like `GIT_AUTH_TOKEN` or `GIT_AUTH_HEADER` to fetch source. These authenticate **context retrieval**, distinct from secret mounts read inside `RUN`.

Never assume a token passed to fetch Git context automatically appears under `/run/secrets/...` in `RUN`; nor force tokens into Dockerfiles via `ARG GIT_AUTH_TOKEN`.

### 20.2. Before vs. During Build?

| Need | Timing | Preferred Mechanism | Required Controls |
|---|---|---|---|
| Fetch remote Git context | Prior to Dockerfile steps | Builder-supported pre-flight Git auth secret | Source URL, protected revisions, trusted CI/remote builder |
| `git clone` inside `RUN` | Inside build step | SSH mount/agent or scoped secret mount | Host-key checks, tight scope, cache/log audits |
| Install private npm/pip packages in `RUN` | Inside build step | Secret mount for package manager config | Locks/hashes, install-script review, zero token writes |
| Push image to registry | Post-build / output export | Build client/CI registry auth | Isolated push IAM, release jobs only |
| Sign image or emit attestations | Release phase | Dedicated CI signing identity | Signer trust, subject digest |
| Read database password | Post-deployment | Runtime secrets/workload identity | RBAC, rotation, filesystem/network policies |

**Avoid over-privileging:** jobs pulling private packages have zero reason to hold registry push/delete tokens or production image signing keys.

### 20.3. Remote Builders Are Part of the Threat Model

When building on remote hosts/clusters, secrets travel to the builder over tool-supported channels. **Encrypted secret transport does not make an untrusted builder trustworthy.** Verify remote builder identity, ACLs, auditing, tenant isolation, engine version, and cache exports before sending credentials.

## 21. Safe Practice Labs

Run in isolated lab VMs or CI sandboxes with Docker/BuildKit using **strictly fake tokens with zero real access**. Never print/copy live secrets for demos; never delete production images/caches to simulate incidents.

### Lab A — Classifying `ARG`/`ENV`

Inspect Dockerfile:

~~~dockerfile
FROM alpine:3.21
ARG APP_VERSION
ARG REGISTRY_PASSWORD
ENV APP_PORT=8080
ENV PAYMENT_TOKEN="test-value"
LABEL org.opencontainers.image.version="${APP_VERSION}"
~~~

**Questions:**

1. Which variable fits `ARG`?
2. Which variables **must never** enter `ARG`/`ENV` with real credentials?
3. Is `PAYMENT_TOKEN="test-value"` a real token? Why avoid leaving credential patterns like that anyway?
4. If the real token is needed only after container launch, how should it be delivered?

**Answer:** `APP_VERSION` is non-secret metadata; `APP_PORT` is normal config. `REGISTRY_PASSWORD` and `PAYMENT_TOKEN` are secret classes when live—never bake them into images. Dummy values leak zero live privileges yet **teach and propagate unsafe patterns** if copied toward production; move runtime tokens to secret managers/mounts.

### Lab B — Explaining Why Deleted Layers Still Retain Secrets

~~~dockerfile
# BAD EXAMPLE using dummy file in isolated lab.
FROM alpine:3.21
COPY toy-credential.txt /tmp/credential.txt
RUN cat /tmp/credential.txt > /root/package-auth
RUN rm -f /tmp/credential.txt /root/package-auth
CMD ["true"]
~~~

**Tasks:**

- Identify every layer that can hold the credential file.
- Explain why `rm` in the later layer is insufficient.
- List remaining risks across image history, caches, exported artifacts, and logs.
- Redesign using `RUN --mount=type=secret` and confirm the command writes no token to outputs.

**Hint:** `COPY`/`RUN` commit filesystem diffs; earlier layers can be distributed/cached. Later deletion merely masks files in the merged filesystem. Use powerless dummy tokens and keep lab images local.

### Lab C — Fixing an Insecure npm Dockerfile

Input:

~~~dockerfile
ARG NPM_TOKEN
RUN echo "//registry.example.invalid/:_authToken=$NPM_TOKEN" > /root/.npmrc
RUN npm ci
RUN rm -f /root/.npmrc
~~~

**Deliverables:**

1. Write `RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true ...`.
2. Write build CLI invocation `--secret id=npmrc,src=<CI-file>`.
3. Specify protections keeping `.npmrc` out of build context and copied artifacts.
4. Describe checks on lifecycle scripts, caches, and logs.
5. Verify the final stage carries only runtime dependencies and zero auth files.

**Hint:** never merely convert `NPM_TOKEN` to `ENV`; eliminate the token flow from the Dockerfile entirely using CI-provisioned temp files and verify package-manager behavior.

### Lab D — Fixing pip with a Private Index

Given:

~~~dockerfile
ARG PIP_INDEX_URL
RUN pip install --index-url "$PIP_INDEX_URL" -r requirements.txt
~~~

**Questions:** Why is a credentialed URL a secret? What mounted file replaces it? When the builder builds wheels and copies them to final, what leak paths remain?

**Answer:** URLs surface in `ARG`/logs/process argv. Temporarily mount a pip config inside `RUN`, enforce package hashes/lockfiles, and audit wheels/configs/caches/logs. Never copy the whole builder home directory to final. Native extensions still require compatible runtime libraries in final.

### Lab E — SSH Keys and Host-Key Verification

A team writes:

~~~dockerfile
COPY id_ed25519 /root/.ssh/id_ed25519
RUN GIT_SSH_COMMAND='ssh -o StrictHostKeyChecking=no' \
    git clone git@git.example.invalid:team/private.git /src/private
~~~

**Task:** identify **two independent mistakes** and design the replacement.

**Answer:** (1) baking the private key into layers; (2) disabling SSH host verification. Use BuildKit SSH mounts with minimally scoped agents/keys, verified/pinned host keys from trusted channels, and commit/revision verification. Never print private keys to logs or commit them.

### Lab F — Testing the Limits of Secret Mounts

A builder has:

~~~dockerfile
RUN --mount=type=secret,id=repo_token,required=true \
    ./scripts/download-private-package.sh /run/secrets/repo_token
~~~

The script holds read rights to the token, and a PR change inserts code printing the token into build output.

**Questions:**

1. Does BuildKit automatically block the script from reading and exfiltrating the token?
2. Why must unreviewed PRs never receive real secrets?
3. How should workflow edits, runners, network egress, and dependency scripts be governed?
4. If the token leaks, in what order do revoke/quarantine/investigate/rebuild happen?

**Answer:** Temporary mounts only stop **automatic layer persistence**; they cannot stop valid reads/exfiltration by processes granted access. Never execute untrusted code inside secret-bearing steps; enforce protected workflows, short-lived tokens, and isolated builders.

### Lab G — Secret Location Matrix

Classify each location:

| Location | Suitable for Real Secrets? | Rationale to State |
|---|---|---|
| `ARG PRIVATE_TOKEN` | No | Not confidential; leaks to metadata/history/provenance |
| `ENV PASSWORD=...` in Dockerfile | No | Image config retains value |
| `COPY .env` into builder | No | Layers/context/cache |
| `RUN --mount=type=secret` | Conditional | Temporary mount; process can still copy/print/send |
| `RUN --mount=type=ssh` | Conditional | Agent forwarding, repo/host trust, runner isolation |
| Build client registry push auth | Conditional | CI identity, least privilege, never passed inside Dockerfile |
| Kubernetes Secret volume | Conditional | RBAC, permissions, node security, rotation |
| Reviewed public CA cert | Usually not secret | Integrity/trust matters more than confidentiality |

**Follow-up:** specify who can read each location and how long secrets survive there. Strong answers describe **trust boundaries**, not bare Yes/No ticks.

### Lab H — Creating a Safe Image Verification Plan

A team releasing `orders-api` wants to prove zero secrets leaked. Complete the table:

| Surface | Inspection Method | Expected Outcome | Owner |
|---|---|---|---|
| Source/Dockerfile | Code review + linter | Zero credentials in `ARG`/`ENV`/`COPY`/`RUN` | |
| Build context | `.dockerignore` and `COPY` allowlist | Zero live configs/keys | |
| CI credentials | Secret provider + IAM | Read-only, short TTL, protected workflows | |
| BuildKit mounts | Inspect Dockerfile and redacted logs | Secrets scoped strictly to needed `RUN`s | |
| Image config/history | Inspect lab artifact | Zero stored tokens/values | |
| Filesystem/layers | Policy-compliant scanner | Zero tokens/pems/private configs | |
| Caches/provenance/logs | Scoped audits and scans | Zero exported/persisted credentials | |
| Runtime | Secret mounts/identities | Zero secrets inside image | |
| Incident readiness | Revoke/rotate drills | Assigned owners, SLAs, audit logs | |

**Outcome:** assign PASS/FAIL/UNKNOWN strictly from evidence—never mark PASS solely because one tool reported “no findings.”

### Lab I — Released Credential Drill

Suppose a live package-pull token entered `ARG`, and Image A pushed to registry, ran on two CI runners, and deployed to a staging Pod.

**Task:** draft a playbook covering:

1. Credential scope/TTL triage; immediate revocation/rotation.
2. Auditing builders/caches, registries/mirrors, logs, git history, CI artifacts, and runtime nodes.
3. Assigning owners, restricting evidence access, and recording UTC timestamps.
4. Rebuilding digest B from the fixed pipeline and verifying all evidence.
5. Migrating staging to digest B and blocking A from future deployment.
6. Reviewing registry/cloud logs for unauthorized token activity.

**Never use real tokens in labs.** During real incidents, prioritize containment and investigative hygiene over pasting credential strings into tickets.

## 22. Reference Design: Safer Pipeline for `orders-api`

### 22.1. Technical and Security Requirements

A team building a Node.js API needs to:

- Fetch dependencies from a private npm registry.
- Build JS bundles and run non-root in the final image.
- Connect to a database at runtime via deploy-time secrets.
- Sign images and emit SBOMs/provenance per policy.
- Accept registry releases strictly from protected workflows.
- Keep tokens out of Dockerfiles, images, exported caches, and logs.

### 22.2. Separating Privileges Across the Lifecycle

~~~mermaid
flowchart TD
    A["Protected source + lockfile"] --> B["CI build runner"]
    C["Read-only short-TTL package token"] --> D["BuildKit secret mount in npm ci"]
    B --> D
    D --> E["Build/runtime artifact"]
    E --> F["Image scan + SBOM + provenance"]
    F --> G["Registry push by dedicated release identity"]
    G --> H["Digest verify/sign/admission"]
    H --> I["Non-root container"]
    J["Runtime DB secret / workload identity"] --> I
    I --> K["Logs, runtime monitoring, rotation"]
~~~

Separate three principals: **CI package fetcher**, **CI release pusher/signer**, and **runtime app reading DB secrets**. Credentials from (2) and (3) never belong inside Dockerfile `RUN` instructions.

### 22.3. Auditable Pipeline Steps

| Step | Key Control | Evidence |
|---|---|---|
| Prepare | Protected workflows, code review, pinned bases/deps | VCS commit/review + build definition |
| Issue package auth | CI generates short-lived npmrc/identity on runner | Issuer/scope/TTL; zero values logged |
| Build | `--secret id=npmrc`, isolated builder, `.dockerignore`, `COPY` allowlist | Build config and secret mount review |
| Verify | Source, layer, image config, cache/log/provenance scans | Scoped scan reports noting limits |
| Publish | Image index/manifest digest, SBOM, signature, provenance | Release record bound to digest |
| Deploy | Digest pinning, non-root, runtime secrets, network policies | Pod spec + observed `imageID` |
| Operate | Secret rotation, CVE advisories, audits, monitoring | Runbooks and runtime telemetry |

**Acceptance rule:** a green CI build is **insufficient**. Prove secrets only enter where needed, final images hold zero credentials, runtimes inject secrets under least privilege, artifacts release from trusted identities, and revocation plans exist.

### 22.4. When Pipelines Need Zero Build Credentials

Whenever feasible, prefer requiring no secrets at build time: dependencies mirrored/allowlisted internally via builder workload identity or offline builds from pre-vetted packages. Never add tokens just because online Dockerfile snippets show them.

**Minimizing steps touching secrets** shrinks leak risk. Splitting private artifact fetches into a dedicated CI step, verifying digests, and passing **non-sensitive verified outputs** into build context often works well—provided outputs stay credential-free, CI artifacts/caches remain access-controlled, and integrity checks run cleanly.

## 23. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| “`ARG` doesn't stay in final `ENV`, so tokens are safe there.” | `ARG` is not secret; history/provenance/logs/commands can expose it. |
| “`ENV` disappears when containers stop.” | Dockerfile `ENV` persists in image config distributed with the image. |
| “Deleting credentials with `RUN rm` scrubs them cleanly.” | Earlier layers, caches, and metadata can retain bytes. |
| “Multi-stage always erases all builder secret traces.” | Caches, logs, provenance, intermediate artifacts, or wide copies still leak. |
| “BuildKit secret mounts stop malicious build code from stealing tokens.” | Processes permitted to read secrets can still transmit or write them out. |
| “Secret mounts always re-run steps when tokens rotate.” | Secret contents typically do not enter cache keys; govern caches and integrity. |
| “`--mount=type=cache` works like a secret mount.” | Caches retain reusable state; never use them as private secret delivery. |
| “CI log masking suffices even with tokens in build args.” | Masking has gaps; eliminate tokens from args and metadata entirely. |
| “Tokens in HTTPS URLs stay hidden from hosts.” | URLs surface in argv, logs, git configs, and local metadata. |
| “Git private keys can be `COPY`'d and deleted afterward.” | Keys persist in earlier layers, build contexts, or caches. |
| “Disabling SSH host-key checks is harmless since keys stay hidden.” | Unverified servers invite MITM tampering. |
| “`.dockerignore` is a secret vault.” | It trims context only; it never replaces secret stores or rotation. |
| “Zero scanner findings prove complete cleanliness.” | Coverage, encodings, and off-image caches/logs get missed. |
| “Runtime secrets via `ENV` are 100% secure.” | Env vars are readable by runtime/process actors; enforce RBAC and rotation. |
| “Kubernetes Secret base64 counts as encryption.” | Base64 is encoding only; enforce storage encryption, RBAC, node/transport controls. |
| “Rootless Docker makes baked layer secrets unreadable.” | Anyone pulling images/caches/registries reads artifacts; rootless isolates a different boundary. |
| “Deleting images from registries fixes leaked tokens.” | Bytes may already be pulled/cached; prioritize revoke/rotate and investigation. |
| “Short-lived tokens need no protection.” | While active, tokens remain exploitable; scope tightly and monitor. |
| “Skip provenance so build arguments stay secret.” | Strip secrets from build args while keeping provenance under tight ACLs. |
| “Secret scanners replace code reviews.” | Scanners are one layer; review fetch logic, lifecycle scripts, and CI trust boundaries. |

## 24. Acceptance Checklist for Secret-Free Dockerfiles and Pipelines

- [ ] Classify build-time, runtime, and signing/publishing credentials; issue strictly where required.
- [ ] Zero real tokens/passwords/private keys in source, Dockerfiles, `ARG`, `ENV`, inline `RUN`, or `LABEL`.
- [ ] Zero `--build-arg` values or URLs carrying real credentials in CI logs, process argv, or build configs.
- [ ] Use BuildKit `type=secret`/`type=ssh` cleanly per supported versions when private packages are needed.
- [ ] Secret mounts set `required=true` to fail closed if missing; target paths readable only by needed processes.
- [ ] Never copy or print secret mounts into image files, logs, persistent package configs, or artifacts.
- [ ] `.dockerignore` excludes `.env`, SSH keys, npm/pip/auth configs, and backups; verified against real context.
- [ ] Dockerfiles use allowlisted `COPY` where practical without bringing builder homes/caches/test files to final.
- [ ] Multi-stage separates compilers/toolchains from runtime artifacts; intermediate/exported caches audited.
- [ ] Never install dependencies from untrusted sources inside `RUN` steps holding broad credentials.
- [ ] Private dependencies enforce lockfiles/hashes/digests plus TLS/SSH server identity checks.
- [ ] Release CI runs solely from protected sources/refs with reviewed Dockerfiles/workflows.
- [ ] Untrusted PRs lack read rights on production package, signing, or push secrets.
- [ ] Builders/caches isolated by trust boundary; host Docker sockets never exposed to untrusted jobs.
- [ ] Credentials carry least privilege, short TTLs, owners, and rotation/revocation plans.
- [ ] Builder logs, history, image config, provenance, cache exports, and CI artifacts scanned/redacted/retained per policy.
- [ ] Never publish raw inspect/history dumps while investigating real secret leaks.
- [ ] Dockerfile build checks/linters paired with code reviews and image/secret scanners.
- [ ] Final images digest-pinned, CVE/SBOM-scanned, signed/provenanced, and free of credential files.
- [ ] Runtime secrets supplied via secrets managers/identities rather than baked into images or shared across environments.
- [ ] App runs non-root with compatible secret path ownership, restricted capabilities, network, and metadata access.
- [ ] Missing/expired secret error handling and rotation tested without hard-coded fallback passwords.
- [ ] Incident runbooks prioritize revoke/rotate first, artifact/cache/log audits, and clean digest rebuilds.
- [ ] Tested with **powerless dummy tokens**; reports state exact verification scope and remaining uncertainties.

## 25. Pre-Release Dockerfile Review Workflow

A concise, evidence-driven review follows:

1. **Inventory credentials:** which build steps and runtime apps need auth, whose identities, scopes/TTLs, and purposes?
2. **Flag risky sinks:** `ARG`, `ENV`, `RUN`, `COPY`, `ADD`, package managers, shell scripts, artifact/cache exporters.
3. **Evaluate execution trust under secrets:** Dockerfiles, npm lifecycle scripts, pip/build hooks, Git hooks/plugins, remote builders, network egress.
4. **Substitute proper delivery:** CI credential provider → secret/SSH mounts or engine-supported pre-flight auth; reserve runtime auth for deployment.
5. **Constrain filesystem/context:** `.dockerignore`, allowlisted `COPY`, multi-stage, excluding builder homes and generated secrets.
6. **Verify builds:** linters/build checks, image inspect/history, SBOM/secret scans, CI log/artifact/cache reviews, provenance.
7. **Verify releases:** signature/provenance subjects match digest, registry IAM/policies, non-root runtime, proper secret mounts.
8. **Verify incident readiness:** who revokes credentials, who quarantines images, and where cached copies might linger?

### 25.1. Quick Decision Table

| Need | Use | Avoid |
|---|---|---|
| Record image version/revision | Non-secret `ARG` + OCI `LABEL` from CI | Putting auth tokens in `ENV` for provenance |
| Fetch private npm packages | `RUN --mount=type=secret` with CI-issued `npmrc` | `ARG NPM_TOKEN` + `RUN echo` into layer |
| Fetch private Python packages | `RUN --mount=type=secret` with `pip.conf` | Build args holding passworded URLs |
| Clone private Git repo | `RUN --mount=type=ssh` or supported auth secrets | `COPY`ing SSH private keys and disabling host verification |
| Private Git build context | Builder-supported pre-flight Git auth | Embedding credentials in logged Dockerfiles/URLs |
| Push/sign images | Dedicated CI release creds outside Dockerfile | Granting push/sign rights to all `RUN` steps |
| App database connections | Runtime Secrets / workload identity | Baking passwords via Dockerfile `ENV` |
| Check for leaks | Multi-layer checks + scanners + reviews | Running `ls` only inside final containers |
| Secret exposed | Revoke/rotate, contain, audit, rebuild | Deleting in a later layer or deleting tags alone |

## 26. Summary

**Secrets must be delivered just-in-time, minimally scoped, and excluded from container images.** `ARG` parameterizes builds; `ENV` writes persistent image configuration; `RUN`, `COPY`, and build scripts leave traces across filesystem layers, history, logs, caches, and artifacts. Typing `rm` or adopting multi-stage builds alone never guarantees a credential avoided persistence.

Stronger engineering practices:

- **Redesign build flows** so tokens appear strictly at authenticated steps via BuildKit `secret`/`ssh` mounts or supported identities.
- **Protect code and hosts reading secrets:** protected CI workflows, dependency integrity, builder isolation, controlled egress, and partitioned caches.
- **Keep runtime secrets out of images** via secret managers/mounted volumes/workload identities, alongside non-root apps and RBAC/network controls.
- **Measure and audit** image config/history/layers, builder caches, provenance, CI logs, and artifacts without spreading exposed tokens during inspection.
- **Revoke immediately on leaks**, scope blast radius, rebuild clean digests, and record incident evidence.

In **DEVSECOPS_CONTAINER_SECURITY**, keeping secrets out of Dockerfiles links supply-chain and runtime security together. **“No secret visible in the running container” does not equal “no secret ever touched artifacts or pipelines.”** Always ask: *Who can read it, when, for how long, via which channel, and where might copies remain?*

## Official References

1. [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): BuildKit secret mounts, SSH mounts, and Git auth for remote contexts.
2. [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `ARG`, `ENV`, `RUN --mount`, `COPY`, and Dockerfile syntax.
3. [Docker — Build checks](https://docs.docker.com/build/checks/): Dockerfile validation, including secret warnings in `ARG`/`ENV` per supported version.
4. [Docker — SecretsUsedInArgOrEnv build check](https://docs.docker.com/reference/build-checks/secrets-used-in-arg-or-env/): why `ARG`/`ENV` are unsuitable for secrets.
5. [Docker — Build context](https://docs.docker.com/build/concepts/context/): how builders ingest context and evaluate `.dockerignore`.
6. [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): separating build and runtime stages.
7. [Docker — Build cache optimization](https://docs.docker.com/build/cache/optimize/): cache mounts, cache exporters, and trade-offs.
8. [Docker — Build attestations](https://docs.docker.com/build/metadata/attestations/): provenance/SBOM and build metadata.
9. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret objects, mounted secrets, runtime usage, and security caveats.
10. [Kubernetes — Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): access control, secret governance, and best practices.
11. [OWASP — Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html): related container hardening principles.
12. [SLSA](https://slsa.dev/): build trust models, provenance, and supply-chain threats.
13. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): protecting images, registries, container runtimes, and hosts.

> **Implementation note:** BuildKit/Buildx parameters, Dockerfile build checks, mount semantics, provenance exports, registry caches, and Kubernetes Secrets depend on tool/OS/runtime versions. Hostnames, tokens, and paths here are **educational examples** containing zero live credentials. Check documentation for your production versions, builder/runner privileges, secret-reading code, rotation paths, and rollback plans before deploying.
