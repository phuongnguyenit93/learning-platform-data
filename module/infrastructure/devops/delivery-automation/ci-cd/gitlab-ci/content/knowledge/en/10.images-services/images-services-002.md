# Pinning Versions or Digests of Images Used in CI

## Objectives

After this lesson, you will be able to choose how to pin images used by CI jobs, distinguish version tags from digests, and apply the same principles to service containers. You will know how to look up digests from a registry, update images in a controlled manner, and understand why image pinning makes pipelines more reproducible.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing GitLab CI/CD pipelines using `.gitlab-ci.yml`. An image defines the operating system, runtime, and tools available in a job's environment. If an image changes unexpectedly, the same commit can produce different build or test results. Pinning a version or digest helps control this input.

## Job images and service images

In GitLab CI/CD, `image` specifies the container image used to run a job's commands. `services` declares auxiliary containers running alongside the job, typically providing databases, caches, or supporting services over the network.

For example, a Node.js job requiring a PostgreSQL service:

```yaml
default:
  image: node:22
  services:
    - name: postgres:16
      alias: db

test:
  stage: test
  script:
    - npm ci
    - npm test
```

The job runs in the Node.js container; PostgreSQL runs in a separate service container and can be accessed using the hostname `db` declared by `alias`. These two images are two independent inputs to the CI environment. Pinning the job image while forgetting to pin the service image still leaves a source of unexpected change.

Images can also be declared per job. If a job defines its own `image`, that configuration overrides the image in `default`. When reviewing reproducibility, check the default image, per-job image overrides, and all declared services.

## How do version tags and digests differ?

An image reference typically has the form:

```text
registry.example.com/team/tool:22.11.0
```

Here, the part after `:` is the tag. Tags are human-readable and are commonly used to indicate the software version, operating system, or image variant. Some common tag patterns include:

| Example tag | Common meaning |
| --- | --- |
| `latest` | The version currently labeled newest by the publisher; contents may change over time. |
| `22` | Major version line 22; updates within that line can move the tag to a new image. |
| `22-alpine` | Major version line 22 with the Alpine variant; can still change on updates. |
| `22.11.0-bookworm-slim` | Specific version with an OS variant; easier to control, though the tag can still be altered in the registry. |

A tag is a label that can be updated by the publisher or registry maintainer to point to a different image. Even a tag containing a full version number is not an immutable content identifier.

A digest is the content identifier of an image manifest in the registry, typically formatted as `sha256:` followed by 64 hexadecimal characters. When referencing an image by digest, the pipeline requests the exact content matching that digest, even if the tag has been moved to a new image.

Example of a reference pinning both a tag for readability and a digest for content identity:

```text
node:22.11.0-bookworm-slim@sha256:<64-hex-digest>
```

`<64-hex-digest>` is only a placeholder in this documentation. In real configurations, you must replace it with the digest retrieved from the registry that the runner will pull from. Do not copy an illustrative digest string or fabricate a digest.

With a reference containing both a tag and a digest, the digest determines the content that is pulled. The tag remains useful so readers know which version line the image belongs to, while the digest keeps the pipeline from silently switching to different content when the tag is updated.

## When to use tags vs. when to use digests?

| Pinning method | Advantages | Limitations |
| --- | --- | --- |
| `node:22` | Concise, easy to pick up new updates within the version line. | Contents can change without editing `.gitlab-ci.yml`. |
| `node:22.11.0-bookworm-slim` | Clearly shows the version and variant; easy to review changes. | The tag can still be changed or overwritten in the registry. |
| `node:22.11.0-bookworm-slim@sha256:...` | Pins the exact referenced image contents. | Requires intentionally updating the digest when upgrading versions or receiving patches. |

For pipelines requiring reproducible results, especially release pipelines, pin images by digest. You can keep the version tag in the same reference so the configuration stays readable. For experimental environments, a specific version tag may be convenient enough, provided you accept that tags do not guarantee immutable content.

Do not use `latest` for pipelines that need stable results. This tag can switch to a new version without any change in the repository, causing today's job to use a different runtime or toolset than yesterday's job.

## Pinning images in `.gitlab-ci.yml`

The following example pins the default Node.js image for jobs and also pins the PostgreSQL service. The digests below are placeholders; replace them with the real image digests from the registry:

```yaml
default:
  image:
    name: "node:22.11.0-bookworm-slim@sha256:<64-hex-digest>"
  services:
    - name: "postgres:16.4-alpine@sha256:<64-hex-digest>"
      alias: db

stages:
  - test

unit_tests:
  stage: test
  variables:
    POSTGRES_HOST: db
    POSTGRES_PORT: "5432"
  script:
    - node --version
    - npm ci
    - npm test
```

In this configuration:

- `default:image:name` specifies the image that runs jobs without their own image declaration.
- `default:services` pins the shared PostgreSQL service for applicable jobs.
- `alias: db` creates the hostname that the application or test suite can use to connect to the service.
- `unit_tests` inherits the default image and service, then runs the tests.

If a job needs a different image, pin that job's own image using a tag and digest:

```yaml
security_scan:
  stage: test
  image:
    name: "registry.example.com/ci/scanner:5.4.2@sha256:<64-hex-digest>"
  script:
    - scanner --version
    - scanner scan .
```

Setting a job-specific image does not change the image of other jobs. However, the new image should also be verified for its publisher source, version, digest, and CPU architectures supported by the runner.

## Pinning all auxiliary images

To give a pipeline stable inputs, review every image that the pipeline might pull:

- Job images declared via `image` or `default:image`.
- Images for databases, caches, message brokers, and other services declared via `services`.
- Docker-in-Docker images if the pipeline uses the `docker:dind` service.
- Images for scan, deploy, or specialized tool jobs declared individually per job.
- Images invoked indirectly by scripts or deployment tools, if the pipeline pulls and runs containers during those steps.

For example, if PostgreSQL is pinned by digest while Redis still uses `redis:latest`, test results can still change depending on the Redis image. Every service should be pinned and updated using the same process.

GitLab Runner also uses a helper image to perform internal operations. The helper image is managed by the runner version and runner configuration, not as a regular job image in `.gitlab-ci.yml`. Maintain an appropriate GitLab Runner version and control the helper image in the runner's operational configuration.

## Retrieving a digest from a registry

Do not guess digests. Query the registry that the pipeline will use and retrieve the digest returned by the registry. With Docker Buildx, you can inspect an image manifest with:

```bash
docker buildx imagetools inspect node:22.11.0-bookworm-slim
```

The output displays manifest details and the digest. Use the digest of the reference matching the image you want to pin, and verify that the image supports the runner's architecture. For private registries requiring authentication, log in with an account that has read access to the image before querying.

You can also use an image management tool such as `crane digest` if that tool is installed and approved by your organization:

```bash
crane digest registry.example.com/team/tool:5.4.2
```

Put the retrieved digest into `.gitlab-ci.yml` and commit the change. During review, verify the registry, image name, tag, digest, and CPU platform. For multi-architecture images, the registry may provide the digest of a manifest index; the runtime selects the child manifest matching the runner's architecture. Ensure the index includes the platform used by your runners.

Do not use a digest from a similarly named image or from a different registry. The same tag in two registries can point to two different contents.

## Workflow for updating pinned images

Pinning digests keeps pipelines stable, but images should not remain frozen forever. Base images can contain security vulnerabilities or end-of-life runtimes. Update them through a controlled process:

1. Monitor new releases and security advisories from the image publisher.
2. Select the new version tag with the appropriate OS variant and architecture.
3. Query the registry to retrieve the digest for the new tag.
4. Update the tag and digest in `.gitlab-ci.yml`; review both job images and service images.
5. Run tests, builds, and any required scanning steps on the pipeline.
6. Review the change and merge once results pass requirements.
7. Record the old and new versions so you can investigate or roll back if issues arise.

Periodic updates maintain security patches while preserving traceability for why a pipeline used a particular image. You can automate opening merge requests for image updates, while keeping review and testing steps before applying them to release pipelines.

## Digests do not replace provenance and security checks

A digest proves that a reference points to the exact pinned content. It does not by itself prove that an image is safe, created by a trusted publisher, or free of vulnerabilities.

Before using an image in a pipeline:

- Choose registries and publishers trusted by your organization.
- Verify signatures, provenance, or attestations if the publisher provides them and your organization has a verification process.
- Scan for vulnerabilities and track image lifecycles.
- Restrict access to private registries and do not store login credentials in the repository.
- Use CI/CD variables or a secret manager for authentication credentials; grant image pull permissions only to the runners/jobs that need them.

If a private registry requires login, configure pull permissions using GitLab Runner's authentication mechanism or protected CI/CD variables. Do not put a username, password, or access token into the `image` field or commit them directly to `.gitlab-ci.yml`.

## Do executors support `image` and `services`?

Support for `image` and `services` depends on the runner's executor. The Docker executor and Kubernetes executor run jobs inside containers/pods, so they support job images and service containers according to their respective configurations. The Shell executor runs scripts directly on the host; declaring `image` does not turn the job into a container and does not provide service containers the way the Docker executor does.

Therefore, if a job declares an image yet still runs on a Shell executor, check which type of runner actually picked up the job. Tags route jobs to runners; tags do not change the executor or create containers.

| Executor | How CI images are handled |
| --- | --- |
| Docker | The Runner creates a container from the job's image and can launch service containers. |
| Kubernetes | The Runner creates a pod and containers according to the configured job/service images. |
| Shell | Scripts run on the host; `image` in `.gitlab-ci.yml` does not create a container environment for the job. |

## Common troubleshooting

| Symptom | Causes to check | Resolution |
| --- | --- | --- |
| Job pulls a different image than expected | Using a floating tag like `latest` or the tag was updated. | Pin a digest and verify the resolved reference in the job after `default` inheritance. |
| Cannot pull image by digest | Wrong digest, image was deleted, or runner lacks registry access. | Look up the digest again from the right registry and check pull permissions. |
| Image works on one machine but fails on another runner | Digest points to a platform incompatible with the runner's architecture or multi-arch image lacks a matching manifest. | Check the runner's OS/CPU and the image manifest. |
| Job uses a different image than the default | Job declares its own `image`, overriding `default:image`. | Review per-job configurations and pin override images as well. |
| Service starts but job cannot connect | Wrong alias, port, connection variables, or service is not ready yet. | Check `alias`, port, service logs, and application readiness checks. |
| Pipeline still changes even though job image is pinned | Service image or another auxiliary image still uses a floating tag; dependencies inside the image/app may also change. | Pin all service/auxiliary images and lock application dependencies. |

## Hands-on exercise

1. Create a Node.js job using a specific version tag and run `node --version` to record the environment.
2. Use Docker Buildx or an approved registry tool to retrieve the digest of the image in use.
3. Update `image:name` to pin both the tag and the digest; re-run the pipeline and confirm the job pulls the image.
4. Add a PostgreSQL service, retrieve its digest, and pin the service image; verify the job can connect via the `db` alias.
5. Try updating the tag without updating the digest, then update both in a separate commit to observe the difference and review the change.
6. Inspect a job that has an image overriding `default:image` and confirm that image is pinned as well.

Once completed, you can select and pin images for both jobs and services, read digests from a registry, and update images through a controlled workflow. Pipelines will have more stable container inputs while the team can still proactively upgrade runtimes and patches.
