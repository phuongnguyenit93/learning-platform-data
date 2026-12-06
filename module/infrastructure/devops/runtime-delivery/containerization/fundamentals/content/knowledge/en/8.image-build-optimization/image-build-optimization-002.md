# Restricting the Build Context with .dockerignore

When building an image, Docker needs a build context: the set of data the builder is allowed to reference while creating the image. When the build context is a local directory, Docker sends the required contents of that directory to the builder; instructions such as `COPY`, `ADD`, and certain types of `RUN` mounts can read data from the context. If the directory contains source code, installed dependencies, log files, old build directories, personal data, or secrets, sending the entire context increases transfer time, expands the scope of data exposed to the builder, and can make caching less stable.

The **.dockerignore** file specifies which paths to exclude from the build context. A well-organized ignore file makes the context smaller, builds faster, reduces the chance of accidentally introducing unnecessary data into the build process, and gives `COPY` steps clearer inputs.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; and practice building, distributing, and running images, as well as managing networking, storage, resources, security, and the deployment lifecycle. Restricting the build context is an important step in optimizing images, caching, and the software supply chain.

## 1. What Is the Build Context?

The build context is the set of files and directories that the build command provides to the builder. With the command:

~~~bash
docker build -t example/orders:1.0 .
~~~

The dot at the end specifies the current directory as the build context. The Dockerfile can reference files in the context using `COPY` or `ADD`, for example:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY build/libs/orders.jar app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

In the example, the source path `build/libs/orders.jar` is resolved relative to the root of the build context. If the file is not in the context or has been excluded by `.dockerignore`, the `COPY` step will not find the file.

The build context is not synonymous with the directory containing the Dockerfile. The last argument of the build command determines the context; the `-f` option specifies the Dockerfile. For example:

~~~bash
docker build -f docker/production.Dockerfile -t example/orders:1.0 .
~~~

The command above uses the Dockerfile inside the `docker` directory, but the build context is still the current directory. Therefore, `.dockerignore` at the root of the context controls which files are sent from the current directory.

### 1.1. Why Does the Builder Need the Context?

The builder uses the context for operations that need to read input files:

- `COPY` copies files or directories from the context into the stage's filesystem.
- `ADD` can fetch files from the context and has some additional behaviors such as extracting local archives.
- `RUN` with a BuildKit bind mount can mount data from the context into the build command's execution environment.
- Build tools inside the Dockerfile can read source code, dependency manifests, lockfiles, and resources copied into the stage.

The builder also needs to identify inputs to compute cache keys for steps that depend on them. The larger the context, the more time and resources preparing, transferring, and processing the data can take.

### 1.2. Context Is Not the Final Image Content

Not every file in the context automatically becomes part of the image. A file is only placed into the image filesystem when the Dockerfile or build process uses it, such as via `COPY`, `ADD`, or the output of a `RUN` command. However, a file may still be sent to the builder even if it is never copied into the image.

Therefore, reducing the context has two distinct benefits:

1. Reduces the amount of data the builder has to receive and process.
2. Reduces the risk of a build step accidentally reading, copying, or recording unrelated files.

## 2. How Does .dockerignore Work?

The `.dockerignore` file is placed at the root of the build context. Each line declares a pattern used to exclude a path from the context. Docker reads this file before sending the context to the builder and applies the exclusion rules and exceptions.

Example for a Node.js project:

~~~text
# Dependencies installed on the developer machine
node_modules
**/node_modules

# Build and test outputs
dist
coverage
.nyc_output

# Git metadata and temporary files
.git
**/.git
*.log

# Environment files and private keys
.env
.env.*
*.pem
*.key
~~~

In the example, the builder does not receive locally installed dependency directories, old build outputs, coverage data, logs, the Git directory, or sensitive environment files. The Dockerfile can still run `npm ci` during the build to install required dependencies from the lockfile retained in the context.

### 2.1. File Location and Name

When the build context is a local directory, the default ignore file is named exactly **.dockerignore** and sits at the root of the context directory:

~~~text
orders-service/
├── .dockerignore
├── Dockerfile
├── package.json
├── package-lock.json
├── src/
└── test/
~~~

Do not place `.dockerignore` inside a subdirectory expecting it to apply only to that subdirectory. Docker reads the ignore file at the root of the context. Patterns in the file are interpreted relative to the context root.

If using a Git repository or an archive as the context, the location rule applies relative to the context root that the builder receives. Check the actual context structure rather than assuming the terminal working directory is always the root.

### 2.2. Per-Dockerfile Ignore Files

When a project has multiple Dockerfiles with different input requirements, you can create a dedicated ignore file for each Dockerfile. The filename is formed by appending the `.dockerignore` suffix to the Dockerfile name and placing it next to that Dockerfile.

Example:

~~~text
project/
├── .dockerignore
├── Dockerfile
├── Dockerfile.dockerignore
├── lint.Dockerfile
├── lint.Dockerfile.dockerignore
└── docker/
    ├── release.Dockerfile
    └── release.Dockerfile.dockerignore
~~~

When building with a Dockerfile that has a corresponding ignore file, that dedicated ignore file takes precedence and is used instead of `.dockerignore` at the context root. For example, building with `-f docker/release.Dockerfile` uses `docker/release.Dockerfile.dockerignore` if it exists. It does not merely append lines to the root ignore file.

This is useful when:

- Building a runtime image that only needs production source and artifacts.
- Building lint or test targets that also need test directories, fixtures, and check configurations.
- Building documentation that needs Markdown files and doc generation tools without runtime dependencies.

Because a dedicated ignore file can replace the general rules, ensure it still excludes sensitive or unnecessary data for that Dockerfile.

## 3. Pattern Syntax in .dockerignore

Each non-empty line is typically a pattern. Docker normalizes paths, strips leading/trailing dots and slashes according to its rules, and matches paths relative to the context root.

Common pattern forms:

| Pattern | General Meaning |
|---|---|
| node_modules | Excludes paths matching the name `node_modules` per pattern rules |
| *.log | Excludes files ending with `.log` in the matching scope |
| temp/ | Trailing slash does not create a distinct semantic; the pattern is normalized |
| **/*.tmp | Excludes `.tmp` files across multiple directory levels |
| build | Excludes paths named `build` per matching rules |
| !README.md | Exception: retains `README.md` if this pattern is the last rule matching it |

Docker uses matching rules based on Go-style patterns, with the `**` extension to match across multiple directory levels. `**` can represent zero or more directories. `*` matches a partial name within a path component; `?` matches a single character; character classes in square brackets can be used according to the corresponding pattern syntax.

### 3.1. Relative Path Patterns

Patterns are evaluated from the context root, not from the directory containing the Dockerfile. For example:

~~~text
logs/
src/generated/
config/local.yaml
~~~

The lines above exclude the `logs` directory, the `src/generated` directory, and the file `config/local.yaml` in the context. If the project has multiple subdirectories with the same name to exclude, use an appropriate pattern such as `**/logs` or `**/node_modules`.

Leading or trailing slashes are usually normalized and do not add special meaning. Writing `logs`, `/logs`, or `logs/` is therefore not three different scopes as in many other ignore systems.

### 3.2. Using ** to Match Multiple Directory Levels

The `**` pattern is useful when a directory or file name can appear in multiple locations:

~~~text
**/node_modules
**/.pytest_cache
**/__pycache__
**/*.pyc
**/target
~~~

For example, `**/__pycache__` excludes Python cache directories at the root or inside subpackages. `**/*.pyc` excludes bytecode files across multiple directory levels.

### 3.3. Comment Lines and Blank Lines

Blank lines do not create patterns. Lines starting with `#` in the first column are treated as comments:

~~~text
# Locally installed dependencies
node_modules

# Test outputs
coverage
*.log
~~~

Group patterns by purpose so maintainers understand why a path is excluded. For critical patterns, note whether the build depends on that file or not.

## 4. Exceptions with Exclamation Marks and Rule Ordering

A leading `!` re-includes a path into the context after it was excluded by an earlier pattern. Rules are evaluated from top to bottom; the last pattern that matches a path decides whether it is excluded or kept.

Example:

~~~text
*.md
!README.md
~~~

These two lines exclude Markdown files while keeping `README.md`. If the order is reversed:

~~~text
!README.md
*.md
~~~

then the final `*.md` pattern excludes `README.md` again. Therefore, exceptions must be placed after the exclusion pattern they are meant to override.

### 4.1. Keeping Specific Files Inside an Excluded Directory

Suppose you want to exclude the entire `docs` directory while still keeping a build guide:

~~~text
docs/**
!docs/
!docs/build-guide.md
~~~

When you need to keep a file located inside an excluded directory, you may have to re-include the parent directory before re-including the child file. If the parent directory remains excluded, the builder may not traverse into child paths to apply the exception as expected. Verify the result with a test build and observe which files the Dockerfile can `COPY`.

### 4.2. Be Careful with Broad Patterns

Patterns like `*`, `**`, or `*.json` can accidentally exclude the Dockerfile, lockfiles, dependency manifests, public certificates, or configuration files required for the build. An overly narrow context causes `COPY` to fail or produces an image missing resources.

Start with directories and files that are definitely unnecessary such as `.git`, `node_modules`, old output directories, `coverage`, logs, and temporary files. Then add patterns for specific needs. Do not use a catch-all pattern and try to re-include individual files if the exception list becomes hard to manage.

## 5. Building .dockerignore by Project Type

There is no single ignore file that works well for every project. Identify which inputs the Dockerfile needs, then intentionally exclude the rest.

### 5.1. Java Projects with Maven or Gradle

Example:

~~~text
.git
**/.git
**/target
**/build
.gradle
*.log
.idea
.vscode
~~~

The `target` and `build` directories typically hold local compilation outputs. If the Dockerfile builds inside the image from source code, you can exclude them to avoid sending old artifacts. If the Dockerfile uses `COPY target/app.jar`, you must not exclude the `target` directory containing the JAR to be copied. In that case, keep the required artifact or design the Dockerfile to produce the artifact in a build stage or dedicated context.

### 5.2. Node.js Projects

~~~text
.git
**/.git
node_modules
**/node_modules
dist
coverage
.nyc_output
*.log
.env
.env.*
!.env.example
~~~

Lockfiles such as `package-lock.json`, `pnpm-lock.yaml`, or `yarn.lock` generally need to be kept for reproducible dependency installation. Do not exclude the lockfile if the Dockerfile uses it in the package installation step. The example above keeps `.env.example` to document configuration variable names while excluding actual environment files.

### 5.3. Python Projects

~~~text
.git
**/.git
**/__pycache__
**/*.pyc
.pytest_cache
.mypy_cache
.ruff_cache
.venv
venv
dist
build
*.egg-info
*.log
.env
.env.*
~~~

If the Dockerfile needs to install packages from a source directory or build configuration files such as `pyproject.toml`, `requirements.txt`, and lockfiles, keep them in the context. Do not blindly exclude all hidden files because some tools rely on configurations stored in hidden files.

### 5.4. Sensitive Files and Local Data

Files that may contain credentials or personal data require special attention:

~~~text
.env
.env.*
!.env.example
*.pem
*.key
id_rsa
id_ed25519
credentials/
secrets/
*.p12
*.pfx
~~~

Only retain sample files that contain no secrets if needed for the build or documentation. A filename does not guarantee safe contents: an ordinary-looking JSON, YAML, or configuration file can still contain tokens, passwords, or private keys.

## 6. How .dockerignore Affects COPY, ADD, and RUN Mounts

A Dockerfile can only access files from the build context if those files are provided to the builder. If `.dockerignore` excludes a file, `COPY` or `ADD` cannot use that file from the context.

Example:

~~~text
# .dockerignore
build/
~~~

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY build/libs/orders.jar app.jar
~~~

The build will fail if the JAR sits inside the excluded `build` directory. You must choose one of these approaches:

- Do not exclude the required artifact from the context.
- Produce the artifact in a build stage from retained source code.
- Use a named context or a separate context containing the artifact.
- Change the `COPY` path to match the actual context structure.

BuildKit `RUN` bind mounts can also only read data provided in the corresponding context or stage. If an ignore pattern excludes a source file, the mount will not be able to access that file.

### 6.1. Are Dockerfile and .dockerignore Included in the Image?

The Dockerfile and `.dockerignore` file are used by the builder for the build process. However, Docker does not allow using `COPY` or `ADD` to pull these control files themselves from the context into the image in the normal way. They may still be received by the builder to perform the build; that does not mean they automatically appear in the image's filesystem.

If you need to record build information, intentionally generate metadata or an artifact, such as labels, provenance, or a version file containing no sensitive data.

### 6.2. .dockerignore Does Not Replace Secret Mounts

Excluding `.env` files or private keys from the context is a useful precaution. However, when a build needs access to a private package registry, Git server, or authenticated service, do not place secrets in the context and `COPY` or pass them via `ARG`.

With BuildKit, use a secret mount:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=secret,id=pip_conf,target=/etc/pip.conf pip install -r requirements.txt
~~~

Pass the secret during the build:

~~~bash
docker build --secret id=pip_conf,src=./pip.conf -t example/private-app:1.0 .
~~~

The secret is provided temporarily to the `RUN` step rather than baked into a layer. Even so, the build command can still leak the secret if it prints the contents to logs or copies it into the committed filesystem. Control both how the secret is used and access to the builder and logs.

## 7. .dockerignore and .gitignore Are Different

`.gitignore` controls which files Git leaves untracked in the working tree. `.dockerignore` controls which data is excluded from the build context. The two files have similar purposes but do not share the same format and do not automatically inherit each other's rules.

Key differences to remember:

- Docker has its own pattern normalization rules and supports `**` per the Docker ignore specification.
- Docker supports exceptions via `!` and applies the last rule matching a path.
- `.gitignore` has its own rules for patterns, directories, and evaluation order.
- A file ignored by Git can still be sent to the Docker context if `.dockerignore` does not exclude it.
- A file tracked by Git can still be excluded from the Docker context via `.dockerignore`.

Do not copy `.gitignore` verbatim into `.dockerignore` without reviewing it. Inspect which files the Dockerfile needs and build a separate ignore list.

## 8. Measuring and Verifying .dockerignore Effectiveness

A good ignore file must be verified with an actual build. You can enable clearer progress logs:

~~~bash
docker buildx build --progress=plain -t example/orders:dev .
~~~

In the BuildKit log, observe the build context transfer step. The reported size can show whether the context shrank after adding `.dockerignore`. Log details and display depend on the builder and tool version.

You can compare two builds:

1. Build before adding `.dockerignore` and note the context size transferred.
2. Add patterns identified as unnecessary.
3. Rebuild with the same Dockerfile, context, and builder.
4. Compare transferred data, build time, and cache steps.
5. Confirm `COPY`, `ADD`, and `RUN` mount steps still receive all necessary inputs.

Do not use `du -sh .` alone to claim the size of the context Docker sends. `du` measures the directory on the filesystem and does not apply `.dockerignore` rules. It is useful for observing overall directory size, but does not replace metrics from build logs.

### 8.1. Checking When COPY Fails

If the build reports a missing file at a `COPY` step:

- Check the context argument at the end of the build command.
- Check that the `COPY` source path is relative to the context root.
- Check patterns in `.dockerignore` and the order of exceptions.
- Check whether a per-Dockerfile ignore file is being used.
- Check filename capitalization on case-sensitive systems.
- Confirm the file actually exists in the context at build time.

Do not delete the entire `.dockerignore` as a first resort. Identify the exact pattern excluding the file and make the smallest exception needed.

## 9. Impact on Cache and Build Performance

A small context reduces the data that must be prepared and transferred, especially when using a remote builder or a CI runner on another machine. It also reduces noise in the build process and clarifies the set of inputs available to the Dockerfile.

For example, if the Dockerfile uses:

~~~dockerfile
COPY . .
RUN npm ci --omit=dev
~~~

then every non-ignored file can be brought into the stage's filesystem. When logs, coverage, IDE folders, or local dependencies change, they can alter the `COPY` input and force subsequent steps to rerun. Excluding unrelated files with `.dockerignore` keeps `COPY` inputs more stable.

However, not every change to any file in the context always invalidates the entire cache. The builder can compute cache based on the files a step uses and the properties of that step. Exact effectiveness depends on the builder, Dockerfile instructions, and scope of referenced files. `.dockerignore` helps reduce inputs and keeps unnecessary files out of the build.

### 9.1. Reducing Data Transferred to a Remote Builder

When building on a remote machine or build service, the context must be transferred to the builder environment according to the tool's mechanism. A large `node_modules` directory, `.git` directory, or old artifacts can increase transferred data and preparation time.

Excluding those paths helps:

- Reduce the amount of data sent over the network.
- Reduce the time the builder spends preparing inputs.
- Limit personal data or local files exposed to the build system.
- Reduce the chance of an out-of-scope file being copied into the image by mistake.

### 9.2. Do Not Exclude Files Just to Shrink Context If the Build Needs Them

An overly broad ignore pattern can make builds non-reproducible or produce an image missing files. For example, excluding the entire `config` directory might leave the application without schemas, templates, or required resources. Excluding lockfiles can lead to unstable dependency installation. Excluding an artifact directory when the Dockerfile copies artifacts from it will break the build.

Treat the Dockerfile and `.dockerignore` as two halves of the same build contract. When changing one side, verify that the inputs on the other side still align.

## 10. Workflow for Creating and Maintaining .dockerignore

You can apply the following workflow for each service:

1. Identify the build context and Dockerfile in use; specify the context path clearly at the end of the build command.
2. List the files the Dockerfile actually needs: source, manifests, lockfiles, build configuration, and artifacts.
3. Identify data not needed for the build such as `.git`, locally installed dependencies, old outputs, coverage, logs, IDE caches, and temporary files.
4. Identify sensitive data such as `.env`, private keys, credentials, and backup files; exclude them from the context.
5. Write patterns in `.dockerignore` at the context root; use ordered exceptions when certain files must be kept.
6. If there are multiple Dockerfiles, consider per-Dockerfile ignore files and verify they still exclude disallowed data.
7. Build with detailed logs, check context size, and confirm all `COPY`, `ADD`, and `RUN` mount steps succeed.
8. Test building from a clean environment or CI to catch accidental reliance on files present only on a developer machine.
9. Update `.dockerignore` whenever source structure, the Dockerfile, or the build process changes.

Example baseline ignore file for an application service:

~~~text
# Version control
.git
**/.git

# Local dependencies and generated output
node_modules
**/node_modules
dist
build
coverage
target

# Local tooling and temporary files
.idea
.vscode
*.swp
*.tmp
*.log

# Local configuration and secrets
.env
.env.*
!.env.example
*.pem
*.key
credentials/
~~~

This is only a starting point. If the Dockerfile needs a directory or file currently excluded, adjust the pattern or redesign the build context to supply the right inputs. Do not keep the sample list as-is without checking it against the project.

## 11. Common Misconceptions

**".dockerignore is the same as .gitignore."** The two files have separate purposes and pattern rules. Docker does not automatically apply `.gitignore` contents.

**"The build context is the directory containing the Dockerfile."** The context is defined by the last argument of the build command. The Dockerfile can be specified elsewhere using `-f`.

**"Files not copied into the image do not need to be ignored."** Files can still be sent to the builder, increasing the context or expanding the data exposed to the build.

**"Adding .dockerignore only makes the image smaller."** It primarily limits the context; the image only becomes smaller if the excluded files were previously being copied into the image or affecting build outputs.

**"You can exclude the entire build directory."** If the Dockerfile needs artifacts inside that directory, `COPY` will fail. Determine where artifacts are created and keep the proper inputs.

**"A ! pattern always brings child files back."** Exceptions depend on order and parent directories. When needed, re-include the parent directory before re-including the child file.

**".dockerignore is a complete secret protection mechanism."** It reduces the risk of sending files by mistake, but secrets needed for the build should be provided via secret mounts and controlled in build commands, logs, and artifacts.

## 12. Checklist Before Putting a Dockerfile into CI

- The context at the end of the build command points to the right directory and has the smallest appropriate scope.
- `.dockerignore` sits at the context root and is managed alongside source code.
- Large unnecessary directories such as `.git`, `node_modules`, old outputs, coverage, and local caches have been reviewed.
- Environment files, credentials, private keys, backups, and personal data are not in the context.
- Lockfiles, dependency manifests, source code, build configs, and required artifacts remain included.
- Broad patterns and `!` exceptions have been verified in order.
- Per-Dockerfile ignore files, if present, do not omit necessary protection rules.
- Test builds succeed from a clean environment and on CI builders.
- Build logs show a reasonable context transfer size.
- Secrets needed for the build are provided through an appropriate mechanism, never placed in the context or layers.

`.dockerignore` is part of build design, not just a junk-file list. By defining the right build context, excluding unnecessary data, and checking exceptions, development teams reduce data transfer, improve cache stability, and limit the risk of leaking local files or secrets into the build pipeline. Maintaining this file alongside the Dockerfile makes image creation easier to understand, more reproducible, and safer.
