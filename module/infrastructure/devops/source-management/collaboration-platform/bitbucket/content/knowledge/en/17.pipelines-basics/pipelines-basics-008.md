# Using Dependency Caches and Distinguishing Caches from Artifacts in Bitbucket Pipelines Cloud

> **Chapter:** Pipelines Basics  
> **Module:** `COLLABORATION_BITBUCKET` — learn how to organize team development collaboration on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security measures to manage code changes and releases across a team.  
> **Scope:** **Bitbucket Cloud**. This lesson focuses on **dependency cache** and **pipeline artifact** mechanisms, how to use them in `bitbucket-pipelines.yml`, their limits, and safety. Workspace/repository names, measured timings, and outputs in examples are hypothetical; practice only in a sandbox repository.

A team has a pipeline for `payment-api`: the first step runs `npm ci`, unit tests, and builds to `dist/`; the next step inspects and packages the result. Even though the first step shows success, the second step reports `dist/` does not exist. A developer proposes adding `caches: - node` to the first step to keep `dist/`. That solves **the wrong problem**.

In Bitbucket Pipelines, **caches** reduce the time spent fetching or rebuilding dependencies across runs. **Artifacts** transfer or store **outputs of a step** for use by subsequent steps in the pipeline run, or for authorized users to download during investigations. These two mechanisms differ in purpose, lifecycle, and reliability. Confusing them leads to slow pipelines, non-reproducible builds, shipping wrong files, lost artifacts, or exposed sensitive data.

**Principle:** Caches are for **speed**; artifacts are for **output handoff**. Neither replaces lockfiles, tests, permission controls, merge checks, or an official release repository.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how caches, artifacts, working directories, container images, package registries, and build statuses differ.
2. Identify which steps should cache downloaded data and which steps need artifacts to share files.
3. Use predefined caches like `node`, `pip`, `maven`, `gradle` and identify their corresponding paths.
4. Create custom caches in `definitions.caches`, reference them via `step.caches`, and use file-based cache keys.
5. Understand cache hits/misses, uploads after successful steps, the under-1 GB compressed limit, and ~7-day expiration.
6. Create shared artifacts using shorthand syntax and `artifacts.upload`/`download` syntax.
7. Distinguish `shared`, `scoped`, `test-reports`, `capture-on`, selective download, and artifact expiration.
8. Write YAML combining an npm dependency cache with a `dist/` artifact passed between two steps.
9. Investigate stale caches, wrong cache keys, missing artifacts, disabled downloads, and failures caused by parallel steps.
10. Use cold/warm run measurements to optimize build minutes without skipping tests or exposing secrets.

**Lab prerequisites:** A Bitbucket Cloud sandbox repository with Pipelines enabled; permission to commit config per branch/PR policy. Node.js examples require `package.json`, `package-lock.json`, `test`/`build` scripts, and a generated `dist/` directory. Without an app, use the dependency-free Alpine lab in Section 10.

## 2. Intuition: Caches Work Across Runs, Artifacts Work Between Steps

### 2.1. Caches Are for Subsequent Runs

```text
Pipeline run #101 — cache miss
   │
   ├── No saved ~/.npm found
   ├── npm ci downloads packages from registry
   ├── npm test succeeds
   └── ~/.npm cache is saved after step succeeds
                        │
                        ▼
Pipeline run #102 — cache hit
   │
   ├── Restore ~/.npm
   ├── npm ci reuses valid downloaded packages
   └── npm test must still run
```

Cached data may **not exist** on the first run, may be deleted, expire, or fail to match the key. A properly designed pipeline must **run correctly even without a cache**. Caches only optimize time and bandwidth.

### 2.2. Artifacts Hand Off Outputs Within a Single Pipeline Run

```text
Pipeline run #102
    │
    ├── Step A: Build
    │     ├── npm ci
    │     ├── npm run build → dist/
    │     └── Upload artifact "app-dist" from dist/
    │
    └── Step B: Inspect
          ├── Download artifact "app-dist"
          ├── test -d dist
          └── Verify package contents
```

Step B runs in **its own environment**. Without an artifact, `dist/` created by Step A **does not appear automatically**. Artifacts are not an appropriate substitute for download caches across future builds.

### 2.3. Quick Comparison Table

| Criterion | Cache | Artifact |
| --- | --- | --- |
| Primary question | "How do we avoid re-downloading/re-installing time-consuming data?" | "How do we pass files Step A created to Step B?" |
| Typical contents | npm/pip/Maven download stores | Binaries, `dist/`, JARs, logs, test reports |
| Lifecycle | Across pipeline runs while valid | Outputs of steps within **one run**, stored temporarily for retrieval |
| When absent | Build is slower but must still succeed | Downstream consumer missing files may fail |
| Creation/restoration | Cache path, key, and step status | Artifact upload/download and type |
| Reference expiration | Approximately **7 days** | **14 days** |
| Reference size limit | **Under 1 GB compressed** | **1 GB** per documentation |
| Inter-step sync | Not a guaranteed handoff mechanism | **Shared artifact** is designed for handoff |
| Long-term release storage | No | No, use a registry/object storage |
| Main risk | Stale/poisoned dependencies | Missing files, expiration, exposed secrets |

**Quick recall:** Speed up `npm ci` → **cache**. Pass `dist/` to check/deploy steps → **artifact**.

## 3. Why Does the Second Step Not See Files from the First Step?

Bitbucket Pipelines normally runs each **step** in an independent environment/container. Even if two steps use the same Docker image, they do not share temporary filesystem state directly.

```text
Git Repository
     │
     ▼
Pipeline run on commit abc123
     │
     ├── Step 1 / Container A
     │     npm ci
     │     npm run build
     │     dist/app.js is created
     │
     └── Step 2 / Container B
           Working directory is freshly provisioned
           Does not automatically contain dist/app.js
           Needs artifact from Step 1
```

Similarly, variables exported in the previous step's shell do not automatically become environment variables in the next step. For configuration, use pipeline variables; for output files, use artifacts; for dependency caches, use `caches`.

### 3.1. Five Easily Confused Data Groups

| Data | Source of Truth / Path |
| --- | --- |
| Source code | Git commit on Bitbucket Cloud |
| Runtime/toolchain | Container image or runner |
| Downloaded dependencies | Package registry and download cache |
| Build/test outputs | Shared/scoped/test-report artifacts |
| Stable release packages | Package registry, container registry, or object storage |

An artifact **built from the exact same commit** can still differ in contents if the toolchain or dependencies change. Record SHA, build run, and version/digest per release policy.

### 3.2. Do Not Cache Everything in the Working Tree

Caching the entire workspace can retain files from older commits, wrong-runtime binaries, logs with sensitive data, or untraceable outputs. Only cache directories that are **reproducible** and provide genuine time savings.

## 4. Predefined Caches in Bitbucket Cloud

Bitbucket Pipelines provides built-in cache names. Short configuration:

```yaml
image: node:22

pipelines:
  default:
    - step:
        caches:
          - node
        script:
          - npm install
          - npm test
```

Names published by Atlassian:

| Cache | Default Path | Ecosystem |
| --- | --- | --- |
| `node` | `node_modules` | Node.js |
| `pip` | `~/.cache/pip` | Python |
| `maven` | `~/.m2/repository` | Maven |
| `gradle` | `~/.gradle/caches` | Gradle |
| `ivy2` | `~/.ivy2/cache` | Ivy |
| `sbt` | `~/.sbt` | sbt, often paired with `ivy2` |
| `composer` | `~/.composer/cache` | PHP Composer |
| `dotnetcore` | `~/.nuget/packages` | .NET |
| `docker` | Docker layers on supported runtimes | Docker image builds |

**Note:** `gradlewrapper` is typically a **custom cache** defined by the project itself, not a built-in predefined cache. Actual paths also depend on tool configuration and the container's user/home directory.

### 4.1. `npm ci` and Predefined `node`

The predefined `node` cache preserves `node_modules`. However, `npm ci` **deletes the existing `node_modules`** before installing dependencies from the lockfile. Therefore, caching `node_modules` often adds little benefit in `npm ci` workflows.

A more common solution: cache the npm **download store** at `~/.npm`, while still running `npm ci` and unit tests. That custom cache example is shown below.

### 4.2. Docker Runtime v3 Exception

Atlassian explicitly notes the predefined Docker cache is **deprecated/unsupported in Pipelines Runtime v3**. Do not add `caches: - docker` expecting Docker layers to be reused automatically on Runtime v3. When optimizing Docker builds, consult Docker **Buildx cache backends** and verify your runner/registry environment.

## 5. Custom Caches: Targeting the Right Package Manager Directory

**`bitbucket-pipelines.yml` must sit at the repository root**. Custom caches are named under `definitions.caches`, then referenced by **each step** that wants to use them.

```yaml
image: node:22

definitions:
  caches:
    npm-downloads: ~/.npm

pipelines:
  default:
    - step:
        name: Install and test
        caches:
          - npm-downloads
        script:
          - npm ci --cache ~/.npm --prefer-offline
          - npm test
```

In this YAML:

- `definitions.caches.npm-downloads` declares where data is stored.
- `caches: - npm-downloads` selects the cache for the **current step**.
- `npm ci` installs real dependencies based on `package-lock.json`.
- `npm test` executes tests. Caching **never makes tests pass automatically**.
- If no cache exists yet, npm downloads packages from the valid registry.

### 5.1. Verifying Paths Inside the Container

If the package manager is configured to use another path, `~/.npm` may remain empty. In a sandbox:

```bash
npm config get cache
echo "$HOME"
ls -ld ~/.npm || true
```

Never print all environment variables, as that may expose credentials. If npm uses a different folder, update the cache path or install command so they match.

### 5.2. Distinct YAML Placement Locations

| Configuration | Effect |
| --- | --- |
| `definitions.caches` | Names/sets path/key for a cache |
| `step.caches` | Instructs the step to use a declared cache |
| `step.script` | Runs actual install/test/build commands |
| `step.artifacts` | Exports/imports output files, not dependency caches |

Do not confuse **defining a cache** with the cache actually **being used**. If unreferenced in a step or if commands write to a different path, the benefit is zero.

## 6. File-Based Cache Keys: Refreshing When Dependencies Change

Static caches declare only a directory. When dependencies change, Bitbucket may still restore an older cache whose contents no longer match. With file-based cache keys, Bitbucket derives the cache version from **hashes of listed files**.

### 6.1. Controlled Optimized npm Example

```yaml
image: node:22

definitions:
  caches:
    npm-downloads:
      key:
        files:
          - package-lock.json
      path: ~/.npm

pipelines:
  default:
    - step:
        name: Test with dependency cache
        caches:
          - npm-downloads
        script:
          - npm ci --cache ~/.npm --prefer-offline
          - npm test
```

**Cycle:**

1. Pipelines reads `package-lock.json` from the running branch/commit revision.
2. Computes the hash of the key files.
3. If that cache version exists, restores `~/.npm`.
4. `npm ci` installs dependencies and verifies lockfile consistency.
5. Only a succeeding step qualifies to save the cache.
6. When `package-lock.json` changes, the hash differs, producing a new cache version.
7. Builds must still succeed without any cache.

### 6.2. Which Key Files Should Be Used?

| Ecosystem | Reasonable Key Files |
| --- | --- |
| npm | `package-lock.json` |
| Yarn | `yarn.lock` |
| pnpm | `pnpm-lock.yaml` |
| Python | `requirements.txt` or corresponding lockfile |
| Poetry | `poetry.lock`, `pyproject.toml` |
| Maven | `pom.xml` and existing module POM files |
| Gradle | `build.gradle`/`build.gradle.kts`, existing dependency locks/version catalogs |
| Bundler | `Gemfile.lock` |

If a key file does not exist on the running branch, you may hit **`Cache key files could not be found`**. Do not add `gradle.lockfile` to keys just because a tutorial mentioned it when the project does not use dependency locking.

### 6.3. File-Based Keys Do Not Protect the Entire Supply Chain

Hashing a lockfile updates the cache when the file changes; it **does not verify package trustworthiness** or prevent malicious code inside dependencies. You still need trusted registries, package integrity checks, dependency reviews, lockfiles, and runner/secret restrictions.

If you change the Node major image version, a file-based key containing only `package-lock.json` might still point to the same cache version. Consider **separating caches by toolchain** when caches contain native binaries or platform-dependent artifacts.

## 7. Cache Hits, Misses, and Post-Step Upload

### 7.1. Typical Lifecycle

```text
Step starts
  │
  ├── Compute key or use static name
  ├── Look up cache
  │     ├── Hit → Restore directory
  │     └── Miss → Run without cache
  │
  ├── Install dependencies, run test/build
  │
  ├── Did step succeed?
  │     ├── Yes → consider saving cache
  │     └── No → do not create new cache
  │
  └── Step ends
```

A cache **is not saved simply because it appears in YAML**. Atlassian specifies caches are created after a **successful step**; if every step fails, you will keep seeing cache misses even with correct paths.

### 7.2. Limits to Remember

Per Cloud documentation and troubleshooting KBs:

- Caches are retained for about **7 days (one week)** before expiring.
- Caches must be **under 1 GB compressed** to be saved.
- Empty or nonexistent cache directories do not yield useful caches.
- Failed steps do not save new caches.
- With static/predefined caches, changing dependencies does not automatically create new cache versions per lockfile.
- File-based keys create new cache versions when tracked files change.
- Predefined Docker cache is unsupported on Runtime v3 per current guidance.

These are product limits that can change over time; when tuning an active system, verify against Atlassian docs and live logs.

### 7.3. Clearing and Rebuilding Stale Caches

In a Bitbucket Cloud repository:

1. Open **Pipelines**.
2. Select the **Caches** area near Pipelines/Usage management options.
3. Identify the cache by name and timestamp.
4. If needed, delete the **specific** stale or broken cache per granted permissions.
5. Re-run a step capable of completing successfully to populate the cache.
6. Check **Build teardown** to confirm the cache was saved.

Deleting a cache must never alter build correctness; it should only make installs slower. Never wipe all production caches without assessing impact and owners.

## 8. Artifacts: Output Data of a Step

Bitbucket Cloud stores step-generated artifacts for downstream steps or for authorized users to inspect/download.

Three important types:

1. **Shared artifacts:** shared between steps across the workflow.
2. **Scoped artifacts:** bound to the producing step; **not** passed to other steps.
3. **Test-reports artifacts:** reserved for ingested XML test reports, **step-scoped**.

Official documentation also notes:

- Artifacts have a **1 GB limit**.
- Artifacts are retained for **14 days** after creation.
- By default, subsequent steps download **available shared artifacts** from prior steps.
- You can set `download: false` or download only named artifacts.
- `capture-on: success`, `failed`, `always`; defaults to `always` on typed/named upload configs.
- Artifacts within the **same parallel group** are not guaranteed to be available to one another.
- **Older versions** of self-hosted runners may not support `type: test-reports`.

### 8.1. Shorthand Artifact Syntax

```yaml
image: node:22

pipelines:
  default:
    - step:
        name: Build
        script:
          - npm ci
          - npm run build
          - test -d dist
        artifacts:
          - dist/**

    - step:
        name: Inspect build
        script:
          - test -d dist
          - find dist -type f
```

`dist/**` is declared as a shared artifact using shorthand syntax. If your real project outputs `build/`, `target/`, or `out/`, adjust the path. `artifacts` **does not create files** if the build step never generated them.

### 8.2. Named Syntax with Upload/Download

```yaml
image: node:22

pipelines:
  default:
    - step:
        name: Produce package
        script:
          - npm ci
          - npm run build
          - test -d dist
        artifacts:
          upload:
            - name: app-dist
              type: shared
              paths:
                - dist/**
              capture-on: success

    - step:
        name: Consume package
        artifacts:
          download:
            - app-dist
        script:
          - test -d dist
          - find dist -maxdepth 2 -type f
```

- `name` names the artifact.
- `type: shared` lets later steps download it.
- `paths` selects producer-generated files.
- `capture-on: success` uploads only when the step succeeds.
- Consumer uses `download: - app-dist` to retrieve that exact artifact.

Declaring `caches` will **not** transfer `dist/` if the producer fails to upload an artifact.

## 9. Shared, Scoped, and Test-Reports: Choosing by Data Type

### 9.1. Shared for Outputs Consumed Downstream

```yaml
artifacts:
  upload:
    - name: packaged-app
      type: shared
      paths:
        - dist/**
      capture-on: success
```

Suited for compiled outputs, JARs, wheels, or generated config files required by another step. If the build fails or remains untested, avoid forwarding it to deployment just to keep the pipeline going.

### 9.2. Scoped for Logs and Debug Evidence

```yaml
artifacts:
  upload:
    - name: integration-debug
      type: scoped
      paths:
        - logs/**
      capture-on: failed
```

If the step fails and produced files in `logs/`, Bitbucket retains them for authorized inspection. Scoped artifacts do **not** transfer files to downstream steps; that is the fundamental difference from shared.

### 9.3. Test-Reports for Ingested XML

```yaml
artifacts:
  upload:
    - name: junit-results
      type: test-reports
      paths:
        - test-results/*.xml
      capture-on: always
```

This type is meant for compatible **XML test reports**, not handing off JARs/`dist` for deployment. On older runners, check version compatibility since `type: test-reports` has runner support constraints.

### 9.4. Selection Table

| File | Choice | Why |
| --- | --- | --- |
| `dist/**` from Build to Verify | `shared` | Consumer needs the files |
| `target/*.jar` to Publish | `shared` | Package handoff within the same run |
| `logs/**` when tests fail | `scoped`, `capture-on: failed` | Investigation only |
| Browser screenshots on UI test failure | `scoped`, `capture-on: failed` | Not needed for deployment downloads |
| JUnit XML | `test-reports` | Product-supported test report ingestion |
| npm download store | **Cache**, not artifact | Reused across builds |
| Release image kept 6 months | Registry, not temporary artifact | Long-term retention and provenance |
| `.env` containing credentials | **Neither** cache nor artifact | Security |

### 9.5. When `capture-on: always` Has No Files

`always` only ensures Bitbucket **attempts to collect matching files** when the step finishes; it cannot conjure `logs/**` or `test-results/*.xml` if the script crashed before writing outputs. For triage logs, design scripts/test runners to emit logs early and never write secrets to files.

## 10. Alpine Lab: Proving Artifacts Expose Files to the Next Step

This lab uses no Node/Python and requires no secrets.

### 10.1. Wrong Config: No Artifact

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Produce a file
        script:
          - mkdir -p output
          - echo "created by step one" > output/result.txt

    - step:
        name: Read the file
        script:
          - cat output/result.txt
```

**Expected:** step 2 does not see `output/result.txt`. This is due to step isolation, not missing `caches`.

### 10.2. Right Config

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Produce shared artifact
        script:
          - mkdir -p output
          - echo "created by step one" > output/result.txt
        artifacts:
          upload:
            - name: training-output
              type: shared
              paths:
                - output/**

    - step:
        name: Consume shared artifact
        artifacts:
          download:
            - training-output
        script:
          - cat output/result.txt
          - test "$(cat output/result.txt)" = "created by step one"
```

**Expected:** step 2 finds the file, prints its content, and finishes successfully.

### 10.3. Testing `download: false`

Change the consumer section to:

```yaml
artifacts:
  download: false
```

Step 2 skips downloading artifacts, so the file goes missing again. Restore `download: - training-output` after observing. This lab proves artifacts **transfer outputs**; adding `caches: - node` is unrelated.

## 11. Node.js: Properly Combining npm Cache and Build Artifacts

Suppose the repository has `package-lock.json`, `test`/`build` scripts, and `npm run build` outputs `dist/`.

```yaml
image: node:22

definitions:
  caches:
    npm-downloads:
      key:
        files:
          - package-lock.json
      path: ~/.npm

pipelines:
  branches:
    main:
      - step:
          name: Install, test and build
          caches:
            - npm-downloads
          script:
            - npm ci --cache ~/.npm --prefer-offline
            - npm test
            - npm run build
            - test -d dist
          artifacts:
            upload:
              - name: application-dist
                type: shared
                paths:
                  - dist/**
              capture-on: success

      - step:
          name: Verify package from previous step
          artifacts:
            download:
              - application-dist
          script:
            - test -d dist
            - find dist -type f
            - echo "Output ready for controlled publishing"
```

### 11.1. Which Part Is the Cache?

```yaml
definitions:
  caches:
    npm-downloads:
      key:
        files:
          - package-lock.json
      path: ~/.npm
```

Paired with `caches: - npm-downloads` in the first step. The cache speeds up `npm ci` runs while the key matches. **Tests and builds still run every time per the workflow.**

### 11.2. Which Part Is the Artifact?

```yaml
artifacts:
  upload:
    - name: application-dist
      type: shared
      paths:
        - dist/**
```

and:

```yaml
artifacts:
  download:
    - application-dist
```

`dist/` belongs to the **current build**. Whether the cache misses or keys change, the pipeline still generates a fresh artifact after tests/builds succeed.

### 11.3. Three Runs to Test

| Run | Condition | What to Observe |
| --- | --- | --- |
| A | Cache absent | Dependencies download from registry, build passes, cache uploads, artifact created |
| B | Lockfile unchanged | Cache may hit, install faster; fresh artifact still produced |
| C | Valid lockfile edit | Cache key changes, installs updated dependencies properly, artifact created for new run |

**Do not treat a cache hit as a sign of good code.** Always inspect logs and build statuses attached to the PR's latest HEAD commit.

## 12. Python, Maven, and Gradle Examples

### 12.1. Python pip Download Cache

Example repository with `requirements.txt` declaring dependencies required to run pytest.

```yaml
image: python:3.12

definitions:
  caches:
    pip-downloads:
      key:
        files:
          - requirements.txt
      path: ~/.cache/pip

pipelines:
  default:
    - step:
        name: Install and test Python
        caches:
          - pip-downloads
        script:
          - python -m pip install -r requirements.txt
          - python -m pytest
```

Never treat a pip cache as a replacement for version pinning or lockfiles. Avoid caching virtual environments with OS-dependent binaries/paths without verifying compatibility.

### 12.2. Maven Predefined Cache and JAR Artifact

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  default:
    - step:
        name: Maven verify and package
        caches:
          - maven
        script:
          - mvn -B -ntp verify
        artifacts:
          - target/*.jar
```

Example assumes the Maven module creates `target/*.jar`; for multi-module projects, replace the pattern with actual paths. `maven` caches `~/.m2/repository`, whereas the JAR created in the step is an artifact.

### 12.3. Gradle with Custom Cache

Suppose the project has `gradlew`, `build.gradle`, `settings.gradle`, and `gradle/wrapper/gradle-wrapper.properties`:

```yaml
image: eclipse-temurin:21

definitions:
  caches:
    gradle-wrapper:
      key:
        files:
          - gradle/wrapper/gradle-wrapper.properties
      path: ~/.gradle/wrapper
    gradle-downloads:
      key:
        files:
          - build.gradle
          - settings.gradle
      path: ~/.gradle/caches

pipelines:
  default:
    - step:
        name: Gradle tests
        caches:
          - gradle-wrapper
          - gradle-downloads
        script:
          - chmod +x ./gradlew
          - ./gradlew --no-daemon test
```

If the repo uses `.gradle.kts` or version catalogs, update key files accordingly. `~/.gradle/caches` can grow very large; monitor compressed size and upload/download speed.

## 13. Optimizing Artifact Downloads

### 13.1. Downloading Available Shared Artifacts by Default

Per Atlassian guidance, a step downloads available artifacts from prior steps by default. If a pipeline produces large reports, dists, and logs, downloading everything can waste time unnecessarily.

### 13.2. Disabling Downloads When a Step Needs No Files

```yaml
- step:
    name: Notify build completion
    artifacts:
      download: false
    script:
      - echo "This step does not require build output"
```

This example only illustrates download behavior; it sends no external notification.

### 13.3. Downloading Only Named Artifacts

```yaml
- step:
    name: Inspect distribution
    artifacts:
      download:
        - application-dist
    script:
      - test -d dist
```

This reduces data transferred into the consumer and helps YAML readers see exactly which artifacts the step depends on.

### 13.4. Parallel Steps Do Not Wait for Each Other

```text
Parallel group:
  Step A: Unit tests
  Step B: Build package
  Step C: Lint

After group:
  Step D: Consume shared artifacts
```

Never assume Step C can download an artifact produced by Step B inside the **same parallel group**; steps execute concurrently and artifacts may not be uploaded yet. When sequential dependency is needed, place the consumer **after** the producer/parallel group.

### 13.5. File Permissions After Download

Atlassian notes downloaded artifact files may default to `644` permissions. If the output is an executable script, the consumer may need:

```bash
chmod +x dist/deploy-check.sh
```

Do this only for trusted, verified scripts; never run binaries from unknown sources blindly.

## 14. Artifact Limits and Long-Term Releases

### 14.1. 14-Day Retention, Not Permanent Storage

Artifacts are retained for **14 days** from creation. After expiration, manual steps depending on old artifacts may fail to run. Never treat artifacts as multi-month release storage.

Atlassian also caps artifacts at **1 GB**. If outputs are very large, push packages to an artifact repository or object storage after verification rather than trying to cram everything into Pipelines.

### 14.2. Distinguishing Artifacts from Package Registries

| Need | Choice |
| --- | --- |
| Next step uses `dist` for checks | Shared artifact |
| View UI test failure screenshots | Scoped artifact |
| Upload test XML for UI | Test-reports artifact |
| Keep packages 6 months with rollback | Package registry/object storage with retention |
| Deploy exact version without rebuilding | Published artifact identified by version/digest |
| Prove which commit produced a package | Record commit SHA, pipeline run ID, checksum/provenance |

To retain beyond 14 days or exceed artifact size limits, Atlassian recommends external storage like S3 or an artifact management system. Never send secrets to external stores without proper permissions and encryption/retention policies.

### 14.3. Checksums as a Verification Layer

In the build step, if the app actually creates `dist/app.js`:

```bash
test -f dist/app.js
sha256sum dist/app.js > dist/app.js.sha256
```

In the consumer after download:

```bash
sha256sum -c dist/app.js.sha256
```

Checksums detect file corruption or tampering when **the checksum file and its creation process are trusted**. They do not prove a build is safe, signed, or approved for deployment.

## 15. Security: Never Cache or Publish Sensitive Data

### 15.1. What Must Never Enter Caches or Artifacts?

- `.env` files containing API tokens or credentials.
- SSH private keys, cloud service-account credentials.
- Docker registry config files containing passwords.
- Logs containing customer data or secrets from CI steps.
- The runner's entire HOME directory, which may hold auth files.
- Source/build outputs lacking provenance verification used as production releases.

An artifact can be downloaded from the UI by anyone with repository access; a cache can be restored in matching build flows. Therefore, **neither is a secret store**.

### 15.2. Cache Poisoning and Untrusted PRs

If a pipeline from an untrusted contributor can create or modify cache entries reused by sensitive workflows, caches can become a vector to inject malicious code/altered dependencies into later builds.

Mitigations:

1. Enforce package manager lockfiles and integrity checks.
2. Restrict permissions/tokens on steps executing unreviewed PR code.
3. Isolate runners or workflows by trust level when needed.
4. Never use caches as the sole source of build outputs.
5. Guard changes to `bitbucket-pipelines.yml` via PR reviews and branch permissions.
6. Never expose production deployment secrets to untrusted test steps.
7. Keep CI status and merge checks independent of cache hits.

**A cache hit does not mean cached contents are safe.** A `PASSED` build only proves **the configured checks executed** passed; reviewers must still inspect diffs, dependency sources, and security findings.

### 15.3. Artifacts Must Belong to the Right Commit

When a PR receives a new commit, artifacts from older runs do not represent the new commit. Before handing off for release:

- Verify SHA and pipeline run.
- Verify the artifact-producing step genuinely passed tests/builds.
- Inspect size, checksum, and package provenance.
- Publish approved artifacts to a registry with version/digest.
- Never deploy ambiguous `dist` outputs from unknown builds.

## 16. Measuring Cold Runs vs. Warm Runs

Not every cache shortens runtime: compression/upload/download adds overhead.

### 16.1. Recommended Measurement Steps

1. Run a pipeline with an empty cache; record dependency install time and total step duration.
2. Confirm the step succeeded and the cache uploaded during Build teardown.
3. Re-run with the same lockfile/image/branch; check hit status and restore time.
4. Compare `npm ci` time, cache download/upload time, and total hosted build minutes.
5. Modify the lockfile in a sandbox branch; confirm the key changes and causes a cache miss.
6. Run uncached to ensure builds still pass cleanly.
7. Keep caching only when benefits outweigh overhead and complexity.

### 16.2. Illustrative Metrics Table (Not Real Measurements)

| Metric | Cold Run | Warm Run |
| --- | ---: | ---: |
| Restore cache | 0 s | 8 s |
| Install dependencies | 100 s | 36 s |
| Unit tests | 45 s | 45 s |
| Cache upload | 12 s | 0–12 s |
| Approximate total | 157 s | 89–101 s |

Real numbers depend on cache size, network speed, package registry, compression, and runner. Never assume caching saves build minutes unless benchmark data confirms it.

### 16.3. Optimizing Artifact Transfers

- Specify minimal globs rather than uploading the whole workspace.
- Use `scoped` for logs and `shared` for outputs needing handoff.
- Set `artifacts.download: false` on steps that use no artifacts.
- Use named artifacts for intentional selective downloads.
- Never upload `node_modules` as an artifact solely to skip dependency installation without rigorously verifying reproducibility.
- For long-term releases, publish packages to a registry with proper retention.

**Never** optimize by dropping unit tests, masking failures with `|| true`, or disabling required security checks.

## 17. Diagnosing Cache Misses and Stale Caches

| Symptom | Possible Cause | Check | Action |
| --- | --- | --- | --- |
| Cache absent on first run | Never had a successful step | Build teardown | Complete a successful step to create cache |
| Declared yet cache never uploaded | Step failed | Step status and teardown | Fix step failure first |
| Cache upload skipped | Compressed size ≥ 1 GB | Teardown warning | Narrow or split cache paths |
| Cache directory empty | Wrong path, wrong HOME/package manager config | `npm config get cache`, directory listing | Fix matching path |
| Cache expired | Cache older than ~1 week | Caches view, creation date | Re-run to rebuild cache |
| Dependencies changed yet old contents used | Static/predefined cache | Key and lockfile | Switch to file-based keys |
| `Cache key files could not be found` | Key file missing on branch | Branch tree and YAML `key.files` | Fix filename/path |
| `npm ci` still slow with `node` cache | `npm ci` wipes `node_modules` | Script and cache type | Cache `~/.npm` |
| Docker cache does not work | Runtime v3 lacks predefined Docker cache | Runtime config/teardown | Use Buildx caches |
| Cache hit yet build fails/wrong | Stale data or toolchain changed | Logs, lockfile, image | Clean rebuild, update key |
| Build time increased after adding cache | Cache transfer/compression overhead | Cold/warm timings | Trim or remove cache |
| Different runner fails to restore as expected | Incompatible runtime/runner/scope | Runner type and logs | Verify feature support |

### 17.1. Resolution Order

1. Verify the exact **run, step, and source SHA**.
2. Confirm the step references the right cache name.
3. Verify the package manager writes to the exact directory.
4. Confirm `key.files` exist on that branch.
5. Read the restore message at step startup.
6. Check whether the step succeeded.
7. Read **Build teardown** for cache upload/skip messages.
8. Check size, expiration, and runtime type.
9. Test with an empty cache to isolate code errors from cache errors.
10. Delete only necessary caches; never wipe all production caches blindly.

## 18. Diagnosing Artifacts Missing in the Next Step

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Next step reports `dist` not found | Producer did not upload artifact | Declare `artifacts` for output |
| `artifacts` configured yet files missing | Wrong glob or build produced no files | Check `ls`, `find`, and output paths |
| Artifact not downloaded | Consumer sets `download: false` | Pick right name or enable downloads |
| Next step cannot access artifact | Artifact is `type: scoped` | Switch to `shared` if handoff needed |
| JUnit XML missing in next step | `type: test-reports` is step-scoped | Create a separate shared artifact if needed |
| Build failed, no package produced | `capture-on: success` | Fix build; do not publish broken output |
| Debug logs unsaved on failure | Log file never created or wrong glob | Write logs reliably and use `capture-on: failed` |
| Consumer runs in parallel with producer | Artifact not yet uploaded | Move consumer after producer |
| Old manual step cannot proceed | Artifact expired after **14 days** | Publish long-term to registry or re-run |
| Script file lost executable bit | Download permissions may default to `644` | `chmod +x` if needed |
| Artifact too large | Hit **1 GB** limit | Trim files or use remote artifact store |
| Output came from old run | Wrong pipeline run/version used | Cross-check SHA and run ID |

### 18.1. Artifact Verification Workflow

1. Confirm producer actually creates files before finishing.
2. Confirm artifact `paths` match real files.
3. Confirm artifact type is `shared` when downstream consumers need it.
4. Confirm `capture-on` matches producer outcome.
5. Inspect **Pipelines → run → Artifacts**.
6. Confirm consumer runs sequentially after producer, not in parallel.
7. Check `download` pulls the right artifact.
8. Check whether the artifact is past **14 days**.
9. Confirm file permissions before executing downloaded scripts.
10. Never "fix" this by caching `dist/`, which masks the root cause.

## 19. End-to-End Scenario: Payment API

### 19.1. Requirements

Team `commerce-team/payment-api` uses Node.js. On branch `main`, they need to:

- Install dependencies matching `package-lock.json`.
- Run unit tests.
- Build `dist/`.
- Transfer `dist/` to a package verification step.
- Speed up npm installs across runs.
- Keep secrets and files from old commits out of release outputs.

### 19.2. Flawed Design

```yaml
image: node:22

pipelines:
  default:
    - step:
        caches:
          - node
        script:
          - npm ci
          - npm test
          - npm run build

    - step:
        script:
          - test -d dist
```

**Issue A:** `node` cache stores `node_modules`, whereas `npm ci` deletes that folder; optimization is poor.

**Issue B:** First step does not upload `dist`, so the second step never receives outputs.

### 19.3. Correct Design

```yaml
image: node:22

definitions:
  caches:
    npm-cache:
      key:
        files:
          - package-lock.json
      path: ~/.npm

pipelines:
  default:
    - step:
        name: Verify and build
        caches:
          - npm-cache
        script:
          - npm ci --cache ~/.npm --prefer-offline
          - npm test
          - npm run build
          - test -d dist
        artifacts:
          upload:
            - name: payment-dist
              type: shared
              paths:
                - dist/**
              capture-on: success

    - step:
        name: Inspect build output
        artifacts:
          download:
            - payment-dist
        script:
          - test -d dist
          - find dist -type f
```

### 19.4. Evidence Before Marking Complete

| Check | Required Outcome |
| --- | --- |
| First run cache miss | Build still passes |
| After successful step | Cache uploaded when eligible |
| Subsequent run unchanged lockfile | Chance for cache hit and time savings |
| Lockfile changed | File-based cache key changes |
| Build step | `dist/` genuinely created |
| Artifact | `payment-dist` appears on the right run |
| Consumer | `dist/` downloaded and verified cleanly |
| Secrets | Zero tokens/private keys in caches/artifacts |
| CI status | Attached to current commit, not stale SHA |
| Release | No automatic deploy solely due to artifact creation |

## 20. Hands-On Exercises

### Exercise A — Create Outputs and Pass Between Two Steps

1. Create `bitbucket-pipelines.yml` following the Alpine example in Section 10.
2. Run **without declaring artifacts** and record step two's result.
3. Add named shared artifact `training-output`.
4. Re-run; confirm step two sees `output/result.txt`.
5. Set `download: false` and explain the behavior.
6. Restore `download: - training-output`.
7. Explain why no cache is needed for this exercise.

### Exercise B — Cache npm by Lockfile

1. Run `npm ci` uncached in a Node sandbox and record duration.
2. Declare custom cache `~/.npm` with `package-lock.json` as key file.
3. Complete a successful step and read Build teardown.
4. Re-run with unchanged lockfile and measure warm time.
5. Make a valid dependency change, update lockfile, and observe the new cache key.
6. Delete the sandbox cache, re-run, and prove tests still pass.
7. Never store registry tokens in caches or logs.

### Exercise C — Fix Missing Output Configuration

Given YAML:

```yaml
pipelines:
  default:
    - step:
        script:
          - mkdir -p generated
          - echo "report" > generated/report.txt
    - step:
        script:
          - cat generated/report.txt
```

Task: add the **minimum necessary config** so step two sees `generated/report.txt`. Present both ways: `artifacts: - generated/**` and named `shared` config. Explain why adding `pip`/`node` cache is irrelevant.

### Exercise D — Distinguish Cache and Artifact Errors

| Scenario | Resolution |
| --- | --- |
| `Cache key files could not be found` | Check key file exists on branch |
| Cache deleted after one week | Re-populate via successful step; builds must not depend on cache |
| Compressed cache exceeds 1 GB | Narrow/split cache |
| Artifact missing in consumer | Check upload/type/download |
| Log files needed only on failure | Scoped artifact, `capture-on: failed` |
| Manual step fails after > 14 days | Use artifact registry/long-term release pipeline |
| `npm ci` slow despite `node` cache | Consider `~/.npm` with file-based key |

### Exercise E — Design for Gradle/Maven

Pick a Java sandbox project:

- Use caches for downloaded dependencies (`maven` or custom `~/.gradle/caches`).
- Run `verify`/`test` in the first step.
- Export actually generated JARs as shared artifacts.
- Consume and verify files in the second step.
- Do not assume `target/` and `build/libs/` are identical across all projects.

## 21. Self-Assessment Questions

1. How do caches and artifacts differ in purpose?
2. Why doesn't `dist` from the first step automatically appear in the second step?
3. Which directory does `caches: - node` cache by default?
4. With `npm ci`, why might caching `node_modules` yield little benefit?
5. Do `definitions.caches` and `step.caches` have different roles?
6. How do file-based cache keys compute cache versions?
7. Why use `package-lock.json` with npm?
8. If a key file is missing on a branch, what error might occur?
9. Are caches saved after failed steps or only successful steps?
10. Approximately how many days before caches expire?
11. What is the compressed size limit for caches?
12. Why is the predefined Docker cache unsuitable for Runtime v3?
13. On a cache miss, how should a valid pipeline behave?
14. How do shared artifacts differ from scoped artifacts?
15. What is the purpose of test-reports artifacts?
16. Which files suit `capture-on: failed`?
17. What does `download: false` do?
18. Why shouldn't you rely on artifacts from a parallel step in the same group?
19. Approximately how many days are artifacts retained?
20. When a manual step needs outputs after 14 days, where should they be stored?
21. Why must `npm ci` still run even on a cache hit?
22. If an artifact contains `.env` with credentials, what risk does that create?
23. What supply chain risk can cache poisoning cause?
24. How do you measure whether caching actually saves time/build minutes?
25. Does an artifact prove code was approved?
26. What errors can shipping files from cache into production releases cause?
27. How do you verify an artifact belongs to the right commit/run?
28. If a build is green yet the PR lacks approvals, should you merge?
29. When should you use a package registry instead of Pipelines artifacts?
30. Why must clearing a cache never change test results?

**Pass criteria:** Learners configure a lockfile-keyed custom cache and a shared artifact across two steps; clearly explain why caches cannot replace artifacts; read cache/teardown logs, respect TTL/size limits, and keep sensitive data out.

## 22. Checklist for Applying to Real Repositories

### Caches

- [ ] Cache only reproducible dependency/download data.
- [ ] Verify the package manager uses the exact cache path.
- [ ] Use file-based keys pointing to lockfiles actually present in the repo.
- [ ] Ensure builds still run accurately on cache miss/expiration.
- [ ] Never cache secrets, registry tokens, or the entire workspace.
- [ ] Verify size stays under limit and uploads after successful steps.
- [ ] Do not use predefined Docker cache when unsupported by runtime.
- [ ] Measure cold vs. warm runs before claiming optimization.

### Artifacts

- [ ] Producer genuinely generates files and glob paths match.
- [ ] Use `shared` when consumers need outputs, `scoped` for inspection only.
- [ ] Use `test-reports` for XML per runner capabilities.
- [ ] Choose `capture-on` purposefully.
- [ ] Download only needed artifacts.
- [ ] Do not expect files between parallel steps lacking guaranteed ordering.
- [ ] Have a plan for artifact expiration after 14 days.
- [ ] Never upload secrets, private keys, or customer data.
- [ ] Record SHA/run ID when artifacts feed releases.

### Review and Operations

- [ ] Protect `bitbucket-pipelines.yml` changes with branch permissions/PR reviews.
- [ ] Verify build status on the current HEAD commit.
- [ ] Surface real failures rather than masking with `|| true`.
- [ ] Keep merge checks independent of caches/artifacts.
- [ ] Store long-term releases in a registry rather than temporary caches/artifacts.
- [ ] Document performance and cost impacts when changing caching strategies.

## 23. Official References

Sources for **Bitbucket Cloud** (do not confuse with Bitbucket Data Center):

- [Caches — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/cache-dependencies/)
- [Pipeline artifacts — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/)
- [Cache, service container, step config, and export pipeline definitions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/cache-and-service-container-definitions/)
- [Step options — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Bitbucket Cloud pipelines cache not used during build — KB](https://support.atlassian.com/bitbucket-cloud/kb/pipeline-build-cache-related-issues/)
- [Resolving Cache key files could not be found — KB](https://support.atlassian.com/bitbucket-cloud/kb/resolving-cache-key-files-could-not-be-found-error-on-bitbucket-pipelines/)
- [Bitbucket Pipelines configuration reference — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/)
- [Limitations of Bitbucket Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/limitations-of-bitbucket-pipelines/)
- [Variables and secrets — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Publish and link your build artifacts — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/publish-and-link-your-build-artifacts/)
- [Get started with Bitbucket Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/)
- [Use Bitbucket Pipelines Runtime v3 — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/enable-and-use-runtime-v3-with-your-docker-services/)
- [Docker build cache backends — Docker documentation](https://docs.docker.com/build/cache/backends/)

**Remember:** **Caches** reuse dependencies across runs to save time; **artifacts** preserve and pass step outputs to downstream steps. Caches may miss, expire, or mismatch while builds must still succeed. Shared artifacts transfer `dist/` within the same pipeline run. For safe releases, rely on **lockfiles, testing, commit provenance, deployment permissions, and release registries**—never treat temporary caches or artifacts as the source of truth.
