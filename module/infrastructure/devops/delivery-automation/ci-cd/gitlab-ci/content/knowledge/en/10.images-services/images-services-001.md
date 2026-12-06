# `image` Specifies the Execution Environment with Supporting Executors

In GitLab CI/CD, each job needs an environment with the appropriate shell, runtime, and tools to execute the commands in `script`. With an executor that supports container images, the `image` attribute in `.gitlab-ci.yml` specifies which image will be used as the primary environment for the job. As a result, jobs in the same pipeline can use different versions of Node.js, Python, Java, or build toolchains without having to install them manually on the Runner machine.

The GitLab CI/CD module uses `image` alongside jobs, stages, Runner tags, and executors to organize repeatable pipelines. You need to distinguish a job's image from the executor that creates the environment, the Runner that routes the job, and service containers that provide auxiliary services. This lesson focuses on how to declare, inherit, override, and control images.

## 1. What does `image` do?

`image` specifies the container image used as the primary environment to run a job when the executor supports images. An image typically contains the user-space operating system, shell, runtime, package manager, and tools that `script` requires.

For example, the following job runs inside a Node.js image:

~~~yaml
build-frontend:
  stage: build
  image: node:22-alpine
  script:
    - node --version
    - npm --version
    - npm ci
    - npm run build
~~~

When the Runner executes the job using the Docker executor, the Runner pulls the `node:22-alpine` image from the registry if needed, creates a container for the job, and runs the commands in `script` inside that container. The image provides a Node.js 22 environment based on Alpine Linux.

`image` does not create a pipeline on its own, does not select a Runner, and does not determine job ordering. Those responsibilities belong to pipeline configuration, `tags`, `stage`, and the executor. The image only describes the container environment that the job needs when the Runner supports this mechanism.

## 2. Distinguishing executor, Runner tag, and image

These three settings often appear together, but they have different meanings:

- **Executor** determines how the Runner creates the execution environment, such as Docker or Kubernetes.
- **Runner tag** helps GitLab route the job to a Runner that has the matching tags.
- **Image** selects the container environment used inside an image-supporting executor.

For example:

~~~yaml
python-tests:
  stage: test
  tags:
    - linux-docker
  image: python:3.12
  script:
    - python --version
    - python -m unittest
~~~

In this configuration, the `linux-docker` tag selects a Runner that has been assigned the corresponding tag. The Runner must be configured with an executor that supports images; then `python:3.12` is the image used to run the job. The tag does not automatically switch the Runner to the Docker executor, and the image does not replace the executor configuration.

`image` is supported by container executors such as Docker and Kubernetes. With an executor that does not support images, declaring `image` does not create a new container or install a runtime on the host. For example, the Shell executor runs commands in the host environment using the shell and tools already installed there. If a job needs Python on a Shell executor, Python must already be available on the host, or the job must be routed to a Runner with an appropriate environment.

~~~mermaid
flowchart TD
    A[Pipeline creates job] --> B[Runner tag selects matching Runner]
    B --> C[Runner uses configured executor]
    C --> D{Does executor support image?}
    D -->|Yes| E[Prepare container from job image]
    D -->|No| F[Use environment provided by executor]
    E --> G[Execute script]
    F --> G
~~~

## 3. Declaring an image directly for a job

The simplest way is to declare the image name as a string:

~~~yaml
lint-node:
  stage: test
  image: node:22-alpine
  script:
    - npm ci
    - npm run lint

test-python:
  stage: test
  image: python:3.12-slim
  script:
    - pip install -r requirements.txt
    - python -m unittest
~~~

The two jobs use two different images. `lint-node` has Node.js and npm; `test-python` has Python and pip. When using a container executor, each job gets its own environment according to its image, helping avoid dependencies on runtimes pre-installed on the Runner machine.

An image name usually follows this structure:

~~~text
<registry>/<namespace>/<repository>:<tag>
~~~

For example, `node:22-alpine` is an image on Docker Hub; `registry.example.com/ci/python:3.12` is an image in an organization's private registry. If no registry is specified, Docker typically uses the default registry configured for that image name.

Choose an image with the right operating system, CPU architecture, and tools that the job requires. Minimal images can reduce pull time, but they often lack utilities such as `bash`, `git`, `curl`, or a compiler. Check what tools are actually inside the image before using it in a pipeline.

## 4. Using `default:image` for multiple jobs

If most jobs use the same environment, you can declare a default image with `default:image` at the top level:

~~~yaml
default:
  image: node:22-alpine

stages:
  - verify
  - test
  - package

lint:
  stage: verify
  script:
    - npm ci
    - npm run lint

unit-tests:
  stage: test
  script:
    - npm test

package-app:
  stage: package
  script:
    - npm run build
~~~

In the example, three jobs inherit the `node:22-alpine` image from `default:image`. Declaring it once reduces repetition and keeps the environment consistent across similar jobs.

A job can override the default image with its own `image` attribute:

~~~yaml
default:
  image: node:22-alpine

lint:
  stage: test
  script:
    - npm run lint

security-check:
  stage: test
  image: alpine:3.20
  script:
    - echo "Run a lightweight security check"
~~~

`lint` uses the default Node.js image. `security-check` declares its own image, so it uses `alpine:3.20`. The job-level `image` value replaces the default value for that job.

You should prefer `default:image` when a shared environment is needed. Top-level `image` syntax may still appear in older configurations, but `default:image` should be used to make it explicit that this is the default value for jobs.

## 5. Using object syntax to configure an image

In addition to string syntax, `image` can be declared as an object with the `name` attribute and related options:

~~~yaml
container-job:
  stage: test
  image:
    name: node:22-alpine
  script:
    - node --version
~~~

`name` holds the full image name. Object syntax is useful when you also need to configure an entrypoint or image pull policy:

~~~yaml
container-job:
  stage: test
  image:
    name: node:22-alpine
    entrypoint: [""]
    pull_policy: if-not-present
  script:
    - node --version
    - npm --version
~~~

Specific options depend on the GitLab Runner version and executor. If you use advanced attributes, verify that the running Runner version supports them and that Runner policy allows the declared values.

## 6. Image entrypoint and script execution capability

An image can define an `ENTRYPOINT` to run a default program when the container starts. For a CI job, the Runner needs to launch a shell or an appropriate command execution mechanism to feed the `script` contents into the container.

If the image's entrypoint is incompatible with how the Runner starts the job, the container may exit immediately or fail to receive the script as expected. In that case, you can override the entrypoint in the image configuration:

~~~yaml
test-custom-image:
  stage: test
  image:
    name: registry.example.com/ci/custom-tool:2.4
    entrypoint: [""]
  script:
    - ./run-tests.sh
~~~

`entrypoint: [""]` instructs the Runner to clear the entrypoint defined in the image for this job. Use this only when the image needs to run the CI shell/script directly. If the image is designed to launch a specific application, check the image's documentation before overriding its entrypoint.

The image must also contain a shell compatible with the executor and Runner. Some ultra-minimal or binary-only images may lack the shell that the Runner needs to execute scripts. If a job fails with a missing shell error or cannot launch commands, check the image contents, available shell, and entrypoint.

## 7. Choosing image tags and ensuring reproducibility

Image tags help select a version, for example:

~~~yaml
image: node:22-alpine
~~~

The `22-alpine` tag is easy to read and convenient to update, but a tag can be updated by the publisher to point to a new image. Therefore, two runs at different times may receive different image contents even though `.gitlab-ci.yml` has not changed.

For pipelines that require high reproducibility, you can pin an image by digest:

~~~yaml
image: node:22-alpine@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

The digest in the example is an illustrative value; when using it in practice, replace it with the actual digest of an image verified in the registry. Pinning a digest identifies the exact image contents, though teams still need a process to update digests to receive security patches and new versions.

Some guidelines for choosing images:

- Prefer official images or internal images with clear ownership and update procedures.
- Choose a specific version rather than using a floating tag like `latest` for critical pipelines.
- Use a digest when you need to lock down the exact contents of an image.
- Check whether the image architecture is compatible with the Runner host.
- Scan for vulnerabilities, track provenance, and update images periodically.
- Avoid putting tokens, passwords, or secret data into image layers.

## 8. Pull policy and pulling images from a registry

The Runner needs to pull the image from a registry or use an image already cached on the machine. The image pull policy affects freshness, ability to run when disconnected from the registry, and job startup time.

Common policies:

| Policy | Behavior | When to consider |
| --- | --- | --- |
| `always` | Requires checking/pulling the image from the registry according to pull policy | When you want the latest image for a tag and want to reduce the risk of using a stale cache. |
| `if-not-present` | Uses an image already on the machine if applicable; pulls it if not present | Reduces pull time and registry dependency, but requires managing the image cache. |
| `never` | Does not pull from the registry; only uses images already available on the Runner | Offline environments or images pre-managed on the host. |

Example of declaring a pull policy on an image:

~~~yaml
test-app:
  stage: test
  image:
    name: alpine:3.20
    pull_policy: if-not-present
  script:
    - echo "Run tests"
~~~

The Runner must be configured to allow the pull policy requested by the job. If a job requests a policy not in the Runner's allowed list, the job may fail during environment preparation. Different executor configurations or Runner versions may manage pull policies differently; check the Runner configuration when changing image pull behavior.

`if-not-present` can cause a pipeline to use an outdated image if a tag is updated while the Runner machine still holds an older copy. `never` causes the job to fail if the image is not yet on the machine. `always` improves freshness, but can increase startup time and registry dependency. Choose a policy alongside appropriate tag/digest pinning and caching strategies.

## 9. Using images from a private registry

Organizations often store CI images in a private registry to control tool versions, include internal certificates, or use project-only images:

~~~yaml
internal-build:
  stage: build
  image: registry.example.com/platform/ci-node:22
  script:
    - node --version
    - npm ci
    - npm run build
~~~

The Runner needs permission to pull the image from the registry before `script` starts. With the Docker executor, authentication can be configured via `DOCKER_AUTH_CONFIG` or credentials provided by the Runner administrator. The exact mechanism depends on the registry type and executor.

If you use the `DOCKER_AUTH_CONFIG` variable in GitLab, store the authentication JSON in an appropriate CI/CD variable at the project or group level, and set access permissions along with protected/masked status according to organizational policy. Do not commit login credentials to `.gitlab-ci.yml`, do not print tokens to logs, and do not bake credentials into images.

Illustrative example of the authentication JSON structure, containing no real credentials:

~~~json
{
  "auths": {
    "registry.example.com": {
      "auth": "<base64-credential>"
    }
  }
}
~~~

The registry name in the authentication configuration must match the hostname and port used in the image reference. If the image fails to pull, check the registry address, pull permissions, project/repository name, tag or digest, TLS certificates, and the Runner's authentication configuration.

## 10. Distinguishing `image`, `services`, artifacts, and cache

`image` and `services` are often declared together, but they serve different purposes:

- `image` is the primary environment that runs the job's commands.
- `services` are auxiliary containers that the job connects to, such as PostgreSQL, Redis, or a mock API.
- `artifacts` store and pass outputs generated by a job, such as build files or test reports.
- `cache` stores reusable data across runs, such as downloaded dependencies.

Example of a Node.js job connecting to PostgreSQL:

~~~yaml
integration-tests:
  stage: test
  image: node:22-alpine
  services:
    - name: postgres:16-alpine
      alias: db
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: app
    POSTGRES_PASSWORD: test-password
    DATABASE_URL: postgres://app:test-password@db:5432/app_test
  script:
    - npm ci
    - npm run test:integration
~~~

In the example, Node.js commands run in the `node:22-alpine` image; PostgreSQL runs in a service container and is accessed via the hostname alias `db`. This is an illustration for a test environment; in real projects, do not use weak passwords or hardcode credentials that grant access to real data. Use appropriate CI/CD variables and dedicated test data.

An image is neither an artifact nor a cache. When a job finishes, the container is typically cleaned up according to the executor lifecycle; if you need to keep output files for downstream jobs or for users to download, configure `artifacts`. If you need to speed up dependency downloads between runs, configure `cache`.

## 11. Common errors when using `image`

- **Executor does not support images:** the job does not run inside a container as expected. Check the Runner's executor and route the job to a Runner that supports images.
- **Image does not exist or wrong tag:** check the registry, repository, tag, and digest.
- **No permission to pull private image:** configure registry authentication through a supported mechanism and grant least-privilege pull permissions.
- **Image lacks a shell or tools:** inspect the image contents; choose an image with the shell and runtime required by the script.
- **Incompatible entrypoint:** check `ENTRYPOINT`; consider `entrypoint: [""]` if the job needs the Runner to launch a shell directly.
- **Wrong CPU architecture:** the image or binaries inside it are incompatible with the Runner host; choose an image for the right architecture or a matching Runner.
- **Pull policy not allowed:** compare the job's pull policy against the Runner's policy.
- **Floating image tag:** pipeline results may change over time; pin a specific tag or digest and update in a controlled manner.
- **Job needs tools missing from the image:** add the tools to a managed CI image or choose an appropriate image; avoid repeatedly installing them manually in every job if they can be packaged.

When a job fails before running `script`, inspect the logs for executor preparation, image pulling, and container initialization. When `script` has started running but a command fails, check the runtime version, shell, PATH, and tools available in the image.

## 12. Hands-on Practice

Create a pipeline with `default:image` set to `node:22-alpine` and two jobs, `lint` and `unit-tests`, inheriting the default image. Add a `python-check` job with its own image `python:3.12-slim`. Run the pipeline and record the runtime version each job receives.

Next, switch the Node.js image to object syntax with `name` and `entrypoint`. Use a test image that has a custom entrypoint, observe the error if the entrypoint is incompatible, and try configuring `entrypoint: [""]` where appropriate. Try declaring `pull_policy` as allowed by Runner policy and compare image pull behavior.

Finally, use an image from your lab's private registry. Configure authentication using a CI/CD variable without committing credentials. Verify that the job pulls the image successfully, then test with an invalid tag or by removing pull permission to recognize environment preparation errors. Document the differences between the primary image, service container, artifact, and cache in the pipeline you just created.

## References

- [GitLab Docs: Define an image for a job](https://docs.gitlab.com/ci/docker/using_docker_images/)
- [GitLab Docs: CI/CD YAML syntax reference — image](https://docs.gitlab.com/ci/yaml/#image)
- [GitLab Docs: Use Docker to build Docker images](https://docs.gitlab.com/ci/docker/using_docker_build/)
