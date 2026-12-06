# Building Container Images in CI

This lesson belongs to the **Packaging and Publishing** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module guides GitLab CI/CD pipeline design using `.gitlab-ci.yml`, covering jobs, stages, rules, and runners through to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate a safe software delivery workflow.

Once an application has been built and tested, the pipeline can package it into a container image so it runs consistently across development machines, test environments, and production. The image should include the application along with its runtime and required libraries, while excluding build tools, unnecessary source files, and secrets. The CI job builds the image, tags it for traceability, authenticates with the container registry, and pushes it where deployment environments can pull it.

After this lesson, you can:

- Explain the roles of a Dockerfile, build context, image tags, and a container registry.
- Write a lean Dockerfile using a runtime base image and a non-root user.
- Use Docker-in-Docker (DinD) in GitLab CI to build and push images.
- Configure Runners, TLS, registry credentials, and appropriate rules.
- Tag images by commit to trace the build source.
- Distinguish container images in a registry from GitLab job artifacts.
- Recognize the risks of privileged runners, Docker sockets, and secrets in the build context.

## 1. Image Build Flow in a Pipeline

A pipeline that packages an application into a container image typically follows these steps:

1. Check out source code and run tests.
2. Produce the application artifact such as a JAR or WAR.
3. Prepare the Dockerfile and build context.
4. The Runner starts the builder, reads the Dockerfile, and creates image layers.
5. The job authenticates with the registry.
6. The job tags and pushes the image to the registry.
7. The deployment job or runtime platform pulls the image by tag or digest.

~~~mermaid
flowchart TD
    A[Commit source code] --> B[Build and test application]
    B --> C[Create JAR/WAR]
    C --> D[Prepare Dockerfile and build context]
    D --> E[Runner builds container image]
    E --> F[Log in to container registry]
    F --> G[Push image tagged by commit]
    G --> H[Deploy pulls image from registry]
~~~

A container image is a deployment package whose layers and manifest are immutable at build time. A tag like `app:main` can be updated to point to a new image; tagging by commit SHA identifies which commit produced the image. When absolute certainty of deployment content is required, record and deploy by image digest.

## 2. Dockerfile Describing the Target Image

A Dockerfile declares the base image, working directory, files to copy, runtime configuration, and container startup command. For a Java application already built in a previous job, the runtime image only needs a JRE and the JAR file:

~~~dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app

COPY target/app.jar /app/app.jar

USER 10001

EXPOSE 8080

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

In this example:

- `FROM` selects a runtime image containing the Java 21 JRE.
- `WORKDIR` sets the working directory for the process.
- `COPY` places the built JAR into the image.
- `USER 10001` runs the application under a non-root UID.
- `EXPOSE` documents the port the application expects to listen on; it does not publish the port to the host.
- `ENTRYPOINT` declares the application startup command.

The JAR filename and port must match the actual project. If the application needs to write files, grant permissions to the specific data directory; avoid running the entire container as root just to work around permission errors.

### Multi-Stage Builds

If you want Docker to build the application inside the image itself, use a multi-stage build. The first stage includes Maven/JDK and source code; the final stage receives only the JAR file:

~~~dockerfile
FROM maven:3.9.9-eclipse-temurin-21 AS build
WORKDIR /workspace

COPY pom.xml .
RUN mvn -B -ntp dependency:go-offline

COPY src/ src/
RUN mvn -B -ntp package

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /workspace/target/app.jar /app/app.jar
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

The builder stage holds the compiler, Maven, and source; the runtime stage contains only the JRE and JAR. Consequently, the final image is typically smaller and contains fewer tools. In this example, replace `app.jar` with the actual artifact name. For multi-module Maven projects, copy additional POMs or required modules before building to leverage layer caching.

If the pipeline already builds and tests the JAR in a separate job, the runtime-only Dockerfile above avoids rebuilding the application. If the Dockerfile builds the application itself, decide clearly which test steps run in the pipeline and avoid accidentally skipping tests during packaging.

## 3. Limiting the Build Context with .dockerignore

The build context is the set of files sent by the Docker client to the builder to execute `COPY` and `ADD` instructions. Running `docker build .` uses the current directory as the build context. If the context includes `.git`, dependency caches, configuration files, or credentials, they may be sent to the builder and risk being copied into a layer.

With the runtime-only Dockerfile above, `target/app.jar` must be present in the context. You can create `.dockerignore` as follows:

~~~text
.git
.gitlab
.m2/
.gradle/
.env
*.pem
*.key
target/*
!target/app.jar
~~~

The last rule excludes files in `target/` while keeping `target/app.jar` for the Dockerfile to copy. Adjust the list to match your repository structure; do not exclude files required by the Dockerfile. Do not rely on `.dockerignore` as the sole mechanism for protecting secrets: avoid putting credentials in the workspace or build context in the first place.

## 4. Choosing How to Build Images in GitLab CI

GitLab Runner does not automatically provide a Docker daemon across all executors. A job needs a builder with permission to create images and push them to a registry. Common approaches:

| Build Method | How It Works | Advantages | Control Points |
|---|---|---|---|
| Docker-in-Docker (DinD) | The job uses the Docker CLI to connect to a Docker daemon running in a service container. | Easy integration with existing Docker CLI and Dockerfiles. | Usually requires the Runner in privileged mode; requires TLS setup and Runner isolation. |
| Docker socket binding | The job uses the host's Docker daemon via a mounted socket. | No need to run a second daemon. | The job can control the host daemon, posing major risks to the Runner host and other workloads. |
| Rootless BuildKit or Buildah | The builder runs without requiring root Docker daemon privileges, depending on Runner configuration. | Can reduce the need for privileged mode and supports modern builds. | Requires dedicated setup for storage, networking, registry auth, and caching. |

This lesson uses DinD for illustration because it clearly demonstrates the relationship between the job container, service container, and Docker daemon. For environments with strict security requirements, evaluate rootless builders and Runner policies before choosing an implementation.

## 5. Configuring a Runner for Docker-in-Docker

With the Docker executor, DinD typically requires the Runner to allow privileged mode so the service daemon can initialize required components. Administrators configure a dedicated Runner for image-building workloads, for example in `config.toml`:

~~~toml
[[runners]]
  name = "container-image-builder"
  executor = "docker"

  [runners.docker]
    privileged = true
    volumes = ["/certs/client", "/cache"]
~~~

This is an illustrative snippet, not a complete configuration file. The Runner must be registered, tagged appropriately, and accept only trusted workloads. The `/certs/client` volume allows the Docker CLI in the job to access client certificates generated by the DinD service when TLS is enabled. Volume and privileged mode settings must be configured by an administrator on the Runner; declaring variables in `.gitlab-ci.yml` does not grant these permissions.

Privileged mode significantly weakens isolation boundaries between the container and the host. Do not use a shared privileged Runner for pipelines executing arbitrary code from forks or projects of lower trust. Separate Runners, restrict tags, enforce protected refs, and limit registry access.

## 6. Building and Pushing Images with GitLab Container Registry

When the GitLab Container Registry is enabled for a project, GitLab provides built-in CI/CD variables:

| Variable | Meaning |
|---|---|
| `CI_REGISTRY` | Hostname of the GitLab Container Registry. |
| `CI_REGISTRY_IMAGE` | Base image path for the project in the registry. |
| `CI_REGISTRY_USER` | Authentication username scoped to the job. |
| `CI_REGISTRY_PASSWORD` | Job-scoped password, typically corresponding to the CI job token. |
| `CI_COMMIT_SHA` | Full SHA of the commit running the pipeline. |
| `CI_COMMIT_REF_SLUG` | Normalized ref name suitable for tags or keys. |

Example pipeline that builds a JAR first, then builds and pushes the image:

~~~yaml
stages:
  - build
  - image

build_java:
  stage: build
  image: maven:3.9.9-eclipse-temurin-21
  script:
    - mvn -B -ntp package
  artifacts:
    paths:
      - target/app.jar
    expire_in: 1 week

build_container_image:
  stage: image
  image: docker:27.5.1-cli
  services:
    - name: docker:27.5.1-dind
      alias: docker
  tags:
    - docker-privileged
  variables:
    DOCKER_HOST: tcp://docker:2376
    DOCKER_TLS_CERTDIR: /certs
    DOCKER_TLS_VERIFY: "1"
    DOCKER_CERT_PATH: /certs/client
  needs:
    - job: build_java
      artifacts: true
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_COMMIT_TAG'
    - when: never
  before_script:
    - echo "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
  script:
    - docker info
    - docker build --pull --label "org.opencontainers.image.revision=$CI_COMMIT_SHA" --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
~~~

In this example:

- `build_java` compiles the JAR and uploads it as an artifact.
- `build_container_image` downloads the artifact via `needs`, making `target/app.jar` available in the build context.
- The Docker CLI connects to the DinD service via hostname `docker` and TLS port 2376.
- `docker login` reads the password from stdin, avoiding passing passwords directly in command-line arguments.
- The image is tagged with the commit SHA and pushed to the project's registry path.
- `rules` permits image pushes only on the default branch or tag pipelines; this restricts registry writes to chosen refs.

The Docker CLI and DinD versions in the example must be compatible and pinned to the same version. Update them to organization-approved versions and verify Runner compatibility before use. The Runner must carry the `docker-privileged` tag, have privileged mode enabled, and mount the certificate volume as shown earlier. If the TLS volume is misconfigured, the job may fail to connect to the daemon or report missing client certificates.

If an external registry is used, replace the built-in registry variables with the external hostname and credentials stored in protected CI/CD variables. Do not hardcode usernames/passwords in YAML.

## 7. Choosing Traceable Image Tags

An image can carry multiple tags, each with a different meaning:

| Tag | Characteristics | Usage |
|---|---|---|
| Commit SHA | Tied to a specific commit, easy to trace. | Suitable for deployments and rollbacks tied to source versions. |
| Branch slug | Typically updated on new commits to a branch. | Suitable for continuous test environments. |
| Version/release tag | Tied to a named release. | Suitable for releases when tag rules are controlled. |
| `latest` | Mutable tag that can point to different images over time. | Use only as a convenience label, never as the sole identifier for deployment. |

A commit SHA tag identifies the build source, though a registry may still allow tag overwrites. To ensure release tags cannot be altered, enable immutable tag policies or appropriate registry write permissions. For deployments requiring high reproducibility, record the digest returned by the registry and deploy using `image@sha256:...`.

Do not pass unnormalized Git branch or tag names directly into Docker tags. Ref names can contain characters disallowed by image tag rules. `CI_COMMIT_REF_SLUG` is a normalized form better suited for branch tags; release tags should follow a clear versioning convention.

## 8. Protecting Registry Credentials and Build Secrets

Image-building jobs typically need registry push permissions. Credentials should exist only within the job scope and carry least privilege:

- Use `CI_REGISTRY_USER`/`CI_REGISTRY_PASSWORD` when pushing to GitLab Container Registry.
- For external registries, store credentials in masked and protected CI/CD variables; expose them only to pipelines from protected refs.
- Never place credentials in a Dockerfile via `ENV` or `ARG`.
- Never copy `settings.xml`, `.npmrc`, `gradle.properties`, `.env`, private keys, or kubeconfigs into the image.
- Never print secret variables to logs or store them in caches/artifacts.

If the build process must fetch dependencies from a private repository, use a builder-supported secret mount mechanism (such as BuildKit secrets) or prepare dependencies in an earlier job and pass only the needed output into the build context. `ARG` and `ENV` are not secret stores; values may appear in image metadata or layer history depending on usage.

`.dockerignore` helps exclude unnecessary files from the context, but it does not replace access control and secret management. A job with image push permission can publish any file copied into a layer; inspect the Dockerfile and build context before granting permissions.

## 9. Reducing Image Size and Improving Reproducibility

A lean image pulls faster, reduces registry storage, and shrinks the attack surface. You can apply:

1. Use multi-stage builds to strip compilers and build tools from the runtime image.
2. Select a minimal runtime image that still receives security updates and stays compatible with the application.
3. Copy only the JAR/WAR and necessary runtime files.
4. Use `.dockerignore` to exclude `.git`, caches, test outputs, and unrelated files.
5. Run the application as a non-root UID and grant write permissions only where needed.
6. Pin base images with explicit version tags; for strict reproducibility, pin by digest.
7. Attach OCI labels such as revision to trace source commits.
8. Scan images and dependencies before deployment.

`docker build --pull` instructs the builder to check/pull the referenced base image. If the Dockerfile uses only a mutable tag like `latest`, the same commit can produce different images on later builds when the base tag changes. Pinning by digest identifies the exact base image; digest updates should be made as reviewed changes.

## 10. Docker Build Cache and GitLab Cache

Docker builders cache layers based on Dockerfile instructions and build context contents. GitLab CI cache stores workspace paths to reuse across jobs/pipelines. The two mechanisms are different:

| Mechanism | Stored Data | Objective |
|---|---|---|
| Docker layer/build cache | Reusable results of Dockerfile steps | Avoid re-running unchanged layers. |
| GitLab CI cache | Dependency directories or regenerable workspace data | Reduce dependency downloads or prep work in subsequent runs. |
| GitLab artifacts | Job output files such as JAR/WAR or reports | Pass specific files between jobs or retain for download. |
| Container registry | Pushed image manifests and layers | Distribute images to runtime environments. |

For example, a multi-stage Dockerfile should copy dependency manifest files before source code so dependency-download layers can be reused when source changes but manifests do not. With Maven, copy `pom.xml` and run `dependency:go-offline`, then copy source. With Gradle, the `COPY` order should include wrapper files, settings, and build scripts before source.

When using BuildKit/Buildx, you can configure cache import/export to a registry. Separate cache tags from release tags, restrict write permissions, and avoid multiple pipelines writing to the same cache tag without a coordination strategy. Builder caching is strictly an optimization; builds must still succeed on an empty cache.

## 11. Diagnosing Image Build and Push Errors

| Symptom | Possible Cause | How to Check and Fix |
|---|---|---|
| Cannot connect to the Docker daemon | Wrong `DOCKER_HOST`, service not ready, or Runner lacks DinD support. | Check `docker` alias, port 2376, service logs, and Runner configuration. |
| TLS certificate error | Missing `/certs/client` volume, wrong `DOCKER_CERT_PATH`, or misaligned TLS settings. | Check `DOCKER_TLS_CERTDIR`, `DOCKER_TLS_VERIFY`, and certificate mounts on the Runner. |
| DinD service fails to start | Runner does not have privileged mode enabled or environment disallows daemons. | Use a dedicated Runner configured with proper permissions or choose another builder. |
| `docker login` rejected | Registry not enabled, expired credentials, or token lacks push permission. | Check `CI_REGISTRY`, job token permissions, and protected variables. |
| `COPY target/app.jar` file not found | Artifact was not downloaded or JAR path/name differs from reality. | Check `needs:artifacts`, `artifacts:paths`, and workspace contents. |
| Build context too large | Missing `.dockerignore` or context contains unnecessary caches/sources. | Restrict context and exclude unrelated files. |
| Image push rejected | Job lacks repository write permissions or tag is blocked by policy. | Check project registry, token permissions, and immutable tag rules. |
| Image fails at runtime | Wrong entrypoint, missing file, wrong port, or incompatible runtime image. | Test-run the container, check logs, and verify the final Dockerfile. |
| Image contains secret file | Secret was copied into the context or layer. | Remove secret from workspace/context; rotate exposed credentials and rebuild the image. |

When debugging, isolate failures by stage: Runner preparing the service, daemon connection, registry authentication, layer building, and manifest/layer push. `docker info` confirms the CLI has connected to the daemon before starting the build. Do not disable TLS or expose an unauthenticated daemon as a default workaround.

## 12. Pre-Use Image Verification Checklist

Before allowing a job to push images:

1. Confirm the Dockerfile builds the intended runtime image and startup command.
2. Confirm the build context contains only required files; inspect `.dockerignore`.
3. Confirm the JAR/WAR was built and tested in a prior job.
4. Verify Runner tags, executor, privileged mode, and TLS volume.
5. Verify client and DinD service images use compatible, pinned versions.
6. Log in to the registry using job-scoped credentials or protected variables.
7. Build and push a tag tied to the commit SHA.
8. Confirm the image appears in the registry and can be pulled by a job or test environment.
9. Scan the image, inspect layers and metadata; ensure no secrets or unneeded build tools remain in the runtime image.
10. Allow only pipelines from trusted refs to push to release repositories/tags.

## 13. Self-Check

**Scenario 1:** A job built the JAR, yet `COPY target/app.jar` in the Dockerfile reports file not found. What should be checked?

Answer: Check whether the artifact from the build job was declared under `artifacts:paths` and downloaded into the image job via `needs` with `artifacts: true`. Also confirm the path and filename match the Dockerfile.

**Scenario 2:** A DinD job reports it cannot connect to the daemon at `tcp://docker:2376`. Which settings should be checked?

Answer: Check that the service has alias `docker`, verify `DOCKER_HOST`, TLS variables, the `/certs/client` volume, and whether the Runner has the appropriate privileged configuration.

**Scenario 3:** Why should the host's Docker socket not be exposed to jobs originating from external merge requests?

Answer: A job can control the host's Docker daemon via the socket and spawn containers or mount resources with broad privileges. Untrusted code can exploit that access to compromise the Runner host.

**Scenario 4:** An image is pushed with the `latest` tag. Can this tag be used as the sole identifier for a production deployment?

Answer: No. `latest` is a mutable tag that can point to different images. Use a commit SHA tag or digest to identify the exact image to deploy.

**Scenario 5:** A Dockerfile contains `ENV REGISTRY_PASSWORD=...` to download private dependencies. What is the risk?

Answer: The value can be stored in image metadata or layer history. Use a builder secret mount or prepare dependencies using secrets in a prior job; do not write credentials into the Dockerfile or layers.

**Scenario 6:** Why is `.dockerignore` needed even when the pipeline already has `.gitignore`?

Answer: `.gitignore` controls which files Git tracks; the Docker builder does not automatically use it to exclude files from the build context. `.dockerignore` independently determines which files are sent to the builder.

Building images in CI connects tested build outputs to container distribution. The Dockerfile defines runtime contents, the Runner provides the builder, the registry stores images, and tags/digests ensure the right version is deployed. By limiting the build context, safeguarding builder permissions, and managing credentials properly, pipelines can produce traceable images and deploy them more safely.

## References

- [GitLab: Build and push container images](https://docs.gitlab.com/ci/docker/)
- [GitLab Container Registry](https://docs.gitlab.com/user/packages/container_registry/)
- [GitLab Docker-in-Docker](https://docs.gitlab.com/ci/docker/using_docker_build/)
- [Dockerfile reference](https://docs.docker.com/reference/dockerfile/)
- [Docker build context and .dockerignore](https://docs.docker.com/build/concepts/context/)
- [Docker build best practices](https://docs.docker.com/build/building/best-practices/)
