# Configuring Clone Depth, Runtime Limits, and Step Resources in Bitbucket Pipelines

A pipeline can run slowly because it **fetches too much Git history**, fail because it **hits a timeout**, or get terminated because it **runs out of memory**. Conversely, raising resources and timeouts indiscriminately inflates CI/CD cost, masks performance regressions, and makes reviewers wait longer before reviewing a pull request (PR). Bitbucket Cloud lets you tune three critical groups of parameters in `bitbucket-pipelines.yml`: **`clone.depth`**, **`max-time`**, and **`size`**.

This lesson belongs to the **Advanced Pipelines** chapter of the **COLLABORATION_BITBUCKET** module. Across team collaboration workflows involving workspaces, Git repositories, branches, pull requests, code reviews, and merge checks, runtime optimization delivers faster test feedback while still ensuring the right commit, adequate Git history, sufficient resources for checks, and safe releases. These techniques also interact with self-hosted Bitbucket Pipelines runners, service containers, and build status reporting.

> **Scope:** Applies to **Bitbucket Cloud**, not automatically equivalent to Bitbucket Data Center. Resource values, plan entitlements, and runner capabilities reflect Atlassian documentation at the time of writing; verify current docs and workspace settings before production use. Repository names, branches, measurements, and commands are illustrative.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why Bitbucket Pipelines defaults to **shallow clones** and the implications of limited Git history.
2. Configure `clone.depth` as a positive integer or `full`, at the **global YAML level** or **step level**.
3. Know when to use `clone.enabled: false`, when Git LFS is needed, and the special behavior of **pull-request pipelines**.
4. Set `max-time` globally or per step and distinguish **execution timeout** from **waiting in a runner queue**.
5. Choose `size: 1x/2x/4x/...` based on CPU, RAM, disk volume, build minutes, and plan limits.
6. Calculate remaining RAM for the **build container** after subtracting **service containers**.
7. Author a `bitbucket-pipelines.yml` combining fast steps, a step needing full history, and a heavy build step.
8. Diagnose missing commits, broken `git describe`, timeouts, out-of-memory errors, and rising build costs.
9. Evaluate optimizations based on **measured execution time**, reliability, test coverage, and access permissions.

## 2. Understanding the Three Tuning Knobs on a Step

| Option | What does it tune? | Bitbucket Cloud default | What changing it will not fix automatically? |
| --- | --- | --- | --- |
| `clone.depth` | Number of Git history commits cloned during setup. | **50 commits** | Adds no tests, grants no extra RAM, and cannot fetch commits deleted from remote. |
| `max-time` | Maximum execution time limit for **one step**, in minutes. | **120 minutes/step** | Does not speed up commands; only changes the termination threshold. |
| `size` | Compute/RAM/disk resource tier allocated to the step per environment. | **`1x`** | Does not automatically raise limits of individually configured service containers. |

Common trait: `clone.depth`, `max-time`, and `size` can all be configured **globally** and/or **per step**, though their YAML placement **differs**:

```yaml
# File-wide level: applies as default to eligible steps.
clone:
  depth: 20

options:
  max-time: 30
  size: 1x

pipelines:
  default:
    - step:
        name: A heavier step
        clone:
          depth: full
        max-time: 45
        size: 2x
        script:
          - git log -1 --oneline
```

`clone:` sits at the **YAML root** or **inside a step**. By contrast, global `max-time` and `size` go inside **`options:`**, whereas step-level overrides sit **directly under `step:`**. Step-level values override global defaults where supported.

Each step runs in an isolated context; having the first step perform a full clone does not give later steps the full `.git` directory automatically. If steps must pass generated files, use **artifacts** or an appropriate mechanism rather than relying on the previous step's container/memory.

## 3. Clone Depth and Shallow Clones

A **Git shallow clone** fetches only a recent slice of commit history. On Bitbucket Pipelines Cloud, when unconfigured, the default depth is **50 commits**. This is usually sensible for steps installing dependencies, linting, building, or running unit tests that only need the current commit's source tree.

### Which Values Can `depth` Take?

| Configuration | Meaning | When to consider |
| --- | --- | --- |
| Omit `clone.depth` | Uses default 50 commits. | Routine builds and tests. |
| `depth: 1` | Fetches very shallow history near the running ref. | Simple jobs needing only current files; verify all Git commands in scripts. |
| `depth: 20` | Fetches up to roughly 20 commits per clone mechanics. | Trim data vs. default while keeping modest recent history. |
| `depth: 100` | Allows deeper history. | Checks comparing against recent baseline commits. |
| `depth: full` | Fetches full history available from remote during clone. | Tag-based versioning, deep history audits, or tools requiring full history. |

`depth` accepts a **positive integer** or the string `full`; never use `0`, negative numbers, `all`, `infinite`, or a string like `"100 commits"`. Depth measures **Git commit history**, not file count, RAM, or directory depth.

### What Happens to History?

```text
Full history:      A--B--C--D--E--F--G--H  (HEAD)
Shallow depth=3:                    F--G--H  (HEAD)
```

This is a simplified illustration; real Git graphs contain branches and merges with more nuanced truncation. A shallow clone typically suffices to build code at `H`, whereas operations needing commit `A` or older tags can fail.

### Inspecting Clone State Inside a Step

```bash
git rev-parse --is-shallow-repository
git rev-parse --short HEAD
git log --oneline -5
git rev-list --count HEAD
```

If the first command prints `true`, the repository is shallow. `git rev-list --count HEAD` counts **only commits visible in the shallow clone reachable from HEAD**, not the repository's true total commits on the server. Never use that output to claim a repository only has 20 commits total when cloned with depth 20.

### What Works Best with Shallow Clones?

- Running linters, formatters, and unit tests independent of old history.
- Building/compiling checked-out sources without computing versions via `git describe`.
- Inspecting current files, dependencies, and static analysis needing no distant merge-base.
- Jobs optimizing "Build Setup" duration in repositories with huge Git histories.

Conversely, commands relying on tags, `git merge-base`, long-range diffs, automated changelogs, semantic versioning, or pushing history to external remotes must be audited before lowering depth.

## 4. Global and Per-Step Clone Depth Configuration

### 4.1. Lowering Depth for Normal Steps

```yaml
image: node:22

clone:
  depth: 20

pipelines:
  default:
    - step:
        name: Quick unit tests
        script:
          - npm ci
          - npm test
```

This assumes a Node.js repo with `package-lock.json` and a `test` script. Root `clone.depth: 20` sets a shallow depth of 20 by default for eligible steps.

### 4.2. Giving One Step Full History

```yaml
image: node:22

clone:
  depth: 20

pipelines:
  default:
    - step:
        name: Unit tests
        script:
          - npm ci
          - npm test
    - step:
        name: Version metadata
        clone:
          depth: full
        script:
          - git rev-parse --is-shallow-repository
          - git describe --tags --always
```

`Unit tests` stays shallow, while only `Version metadata` performs a full clone. `git describe --tags --always` is illustrative; if no tags exist in fetched history, it falls back to a commit hash. Generating production release versions also requires tag conventions, protected release branches, and commit verification.

**Trade-off:** `depth: full` increases transfer time, network traffic, and disk usage, especially in monorepos with long histories. Avoid switching **every step** to `full` just because one step builds a changelog.

### 4.3. Disabling Git Clone on Steps Not Using Source Code

```yaml
pipelines:
  custom:
    metadata-only:
      - step:
          name: Print non-sensitive pipeline metadata
          clone:
            enabled: false
          script:
            - echo "A metadata-only step"
            - printf 'commit=%s\n' "$BITBUCKET_COMMIT"
```

`clone.enabled: false` skips cloning at step startup. Use it for jobs that do not read repository files—such as querying API metadata or sending notifications via authorized integrations. Never disable clone on steps needing `package.json`, `Dockerfile`, source code, Git history, or scripts stored in the repo.

### 4.4. LFS Relates to Clone, Not Depth

Bitbucket supports `clone.lfs: true` to pull Git LFS objects during clone. `lfs` defaults to `false`; shallow cloning alone does not determine whether Git LFS assets are downloaded.

```yaml
pipelines:
  default:
    - step:
        name: Build assets that need Git LFS
        clone:
          depth: 20
          lfs: true
        script:
          - echo "Only enable LFS when the build actually needs large assets"
```

Downloading large LFS objects can significantly lengthen setup time. If only certain steps require LFS files, enable it on **those steps** or fetch selectively per official docs. Never set `skip-ssl-verify: true` casually to bypass certificate errors: it applies only to supported self-hosted runner setups, and skipping TLS verification creates security risk.

## 5. When Clone Depth Breaks Git Commands and the PR Pipeline Exception

### Operations Often Needing Deeper History

| Task | Risk when clone is too shallow | Solution |
| --- | --- | --- |
| `git describe --tags` for versioning | Expected tag or ancestor missing from visible history. | Use `depth: full` on the versioning step and verify real tags/commits. |
| `git merge-base` and `git diff A...B` | Cannot compute merge-base due to missing history. | Increase depth, fetch needed refs explicitly, or use full clone on analysis step. |
| Generating changelogs from past release tags | Commits between releases are absent. | Full history on changelog step; verify release refs. |
| Pushing to an external Git remote | Target remote rejects shallow history with `shallow update not allowed`. | Verify push direction, consider full clone and least-privilege write rights. |
| Rerunning an old commit's build | Commit no longer reachable or hidden by shallow depth. | Distinguish shallow depth from force-pushed/deleted commits; full clone cannot recover deleted commits. |

### Important Exception: `pull-requests` Pipelines

Per Atlassian support docs, **configured clone depth may not apply to pull-request pipelines**. During Build Setup, Bitbucket creates the test context by **merging the destination branch into the source branch** to simulate post-merge code. Fetching both branches requires sufficient history, so PR pipeline clones may ignore your configured `depth`.

Therefore:

- Do not assume YAML `clone.depth` is broken across all pipelines based only on a PR pipeline run.
- Compare **Build Setup logs** between a **branch pipeline** and a **PR pipeline** in a test repository.
- Do not force `git fetch --depth=1` inside a PR pipeline just for "speed" if it strips refs needed for merging or conflict checks.
- Ensure the PR tests against the **intended destination branch**; clone depth never replaces code reviews or merge checks.

**Key takeaway:** Limiting depth shrinks downloaded history—it **does not** alter which commit is built or change the PR's source or destination branches.

## 6. Configuring Execution Timeouts with `max-time`

`max-time` sets **the time limit for a single step in minutes**. Bitbucket Cloud defaults to **120 minutes per step** and, per the configuration reference, accepts an integer from **1 to 720**. This limit applies **per step**, not as a 120-minute cap for the entire pipeline.

### Setting Globally for the Pipeline

```yaml
options:
  max-time: 30

pipelines:
  default:
    - step:
        name: Unit tests
        script:
          - echo "Run tests here"
    - step:
        name: Build
        script:
          - echo "Build here"
```

With `options.max-time: 30`, each step receives a 30-minute limit unless overridden. Two sequential steps can sum to more than 30 minutes total; `max-time` is not a whole-workflow budget.

### Overriding for a Slower Step

```yaml
options:
  max-time: 20

pipelines:
  default:
    - step:
        name: Fast checks
        max-time: 8
        script:
          - echo "Fast unit tests"
    - step:
        name: Integration tests
        max-time: 60
        script:
          - echo "Potentially longer integration tests"
```

Here `Fast checks` gets up to 8 minutes and `Integration tests` gets up to 60 minutes. These `echo` lines demonstrate syntax only rather than running real tests. Replace them with real repository scripts and calibrate timeouts from actual run durations.

### Why Not Set 720 Minutes on Every Step?

- A hung test, prompt waiting on stdin, or stalled external service takes hours to fail.
- PR reviewers wait longer for feedback, CI queues back up, and billed minutes accumulate.
- Huge timeouts hide performance regressions or environment bugs instead of fixing them.
- Runner, queue, quota, or external service timeouts may still trigger sooner or differently than `max-time`.

Start from **measured durations**: if the last 20 runs show a p95 around 6 minutes, consider a 10–12 minute limit rather than 120 minutes after accounting for load variance. Those numbers are **internal design examples**, not rigid Atlassian prescriptions.

### Interactive Session Time Counting

For supported remote access features, Atlassian notes that both **waiting at `remote-access`** and active remote session time count toward `max-time`. Never use remote debugging as a way to keep a step alive indefinitely.

## 7. Configuring Resources with `size`

On **Bitbucket Cloud infrastructure**, `size` determines the build resource tier. `1x` is the default; `2x` adds RAM, while `4x` and higher tiers add CPU and disk space per current allocation tables.

### Resource Table per Atlassian Documentation

| `size` | Allocated CPU | Total RAM for step and services | Volume size |
| --- | ---: | ---: | ---: |
| `1x` | 2 vCPU | 4 GB | 64 GB |
| `2x` | 4 vCPU | 8 GB | 64 GB |
| `4x` | 8 vCPU | 16 GB | 256 GB |
| `8x` | 16 vCPU | 32 GB | 256 GB |
| `16x` | 32 vCPU | 64 GB | 256 GB |
| `24x` | 48 vCPU | 96 GB | 256 GB |
| `32x` | 64 vCPU | 128 GB | 256 GB |

These numbers reflect **official tier allocations**, not a guarantee that every script saturates all CPUs or scales linearly. Documentation also notes shared CPU at smaller sizes vs. dedicated CPU guarantees at eligible higher sizes. **`4x` and above** are restricted by Atlassian to paid plans such as Standard/Premium; verify quotas and workspace plan before selecting them.

### Global Configuration

```yaml
options:
  size: 2x

pipelines:
  default:
    - step:
        name: Build with 2x resources
        script:
          - echo "Use the configured resources"
```

### Increasing Size Only on Steps That Need It

```yaml
options:
  size: 1x

pipelines:
  default:
    - step:
        name: Lint on 1x
        script:
          - echo "Fast lint"
    - step:
        name: Heavy compile on 2x
        size: 2x
        script:
          - echo "Heavy compilation"
```

Do not bump the entire workflow to `4x` just because one compilation step runs out of RAM. Match resources **to the root cause** and re-measure afterward.

## 8. Step Resources vs. Service Container Resources

A step may run alongside a **database**, **Redis**, or **Docker service**. RAM granted by `size` is shared between the **build container** running `script` and all **service containers**—not all 8 GB of `size: 2x` goes exclusively to Node/Python/Java.

Per Atlassian documentation:

- On `1x`, total default RAM is **4096 MB**.
- On `2x`, total RAM is **8192 MB**.
- A service container typically defaults to **1024 MB**, though its memory can be tuned individually.
- The build container requires **at least 1024 MB** for commands and overhead.
- Services plus the build container **must not exceed** the step's total RAM.

### Memory Allocation Math

Suppose a `1x` step runs:

```text
Total step RAM:               4096 MB
PostgreSQL service:           1024 MB
Docker service:               1024 MB
Remaining RAM for build:      2048 MB
```

If a Java build needs 3 GB of RAM, raising `max-time` from 30 to 120 minutes **will not fix OOM**. Measure heap usage and service memory, then decide whether to raise `size`, trim RAM consumption, or split work.

### Example Giving a Database Custom RAM

```yaml
image: node:22

definitions:
  services:
    postgres:
      image: postgres:16
      memory: 2048
      variables:
        POSTGRES_DB: integration_test
        POSTGRES_USER: ci_runner
        POSTGRES_PASSWORD: $CI_POSTGRES_PASSWORD

pipelines:
  default:
    - step:
        name: Integration tests with database
        size: 2x
        max-time: 30
        services:
          - postgres
        script:
          - npm ci
          - npm run test:integration
```

This assumes the project defines `test:integration`, **`CI_POSTGRES_PASSWORD` is configured as a secured variable**, and tests connect to the started service. Out of `2x`'s 8192 MB, subtracting 2048 MB for PostgreSQL leaves roughly 6144 MB for the build and overhead if no other services run. In practice, add bounded startup/health checks because declaring a service does not mean it is immediately ready for connections.

**Docker services and pipes** also consume dedicated memory; `Container 'docker' exceeded memory limit` typically requires tuning **Docker service memory**, not just raising step `size`. Runners also handle resources differently: `size` does not scale hardware on **shell runners** (Windows PowerShell, macOS shell, Linux shell) which use host capacity; Docker self-hosted and Cloud runners follow their own resource rules.

## 9. Execution Time and Build-Minute Cost

Increasing `size` can improve throughput, but also multiplies **build-minute consumption**. Per Atlassian docs, `2x` uses a 2x multiplier, `4x` uses a 4x multiplier, and higher tiers apply corresponding multipliers.

A simple model:

\[
\text{Build minutes consumed} \approx
\text{Execution duration (minutes)} \times \text{Size multiplier}.
\]

| Example run | Actual step duration | Multiplier | Approximate build minutes |
| --- | ---: | ---: | ---: |
| `1x`, unoptimized | 12 min | 1 | 12 |
| `2x`, faster | 7 min | 2 | 14 |
| `4x`, very fast | 4 min | 4 | 16 |

These numbers are **hypothetical** to illustrate trade-offs, not real benchmarks or pricing quotes. `4x` can cut PR wait time while consuming more build minutes than `1x`. Real billing depends on plan allowances, rounding rules, Atlassian metering, and run frequency.

### When Does Increasing `size` Help?

- Heavy compilation, webpack/TypeScript bundling, or parallel test workers that actually saturate CPU/RAM.
- Steps hitting OOM in the **build container** after auditing service memory.
- Workloads needing temporary headroom to shorten review wait times.

### When Will Higher `size` Fail to Help?

- Dependency downloads bottlenecked by network or registry speed.
- Every run cloning huge Git histories or LFS objects.
- Tests waiting on external APIs, databases, or non-CPU/RAM timeouts.
- Single-threaded sequential scripts that cannot utilize extra cores.
- Failures caused by **Docker service memory limits** even when the build container has spare RAM.

**Best optimization:** eliminate unnecessary work and size resources from real telemetry—never bump `size` by guesswork.

## 10. Combined YAML Example: Clone Depth, `max-time`, and `size`

Suppose a Node.js repository has `package-lock.json`, `npm test`, and `npm run build`. Goals:

- Normal branches run fast tests with shallow Git history;
- `main` runs tests plus a **full-history** step for version metadata;
- Heavy build step on `main` gets extra RAM;
- A custom pipeline inspects metadata **without cloning source code**.

```yaml
image: node:22

# Shallow clone by default for eligible steps.
clone:
  depth: 20

# Defaults for all steps unless overridden.
options:
  max-time: 30
  size: 1x

pipelines:
  default:
    - step:
        name: Fast checks
        max-time: 12
        script:
          - node --version
          - npm ci
          - npm test

  branches:
    main:
      - step:
          name: Tests with full Git history
          clone:
            depth: full
          max-time: 30
          script:
            - git rev-parse --is-shallow-repository
            - git describe --tags --always
            - npm ci
            - npm test

      - step:
          name: Resource-heavy build
          size: 2x
          max-time: 45
          script:
            - npm ci
            - npm run build

  custom:
    show-pipeline-metadata:
      - step:
          name: Metadata only
          clone:
            enabled: false
          max-time: 5
          script:
            - printf 'commit=%s\n' "$BITBUCKET_COMMIT"
```

### Explaining Each Scope

| Component | Meaning | Notes |
| --- | --- | --- |
| Root `clone.depth: 20` | Routine steps fetch shallow history. | Does not apply identically across all PR pipeline scenarios. |
| `options.max-time: 30` | Default 30 minutes per step. | Steps with their own `max-time` override it. |
| `options.size: 1x` | Avoids over-provisioning every step. | Subject to current resource allocation table. |
| `default` / Fast checks | Simple tests on branches without explicit rules. | Does not cover every trigger type automatically. |
| `branches.main` / Full history | Fetches full history for `git describe`. | Increases clone time while preserving old tags. |
| `branches.main` / Heavy build | Only the build step bumps to `2x` and 45-minute timeout. | Still uses default clone depth 20; does not inherit full clone from previous step. |
| `custom.show-pipeline-metadata` | Custom-triggered without cloning code. | Does not run automatically on branch pushes. |

**Do not copy blindly:** Node version, scripts, and `main` must match the real repository. If the build needs outputs from an earlier step, declare `artifacts`. This template has no deployments, no secrets, and does not replace release approvals.

### What If a Step Needs Built Data Without Re-Cloning?

Bitbucket lets you pass artifacts from a producing step to a consuming step. For example, build once in step A, export `dist/**`, and have step B set `clone.enabled: false` while downloading the artifact to inspect the bundle—**if it needs neither source files nor Git metadata**. This is a useful optimization, provided workflow and artifact permissions are verified; never treat an artifact as a complete repository clone.

## 11. Measuring and Optimizing Before Raising Limits

### Breaking Down Stage Timings

In **Pipelines → select run → step → Build Setup / Build logs**, measure:

1. **Queue/wait:** step waiting for a compatible runner or concurrency slot.
2. **Build Setup:** Git clone, image pull, environment initialization.
3. **Script:** dependency install, compilation, testing, scanning.
4. **Artifact upload/download:** transferring configured outputs.
5. **Total duration and build minutes:** read directly from the run UI.

A step with `max-time: 30` should not be misread as "the script took 30 minutes" if most delay occurred in queuing, image pulls, or cloning. Separate timings per phase before deciding.

### Basic Measurements Inside Scripts

```bash
echo "Commit: $BITBUCKET_COMMIT"
git rev-parse --is-shallow-repository
git log -1 --oneline
du -sh .git

date -u
npm ci
date -u
npm test
date -u
```

These commands illustrate basic telemetry in Linux containers with `date`, `du`, and Git. Never print `env`, tokens, or private keys into logs for timing. For deeper precision, emit structured build metrics tagged with commit, branch, step `size`, clone depth, and outcome.

### Controlled Experiments

| Trial | Clone depth | `size` | `max-time` | What to compare |
| --- | --- | --- | --- | --- |
| A: Baseline | 50 (default) | `1x` | 120 (default) | Clone time, script time, pass/fail, build minutes. |
| B: Trimmed history | 20 | `1x` | 120 | Setup duration, Git/tag failures, correctness. |
| C: More resources | 20 | `2x` | 120 | CPU duration, OOM rate, build minutes, test outcome. |
| D: Tighter timeout | 20 | `1x` or `2x` | 15 or 30 | Faster detection of hung jobs without false timeouts? |
| E: Selective full history | `full` only where needed | Per step | Per step | Accurate Git tooling vs. acceptable setup increase? |

To avoid misleading conclusions, compare multiple runs on the same commit or comparable workloads, inspecting at least **median and p95**. Never lock in a config based on one lucky warm-cache or idle-runner run.

### Questions Before Tuning

- Is the bottleneck Git, network, dependency caching, CPU, memory, disk, or an external service?
- Do scripts genuinely need tags/history, or only the current source tree?
- Can heavy work be split into smaller steps or safe parallel branches?
- Did OOM happen in the **build container** or in a Docker/database service?
- Does the cost of a higher `size` outweigh the wall-clock savings?
- Could the change weaken PR verification or hide test failures?

## 12. Common Errors and Remedies

| Symptom | Likely cause to check | Remedy |
| --- | --- | --- |
| `git describe` misses expected tag | Shallow clone omitted older tags/commits, or tags unfetched. | Check `git rev-parse --is-shallow-repository`; consider `depth: full` on versioning step. |
| `git merge-base` fails | Base history or target branch missing from clone. | Verify refs, fetch needed branches, or raise depth deliberately. |
| `shallow update not allowed` pushing externally | Target remote rejects shallow history updates. | Verify push target/permissions; use full clone if authorized. |
| Rerunning old commit reports `commit could not be found` | Force-push deleted ref/commit, or shallow clone cannot reach it. | Distinguish the two; full clone cannot restore deleted remote commits. |
| Set `depth: 1` yet PR pipeline clones deeply | PR pipeline merges source/destination in Build Setup. | Expected behavior, not necessarily a YAML bug. |
| `Exceeded build time limit` | Step exceeded `max-time`, command hung, or ran too long. | Inspect per-command timings, fix bottleneck, raise timeout only if justified. |
| Timeout persists after adding RAM | Network/API stall, deadlock, hung test, or unready service. | Diagnose via logs rather than bumping `size`. |
| Build killed / exit code 137 | Potential OOM or SIGKILL; verify logs and metrics. | Inspect build and service memory usage; split workload or raise resources. |
| `Container 'docker' exceeded memory limit` | Docker service exceeded its own RAM limit. | Tune `definitions.services.docker.memory` within total step RAM. |
| Raised `size: 2x` yet database still fails | Service lacks dedicated RAM, still starting, or bad connection. | Check service-specific `memory`, logs, readiness, and env vars. |
| Adding `size: 4x` rejected by YAML | Workspace plan or runner type unsupported. | Check Standard/Premium plan and runner capabilities. |
| `size` does not scale shell runner hardware | Shell runners use self-managed host resources. | Adjust host capacity, runner settings, concurrency, and isolation. |
| Pipeline slow despite fast steps | Runner queue wait or too many concurrent builds. | Inspect queue wait, runner health/quotas, and duplicate triggers. |
| Build minutes jumped after "optimization" | Size multiplier outweighed runtime savings. | Compare total billed minutes vs. review latency before/after. |
| Disabled clone for speed; script lacks `package.json` | `clone.enabled: false` skips checking out code. | Disable clone only when repo files aren't needed or artifacts supply them. |

### Diagnostic Order

```text
1. Correct repository, branch/PR, commit SHA, and YAML in that commit?
2. Running on Bitbucket Cloud or a self-hosted runner (Docker/shell)?
3. Delay in queue, Build Setup, script, or artifacts?
4. Is clone shallow? Which commands genuinely require deep history?
5. Step-specific max-time or falling back to options/default?
6. Current size, allowed CPU/RAM/disk, and workspace quotas?
7. Build container, Docker service, or DB service running out of RAM?
8. Do tests and merge checks pass on the latest commit?
9. Change one knob, measure multiple runs, then finalize config.
```

## 13. Self-Hosted Runner Notes and Reliability

Bitbucket Cloud supports **Cloud-hosted steps** alongside various **self-hosted runners**. The same YAML behaves differently when a step specifies `runs-on`:

```yaml
pipelines:
  default:
    - step:
        name: Linux Docker self-hosted example
        runs-on:
          - self.hosted
          - linux
        clone:
          depth: 20
        max-time: 30
        script:
          - echo "Run on a matching trusted runner"
```

Use this only if your organization has registered runners with **those exact labels** and authorized you to use them. Steps wait for a matching online runner or fail when none are available per current policy.

- **Linux Docker self-hosted:** `size` and memory allocations follow runner rules; check host limits and runner ceilings.
- **Linux shell, Windows PowerShell, macOS shell:** `size` does not provision extra physical CPU/RAM. Actual capacity depends on host hardware, concurrent jobs, and host administration.
- **Runner saturation:** increasing `max-time` does not add runners or drain queues. Monitor runner count, labels, concurrency, and throughput.
- **Security:** self-hosted runners can reach internal networks, host filesystems, and local credentials; run only trusted code, enforce permissions, and keep production secrets out of arbitrary PRs.
- **Monitoring:** distinguish disconnected runners, full host disks, and OOMs from script failures.

Resource tuning aims for **stability and reproducibility**, not raw speed alone. For repositories accepting fork PRs or untrusted contributors, enforce strict policies before allowing jobs onto sensitive runners.

## 14. Team Case Study: Moving from Slow, Flaky CI to Evidence-Based Configuration

**Hypothetical scenario:** An API team configured `max-time: 120`, `size: 1x`, and default clone depth. PRs routinely took 30 minutes; integration tests intermittently OOM'd; and changelog steps needed release tags.

The team gathered telemetry:

| Step | Observed duration | Issue | Candidate change |
| --- | --- | --- | --- |
| Unit tests | 4–6 min | Mostly dependency installation. | Keep `1x`, test smaller clone depth + proper cache; `max-time: 12`. |
| Integration tests | 15–22 min | DB service + build container nearly exhausted RAM. | Measure both memory pools; test `2x` and explicit service memory; ~35 min timeout. |
| Release changelog | 2–8 min | `git describe` missed tags when shallow. | Set `clone.depth: full` on this step only; measure clone delta. |
| Artifact upload | 3–5 min | Oversized debug files. | Export only needed artifacts, trim size, use dedicated storage when appropriate. |

Improvement workflow:

1. Inspect logs to pinpoint **root causes** before raising size or timeouts.
2. Lower clone depth on unit tests where commands need no history; confirm identical test outcomes.
3. Raise `size` **only** on the integration step with proven RAM pressure; tune DB/Docker service memory explicitly.
4. Enable full clone **exclusively** on the changelog step; measure setup overhead added.
5. Set `max-time` to normal duration plus safe margin so hung jobs fail quickly.
6. Re-measure on the same commit/workload, comparing **p95, pass rate, OOMs, and build minutes**.
7. Submit YAML changes via PR with code reviews and merge checks like normal code.

**Right conclusion:** Optimization succeeds when reviewers receive reliable evidence faster at acceptable cost—not simply when YAML happens to say `depth: 1` or `size: 8x`.

## 15. Hands-On Lab

**Context:** Sandbox repository `acme-dev/orders-api-sandbox` on Bitbucket Cloud containing working unit tests and a script deriving version info from Git tags. If you lack a live sandbox repo, write the YAML and analyze the scenarios on paper; never modify production branches.

### Part A — Write the Configuration

1. Set `clone.depth: 20` at the YAML root.
2. Set global defaults `options.max-time: 30` and `options.size: 1x`.
3. Define step `Unit tests` with `max-time: 10`, using shallow clone.
4. Define step `Generate release metadata` with `clone.depth: full`.
5. Define step `Build` with `size: 2x` and `max-time: 45`, only if the build requires extra resources.
6. Define a custom pipeline/step needing no source code using `clone.enabled: false` to print `BITBUCKET_COMMIT`.
7. Verify scripts, image, branch name, and permissions match the repository before pushing.

### Part B — Predict the Outcomes

| Case | Question to answer |
| --- | --- |
| Default test step omits `clone` | What depth does it receive and from where? |
| Version step sets `depth: full` | Why might cloning take longer? |
| Build step sets `size: 2x` with 1024 MB PostgreSQL | How much RAM is split between build and service? |
| Lint step has `max-time: 8` and hangs for 10 minutes | What happens at timeout? |
| PR pipeline ignores configured depth | Why might Bitbucket fetch deeper history to merge the target branch? |
| Shell runner host only has 4 GB RAM | Does `size: 8x` give the host 32 GB? |
| Build takes 12 min on `1x` and 7 min on `2x` | Under the simple model, what are the build minutes for each? |
| Metadata step disables clone yet runs `git log` | Why does the command fail? |

### Part C — Measure and Record Telemetry

Pick **one sandbox branch** and at most two eligible test configs. Record:

```text
Commit SHA:
Pipeline / step type:
Runner type:
Clone depth:
Max-time:
Size:
Build Setup duration:
Script duration:
Build minutes:
Pass / fail:
Error type (if any):
```

Compare before/after results and write a concise summary stating: **where the bottleneck was, what changed, how much faster it ran, whether build minutes increased, and whether reliability changed**.

### Self-Check Questions

1. What is the default `clone.depth` commit count? How does `full` differ from `depth: 1`?
2. How does root `clone:` differ from step-level `clone:`?
3. Why can `git describe --tags` fail or omit tags on a shallow clone?
4. Why might a PR pipeline ignore the clone depth used by branch pipelines?
5. Is `max-time` in minutes or seconds? What are its default and documented bounds?
6. Is `max-time` a total pipeline limit or a per-step limit?
7. Does `size: 2x` give the build process all 8 GB exclusively when services are active?
8. On `Container 'docker' exceeded memory limit`, what should you check first?
9. How can bumping `1x` to `4x` affect build-minute consumption?
10. Why can `size` have no hardware effect on shell runners?
11. When is it appropriate to set `clone.enabled: false`?
12. Why can a faster step still be a bad optimization?

**Answer hints:** (1) 50; `full` fetches full history instead of one commit; (2) global default vs. per-step override; (3) missing tags/ancestors; (4) Build Setup merges source and destination branches; (5) minutes, 120 default and 1–720 per docs; (6) per step; (7) no, RAM is shared with services; (8) Docker service memory limit and total step RAM; (9) higher build-minute multiplier; (10) depends on host RAM/CPU; (11) jobs genuinely needing neither source code nor Git data; (12) may consume more billed minutes or skip critical checks.

## 16. Resource Change Checklist

- [ ] Editing the exact `bitbucket-pipelines.yml` on the intended branch and commit.
- [ ] `clone.depth` reduced only where steps do not rely on older Git history.
- [ ] Versioning/changelog steps verified against real tags and ancestors.
- [ ] Accounted for the **PR pipeline exception** before assuming depth takes effect everywhere.
- [ ] `clone.enabled: false` set only on steps independent of repository files.
- [ ] Git LFS enabled selectively only where large assets are required.
- [ ] `max-time` placed properly under `options` or `step`.
- [ ] Timeouts calibrated to p95 while still catching hung jobs promptly.
- [ ] `size` compatible with Bitbucket plan entitlements and runner type.
- [ ] Combined RAM of build container and all service containers fits step budget.
- [ ] Distinguished build-container OOMs from Docker/database service OOMs.
- [ ] Never used CPU/RAM bumps to mask script bugs, network hangs, or bloated test fixtures.
- [ ] Measured Build Setup, script, queue, and build minutes before and after.
- [ ] Kept secrets, sensitive logs, and deploy credentials out of untrusted PR jobs.
- [ ] Tests/scans and merge checks still pass on the **latest HEAD commit**.
- [ ] YAML changes code-reviewed and validated in a sandbox before production.

## 17. Official References

- [Atlassian — Git clone behavior](https://support.atlassian.com/bitbucket-cloud/docs/git-clone-behavior/): `clone.depth`, `full`, `enabled`, `lfs`, root vs. step clone settings.
- [Atlassian — Global options](https://support.atlassian.com/bitbucket-cloud/docs/global-options/): `options.max-time`, `options.size`, limits, and resource tables.
- [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): step syntax, `max-time`, `size`, runtime, and runners.
- [Atlassian — Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): YAML structure and property reference.
- [Atlassian — Databases and service containers](https://support.atlassian.com/bitbucket-cloud/docs/databases-and-service-containers/): RAM allocation between build container and services.
- [Atlassian — Cache and service container definitions](https://support.atlassian.com/bitbucket-cloud/docs/cache-and-service-container-definitions/): declaring `definitions.services.*.memory`.
- [Atlassian — Clone depth not applying for pull request pipelines](https://support.atlassian.com/bitbucket-cloud/kb/clone-depth-not-applying-for-pull-request-pipelines/): depth exception when Build Setup merges source and destination.
- [Atlassian — Exceeded build time limit](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-pipeline-is-failing-with-exceeded-build-time-limit-error/): diagnosing timeouts and adjusting `max-time`.
- [Atlassian — Docker service memory error](https://support.atlassian.com/bitbucket-cloud/kb/pipeline-build-failed-with-container-docker-exceeded-memory-limit-error/): causes and fixes for Docker service RAM limits.
- [Atlassian — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/): limitations and selection for self-hosted runners.
- [Atlassian — View your pipeline](https://support.atlassian.com/bitbucket-cloud/docs/view-your-pipeline/): statuses, logs, execution duration, and build minutes.

## Summary

To keep Bitbucket Pipelines **fast, reliable, and cost-effective**, set a **sufficiently shallow clone depth** for routine steps, reserve **`depth: full` selectively** for steps needing Git history, calibrate **`max-time` from real telemetry**, and raise **`size` only where evidence proves resource pressure**. Always remember step RAM is shared with service containers, larger sizes multiply build minutes, and PR pipelines use special clone mechanics to test merges. Above all, verify every optimization against **exact commits, timings, costs, and test/merge check outcomes** rather than judging by a green icon alone.
