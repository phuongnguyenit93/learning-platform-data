# Scanning for Sensitive Data in Build Context and Layer History

A development team packages an application using a Dockerfile:

```dockerfile
FROM alpine:3.21
COPY . /app
RUN rm -f /app/.env
```

They assume the `.env` file is no longer in the container, so nothing leaked. Yet the file may **already reside in the layer created by `COPY`**, while `RUN rm` merely records a deletion in a subsequent layer. When the image is saved as an archive, shared via a registry, or inspected by someone with artifact access, the original data remains at risk of recovery. Likewise, passing passwords through `ARG`, `ENV`, or `RUN` commands can leave data behind in image config, metadata, build history, caches, provenance, or build logs.

This lesson belongs to the **Supply Chain Security** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. While working with Docker Engine, images/layers, Dockerfiles, BuildKit, Compose, resource limits, and security operations, learners must protect not only running containers, but also **all inputs and outputs of the image-creation pipeline**.

Objectives: identify sources of sensitive data, explain accurately why a secret can persist outside the final filesystem, organize scanning of build contexts and images/history/caches, apply `.dockerignore` and BuildKit secret mounts properly, and know how to **revoke credentials and regenerate clean artifacts** when a leak occurs.

**Key principle:** failing to find a secret in the final filesystem, in `docker history`, or in a single scanner's output **does not prove** the secret never entered the build context, layers, caches, build logs, or registry.

## 1. What constitutes “sensitive data” in a Docker build pipeline?

Secrets are not limited to passwords inside `.env`. Inside a build context, repository, CI workspace, or artifact, you may encounter:

| Category | Examples | Risk if leaked into image/build cache |
| --- | --- | --- |
| Passwords and tokens | Database passwords, OAuth tokens, API keys | Unauthorized access to services |
| Private keys | SSH private keys, TLS private keys, signing keys | Impersonation, decryption, or artifact signing |
| Cloud credentials | IAM access keys, service account JSON, kubeconfig | Cloud/cluster takeover |
| Package registry credentials | `.npmrc`, `.pypirc`, `.netrc`, credential-bearing Maven settings | Unauthorized package downloads/publishes |
| CI/CD accounts | Deploy tokens, registry push credentials | Altering images/tags or pipelines |
| Customer data | Database dumps, reports, backup files, PII | Data exposure and compliance violations |
| Internal configuration | Internal URLs, network diagrams, admin endpoints | Aids reconnaissance/attacks |
| Signing/release artifacts | Certificate bundles with private keys, signing materials | Forging release provenance |
| Temporary files | Shell history, debug logs, crash dumps | Accidentally printed secrets |

A file named `config.json` is not automatically a secret; a `.txt` file can hold a private key. Therefore, scanning must combine **filename**, **content**, **format**, **credential patterns**, **entropy**, and **usage context**.

**Note:** secret scanners produce false positives and false negatives. A verification workflow is needed rather than assuming every regex match is a live credential.

## 2. The build context is the first leakage surface

The command:

```bash
docker build -t example/app:dev .
```

uses `.` as the **build context**. With a local filesystem context, Docker/BuildKit treats files permitted by ignore rules as inputs available to instructions like `COPY` and `ADD`.

```mermaid
flowchart TD
    REPO["Working tree / CI workspace"] --> IGN["Filter by .dockerignore and context rules"]
    IGN --> CONTEXT["Build context accessible to builder"]
    CONTEXT --> COPY["COPY / ADD"]
    CONTEXT --> RUN["Build steps, tools, and package managers"]
    COPY --> LAYERS["Image layers"]
    RUN --> LAYERS
    RUN --> CACHE["Build cache / intermediate stages"]
    LAYERS --> IMAGE["Final image, archive, registry"]
    CACHE --> EXPORT["Local or remote cache export"]
    IMAGE --> DEPLOY["Deployed container"]
```

If a developer runs:

```bash
docker build -f docker/Dockerfile .
```

the context is still **the trailing dot**, not automatically the `docker/` subdirectory containing the Dockerfile. A file `secrets/prod.env` under the repository root can enter the context if unexcluded, even though the Dockerfile sits in a subfolder.

### Build context presence does not mean every file appears in the final image

Distinguish three facts:

1. A file **present in the context**: the builder can access it via context mechanisms.
2. A file **`COPY`/`ADD`ed into a layer**: its contents can become part of artifact history.
3. A file still **visible in the final container filesystem**: shows only the state after all layers are applied.

These are three distinct checkpoints. BuildKit can optimize file transfers on demand rather than always shipping every byte of the context upfront; however, **never rely on transfer optimizations as a security boundary**. Keep secrets out of the context altogether unless strictly required.

### Compose also has a build context

```yaml
services:
  api:
    build:
      context: .
      dockerfile: docker/Dockerfile
```

Here, context is the project directory per Compose path rules. Thus a valid Compose config **does not guarantee** the builder receives only files inside `docker/`.

## 3. Leakage paths from context to artifact

Data leaks happen through multiple mechanisms:

```mermaid
flowchart LR
    S["Secret in source / CI"] --> A["COPY/ADD"]
    S --> B["ARG/ENV"]
    S --> C["RUN command / scripts"]
    S --> D["Build logs"]
    A --> L["Image layers"]
    B --> M["Image config, history, metadata"]
    C --> L
    C --> H["Build cache / outputs"]
    D --> LOG["CI logs/artifacts"]
    L --> REG["Registry and image archives"]
    M --> REG
    H --> RC["Cache exports and builder store"]
```

| Leak path | Example | Where to inspect |
| --- | --- | --- |
| `COPY . .` | Copies `.env`/`.npmrc` into image | Layers, final FS, archives |
| `ADD` local artifact | Adds an archive holding sensitive configs | Extracted files, layers |
| `ARG SECRET=...` | Build arg holds a real token | History, metadata/provenance, logs/caches |
| `ENV TOKEN=...` | Persists in image config | `docker image inspect`, container env |
| `RUN echo ...` | Prints secret to stdout or writes to file | Build logs, layers, caches |
| `RUN curl -u user:pass` | Credentials embedded in command/arguments | Build commands/history, processes/logs |
| Package manager config | Registry token in `.npmrc` | Intermediate layers, caches, package logs |
| Multi-stage builder | Build stage retains credentials | Local/remote build caches, wrong export target |
| CI debug output | Prints full env/build args | CI log/artifact retention |
| Registry/cache exporter | Pushes artifacts or intermediate caches remotely | Registry ACLs, retention, access logs |

Even if the final container runs non-root with a read-only rootfs, a **secret leaked into the image** remains a supply-chain incident. Runtime hardening does not scrub data out of the artifact.

## 4. What do Docker image layers store? Why doesn't `RUN rm` erase prior traces?

A typical container image consists of **filesystem layers** plus image configuration and metadata. Each Dockerfile instruction can generate filesystem or config changes depending on the build.

Example:

```dockerfile
FROM alpine:3.21
COPY lab-token.txt /tmp/lab-token.txt
RUN rm -f /tmp/lab-token.txt
CMD ["sh"]
```

Interpretation:

```text
Base image
  ↓
Layer A: adds /tmp/lab-token.txt with contents
  ↓
Layer B: records deletion of /tmp/lab-token.txt (whiteout)
  ↓
Final filesystem: /tmp/lab-token.txt is not visible
```

When layers are applied bottom-up, the deleted file no longer shows in the **merged view**. However, **Layer A still carries the original file bytes** if exported into the final image. Anyone holding the image archive or read access to layer blobs can inspect data remaining in that layer.

**Why?** Layers are reusable content-addressed objects, not a single mutable disk edited in place. The `RUN rm` step does not go back and overwrite the contents of an earlier layer.

### Distinguish another case

If a file is created and deleted **within the exact same `RUN` instruction before the layer filesystem is committed**, its contents might not appear in the resulting filesystem layer. Still, never treat this as a safe way to handle secrets:

- Command text and build logs can still retain the data.
- Build caches, intermediate outputs, or tools inside `RUN` can write secrets elsewhere.
- A future Dockerfile edit can accidentally split commands or create a new file.
- CI/attestations/provenance can record certain build parameters.
- The secret might already sit in the source context or an intermediate stage.

**Right approach:** keep secrets out of layers from the start; use dedicated builder secret mechanisms when truly needed.

## 5. What `docker history` shows and does not show

To inspect image history:

```bash
docker image history example/app:dev
```

You can pass:

```bash
docker image history --no-trunc example/app:dev
```

`--no-trunc` reveals more of the command/history strings stored in image metadata. This is useful evidence for catching signs such as:

- `RUN echo ...` containing sensitive config strings.
- Build commands containing `--password=...` or credential-bearing URLs.
- Overly broad `COPY` steps or `ADD` archives of unclear origin.
- A `RUN rm` instruction appearing right after a risky copy step.

**Important limitation:** history **is not a full file listing of every layer**. If history only shows `COPY . /app`, it may never mention `lab-token.txt` even though that file's bytes sit inside the layer. Thus, a clean history check **does not prove** the artifact is secret-free.

### Image configuration matters too

```bash
docker image inspect example/app:dev
```

Fields to inspect where authorized:

```text
.Config.Env
.Config.Labels
.Config.Cmd
.Config.Entrypoint
.Config.User
.RootFS.Layers
```

Example using config inspection to catch `ENV` secret leaks:

```dockerfile
ENV API_TOKEN=TRAINING_ONLY_NOT_A_REAL_SECRET
```

The dummy token in this example persists as an image environment variable and appears via inspect, even though no `.env` file exists.

**Never run `docker image inspect` on a production artifact and print the full output to public CI logs.** It may contain unredacted credentials or internal information.

## 6. `.dockerignore`: shrinking which files enter the build context

For a local build context, place `.dockerignore` at the **root of the build context** per Docker configuration:

```text
project/
├── .dockerignore
├── Dockerfile
├── src/
├── .env
├── .git/
├── .npmrc
└── secrets/
```

A starter `.dockerignore` template:

```dockerignore
.git
.env
.env.*
secrets
*.pem
*.key
*.p12
*.pfx
*.kubeconfig
id_rsa
id_ed25519
*.log
*.dump
*.sql
node_modules
.venv
__pycache__
dist
```

This template **must be tailored to the project**: sometimes `dist` is the primary output to copy, or `.sql` holds legitimate migration scripts. Never blindly copy ignore rules and break builds without assessing impact.

### `.dockerignore` is not a secret scanner

It relies on **filename pattern rules**, without inspecting actual file content. A token could sit inside `config.txt`, `.js` source, a README, or inside an archive unmatched by patterns.

Furthermore, `.dockerignore` does not erase secrets that:

- Were already committed in Git history.
- Were used in an earlier build.
- Were supplied via `ARG`, `ENV`, or CI debug output.
- Already appear in pushed image layers/caches.
- Were copied via a different context or pipeline-generated files.

Therefore, combine **ignore rules + scanning + reviews + artifact verification**, never ignore rules alone.

### Dockerfile-specific ignore files

Docker supports per-Dockerfile ignore files on compatible environments/versions—for example, a Dockerfile named `build.Dockerfile` can have `build.Dockerfile.dockerignore` in the same directory. Precedence and file placement rules must be checked against your standardized builder/version.

Do not assume a root `.dockerignore` always governs every `docker build -f ... CONTEXT`. What decides is the **specified build context** and the ignore rules actually applied.

## 7. Do not confuse “secret absent from context” with “secret absent from Git”

An `.env` file ignored from the build context can still:

- Have been committed in a prior commit and remain in Git history.
- Sit in the CI workspace or artifact cache.
- Be printed in pipeline debug logs.
- Be injected into the build via environment variables or CLI flags.
- Be bundled inside dependency sources downloaded at build time.

Hence two scanning perspectives are needed:

| Scope | Question | Tools/methods |
| --- | --- | --- |
| Working tree and build context | Are sensitive files or tokens in current content? | Filesystem secret scanners, ignore rule checks |
| Repository history | Was a credential ever committed? | Git-aware secret scanners, commit diff reviews |
| Dockerfile/CI config | Do build args, `ENV`, or commands carry secrets? | Policy/linting, reviews |
| Final image filesystem | Do secrets appear in visible files? | Image secret scanners |
| Layer archives and metadata | Do secrets exist in old layers, config, or history? | Layer-aware/offline inspection, history |
| Build caches and intermediate stages | Were secrets ever written to caches/exports? | Cache inventory, access reviews, targeted audits |
| Registry/CI outputs | Which artifacts or logs were published? | Registry/CI inventories, audit logs |

No single tool automatically covers all of these scopes completely.

## 8. Lifecycle of a credential inside a build pipeline

A secret can pass through more places than expected:

```mermaid
flowchart TD
    CREDS["Credential in secret store / local workspace"] --> CI["CI runner"]
    CI --> CONTEXT["Build context"]
    CI --> ARGS["Build arguments / scripts / env"]
    CONTEXT --> BUILD["Dockerfile build"]
    ARGS --> BUILD
    BUILD --> CACHE["Builder cache"]
    BUILD --> IMG["Image + config + layers"]
    BUILD --> LOGS["CI build logs"]
    CACHE --> REM["Cache exporter / registry"]
    IMG --> REG["Image registry"]
    REG --> RUN["Deployment"]
    LOGS --> OBS["Log retention / artifacts"]
```

For every step, know **where it is stored**, **who has read access**, **retention**, **how to revoke credentials**, and **how to destroy affected artifacts**.

A secret **active for only a few seconds at build time** can still become a long-term incident if a build step writes it into an image layer that gets pushed to a registry retaining images for years.

## 9. Scanning before building: the earlier, the better

Integrate sensitive-data checks at a minimum of three points:

1. **Developer workstation/pre-commit:** avoid accidental commits.
2. **Pull request/CI:** scan working trees, Git history/diffs, and build configs before granting registry credentials.
3. **Before image push:** scan artifacts, metadata, and potential post-build secret locations.

### Basic check types

- Sensitive filenames: `.env`, `.npmrc`, `id_rsa`, backups, dumps.
- Regexes for PEM private keys and common token/credential formats.
- High-entropy strings with strong contextual signals.
- Credential detectors supporting provider-specific rules.
- Checking Dockerfiles for `ARG`/`ENV` carrying secrets.
- Checking for `COPY . .` or overly broad contexts.
- Verifying sources are properly excluded by `.dockerignore`.
- Checking dependency/package manager configs do not write tokens to outputs.

**False positive**: a dummy string in a unit test or documentation that resembles an API key.

**False negative**: an encoded, split, archived, or non-standard token evading detectors.

Do not dismiss either as simply a broken tool; design triage workflows and tuned rules accordingly.

## 10. Using secret scanning tools: choosing the right scan mode

Common practical tools include **Gitleaks**, **Trivy secret scanning**, **TruffleHog**, and internal policy tools. CLI flags, detector sets, and archive/layer scanning capabilities vary by version.

### Example: scanning Git history with Gitleaks

On versions supporting the `git` subcommand:

```bash
gitleaks version
gitleaks git --help
gitleaks git --redact .
```

`--redact` is worth considering to suppress printing raw secret values in output on supporting versions. Older versions may use `detect` or other options, so check `--help` on your **organizationally pinned version** before placing it in CI.

### Example: scanning the filesystem with Trivy

```bash
trivy version
trivy fs --scanners secret --exit-code 1 .
```

Depending on version/mechanism, a non-zero exit code halts the pipeline when findings match policy. **Verify exact version, severity/rule settings, and behavior**, as not all findings carry identical risk.

### Example: scanning an image

```bash
trivy image --scanners secret --exit-code 1 example/app:dev
```

This command checks for sensitive data within the image scope supported by that tool/version. **Do not assume it scanned every old layer, every cache, every intermediate stage, or every registry artifact.** Some scanners focus on the merged filesystem; add dedicated **layer-aware auditing** when suspecting secrets were `COPY`ed and `RUN rm`ed.

### Rules for handling scan results

- Never print raw credentials in PR comments or public CI logs.
- Record **file path, detector type, rule ID, severity, and a protected fingerprint**, never distributing the token value.
- Re-scan after remediation.
- Never add broad allowlists just to turn the pipeline green.
- If a real credential is found, **revoke/rotate immediately per incident workflow** rather than merely deleting the source line.

**Note:** the tools above are examples; this lesson does not require installing or running them on unapproved production hosts.

## 11. Reading a Dockerfile as a security review

When reviewing a Dockerfile, ask not only “does the image build?” but **which step could carry secrets into the artifact**.

Problematic example:

```dockerfile
FROM alpine:3.21

ARG REGISTRY_TOKEN
ENV REGISTRY_TOKEN=$REGISTRY_TOKEN

COPY . /app
RUN echo "$REGISTRY_TOKEN" > /app/token.txt
RUN rm -f /app/token.txt
```

Issues:

1. `ARG REGISTRY_TOKEN` passes a secret via a mechanism **not intended for secrets**.
2. `ENV` puts the value into **image configuration**, potentially surviving into the final image.
3. `COPY .` can bring along `.env`/credentials if the context is unfiltered.
4. Writing the file places the secret in a filesystem layer; deleting it afterward leaves the old layer intact.
5. Commands/metadata/logs/caches can also preserve traces of the value.
6. Anyone authorized to read the artifact/registry can extract unintended data.

**Do not run this Dockerfile with a real token.** It is an anti-pattern illustrating risk.

### Review checklist questions

| Location | What to ask |
| --- | --- |
| `FROM` | Does the base image come from a trusted source/digest? |
| `ARG` | Does it pass credentials/tokens/private keys? |
| `ENV` | Is this value safe for anyone holding the image to read? |
| `COPY`/`ADD` | Is the source a small, scanned subset of files? |
| `RUN` | Do scripts write/print secrets or install packages with auth? |
| Build stages | Which stages access secrets, and where do outputs go? |
| Caches | Are `mode=max`/intermediate layers holding sensitive data exported? |
| Logs | Do build steps turn on verbose/debug and print headers/tokens? |
| Final image | Have image config, filesystem, and archive been checked? |

## 12. Build arguments are not secret mounts

An unsafe habit:

```bash
docker build \
  --build-arg TOKEN=ACTUAL_SECRET_VALUE \
  -t example/app:dev .
```

Never pass real secrets directly as CLI arguments like this. Values can leak via shell history, process arguments, CI debug outputs, and build metadata depending on tool/version.

In the Dockerfile:

```dockerfile
ARG TOKEN
RUN echo "$TOKEN" > /tmp/token
```

writing `TOKEN` to the filesystem makes the risk even clearer.

### When is `ARG` appropriate?

Use for **non-sensitive configuration**:

```dockerfile
ARG APP_VERSION=dev
LABEL org.opencontainers.image.version=$APP_VERSION
```

Example:

```bash
docker build --build-arg APP_VERSION=1.4.2 -t example/app:1.4.2 .
```

A version string is typically legitimate metadata. **Never disguise a secret as a “temporary build arg”** just because it is used in one stage and absent from the final command.

## 13. `ENV` can leave traces even without a secret file

Example:

```dockerfile
ENV SERVICE_TOKEN=TRAINING_ONLY_NOT_A_REAL_SECRET
```

`ENV` values form part of the image config and can be inherited when containers are created.

When inspecting:

```bash
docker image inspect --format \
  '{{json .Config.Env}}' \
  example/app:dev
```

**This is image configuration, not a secret vault.** `ENV` fits values like `PORT=8080` or `LOG_FORMAT=json`, not tokens or passwords requiring confidentiality.

### Runtime environments also need care

If a credential is passed via `docker run -e`, Compose `environment`, or `env_file`, it does not automatically enter the previously built image layers. However, runtime values can be exposed via container inspect to users with Docker API access, logs, process environments, or crash dumps. For production, properly permissioned secret managers/file-based secrets are generally better than plain environment variables when feasible.

**Distinguish two boundaries:** keeping secrets out of the **image artifact** does not mean runtime secrets are securely managed.

## 14. Multi-stage builds shrink the final image, not a license to leak secrets

A multi-stage Dockerfile might have:

```dockerfile
FROM alpine:3.21 AS builder
RUN echo "build output" > /out.txt

FROM alpine:3.21 AS runtime
COPY --from=builder /out.txt /out.txt
CMD ["cat", "/out.txt"]
```

The final image takes only files copied from `builder` per this configuration; it does not automatically include the build stage's entire filesystem.

Yet if the builder stage mishandles secrets:

```dockerfile
FROM alpine:3.21 AS builder
COPY lab-token.txt /tmp/lab-token.txt
RUN rm /tmp/lab-token.txt
```

the secret can still persist in **intermediate stage layers/caches**, even if the final stage never copies the secret. A remote cache export or builder access can expose that data.

### Protection limits of multi-stage builds

- Separates toolchains/build outputs from the final runtime image.
- Narrows files copied into the final artifact.
- **Does not automatically scrub builder caches and already-created layers.**
- **Does not protect secrets in command text, logs, or provenance.**
- An overly broad `COPY --from=builder` can still accidentally pull secrets into the final image.

**Safer approach:** never put secrets into filesystem layers of any stage; supply them temporarily via BuildKit secret mounts only when needed.

## 15. BuildKit secret mounts: supplying secrets without creating secret files in image layers

BuildKit provides secret mounts for individual `RUN` steps. Example:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN --mount=type=secret,id=demo_token,required=true \
    sh -c 'test -s /run/secrets/demo_token && echo "secret file available during this RUN"'

CMD ["sh", "-c", "echo image built"]
```

Mechanism:

1. Builder receives a secret input outside the Dockerfile.
2. Inside `RUN`, the secret is mounted at a default path such as `/run/secrets/demo_token`.
3. Build commands can read the secret as needed.
4. The secret mount is excluded from the resulting filesystem layer by BuildKit design, **provided the command does not write/copy its contents elsewhere**.
5. The secret must also never be printed to logs or command arguments.

### Example build invocation with dummy data

On a POSIX shell:

```bash
export DEMO_TOKEN=TRAINING_ONLY_NOT_A_REAL_SECRET

docker build \
  --secret id=demo_token,env=DEMO_TOKEN \
  -f Dockerfile.secret \
  -t example/secret-demo:lab .

unset DEMO_TOKEN
```

This is a **dummy marker** for the lab, not a real credential. If `Dockerfile.secret` has another name, use the real filename. `export/unset` syntax differs in PowerShell; do not copy verbatim into a Windows terminal without adapting.

### Important warning

BuildKit secret mounts **do not stop a developer from doing this**:

```dockerfile
RUN --mount=type=secret,id=demo_token \
    cp /run/secrets/demo_token /app/token.txt
```

If copied into a layer, scanners can still detect the leak. Also avoid:

- Printing secrets to stdout/stderr.
- Putting secrets into loggable URLs/command lines.
- Writing secrets into package manager configs kept inside images/caches.
- Putting secrets into build output files, SBOMs, or test artifacts.
- Pushing uncontrolled remote caches.
- Using BuildKit secrets as a runtime secret store.

**Right conclusion:** secret mounts reduce the risk of **baking secret values into artifacts during builds**, yet still require build scripts to handle data properly.

## 16. Secrets in Compose builds and SSH mounts

With Docker Compose supporting the Build Specification:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
      secrets:
        - private_registry_token

secrets:
  private_registry_token:
    environment: PRIVATE_REGISTRY_TOKEN
```

When the Dockerfile uses:

```dockerfile
RUN --mount=type=secret,id=private_registry_token,required=true \
    sh -c 'test -s /run/secrets/private_registry_token'
```

Compose can pass the secret from the **CLI/build** environment variable to that `RUN` step, depending on version support. `PRIVATE_REGISTRY_TOKEN` must come from a CI secret manager—never commit it into YAML.

**Distinction:** top-level `secrets` attached to a service at runtime and `build.secrets` serving the builder have different usage scopes; declare each data path accurately.

### SSH agent forwarding for builds

BuildKit also provides SSH mounts so build steps can access an SSH agent to fetch private dependencies where supported:

```dockerfile
RUN --mount=type=ssh \
    sh -c 'echo "SSH mount configured for this build step"'
```

This is a syntax example without performing an actual SSH operation. To fetch from a Git host, configure `--ssh`, `known_hosts`, network access, and builder policies properly. **Never `COPY ~/.ssh` or private keys into an image** just to clone private sources.

Secret mounts and SSH mounts are **explicitly granted inputs**: enable them only on the build steps and runners that need them, following least privilege.

## 17. Build caches and remote caches are part of the supply chain

When Docker/BuildKit caches a build step, it can store filesystem state or metadata from that step. Cache exporters can cause data to leave the CI/builder machine.

Model:

```text
Developer / CI runner
    ↓ docker buildx build
Builder local cache
    ↓ --cache-to (if configured)
Registry / object storage cache
    ↓ --cache-from
Another builder
```

For workflows using `--cache-to`/`--cache-from`, assess:

- Are registry/cache stores private with least-privilege ACLs?
- Is exporting intermediate cache stages permitted more broadly than necessary?
- Which build steps ever held secret files in filesystem layers?
- Do cache keys/metadata reveal sensitive paths or values?
- Who has permission to pull caches, and what is the retention?
- Is there a mechanism to rotate/retire caches after an incident?

Buildx example supporting registry cache exporters:

```bash
docker buildx build \
  --cache-to=type=registry,ref=registry.example.com/team/buildcache:demo,mode=max \
  --cache-from=type=registry,ref=registry.example.com/team/buildcache:demo \
  -t registry.example.com/team/app:demo .
```

**This is syntax illustration only**—replace registry/image with real addresses and never run push/export without authorization. `mode=max` exports more intermediate caches; avoid on pipelines risking uncontrolled secret-bearing layers.

### After revoking credentials, old caches still need cleanup

If a secret entered a cached layer, editing the Dockerfile and rebuilding the final image does not guarantee old cache blobs vanished from every builder/remote registry. Inventory, restrict permissions, and expire/delete per policy, checking all copies.

## 18. Safe lab: use a dummy marker, never real tokens

This lab creates **two test images** from a small directory:

- `scanlab:unsafe`: intentionally copies a file holding a **dummy marker**, then deletes the file in the next layer.
- `scanlab:safe`: excludes the file from context via `.dockerignore` and copies only public files.

Then verify:

1. The file is absent from the merged filesystem of the unsafe image.
2. The marker can still be found inside a layer of the unsafe image when inspecting the archive.
3. The safe image contains no marker in any lab-created layer.
4. `docker history` alone is not a complete scanner for all secret files.
5. The lab requires no real credentials, registry logins, or pushing images externally.

### Prerequisites

- Docker Engine/Docker Desktop in Linux containers mode.
- Ability to pull `alpine:3.21`.
- Python 3 installed to run the **lab archive-analysis script**; the script runs outside containers and only reads `docker save` files created by the lab.
- Bash/sh-like shell for illustrative commands. PowerShell requires adjusting quoting/file creation.
- Choose a fresh directory with no critical data; never use a production Docker context.
- Never push lab images to public registries.
- Never run `docker system prune` or wipe host-wide build caches when cleaning up the lab.

**Data safety:** every “secret” string in this lab is `TRAINING_ONLY_NOT_A_REAL_SECRET`, a public marker incapable of authenticating anything.

## 19. Lab step 1: context structure and test files

Create the layout:

```text
secret-scan-lab/
├── unsafe/
│   ├── Dockerfile
│   ├── public.txt
│   └── lab-token.txt
├── safe/
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── public.txt
│   └── lab-token.txt
└── scan_layers.py
```

In Bash/sh inside `secret-scan-lab`:

```bash
mkdir -p unsafe safe

printf 'public application data\n' > unsafe/public.txt
printf 'public application data\n' > safe/public.txt

printf 'TRAINING_ONLY_NOT_A_REAL_SECRET\n' > unsafe/lab-token.txt
printf 'TRAINING_ONLY_NOT_A_REAL_SECRET\n' > safe/lab-token.txt
```

Both `lab-token.txt` files hold the same dummy marker to compare the impact of Dockerfiles and `.dockerignore`.

### Unsafe Dockerfile

File `unsafe/Dockerfile`:

```dockerfile
FROM alpine:3.21
WORKDIR /app
COPY . /app
RUN rm -f /app/lab-token.txt
CMD ["cat", "/app/public.txt"]
```

The risk point is **`COPY . /app` running before deletion**. The marker file was copied into a filesystem layer of the image.

### Safer Dockerfile

File `safe/Dockerfile`:

```dockerfile
FROM alpine:3.21
WORKDIR /app
COPY public.txt /app/public.txt
USER 10001:10001
CMD ["cat", "/app/public.txt"]
```

It copies **only the exact public file needed**, not the entire context. Running with a non-root UID helps at runtime, yet the key factor preventing the leak here is **never copying the marker**.

### Ignore rules for the safe context

File `safe/.dockerignore`:

```dockerignore
lab-token.txt
.env
.env.*
.git
*.pem
*.key
*.p12
*.log
```

This is an extra safeguard: if someone later changes the Dockerfile to `COPY . /app`, the dummy marker remains excluded from the **safe build context** under common rules.

**Warning:** never rely on `.dockerignore` as the sole control. A token could appear inside `public.txt`, source code, or filenames unmatched by patterns.

## 20. Lab step 2: build both images and inspect final filesystems

From `secret-scan-lab`:

```bash
docker build --pull -t scanlab:unsafe ./unsafe
docker build --pull -t scanlab:safe ./safe
```

`--pull` asks the builder to check for updated base images by tag; real release workflows should pin digests and test platforms. Neither image **contains real credentials**.

### Both images run

```bash
docker run --rm scanlab:unsafe
docker run --rm scanlab:safe
```

Expected output for each image:

```text
public application data
```

### Marker file is absent from the unsafe image's final filesystem

```bash
docker run --rm --entrypoint sh scanlab:unsafe \
  -c 'test ! -f /app/lab-token.txt && echo "not visible in merged filesystem"'
```

Output:

```text
not visible in merged filesystem
```

This **does not prove the image did not leak a secret**. We only inspected the filesystem after Docker applied both the `COPY` layer and the `RUN rm` layer.

### Inspect image history

```bash
docker image history --no-trunc scanlab:unsafe
docker image history --no-trunc scanlab:safe
```

For the unsafe image, note the meaningful steps:

```text
COPY . /app
RUN rm -f /app/lab-token.txt
```

History may format commands differently depending on BuildKit. A `COPY . /app` line usually **does not list every copied file**, so history does not directly reveal which layer holds the marker.

## 21. Lab step 3: save image archives to inspect old layers

Docker provides:

```bash
docker image save --output unsafe-image.tar scanlab:unsafe
docker image save --output safe-image.tar scanlab:safe
```

These are **Docker image archives**, not a fixed OCI layout. Exact formatting can vary across Docker versions/image stores, though the common `docker save` structure includes `manifest.json` referencing layer tar entries.

List entry names:

```bash
tar -tf unsafe-image.tar
tar -tf safe-image.tar
```

**Never inspect production images holding secrets with tools that dump full file contents to terminals/CI logs.** This lab contains only a dummy marker.

### Why inspect each layer?

The final container filesystem is the result of **merging** layers. An artifact archive preserves individual **layer components**; deleting in a later layer never removes old bytes from earlier layers.

You can use a scanner supporting layer-aware analysis or the lab script below. A “no secrets” result from a scanner checking only the merged filesystem is insufficient to rule out historical leaks.

## 22. Lab step 4: small Python script to locate the marker across layers

`scan_layers.py` below uses only the **Python standard library**, requiring no package installs. It reads the manifest of a `docker save` archive, iterates through every layer, and looks for the **dummy marker** inside `app/lab-token.txt`.

```python
import json
import sys
import tarfile

MARKER = b"TRAINING_ONLY_NOT_A_REAL_SECRET"
TARGET = "app/lab-token.txt"


def has_training_marker(image_archive):
    hits = []

    with tarfile.open(image_archive, mode="r:*") as outer:
        manifest_stream = outer.extractfile("manifest.json")
        if manifest_stream is None:
            raise ValueError("Docker archive has no manifest.json")

        manifest = json.load(manifest_stream)

        for image in manifest:
            for layer_name in image["Layers"]:
                layer_stream = outer.extractfile(layer_name)
                if layer_stream is None:
                    raise ValueError(f"Missing layer entry: {layer_name}")

                with layer_stream:
                    with tarfile.open(
                        fileobj=layer_stream,
                        mode="r|*",
                    ) as layer:
                        for member in layer:
                            member_path = member.name.lstrip("./")
                            if not member.isfile() or member_path != TARGET:
                                continue

                            data_stream = layer.extractfile(member)
                            if data_stream is None:
                                continue

                            with data_stream:
                                if MARKER in data_stream.read():
                                    hits.append(layer_name)

    return hits


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(
            "Usage: python3 scan_layers.py IMAGE.tar present|absent"
        )

    archive = sys.argv[1]
    expectation = sys.argv[2]

    if expectation not in {"present", "absent"}:
        raise SystemExit("Expectation must be present or absent")

    hits = has_training_marker(archive)
    found = bool(hits)

    print(f"archive={archive}")
    print(f"matching_layer_count={len(hits)}")
    print(f"marker_present={found}")

    expected = expectation == "present"
    if found != expected:
        raise SystemExit("FAIL: marker presence differs from expectation")

    print("PASS: expected layer result")
```

### Safety design choices in the script

- **Never prints marker or file contents**; prints only the count of matching layers.
- Checks only one **specific filename** and one **dummy marker**—not a general-purpose scanner.
- Never extracts layer files onto the host filesystem by archive paths, eliminating path traversal risks during testing.
- Uses streaming mode per layer to avoid buffering entire layer tarballs in RAM.
- Fails if `manifest.json` or a required layer entry is missing, rather than falsely reporting “not found” as clean.

**Limitations:** the script assumes a Docker archive manifest structure containing `Layers`; if Docker/exporters emit a different format, adapt the parser or use a tool supporting that artifact format. It does not detect real credentials, Git history, image config, build logs, or remote caches. Never use this script to make production security attestations.

## 23. Lab step 5: demonstrating the leak vs. the safer build

Run:

```bash
python3 scan_layers.py unsafe-image.tar present
python3 scan_layers.py safe-image.tar absent
```

With the described Docker archive format and successful builds, expected output:

```text
archive=unsafe-image.tar
matching_layer_count=1
marker_present=True
PASS: expected layer result
```

and:

```text
archive=safe-image.tar
matching_layer_count=0
marker_present=False
PASS: expected layer result
```

Matching layer counts may vary if artifacts are exported differently or build configs change; the key takeaway is that **unsafe has the marker in a layer, while safe does not**.

### Lessons learned

| Check | Unsafe | Safe |
| --- | --- | --- |
| `docker run` reads public file | Succeeds | Succeeds |
| Final filesystem keeps `lab-token.txt`? | No | No |
| Image history shows broad source copy? | Has `COPY .` | Copies public file only |
| Layer archive keeps dummy marker? | **Yes**, in layer before deletion | **No**, per test |
| Any real credentials in the lab? | No | No |
| Sufficient proof to certify production image clean? | No | No; requires separate scan/attestation pipeline |

Do not push the unsafe image to a registry; an image holding a **dummy marker** carries no impact like a real token, yet exercises should stay strictly inside test environments.

## 24. Lab step 6: demonstrating proper secret mounts

Create another small lab folder `secret-mount-lab/` with `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN --mount=type=secret,id=demo_token,required=true \
    sh -c 'test -s /run/secrets/demo_token && echo "secret supplied without copying it"'

CMD ["sh", "-c", "echo training app"]
```

Set a variable containing the **dummy marker** in a POSIX shell:

```bash
export DEMO_TOKEN=TRAINING_ONLY_NOT_A_REAL_SECRET
```

From `secret-mount-lab`:

```bash
docker build \
  --secret id=demo_token,env=DEMO_TOKEN \
  -t scanlab:buildkit-secret .

unset DEMO_TOKEN
```

Verify:

```bash
docker run --rm scanlab:buildkit-secret
docker image history --no-trunc scanlab:buildkit-secret
```

Nothing in the Dockerfile writes the secret to the filesystem or logs. Thus the marker **should not appear in resulting image layers under BuildKit secret mount semantics**. Still, in real pipelines, scan images/configs/history and audit real build scripts—especially if commands use tokens to fetch dependencies.

### Why is this not a test proving all secrets are protected?

- The lab's `RUN` step only checks file existence without hitting a real registry.
- A buggy script can still copy or log values.
- Other runtime images/caches could hold secrets from other build steps.
- Shell history/CI outputs can leak secrets if operators supply variables unsafely.
- BuildKit secret mounts do not protect tokens already leaked into Git or registries beforehand.

For real credentials, supply them via your **CI secret manager** and only to builders/jobs needing them.

## 25. Practical scanning workflow in CI/CD

A pipeline can be divided into **five gates**:

```mermaid
flowchart TD
    A["Reviewed source code"] --> B["Gate 1: scan Git + working tree"]
    B --> C{"Critical finding?"}
    C -->|Yes| STOP1["Block build / triage / rotate if real"]
    C -->|No| D["Gate 2: Dockerfile + .dockerignore policy"]
    D --> E["Build with BuildKit and controlled inputs"]
    E --> F["Gate 3: image FS + metadata/history + layer audit"]
    F --> G{"Artifact meets policy?"}
    G -->|No| STOP2["Do not push / inspect caches, logs"]
    G -->|Yes| H["Gate 4: SBOM/provenance, dependency scan"]
    H --> I["Gate 5: approve, record digest, then push/promote"]
```

### Gate 1: before granting credentials to the builder

```bash
gitleaks git --redact .
trivy fs --scanners secret --exit-code 1 .
```

These are **tool-version-dependent examples**. Pipelines should pin versions, verify help/options, and enforce report redaction. If a tool fails due to setup/network errors, never interpret that as “no findings”.

### Gate 2: build configuration

Check:

- Build context is constrained.
- `.dockerignore` is in the right location and reviewed.
- `COPY`/`ADD` take only required files.
- No `ARG`/`ENV` used for passwords/tokens.
- Build secrets supplied via BuildKit secret/SSH mounts.
- No debug `set -x`, `env`, `printenv`, or scripts printing secret-bearing request headers.
- Builder holds pull/push permissions only for required registries.
- Git clones and package dependencies follow lockfiles/approved sources.

### Gate 3: post-build artifact

```bash
docker image history --no-trunc example/app:ci
trivy image --scanners secret --exit-code 1 example/app:ci
```

History inspection can reveal sensitive strings; pipelines need **redaction and log read permissions**. For critical releases or suspected copy-then-delete leaks, add **layer-aware scans** matching the artifact format while preventing raw credentials from appearing in outputs.

Never scan only a local tag if releases push a different registry digest; verify the **exact exported and deployed artifact**.

### Gate 4: broader supply-chain security

Secret scanning complements, yet **does not replace**:

- Dependency/vulnerability scanning.
- SBOMs for software and OS packages.
- Provenance/attestations where supported by the pipeline.
- Artifact signing/verification and registry authorization.
- Image build reproducibility/traceability.
- Runtime testing and admission policies.

### Gate 5: traceable release

Record:

```text
Source commit
Dockerfile/build context identifier
Builder/BuildKit version
Base image digest and target platform
Secret scan results (redacted)
Artifact image digest
Cache exporter/ref and access scope
Release approval / owner
```

When a leak occurs, this record identifies **which artifacts to block, which permissions to revoke, and whom to notify**.

## 26. Distinguishing source scan, final image scan, and layer history scan

Some teams run only:

```bash
trivy image --scanners secret example/app:latest
```

and assume all build materials were checked. That can miss:

| Risk | Why a single image scan can fall short |
| --- | --- |
| Token committed then deleted from working tree | Still present in Git history |
| Secret present in context yet not `COPY`ed | Not necessarily shown in final image |
| Secret `COPY`ed then `RUN rm`ed | Old layer may still retain contents |
| Secret only inside builder stage | Final stage clean, caches may still retain it |
| Build arg placed in metadata/provenance | Not necessarily present in filesystem |
| Secret printed in CI logs | Absent from the image |
| Secret in registry cache exporter | Not the final image tag |
| Pushed image has a different digest than local scan | Checked the wrong artifact |
| Secret inside compressed archive within image | Scanner may fail to unpack all formats |
| Secret encoded/obfuscated in files | Detectors fail to recognize it |

Thus, the right criterion is **scan coverage matching the data flow**, not simply tool count.

## 27. When a finding occurs: classify first, yet never delay protecting real credentials

A finding may be:

1. A dummy marker/test fixture.
2. A public identifier resembling a secret.
3. An old already-revoked credential.
4. A still-active credential.
5. A private key/DB dump or sensitive data without a simple “revoke” concept.

### Handling matrix

| Finding | Priority action |
| --- | --- |
| Dummy marker in lab | Confirm fixture; maintain narrow rules/allowlists if needed |
| Substantiated false positive | Record triage decision; never disable rules repo-wide |
| Active credential in source | **Revoke/rotate immediately per incident process**; investigate all published locations |
| Active credential in image layer | Block push/deploy, revoke credential, inventory registries/caches/artifacts |
| Secret in logs | Restrict log access, rotate, investigate retention/backups |
| Published private key | Revoke/replace key and related certificates where possible; audit signatures |
| Data dump/PII | Classify severity, contain, handle per regulations and privacy procedures |
| Secret in intermediate cache | Block cache export/reuse; audit remote caches and access rights |

**Deleting a file from the current commit does not invalidate a leaked credential.** If a token is live, revoke it first while coordinating repository/history/artifact remediation.

### Never print raw secret values as “proof”

When reporting errors:

```text
Finding: generic-token detector
File: app/config.txt
Commit: <commit-id>
Artifact: image digest <digest>
Location: layer/file path
Status: triage pending
```

Never include:

```text
TOKEN=<actual full credential>
```

That only duplicates the leak into issues, chats, CI logs, or ticketing systems.

## 28. If a secret entered an image: why “rebuilding” alone is insufficient

A proper response workflow typically includes:

1. **Freeze releases:** block related images/tags/caches from further promotion or deployment.
2. **Assess severity:** what secret, still active, who could read it.
3. **Revoke/rotate:** replace credentials or keys per owner procedures.
4. **Scope impact:** commits, CI runs, builder caches, image archives, registries, replicas, backups, and downstream pulls.
5. **Fix root cause:** Dockerfile, context, `.dockerignore`, BuildKit secret mounts, scripts, and log redaction.
6. **Rebuild a clean artifact** from controlled source; avoid reusing suspected caches when assurance is needed.
7. **Re-scan** source, Git history/diffs, final artifact, and layers/history; review cache/export scopes.
8. **Publish the new artifact** under a new digest and roll out updates.
9. **Revoke or restrict access to old artifacts** per registry/retention policies, never assuming copies pulled onto other machines vanished.
10. **Record the audit trail** and update pipeline gates to prevent recurrence.

### `docker image rm` does not “erase the Internet”

The command:

```bash
docker image rm IMAGE_REFERENCE
```

acts only on the selected Docker Engine's image store. It **does not delete** layer copies in registries, cache exporters, CI artifacts, developer laptops, or backups.

Similarly:

```bash
docker builder prune
```

is neither a default nor sufficient incident fix. It can disrupt caches for other projects on shared hosts and does not delete remote caches. Use targeted cleanup only after identifying objects and securing approval.

**A token considered leaked must be handled as leaked**, even after producing a clean new image.

## 29. Common mistakes when trying a “quick fix” on a Dockerfile

| Mistake | Why insufficient | Right approach |
| --- | --- | --- |
| `COPY . .` then `RUN rm .env` | Prior layer still holds data | Exclude before build, explicit `COPY` |
| Add `.dockerignore` after pushing image | Does not erase old artifacts | Rotate, rebuild, replace registry artifacts, audit caches |
| Change `ENV TOKEN=...` to `ARG TOKEN` | Build args are not a secret mechanism | BuildKit secrets |
| Use multi-stage and put secret in builder layer | Intermediate caches can still leak | Secret mount only in required steps |
| Print `docker history --no-trunc` publicly | Can spread sensitive raw metadata | Inspect offline/redacted and restrict logs |
| Scan only final image filesystem | Misses deleted layers/caches | Multi-scope, layer-aware scanning |
| Scan only current repository | Misses Git history/CI logs | Git-aware scans and pipeline inventories |
| Broad allowlist for all tokens | Masks real findings | Suppress specifically with rationale/expiry |
| Fix source without rotating credential | Old token may still work | Revoke/rotate as top priority |
| Delete local image and assume fixed | Registry/remote caches persist | Inventory all copies |
| Disable build logs to “hide” secrets | Data can still sit in layers/caches | Keep secrets out of artifacts, add redaction |
| Trust `.dockerignore` as a complete sandbox | Secrets may sit in other contexts or CLI args | Design end-to-end supply-chain controls |
| Bake secrets into image for runtime use | Artifact becomes a credential store | Runtime secret managers/short-lived credentials |
| Run `RUN rm -rf` on host/registry to clean | Wrong target, data-loss risk | Approved incident/cleanup plan |

## 30. Operational and diagnostic scenarios

### Scenario A: source scan flags `.npmrc` containing a token

- Verify whether the token is active **without printing it to logs**.
- Revoke/rotate if real.
- Check Git history and where `.npmrc` was copied.
- Move the file outside the build context or exclude it; use BuildKit secret mounts/temporary package manager auth when needed.
- Re-run source and image artifact scans; check caches.

### Scenario B: merged FS image scan is clean, yet layer audit flags marker

- Confirm Dockerfile had `COPY`/`ADD` before deletion.
- Do not treat runtime-deleted files as removed from earlier blobs.
- Fix context and Dockerfile; build a new image.
- If the marker was a real credential, revoke/rotate and audit old registries/caches.

### Scenario C: history shows no token, yet secret scanner alerts

- Token may sit inside a **file layer**, not in command text.
- Locate the source path and corresponding copy step.
- Verify image ID/digest to avoid analyzing the wrong artifact.
- Restrict outputs containing tokens during investigation.

### Scenario D: Dockerfile uses BuildKit secret, yet scanner still alerts

- Check whether scripts run `cp`/`echo`/debug-log the secret.
- Check whether package managers save `.npmrc`/auth configs into layers.
- Check build outputs, test reports, and caches.
- Check whether another path passes secrets via `ARG` or `ENV` simultaneously.
- For real tokens, rotate per incident process.

### Scenario E: local scan passes, yet production image differs

- Mutable tags or the pipeline built/pushed another image.
- Check registry manifest digest, platform, and CI artifact records.
- Scan the **exact digest artifact to be deployed**, not only a local tag.
- If multi-platform, check each platform artifact and index/provenance.

## 31. Model: “clean source → clean artifact → controlled registry”

Sensitive-data scanning must be part of a continuous supply-chain assurance program.

```mermaid
flowchart LR
    SRC["Source/Git"] --> C1["Secret scan + review"]
    C1 --> CTX["Minimal build context"]
    CTX --> BLD["Pinned BuildKit builder"]
    SECR["CI secret manager"] -->|"Ephemeral secret mounts"| BLD
    BLD --> ART["Image + layers + config"]
    ART --> C2["Secret/layer scan + SBOM + tests"]
    C2 --> REG["Private registry + digest"]
    REG --> DP["Deploy + verify runtime digest"]
```

**Boundaries to enforce:**

- Build credentials belong only to the **builder**; runtime does not need them back.
- Runtime credentials belong only to the **service**; never bake them into images.
- Image consumers do not need read access to **builder logs/caches**.
- Registry push credentials belong only to release jobs; deployment usually needs pull only.
- Cache exporters require dedicated ownership/ACLs; never treat them as “unbounded internal zones”.
- Artifact digests are what must be scanned/approved; tags are mutable names.

### Reproducibility and traceability

When investigating leaks, you must be able to answer:

```text
Which artifact digest?
Which source commit/context?
Which Dockerfile and .dockerignore version?
Which builder/cache exporter?
Which credential scope was granted?
Which layer or metadata held traces?
Which environments received the artifact/log/cache?
```

Without this record, even after rotating tokens, scoping an incident can be very difficult.

## 32. Checklist before approving an image

| Question | Required evidence |
| --- | --- |
| Build context constrained? | `docker build CONTEXT` and Compose `build.context` |
| `.dockerignore` in the right place? | Rules apply to actual context |
| Working tree scanned? | Redacted secret scanner report |
| Git history/diffs scanned? | Git-aware scan covering appropriate scope |
| Sensitive files checked by name and content? | Policy patterns + detector findings |
| Narrow `COPY`/`ADD` used? | Dockerfile review, avoiding full-source copies unless needed |
| Any `ARG`/`ENV` carrying secrets? | Dockerfile policy must block |
| Shell commands printing secrets? | Build script/log redaction review |
| Build secrets passed properly? | BuildKit `--mount=type=secret`/SSH mounts |
| Secret-using scripts saving configs? | Test output/layer review |
| Intermediate stages controlled? | Cache inventory and exporter ACLs |
| Sensitive remote caches present? | Cache ref/access/retention policy |
| Final image filesystem scanned? | Report bound to artifact digest |
| History/config inspected? | Authorized Docker inspect/history review |
| Layer-aware scan run when needed? | Archive/diff review or sufficient-coverage scanner |
| Exact platform artifacts scanned? | AMD64/ARM64 artifact records |
| Logs and CI artifacts scanned? | Retention and redaction controls |
| Base image/dependencies checked? | Digest, CVE scan, SBOM |
| Provenance/signatures verified? | Attestation/signature policy |
| Artifact tested? | Integration, functional, runtime security tests |
| Registry least-privilege enforced? | Push/pull ACLs, access logs |
| Build credentials short-lived? | CI secret manager, rotation policy |
| Findings handled with evidence? | Triage, expiry, owner, no broad allowlists |
| Push blocked on scan failure? | CI gate via exit code/approval |
| Incident response plan ready? | Rotate, quarantine, inventory caches/registries |
| Digest and source commit saved? | Traceable release record |

**Pass criteria:** no real secrets in inspected artifact scopes, build context minimized, build credentials supplied temporarily via proper mechanisms, CI prevents sensitive data dissemination, and evidence binds to the **exact published image digest**. Scan results must be interpreted within **tool limits and coverage scopes**, never turned into a promise of “zero possibility of leaks”.

## 33. Self-check questions

1. What is the build context, and why isn't the Dockerfile's directory necessarily the context root?
2. How does a file present in the context differ from a file `COPY`ed into the image?
3. Why can a file absent from the final container still exist inside image layers?
4. How do whiteout/deletion layers explain `COPY` followed by `RUN rm`?
5. What does `docker history --no-trunc` reveal and what does it omit?
6. Why can a secret appear in image config even without any secret file?
7. Where does `.dockerignore` sit for a local build context?
8. Why do filename ignore rules not replace secret-content scanning?
9. Can a secret deleted from the working tree still remain in Git history?
10. Why avoid using `ARG`/`ENV` to pass registry passwords into a Dockerfile?
11. Does a multi-stage build automatically erase secrets from builder caches?
12. How does BuildKit `RUN --mount=type=secret` differ from `COPY secret.txt`?
13. Why can a script still leak a secret even when using secret mount syntax properly?
14. When should BuildKit SSH mounts be used?
15. Why never copy private SSH keys into an image to clone a private repository?
16. How can remote cache exporters widen the audience able to read data?
17. Why must `mode=max` in cache exports be weighed carefully when builds touch sensitive data?
18. What can an image scanner inspecting only the merged filesystem miss?
19. Why is a layer-aware audit needed when suspecting `COPY` followed by `RUN rm`?
20. In the lab, why did `scanlab:unsafe` have the marker in a layer even though `docker run` didn't see the file?
21. In the lab, what differences kept `scanlab:safe` from copying the marker?
22. What does `scan_layers.py` prove and what does it not prove?
23. Why should scanners/reports never print raw secret values?
24. How should a false positive be handled without masking real findings?
25. Does a passing scan result suffice to prove all caches, logs, and registry artifacts are safe?
26. If a real token appears in an image layer, what should take top priority?
27. Why is deleting a file or local image insufficient when handling a published secret?
28. Which copies must be inspected once a secret appears in a remote cache?
29. Why is artifact digest more important than tag when linking scans to deployments?
30. If a registry holds a multi-platform image index, which platform scopes must be checked?
31. Why shouldn't build credentials appear in runtime images or container environments?
32. At which gates before and after builds should CI place secret scanning?
33. Why must Dockerfiles, `.dockerignore`, and build scripts all be reviewed together?
34. How can printing `docker image inspect` output into logs expose sensitive info?
35. Why can a Docker image running non-root/read-only rootfs still suffer build-time secret leaks?
36. Through what mechanisms can a package manager leak auth tokens into layers?
37. Why avoid running broad `docker builder prune` as the default reaction to a leak?
38. What information must be stored to pinpoint affected releases accurately?
39. In a pipeline, should a scanner failure to execute count as a pass or be handled separately?
40. Besides secret scanning, what other components belong in a supply-chain security program?

**Key takeaway:** **Sensitive data must be blocked before entering the build context or image layers**, not copied in and deleted afterward. `.dockerignore` and narrow `COPY` shrink surface area; **secret scanning must run across working trees, Git history, Dockerfiles/scripts, final images, history/metadata, layer archives when needed, caches, and CI outputs proportional to risk**. `ARG`/`ENV` are not secret transport channels; use **BuildKit secret/SSH mounts** with scripts that neither log nor copy values. If a real secret leaks, **revoke/rotate and remediate old artifacts/caches/registries** before considering a clean rebuild the end of the incident. Every security report must bind to the **exact image digest and scanned scope**, never making absolute claims from a single `PASS`.
