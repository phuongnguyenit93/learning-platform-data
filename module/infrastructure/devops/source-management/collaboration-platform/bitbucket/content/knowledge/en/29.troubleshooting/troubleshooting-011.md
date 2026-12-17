# Diagnosing Slow Clones, Storage Limit Exceeded, or Missing LFS Objects

> **Module:** COLLABORATION_BITBUCKET — learn to organize collaborative development on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, and code reviews. Learners apply merge checks, Bitbucket Pipelines, webhooks, runners, and security controls to manage code changes and team releases.  
> **Chapter:** Troubleshooting.  
> **Scope:** Diagnosing slow clones/fetches, Git repositories exceeding limits, and Git LFS upload/download failures on Bitbucket Cloud; sections specific to Bitbucket Data Center are clearly marked. Repository names, branches, hashes, paths, and logs in this lesson are fictitious data.  
> **Reference date:** December 15, 2026. Plan limits, UI, and behaviors may change; check actual workspace usage/settings and Atlassian documentation for the exact version before making changes.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish Git repository storage, Git LFS storage, Pipelines artifacts, and package storage.
2. Gather evidence to identify whether slow clones stem from client/network, repository size, refs/tags, LFS, or Bitbucket infrastructure.
3. Measure the Git object database using **`git count-objects -vH`**, analyze large objects, and identify history containing binaries.
4. Understand Bitbucket Cloud repository limits, recommended storage thresholds, and push file-size controls.
5. Reduce repository size by removing generated artifacts, migrating binaries to LFS, or performing controlled history rewrites.
6. Explain why deleting files from the working tree or adding `.gitignore` does not shrink already-pushed Git history.
7. Inspect Git LFS clients, `.gitattributes`, pointer files, object IDs, and LFS storage quotas.
8. Diagnose `404 Object does not exist on the server` errors when fetching LFS objects.
9. Recover missing LFS objects when original files remain available, and identify limitations when originals are lost.
10. Handle LFS upload timeouts, HTTPS/SSH selection, and activity timeout adjustments.
11. Optimize cloning in Bitbucket Pipelines via clone depth and selective LFS downloads.
12. Distinguish Bitbucket Data Center cache/storage issues from Cloud cloning issues.
13. Execute an end-to-end diagnostic runbook from symptoms to remediation and post-fix verification.
14. Design preventive controls so repositories do not grow abnormally.

## 1. Classify the Incident Before Acting

The three symptoms in this topic often co-occur yet have distinct root causes and fixes:

- **Slow clone/fetch:** too much Git data must transfer, excessive tags/refs, heavy LFS downloads, network issues, or cache issues.
- **Storage limit exceeded:** the Git repository hits repository storage limits, or the workspace exhausts its Git LFS quota.
- **Missing LFS object:** Git holds a pointer file, yet the corresponding binary does not exist or cannot be downloaded from LFS storage.

Do not lump Git repositories and LFS into a single number. Git LFS keeps pointers in the Git object database, while actual binaries reside in LFS object storage. Git storage and LFS quotas are managed separately.

### 1.1. Four Storage Types to Distinguish

| Data type | Contents | Impact when growing |
| --- | --- | --- |
| Git repository | Commits, trees, blobs, tags, refs, and packfiles | Heavy clones/fetches, increased Git repository size, may hit repo limits |
| Git LFS storage | Binaries referenced by LFS pointers, e.g., models, videos, archives | Slow LFS downloads/uploads, exhausted LFS quota, missing object errors |
| Pipelines artifacts/cache | Build outputs, test reports, dependency caches | Increased artifact/cache storage and pipeline durations |
| Packages/container registry | Docker images, npm/Maven/PyPI/NuGet packages | Increased package storage, slower image/package pulls/pushes |

A repository can be tiny in its Git object database while consuming heavy LFS storage. Conversely, a repository can be huge without using LFS because binaries were committed directly into history.

### 1.2. Triage Decision Tree

```mermaid
flowchart TD
    A["Slow clone/fetch, push rejected, or missing LFS file"] --> B{"Which operation fails?"}
    B -- "Slow clone/fetch" --> C["Measure duration, bytes, protocol, and affected user/repo scope"]
    B -- "Push over storage limit" --> D{"Git repo or LFS quota?"}
    B -- "Missing LFS file" --> E["Inspect pointer, Git LFS client, and object ID"]
    C --> F{"Many tags/objects or clone downloading large LFS?"}
    F -- "Yes" --> G["Count tags, measure Git objects, optimize clone depth/LFS"]
    F -- "No" --> H["Check network, cache, disk, and node"]
    D -- "Git repo" --> I["Check repo thresholds and history containing large files"]
    D -- "LFS" --> J["Check Workspace settings > Git LFS"]
    E --> K{"LFS server returns 404?"}
    K -- "Yes" --> L["Check if object was uploaded; restore from original file if available"]
    K -- "No" --> M["Check filters, .gitattributes, auth, and network"]
    I --> N["Choose LFS, history rewrite, or storing artifacts outside Git"]
    J --> O["Free/purchase quota or adjust LFS usage"]
```

## 2. Gathering Evidence Before Making Changes

A slow clone on a single machine may be a client or network fault. If every developer and CI fails on one repository, inspect repository data and Bitbucket service health. If multiple repositories on the same Data Center node slow down together, inspect that node, cache, disk, and storage.

### 2.1. Evidence to Collect

| Evidence | Example | Why needed |
| --- | --- | --- |
| Platform | Bitbucket Cloud or Data Center | Limits and inspection points differ |
| Repository | Workspace/project/repository slug | Define scope |
| Operation | Clone, fetch, pull, LFS checkout, LFS push | Separate Git transfer from LFS transfer |
| Protocol | HTTPS or SSH | Compare TLS/proxy vs. SSH routing |
| Git client | `git --version` | Identify client version |
| Git LFS client | `git lfs version` | Identify filter/client |
| Timestamps | Start, end, timezone | Correlate with incident/service logs |
| Data transferred | Pack size, LFS file count/bytes | Identify large payloads |
| Outcome | Exit code, HTTP status, LFS 404/EOF | Identify concrete error |
| Impact scope | One user, one network segment, whole workspace | Separate client vs. service |
| Git repository size | `git count-objects -vH` or UI | Detect oversized object database |
| LFS usage | Workspace Git LFS meter | Detect quota exhaustion |
| Tags/refs | Count of tags and refs | Detect abnormal metadata bloat |

### 2.2. Controlled Reproduction

Perform on a test machine or during low load:

```bash
# Record client versions
git --version
git lfs version

# Measure a normal clone
time git clone --progress <repository-url> repo-test

# In the clone, inspect object storage
cd repo-test
git count-objects -vH

# Inspect LFS-tracked files across refs
git lfs ls-files --all
```

If HTTP debugging is required, enable Git tracing for one controlled run. Before sharing traces, inspect and scrub sensitive details such as URLs containing credentials, Authorization headers, tokens, or private paths. Never leave verbose tracing enabled long-term in sensitive environments.

### 2.3. Locating Bottlenecks by Scope

- Only one user is slow: check DNS, VPN, proxy, Wi-Fi, Git version, local disk, and credentials.
- One network is slow while another works: check firewall, proxy inspection, TLS termination, and routing.
- Only one repository is slow: check Git size, tags/refs, binary history, and LFS usage.
- Multiple Cloud repositories fail concurrently: check Atlassian Status and incident timestamps.
- Multiple repositories on one Data Center node slow down together: check disk/cache/network on that node.
- Git clone finishes quickly yet LFS file checkout drags: investigate LFS endpoints, LFS object sizes, quotas, and network path to media storage.

## 3. Diagnosing Slow Clones/Fetches on Bitbucket Cloud

### 3.1. Large Repositories and History Containing Binaries

Git transfers objects needed to populate the local repository. If history once held large binaries, deleting binaries from the working tree in newer commits does not remove old objects. Fresh clones still receive objects reachable from branches/tags.

Check:

- Repository size in Repository settings/Repository details.
- `git count-objects -vH` on a clone or mirror containing all refs.
- Large files across full history, not just HEAD.
- Number of branches, tags, and refs.
- LFS tracking and total LFS binary volume checked out.
- Build artifacts, archives, or generated files committed by mistake.

Atlassian recommends keeping repositories under **2.0 GB** for fast cloning/downloading. Bitbucket Cloud repositories have a **4.0 GB** limit. Upon hitting the limit, normal pushes are blocked until size is reduced through proper remediation. This is the Git repository limit; LFS quota is metered separately. [Reduce repository size documentation](https://support.atlassian.com/bitbucket-cloud/docs/reduce-repository-size/).

### 3.2. Excessive Tags and Refs

A distinct cause of clone/UI slowness on Bitbucket Cloud is an excessive count of tags and empty directories in the `Refs` folder.

Atlassian documents a reference threshold of roughly **3,000 tags** or over **3,000 empty refs directories** slowing repository page loads and causing timeouts. This is a Cloud-specific KB diagnostic, not a universal Git threshold across all hosts.

On a local clone, count tags:

```bash
git tag | wc -l
```

If tag counts are huge:

1. Classify tags into releases, CI-generated tags, temporary tags, and obsolete tags.
2. Confirm with release owners which tags may be archived/deleted.
3. Back up tag refs before altering anything.
4. Delete obsolete tags per change plan and notify users.
5. Re-measure clone/UI performance afterward.

Never delete tags merely because the count is high. Tags can serve as release evidence, feed deployments, or be referenced by external tools. On Cloud, users lack direct access to the server's internal `refs` directory; if investigating empty refs directories, follow the Atlassian Support KB or open a support ticket for guidance. [KB on slow UI/cloning/pulling due to tags and refs](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-general-ui-cloning-or-pulling-slowness/).

### 3.3. Checking Protocol and Network

If the repository is not oversized:

- Compare HTTPS and SSH from the same network and machine.
- Compare over VPN vs. off VPN if policy permits.
- Check DNS resolution and proxies.
- Confirm firewalls do not reset connections or throttle long-lived transfers.
- Ensure the Git client is current and credential helpers are not looping authentication.
- Check whether cloning stalls at enumerating/counting/compressing/receiving objects or at LFS smudge.

If Git object transfer finishes quickly yet checkout stalls, inspect Git LFS filters and LFS downloads. If most time is spent receiving objects, inspect repository history/pack size and network bandwidth.

## 4. Diagnosing Slow Clones/Pulls on Bitbucket Data Center

This section applies to self-managed Bitbucket Data Center. Do not treat Data Center cache thresholds as Bitbucket Cloud settings.

### 4.1. SCM Cache Disabled Due to Low Disk Space

Atlassian has a KB noting SCM caching can temporarily disable itself when free space on `BITBUCKET_HOME` drops below the default **5 GB** threshold. Without caching, clones/pulls slow down; application logs may display a message similar to:

```text
caching has been temporarily disabled because there is not enough space left
on /<bitbucket-home>/caches/scm/<repository-id>
```

How to investigate:

1. Identify which app node served the request.
2. Check free disk space on the filesystem hosting `BITBUCKET_HOME`.
3. Inspect the SCM cache directory on that node.
4. Search for matching warnings in `atlassian-bitbucket.log`.
5. Compare free disk space and cache behavior across other nodes.
6. Identify old logs/tmp/caches or stale data safe to clean per runbook.

In Data Center, SCM caches live on **each node's local filesystem**, not in shared home. Always inspect the node that actually handled the request. The preferred fix is freeing or adding disk capacity and investigating disk growth. Lowering `plugin.bitbucket-scm-cache.minimum.free.space` risks exhausting the filesystem and should only be considered with full risk awareness, following change procedures and Atlassian guidance. [KB on slow clones/pulls due to low SCM cache disk space](https://support.atlassian.com/bitbucket-data-center/kb/git-clone-or-pull-becoming-slower-for-repositories/).

### 4.2. Checking Other Infrastructure Layers

| Layer | Metrics/symptoms | Investigation path |
| --- | --- | --- |
| App node | CPU, heap, GC, thread pools | Detect node saturation or request queuing |
| SCM cache | Cache disabled, cache misses, free disk | Inspect local cache directory |
| Repository storage | Disk latency, IOPS, NFS errors | Collaborate with storage owner |
| Load balancer/proxy | Timeouts, connection resets, 502/504 | Check request durations and upstream health |
| Git process | CPU/RSS, pack generation time | Check repository object count and concurrent clones |
| Mesh (if used) | Mesh RPC latency, node health | Correlate Mesh access/application logs and storage |
| Network | Throughput, retransmits, packet loss | Compare client-to-LB and node-to-storage |

Use access logs to trace request ID, node, protocol, and response time; correlate application logs and Mesh logs if Git operations execute through Mesh. Do not conclude a repository is corrupted from a single slow clone.

## 5. Measuring Git Repository Size and Finding Large Objects

### 5.1. Using `git count-objects`

On a local clone or mirror:

```bash
git count-objects -vH
```

Common fields:

| Field | Meaning |
| --- | --- |
| `count` | Number of loose objects |
| `size` | Size of loose objects |
| `in-pack` | Number of objects inside packfiles |
| `packs` | Number of packfiles |
| `size-pack` | Total size of packfiles |
| `prune-packable` | Objects eligible for repacking |
| `garbage` / `size-garbage` | Invalid objects or garbage detected by Git |

`git count-objects` measures the current clone's Git object database; it excludes server-side Git LFS storage, Pipelines artifacts, packages, or full server-side metadata. A local clone may be smaller than server storage because the server retains objects supporting pull requests or awaiting garbage collection.

### 5.2. Analyzing Large Files in History

If `git-filter-repo` is installed, generate an analysis report:

```bash
git filter-repo --analyze
```

The tool writes reports under `.git/filter-repo/analysis/` identifying paths/extensions consuming the most space across history. Use `--analyze` solely for investigation; never run history rewrites on production repositories without backups and approval.

For bare/mirror clones, check packfiles and object counts. In Data Center, repository IDs are internal IDs, not repository slugs. Only platform administrators should measure server filesystems directly per supported runbooks.

### 5.3. Measuring Local Size on Windows

PowerShell can measure the local Git metadata folder size:

```powershell
Get-ChildItem -LiteralPath .git -Recurse -File |
  Measure-Object -Property Length -Sum
```

The output totals bytes inside the local `.git` directory. It excludes workspace-wide LFS object stores or server-only metadata. In bare clones, Git metadata sits directly in the repository directory with no `.git` subdirectory.

### 5.4. Counting Tags and LFS-Tracked Paths

```bash
# Number of tags
git tag | wc -l

# List all LFS-tracked paths reachable from refs
git lfs ls-files --all

# Inspect the Git attributes applied to one path
git check-attr filter -- path/to/model.bin
```

If `.gitattributes` does not apply the `lfs` filter to a tracked file, that file may be stored directly inside Git history.

## 6. Handling Bitbucket Cloud Repositories Exceeding Limits

### 6.1. Distinguishing Git Repository Limits

Per current Atlassian documentation at the time of writing:

- **Under 2.0 GB:** recommended size for fast clones/downloads.
- **From 2.0 GB:** Repository details may warn that half the 4 GB threshold is crossed.
- **4.0 GB:** Cloud repository limit; beyond this limit, pushing new commits is rejected until size is reduced.
- **Free plan:** workspace total repository storage limit is 1 GB.
- **Standard/Premium:** workspace total repository storage limits differ from per-repository limits; verify current plan/billing.
- **Git LFS:** uses a separate LFS quota, not counted against the Git repository limit.

Besides total repository limits, Bitbucket Cloud has **Block pushes with files over 100 MB** under Repository settings → Advanced. Enabled by default, this blocks single files exceeding the threshold; it differs from the 4 GB total repository hard limit and workspace Git LFS quota. If large files must be versioned, configure Git LFS and commit `.gitattributes` before adding them. Never disable the guard merely to push huge binaries into Git history.

When receiving:

```text
Repository is over the size limit (4 GB) and will not accept further additions.
pre-receive hook declined
```

confirm this is the Git repository size limit before deleting or moving LFS objects. Purchasing extra LFS quota will not resolve a Git repository over 4 GB.

### 6.2. Identifying Causes of Size Growth

Common sources of bloat:

- `.zip`, `.jar`, `.war`, `.exe`, `.mp4`, `.psd`, models, or database dumps committed repeatedly.
- Build outputs and dependency caches.
- Large binaries deleted in HEAD yet still retained in history.
- Old branches/tags retaining large objects.
- Files migrated to LFS whose old blobs remain in Git history.
- Repositories with extensive forks/branches holding divergent histories.

Deleting a file from the working tree or adding it to `.gitignore` only prevents future commits from tracking it; it does not remove blobs already committed earlier.

### 6.3. Recovering When the Latest Commit Added a Large File

If the latest commit added a large file not yet merged elsewhere or needed on remote:

1. Halt pushes to the affected branch.
2. Notify contributors and the repository owner.
3. Create a backup branch preserving the current commit.
4. Identify the last good commit before the large file was added.
5. Reset the branch back to that good commit per plan.
6. Remove the large file from staging/history or track it via LFS.
7. Re-push per change plan.
8. Verify Git repository size and cloning.

Illustrative example for a single recent commit not yet widely shared:

```bash
# Keep a reference to the current local state
git branch backup/before-large-file-cleanup

# Inspect recent history before selecting the safe target
git log --oneline --decorate -10

# Move the branch back while retaining local changes for review
git reset --soft <last-good-commit>

# Inspect staged and unstaged files
git status
```

Never run `git reset --hard` blindly; it can destroy unbacked-up work. Never force push if others already based work on the commit or if the branch merged elsewhere.

### 6.4. Stripping Binaries from Full History

If large files span many commits:

1. Identify exact paths/patterns and every branch/tag referencing the objects.
2. Select a rewrite tool like `git filter-repo` or BFG per runbook.
3. Create an offline mirror backup and verify restore.
4. Announce that commit history will change.
5. Freeze writes during a maintenance window.
6. Rewrite all target refs; inspect tags and branches.
7. Force push per approved procedure.
8. Allow Bitbucket server-side garbage collection to complete.
9. Instruct every contributor to create a fresh clone; stale clones can re-push purged objects if reused.
10. Verify repository size, history, and CI post-rewrite.

History rewrites alter commit IDs and can impact open PRs, signed tags, release references, and downstream repositories. If repository size still fails to shrink after rewriting and GC, contact Atlassian Support to inspect server-side objects/GC. [Atlassian guide to reducing repository size](https://support.atlassian.com/bitbucket-cloud/docs/reduce-repository-size/).

### 6.5. Choosing the Right Storage for Large Files

| Data type | Appropriate storage |
| --- | --- |
| Source code and reviewable configs | Git repository |
| Large binaries requiring per-commit versioning | Git LFS |
| Build outputs, release bundles | Artifact repository or Packages |
| Docker images | Container registry |
| Large datasets/video/media rarely needing Git diffs | Object storage or media storage |
| Dependency caches | CI cache or package manager cache |
| Temporary test files | Do not commit to repository |

## 7. Git LFS: Checking Client, Pointers, and Quota

### 7.1. How Git LFS Works

When a file is tracked with Git LFS:

- The Git repository stores a small pointer file.
- The pointer records the LFS version, SHA-256 object ID, and actual file size.
- The binary is stored in LFS object storage.
- On clone/checkout, the Git LFS filter downloads the binary matching the pointer and replaces the pointer with real contents in the working tree.

Example pointer file:

```text
version https://git-lfs.github.com/spec/v1
oid sha256:ee62792aacdfe08a6f5437abcdef1234567890
size 104857600
```

If users open a file and see pointer text like above instead of the binary, inspect LFS filters/downloads. A pointer file does not contain enough information to reconstruct the binary.

### 7.2. Checking Git LFS Client and Tracking

```bash
# Confirm Git LFS is installed
git lfs version

# Install filters for the current user
git lfs install

# List LFS-tracked paths in the repository
git lfs ls-files --all

# Confirm a path is assigned to the LFS filter
git check-attr filter -- path/to/model.bin

# Inspect the configured LFS endpoint
git lfs env
```

Every developer and CI runner needs the Git LFS client when workflows require downloading LFS contents. `.gitattributes` must contain accurate patterns and be committed/pushed to the repository. Example:

```gitattributes
*.psd filter=lfs diff=lfs merge=lfs -text
*.model filter=lfs diff=lfs merge=lfs -text
datasets/** filter=lfs diff=lfs merge=lfs -text
```

If `.gitattributes` is uncommitted or patterns fail to match files, Git may commit binaries directly into the Git object database.

### 7.3. Checking Local LFS Objects

```bash
# Check local LFS object consistency
git lfs fsck

# Fetch LFS objects for the current refs/branch
git lfs fetch origin

# Pull and checkout LFS content for the current working tree
git lfs pull
```

`git lfs fetch` downloads objects to the local LFS cache; `git lfs pull` fetches and checks out LFS contents into the working tree. To verify all LFS objects reachable across refs, run `git lfs fetch --all origin` inside a clone/mirror with full refs.

### 7.4. Checking LFS Storage Quota on Cloud

LFS storage quota is a workspace/account plan quota, distinct from the 4 GB Git repository limit. Atlassian currently publishes these reference tiers:

| Plan | Allocated LFS storage |
| --- | ---: |
| Free (up to 5 users) | 1 GB |
| Academic | 5 GB |
| Standard (5+ users) | 5 GB |
| Premium (5+ users) | 10 GB |

Plan/billing tiers may change. Workspace admins inspect usage at **Workspace settings → Git LFS** or the billing meter. When a workspace exhausts its quota, Bitbucket blocks LFS pushes that would exceed storage limits. Purchase additional storage or clean up LFS data per policy; never delete a Git pointer file expecting it to automatically free the remote LFS object. [Storage policy for Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/storage-policy-for-git-lfs-with-bitbucket/).

## 8. Diagnosing Missing LFS Files or Pointer-Only Checkouts

### 8.1. Recognizing Error 404

Common error:

```text
Git LFS: (0 of 1 files, 1 skipped) 0 B / 1024 B,
1024 B skipped [404] Object does not exist on the server
```

Meaning: the Git pointer holds an object ID, yet remote LFS storage cannot return the corresponding object.

Common causes:

- The original file never finished uploading successfully.
- Wrong LFS endpoint/configuration was active during upload.
- The LFS server was temporarily unavailable.
- The repository was imported/migrated without transferring LFS objects.
- A contributor pushed Git refs while the LFS object upload aborted mid-way.
- Client uses remotes/credentials pointing to the wrong workspace or endpoint.

### 8.2. Identifying Missing Objects

1. Record the SHA-256 object ID and file path from the pointer.
2. Identify branches/tags/commits referencing that object.
3. Run `git lfs ls-files --all` to enumerate LFS paths.
4. Run `git lfs env` to confirm the endpoint.
5. Check local LFS caches and backup/source workspaces.
6. Ask the contributor or artifact owner whether the original file still exists.
7. If 404 hits multiple files/workspaces simultaneously, check Atlassian Status and retry after service recovery.

Never manually edit the object ID or size in a pointer file. Altering a pointer does not recreate a missing binary.

### 8.3. Recovering When the Original File Remains Available

If the original file survives, place it back into the working tree, verify `.gitattributes` applies the LFS filter, and re-upload the object.

Example for `data.bin` on branch `main`:

```bash
# Restore the original binary to the expected path
cp <original-location>/data.bin data.bin

# Confirm Git LFS tracking applies to this path
git check-attr filter -- data.bin

# Stage the file so the LFS clean filter creates the pointer
git add data.bin

# Upload LFS objects referenced by the branch
git lfs push origin main --all

# Check out the file again and verify the binary content
git checkout -- data.bin
```

Execute inside a clone on the proper branch/ref following repository runbooks. Verify file size/hash after checkout. If the original file no longer exists locally, in backups, artifact stores, or source platforms, the pointer supplies only the hash and size; original bytes cannot be reconstructed from a pointer.

### 8.4. When Data Center Clones Receive Only Pointer Content

For Bitbucket Data Center, Atlassian documents cases where HTTP/S clones receive only LFS pointers because Git LFS filters did not run.

Check:

- Is the Git LFS client installed?
- Did `git lfs install` configure filters in the user's `.gitconfig`?
- Does `.gitattributes` match the file pattern?
- Was `.gitattributes` committed to the repository?

Example filter config installed by the Git LFS client:

```ini
[filter "lfs"]
    clean = git-lfs clean %f
    smudge = git-lfs smudge %f
    required = true
```

Prefer running `git lfs install` for standard configuration. Do not hand-edit filters without understanding global Git configs. If LFS is not yet enabled on the repository in Data Center, repository admins must enable LFS per version instructions. [Data Center KB on clones missing LFS content](https://support.atlassian.com/bitbucket-data-center/kb/cloned-repository-doesnt-contain-lfs-object-content/).

### 8.5. Do Not Confuse `skip-download-errors` with Data Recovery

Git LFS can be configured not to fail smudge on download errors:

```bash
git config lfs.skipdownloaderrors true
```

or by setting:

```bash
GIT_LFS_SKIP_DOWNLOAD_ERRORS=1
```

This lets checkouts proceed during transient LFS server outages, yet the working tree may hold pointer text instead of real binaries while Git exits cleanly. **This is not a fix for missing objects.** Never use this for releases/builds requiring real binaries without verifying hashes and actual files.

## 9. Diagnosing LFS Upload Timeouts or Push Failures

### 9.1. LFS Upload Timeouts on Cloud

A huge LFS file can time out even while Git ref pushes proceed. Look for `EOF`, `i/o timeout`, or uploads stalling at a fixed byte count.

Atlassian recommends trying a higher LFS activity timeout:

```bash
git config lfs.activitytimeout 60
```

This is a 60-second example; tune timeout based on file size, bandwidth, and network latency. Do not raise timeouts indefinitely to mask underlying network or proxy issues.

### 9.2. Pushing Many LFS Files Over SSH

If uploading a very large file or many LFS files over SSH times out:

1. Try using an HTTPS remote for the LFS upload.
2. Confirm credentials/tokens carry repository write access.
3. Adjust `lfs.activitytimeout` per guidance.
4. Batch uploads into reasonable chunks if workflow allows.
5. Monitor LFS upload progress and quota.
6. Confirm objects exist via a test clone/pull.

Atlassian commonly recommends HTTPS when pushing very large or numerous LFS files, as SSH transfers may time out in those conditions. [Troubleshoot Git LFS in Bitbucket](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-git-lfs-in-bitbucket/).

### 9.3. LFS Push Rejected Due to Quota Exhaustion

- Check Workspace settings → Git LFS.
- Measure LFS usage across the entire workspace, not only the pushed repository.
- Check workspace plan and add-on storage.
- Identify obsolete LFS files no longer needed.
- Before deleting LFS objects, verify no remaining branches/tags/commits depend on them.
- Back up the Git repository and needed LFS objects before deleting.
- Only repository/workspace admins should run cleanup per policy.

Removing an LFS pointer from a new commit does not automatically delete the old LFS object from storage. Use Atlassian-supported LFS object deletion tools/procedures, understanding that older commits referencing deleted objects will no longer check out cleanly afterward.

### 9.4. LFS Push Failures on Data Center

If Data Center returns:

```text
Git LFS is disabled
error: failed to push some refs
```

verify whether LFS is enabled on the repository. Atlassian also notes Nginx reverse proxies can impact large LFS uploads; directives to review include `client_max_body_size` and `proxy_request_buffering`. Proxy edits must be performed by administrators/network owners per version and architecture; never apply sample settings without checking current upload limits. [Data Center KB on LFS push failures](https://support.atlassian.com/bitbucket-data-center/kb/git-lfs-fails-with-error-failed-to-push-some-refs-to/).

## 10. Optimizing Clones in Bitbucket Pipelines

Bitbucket Pipelines clones the repository at the start of each step. When a pipeline only needs recent source code, full history inflates build times and network transfer.

### 10.1. Clone Depth

Current Bitbucket Cloud documentation states the default Pipelines clone depth is **50 commits**. Smaller depths or `full` can be configured when deep history is required.

Example needing only the two most recent commits:

```yaml
clone:
  depth: 2

pipelines:
  default:
    - step:
        name: Test current changes
        script:
          - npm ci
          - npm test
```

Use shallow clones when builds/tests do not need old tags, deep merge bases, or full-history changelogs. Versioning tools, release automation, and `git describe` may require full history/tags; test before reducing depth.

### 10.2. Fetch LFS Only in Steps That Need It

In Pipelines, LFS cloning defaults to **false**. Enabling `clone: lfs: true` globally at the pipeline level forces every step to download all LFS files, increasing build duration.

Enable LFS only on steps genuinely needing binaries:

```yaml
pipelines:
  default:
    - step:
        name: Unit tests
        script:
          - npm ci
          - npm test

    - step:
        name: Build with model assets
        clone:
          lfs: true
        script:
          - ./scripts/build-with-models.sh
```

If a step needs only specific LFS paths, install the Git LFS client and use include/exclude patterns for selective fetching:

```bash
git lfs install
git lfs pull --include="models/release/model.bin"
```

Selective LFS downloads spare steps that do not need binaries from pulling full LFS payloads. Confirm targeted files exist in LFS storage and pipeline credentials carry read access.

### 10.3. Avoid Redundant Clones Across Steps

- Disable cloning in steps not needing source via `clone: enabled: false`.
- Pass build outputs across steps using artifacts where appropriate.
- Use dependency caches for package managers instead of committing caches to Git.
- Avoid setting `depth: full` globally if only one release step needs deep history.
- Separate LFS-requiring build steps from non-LFS unit test steps.
- Time clone, LFS download, and script phases separately to see where time actually goes.

Configuration docs: [Git clone behavior in Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/git-clone-behavior/).

## 11. Preventing Repository Bloat and Slow Clones

### 11.1. Commit Hygiene Rules

- Never commit build outputs, dependency folders, caches, temporary archives, or test datasets unless version control is truly needed.
- Maintain language/toolchain-appropriate `.gitignore` files.
- Use pre-commit hooks or CI checks to flag oversized files.
- Assign an owner for repository size and LFS consumption.
- Review `.gitattributes` updates whenever adding new binary types.
- Never commit secrets, credentials, or database dumps.

### 11.2. Choosing Git LFS for the Right Files

Use LFS when binaries require per-commit versioning without line-by-line Git diffs, such as models, media, design assets, or versioned datasets.

Do not migrate every large file to LFS without checking:

- Does the file actually need commit-level versioning?
- Does the workspace have enough LFS quota?
- Does CI need to download every binary?
- Do developers have the Git LFS client installed?
- Do backups/restores include LFS objects?
- Do release workflows depend on specific object IDs?

### 11.3. Controlling Tags and Refs

- Do not generate CI tags on every build unless audit/release policies demand it.
- Enforce naming conventions and cleanup policies for temporary tags.
- Never delete release tags referenced by deployments, packages, changelogs, or compliance.
- Track tag counts over time.
- For Cloud clone/UI slowness caused by refs, engage Atlassian Support when server-side refs investigation is required.

### 11.4. Monitoring Metrics

| Metric | Suggested alert | Action |
| --- | --- | --- |
| Git repository size | Approaching 2 GB recommended | Analyze history and binary growth |
| Git repository hard limit | Approaching 4 GB | Plan remediation before pushes block |
| LFS storage usage | Nearing workspace quota | Forecast growth, review retention |
| Clone duration | p95 rising above baseline | Separate Git transfer from LFS download |
| Tag count | Approaching several thousand tags | Audit tag lifecycle and CI-generated tags |
| Pipelines clone time | Growing per step | Reduce depth, clone selectively |
| DC local disk free | Nearing SCM cache threshold | Expand disk and investigate cache/log growth |
| LFS 404 count | Any missing object | Restore binary and verify object IDs |

## 12. Runbook: Slow Clone or Rejected Push

### 12.1. Intake

Record repository, platform, Git/LFS client versions, protocol, timestamp, operation, error output, user/CI job, and impact scope.

### 12.2. Identify Data Layer

1. Is clone/fetch slow during Git transfer or LFS smudge?
2. Was push rejected due to Git repository size or LFS quota?
3. Are LFS pointer files returning remote 404?
4. Is only one user/network affected, or multiple users?
5. Cloud or Data Center?

### 12.3. Inspect Git Repository

- Run `git count-objects -vH`.
- Count tags.
- Analyze large paths across history.
- Check for committed binaries/artifacts.
- Compare repo size against Cloud limits or Data Center storage.
- If Data Center, identify internal repo ID and involved nodes/storage.

### 12.4. Inspect LFS

- Run `git lfs version`.
- Run `git lfs install`.
- Check `.gitattributes`.
- Run `git lfs ls-files --all`.
- Check `git lfs env`.
- Check workspace LFS quota.
- For 404s, locate original files and attempt recovery/re-upload.
- For timeouts, test HTTPS and adjust activity timeout per docs.

### 12.5. Remediation and Verification

- If Git repo oversized: move binaries to LFS or rewrite history after backup/freeze.
- If LFS quota exhausted: free/purchase quota per policy.
- If LFS object missing: re-upload from original file and verify checkout.
- If Pipelines clones are heavy: lower depth, disable cloning on non-source steps, pull LFS selectively.
- If Data Center cache disabled: free disk space and inspect each node.
- After fixing, perform a fresh clone and verify critical LFS files check out cleanly; do not rely solely on push success.
- Record before/after metrics, commit OIDs if history changed, and confirm CI/release workflows pass.

## 13. Case Study: Slow Clone, Git Repo Over 4 GB, and Missing LFS Model

### 13.1. Fictitious Context

The `ml-platform` team reports three issues on repository `vision-models`:

- Clones take over 8 minutes.
- Git repository size shows 4.2 GB and pushes are rejected.
- `models/production/model-v7.bin` checks out as pointer text instead of the model.
- Workspace LFS usage is near quota.
- The repository has ~3,500 tags generated by CI on every build.
- The pipeline has 4 steps, all enabling LFS clone.

### 13.2. Analysis

1. The 4.2 GB Git repository exceeds Cloud's 4 GB limit; this blocks pushes.
2. Slow clones stem from both a bloated Git object database and high tag counts; Cloud KB notes over 3,000 tags/empty refs directories can slow clones/UI.
3. The model file is an LFS pointer; remote LFS storage must be checked for object existence.
4. Near-full workspace LFS usage risks rejecting new uploads.
5. Pipelines download all LFS files across all four steps, unnecessarily inflating build time and transfer volume.

### 13.3. Remediation Plan

1. Freeze pushes and take a mirror backup of the repository.
2. Run `git-filter-repo --analyze` to locate large binaries in Git history.
3. Identify generated files to purge and model binaries to track in LFS.
4. Execute an approved history rewrite; instruct contributors to re-clone fresh.
5. Allow Cloud server-side garbage collection to finish; contact Atlassian Support if size fails to drop.
6. Audit CI-generated tags, retain critical release tags, and clean temporary tags with owner approval.
7. Check `model-v7.bin` pointer SHA-256; locate original file in artifact store.
8. If original remains, re-upload the object to LFS; if missing, restore from backup/artifact source before re-uploading.
9. Review LFS quota and project growth.
10. Update Pipelines so only build steps needing models enable LFS.
11. Perform a fresh clone, check out the model, and run model integrity tests.

### 13.4. Completion Criteria

- Git repository sits below target operational thresholds and pushes succeed.
- Clone duration drops near baseline.
- CI no longer creates unbounded tags.
- LFS file checks out as a binary with matching hash/size, not a pointer.
- LFS quota has headroom.
- Pipelines download LFS only in required steps.
- Developers have re-cloned after the history rewrite.
- PRs, tags/release references, and CI are verified.

This is a fictitious practice scenario; numbers are not SLOs or default limits for every workspace.

## 14. Hands-On Lab: Measuring Size, Finding Large Objects, and Recovering LFS

### 14.1. Objective

Practice distinguishing Git storage from LFS storage, diagnosing slow clones, and recovering a missing LFS object in a lab.

### 14.2. Preparation

- A small lab repository with multiple commits and a binary file.
- A test Bitbucket Cloud workspace.
- Git and Git LFS clients installed.
- Read/write access on the lab repository.
- A backup copy of the original LFS object file.
- Never use production repositories or sensitive data.

### 14.3. Git Size Tasks

1. Clone the lab repository.
2. Run `git count-objects -vH`.
3. Count tags via `git tag | wc -l` or PowerShell equivalent.
4. Run `git-filter-repo --analyze` if installed.
5. Record top space-consuming paths/extensions.
6. Classify which files belong in Git, LFS, or artifact storage.
7. Explain why `.gitignore` does not remove binaries already in history.

### 14.4. LFS Tasks

1. Run `git lfs version`.
2. Inspect `.gitattributes` and `git check-attr`.
3. Run `git lfs ls-files --all`.
4. Create a test clone without local LFS objects.
5. Attempt downloading the file and record the error in a simulated missing-remote-object lab.
6. Restore the original file, stage, and upload the LFS object.
7. Re-clone from remote and verify file size/hash.
8. Confirm workspace LFS usage increments properly.

### 14.5. Pipelines Tasks

Create two test steps:

- Test step needing only source code: small clone depth, no LFS download.
- Model build step: enable LFS or selectively pull exact paths via include patterns.

Compare clone and LFS download times between the two steps.

### 14.6. Deliverables

- Git repository size and `git count-objects` output.
- Tag count and top large paths.
- LFS file inventory, object ID, size, and checkout results.
- Workspace LFS quota before/after.
- Pipeline clone configuration and measured durations.
- Root cause and remediation summary.
- Evidence confirming no pointer text remains in place of binaries.

### 14.7. Rubric

| Criterion | Passing evidence |
| --- | --- |
| Storage classification | Distinguishes Git, LFS, artifacts, and packages |
| Git size | Accurately reads `count`, `size-pack`, `packs` |
| Large files | Locates binaries in history |
| Cloud limits | Distinguishes 2 GB recommended, 4 GB hard limit, and LFS quota |
| LFS tracking | `.gitattributes` applied accurately |
| Missing object | Identifies 404 and uses original file to recover |
| LFS verification | Checks out binary matching exact size/hash |
| Pipelines | Fetches only needed history/LFS |
| Data Center | Understands per-node local SCM cache and disk thresholds |
| Evidence | Provides before/after metrics and runbook |

## 15. Self-Check Questions

1. How does Git repository storage differ from Git LFS storage?
2. Why can a tiny Git LFS pointer file represent a multi-GB binary?
3. Below what size does Bitbucket Cloud recommend keeping repositories?
4. What is Atlassian's published Cloud Git repository limit?
5. What total repository storage limit applies to Free workspaces per current docs?
6. Does LFS quota count toward the Git repository size limit?
7. What happens to new pushes when a repository exceeds 4 GB?
8. Why does deleting a file from the working tree not shrink Git history size?
9. Does `.gitignore` remove previously committed objects?
10. What information does `git count-objects -vH` report?
11. How do `size-pack` and `size` differ?
12. Why can a local clone be smaller than the server repository?
13. Which command analyzes large paths across history?
14. Why check tags when Bitbucket Cloud clones/UI are slow?
15. Does the ~3,000 tags/empty refs directories threshold in the Atlassian KB apply universally to all Git hosts?
16. Why shouldn't Cloud users assume they can access the server-side `refs` folder?
17. Which disk condition disables Data Center SCM caching?
18. In a Data Center cluster, does SCM cache sit on shared home or each node's local filesystem?
19. Why shouldn't you lower the cache free-space threshold merely to silence warnings?
20. How do you distinguish slow Git object transfer from slow LFS checkout?
21. Which machines need the Git LFS client installed?
22. What role does `.gitattributes` play in LFS tracking?
23. What does `git check-attr filter` determine?
24. What does `git lfs ls-files --all` list?
25. How does `git lfs fetch` differ from `git lfs pull`?
26. What does `404 Object does not exist on the server` mean?
27. If an LFS object returns 404 yet the original file survives, how can it be recovered?
28. If only the pointer file remains and the original binary is gone, can contents be reconstructed?
29. Why shouldn't SHA-256 object IDs in pointers be edited by hand?
30. What build risk does `lfs.skipdownloaderrors=true` introduce?
31. Why can an LFS push time out even when Git refs push succeeds?
32. When should HTTPS be tried instead of SSH to upload many LFS objects?
33. What does `lfs.activitytimeout` adjust?
34. Where is LFS quota inspected in Bitbucket Cloud?
35. Is LFS quota metered per repository or per workspace/account?
36. What is the current documented default Pipelines clone depth in commits?
37. Why can `clone: depth: full` inflate Pipelines build times?
38. Why can pipeline-level `clone: lfs: true` download unnecessary LFS payloads on every step?
39. How can a step fetch only specific LFS paths?
40. When should files move from Git to LFS or an artifact repository?
41. Why do history rewrites require backups, freezes, and contributor notices?
42. After a history rewrite, why should developers take fresh clones?
43. When should Atlassian Support be contacted to run server-side garbage collection?
44. Which metrics should be monitored to prevent slow clones?
45. Which criteria prove an LFS object has been recovered accurately?
46. How does Block pushes with files over 100 MB differ from the 4 GB hard limit and LFS quota?

## 16. Official References

### Bitbucket Cloud: Repository Size and Clone Performance

- [Reduce repository size](https://support.atlassian.com/bitbucket-cloud/docs/reduce-repository-size/): 2 GB recommendation, 4 GB repository limit, Free workspace storage, large commits, history rewrites, and storing artifacts outside Git.
- [Troubleshooting General UI, Cloning or Pulling Slowness](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-general-ui-cloning-or-pulling-slowness/): tag counts and empty refs directories impacting clone/pull/UI.
- [Git documentation — git-count-objects](https://git-scm.com/docs/git-count-objects): measuring loose objects and packfiles.
- [Git documentation — git-filter-repo](https://github.com/newren/git-filter-repo): analyzing and rewriting Git history.

### Git LFS on Bitbucket Cloud

- [Troubleshoot Git LFS in Bitbucket](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-git-lfs-in-bitbucket/): missing objects, 404s, upload timeouts, HTTPS, and `lfs.activitytimeout`.
- [Storage policy for Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/storage-policy-for-git-lfs-with-bitbucket/): plan-based LFS quotas and checking usage.
- [Use Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/): client setup, LFS tracking, and workflows.
- [Use Git LFS with existing Bitbucket repositories](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-existing-bitbucket-repositories/): enabling LFS on existing repositories and managing LFS files.
- [Manage large files with Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/manage-large-files-with-git-large-file-storage-lfs): LFS overview and current limits.

### Bitbucket Pipelines

- [Git clone behavior](https://support.atlassian.com/bitbucket-cloud/docs/git-clone-behavior/): clone depth, enabled flags, and per-step/global LFS options.
- [Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): pipeline YAML settings.

### Bitbucket Data Center

- [Git clone or pull becoming slower for repositories](https://support.atlassian.com/bitbucket-data-center/kb/git-clone-or-pull-becoming-slower-for-repositories/): SCM cache disabled due to low disk, per-node local cache.
- [Bitbucket Data Center Repository Sizing and Health Check Guide](https://support.atlassian.com/bitbucket-data-center/kb/bitbucket-data-center-repository-sizing-and-health-check-guide/): object counts, packfiles, GC logs, and repository health.
- [How to find the size of a repository hosted on Bitbucket Data Center](https://support.atlassian.com/bitbucket-data-center/kb/how-to-find-the-size-of-a-repository-hosted-on-bitbucket-datacenter/): approximate UI size, filesystem checks, and differences from local clones.
- [Cloned repository doesn't contain LFS object content](https://support.atlassian.com/bitbucket-data-center/kb/cloned-repository-doesnt-contain-lfs-object-content/): Git LFS filters and `.gitattributes`.
- [Git LFS fails with error: failed to push some refs to](https://support.atlassian.com/bitbucket-data-center/kb/git-lfs-fails-with-error-failed-to-push-some-refs-to/): LFS not enabled and reverse proxy upload settings.
- [Moving Git large files to Git LFS in Bitbucket Server](https://support.atlassian.com/bitbucket-data-center/kb/moving-git-large-files-to-git-lfs-in-bitbucket-server/): migrating large binaries to LFS.

> **Key takeaway:** Always determine whether data lives in the Git repository or LFS storage before acting. Cloud Git repositories should stay under 2 GB and have a 4 GB limit; LFS has a separate workspace-level quota. Slow clones require separating Git transfer time from LFS checkout while checking tags/refs, networking, and caches. When LFS returns 404, pointers cannot substitute for original binaries: recover objects from original files/backups, re-upload, and verify checkout. For Data Center, check free disk and SCM cache on the exact app node. After history rewrites, instruct contributors to take fresh clones and verify CI/release workflows.
