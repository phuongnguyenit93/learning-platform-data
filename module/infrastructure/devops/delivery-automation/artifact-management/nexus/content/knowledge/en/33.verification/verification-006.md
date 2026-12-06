# Verifying Pipelines Using Nexus from an Environment Without Local Cache

A pipeline can pass on a developer workstation or a long-lived runner even when Nexus configuration is broken. Maven might pull libraries from `~/.m2`, npm might reuse cached packages, and Docker might rely on previously pulled images and layers. When moving to a fresh runner, those local dependencies vanish and routing, authentication, or repository misconfigurations surface.

This test verifies that a pipeline can restore dependencies from Sonatype Nexus Repository when the build environment starts with an empty local cache. The scope covers Maven, npm, and Docker; the same principle applies to other build tools: provision a fresh cache directory, force the tool to use the configured Nexus endpoint, execute a real workload, and correlate access traces on both the CI and Nexus sides.

## What needs to be proven

Upon completion, operations teams should have evidence that:

- The runner does not reuse dependency or image caches from previous runs.
- Maven, npm, and Docker fetch content through the intended Nexus repository or repository group.
- The CI account has required read permissions; artifact publishing targets the appropriate hosted repository.
- The pipeline succeeds even when the runner cannot directly reach public registries.
- Input and output artifact versions and checksums can be reconciled to detect discrepancies.

The "without local cache" condition refers to the pipeline runner. Proxy repository caches on Nexus itself may still exist and be used normally. Once a proxy caches an artifact, Nexus can serve that content without re-fetching from upstream. Therefore, the absence of upstream downloads on a second run does not mean the pipeline bypassed Nexus.

## Verification model

```mermaid
flowchart LR
    CI[Fresh runner, empty cache] -->|Maven / npm / Docker pull| GROUP[Repository group on Nexus]
    GROUP -->|Present in hosted or proxy cache| ART[Artifact returned]
    GROUP -->|Not in proxy cache| PROXY[Proxy repository]
    PROXY --> UP[Upstream registry]
    UP --> PROXY
    PROXY --> GROUP
    ART --> BUILD[Build and test]
    BUILD -->|Publish if applicable| HOSTED[Hosted repository on Nexus]
```

A repository group serves as the unified read endpoint for CI. Groups typically combine internal hosted repositories and corresponding proxy repositories, such as a Maven group combining internal releases with a Maven Central proxy. An npm group can combine internal packages with an npm proxy. A Docker group can provide a single endpoint to pull images from configured members.

Write paths must be defined separately. Pipelines download dependencies through the group, while publishing packages or images must target a writable hosted repository. Never configure deploy steps to push artifacts to a group simply because the group URL is used for reads.

## Preparing the runner and Nexus

### Clean runner

Prefer ephemeral runners or fresh build machines for each test run. If a fresh runner is unavailable, allocate a unique per-job cache path for each tool. The path must not exist before the run starts. Never wipe shared caches on a runner actively serving other jobs; doing so can disrupt concurrent pipelines and make test results hard to reproduce.

Check storage locations that could skew results:

- Maven: the default local repository usually lives in `~/.m2/repository`; both dependencies and plugins may already reside there.
- npm: cache usually lives in the user home directory; an existing `node_modules` folder in the workspace can also prevent installation from reflecting fresh downloads.
- Docker: images, layers, and builder caches may persist inside the daemon or BuildKit. Clearing the workspace does not clear those stores.
- Wrappers and build tools: Maven Wrapper or Gradle Wrapper may download the tool distribution itself from a separate URL, independent of dependency repository settings.

For Docker, using a single-use daemon or builder gives the cleanest signal. If a shared daemon must be used, create a dedicated builder and avoid running broad prune commands on machines serving other jobs.

### Repositories and access permissions

Before running the pipeline, confirm Nexus has the required repositories and that groups include the right members:

| Ecosystem | Example read endpoint | Write endpoint when publishing |
|---|---|---|
| Maven | `https://nexus.example.com/repository/maven-public/` | Hosted release or snapshot per project policy |
| npm | `https://nexus.example.com/repository/npm-group/` | npm hosted if the pipeline publishes packages |
| Docker | `nexus.example.com:18443` pointing to Docker group | Separate connector pointing to Docker hosted |

These names are illustrative. Substitute your organization's actual URLs, repository names, and Docker ports. Docker group and Docker hosted may use separate ports or hostnames; configure pull and push endpoints separately if Nexus is deployed that way.

The CI account needs only read permissions on repositories used for dependency resolution and write permissions on hosted repositories where the job is authorized to publish. Supply credentials via the CI secret store; never commit passwords or tokens into source code, sample config files, or build logs. Runners must also trust Nexus's TLS certificate; never disable TLS verification just to make the check pass.

To prove the pipeline does not silently reach external registries, configure runner network policies to allow only required destinations such as source control, CI services, and Nexus. Nexus itself still requires connectivity to configured upstreams so proxies can fetch artifacts on cache misses. Clearly distinguish runner egress from Nexus server egress.

## Maven verification

### Force Maven through the repository group

In the CI `settings.xml`, declare a mirror pointing to the Maven group. Set `mirrorOf` to `*` so Maven routes dependency and plugin repository requests through this mirror even if the project declares other repositories.

```xml
<settings>
  <mirrors>
    <mirror>
      <id>nexus</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.com/repository/maven-public/</url>
    </mirror>
  </mirrors>
  <servers>
    <server>
      <id>nexus</id>
      <username>${env.NEXUS_USERNAME}</username>
      <password>${env.NEXUS_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

The `id` inside `server` must match the mirror `id` so Maven attaches credentials to matching requests. If Nexus permits anonymous reads, credentials can be omitted. The settings path and environment variables must be injected during the job; never store secret values in files committed to source control.

Maven Wrapper may download the Maven distribution from `distributionUrl` before Maven reads `settings.xml`. If the runner does not pre-install Maven, point the distribution URL to an internally managed source or pre-install the tool in the runner image. Maven mirrors do not automatically redirect Maven Wrapper distribution downloads.

### Use a fresh local repository

The example below creates a per-job local repository. `RUNNER_TEMP` and `CI_JOB_ID` are illustrative variables; map them to your CI system's equivalent variables.

```bash
set -eu
: "${RUNNER_TEMP:?RUNNER_TEMP is required}"
: "${CI_JOB_ID:?CI_JOB_ID is required}"

MAVEN_REPO="${RUNNER_TEMP}/m2-nexus-${CI_JOB_ID}"
test ! -e "$MAVEN_REPO"

mvn -B \
  -s ci/settings.xml \
  "-Dmaven.repo.local=${MAVEN_REPO}" \
  clean verify
```

The command succeeds only if Maven downloads required dependencies and plugins into the new local repository and completes the build and verification lifecycle. If the real project uses specific profiles, toolchains, or build flags in production CI, retain those flags so the check reflects the actual pipeline.

### Verify Maven results

Inspect build logs to confirm Maven used the Nexus mirror and artifact URLs belong to the configured endpoint. Correlate Nexus access/request logs by run timestamp, runner address, CI account, and artifact paths. If dependencies were served from proxy cache, runner requests must still appear in Nexus logs even though the proxy did not re-fetch from upstream.

Check Maven plugins, parent POMs, BOMs, and dependencies declared inside profiles as well. A build might pull main dependencies through Nexus yet still fail when a plugin or parent POM is configured against a different repository. A `*` mirror covers Maven repositories, whereas Maven Wrapper distribution downloads still require separate verification.

## npm verification

### Point registry and cache to isolated locations

Create an npm configuration for CI pointing to the npm group. A secret-free config file can live in the repository while the token is injected via CI environment variables:

```ini
registry=https://nexus.example.com/repository/npm-group/
//nexus.example.com/repository/npm-group/:_authToken=${NEXUS_NPM_TOKEN}
```

Ensure the authentication path matches the exact hostname and registry path. If the organization uses a dedicated registry for a scope like `@team`, point that scope to the corresponding internal endpoint and confirm whether that endpoint is hosted or group per intended use.

Run installation with a fresh cache:

```bash
set -eu
: "${RUNNER_TEMP:?RUNNER_TEMP is required}"
: "${CI_JOB_ID:?CI_JOB_ID is required}"

NPM_CACHE="${RUNNER_TEMP}/npm-nexus-${CI_JOB_ID}"
test ! -e "$NPM_CACHE"

export npm_config_registry="https://nexus.example.com/repository/npm-group/"
npm ci --cache "$NPM_CACHE" --prefer-online
```

`npm ci` installs the exact lockfile dependency tree and recreates `node_modules`, making it well suited for pipelines with `package-lock.json`. If the project uses a different package manager or lockfile, run the pipeline's actual install command with its corresponding isolated cache. Do not substitute a trivial install command for the real build and claim the full pipeline was verified.

### Verify npm results

Before installing, record the effective registry configuration with `npm config get registry`. Afterward, inspect Nexus request logs to confirm the runner called the npm group. Check the lockfile, especially `resolved` fields, for hardcoded external registry URLs. If the lockfile contains unexpected URLs, determine how your npm version handles them and normalize the lockfile per project standards; do not rely solely on `registry` to assume all packages come from Nexus.

If installation succeeds while the runner is blocked from reaching public registries directly and Nexus logs record the package requests, that provides strong evidence dependencies are distributed via Nexus. Note that npm lifecycle scripts can fetch additional resources from external URLs; check network logs if the pipeline runs such scripts.

## Docker verification

### Separate pull and push endpoints

Docker typically uses connector ports or hostnames to access repositories. In this example, `DOCKER_PULL_REGISTRY` points to the Docker group, while `DOCKER_PUSH_REGISTRY` points to Docker hosted. Substitute the endpoints published by your Nexus administrators.

Dockerfiles must also reference base images through the Docker group, for example:

```dockerfile
FROM nexus.example.com:18443/library/alpine:3.20
```

If a Dockerfile still uses `FROM alpine:3.20`, the daemon may pull the image directly from Docker Hub depending on daemon configuration. Logging into Nexus only at the final step does not prove base images passed through Nexus.

### Pull and build on a clean daemon

On a runner with an ephemeral daemon or builder, configure an isolated Docker config directory and log in using secrets:

```bash
set -eu
: "${RUNNER_TEMP:?RUNNER_TEMP is required}"
: "${CI_JOB_ID:?CI_JOB_ID is required}"

export DOCKER_CONFIG="${RUNNER_TEMP}/docker-config-${CI_JOB_ID}"
mkdir -p "$DOCKER_CONFIG"

printf '%s' "$NEXUS_DOCKER_PASSWORD" | \
  docker login "$DOCKER_PULL_REGISTRY" \
    --username "$NEXUS_DOCKER_USERNAME" --password-stdin

docker pull "$DOCKER_PULL_REGISTRY/library/alpine:3.20"
docker build --pull --no-cache \
  -t "$DOCKER_PUSH_REGISTRY/team/app:${CI_COMMIT_SHA}" .
docker push "$DOCKER_PUSH_REGISTRY/team/app:${CI_COMMIT_SHA}"
```

If the push endpoint uses a different hostname or port from the pull endpoint, log in to the hosted endpoint separately before pushing. `--pull` instructs Docker to check for newer base images by tag; `--no-cache` bypasses build layer caching. Both flags are helpful, though a clean daemon and builder remain the best guarantee that stale data is not masking issues. If the pipeline configures remote BuildKit caching or cache import/export, disable it during the verification run or explicitly account for its effects.

Never push to a repository group. Verify the published image appears in the Docker hosted repository with the tag or digest matching the build output. If the pipeline under test does not publish images, omit the push step and verify only the pull and build flow.

### Verify Docker results

Correlate Nexus logs with image manifest and blob requests. Confirm base image references contain the Nexus hostname rather than checking `docker login` alone. When pushing, confirm requests hit Docker hosted and that the image can be pulled back through the expected read endpoint. An image already resident in an old daemon is not valid proof for an empty-cache test.

## Running verification under controlled network conditions

Once endpoints are configured, run the pipeline on a fresh runner with restricted network access. The runner needs access to Nexus and only the internal services genuinely required for the job. Block direct access to Maven Central, the npm registry, Docker Hub, or other public registries according to test environment network policy. Nexus remains allowed to reach configured proxy upstreams.

A verification run passes when the pipeline completes from an empty local cache, tool logs show configured Nexus endpoints, and Nexus logs record requests from the runner. If the job publishes artifacts, confirm they land in the corresponding hosted repository. Retain the following evidence alongside the job ID and timestamp:

| Evidence | Details to capture | What to confirm |
|---|---|---|
| CI configuration | Repository URLs, isolated cache paths, tool versions; secrets redacted | Job uses the right endpoints and fresh cache directories |
| Maven/npm/Docker logs | Executed commands, results, and token-redacted URLs | Tool resolves or pulls via Nexus; build completes cleanly |
| Nexus logs | Timestamp, repository, principal, path, and request status | Nexus receives runner requests and returns required artifacts |
| Network policy/logs | Egress rules and connection outcomes | Runner does not fetch dependencies directly from public registries |
| Output artifacts | Package coordinates, tag/digest, checksum if available | Published content resides in the expected hosted repository |

If you also need to prove a proxy actually fetches an artifact from upstream, use an uncached artifact or version in a dedicated test repository. Observe the Nexus-to-upstream request and caching outcome. Never delete or clear production proxy caches just to trigger a cache miss; doing so can disrupt other pipelines. For runner routing checks, a Nexus cache hit remains a valid pass.

## Reading errors and isolating failures

| Symptom | Common causes | What to inspect |
|---|---|---|
| Maven reports missing artifact or plugin | Mirror not applied, group missing member, wrong path, or artifact missing upstream | Inspect `settings.xml`, `mirrorOf`, repository group, and Nexus request logs; check Maven Wrapper download URL separately |
| Maven returns `401` or `403` | Missing credentials, server ID mismatches mirror ID, or principal lacks read permission | Check secret mapping, `id` in settings, and repository permissions; do not print tokens in logs |
| npm returns `E401` or `E403` | Invalid/expired token, auth config path mismatches registry, or account lacks permission | Check effective `.npmrc`, token, and read permissions on npm group/hosted |
| npm still contacts public registry | Lockfile has hardcoded URLs, scoped registry unconfigured, or install script hits external URL | Inspect `resolved` fields, scope config, and lifecycle script network logs |
| Docker pull fails with `unauthorized` or `manifest unknown` | Logged into wrong endpoint, missing permissions, wrong image/tag, or group missing needed proxy | Check connector port, permissions, image path, group members, and request logs |
| Docker build succeeds despite zero Nexus requests | Image or layers already in daemon/builder cache, or Dockerfile uses another registry | Run on a clean daemon/builder; check every `FROM`, cache imports, and pull endpoint |
| Runner timeout or TLS error | DNS, firewall, network proxy, or Nexus CA not trusted on runner | Check name resolution, network path, certificates, and system clock; keep TLS verification enabled |
| Nexus returns `404` for recently published package | Published to wrong hosted repo, group missing that hosted repo, or proxy cached a not-found result | Check target repository, group membership, and proxy negative cache per operational policy |

Do not diagnose failures from HTTP status codes alone. Correlate the same request across tool logs, Nexus access/request logs, and network logs to locate the failure point. `401/403` typically points to authentication or authorization; `404` can reflect coordinates, tags, group membership, or negative caching; `5xx` and timeouts require checking Nexus health, proxy upstreams, and networking.

## Completion criteria

Mark verification as passed when all applicable conditions are confirmed:

- [ ] Runner or isolated cache directory started empty; no prior cache was reused.
- [ ] Maven used the Nexus mirror and completed the build, including dependencies, parent POMs, and plugins.
- [ ] npm used the npm group, installed per lockfile, and downloaded no unexpected external packages.
- [ ] Docker pulled base images via the Docker group on a clean daemon/builder; pushes, if any, went to Docker hosted.
- [ ] Nexus logs match the run's timestamp, principal, repository, and artifacts.
- [ ] The runner did not need direct public registry access to complete checked dependency steps.
- [ ] Output artifacts and checksums or digests were verified when the pipeline publishes.
- [ ] Evidence is archived with the job ID; logs and configs have tokens, passwords, and secrets redacted.

Record the tested commit, job ID, Maven/npm/Docker versions, repository URLs, runner type, per-ecosystem status, and links to Nexus logs. If an ecosystem is unused by a pipeline, mark it "not applicable" instead of passing it. When a check fails, capture the root cause with request IDs or timestamps for tracing, then re-run on a clean environment after fixing the configuration.

A passing run under these criteria confirms the pipeline can obtain artifacts through Nexus without relying on local runner caches. This catches repository misconfigurations early, reduces drift between developer workstations and CI, and provides operational evidence for the build and artifact release chain.
