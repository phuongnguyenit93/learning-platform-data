# Building and Tagging the Output Image

In the **Image Build, Cache Optimization, and Multi-Stage Build Organization** chapter, this lesson guides you through turning a Dockerfile and build context into a container image, tagging the output image, inspecting the image after building, and preparing the image for distribution. This is the step that bridges application source code and a runnable artifact on a container runtime.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; distinguish containers from virtual machines; and practice building, distributing, and running images as well as managing networking, storage, resources, security, and the deployment lifecycle. A clear build process helps produce reproducible, traceable images deployed at the right version.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish between a Dockerfile, build context, builder, and output image.
- Run `docker build` or `docker buildx build` with appropriate options.
- Assign one or more tags to an image and understand what a tag means.
- Organize repository names, version tags, and commit tags consistently.
- Select a target in a multi-stage Dockerfile and specify the output platform.
- Inspect image ID, tags, labels, architecture, and digest.
- Push an image to a registry and verify the published artifact.
- Distinguish build cache from image tags and know when to refresh the base image.

## 1. From Dockerfile to Output Image

The build process takes a set of inputs and produces an image. The key components are:

- **Dockerfile or Containerfile:** describes the build steps, filesystem, metadata, default user, entrypoint, and command.
- **Build context:** the set of files sent to the builder to perform the build. The context is usually the directory specified at the end of the build command.
- **Builder:** the component that executes build steps, handles caching, and creates image layers. Modern Docker uses BuildKit in most installations.
- **Build target:** the selected stage in a multi-stage Dockerfile. The final target is usually the published runtime image.
- **Image output:** the artifact containing the manifest, configuration, and filesystem layers; it can be stored in the local image store or pushed to a registry.

General flow:

~~~mermaid
flowchart TD
    A[Source code and Dockerfile] --> B[Build context]
    B --> C[Builder / BuildKit]
    C --> D[Resolve base images]
    D --> E[Execute build stages and cache]
    E --> F[Image output]
    F --> G[Tag and inspect]
    G --> H[Local image store]
    G --> I[Push to registry]
~~~

Building is not just running a command to generate a file. The builder must read the context, resolve base images, execute instructions, reuse or create layers, and export the image according to the selected output.

## 2. Preparing the Dockerfile and Build Context

Before building, you need to identify the Dockerfile and context. Example project structure:

~~~text
orders-api/
├── Dockerfile
├── .dockerignore
├── pom.xml
├── src/
│   └── main/
└── README.md
~~~

If you are inside the `orders-api` directory, you can build with:

~~~bash
docker build -t orders-api:1.0.0 .
~~~

The dot at the end of the command specifies the current directory as the build context. The builder can only access files belonging to the context according to the builder's mechanism and separately declared sources. A Dockerfile located in the context can be specified with the `-f` option:

~~~bash
docker build -f docker/Dockerfile -t orders-api:1.0.0 .
~~~

In this example, the Dockerfile is at `docker/Dockerfile`, but the context is still the current directory. `COPY` and `ADD` paths are resolved relative to the build context, not relative to the directory containing the Dockerfile. This is a common point of confusion when the Dockerfile is placed in a subdirectory.

### Using .dockerignore

The `.dockerignore` file excludes files that do not need to be sent into the build context, for example:

~~~text
.git
.idea
.vscode
target
build
node_modules
*.log
.env
secrets/
~~~

Do not include credentials, environment files containing secrets, old build directories, or unnecessary data in the context. A small context reduces data transfer time, prevents cache invalidation caused by unrelated files, and limits the risk of accidentally including sensitive data in the image.

`.dockerignore` rules must be reviewed together with the Dockerfile. If a directory needed by `COPY` is excluded, the build step will fail or produce an image missing content. Avoid overly broad exclusion rules without verifying the files that are actually required.

## 3. Building Images with docker build

Basic syntax:

~~~bash
docker build [OPTIONS] PATH | URL | -
~~~

Example:

~~~bash
docker build -t orders-api:1.0.0 .
~~~

The `-t` or `--tag` option assigns a name and tag to the output image. The reference syntax usually has the form:

~~~text
[REGISTRY_HOST[:PORT]/]NAMESPACE/REPOSITORY[:TAG]
~~~

Example:

~~~bash
docker build -t registry.example.com/platform/orders-api:1.0.0 .
~~~

If no tag is specified, Docker typically uses the default `latest` tag for the image reference. Do not rely on `latest` to identify the exact deployed version because this tag can be updated to point to a different image.

Common build options:

| Option | Purpose |
|---|---|
| -t, --tag | Set the name and tag for the output image |
| -f, --file | Select the Dockerfile or Containerfile |
| --target | Select a specific stage in a multi-stage Dockerfile |
| --platform | Select the target operating system and architecture |
| --build-arg | Pass a value to an `ARG` in the Dockerfile |
| --pull | Request checking/pulling a newer base image according to pull policy |
| --no-cache | Do not use cache for build steps |
| --progress | Choose how build progress is displayed |
| --secret | Provide a secret to a build step via BuildKit's mechanism |
| --label | Attach metadata labels to the image, depending on builder and usage |

Example build with a custom Dockerfile, tag, and build argument:

~~~bash
docker build \
  -f docker/Dockerfile \
  --build-arg APP_VERSION=1.4.2 \
  --tag orders-api:1.4.2 \
  .
~~~

Build arguments are declared in the Dockerfile using `ARG`. Do not use `ARG` or `ENV` to embed passwords, tokens, or private keys into the image. Build argument values can appear in metadata or build history depending on how they are used; secrets should be passed via the BuildKit secret mechanism.

## 4. Docker build and Docker Buildx

In modern Docker, `docker build` typically uses BuildKit through Buildx. Buildx provides additional capabilities such as selecting builders, multi-platform builds, advanced cache management, and exporting images in multiple output types.

Check Buildx and builders:

~~~bash
docker buildx version
docker buildx ls
docker buildx inspect
~~~

Build an image using Buildx:

~~~bash
docker buildx build \
  --tag orders-api:1.4.2 \
  .
~~~

How the image is stored or exported depends on the builder driver and output configuration. To explicitly specify the output, you can use:

- **--load:** loads the image into Docker's local image store. Usually suitable for single-platform builds to run or test immediately on the machine.
- **--push:** pushes the image directly to a registry.
- **--output:** specifies the exact output type and destination, such as an image archive or registry.

Example building a single platform and loading into the local image store:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --tag orders-api:1.4.2 \
  --load \
  .
~~~

Example building and pushing directly to a registry:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --tag registry.example.com/platform/orders-api:1.4.2 \
  --push \
  .
~~~

With builders using drivers that do not automatically load images into the local store, if an appropriate output is not specified, the image may only remain in the builder's cache. Therefore, explicitly choose `--load` or `--push` when you need a usable image for the next step.

## 5. Building from a Multi-Stage Dockerfile and Selecting a Target

A multi-stage Dockerfile splits the process into multiple stages. One stage may contain the compiler, package manager, and build tools; the final runtime stage keeps only the executable and required dependencies.

Example Dockerfile for a Java application producing a JAR:

~~~dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace

COPY pom.xml .
RUN mvn -B -DskipTests dependency:go-offline

COPY src ./src
RUN mvn -B -DskipTests package

FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app

COPY --from=build /workspace/target/*.jar /app/app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Build the `runtime` target:

~~~bash
docker build \
  --target runtime \
  --tag orders-api:1.4.2 \
  .
~~~

If you need to inspect the `build` stage separately, you can select the `build` target:

~~~bash
docker build \
  --target build \
  --tag orders-api:build-debug \
  .
~~~

The `build-debug` tag should only be used for inspection purposes if the stage contains compilers, source code, or tools not needed at runtime. Released images should normally target the `runtime` stage to reduce size and attack surface.

When selecting a target, ensure the chosen stage has sufficient content and metadata to run independently. The `build` and `runtime` stages may have different entrypoints, users, or filesystems.

## 6. Assigning Multiple Tags in a Single Build

One output image can be assigned multiple tags. For example, to publish both a version tag and a commit tag:

~~~bash
docker build \
  --tag registry.example.com/platform/orders-api:1.4.2 \
  --tag registry.example.com/platform/orders-api:git-a1b2c3d \
  .
~~~

Both tags are assigned to the output image of the same build. This provides both a human-readable version name and a label traceable to the source commit.

You can tag an image that already exists locally without rebuilding:

~~~bash
docker image tag orders-api:build \
  registry.example.com/platform/orders-api:1.4.2
~~~

The `docker image tag` command creates another tag reference to an existing image in the local image store; it does not rebuild the image and does not create an independent copy of the layers. You can inspect the image ID to confirm:

~~~bash
docker image inspect \
  --format '{{.Id}} {{json .RepoTags}}' \
  registry.example.com/platform/orders-api:1.4.2
~~~

Adding another tag does not change the filesystem content or image configuration. If you need to change the content, you must build a new image.

## 7. Naming and Tagging Conventions for Output Images

A good tagging convention should be readable, traceable, and aligned with the release process. Common formats include:

| Tag | Purpose |
|---|---|
| 1.4.2 | Release version following semantic versioning |
| 1.4 | Compatible version-branch label if the workflow allows updating tags |
| git-a1b2c3d | Links the image to a specific commit |
| build-20261201.3 | Identifies a single build run in the pipeline |
| staging | Deployment tag for the staging environment, usually mutable |
| latest | Default tag or convenience label; should not be used as an immutable identifier |

Example convention:

~~~text
registry.example.com/platform/orders-api:1.4.2
registry.example.com/platform/orders-api:git-a1b2c3d
registry.example.com/platform/orders-api:build-20261201.3
~~~

Key principles:

1. Use a consistent repository path structured by organization, team, and application.
2. Use a version tag for an identified release.
3. Use a commit tag to trace the source code that produced the image.
4. Avoid reusing already published release tags if the workflow requires immutability.
5. Do not treat environment tags such as `staging` or `production` as permanent content identifiers; they are normally updated when deploying new versions.
6. Record the digest after pushing to pinpoint the exact image content that was released.

A tag is a mutable reference label. A tag such as `1.4.2` does not by itself guarantee that the registry will prevent updating that tag. Tag immutability policies must be configured in the registry or release process.

## 8. How Do Tags and Digests Differ?

A tag is a human-readable name pointing to an image or manifest. A digest is a content-based identifier, typically in `sha256` format, calculated from the corresponding manifest or image content.

Example:

~~~text
registry.example.com/platform/orders-api:1.4.2
registry.example.com/platform/orders-api@sha256:abcdef...
~~~

A tag can be updated to point to new content. A digest identifies the exact content it represents; if the content changes, the digest changes as well.

In deployments requiring reproducibility, you should save the digest after pushing and deploy using the digest reference. This prevents pulling the same tag at two different times and receiving two different images.

You can inspect local image details:

~~~bash
docker image inspect orders-api:1.4.2
~~~

After pushing, you can inspect the manifest and digest on the registry using Buildx:

~~~bash
docker buildx imagetools inspect \
  registry.example.com/platform/orders-api:1.4.2
~~~

The digest of a multi-platform manifest list or image index may differ from the digest of the manifest for each individual platform. When recording a digest for deployment, verify whether you are using the index digest or the digest of a specific platform manifest.

## 9. Attaching Labels for Image Traceability

In addition to tags, images can carry labels to store metadata such as source repository, version, revision, or build timestamp. A Dockerfile can declare:

~~~dockerfile
LABEL org.opencontainers.image.title="orders-api"
LABEL org.opencontainers.image.version="1.4.2"
LABEL org.opencontainers.image.source="https://example.com/platform/orders-api"
LABEL org.opencontainers.image.revision="a1b2c3d"
~~~

The `org.opencontainers.image.*` keys are a common metadata group in the OCI ecosystem. They help registry tools, scanners, and artifact management systems display provenance information.

You can pass labels in the build command:

~~~bash
docker build \
  --label org.opencontainers.image.version=1.4.2 \
  --label org.opencontainers.image.revision=a1b2c3d \
  --tag orders-api:1.4.2 \
  .
~~~

If a label is already declared in the Dockerfile, the value passed from the CLI can override the corresponding label in the image configuration. Choose a consistent source of metadata so that the version or revision in tags and labels do not mismatch.

Inspect labels:

~~~bash
docker image inspect \
  --format '{{json .Config.Labels}}' \
  orders-api:1.4.2
~~~

## 10. Managing Cache and Refreshing the Base Image

BuildKit reuses the results of instructions when the relevant inputs have not changed. Caching reduces build time, but you must understand when cache can prevent an image from picking up desired changes.

Common options:

~~~bash
# Normal build, using appropriate cache
docker build -t orders-api:1.4.2 .

# Do not use cache for build steps
docker build --no-cache -t orders-api:1.4.2 .

# Request checking/pulling a newer base image
docker build --pull -t orders-api:1.4.2 .

# Combine pulling base image and disabling cache
docker build --pull --no-cache -t orders-api:1.4.2 .
~~~

`--no-cache` is not synonymous with `--pull`. The first tells the builder to re-execute steps instead of using the build cache; the second tells it to check or re-pull the base image according to pull policy. If you want to rebuild from scratch with a fresh base image, you may need both.

Cache is not an image tag. A cached build can still create a new tag; assigning a different tag does not automatically force the builder to rerun all instructions. Conversely, `--no-cache` does not automatically assign a new version tag if the command does not specify an appropriate tag.

To take advantage of caching, you should usually order the Dockerfile so that infrequently changing dependencies are handled first, while frequently changing source code is copied in later steps. When a build changes a layer, subsequent dependent steps may need to run again.

## 11. Multi-Platform Builds and Tagging an Image Index

An application may need images that run on multiple architectures, such as `linux/amd64` and `linux/arm64`. Buildx can build images for multiple platforms in a single build:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/platform/orders-api:1.4.2 \
  --push \
  .
~~~

When pushed successfully, the registry can store a manifest list or OCI image index pointing to the appropriate manifest for each platform. A client pulling the image with the same tag selects the manifest matching its runtime architecture.

With multi-platform builds, registry output is usually the convenient way to publish an image index. `--load` is commonly used for a single platform into the local image store; the ability to load multi-platform images depends on the builder and image store. If you only need to test on the current machine, you can build specifically for the host platform and use `--load`.

Inspect the image index:

~~~bash
docker buildx imagetools inspect \
  registry.example.com/platform/orders-api:1.4.2
~~~

The output helps identify which platforms have been published. Do not rely solely on the tag to conclude an image supports every architecture; inspect the manifest and test on the target environment.

## 12. Pushing Images to a Registry

Before pushing, the target repository must exist or the registry must allow automatic repository creation by policy. Log in:

~~~bash
docker login registry.example.com
~~~

Do not pass passwords directly on the command line or store credentials in the Dockerfile. In CI, use the pipeline's secret store and an appropriate login method; `--password-stdin` can be used to avoid passing passwords in command arguments.

Build with a registry tag:

~~~bash
docker build \
  --tag registry.example.com/platform/orders-api:1.4.2 \
  .
~~~

Push the tag:

~~~bash
docker push registry.example.com/platform/orders-api:1.4.2
~~~

If there are multiple tags, push each tag individually or use Buildx to push once with the tags declared during the build:

~~~bash
docker buildx build \
  --tag registry.example.com/platform/orders-api:1.4.2 \
  --tag registry.example.com/platform/orders-api:git-a1b2c3d \
  --push \
  .
~~~

After pushing, verify that the registry received the image and its digest. Store the digest in release metadata or the deployment record so the exact running image can be traced.

## 13. Build and Tagging Workflow in CI/CD

An image build pipeline can follow this sequence:

1. Check out the exact source code commit.
2. Determine the version and commit SHA.
3. Log in to the registry using credentials managed as secrets.
4. Build from the right Dockerfile and build context.
5. Attach both a version tag and a commit tag.
6. Run image checks or smoke tests per process.
7. Push the image to the registry.
8. Retrieve the digest and store build metadata.
9. Use the digest or version tag per policy for deployment.

Illustrative Bash example:

~~~bash
IMAGE_REPO="registry.example.com/platform/orders-api"
APP_VERSION="1.4.2"
GIT_SHA="a1b2c3d"

docker buildx build \
  --tag "$IMAGE_REPO:$APP_VERSION" \
  --tag "$IMAGE_REPO:git-$GIT_SHA" \
  --push \
  .
~~~

This example assumes the pipeline has checked out the source, authenticated to the registry, and configured an appropriate builder. In a real pipeline, the version and commit SHA should be derived from the build's metadata rather than entered manually. If the build fails, the pipeline must stop before the deploy step; never let a release tag point to an unverified artifact.

Additional build information can be stored, such as repository, commit, builder version, platform, digest, and build timestamp. This data assists investigations when you need to know which source and configuration produced an image.

## 14. Verifying the Output Image Before Release

After building, verify that the image exists and has the right information:

~~~bash
docker image ls orders-api
docker image inspect orders-api:1.4.2
~~~

Check important fields:

~~~bash
docker image inspect \
  --format 'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}} ENTRYPOINT={{json .Config.Entrypoint}} CMD={{json .Config.Cmd}}' \
  orders-api:1.4.2
~~~

Questions to verify:

- Was the image built from the correct Dockerfile and context?
- Does the tag match the expected repository and version?
- Do the OS and architecture match the runtime environment?
- Are `ENTRYPOINT`, `CMD`, user, exposed ports, and labels correct?
- Does the image contain build files, secrets, or unnecessary tools?
- Can the image start and pass a smoke test?
- Was the digest recorded after pushing?

You can test-run a container from the new image:

~~~bash
docker run --rm orders-api:1.4.2 --version
~~~

The verification command must fit the application. Some images do not support a `--version` argument; in that case, use a health endpoint, a dedicated check command, or an appropriate smoke test.

## 15. Common Errors When Building and Tagging

### Build context does not contain the file needed by COPY

The cause may be specifying the wrong context path or `.dockerignore` excluding the file. Check the position of the dot at the end of the build command, the Dockerfile, and the ignore rules.

### Tag attached to the wrong image or wrong repository

Check option order, image name, registry host, and tag. Use `docker image inspect` to verify the image ID and `RepoTags` before pushing.

### Buildx finishes but the image does not appear in docker image ls

The builder may have kept the output only in cache or exported it elsewhere. Use `--load` to load a single-platform image into the local store, or `--push` to push directly to a registry.

### New tag but image content did not change

Tagging only creates or updates a reference. It does not rebuild the image. If the source or Dockerfile changed, you must run a new build and then tag the new output.

### Build uses an outdated base image

Caching and local base images can cause unexpected results. Consider `--pull` to check for a newer base image; use `--no-cache` if you need to re-run build steps without cache.

### Push is rejected

Check the registry host, repository path, push permissions, login status, TLS, and registry policies. The local tag must have a repository name matching the target registry.

### Image runs on the build machine but fails in the target environment

Check architecture, platform, native libraries, environment variables, filesystem permissions, networking, and dependencies. For multiple architectures, verify the manifest list and test on the target platform.

### The latest tag points to an unintended version

The tag may have been updated by another build or pipeline. Use version tags and digests in release records; configure registry policies to restrict overwriting release tags if needed.

## 16. Sample Workflow from Source to Tagged Image

Suppose a project has a Dockerfile at the root and needs to release an image for the `orders-api` application. You can execute:

~~~bash
# 1. Define build information
IMAGE_REPO="registry.example.com/platform/orders-api"
APP_VERSION="1.4.2"
GIT_SHA="a1b2c3d"

# 2. Build image and attach two tags
docker build \
  --pull \
  --tag "$IMAGE_REPO:$APP_VERSION" \
  --tag "$IMAGE_REPO:git-$GIT_SHA" \
  .

# 3. Verify local image
docker image inspect "$IMAGE_REPO:$APP_VERSION"

# 4. Run an appropriate smoke test for the application
docker run --rm "$IMAGE_REPO:$APP_VERSION" --version

# 5. Log in and push
docker login registry.example.com
docker push "$IMAGE_REPO:$APP_VERSION"
docker push "$IMAGE_REPO:git-$GIT_SHA"

# 6. Inspect manifest and digest on the registry
docker buildx imagetools inspect "$IMAGE_REPO:$APP_VERSION"
~~~

In a production pipeline, login should be performed using a provisioned secret rather than manual input. If using Buildx to build and push directly, you can replace the build/push steps with a single `buildx build` command with two tags and `--push`. Then record the digest and use it for deployment.

## 17. Common Misconceptions

### Dockerfile and image are the same thing

The Dockerfile is a description of the build process; the image is the artifact produced from the Dockerfile, build context, and related inputs.

### Build context is the directory containing the Dockerfile

The context is the path passed at the end of the build command. The Dockerfile can reside elsewhere via `-f`. `COPY` and `ADD` normally read data from the context.

### Assigning a new tag means building a new image

A tag is only a reference name to an image. To change content, you must rebuild from new inputs.

### A tag is an immutable identifier

Tags can be updated. The digest is the content identifier suited for recording the exact published artifact.

### --no-cache automatically pulls a new base image

`--no-cache` disables reusing the build cache. `--pull` requests checking or re-pulling the base image per policy. The two options solve two different problems.

### Buildx always puts the image into the local image store

The output depends on the builder driver and output options. Use `--load` when you want to load a single-platform image into the local store, or `--push` when you want to export to a registry.

### A successful push means the image has been tested

Pushing only confirms that the registry accepted the artifact. Metadata, digest, and smoke tests must be verified before release or deployment.

## Self-Check

1. Which part of the `docker build` command determines the build context? Must the Dockerfile be at the root of the context?
2. Write a command to build the `orders-api` image with tag `1.4.2` from the current directory.
3. How do you attach both a version tag and a commit tag in the same build?
4. How does `docker image tag` differ from `docker build`?
5. Why is the `latest` tag unsuitable as a unique identifier in a deployment workflow?
6. When should you use `--load` and when should you use `--push` in `docker buildx build`?
7. What two problems do `--pull` and `--no-cache` solve?
8. Why should you store the digest after pushing an image to a registry?
9. Which fields in `docker image inspect` should be checked before releasing an image?
10. Describe the workflow to build, tag, smoke-test, push, and record the digest for an application.

Once you can create an image from the right context, apply tags consistently, verify metadata, and distribute the artifact to a registry, you have completed the image building and identification step to move on to container deployment stages.
