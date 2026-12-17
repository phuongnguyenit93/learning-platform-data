# Using .dockerignore to Limit Build Context

## 1. Why Must a Secure Dockerfile Start with the Build Context?

A Dockerfile can be written with great care: using verified base images, multi-stage separation, non-root execution, dropped excess capabilities, and no passwords in `ENV`. However, when a build command runs against a directory containing source code, `.env`, private keys, `.git`, backup files, and stale artifacts, **the build process may already receive more data than necessary**.

This is the role of **`.dockerignore`**: defining which paths in the *build context* are excluded from the data provided to the builder. The primary goal is not only reducing bytes sent to the Docker daemon/BuildKit, but also **reducing the chance of accidentally baking sensitive or unneeded data into the image**.

Suppose a repository has this layout:

~~~text
web-service/
├── Dockerfile
├── .dockerignore
├── package.json
├── package-lock.json
├── src/
│   └── server.js
├── test-results/
│   └── report.html
├── node_modules/
│   └── ... thousands of files
├── .env
├── credentials/
│   └── service-account.json
└── .git/
    └── ... Git metadata
~~~

When running:

~~~bash
docker build -t example/web-service:dev .
~~~

The trailing dot is the **build context path**; here, context is the current directory. If the Dockerfile contains `COPY . /app` without ignore rules, the application risks copying files that do not belong in production. Even when a Dockerfile copies only select files, surplus context still forces unnecessary processing/data transfer by the builder depending on tooling and build mode.

Within the **Secure Dockerfiles** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module, this lesson focuses on designing, testing, and governing `.dockerignore` to narrow build scope. This fits into the end-to-end DevSecOps lifecycle: **image design → build → vulnerability/SBOM scanning → registry → least-privilege workload execution → monitoring and incident response**.

**Core principle:** *only allow into the context data that is authorized to become build input*. Unneeded files—especially credentials—must be excluded before they have any chance to enter `COPY`, build caches, layers, logs, or artifacts.

### Learning Objectives

After this lesson, learners can:

1. Distinguish build context, Dockerfile, image layers, builder cache, and runtime data.
2. Locate `.dockerignore` relative to the context root, including when using `-f`, Compose, or Dockerfile-specific ignores.
3. Write and verify common patterns, `**`, negations `!`, and rule ordering effects.
4. Apply language-specific and sensitive-data ignore strategies without breaking dependencies/builds.
5. Understand limitations involving `COPY`/`ADD`, named contexts, Git/remote contexts, and BuildKit.
6. Practice testing included/excluded files using **dummy data only** in a lab directory.
7. Design CI controls, secret scanning, build-context validation, and incident response when data has entered an image.

## 2. What Build Context Is and Is Not

### 2.1. Scope of Data Provided to the Builder

In common usage:

~~~bash
docker build -f docker/production.Dockerfile -t example/app:dev .
~~~

This command specifies:

- `docker/production.Dockerfile`: location of the **Dockerfile** via `-f`.
- `.`: location of the **build context**.
- `example/app:dev`: tag for the output image locally.

**Selecting a Dockerfile inside `docker/` does not make `docker/` the context root.** If the final argument remains `.` at the repository root, the context is the entire repository (minus items excluded by corresponding ignore rules).

Logical flow:

~~~mermaid
flowchart LR
    C["Context root: repository/"] --> I[".dockerignore: select files to send"]
    I --> B["Builder / BuildKit"]
    F["Dockerfile: FROM/COPY/RUN instructions"] --> B
    B --> L["Filesystem layers + image metadata"]
    L --> R["OCI artifact / registry"]
    X["Runtime secrets / PVC / host mounts"] -.->|"Separate data flow"| R
~~~

A build context is not:

- **The final image**: files in context are not necessarily `COPY`'d into the image.
- **A running rootfs**: container runtimes have dedicated mount namespaces, volumes, secrets, and writable layers.
- **The entire host filesystem**: for local directory contexts, default input scope centers on the context directory (aside from explicit additional sources and access mechanisms).
- **An absolute sandbox boundary**: a `RUN` step with network access or granted secret/SSH/extra contexts can reach data sources outside the local context.

### 2.2. Three Questions to Separate

| Question | What to Inspect | Reason |
|---|---|---|
| Is the file in the context? | Context root, `.dockerignore`, and other build contexts | Builder may receive the file as input |
| Does the file enter the image? | `COPY`/`ADD`, `RUN`, multi-stage, image layers | Data can persist in a layer even if deleted in a later layer |
| Is the file exposed elsewhere? | Builder/CI permissions, logs, cache, registry, remote artifacts | A clean final image does not prove a clean build environment |

For example, a `backup.sql` present in the context when a Dockerfile only runs `COPY package.json` will not automatically appear in runtime layers. However, with remote builders, retaining surplus files in the context creates unnecessary data and performance risk. Policy should **exclude upfront**, rather than relying on the current Dockerfile not copying it.

### 2.3. Why Build Context Is a Trust Boundary

A builder may be a local workstation daemon, a CI BuildKit instance, or a remote build service. The input set must be treated as data crossing a **trust boundary**:

- What privileges do builder administrators have over source/context?
- Which files contain credentials or customer data?
- Can caches be shared across teams?
- To which registries can the builder upload artifacts/caches?
- Does CI log commands/outputs revealing context contents?

`.dockerignore` reduces data crossing the context path. **It cannot stop someone already authorized to read source from reading source, nor stop arbitrary build programs from exfiltrating files via other paths.** Combine it with repository access controls, builder hardening, and secret management.

## 3. Where `.dockerignore` Is Searched and Applied

### 3.1. Local Directory Context

With:

~~~bash
cd /work/project
docker build -t example/app:dev .
~~~

Docker looks for the ignore file at the **root of the build context**, i.e., `/work/project/.dockerignore` in the standard case. This file lists patterns processed by Docker build tooling to exclude unneeded files/directories from the context.

Example:

~~~text
project/
├── .dockerignore         <-- ignore for project/ context
├── Dockerfile
├── src/
├── .git/
└── secrets/
~~~

If the context argument changes:

~~~bash
docker build -f Dockerfile -t example/app:dev ./src
~~~

The context shifts to `./src`; the Dockerfile is still chosen via `-f`, yet `COPY` instructions and ignore scope evaluate against the **new context**. Do not assume the project root `.dockerignore` still applies as before.

### 3.2. Dockerfile-Specific Ignore

Modern Docker/BuildKit versions support a **Dockerfile-specific ignore file** placed alongside the Dockerfile, named `<Dockerfile-name>.dockerignore`.

Example:

~~~text
project/
├── .dockerignore
├── src/
├── test/
└── docker/
    ├── build.Dockerfile
    ├── build.Dockerfile.dockerignore
    ├── runtime.Dockerfile
    └── runtime.Dockerfile.dockerignore
~~~

When building with:

~~~bash
docker build -f docker/runtime.Dockerfile -t example/runtime:dev .
~~~

`docker/runtime.Dockerfile.dockerignore` takes **higher precedence** than the root `.dockerignore` for that Dockerfile. Test exact behavior on your actual Docker/BuildKit version rather than assuming both files merge. A Dockerfile-specific ignore may differ markedly from global rules, exposing a file the team thought root ignore excluded.

**Governance risk:** reviewers read only root `.dockerignore`, while the production pipeline builds using Dockerfile-specific rules. Review scope must cover **all Dockerfile variants and ignore files** across build profiles.

### 3.3. Docker Compose Separating Context and Dockerfile

Example:

~~~yaml
services:
  api:
    build:
      context: .
      dockerfile: docker/api.Dockerfile
~~~

`context` defines file origin; `dockerfile` selects the build recipe. `additional_contexts` or other options may exist depending on Compose/Buildx. Therefore:

1. Resolve `build.context` from the effective Compose configuration.
2. Identify which Dockerfile is actually executed.
3. Determine whether root ignore or Dockerfile-specific ignore applies.
4. Inspect named/additional contexts separately.

Never infer from the filename `api.Dockerfile` that the build receives only the `api/` directory.

### 3.4. Special Handling of Dockerfile and `.dockerignore`

Even when patterns exclude `Dockerfile` or `.dockerignore` from normal context, the builder may still need to transfer **those build control files themselves** to execute the build. Per documented Docker behavior, control files may still be sent to drive the build while **being disallowed from entering the image via `COPY`/`ADD` or bind mounts** when ignored.

Therefore, do not take total context bytes as proof that **no data from the Dockerfile/ignore file** reached the builder. Never place secrets in either file.

## 4. Basic `.dockerignore` Syntax

A `.dockerignore` is plain text where each line generally defines one pattern:

~~~dockerignore
# Lines starting with # in column 1 are comments.
.git
node_modules
dist
*.log
**/*.pem
.env
.env.*
secrets/
~~~

### 4.1. Key Syntax Elements

| Syntax | Role | Verification Note |
|---|---|---|
| `# ...` | Comment when `#` begins the line per parser rules | Do not confuse with rules matching filenames containing `#` |
| `*` | Wildcard matching characters within a single path segment | Does not cross `/` by default like `**` |
| `?` | Matches a single character within the pattern scope | Useful for specific filename formats |
| `[ab]`, `[0-9]` | Matches character sets/ranges glob-style | Verify valid syntax |
| `**` | Extension matching across multiple directory levels, including zero levels where supported | Ideal for matching deeply nested files |
| `!pattern` | Excludes from ignored set (re-includes) | Rule order determines final effect |
| `/` | Path hierarchy separator | Paths match relative to context root |

Docker's matching builds on Go path matching with extensions (like `**`), not every feature of `.gitignore`. **Never copy a complex `.gitignore` directly to `.dockerignore` without testing.**

### 4.2. Leading and Trailing Slashes

For simple patterns, Docker normalizes away leading/trailing `/` under current rules. For example, `/foo/bar`, `foo/bar`, and `foo/bar/` behave equivalently in Docker documentation examples.

Do not rely on vague guesses about slashes to match deeply nested paths. For sensitive files, write explicit rules and test them:

~~~dockerignore
# File at root:
.env
# Files with same name at any directory depth:
**/.env
# Entire class of sensitive files:
**/*.key
**/*.pem
~~~

**In particular:** matching files at both root and nested directories should be tested in deployment rather than assuming a single wildcard covers all depths.

### 4.3. Blank Lines, Path Normalization, and Dots

Docker preprocesses/normalizes patterns, ignoring blank lines; a pattern consisting solely of `.` has historical exceptions and must not be relied upon as a policy to “block all files.”

Do not confuse this with the **trailing dot in `docker build .`**, which denotes the context path. Those two dots are unrelated concepts.

### 4.4. File Patterns vs. Directory Patterns

Example:

~~~text
source/
├── README.md
├── debug.log
├── internal/
│   ├── key.pem
│   └── guide.md
└── nested/
    └── debug.log
~~~

With ignore rules:

~~~dockerignore
**/*.log
**/*.pem
~~~

The intent is excluding all logs and PEM files even in deep subdirectories while keeping README and guide files. With a broad pattern like `*.log`, check version/semantics to confirm nested logs are excluded as expected. Using `**/*.log` expresses multi-level intent more clearly.

## 5. Rule Ordering and Negation with `!`

### 5.1. The Last Matching Rule Wins

In `.dockerignore`, ordering is critical when using `!`. Example:

~~~dockerignore
*.md
!README*.md
README-secret.md
~~~

Among matched Markdown files:

- `notes.md` is excluded.
- `README.md` is re-included by the negation rule.
- `README-secret.md` is excluded again because the final rule matches it.

Moving `README-secret.md` above `!README*.md` changes the outcome. **Never alphabetically sort ignore rules automatically** without regression-testing negations.

### 5.2. Allow-by-Default with Denylist Exclusions

Most repositories use a *denylist*:

~~~dockerignore
.git
**/.env
**/*.log
node_modules
test-results
~~~

All unmatched files remain in context. Simple, yet prone to missing newly introduced sensitive filenames. Combine with selective `COPY`, secret scanning, reviews, and policies rather than relying solely on a denylist.

### 5.3. Narrow Allowlist Pattern

For small projects, an allowlist can be constructed via negation:

~~~dockerignore
# Intent: exclude everything by default except explicitly retained items.
*
!package.json
!package-lock.json
!src
!src/**
~~~

This **pattern requires testing on your actual builder**, especially parent directory re-inclusion and deep nesting. A new file like `src/config/private-token.json` would still be kept because all of `src/**` is allowed. Never treat an allowlist alone as absolute protection if the source directory itself harbors secrets.

### 5.4. Nested Directory Negations Are Easy to Misread

Consider:

~~~dockerignore
data/
!data/public/config.json
~~~

Never assume `data/public/config.json` definitely re-enters the context in every environment: matching, path traversal, and directory pruning have subtle details needing verification. A clearer form might re-include parent directories as needed, yet must still be tested against sample files.

**Practical verification rule:** build a lab context holding “must be included” and “must be excluded” dummy files, test via `COPY` or approved inspection tools. Never rely on eyeballing patterns.

## 6. Choosing Exclusion Categories by Risk

### 6.1. Secrets and Identity Category

Files to evaluate for exclusion per organizational policy:

| Category | Example Names/Paths | Why Dangerous |
|---|---|---|
| Credentialed env configs | `.env`, `.env.local`, `**/.env.*` | May hold API keys, database passwords, internal endpoints |
| Private keys | `*.pem`, `*.key`, `id_rsa`, `id_ed25519` | Enable authentication if real keys |
| Cloud/Kubernetes credentials | `.aws/`, `.kube/`, `service-account.json` | Can grant read/write access to infrastructure |
| Package registry auth | `.npmrc`, `.pypirc`, `pip.conf`, `NuGet.Config` depending on contents | May hold package publishing/pull tokens |
| TLS/private material | `*.p12`, `*.pfx`, `*.jks` | May be keystores or certs/keys |
| Dumps/backups | `*.sql`, `*.dump`, `*.bak`, `backups/` | Customer data or system internals |
| Infrastructure state | `*.tfstate`, `*.tfstate.*` | May hold provider-emitted sensitive values |
| Debug outputs | `*.log`, core dumps, crash reports | May contain memory, request payloads, secrets |

Tailor this list **to each repo**. Not every `.pem` is a private key, and some public configs are valid build inputs. If a public certificate is needed, place it in an intentional path, document why, and audit narrow exception rules.

### 6.2. Build-Unneeded Category

~~~dockerignore
# Git and developer tooling:
.git
.idea
.vscode
**/.DS_Store

# Test artifacts and local logs:
coverage
test-results
**/*.log

# Dependency caches, unnecessary if Dockerfile installs from lockfile:
node_modules
.venv
venv
__pycache__
.pytest_cache
.mypy_cache

# Local build artifacts not to copy if CI builds them:
dist
build
target
~~~

**Note exceptions:** `dist` may be a valid artifact when the pipeline builds prior to Docker and the image packages verified output. `target` may be input for a Java Dockerfile packaging pre-built JARs. Never blindly copy templates that break builds; clarify what produces artifacts, which inputs are used, and whether builds occur inside the container.

### 6.3. Permitted Copy Inputs Must Align with the Dockerfile

Build an input table:

| Dockerfile Instruction | Required Context Files | Keep Other Files? |
|---|---|---|
| `COPY package.json package-lock.json ./` | Both manifest/lock files | Omit developer `node_modules` if reinstalling |
| `COPY src/ ./src/` | Valid build source | Omit coverage, .git, local secrets |
| `COPY requirements.txt ./` | Dependency manifest | Omit local `.venv` |
| `COPY target/app.jar /app/app.jar` | Pipeline-built JAR | Ensure JAR provenance; omit rest of `target` |
| `COPY --from=build /out/app /app` | Not from local context here | Artifact comes from earlier stage; review that stage |

Designing backwards from actual `COPY` lines works better than adding a few file extensions to ignore.

## 7. Pairing `.dockerignore` with `COPY` and `ADD`

### 7.1. `COPY . .` Rapidly Amplifies Risk

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY . .
RUN npm ci --omit=dev
CMD ["node", "src/server.js"]
~~~

**This illustrates copy-scope risk**, not a recommended production Dockerfile. With `COPY . .`, any file remaining in the build context matching the copy source can enter an image layer. If `.dockerignore` misses `.env` or data dumps, deleting them in a later layer does not guarantee removing those bytes from earlier layers.

Prefer explicit Dockerfiles:

~~~dockerfile
# TEMPLATE: real version/digest must be pinned and verified per policy.
FROM example.registry/approved/node:release@sha256:<VERIFIED_DIGEST>
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src/ ./src/
USER 10001:10001
CMD ["node", "src/server.js"]
~~~

This Dockerfile is a **non-buildable template** due to the placeholder digest. It expresses intent: copy only dependency manifests and app source. Real projects must also handle file ownership, runtime image choice, TLS CAs, health checks, and security context testing.

### 7.2. `.dockerignore` and `COPY` Solve Different Problems

| Measure | Protection Layer | Limitation |
|---|---|---|
| `.dockerignore` | Excludes files from local context prepared for builder | Does not protect remote downloads, named contexts, or runtime secrets |
| Selective `COPY` | Places only needed files into filesystem layers | Extra files may still reach context if unignored |
| Multi-stage | Copies only needed artifacts from build stage to final | Builder cache/logs may still retain data |
| BuildKit secret mounts | Supplies temporary secrets to `RUN` without committing to layers | Commands inside `RUN` can still copy/log/exfiltrate secrets |
| Secret scan/CI policy | Detects remaining slips | No scanner guarantees zero false negatives |

**Never substitute one control for another.** Layer them for defense in depth.

### 7.3. `ADD` Can Accept Sources Beyond Local Context

`ADD` has source and archive behaviors distinct from `COPY`, depending on Dockerfile frontend. `.dockerignore` governs only the **relevant build context**; it is neither a firewall blocking URLs nor a verification tool for remote artifacts.

When downloading remote dependencies, enforce HTTPS/TLS verification, provenance, checksums/signatures, version locking, network egress controls, and cache policies. Avoid fetching and running unverified scripts during build steps.

### 7.4. Do Not Use Parent Paths Outside Context as a Shortcut

With local context `./service`, do not write `COPY ../secrets ...` or rely on builders reading parent directories. Path traversal handling varies by builder/frontend, yet **parent paths must never be treated as a valid channel for pulling external data into images**. Choose an explicit context root and pass valid sources through reviewed mechanisms.

## 8. Ecosystem `.dockerignore` Templates

These templates are **starting points for review, not copy-paste policies**. Real projects may need build artifacts, fixtures, or generated sources inside paths suggested for exclusion.

### 8.1. Node.js / TypeScript

~~~dockerignore
.git
node_modules
coverage
.next/cache
.npm
**/*.log
.env
.env.*
**/.env
**/.env.*
**/.npmrc
secrets/
~~~

If Next.js/React apps build earlier in the pipeline and package only `dist` or `.next/standalone`, do not blindly ignore needed outputs. Standardize one flow: **build inside container** or **package externally built artifacts**.

### 8.2. Python

~~~dockerignore
.git
.venv
venv
__pycache__
**/__pycache__
**/*.pyc
.pytest_cache
.mypy_cache
.ruff_cache
htmlcov
**/*.log
.env
.env.*
**/.env
**/.env.*
secrets/
~~~

Depending on the project, generated files, `wheels/`, or `dist/` may be inputs. If the Dockerfile uses `pip install -r requirements.txt`, prefer controlled dependency locks/digests rather than copying a developer's `.venv`.

### 8.3. Java / Gradle / Maven

~~~dockerignore
.git
.gradle
**/.gradle
**/*.log
.idea
.settings
.classpath
.project
.env
.env.*
**/.env
**/.env.*
secrets/
~~~

Do not blindly ignore `target/` or `build/` if the final Dockerfile **actually copies a CI-built JAR** from there. If using multi-stage Java builds inside Docker, ignore local build outputs while keeping source, wrapper, and build descriptors.

### 8.4. Go / Rust / C/C++

~~~dockerignore
.git
**/*.log
.env
.env.*
**/.env
**/.env.*
secrets/
tmp/
coverage/
~~~

Do not ignore `vendor/`, `Cargo.lock`, `go.sum`, generated headers, or toolchain files by default; they can determine build reproducibility. Clarify dependency strategy and verify which files the builder truly needs.

### 8.5. Adding Rules for General Secrets Policies

Example for a polyglot repository:

~~~dockerignore
# Credentials and personal data never belong in context:
**/.env
**/.env.*
**/*.key
**/id_rsa
**/id_ed25519
**/.aws
**/.kube
**/.npmrc
**/*.tfstate
**/*.tfstate.*
**/*.p12
**/*.pfx

# Operational data and developer tooling:
.git
.idea
.vscode
**/*.log
test-results
coverage
backups
~~~

If extensions cause false positives (e.g., public certificates), create a **narrow, reviewed, tested exception** rather than reopening whole directories. In repos with symlinks or generated files, test the real paths visible to the builder.

## 9. BuildKit, Named Contexts, and Boundaries of `.dockerignore`

### 9.1. Not All Inputs Come from the Default Context

BuildKit/buildx supports feeding inputs beyond the main context:

- Named build contexts passed via `--build-context`.
- Git repositories, URLs, or tar archives as context.
- Bind mounts within build stages per Dockerfile frontend.
- Secret/SSH mounts scoped to a build command.
- Sources/artifacts copied from another build stage.

Each source carries **distinct scope, privileges, and trust policy**. Editing the default context's `.dockerignore` does not automatically filter data from a **separate named context**.

Conceptual example:

~~~bash
# Illustrative template; build requires Dockerfile supporting named context.
docker buildx build \
  --build-context docs=./approved-docs \
  -f Dockerfile \
  -t example/app:lab \
  .
~~~

This build uses default context `.` and named context `docs`. When the Dockerfile consumes `docs`, evaluate how files in `approved-docs` are supplied, applicable ignore rules, and builder privileges. Never equate default `.dockerignore` with a universal filter for all inputs.

### 9.2. BuildKit Does Not Mean the Whole Context Transfers Upfront

BuildKit can optimize and transfer only actually referenced files in certain scenarios. That improves performance but **must not replace ignore policies**:

- Referenced paths can change when Dockerfiles are edited.
- A new `COPY . .` can broaden consumed data.
- Remote builders, named contexts, and cache behavior vary by version.
- “File wasn't seen in today's log” does not guarantee it is disallowed tomorrow.

Keep `.dockerignore` and selective `COPY` as **design guardrails**, rather than relying on BuildKit optimizations.

### 9.3. BuildKit Secret Mounts Are Distinct from Ignore

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=package_token,required=true \
    test -s /run/secrets/package_token
~~~

In supported builds, secret mounts supply temporary files to `RUN` without **inserting the secret file into filesystem layers**. They serve a different need than `.dockerignore`: ignore **keeps unneeded local files out of context**, whereas secret mounts **deliver sensitive inputs just-in-time** over a dedicated channel.

Never put secrets into the context for BuildKit secret mounts to work. In CI, use secret stores/credential delegation and protected source paths. Build commands can still deliberately echo/copy secrets, so enforce reviews, least privilege, and network controls.

### 9.4. Remote Caches Are Not Cleaned by Adding an Ignore Rule

If a previous build captured a private file in a layer or cache, updating `.dockerignore` **does not purge old cache data**. Manage cache retention, access control, and cleanup via runbooks. For remote caches exported to registries, identify objects, accounts, and replicas; never run uncontrolled host/CI prunes.

## 10. Git, Remote Tar, and Non-Local-Directory Contexts

### 10.1. Building Directly from Git

Some workflows pass a Git repository as build context:

~~~bash
# Reference template; replace URL and ref with approved source.
docker buildx build \
  -t example/app:lab \
  'https://git.example.org/team/app.git?branch=release'
~~~

When using remote Git contexts supported by BuildKit/Buildx, the builder fetches the repository rather than the developer workstation uploading a local directory. Mandatory questions:

1. Is the ref a mutable branch or a locked commit? Is the commit content verified?
2. Which `.dockerignore` resides in the exact revision fetched by the builder?
3. Are local uncommitted generated files expected by CI?
4. How did the build engine clone/fetch Git; were SSH/HTTP credentials used?
5. Does the repo involve submodules, LFS, generated files, or Git metadata?

Git build contexts differ from local contexts. Untracked working-tree files generally do not appear in remote Git contexts. Conversely, committed secret files can be fetched via Git permissions even if `.dockerignore` filters them from `COPY` context.

### 10.2. `.git` Directory and BuildKit

In some BuildKit and Git context versions, `.git` metadata is excluded from checkout context by default per builder behavior; options like `BUILDKIT_CONTEXT_KEEP_GIT_DIR=1` exist when build steps need Git metadata.

Do not enable preserving `.git` just so a build command can read a commit hash. Consider:

- Passing the commit ID from verified CI metadata.
- Recording revision/provenance in image labels/attestations without packaging Git history.
- Limiting scope, secrets, and permissions if Git metadata is truly required for building.
- Checking `.dockerignore` independently for local directory contexts.

Git history may hold deleted code, private URLs, or old credentials; excluding `.git` from local context reduces exposure but **does not remove Git history from the server**.

### 10.3. Remote Tar Contexts

When a builder receives a tar archive or URL context, both the **archive producer** and **archive consumer** become part of the threat model. Know what files are inside the archive, whether the source is trusted, and which ignore rules apply to that format/workflow.

Do not assume a workstation's root `.dockerignore` filters an externally built tarball. If the pipeline packages context itself, inspect tar contents **before sending** and ensure private data is omitted from the archive.

### 10.4. Builds Without a Filesystem Context

Docker/BuildKit supports building from a Dockerfile on stdin or special contexts. Without a normal filesystem context, `COPY` from local paths behaves differently or fails. Never use `.dockerignore` to “fix” missing contexts; define the build input type properly.

### 10.5. Comparing Sources

| Source | Who Selects Input Files? | Critical Checks |
|---|---|---|
| Local directory `.` | Docker/BuildKit using context directory and ignore rules | Directory root, ignore file, Dockerfile-specific precedence |
| Git URL | Builder/remote Git fetch per ref/config | Commit trust, Git credentials, ignore in revision, submodules |
| Tar archive | Archive creator and consuming builder | Actual files inside tar, origin, signature/checksum |
| Named build context | Build orchestration supplying extra source | Individual scope, permissions, ignore, and `COPY --from`/mount |
| Empty context | Dockerfile without normal local source | Dependency downloads/remote inputs and build access policy |

Conclusion: **control per source**. No single `.dockerignore` protects every build mode.

## 11. `.dockerignore` and `.gitignore` Do Not Replace Each Other

The two files serve distinct purposes:

| File | Primary Effect | Does Not Guarantee |
|---|---|---|
| `.gitignore` | Rules telling Git to ignore untracked files in working tree | Already-tracked files are not removed; does not limit Docker context |
| `.dockerignore` | Filters files in context seen by Docker build tooling | Does not block Git commits, delete local/source files, or scrub Git history |

A `.env` file may appear in `.gitignore`, yet if it sits on disk and `.dockerignore` omits it, it becomes build context input. Conversely, a tracked `secrets/dev.json` may be filtered from local context by `.dockerignore` while still residing on the Git remote.

### 11.1. Minimum Two Lines of Defense

~~~text
Before commit:
  pre-commit/CI secret scanning + Git access controls

Before build:
  .dockerignore + selective COPY + context verification

During build:
  restricted builder + secret mounts + cache policy

Before push:
  layer/history secret scan + SBOM + provenance + signed artifact

Before run:
  registry/admission policy + least-privilege runtime
~~~

They address distinct leak vectors. A mature pipeline **never skips ignore because secret scanning passed**, nor treats ignore as proof that source never held credentials.

## 12. Avoiding Over-Exclusion That Breaks Builds or Produces Wrong Output

### 12.1. Do Not Ignore Dependency Lockfiles

Node.js example:

~~~dockerfile
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
~~~

If `.dockerignore` contains `*.json`, the build fails to find `package.json` and `package-lock.json`. Teams must not abandon lockfiles just to make builds “stop failing”; dependency determinism and supply-chain control suffer.

Similarly: `poetry.lock`, `Pipfile.lock`, `go.sum`, `Cargo.lock`, Maven/Gradle descriptors, and checksums must be retained if used by the workflow.

### 12.2. Do Not Exclude Artifacts Intentionally Packaged by CI

Two valid workflows differ:

**Workflow A — build inside Docker:**

~~~text
Context needs source, manifests/locks, wrappers, and approved scripts.
Does not need dist/ or target/ generated on developer machines.
~~~

**Workflow B — package artifacts built outside Docker:**

~~~text
Context needs an artifact created, tested, and provenance-verified by CI.
Does not necessarily need full source.
~~~

Mechanically ignoring `dist/` in Workflow B breaks `COPY dist/app /app`. Align ignore rules with the CI-to-Dockerfile contract rather than loosening to `COPY . .`.

### 12.3. Exceptions Must Be Specific

When a public certificate is required:

~~~dockerignore
**/*.pem
!certificates/public-root-ca.pem
~~~

This illustrates a narrow exception; **verify the file actually enters context** and is not confused with a private key. If the file lies inside a directory ignored by another rule, check negation chaining and rule order.

Avoid:

~~~dockerignore
**/*.pem
!certificates/**
~~~

if `certificates/` contains unreviewed files; the broader rule can admit beyond intended scope.

### 12.4. Consider License, Policy, and Provenance Files

`LICENSE`, notices, attributions, trusted CA bundles, schema migrations, or version metadata may be legally or operationally required. Excluding them might not break the build yet leaves released artifacts incomplete. Reviews must check artifact completeness alongside security.

## 13. Performance: Smaller Contexts Can Be Faster and More Stable

### 13.1. Scope of Benefits

Excluding large folders like `node_modules`, `.git`, test outputs, or local caches often:

- Reduces filesystem metadata scanning/processing.
- Shrinks data sent to remote builders in relevant workflows.
- Prevents unrelated local file edits from invalidating cache keys.
- Makes `COPY . .` less hazardous **if it still exists**, though selective `COPY` is superior.
- Shrinks artifact size if unwanted files were previously copied by mistake.

Exact impact varies with builder, BuildKit optimizations, local/remote caches, network, and Dockerfile. Do not assume trimming a 1 GB directory always speeds builds by a fixed number of seconds.

### 13.2. Before/After Measurement

In an authorized lab/CI:

~~~bash
docker buildx build --progress=plain \
  -f Dockerfile \
  -t local/context-measure:lab \
  .
~~~

Inspect `load .dockerignore`, `load build context`, and `transferring context` lines in BuildKit logs if emitted. Record:

- Docker/Buildx/BuildKit version.
- Build context path and effective ignore file.
- Total file count/context size via appropriate measurement tools.
- Build speed under identical cache conditions.
- Verification results for sensitive/unneeded files.

**Never treat `transferring context: 2B` alone as proof that no secrets exist.** BuildKit may optimize, cache, or transfer only referenced files, and other sources exist beyond local context and prior builds. That is a performance metric, not a security test result.

### 13.3. Caching and Reproducibility

`.dockerignore` affects the set of files hashed as inputs for some build steps. Yet a reproducible rebuild also depends on:

- Base image digest.
- Package registry/repository snapshots and dependency lockfiles.
- Toolchain/build args.
- Source files supplied in other contexts.
- Remote fetches, build timestamps, and toolchain nondeterminism.

Never claim “reproducible build” solely from ignoring `.git` and `node_modules`.

## 14. Lab A — Observing Which Files Remain in the Build Context

**Goal:** use dummy files to prove `.dockerignore` excludes data from `COPY .`. The lab uses zero real secrets, pushes no images to registries, and requires no root/privileged containers.

### 14.1. Prerequisites

Requires Docker Engine/BuildKit in an authorized lab environment. `alpine:3.20` is illustrative; real organizations must pin approved image digests. If Docker is unavailable, read the steps as a static analysis exercise without switching to rootful/`sudo` daemons on shared hosts.

### 14.2. Create a Temporary Directory and Dummy Files

~~~bash
LAB_DIR="$(mktemp -d)"
chmod 700 "$LAB_DIR"
mkdir -p "$LAB_DIR/nested" "$LAB_DIR/secrets" "$LAB_DIR/.git"

printf 'PUBLIC_LAB_DATA\n' > "$LAB_DIR/public.txt"
printf 'FAKE_TOKEN_NOT_VALID\n' > "$LAB_DIR/secrets/token.txt"
printf 'TEST_LOG_ONLY\n' > "$LAB_DIR/nested/error.log"
printf 'FAKE_ENV_NOT_A_SECRET\n' > "$LAB_DIR/.env"
printf 'FAKE_GIT_METADATA\n' > "$LAB_DIR/.git/marker"
~~~

Never change `LAB_DIR` to `$HOME` or a real source repository. All lab data consists purely of generated verification markers.

### 14.3. Write Ignore File and Test Dockerfile

~~~bash
cat > "$LAB_DIR/.dockerignore" <<'IGNORE'
.git
.env
**/.env
**/*.log
secrets/
IGNORE

cat > "$LAB_DIR/Dockerfile" <<'DOCKERFILE'
FROM alpine:3.20
WORKDIR /inspection
# COPY . used in lab only to inspect context filtering.
COPY . .
RUN test -f /inspection/public.txt \
 && test ! -e /inspection/.env \
 && test ! -e /inspection/secrets/token.txt \
 && test ! -e /inspection/nested/error.log \
 && test ! -e /inspection/.git/marker \
 && echo "CONTEXT_FILTER_PASS"
CMD ["sh", "-c", "echo lab-only"]
DOCKERFILE
~~~

**Instructional note:** `COPY . .` in this lab observes what passes the filter; it is not advice to use `COPY . .` in production Dockerfiles.

### 14.4. Build and Inspect Results

~~~bash
docker build --progress=plain --no-cache \
  -t local/dockerignore-context-demo:lab "$LAB_DIR"

docker run --rm --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges \
  local/dockerignore-context-demo:lab
~~~

If the build passes the `RUN` step, you have evidence in **this sample** that:

1. `public.txt` was copied.
2. `.env`, `.git/marker`, log, and `secrets/token.txt` markers are absent from the tested paths inside the image.

This **does not prove** those files disappeared from the working tree, Git server, CI logs, or caches of previous builds. Nor can tests catch data patterns unrepresented in the fixtures.

### 14.5. Rule Mutation Exercise

In the lab directory, temporarily remove `secrets/` from `.dockerignore` and rebuild. While the Dockerfile retains `test ! -e /inspection/secrets/token.txt`, the build must fail once the dummy file is copied, assuming expected builder context handling.

**Never reproduce this scenario with real tokens.** The purpose is confirming that a missing rule alters build inputs.

### 14.6. Lab Cleanup

Only after verifying `LAB_DIR` is genuinely the newly created temporary directory holding no other data:

~~~bash
printf 'Lab directory: %s\n' "$LAB_DIR"
ls -la "$LAB_DIR"
docker image rm local/dockerignore-context-demo:lab

# Paths below apply only to the verified lab directory.
rm -f -- "$LAB_DIR/public.txt" "$LAB_DIR/.env"
rm -f -- "$LAB_DIR/nested/error.log"
rm -f -- "$LAB_DIR/secrets/token.txt"
rm -f -- "$LAB_DIR/.git/marker"
rm -f -- "$LAB_DIR/Dockerfile" "$LAB_DIR/.dockerignore"
rmdir -- "$LAB_DIR/nested" "$LAB_DIR/secrets" "$LAB_DIR/.git" "$LAB_DIR"
~~~

If the variable is unset or differs from expected directory, **do not run cleanup**. Never run `docker system prune` or delete out-of-scope directories to “clean up.”

## 15. Lab B — Testing `!` Order and Last-Match Precedence

**Goal:** prove match results depend not just on `!` existing, but on rule order.

### 15.1. Create Another Context in an Isolated Lab

~~~bash
NEG_LAB="$(mktemp -d)"
chmod 700 "$NEG_LAB"
printf 'README_PUBLIC\n' > "$NEG_LAB/README.md"
printf 'DOC_PRIVATE_LAB_MARKER\n' > "$NEG_LAB/README-secret.md"
printf 'NOTES_LAB_MARKER\n' > "$NEG_LAB/notes.md"

cat > "$NEG_LAB/.dockerignore" <<'IGNORE'
*.md
!README*.md
README-secret.md
IGNORE
~~~

### 15.2. Verification Dockerfile

~~~bash
cat > "$NEG_LAB/Dockerfile" <<'DOCKERFILE'
FROM alpine:3.20
WORKDIR /check
COPY . .
RUN test -f README.md \
 && test ! -e README-secret.md \
 && test ! -e notes.md \
 && echo "ORDER_TEST_PASS"
CMD ["true"]
DOCKERFILE

docker build --progress=plain --no-cache \
  -t local/dockerignore-order-demo:lab "$NEG_LAB"
~~~

If the build passes, the sequence **ignore Markdown → re-include README → re-exclude README-secret** worked as intended on these fixtures.

### 15.3. Reorder to Observe Behavior

Move `README-secret.md` above `!README*.md`. On builders applying last-matching-rule semantics, `README-secret.md` gets re-included. The old test fails, demonstrating why “reformatting/sorting” ignore rules needs regression tests.

After the lab, restore safe rules and remove only the lab's dedicated image/directory. Never run this test on real sensitive files.

### 15.4. Record Conclusions

| File | Effective Last Rule | Initial Result |
|---|---|---|
| `README.md` | `!README*.md` | Retained |
| `README-secret.md` | `README-secret.md` | Excluded |
| `notes.md` | `*.md` | Excluded |

Here, apply **negative tests**: verify not only that required files remain, but also that excluded files are truly gone.

## 16. Lab C — Dockerfile-Specific Ignore Can Shift Scope

**Goal:** observe why reviewing root `.dockerignore` is insufficient when builds use multiple Dockerfiles.

### 16.1. Test Structure

~~~text
specific-ignore-lab/
├── .dockerignore                  # Contains rule: private-demo/
├── public.txt
├── private-demo/
│   └── fake.txt                  # DEMO only, no secrets
└── docker/
    ├── audit.Dockerfile
    └── audit.Dockerfile.dockerignore
~~~

Create root ignore:

~~~dockerignore
private-demo/
~~~

And Dockerfile-specific ignore containing:

~~~dockerignore
**/*.log
~~~

On Docker/BuildKit versions supporting documented precedence, the ignore file beside the Dockerfile takes priority. Inspecting only root ignore can mislead reviewers into **thinking `private-demo/fake.txt` is excluded**, when that pattern is absent from the active ruleset.

### 16.2. Illustrative Command

~~~bash
# Run at root of specific-ignore-lab once demo files exist.
docker build --progress=plain \
  -f docker/audit.Dockerfile \
  -t local/specific-ignore-demo:lab \
  .
~~~

Write a Dockerfile testing `COPY . /inspection` and `RUN test` to see whether the dummy file appears. Then add `private-demo/` to the **Dockerfile-specific ignore** and re-test. Do not push demo images containing dummy files unnecessarily.

**Lesson:** one repository can host multiple build targets. Security teams must map:

~~~text
Build target
  → context root
  → actual Dockerfile used
  → effective ignore file
  → named/remote inputs
  → artifact set requiring verification
~~~

Replace assumptions like “root ignore covers everything” with empirical pipeline testing.

## 17. Integrating `.dockerignore` Checks into CI

### 17.1. Testable Policy

A minimal CI gate should:

1. Enumerate every **build target** supported by the pipeline (production, test, debug, multi-platform).
2. Resolve the target's context root and Dockerfile.
3. Identify the effective ignore file, including Dockerfile-specific files if present.
4. Block dangerous patterns or missing rules per corporate policy, going beyond simple regex checks.
5. Build with **dummy-only fixtures** to verify exclusion of sensitive paths.
6. Scan source/Git and final artifacts (including layers/history where needed) for secrets.
7. Record non-secret evidence: digest, rule version, tested paths, result, and builder version.

### 17.2. Pre-Commit Checks

A hook/linter can require:

- Presence of `.dockerignore` when building local contexts.
- Blocking commits of `.env`, private keys, local credential stores.
- Blocking `COPY . .` unless justified and context-tested.
- Blocking `ARG`/`ENV` for passing real secrets.
- Including Dockerfile-specific ignores in review scope.

Yet **checking that `.dockerignore` exists is insufficient**: an empty file satisfies presence checks, and a faulty negation can reopen sensitive paths.

### 17.3. Dummy-Data Gate Model

~~~yaml
# PSEUDO-POLICY: not a formal CI schema.
docker_context_policy:
  require_ignore_file_for_local_directory_context: true
  require_build_target_inventory: true
  deny_sensitive_file_classes:
    - env_and_local_configuration
    - private_keys
    - cloud_or_kubernetes_credentials
    - data_backups
  require_negative_fixture_tests: true
  require_selective_copy_review: true
  review_dockerfile_specific_ignore: true
  check_remote_and_named_contexts: true
  require_source_secret_scan: true
  require_image_layer_and_history_scan: true
  evidence:
    include_builder_version: true
    include_image_digest: true
    redact_sensitive_values: true
~~~

This YAML expresses **governance intent** and cannot be fed directly into Kubernetes or a CI engine. Translate each attribute into enforceable rules with evidence and assign rule maintenance owners.

### 17.4. Never Put Real Secrets into Tests

Regression tests need only `secrets/fake-token.txt` holding `FAKE_TOKEN_NOT_VALID` to verify filtering behavior. Using production keys as fixtures **turns the test itself into an incident**.

For actual secret scanning tests, use public test vectors or explicitly inert dummy credentials—never paste real tokens into issues to check whether a scanner detects them.

### 17.5. A Build Matrix Is Mandatory

| Target | Example Context | Dockerfile | What to Test |
|---|---|---|---|
| API production | `services/api` | `Dockerfile` | No `.env`, credentials, local caches |
| UI build | `services/ui` | `docker/build.Dockerfile` | Node/TS build inputs present, secrets excluded |
| CI test image | Repository root | `docker/test.Dockerfile` | Appropriate test fixtures, no copied secrets |
| Debug image | Repository root | `docker/debug.Dockerfile` | Context not expanded past policy without exception |
| Multi-platform | Shared context | Target Dockerfile | Same ruleset and valid inputs across platforms |

Never assume production is safe because the test image passed ignore checks. Targets with Dockerfile-specific ignores may differ.

## 18. Diagnosing When `COPY` Reports File Not Found

### 18.1. Common Causes

| Symptom | Possible Cause | How to Inspect |
|---|---|---|
| `COPY file.txt /app/` cannot find file | File sits outside context root | Check final argument of `docker build` |
| File exists on disk but `COPY` fails | Excluded by `.dockerignore` or Dockerfile-specific ignore | Inspect effective rules and negation order |
| Compose build differs from CLI build | `build.context`, `dockerfile`, or additional contexts differ | Resolve Compose config and build target |
| Fails only in CI, passes locally | File exists only locally/untracked or wasn't generated by earlier step | Check input artifacts and Git commit |
| Git remote build misses file | Uncommitted file, submodule/LFS/remote revision mismatch | Check ref and fetch semantics |
| File existed in builder stage, missing in final | Multi-stage `COPY --from` misconfigured | Check stage output rather than blaming `.dockerignore` immediately |
| File in named context missed by default `COPY` | Selected wrong context/source | Inspect `--build-context` and Dockerfile source |
| Certificate file ignored | Broad `**/*.pem` rule | Add narrow reviewed/tested public certificate allow rule |

### 18.2. Debugging Workflow Without Weakening Security

1. Record exact build command and current working directory.
2. Identify context root, Dockerfile path, build target, and builder version.
3. Read root `.dockerignore` and Dockerfile-specific ignore (if present).
4. Find rules matching the failing path; inspect negations/ordering.
5. Verify the file exists inside the **approved source context**, not merely on a developer machine.
6. Check symlinks, generated artifacts, filename casing, and Git/CI source.
7. Build purposeful fixtures/tests without adding real secrets.
8. Make minimal rule edits, re-running tests proving sensitive files remain excluded.

Never resolve build failures by **deleting all of `.dockerignore`** or writing `COPY ..` to reach outside context. A “not found” error may prove the protection is working.

### 18.3. Truncated Docker Build Output

In BuildKit, condensed logs can hide details. `--progress=plain` helps show build steps, though output still obeys builder/logging settings. Never enable debug modes that dump all environment variables or credentials while troubleshooting; rely on redacted metadata.

## 19. Threat Model of the Build Context

### 19.1. Assets

- Proprietary source code and algorithms.
- CI, developer, and runtime secrets: API keys, SSH keys, kubeconfigs, registry credentials.
- Customer data inside database dumps, logs, or test fixtures.
- Image layers/cache, remote builder storage, and OCI registries.
- Build provenance/SBOM and deployment system privileges.

### 19.2. Adversaries and Leak Paths

| Scenario | Precondition | Consequence | Mitigation |
|---|---|---|---|
| Developer adds `COPY . .` | Context contains unignored `.env` | Credentials baked into image layers | Ignore files, selective COPY, secret scans |
| Remote build from overly broad directory | Repo holds backups/credentials | Builder receives data beyond required scope | Narrow context, split services |
| Dockerfile-specific ignore lacks rule | CI builds secondary Dockerfile; root ignore looks fine yet doesn't apply | Secret files may be included | Review per target + regression tests |
| Build context holds data dumps | Dump resides in project folder | Contents enter image/cache or transfer to builder | Keep dumps out of repos; ignore and data handling policies |
| Forgotten named context | Secondary context holds private repo | Data accessed via auxiliary source | Policy across all contexts and builder permissions |
| Broad BuildKit cache export | Intermediate layers hold secret from faulty build | Others may read cache | Cache IAM/scoping; keep secrets out of layers |
| Attacker edits ignore to expose file | Repo/pipeline write access without review | New image includes disallowed files | Protected branches, code owners, policy gates |
| Secret exposed in Git history | Sensitive file previously committed | Hard to purge copies outside builder | Secret scanning, rotate/revoke, incident response |

### 19.3. Layered Control Levels

No single config file stops every attack path. Combine:

1. **Source:** branch protection, code review, secret scanning, no real secrets stored.
2. **Context:** minimal root, `.dockerignore`, selective `COPY`.
3. **Builder:** identity, network, cache scope, secret mounts, logging.
4. **Artifact:** layer/history scans, SBOM, signatures/provenance.
5. **Registry:** pull/push IAM, retention, quarantines, digest pinning.
6. **Runtime:** non-root, user namespaces where applicable, seccomp/LSM, secrets manager, monitoring.

Even an image running rootless without privileged permissions can still harbor secrets inside earlier layers if the Dockerfile copied them by mistake.

## 20. When a Sensitive File Was Previously in the Context

### 20.1. Distinguishing Exposure Levels

**Case A — file stayed in local working tree, never sent to builder:** check repo/backup/local access, without assuming registry exposure.

**Case B — file entered local or remote builder context:** assess builder trust boundary, access logs, cache, and pipeline; it might not exist in the final image.

**Case C — file was `COPY`/`ADD`ed into a layer or appeared in history/cache/logs:** higher risk since data may be extracted from artifacts or the build environment.

**Case D — image was pushed/pulled/mirrored:** assess permissions of all principals able to pull artifacts, backups, and hard-to-revoke replicas.

Do not request raw token values to distinguish cases; use file paths, redacted content fingerprints, and policy-compliant audits.

### 20.2. Initial Runbook

1. Identify data type, owner, scope, and credential validity.
2. If credentials may have leaked, **rotate/revoke early per risk severity**.
3. Halt promotion of suspected artifacts; identify image digests/tags and environments.
4. Inspect Dockerfiles, ignore rules, builder caches, CI logs, and registry access.
5. Fix the leak source: remove files from build inputs, adopt secret management, separate contexts.
6. Rebuild from clean sources, emit a new image digest, and scan all relevant layers.
7. Roll out and verify workloads migrated to the new digest.
8. Coordinate with registry/cache/mirror owners for controlled cleanup.
9. Document where copies might persist; add monitoring and non-regression tests.

Changing `.dockerignore` **does not revoke** pushed credentials or delete registry layers. If files appeared in Git history, fixing a current commit does not invalidate older clones.

### 20.3. Do Not Trigger New Incidents While Investigating

- Avoid re-printing tokens or dump contents into CI output.
- Never upload suspect images to public registries to use analysis tools.
- Never unpack untrusted tars/images into production host directories.
- Never run `docker system prune -a` on shared environments.
- Never delete logs/evidence before triage and retention preservation.

## 21. Rapid Decision Exercises

### Scenario 1 — `.gitignore` Exists Without `.dockerignore`

Repository holds an uncommitted `.env.local` ignored by `.gitignore`. Dockerfile contains `COPY . .`.

**Decision:** `.env.local` risks entering the local context and getting copied into the image. Add ignore rules, switch to selective `COPY`, scan artifacts/history, and remediate if credentials were released. `.gitignore` does not replace `.dockerignore`.

### Scenario 2 — Context Root Is the Entire Monorepo

A team builds `services/api/Dockerfile` via `docker build -f services/api/Dockerfile .` from the monorepo root.

**Decision:** context is the monorepo root, not `services/api`. Consider narrowing the context root if architecture allows, or use tested allowlists/selective COPY; review the Dockerfile's effective ignore file.

### Scenario 3 — Team Reorders Two Rules

`README-secret.md` used to be excluded, but became included after a formatter sorted rules.

**Decision:** check last-matching-rule behavior. Maintain order-sensitive tests and never auto-format ignore rules without proving output stays unchanged.

### Scenario 4 — CI Build Misses Public Certificate

Ignore policy excludes `**/*.pem`, yet the build needs `certificates/ca-public.pem`.

**Decision:** confirm whether the file is public or private, grant a reviewed file/path-specific exception, test directory re-inclusion, and run negative tests ensuring private keys remain excluded.

### Scenario 5 — Dockerfile-Specific Ignore

Root `.dockerignore` excludes `secrets/`, while `docker/prod.Dockerfile.dockerignore` excludes only `node_modules`.

**Decision:** under Docker precedence, the specific file can govern the ruleset. Test building the production target; add `secrets/` to the specific file and add regression tests.

### Scenario 6 — Build Log Reports `transferring context: 2B`

An engineer concludes all secrets were filtered because the logged size is tiny.

**Decision:** conclusion lacks evidence. BuildKit may optimize transfers, and data can enter via remote contexts, caches, and external sources; test ignore rules and scan artifacts.

### Scenario 7 — BuildKit Secret Mounts

CI uses BuildKit secret mounts, yet the Dockerfile also has `COPY . .` with `.env` present in the repo.

**Decision:** secret mounts do not stop `.env` from being copied via context. Enforce ignores and selective COPY; also audit whether build scripts expose mounted secrets.

### Scenario 8 — Image Deleted File in Final Layer

A Dockerfile copied `config-with-token.json` in layer A and ran `RUN rm` in layer B; the final container lacks the file.

**Decision:** bytes can persist in layer A; rotate/revoke tokens, rebuild cleanly, scan history/layers, and remediate registry/cache/mirrors. Never consider a new ignore rule sufficient remediation.

## 22. Self-Check Questions

**Q1.** In `docker build -f docker/Dockerfile .`, what is the context root?  
**Answer:** The directory denoted by `.` when the command runs; it does not default to `docker/`.

**Q2.** Why is `.gitignore` insufficient to keep `.env` out of Docker builds?  
**Answer:** Git ignore governs untracked files seen by Git; Docker uses `.dockerignore` and separate context rules.

**Q3.** How does `**/*.log` differ from `logs/`?  
**Answer:** The first expresses intent to exclude `.log` files across directory levels; the second targets a directory/path in the context. Test against actual layouts.

**Q4.** In `*.md`, `!README*.md`, `README-secret.md`, how is `README-secret.md` handled?  
**Answer:** Excluded by the last matching rule, overriding the preceding negation.

**Q5.** Why not leave every Dockerfile as `COPY . .` and rely solely on `.dockerignore`?  
**Answer:** Denylists can miss newly added files or fail under broken negations; selective COPY provides an independent, explicit input boundary.

**Q6.** Does editing root `.dockerignore` guarantee changes to a Dockerfile using `my.Dockerfile.dockerignore`?  
**Answer:** Do not assume so. Dockerfile-specific ignores take precedence where supported; identify the effective ignore file.

**Q7.** Does `.dockerignore` automatically filter named build contexts?  
**Answer:** Not by default. Govern each context per its source mechanism and builder.

**Q8.** If no secret appears in the final container, does that mean it never entered context?  
**Answer:** No. Data may have reached context/builder or been copied and whited out in a later layer.

**Q9.** An ignore rule breaks `COPY requirements.txt`. Should you delete the ignore file?  
**Answer:** No. Pinpoint and adjust the rule for valid inputs, then test that sensitive files remain excluded.

**Q10.** How do you prove an ignore strategy works rather than trusting pattern names?  
**Answer:** Use positive/negative fixtures, resolve actual targets/contexts/ignores, build in lab/CI, and store evidence.

**Q11.** Does `.dockerignore` block `RUN` from fetching files over the Internet?  
**Answer:** No. Remote fetches and network privileges are separate boundaries requiring dedicated policies/provenance.

**Q12.** If a real secret is found in an old layer, what matters more than clearing cache?  
**Answer:** Rotating/revoking credentials per risk, blocking the artifact, and fixing the leak source; cleanup follows and cannot guarantee revoking all copies.

## 23. Build Target Review Checklist

### Identify Sources

- [ ] Document exact build command, working directory, and context root.
- [ ] Identify active Dockerfile and target/stage built.
- [ ] Identify root `.dockerignore` and Dockerfile-specific ignore if present.
- [ ] Enumerate named/additional/remote contexts, Git refs, and tar archives.
- [ ] Audit who can read builder/cache and registries.

### Control Files

- [ ] Exclude `.env`, credentials, private keys, cloud/kube configs, and unneeded backups.
- [ ] Exclude Git metadata, local dependencies, caches, logs, and test outputs if unneeded.
- [ ] Retain valid manifests/lockfiles, build scripts, and artifacts needed by the workflow.
- [ ] Review `!` negations and rule order, avoiding reopening sensitive directories.
- [ ] Prefer selective `COPY`; require justification and testing for `COPY . .`.
- [ ] If using Dockerfile-specific ignores, ensure core security rules remain enforced.

### CI and Secrets

- [ ] Enforce source/Git secret scanning beyond `.dockerignore`.
- [ ] Keep credentials out of `ARG`, `ENV`, Dockerfiles, and source scripts.
- [ ] Use controlled secret/SSH mounts when builds genuinely need credentials.
- [ ] Enforce least privilege, IAM, and retention on remote builders and caches.
- [ ] Maintain fixtures proving dummy sensitive files are excluded.
- [ ] Scan image filesystems, layers/history/config with appropriate scope.
- [ ] Store redacted reports recording digest, builder version, and rule version.

### Release and Operations

- [ ] Pin base and final images by approved digests.
- [ ] Enforce SBOM/provenance and image signature verification per policy.
- [ ] Restrict registry pull/push IAM.
- [ ] Run non-root, drop capabilities, seccomp/LSM, read-only rootfs where applicable.
- [ ] Deliver secrets at runtime via controlled mechanisms rather than baking into images.
- [ ] Maintain runbooks for rotation/revocation, rebuilding, and quarantining leaked artifacts.

## 24. Lab Grading Criteria

A high-quality submission goes beyond listing ignore lines. Prove:

| Criterion | Passing Evidence |
|---|---|
| Context identification | Correctly documents context root and Dockerfile of the build command |
| Accurate patterns | Negations/ordering explained and tested |
| Valid inputs retained | Required source/lockfiles remain in context |
| Sensitive inputs excluded | Dummy secret fixture fails to enter image via lab `COPY .` |
| Multiple targets | Specific/Compose configs checked individually if present |
| Zero real secrets | All test files are dummy markers with zero live credentials |
| Security reasoning | Distinguishes context, final image, layers, cache, and remote sources |
| Safe reporting | No raw credentials, sensitive directories, or env dumps included in documentation |

Compare **before–after** states and record intentional negative test failures. Rules proven with both must-exist and must-not-exist fixtures carry far more weight than untested pattern tables.

## 25. References

Cross-check the following against your organization's Docker/BuildKit/Compose versions:

1. [Docker — Build context](https://docs.docker.com/build/concepts/context/): context concepts, `.dockerignore`, pattern rules, and Dockerfile-specific ignores.
2. [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `COPY`, `ADD`, `RUN`, build instructions, and mounts.
3. [Docker — Build best practices](https://docs.docker.com/build/building/best-practices/): small build contexts, selective COPY, caching, and minimal images.
4. [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): builder/final stages and artifact selection.
5. [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): BuildKit secret/SSH mounts.
6. [Docker — Named contexts](https://docs.docker.com/build/concepts/context/#named-contexts): additional context options and build source selection.
7. [Docker — Build cache backends](https://docs.docker.com/build/cache/backends/): remote cache storage and scope governance.
8. [Docker Compose — Build specification](https://docs.docker.com/reference/compose-file/build/): `context`, `dockerfile`, and build settings.
9. [Docker — Dockerfile .dockerignore patternmatcher](https://github.com/moby/patternmatcher): parsing/matching engine used by Docker.
10. [OCI Image Specification](https://github.com/opencontainers/image-spec): image layers, descriptors, and metadata.
11. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image references and digests in workloads.
12. [OWASP — Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html): image and container runtime defenses.

## 26. Summary

`.dockerignore` is small yet **strongly shapes the data boundary of the build process**. It keeps unneeded files away from builders, prevents accidental copying of credentials/local artifacts, and often improves speed. Yet an ignore file is only safe when placed in the exact context, given accurate patterns, ordered cleanly for `!`, and verified against the **exact build target**.

Workflow to remember:

1. **Identify real context:** final build argument, Dockerfile, Dockerfile-specific ignore, Compose, and remote/named contexts.
2. **Narrow inputs:** exclude secrets/local caches/backups, retain required lockfiles and artifacts, use selective `COPY`.
3. **Test both directions:** valid files build cleanly; dummy sensitive files are excluded.
4. **Defense in depth:** source secret scans, BuildKit secret mounts, builder/cache policies, layer/history checks, registry IAM, and provenance.
5. **Respond properly to leaks:** `.dockerignore` never scrubs old layers, Git history, or remote caches; rotate credentials, rebuild cleanly, and govern copies.

In **DEVSECOPS_CONTAINER_SECURITY**, using `.dockerignore` well is not merely “making images lighter”—it is a **testable input-restriction control**, enabling engineering teams to account for which data enters builds, why it is permitted, who can access it, and how violations are remediated.
