# Self-Assessing Accuracy, Build Reproducibility, and Operational Cost

Sonatype Nexus Repository centralizes artifact storage, proxying, and distribution in the build pipeline. However, a pipeline successfully downloading a dependency is not enough to conclude the system is operating properly. Teams need to know whether artifacts come from the right source and version, whether a commit produces the same output on a fresh runner, and whether storage, data transfer, compute, and operational costs stay within acceptable limits.

This hands-on lab establishes a repeatable assessment across three ecosystems: Maven, npm, and Docker. Learners perform a baseline run, verify read and write flows through Nexus, rerun in clean environments, compare artifact fingerprints, and then measure resource usage and estimate costs. Tests use dedicated lab repositories and runners so production artifacts and pipelines are unaffected.

## Objectives and Deliverables

After completing this lab, learners will be able to:

- Confirm dependencies are fetched from the intended hosted, proxy, or group repository on Nexus.
- Detect configurations that permit writing to the wrong repository, overwriting releases, or granting overly broad permissions.
- Reproduce a build from a fixed commit on runners without local caches and compare outputs by checksum or digest.
- Distinguish runner-local caches from Nexus proxy caches when analyzing duration and traffic.
- Estimate monthly cost across storage, data transfer, compute, backups, and operational effort.
- Propose data-backed adjustments to permissions, retention, caching, and infrastructure sizing.

The final deliverable is a results worksheet containing repository configurations, request evidence, integrity check results, repeatable build results, resource metrics, cost calculations, and follow-up action items.

## Scenario and Lab Diagram

Assume an internal service development team uses Maven libraries, npm packages, and Docker images. Nexus provides read endpoints via group repositories and separate write endpoints for artifacts published by the organization.

```mermaid
flowchart LR
    CI[Clean CI runner] --> MG[Maven group]
    CI --> NG[npm group]
    CI --> DG[Docker group]
    MG --> MH[Maven hosted]
    MG --> MP[Maven proxy]
    NG --> NH[npm hosted]
    NG --> NP[npm proxy]
    DG --> DH[Docker hosted]
    DG --> DP[Docker proxy]
    MP --> MU[Upstream Maven]
    NP --> NU[Upstream npm]
    DP --> DU[Upstream Docker]
    CI -->|Publish| MH
    CI -->|Publish| NH
    CI -->|Push image| DH
```

Repository names and endpoints in this lab are illustrative. Replace them with your test environment's configuration. The model may cover only one or two ecosystems; mark non-applicable sections clearly in the results worksheet.

| Component | Example | Role |
|---|---|---|
| Maven group | `maven-public` | Read endpoint for Maven dependencies and plugins |
| Maven hosted | `maven-releases` | Stores releases published by the organization |
| Maven proxy | `maven-central` | Proxies Maven Central or approved upstreams |
| npm group | `npm-all` | Read endpoint for internal and proxied packages |
| npm hosted | `npm-internal` | Stores packages published by the team |
| npm proxy | `npmjs-proxy` | Proxies the approved npm registry |
| Docker group | `docker-all` | Pull endpoint across group members |
| Docker hosted | `docker-internal` | Stores internally built images |
| Docker proxy | `docker-hub-proxy` | Proxies approved upstream registries |

## Preparation

### Permissions and environment

Prepare a project with a real build pipeline or a sample project representative of your team's services. Select a fixed commit and record the commit SHA. You need read access to group repositories, write access to test hosted repositories, and access to Nexus logs or storage metrics. If you lack Nexus admin rights, ask an administrator for blob store metrics, request logs, and cleanup settings; never use an admin account to run CI jobs.

Provision an ephemeral runner or a runner with isolated workspace and caches. For Docker, use an isolated daemon or disposable builder. Use a CI account with only read access on groups and minimal write access on assigned hosted repositories. Store tokens in the CI secret store. Never save tokens in Git, print environment variables to logs, or include credentials in handover worksheets.

Run the lab in dedicated test repositories or namespaces. Never attempt to overwrite real releases, clear production proxy caches, or run cleanup/compaction on production blob stores during this lab. To test overwrite-denial policies, create dedicated lab coordinates or tags.

### Record input parameters

Fill in the corresponding endpoints and environment variables. The variable names below are conventions for command examples:

```text
NEXUS_MAVEN_GROUP_URL=https://nexus.example.com/repository/maven-public/
NEXUS_MAVEN_HOSTED_URL=https://nexus.example.com/repository/maven-lab-releases/
NEXUS_NPM_GROUP_URL=https://nexus.example.com/repository/npm-all/
NEXUS_NPM_HOSTED_URL=https://nexus.example.com/repository/npm-lab/
NEXUS_DOCKER_GROUP=nexus.example.com:18443
NEXUS_DOCKER_HOSTED=nexus.example.com:18444
CI_COMMIT_SHA=<fixed-lab-commit>
```

Place usernames, passwords, and tokens in the CI secret store, such as `NEXUS_USERNAME`, `NEXUS_PASSWORD`, `NEXUS_NPM_TOKEN`, and `NEXUS_DOCKER_PASSWORD`. Do not enter real secrets into this document. Record Maven, npm, Node.js, Docker/BuildKit, and runner image versions because toolchain changes can alter build outputs.

## Part 1 — Establish a Baseline

Run the existing pipeline using the team's normal configuration without changing caches or repositories yet. Record:

- Commit, tool versions, runner, and pass/fail status.
- Total duration from job start until build and tests finish.
- Dependency installation time, build time, and publish time if applicable.
- Output artifact size, checksums, or digests if produced by the pipeline.
- Retrievable Nexus request counts and traffic metrics for the job.
- Cache state for Maven, npm, Docker, and BuildKit.

This run serves as the performance baseline for the current pipeline. A passing job alone does not prove dependencies were fetched through Nexus: runner caches may already have held all dependencies or images. Explicitly document existing caches so the baseline run is not mistaken for source verification.

## Part 2 — Verify Artifact Accuracy and Repository Permissions

### Verify read and write paths

Compare CI configuration against the agreed repository diagram. Dependency resolution steps must use group repositories; publishing steps must use the corresponding hosted repositories. Inspect both pipeline configuration and the effective configuration received by the tools.

For Maven, use a mirror pointing to the group in `settings.xml`. Minimal configuration example:

```xml
<settings>
  <mirrors>
    <mirror>
      <id>nexus-lab</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.com/repository/maven-public/</url>
    </mirror>
  </mirrors>
  <servers>
    <server>
      <id>nexus-lab</id>
      <username>${env.NEXUS_USERNAME}</username>
      <password>${env.NEXUS_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

The `id` in `server` matches the mirror's `id`. For npm, inspect `registry` and scoped registries in `.npmrc`; auth entries must match the endpoint hostname and path. For Docker, check every `FROM`, `pull`, and `push` command: base images should be pulled through the Docker group, while pipeline-built images must be pushed to Docker hosted. Logging into Nexus in a separate step does not guarantee subsequent commands automatically use that endpoint.

Inspect Nexus request logs or the admin UI to verify runner requests hit the intended repositories. Correlate timestamps, principals, artifact paths, and HTTP statuses against CI logs. If the proxy cache already holds the artifact, Nexus must still record the runner request even when no upstream fetch occurs.

### Verify least privilege and write policies

Using the lab CI account, perform the following checks:

1. Read an authorized dependency through the group repository.
2. Attempt to publish a test artifact to the designated hosted repository.
3. Attempt to write to the group repository using test coordinates or tags. The expected outcome is denial if the group is designed as read-only.
4. Test behavior when republishing the same release or test tag. Results must align with the team's release policy.

Maven releases should normally be protected against redeploys; snapshots may follow separate update rules. For npm and Docker, overwrite behavior depends on repository settings and release workflows. Do not assume every format shares the same immutability mechanism. If the registry does not prevent replacing a tag, the team must enforce controls such as restricted publish rights, versioned tags, digest recording, and pre-release checks.

Record which operations succeeded, which were denied, and which repository handled each request. If the CI account can delete, administer repositories, or write outside job scope, flag it as a finding to narrow permissions.

### Verify integrity

Select at least one input artifact and one output artifact for each ecosystem in use. Obtain checksums from an authoritative release source or a pipeline-generated manifest. For downloaded files, compute SHA-256 on the runner:

```bash
sha256sum path/to/artifact
```

Compare results against independently stored checksums. For Maven, record groupId/artifactId/version coordinates and the JAR or POM checksum. For npm, check `package-lock.json` and the `integrity` field, and record the actual resolved package version. For Docker, record the image reference along with the manifest digest; a bare tag can be repointed to different content depending on registry policy.

Never treat a checksum computed solely from the download step itself as independent proof of authenticity. Checksums validate integrity only when compared against expected values from a trusted source, such as verified release metadata, a signed build manifest, or an approved digest.

## Part 3 — Measure Build Reproducibility

### Pin inputs

Before rerunning, lock down factors that could alter output:

- Use the exact same commit and build configuration; document build variables that affect artifact contents.
- Explicitly declare dependency, plugin, and toolchain versions. Maven must check plugins, parent POMs, and BOMs; npm requires a committed lockfile; Dockerfiles should pin base images by digest when high reproducibility is required.
- Use fixed runner images and tool versions. Record CPU architecture, OS, and Docker/BuildKit versions if they affect output.
- Ensure builds do not pull unpinned dynamic inputs outside declared dependency channels, such as unversioned binary installer scripts.

Nexus provides centralized artifact distribution and a proxy cache; Nexus alone does not make builds reproducible. Reproducibility also depends on pinned dependencies, toolchains, build configurations, and inputs.

### Run on two clean environments

Provision two independent runners or two runs on ephemeral runners. Each run needs a fresh workspace, fresh local caches, and no imported Docker/BuildKit caches from prior runs. Allow runners to reach only Nexus and genuinely required internal services; block direct downloads from public registries within the lab scope. Nexus still needs upstream access for its proxies if an artifact is not yet cached.

For Maven, specify a dedicated local repository per run:

```bash
set -eu
: "${RUNNER_TEMP:?RUNNER_TEMP is required}"
: "${CI_JOB_ID:?CI_JOB_ID is required}"
MAVEN_REPO="${RUNNER_TEMP}/m2-${CI_JOB_ID}"
test ! -e "$MAVEN_REPO"
mvn -B -s ci/settings.xml \
  "-Dmaven.repo.local=${MAVEN_REPO}" clean verify
```

For npm, use `npm ci` against the lockfile with a fresh cache:

```bash
set -eu
: "${RUNNER_TEMP:?RUNNER_TEMP is required}"
: "${CI_JOB_ID:?CI_JOB_ID is required}"
NPM_CACHE="${RUNNER_TEMP}/npm-${CI_JOB_ID}"
test ! -e "$NPM_CACHE"
npm ci --cache "$NPM_CACHE" --prefer-online
```

Ensure the job's effective `.npmrc` points to the npm group. Example lab configuration:

```ini
registry=https://nexus.example.com/repository/npm-all/
//nexus.example.com/repository/npm-all/:_authToken=${NEXUS_NPM_TOKEN}
```

The auth path must match the registry hostname and path. If the pipeline uses pnpm, Yarn, or another tool, keep the project's actual package manager and give it a fresh cache; do not switch tools between the two comparison runs.

For Docker, use a fresh daemon/builder, reference base images through the Docker group, and disable layer caching for the evaluation run:

```bash
docker build --pull --no-cache \
  -t "$NEXUS_DOCKER_HOSTED/team/service:${CI_COMMIT_SHA}" .
```

This command illustrates building a fresh image; the Dockerfile must explicitly reference the Nexus registry in `FROM`. If the pipeline uses remote BuildKit caching, do not import that cache during the two test runs. When verifying publish, push the image to the test Docker hosted repository and record the returned digest.

### Compare outputs

For each run, save build logs, dependency lists, tool versions, artifact sizes, and SHA-256 checksums or OCI digests. Compare outputs between the two runs from the same commit.

| Result | Interpretation | Action |
|---|---|---|
| Identical checksums/digests | Output meets the tested reproducibility level | Save evidence and input configurations |
| Different checksums with logically equivalent content | Timestamps, metadata, file ordering, or build info may vary | Check reproducible-build settings and embedded metadata |
| Different dependencies or tool versions | Inputs were not fully pinned or runner configs differed | Pin versions, lockfiles, runner images, and plugins |
| Clean run cannot download artifacts | Issue with group, proxy, permissions, upstream, or network policy | Correlate CI logs, Nexus request logs, and proxy logs |
| Build succeeds with no Nexus requests | Unexpected cache or tool using a different endpoint | Check caches, lockfile URLs, mirrors, and all pull commands |

Not every artifact format produces byte-for-byte identical output by default. If your team requires byte-level reproducible builds, configure build tools to strip variable timestamps and metadata and freeze the environment. If only functional reproducibility is required, define explicit equivalence checks—such as identical dependency graphs, passing tests, and identical base image digests—rather than marking pass solely because the pipeline exited with code 0.

### Distinguish runner cache from Nexus cache

After the two clean-runner runs, execute one additional run on the same commit to observe performance when caches are warm. Record separately:

- Runner cache: Maven local repository, npm cache, Docker image/layer cache, and BuildKit cache.
- Nexus cache: artifacts already stored by proxy repositories on the Nexus server.
- Upstream: external registries or repositories Nexus proxies contact on a cache miss.

If a clean runner still sends requests to Nexus and builds successfully, that proves the distribution flow works. If Nexus does not re-fetch from upstream, the proxy cache served the artifact. Never clear a production proxy cache to force a cache miss. If you need to test cache-miss behavior, use a test proxy repository and an artifact not yet cached in that environment.

## Part 4 — Measure Operational Cost

### Collect metrics

Choose a measurement window long enough to span multiple pipelines and cleanup cycles, such as one week or one release cycle. For each job, record build duration, queue wait time, bytes downloaded from Nexus, bytes published, request counts, retry counts, and success status. For Nexus, record starting/ending blob store capacity, growth by repository or format if available in the admin UI, network traffic, CPU/RAM, and downtime.

Record backup metrics separately: backup size, retained copies, backup duration, and drill restore duration. If backups are stored in object storage or another region, include corresponding storage and data-transfer costs. Track staff hours spent troubleshooting, managing permissions, cleaning repositories, and performing maintenance.

| Cost category | Metrics to collect | Example measurement sources |
|---|---|---|
| Storage | Blob store size, daily/monthly growth, backup size | Nexus dashboard, storage and backup systems |
| Data transfer | Bytes from runners to Nexus, Nexus to upstream, published bytes | Network metrics, proxy logs, CI logs |
| Compute | CPU/RAM and uptime for Nexus; runner minutes per build | Nexus and CI monitoring |
| Operations | Admin hours, incident handling, upgrades, restore drills | Timesheets or operational logs |
| Reliability | Jobs failed due to Nexus, downtime, recovery time | CI history and incident records |

Do not double-count traffic for the same request across measurement points. For example, bytes transferred from Nexus to a runner and bytes fetched by Nexus from upstream are two distinct hops; both may incur cost, but each must be multiplied by its own unit rate.

### Estimate capacity and cost

Given blob store size measurements at two points in time, estimate monthly growth using:

\[
G_{month}=\frac{S_{end}-S_{start}}{D}\times 30
\]

Where \(S_{start}\) and \(S_{end}\) are capacities in the same unit, and \(D\) is the number of days between measurements. This is a linear estimate; revisit it around major releases, retention changes, or scheduled cleanups.

Estimate monthly cost using your organization's actual unit rates:

\[
C_{month}=S\times R_s+B_{out}\times R_{out}+B_{up}\times R_{up}+H_n\times R_n+H_r\times R_r+H_o\times R_o+C_{backup}
\]

Where:

- \(S\): average monthly storage capacity; \(R_s\): unit storage cost per GB-month.
- \(B_{out}\), \(B_{up}\): data transferred to runners and from Nexus to upstream; \(R_{out}\), \(R_{up}\): corresponding unit transfer rates.
- \(H_n\), \(H_r\): compute hours allocated to Nexus and runners; \(R_n\), \(R_r\): corresponding hourly rates.
- \(H_o\): operational labor hours; \(R_o\): hourly labor cost rate.
- \(C_{backup}\): backup, replication, and restore testing costs.

Unit rates may be zero or bundled into shared infrastructure. Document all assumptions and units; never use a single storage rate as a proxy for compute, egress, and labor. When comparing two configurations, use the same time window, same successful build count, and same cost allocation rules.

Also compute cost per successful build:

\[
C_{build}=\frac{C_{month}}{N_{successful\ builds}}
\]

To compare costs across project teams, allocate by storage, requests, transferred bytes, or job count depending on available telemetry. State the allocation methodology clearly so other teams interpret the results consistently.

### Evaluate retention and cleanup

Classify artifacts before setting retention policies:

- Published releases: retain per organizational traceability, rollback, and compliance requirements.
- Snapshots and test builds: may have shorter lifetimes, while keeping enough history for active branches and incident investigation.
- Proxy caches: apply policies matched to usage frequency, capacity, and upstream re-fetch availability.
- Docker images: specify handling of old tags, currently deployed digests, and rollback images.

In a test repository, preview the count and size of artifacts slated for cleanup under the proposed policy. Confirm that currently deployed or rollback versions are excluded from deletion. Once approved, run cleanup in the lab environment and re-measure storage. Some blob stores reclaim physical space only after the corresponding compaction task runs; check your Nexus version's status and documentation before concluding cleanup had no effect.

Do not delete artifacts merely to hit a storage target. Weigh storage savings against re-download cost, build time, loss of rollback capability, and compliance requirements. For proxies, overly short caches increase upstream fetches; overly long caches retain stale unused content. Base retention choices on actual usage telemetry.

## Results Worksheet

Fill in one row per run. Expand the table as needed for multiple jobs or artifact formats:

| Run | Commit | Runner cache | Outcome | Duration | Nexus bytes | SHA-256/digest | Notes |
|---|---|---|---|---:|---:|---|---|
| A — baseline |  | Current state |  |  |  |  |  |
| B — clean 1 |  | Empty |  |  |  |  |  |
| C — clean 2 |  | Empty |  |  |  |  |  |
| D — warm |  | Intentional |  |  |  |  |  |

Record additional operational metrics:

| Metric | Value | Unit/window | Source |
|---|---:|---|---|
| Starting blob store |  | GB |  |
| Ending blob store |  | GB |  |
| Estimated growth |  | GB/month |  |
| Backups and retention |  | GB, days |  |
| Data downloaded by runners from Nexus |  | GB |  |
| Data fetched by Nexus from upstream |  | GB |  |
| Compute time |  | hours |  |
| Operational labor hours |  | hours |  |
| Estimated monthly cost |  | currency/month |  |
| Cost per successful build |  | currency/build |  |

## Evaluation Criteria

Mark passing when corresponding evidence is attached. If a format is not used by the project, mark "not applicable" and state why.

- [ ] Maven, npm, and Docker (where applicable) resolve or pull through the proper Nexus group repository.
- [ ] Publishing targets designated hosted repositories; writes to groups or out-of-scope repositories are denied.
- [ ] Release, snapshot, and tag policies are tested with sample artifacts; overwrite behavior matches team rules.
- [ ] Checksums or digests are compared against expected values from a trusted source.
- [ ] Two clean-runner builds use the exact same commit, lockfiles, toolchains, and recorded input configs.
- [ ] Outputs of both runs are compared by checksum/digest or predefined equivalence criteria.
- [ ] Nexus request logs prove runners used Nexus; runner caches are not confused with proxy caches.
- [ ] Storage, data transfer, compute, backup, and labor metrics are collected over a defined window.
- [ ] Cost formula clearly states units, unit rates, and allocation method; cost per successful build is calculated when data is available.
- [ ] Retention and cleanup are reviewed in a test environment, including rollback impact checks.

A thorough assessment also documents measurement limitations. For example: missing per-repository logs prevent exact storage attribution; a single build run cannot establish reproducibility; lacking an independent expected checksum prevents proving origin authenticity. Note any missing telemetry and the owner or system needed to supply it.

## Post-Lab Conclusions and Action Items

From the worksheet, classify findings by impact and propose measurable actions. For instance: fix mirror or registry URLs if requests bypass Nexus; narrow permissions if CI can write to unnecessary repositories; pin dependencies and image digests if two builds used different inputs; tune retention if storage grows faster than forecast; or improve backups if restore duration exceeds team targets.

Every action item should have an owner, due date, before/after metrics, and a re-verification run on a clean runner. After making changes, rerun the same commit or test dataset to compare results. Archive CI logs, Nexus request logs, checksums/digests, blob store metrics, and cost tables with the run ID so results can be audited independently.

## Lab Environment Cleanup

After archiving evidence, remove test packages, images, tags, and lab accounts per your lab governance process. Revoke temporary tokens, stop disposable runners, and verify test repositories no longer hold unnecessary data. Do not delete logs or manifests serving as evidence. If the lab shares a blob store or repository, only authorized administrators should execute cleanup under approved policies.
