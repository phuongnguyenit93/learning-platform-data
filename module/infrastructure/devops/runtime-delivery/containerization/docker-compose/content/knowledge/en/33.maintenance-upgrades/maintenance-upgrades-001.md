# Managing compose.yaml, Template Files, and Operational Documentation in Git

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Maintenance and Upgrades  
> **Lesson:** Managing `compose.yaml`, Template Files, and Operational Documentation in Git

## Learning Objectives

After this lesson, you will be able to:

1. Explain why Git is the **version-controlled source of desired state** for a Docker Compose application, but **not the place to store runtime data, passwords, or backups**.
2. Accurately classify what should be committed: `compose.yaml`, intentional overrides, `.env.example`, Dockerfiles, healthchecks, verification scripts, `README`, runbooks, ADRs, changelogs; and what must stay outside Git: real `.env` files, secret values, uploaded data, database dumps, and container volumes.
3. Design a repository structure with a **safe baseline configuration**, where `compose.dev.yaml` and `compose.prod.yaml` are explicitly selected with `-f`, preventing incidents where debug overrides are loaded automatically.
4. Use Git to inspect, review, and trace configuration changes: `git status`, `git diff`, `git diff --cached`, `git log`, branches, pull requests, protected branches, `CODEOWNERS`, and commits/tags/releases.
5. Explain why `.gitignore` does not remove secrets that have already appeared in Git history; combine `.dockerignore`, secret scanning, and rotate/revoke procedures.
6. Turn template files into **operational contracts**: listing required variables, non-secret values, instructions for creating real files, interpolation rules, and Bash/PowerShell command examples.
7. Write operational documentation describing startup, readiness, log observation, data operations, backup/restore, upgrades, and rollbacks instead of merely writing "run `docker compose up`".
8. Build a Python API + PostgreSQL 17 lab with file-backed secrets, named volumes, frontend/backend networks, healthchecks, smoke tests, and two modes (dev/release-preview) from the same Git source.
9. Validate the **effective Compose model** after merging and environment interpolation, preventing CI from accepting invalid files/host ports/bind mounts instead of checking YAML syntax alone.
10. Distinguish **application/config/image rollback** from **schema/database/data rollback**, and identify the release metadata required for responsible recovery.

## 1. Git Manages "Desired State", Not Docker Engine or Backups

A Compose application has at least three layers of information:

~~~mermaid
flowchart LR
    G["Git<br/>Compose, Dockerfile, templates, docs"] --> CI["CI review/validate/build"]
    CI --> IMG["Image registry<br/>digest/artifact"]
    G --> DEP["Deploy approved Compose model"]
    IMG --> DEP
    SEC["Secret provider<br/>credentials/keys"] --> DEP
    DEP --> RUN["Docker Engine<br/>containers, networks, health"]
    RUN --> DATA[("Persistent data<br/>volumes / binds / external DB")]
    DATA --> B["Backup/DR store<br/>independent lifecycle"]
~~~

**Git** answers: "Which configuration was approved?", "Who changed what?", "Why?", "What template file corresponds to this version?", and "Which commands are needed to rebuild the topology?".

**Docker Engine/Compose** answers: "Which containers are running?", "Which model is actually applied?", "Which networks/volumes/mounts were created?", and "What is the health status?".

**Storage/secret/backup systems** answer: "Where is data that must be preserved stored?", "Who can read the keys?", "What snapshots/PITR/offsite backups exist?", and "Has restore been rehearsed?".

Putting `compose.yaml` in Git **does not** automatically back up a PostgreSQL named volume, user files, or an external managed database outside Compose. Conversely, having a DB backup without the image version, schema, secrets, and restore documentation can push recovery time past target objectives.

### 1.1. Questions That Must Have Answers After Every Release

- Which commit/tag/PR produced the running Compose model?
- Which exact **set of `-f` files and merge order** were used?
- Which Docker Compose plugin/Engine version ran?
- Which **image digest** do `API_IMAGE` and service images point to?
- Which environment variables were interpolated and which source provided them?
- From which provider are secrets supplied, rather than raw values?
- Which volumes, bind mounts, and external dependencies hold critical state?
- Who reviewed the change, and which tests were executed?
- Is rolling back config/image to the previous version compatible with the current DB schema?

If these details cannot be verified, rolling back a Compose file from Git is merely **retrying an old configuration**, not necessarily a safe recovery.

## 2. Rules for What to Commit and What Not to Commit

| Component | Git? | Rationale and Notes |
| --- | --- | --- |
| `compose.yaml` | **Yes** | Service graph, networks, volumes, healthchecks, secret *references* |
| `compose.dev.yaml` | Yes if it contains only dev options and is reviewed | Explicitly selected with `-f`; never used in prod |
| `compose.prod.yaml` | **Yes** | Release policy, without embedded credentials |
| `.env.example`, `.env.production.example` | **Yes** | Documents variable names and non-sensitive sample values |
| Real `.env`, `.env.production` | **No** | May contain machine/runner-specific info, secrets, or sensitive endpoints |
| `Dockerfile`, `.dockerignore` | **Yes** | Defines artifact/build context and prevents accidentally copying data |
| Source code, migrations, healthcheck scripts | **Yes** | Reproduces image and behavior |
| `README.md`, `docs/OPERATIONS.md`, `docs/adr/*` | **Yes** | Operations, architectural decisions, operational responsibilities |
| `CHANGELOG.md`, release notes, CI policy scripts | **Yes** | Behavior history and release gates |
| Passwords, API tokens, private keys, KMS key values | **No** | Keep in a secret provider or managed source |
| Named volume/anonymous volume content | **No** | Docker Engine data, not Git content |
| `uploads/`, `backups/`, `*.dump` | **No** | May contain PII/business data |
| Generated `docker compose config` with raw env | Do not auto-commit | Interpolated model may contain sensitive values/host paths |
| Full logs/`docker inspect` output | Do not auto-commit | May expose environment, topology, and secrets |
| Container image layers/tarballs | Not by default | Use registry/artifact management with provenance |
| Local editor settings | Selective | Commit only non-sensitive settings that benefit the whole team |

**Principle:** Commit **the definitions needed to reproduce**, do not commit **live state or credentials**. For files containing real data that look like configuration, a data owner must approve before adding them to the repo.

## 3. Designing a Predictable Repository Structure

Reference structure for a Compose application:

~~~text
compose-git-lab/
├── compose.yaml
├── compose.dev.yaml
├── compose.prod.yaml
├── .env.example
├── .env.production.example
├── .gitignore
├── .gitattributes
├── README.md
├── CHANGELOG.md
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   └── app.py
├── scripts/
│   └── check_release_model.py
├── docs/
│   ├── OPERATIONS.md
│   ├── DATA-RECOVERY.md
│   └── adr/
│       └── 0001-compose-source-of-truth.md
└── local-secrets/
    └── db_password.txt        # LOCAL ONLY, ignored by Git
~~~

The `*.md`, YAML, Python/Dockerfile, and template files **are described in this lesson**. Learners create these files themselves following the illustrative content; this Knowledge lesson does not require creating any additional files in the module's actual workspace.

### Role of Each Group

**Deployable configuration:**

- `compose.yaml`: service graph and secure defaults.
- `compose.dev.yaml`: additions meant only for dev.
- `compose.prod.yaml`: release configuration; must not bring dev overlays into the final model.
- `api/Dockerfile`: buildable/rebuildable image artifact.
- `scripts/check_release_model.py`: checks effective model policy.

**Template files:**

- `.env.example`: required variable names and values for lab/dev use only.
- `.env.production.example`: release-preview input contract, **containing no secret values**.

**Operational documentation:**

- `README.md`: prerequisites and quickstart.
- `docs/OPERATIONS.md`: startup/shutdown, health/logs, common issues.
- `docs/DATA-RECOVERY.md`: volumes/secrets, backup/restore, data loss safeguards.
- ADR: records long-term decisions and rejected alternatives.
- `CHANGELOG.md`: notable release changes.

**Local/runtime:**

- `local-secrets/`, `.env`, backups, logs, and DB data must remain outside Git tracking. Local private paths may exist in the lab project because they are ignored; production should use a provider/runner directory with proper ACLs.

## 4. Defining a Safe Baseline Compose File

The baseline file should express **the minimal service graph and resources**, without enabling debug/interactive consoles by default, without mounting source code by default, and without publishing DB host ports.

High-level example:

~~~yaml
services:
  api:
    image: "${API_IMAGE:?API_IMAGE required}"
    environment:
      APP_MODE: production
      APP_DEBUG: "false"
    depends_on:
      db:
        condition: service_healthy
    networks:
      - frontend
      - backend
  db:
    image: postgres:17-alpine
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    networks:
      - backend

volumes:
  pg_data: {}

secrets:
  db_password:
    file: "${DB_PASSWORD_FILE:?DB_PASSWORD_FILE required}"
~~~

This expresses **references**, without containing password values. The lab in later sections provides the complete files, along with API code, HTTP/SQL probes, and the Git workflow.

### 4.1. Why Not Put `build` in the Production Baseline?

A release artifact should be built/tested/scanned in CI, then deployed using a verified image, preferably by digest in real deployments. If production still includes `build: ./api`, running `up --build` could replace the running image with host code outside the verified pipeline.

The dev overlay may add `build`, but the release model must **no longer have the `build` key**.

### 4.2. Why Not Default to `APP_DEBUG=true`?

If a deployment environment forgets to override it or a dev file is loaded automatically, a debugger or diagnostic endpoint could appear where it should not. Setting the baseline to `false` and enabling it only in an **explicitly selected** dev file reduces this risk.

### 4.3. Healthchecks Are Also an Operational Contract

Healthchecks should be stored in Git because they affect `up --wait`, dependency ordering, and alerting. If you change the `/ready` route and forget to update the test, a deployment can become unhealthy even though the app is alive.

Distinguish between:

- Liveness: is the process/service serving at a minimal level?
- Readiness: is it ready for dependent requests/traffic?
- DB client SQL auth: do the credentials and schema actually work?
- HTTP end-to-end: can callers reach the API through the network/proxy?

`pg_isready` checks PostgreSQL's readiness to accept connections; **it does not verify passwords or SQL schemas**.

## 5. `.env.example` Is a Contract, Not a Password Store

A good `.env.example` must answer:

1. Which variables are required?
2. Are there safe defaults?
3. Is a value used for **Compose interpolation** or passed into the **container environment**?
4. Does the variable hold a secret value or only a path to a secret file?
5. How do dev, CI, and production differ in where values come from?
6. When a value is missing, will the CLI fail fast or silently use an empty string?

Example:

~~~dotenv
# Dev artifact — do not use this tag to deploy production.
API_IMAGE=compose-git-api:dev

# Only a path to the secret source file, not a password.
DB_PASSWORD_FILE=./local-secrets/db_password.txt

# Publish on loopback only in the dev overlay.
DEV_API_PORT=8088
~~~

In Compose:

~~~yaml
image: "${API_IMAGE:?set API_IMAGE}"
secrets:
  db_password:
    file: "${DB_PASSWORD_FILE:?set DB_PASSWORD_FILE}"
~~~

The `${VAR:?message}` syntax forces Compose to stop interpolation if the value is missing/empty, which is useful for required configuration.

### 5.1. `.env` Differs from `env_file`

- `.env` and `--env-file`: variable sources for CLI interpolation in the Compose model.
- `environment`: variable values injected into the container runtime.
- `services.<name>.env_file`: can inject a file's contents into the container's environment.
- `secrets`: mounts a **file** into the specified service.

Putting a raw password in `.env` and interpolating it into `environment.POSTGRES_PASSWORD` can still expose it via environment metadata, logs, and tool output. For secrets, prefer file-backed secrets/secret managers and `*_FILE` variables when supported by the image.

### 5.2. Template Files Must Not Contain Fake "Real-Looking" Secrets

A sample string like `DB_PASSWORD=MyProdPassword123` is easily copied into real environments. Better:

~~~dotenv
# DB_PASSWORD_FILE: path provisioned by the runner/secret provider at deploy time
DB_PASSWORD_FILE=./local-secrets/db_password.txt
~~~

If documentation must include an example token, mark it **local-only** and explain how to generate/rotate it; never share a demo token with production.

### 5.3. Do Not Commit Generated Environments

Do not run `docker compose config` with production secrets/env and commit the output to `config-resolved.yaml` just to make auditing "easier". Instead, store:

- Reviewed templates/references in Git.
- Release manifests with image digests and **non-sensitive** metadata.
- Secret references/rotation events in an authorized system.
- CI policy pass/fail results and tool versions.

Secret values must reside where proper ACLs and lifecycles apply.

## 6. `.gitignore`, `.dockerignore`, `.gitattributes`: Three Different Purposes

### 6.1. `.gitignore` Prevents Accidentally Tracking New Files

~~~gitignore
# Local interpolation values and provider-written files
.env
.env.*
!.env.example
!.env.production.example

# Persistent or sensitive runtime files
local-secrets/
uploads/
backups/
*.dump
*.sql.gz
*.key
*.pem

# Python/editor/runtime
__pycache__/
*.pyc
.DS_Store
~~~

Notes:

- `.gitignore` **does not untrack** a file that was already committed earlier.
- Overly broad wildcards can ignore important template files; use intentional exceptions as shown above.
- If a secret ever entered Git history, deleting the file and updating ignore **does not revoke the credential**; you must rotate/revoke it.
- `.gitignore` is a layer against operator error, **not a substitute for secret scanning and review**.

Check tracked files:

~~~bash
git ls-files
git status --short
git status --short --ignored
git check-ignore -v .env
git check-ignore -v local-secrets/db_password.txt
~~~

`git check-ignore` shows the rule causing a file to be ignored; for previously tracked files, also check `git ls-files`/`git status`. Do not print secret contents to the terminal just to test ignore rules.

### 6.2. `.dockerignore` Restricts the Build Context

In `api/.dockerignore`:

~~~dockerignore
.git
.env
.env.*
local-secrets/
secrets/
uploads/
backups/
*.key
*.pem
__pycache__/
*.pyc
~~~

If `build.context: ./api`, only files under that context are sent to the builder. `.dockerignore` protects specifically the **image build**, unlike `.gitignore` which protects Git tracking. A secret outside the build context is not copied into the image; you must still audit Dockerfiles/scripts because build code could actively fetch secrets over the network, via `ARG`, or log them.

### 6.3. `.gitattributes` Stabilizes Line Endings

~~~gitattributes
*.yaml text eol=lf
*.yml  text eol=lf
*.sh   text eol=lf
*.py   text eol=lf
*.md   text eol=lf
Dockerfile text eol=lf
*.ps1  text
~~~

For YAML/Python/shell scripts, consistent LF helps Linux CI avoid CRLF errors. Windows PowerShell may handle `.ps1` files according to your team's convention; check encoding/BOM and toolchains rather than applying an untested rule across all runners.

Note: editing `.gitattributes` can produce a large line-ending diff; make it a separate change when a repo already has history to avoid obscuring business changes.

## 7. Compose Overrides, Merging, and Risks from Git

### 7.1. Select Files Explicitly with `-f`

Dev:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

Release:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml config
~~~

When using `-f` explicitly, you know which files participate and their merge order. Do not name a debug/dev file `compose.override.yaml` in a deployment repository if you want to prevent the CLI from loading it automatically when Compose runs without file flags.

### 7.2. A Later Prod File Does Not Automatically Remove Dev Mounts

For example, the dev file adds:

~~~yaml
services:
  api:
    build:
      context: ./api
    ports:
      - "127.0.0.1:8088:8000"
    volumes:
      - ./api/app.py:/app/app.py:ro
~~~

The prod file only specifies:

~~~yaml
services:
  api:
    environment:
      APP_DEBUG: "false"
~~~

Running by mistake:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml -f compose.prod.yaml config
~~~

can still retain **`build`, the host port, and the bind mount** from the dev file. Compose merging does not simply mean "the later file overwrites every list/object". While tags like `!reset`/`!override` exist in supported versions, production should not rely on cleaning up an accidentally loaded dev overlay. **Never include the dev file in the release model in the first place.**

### 7.3. `COMPOSE_FILE`, `COMPOSE_PROFILES`, `--env-file`, and `-p`

These factors can cause two people who checked out the exact same commit to run **different effective models**:

- `COMPOSE_FILE` can supply a default file list if the CLI does not override it.
- `COMPOSE_PROFILES`/`--profile` selects optional services; it is not RBAC.
- `--env-file`/shell environment changes interpolation values.
- `-p`/`COMPOSE_PROJECT_NAME` changes container, network, and named volume names, but **does not isolate host ports or Docker daemon privileges**.
- A different Docker context sends commands to a different Engine, potentially a production host.

Operational docs need **exact commands** with `--env-file`, `-p`, `-f`, and a `docker context show` check—not just "run Compose as usual".

### 7.4. Inspecting Raw YAML Alone Is Not Enough

~~~bash
docker compose --env-file .env \
  -p compose_git_dev \
  -f compose.yaml -f compose.dev.yaml \
  config --quiet
~~~

`config --quiet` checks structure, but does not prove images/builds/mounts/health work. `config --format json` can be checked by a parser/guard for policy compliance **after merging**.

## 8. Image Tags, Digests, and Reproducibility of a Commit

A commit containing:

~~~yaml
image: postgres:17-alpine
~~~

is better than specifying no version at all, but the `17-alpine` tag **can change its image digest over time**. If exact rollback is required, the release manifest should record:

- Registry/repository and deployed image digest.
- Source commit/tag that built the image.
- Build pipeline/test/scan/provenance record.
- Compose commit/tag and resolved non-sensitive config.
- Engine/Compose versions and target architecture when relevant.
- Database engine major version and schema/migration version.

Production syntax is typically:

~~~yaml
services:
  api:
    image: "registry.example.com/team/api@sha256:<verified-digest>"
~~~

This is **illustrative**; the bracketed digest is a non-runnable placeholder. The lab below uses `compose-git-api:release-preview` for convenience because it requires no registry; **that local tag does not replace the image digest requirement in real production**.

### 8.1. A "Git Tag" Is Not a Docker Image Digest Either

A Git tag identifies a revision or release metadata; it does not pin a Docker artifact in a registry. Two different images can be built from the same source commit due to differing toolchains/base images/inputs. When high reproducibility is required, record the actual digest and build provenance.

### 8.2. Do Not Put Secrets in Build Layers

Risky pattern:

~~~dockerfile
ARG PRIVATE_TOKEN
ENV PRIVATE_TOKEN=$PRIVATE_TOKEN
RUN echo "$PRIVATE_TOKEN" > /tmp/token
~~~

Credentials can leak into image config/cache/history/logs. If a build genuinely needs a token, use BuildKit build secrets with appropriate scoping/expiry; do not put raw tokens into Git, Dockerfiles, or arbitrary `--build-arg` flags.

## 9. Operational Documentation Is Part of a Configuration Change

When changing:

~~~yaml
healthcheck:
  test: ["CMD", "python", "-c", ".../ready..."]
~~~

you must verify whether `README`, runbooks, and smoke tests still call the right endpoint. When changing a named volume target or database major version, you must update the **data recovery runbook**, not just `compose.yaml`.

A good pull request contains **both the configuration change and the affected documentation updates together**.

### 9.1. Each Document Answers a Set of Questions

| Document | Contents to Maintain |
| --- | --- |
| `README.md` | Prerequisites, quickstart, links to runbooks, non-production nature of the lab |
| `.env.example` | Contract of variables and non-sensitive paths |
| `docs/OPERATIONS.md` | Up/down/restart, logs, health, ports, profiles, troubleshooting |
| `docs/DATA-RECOVERY.md` | Named volumes, bind paths, external stores, backup/restore, dangerous operations |
| ADR | Architectural decisions, context, trade-offs, and rejected alternatives |
| `CHANGELOG.md` | Operationally impactful changes, migrations, deprecations |
| PR template | Risks, evidence, rollback, secrets review, data impact |
| Release notes | Exact image digests/Compose revision, change window, compatibility |
| `CODEOWNERS` | Parties required to review changes to sensitive services/config/policies |

### 9.2. A "Runbook" Must Be Sufficient for Someone Else to Execute

A runbook should not merely say:

~~~text
Run docker compose up.
Check if service works.
~~~

It must specify **working directory, Docker context, exact file list/env file/project name, preflight, health checks, expected output, error handling, timeouts, data backup, and rollback**. Any command capable of deleting data must carry a warning.

### 9.3. Keep Docs Near Code, Without Mixing in Sensitive Data

Docs may record a secret *identifier* (`db_password`), logical path (`/run/secrets/db_password`), owner, and how to request access. Never write password values, tokens, production dumps, private keys, or incident docs containing PII directly into the repo.

## 10. Controlled Change Lifecycle and Review

~~~mermaid
flowchart TD
  A["Issue / upgrade request"] --> B["Branch + edit Compose/templates/docs"]
  B --> C["git diff + secret scan + config checks"]
  C --> PR["Pull request + owner review"]
  PR --> D{"CI, policy, and docs pass?"}
  D -->|"No"| FIX["Fix code/config/docs"]
  FIX --> C
  D -->|"Yes"| MERGE["Merge to protected branch"]
  MERGE --> BUILD["Build/test image + record digest"]
  BUILD --> DEP["Deploy with right context/project/model"]
  DEP --> SMOKE{"Health + HTTP/SQL checks?"}
  SMOKE -->|"Fail"| RB["Runbook rollback/incident"]
  SMOKE -->|"Pass"| TAG["Release notes, tag, and record"]
~~~

### 10.1. Useful Git Sequence

~~~bash
git status --short
git switch -c docs/compose-operations
git diff -- compose.yaml compose.dev.yaml compose.prod.yaml
git diff --check
git add compose.yaml compose.dev.yaml compose.prod.yaml \
  .env.example .env.production.example README.md \
  docs/OPERATIONS.md docs/DATA-RECOVERY.md
git diff --cached --check
git diff --cached --stat
git diff --cached
git commit -m "docs(compose): document managed configuration and operations"
~~~

This is an example on an already initialized repository with the corresponding real files. **Do not copy `git add` blindly** if the project contains files with secrets: inspect `git diff --cached` and `git ls-files` to verify exactly what will be committed.

### 10.2. Every PR Should Include Evidence

- Output of `docker compose config --quiet` for each supported file set.
- Policy check on the final merged model.
- API and DB authentication smoke tests, if runtime is affected.
- Paths to updated docs.
- Image digest/DB schema changes and compatibility assessment.
- Any data that could be lost or have its mount changed.
- Rollback steps with clear limitations.
- Secret scan and confirmation that `.env`/keys/dumps are not tracked.

### 10.3. Branch Protection and `CODEOWNERS`

On Git hosting systems that support them, use protected branches, required status checks, approvals, least privilege, and secret scanning. A `CODEOWNERS` file can request review from platform/security teams when modifying `compose*.yaml`, `scripts/check_*`, ops docs, or release settings, **but enforcement depends on the Git platform's branch protection settings**. The file alone in the repo does not enforce approval.

### 10.4. Small Commits with Enough Context

A single PR that changes DB major version, data mount target, healthcheck, network, credentials, and logging all at once is very hard to review. Split changes along a compatibility/migration plan when appropriate; for changes that cannot be split, document dependencies and test order clearly.

## 11. Risks Not Solved by Version Control Alone

| Risk | What Git Can Do | What Else Is Needed |
| --- | --- | --- |
| Invalid Compose YAML edit | Diff/history/review | CI model guard and runtime smoke |
| Committed secret | Identify the leaking revision | Revoke/rotate, handle history/mirrors/logs |
| Data volume deleted | Record volume key | Offsite backups, restore tests |
| Image tag points to a different digest | Record tag | Registry digest/provenance |
| Wrong Docker context | Docs record intended target | RBAC, approval, context preflight |
| Non-backward-compatible DB migration | Migration code/version | Expand-contract, data backup, recovery plan |
| Config exists but nobody knows how to run it | README/runbook | Periodic operations drills |
| CI runner has overly broad Docker socket access | Review pipeline | Runner isolation and daemon access policy |
| Image rollback with incompatible schema | Git retrieves old file | Compatibility matrix and schema recovery |
| External SaaS changes contract | Review integration docs | Provider monitoring/export/owner |

## 12. Lab: Versioning Compose Config and Documentation Together in One Git Revision

The self-contained lab below uses two core services and two optional test services:

| Service | Image/Mechanism | Resources | Purpose |
| --- | --- | --- | --- |
| `db` | `postgres:17-alpine` | Named volume `pg_data`, secret `db_password`, backend network, healthcheck | Persistent SQL data |
| `api` | Python 3.12 Alpine, non-root | Frontend/backend networks, healthcheck; dev adds source bind and host port | API demonstrating two environments |
| `smoke` | `python:3.12-alpine` | Frontend network, test profile | HTTP readiness + debug endpoint policy |
| `db-smoke` | `postgres:17-alpine` | Backend network, DB secret, test profile | Real SQL authentication |

The **dev** environment is allowed a read-only source bind, local build, and loopback publish `127.0.0.1:8088`. The **release-preview** environment runs only the pre-built image, with no `build`, source bind, or published host ports in the effective model. Release smoke tests run inside the Docker network.

### 12.1. Prepare Directories

~~~text
compose-git-lab/
├── compose.yaml
├── compose.dev.yaml
├── compose.prod.yaml
├── .env.example
├── .env.production.example
├── .gitignore
├── .gitattributes
├── README.md
├── CHANGELOG.md
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   └── app.py
├── scripts/
│   └── check_release_model.py
├── docs/
│   ├── OPERATIONS.md
│   ├── DATA-RECOVERY.md
│   └── adr/
│       └── 0001-compose-source-of-truth.md
└── local-secrets/
    ├── db_password.txt                 # ignored
    └── preview_db_password.txt         # ignored
~~~

Bash/Zsh, run from the workspace directory for the lab:

~~~bash
mkdir -p compose-git-lab/api compose-git-lab/scripts
mkdir -p compose-git-lab/docs/adr compose-git-lab/local-secrets
cd compose-git-lab
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force compose-git-lab\api | Out-Null
New-Item -ItemType Directory -Force compose-git-lab\scripts | Out-Null
New-Item -ItemType Directory -Force compose-git-lab\docs\adr | Out-Null
New-Item -ItemType Directory -Force compose-git-lab\local-secrets | Out-Null
Set-Location compose-git-lab
~~~

After creating the template files in the following sections, run `Copy-Item .env.example .env` or `cp .env.example .env`.

### 12.2. Create Password Files **for Lab Only**

Bash/Zsh:

~~~bash
umask 077
printf '%s' 'git-compose-dev-only-not-production' \
  > local-secrets/db_password.txt
printf '%s' 'git-compose-preview-only-not-production' \
  > local-secrets/preview_db_password.txt

chmod 0700 local-secrets
chmod 0644 local-secrets/db_password.txt
chmod 0644 local-secrets/preview_db_password.txt
~~~

Mode `0644` for files inside a **`0700` host directory** is a choice to support Docker Compose file-backed secrets in this lab across processes running under different UIDs in containers. It is **not a production security baseline**: the file is readable by multiple UIDs inside mounted containers and would be dangerous if moved to a directory with broad traversal permissions. In production, use a secret provider or ACL/group/UID mapping designed and tested for your Engine.

PowerShell:

~~~powershell
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'local-secrets\db_password.txt'),
  'git-compose-dev-only-not-production',
  (New-Object System.Text.UTF8Encoding($false))
)

[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'local-secrets\preview_db_password.txt'),
  'git-compose-preview-only-not-production',
  (New-Object System.Text.UTF8Encoding($false))
)

icacls .\local-secrets
~~~

The PowerShell commands only **create BOM-free files and inspect ACLs**; Windows/NTFS permissions are not private by default. You must restrict the source directory to the appropriate account/runner when using real secrets. Never grant `Everyone:FullControl` to fix a bind error.

## 13. Create a Reproducible Python API and Dockerfile

### 13.1. `api/Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY app.py /app/app.py

USER 10001:10001
EXPOSE 8000

CMD ["python", "-u", "/app/app.py"]
~~~

This file **contains no passwords and does not `COPY` a secrets directory**. The API runs as non-root and code lives inside the image. The lab uses the `python:3.12-alpine` tag for convenience; real releases need an image/digest evaluation process, security updates, and provenance.

### 13.2. `api/.dockerignore`

~~~dockerignore
.git
.env
.env.*
local-secrets/
secrets/
backups/
uploads/
*.pem
*.key
__pycache__/
*.pyc
~~~

With `build.context: ./api` in the dev overlay, only files inside that context are sent to the builder. If the context is later changed to `.` or `COPY . .` is added, re-check the scope so secrets, dumps, and upload data are not sent into the image.

### 13.3. `api/app.py`

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

APP_MODE = os.getenv("APP_MODE", "production").lower().strip()
APP_DEBUG = os.getenv("APP_DEBUG", "false").lower().strip() in {
    "1", "true", "yes", "on"
}
DB_HOST = os.getenv("DB_HOST", "db")
DB_PORT = int(os.getenv("DB_PORT", "5432"))

if APP_MODE in {"production", "staging"} and APP_DEBUG:
    raise RuntimeError("Debug must be disabled for protected environments")


def db_tcp_ready():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=1.5):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def json_reply(self, status, payload):
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/live":
            return self.json_reply(200, {"live": True})

        if self.path == "/ready":
            ready = db_tcp_ready()
            return self.json_reply(
                200 if ready else 503,
                {"ready": ready, "dbTcpReachable": ready},
            )

        if self.path == "/debug/config" and APP_DEBUG:
            return self.json_reply(
                200, {"environment": APP_MODE, "debug": True}
            )

        if self.path == "/":
            return self.json_reply(
                200, {"service": "api", "message": "hello"}
            )

        return self.json_reply(404, {"error": "not found"})


if __name__ == "__main__":
    print(
        f"API starting: mode={APP_MODE}, debug={APP_DEBUG}",
        flush=True,
    )
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

**Explanation:** The API binds `0.0.0.0:8000` inside the container so test containers on the same frontend network can reach `api:8000`. It has no host port in base/production; the dev overlay publishes loopback. The `/debug/config` endpoint returns only non-sensitive flags and **must return HTTP 404 in release-preview**.

`/ready` only tests TCP to PostgreSQL; it does not prove SQL login/schema succeeds. `db-smoke` performs that check separately. If the app ever reads/writes to the DB, provision a dedicated least-privilege credential rather than reusing the initialization superuser credential across every API replica.

## 14. Baseline `compose.yaml`: What Must Be Version-Controlled

~~~yaml
name: compose_git_lab

services:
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
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

  api:
    image: "${API_IMAGE:?set API_IMAGE}"
    user: "10001:10001"
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    environment:
      APP_MODE: production
      APP_DEBUG: "false"
      DB_HOST: db
      DB_PORT: "5432"
    networks:
      - frontend
      - backend
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

  smoke:
    profiles: ["test"]
    image: python:3.12-alpine
    restart: "no"
    environment:
      EXPECT_DEBUG: "false"
    command:
      - python
      - -c
      - |
        import json
        import os
        import urllib.error
        import urllib.request

        BASE = "http://api:8000"

        def call(path):
            try:
                with urllib.request.urlopen(BASE + path, timeout=5) as response:
                    return response.status, json.loads(response.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                return exc.code, json.loads(exc.read().decode("utf-8"))

        status, ready = call("/ready")
        assert status == 200 and ready.get("ready") is True
        status, payload = call("/")
        assert status == 200 and payload.get("message") == "hello"

        status, debug = call("/debug/config")
        expected = os.environ.get("EXPECT_DEBUG", "false") == "true"
        if expected:
            assert status == 200 and debug.get("debug") is True
        else:
            assert status == 404, "debug endpoint must not exist in release"

        print("PASS: HTTP API, readiness, debug policy")
    networks:
      - frontend
    depends_on:
      api:
        condition: service_healthy

  db-smoke:
    profiles: ["test"]
    image: postgres:17-alpine
    restart: "no"
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        result="$$(psql -X -At -v ON_ERROR_STOP=1 -h db -U app -d appdb \
          -c 'SELECT current_database();')"
        test "$$result" = "appdb"
        echo "PASS: authenticated PostgreSQL SQL test"
    secrets:
      - db_password
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy

networks:
  frontend: {}
  backend:
    internal: true

volumes:
  pg_data: {}

secrets:
  db_password:
    file: "${DB_PASSWORD_FILE:?set DB_PASSWORD_FILE}"
~~~

### 14.1. Reading the Configuration via the Git Contract

- `db` uses named volume `pg_data` mounted at `/var/lib/postgresql/data` for **PostgreSQL 17**. When upgrading major versions, review data layout and migration/upgrade procedures; do not just swap the tag.
- The password file is mounted by Compose at `/run/secrets/db_password`. `POSTGRES_PASSWORD_FILE` is a **file path**, not a secret value.
- `api` sits on both frontend and backend networks, but has **no** `ports`, `build`, source bind, or `debug=true` in base.
- `api` runs as non-root, with a read-only root filesystem, `tmpfs: /tmp`, and dropped capabilities.
- `db-smoke` is on `backend` and is granted the DB secret; `smoke` is on `frontend` and **is not granted the DB secret**.
- `profiles: ["test"]` prevents test services from running by default. Profiles are a workflow selector, **not an access-control mechanism**.
- `backend.internal: true` segments the network per Docker semantics; it does not replace application authentication or firewalls between containers on the same backend network.
- `depends_on: condition: service_healthy` orders startup by health, without guaranteeing the application will not fail afterward.
- `db` does not publish host port 5432. Do not add `5432:5432` just to run SQL smoke tests on the network.

### 14.2. Templates and What Is Excluded from Git

`compose.yaml` **contains only references** to image/tags and secret sources. Real `.env` values or secret source files **are not committed**. A new teammate who clones the repo and follows the docs can stand up a lab stack without receiving production passwords.

## 15. Dev/Prod Overlays and Template Files Accompanying the Revision

### 15.1. `compose.dev.yaml`

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    environment:
      APP_MODE: development
      APP_DEBUG: "true"
    volumes:
      - type: bind
        source: ./api/app.py
        target: /app/app.py
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:${DEV_API_PORT:-8088}:8000"

  smoke:
    environment:
      EXPECT_DEBUG: "true"
~~~

Dev allows local builds, binds a single code file read-only, and publishes the API on host loopback. Editing the Python file on the host **does not guarantee automatic reload**; this app server has no file watcher, so restart/recreate is needed for new code to be imported. Production **must never merge** this file.

### 15.2. `compose.prod.yaml`

~~~yaml
services:
  db:
    restart: unless-stopped
    stop_grace_period: 30s

  api:
    environment:
      APP_MODE: production
      APP_DEBUG: "false"
    restart: unless-stopped
    stop_grace_period: 20s

  smoke:
    environment:
      EXPECT_DEBUG: "false"
~~~

The prod overlay's job is not to strip dev binds/ports because **the dev overlay must not participate in the release file list**. It only adds runtime policy. `restart: unless-stopped` does not replace HA, orchestration, backups, or controlled DB upgrades.

### 15.3. `.env.example`

~~~dotenv
# Local development image
API_IMAGE=compose-git-api:dev

# Path to a local file source; password value is NOT stored here
DB_PASSWORD_FILE=./local-secrets/db_password.txt

# Dev overlay only
DEV_API_PORT=8088
~~~

### 15.4. `.env.production.example`

~~~dotenv
# Local release-preview artifact, not a production registry digest
API_IMAGE=compose-git-api:release-preview

# File source; in real production, CI/provider provisions a protected path
DB_PASSWORD_FILE=./local-secrets/preview_db_password.txt
~~~

`.env.production.example` **does not create a secret source** and does not guarantee production credentials are protected: it is solely a variable-naming contract. Real production typically receives image digests, secret paths, credentials/access policies, and environment data from a release system/secret provider.

### 15.5. Why Can the Same Repo Run Multiple Environments Without Mixing State?

Dev and release-preview will be run under **two different project names**:

~~~text
compose_git_dev
compose_git_preview
~~~

Because of the project name, Compose-managed named volumes will normally have distinct names. However, both still run on **the same Docker Engine** in the lab; `-p` does not isolate Docker daemon privileges or the host TCP port namespace, and external volumes or a fixed `name:` can break isolation.

Each environment also has a **different password source file**. Never reuse production credentials for dev/CI.

## 16. DEV Quickstart: From Git Checkout to HTTP/SQL Smoke

### 16.1. Prepare the Created Files Properly

Bash/Zsh:

~~~bash
cp .env.example .env
docker context show
docker compose version
docker compose --env-file .env \
  -p compose_git_dev \
  -f compose.yaml -f compose.dev.yaml \
  config --quiet
~~~

PowerShell:

~~~powershell
Copy-Item .env.example .env
docker context show
docker compose version
docker compose --env-file .env -p compose_git_dev -f compose.yaml -f compose.dev.yaml config --quiet
~~~

**Check Docker context before running:** If it points to a remote or production Engine, do not start the dev stack. Deliberately choosing `-f` files and env paths matters more than memorizing a short command.

### 16.2. Build and Start Dev

Bash/Zsh:

~~~bash
docker compose --env-file .env \
  -p compose_git_dev \
  -f compose.yaml -f compose.dev.yaml \
  up -d --build --wait --wait-timeout 90 db api
~~~

PowerShell:

~~~powershell
docker compose --env-file .env -p compose_git_dev -f compose.yaml -f compose.dev.yaml up -d --build --wait --wait-timeout 90 db api
~~~

`--wait`/`--wait-timeout` require Compose plugin support. With plugins that do not support them, use `up -d` and poll with a deadline, then inspect health state. Do not treat `up` exit 0 as proof that SQL auth passes.

### 16.3. HTTP from the Host

Bash:

~~~bash
curl -fsS http://127.0.0.1:8088/live
curl -fsS http://127.0.0.1:8088/ready
curl -fsS http://127.0.0.1:8088/debug/config
~~~

PowerShell:

~~~powershell
Invoke-RestMethod http://127.0.0.1:8088/live
Invoke-RestMethod http://127.0.0.1:8088/ready
Invoke-RestMethod http://127.0.0.1:8088/debug/config
~~~

Expected `/debug/config` HTTP 200 response:

~~~json
{"environment":"development","debug":true}
~~~

This is an intentional simulated endpoint **containing no secrets**, still suitable only for local dev. Host loopback does not replace application auth in a real system.

### 16.4. Smoke Tests Run Only When Requested

Bash/Zsh:

~~~bash
docker compose --env-file .env \
  -p compose_git_dev \
  -f compose.yaml -f compose.dev.yaml \
  --profile test run --rm --no-deps smoke

docker compose --env-file .env \
  -p compose_git_dev \
  -f compose.yaml -f compose.dev.yaml \
  --profile test run --rm --no-deps db-smoke
~~~

PowerShell:

~~~powershell
docker compose --env-file .env -p compose_git_dev -f compose.yaml -f compose.dev.yaml --profile test run --rm --no-deps smoke
docker compose --env-file .env -p compose_git_dev -f compose.yaml -f compose.dev.yaml --profile test run --rm --no-deps db-smoke
~~~

Expected output:

~~~text
PASS: HTTP API, readiness, debug policy
PASS: authenticated PostgreSQL SQL test
~~~

`--no-deps` makes sense only after core `db`/`api` are already started and healthy; do not use it if you want Compose to start dependencies from an empty state.

### 16.5. Verify Secret Files Are Not Tracked by Git

~~~bash
git status --short --ignored
git ls-files
git check-ignore -v local-secrets/db_password.txt
~~~

An ignored file is not encrypted or protected from accounts with Docker/host access. Real secrets still require access control and rotation.

### 16.6. Stop DEV Without Deleting Volumes

Bash/Zsh:

~~~bash
docker compose --env-file .env \
  -p compose_git_dev \
  -f compose.yaml -f compose.dev.yaml \
  down
~~~

PowerShell:

~~~powershell
docker compose --env-file .env -p compose_git_dev -f compose.yaml -f compose.dev.yaml down
~~~

Standard `down` preserves named volumes. **Do not use `down -v` to "clean up" if there is data that must be kept.**

### 16.7. Initialize Git and Make the First Commit for the Lab Directory

After creating all files listed in Sections 12–15 and the documentation/scripts in Sections 18–23, if `compose-git-lab` **is not yet a Git repository**, initialize it and stage only the reviewed source files:

~~~bash
git init
git add compose.yaml compose.dev.yaml compose.prod.yaml \
  .env.example .env.production.example .gitignore .gitattributes \
  README.md CHANGELOG.md api/Dockerfile api/.dockerignore api/app.py \
  scripts/check_release_model.py docs/OPERATIONS.md \
  docs/DATA-RECOVERY.md docs/adr/0001-compose-source-of-truth.md

git status --short
git diff --cached --check
git diff --cached --name-only
git diff --cached
git check-ignore -v local-secrets/db_password.txt
git commit -m "chore(compose): version configuration templates and operations"
~~~

If the directory already belongs to a Git repository, **do not run `git init`**; create a branch and review the diff per your team's workflow. Explicit staging avoids accidentally adding real `.env` or `local-secrets`. Inspect `git diff --cached` **before committing**, especially for any file containing private URLs, tokens, personal data, or database dumps. Commits can also be blocked by pre-commit/CI secret scanning and organizational review policies.

## 17. Release-Preview: Use Only Pre-Built Image, Never Load Dev File

### 17.1. Create a Local Artifact to Simulate a CI Build

~~~bash
docker build -t compose-git-api:release-preview ./api
~~~

This builds an image **for the lab**, not a production deployment. In a real pipeline, the image must be built/tested/scanned, pushed to a registry, with digest recording and gated promotion. A local tag can be overwritten and is insufficient for deterministic rollback.

### 17.2. Prepare Separate Env File from Template

Bash:

~~~bash
cp .env.production.example .env.production
~~~

PowerShell:

~~~powershell
Copy-Item .env.production.example .env.production
~~~

`.env.production` is ignored. `DB_PASSWORD_FILE` here **contains only the path** to the local demo source file. Real production needs the runner/secret provider to provision an appropriate file, without putting passwords into env.

### 17.3. Check Config Then Start

Bash/Zsh:

~~~bash
docker compose --env-file .env.production \
  -p compose_git_preview \
  -f compose.yaml -f compose.prod.yaml \
  config --quiet

docker compose --env-file .env.production \
  -p compose_git_preview \
  -f compose.yaml -f compose.prod.yaml \
  up -d --wait --wait-timeout 90 db api
~~~

PowerShell:

~~~powershell
docker compose --env-file .env.production -p compose_git_preview -f compose.yaml -f compose.prod.yaml config --quiet
docker compose --env-file .env.production -p compose_git_preview -f compose.yaml -f compose.prod.yaml up -d --wait --wait-timeout 90 db api
~~~

**Do not use `--build`** and do not include `-f compose.dev.yaml` when running release-preview. If the local image does not exist yet, the command may try to pull per Engine/Compose configuration and fail; that is better than silently building a different artifact on the deployment environment.

### 17.4. Run Tests Inside the Docker Network

Bash/Zsh:

~~~bash
docker compose --env-file .env.production \
  -p compose_git_preview \
  -f compose.yaml -f compose.prod.yaml \
  --profile test run --rm --no-deps smoke

docker compose --env-file .env.production \
  -p compose_git_preview \
  -f compose.yaml -f compose.prod.yaml \
  --profile test run --rm --no-deps db-smoke
~~~

PowerShell:

~~~powershell
docker compose --env-file .env.production -p compose_git_preview -f compose.yaml -f compose.prod.yaml --profile test run --rm --no-deps smoke
docker compose --env-file .env.production -p compose_git_preview -f compose.yaml -f compose.prod.yaml --profile test run --rm --no-deps db-smoke
~~~

Expected: HTTP/SQL tests pass, and **`/debug/config` returns 404** in release-preview. There is no host-published port, because `smoke` attaches directly to the `frontend` Docker network and calls `http://api:8000`.

### 17.5. Distinguishing Release-Preview from Real Production

Release-preview on the same machine is a way to practice configurations **free of dev traces**. It does not replace production ingress design, TLS, secret managers, backups, monitoring, container image digests, RBAC, or host isolation.

**Do not promote this lab file as a production deployment template without review.**

## 18. CI Guard: Validate the Effective Compose Model, Not Just YAML Syntax

### 18.1. Release-Preview Invariants

For this lab, the release model must:

- Contain services `api`, `db`, `smoke`, `db-smoke`.
- Have no `build`, `develop.watch`, bind mounts, or Docker socket mounts.
- Have no host-published `ports` in release-preview.
- Have no `privileged`, `cap_add`, `network_mode: host`, `pid: host`, or interactive TTY/stdin.
- Have `api` with `APP_MODE=production`, `APP_DEBUG=false`, `read_only=true`.
- Have no `--reload` or debugger options in `command`/`entrypoint`.
- Provide image references.
- Keep the named volume and file-backed secret for the database.
- **Fail closed** if the model is missing, malformed, or contains unapproved items.

In real production, a proxy might need host ports and read-only config/certificate bind mounts. In that case, use a **strict allowlist by service and target** rather than disabling all checks.

### 18.2. `scripts/check_release_model.py`

~~~python
#!/usr/bin/env python3
"""Fail closed on development-only artifacts in resolved Compose JSON."""
import json
import sys

try:
    model = json.load(sys.stdin)
except (ValueError, OSError) as exc:
    print(f"FAIL invalid Compose JSON: {exc}", file=sys.stderr)
    sys.exit(2)

services = model.get("services")
if not isinstance(services, dict):
    print("FAIL services must be a mapping", file=sys.stderr)
    sys.exit(2)

errors = []
required = {"api", "db", "smoke", "db-smoke"}
for missing in sorted(required - set(services)):
    errors.append(f"missing service: {missing}")

def as_text(value):
    if value is None:
        return ""
    if isinstance(value, list):
        return " ".join(map(str, value))
    return str(value)

def enabled(value):
    return as_text(value).lower().strip() in {"true", "1", "yes", "on"}

for name, service in services.items():
    if not isinstance(service, dict):
        errors.append(f"{name}: invalid service object")
        continue

    if "build" in service:
        errors.append(f"{name}: build not allowed at release deploy")
    if "develop" in service:
        errors.append(f"{name}: develop/watch not allowed")
    if not service.get("image"):
        errors.append(f"{name}: image reference missing")
    if service.get("ports"):
        errors.append(f"{name}: host ports forbidden in lab release-preview")
    if service.get("cap_add"):
        errors.append(f"{name}: extra capabilities not reviewed")
    if service.get("network_mode") == "host":
        errors.append(f"{name}: host network not allowed")
    if service.get("pid") == "host":
        errors.append(f"{name}: host PID namespace not allowed")

    for field in ("privileged", "stdin_open", "tty"):
        if enabled(service.get(field, False)):
            errors.append(f"{name}: forbidden {field}")

    for field in ("command", "entrypoint"):
        value = as_text(service.get(field)).lower()
        for flag in ("--reload", "--inspect", "debugpy", "pdb"):
            if flag in value:
                errors.append(f"{name}: {field} contains {flag}")

    env = service.get("environment") or {}
    if not isinstance(env, dict):
        errors.append(f"{name}: environment must be normalized mapping")
        env = {}
    for key, value in env.items():
        if any(x in key.upper() for x in ("DEBUG", "RELOAD")) and enabled(value):
            errors.append(f"{name}: {key} enabled")

    for mount in service.get("volumes") or []:
        if not isinstance(mount, dict):
            errors.append(f"{name}: volume should be normalized object")
            continue
        src = as_text(mount.get("source"))
        dst = as_text(mount.get("target"))
        if mount.get("type") == "bind":
            errors.append(f"{name}: bind mount forbidden: {dst}")
        if "/var/run/docker.sock" in (src + " " + dst):
            errors.append(f"{name}: Docker socket forbidden")

api = services.get("api", {})
if isinstance(api, dict):
    env = api.get("environment") or {}
    if not isinstance(env, dict):
        env = {}
    if as_text(env.get("APP_MODE")).lower() != "production":
        errors.append("api: APP_MODE must be production")
    if as_text(env.get("APP_DEBUG")).lower() not in ("false", "0"):
        errors.append("api: APP_DEBUG must be false")
    if api.get("read_only") is not True:
        errors.append("api: read_only must be true")

if errors:
    for msg in errors:
        print("BLOCK: " + msg, file=sys.stderr)
    sys.exit(1)

print("PASS: release-preview Compose model guardrails")
~~~

### 18.3. Run the Guard Against the Right Model

Bash/Zsh:

~~~bash
set -o pipefail

docker compose --env-file .env.production \
  -p compose_git_preview \
  -f compose.yaml -f compose.prod.yaml \
  config --format json \
  | python3 scripts/check_release_model.py
~~~

Expected:

~~~text
PASS: release-preview Compose model guardrails
~~~

`set -o pipefail` ensures the pipeline returns non-zero if `docker compose config` fails instead of trusting only the downstream parser's exit code. In CI, use strict shell mode, check both producer and consumer statuses, and avoid printing the entire JSON which may contain sensitive env/host paths.

PowerShell:

~~~powershell
$json = docker compose --env-file .env.production -p compose_git_preview -f compose.yaml -f compose.prod.yaml config --format json
if ($LASTEXITCODE -ne 0) { throw "Compose config failed" }
$json | py -3 scripts/check_release_model.py
if ($LASTEXITCODE -ne 0) { throw "Release model policy failed" }
~~~

### 18.4. Negative Test: Intentionally Mix in the Dev File, **Without Deploying**

Bash:

~~~bash
set -o pipefail

docker compose --env-file .env.production \
  -p compose_git_preview \
  -f compose.yaml -f compose.dev.yaml -f compose.prod.yaml \
  config --format json \
  | python3 scripts/check_release_model.py
~~~

Expect a **non-zero exit code** because the dev overlay still brings `build`, a host port, and a bind source, even though the prod overlay comes last and resets `APP_DEBUG=false`.

Do not run `up` with this wrongly mixed model just to prove the error: checking `config | guard` is sufficient without starting risky containers.

### 18.5. Why `grep APP_DEBUG=false` Is Not Enough

Because a model can have `debug=false` and still contain:

- Bind mount `./api/app.py:/app/app.py`.
- A published host port to the API.
- A `build` from untested/unpromoted source code.
- A Docker socket mount or expanded container privileges.
- Out-of-policy secret mounts/`env_file`.

Check the **normalized model as JSON**, not just strings in raw YAML. The sample script is a foundation that can be extended into a policy engine with environment-specific rules.

## 19. Git Review: Example of a Common Change

Suppose a request upgrades the API to a new version where the healthcheck still calls `/ready` but adds variable `DB_PORT` and changes the secret file path.

A PR should expect to see:

~~~text
M compose.yaml
M .env.example
M .env.production.example
M docs/OPERATIONS.md
M docs/DATA-RECOVERY.md
M CHANGELOG.md
M scripts/check_release_model.py (if policy changed)
~~~

If only `M compose.yaml` appears without reviewing the variable contract and runbooks, the PR might be **valid YAML yet undeployable or unmaintainable**.

### 19.1. Commands to Review a PR

~~~bash
git status --short
git diff --check
git diff -- compose.yaml .env.example .env.production.example
git diff -- docs/OPERATIONS.md docs/DATA-RECOVERY.md CHANGELOG.md
git diff --cached
~~~

Diff commands only read Git metadata and versioned files in your working repository. **Do not print raw secrets from `.env` or secret files**; they must remain ignored and untracked.

### 19.2. Short Review Checklist

- Were any services, ports, secrets, networks, named volumes, or bind mounts added/removed?
- Is the merged dev/prod runtime model as expected?
- Do new environment variables appear in templates and docs?
- Were Dockerfile/build context/image digests changed?
- Are migrations/DB versions backward-compatible?
- Does the healthcheck test the real route/port?
- Do smoke tests cover the new behavior and fail properly on error?
- Are operational docs updated with exact commands?
- Are RPO/RTO/backup/restore affected?
- Is any data or credential staged in Git?
- Are required reviews and CI checks complete per policy?

### 19.3. Meaningful Commit Messages

Examples:

~~~text
feat(compose): add api readiness healthcheck
docs(ops): document DB secret rotation runbook
fix(compose): avoid publishing database port
chore(release): pin approved api image digest
docs(adr): record separation of dev and prod overlays
~~~

A single commit format does not have to be enforced across every organization, but a format that aids release-note tracing and issue/PR linking is helpful.

## 20. A Useful README for Newcomers and On-Call Operators

The lab `README.md` can start as follows:

~~~markdown
# Compose Git Lab

## Scope
Docker Compose learning application: Python API, PostgreSQL,
named volume, secret file, frontend/backend networks, healthchecks.
Do not use with production data or credentials.

## Prerequisites
Docker Engine/Desktop, Docker Compose plugin, Git, and terminal.
Bash/Zsh or PowerShell, plus Python 3 on the host to run policy checks.

## Dev Quickstart
1. Create lab secrets in local-secrets/ (per documentation).
2. Copy .env.example to .env and verify values.
3. Check docker context show.
4. Run config command with -f compose.yaml -f compose.dev.yaml.
5. Run up -d --build --wait with project compose_git_dev.
6. Run smoke and db-smoke under profile test.
7. Call http://127.0.0.1:8088/ready.

## Release-preview
1. Build local image compose-git-api:release-preview.
2. Create .env.production from .env.production.example.
3. Run config + JSON guard with base + prod files.
4. Run up -d --wait with project compose_git_preview, WITHOUT --build.
5. Run smoke and db-smoke on the Docker network; debug must return 404.

## Data and Secrets
Database lives in named volume pg_data per project.
Password values live only in Git-ignored source files.
Do not run down -v unless data loss is accepted.

## Reference Documentation
docs/OPERATIONS.md
docs/DATA-RECOVERY.md
docs/adr/0001-compose-source-of-truth.md
CHANGELOG.md
~~~

**Why doesn't the README duplicate dozens of runbook pages?** The README helps with navigation and quickstart; runbooks hold detailed, risky procedures. If a service name, port, or env file changes, update **both or align them to avoid conflicting duplicated instructions**.

## 21. `docs/OPERATIONS.md`: An Executable Operations Runbook

A reliable runbook must include **context, commands, pass criteria, failure symptoms, and recovery steps**. Condensed example for the lab:

~~~markdown
# Operations Runbook — Compose Git Lab

## Owner and Scope
Application: compose-git-lab
Technical owner: platform/app team designated in internal systems
Environment: dev or isolated release-preview
Do not use real production data or secrets in this lab.

## Required Preflight
- In the right repository/commit/release artifact?
- Does docker context show point to the right Docker Engine?
- Are --env-file, -p, -f file set, and merge order right?
- Is the real .env outside Git? Does the secret source have proper ACLs?
- Is compose.dev.yaml excluded from release commands?

## DEV
docker compose --env-file .env -p compose_git_dev \
  -f compose.yaml -f compose.dev.yaml config --quiet
docker compose --env-file .env -p compose_git_dev \
  -f compose.yaml -f compose.dev.yaml \
  up -d --build --wait --wait-timeout 90 db api

HTTP: http://127.0.0.1:8088/ready
Run test profile: smoke + db-smoke.

## RELEASE-PREVIEW
First: verify config --quiet, config --format json | policy.
docker compose --env-file .env.production -p compose_git_preview \
  -f compose.yaml -f compose.prod.yaml \
  up -d --wait --wait-timeout 90 db api

Do not use --build and do not select the dev file.
Run smoke (debug 404) and db-smoke under profile test.

## Observe
docker compose [environment flags as above] ps -a
docker compose [environment flags as above] logs \
  --timestamps --tail=100 api db

If unhealthy, distinguish:
- DB not ready yet
- API cannot reach TCP db:5432
- Incorrect debug policy or wrong image
- Wrong network/secret/mount permissions

## Stop
docker compose [exact environment flags] down

Standard down keeps named volumes.
FORBIDDEN to run down -v without confirming data is disposable.

## Rollback
Verify previous image digest/Compose release and schema compatibility.
Re-apply approved model, health, and HTTP/SQL smoke checks.
Do not assume rolling back an image rolls back the database.
~~~

Bracketed sections like `[environment flags as above]` in the runbook are **reminders**, not copy-pasteable commands. Production runbooks should provide an internal script/wrapper with locked flags or repeat exact commands to reduce the chance of targeting the wrong project. A runbook must be **tested in an isolated environment**, not merely stored in Git.

### 21.1. `restart` Differs from `up` When Compose Config Has Changed

~~~bash
docker compose restart api
~~~

generally restarts the **existing container**, without applying new changes to env, image, mounts, or networks in `compose.yaml` unless recreated. When applying new config/images, use the `docker compose up -d` procedure with the exact file list, pull/build policy, and health verification; Compose can recreate containers when the model/image changes.

Therefore, the runbook must clearly state when to:

- Restart a process for temporary recovery.
- Recreate because the Compose config changed.
- Pull an image with an approved digest/tag.
- Migrate the database and coordinate service stop/start.
- Roll back when app + schema are incompatible.

### 21.2. Diagnostics Must Keep the Exact Project

~~~bash
docker context show
docker compose --env-file .env.production \
  -p compose_git_preview \
  -f compose.yaml -f compose.prod.yaml \
  ps -a

docker compose --env-file .env.production \
  -p compose_git_preview \
  -f compose.yaml -f compose.prod.yaml \
  logs --timestamps --tail=120 api db
~~~

If service names, env sources, or project differ, you may be inspecting **a different stack**. Never run `docker rm -f`/`docker volume rm` on unverified IDs.

### 21.3. Set Realistic Expectations for Healthchecks

- `db` being healthy via `pg_isready` does not guarantee SQL auth/schema/migrations are correct.
- `api` being healthy via `/ready` currently relies on DB TCP and has not tested DB credentials.
- `smoke` runs only when invoked, checking endpoints and debug policy from the Docker frontend network.
- `db-smoke` checks SQL login with the properly scoped secret file.
- If a real ingress exists, tests must go through ingress/TLS/auth for end-to-end evidence.

The runbook can record the corresponding commands, timestamps, and `PASS` conditions—not just `running` container state.

## 22. `docs/DATA-RECOVERY.md`: Git Holds Instructions, Other Systems Store Data

A data recovery doc needs at minimum:

~~~markdown
# Data Recovery — Compose Git Lab

## Dataset Inventory
- db: named volume pg_data at /var/lib/postgresql/data (PostgreSQL 17)
- app image/config: source commit + approved image digest
- db_password: secret source/manager, never store raw value in Git
- external services: update if real architecture uses any

## RPO/RTO
This lab has not defined production RPO/RTO.
Business owner must confirm targets and backup retention.

## Backup
Do not tar a raw live PostgreSQL data dir as a consistent DB backup.
Use supported PostgreSQL methods: logical dump or
physical backup/WAL/PITR per data objectives and size.
Store copies in a separate failure domain with encryption/permissions/retention.

## Restore Drill
1. Verify backup source, checksum, key reference, schema version.
2. Stand up target DB/volume and separate Compose project.
3. Restore with PostgreSQL tools; do not overwrite running primary.
4. Run SQL assertions and verify migration compatibility.
5. Run HTTP smoke and check secret/network dependencies.
6. Measure duration and record results, owner, release version.

## Hazards
docker compose down -v can delete the project's named volumes.
Changing -p or volume name can make the DB appear "empty".
Rolling back an image does not automatically roll back schema/data.
~~~

### 22.1. Do Not Commit Data Dumps to "Have Backups in Git"

Database dumps can contain PII and credential-like data, bloat the repository, and increase blast radius. Use a controlled backup store with retention, encryption, and restore tests. Record only **backup ID, method, owner, policy, and restore proof** in shareable docs/metadata.

### 22.2. Versioned Docs and External Runbooks Must Not Conflict

Canonical runbooks can live in Git and then publish to a knowledge base/on-call system. Record:

- Canonical source/owner.
- Published commit/tag/version.
- Update workflow so two divergent versions do not exist.
- Emergency contacts/escalation managed in the appropriate system.
- Sensitive information kept in a vault with restricted access, never embedded in public docs.

## 23. ADRs, Changelogs, Release Notes, and Review Responsibilities

### 23.1. ADRs Record "Why", Not Just "What Was Done"

`docs/adr/0001-compose-source-of-truth.md` can use this structure:

~~~markdown
# ADR-0001: Version-control Compose desired state and operations

## Status
Accepted

## Context
Need reproducible dev/test stacks and reviewed release deployments.
Risk: debug settings, host binds, ports, and secret values leaking into releases.

## Decision
- Base compose.yaml has secure defaults.
- Dev/prod overlays are selected via explicit -f flags.
- .env.example template is in Git; real .env and secret values are excluded.
- CI checks effective Compose model, policy, and smoke tests.
- Operations/data recovery docs change alongside Compose.

## Alternatives
1. A single Compose file containing all debug flags.
2. Storing operational commands only in a wiki.
3. Committing .env for easier onboarding.

## Consequences
Pros: review/traceability, source-of-truth, CI guardrails.
Trade-offs: must maintain templates/runbooks and release process.

## Revisit when
Migrating to another orchestrator, changing secret provider, or
deployment process changes significantly.
~~~

ADRs are historical decision records. When changing strategy, create a new ADR that **supersedes** the old one rather than erasing the context explaining why the earlier choice made sense.

### 23.2. `CHANGELOG.md` Records Operational Impact

Illustrative example:

~~~markdown
# Changelog

## [0.2.0] - 2026-11-30
### Changed
- Require explicit -f compose.yaml -f compose.prod.yaml on release.
- Added CI guard for source binds and published host ports.
- Added HTTP/SQL smoke tests and data recovery runbook.

### Operations impact
- .env.production is provisioned outside Git.
- Deployments must verify the right Docker context and approved image digest.
- Do not run down -v if volumes hold data to preserve.

## [0.1.0] - 2026-11-29
### Added
- Compose baseline with API, PostgreSQL, and secret file.
~~~

The dates/versions above **are examples only**. Do not use fabricated history as real release history. Changelogs should reflect verified changes rather than just copying commit messages.

### 23.3. What Should a Release Manifest Record?

~~~yaml
release: "0.2.0"
source_commit: "<verified-commit-hash>"
compose_files:
  - compose.yaml
  - compose.prod.yaml
docker_compose_version: "<version-from-runner>"
images:
  api: "registry.example.com/team/api@sha256:<verified-digest>"
  db: "postgres:17-alpine"
database_schema_version: "<migration-version>"
approval_reference: "<change-request-id>"
~~~

The file above is **illustrative metadata**, not a deployable manifest since it contains placeholders. Production releases must record actual image digests of **all critical images**, and may need signatures/provenance, image architecture, and artifact checksums.

Do not record tokens/passwords/raw environment values in release manifests.

### 23.4. `CODEOWNERS` and PR Template

Sample convention—replace team handles with your organization's real groups before applying:

~~~text
/compose*.yaml                  @platform-team
/.env*.example                  @platform-team
/scripts/check_release_model.py @platform-team
/docs/OPERATIONS.md             @platform-team
/docs/DATA-RECOVERY.md          @platform-team @database-team
~~~

This syntax is illustrative for Git hosting platforms supporting `CODEOWNERS`; exact file paths and approval rules depend on the provider. **Do not assume** adding a `CODEOWNERS` file automatically protects the branch; you must also configure required reviews/status checks in repository settings.

PR description template:

~~~markdown
## Change Goal
Problem, affected services, and reason to deploy.

## Config impact
-f files, environment variables/templates, ports, networks,
volumes, healthchecks, secret references.

## Data impact
DB/schema, persistence, backup status, RPO/RTO,
migration/backward compatibility.

## Evidence
config --quiet, JSON guard, image scan/digest, smoke test output,
documentation links.

## Rollback
Previous revision/image, compatibility constraints, data restore policy.

## Security
No raw secrets, privileged mode, Docker socket, or unapproved debug settings.
~~~

## 24. Git CI: Quickly Catching Drift Between Docs and Configuration

A pipeline on the Git host should include steps that **do not require production credentials** for a PR:

1. Check out the right revision.
2. Run `git diff --check` or whitespace/lint checks on the changed range.
3. Secret scanning on committed content, handling false positives per policy.
4. Validate both dev and release Compose models with `docker compose config --quiet`.
5. Validate the release model with the JSON policy script.
6. **Negative test** accidentally merging dev into prod: script must exit non-zero.
7. Build the image in an isolated runner and run tests with **independent demo secrets**, never production secrets.
8. Run HTTP smoke and authenticated SQL smoke if the runner is permitted to run Docker.
9. Check that docs were updated when contracts change: env variables, named volumes, health/ports, runbooks.
10. Collect filtered logs; never upload source secrets, full env, or database dumps containing real data.
11. Report pass/fail to the PR, require owner reviews; merge only after required checks pass.

### 24.1. Validate Templates Without Running Production

~~~bash
docker compose --env-file .env.example \
  -p compose_git_ci \
  -f compose.yaml -f compose.dev.yaml config --quiet

docker compose --env-file .env.production.example \
  -p compose_git_ci \
  -f compose.yaml -f compose.prod.yaml config --quiet
~~~

These two commands check configuration only, **do not start containers**, and typically do not require the secret source file to exist just to validate YAML/interpolation; actual path checking depends on version/implementation. To test runtime, provision a demo secret source and verify permissions.

### 24.2. Release Guard as a Quality Gate

~~~bash
set -o pipefail
docker compose --env-file .env.production.example \
  -p compose_git_ci \
  -f compose.yaml -f compose.prod.yaml \
  config --format json | python3 scripts/check_release_model.py
~~~

Must return exit code 0 **only when the model satisfies policy**.

Negative test:

~~~bash
set -o pipefail
docker compose --env-file .env.production.example \
  -p compose_git_ci \
  -f compose.yaml -f compose.dev.yaml -f compose.prod.yaml \
  config --format json | python3 scripts/check_release_model.py
~~~

The second command **must fail**. The CI guard test must not treat an expected failure as a pipeline failure; the shell test should capture the exit code and assert it is non-zero.

Bash example:

~~~bash
if docker compose --env-file .env.production.example \
    -p compose_git_ci \
    -f compose.yaml -f compose.dev.yaml -f compose.prod.yaml \
    config --format json \
    | python3 scripts/check_release_model.py
then
    echo "ERROR: expected policy to reject dev overlay" >&2
    exit 1
else
    echo "PASS: policy rejected mixed dev/release model"
fi
~~~

Use Bash with `set -o pipefail` in the driver script so producer errors are not ignored; in real scripts, distinguish a config parse error (test setup bug) from an expected policy rejection.

### 24.3. Do Not Test Untrusted PRs with Production Secrets

If CI checks out code from an untrusted pull request and runs `docker compose up`, that code/image could read provisioned files and access the runner's network. Use:

- Runners/Engines isolated by trust level.
- Temporary, narrowly scoped, short-TTL test secrets.
- No production credentials supplied to untrusted PRs.
- Restricted Docker socket access; jobs with high Docker daemon privileges require their own threat model.
- Redaction and appropriate retention for artifacts/logs.

### 24.4. Automatically Check Docs Against Changes

A rule can require ops docs review if the diff touches:

~~~text
compose.yaml
compose.dev.yaml
compose.prod.yaml
.env.example
.env.production.example
api/Dockerfile
~~~

Do not check only "whether a docs file changed": sometimes config changes without affecting docs; sometimes the app changes a route without Compose changing. Rules should combine human reviewers, smoke tests, and checks on links/commands/ports extracted from config.

### 24.5. CI Does Not Replace Deployment Approval

`docker compose config --quiet` does not check Docker context, actual host mounts, secret ACLs, image vulnerabilities, readiness, or restorability. A CI quality gate is a necessary condition; deployment pipelines must also verify the target environment and obtain appropriate approvals.

## 25. Rollback: Git Can Revert Configuration, Not Data

### 25.1. Distinguishing Four Types of Rollback

| Type | What Can It Do? | Limitations |
| --- | --- | --- |
| Git revision | Checkout/revert Compose/templates/docs | Does not change runtime until applied |
| Image digest | Run previously deployed artifact | Safe only when schema/API contracts are compatible |
| Runtime configuration | Recreate containers from approved model | Brief disconnection or changed networks/mounts; needs health/smoke |
| Database/schema/data | Restore/roll forward per DB procedure | May require backup/PITR, migrations, downtime, reconciliation |

`git revert <commit>` creates a commit reversing source changes; **it does not roll back a PostgreSQL database** and does not change images/containers until deployed. `git reset --hard` can destroy uncommitted local work and should not be the default rollback on shared machines.

### 25.2. Expand-Contract Migrations

For databases holding data, prefer phased compatible migration designs when appropriate:

1. **Expand:** add columns/tables/indexes without breaking old clients.
2. Deploy code that understands both old and new schemas, or uses feature flags.
3. Backfill/migrate with checks and observation.
4. Switch reads/writes to the new schema.
5. **Contract:** remove old fields only after consumers no longer depend on them.

If a DB migration breaks backward compatibility, simply rolling back the image can prevent the old app from running. Record migration versions, a compatibility matrix, backup/restore points, and recovery/roll-forward paths.

### 25.3. Docker Compose Is Not an Auto-Rollback Orchestrator

Compose can recreate containers from configuration, but it does not automatically manage full canary/blue-green traffic, migration coordination, HA, or zero-downtime deployments. For strict requirements, design appropriate reverse proxies, release controllers, and observability; do not write "Compose automatically rolls back if healthcheck fails" in a runbook unless an actual controller enforces it.

### 25.4. Example of a Bounded Rollback Plan

~~~text
Trigger:
  API smoke or SQL auth fails after deploy.

Evidence:
  Release manifest, effective Compose model, timestamps, logs,
  image digest, schema migration version.

Decision:
  Check whether the previous image can run against the current schema.
  If yes: deploy approved previous image digest/model.
  If no: execute roll-forward plan or DB restore within the
  approved recovery window.

Execution:
  Deploy using exact context + -p + -f.
  Do not modify volumes/mounts by guesswork.
  Verify health, HTTP, SQL, and business assertions after change.

Postmortem:
  Record RCA; update tests, docs, and backup/restore procedures.
~~~

## 26. Common Git/Compose and Documentation Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Same commit runs differently in dev and CI | Different env interpolation, file list, Compose plugin/context | Print/check metadata and effective config per environment |
| `compose.override.yaml` unexpectedly enables debug | CLI auto-loads override when `-f` is omitted | Switch to explicit dev overlay and document full commands |
| `.env.production.example` exists but Compose reports missing variable | Not copied/provisioned by provider or different shell env | Check `--env-file`, `${VAR:?}`, and real source |
| `config --quiet` passes but `up` fails | Secret source file missing, image unavailable, port conflict, permissions | Run runtime diagnostics per runbook |
| Release accidentally has bind source/host port | Dev overlay merged or wrong config merge | `config --format json` + failing policy, fix file list |
| Debug endpoint returns 200 in release | Wrong model/image/env or app policy | Block deploy, check APP_MODE/APP_DEBUG and smoke |
| Image tag does not match release behavior | Mutable tag or built on host | Verify actual image digest/provenance |
| `git status` does not show previously tracked secret | `.gitignore` does not untrack existing files | `git ls-files`, rotate/revoke if exposed, clean history |
| Secret in PR diff/log | Hardcoded value or config dump tool | Rotate, revoke, restrict log access, secret scanning |
| `git diff` changes only CRLF everywhere | Differing `.gitattributes`/editor configs | Normalize EOL in a separate change, review content |
| `README` says port 8088 but Compose port changed | Docs drift | Test commands/docs review against resolved model |
| `restart api` does not pick up new env | Restart does not recreate container from config | Apply approved model with `up -d`, verify |
| Database looks "empty" after changing `-p` | Different project's named volume | Inspect volume names; do not delete the old volume |
| `down -v` loses the DB | Project volumes were deleted | Restore backup; fix access/cleanup policy |
| DB healthy but SQL login fails | `pg_isready` does not test credentials/schema | Authenticated SQL smoke and DB logs |
| App still fails after image rollback | Non-backward-compatible schema migration | Compatibility/roll-forward/DB recovery |
| External bucket/managed DB absent from repo | State lives outside Compose | External register, provider restore owner |
| CODEOWNERS exists but PR merges without review | Branch protection not enforced | Enable required approvals/status checks |
| CI test passes but release fails | Different secret/env/context/permissions or image digest | Stage parity, guarded promotion, runtime probes |
| Nobody knows incident steps | Runbook lacks owner/specific commands | Rehearse docs, update ADR/runbook |
| Docs updated but operators use old copy | Unsynced wiki/copies | Canonical source, publish version and link in release |

### 26.1. A Consistent Diagnostic Flow

~~~text
1. Which function needs recovery? Dev, test, or production?
                  │
                  ▼
2. Check Docker context, project, commit/tag, and image digest
                  │
                  ▼
3. -f set + --env-file + effective config + policy guard
                  │
                  ▼
4. Runtime ps/logs/health, networks, mounts, secrets metadata
                  │
                  ▼
5. HTTP/SQL smoke and data verification
                  │
                  ▼
6. Compare against docs/runbook/ADR and release record
                  │
                  ▼
7. Fix root cause, re-test, update docs + PR evidence
~~~

Never "fix" by enabling `privileged`, exposing the DB port, or deleting volumes before identifying the root cause.

## 27. Checklists: Pre-Merge, Pre-Deploy, and Post-Deploy

### 27.1. Before Merging a Pull Request

| Question | Passing Evidence |
| --- | --- |
| Are `compose.yaml` and overlays committed properly? | Git diff has reasonable scope |
| Are there no raw secrets/PII/dumps in staging? | `git diff --cached`, secret scan |
| Do `.env.example` and prod template still match variables? | Template comparison |
| Do `.gitignore`/`.dockerignore` miss any sensitive files? | Context review + Git tracking |
| Can no dev file be loaded accidentally? | Explicit `-f` and guard |
| Were merge rules and host ports verified? | `config --format json` |
| Are healthchecks/`depends_on` accurate? | Functional smoke |
| Are named volume/network/mount changes approved? | Data owner review |
| Are image/base versions and migration compatibility checked? | CI tests + migration plan |
| Are README/ops/recovery docs updated? | Review against actual commands/paths |
| Is a new ADR needed to record a decision? | Yes if architecture changed |
| Do CHANGELOG/release notes need updates? | Yes for operational changes |
| Do CI checks and CODEOWNERS reviews pass? | Required checks/approvals |

### 27.2. Before Deploying to a Real Environment

| Question | Passing Evidence |
| --- | --- |
| Right Docker context/host/account? | Verified preflight |
| Right project name and file list? | Explicit `-p`, `-f` |
| Right env source and interpolation variables? | Guarded config |
| Release model free of dev-only artifacts? | JSON policy pass |
| Images pinned by digest with provenance? | Release manifest |
| Secrets/ACLs/providers properly provisioned? | Access check without printing values |
| DB major/schema compatible? | Migration review |
| Backup/restore proof and RPO/RTO confirmed? | Owner-approved runbook |
| Ingress/TLS/network paths accurate? | Architecture check |
| Rollback/roll-forward decision path clear? | Release plan |
| Someone assigned to monitor health/logs? | On-call/monitoring ready |

### 27.3. After Deployment

| Question | Passing Evidence |
| --- | --- |
| Container IDs/images match release? | Inspect/manifest |
| Healthchecks passing? | `compose ps`, health output |
| HTTP and SQL smoke passing? | Exit codes and assertions |
| Debug endpoint absent? | Negative HTTP check |
| No unapproved host ports/mounts? | Runtime inspect |
| Database/volume data still intact? | SQL/business checks |
| Error logs/metrics being monitored? | Monitoring baseline |
| Release notes and ops docs published at right version? | Link/commit/tag |
| Any incident requiring investigation/rollback? | Incident record |

## 28. Self-Check Questions and Practice Exercises

**Exercise 1 — Source of truth.** Why does keeping `compose.yaml` in Git not automatically protect PostgreSQL named volume data or external object storage?

**Exercise 2 — Classification.** Consider 10 artifact types: Compose, `.env.example`, real `.env`, Dockerfile, secret file, upload, dump, runbook, ADR, release manifest. Which should be committed and which must be stored elsewhere?

**Exercise 3 — Repository.** Create the structure from Section 12. Why should `README`, templates, runbooks, and policy scripts be versioned alongside Compose configurations?

**Exercise 4 — Gitignore.** Does `.gitignore` protect a password that was previously committed to history? Outline the revoke/rotate procedure if it was exposed.

**Exercise 5 — Dockerignore.** What is the difference between `.gitignore` and `.dockerignore`? Why can `COPY . .` with the wrong build context still leak sensitive files into an image?

**Exercise 6 — Git attributes.** Why can mixed LF/CRLF break shell scripts or clutter Git diffs? Design a repo-wide EOL normalization approach that does not mix with business changes.

**Exercise 7 — Env template.** Draft `.env.example` with `API_IMAGE`, `DB_PASSWORD_FILE`, and `DEV_API_PORT`; explain why raw passwords are omitted.

**Exercise 8 — Interpolation.** Explain `${API_IMAGE:?set API_IMAGE}`. What happens if the variable does not exist? How does it differ from `services.api.environment` and `env_file`?

**Exercise 9 — Overlays.** Why must you use explicit `-f compose.yaml -f compose.dev.yaml` for dev and explicit base + prod for release?

**Exercise 10 — Merge trap.** Merge dev then prod, where prod sets `APP_DEBUG=false` without removing `build`, bind, or ports. What risks remain?

**Exercise 11 — Build artifact.** Why is tag `compose-git-api:release-preview` not equivalent to a production image digest? What manifest/provenance is required?

**Exercise 12 — Lab API.** Create the Dockerfile and Python API. Run dev and verify `/live`, `/ready`, and `/debug/config` on port 8088.

**Exercise 13 — LAB SQL.** Run `db-smoke` reading the file-backed DB secret and verify `SELECT` returns `appdb`. Why doesn't `pg_isready` replace this test?

**Exercise 14 — DEV smoke.** Run `smoke` with `EXPECT_DEBUG=true`. If the debug endpoint returns 404, has the dev contract been satisfied?

**Exercise 15 — PROD preview.** Build the release-preview image, use the exact `.env.production`, base + prod files; verify the debug endpoint returns 404 via the smoke container.

**Exercise 16 — JSON guard.** Why is `config --quiet` not enough? Explain each rule group in `check_release_model.py`.

**Exercise 17 — Negative test.** Mix all three files (base + dev + prod) but run only `config | guard`, without `up`. Predict which rules will fail.

**Exercise 18 — Pipeline exit code.** Why does Bash need `set -o pipefail` when piping JSON config into the parser? What must be checked in PowerShell?

**Exercise 19 — Git status.** Use `git ls-files`, `git status --short --ignored`, and `git check-ignore -v` to prove `.env` and `local-secrets` are not tracked.

**Exercise 20 — Pull request.** Create a PR adding a new env variable, updating `.env.example`, Compose, README, runbook, and tests. Who needs to review it?

**Exercise 21 — Docs drift.** Compose changes the API host port, while README still says 8088. Propose automated/human review checks to prevent this error.

**Exercise 22 — CODEOWNERS.** Does a `CODEOWNERS` file automatically block merges without reviewers? What setting must be enabled on the Git hosting service?

**Exercise 23 — Changelog.** Write a release note for a healthcheck change, including impact on CI `--wait`, owner, and rollback.

**Exercise 24 — ADR.** The team wants to move from implicit overrides to explicit `-f`. Write Context/Decision/Alternatives/Consequences.

**Exercise 25 — Runbook.** Write a diagnostic workflow for an unhealthy API following the order: context, project, file list, config, logs, DNS/TCP, SQL/HTTP, rollback.

**Exercise 26 — Named volume.** Why is running `docker compose down -v` not a harmless maintenance step? Describe the impact on DB data and the restore runbook.

**Exercise 27 — Rollback.** An earlier Git commit ran an old API, but the current migration already dropped a column the app needs. Why is checking out the old commit insufficient?

**Exercise 28 — Secrets.** A real token was printed in CI logs and a Git PR. What steps should be taken to revoke/rotate and limit exposure?

**Exercise 29 — Remote Engine.** If `docker context show` points to production while you think you are in dev, which commands are most dangerous? Design a mandatory preflight.

**Exercise 30 — Synthesis.** Design a pipeline from PR review → config/secret scan → build/test/digest → release guard → deploy → SQL/HTTP smoke → docs/release record → restore drill and incident feedback.

**Completion criteria:** You know **which files belong in Git and which do not**, can build dev/release-preview from **the same revision** with **separate file lists/env/secrets/projects**, can prove CI blocks dev-only configs from leaking into releases, and can write docs enabling someone else to operate/roll back without exposing credentials or deleting named volumes.

## Conclusion

Managing Docker Compose with Git is not just committing a `compose.yaml` file. For reliable maintenance and upgrades, the repository must hold **the service graph, non-sensitive template files, Dockerfiles, policy checks, README, runbooks, ADRs, and changelogs** updated in sync. Git retains **history and deployment intent**, not runtime secrets, named volumes, uploads, or database backups. Dev/release overlays must be selected **explicitly**, CI checks the **effective merged model** rather than YAML syntax alone, and releases must be tied to **image digests/provenance, Compose revisions, schema compatibility, and test evidence**. When an upgrade fails, image/config rollback must be evaluated alongside data and database migrations; an old Git revision does not automatically restore a DB. Connecting version control, change control, operational docs, and restore drills is what makes a Docker Compose stack reproducible, accountable, and safe across development, integration testing, and operations.
