# Excluding Proprietary Source Code, Credentials, and Unnecessary Files from the Build Context

## 1. Objectives and Scope

When building an image, Docker requires a set of files as input, known as the **build context**. With the `docker build .` command, the current directory is used as the context; files within that scope can be referenced by the Dockerfile via `COPY` or `ADD`.

If the context contains the entire repository, personal config files, credentials, private keys, old build outputs, dependency directories, or test data, those files may be transferred to the builder, increasing build time and expanding the risk of data exposure. A file absent from the running container may still have been received by the builder, stored in cache, written to logs, or baked into an image through an overly broad copy instruction.

This lesson belongs to the **Image Security and Software Supply Chain Fundamentals** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. Controlling the build context is the first step in protecting source code, credentials, and internal data in the image supply chain.

After this lesson, learners can:

- Explain the build context and the file scope a Dockerfile is allowed to reference.
- Use `.dockerignore` to exclude unnecessary or sensitive files.
- Write include/exclude rules and handle negation ordering.
- Distinguish between build context, build cache, image layers, and container filesystems.
- Pass credentials into builds using BuildKit secret or SSH mounts.
- Avoid placing secrets in build arguments, environment variables, history, and layers.
- Use selective `COPY` instructions and multi-stage builds to reduce final image contents.
- Inspect the context, CI configuration, and sensitive traces before release.

## 2. What Is the Build Context?

### 2.1. The Context Is an Input to the Build Process

The build context is the set of files and directories that the builder can access when executing a Dockerfile. With a local directory context:

~~~bash
docker build -t orders-api:dev .
~~~

The trailing dot indicates that the current directory is the build context. The Dockerfile can reference files inside the context:

~~~dockerfile
WORKDIR /app
COPY package.json package-lock.json ./
COPY src/ ./src/
~~~

Source paths for `COPY` and `ADD` are resolved relative to the context. A Dockerfile cannot use `../secrets/prod.env` to escape outside the context and grab files from a parent directory. The context boundary limits the input set accessible to the builder.

You can specify the Dockerfile and context separately:

~~~bash
docker build -f docker/Dockerfile -t orders-api:dev .
~~~

In this example, the Dockerfile resides at `docker/Dockerfile` while the context remains the current directory. The Dockerfile location and context location are two distinct concepts.

### 2.2. Why Narrow the Context?

The broader the context, the more files the builder must consider. BuildKit can optimize transfers and request only data needed by the build graph, yet excluding unnecessary files still reduces access scope and risk.

An overly broad context can cause:

- **Data exposure:** `.env` files, tokens, private keys, or internal configs get sent to the builder.
- **Accidental packaging:** `COPY . .` instructions pull unnecessary files into the image.
- **Longer build times:** pre-installed dependencies, stale outputs, and large files increase processing overhead.
- **Inefficient caching:** modifying unrelated files can invalidate the cache of certain build steps.
- **Difficult auditing:** it becomes unclear which files are genuinely required to produce the artifact.
- **Expanded trust boundary:** remote builders or external build services may receive unnecessary private data.

Include in the context only the files necessary to create the artifact. If proprietary source code is needed for compilation, send only the required source subset to a trusted builder. If building from pre-compiled artifacts, do not include the entire source repository in the context.

### 2.3. Context, Build Stage, Image, and Container

| Scope | Contents | Control Question |
|---|---|---|
| Build context | Input files the builder can reference | Which data is the builder allowed to receive? |
| Build stages/cache | Intermediate results and caches of each build step | Does data appear in layers or caches? |
| Final image | Published manifest, config, and layers | What can anyone pulling the image read? |
| Container filesystem | Image, writable layer, and runtime mounts | What data can the application see and write? |

A multi-stage build can exclude source code from the final image, but that does not mean source code was excluded from the build context. If the builder needs source code to compile, the builder still receives that source. If policy forbids external builders from receiving source code, build artifacts inside an approved environment and construct a context containing only the release artifact.

## 3. Choosing the Build Context Intentionally

### 3.1. Using a Small Context Directory

Suppose a repository has this layout:

~~~text
orders-service/
├── services/
│   └── api/
│       ├── Dockerfile
│       ├── package.json
│       ├── package-lock.json
│       └── src/
├── docs/
├── infrastructure/
├── scripts/
├── local-backups/
├── .git/
└── .env
~~~

If the API needs only the contents of `services/api`, use that directory as the context:

~~~bash
docker build \
  -f services/api/Dockerfile \
  -t orders-api:dev \
  services/api
~~~

The context then consists solely of contents inside `services/api`. `COPY` paths are resolved from the context, not from the Dockerfile's location. This lowers the risk of sending docs, backups, infrastructure code, or repo-wide environment files to the builder.

### 3.2. When the Context Must Be the Repository Root

Some monorepos require shared libraries or common build files at the root. In such cases, you can keep the root as the context, provided you declare a clear ignore policy and copy only required paths:

~~~bash
docker build \
  -f services/api/Dockerfile \
  -t orders-api:dev \
  .
~~~

In the Dockerfile, prefer:

~~~dockerfile
COPY shared/contracts/ ./shared/contracts/
COPY services/api/package.json services/api/package-lock.json ./services/api/
COPY services/api/src/ ./services/api/src/
~~~

Avoid `COPY . .` when the repository holds multiple projects or data outside the build scope. If a build requires another part of the repository, list that path explicitly and review it alongside the context policy.

### 3.3. Files Outside the Context Cannot Be Copied

Suppose the context is `services/api`. The Dockerfile cannot copy `../shared/contracts` if that path lies outside the context. Either pick a broader root context or reorganize build inputs so required files sit inside a controlled context.

Do not expand the context to an entire drive or overly broad parent directory merely to fix a `COPY` error. Choose the smallest directory containing all necessary build inputs.

## 4. Using `.dockerignore`

### 4.1. Role of `.dockerignore`

The `.dockerignore` file sits at the root of the build context and specifies paths to exclude from the context. Docker reads this file before sending or exposing the context to the builder.

Example:

~~~text
# Version control and local metadata
.git
.git/**
**/.git
**/.git/**

# Credentials and environment configs
.env
.env.*
!.env.example
**/.aws
**/.ssh
**/*_rsa
**/*_ed25519
**/*.pem
**/*.key
**/*.p12
**/*.pfx
**/secrets/
**/credentials/

# Dependencies and generated outputs
node_modules/
**/node_modules/
target/
**/target/
build/
**/build/
dist/
**/dist/
.venv/
**/__pycache__/

# Logs, caches, and OS files
**/*.log
**/.cache/
coverage/
**/coverage/
.DS_Store
Thumbs.db

# Local data not belonging to build
local-backups/
test-results/
tmp/
~~~

The list above is an example. Tailor it to your language, framework, and repository structure. Do not copy it blindly if the application actually requires a similarly named directory.

### 4.2. Patterns and Rule Ordering

`.dockerignore` supports patterns to match files and directories:

- Each line is normally a pattern.
- Lines starting with `#` are treated as comments.
- `!` negates a prior exclusion rule to keep a file or directory.
- Rule order matters; the last matching rule determines inclusion/exclusion.
- `**` matches across multiple directory levels.
- Patterns are normalized and evaluated according to Docker's ignore rules.

Example keeping a sample file while excluding real environment files:

~~~text
.env
.env.*
!.env.example
~~~

The intended result is that `.env` and `.env.*` files are excluded, while `.env.example` is kept. Sample files must never hold real credentials.

Example excluding logs while keeping a metadata file needed for the build:

~~~text
**/*.log
!build-metadata.log
~~~

Negation rules must appear after their corresponding exclusion rules. If a parent directory is already excluded, negating only a child file may not suffice; ensure parent paths are also preserved as needed.

### 4.3. Directory Patterns and Child Files

A pattern such as:

~~~text
node_modules/
~~~

excludes the dependency directory under Docker's pattern rules. You can also write:

~~~text
**/node_modules/
~~~

to clearly express excluding this directory at any depth. Verify against the actual context because relative patterns, trailing slashes, and negation ordering can produce unexpected results.

### 4.4. `.dockerignore` Does Not Scan File Contents

`.dockerignore` matches path names, not file contents, so it cannot detect passwords or tokens inside files. If credentials are written inside a retained source file, that file can still enter the context.

Combine:

- Path-based exclusion rules.
- Secret scanning to locate credentials inside file contents.
- Dockerfile reviews to catch overly broad copy statements.
- Dedicated secret management in CI and BuildKit.
- Proper access controls for builders and build logs.

### 4.5. Dockerfile-Specific Ignore Files

You can create a dedicated ignore file for a specific Dockerfile by naming it according to this convention:

~~~text
Dockerfile
Dockerfile.dockerignore
build.Dockerfile
build.Dockerfile.dockerignore
~~~

When building with a specific Dockerfile, its matching ignore file can be used and takes precedence over `.dockerignore` at the context root. For instance, `build.Dockerfile.dockerignore` applies to `build.Dockerfile`.

This is useful when one repository builds multiple images needing different file sets. Check the ignore rules for each Dockerfile so a build does not accidentally adopt a broader policy than intended.

### 4.6. Special Rules for `Dockerfile` and `.dockerignore`

The `Dockerfile` and `.dockerignore` are received by the builder to execute the build, yet Docker forbids copying those two files themselves into the image via `COPY` or `ADD`. If you need to store build metadata, create a separate metadata file and include only safe contents in the context.

Do not treat the copy restriction as an excuse to place secrets in `Dockerfile` or `.dockerignore`. Both files must still be reviewed as part of the build configuration.

## 5. Removing Credentials and Sensitive Data

### 5.1. Files to Consider Excluding from the Context

Depending on the system, consider excluding:

- Local environment files such as `.env` and `.env.production`.
- SSH private keys, TLS certificates with private keys, and keystores.
- Cloud credentials such as `.aws`, `.azure` directories, or CLI configs.
- Registry, package manager, and source control tokens.
- Database configuration files containing usernames/passwords.
- Database dumps, backups, and customer data exports.
- Logs containing request headers, session cookies, or personal data.
- IDE configuration files containing machine info or personal paths.
- Test fixture files containing real data.
- Temporary files, core dumps, and memory dumps.

Filenames do not fully reflect sensitivity. Tokens may sit inside files without "secret" in the name; personal data may sit in ordinary CSVs or logs.

### 5.2. Never Put Secrets in Source Code or Sample Config Files

Never commit real credentials to a repository, even a private repository. Repository access permissions can change, clones can persist indefinitely, and Git history retains contents removed from the working tree.

Sample files should use clear placeholders:

~~~dotenv
DATABASE_HOST=db
DATABASE_USER=app_user
DATABASE_PASSWORD=replace-at-deploy-time
~~~

Placeholders must not be usable default passwords. Production secrets must come from a secret manager or an approved runtime mechanism.

### 5.3. If a Secret Already Entered Git

Adding a file to `.dockerignore` only prevents it from entering the build context in future builds. It does not purge secrets from Git history, existing clones, artifacts, or logs.

If credentials were committed or sent to a builder:

1. Revoke or rotate the credentials per system procedures.
2. Identify the repositories, branches, commits, builders, and pipelines that received the data.
3. Inspect related images, build caches, artifacts, logs, and stored copies.
4. Scrub Git history if required by policy, coordinating with users holding clones.
5. Add secret scanning and prevent recurrence.

Deleting a file in a new commit does not invalidate old credentials. Secret rotation is mandatory whenever exposure is possible.

## 6. Passing Secrets Securely into Builds

### 6.1. Avoid `ARG` and `ENV` for Credentials

Never pass passwords or tokens via Dockerfile `ARG` or `ENV`:

~~~dockerfile
ARG NPM_TOKEN
ENV NPM_TOKEN=$NPM_TOKEN
RUN npm config set //registry.example.com/:_authToken=$NPM_TOKEN
~~~

This approach can leave data inside image configuration, build metadata, history, layers, or logs depending on commands and builders. Build arguments are not a secret management mechanism. `ENV` generally becomes part of the image config and can be read by anyone able to inspect the image.

Similarly, avoid `RUN echo "$TOKEN" > ...` followed by deleting the file in a later layer. Deleting in a new layer does not strip contents from earlier layers; earlier layers remain accessible in the image or cache.

### 6.2. Using BuildKit Secret Mounts

BuildKit supports temporarily mounting a secret during a single `RUN` instruction. Dockerfile example:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22 AS build
WORKDIR /app

COPY package.json package-lock.json ./

RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci

COPY src/ ./src/
RUN npm run build
~~~

Provide the secret at build time:

~~~bash
docker build \
  --secret id=npmrc,src="$HOME/.npmrc" \
  -t orders-api:build .
~~~

The secret is mounted temporarily for the scope of the `RUN` command and is not automatically committed into the layer's contents. The Dockerfile does not need to copy credential files into the image.

However, a build command can still expose a secret if scripts print its contents to logs, copy the mounted file elsewhere, create configs containing tokens, or write credentials into caches/artifacts. Inspect package managers and scripts executed during that step.

### 6.3. Using SSH Mounts for Private Dependencies

When a build must clone a private Git repository, BuildKit supports SSH forwarding:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS source
RUN apk add --no-cache git openssh-client
RUN --mount=type=ssh \
    git clone git@github.com:example/private-library.git /src/private-library
~~~

Build with the SSH agent:

~~~bash
docker buildx build --ssh default -t app:build .
~~~

An SSH mount forwards access to the SSH agent during the build step without copying private keys into the image. The builder can still exercise the agent's permissions while the command runs, so supply only keys or agents with least-privilege scope and use a trusted builder.

### 6.4. Build Secrets vs. Runtime Secrets

Build secrets are strictly for build operations. If an application needs passwords or tokens when the container runs, use Docker secrets, orchestrator secrets, a secret manager, or an organization-approved runtime mechanism. Never bake runtime credentials into an image just so the application can read them.

## 7. Using Selective `COPY`

### 7.1. Avoid Copying the Entire Context

A simplistic setup:

~~~dockerfile
WORKDIR /app
COPY . .
RUN npm ci
~~~

can copy unnecessary files if `.dockerignore` is incomplete. A new local file added to the repository could also accidentally slip into the image on the next build.

Explicitly specify required files instead:

~~~dockerfile
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY tsconfig.json ./
COPY src/ ./src/
COPY public/ ./public/

RUN npm run build
~~~

This clarifies build dependencies and simplifies review. Update the Dockerfile when the build genuinely needs new configuration files or assets.

### 7.2. Ordering Instructions to Leverage Caching

Bringing dependency manifest files in before source code typically preserves cache for the dependency installation step when source code changes:

~~~dockerfile
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ ./src/
RUN npm run build
~~~

If using `COPY . .`, editing a README or log file can change the instruction's input checksum and invalidate cache depending on the Dockerfile and builder. `.dockerignore` and selective `COPY` make builds more predictable.

### 7.3. Multi-Stage Builds to Strip Source Code from the Final Image

Example:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22 AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ ./src/
COPY tsconfig.json ./
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY --from=build /app/dist/ ./dist/
USER node
CMD ["node", "dist/main.js"]
~~~

The builder stage receives the source needed to compile. The runtime stage receives only the compiled artifact and runtime dependencies. As a result, source code and toolchains stay out of the final image unless explicitly copied.

Multi-stage builds do not automatically remove source code from the build context. If the builder runs on a remote service, the source used for compilation must still be provided to that builder. If security policy prohibits external builders from receiving source code, use a trusted internal builder or build artifacts in an approved environment.

## 8. Unnecessary Files Commonly Excluded

### 8.1. Version Control and Metadata

Typically exclude `.git`, editor files, caches, and local metadata. Git metadata can bloat the context, leak internal branches/commits, or retain historical data if the full directory is copied into the image.

Do not exclude version or manifest files genuinely required by the build. If a commit SHA is needed to label the image, pass a non-sensitive metadata value from the pipeline and record it in an OCI label per policy; there is no need to copy the whole `.git` directory into the runtime image.

### 8.2. Pre-Installed Dependencies and Stale Outputs

Typically exclude locally generated `node_modules`, `.venv`, `target`, `build`, `dist`, `coverage`, and caches if the Dockerfile installs or builds them inside the container.

However, if a pipeline intentionally builds from pre-compiled artifacts, the artifact directory may be a required input. In that case, use a dedicated context holding only the artifact rather than applying a blanket exclusion pattern.

### 8.3. Test Data and Backups

Never include database backups, fixtures containing real data, exports, or dumps in the context unless required for the build. Such data can be huge, contain personal information or credentials, and should not be sent to builders merely because it sits beside source files.

If tests need fixtures, use synthetic data or a separate testing context with controlled access.

## 9. Git Contexts, Remote Builders, and CI

### 9.1. Git Contexts Do Not Eliminate Control Requirements

Builds can use a Git URL as the context instead of a local directory. The builder fetches the specified repository or revision. When using a Git context, verify:

- Which repository and revision are being built.
- Which repositories the builder has permission to access.
- Which mechanism supplies Git access credentials.
- Which files are transferred or checked out into the build environment.
- Whether the build uses submodules or Git LFS.
- Which commit the build output traces back to.

A Git context does not automatically strip secrets from a repository. Previously committed sensitive files can still exist in the checked-out source.

### 9.2. Remote Builders Are a Trust Boundary

When using a remote BuildKit builder or external CI service, evaluate what context data can be transmitted to that infrastructure. Keeping context files out of the final image does not mean the builder never received that data.

Transmit only required files and choose builders per security policy. For proprietary source code, review access permissions, cache storage locations, retention, logging, encryption, and build data deletion under the service contract or configuration.

### 9.3. Controlling the Context in CI

Pipelines should:

1. Check out the exact approved repository and commit.
2. Create a minimal context or workspace.
3. Apply `.dockerignore` and any Dockerfile-specific ignore file.
4. Run secret scanning before building.
5. Supply secrets via secret store/BuildKit mounts.
6. Use a least-privilege, controlled builder.
7. Build with an explicit Dockerfile and clear context path.
8. Scan the image, inspect layers, and check metadata before pushing.
9. Record build provenance, commit SHA, and digest.
10. Clean up workspaces/caches per retention policy when no longer needed.

Never print environment variables or commands containing tokens to CI logs. Log masking is a supporting layer, not an excuse to pass secrets via command-line arguments or write them into files in the context.

## 10. Auditing Build Context Contents

### 10.1. Reviewing `.dockerignore` and Dockerfile

Before building, review these questions:

- Is the context path the smallest directory holding sufficient inputs?
- Are `.env` files, private keys, tokens, backups, or dumps present?
- Are `.git`, local dependencies, caches, logs, and stale outputs present?
- Do any negation rules accidentally re-include sensitive files?
- Does the Dockerfile use `COPY . .`?
- Do `ADD` commands fetch unexpected remote URLs or archives?
- Does any step print secrets or copy a secret mount onto the filesystem?

### 10.2. Viewing Build Configuration and Retained Files

You can use:

~~~bash
docker buildx build --progress=plain -f Dockerfile .
~~~

Progress logs help spot build steps and errors, yet are not proof that no secrets leaked. Avoid turning on verbose debug output or dumping full environments in pipelines unnecessarily.

You can list files before building:

~~~bash
find . -type f -not -path './.git/*' -print
~~~

This lists the working tree on disk and is not a complete simulation of `.dockerignore` rules. Review patterns or use a context inspection tool suited to your pipeline to verify which files are actually retained.

### 10.3. Secret Scanning and Image Inspection

Run secret scanners against source code, commit history, and artifacts per organizational policy. Scanners can detect tokens or private keys matching known patterns, yet cannot guarantee catching every secret. Combine scanners with file controls, code reviews, and centralized secret management.

You can inspect image configuration and history:

~~~bash
docker image inspect orders-api:build
docker history --no-trunc orders-api:build
~~~

Inspect the filesystem using a container or appropriate image analysis tool. These commands help detect packaged files and metadata, yet do not replace checking builder layers, build caches, and logs.

If credentials are found in an image or layer, treat them as potentially exposed: rotate/revoke them, rebuild a clean image, and audit pushed versions. Deleting files in a new layer does not scrub data from older layers.

## 11. Application-Specific `.dockerignore` Examples

Example for a Node.js service:

~~~text
# Git and IDE
.git
**/.git
.vscode/
.idea/

# Secrets and environment files
.env
.env.*
!.env.example
**/*.pem
**/*.key
**/*.p12
**/*.pfx
**/.ssh/
**/.aws/
**/secrets/

# Local dependencies
node_modules/
**/node_modules/

# Outputs and caches
dist/
build/
coverage/
.npm/
**/.cache/

# Logs and temporary files
**/*.log
tmp/
local-backups/
test-results/
.DS_Store
Thumbs.db
~~~

If the Dockerfile runs `npm ci` inside the build stage, there is no need to include developer-machine `node_modules` in the context. If `dist` is pre-built by the pipeline and the Dockerfile merely copies it into the runtime image, remove the `dist/` exclusion or create a dedicated context containing only approved artifacts.

Example for a Java Maven project:

~~~text
.git
**/.git
.idea/
.vscode/
.env
.env.*
!.env.example
**/*.pem
**/*.key
**/*.p12
**/secrets/
target/
**/target/
**/*.log
local-backups/
test-results/
~~~

If the Dockerfile runs a Maven build from source, exclude stale `target` directories to prevent copying leftover developer outputs. If the pipeline builds the JAR externally and the context holds only the JAR, create a dedicated context and do not apply rules excluding required artifacts.

## 12. Lab: Narrowing Context and Passing Secrets Safely

This lab uses a simulated project. Do not use real credentials.

### Step 1: Observe the Initial Context

Create a lab directory containing these files:

~~~text
context-lab/
├── Dockerfile
├── .dockerignore
├── package.json
├── package-lock.json
├── src/
│   └── main.js
├── .env
├── .env.example
├── notes.txt
├── debug.log
└── node_modules/
~~~

The `.env` file and `node_modules` directory should contain only dummy data or empty content. Never place real passwords in the lab.

### Step 2: Write `.dockerignore`

~~~text
.env
.env.*
!.env.example
.git
**/.git
node_modules/
**/node_modules/
**/*.log
notes.txt
~~~

These rules exclude real environment files, Git metadata, local dependencies, logs, and notes. The sample `.env.example` file is kept, but must use placeholders.

### Step 3: Use Selective `COPY`

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ ./src/
CMD ["node", "src/main.js"]
~~~

The Dockerfile copies only manifests and runnable source. Do not use `COPY . .`.

### Step 4: Build and Inspect

~~~bash
docker build --no-cache -t context-lab:dev .
docker image inspect context-lab:dev
docker history --no-trunc context-lab:dev
~~~

Verify the build succeeds. Inspect the image filesystem with an appropriate tool to confirm `.env`, `debug.log`, `notes.txt`, and local `node_modules` do not appear inside the image.

### Step 5: Test BuildKit Secret Mount

Create a dummy config file outside the context, e.g., `.npmrc` in the home directory, then use:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci
COPY src/ ./src/
CMD ["node", "src/main.js"]
~~~

Build:

~~~bash
docker build \
  --secret id=npmrc,src="$HOME/.npmrc" \
  -t context-lab:secret .
~~~

Run this only if the lab environment has an appropriate package registry and dummy secret file. Do not print secret contents in commands or logs. After building, inspect the image and history to confirm the secret file was not copied into layers; also review scripts to confirm they do not write credentials to other files.

### Step 6: Clean Up

~~~bash
docker image rm context-lab:dev context-lab:secret
~~~

Remove the dummy credential file once finished using the appropriate command for your OS. Never run lab cleanup commands on real workload images or files.

## 13. Common Issues and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Secret appears inside image | File not ignored or included via `COPY` | Exclude from context, use secret mount, and rebuild |
| Files still enter context despite `.gitignore` | `.gitignore` does not apply to Docker | Create a dedicated `.dockerignore` |
| Docker reports file not found during `COPY` | File excluded from context or relative path wrong | Check context root, patterns, and `COPY` source |
| `.env.example` also excluded | Negation rule ordered wrongly or overly broad pattern | Place `!.env.example` after exclusion rules |
| Build context is huge | Dependencies, outputs, backups, or repo metadata still in context | Narrow context and add ignore rules |
| CI build differs from local | Context path, Dockerfile-specific ignore, or pipeline-generated files differ | Verify command, context, and selected ignore file |
| BuildKit secret unreadable | Wrong secret ID, source path, or permissions | Check `--secret` and mount target |
| Token appears in build logs | Script or package manager prints credentials | Turn off verbose mode, mask logs, and fix commands not to print secrets |
| Secret exposed despite deletion in final layer | Prior layer still holds data | Rotate secret and rebuild a clean image from scratch |
| Source absent from runtime image yet builder still received it | Multi-stage only strips source from final stage | Use trusted builders or build artifacts in an approved environment |

## 14. Pre-Build and Pre-Release Checklist

- Context path is the smallest directory sufficient for the build.
- `.dockerignore` exists at context root and has been reviewed.
- Dockerfile-specific ignore files are checked if the project has multiple Dockerfiles.
- Credentials, private keys, tokens, real environment files, and backups are excluded from the context.
- `.git`, local dependencies, caches, logs, and unnecessary outputs are excluded.
- Negation rules do not accidentally re-introduce sensitive files.
- Dockerfile uses selective `COPY` and avoids `COPY . .`.
- Build secrets are supplied via BuildKit secret or SSH mounts.
- Secrets are never passed via `ARG`, `ENV`, command line, or logs.
- Remote builders are approved to handle source code and credentials.
- CI runs secret scanning and context checks before building.
- Multi-stage builds put only required artifacts into the final image.
- Images, layers, history, and caches are inspected per policy.
- If credentials were ever exposed, they were rotated/revoked before re-release.
- Provenance records source revision and build process without containing secrets.

## 15. Conclusion

The build context is the set of inputs a Docker builder can use. Choosing a small context and using `.dockerignore` removes unnecessary source code, credentials, backups, local dependencies, caches, and temporary files before they enter the build process. Negation rules must be ordered and reviewed carefully; `.gitignore` does not replace `.dockerignore`.

Secrets should not be passed through Dockerfile `ARG`/`ENV` or written into a layer and deleted later. Use BuildKit secret mounts for credentials needed in a build step and SSH mounts for private Git access. These mechanisms reduce the risk of baking secrets into layers, though they do not stop scripts from printing or copying secrets into logs, artifacts, or other files.

Selective `COPY` and multi-stage builds reduce final image contents. However, source code used for compilation may still be sent to the builder. If proprietary source code must not leave a trusted boundary, control the builder or move artifact compilation to an approved environment. Combining minimal contexts, ignore policies, secret management, scanning, Dockerfile review, and image inspection helps curb data leakage across the container supply chain.
