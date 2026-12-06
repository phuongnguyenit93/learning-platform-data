# Path Matching Rules and Excluding Sensitive Files from Context

When running `docker build`, Docker needs a **build context**: the set of files the builder is allowed to use as input, for example to execute `COPY` or `ADD`. If you pass the entire project directory into the context without control, you can slow down builds, invalidate the cache easily, and inadvertently supply the builder with unnecessary data such as `.env` files, private keys, Git history, or directories containing credentials.

The **`.dockerignore`** file lets you define rules to exclude files and directories from the build context. It uses glob-like syntax following Docker's rules, supporting `*`, `?`, character classes `[...]`, the special `**` pattern, and exceptions starting with `!`. Understanding **which paths are matched, which patterns apply, and which pattern order wins** is critical: a misplaced `*` or an overly broad exception can allow sensitive files to keep slipping into the build process.

This lesson belongs to the **Build Optimization** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. It connects Dockerfiles, BuildKit, caching mechanisms, build performance, supply-chain security, and CI/CD workflows. The focus is on controlling **build input data**, not managing files inside a running container.

## 1. What Is the Build Context and Why Must Files Be Excluded?

Example command:

```bash
docker build -t demo-app:1.0 .
```

The trailing dot (`.`) is the **build context path**, typically the terminal's current working directory. For a local context, Docker looks for the ignore file at the **context root**, applies the rules, and provides the remaining set of files to the builder via the mechanism appropriate for the backend.

```mermaid
flowchart LR
    A["Project directory on host<br/>source, cache, logs, secrets"] --> B[".dockerignore<br/>pattern filtering"]
    B --> C["Valid build context"]
    C --> D["Docker/BuildKit builder"]
    D --> E["COPY / ADD / RUN mounts"]
    E --> F["Layers and final image"]
    G["Build secrets/SSH mounts<br/>separate intentional channel"] --> D
```

Three common issues when the context is left uncontrolled:

- **Performance:** a `node_modules`, `target`, `dist`, or `coverage` directory, or thousands of log files, can bloat context data and change-checking work. BuildKit optimizes data transfer on demand and via cache, so actual transferred bytes also depend on version, backend, and Dockerfile contents; excluding unneeded files remains good practice.
- **Cache:** if `COPY . .` depends on many files, a change in an unrelated file can force the `COPY` step and subsequent steps to recompute cache keys. Narrowing the context and copying selectively reduces unnecessary churn.
- **Security:** files with secrets in the context risk being exposed to the builder or accidentally packaged into the image via a `COPY . .` instruction. This is especially important when the builder runs on a remote machine or in CI.

**Distinguishing the layers of control:**

| Mechanism | What does it control? | What does it NOT guarantee? |
| --- | --- | --- |
| `.gitignore` | Files that Git should not automatically track when adding files | Does not automatically stop Docker from reading files from the build context |
| `.dockerignore` | Files/directories excluded from the corresponding **build context** | Does not automatically hide secrets exposed from other sources or passed via other mechanisms |
| Selective `COPY` | Which context files are added to the image at that step | Does not automatically remove files from the context if they are not ignored |
| Multi-stage build | Selects artifacts from build stages into the final runtime image | Does not automatically erase secrets previously written into intermediate stages/caches/logs |
| BuildKit secret/SSH mount | Provides secrets to a build step via a separate, temporary channel | Does not prevent a build script from intentionally printing or capturing the secret into logs or layers |
| Scan/SBOM/policy | Detects and helps govern some artifact risks | Does not replace excluding unnecessary data from the context |

## 2. Location of .dockerignore and Choosing the Right Build Context

Suppose the directory layout is:

```text
repository/
├── Dockerfile
├── .dockerignore
├── src/
│   └── main.js
├── node_modules/
├── .env
└── docs/
    └── README.md
```

When run from `repository`:

```bash
docker build -t demo:local .
```

Docker uses `repository` as the context root; `repository/.dockerignore` applies to that context. All paths in the file's rules are evaluated **relative to the context root**.

### 2.1. The Dockerfile Path Is Not the Context Path

If you stand in the parent directory and run:

```bash
docker build -f repository/Dockerfile -t demo:local .
```

then the context is the **parent directory**, not `repository`. Docker uses the ignore file for the selected context (unless a Dockerfile-specific ignore file exists as described later). As a result, many files in the parent directory may accidentally fall into build scope.

To keep `repository` as the context:

```bash
docker build -f repository/Dockerfile -t demo:local repository
```

**Rule:** the `-f` flag selects the Dockerfile; **the context argument at the end** determines the set of source files. `WORKDIR` inside the Dockerfile is **unrelated** to locating `.dockerignore` or resolving `COPY` sources from the local context.

### 2.2. Effect of .dockerignore on COPY

```dockerfile
FROM alpine:3.21
WORKDIR /app
COPY . .
```

In `COPY . .`, the first dot represents everything still permitted from the **build context**, while the second dot is the destination relative to `WORKDIR /app` **inside the image**.

If `.env` is excluded by `.dockerignore`, `COPY . .` cannot access that file. Conversely, if a file is not excluded, it can end up in the image even if the application never uses it. That is why `.dockerignore` and `COPY` statements must be reviewed **together**, rather than treating one as a substitute for the other.

## 3. Basic Matching Rules

A `.dockerignore` file contains **one pattern per line**. Docker processes patterns with glob-like syntax based on Go's matching rules plus custom extensions.

Example:

```dockerignore
# Cache directory and temporary files at the context root
node_modules
dist
*.log
```

Under Docker's path-based semantics:

| Pattern | Typical match | Should not be assumed to match |
| --- | --- | --- |
| `node_modules` | `node_modules/` right at the **context root** and its contents | `services/api/node_modules/` |
| `dist` | `dist/` at the context root | `packages/web/dist/` |
| `*.log` | `build.log` at the context root | `logs/build.log` in a subdirectory |
| `logs/*.log` | `.log` files directly inside `logs/` | `logs/archive/old.log` nested deeper |
| `temp?` | `temp1`, `tempA` at the context root | `temp12` or subdirectories lacking the corresponding path component |
| `foo/bar` | Path `foo/bar` under the context root | `x/foo/bar` without an appropriate pattern |

If you need to exclude a directory or file at **every level**, use `**` explicitly. Do not blindly copy intuition from `.gitignore`, because the syntax and matching scope differ.

### 3.1. Special Characters

| Symbol | General meaning | Example |
| --- | --- | --- |
| `*` | Matches a sequence of characters within a single path component, without crossing directory separators | `*.tmp` |
| `?` | Matches exactly one character within a single path component | `trace?.log` |
| `[abc]` or `[0-9]` | Matches one character in the set or range | `report[0-9].txt` |
| `**` | **Docker extension**, matches zero or more directory levels | `**/*.log` |
| Leading `!` | Inverts the match, bringing matching paths back into the context if this rule wins | `!docs/README.md` |
| `#` in column 1 | Comment line, ignored | `# comment` |

Visualizing usage:

```dockerignore
# Only at the root
*.log

# At the root and deeper levels
**/*.pem

# One level inside docs/
docs/*.md

# Across multiple directory levels
**/node_modules
```

Here `**/*.pem` matches `.pem` files at any depth, including the context root; `**/node_modules` targets `node_modules` directories at any level and excludes their entire subtree.

### 3.2. Slashes and Pattern Normalization

Docker cleans/normalizes patterns before applying them. For many patterns, leading or trailing `/` characters are **ignored**; the following lines are equivalent in official examples:

```dockerignore
/foo/bar/
foo/bar/
foo/bar
/foo/bar
```

All of those lines target the path `foo/bar` **relative to the context root**. A leading `/` does not make the pattern an absolute host path; a trailing `/` does not automatically create a "directory-only rule" as users might expect from other ignore tools.

A few details to remember:

- Blank lines after Docker's preprocessing are ignored.
- The pattern `.` is **ignored by Docker for historical compatibility**; do not use it to exclude the entire context.
- `#` acts as a comment when it appears **in the first column** according to the documented syntax; do not assume every `#` in the middle of a pattern starts a comment.
- Docker applies path normalization rules according to the host OS processing the build; paths, separators, and patterns can differ on Windows. The examples in this lesson focus on Linux containers with standard contexts.

**Recommendation:** write short, explicit patterns, preferring `**/name` when matching at all levels; avoid hard-to-read patterns or unverified whitespace-handling behavior.

## 4. Pattern Order and Exceptions Starting with !

Ordinary patterns **exclude** files/directories from the context. Patterns prefixed with `!` **re-include** paths that match them. When multiple lines match **the same path**, **the last matching line determines the outcome**.

Example:

```dockerignore
**/*.md
!docs/*.md
docs/private-*.md
```

Explanation:

1. `**/*.md` excludes Markdown files at every level.
2. `!docs/*.md` re-includes Markdown files directly under `docs/`.
3. `docs/private-*.md` excludes private Markdown files in `docs/` again because this pattern appears **after the exception**.

| Path | Result |
| --- | --- |
| `README.md` | Excluded by the first pattern |
| `docs/README.md` | Kept by the second rule (exception) |
| `docs/private-notes.md` | Excluded because the third pattern wins |
| `docs/nested/guide.md` | Excluded; the `!docs/*.md` exception only matches one level |

Changing the order of the last two patterns produces a different result. For example:

```dockerignore
**/*.md
docs/private-*.md
!docs/*.md
```

Now `docs/private-notes.md` **can be re-included** because the final exception matches it. This is an especially dangerous bug if you use `!` to "rescue" part of a docs folder and accidentally restore files containing internal information.

### 4.1. Tightly Controlling Exceptions

A common example:

```dockerignore
**/.env
**/.env.*
!examples/.env.example
```

The final exception is **only appropriate if** `examples/.env.example` is genuinely a template file with no secrets. Never assume every file with a `.example` suffix is safe; review its contents.

Avoid overly broad exceptions such as re-including all of `secrets/` or a large directory tree without checking every file. If you plan to exclude an entire parent directory while keeping one child file, test both **the parent path and the exception pattern** with a trial build, since matching and directory traversal can affect the outcome.

## 5. Practical .dockerignore Baseline for Real Projects

Baseline example for a web project with Node.js and multiple subdirectories:

```dockerignore
# Git and developer machine metadata
**/.git
**/.DS_Store
**/Thumbs.db

# Dependencies/caches and reproducible outputs
**/node_modules
**/.cache
**/dist
**/build
**/coverage
**/tmp
**/*.log

# Environment and credential files
**/.env
**/.env.*
**/*.pem
**/*.key
**/id_rsa
**/id_ed25519
**/.aws
**/.ssh
**/.kube

# Files not needed inside the image for this Dockerfile pattern
Dockerfile
.dockerignore
```

**There is no "one-size-fits-all" ignore list.** Adjust the list to match actual build inputs:

- If the application relies on a host-generated `dist/` for packaging rather than building it inside the Dockerfile, ignoring `dist` will break `COPY dist/`. Building artifacts inside a BuildKit stage is preferable when feasible, but choose a consistent strategy.
- If a **public** certificate must be copied into the image, `**/*.pem` may be too broad. Separate public and private files clearly, allow only reviewed files, and never put private keys into an image.
- If a `.env.example` file contains zero sensitive data and is required for documentation, add a **specific** exception for that exact path.
- `Dockerfile` and `.dockerignore` can be listed in the ignore rules; Docker **still supplies them to the builder when needed to run the build**, though when ignored this way you **cannot copy them with `COPY`, `ADD`, or bind mounts from the context**.
- If a project has multiple differently named Dockerfiles, review how corresponding ignore files are configured; the last two lines in the example only cover the root filenames and do not replace auditing Dockerfiles in other locations.

**Defense in depth:** `.dockerignore` narrows what data the builder sees; selective `COPY` narrows what enters the image; artifact inspection and secret policies catch anything that slips past a single layer.

## 6. Practice: Proving Files Are Excluded from the Context

This section uses entirely **synthetic files with no real secrets**. Never create files containing production tokens just to test `.dockerignore`.

Prerequisites: a working Docker Engine, a fresh directory dedicated to this lab as the build context, and permission to build images. Shell commands are illustrated for Linux/macOS/WSL.

### 6.1. Prepare the Directory

Create the structure:

```text
context-lab/
├── Dockerfile
├── .dockerignore
├── .env                         # synthetic, harmless content
├── app/
│   ├── main.sh
│   └── .env                     # synthetic
├── docs/
│   └── README.md
├── secrets/
│   └── demo.pem                 # synthetic, DO NOT use a real private key
├── tmp/
│   └── trace.log
└── nested/
    └── node_modules/
        └── dummy.txt
```

The file `app/main.sh` can contain:

```sh
#!/bin/sh
echo "hello from context-lab"
```

The file `docs/README.md` can simply contain `Example documentation`; the other synthetic files can contain the string `NOT_A_REAL_SECRET`. That value is merely a marker string for testing, not a credential.

### 6.2. Write .dockerignore

```dockerignore
# Keep environment info and synthetic keys out of the context
**/.env
**/.env.*
**/*.pem
**/*.key

# Skip cache/output files
**/node_modules
**/*.log
**/dist
**/coverage
**/.git

# Do not include Dockerfile/ignore in the demo image
Dockerfile
.dockerignore
```

There are no `!` exceptions here, so no pattern re-includes previously excluded files.

### 6.3. Write a Verification Dockerfile

```dockerfile
FROM alpine:3.21
WORKDIR /demo
COPY . .

RUN test -f app/main.sh \
    && test -f docs/README.md \
    && test ! -e .env \
    && test ! -e app/.env \
    && test ! -e secrets/demo.pem \
    && test ! -e tmp/trace.log \
    && test ! -e nested/node_modules

CMD ["sh", "-c", "find /demo -maxdepth 3 -type f -print | sort"]
```

`COPY . .` is used in this lab **intentionally to observe the filtered contents**; it is not a default template for every production Dockerfile. Because only non-sensitive synthetic files were used, we can verify both kept and excluded paths.

### 6.4. Build and Inspect the Result

From **inside `context-lab/`**, run:

```bash
docker build --progress=plain -t context-lab:1.0 .
docker run --rm context-lab:1.0
```

Expect the image to contain `/demo/app/main.sh` and `/demo/docs/README.md`, and none of the synthetic paths listed in the `test ! -e` checks. If a file that should have been excluded slips through `COPY . .`, the `RUN` step fails. This directly verifies the ignore configuration **in the exact build context being used**.

When cleaning up:

```bash
docker image rm context-lab:1.0
```

Remove only the lab image; do not run commands that prune all images, caches, or volumes on a shared machine. If `--progress=plain` is not supported by your CLI/builder, you can omit that option; file filtering is still verified by `RUN`.

### 6.5. Interpreting Build Context Byte Counts Properly

BuildKit output may report `load .dockerignore` and `load build context`, along with context data transferred during the build session. This figure **is not sufficient proof of security**:

- The BuildKit backend may optimize by transferring only needed portions, using cache, or streaming incrementally.
- A small context can still contain a very short sensitive token.
- A file might not appear in the final image yet still have been supplied to a build stage or intermediate cache.

Therefore, combine **checks on allowed and disallowed contents**, Dockerfile review, secret policies, and artifact scanning rather than looking solely at context size.

## 7. Dockerfile-Specific Ignore Files

A repository can use separate Dockerfiles for production builds, tests, and linting:

```text
repository/
├── .dockerignore
├── app/
│   └── ...
├── docs/
│   └── ...
└── docker/
    ├── build.Dockerfile
    ├── build.Dockerfile.dockerignore
    ├── lint.Dockerfile
    └── lint.Dockerfile.dockerignore
```

A file named `<Dockerfile-name>.dockerignore` placed **in the same directory as its corresponding Dockerfile** lets you apply a dedicated rule set:

```bash
docker build -f docker/build.Dockerfile -t app:build .
docker build -f docker/lint.Dockerfile -t app:lint .
```

In both commands, the build context remains the `repository` directory because the final argument is `.`. Patterns in each ignore file are still evaluated **from the context root**, rather than automatically using the `docker/` directory as the root.

**Critically important rule:** When both a root `.dockerignore` and a Dockerfile-specific ignore file exist, **the specific file takes precedence**. Do not assume the two lists are merged automatically. If the specific file only contains:

```dockerignore
**/node_modules
```

then the secret-protection patterns in the root file **risk no longer applying to that build**. Include mandatory credential-exclusion rules in **every dedicated ignore file**, or use shared governance with automated verification for each build target.

For example, `docker/lint.Dockerfile.dockerignore` should be verified to include:

```dockerignore
**/.env
**/.env.*
**/*.pem
**/*.key
**/node_modules
**/dist
```

This configuration is only illustrative and not a complete rule set for a real repository. Every target must be test-built and verified not to see sensitive files.

## 8. Excluding from Context Does Not Solve Every Secret Risk

### 8.1. Why You Should Not Put a Secret in an Image and Delete It Later

A Docker image is a collection of layers and metadata. If you place a secret into a layer in one build step and delete it in a later step, the data **can still reside in the earlier layer**:

```dockerfile
# UNSAFE EXAMPLE — DO NOT practice with real secrets
FROM alpine:3.21
COPY secrets/private.key /tmp/private.key
RUN rm /tmp/private.key
```

The `rm` command hides the file from the merged filesystem view in the new layer, **without guaranteeing removal of the raw bytes in the previous layer**. Storing tokens via `ARG` or `ENV` in a Dockerfile is also inappropriate: secrets can leak via metadata, history, attestations, or the runtime environment.

`.dockerignore` prevents sensitive paths from entering the context in the first place; however, when a **build genuinely needs to use a real secret**, supply the secret through another mechanism instead of relaxing ignore rules to `COPY` it.

### 8.2. Using BuildKit Secret Mounts

BuildKit supports supplying a secret while a `RUN` step executes without writing it to an image layer in the ordinary way:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN --mount=type=secret,id=build_token,required=true \
    test -s /run/secrets/build_token
```

Example of passing a token file **located outside the build context**:

```bash
docker build \
  --secret id=build_token,src=/path/outside/project/build-token.txt \
  -t secret-check:1.0 .
```

The path `/path/outside/project/build-token.txt` is an **example placeholder**, not an existing file; before running, choose a real secret source authorized by your administrators. The lab snippet above only confirms the secret is non-empty without printing its value.

A secret mount:

- Appears only while the `RUN` step requesting it is executing; it does not need to be in the context.
- Does not automatically become a file in the final image.
- Must be consumed via the appropriate path or variable within the build step's command.
- **Cannot defend against a malicious script intentionally printing, uploading, or copying the secret into a layer**. Run only trusted build code and control logs, caches, and artifacts.

For private Git repository access over SSH, you can use BuildKit SSH mounts or an appropriate Git context authentication mechanism, avoiding `COPY`ing private keys into the image. Limiting token permissions, lifetime, repository scope, and builder access remains essential.

### 8.3. Defensive Measures That Must Accompany .dockerignore

1. **Avoid storing real secrets in the project directory unless required**; use a secret manager or dedicated secret-delivery channel.
2. **Keep secrets out of Git** through repository governance, avoiding commits of tokens or private keys. `.gitignore` is a small part of this measure and does not revoke already-committed secrets.
3. **Do not store secrets in Dockerfile `ARG`/`ENV`** or print values to build output.
4. **Use selective `COPY` and multi-stage builds** rather than packaging all files by default.
5. **Test all Dockerfiles and corresponding ignore files** in CI, especially when changing the build context or adding `!` exceptions.
6. **Review built images, image history, and release configuration**; apply secret/SBOM scanning per organizational policy.
7. If a secret has already leaked into an image, log, or artifact, **revoke and rotate the secret**, and check where images/caches were pushed, rather than merely editing `.dockerignore` and considering the incident closed.

## 9. Dockerfile Structuring Principles to Support Caching and Limit Context

`.dockerignore` is the first step; `COPY` ordering and how the image is constructed still govern how much the cache is affected.

Example for a Node.js application with `package-lock.json`:

```dockerfile
FROM node:22-alpine
WORKDIR /app

# Less frequently changing dependencies: optimize cache reuse
COPY package.json package-lock.json ./
RUN npm ci --omit=dev

# Copy only runtime source, avoiding pulling the whole project directory
COPY src/ ./src/
CMD ["node", "src/server.js"]
```

With this Dockerfile, dependency installation steps can reuse the cache when manifests and influencing inputs have not changed; editing source code under `src/` does not automatically force `npm ci` to rerun. Ensure `src/server.js` actually exists and the application does not depend on omitted files.

Combine with a sensible ignore file:

```dockerignore
**/node_modules
**/dist
**/coverage
**/.git
**/.env
**/.env.*
**/*.pem
**/*.key
**/*.log
```

**Other factors affecting the cache:** base image, build arguments, contents of `COPY`ed files, Dockerfile instructions, builder version, and CI cache. Having `.dockerignore` exclude a file helps only if that file is **not a required input** for the build. If overly broad ignore rules cause `COPY` or compilation to fail, that is a configuration bug rather than an optimization.

For a monorepo, consider per-service contexts, multiple Dockerfile-specific ignore files, and named contexts when partitioning sources; you must define the boundaries and permissions of **each context**, rather than mechanically applying a single ignore file to every builder.

## 10. Troubleshooting Common Issues

| Symptom | Possible cause | How to fix |
| --- | --- | --- |
| `COPY config.json .` reports not found | File is outside the context or matches an ignore rule | Check context argument, directory tree, and `.dockerignore` patterns |
| Build targets the wrong directory despite right `-f` | Context is not the Dockerfile's directory | Check the trailing argument of `docker build` |
| Deeply nested `node_modules` still enters context | Only root `node_modules` pattern was listed | Use `**/node_modules` and verify with a build |
| `dist/` is missing during packaging | `**/dist` pattern excludes a genuinely needed artifact | Build the artifact inside a stage or adjust the pattern |
| `.env.example` does not appear | `**/.env.*` also excludes the example file | If safe, add an exact exception and inspect contents |
| `private-notes.md` gets included | A trailing `!` exception matches more broadly than intended | Audit order; place exclusion patterns last and test |
| Build with a different Dockerfile exposes sensitive files | Dockerfile-specific ignore takes precedence over the root file | Check `*.Dockerfile.dockerignore` and copy mandatory policies |
| `.gitignore` excludes tokens but Docker still sees them | Git ignore does not govern Docker build context | Add `.dockerignore`, selective `COPY`, and secret management |
| `RUN rm secret` yet image remains compromised | Secret was already in a prior layer | Never copy secrets; use BuildKit secret mounts; revoke if exposed |
| Cannot read `Dockerfile` after `COPY . .` | `Dockerfile` itself is excluded from context by ignore rules | Docker still uses it to build, but blocks copying it into the image |
| Build context in logs is smaller than host folder total | Builder ignored files, used cache, or transferred on demand | Do not use a single byte count as proof of safety |
| Certain glob patterns behave unexpectedly | Differences between `*` and `**`, path root, or `!` order | Trace patterns against concrete paths and test-build with synthetic files |

### 10.1. Checklist When You Suspect Wrong Ignore Rules

1. **Confirm the exact build context and Dockerfile**: read the full `docker build -f ... CONTEXT` command instead of inferring from the Dockerfile's location.
2. **Identify the ignore file actually in effect**: is it `.dockerignore` at the context root, or `<Dockerfile-name>.dockerignore`?
3. **List patterns in order**; for the file in question, check each line for a match; the **last** matching line is what counts.
4. **Distinguish root and nested paths**: `*.pem` differs from `**/*.pem`; `node_modules` differs from `**/node_modules`.
5. **Test with non-sensitive synthetic files** and a test Dockerfile using `COPY . .` alongside `test -e` / `test ! -e` checks.
6. **Review the production Dockerfile**: are there any `COPY . .`, `ARG`s containing secrets, mounts, or stages pulling unintended data into the image?
7. **Inspect artifacts and CI** using the exact release build target and context. If a real secret is found exposed, execute incident response and rotate the secret.

## 11. Self-Check Questions

1. **Where is `.dockerignore` located for `docker build -f docker/Dockerfile .`?** The default file is at the context root `.`; if a dedicated ignore file exists in the same directory as the Dockerfile, it can take precedence.
2. **Does `node_modules` exclude every directory of that name at every depth?** Do not assume so; use `**/node_modules` to express all depths.
3. **How does `**/*.pem` differ from `*.pem`?** The pattern with `**/` matches `.pem` files at the root and in subdirectories; the other targets the root in the examples.
4. **If the same file matches three lines, which line decides?** The last matching line, including `!` exceptions.
5. **Why is `.gitignore` insufficient to protect secrets from a Docker build?** It controls Git, not the build context filter.
6. **Can `COPY . .` put `.env` into an image when `.dockerignore` lacks an appropriate rule?** Yes, if the file is in the context and not excluded.
7. **Why is `COPY private.key` followed by `RUN rm private.key` dangerous?** The secret's bytes can still persist in the earlier image layer.
8. **When a build needs credentials, what should be used instead of `ARG TOKEN`?** An appropriate BuildKit secret mount or SSH mount, with trusted build code and controlled builder access.
9. **Does a Dockerfile-specific ignore file automatically merge all rules from the root file?** Do not assume so; the specific file takes precedence.
10. **Does a small build context prove there are no secrets?** No. You must inspect rules, actual files, Dockerfiles, artifacts, and secret-delivery channels.

## References

- [Docker Docs – Build context and .dockerignore](https://docs.docker.com/build/concepts/context/#dockerignore-files): file location, globs, `**`, `!`, pattern order, and Dockerfile-specific ignore files.
- [Docker Docs – Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `COPY`, `ADD`, build context, and build instructions.
- [Docker Docs – Build secrets](https://docs.docker.com/build/building/secrets/): secret mounts, SSH mounts, and credentials for Git contexts.
- [Docker Docs – Build variables](https://docs.docker.com/build/building/variables/): why `ARG`/`ENV` are unsuitable for secrets.
- [Docker Docs – Optimize cache usage](https://docs.docker.com/build/cache/optimize/): organizing context and build layers to reduce invalidation.
- [moby/patternmatcher](https://github.com/moby/patternmatcher): Docker's ignore-pattern matching implementation, useful for verifying edge cases.

**Mental model:** **The context determines which files the builder can see**, `.dockerignore` determines **which files are excluded before supplying the context**, `COPY` determines **which files enter the image**, and **BuildKit secret mounts** supply credentials over a separate channel when genuinely needed. Always verify the context root, understand `*` vs. `**`, check `!` ordering, audit Dockerfile-specific ignore files, and test with **non-sensitive synthetic files** before using in CI/CD.
