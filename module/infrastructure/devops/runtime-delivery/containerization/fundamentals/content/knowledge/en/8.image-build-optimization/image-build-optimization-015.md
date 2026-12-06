# Measuring Build Time and Verifying Optimizations with Identical Inputs

A change to a Dockerfile is genuinely beneficial only when its impact can be measured under comparable conditions. A faster build on one engineer's machine is not enough to conclude that layer organization, caching, build context, or multi-stage builds are optimized. Build duration is affected by base images, dependencies, networking, cache, builder, machine resources, and filesystem state. If those factors differ between two measurements, results easily mislead.

To verify an optimization, keep the input set and measurement environment constant, separate cold builds from warm builds, repeat measurements, record cache hits alongside per-step durations, and verify that the output image still meets requirements. This lets teams make decisions grounded in data rather than intuition.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; and practice building, distributing, and running images while managing networking, storage, resources, security, and the deployment lifecycle. Systematic build timing helps optimize image creation and maintain repeatable releases.

## 1. What Should Be Measured?

Total build time is an important metric, yet it does not explain why a build is fast or slow. A build might be fast because cache was reused, the context was smaller, dependencies were pre-cached, or the machine was lightly loaded. Collect additional metrics to see which part actually improved.

| Metric | Meaning | How to Use |
|---|---|---|
| Total build time | Elapsed time from build start to command completion | Compare overall experience under identical conditions |
| Per-step duration | Time spent in `COPY`, `RUN`, dependency download, compile, and export | Identify the slowest steps |
| Cache hit/miss | Which steps were reused or re-executed | Evaluate cache effectiveness and invalidation scope |
| Build context size | Data sent or prepared for the builder | Assess impact of `.dockerignore` and context changes |
| Downloaded data | Base images, packages, and dependencies fetched over the network | Separate CPU time from network wait time |
| Output image size | Logical size or storage size reported by tooling | Assess impact of multi-stage builds and file cleanup |
| Machine resources | CPU, RAM, I/O, and system load | Detect measurements skewed by resource contention |
| Artifact correctness | Tests, configuration, architecture, and image contents | Ensure optimization did not break the product |

Do not declare an optimization successful based on a single metric. For instance, a warm build might drop from minutes to seconds via caching while the cold build remains unchanged. That is a useful improvement for developer iteration, yet does not prove clean CI pipelines or fresh builders are optimized.

## 2. Why Use an Identical Input Set?

When comparing a Dockerfile before and after optimization, every input outside the change under test must stay constant. Otherwise, you cannot tell whether timing differences stem from the Dockerfile or another factor.

A baseline input specification should record:

- The same source snapshot or Git commit.
- The same set of files in the build context, aside from the context change being measured.
- The same base images pinned by digest.
- The same dependency versions and lockfiles.
- The same build arguments, build environment variables, and target stage.
- The same target platform, such as `linux/amd64` or `linux/arm64`.
- The same versions of Docker Engine, Buildx, BuildKit frontend, and builder driver.
- The same cache configuration, secret mounts, SSH mounts, and cache mounts.
- The same export method, such as both using `--load` or both pushing to a registry.
- The same CPU, RAM, disk, and network conditions.

For example, if the baseline references a base image by a mutable tag while the optimized candidate uses a pinned digest, the two builds might use different base contents. Similarly, if the lockfile changes between measurements, dependency install times are no longer a fair comparison.

### 2.1. Fixing the Source Snapshot

Pick a specific commit as the input set and keep that commit fixed across all measurements:

~~~bash
git rev-parse HEAD
git status --short
~~~

Record the commit hash and confirm a clean working tree, or document intentional local edits explicitly. When comparing two Dockerfiles, create two Dockerfile variants using the exact same source snapshot and application files. Do not let one branch include unrelated source changes.

You can generate an archive from a commit to keep the snapshot consistent:

~~~bash
git archive --format=tar HEAD -o source-input.tar
~~~

This archive locks Git-tracked files. If the build depends on untracked files, supply them in a controlled manner or document how they are provided. Do not use this archive if the build needs generated files outside Git that have not been prepared.

### 2.2. Pinning Base Images and Dependencies

Tags like major/minor versions can update over time. To compare two build configurations, use the same base image digest or the exact pre-pulled image. Application dependencies should be locked via lockfiles and critical packages explicitly versioned.

If the goal of the measurement is to evaluate updating a base image or dependency, that change itself is the variable under test. State it clearly in the report and do not conflate it with pure Dockerfile optimization measurements.

### 2.3. Same Platform and Output Type

Single-platform and multi-platform builds can have vastly different durations. Cross-compilation, QEMU emulation, pulling multiple base images, and creating multiple manifests all influence results. Always record the platform and keep it identical between baseline and candidate.

Similarly, building only in builder cache, building with `--load`, and building with `--push` perform different final work. Exporting, compressing, and uploading to a registry can dominate build time. Use the same output mode or measure export/push separately.

## 3. Distinguishing Cold Builds from Warm Builds

Caching drastically changes build times. Therefore, never mix cold-build and warm-build metrics into the same bucket.

### 3.1. Cold Build

A cold build simulates a builder with no matching layer cache for the input set. Required steps execute rather than pulling results from cache. This measurement helps evaluate:

- Time to install dependencies and compile from scratch.
- Impact of reducing files in the build context.
- Impact of multi-stage builds and `RUN` steps.
- Time to produce artifacts without layer cache.

You can pass `--no-cache` to skip reusing layer cache during a build:

~~~bash
docker build --no-cache --progress=plain -t example/app:cold .
~~~

With Buildx:

~~~bash
docker buildx build --no-cache --progress=plain --load -t example/app:cold .
~~~

`--no-cache` does not mean every data source is completely fresh. Base images may already exist locally, package managers or cache mounts may hold separate data, and the host filesystem still has I/O caches. To simulate a truly fresh builder, use a dedicated test builder with no imported cache and note the exact state of cache mounts. Do not wipe caches or builder data serving other workloads just to run a measurement.

### 3.2. Warm Build

A warm build measures a builder that already holds cache from a prior build. This reflects everyday developer iteration and pipelines with persistent caches.

Simple workflow:

1. Run one build to populate the cache.
2. Run again with the same inputs and the same builder.
3. Record elapsed time and steps marked as cached.
4. Repeat to assess consistency.

If every step is cached, subsequent runs can be very fast. However, that measures an unchanged state. Also measure controlled-change scenarios—for instance, editing only source code or only the lockfile—to see how far cache reuse holds.

### 3.3. Partially Cached Builds (Incremental Builds)

In real work, a change typically invalidates cache from one step onward. For instance, a Dockerfile copies the lockfile and installs dependencies before copying source. When source changes, dependency installation stays cached; when the lockfile changes, dependency installation reruns.

Include at least three scenarios:

| Scenario | Input Change | What to Measure |
|---|---|---|
| Cold build | No matching layer cache | Full build cost |
| Warm build, unchanged source | No input changes | Cost of full cache hits |
| Incremental build | Only a specific group of files changes | Cache invalidation scope and rebuild time |

Each scenario answers a different question. Never compare a candidate's warm build time against a baseline's cold build time.

## 4. Setting Up the Benchmark Environment

Before measuring, fix the builder and execution environment. BuildKit can run via different drivers; local builders, `docker-container` builders, and remote builders can differ in cache setup, CPU, RAM, networking, and storage.

Record basic environment details:

~~~bash
docker version
docker buildx version
docker buildx ls
docker info
~~~

In your report, record:

- Client, server, Buildx, and builder versions.
- Driver and selected builder name.
- OS, CPU architecture, and allocated CPUs.
- RAM, disk type, and filesystem storing cache.
- Build platform.
- Proxy, registry mirror, and network settings if relevant.
- State of layer cache, cache mounts, and base images.

### 4.1. Using the Same Builder

If the goal is comparing two Dockerfiles, use the same builder within the same time window and under identical resource limits. If you want to compare two builders or two machine types, that is a separate experiment: keep the Dockerfile and input set identical and vary only the builder.

Do not run multiple benchmarks concurrently on the same builder if they contend for CPU, I/O, or cache. Run sequentially or use isolated environments so one run does not skew another.

### 4.2. Controlling Network and Base Images

Base image and dependency download times vary by network, registry, mirrors, and rate limits. There are two ways to measure:

- **Build compute measurement:** pre-stage identical base images and needed dependencies, then measure build duration with minimal network variance.
- **End-to-end pipeline measurement:** includes pulling base images, downloading dependencies, and pushing artifacts; use the same registry, network region, and cache policy.

Neither measurement replaces the other. If the goal is shortening release pipeline duration, end-to-end timing matters. If evaluating a `RUN` step or layer structure, isolate network variance to observe actual execution cost.

### 4.3. Keeping Resources and Machine Load Stable

Do not measure the baseline on an idle machine and the candidate while heavy workloads run. Close unrelated tasks or use a dedicated runner. If CI enforces CPU/RAM limits, apply identical limits to both variants.

Note thermal throttling or CPU frequency scaling if benchmarking on hardware with dynamic clocks. On large builds, disk speed and free space can also impact timings noticeably.

## 5. Measuring Total Build Time

You can use BuildKit's plain progress log to observe individual steps and their durations:

~~~bash
docker buildx build --progress=plain --load -t example/app:baseline .
~~~

Detailed logs show which steps used cache, which actually ran, and which took longest. However, progress logs do not replace measuring total command wall-clock duration.

### 5.1. Measuring on Linux

On Linux, GNU `time` can record real elapsed time, CPU time, and peak memory usage:

~~~bash
/usr/bin/time -f 'elapsed=%e user=%U sys=%S max_rss_kb=%M' docker buildx build --progress=plain --load -t example/app:baseline .
~~~

Where:

- `elapsed` is wall-clock time from start to command completion.
- `user` is CPU time in user mode.
- `sys` is CPU time in kernel mode.
- `max_rss_kb` is the maximum resident memory used by the measured process as reported by `time`.

When using GNU `time`, verify the binary path and flag format available on your distribution. Some shells have a built-in `time` keyword with different output.

### 5.2. Measuring on Windows PowerShell

On Windows PowerShell, `Measure-Command` can measure elapsed wall-clock time:

~~~powershell
$result = Measure-Command {
    docker buildx build --progress=plain --load -t example/app:baseline .
}
$result.TotalSeconds
~~~

To save logs, redirect build output to a file and check the command's exit code. Never count a failed build as a successful measurement simply because `Measure-Command` still returns an elapsed time.

### 5.3. Recording Build Status and Output Digest

With Buildx, you can tell the builder to write build result metadata:

~~~bash
docker buildx build --progress=plain --metadata-file build-metadata.json --load -t example/app:baseline .
~~~

Metadata captures output details such as image digest in supported Buildx versions. It does not replace a total-time timer. Store it alongside logs, exit code, commit hash, build configuration, and other metrics to keep every measurement traceable.

## 6. Designing Baseline and Candidate Measurements

Suppose a team wants to test a change: moving dependency installation before `COPY` source so dependency caching survives source edits. Create two Dockerfile variants:

**Baseline**

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY . .
RUN npm ci --omit=dev
CMD ["node", "src/server.js"]
~~~

**Candidate**

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src/ ./src/
CMD ["node", "src/server.js"]
~~~

Test both variants with the exact same source snapshot, lockfile, base image, platform, and builder. The candidate assumes the app needs only the copied files; if the app requires extra configs or assets, include them in the right `COPY` step. Never compare a faster build time if the candidate accidentally omitted required files or build steps.

### 6.1. Sharing the Build Context

Place both Dockerfiles side by side in the repository and select them with `-f`:

~~~bash
docker buildx build -f Dockerfile.baseline --progress=plain --load -t example/app:baseline .
docker buildx build -f Dockerfile.candidate --progress=plain --load -t example/app:candidate .
~~~

In both commands, the dot denotes the same build context. If per-Dockerfile ignore files exist, record their contents because effective file sets can differ. When measuring a `.dockerignore` optimization, the difference in transferred files is the variable under test; application files and source snapshot must still match.

### 6.2. Measuring Cold Builds Fairly

To measure cold builds, run both baseline and candidate with the same no-layer-cache setting, same pre-staged base image or pull policy, same export mode, and same platform. Alternate execution order to reduce bias from network variance and machine load.

Example:

~~~bash
docker buildx build --no-cache --progress=plain --load -f Dockerfile.baseline -t example/app:baseline .
docker buildx build --no-cache --progress=plain --load -f Dockerfile.candidate -t example/app:candidate .
~~~

If the build uses cache mounts, verify whether cache mounts persist across runs. `--no-cache` must not be assumed to wipe all builder or filesystem caches. When a fully cold comparison is needed, use a dedicated test builder or clear cache mounts in the benchmark environment in a controlled manner.

### 6.3. Measuring Warm Builds Fairly

For warm builds, each variant needs its own cache warmed by an initial build. Then run repeated measurements with identical inputs. Do not share tags or overwrite outputs if doing so alters cache state unexpectedly.

Example using separate tags:

~~~bash
docker buildx build --progress=plain --load -f Dockerfile.baseline -t example/app:baseline .
docker buildx build --progress=plain --load -f Dockerfile.candidate -t example/app:candidate .
~~~

After warming, rerun each command to measure cache hits. Record logs showing which steps were reused. To measure incremental builds, modify a well-defined file or group of files, apply that identical edit to both baseline and candidate, and re-measure.

## 7. Repeating Measurements and Summarizing Results

A single measurement can be skewed by background load, DNS, registry hiccups, I/O, or other processes. Repeat each scenario at least several times; for important benchmarks, run 5 to 10 iterations or more depending on variance.

Do not report only the fastest run. The fastest run often reflects unusually favorable conditions. Use the median as the primary central metric since it resists single outliers; you can supplement with mean, min, max, and spread.

Example results table:

| Variant | Mode | Run 1 | Run 2 | Run 3 | Run 4 | Run 5 | Median |
|---|---|---:|---:|---:|---:|---:|---:|
| Baseline | Cold | 180 s | 176 s | 188 s | 181 s | 179 s | 180 s |
| Candidate | Cold | 154 s | 151 s | 160 s | 156 s | 153 s | 154 s |
| Baseline | Warm | 12 s | 11 s | 13 s | 12 s | 12 s | 12 s |
| Candidate | Warm | 8 s | 8 s | 9 s | 8 s | 8 s | 8 s |

Numbers are illustrative examples. In real reports, specify units, builder configuration, input set, and iteration count.

### 7.1. Calculating Percentage Improvement

If baseline time is $T_b$ and candidate time is $T_c$, percentage time reduction can be calculated as:

\[
\text{Time reduction (\%)} = \frac{T_b - T_c}{T_b} \times 100
\]

With the cold build example, baseline 180 seconds and candidate 154 seconds:

\[
\frac{180 - 154}{180} \times 100 \approx 14.4\%
\]

The candidate reduces cold build time by roughly 14.4% in this illustrative dataset. Do not report percentages alone; report absolute times as well so readers understand practical impact.

### 7.2. Accounting for Variance

If measurements fluctuate widely across runs, investigate before drawing conclusions. You may need to:

- Increase iteration count.
- Rerun on a dedicated runner.
- Separate dependency pull time from build time.
- Check CPU throttling, I/O, and free disk space.
- Verify caches are in identical states.
- Interleave baseline and candidate runs rather than running all baseline iterations before all candidate iterations.

When variance exceeds the observed improvement, results are not strong enough to confirm an optimization.

## 8. Verifying Caching and Individual Build Steps

Total time gives the end result, while detailed logs explain why. With BuildKit, use plain progress to inspect steps:

~~~bash
docker buildx build --progress=plain --load -t example/app:measure .
~~~

Observe:

- Which steps show `CACHED`.
- Which `RUN` steps actually execute.
- Which `COPY` steps are invalidated by changed input files.
- Time spent pulling base images and dependencies.
- Time spent compiling, packaging, and exporting.
- Reported size of transferred or processed context.

If a candidate is meant to optimize caching yet logs show dependency installation rerunning when only source changed, check `COPY` ordering, lockfiles, build arguments, and referenced files.

### 8.1. Testing Incremental Builds

To verify caching across common cases, create controlled input variations:

| Test | Changed File | Expected Verification |
|---|---|---|
| Source-only edit | One file inside `src` | Dependency installation stays cached |
| Lockfile edit | `package-lock.json` or matching lockfile | Dependency installation must rerun |
| Build argument edit | An `ARG` affecting a build step | Steps depending on that `ARG` may need to rerun |
| Base image update | `FROM` digest changes | Downstream steps may need rebuilding |
| Config file edit | A separately copied file | Only steps depending on that file invalidate |

Apply equivalent changes to both baseline and candidate. Never change source code between the two variants, and do not use random files in place of controlled edits.

### 8.2. Viewing Layer History and Sizes

Use these commands to inspect image structure:

~~~bash
docker history --no-trunc example/app:measure
docker image ls
docker system df -v
~~~

`docker history` shows build steps and reported layer sizes. `docker system df -v` distinguishes shared and unique space as tracked by the engine. These metrics help explain results, though they are not direct build-time measurements.

If the goal is optimizing a multi-stage build, compare final images using the same output mode, confirm the final stage holds only required artifacts, and verify build tools did not leak into the runtime image.

## 9. Verifying Output Artifact Equivalence

Faster builds are meaningless if the image misses files, has wrong configs, or fails to run. After each candidate, verify output quality using the same test suite.

A minimal verification checklist can include:

1. Build finishes with exit code 0.
2. Image receives the right tag and its digest is recorded.
3. Image matches the target platform and architecture.
4. Required files, libraries, CA certificates, timezone data, or app assets are present.
5. Application starts and passes health checks.
6. Smoke or integration tests run against the built image.
7. User, entrypoint, command, port metadata, and filesystem permissions remain valid.
8. Vulnerability scanning and component checks show no unexpected policy regressions.

If an optimization changes packaging, test application behavior on the final image—not only whether the build stage succeeded. For example, a multi-stage build might forget to copy CA certificates or runtime config files.

### 9.1. Comparing Digests and Sizes

An image's digest changes whenever image content changes, including metadata changes. Thus, do not expect baseline and candidate digests to match when testing a Dockerfile change. Instead, confirm differences are intentional, record each result's digest, and compare content and behavior against chosen criteria.

Read image sizes using the same metric type. `docker image ls` usually reports logical layer size; `docker system df -v` shows shared and unique sizes. Compare using the same engine and reporting method without double-counting shared layers.

## 10. Measuring Build Context and .dockerignore Optimizations

When editing `.dockerignore`, distinguish working directory size from the data the builder actually receives. `du` or File Explorer measures the host directory without applying ignore rules. Plain `buildx` logs show the context transfer step and reported transfer size.

To verify:

1. Use the same source snapshot and Dockerfile.
2. Build with the baseline `.dockerignore` and record transferred context size.
3. Apply the candidate `.dockerignore` excluding only identified unneeded files.
4. Rebuild with the same builder, platform, output mode, and cache state.
5. Compare context size, preparation time, total time, and cache behavior.
6. Confirm `COPY`, `ADD`, and `RUN` bind mounts still receive all needed files.

If context shrinks while total build time stays nearly flat, most time may lie in dependency downloads or compilation. That is still an improvement in data transfer and input hygiene, though you should not claim large build-time reductions if metrics do not support it.

## 11. Measuring RUN and Multi-Stage Optimizations

For `RUN` optimizations, state the goal clearly:

- Combine package install and cache cleanup in one `RUN` to avoid storing temporary files in layers.
- Order `COPY` so dependency caches stay valid when source changes.
- Use BuildKit cache mounts to reuse downloaded packages.
- Use secret or SSH mounts to supply credentials without baking them into layers.
- Move compilers and build tools to separate stages and copy only artifacts to the runtime stage.

Measure each goal with matching metrics. For example, cache mounts reduce dependency download time in subsequent builds yet do not necessarily shrink the image. Multi-stage builds shrink runtime images, yet cold builds can take slightly longer due to running an extra compilation stage. Combining `RUN` steps avoids layers holding temp files yet does not necessarily speed up builds.

Do not bundle many major changes into one candidate if you want to isolate what caused an improvement. Create sequential candidates, changing one related group at a time and recording each impact separately.

## 12. Benchmark Report Template

A report can follow this structure:

~~~text
Goal:
  Example: reduce incremental build time when source changes

Inputs:
  Git commit:
  Build context:
  Dockerfile:
  Base image and digest:
  Lockfile/dependencies:
  Build arguments:
  Platform:

Environment:
  Docker Engine:
  Buildx/BuildKit:
  Builder driver:
  CPU/RAM:
  Storage:
  Network/registry:

Measurement Mode:
  Cold / Warm / Incremental:
  Layer cache:
  Cache mount:
  Iteration count:
  Output mode:

Results:
  Baseline median time:
  Candidate median time:
  Percentage change:
  Context size:
  Cache hit/miss:
  Image size:
  Shared/unique size:

Verification:
  Build exit code:
  Smoke/integration tests:
  Platform:
  Digest:
  Security checks:

Conclusion:
  Measured improvements:
  Trade-offs:
  Measurement limitations:
~~~

This template helps others reproduce measurements and understand the conditions behind conclusions. Store build logs, metadata, commit hash, and result tables together in the project's artifact archive.

## 13. Common Benchmarking Mistakes

**Comparing a cold build to a warm build.** Caching alters build time dramatically. Separate measurement modes and enforce identical cache policies.

**Using mutable base image tags.** Two runs can receive different underlying images. Pin digests or explicitly treat base image updates as the variable under test.

**Changing source and Dockerfile simultaneously.** You cannot isolate which change drove the improvement. Hold the source snapshot constant and change one targeted group at a time.

**Running baseline and candidate on differently specced hosts.** CPU, RAM, disk, network, and builder differences skew results. Use identical environments or design a separate machine-comparison test.

**Measuring only once or reporting only the fastest run.** Single runs are noisy. Repeat measurements and report the median and variance.

**Claiming `--no-cache` yields a completely cold cache.** Cache mounts, local base images, and OS caches may persist. Document actual cache state clearly.

**Looking only at total build time.** You cannot tell whether time went into context, pull, `RUN`, compilation, or export. Use detailed logs and secondary metrics.

**Optimizing without testing the final image.** Smaller images or faster builds might omit runtime dependencies. Run smoke tests and inspect output configuration.

**Comparing different output modes.** `--load`, `--push`, compression, and multi-platform builds incur different costs. Keep output modes identical or measure phases separately.

## 14. Verifying Optimizations in CI

A pipeline can follow these steps:

1. Select a source commit and record base image digests.
2. Prepare a consistent runner, builder, and platform.
3. Fetch or initialize cache per defined policy.
4. Build baseline and candidate with identical inputs.
5. Capture plain logs, total elapsed time, metadata, and cache status.
6. Run smoke tests or test suites on the candidate image.
7. Collect context size, image size, shared/unique size, and cache usage.
8. Compute median and percentage change over multiple iterations.
9. Compare against pre-defined acceptance thresholds.
10. Store results alongside commit, digest, and builder config for traceability.

For everyday pipelines, record build duration per run and track trends rather than running expensive multi-iteration benchmarks on every commit. When modifying Dockerfiles, builders, or cache policies, run controlled benchmarks to confirm impact. Base alert thresholds on your project's own historical data; do not apply one universal time limit to every application.

## 15. Principles for Drawing Conclusions

An optimization is validated when measurements are repeatable, inputs and conditions are documented, target metrics improve, and the output image remains valid. If the goal is reducing incremental build time, prove expensive steps stay cached on source-only edits. If the goal is reducing cold build time, measure under equivalent cache conditions. If the goal is shrinking image size, inspect unique size and runtime image contents rather than merely summing logical layer sizes.

Always report both benefits and trade-offs. A candidate might build faster yet produce a larger image, or yield a smaller image while taking longer on cold builds. Final decisions should align with pipeline priorities, build frequency, registry costs, rollout speed, and operational needs.

By keeping inputs identical, separating cold/warm/incremental builds, repeating measurements, and verifying artifacts, teams can accurately evaluate Dockerfile changes. This forms the foundation for verified build optimization and stable container release workflows.
