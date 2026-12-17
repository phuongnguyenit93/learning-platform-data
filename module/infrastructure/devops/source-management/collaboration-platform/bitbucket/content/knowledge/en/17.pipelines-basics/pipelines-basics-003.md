# Understanding image, step, script, and the Execution Environment Lifecycle

A developer just pushed a commit to the `feature/PAY-184-checkout-validation` branch in Bitbucket. The team wants the system to automatically fetch code, install dependencies, run unit tests, and produce a build before a reviewer decides whether to merge the pull request (PR). **Bitbucket Pipelines** allows describing that workflow via the `bitbucket-pipelines.yml` file placed in the repository. Yet the three most commonly confused terms are **`image`**, **`step`**, and **`script`**: what environment does an image create; how long does a step live; which commands run together; and why does a file created in a previous step disappear in the next?

This lesson belongs to the **Pipelines Basics** chapter of the **COLLABORATION_BITBUCKET** module — learning how to organize collaboration through workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and change/release security. It explains **Bitbucket Cloud Pipelines** on Atlassian-managed Docker infrastructure or **Linux Docker runners**. **Linux Shell, Windows, and macOS** runners have different environment lifecycles, distinguished in a later section. Repositories and application commands used in examples are hypothetical; no real deployment is performed.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the roles of `bitbucket-pipelines.yml`, triggers, `image`, `step`, and `script`.
2. Distinguish between a **Docker image**, a **running container**, and an **application artifact** built from source code.
3. Identify an image at the **file-wide level** and an image **overridden per step**.
4. Read and write `script` sequentially; understand command exit codes, step status, and `after-script`.
5. Describe the lifecycle: **trigger → provision environment → clone → load caches/artifacts → run script → save outputs → destroy environment**.
6. Explain why **temporary files, packages installed inside a container, processes, and `export` variables** do not automatically persist across Docker steps.
7. Use **artifacts** to pass files between steps, **caches** to speed up dependency installation, and **variables** to configure environments.
8. Distinguish running a pipeline on a branch commit versus on a PR; know how to view logs and troubleshoot common failures.
9. Build a simple two-step pipeline and verify the expected outcome on Bitbucket Cloud.

## 2. The Big Picture: pipeline, step, and script

A **Pipeline** is an automated CI/CD execution run on a configured trigger (such as a commit push, PR creation/update, tag creation, or manual run). A **Step** is an execution unit inside a pipeline. In the standard Docker model, each step has its own dedicated container. A **Script** is the list of commands to execute **inside that step**.

```mermaid
flowchart TD
    A["Push commit / update PR"]
    B["Read bitbucket-pipelines.yml"]
    C["Pipeline run"]
    D["Step 1: image node<br/>script: npm ci, npm test"]
    E["Step 2: image node<br/>script: npm run build"]
    F["Step 3: image alpine<br/>script: verify artifact"]
    G["Build results and logs<br/>displayed in Bitbucket"]
    A --> B --> C --> D --> E --> F --> G
```

| Concept | Configuration Level | Answers the Question | Example |
| --- | --- | --- | --- |
| `pipelines` | YAML root | **When** and **which workflow** will run? | `default`, `branches`, `pull-requests`, `tags`, `custom`. |
| `image` | YAML root, step, or service | **Which container environment** provides tools, libraries, and base OS? | `node:22-bookworm`, `alpine:3.20`. |
| `step` | Under a pipeline | **Independent execution unit** with its own script, logs, caches, artifacts, resource limits? | `Build and test`. |
| `script` | Inside a step | **What commands run, and in what order?** | `npm ci` then `npm test`. |
| `artifacts` | Inside a step | **Which output files must be kept to pass forward?** | `dist/**` or `output/**`. |
| `caches` | Inside step/definitions | **Which reusable data speeds up** future builds? | npm package cache. |
| `services` | Inside step/definitions | **Which helper containers** run alongside the script? | PostgreSQL, Docker daemon. |

A single step can run **multiple commands**; conversely, a single pipeline can contain **multiple steps**. There is no need to split every command into its own step: doing so forces each command to spin up a separate environment and does not share the running filesystem by default.

## 3. How bitbucket-pipelines.yml Is Read

`bitbucket-pipelines.yml` is placed at the **root directory of the Git repository**. Bitbucket Cloud must have **Pipelines** enabled for the repository. When a trigger matches the configuration, the service reads the pipeline definition associated with the target commit/branch and executes the steps.

### 3.1. Minimal Example for Learning

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Hello from Bitbucket Pipelines
        script:
          - echo "Hello from a fresh container"
          - pwd
          - test -f bitbucket-pipelines.yml
```

Layer-by-layer meaning:

1. `image: alpine:3.20` selects an Alpine Linux environment for the Docker step.
2. `pipelines:` declares the automation flows.
3. `default:` is the pipeline running for branch pushes lacking a matching branch-specific definition.
4. `- step:` starts an execution unit with its own log/status area.
5. `name:` is a human-friendly label displayed in the Bitbucket UI.
6. `script:` holds the ordered list of commands: print a message, print the working directory, then verify the YAML file was cloned.

The command `test -f bitbucket-pipelines.yml` returns exit code `0` if the file exists; if missing, it returns non-zero, causing the step to fail. This model shows learners that **status reflects command results**, not merely whether the image downloaded.

### 3.2. YAML Structure That Must Be Read Correctly

- Use **spaces**, not tabs, for YAML indentation.
- `pipelines` is an object, `default` is a list, `- step` is a list item, and `script` is again a list of commands.
- `image` can appear at the top of the file or inside an individual `step`. If a step declares its own image, that image **overrides** the top-level image for that step.
- Commands containing `: ` (colon followed by space) or special YAML characters must be **quoted in full** so YAML treats them as strings.
- `# ...` marks a YAML comment, not a shell command.
- Having a file named `bitbucket-pipelines.yml` does not mean it automatically runs if the repository has not enabled Pipelines or no trigger matches.

Example of quoting a command containing a colon:

```yaml
script:
  - 'echo "Commit: $BITBUCKET_COMMIT"'
```

Without quoting the whole command, the YAML parser may interpret `: ` inside the command as a key-value pair and reject the configuration.

## 4. image: Selecting the Toolkit for the Execution Environment

### 4.1. Docker Image vs. Docker Container

A **Docker image** is an immutable template of contents at a specific version, describing the filesystem and packaged programs. A **Container** is a **running** instance created from an image. For a standard pipeline, Bitbucket pulls/prepares the image and starts a container to execute the script.

| Object | What Does It Contain? | Example | Lifecycle |
| --- | --- | --- | --- |
| **Base/build image** | Base OS, runtime, preinstalled tools and libraries. | `node:22-bookworm` includes Node.js/npm. | Chosen at step startup; the image itself may be pulled/cached. |
| **Build container** | Shell process, writable filesystem, working directory, environment variables. | Container running `npm ci` and `npm test`. | Typically exists only for one Docker step. |
| **Source repository** | Git files checked out into the clone directory. | `package.json`, `src/...`, `bitbucket-pipelines.yml`. | Typically re-cloned per step unless clone config is altered. |
| **Application artifact** | Output produced by build scripts. | `dist/app.js`, JAR, test reports. | To persist for later steps, declare `artifacts` or store externally. |

**`image` in YAML does not mean Bitbucket automatically builds your application's Dockerfile.** If you want to build an image from a `Dockerfile` in the repository, you need a `docker build` command and an appropriate Docker daemon/service environment. That is a separate task from choosing the image used **to run the step**.

### 4.2. Global Image vs. Per-Step Image

```yaml
image: node:22-bookworm

pipelines:
  default:
    - step:
        name: Node environment
        script:
          - node --version
          - npm --version
    - step:
        name: Alpine environment
        image: alpine:3.20
        script:
          - cat /etc/os-release
```

The first step uses `node:22-bookworm` from the file-wide level. The second step uses `alpine:3.20` because it declared its own `image`. In minimal Alpine, **do not assume Node.js or npm is present**; if npm is needed, choose a Node image or install the required tools inside the step.

If no image is declared for a Docker step, Bitbucket Cloud uses a default image provided by Atlassian (the `image` documentation currently notes `atlassian/default-image:latest`). Using a language-specific image tells learners upfront which tools are available and reduces setup commands.

### 4.3. Why Choose a Specific Tag or Digest?

An overly broad tag like `node:latest` can shift to a newer runtime version, making today's build differ from yesterday's. In CI/CD, you should:

- Choose a runtime matching the application and lock a sufficiently specific version (e.g., `node:22-bookworm`).
- For systems requiring strict reproducibility, consider **pinning by image digest** with a controlled upgrade process.
- Update images periodically to address vulnerabilities rather than leaving an unmaintained old tag indefinitely.
- Only use images from trusted registries/publishers; scan images and dependencies.
- For private registries, use the block form of `image` with secured variables for `username`/`password`; never embed passwords directly in YAML.

### 4.4. Not Every Runner Uses image

On standard Bitbucket Cloud infrastructure and **Linux Docker self-hosted runners**, `image` defines the Docker container for the step. However, on **Linux Shell, macOS, or Windows runners**, commands may run directly on the runner host rather than spinning up a Docker container as shown in examples. In that case, the environment depends on software installed on the machine, shell/OS, OS permissions, and runner cleanup routines. Thus, the conclusions about "each step gets a fresh container" in this lesson **apply strictly to the Docker step model**; check the runner type if using `runs-on`.

## 5. step: Boundary of an Execution Unit

A `step` is not merely a heading shown on screen. It is the **boundary for environment, logs, status, time limits, and resources**.

### 5.1. Common Step Attributes

| Attribute | Effect | Example or Note |
| --- | --- | --- |
| `name` | Step name in UI/logs. | `Run unit tests`. |
| `image` | Overrides the global image. | `python:3.12-slim`. |
| `script` | Main list of commands. | `npm ci`, `npm test`. |
| `after-script` | Commands running after `script` regardless of success or failure. | Print status, safe resource cleanup. |
| `artifacts` | Files to retain for later steps or download. | `dist/**`. |
| `caches` | Caches restored/saved to speed up execution. | `node`, `pip`, or custom. |
| `services` | Auxiliary containers for the step. | `docker` or database services. |
| `clone` | Configures Git cloning for the step. | `depth: full`, `enabled: false`. |
| `size` / `max-time` | Resource allocation and timeout limits. | Depends on plan and runner type. |
| `trigger` | Can require manual confirmation for steps after the first step. | `manual`. |
| `runs-on` | Selects a self-hosted runner with matching labels. | Linux Docker/Shell, Windows, macOS. |
| `deployment` | Attaches step to a deployment environment and its variables. | `staging`, `production`. |

A pipeline normally executes steps **in declared order**. If a main step fails, subsequent sequential steps do not continue by default as if everything passed. A `parallel` mechanism exists to run multiple steps concurrently, along with advanced flow controls, though you must understand environment boundaries first.

### 5.2. Two Steps Do Not Share One Container

Example:

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Step A
        script:
          - export MY_FLAG=ready
          - echo "$MY_FLAG"
          - mkdir -p output
          - echo "created in A" > output/message.txt
    - step:
        name: Step B
        script:
          - echo "$MY_FLAG"
          - test -f output/message.txt
```

In the standard Docker model, `MY_FLAG` exported in **Step A** does not automatically become an environment variable in **Step B**. The file `output/message.txt` created inside container A is also **not automatically transferred** to container B. Therefore, `test -f` in Step B will **fail** unless the file already exists in the source repository or is transferred via another mechanism.

This is an **intentionally broken example** to illustrate the lifecycle; do not use it as a production pipeline. Section 9 fixes it with `artifacts`.

## 6. script: Commands Running Inside a Step

`script` is a YAML list containing shell commands or Pipelines-supported constructs like Bitbucket Pipes. In standard Linux Docker examples, commands execute inside the shell of the prepared container.

### 6.1. One Step, Multiple Commands, Same Environment

```yaml
image: node:22-bookworm

pipelines:
  default:
    - step:
        name: Test and build
        script:
          - node --version
          - npm ci
          - npm test
          - npm run build
```

Bitbucket runs items in `script` **sequentially**; it does not create a new container or wipe the workspace between commands. `npm ci` installs dependencies inside the step's container, so `npm test` can use them immediately afterward. Moving `npm test` to a different step means the new environment will not automatically contain the `node_modules` directory installed in the prior step.

The example assumes a Node.js repository containing `package.json`, `package-lock.json`, and valid `test` and `build` scripts. If there is no lockfile, `npm ci` may error; that is a project input issue, not a Bitbucket bug.

### 6.2. How Success and Failure Are Determined

In shell execution, commands normally return **exit code 0** on success and **non-zero** on failure. Bitbucket relies on script execution outcomes to determine step status:

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Intentional failure example
        script:
          - echo "First command runs"
          - exit 1
          - echo "This should not run"
```

The `exit 1` command **intentionally fails the step**, and the remaining commands are not executed as a passing flow. Only test this on a sandbox branch if you wish to observe the FAILED status.

**Avoid masking errors**, such as `npm test || true`, because they convert test failures into exit code 0. When CI serves as a merge check, a "false green build" is more dangerous than a red build with a clear cause.

### 6.3. Overly Long Commands Belong in a Script File

When there is substantial conditional logic, instead of cramming it into YAML, create a properly reviewed/tested shell script in the application repository:

```yaml
pipelines:
  default:
    - step:
        name: Application checks
        image: alpine:3.20
        script:
          - sh ./ci/check.sh
```

The command only works if `ci/check.sh` exists in the cloned commit and uses a compatible shell; e.g., `sh` avoids requiring the executable bit on the file, though the script must remain POSIX sh compliant. Do not invoke scripts with `bash` if the image lacks Bash.

### 6.4. after-script and Error Status

`after-script` runs **after `script` whether `script` succeeds or fails**. Inside this block, the `BITBUCKET_EXIT_CODE` variable indicates the main step's status, typically `0` if successful or `1` if failed.

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Run checks
        script:
          - echo "Running checks"
          - test -f bitbucket-pipelines.yml
        after-script:
          - 'echo "Step result code: $BITBUCKET_EXIT_CODE"'
```

Per Atlassian documentation, if a command in `after-script` fails, remaining `after-script` commands may stop, but it **does not change the final status of the step** determined by `script`. Therefore, never place quality-gating tests inside `after-script` expecting a failure there to turn the pipeline red.

## 7. End-to-End Docker Step Environment Lifecycle

This is the most important part for avoiding the misconception "the previous step already installed it, why is the next step missing it?"

```mermaid
sequenceDiagram
    participant BB as Bitbucket Cloud
    participant C1 as Step 1 Container
    participant Store as Artifact/cache storage
    participant C2 as Step 2 Container
    BB->>C1: Prepare image and container
    BB->>C1: Clone commit, inject variables
    Store-->>C1: Restore applicable caches/artifacts
    C1->>C1: Run script sequentially
    C1->>C1: Run after-script if present
    C1->>Store: Upload artifacts and caches
    BB->>C1: Terminate/clean up container
    BB->>C2: Create new container with Step 2 image
    BB->>C2: Clone source for Step 2
    Store-->>C2: Download declared artifacts/caches
    C2->>C2: Run Step 2 script
    BB->>C2: Record status/logs, terminate
```

**Core model (Bitbucket Cloud Docker / Linux Docker runner):**

1. **Trigger:** A push or matching event triggers the pipeline based on YAML configuration.
2. **Step initialization:** Bitbucket prepares the image, container, and step resource/environment variable configuration.
3. **Clone:** By default, Git clone runs at the **start of each step**; by default it only fetches the **last 50 commits** per `clone.depth`, except in certain specialized flows. `BITBUCKET_CLONE_DIR` indicates the source directory.
4. **Data restoration:** Bitbucket downloads artifacts from prior steps and applicable caches. Detailed ordering of setup activities may vary by runtime; what is guaranteed is that required data is ready before `script` uses it if downloads succeed.
5. **Script:** Commands execute sequentially; cloned code, runtime, and generated files reside inside the current container.
6. **After-script:** Executes when `script` finishes or fails per supported rules.
7. **Save outputs:** Bitbucket collects declared `artifacts` and updates caches when appropriate; saves logs/status.
8. **Environment teardown:** The step container is cleaned up; processes, local filesystem changes, and temporary variables do not persist to the next step.
9. **Next step:** If the flow is allowed to continue, a new container is built and the cycle repeats.

### 7.1. What Persists and What Does Not

| Data | Persists in **Same Step**? | Automatically Available in **Next Step**? | Valid Transfer Method |
| --- | --- | --- | --- |
| File committed in Git | Yes, after clone. | Yes, because the next step clones the same source. | Git repository/commit. |
| Newly created `output/report.txt` | Yes. | **No**, unless committed or transferred. | Declare `artifacts`, external storage. |
| Packages installed via `npm install` in container | Yes. | **No by default**. | Reinstall in step, custom image, or appropriate cache. |
| Variable `export MODE=staging` in script | Yes within that shell/step. | **No** across default boundary. | Pipeline/repository variables, `output-variables`, or artifacts depending on purpose. |
| Background process started by script | Yes while process stays alive in step. | **No** in the new container environment. | Restart service or use external service. |
| Build logs/status | Yes in step. | Viewable later via UI/API. | Bitbucket stores pipeline history per product mechanisms. |
| Declared artifacts | Yes after creation. | Yes in subsequent steps when downloaded per config. | `artifacts`. |
| Dependency caches | Yes in step using cache. | **May** be restored by key/policy, not guaranteed as canonical data source. | `caches`. |

**Do not rely on "lucky leftover state" on a self-hosted shell runner** to share data between builds: that causes reproducibility bugs and information leaks. Regardless of runner type, reliable workflows require intentional storage or synchronization mechanisms.

### 7.2. Git Clone Can Be Customized

For example, a project needing full Git history to compute versions:

```yaml
clone:
  depth: full

pipelines:
  default:
    - step:
        name: Inspect git history
        image: alpine/git:2.47.2
        script:
          - git log --oneline -n 5
```

`depth: full` clones the complete history, consuming more time/bandwidth; enable it only when genuinely needed. `clone.enabled: false` can skip cloning for steps that do not need source code. For applications needing source, disabling clone will cause scripts like `npm test` to miss source files.

This snippet illustrates **clone customization**, not a mandate that every repository use a specific `alpine/git` version. When using third-party images, verify image provenance and tag availability at runtime.

## 8. First Practice: Running a Minimal Pipeline

### 8.1. Preparation

Use a **sandbox repository** in a workspace where you have permissions, e.g., `acme-eng/pipeline-lab`. Create branch `feature/pipeline-first-run`; do not modify a production deployment pipeline just for practice.

1. Log in to Bitbucket Cloud and select the right repository.
2. Go to **Pipelines**; enable Pipelines if not yet enabled, per your granted UI permissions.
3. Create `bitbucket-pipelines.yml` at the **repository root** or commit from local Git.
4. Use the `alpine:3.20` configuration from Section 3.1.
5. Commit and push on the test branch; open the **Pipelines** page to observe the run.
6. Select the pipeline run, open step **Hello from Bitbucket Pipelines**, and inspect the setup/clone/script log groups.

Expected result: the step displays **Successful/Passed**, logs show `Hello from a fresh container`, working directory path, and `test -f` succeeds.

If the pipeline does not run, check `Pipelines enabled`, filename at repository root, `default` trigger, the commit containing YAML, and repository permissions.

### 8.2. Reading Logs in the Right Order

In the Pipelines UI, distinguish:

- **Build setup:** environment preparation, clone, cache/artifact, or image details; errors here can occur **before `script`**.
- **Build script:** commands in `script` and their stdout/stderr.
- **After-script:** commands run after the main script finishes.
- **Artifact/cache handling:** files downloaded/saved per configuration.
- **Step result:** success/failure code and final status.

Do not conclude "Node.js error" when `script` never executed because image pull or clone failed. Identify which **layer** failed before editing YAML.

## 9. Second Practice: Passing Files Across Two Steps Using Artifacts

This pipeline runs on a sandbox repository containing `bitbucket-pipelines.yml`, requiring no Node.js app or database. It creates a file in Step A and consumes it in Step B:

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Generate build metadata
        script:
          - mkdir -p output
          - printf 'commit=%s\n' "$BITBUCKET_COMMIT" > output/build-info.txt
          - test -s output/build-info.txt
          - cat output/build-info.txt
        artifacts:
          - output/**

    - step:
        name: Verify artifact in a new container
        script:
          - test -f output/build-info.txt
          - cat output/build-info.txt
```

### 9.1. Step-by-Step Execution

1. Step A creates a container from `alpine:3.20` and clones the repository.
2. `mkdir` creates `output`; `printf` writes the SHA provided by `BITBUCKET_COMMIT` into `output/build-info.txt`.
3. `test -s` verifies the file has content; `cat` prints the file for inspection.
4. When Step A finishes, Bitbucket saves `output/**` as a **shared artifact**.
5. Step B spins up a **new container**, clones the repository, and downloads the saved artifact.
6. `test -f output/build-info.txt` succeeds **not because container A's filesystem persisted**, but because Bitbucket downloaded the artifact into Step B's workspace.

If you remove these three lines:

```yaml
artifacts:
  - output/**
```

Step B is no longer guaranteed to have `output/build-info.txt`. This is the clearest way to observe the difference between **step environment** and **explicitly exported data**.

### 9.2. Artifacts Have Expiration and Scope

Per Bitbucket Cloud documentation, artifacts must reside inside the clone directory and use **relative paths**. Artifacts are provided to subsequent pipeline steps when applicable; **shared** artifacts pass between steps, whereas **scoped** or **test-reports** have distinct behavior. Artifacts are currently generally retained for **14 days**, subject to Atlassian's published size limits; do not treat them as long-term storage or a replacement for a release artifact registry.

If a file is missing in Step B:

- Verify the file was actually created inside `BITBUCKET_CLONE_DIR`.
- Check that the `output/**` glob matches the file.
- Verify Step A completed and artifact upload succeeded.
- Check whether Step B disabled artifact downloads via `artifacts: download: false`.
- With `parallel`, do not assume artifacts from one step are immediately ready inside another step in the same parallel group.

## 10. Practical Example: CI for a Node.js Pull Request

Team `PAYMENTS` has repository `checkout-api` with `package.json`, `package-lock.json`, `test` and `build` scripts. The team wants to test first, build second, and then verify the artifact transferred to an Alpine step.

```yaml
image: node:22-bookworm

pipelines:
  pull-requests:
    "**":
      - step:
          name: Unit tests
          script:
            - node --version
            - npm ci
            - npm test

      - step:
          name: Build application
          script:
            - npm ci
            - npm run build
          artifacts:
            - dist/**

      - step:
          name: Inspect build artifact
          image: alpine:3.20
          script:
            - test -d dist
            - find dist -type f
```

**Lifecycle explanation:**

- The first two steps both use the global Node image, yet **they are not the same container**. Hence the example includes `npm ci` in both steps.
- The Build step produces the `dist` directory. This is only valid if the real project's `npm run build` outputs to `dist`; if it outputs to `build` or `target`, adjust the glob accordingly.
- The final step picks a separate Alpine image, needing no Node just to list files; it uses the artifact downloaded from the Build step.
- `pull-requests: "**"` runs when an eligible PR is created/updated, not based on target branch name. Bitbucket attempts to clone/merge-test per the PR flow to verify changes in the destination branch context.

**Trigger note:** If the same repository has `default` or `branches` plus `pull-requests`, a single push can trigger **both the branch/default pipeline and the PR pipeline**. Account for build costs and merge check policies separately; do not mistake two runs for Bitbucket needlessly duplicating steps.

## 11. Triggers Do Not Determine Image or Filesystem

`pipelines` has multiple start conditions. They decide **when a pipeline starts**, whereas `image`/`step`/`script` decide **the environment and actions inside the pipeline**.

| Trigger | When Used | Key Point to Remember |
| --- | --- | --- |
| `default` | Branch pushes not matching a branch-specific definition. | Does not default to meaning "run only on main". |
| `branches` | Dedicated flows for `main`, `release/*`, `feature/*`. | Matches by **branch name**; patterns with special chars need quoting. |
| `pull-requests` | PR review before merge. | Runs by **source branch/PR event**, may run alongside branch pipelines. |
| `tags` | Builds/releases by Git tag. | Does not run automatically on branch pushes. |
| `custom` | Pipeline invoked manually (or scheduled/API when configured). | Does not start automatically merely on commit push. |

Example of a pipeline running specifically on pushes to `main`:

```yaml
image: alpine:3.20

pipelines:
  branches:
    main:
      - step:
          name: Main branch smoke check
          script:
            - 'echo "Main commit: $BITBUCKET_COMMIT"'
```

This configuration is **only a smoke check**, not a deployment process. If adding a release step, proper branch restrictions, deploy permissions, and approvals are required; never use a simple test pipeline to push code straight to production.

## 12. How Caches, Artifacts, Environment Variables, and Services Differ

### 12.1. Artifacts Pass Outputs of a Step

Artifacts have one core purpose: **preserving meaningful outputs** such as build files, test reports, inspection files, screenshots, or release packages for downstream steps. Files included in artifacts must be **explicitly declared**; the entire container filesystem is never copied.

### 12.2. Caches Save Time

Caches restore previously downloaded/installed data: npm packages, Gradle/Maven caches, pip wheel caches, Docker layers, etc.

```yaml
image: node:22-bookworm

pipelines:
  default:
    - step:
        name: Install and test with npm cache
        caches:
          - node
        script:
          - npm install
          - npm test
```

This example uses the built-in `node` cache, typically corresponding to `node_modules`. For apps requiring reproducible installs with `npm ci`, note that `npm ci` may delete/recreate `node_modules`, making this cache style less effective; teams can configure a custom cache for the npm download cache directory and run `npm ci --prefer-offline`.

**Never treat caches as mandatory data storage.** Caches can expire, be evicted, or miss keys; pipelines must run **correctly** even on an empty cache. If code only builds successfully when stale cache from an older run survives, dependency management needs fixing.

### 12.3. Variables Configure, Not Copy Files

Bitbucket Pipelines provides default variables, for example:

| Variable | Meaning | Scope |
| --- | --- | --- |
| `BITBUCKET_COMMIT` | Commit SHA tied to the run. | Pipelines with default variables. |
| `BITBUCKET_CLONE_DIR` | Source checkout directory inside the execution environment. | Pipelines with default variables. |
| `BITBUCKET_BUILD_NUMBER` | Sequential build number for the repository. | Pipelines with default variables. |
| `BITBUCKET_REPO_SLUG` | Repository slug. | Pipelines with default variables. |
| `BITBUCKET_BRANCH` | Source branch name in branch context. | Only when appropriate branch context exists; do not rely on it for all tags/PRs. |
| `BITBUCKET_PR_ID` | Pull request ID. | PR pipelines only. |
| `BITBUCKET_TAG` | Tag name. | Tag pipelines only. |
| `BITBUCKET_EXIT_CODE` | Main step status. | Inside `after-script`. |

You can declare **Workspace variables**, **Repository variables**, **Deployment variables**, and variables passed at pipeline trigger time. Precedence and scoping follow Bitbucket documentation. Secrets must be created as **secured variables** or managed via a secret manager; **never hard-code API tokens, SSH private keys, or registry passwords** in YAML.

Running `export VERSION=1.2.3` in Step A does not carry `VERSION` to Step B. Bitbucket supports **shared pipeline variables** via `output-variables` and `BITBUCKET_PIPELINES_VARIABLES_PATH` with specific limits. That is an intentional mechanism; avoid writing secrets into shared variables or artifacts.

### 12.4. Service Containers Are Not Build Images

If unit/integration tests need PostgreSQL, you can declare a **service container** using a database image. While the step runs, the service supports the app/tests; it is **distinct from** the image containing shell/Node/Python used to run `script`.

```yaml
image: node:22-bookworm

definitions:
  services:
    postgres:
      image: postgres:16-alpine
      variables:
        POSTGRES_DB: checkout_test
        POSTGRES_USER: checkout_ci
        POSTGRES_PASSWORD: $TEST_DB_PASSWORD

pipelines:
  default:
    - step:
        name: Integration tests
        services:
          - postgres
        script:
          - npm ci
          - npm run test:integration
```

This is an **illustrative** configuration; it only works if the app has `test:integration`, the test password is supplied as a secured variable, and tests connect to the service on the right hostname/port. Never use production database credentials; services only serve the associated step and must not be treated as persistent databases.

To run `docker build`, you need a Docker daemon/service and proper runtime permissions; having a Docker CLI image in a step **does not guarantee** you have a daemon. In Bitbucket Cloud, you can declare `services: - docker` per the Docker Pipelines documentation.

## 13. Notes on Runners, Networking, Timing, and Security

### 13.1. Self-Hosted Runners Change Environment Assumptions

| Environment | `image`/Container | Things to Watch Out For |
| --- | --- | --- |
| Bitbucket Cloud managed Docker runtime | Each step has its own Docker container. | Never assume container data is persistent. |
| Linux Docker self-hosted runner | Step runs in a Docker container managed by the runner. | Resources, Docker daemon, networking, and secrets are operated by the org. |
| Linux Shell runner | Commands execute directly in the host shell. | Software/config may linger on disk; requires active cleanup and isolation. |
| Windows runner | Windows shell on host per supported runtime. | Shell syntax, paths, and variables like `$env:VAR` differ from Linux. |
| macOS runner | Commands execute in the host macOS environment. | Tools/paths depend on the machine and runner policies. |

Moving the same YAML from Cloud Docker to a Linux Shell runner without modifying scripts does not mean a Node image will magically exist on the host. Check `runs-on`, runner labels, OS type, and toolchain before assuming a configuration is valid.

### 13.2. Time and Resources

Each step has time and memory/resource limits based on runtime and plan. You can use `size` or `max-time` where suitable. Before increasing resources:

- Check which command is slowest and inspect logs for OOM/timeout.
- Inspect caches, image size, clone depth, and external downloads.
- Avoid repeatedly reinstalling unnecessary tools; consider trusted purpose-built images.
- Move heavy tests to separate steps when helpful and clearly identify artifacts/dependencies.

### 13.3. Preventing Pipelines from Becoming a Privilege Escalation Path

Pipelines run code from the repository; an untrusted PR can alter YAML scripts or invoked shell files. If a runner/step holds tokens with merge rights, `main` push rights, or production deploy permissions, script edits become a security risk.

Basic safeguards:

1. Review changes to `bitbucket-pipelines.yml` and CI scripts like critical code.
2. Use secured variables and the **least privilege** principle; avoid exposing production tokens to steps running unreviewed PR code.
3. Protect `main` with branch restrictions and appropriate PR/merge check rules.
4. Separate build/test from deploy; deployments require distinct environment permissions and approval policies.
5. For self-hosted runners, restrict networking, host permissions, and cloud accounts; patch runners regularly.
6. Never print secrets with `echo` or `set -x`; retain logs/artifacts per security policy.

A green build means **the configured commands that actually executed returned passing results**; it does not prove every security and business requirement is satisfied. To use CI as a merge gate, verify the build status attaches to the right commit and check merge check enforcement modes on your Bitbucket Cloud plan.

## 14. Common Mistakes When Learning image, step, and script

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `npm: not found` | Minimal Alpine image selected instead of a Node image, or Shell runner lacks Node. | Check image/runner and choose an environment with Node/npm. |
| `python: not found` | Image lacks Python or wrong PATH. | Use an appropriate Python image, check `python --version`. |
| Installed in Step A, but Step B reports missing `node_modules` | Each Docker step is a separate environment. | Reinstall dependencies, use caches properly; do not assume container A persists. |
| Step B cannot find `dist/app.js` | Artifact not declared, wrong glob, or build produced no file. | Declare `artifacts` on the producer step, verify output path. |
| `export FLAG=1` gone in next step | Export only modifies the current step's environment. | Use repository/pipeline variables or `output-variables`. |
| Pipeline does not start after push | Pipelines disabled, YAML missing from commit, or trigger/pattern mismatch. | Check Settings/Pipelines, root file, and `default`/`branches` rules. |
| YAML error on line `echo "key: value"` | `: ` was not quoted across the whole command. | Wrap the entire command in YAML quotes. |
| YAML reports invalid `step` or `script` structure | Bad indentation, tabs used, or missing `-`. | Compare against examples, use YAML validator and spaces. |
| `./ci/check.sh` fails to run | Missing file, missing execute bit, wrong shebang/shell, or CRLF. | Verify file in commit, use `sh ./ci/check.sh` if suitable, fix line endings. |
| `npm ci` fails on new project | Missing `package-lock.json` or inconsistent lockfile. | Update lockfile via dependency management workflow; never disable checks arbitrarily. |
| Tests fail yet step turns green | Script masks error with `|| true` or fails to exit non-zero. | Preserve exit codes and ensure pipelines fail when tests fail. |
| `after-script` fails yet step stays green | Errors in after-script do not alter main script status. | Put gating checks in `script`; use after-script for cleanup/logging. |
| `docker build` cannot reach daemon | Docker service/daemon not enabled. | Configure `services: - docker` on supported runtimes, verify Docker permissions. |
| Single push produces two pipelines | `default`/`branches` and `pull-requests` both match. | Review start conditions, pick appropriate design and cost trade-off. |
| Pipeline runs on unexpected commit | Confused branch/tag/PR context or YAML from another commit. | Check `BITBUCKET_COMMIT`, source/destination, and commit in UI. |
| Build times out or hits OOM | Script too slow, heavy image/tools, or runner out of resources. | Profile steps, optimize caching, check `size`/`max-time` and runner capacity. |
| Private image fails to pull | Invalid registry credentials, nonexistent image/tag, registry blocked by network. | Check `image.name`, registry permissions, and secured variables. |
| Files remain on Shell runner even without artifacts | Host has leftover state from prior run. | Never rely on residual data; clean up host and standardize environment. |

### 14.1. Troubleshooting in Order

1. **Trigger:** Was the pipeline selected and started?
2. **Parse YAML:** Could Bitbucket read the file and validate conditions?
3. **Image/runner:** Could it pull the image and spin up the environment?
4. **Clone:** Is the source at the right commit, with expected files and input dependencies?
5. **Script:** Which command first returned a non-zero error? Is any exit code masked?
6. **Artifact/cache:** Was data from the previous step downloaded properly?
7. **Permission/secret/network:** Are permissions or registry/dependency services missing?
8. **Status/PR:** Is the build tied to the right PR commit, and does it need a rerun or code fix?

Do not escalate to Admin permissions or remove branch restrictions just to "make the pipeline green"; identify the failing layer first.

## 15. Exercise: Tracing Step Lifecycle from Real Logs

### 15.1. Context

Assume team `PAYMENTS` has repository `checkout-api` in workspace `acme-eng`. Developer **An** works on branch `feature/PAY-184-validation`, reviewer **Bình** reads the PR, and maintainer **Chi** merges only when appropriate tests pass.

Practice requirements:

- Understand which image is used in each step.
- Observe `script` commands sequentially.
- Prove output files travel via `artifacts` rather than an old container surviving.
- Read pipeline status without deploying any real system.

### 15.2. Steps

1. On a **sandbox repository**, create `bitbucket-pipelines.yml` using the **two-step** example from Section 9.
2. Push to the feature branch; open **Pipelines** and select the executed build.
3. Record the **Build number**, `BITBUCKET_COMMIT`, and both step names.
4. Open Step A logs: point out where `output/build-info.txt` was created.
5. Open Step B logs: verify the file was downloaded and its SHA content matches Step A.
6. On another test branch or test commit, remove `artifacts` and observe Step B fail because the file is missing; **do not modify production pipelines**.
7. Restore the artifact and confirm both steps pass.
8. If a suitable Node.js project is available, try the PR config in Section 10 and observe the Alpine step's image override.
9. Discuss with the reviewer why **testing source** and **testing PR integration results** can differ, and why CI YAML must be reviewed before merge.

### 15.3. Evidence Table

| Verification Item | Expected | Recorded |
| --- | --- | --- |
| Trigger | Push on test branch starts `default` pipeline. | Branch, SHA, build number. |
| Step A Image | `alpine:3.20`. | Relevant build setup/log. |
| Step A Script | `mkdir`, `printf`, `test`, `cat` run sequentially. | Logs and output file. |
| Artifact | `output/build-info.txt` saved and downloaded to Step B. | Artifact path and Step B log. |
| Step B Image | Fresh container with declared image. | Step B build setup. |
| Remove artifact | Step B lacks file created in Step A. | Failure code and reason. |
| Restore artifact | Both steps pass. | Pipeline status and SHA. |
| Secrets | No tokens/passwords in code/logs. | Review outcome. |

**Pass criteria:** The learner explains verbally why `image` is not build output, `script` does not create one container per command, and `step` is a boundary requiring temporary data to be explicitly passed.

## 16. Checklist Before Applying to a Real Repository

- [ ] `bitbucket-pipelines.yml` is at repository root and Pipelines is enabled.
- [ ] `default`/`branches`/`pull-requests` triggers match intended events, avoiding unnecessary duplicates.
- [ ] Image includes the right toolchain; tag/digest chosen per security update policy.
- [ ] I know each Docker step has an isolated container and workspace.
- [ ] `script` is an ordered list of commands; failing commands do not have masked exit codes.
- [ ] Pass/fail gating tests reside in `script`, not solely in `after-script`.
- [ ] Files needed by later steps are declared in `artifacts` and reside inside the clone directory.
- [ ] Caches are used for performance, not as required data sources.
- [ ] Environment variables and secrets are declared in the right scope; do not expect `export` from prior steps to persist.
- [ ] I distinguish a build step's `image` from database/Docker services.
- [ ] `runs-on` and runner type are verified before applying Docker isolation assumptions.
- [ ] Production deploy or `main` push permissions are not granted to pipelines running untrusted PR code.
- [ ] Build logs, artifact upload/download, and exit statuses have been verified in a sandbox.
- [ ] Builds/CI used for PR merge checks correspond to the commit under review.

## 17. Self-Check Questions

**Question 1.** In Bitbucket Cloud, what does `image` typically define?  
**Answer:** The Docker image used to create the step's environment/container, containing the toolchain and base OS; not the artifact produced by the application.

**Question 2.** `image` is declared at the top of the file and inside a step. Which image does that step use?  
**Answer:** The image declared **inside the step** overrides the global image for that step.

**Question 3.** Do three command lines inside the same `script` create three independent containers?  
**Answer:** No. They run sequentially within the same step environment; Bitbucket does not automatically reset the filesystem between commands.

**Question 4.** Why can Step B not see a file just created by Step A?  
**Answer:** With Docker steps, each step gets its own container; files not committed or transferred via `artifacts`/external storage will not persist automatically.

**Question 5.** Which attribute passes the `dist` directory from Step A to Step B?  
**Answer:** Declare `artifacts` on the producer step, e.g., `dist/**`; the next step receives shared artifacts if download settings permit.

**Question 6.** Can caches completely replace `artifacts` for build outputs?  
**Answer:** No. Caches speed up dependencies and can miss or be evicted; artifacts retain outputs that need to pass between steps.

**Question 7.** Does `export MODE=test` in Step A automatically appear in Step B?  
**Answer:** Not by default. Use pipeline variables, shared `output-variables`, or artifacts depending on the data type.

**Question 8.** If `npm test` returns a non-zero exit code, does the step pass by default?  
**Answer:** No. The step fails; avoid writing `npm test || true`, which causes false-green pipelines.

**Question 9.** Does `after-script` run when the main `script` fails?  
**Answer:** Yes. It is intended for cleanup/notifications; errors inside `after-script` do not change the main script's result per supported behavior.

**Question 10.** If an Alpine step runs `npm ci` and receives `npm: not found`, what should you check?  
**Answer:** Whether the image/runner includes Node and npm; switch to a Node image or install the toolchain properly.

**Question 11.** Does the `default` pipeline always run only on `main`?  
**Answer:** No. It runs on branches lacking a matching `branches` definition, not as shorthand for the default branch.

**Question 12.** Can a push to a branch with an Open PR trigger two pipelines?  
**Answer:** Yes, if it matches both `default`/`branches` and `pull-requests`; inspect start conditions.

**Question 13.** Does cloning inside a Docker step fetch the entire Git history by default?  
**Answer:** No. Bitbucket Cloud documentation states the default clone depth is 50 commits; for full history, consider `clone.depth: full`.

**Question 14.** Can a step using `image: node:22-bookworm` automatically run `docker build`?  
**Answer:** Not necessarily. You need both the Docker CLI and a compatible daemon/service; a Node image does not provide a Docker daemon by default.

**Question 15.** What is the primary difference between a Cloud Docker step and a Linux Shell runner?  
**Answer:** A Docker step runs in a fresh container, while a Linux Shell runner executes on the host; toolchain, isolation, and cleanup behavior may differ.

**Question 16.** Does a green build after a pipeline run prove the code is safe to deploy to production?  
**Answer:** No. It only proves the configured commands and checks ran and passed; deployments require separate controls, permissions, testing, and tracking.

**Question 17.** When a PR pipeline reports `BITBUCKET_PR_ID` missing in a regular branch pipeline, why does that happen?  
**Answer:** `BITBUCKET_PR_ID` exists only in PR pipeline context; do not rely on it for all trigger types.

**Question 18.** Build setup fails before running `script`. Should you immediately change the test commands?  
**Answer:** Not yet. Check image pull, runner, clone, network, or cache/artifact restore errors before altering the script.

## 18. Key Takeaways

In Bitbucket Cloud Pipelines, **`image` selects the Docker environment**, **`step` is the execution unit with its own container, logs, resources, and status**, and **`script` is the sequential command list inside a step**. Each Docker step typically clones source independently, executes the script, saves declared artifacts/caches, and terminates the container. **Temporary files, variables, and processes do not automatically cross steps**; use artifacts, shared variables, or external storage when needed. Understanding this lifecycle helps teams cleanly separate unit tests, builds, security scans, and deployments, reduce "works on my machine" errors, protect secrets better, and attach reliable CI results to PRs before merging.

### Official References

- [Atlassian — Configure your first pipeline](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-first-pipeline/): enabling Pipelines, creating `bitbucket-pipelines.yml`, running your first build.
- [Atlassian — Docker image options](https://support.atlassian.com/bitbucket-cloud/docs/docker-image-options/): global/step/service `image`, default image, public and private registries.
- [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): `step`, `script`, `after-script`, execution order, and step attributes.
- [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/): `default`, `branches`, `pull-requests`, `tags`, `custom`, and overlapping triggers.
- [Atlassian — Git clone behavior](https://support.atlassian.com/bitbucket-cloud/docs/git-clone-behavior/): cloning at step start, default depth, `enabled`, and LFS.
- [Atlassian — Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/): shared/scoped artifacts, downloads, paths, and retention period.
- [Atlassian — Caches](https://support.atlassian.com/bitbucket-cloud/docs/cache-dependencies/): pre-defined caches, custom caches, and dependency loading efficiency.
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): default environment variables, secured variables, shared pipeline variables.
- [Atlassian — Configure your runner in bitbucket-pipelines.yml](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/): `runs-on`, runner labels, and Docker services.
- [Atlassian — Run Docker commands in Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/run-docker-commands-in-bitbucket-pipelines/): differences between build images and the Docker daemon/service.
