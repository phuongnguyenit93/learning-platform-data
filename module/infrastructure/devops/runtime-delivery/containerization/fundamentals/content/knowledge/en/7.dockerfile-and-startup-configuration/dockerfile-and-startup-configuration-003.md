# Setting the Working Directory with WORKDIR

In the **Writing Dockerfiles and Startup Configuration** chapter, this lesson covers using `WORKDIR` to set the working directory inside an image and container. The working directory affects how Docker interprets relative paths, where build commands execute, and the default directory when the application starts.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while distinguishing containers from virtual machines. During image building and container execution, setting an explicit `WORKDIR` makes the filesystem layout clear, keeps Dockerfiles reproducible, and ensures applications start from the intended location.

## 1. What is WORKDIR?

`WORKDIR` is a Dockerfile instruction used to set the working directory for subsequent instructions and configure the container's default working directory. Docker creates the directory if it does not already exist.

Syntax:

```dockerfile
WORKDIR /path/to/workdir
```

Example:

```dockerfile
FROM node:22-alpine
WORKDIR /usr/src/app
COPY package*.json ./
RUN npm ci
COPY . .
CMD ["node", "server.js"]
```

After `WORKDIR /usr/src/app`, relative destination paths in `COPY` and subsequent `RUN` commands are resolved from `/usr/src/app`. When the container starts, the default process also begins with `/usr/src/app` as its working directory, unless overridden at runtime.

`WORKDIR` does not move source code from the host machine into the image. It only sets the directory inside the image's filesystem. Copying files into the image is still handled by `COPY` or `ADD`.

## 2. Which instructions does WORKDIR affect?

WORKDIR applies to Dockerfile instructions that appear after it, specifically:

| Instruction | Effect of WORKDIR |
|---|---|
| `RUN` | Command executes with the current directory set to WORKDIR |
| `CMD` | Default process at container startup uses WORKDIR as its working directory |
| `ENTRYPOINT` | Default entrypoint process uses WORKDIR as its working directory |
| `COPY` | Relative destination paths are resolved from WORKDIR |
| `ADD` | Relative destination paths are resolved from WORKDIR |

WORKDIR does not change how Docker locates source paths in `COPY` or `ADD`. Relative source paths in these instructions are resolved from the build context, not from WORKDIR. This distinction between source and destination is essential when a project contains multiple directories.

Example:

```dockerfile
FROM alpine:3.20
WORKDIR /opt/service
COPY config/app.yml ./config/app.yml
COPY scripts/ ./scripts/
RUN pwd && ls -la
```

In this example:

- `config/app.yml` and `scripts/` are source paths inside the build context.
- `./config/app.yml` and `./scripts/` are destination paths inside the image, resolved from `/opt/service`.
- `RUN pwd` prints `/opt/service`.

## 3. Absolute and relative paths

### 3.1. Absolute paths

A path starting with `/` is an absolute path in the container filesystem. It specifies an exact location and does not depend on any previous WORKDIR.

```dockerfile
WORKDIR /app
WORKDIR /var/log/service
```

After the second instruction, the working directory is `/var/log/service`. Docker does not append this path to `/app` because it is an absolute path.

Absolute paths are generally easier to read and less error-prone when a Dockerfile has multiple stages or multiple `WORKDIR` instructions.

### 3.2. Relative paths

A path not starting with `/` is resolved relative to the current WORKDIR. If no WORKDIR has been set previously, the base image's initial working directory is used; if the base image did not declare a working directory, it defaults to `/`.

```dockerfile
FROM alpine:3.20
WORKDIR /opt
WORKDIR service
WORKDIR logs
```

The final working directory is `/opt/service/logs`. Each relative path is appended to the current working directory.

When using a third-party base image, that image may already define a WORKDIR. Consequently, `WORKDIR app` could be appended to the base image's default directory instead of becoming `/app`. If you want an exact location, use an absolute path.

### 3.3. Changing WORKDIR multiple times

A Dockerfile can contain multiple WORKDIR instructions. Each instruction updates the working directory for subsequent instructions:

```dockerfile
WORKDIR /workspace
RUN mkdir -p build logs

WORKDIR /workspace/build
RUN pwd

WORKDIR /workspace
RUN pwd
```

The first `pwd` prints `/workspace/build`; the second prints `/workspace`. Changing WORKDIR does not delete the previous directory or move files between directories.

## 4. WORKDIR and environment variables

You can use environment variables previously declared in the Dockerfile to construct the working path:

```dockerfile
FROM node:22-alpine
ENV APP_HOME=/opt/catalog-service
WORKDIR ${APP_HOME}
COPY package*.json ./
RUN npm ci
COPY . .
CMD ["node", "server.js"]
```

Docker expands environment variables inside the WORKDIR instruction if the variable was set earlier with `ENV` or provided in a valid Dockerfile scope. Instruction order matters: the variable must be declared before the WORKDIR that uses it.

If you change `ENV APP_HOME` after WORKDIR, the already-configured working directory does not automatically move to the new value. To switch directories, declare another WORKDIR:

```dockerfile
ENV APP_HOME=/opt/catalog-service
WORKDIR ${APP_HOME}

ENV APP_LOG_DIR=/var/log/catalog-service
WORKDIR ${APP_LOG_DIR}
```

When using variables to construct paths, choose meaningful variable names and ensure values are not unexpectedly empty. For readable Dockerfiles, direct absolute paths are also a solid choice.

## 5. WORKDIR and RUN

### 5.1. RUN uses the current working directory

Each `RUN` command executes in the working directory active at that point:

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN python -m compileall .
```

The `pip` and `python` commands run with `/app` as their working directory. The paths `requirements.txt` and `.` are also interpreted relative to this directory inside the RUN shell.

### 5.2. RUN cd does not replace WORKDIR

You can use `cd` inside a single RUN command:

```dockerfile
RUN cd /app && python -m compileall .
```

However, `cd` only changes the directory of the shell executing that specific RUN command. Once the command finishes, the shell's current directory is not persisted for subsequent RUN instructions. If later instructions need the same directory, declare WORKDIR:

```dockerfile
WORKDIR /app
RUN python -m compileall .
RUN python manage.py collectstatic --noinput
```

WORKDIR expresses the image's working directory configuration clearly instead of repeating `cd` across commands.

### 5.3. WORKDIR and build cache

WORKDIR is part of the image configuration. Changing WORKDIR can alter image metadata and how subsequent instructions execute. If a RUN command relies on relative paths, changing WORKDIR can change command output and affect build cache for later steps.

Declare a stable WORKDIR before dependency installation steps, then organize `COPY` to leverage caching. Example:

```dockerfile
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY src/ ./src/
COPY public/ ./public/
CMD ["node", "src/server.js"]
```

When only source code changes while dependency manifests remain unchanged, Docker can reuse the cached dependency installation layer. WORKDIR keeps the paths in the example consistent.

## 6. WORKDIR and COPY/ADD

For `COPY` and `ADD`, clearly distinguish source paths from destination paths.

```dockerfile
FROM alpine:3.20
WORKDIR /srv/app
COPY . .
COPY config/ ./config/
COPY README.md /tmp/README.md
```

Meaning:

- `COPY . .`: copies the build context contents into `/srv/app`.
- `COPY config/ ./config/`: source `config/` comes from the build context; destination is `/srv/app/config/`.
- `COPY README.md /tmp/README.md`: absolute destination `/tmp/README.md`, independent of WORKDIR.

In multi-stage builds, the source of `COPY --from` is resolved inside the filesystem of the source stage or image. Relative destinations are still resolved from the current stage's WORKDIR:

```dockerfile
FROM node:22-alpine AS build
WORKDIR /workspace
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:alpine
WORKDIR /usr/share/nginx/html
COPY --from=build /workspace/dist/ ./
```

The final stage uses WORKDIR `/usr/share/nginx/html`; `./` in the destination resolves from that directory. Each stage has its own configuration and filesystem based on the image it inherits from. Explicitly declare WORKDIR in each stage so readers know exactly where destination paths and commands operate.

## 7. WORKDIR and CMD/ENTRYPOINT

WORKDIR sets the default directory for the process launched by `CMD` or `ENTRYPOINT`. This is especially useful when an application relies on relative paths.

Example:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/app.jar ./app.jar
ENTRYPOINT ["java", "-jar", "app.jar"]
```

When the container runs, Java launches with `/app` as its working directory. The filename `app.jar` in the command is relative to this directory.

If an absolute path is used in ENTRYPOINT, the executable file path is explicit, yet WORKDIR still governs the process's current working directory. The application may use its working directory to read relative config files, write temporary files, or create logs.

Example with Node.js:

```dockerfile
FROM node:22-alpine
WORKDIR /usr/src/app
COPY package*.json ./
RUN npm ci --omit=dev
COPY src/ ./src/
CMD ["node", "src/server.js"]
```

Node.js runs from `/usr/src/app`; relative paths inside application code can be resolved from this directory. If the application changes its working directory itself at runtime, subsequent behavior depends on application logic.

## 8. Overriding the working directory when running a container

WORKDIR in an image sets the default value. Operators can override the working directory for a specific container using `docker run --workdir` or `-w`:

```bash
docker run --rm -w /tmp alpine:3.20 pwd
```

The output is `/tmp`, even if the image declares a different WORKDIR. If the directory specified by `docker run -w` does not exist, Docker creates it in the container's filesystem.

The `--workdir` option is also available on `docker exec` to set the working directory for an additional spawned process:

```bash
docker exec --workdir /app web-api pwd
```

The path passed to `docker exec --workdir` must exist inside the container so the process can change into it. A runtime override applies only to the process launched in that invocation; it does not modify the default WORKDIR stored in the image or alter the working directory of the already-running main process.

Docker Compose also provides the `working_dir` attribute in service definitions to override the working directory when creating containers:

```yaml
services:
  api:
    image: example/api:1.0
    working_dir: /app
    command: ["node", "server.js"]
```

If `working_dir` is omitted, the container uses the image's default working directory.

## 9. Ownership and users when using WORKDIR

WORKDIR creates the directory if the path does not exist. In many Dockerfiles, early build instructions run as `root`, so the directory may be created with root ownership. If the application later runs as an unprivileged user, ensure that user has read, write, or execute permissions where needed.

Example setting explicit ownership:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --chown=10001:10001 target/app.jar ./app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

In this example, `COPY --chown` sets the owner/group of the copied file. If the application needs to write to `/app`, ensure the directory itself also has appropriate write permissions, for example by creating the directory and setting ownership before switching USER:

```dockerfile
FROM eclipse-temurin:21-jre
RUN mkdir -p /app && chown 10001:10001 /app
WORKDIR /app
COPY --chown=10001:10001 target/app.jar ./app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "app.jar"]
```

In practice, applications typically only need write permission on specific data or temporary directories rather than the entire directory containing application code. Grant least privilege according to actual needs.

## 10. Complete Dockerfile example

Multi-stage build example for a Java application:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml ./
RUN mvn -B dependency:go-offline
COPY src/ ./src/
RUN mvn -B -DskipTests package

FROM eclipse-temurin:21-jre
RUN mkdir -p /app && chown 10001:10001 /app
WORKDIR /app
COPY --from=build --chown=10001:10001 /workspace/target/app.jar ./app.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

In the `build` stage, WORKDIR is `/workspace`, where Maven reads `pom.xml`, source code, and builds the artifact. The runtime stage has WORKDIR `/app`, where the JAR file is copied and the application runs. Both stages use separate working directories suited to their respective tasks.

Build and test run:

```bash
docker build -t sample-java-api:1.0 .
docker run --rm --name sample-java-api -p 8080:8080 sample-java-api:1.0
```

You can inspect the working directory configured in the image:

```bash
docker image inspect sample-java-api:1.0 \
  --format 'WorkingDir={{.Config.WorkingDir}}'
```

And check the working directory of a process inside the running container:

```bash
docker exec sample-java-api pwd
```

The `docker exec` command requires the `sample-java-api` container to be running. Run it in another terminal while `docker run` keeps the container active.

## 11. Common errors and troubleshooting

| Symptom | Possible cause | How to check or resolve |
|---|---|---|
| Files are copied into the wrong directory | Confusing build context source path with WORKDIR-relative destination path | Check each source/destination; use absolute destination paths when clarity is needed |
| RUN command reports file not found | Command runs in a different WORKDIR than expected | Add `RUN pwd && ls -la` to observe the actual location |
| `WORKDIR app` creates an unexpected directory | Base image already had a different WORKDIR | Check the base image's WORKDIR or use an absolute path |
| Application cannot read relative config files | Process starts with a different working directory than expected | Check `.Config.WorkingDir`, startup command, and runtime `-w`/`working_dir` overrides |
| Process cannot write files | Directory is owned by root or the runtime user lacks write permissions | Check `id`, `ls -ld`, `COPY --chown`, and directory permissions |
| `docker exec -w` fails | Specified directory does not exist or user lacks access permissions | Check the path and permissions before executing |
| `cd` command does not affect subsequent RUN | `cd` only changes the shell within one RUN | Declare WORKDIR before commands that share the same directory |
| Multi-stage COPY places files in the wrong place | Confusing source path in the source stage with destination in the current stage | Check `--from`, absolute source path in the source stage, and WORKDIR of the target stage |

For diagnosis, you can run:

```bash
docker image inspect my-image:latest --format '{{.Config.WorkingDir}}'
docker exec my-container pwd
docker exec my-container ls -la
```

`docker image inspect` inspects configuration saved inside the image. `docker exec` observes the working directory and filesystem of a new process inside a running container; if the container lacks `pwd` or `ls`, use available tools or check from within the application.

## 12. Principles for using WORKDIR

- Declare WORKDIR explicitly, usually with absolute paths such as `/app`, `/srv/service`, or `/workspace`.
- Place WORKDIR before `COPY`, `RUN`, `CMD`, and `ENTRYPOINT` instructions that rely on that directory.
- Remember that `COPY` sources come from the build context, while relative destinations resolve from WORKDIR.
- Use relative paths when intending to leverage the configured working directory; use absolute paths when a fixed location is required.
- Declare WORKDIR separately in each build stage so the Dockerfile is easy to read and maintain.
- Verify ownership and access permissions when the application runs as a non-root user.
- Use `docker run -w`, `docker exec -w`, or Compose `working_dir` when needing to override the default for a specific run.
- Do not rely on `RUN cd` to configure the working directory for subsequent Dockerfile instructions.

## 13. Conclusion

`WORKDIR` sets the working directory inside an image and serves as the basis for Docker to resolve relative paths in subsequent instructions. It affects `RUN`, relative destination paths of `COPY`/`ADD`, and the default directory of processes launched by `CMD` or `ENTRYPOINT`. Absolute paths specify an explicit location; relative paths are appended to the current WORKDIR.

Declaring WORKDIR explicitly in a Dockerfile helps organize the filesystem, reduces path errors, leverages build caching, and ensures the application runs from the expected location. When a change is needed for a specific container, it can be overridden with `docker run -w`, `docker exec -w`, or Compose's `working_dir` without altering the default stored in the image.
