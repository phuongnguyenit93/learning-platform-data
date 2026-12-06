# Working Directory and Files Checked Out from the Repository

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module provides hands-on guidance for designing GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

When GitLab Runner executes a job, it prepares a working directory, populates it with the source code for the target revision, and runs the job's commands in the environment provided by the executor. Understanding the current working directory and checked-out contents helps scripts locate the right files, invoke the right tools, write outputs to the proper locations, and avoid depending on leftover data from previous runs.

After completing this lesson, learners will be able to identify the working directory using CI/CD variables, describe how the Runner retrieves source code from the repository, choose an appropriate checkout strategy, handle submodules and file paths, and explain why data produced in one job must be passed onward via artifacts or caches.

## 1. What Is a Job's Working Directory?

For each job, the Runner prepares a working directory to interact with the source code and related files. In the standard case, the Runner checks out the repository into this directory and runs `before_script` and `script` from the project root directory. The full path is provided via the predefined variable `CI_PROJECT_DIR`.

For example, suppose a repository has the following structure:

```text
web-app/
├── .gitlab-ci.yml
├── package.json
├── package-lock.json
├── src/
│   └── index.js
├── tests/
│   └── index.test.js
└── scripts/
    └── build.sh
```

When a job starts at the project root, `npm ci` can read `package-lock.json`, and `./scripts/build.sh` can be invoked using a relative path. If you need to reference a file regardless of the current working directory, you can construct an absolute path based on `CI_PROJECT_DIR`.

```yaml
inspect-workspace:
  script:
    - echo "Project directory: $CI_PROJECT_DIR"
    - pwd
    - ls -la
    - test -f "$CI_PROJECT_DIR/package.json"
```

`pwd` prints the shell's current working directory. `ls -la` lists hidden files as well, which may include `.git`. `test -f` checks whether a file exists and is a regular file. These are simple yet useful commands when a job cannot find a configuration file or script.

## 2. Distinguishing `CI_BUILDS_DIR` and `CI_PROJECT_DIR`

GitLab Runner provides two key variables for identifying working locations:

| Variable | Meaning | Usage |
| --- | --- | --- |
| `CI_BUILDS_DIR` | Root directory used by the Runner to store builds/workspaces | Understand the overall location of workspaces on the runner or configure custom clone paths |
| `CI_PROJECT_DIR` | Full path to the project directory where the job is currently working | Read source files, invoke scripts, generate outputs, and reference paths within a job |

The actual path depends on the executor, Runner configuration, and how projects are laid out on the machine. Do not hardcode a path like `C:\builds\project` or `/home/runner/builds/project` in scripts because a job may run on a different runner, a different executor, or a different operating system.

Use the variables provided by GitLab:

```yaml
show-paths:
  script:
    - echo "Build root: $CI_BUILDS_DIR"
    - echo "Project root: $CI_PROJECT_DIR"
    - cd "$CI_PROJECT_DIR"
    - pwd
```

In this example, `cd` moves the shell back to the project directory. When a script needs a file in a subdirectory, it can construct the path from `CI_PROJECT_DIR`, such as `"$CI_PROJECT_DIR/src/index.js"`. Quoting the variable prevents the shell from splitting paths containing spaces into multiple arguments.

### Choosing a Custom Clone Directory

Normally, the Runner determines the clone directory automatically. If there is a clear reason to change the location, you can use the `GIT_CLONE_PATH` variable:

```yaml
variables:
  GIT_CLONE_PATH: "$CI_BUILDS_DIR/custom/web-app"

build-app:
  script:
    - echo "Source is checked out under $CI_PROJECT_DIR"
    - npm ci
    - npm run build
```

`GIT_CLONE_PATH` must be inside `CI_BUILDS_DIR`. The ability to use a custom clone path also depends on the Runner's `custom_build_dir` option; if this feature is not enabled, the configuration may not behave as expected. Avoid pointing multiple concurrent jobs to the same clone directory because they can overwrite or delete each other's data. Only customize the path when the Runner administrator has explicitly designed workspace isolation.

## 3. How Does the Runner Check Out the Repository?

After GitLab assigns a job, the Runner prepares the execution environment and retrieves the source code according to the configured Git strategy. Source code is retrieved from the project repository at the ref/commit corresponding to the pipeline. For a pipeline on a specific commit, checking out ensures the job operates on the exact version of source code that the pipeline represents.

The overall flow can be illustrated as follows:

```mermaid
flowchart TD
    A[GitLab assigns job to Runner] --> B[Executor prepares environment]
    B --> C[Runner prepares working directory]
    C --> D{GIT_STRATEGY}
    D -->|clone| E[Clone fresh repository]
    D -->|fetch| F[Reuse workspace if present and fetch updates]
    D -->|none| G[Skip Git operations]
    D -->|empty| H[Create empty working directory]
    E --> I[Prepare submodules if requested]
    F --> I
    G --> J[Restore cache and download artifacts as configured]
    H --> J
    I --> J
    J --> K[Run before_script and script]
    K --> L[Collect artifacts/cache and finish job]
```

Specific operations may vary by executor and configuration. The key point is that checked-out source code, caches, and artifacts are distinct file sources; a file present in one job's workspace is not automatically present in the next job's workspace.

### Values of `GIT_STRATEGY`

The `GIT_STRATEGY` variable determines how the Runner prepares the repository:

| Value | Behavior | When to Consider |
| --- | --- | --- |
| `clone` | Creates a new workspace and clones the repository from scratch | When a clean workspace is needed without reusing an old checkout |
| `fetch` | Reuses an existing working copy if possible, fetches updates, and checks out the target revision | When reducing clone time on runners with reusable workspaces |
| `none` | Skips Runner Git operations | Only when the job explicitly supplies source code or does not need the repository; you must understand what data may remain in the workspace |
| `empty` | Prepares an empty working directory for the job | When a job needs to run without checking out the repository; the Runner can still process cache and artifacts as configured |

Job-level configuration example:

```yaml
inspect-release:
  variables:
    GIT_STRATEGY: clone
  script:
    - git rev-parse HEAD
    - git status --short
```

`clone` creates a fresh checkout so the job starts from a clean workspace. In return, this operation can take more time and bandwidth than `fetch`, especially for large repositories.

`fetch` is usually a suitable default when the Runner can reuse workspaces. The Runner updates the repository and sets the working tree to the commit to run. If no reusable working copy exists yet, the Runner must perform a clone to obtain a valid workspace.

`none` does not mean the Runner automatically downloads another copy of the code. Because Git operations are skipped, leftover files from a previous workspace may appear if the environment is reused. Do not use this strategy for jobs that must guarantee the exact commit source code unless there is an explicit step to prepare and verify the source code.

`empty` creates an empty workspace. The job can still receive caches or artifacts as configured, but no repository is checked out automatically. This strategy is useful for certain orchestration jobs or jobs processing inputs supplied from other sources.

### Controlling Checkout and Cleanup

Several additional variables allow fine-grained control over source retrieval:

- `GIT_CHECKOUT`: when enabled, the Runner checks out the required commit/ref after fetching Git data. When disabled, the Runner does not check out that revision; the working tree may not be at the commit the pipeline author expects. Only disable it when the job intentionally manages Git state itself.
- `GIT_CLEAN_FLAGS`: passes flags to the `git clean` command used to remove untracked files. The default is typically `-ffdx`, which includes removing ignored files. Set `GIT_CLEAN_FLAGS: none` to skip cleanup when local files genuinely need to be preserved, though this increases the risk of stale data affecting results.
- `GIT_DEPTH`: limits history depth during shallow clones/fetches. Small values can speed up source downloads, but commands requiring deep history, merge bases, or older tags may not work as expected.

Example:

```yaml
variables:
  GIT_DEPTH: "20"

unit-test:
  variables:
    GIT_STRATEGY: fetch
    GIT_CLEAN_FLAGS: "-ffdx"
  script:
    - git rev-parse --short HEAD
    - npm ci
    - npm test
```

Here, the Runner retrieves a shallow history of depth 20 and uses `fetch`. `GIT_CLEAN_FLAGS` instructs Git to clean untracked and ignored files according to the specified flags. If tests need to run `git describe` based on older tags or compare against distant commits, re-evaluate `GIT_DEPTH`.

## 4. Which Files Are Present in the Workspace?

After a successful checkout, the workspace typically contains:

- Files tracked by Git at the pipeline's commit/ref, including source code, configuration, scripts, and project directories.
- Git metadata directories such as `.git` if the checkout strategy creates a standard Git working copy.
- Submodule contents if the submodule strategy enables initializing and updating them.
- Restored caches and downloaded artifacts according to the job's configuration.
- Files created by the job itself during execution.

Do not assume every file present on a developer's machine is present in CI. For example, an uncommitted file that is not passed via an artifact will not appear in a clean checkout. Similarly, ignored files usually do not belong to the repository; if a job needs them, generate them in the job, provide them via variables, or retrieve them from a managed storage source.

### Ignored Files and Untracked Files

`.gitignore` instructs Git to ignore untracked paths matching a pattern. It does not exclude an already-committed file from checkout. Therefore:

- A committed `src/config.example.yml` is still checked out even if an ignore rule matches a similar pattern.
- An uncommitted and ignored `local.env` will not be cloned from the repository.
- Untracked files generated during a job may be deleted during the cleanup step of the next run.

Do not commit secrets or workstation-specific configuration to the repository just so CI can find them. Use CI/CD variables, secrets, or properly controlled artifacts suited to the purpose.

### Submodules

If a repository contains Git submodules, submodule directories are not necessarily populated simply by checking out the main repository. The `GIT_SUBMODULE_STRATEGY` variable controls how the Runner initializes submodules:

| Value | Behavior |
| --- | --- |
| `none` | Do not automatically initialize/update submodules |
| `normal` | Initialize and update direct submodules |
| `recursive` | Initialize and update nested submodules as well |

Example:

```yaml
build-with-submodules:
  variables:
    GIT_SUBMODULE_STRATEGY: recursive
  script:
    - git submodule status
    - ./scripts/build.sh
```

This job instructs the Runner to prepare nested submodules as well. The Runner needs access to the submodule repositories; if a submodule is private, credentials must be configured securely. When a job reports missing directories or missing source code from a submodule, check `.gitmodules`, URLs, access permissions, and `GIT_SUBMODULE_STRATEGY`.

## 5. Relative Paths and Invoking Files in Scripts

Relative paths are resolved from the shell's current working directory. If a job starts in `CI_PROJECT_DIR`, `src/index.js` points to `src/index.js` inside the repository. After a `cd` command, the same relative path can point elsewhere.

Example:

```yaml
build-web:
  script:
    - echo "Start at $PWD"
    - test -f "src/index.js"
    - cd scripts
    - test -f "build.sh"
    - ./build.sh
    - cd "$CI_PROJECT_DIR"
    - mkdir -p dist
    - cp src/index.js dist/index.js
```

After `cd scripts`, the shell is in the `scripts` directory, so `build.sh` is referenced directly. Before operating on `src`, the script returns to `CI_PROJECT_DIR`. You can use absolute paths anchored at `CI_PROJECT_DIR` to reduce dependence on the current directory.

For multi-line scripts, use a YAML block scalar for readability:

```yaml
run-checks:
  script:
    - |
      echo "Project: $CI_PROJECT_DIR"
      cd "$CI_PROJECT_DIR"
      find src -type f -name '*.js'
      npm test
```

The executor's shell and operating system affect command syntax, path separators, and available tools. For example, `find`, `ls`, and `pwd` are common on Linux environments; jobs running in PowerShell or Windows shells must use the corresponding commands. Avoid mixing Windows and Unix path syntax within the same script if the pipeline runs across multiple operating systems.

## 6. Workspaces Across Jobs: Checkout, Artifacts, and Caches

Each job has its own execution lifecycle and workspace depending on Runner/executor configuration. Two jobs may run on two different runners or in completely isolated environments. Even if they happen to run on the same host, do not rely on a local working directory remaining intact for the next job.

If a build job creates `dist/` and a deploy job needs that directory, pass it via an artifact:

```yaml
stages:
  - build
  - deploy

build-app:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 day

deploy-app:
  stage: deploy
  needs:
    - job: build-app
      artifacts: true
  script:
    - test -d dist
    - ./scripts/deploy.sh dist/
```

GitLab stores `dist/` as an artifact of the build job. The deploy job declares the dependency and downloads that artifact into its own workspace. Artifact paths are resolved relative to the project directory; ensure the declared path exists when the job completes.

Caches serve a different purpose: reusing data to speed up runs, such as downloaded libraries. A cache should not be the sole channel for passing required outputs between jobs, because cache restoration depends on keys, policies, runners, and cache backends. Use artifacts for outputs that must be transferred intentionally; use caches for reproducible data that benefits from reuse.

| Need | Appropriate Mechanism | Example |
| --- | --- | --- |
| Transfer build files from build job to deploy job | Artifact | `dist/`, installation packages, test reports |
| Reduce dependency download time between runs | Cache | package cache directory or downloaded dependencies |
| Environment-specific configuration or credentials | CI/CD variables or secrets | endpoints, deployment tokens |
| Long-term state used outside the pipeline lifecycle | External storage system or service | object storage, registry, database |

## 7. Inspecting and Troubleshooting the Workspace

When a job reports missing files or uses the wrong source code revision, collect diagnostic information at the beginning of the job:

```yaml
debug-workspace:
  script:
    - echo "CI_PROJECT_DIR=$CI_PROJECT_DIR"
    - echo "CI_BUILDS_DIR=$CI_BUILDS_DIR"
    - echo "CI_COMMIT_SHA=$CI_COMMIT_SHA"
    - pwd
    - ls -la
    - git rev-parse HEAD
    - git status --short
    - find . -maxdepth 2 -type f
```

These commands show the current directory, project location, checked-out Git commit, working tree status, and a partial file list. `find` is commonly available on Linux; replace it with the appropriate command if the executor uses another shell. Avoid printing the contents of configuration files that might contain secrets.

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `No such file or directory` | Wrong relative path, job is in a different directory, or file is not committed | Print `pwd`, `CI_PROJECT_DIR`, list directories, and inspect files in the commit |
| File exists on local machine but not in CI | File is uncommitted, ignored, or only exists locally | Check `git status`, ignore rules, and how the file is supplied to CI |
| Job runs on outdated source code | Checkout was skipped, old workspace was reused, or script switched branches | Check `GIT_STRATEGY`, `GIT_CHECKOUT`, `git rev-parse HEAD`, and Git commands in scripts |
| File generated in previous job disappears | Later job uses a different workspace or file was not passed as an artifact | Declare artifacts and appropriate `needs`/dependencies |
| Submodule directory is empty | Submodules were not initialized or Runner cannot access child repository | Check `GIT_SUBMODULE_STRATEGY`, `.gitmodules`, URLs, and access permissions |
| Results vary between runs | Leftover old files, mismatched cache, or reliance on reused workspace | Check checkout strategy, clean flags, cache keys, and script reproducibility |

A useful check is to verify three separate things: which directory the job is running in; which commit was checked out; and whether a needed file comes from the repository, an artifact, a cache, or an external source. Knowing a file's source makes debugging much clearer.

## 8. Safety and Reproducibility of the Working Directory

The workspace can contain source code, build outputs, logs, and data generated during execution. Treat workspace contents as input data that can affect job outcomes:

1. Prefer `clone` or `fetch` with checkout of the exact commit for standard build and test jobs. Avoid skipping checkout if the job needs the pipeline's source code.
2. Keep appropriate cleanup mechanisms so untracked files from previous runs do not skew results. Only preserve local files when justified and when the impact is understood.
3. Do not store secrets in the repository or in workspace files packaged into artifacts. Use properly scoped and permissioned CI/CD variables/secrets.
4. Do not share the same `GIT_CLONE_PATH` across jobs that may run concurrently. Workspaces must be isolated to prevent overwriting or reading the wrong data.
5. Use artifacts to pass mandatory outputs and caches to speed up builds. Set artifact and cache retention periods aligned with the data lifecycle.
6. Write scripts that can execute from `CI_PROJECT_DIR`, without depending on hardcoded paths on a specific machine.

If a job needs a file created at runtime, generate it explicitly or declare it as an artifact. If a job needs data from a previous run, explicitly define whether that data is managed by a cache, artifact, registry, or another storage system. Never rely on the accidental persistence of an old workspace.

## 9. Key Takeaways When Writing Job Scripts

- `CI_PROJECT_DIR` is the primary reference point for project source code and scripts; `CI_BUILDS_DIR` is the Runner's workspace root directory.
- The Runner checks out source code according to `GIT_STRATEGY`; `clone`, `fetch`, `none`, and `empty` have distinct behaviors.
- `GIT_CHECKOUT`, `GIT_CLEAN_FLAGS`, `GIT_DEPTH`, and `GIT_SUBMODULE_STRATEGY` adjust how the repository is prepared.
- Relative paths depend on the current working directory; use `CI_PROJECT_DIR` when stable paths are needed.
- Each job must be treated as having its own workspace; use artifacts to pass outputs and caches to reuse reproducible data.
- Inspect `pwd`, `CI_PROJECT_DIR`, commit SHA, and file listings before modifying complex scripts.

A reliable job always knows where it is running, which commit it is using, and where each file comes from. By managing the working directory and checkout process explicitly, pipelines become less dependent on specific runner hosts, easier to troubleshoot, and able to produce repeatable results.
