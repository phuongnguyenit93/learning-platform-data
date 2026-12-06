# Preventing Secret Files from Being Stored in Git, Images, or Shared Artifacts

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Configs and secrets  
> **Lesson:** Preventing secret files from being stored in Git, images, or shared artifacts

## Learning Objectives

After this lesson, you will be able to:

1. Identify types of data that require protection: passwords, API tokens, private keys, registry credentials, certificate files, and other authentication data.
2. Explain why `.gitignore`, `.dockerignore`, Docker Compose `secrets`, and secret managers address **different risk surfaces** and do not replace one another.
3. Distinguish **`configs` for non-sensitive configuration** from **`secrets` for sensitive values** granted to containers as needed.
4. Prevent secrets from leaking into Git, Git history, Docker build contexts, image layers, build caches, logs, crash dumps, and shared artifact packages.
5. Use **BuildKit secret mounts** when build steps require credentials; never embed credentials in Dockerfile `ARG`, `ENV`, or `COPY`.
6. Build a Node.js + PostgreSQL stack in Docker Compose, grant two independent secrets to two services, configure the API via `configs`, use networks/volumes/healthchecks, and verify actual access permissions.
7. Write release and CI checklists to catch mistakes **before pushing images or uploading artifacts**, and know the response steps if a secret has already leaked.

## 1. The Problem: "We Used Compose Secrets, So Why Did the Token Still Show Up in Git?"

A development team might declare:

~~~yaml
services:
  api:
    image: example/api:dev
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api_token.txt
~~~

This tells Compose to deliver the secret file to the `api` service at runtime, yet **does not mean** `./secrets/api_token.txt` is protected from every form of leakage.

For example, the token can still leak if:

- The source file was previously committed to Git.
- A script archives the entire repository—including `secrets/`—into a ZIP file and uploads it to CI artifact storage.
- The build context includes the secret file and the Dockerfile runs `COPY . .`.
- A developer uses `ARG TOKEN` or `ENV TOKEN` to bake the token into the image.
- CI enables shell tracing or prints `docker compose config` / `printenv` containing sensitive data.
- An application reads the token and accidentally writes it to logs, exceptions, or HTTP responses.

**Compose secrets are a mechanism for delivering secret data to containers that need it—not a tool that automatically scrubs secrets from Git, images, or existing artifacts.**

This lesson follows a core principle:

> **Secret data must be governed from source to point of use.** Do not let it pass through channels meant for source code, images, or broadly shared packages unless strictly necessary.

## 2. Identifying Information That Must Not Be Committed or Packaged

Not only strings named `PASSWORD` are secrets.

| Data Type | Examples | Possible Impact if Exposed |
| --- | --- | --- |
| Database passwords | PostgreSQL/MySQL passwords | Unauthorized data access or modification |
| API tokens | Third-party service tokens | Request spoofing, financial charges, resource access |
| Private keys | SSH private keys, JWT signing keys | Unauthorized login or signature forgery |
| Registry credentials | Docker registry username/password or access tokens | Unauthorized image pull/push |
| Cloud credentials | Service account keys, access keys | Cloud service access |
| Config files embedding credentials | `.npmrc` with auth token, `.pypirc`, URLs with passwords | Credential leak even when filename lacks the word "secret" |
| TLS private keys | `server.key` | Service impersonation risk |
| Session cookies, refresh tokens | User cookies/tokens | Session hijacking while still valid |
| Debug dumps | Core dumps, HTTP traces, request header logs | Leaks secrets passing through the process |
| Personal or production data | DB snapshots, CSV exports | Privacy, contractual, or regulatory violations |

Conversely, details like service ports, network names, feature flags, or internal hostnames **are not secrets by default**, even though they may still be controlled configuration. Classify by content and impact of exposure, not merely by file extension or filename.

### Where Secrets Easily Get Stored Unintentionally

~~~mermaid
flowchart TD
    S["Secret source / secret manager"] --> C["Deliver secret just in time"]
    C --> R["Authorized container"]
    G["Git + history"] -.->|"Do not put secrets here"| S
    B["Build context / image layers"] -.->|"Do not embed secrets"| S
    A["CI artifact / ZIP / TAR"] -.->|"Do not package secrets"| S
    L["Logs / test reports / tracing"] -.->|"Do not print secrets"| S
    R --> P["Application uses secret"]
~~~

The goal is not "put the secret in a place with a hard-to-guess name," but to minimize copies and access points strictly to what is necessary.

## 3. Distinguishing `configs`, `secrets`, `environment`, and `env_file`

Docker Compose provides multiple configuration mechanisms with distinct purposes.

| Mechanism | Primary Purpose | Should It Hold Secrets? | How Application Receives It |
| --- | --- | --- | --- |
| `configs` | Deliver config file content to services | **Do not** use for sensitive credentials | Reads file at mounted target |
| `secrets` | Deliver secret files to **granted services** | **Yes**, with secure source management | Reads file at `/run/secrets/<name>` or declared target |
| `environment` | Supply runtime environment variables | Avoid for secret values when better options exist | Process reads env var |
| `env_file` in service | Load a set of runtime environment variables | Avoid putting passwords/tokens in easily shared files | Process reads env var |
| `.env` / CLI `--env-file` | Source variables for **Compose YAML interpolation** | Do not treat as a secret manager | Compose substitutes variables into config |
| Dockerfile `ENV` | Default values in image metadata | **Do not** contain secrets | Image supplies variables at runtime |
| Dockerfile `ARG` | Build-time parameters | **Do not** use for secrets | Builder uses during build |

### 3.1. What Is `configs` For?

Example:

~~~yaml
services:
  api:
    image: example/api:tested
    configs:
      - source: app_settings
        target: /etc/app/settings.json

configs:
  app_settings:
    file: ./config/settings.json
~~~

With `config/settings.json`:

~~~json
{
  "displayName": "Catalog API",
  "featureEnabled": true
}
~~~

This is **non-sensitive** configuration data. `configs` provides files through a consistent interface; it does not turn content into a secret or act as an encrypted secret store.

In local Docker Compose environments, configs can be implemented via host file mounts. Ownership/permissions of mounted files depend on the actual platform and Compose version; `uid`/`gid`/`mode` options in long syntax should not be treated as absolute security controls when the source is a bind-mounted file.

### 3.2. What Is `secrets` For?

~~~yaml
services:
  api:
    image: example/api:tested
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api_token.txt
~~~

Service `api` is granted the secret named `api_token`, normally read at:

~~~text
/run/secrets/api_token
~~~

Another service in the same Compose file **does not automatically receive this secret** unless explicitly granted access. Secrets are not automatically placed into environment variables or printed on command lines.

However, when using local Docker Compose with a `file` source, **the source file on the host still exists** and must be protected via filesystem permissions, access policies, provisioning workflows, and cleanup. Do not assume local secrets are encrypted in place or managed like Docker Swarm secrets.

### 3.3. Two Layers Do Not Replace Each Other

- Configs can be committed once contents are classified as **non-sensitive**.
- Secrets should be provisioned separately per environment and per service, kept out of source code and images.
- Runtime configuration via `environment` remains useful for `DB_HOST=db` or `LOG_LEVEL=info`; do not put all credentials into `environment` because of that.
- Secret files used during **image builds** require dedicated BuildKit mechanisms and are not protected automatically by runtime `services.<name>.secrets`.

## 4. Preventing Git from Storing Secrets from the Start

### 4.1. Separate the Source Tree and Secret Files

Example project:

~~~text
secret-safety-lab/
├── compose.yaml
├── .gitignore
├── .dockerignore
├── .env.example
├── .env
├── api/
│   ├── Dockerfile
│   └── server.js
├── config/
│   └── settings.json
├── secrets/
│   ├── api_token.txt
│   └── db_password.txt
└── out/
    └── (CI-generated artifacts, uncommitted)
~~~

In a Git-managed repo, you can **commit** `compose.yaml`, `.env.example`, `api/Dockerfile`, `api/server.js`, and `config/settings.json` after review; **do not commit** `.env`, `secrets/`, or artifacts that may contain sensitive data.

### 4.2. Write `.gitignore` Immediately When Creating the Repo

~~~gitignore
# Local environment values
.env
.env.*
!.env.example

# Secrets and keys
secrets/
*.pem
*.key
*.p12

# Outputs that may contain copies of runtime data
out/
artifacts/
coverage/
*.log
~~~

These patterns are an **initial safety net**, not a substitute for content inspection. A `settings.json` or `test-results.xml` file can still contain tokens if an app or test wrote them there.

Allowing `.env.example` is intentional: it should contain only **variable names, comments, and dummy values**. Never copy real passwords into `.env.example` assuming it is safe just because of the `example` suffix.

### 4.3. Verify Git Ignores Files as Expected

Inside a **Git repository**, you can run:

~~~bash
git check-ignore -v -- secrets/api_token.txt
git check-ignore -v -- secrets/db_password.txt
git status --short --ignored
git ls-files -- secrets/
~~~

- `git check-ignore -v` shows which rule ignores the path.
- `git status --short --ignored` reveals ignored files without reading secret contents.
- `git ls-files -- secrets/` lists files in that folder **already tracked by Git**.

The goal for `secrets/` is that `git ls-files -- secrets/` **returns no filenames**. These commands only apply inside a Git repo; if the lab has not run `git init`, there is no Git index yet to check.

### 4.4. `.gitignore` Does Not Protect Previously Tracked Files

If a secret was committed/tracked earlier, adding `secrets/` to `.gitignore` **does not remove the file from the index or Git history**.

To stop tracking **copies in future commits** while keeping the local file:

~~~bash
git rm --cached -- secrets/api_token.txt
git commit -m "Stop tracking local API token"
~~~

This example applies to repos you control—verify the exact path before running. **It does not remove the secret from past commit history**, old clones, pull request caches, remote backups, or published artifacts.

If a credential leaked via Git, prioritize **revoking/rotating the credential immediately**. Rewriting Git history (e.g., via specialized tools like `git filter-repo`) affects collaborators, branches, and CI and requires coordination with repository owners; even then, you cannot guarantee every copy has disappeared.

### 4.5. Pre-Commit and Secret Scanning

Pre-commit hooks and pipeline scanners can help catch accidental commits/pushes. A scanner typically needs to:

- Detect private key patterns, token formats, and known credentials.
- Analyze both newly added and modified files.
- Keep false positives manageable; document reviewed exceptions properly.
- Never print **verbatim token values** into scanner logs or public reports.
- Never replace access-restriction policies and rotation.

Secret scanning is **detection**, not proof that a repo contains zero secrets. Custom tokens or improperly encoded binary files can slip past any pattern set.

## 5. Preventing Secrets from Entering the Docker Build Context

### 5.1. What Is the Docker Build Context?

When a Dockerfile builds an image with context `.`, the builder receives contents from the build context after applying ignore rules. If a secret file sits inside the context without being excluded, it can be sent to the builder and picked up by `COPY` or another build step.

Dangerous example:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY . .
CMD ["node", "api/server.js"]
~~~

If `secrets/api_token.txt` sits in the context unexcluded, `COPY . .` can **bake the secret into the image**. That secret can still be extracted from the image even when the runtime container has no access to host source files.

### 5.2. Place `.dockerignore` at the Exact Build Context Root

With Compose:

~~~yaml
services:
  api:
    build:
      context: .
      dockerfile: api/Dockerfile
~~~

`.dockerignore` normally must sit at the **root of the build context**, which is the directory containing `compose.yaml` in this example:

~~~dockerignore
.git
.env
.env.*
!.env.example
secrets/
out/
artifacts/
coverage/
node_modules/
**/*.pem
**/*.key
**/*.p12
~~~

This keeps matching files out of the build context under normal workflows. However:

- Check the **actual build context** of every service; do not assume all use `.`.
- Dockerfile-specific ignore files and precedence rules can exist in complex projects; inspect real configurations.
- `.dockerignore` does not stop Git from tracking files, does not filter ZIP artifacts, and does not erase secrets already inside older images.
- `.dockerignore` cannot compensate for a build script that actively downloads credentials over the network and writes them into a layer.
- Files without "secret" in their names can still hold sensitive values. Review contents and data flows.

### 5.3. Prefer Explicit Allowlist `COPY` Instructions

Instead of:

~~~dockerfile
COPY . .
~~~

for a plain JavaScript API example, write:

~~~dockerfile
COPY api/server.js /app/server.js
~~~

When multiple files are needed to build, copy only the necessary components and use `.dockerignore` as an **additional defense layer**. Allowlist copying lowers the chance of accidentally baking artifacts or secret files into images.

### 5.4. "Copy Then Delete in a Later Layer" Still Leaks

Never use this pattern to "hide" a secret:

~~~dockerfile
FROM alpine:3.21
COPY secrets/api_token.txt /tmp/api_token.txt
RUN rm /tmp/api_token.txt
~~~

Even though the file disappears from the final container filesystem, the earlier layer still preserves its contents. Anyone with access to the image, its layers, or the build cache can recover it.

**The right action is never putting secrets into the build context or layers in the first place**, or using a BuildKit secret mount if a build step truly needs authentication.

## 6. Never Use Dockerfile `ARG` or `ENV` to Hold Credentials

### 6.1. Why Is `ARG` Not a Secret Store?

An unsafe example:

~~~dockerfile
FROM alpine:3.21
ARG PRIVATE_TOKEN
RUN echo "$PRIVATE_TOKEN" > /tmp/token
~~~

Even if the file is removed later, the token value can leak via build commands, provenance, cache metadata, image history, or generated artifacts depending on build configuration and export settings.

Likewise, never pass tokens directly on the CLI:

~~~bash
docker build --build-arg PRIVATE_TOKEN=actual-token-value .
~~~

This line risks appearing in shell history, process lists, CI command logs, and metadata. This is an **anti-pattern to avoid**, not a lab step.

### 6.2. Why Is `ENV` in an Image Dangerous?

~~~dockerfile
FROM alpine:3.21
ENV PRIVATE_TOKEN=actual-token-value
~~~

`ENV` becomes image metadata and is injected into containers when run. Its value can be read via image inspection and any system with access to the registry or image.

Never hardcode real values into Dockerfile `ENV`, even for private repositories. Access controls on private repos, registries, and CI runners can change over time.

### 6.3. BuildKit Secret Mounts for Build-Time Needs

Suppose package installation requires a private registry config file containing a token. **Illustrative** Dockerfile using BuildKit:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app

COPY api/package.json api/package-lock.json ./

RUN --mount=type=secret,id=private_npmrc,target=/root/.npmrc \
    npm ci --omit=dev

COPY api/ .
~~~

Here:

- `private_npmrc` is mounted temporarily only during that `RUN` step.
- Secret content is never embedded in Dockerfile `ARG` or `ENV`.
- The secret file does not automatically exist in the final image **just from being mounted** in a build step.
- Package install scripts can still leak credentials if a script copies the file, prints the token, or includes it in outputs. BuildKit secret mounts reduce default exposure yet do not replace reviewing build scripts.

Corresponding Compose config for a **build secret**:

~~~yaml
services:
  api:
    build:
      context: .
      dockerfile: api/Dockerfile.private
      secrets:
        - private_npmrc

secrets:
  private_npmrc:
    file: ./secrets/.npmrc
~~~

This snippet is a separate illustration, **not** the Dockerfile for the runnable lab below; running it for real requires `api/package.json`, its lockfile, and `api/Dockerfile.private`.

Distinguish the two locations:

| Compose Declaration | Stage | Who Uses It? |
| --- | --- | --- |
| `services.api.build.secrets` | Image build | Dockerfile `RUN --mount=type=secret` step |
| `services.api.secrets` | Runtime | Processes inside the container, typically at `/run/secrets/...` |

A service needing a runtime token does not automatically get it at build time; conversely, a build secret is not granted by default to the running container. **Declare each only at the stage where it is genuinely needed.**

## 7. Preventing Secrets from Leaking into CI Logs, Test Reports, and Shared Artifacts

Even when Git and images are clean, a pipeline can still create copies of secrets in secondary files.

### 7.1. Common Leak Channels

| Channel | Exposure Scenario | Mitigation |
| --- | --- | --- |
| CI console log | `set -x`, printing commands with tokens, or `printenv` | Disable tracing when handling secrets; never echo values |
| Test reports | Assertions/exceptions dump full request headers | Redact Authorization, Cookie, and identity fields |
| Crash/core dumps | Process dumps memory containing tokens | Restrict dump creation, access, and retention |
| ZIP/TAR artifacts | Archiving the entire project folder, including `secrets/` | Build an allowlist of approved release paths |
| Container logs | App logs password inside DB URL | Log hostname/status, never credentials |
| Image build logs | `RUN cat /run/secrets/...` or install script prints token | Never print secret contents; review build scripts |
| Generated configs | Tool generates `dist/config.json` with credentials | Separate non-sensitive configs from runtime tokens |
| Docker image history | `ARG`, `ENV`, or commands writing secrets to layers | Use secret mounts; rebuild cleanly and rotate if leaked |
| Build cache | Shared cache/layers holding sensitive data | Keep secrets out of layers; control cache access |
| Debug artifacts | HAR files, packet traces, UI snapshots | Redact and limit sharing/retention |

**Principle:** artifacts should contain only outputs intended for testing or release, never a default snapshot of the entire workspace.

### 7.2. Packaging from an Allowlist

Example of packaging source files safely in a Unix environment:

~~~bash
mkdir -p out
tar -czf out/release-source.tgz \
  compose.yaml \
  api/Dockerfile \
  api/server.js \
  config/settings.json \
  .env.example \
  .dockerignore
~~~

This command deliberately **omits** `.env` and `secrets/`. This is an **illustrative source artifact** holding no runtime secrets, so any target environment receiving the artifact must supply valid secrets itself on deployment.

Inspect the **file list** inside before uploading:

~~~bash
tar -tzf out/release-source.tgz
~~~

Do not rely on the filename `release-source.tgz` to assume its contents are safe. Allowlisted files can still hold secrets if edited mistakenly; apply proper review and scanning.

Avoid uncontrolled packaging like:

~~~bash
tar -czf out/everything.tgz .
~~~

This risks sweeping in `secrets/`, `.env`, `.git`, and prior artifacts. This is an **anti-example**, not a command to run in repos with sensitive data.

### 7.3. Do Not Print Full Interpolated Configs When Secrets Exist

~~~bash
docker compose config --quiet
~~~

`config --quiet` validates structure without printing the full configuration model, yet **is not a secret scanner**. If YAML has sensitive values interpolated into `environment`, plain `docker compose config` can emit them in output. Different versions/mechanisms handle display differently; **do not rely on default redaction as a security guarantee**.

Pipeline authors should restrict logs, avoid dumping `env`/`printenv`, and log only non-sensitive details like verified image tags, health statuses, or passed test counts.

### 7.4. Inspect Artifacts Before Sharing

At minimum, verify:

1. **File list**: no `.env`, `secrets/`, private keys, or credential files.
2. **Contents**: no tokens embedded in source, configs, HTML/JS build outputs, logs, or test reports.
3. **Access permissions**: who can download artifacts from CI, for how long, and via which links.
4. **Provenance**: which commit and pipeline produced the artifact.
5. **Retention**: sensible retention policy; purge sensitive artifacts per incident procedures when leaks happen.

Run a secret scanner on the **generated artifacts**, not just the repository. This is especially critical for frontend bundlers that can inline build-time environment variables into distributed JavaScript.

## 8. Hands-On: Node API + PostgreSQL Stack with `configs` and `secrets`

This section provides a complete runnable example on Docker Engine running Linux containers / Docker Desktop with the Compose plugin. The goal is to demonstrate:

- Each service receives **only its own secret**.
- Non-sensitive configuration files are delivered via `configs`.
- No `COPY`ing secrets into images or putting passwords directly in `environment`.
- PostgreSQL uses a named volume, internal network, and healthcheck.
- The API exposes a readiness endpoint **without printing tokens**.

The example uses **dummy** tokens and passwords **for lab use only**. Never use them in real systems.

### 8.1. Prepare the Structure

~~~text
secret-safety-lab/
├── compose.yaml
├── .dockerignore
├── .gitignore
├── .env.example
├── .env
├── api/
│   ├── Dockerfile
│   └── server.js
├── config/
│   └── settings.json
├── secrets/
│   ├── api_token.txt
│   └── db_password.txt
└── out/
    └── (created when packaging)
~~~

On Bash/Zsh:

~~~bash
mkdir -p secret-safety-lab/api secret-safety-lab/config secret-safety-lab/secrets
cd secret-safety-lab
umask 077
printf '%s' 'demo-api-token-change-me' > secrets/api_token.txt
printf '%s' 'demo-db-password-change-me' > secrets/db_password.txt
~~~

On PowerShell:

~~~powershell
New-Item -ItemType Directory -Force secret-safety-lab\api | Out-Null
New-Item -ItemType Directory -Force secret-safety-lab\config | Out-Null
New-Item -ItemType Directory -Force secret-safety-lab\secrets | Out-Null
Set-Location secret-safety-lab

$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/api_token.txt'),
  'demo-api-token-change-me',
  $utf8NoBom
)
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'demo-db-password-change-me',
  $utf8NoBom
)
~~~

On PowerShell/Windows, writing files with `WriteAllText` **does not automatically set restricted ACLs equivalent to `umask 077` on Linux**. For real secrets, enforce permissions via OS administrative controls or a secret manager, rather than relying on the `secrets` directory name.

### 8.2. `.gitignore` and `.dockerignore`

**`.gitignore`:**

~~~gitignore
.env
.env.*
!.env.example
secrets/
out/
artifacts/
coverage/
*.pem
*.key
~~~

**`.dockerignore` at build context root `.`:**

~~~dockerignore
.git
.env
.env.*
!.env.example
secrets/
out/
artifacts/
coverage/
node_modules/
**/*.pem
**/*.key
~~~

The two files have distinct roles:

- `.gitignore` stops Git from adding **untracked** files matching these patterns.
- `.dockerignore` stops matching files from entering the Docker **build context**.
- Neither erases data from Git history or already pushed images.
- Neither automatically excludes secrets from `tar -czf ... .` archives.

### 8.3. `.env.example` and `.env`

Contents of `.env.example`:

~~~dotenv
# Contains non-sensitive configuration only
API_PORT=8080
~~~

Copy to `.env`:

~~~bash
cp .env.example .env
~~~

On PowerShell:

~~~powershell
Copy-Item .env.example .env
~~~

`API_PORT` interpolates the host port. **Do not** add `DB_PASSWORD` or real tokens to `.env.example`.

### 8.4. Non-Sensitive Config `config/settings.json`

~~~json
{
  "displayName": "Secret Safety Lab",
  "featureEnabled": true
}
~~~

This content is delivered via Compose `configs`. If you add credentials to this JSON in the future, it is **no longer a safe config to commit**. Reclassify the data and move credentials into secrets.

### 8.5. `api/Dockerfile`

~~~dockerfile
FROM node:22-alpine

WORKDIR /app
RUN mkdir -p /etc/app

COPY --chown=node:node api/server.js /app/server.js

USER node
EXPOSE 3000
CMD ["node", "/app/server.js"]
~~~

The Dockerfile uses `COPY` for **a single permitted source file**. There is no `COPY secrets/`, `ARG TOKEN`, or `ENV API_TOKEN`.

In production projects, pin verified base images by digest and manage dependency updates. The `node:22-alpine` tag here prioritizes lab readability rather than guaranteeing immutable builds over time.

### 8.6. `api/server.js`

~~~javascript
const fs = require('node:fs');
const http = require('node:http');
const net = require('node:net');

const settings = JSON.parse(
  fs.readFileSync('/etc/app/settings.json', 'utf8')
);

// Verify only that the secret is readable and non-empty.
// NEVER write the token to logs, responses, or errors.
const token = fs.readFileSync('/run/secrets/api_token', 'utf8').trim();
if (!token) {
  throw new Error('Required API token is empty');
}

const dbHost = process.env.DB_HOST || 'db';
const dbPort = Number(process.env.DB_PORT || 5432);

function dbTcpReachable() {
  return new Promise((resolve) => {
    const socket = net.connect({host: dbHost, port: dbPort});
    socket.setTimeout(2000);
    let finished = false;
    const finish = (result) => {
      if (finished) return;
      finished = true;
      socket.destroy();
      resolve(result);
    };
    socket.once('connect', () => finish(true));
    socket.once('timeout', () => finish(false));
    socket.once('error', () => finish(false));
  });
}

const server = http.createServer(async (req, res) => {
  if (req.url !== '/health') {
    res.writeHead(404, {'Content-Type': 'text/plain'});
    res.end('Not found');
    return;
  }

  const reachable = await dbTcpReachable();
  res.writeHead(reachable ? 200 : 503, {
    'Content-Type': 'application/json'
  });
  res.end(JSON.stringify({
    service: settings.displayName,
    ready: reachable
  }));
});

server.listen(3000, '0.0.0.0', () => {
  console.log('API listening on port 3000');
});
~~~

Notable points:

- The token is read from the runtime file and **never appears** in HTTP responses or logs.
- API only opens a TCP connection to check the DB port; it **does not log in, run SQL queries, or verify DB privileges**.
- `settings.displayName` is config data classified as non-sensitive.
- In real applications, secrets may authenticate upstream calls or sign requests. Never put tokens into URLs, exceptions, metric labels, or debug output.

### 8.7. `compose.yaml`

~~~yaml
name: secret_safety_lab

services:
  api:
    image: secret-safety-api:dev
    build:
      context: .
      dockerfile: api/Dockerfile
    ports:
      - "127.0.0.1:${API_PORT:-8080}:3000"
    environment:
      DB_HOST: db
      DB_PORT: "5432"
    secrets:
      - api_token
    configs:
      - source: app_settings
        target: /etc/app/settings.json
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - node
        - -e
        - "fetch('http://127.0.0.1:3000/health').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

networks:
  backend: {}

volumes:
  pg_data: {}

configs:
  app_settings:
    file: ./config/settings.json

secrets:
  api_token:
    file: ./secrets/api_token.txt
  db_password:
    file: ./secrets/db_password.txt
~~~

### 8.8. Explaining Access Boundaries

| Resource | Granted To | Not Automatically Granted To |
| --- | --- | --- |
| `api_token` | Service `api` | `db` |
| `db_password` | Service `db` | `api` |
| `app_settings` config | Service `api` | `db` |
| `pg_data` named volume | Service `db` | `api` |
| `backend` network | Both `api` and `db` | Other containers not attached to the network |

Sharing a network allows API and DB to communicate on listening application ports; it **does not automatically share secrets or volumes**.

API is not granted the database password because this lab only tests TCP. If a real API needs SQL queries, create a **dedicated API credential with least database privilege**, rather than copying the DB admin password to every service.

### 8.9. Run the Stack and Verify Without Printing Secrets

~~~bash
docker compose config --quiet
docker compose build api
docker compose up -d
docker compose ps
~~~

If your Compose plugin supports `up -d --wait`, you can use it to wait for running/healthy status; otherwise monitor `docker compose ps` and healthchecks.

Test the endpoint:

~~~bash
curl -fsS http://127.0.0.1:8080/health
~~~

Example output when DB TCP is ready:

~~~json
{
  "service": "Secret Safety Lab",
  "ready": true
}
~~~

**No token or password appears in the response.**

Verify granted permissions **without reading secret file contents**:

~~~bash
docker compose exec api sh -c 'test -r /run/secrets/api_token && echo "api_token readable"'
docker compose exec api sh -c 'test ! -e /run/secrets/db_password && echo "db_password not granted to api"'
docker compose exec db sh -c 'test -r /run/secrets/db_password && echo "db_password readable"'
docker compose exec db sh -c 'test ! -e /run/secrets/api_token && echo "api_token not granted to db"'
docker compose exec api sh -c 'test -r /etc/app/settings.json && echo "settings config readable"'
~~~

These commands check only existence/readability and print **status labels**, never secret values.

If a "not granted" check fails, inspect the service configuration and mounts. Never print the secret in the terminal to debug.

### 8.10. Verify Secrets Were Not Copied into the Image

Because API's Dockerfile copies only `api/server.js` and the build context excludes `secrets/`, the API image is not designed to contain runtime secrets. You can test:

~~~bash
docker run --rm --entrypoint sh secret-safety-api:dev \
  -c 'test ! -e /run/secrets/api_token && echo "runtime secret absent from image container"'
~~~

This runs the image **without Compose secret mounts**, so `/run/secrets/api_token` should not exist. This is a path check, **not absolute proof** that no secret copy exists in another layer or in image history.

To vet release images, combine Dockerfile review, build context review, image/layer secret scanning, metadata checks, and cache/registry policies. Inspection commands can display sensitive variables if built improperly; run them only in controlled environments and never push raw output to public logs.

### 8.11. Lab Cleanup and Persistent Data

~~~bash
docker compose down
~~~

Standard `down` preserves the `pg_data` named volume. Source files `secrets/api_token.txt` and `secrets/db_password.txt` remain on the host; Compose does not delete them automatically. If these are demo files, clean them up per your policy after finishing the lab.

Never run `down -v` while PostgreSQL data still matters. In real environments, secret and volume lifecycles must be managed separately.

## 9. Secret Files in Local Compose: Understanding Protection Limits

The `secrets` mechanism helps **manage per-service access** and avoid placing sensitive values directly in images or Compose YAML. Yet it has limits you must know.

### 9.1. Host Source Files Still Require Protection

With:

~~~yaml
secrets:
  api_token:
    file: ./secrets/api_token.txt
~~~

the source file may still be an ordinary plaintext file on the host. Anyone with read permissions on the source file or sufficient administrative control over the Docker Engine can access the secret.

Key measures:

- Create the file only in environments with appropriate access controls.
- Restrict ACLs/permissions on the host.
- Do not place source files on broad network shares.
- Do not sync backups into public locations by default.
- Delete unneeded demo files and rotate credentials when necessary.
- In CI/production, consider a secret manager and short-lived provisioning per organizational policy.

### 9.2. Runtime Files Do Not Automatically Become Environment Variables

The service receives `/run/secrets/api_token`; the application must **read the file** or use an image-supported `*_FILE` variable. Docker Compose does not automatically create an `API_TOKEN` variable containing the secret content.

Example supported by the PostgreSQL image:

~~~yaml
environment:
  POSTGRES_PASSWORD_FILE: /run/secrets/db_password
~~~

The variable's value is a **file path**, not the password. Not every image supports `*_FILE` settings; check the image documentation or implement file-reading logic yourself.

### 9.3. Long Syntax and File Permissions Must Be Verified

~~~yaml
services:
  api:
    image: example/api:tested
    secrets:
      - source: api_token
        target: api_token
~~~

Long syntax expresses source/target mappings and permission attributes under the Compose Specification. However, in local Docker Compose with `file` sources implemented via bind mounts, `uid`/`gid`/`mode` are not always enforced as expected. Never conclude from a single YAML field that a secret file is readable only by a specific UID.

Verify permissions **inside the actual container**, check host policies, and validate non-root process needs. Never run `chmod 777` on secret files as a quick fix for access errors.

### 9.4. Changing a Secret Does Not Make Every Process Update Automatically

An application may read secrets **only once at startup**, as in the Node example. If a secret is rotated, a running process may keep using the old value. How local Compose mounts files, how source files are replaced, and inotify behavior all affect whether changes are seen.

A safe rotation workflow must define:

1. Creating the new credential.
2. Re-provisioning the secret file to the managed source.
3. Ensuring services re-read the secret via a supported method; **controlled recreate/restart** may be required.
4. Verifying functionality with the new credential.
5. Revoking the old credential.
6. Recording the change in an audit log without printing secret values.

Never assume secrets automatically "hot reload" just because the host file changed.

## 10. From Git to Registry: Controlling the Entire Supply Chain

A release workflow must watch multiple layers:

~~~mermaid
flowchart LR
    C["Source + Git"] --> B["Docker build context"]
    B --> I["Image + build cache"]
    I --> R["Registry"]
    C --> T["CI test + logs"]
    T --> A["Shared artifacts"]
    S["Secret manager / securely provisioned files"] -->|"Runtime secrets"| D["Granted containers"]
    R --> D
~~~

A secret can slip into any node if processes allow copying or printing it.

### Controls at Every Stage

| Stage | Check Before Advancing | Example Mistake |
| --- | --- | --- |
| Before commit | `.gitignore`, tracked files, secret scan | Password added to `config.json` |
| Before Docker build | `.dockerignore` and `COPY` review | Build context includes `secrets/` |
| During Docker build | Build-time secret mount, no `ARG`/`ENV` credentials | Token appears in a layer |
| Before image push | History/metadata review, image scanner | Image contains `.npmrc` file |
| At container runtime | Per-service secret grants, mount checks | Every service receives the DB password |
| Before artifact upload | Path allowlist, artifact secret scan | ZIP includes `.env` and token logs |
| After release | Retention, audit, rotation | Public artifact holds old token |
| During an incident | Revoke/rotate, investigate leak scope | Deleting commit without revoking token |

**Reproducibility across dev/CI does not require sharing identical secret values.** We need identical **delivery mechanisms, mount names, permissions, app flows, and tests**; actual credentials should differ per environment and follow separate lifecycles.

## 11. Safe CI Pipelines: What to Check Before Building and Uploading?

A sample pipeline can follow these steps. This is a **general workflow**, independent of any specific CI vendor.

### 11.1. Prepare Data

- Check out the exact commit.
- Provision `secrets/api_token.txt` and `secrets/db_password.txt` from a secret manager or CI secret store into the workspace **only for the duration the job needs them**.
- Never print secrets with `echo`, `cat`, `printenv`, or shell tracing.
- Set file permissions/ACLs suitable for the runner and container runtime.
- Pick a distinct project name if multiple jobs share a Docker Engine.

### 11.2. Check Before Docker Build

In the Git repo, verify known secret files are untracked:

~~~bash
git ls-files -- secrets/
git check-ignore -v -- secrets/api_token.txt
git check-ignore -v -- secrets/db_password.txt
docker compose config --quiet
~~~

Verify via path output, never by printing contents. If `git ls-files -- secrets/` outputs any paths, **halt the release pipeline and investigate**; do not assume `.gitignore` fixed history.

At the same time, run secret scanners configured for both the repo and artifacts. Scanners should run before push/upload and fail the step on unresolved findings.

### 11.3. Build and Run Integration Checks

~~~bash
docker compose build api
docker compose up -d
docker compose ps
~~~

In CI, replace manual checks with automated tests:

- API health returns success status without containing tokens.
- API can read `api_token` and is not granted `db_password`.
- DB can read `db_password` and is not granted `api_token`.
- PostgreSQL is healthy and holds test data in its named volume if needed.
- Inspection tools find no secrets in image build outputs or metadata.

Use consistent Docker context and `--env-file`/`-p` flags across commands; a different project name can make CI talk to the wrong stack or volume.

### 11.4. Package Artifacts from an Allowlist

Example source artifact:

~~~bash
mkdir -p out
tar -czf out/release-source.tgz \
  compose.yaml \
  api/Dockerfile \
  api/server.js \
  config/settings.json \
  .env.example \
  .dockerignore
tar -tzf out/release-source.tgz
~~~

Upload only after reviewing the file list and running scanners. Do not reuse unverified old artifacts. If the pipeline releases an **image**, push the scanned image itself—no need to attach secret files alongside it.

### 11.5. Job Cleanup

- Remove containers and networks created by the job using the exact project name.
- Delete temporary secret files per runner workflow and data policy.
- Never upload the entire workspace after tests run.
- Restrict viewer access to artifacts/logs and set sensible retention.
- Never assume deleting a file inside a container removes copies on the runner, Git history, images, or registries.
- On shared runners, avoid blindly wiping volumes or caches belonging to other jobs.

Even though the lab uses file secret sources, in production infrastructure prefer short-lived credentials, least privilege, and secret manager auditing.

## 12. If a Secret Leaked: Incident Response in the Right Order

This is an **incident**, not merely a `.gitignore` bug.

### Step 1 — Contain Impact Immediately

- Identify which secret leaked, which systems use it, and what permissions it grants.
- Revoke or rotate the credential per governance procedures. For private keys or broad tokens, prioritize this over cleaning up files.
- If active exploitation is possible, notify security/operations teams and apply appropriate access restrictions.

### Step 2 — Locate Possible Remaining Copies

- Git working tree, index, commit history, pull requests, and clones.
- Built Docker images, layers, registry tags/digests, and build caches.
- CI artifacts, test reports, logs, shell history, and crash dumps.
- Secret files copied to other machines, volumes, or containers.
- Caches/CDNs and external storage if artifacts were shared.

You do not need to **print the raw credential** to scope exposure: use paths, data types, metadata, and redacted scanner results per procedure.

### Step 3 — Eliminate the Leak Source

For example:

- Fix the Dockerfile so it does not `COPY` secrets or pass tokens in `ARG`/`ENV`.
- Add `.dockerignore`/`.gitignore` in the right locations.
- Switch CI packaging/builds to an allowlist.
- Move credentials from regular configs to a secret manager or Compose `secrets`.
- Fix logging/test frameworks to redact headers, cookies, tokens, and DB URLs.

If the secret entered an image layer, **deleting the file in a later layer is not enough**. Build cleanly from fixed sources, inspect the new image, and handle old images/caches/registries according to policy.

### Step 4 — Handle History and Old Copies

Rewriting Git history or deleting remote artifacts reduces exposure of known copies, yet cannot guarantee anyone who pulled earlier lost their copy. Thus **rotation/revocation remains the core action**.

When force-pushing rewritten history is necessary, coordinate with repository owners since it affects branch protection, collaborator clones, CI, and commit references.

### Step 5 — Prevent Recurrence

- Add automated checks to pre-commit and CI.
- Scope permissions and grant secrets strictly per service/need.
- Scan artifact and image contents after building.
- Shorten retention of logs/artifacts containing unnecessary data.
- Practice credential rotation and service restoration drills.
- Document root cause, process changes, and owners.

**Never treat renaming a file or moving a secret into `secrets/` as completing the response.** The permissions held by the exposed credential are the risk you must eliminate.

## 13. Common Mistakes and How to Verify

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| Added `.gitignore` yet secret stays in commits | File was tracked previously | `git ls-files`; untrack, rotate, and scrub history per policy |
| `docker compose config` displays password | Password interpolated into `environment` or YAML config | Move to secret files; avoid logging rendered configs |
| Image contains `secrets/api_token.txt` | Build context unignored or Dockerfile `COPY . .` | Fix context/`.dockerignore`/`COPY`; rebuild cleanly and rotate if needed |
| Removed secret in later layer yet scanner detects it | Secret remains in prior layer/cache | Exclude from build from the start and replace published images |
| `api` service reports `/run/secrets/api_token` missing | Secret not granted, wrong name/target, missing source file | Check `services.api.secrets` and top-level `secrets` |
| `db` cannot find password | Wrong `POSTGRES_PASSWORD_FILE` or unreadable source file | Check path, mount permissions, and logs without printing secret |
| Non-root container cannot read secret | Host/mount file permissions incompatible | Check runtime/OS behavior; never use `chmod 777` |
| Config file contains real token | Confused `configs` with secret store | Move sensitive fields to `secrets` and rotate |
| Test report contains Authorization header | Test framework logs full HTTP requests | Redact before writing/uploading |
| CI artifact contains `.env` | Packaged whole workspace instead of allowlist | Switch packaging script to allowlist; scan artifacts |
| Token gone after source fix yet old image still has it | Registry/cache/published image holds old copy | Remediate each storage location, rebuild, replace image, and rotate |
| Edited secret file content yet app uses old token | App reads once, runtime has not reloaded | Plan controlled rotation and recreate/restart |
| Both services can read every secret | Overly broad grant config or shared volume/file | Grant each secret only to the service needing it |
| Scanner reports clean yet token still leaked | Scanner lacks pattern or wrong exclusion rule | Review sensitive data and artifact scopes manually |
| Dockerfile uses `ARG` to pass password | Build-time argument mistaken for security control | Switch to BuildKit secret mounts |
| DB exposed on host despite proper secret grants | Overly broad network/`ports` or weak auth | Segment networks, restrict published ports, enforce auth and TLS |

### Diagnostic Flow by Leak Location

~~~text
Where did the secret appear?
         │
         ├── Git → tracked files, history, clones, rotation
         │
         ├── Image → context, .dockerignore, COPY, ARG/ENV, layers/cache
         │
         ├── CI artifact → packaging script, allowlist, report/log scan
         │
         └── Runtime → secret grants, mounts, app logs, env/inspect
                              │
                              ▼
                    Reduce privileges + rotate if exposed
                              │
                              ▼
                    Re-verify before releasing
~~~

Any single tool inspects only **one layer**. For instance, `docker compose config --quiet` does not scan Git history; `git check-ignore` does not scan image layers; `docker image inspect` does not prove a ZIP artifact is free of secrets.

## 14. Review Checklist Before Pushing Images or Sharing Artifacts

| Question | Evidence or Action |
| --- | --- |
| Are any secret files in the Git index? | `git ls-files -- secrets/` is empty; other tracked files reviewed |
| Does `.gitignore` have the right scope? | `git check-ignore -v` on test files |
| Was the file ever committed before? | Check history per procedure; rotate if exposed |
| Is `.dockerignore` at the right context root? | Match `build.context` against ignore file location |
| Does the Dockerfile have uncontrolled `COPY . .`? | Review file allowlist and all copy paths |
| Do any `ARG`/`ENV` fields hold credentials? | Remove from Dockerfile and build invocations |
| Does the build require authentication? | Use BuildKit secret mounts; keep out of layers/logs |
| Does `configs` contain sensitive data? | Review committed JSON/YAML |
| Are runtime secrets granted only to needed services? | Audit `services.*.secrets` and verify mounts |
| Do source secrets have safe host permissions? | ACL/mode, secret manager, cleanup |
| Does the app log or return tokens? | Redaction tests and error-path review |
| Was the image scanned before pushing? | Scanner results on the actual artifact/image |
| Does the artifact contain only allowlisted files? | `tar -tzf` or ZIP file listing |
| Do CI logs/artifacts have sensible retention? | View permissions and automatic expiration |
| Do tokens have a rotation/revocation path? | Runbook and assigned owner |
| Do databases have proper networks and storage? | No unnecessary DB port publishing, named volumes, backups |
| Is CI reproducible without sharing real credentials? | Same mount structure and tests, environment-specific secrets |

A "green pipeline" is insufficient if credentials entered images or artifacts. Acceptance criteria must include **evidence that secrets were not packaged or logged**, alongside an incident response plan when scanners or audits detect leaks.

## 15. Exercises and Self-Test Scenarios

**Exercise 1 — Classification.** `config/settings.json` contains a feature flag and `private_api_key`. Which part belongs in Compose `configs` and which must move to `secrets`? Why doesn't the filename `settings.json` determine security?

**Exercise 2 — Git Ignore.** `secrets/db_password.txt` was committed last week. Later you add `secrets/` to `.gitignore`. Has the file vanished from Git history? State the command to stop tracking it and the highest-priority action for the exposed password.

**Exercise 3 — Build Context.** Compose uses `build.context: .`, the Dockerfile runs `COPY . .`, and the repo has `secrets/api_token.txt`. What can cause the token to end up inside the image? Name two preventive layers in the Dockerfile and `.dockerignore`.

**Exercise 4 — Layers.** A Dockerfile `COPY`s a token to `/tmp/token`, then runs `RUN rm /tmp/token`. Why can the token still be recovered from image layers? What is the right fix?

**Exercise 5 — Build-Time vs. Runtime.** An `npm ci` step needs auth for a private package registry, while the running app does not need that token. Should you use `build.secrets` or `services.api.secrets`? Show how to mount it only in the build step.

**Exercise 6 — Separating Permissions.** In the section 8 stack, should `api` be able to read `db_password`? Should PostgreSQL be able to read `api_token`? Write checks using `test -r` or `test ! -e` without printing secret contents.

**Exercise 7 — Config vs. Secret.** Compare `config/settings.json` and `secrets/api_token.txt` in the lab. Which file may appear in a source artifact allowlist? Does mounting both read-only mean they have equal sensitivity?

**Exercise 8 — CI Artifacts.** A script runs `tar -czf release.tgz .` and uploads it for testers. List files that could be swept in and design an allowlist packaging command.

**Exercise 9 — Logs.** An API logs all request headers for debugging. The `Authorization` header appears in CI reports. How would you fix logging behavior, clean up artifacts, and handle the credential?

**Exercise 10 — Image Metadata.** Why is `ENV DB_PASSWORD=...` in a Dockerfile dangerous even if pushed to a private registry? What kinds of information can `docker image inspect` reveal?

**Exercise 11 — Rotation.** A database password was committed to a branch pulled by many people. Order your priorities among revoking/rotating, fixing source/CI, handling history, and incident notification. Why doesn't deleting the commit replace rotation?

**Exercise 12 — Lab Practice.** Deploy the Node API + PostgreSQL stack from section 8, run `curl /health`, and inspect service-specific secrets. Prove the endpoint returns no tokens while API reads its token file and DB reads its password file.

**Exercise 13 — Checking Files on the Image.** Run the API image without Compose mounts and confirm `/run/secrets/api_token` is absent. Explain why this check is useful yet still does not replace image/layer scanners.

**Exercise 14 — Analyzing Misconceptions.** One person says, "I added `.dockerignore`, so I don't need `.gitignore`," and another says, "I added `.gitignore`, so `tar .` artifacts will be safe." Explain where both claims fail.

**Exercise 15 — CI and Environments.** Design a multi-container test pipeline: checkout, fetch secrets from a secret manager, verify Git, build image, grant secrets, run healthchecks, package allowlisted artifacts, and clean up. Specify which steps **must never print credentials**.

**Exercise 16 — Real Incident.** A token appeared in Git history, container logs, and a pushed image. List the three locations to remediate, prioritize them by risk, and describe how to verify once the token is replaced.

**Completion criteria:** You accurately distinguish `configs` from `secrets`, prevent secrets from being tracked or entering build contexts/layers/artifacts, use build-time and runtime secret mounts with proper scoping, verify with non-disclosing commands, and outline a rotation workflow during incidents.

## Conclusion

**Protecting secrets is an end-to-end process**, not merely dropping files into `secrets/` or writing `secrets:` in Compose. `.gitignore` reduces the risk of committing new files, `.dockerignore` reduces the risk of sending files into build contexts, BuildKit secret mounts protect build-time credentials, and Compose runtime `secrets` deliver files only to authorized containers. **No single mechanism automatically protects Git history, image layers, CI logs, or published artifacts.** Therefore, review Dockerfiles, package via allowlists, scope service permissions, scan before pushing/uploading, and plan immediate revocation/rotation whenever credentials show signs of exposure. Combining non-sensitive configs, properly scoped secrets, networks/volumes/healthchecks, and CI controls lets teams build reproducible development and integration testing Compose stacks without copying secret credentials into shared locations.
