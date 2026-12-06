# Build Failures Caused by Context, COPY Paths, or Files Excluded by dockerignore

> **Chapter:** Common Container Troubleshooting

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and deployment lifecycles. An image build starts by sending a build context to the Docker builder. The Dockerfile describes how to use files in that context to construct the image. If you select the wrong context, write an incorrect **COPY** path, or inadvertently exclude files with **.dockerignore**, the build can fail even though the files exist on your development machine.

Common error messages include **COPY failed: file not found**, **failed to calculate checksum**, **not found**, or missing-file errors in BuildKit. Effective diagnosis involves identifying the context root, verifying source paths relative to that context, inspecting ignore rules, and confirming the build command uses the intended Dockerfile and project directory.

## 1. What Is a Build Context?

A build context is the set of files and directories that the Docker client or builder is allowed to access as inputs during the build. With the command:

```bash
docker build -t orders-api:dev .
```

The trailing dot specifies the current directory as the build context. Docker applies `.dockerignore` rules and supplies the remaining files to the builder.

Example project layout:

```text
orders-api/
├── Dockerfile
├── .dockerignore
├── package.json
├── package-lock.json
├── src/
│   ├── index.js
│   └── routes/
└── config/
    └── default.json
```

If you run the build command from inside the `orders-api` directory:

```bash
cd orders-api
docker build -t orders-api:dev .
```

then `orders-api` is the context root. The Dockerfile can access `package.json`, `src/`, and `config/` via `COPY`, provided those paths are not ignored.

A context can be a local directory, a Git repository URL, an archive, a named context, or another input source supported by the builder. This lesson focuses on local directory contexts because that is the most common scenario where `COPY` fails to locate files.

### 1.1. The Context Root Determines COPY Scope

`COPY` source paths are resolved relative to the context root, not relative to the Dockerfile location and not simply relative to whatever directory your terminal happens to be in.

Suppose you have:

```text
repository/
├── Dockerfile
├── docker/
│   └── production.Dockerfile
└── app/
    ├── package.json
    └── src/
```

If you run:

```bash
docker build -f docker/production.Dockerfile .
```

the Dockerfile is read from `docker/production.Dockerfile`, yet the context remains `repository/` because of the trailing dot. Therefore, `COPY app/package.json /app/` looks for the file at `repository/app/package.json`.

Conversely, if you change into `repository/docker` and run:

```bash
docker build -f production.Dockerfile .
```

the context becomes `repository/docker`. Now `COPY app/package.json /app/` searches inside `repository/docker/app/package.json` and will fail.

Read the build command from the end: the final context argument tells you which directory the builder receives. The `-f` flag specifies the Dockerfile; it does not automatically change the context.

## 2. Distinguishing Dockerfile Location from Build Context

Basic syntax:

```bash
docker build [OPTIONS] PATH
```

- `PATH` is the build context.
- `-f` or `--file` specifies the Dockerfile.
- Source paths in `COPY` are resolved from the context root.
- Destination paths in `COPY` are resolved within the filesystem of the image or current stage.

For example, suppose the Dockerfile sits inside `docker/`, while the source code sits in the parent directory:

```text
project/
├── docker/
│   └── Dockerfile
├── src/
├── package.json
└── package-lock.json
```

The correct way to build if the Dockerfile needs `src/` and `package.json`:

```bash
docker build -f docker/Dockerfile -t project-app:dev .
```

Dockerfile:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ ./src/
CMD ["node", "src/index.js"]
```

If you instead run the build with `docker/` as the context:

```bash
docker build -f Dockerfile -t project-app:dev .
```

then `COPY package.json` looks inside `project/docker/`. Because the manifests live in `project/`, the builder cannot access them through the current context.

The fix is to run the command from `project` using `-f docker/Dockerfile`, or restructure the context so all needed files sit within a valid build scope. Do not write `../package.json` expecting to reach outside the context. Docker normalizes source paths and does not allow `COPY` to arbitrarily read files outside the build context.

## 3. How to Read COPY Paths

Common syntax:

```dockerfile
COPY [OPTIONS] <src>... <dest>
```

`src` is a path or pattern within the build context, unless `--from` is used to pull files from another stage, image, or named context. `dest` is the location inside the current stage's filesystem.

Example:

```dockerfile
WORKDIR /app
COPY package.json ./
COPY src/ ./src/
COPY config/default.json /etc/orders/default.json
```

If the context root is the project directory, the sources correspond to `package.json` at the root, the `src/` directory at the root, and `config/default.json` at the root.

`WORKDIR /app` affects how relative destination paths are interpreted; it does not change the context root or how sources are located.

### 3.1. Relative Paths and Forward Slashes

Source paths are usually written relative to the context root:

```dockerfile
COPY ./src ./src
COPY config/default.json /app/config.json
```

Use `/` separators in Dockerfiles to keep configurations consistent across Windows, macOS, and Linux. Do not write Windows drive paths like `C:\project\src` as source paths in a Dockerfile.

Docker processes source paths according to build context rules and normalizes certain path components. Do not rely on `../` to read files outside the context. If needed files live in a parent directory, pick an appropriate context root.

### 3.2. Copying a File vs. Copying a Directory

Copy a single file:

```dockerfile
COPY package.json /app/package.json
```

Copy a directory's contents:

```dockerfile
COPY src/ /app/src/
```

When the source is a directory, its contents are copied to the destination according to `COPY` semantics. Use explicit destination paths to avoid confusion between creating the destination directory and placing contents into another location.

To preserve structure:

```dockerfile
COPY config/ /app/config/
```

When copying a specific file, verify its exact name and letter case:

```dockerfile
COPY src/index.js /app/index.js
```

On a Linux filesystem inside the builder, `Index.js` and `index.js` are two distinct names. A project that builds cleanly on a case-insensitive filesystem can still fail inside a Linux builder if filenames do not match case exactly.

### 3.3. Multiple Sources and Wildcards

You can copy multiple files into a destination directory:

```dockerfile
COPY package.json package-lock.json /app/
```

When multiple sources are specified, the destination must be a directory. If any source is missing or ignored, the entire instruction can fail.

Using wildcards:

```dockerfile
COPY *.json /app/
```

Patterns apply within the build context. If you need specific files, consider listing them explicitly for clarity in reviews and to avoid accidentally pulling unwanted files into the image. Do not assume a simple wildcard automatically recurses into subdirectories.

## 4. Common Error Messages

Exact wording varies by builder and Docker version, but errors can be grouped by cause:

| Symptom | Possible Cause | Check First |
|---|---|---|
| COPY failed: file not found | Wrong context or wrong source path | Context argument and file location |
| failed to calculate checksum | Builder cannot find source or compute checksum | Filename, ignore rules, permissions |
| not found in BuildKit | Source missing from the sent context | Build command, `.dockerignore`, filename |
| Build cannot see expected directory | Context root too deep or too narrow | Final argument of `docker build` |
| Only some files missing | `.dockerignore` pattern excludes part of inputs | Ignore rules and `!` exceptions |
| Local build works but CI fails | CI runs from a different working directory or context | Pipeline script and working directory |
| File exists on host but not in image | File outside context or ignored | Context and list of files sent |
| COPY from another stage fails | Wrong stage name or path in source stage | `FROM ... AS` and `COPY --from` |

Do not start by clearing the cache immediately. Build cache cannot make a file outside the context appear, nor can it restore a file excluded by `.dockerignore`.

## 5. How .dockerignore Works

`.dockerignore` is placed at the context root to exclude files or directories that do not need to be sent to the builder. Filtering reduces build context size and transfer time, prevents local temporary files or dependencies from entering the image, and reduces the risk of sending secrets or sensitive data to the builder.

Example:

```text
project/
├── Dockerfile
├── .dockerignore
├── .env
├── node_modules/
├── .git/
├── package.json
├── package-lock.json
└── src/
```

`.dockerignore` contents:

```gitignore
.git
node_modules
.env
*.log
dist
coverage
```

When building with `project/` as the context, paths matching those rules are excluded from the context. If the Dockerfile contains:

```dockerfile
COPY .env /app/.env
```

the instruction will not find `.env`, even though the file exists on the host. This can be intentional protective behavior. If the application needs runtime configuration, pass it via environment variables or an appropriate secret mount at runtime rather than copying secret files into the image.

### 5.1. Location of .dockerignore

With a local directory context, `.dockerignore` resides at the context root by default.

Example:

```text
project/
├── .dockerignore
├── Dockerfile
└── src/
```

If you build:

```bash
docker build -f Dockerfile .
```

Docker uses `project/.dockerignore`.

If the Dockerfile is in a subdirectory while the context root is the parent directory:

```text
project/
├── .dockerignore
├── docker/
│   └── production.Dockerfile
└── src/
```

the command:

```bash
docker build -f docker/production.Dockerfile .
```

still uses `.dockerignore` at `project/`.

Docker also supports per-Dockerfile ignore files, typically named `<Dockerfile>.dockerignore` placed alongside the corresponding Dockerfile. When present, that dedicated ignore file takes precedence for builds using that Dockerfile. Example:

```text
project/
├── .dockerignore
├── Dockerfile
├── Dockerfile.dockerignore
└── docker/
    ├── production.Dockerfile
    └── production.Dockerfile.dockerignore
```

When building `production.Dockerfile`, the builder can use `production.Dockerfile.dockerignore` to filter the context for that Dockerfile. Verify which ignore file is actually active before modifying rules.

### 5.2. Patterns and Exceptions

Example rules:

```gitignore
*.md
!README.md
docs/private/
!docs/private/guide.md
```

The `!` prefix creates an exception for a previously ignored path, depending on rule order and how patterns apply. The last matching rule determines a path's ignore status. When adding an exception for a file inside an ignored directory, ensure the parent directory itself is not excluded in a way that prevents the builder from reaching the file.

An easier-to-control example:

```gitignore
docs/*
!docs/README.md
```

The `**` pattern matches across multiple directory levels in Docker ignore patterns. For complex rules, consult Docker's pattern matching documentation. Avoid broad patterns like `*` unless you understand their effect on the entire context.

### 5.3. Do Not Rely on Ignoring the Dockerfile or Ignore File

Docker needs to read the Dockerfile and ignore files to perform the build. Some control files receive special handling even if an ignore pattern matches them, but you should not rely on that behavior to organize your context. Keep the Dockerfile and ignore files in clear locations, and verify `-f` and the context root.

## 6. Systematic Diagnostic Workflow

When `COPY` fails, check in this order:

1. Read the verbatim `docker build` command or pipeline build step.
2. Identify the context argument at the end of the command.
3. Identify the actual Dockerfile selected by `-f`.
4. Resolve the `COPY` source path relative to the context root.
5. Verify the file exists and its name matches exact letter case.
6. Check `.dockerignore` at the context root.
7. Check for a Dockerfile-specific ignore file if one exists.
8. Check glob patterns, parent directories, and `!` exceptions.
9. Confirm whether the builder is using a local context, Git context, or named context.
10. Re-run the build with the verified context and Dockerfile.

Do not change `COPY` to `COPY ../...` to escape the context. Fix the context or move the required files inside a valid build scope.

### 6.1. Verify the Context by Listing Files

On Linux/macOS:

```bash
pwd
find . -maxdepth 3 -type f -print
cat .dockerignore
```

On PowerShell:

```powershell
Get-Location
Get-ChildItem -Force
Get-ChildItem -Recurse -File | Select-Object -ExpandProperty FullName
Get-Content .dockerignore
```

These commands verify the working directory and files present on the host. If the directory is large, limit recursion depth or filter by target filename to avoid listing all dependencies and build outputs.

Example finding manifest files:

```powershell
Get-ChildItem -Path . -Filter package.json -Recurse -File
```

Seeing a file on the host does not prove it is in the context. Cross-check the relative path from the context root against the ignore rules.

### 6.2. Verify Exact COPY Paths

Suppose the context root is `project/` and the Dockerfile has:

```dockerfile
COPY app/package.json /app/
COPY app/src/ /app/src/
```

Then the host must contain:

```text
project/
└── app/
    ├── package.json
    └── src/
```

If the actual layout is:

```text
project/
├── package.json
└── src/
```

update the Dockerfile to:

```dockerfile
COPY package.json /app/
COPY src/ /app/src/
```

Or adjust the context root to match the intended structure. Choose one consistent approach and document the build command so local development and CI use the same invocation.

### 6.3. Use Build Output to Pinpoint the Failing Step

BuildKit typically prints each instruction and the context-loading steps. Read the lines near the failure:

- `load build definition`: did the builder find the Dockerfile?
- `load .dockerignore`: which ignore file was read?
- `load build context`: which context is being sent and how large is it?
- `COPY ...`: which exact instruction failed?
- `failed to calculate checksum`: which source could not be found or read?

Enable plain progress output:

```bash
docker build --progress=plain -f Dockerfile -t app:debug .
```

If using buildx:

```bash
docker buildx build --progress=plain \
  -f Dockerfile \
  -t app:debug .
```

Plain progress makes CI logs easier to read and helps locate the failing instruction. It does not automatically list every file sent after builder filtering.

## 7. Special COPY Cases

### 7.1. COPY --from Reads from Another Stage

Not every `COPY` takes its source from the build context. With `--from`, the source comes from the filesystem of a declared build stage, image, or named context.

Multi-stage build example:

```dockerfile
FROM node:22-alpine AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:alpine
COPY --from=build /src/dist/ /usr/share/nginx/html/
```

In the final instruction, `/src/dist/` is a path inside the `build` stage, not on the host. If `COPY --from=build` fails, check:

- Does the stage name in `FROM ... AS build` match?
- Did the build stage actually produce `dist/`?
- Is the build tool's output directory really `/src/dist/`?
- Did the preceding build step succeed?

Do not search for `/src/dist/` on the host when the source of `COPY --from` resides in a stage.

### 7.2. COPY from a Named Context

BuildKit allows declaring named contexts and referencing them with `COPY --from=<name>`. Ensure the context name in the build command matches the name in the Dockerfile.

Example:

```bash
docker buildx build \
  --build-context shared=../shared-assets \
  -f Dockerfile \
  .
```

Dockerfile:

```dockerfile
FROM alpine:3.20
COPY --from=shared /certs/ca.pem /etc/ssl/certs/ca.pem
```

Here, `shared` is a separate named context. This is the intended mechanism for sharing inputs outside the main context. Do not use `COPY ../shared-assets/...` as a substitute.

### 7.3. Files Created During RUN Are Not Context Sources

Example:

```dockerfile
RUN npm run build
COPY dist/ /usr/share/nginx/html/
```

A plain `COPY dist/ ...` instruction in the same stage looks for `dist/` in the build context, not from directories created by an earlier `RUN`. To copy output generated in a stage, use `COPY --from=<stage>` from a stage that produced that output.

Correct multi-stage example:

```dockerfile
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:alpine
COPY --from=build /app/dist/ /usr/share/nginx/html/
```

## 8. Designing a Safe .dockerignore

A well-crafted `.dockerignore` excludes unnecessary build inputs while keeping all required source files and dependency manifests.

Node.js example:

```gitignore
.git
.gitignore
node_modules
npm-debug.log*
.env
.env.*
!.env.example
coverage
dist
*.log
.DS_Store
```

Notes:

- Do not include `.env` files containing secrets in the context if the Dockerfile does not need them.
- Keep manifests and lockfiles when the build installs dependencies.
- `dist/` should only be ignored if the image build regenerates it; if the build copies a prebuilt `dist/` artifact, do not exclude it.
- `node_modules/` should usually be ignored to avoid sending host dependencies into a Linux image.
- Do not ignore `src/`, `package.json`, or lockfiles when the Dockerfile needs them.
- `.env.example` can be kept if it only contains non-sensitive sample values.

Python example:

```gitignore
.git
.venv
__pycache__
*.py[cod]
.pytest_cache
.mypy_cache
.env
.env.*
!.env.example
dist
build
*.log
```

Java example:

```gitignore
.git
.gradle
.idea
*.iml
build
target
*.log
.env
```

Tailor the list to your actual build process. If the pipeline copies precompiled artifacts from the host, do not ignore that output directory. If the Dockerfile compiles inside a build stage, ignore local output directories to avoid accidentally using stale artifacts.

## 9. Path and Filename Errors

### 9.1. Letter Case Mismatch

Example on the host:

```text
src/
└── Index.js
```

Dockerfile:

```dockerfile
COPY src/index.js /app/index.js
```

The Linux builder cannot find `src/index.js` because the actual file is named `Index.js`. Update either the Dockerfile or the filename so they match exactly. Do not rely on a developer workstation's filesystem to validate filename casing.

### 9.2. Wrong Extension or Filename

Common pitfalls:

- `package-lock.json` mistyped as `package.lock.json`.
- `requirements.txt` located in a subdirectory while `COPY` looks at the root.
- Double extensions such as `config.yaml.txt`.
- Filenames containing spaces written improperly in JSON form.
- CI script generates an artifact after the Docker build step instead of before.

Verify exact filenames using directory-listing commands rather than relying solely on IDE display names.

### 9.3. Unmatched Glob Patterns

Example:

```dockerfile
COPY config/*.yaml /app/config/
```

If the directory only has `.yml` files, `*.yaml` matches nothing. Check extensions and use the right pattern. When copying files across multiple levels, choose a pattern supported by Docker or list directories explicitly.

### 9.4. Read Permissions and Symlinks

The builder must be able to read files inside the context. Check file permissions, broken symlinks, or symlinks pointing outside the context. Do not use symlinks to reach arbitrary data outside the context. On Windows, WSL, or remote builders, permissions and symlink handling may differ from local environments.

## 10. Distinguishing COPY Errors from ADD Errors

`COPY` and `ADD` both bring content into an image but have different semantics. `ADD` supports additional behaviors such as extracting local tar archives and fetching URLs according to builder rules. For normal copying of local files or directories from the context, prefer `COPY` for clarity.

If the failure is caused by the context or `.dockerignore`, changing `COPY` to `ADD` will not fix it. Both instructions are bounded by the build context and ignore rules for local sources. Diagnose the source before switching instructions.

## 11. Practical Example: Fixing a COPY Error in a Node.js Project

Suppose the project is:

```text
orders-api/
├── docker/
│   └── Dockerfile
├── package.json
├── package-lock.json
├── .dockerignore
└── src/
    └── index.js
```

Dockerfile:

```dockerfile
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY src/ ./src/
CMD ["node", "src/index.js"]
```

`.dockerignore`:

```gitignore
.git
node_modules
.env
*.log
```

Correct build command:

```bash
cd orders-api
docker build -f docker/Dockerfile -t orders-api:dev .
```

The context is `orders-api/`, so the Dockerfile inside `docker/` can still copy `package.json`, `package-lock.json`, and `src/` from the root.

If you run:

```bash
cd orders-api/docker
docker build -f Dockerfile -t orders-api:wrong .
```

the context becomes `orders-api/docker/`. The two manifests and `src/` are outside this context, causing `COPY` to fail. Fix it by running from `orders-api` with `-f docker/Dockerfile`.

Another error: if `.dockerignore` contains:

```gitignore
*.json
```

then `package.json` and `package-lock.json` are excluded from the context. Even with the right context, `COPY package.json ./` fails to find the source.

Fix the ignore rules to keep the required manifests:

```gitignore
*.json
!package.json
!package-lock.json
```

Check other rules and pattern order to ensure the files are not re-ignored by a subsequent line.

## 12. Hands-On Lab: Reproducing and Fixing Errors

This lab sets up a small project to observe three causes: wrong context, wrong `COPY` path, and `.dockerignore` exclusions.

### Step 1: Create the Directory Structure

```text
copy-lab/
├── docker/
│   └── Dockerfile
├── package.json
├── src/
│   └── index.js
└── .dockerignore
```

`package.json`:

```json
{
  "name": "copy-lab",
  "version": "1.0.0",
  "private": true,
  "scripts": {
    "start": "node src/index.js"
  }
}
```

`src/index.js`:

```javascript
console.log("Build context lab is ready");
```

`docker/Dockerfile`:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json ./
COPY src/ ./src/
CMD ["node", "src/index.js"]
```

Initial `.dockerignore`:

```gitignore
.git
node_modules
.env
```

### Step 2: Build with the Correct Context

From `copy-lab`:

```bash
docker build -f docker/Dockerfile -t copy-lab:ok .
```

The build succeeds because the context root includes `package.json` and `src/`, while the Dockerfile is selected from `docker/`.

### Step 3: Reproduce an Error Due to a Narrow Context

Change into `copy-lab/docker` and run:

```bash
docker build -f Dockerfile -t copy-lab:wrong-context .
```

The build fails because the context is only `copy-lab/docker`. The Dockerfile cannot read `package.json` and `src/` in the parent directory.

Fix it by returning to `copy-lab` and running:

```bash
docker build -f docker/Dockerfile -t copy-lab:fixed .
```

### Step 4: Reproduce an Error Due to .dockerignore

Add the rule:

```gitignore
*.json
```

Then rebuild:

```bash
docker build -f docker/Dockerfile -t copy-lab:ignored .
```

`package.json` is excluded from the context, so `COPY package.json ./` cannot find the source.

Update `.dockerignore`:

```gitignore
.git
node_modules
.env
*.json
!package.json
```

If a lockfile is needed, add `!package-lock.json`. Rebuild and confirm the needed files are retained in the context.

### Step 5: Inspect the Image and Test Run

```bash
docker image inspect copy-lab:fixed
docker run --rm copy-lab:fixed
```

Expected output:

```text
Build context lab is ready
```

If the build succeeds but the container fails to run, that is a runtime or command issue to diagnose separately. Here, the focus is confirming files entered the image via the context and `COPY`.

## 13. Diagnosing Errors in CI/CD

A build may succeed locally yet fail in CI because the pipeline executes from a different working directory or passes a different context.

Example:

```yaml
steps:
  - name: Build image
    run: docker build -f docker/Dockerfile -t orders-api:ci .
```

This command only works if the step's working directory is the repository root. If the pipeline previously entered `docker`, the trailing dot changes the context to `docker`.

In CI, verify:

- The job/step working directory.
- The context argument in the build command.
- The Dockerfile path passed to `-f`.
- Whether files were checked out or generated before the build step.
- Whether the ignore file exists in the workspace in the expected location.
- Whether submodules or generated artifacts have been fetched/created.
- Case sensitivity on Linux runners.
- Whether local builds and CI use the same Dockerfile, context, and build arguments.

Capture the exact build command and the `load .dockerignore`, `load build context`, and failing instruction lines. If using an image-build action/plugin, check its `context` and `file` inputs; those two settings are usually independent.

Do not work around this by unconditionally sending the entire repository as context if unnecessary. That can slow down builds and expose secrets or unneeded data. Choose the smallest context that contains all valid inputs.

## 14. Security and Performance of the Build Context

The build context is not just about locating files; it is also the boundary of data sent to the builder. If the context contains `.env` files, private keys, cloud credentials, `.git`, customer data, or internal artifacts, those files may be transmitted to the builder and risk entering the image if a Dockerfile copies broadly.

Use `.dockerignore` to exclude unnecessary content:

```gitignore
.git
.env
.env.*
!.env.example
*.pem
*.key
node_modules
coverage
tmp
```

These patterns are examples. If the application needs certificates or keys at runtime, provide them via a secret manager or secure runtime mount according to your deployment platform. Never copy private keys into an image just to avoid a `COPY` error.

An oversized context also increases transfer and processing time. Especially with remote builders or CI, sending `node_modules`, `.git`, old build outputs, and log files can slow builds dramatically. Keep only the inputs the Dockerfile actually needs.

## 15. Checklist Before Concluding a Build Error

When troubleshooting a `COPY` failure, verify:

- [ ] Read the full `docker build` command or build action configuration.
- [ ] Identified the final context argument.
- [ ] Identified the exact Dockerfile via `-f`.
- [ ] Computed source paths relative to the context root.
- [ ] Verified the file or directory exists with the exact name and case.
- [ ] Confirmed `../` is not used to reach outside the context.
- [ ] Checked `.dockerignore` at the context root.
- [ ] Checked any Dockerfile-specific ignore file if present.
- [ ] Checked wildcards and `!` exceptions.
- [ ] Distinguished regular `COPY` from `COPY --from`.
- [ ] Confirmed CI working directory and context match local usage.
- [ ] Read build logs to locate the exact failing instruction.
- [ ] Verified the context does not contain secrets or unnecessary data.
- [ ] Re-ran the build with the corrected command and verified image creation.

## 16. Conclusion

The build context defines the set of files the Docker builder can access. `-f` selects the Dockerfile, whereas the context argument at the end of the command defines the scope for `COPY` source paths. Thus, a Dockerfile in a subdirectory can still copy files from the context root if the build command passes the right context.

When a build fails, check the context first, then compare `COPY` paths and `.dockerignore` rules. Files existing on the host may still be missing from the context because they lie outside the chosen directory or are ignored. After fixing, re-run the same build command, verify the Dockerfile and context, and keep `.dockerignore` tight enough to avoid sending secrets or redundant data to the builder.
