# Optimizing Clones for Workstations, CI, and Distributed Teams

## Lesson Objectives

In the **COLLABORATION_BITBUCKET** module, development teams collaborate across workspaces, Git repositories, permissions, branches, pull requests (PRs), code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security. Every developer needs source code on their machine; every pipeline needs to check out the right commit to build/test; multi-site teams need reliable cloning and fetching despite long history, many refs, or large files.

**Slow clones** increase onboarding time, CI wait times, bandwidth consumption, and infrastructure pressure. Yet cutting clone time does not always mean fetching the least history. A build computing release notes, merge bases, or rerunning older commits may need full history; a step that only lints current files may not need a Git clone or LFS at all.

After this lesson, you can:

1. Explain the clone stages: connection/authentication, ref advertisement, Git pack transfer, checkout, and Git LFS download.
2. Choose workstation clone strategies: clone once, periodic fetch, shallow clone, sparse checkout, and Git worktrees.
3. Configure Bitbucket Pipelines with `clone.depth`, `clone.enabled`, and `clone.lfs` at pipeline or step level.
4. Know when full history, tags, merge bases, and older commits are required.
5. Shrink repository size by preventing large files, using Git LFS, artifact registries, and controlled history cleanup.
6. Recognize the impact of high tag/ref counts and network/authentication issues.
7. Distinguish Smart Mirroring on Data Center from Cloud Smart Mirroring, which no longer accepts new installations.
8. Measure before/after, pinpoint bottlenecks, and write clone-performance runbooks without sacrificing history or security.

> **Scope:** Focused on Git and Bitbucket Cloud Pipelines; Smart Mirroring is separated for Bitbucket Data Center and legacy Bitbucket Cloud setups. Repository names, URLs, branches, and metrics are hypothetical. Never rewrite history, force-push, alter mirrors, or modify production CI configs just for practice.

## 1. What Does a Clone Contain and Why Can It Be Slow?

### 1.1. Cloning Creates an Independent Working Git Copy

When running `git clone`, Git creates the working directory and required metadata:

~~~text
orders-api/
├── .git/
│   ├── objects/       # commits, trees, blobs, and packfiles
│   ├── refs/          # branch/tag references
│   ├── config         # remotes and local settings
│   └── ...
├── src/
├── tests/
└── docs/
~~~

- **Object database:** file contents (blobs), directory trees (trees), commit and tag objects.
- **Refs:** branch/tag names pointing to commits or objects.
- **Working tree:** checked-out files for editing.
- **Remote-tracking refs:** tracking branches from the remote, typically `origin`.
- **LFS objects:** large files stored in Git LFS, while the Git repository holds pointer files.

A standard clone downloads not only current source; it also fetches commit history and refs per configuration, then checks out the working tree.

### 1.2. Five Stages to Distinguish

~~~mermaid
flowchart LR
    A["Connect + authenticate"] --> B["Fetch refs"]
    B --> C["Negotiate and transfer Git pack"]
    C --> D["Checkout working tree"]
    D --> E["Download Git LFS if enabled"]
~~~

| Stage | Can Be Slowed By | Signs to Watch |
| --- | --- | --- |
| **Connection/auth** | DNS, TLS, proxy, VPN, SSH key, credential manager, SSO | Long pause before seeing remote refs |
| **Refs** | Too many branches/tags, hooks/authorization | Ref advertisement takes long |
| **Pack transfer** | Large repo/history, binary files, bandwidth, RTT | Slow "Receiving objects" |
| **Checkout** | Many small files, antivirus/indexer, slow disk | Pack finished downloading yet checkout lags |
| **LFS** | Many large binaries, many LFS objects, network/storage quota | Clone finishes yet LFS file downloads take long |

Measuring total clone duration is necessary but insufficient. If auth causes the delay, lowering shallow depth helps nothing. If checkout creates hundreds of thousands of small files, trimming history may yield little gain.

### 1.3. Clone, Fetch, Pull, and Checkout Differ

- `git clone`: creates a new local repository from a remote.
- `git fetch`: downloads new refs/objects and updates remote-tracking refs without altering the current working tree.
- `git pull`: fetches then integrates changes into the current branch (merge/rebase per config).
- `git checkout`/`git switch`: switches branches or revisions inside a local clone.

**Cloning is normally a one-time action on a developer machine.** Afterward, fetch/pull inside the existing clone rather than deleting the folder and re-cloning repeatedly.

## 2. Choosing Clone Strategies for Developer Machines

### 2.1. Full Clone for Long-Term Work

~~~bash
git clone git@bitbucket.org:team-platform/orders-api.git
cd orders-api
git status
git remote -v
~~~

Use the exact URL from **Bitbucket → Repository → Clone**. Before cloning over SSH, configure your public key; for HTTPS, use Git Credential Manager or a currently supported Bitbucket auth method.

Never place tokens/passwords directly inside URLs, shell history, or scripts committed to Git. SSH vs. HTTPS is primarily a protocol/auth choice; do not assume one is universally faster.

### 2.2. Shallow Clone: Fetching Only Partial History

When only current code on one branch is needed without older history:

~~~bash
git clone --depth 1 --single-branch --branch main \
  git@bitbucket.org:team-platform/orders-api.git orders-api
~~~

- `--depth 1` limits fetched history to the latest commit.
- `--single-branch` tracks only the selected branch.
- `--branch main` selects the branch to check out.

Shallow clones suit long-history repositories, tasks needing only the current snapshot, or disposable checkouts. They **do not shrink the current file tree**; every file needed for the checked-out branch/commit must still be present.

### 2.3. When Deeper History Is Needed

~~~bash
# Extend history by 100 more commits for the tracked branch.
git fetch --deepen=100 origin main

# Or fetch the entire remaining history.
git fetch --unshallow origin
~~~

Inspect:

~~~bash
git rev-parse --is-shallow-repository
git log --oneline --decorate -20
~~~

If `git rev-parse --is-shallow-repository` returns `true`, the repository is still shallow. Do not assume one `--deepen` call downloaded full history.

### 2.4. Limitations and Risks

Shallow clones can hinder `git log`/`git blame` requiring deep history, `git describe` computing versions from old tags, computing merge bases, generating changelogs, building old commits, pushing shallow history to remotes rejecting shallow updates, or regression/bisect analysis.

Atlassian notes Bitbucket Pipelines defaults to depth 50; rerunning builds older than 50 commits or force-pushes making commits unreachable can trigger "commit not found" errors. Increasing depth helps when history is merely truncated; if a force-push removed commits from all refs and the remote dropped those objects, **even a full clone cannot recover lost commits**.

### 2.5. Cloning One Branch and Omitting Tags When Unneeded

~~~bash
git clone --depth 1 --single-branch --no-tags \
  --branch release/2.x \
  git@bitbucket.org:team-platform/orders-api.git orders-release
~~~

`--no-tags` avoids automatically fetching tags during cloning. If tools later require tags, fetch them intentionally:

~~~bash
git fetch --tags origin
git tag --list
~~~

Never use `--no-tags` for release tasks needing the latest tag or Git-tag-based versioning.

### 2.6. Sparse Checkout for Monorepos

~~~bash
git clone --no-checkout git@bitbucket.org:team-platform/mono-repo.git
cd mono-repo

git sparse-checkout init --cone
git sparse-checkout set services/orders shared/contracts docs
git checkout main
~~~

The working tree displays only selected paths. This cuts file counts to open/index and working-tree disk usage in certain workflows.

**Limitation:** Standard sparse checkout is not partial clone. If the server/client still transfers all Git objects, network transfer may not drop proportionally. Do not claim `git sparse-checkout` automatically reduces transferred bytes in every Bitbucket workflow. Partial clone/filtered fetches require matching server, client, and config support; verify real capabilities before designing around them.

### 2.7. Git Worktrees for Multiple Branches Without Re-Cloning

~~~bash
git fetch --prune origin
git worktree add -b feature/order-export ../orders-export origin/main
git worktree add -b hotfix/order-timeout ../orders-timeout origin/main
git worktree list
~~~

Each worktree has its own working tree and `HEAD` while sharing one object store, avoiding re-downloading the whole repository per branch.

Remove a worktree once clean and no longer needed:

~~~bash
git worktree remove ../orders-export
git worktree prune
~~~

Never delete folders manually without understanding worktree state. A normal branch cannot be checked out simultaneously across multiple worktrees if Git guards against concurrent use.

### 2.8. Developer Selection Rules

| Need | Approach |
| --- | --- |
| Long-term development, reviews, debugging | Regular clone, periodic fetch |
| Quick snapshot/branch read | Shallow + single branch |
| Huge repo, editing one monorepo slice | Sparse checkout; evaluate partial clone if supported |
| Multiple active branches concurrently | Git worktree |
| Fresh local clone after old one broke | Back up/finalize local edits, then re-clone |
| Regression analysis or release history | Full history and required tags |

## 3. Optimizing Bitbucket Pipelines Clones

### 3.1. Pipelines Clones 50 Commits by Default

Per **Git clone behavior**, Bitbucket Pipelines runs a Git clone at the start of every step unless disabled. Default:

~~~yaml
clone:
  depth: 50
~~~

- `depth` accepts a positive integer or `full`.
- Default is **50 commits**.
- Configurable globally at pipeline level or overridden per step.
- `enabled` turns cloning on/off per step or whole pipeline.
- `lfs` toggles downloading Git LFS files during clone.

The default 50 usually balances speed and partial history. There is no need to set `full` on every pipeline just thinking "full is safer."

### 3.2. Using Short Depth for Normal Builds/Tests

~~~yaml
clone:
  depth: 2
  lfs: false

pipelines:
  default:
    - step:
        name: Unit tests
        script:
          - test -f README.md
          - echo "Run unit tests for the checked-out commit"
~~~

This configuration is illustrative. Real builds need project test commands. Depth 2 is merely an example; choose a depth sufficient for commit comparisons or analysis tools in use.

### 3.3. Full Clone Only in Steps Needing Complete History

~~~yaml
clone:
  depth: 2

pipelines:
  default:
    - step:
        name: Fast validation
        script:
          - echo "Run tests that only need current source"

    - step:
        name: Generate release notes
        clone:
          depth: full
        script:
          - git fetch --tags
          - git describe --tags --always
          - git log --oneline -50
~~~

Use full history when finding old release tags/commits, computing changelogs, running merge-base tools, rerunning old builds beyond shallow depth, or executing Git tasks requiring full history.

Do not set full clone across the entire pipeline if only one release step needs history.

### 3.4. Disabling Clone in Steps That Do Not Need Source

~~~yaml
pipelines:
  default:
    - step:
        name: Build from source
        script:
          - test -f README.md
          - echo "Build and test"

    - step:
        name: Notify release channel
        clone:
          enabled: false
        script:
          - echo "Send notification using an approved integration"
~~~

`clone.enabled: false` can be set globally or per step. Disable cloning only when a step genuinely needs no source files; if scripts read YAML, run Git, or read non-artifact files, the step will fail.

### 3.5. Avoid Downloading All LFS Across Every Step

Bitbucket Pipelines does not download all LFS objects unless `clone.lfs` is enabled. Atlassian recommends enabling LFS only on **steps that need it**, or fetching specific files selectively to reduce build time and resource usage.

~~~yaml
clone:
  depth: 2
  lfs: false

pipelines:
  default:
    - step:
        name: Unit tests without large assets
        clone:
          lfs: false
        script:
          - echo "Test source that does not require large assets"

    - step:
        name: Test model integration
        clone:
          lfs: true
        script:
          - echo "This step needs the repository LFS files"
~~~

If only specific LFS files are needed, install Git LFS in the step and use an include filter:

~~~bash
git lfs install
git lfs pull --include="models/orders/**"
~~~

Verify paths and actual LFS pointers; never assume all runner images come with Git LFS pre-installed.

### 3.6. Clone Behavior by Workload

| Step | Depth | LFS | Clone Enabled | Reason |
| --- | --- | --- | --- | --- |
| Unit tests | 2–50 | false if unneeded | true | Needs current source and minimal history |
| Integration test using binaries | 2–50 | true or specific include | true | Needs assets |
| Release notes/versioning | full | usually false | true | Needs tags/history |
| Notify-only | Irrelevant | false | false | Needs no Git working tree |
| Deploy from published artifact | As required | false if artifact complete | Can be false | Does not rebuild source |

### 3.7. Caches and Artifacts Do Not Replace Cloning

- **Caches** reduce repeated downloads of dependencies/build tools (e.g., Maven/Gradle/npm caches).
- **Artifacts** pass outputs between steps of the same pipeline via artifact storage.
- **Clone depth** controls how much Git history is checked out.
- **LFS** controls whether binary objects outside the Git object database are downloaded.

Do not cache entire Git repositories as a generic fix without understanding invalidation and consistency. Optimizing clone depth, LFS, step boundaries, and separate dependency caches is easier to manage.

### 3.8. Beware `shallow update not allowed` and `git pull` in CI

Atlassian has a KB on `shallow update not allowed` errors when Pipelines pushes from a shallow clone to certain external Git providers. If a pipeline must push history to another remote, evaluate a full clone:

~~~yaml
clone:
  depth: full

pipelines:
  default:
    - step:
        name: Publish to external Git remote
        script:
          - git remote -v
          - echo "Authenticate securely and push only the approved refs"
~~~

Atlassian also has a KB noting that `git pull` in Pipelines can pull commits from a branch different from the build-triggering branch when configured with full clone. CI should rely on the **commit that triggered the pipeline** and use explicit ref fetches/checkouts when branch comparisons are needed. Avoid unqualified `git pull` to "get the latest" inside a commit-bound build.

## 4. Optimizing Git LFS and Large Files

### 4.1. Why Do Binary Files Bloat Repositories Quickly?

Git stores snapshots and history. When a large binary changes repeatedly, old versions can remain in the object database. Removing a file from the working tree or adding it to `.gitignore` in a new commit **does not remove existing blobs from history**.

Example:

~~~text
models/model.bin   450 MB
assets/video.mp4   900 MB
build/output.zip   600 MB
~~~

If committed across multiple versions, the repository can grow quickly and every clone/fetch must transfer the associated object history.

### 4.2. Git LFS Stores Pointers in Git

Git LFS replaces large file contents with **pointer files** in the Git repository while actual files live in LFS storage. On clone/fetch, clients download LFS objects per configuration.

~~~text
Git repository:
  models/model.bin -> LFS pointer
  assets/video.mp4 -> LFS pointer

LFS storage:
  actual model.bin (binary content)
  actual video.mp4 (binary content)
~~~

LFS can speed up Git clones/fetches because Git does not transmit huge historical binary blobs. Yet if every pipeline downloads all LFS objects, total time and network usage stay high. Download only what is genuinely needed.

### 4.3. Tracking File Types with Git LFS

~~~bash
git lfs install
git lfs track "*.psd"
git lfs track "*.mp4"
git add .gitattributes
git add assets/design.psd assets/demo.mp4
git commit -m "Track large design assets with Git LFS"
~~~

Verify:

~~~bash
git lfs ls-files
git check-attr filter -- assets/design.psd
~~~

`.gitattributes` is source configuration and should be reviewed in PRs. Never blindly track files that are text source or dependencies needed for reproducible builds.

### 4.4. Git LFS Is Not for Every Artifact

| Data | Suitable Storage |
| --- | --- |
| Source code, configs, scripts | Git repository |
| Binary assets needing source-coupled versioning | Git LFS when appropriate |
| Build outputs, ZIPs, installers | Artifact/package registry |
| Container images | Container registry |
| Very large datasets | Appropriate object storage/data platform |
| Dependency packages | Package manager/cache/registry |
| Logs and test reports | CI artifacts/logging system |

Never use Git repositories as storage for backups, videos, build outputs, or dependency directories.

### 4.5. Bitbucket Cloud Storage Notes

Atlassian recommends keeping repositories **under 2 GB** for fast server operations and downloads. Bitbucket Cloud has a **4 GB repository limit**; once exceeded, new pushes may be rejected until size is reduced. Free workspaces have a separate total repository storage limit per plan documentation.

Docs also describe **Block pushes with files over 100 MB** enabled by default in current repository settings; admins can inspect under **Repository settings → Repository details → Advanced**. Never disable this limit just to permit committing a large binary without a proper storage solution.

### 4.6. Preventing Large Files Before Pushing

- Maintain `.gitignore` for build artifacts, IDE settings, dependencies, caches, and temp files.
- Use `.gitattributes` to designate LFS files.
- Keep large-file push blocks enabled.
- Add CI or local hook checks to catch files exceeding policy thresholds.
- Review PRs modifying binaries or generated files.
- Separate artifacts out of source repositories.
- Monitor repository size before nearing limits.

Example `.gitignore`:

~~~gitignore
# Build outputs
target/
dist/
build/
out/

# Dependencies and local environments
node_modules/
.venv/
vendor-cache/

# IDE and OS
.idea/
.vscode/
.DS_Store
Thumbs.db

# Local secrets
.env
.env.*
!.env.example
~~~

Tailor to the stack; do not ignore source or lockfiles required for reproducible builds.

### 4.7. Removing Large Files from History Is Destructive

If large files span many commits, deleting from HEAD does not materially shrink the repository. Git history must be rewritten with tools like BFG or `git-filter-repo` per Atlassian guidance.

Before rewriting:

1. Identify files/objects to remove and why.
2. If files contain credentials/secrets, **rotate/revoke secrets first**; rewriting history does not recall already-cloned copies.
3. Create backups/mirror clones and verify recoverability.
4. Notify all repository users; freeze pushes during the maintenance window.
5. Plan handling for branches/tags and forks.
6. Rewrite on a controlled copy; verify refs/object sizes.
7. Push new history per approved plan; force-push may be needed and can overwrite concurrent edits.
8. Require every contributor to take a **fresh clone** or guided reset, avoiding pushing old objects back.
9. Check repository size after garbage collection.
10. Record post-change evidence and restore normal workflows.

Never run `git push --force` casually on an active repository. It is a team-wide change, not a solo clone optimization.

## 5. Keeping Repositories Healthy Over Time

### 5.1. Checking Repository Size and Object Database

~~~bash
git count-objects -vH
git rev-list --count --all
git for-each-ref --format="%(refname)" | wc -l
git tag --list | wc -l
~~~

These commands measure the current local clone, not the exact repository size in Bitbucket Cloud. Cross-check with Repository details and dashboards. On shallow clones, `git rev-list --all` reflects only available history, not full remote history.

On Windows PowerShell, count tags via:

~~~powershell
(git tag --list | Measure-Object -Line).Lines
~~~

### 5.2. Too Many Tags/Refs Can Also Cause Slowness

Atlassian has a KB on Bitbucket Cloud clone/UI slowness when tag counts and empty directories under Refs exceed a threshold; the doc cites **over ~3,000 tags** as a sign worth investigating. This is a diagnostic benchmark in the KB, **not a universal Git limit**.

Best practices: tag actual releases, not every branch/build; prune refs/tags per retention and approval; preserve audit-valuable release tags; never delete tags still referenced by deployment tooling.

### 5.3. Never Run Arbitrary Garbage Collection Remotely

Git uses packing and garbage collection to organize its object database. Locally, let Git auto-maintain or use commands matching your Git version. On Bitbucket Cloud, server-side garbage collection is platform-managed; post-rewrite, follow Atlassian guidance and contact Support if storage does not drop as expected.

Never access server filesystems or run manual GC on the Cloud service. On Data Center, all repository maintenance must follow admin runbooks and backup/cluster procedures.

## 6. Distributed Teams: Network, Caching, and Smart Mirroring

### 6.1. Distinguishing Cloud and Data Center

| Platform | Mirror Option |
| --- | --- |
| **Bitbucket Data Center** | Smart Mirroring and mirror farms are Data Center features serving nearby site clones/fetches and offloading CI/CD |
| **Bitbucket Cloud** | Cloud Smart Mirroring was deprecated for new installations on **21/04/2021**; legacy setups continue running but are no longer supported by Atlassian |
| **Cloud teams without mirrors** | Prioritize repo optimization, shallow Pipelines clones, selective Git LFS, local reuse/caches, and connectivity |
| **Cloud with legacy mirrors** | Audit health/reliability, plan replacement; do not treat as a supported new architecture |

**Do not recommend newly deploying Smart Mirroring for Bitbucket Cloud.** Atlassian docs clearly state new installations stopped being supported on 21/04/2021 and existing setups are unsupported.

### 6.2. Smart Mirroring on Bitbucket Data Center

With properly licensed Bitbucket Data Center, Smart Mirroring places mirrors/farms near remote sites or CI:

~~~text
Primary Bitbucket Data Center
        │
        ├── Mirror site Asia
        │      └── developers / CI in Asia
        ├── Mirror site Europe
        │      └── developers / CI in Europe
        └── Mirror site Americas
               └── developers / CI in Americas
~~~

- Mirrors are **read-only** copies of primary.
- Clones/fetches from mirrors can be faster because users are closer over LAN/site WAN.
- Authentication/authorization delegates to primary; mirrors reflect users/groups/permissions.
- Pushes proxy/route to upstream/primary per protocol and config; mirrors do not independently own new branches.
- Mirrors sync automatically with built-in retry/recovery and consistency checks per docs.
- Mirror farms can distribute clone load for CI and release systems so primary serves UI/PRs.

This is a **Data Center** architecture requiring Platform teams to operate HTTPS certificates, networking, capacity, sync health, licensing, and DR.

### 6.3. Clone/Fetch from Mirror, Push to Primary

1. Developer picks the mirror nearest their location.
2. Clones/fetches from the mirror.
3. Pushes go upstream/primary per Bitbucket-provided URLs and config.
4. Pull requests, browsing, and repo administration stay on primary.
5. If a mirror desyncs or goes down, fall back to primary per runbook.

Never rewrite remote URLs for an entire team using guessed mirror URLs. Use **official clone URLs** and site-specific administrator instructions.

### 6.4. Legacy Cloud Smart Mirroring

Bitbucket Cloud docs explain Cloud Smart Mirroring used a customer-hosted Bitbucket Data Center instance to mirror Cloud repositories; mirrors were read-only, pushes went to Bitbucket Cloud primary, and distributed teams got faster clones/fetches including LFS. **No new installations since 21/04/2021**; existing setups continue running unsupported.

If an organization runs a legacy mirror, confirm owner/version/certificates/sync, maintain a direct clone path to Cloud primary, never rely on the mirror as a single point for pushes/releases, and plan an architectural transition.

### 6.5. Without Mirrors: Practices for Distributed Teams

- Keep repositories small; remove build outputs and binary history.
- Use LFS for binaries needing source-coupled versioning, with selective pulls.
- Use shallow clones for CI jobs needing only snapshots.
- Developers clone once and fetch rather than deleting/re-cloning daily.
- Use worktrees when working on multiple branches.
- Reduce unneeded tags/refs.
- Place CI runners near registries/artifact sources where possible and measure network latency.
- Cache dependencies properly; do not confuse caches with Git object mirrors.
- Distribute artifacts via registries near CI/deployments rather than committing artifacts to Git.
- Coordinate maintenance windows and support across time zones.

## 7. Measuring and Diagnosing Clone Performance

### 7.1. Controlled Baseline Measurement

On Linux/macOS/Git Bash:

~~~bash
time git clone git@bitbucket.org:team-platform/orders-api.git orders-api-test
~~~

On Windows PowerShell:

~~~powershell
Measure-Command {
  git clone git@bitbucket.org:team-platform/orders-api.git orders-api-test
}
~~~

Record timestamp, site/region, and network type; Git/OS version; clone URL/protocol (never credentials); clone depth and LFS; repository size and ref/tag counts; connection/transfer/checkout/LFS timings; cold/warm caches and local disk type.

Run multiple trials under identical conditions. One transient network spike is insufficient to justify changing clone configs.

### 7.2. Reading Git Object Statistics

~~~bash
git count-objects -vH
git rev-list --count --all
git for-each-ref --format="%(refname)" | wc -l
git tag --list | wc -l
git lfs ls-files
~~~

Compare local output with Repository details/Bitbucket usage. If local clone is shallow, `git rev-list --all` reflects only local history, not full remote history.

### 7.3. Tracing Git to Separate Stage Timings

Git supports Trace2 performance output. On Linux/macOS/Git Bash:

~~~bash
GIT_TRACE2_PERF=1 git clone git@bitbucket.org:team-platform/orders-api.git clone-trace
~~~

On PowerShell:

~~~powershell
$env:GIT_TRACE2_PERF = "1"
git clone git@bitbucket.org:team-platform/orders-api.git clone-trace
Remove-Item Env:GIT_TRACE2_PERF
~~~

Traces can reveal paths, usernames, or environment metadata. Scrub before sharing externally; **never post tokens, credentials, or sensitive info** to Atlassian Community.

### 7.4. Stage-by-Stage Diagnostic Matrix

| Symptom | Possible Cause | Next Check |
| --- | --- | --- |
| Long wait before transfer starts | DNS, SSH handshake, HTTPS/TLS, proxy, SSO/auth | Try another authorized route; inspect credential manager/SSH |
| Slow ref retrieval | Many branches/tags, server hooks, authorization | Count refs/tags; ask admin about refs KB |
| Slow "Receiving objects" | Huge repo/history/binaries, network RTT/bandwidth | Size, LFS, depth, pack transfer |
| Slow "Resolving deltas" | CPU, complex object packs, client version | Git version, CPU, and trace |
| Slow checkout | Many small files, antivirus, disk I/O | Compare local disk, sparse working tree |
| Slow LFS download | Many binaries or network to LFS storage | Per-step LFS, pull include |
| Only Pipelines slow | Per-step clone depth/LFS, runner location, setup | Build setup log, step-level clone config |
| Only one site slow | VPN/WAN/proxy/routing | Compare other sites, network path |
| Small clone yet UI/refs slow | Excessive tags/empty refs directories | Count tags/refs and follow KB |
| DC clone slow despite tiny repo | Auth/LDAP, cache/disk, or plugin hooks | Profiling/logs and Data Center KBs |

### 7.5. Specific Notes for Data Center

If Bitbucket Data Center clones are slow, do not optimize client commands alone. Causes may include authentication/LDAP referrals, server hooks/plugins processing Git operations, SCM cache disabled due to low `BITBUCKET_HOME` disk space, disk I/O, node resources, networking, or mirror synchronization.

Atlassian has KBs on slow clones from LDAP **Follow referrals**, and disabled caches when `BITBUCKET_HOME` lacks disk space. Only Data Center administrators should adjust LDAP/cache/server settings; never tune server parameters from clients.

## 8. Common Errors When Optimizing Clones

| Error/Symptom | Cause | Resolution |
| --- | --- | --- |
| Pipeline cannot find commit | Shallow depth too small, force-push orphaned commit, or build too old | Check commit/ref; increase depth/full if history still exists |
| Push to external remote says `shallow update not allowed` | Remote rejects shallow history | Use full clone for push step per KB |
| Release notes missing tags | Clone skipped tags or depth too shallow | Fetch tags and full history for release step |
| `git describe` returns unexpected version | Missing required tags/history | Fetch full history/tags, verify tags |
| `git pull` pulls unexpected branch | Branch/ref omitted in CI | Fetch and check out explicit ref |
| CI spends time downloading LFS in every step | Global `lfs: true` | Disable globally, enable per step or pull include |
| Disabling clone breaks step | Script still reads source or runs Git | Disable clone only when source is unneeded |
| Sparse checkout does not reduce network | Git objects still downloaded pre-checkout | Distinguish working tree from partial clone |
| Repeated re-cloning on dev workstation | Workflow deletes local clones frequently | Reuse clones, fetch, worktrees |
| Repo exceeds 2 GB | Accumulated binaries/build artifacts/history | Git LFS, artifact registry, history maintenance |
| Push over 4 GB rejected | Bitbucket Cloud repository limit | Reduce repository size per runbook |
| Git LFS pull fails | Missing Git LFS/auth/storage or bad path filter | Check LFS installation, credentials, and patterns |
| Clones slow as tags grow | Too many refs/tags | Inventory and prune per retention |
| Mirror out of sync | Network/certificates/primary link | Check mirror health and runbook |
| Cloud legacy mirror unsupported | Feature deprecated for new installs since 2021 | Do not create new ones; plan replacement |
| Worktree refuses removal | Worktree has uncommitted changes or branch in use | Check `git status`, commit/stash, then remove |
| Shallow clone lacks blame history | Too few commits fetched | Deepen/unshallow or use full clone for analysis |
| BFG rewrite did not shrink size | Objects still held by refs or GC incomplete | Inspect refs, follow Atlassian maintenance guidance |

## 9. Reference Baselines for Three User Groups

### 9.1. Developer Workstations

| Need | Baseline |
| --- | --- |
| Initial clone | Full clone for active development repos; shallow/single branch for brief tasks |
| Multiple parallel branches | Git worktree |
| Monorepo | Sparse checkout by needed directories; verify network impact |
| Binary assets | Git LFS and selective pulls |
| Daily updates | Fetch/prune and switch; avoid pointless re-cloning |
| Authentication | SSH key or Git Credential Manager, never tokens in URLs |
| Disk | Monitor object store, worktrees, and local LFS cache |
| Release/debug | Necessary full history/tags |

### 9.2. CI/CD on Bitbucket Pipelines

| Need | Baseline |
| --- | --- |
| Normal builds/tests | Depth 2–50 depending on tools |
| Changelog/release | Full depth + tags in dedicated step |
| No source needed | `clone.enabled: false` |
| Binaries needed for tests | Per-step LFS or include filter |
| Dependencies | Pipelines caches |
| Passing outputs between steps | Artifacts |
| Pushing to external remotes | Evaluate shallow/full history |
| Rerunning old commits | Account for force-pushes and depth |
| Cost reduction | Avoid cloning/LFS in every step unless needed |

### 9.3. Site-Distributed Teams

| Platform | Baseline |
| --- | --- |
| New Bitbucket Cloud | Small repos, proper LFS, shallow CI, local clone reuse |
| Legacy Bitbucket Cloud mirror | Document unsupported status, owner, and replacement plan |
| Bitbucket Data Center | Evaluate Smart Mirroring/mirror farms near remote sites |
| Multi-site CI on DC | Use mirrors for clone/fetch load when architecture fits |
| All platforms | Measure network/auth/refs/pack/checkout separately; keep fallbacks and runbooks |

## 10. Lab Exercise A — Comparing Full Clone and Shallow Clone

**Use only an authorized sandbox repository or public clone.** Never place heavy load on production repositories.

### Tasks

1. Normally clone `main` into `clone-full`.
2. Clone the same branch with `--depth 1 --single-branch` into `clone-shallow`.
3. Time both commands under identical conditions.
4. Compare `git count-objects -vH`, `git rev-list --count --all`, and working-tree sizes.
5. Run `git log --oneline -100` in both clones.
6. Run `git fetch --deepen=50 origin main` on the shallow clone.
7. Check `git rev-parse --is-shallow-repository`.
8. Document how bytes/time/history changed.
9. Explain when full clones remain mandatory.
10. Do not push/force-push from test clones.

### Results Table

| Metric | Full Clone | Shallow Depth 1 |
| --- | --- | --- |
| Clone duration | Record measurement | Record measurement |
| Git objects | Record measurement | Record measurement |
| Browsable commits | Record measurement | Record measurement |
| Working tree size | Record measurement | Record measurement |
| `git log -100` | Complete if enough history | Potentially truncated |
| `is-shallow-repository` | false | true |

**Passing criteria:** Explain that shallow clones primarily trim downloaded history without omitting current files needed at checkout.

## 11. Lab Exercise B — Optimizing Pipelines Clones per Step

### Test Configuration

~~~yaml
clone:
  depth: 2
  lfs: false

pipelines:
  default:
    - step:
        name: Source validation
        script:
          - test -f README.md
          - echo "Run unit tests here"

    - step:
        name: Release metadata
        clone:
          depth: full
        script:
          - git fetch --tags
          - git describe --tags --always
          - git log --oneline -20

    - step:
        name: Notification
        clone:
          enabled: false
        script:
          - echo "Notify using an approved integration"
~~~

### Tasks

1. Explain which step(s) inherit `depth: 2`.
2. Why does the release metadata step use `depth: full`?
3. Why does the notification step disable cloning?
4. If integration tests need LFS, where should it be configured?
5. If the release step lacks tags, what action should be added?
6. Why avoid enabling `clone.lfs: true` globally out of habit?
7. Inspect Pipelines build setup logs to measure clone time.
8. Record before/after timings without comparing runs across differing conditions.

### Passing Criteria

- Do not disable cloning in steps needing source.
- Do not full-clone every step just because one step needs tags.
- Do not skip LFS files required by integration tests.
- Understand dependency caches do not shrink Git clone bytes.

## 12. Lab Exercise C — Planning for a Distributed Team

### Scenario

~~~text
Bitbucket deployment: Data Center
Primary: Singapore
Remote engineering teams: Europe, North America
Repository: monorepo ~1.8 GB
LFS assets: ~8 GB
CI builds: concentrated across all three regions
Clone time from remote site: 18 minutes
Clone time on LAN near primary: 2 minutes
~~~

### Tasks

1. Analyze whether slow clones stem from RTT, repository size, LFS, or CI concurrency.
2. Recommend whether to pilot Smart Mirroring at remote sites and note license/HTTPS requirements.
3. Diagram the primary/mirror topology.
4. Show how mirrors are read-only and auth/permissions delegate to primary.
5. Specify how pushes route upstream.
6. Propose mirror sync, capacity, and failover monitoring.
7. Offload CI traffic to mirrors/farms where suitable.
8. Recommend Git LFS, history cleanup, and clone depths for Pipelines steps.
9. If the real product were new Bitbucket Cloud, why not install Cloud Smart Mirroring?
10. Write a fallback clone runbook when mirrors are unavailable.

### Passing Criteria

- Do not confuse Data Center Smart Mirroring with legacy Cloud features.
- Do not treat mirrors as independent storage accepting direct pushes.
- Include fallback paths and monitoring.
- Include repo/CI optimization plans instead of adding infrastructure alone.

## 13. Self-Check Questions

1. What components does `git clone` create in a local repository?
2. What are the five main stages of cloning?
3. How does `clone` differ from `fetch` and `pull`?
4. What does a shallow clone reduce, and what does it not reduce?
5. What are `--single-branch` and `--no-tags` used for?
6. How do you fetch more history into a shallow clone?
7. When should full history be used?
8. Why can shallow clones miss merge bases or release tags?
9. What is the default Pipelines clone depth?
10. Which properties control Pipelines clone behavior?
11. When should `clone.enabled: false` be used?
12. What issues can global `clone.lfs: true` cause?
13. Do caches and artifacts replace Git clones?
14. Why can unqualified `git pull` cause surprises in a pipeline?
15. What does Git LFS store in Git vs. where are actual files kept?
16. Does deleting a large file at HEAD immediately shrink repository history?
17. What are Atlassian's recommended repository size and Cloud hard limit?
18. Why can tag/ref counts impact clones?
19. How do Git worktrees help when working across multiple branches?
20. Does sparse checkout reduce transferred bytes in all cases?
21. How does Data Center Smart Mirroring assist distributed teams?
22. Does a mirror accept pushes like an independent remote?
23. Does Cloud Smart Mirroring still accept new installations?
24. Why separate authentication delays from pack transfer delays?
25. When rewriting history, why notify everyone and require fresh clones?
26. If an old build cannot find a commit due to force-push, can a full clone recover it automatically?

### Key Answer Hints

- **Q4:** Reduces downloaded Git history; does not omit current files needed at checkout.
- **Q7:** Release notes, tags, merge bases, blame/bisect, full history.
- **Q9:** 50 commits.
- **Q11:** Steps not needing the source repository.
- **Q13:** No; caches cut dependency downloads, artifacts pass outputs between steps.
- **Q15:** Git holds pointers; binaries reside in LFS storage.
- **Q17:** Recommended under 2 GB, hard limit 4 GB per current Bitbucket Cloud docs.
- **Q20:** No; sparse checkout mainly trims the working tree, not partial clone by default.
- **Q21:** Mirrors near remote sites serve clones/fetches, offload CI, and sync with primary.
- **Q22:** Mirrors are read-only; pushes route/proxy upstream per configuration.
- **Q23:** No; new installations stopped 21/04/2021, existing setups are unsupported.
- **Q26:** No; if commits are unreachable remotely, refs/commits must be restored from trusted backups.

## 14. Pre-Change Checklist for Clone Strategy

- [ ] Measured clone baseline on the same machine/site/network.
- [ ] Separated auth, refs, pack transfer, checkout, and LFS timings.
- [ ] Developers clone once and fetch rather than repeatedly re-cloning.
- [ ] Shallow clones used only for workflows not needing deep history.
- [ ] Plan to deepen/unshallow when tags, merge bases, or release history are needed.
- [ ] `--no-tags` avoided for release-tag-dependent tasks.
- [ ] Sparse checkout not confused with partial clone/network savings.
- [ ] Worktrees used for concurrent branches instead of multiple independent clones.
- [ ] Pipelines depth tuned per step.
- [ ] Full history enabled only in steps genuinely needing it.
- [ ] Clone disabled only for steps needing no source.
- [ ] LFS downloaded only in steps needing binary assets.
- [ ] Dependency caches and build artifacts designed separately from Git clones.
- [ ] Implicit `git pull` not used to alter the commit a pipeline is building.
- [ ] Repo avoids storing build artifacts, dependencies, or unsuitable media.
- [ ] Large files governed by LFS/artifact registries and push-size controls.
- [ ] History rewrites backed by backups, freeze, approvals, communications, and fresh-clone plans.
- [ ] Tags/refs inventoried without deleting active release tags.
- [ ] Legacy Cloud Smart Mirroring support status accurately identified.
- [ ] Data Center Smart Mirroring has owner, HTTPS, monitoring, sync, and fallback.
- [ ] Target clone times defined and CI build setup tracked post-change.

## Official Atlassian References

- [Bitbucket Cloud — Clone a repository](https://support.atlassian.com/bitbucket-cloud/docs/clone-a-repository/): cloning over SSH/HTTPS and SourceTree.
- [Bitbucket Cloud — Git clone behavior](https://support.atlassian.com/bitbucket-cloud/docs/git-clone-behavior/): Pipelines depth, enabled, lfs, global/step-level behavior, and default depth 50.
- [Atlassian Git tutorial — Git clone](https://www.atlassian.com/git/tutorials/setting-up-a-repository/git-clone): shallow clones, branches, tags, and Git clone options.
- [Atlassian Git tutorial — Handle big repositories](https://www.atlassian.com/git/tutorials/big-repositories): shallow clones and large repository history.
- [Bitbucket Cloud — Reduce repository size](https://support.atlassian.com/bitbucket-cloud/docs/reduce-repository-size/): under 2 GB recommendation, 4 GB limit, large commits, Git LFS, and artifact storage.
- [Bitbucket Cloud — Maintain a Git repository](https://support.atlassian.com/bitbucket-cloud/docs/maintain-a-git-repository/): backups and safe history rewrites.
- [Bitbucket Cloud — Use Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/): pointer files, storage, and LFS workflows.
- [Bitbucket Cloud — Manage large files with Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/manage-large-files-with-git-large-file-storage-lfs): clone/fetch performance and storage.
- [Atlassian KB — Pipeline shallow update not allowed](https://support.atlassian.com/bitbucket-cloud/kb/pushing-to-a-remote-git-repository-from-a-bitbucket-pipeline-build-fails-with-error-shallow-update-not-allowed/): full clone when pushing to remotes rejecting shallow updates.
- [Atlassian KB — Commit not found in Pipelines shallow clone](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-bitbucket-cloud-pipelines-build-with-the-error-message-the-commit-could-not-be-found-in-the-cloned-repository-this-can-be-caused-by-using-force-push-or-not-having-a-deep-enough-clone/): force-pushes, old builds, and depth 50.
- [Atlassian KB — Bitbucket Cloud clone/pull slowness](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-general-ui-cloning-or-pulling-slowness/): tags/empty refs and diagnosing slow clones.
- [Bitbucket Cloud — Use Smart Mirroring](https://support.atlassian.com/bitbucket-cloud/docs/use-smart-mirroring-for-bitbucket-cloud/): Cloud Smart Mirroring deprecated for new installations from 21/04/2021.
- [Bitbucket Cloud — Work with Smart Mirroring](https://support.atlassian.com/bitbucket-cloud/docs/work-with-bitbucket-smart-mirroring/): cloning/fetching from legacy mirrors and pushing to primary.
- [Bitbucket Data Center — Smart Mirroring](https://confluence.atlassian.com/bitbucketserver/smart-mirroring-776640046.html): mirrors, mirror farms, local-site clones/fetches, and CI load.
- [Bitbucket Data Center — Set up a mirror](https://confluence.atlassian.com/bitbucketserver/set-up-a-mirror-776640052.html): licensing, HTTPS, mirror setup.
- [Atlassian KB — Git clone taking a long time in Data Center](https://support.atlassian.com/bitbucket-data-center/kb/git-clone-is-taking-a-long-time-to-complete/): auth/LDAP referrals causing delays.
- [Atlassian KB — Git clone/pull becoming slower in Data Center](https://support.atlassian.com/bitbucket-data-center/kb/git-clone-or-pull-becoming-slower-for-repositories/): SCM cache and `BITBUCKET_HOME` disk space.

> **Takeaway:** Effective clone optimization starts by **pinpointing the actual bottleneck**. Developers should reuse local clones, leverage worktrees, and limit history only when appropriate. CI should configure **depth/LFS/clone enabled per step**. Repositories must avoid unsuitable binaries and artifacts; use Git LFS or artifact storage where needed. For distributed teams, **Smart Mirroring applies to Bitbucket Data Center**, whereas Cloud Smart Mirroring is a legacy feature closed to new installations since 2021. Never trade history, reproducibility, or access controls merely to shave minutes off clones.
