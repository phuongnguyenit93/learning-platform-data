# Testing Recovery and Verifying Data Completeness

A Bitbucket backup has value only when an organization **can restore the required data and prove the restored data is complete, accurate, consistent, and usable**. A mirror file existing on disk, an API export returning HTTP 200, or a green pipeline is insufficient to conclude recovery passed. Missing branches/tags, Git LFS objects, pull request metadata, merge checks, deployment variables, repository permissions, or production release packages may still be absent.

This lesson teaches how to **test recovery and verify data completeness** in Bitbucket Cloud. Learners establish pre-incident baselines, restore into a test environment, reconcile counts and identifiers, inspect Git/LFS contents, verify configs and permissions, exercise PR/CI/CD flows, log discrepancies, and issue acceptance decisions.

This lesson belongs to the **Data and Performance** chapter of the **COLLABORATION_BITBUCKET** module. Across workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security, recovery readiness lets teams continue governing code changes and group releases after data loss, workspace moves, or operational disruptions.

> **Scope:** Applies to **Bitbucket Cloud**, Git, Git LFS, REST APIs, and related CI/CD components. Do not apply verbatim to Bitbucket Data Center. Repositories, workspaces, UUIDs, branches, artifacts, checksums, and RPO/RTO figures in examples are illustrative. Run write operations strictly against **approved test repositories/workspaces**; never force-push, delete data, or overwrite production during exercises.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **backup success**, **restore success**, **data completeness**, and **service recovery**.
2. Build a data baseline before backing up or migrating workspaces.
3. Verify Git mirrors via refs, commit IDs, object integrity, and file manifests.
4. Confirm Git LFS objects are downloaded and restored, not merely pointer files.
5. Verify repository/project/PR/webhook/variable lists via REST APIs with complete pagination.
6. Separate Git data from PR history, permissions, branch restrictions, Pipelines, deployments, secrets, Packages, and audits.
7. Reconcile source and destination by counts, UUIDs, hashes, statuses, timestamps, and business rules.
8. Design positive/negative tests for Read/Write/Admin roles, protected branches, merge checks, webhooks, and pipelines.
9. Measure actual RPO/RTO and assess discrepancies impacting users/releases.
10. Draft a recovery acceptance report with evidence, exceptions, owners, and a go/no-go decision.

## 2. Concepts That Must Be Distinguished

| Concept | Question | Evidence |
| --- | --- | --- |
| **Backup** | Does a copy of data exist at a defined point in time? | Snapshot ID, mirror, API export, checksum, and timestamp. |
| **Restore** | Can the copy be loaded into a target environment? | Recreated repo/refs/objects/configs, operation logs. |
| **Completeness** | Are all components within required scope present? | Reconciliation matrix, counts, IDs, manifest, and exception list. |
| **Integrity** | Was content corrupted or altered unintentionally? | Git object checks, SHAs/checksums, LFS validation. |
| **Consistency** | Are related parts in a coherent logical state? | Cross-checked branches/PRs/builds/artifacts/permissions. |
| **Recoverability** | Can users resume work per policy? | Clones, PRs, reviews, CI, deploy tests, and negative permission tests. |
| **Performance** | Does recovery meet RTO and sustain needed load? | Duration, throughput, API latency, queues, and error rates. |

**Backup does not equal restore; restore does not equal completeness; completeness does not prove the application operates safely.** Testing is required across both the data layer and business workflows.

### 2.1. Example

The Payments team backs up repository **payments-api**:
- Mirror clone runs cleanly.
- **git fsck** reports no errors.
- Branch **main** and tag **v2.4.0** exist in the mirror.
- Yet large model files in Git LFS remain pointers only; binaries failed to download.
- The new repo lacks branch restrictions and deployment variables.
- Old PRs were not reconciled fully, and the release pipeline fails to run.

This outcome **partially passes Git core checks**, yet **fails service recovery acceptance**. Record pass/fail per component rather than lumping everything under a single "backup OK" label.

## 3. Defining Data Scope and Completeness Criteria

~~~mermaid
flowchart TD
    W["Workspace / projects"]
    R["Repositories"]
    G["Git commits / branches / tags"]
    L["Git LFS objects"]
    P["PR / reviews / comments / tasks"]
    A["Access / groups / branch restrictions"]
    C["Pipelines / variables / deployments / runners"]
    I["Webhooks / OAuth / Jira / integrations"]
    K["Packages / Downloads / artifacts"]
    W --> R
    R --> G
    R --> L
    R --> P
    R --> A
    R --> C
    W --> I
    W --> K
~~~

| Layer | Examples | Verification Method |
| --- | --- | --- |
| Workspace/projects | Workspace UUID, project key, privacy | Metadata/API/UI, project catalog. |
| Git repository | Commit history, branches, tags, refs | Mirror, show-ref, fsck, hashes. |
| Git LFS | Binaries referenced by pointers | Fetch/push all LFS, checkout, and checksums. |
| PR/reviews | PR states, approvals, comments, tasks | API/UI snapshots, counts by state, exports. |
| Access control | Users/groups, repo roles, branch restrictions | API/UI snapshots, testing with real identities. |
| Pipelines | YAML, variables, deployments, schedules | Commit SHAs, settings, secret references, test runs. |
| Runners | Registrations, labels, scopes, hosts | Runner inventory, queue test, and isolation. |
| Integrations | Webhooks, OAuth consumers, Jira links | Endpoints/events/owners, test events. |
| Packages | Docker/npm/Maven/NuGet/PyPI versions | Versions/digests/checksums and pull permissions. |
| Downloads/wikis/attachments | Release files, docs, binary attachments | Separate inventory and checksums. |
| Audit | Admin/config changes, security events | Export/log sources and retention. |

**Never use repository count as a proxy for an entire workspace.** A workspace may hold hundreds of repos while missing project permissions, LFS, production variables, or critical integrations.

### 3.1. Defining In-Scope and Out-of-Scope

Every data group must be classified:
- **In-scope:** mandatory to recover to continue operations or compliance.
- **Conditional:** recovered only if an application/team still relies on it.
- **Out-of-scope:** excluded from recovery with documented owner sign-off.
- **Unknown:** existence unverified; never assume it is out-of-scope.

Example:

| Object | Scope | Reason | Owner |
| --- | --- | --- | --- |
| payments-api Git refs | In-scope | Production source | Payments |
| Git LFS model binaries | In-scope | Builds require models | ML Platform |
| PR comments from 5 years ago | Conditional | Compliance retention | Engineering Governance |
| Pipeline caches | Out-of-scope | Rebuildable | CI Platform |
| Production deployment variables | In-scope | Releases need credentials | Security/Platform |
| Webhook to legacy system | Unknown | Owner not yet verified | Integrations |

Never exclude data merely because exporting is hard; record the risk and obtain an owner decision.

## 4. Baseline Before Backup or Restore

A test is meaningful only with a **baseline** to compare against. Baselines must be captured at a clear point in time with consistent scope and counting definitions.

### 4.1. Workspace Baseline

Record:
- Workspace slug/UUID, privacy, user-management model, and organization link status.
- Project keys/UUIDs and project counts.
- Repository UUIDs/slugs, projects, privacy, default branches, archived/disabled status.
- Branch/tag/ref counts and commit SHAs of critical branches.
- PR counts by state OPEN/MERGED/DECLINED, per repository and timeframe.
- Users/groups and Read/Write/Admin roles; direct grants and inherited/project grants if present.
- Branch restrictions, merge checks, default reviewers, merge strategies.
- Pipelines enabled, schedules, deployment environments, runner scopes/labels.
- Webhooks, OAuth consumers, Jira/Compass/Slack integrations.
- Packages, versions/tags/digests, and related Downloads.
- Git LFS usage and list of required LFS objects.

### 4.2. Point-in-Time Baseline

Each snapshot needs:
- Unique `snapshot_id`.
- `captured_at` in UTC with explicit timezone.
- `source_workspace_uuid` and repository UUID.
- `capture_started_at`/`capture_finished_at`.
- API principal/credential alias used (never record secrets).
- Endpoint scope and filters/queries.
- Page counts, record counts, errors, retries, and unreadable items.
- Baseline commit SHAs/refs for active repos.
- Verifier and evidence storage location.

If snapshotting takes hours while developers push/merge, data can shift mid-capture. For accurate reconciliation:
1. Choose a backup window and announce a freeze/change window if permitted.
2. Record commit/ref watermarks at start and end.
3. Or perform two read passes and reconcile changes within the capture window.
4. Log objects created/changed during capture.
5. Never artificially drop them just to make numbers match.

### 4.3. Normalizing Object Identities

Do not match by display names alone. Use:
- Bitbucket-provided UUIDs/IDs where available.
- Workspace + repository slug paired with UUID.
- Commit hashes for Git.
- PR ID paired with repository UUID.
- Environment/runner/webhook identifiers per API/UI.
- Artifact digests or checksums.

When transferring to a new workspace, URLs and workspace IDs may change; maintain a **source ID → destination ID mapping**, rather than forcing new IDs to match old IDs.

## 5. Recovery Test Acceptance Matrix

Before starting, define **passing criteria** for every data class.

| Data Domain | Count Check | Content Check | Functional Check |
| --- | --- | --- | --- |
| Projects/repos | Counts and UUID/slug inventory | Privacy, project mapping | Owner opens right repo |
| Git | Ref/commit counts | Object integrity, SHAs, trees | Clone/fetch/checkout |
| LFS | OID counts/sizes | SHA-256 object verification | Check out actual binaries |
| PR/reviews | Counts by state | IDs, dates, sampled comments/activities | Open PRs/read review context |
| Permissions | User/group/role counts | Direct/inherited grants | Positive/negative auth tests |
| Branch policies | Rule counts/patterns | Rule parameters/exceptions | Push/merge blocked accurately |
| Pipelines | Config/variable/schedule counts | YAML SHA, scopes, secret refs | Run test pipeline |
| Deployments | Environment counts | Branches/permissions/configs | Staging deploy test |
| Runners | Active/registered counts | Labels, scopes, versions, owners | Jobs run on right runners |
| Webhooks | Endpoint/event counts | Event subscriptions/statuses | Test delivery/consumer |
| Packages | Version/tag counts | Digests/checksums/metadata | Pull/install exact version |
| Audit | Event counts/ranges | Actors/times/actions | Query evidence |

**Matching counts are necessary, not sufficient.** Two environments both having 20 repositories where 2 repos swapped slugs or lack release tags still represent a failed restore.

## 6. Git Mirrors: Checking Refs, Objects, and Contents

Atlassian guides using **`git clone --mirror`** to create a Git copy containing **commit history and extended refs advertised by the remote**, in bare format without a working directory.

### 6.1. Creating a Mirror on an Authorized Source

Example run strictly on a test repo or within an approved backup workflow:

~~~bash
git clone --mirror \
  git@bitbucket.org:acme-eng/payments-api.git \
  payments-api.git
~~~

Refreshing an existing mirror:

~~~bash
git -C payments-api.git remote update --prune
~~~

`--prune` removes refs deleted on the remote from the mirror per synchronization intent. If policy requires retaining **history of deleted refs**, keep separate daily immutable snapshots rather than maintaining only one continuously overwritten mirror.

### 6.2. Checking Object Integrity

~~~bash
git -C payments-api.git fsck --full --strict
~~~

Checks the object graph and catches integrity errors such as missing/corrupted objects or invalid structures. Output may mention dangling objects; do not automatically conclude every dangling object is an error, yet log and investigate against baselines, refs, and GC policy.

Checking refs:

~~~bash
git -C payments-api.git show-ref
git -C payments-api.git for-each-ref --format="%(refname) %(objectname)"
~~~

Generating manifests for critical refs:

~~~bash
git -C payments-api.git rev-parse refs/heads/main
git -C payments-api.git rev-parse refs/tags/v2.4.0
~~~

Compare against the captured source baseline. For annotated tags, record both tag object ID and peeled commit ID when needed; never compare tag names alone.

### 6.3. Comparing Source and Destination Refs

From source, fetch advertised refs:

~~~bash
git ls-remote --heads --tags \
  git@bitbucket.org:acme-eng/payments-api.git
~~~

From mirror, list:

~~~bash
git -C payments-api.git show-ref
~~~

Normalize outputs into sorted manifests and reconcile:
- All branches within preservation scope.
- Tags and commit/object IDs.
- Default branch and branch protections (configured separately outside Git refs).
- Special/extended refs within backup scope.
- Branches created/deleted during the snapshot window.

Do not require source/destination to match **every temporary ref** if policy restores advertised refs only. Clearly define scope and exclusion reasons.

### 6.4. Checking File Content and Checkout

On a test clone:

~~~bash
git clone payments-api.git payments-api-restore-test
git -C payments-api-restore-test checkout main
git -C payments-api-restore-test status --short
git -C payments-api-restore-test rev-parse HEAD
~~~

Verify:
- Exact commit SHA checked out per baseline.
- No missing/unreadable files.
- Build/test smoke tests pass in the test environment.
- Submodules point to existing repos and credentials have permissions.
- Git attributes, symlinks, executable bits, and line endings match requirements.
- Large LFS files are not mistaken for real binary contents.

**Never run build scripts from untrusted repositories on runners holding production secrets.**

Source: [Atlassian — Backup Bitbucket Cloud Git repositories](https://support.atlassian.com/bitbucket-cloud/kb/backup-git-repositories/).

## 7. Git LFS: Verifying Binaries, Not Just Pointers

Git LFS replaces large files with **pointer text files** in Git while storing actual binaries in LFS object storage. Thus Git mirrors/commit hashes can look completely valid while binary data is missing.

### 7.1. LFS Inventory

Inside a test working clone:

~~~bash
git lfs ls-files --all --long
~~~

Record:
- File path.
- LFS object ID (OID, typically SHA-256 based).
- Size.
- Referencing commits/branches/tags.
- Total object count and total bytes in scope.
- Files needed for current builds/tests/releases.

### 7.2. Fetching and Checking LFS Objects

~~~bash
git lfs fetch --all origin
git lfs fsck
~~~

- `fetch --all` pulls LFS objects referenced by refs supported by the client's fetch.
- `fsck` checks downloaded objects and associated pointers/contents.
- Do not run solely on `main` HEAD if production needs assets on older release tags or branches.
- Verify Git LFS version and endpoint/auth config before diagnosing failures.

### 7.3. Transfer Limitations on Repositories with LFS

Current Atlassian docs state **repositories containing Git LFS files cannot be transferred directly** in Bitbucket Cloud because new owners do not automatically get access to LFS files, breaking references. The documented workaround is cloning, fetching all LFS objects, creating a new repo, pushing Git refs, and pushing LFS objects separately:

~~~bash
# Run inside a verified LFS working clone.
git lfs fetch --all origin

# Target repo must already exist with access permissions.
git remote add new-origin git@bitbucket.org:acme-eng/payments-api-restore.git

# Push Git refs and LFS objects separately.
git push -u new-origin --all
git lfs push --all new-origin
~~~

**Workaround limitations:** Git history and LFS files copy over, yet metadata such as issues/PRs do not copy this way; users and access permissions must be re-established. Never use this workaround and report that full repository application state moved.

### 7.4. LFS Passing Criteria

- In-scope OID counts and object sizes match baseline.
- Every critical OID downloads cleanly.
- Hashes of materialized binaries match expected OIDs/checksums.
- Checking out target commits produces real files, not pointers alone.
- LFS-dependent builds/tests pass.
- No URLs/auth endpoints still point to the old workspace.
- Any unretrievable objects are logged as **FAIL/EXCEPTION** with an owner and decision.

Sources: [Atlassian — Git LFS limitations](https://support.atlassian.com/bitbucket-cloud/docs/current-limitations-for-git-lfs-with-bitbucket/); [Use Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/).

## 8. Verifying Completeness of REST API Exports

Bitbucket Cloud REST API 2.0 paginates many collections such as workspaces, projects, repositories, refs, PRs, webhooks, and other resources.

### 8.1. Pagination Rules

A collection response may contain:

~~~json
{
  "pagelen": 50,
  "values": [
    {"slug": "payments-api"},
    {"slug": "billing-web"}
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/acme-eng?page=2"
}
~~~

This structure is illustrative. Rules:
1. Save `values` from the current page.
2. If `next` exists, call the **exact `next` URL** returned by the server.
3. Continue until `next` is absent.
4. Never fabricate `page=2`, `page=3`; some collections use opaque iterator `next` URLs.
5. `size` may be omitted; never rely on it alone to prove full data capture.
6. Log page counts, record counts, timestamps, and errors/retries.
7. Check for duplicate or missing records by ID/UUID after merging pages.

### 8.2. Completeness Verification Pseudocode

~~~python
# Pseudocode: illustrates logic, not a production-ready script.
url = first_page_url
records = []
seen_ids = set()
pages = 0

while url is not None:
    response = GET(url, auth=read_only_credential)
    assert response.status == 200

    page_values = response.json["values"]
    pages += 1

    for item in page_values:
        assert item["uuid"] not in seen_ids
        seen_ids.add(item["uuid"])
        records.append(item)

    url = response.json.get("next")

write_snapshot(
    records=records,
    page_count=pages,
    record_count=len(records),
    captured_at=utc_now()
)
~~~

In production implementations:
- Follow `next` URLs only on permitted API hosts.
- Add timeouts, bounded retries, and exponential backoff/jitter for 429/5xx.
- Halt and mark **INCOMPLETE** if a mid-stream page fails; never publish partial snapshots as complete.
- Save error lists and checkpoints for controlled resumption.
- Never log tokens, `Authorization` headers, or sensitive payloads.
- Verify sufficient scopes/permissions for endpoints; a 403 response is never an empty collection.

### 8.3. Count Reconciliation

Post-export:
- Compare counts per collection against UI/owner reports or independent sources.
- Reconcile by UUID/ID, not display names alone.
- Spot duplicate records, orphans, and links pointing to nonexistent repos/projects.
- Distinguish not found, permission denied, out-of-scope, and empty collections.
- Document unexportable endpoints and alternative verification methods.

**Completing pagination only proves all pages within that API response scope were read**, not that the API returned every workspace data class or history the organization wants preserved.

Source: [Atlassian Developer — Bitbucket REST API pagination](https://developer.atlassian.com/cloud/bitbucket/rest/intro/#pagination).

## 9. PRs, Reviews, and Business Data

### 9.1. PRs Are Not Git Objects

A PR links:
- Source/destination repositories and branches.
- Commit hashes at open/update times.
- Author, reviewers, approvals, and state.
- Comments, inline discussions, tasks.
- Build statuses, merge strategy, and merge commit.
- Created/updated/merged/declined timestamps.
- Jira issue links and webhook activity.

Git mirrors hold commits/refs yet **do not capture full PR discussions, approvals, and UI history**.

### 9.2. Checking PR Counts and States

Build baselines across:
- OPEN, MERGED, DECLINED, and API-supported states.
- Repository UUID, PR ID.
- Creation/merge time ranges.
- Author, source/destination branches.
- Merge commit SHA.
- Comment/activity counts per endpoint scope.
- Critical PRs tied to releases/security incidents.

Never export only OPEN PRs by default and claim all PRs were preserved.

### 9.3. Limits on PR Data Post-Migration

- REST APIs expose metadata/activities/comments per scopes and permissions.
- Having JSON exports does not mean importing into a new workspace recreates PR UIs, approvals, or all links intact.
- Repository transfers preserve documented supported data, yet never assume every PR discussion/metadata restores identically.
- Git + LFS push workarounds do not copy issues/PR metadata.
- Never fabricate fake approvals/comments to make recovery look complete.

When retaining review history evidence, keep exports immutable and label them **historical evidence** rather than presenting them as live PR state.

### 9.4. PR Acceptance Tests

1. Open a test PR from a feature branch into `main`.
2. Check title, description, source/destination, and commit SHA.
3. Verify default reviewers and diff read permissions.
4. Test a PR lacking approval; verify behavior per merge policy/plan.
5. Test a failing build; verify merge checks if enforced.
6. Read test PR comments/tasks and reconcile against snapshot.
7. Merge the test PR once approved per workflow; verify merge commit and target branch.
8. Record evidence; never use production PRs to test bypassing policies.

## 10. Permissions and Policies: Verifying Behavior via Tests

User/group counts in exports do not prove permissions work properly. Reconcile:
- Workspace/project/repository roles.
- Direct grants and group grants.
- Access groups altered during repository transfers.
- Pattern-based branch restrictions.
- Merge checks and plan-level enforcement.
- Access keys, SSH keys, resource access tokens, and expiries.
- Workspace privacy, forking policies, IP/2SV controls.
- Deployment permissions and release approvers.

### 10.1. Positive/Negative Test Matrix

| Actor | Action | Expected Result |
| --- | --- | --- |
| Repo Read | Clone and fetch | Succeeds |
| Repo Read | Push branch | Rejected |
| Repo Write | Push feature branch | Succeeds if branch rules permit |
| Repo Write | Edit repository permissions | Rejected without Admin |
| User without repo access | Clone private repo | Rejected |
| Developer | Push directly to protected `main` | Blocked by branch restrictions |
| Developer | Merge PR missing approval | Blocked if policy enforced |
| Developer | Merge PR with failed build | Blocked if check enforced |
| Release approver | Approve test deployment | Succeeds per permission |
| User without deployment access | Trigger production | Rejected |

**Never infer permissions from group or role names in exported files.** Test using real test identities and archive sanitized HTTP/CLI/UI results.

## 11. Pipelines, Variables, Deployments, and Runners

### 11.1. YAML Is Only One Part of the Data

`bitbucket-pipelines.yml` lives in Git, yet functioning pipelines also depend on:
- Pipeline enable/disable settings.
- Workspace/repository/deployment variables.
- Deployment environments, branch restrictions, and permissions.
- Schedules, custom pipelines, build artifacts, caches.
- Runner registrations, labels, scopes, hosts, runtime versions.
- Cloud IAM roles, OIDC trust policies, network routes, external secrets.
- Registry credentials, signing keys, release artifacts, webhooks.
- Build minutes/concurrency/runner capacity per plan.

### 11.2. Deployment Variables and Secured Secrets

Atlassian Cloud-to-Cloud migration docs note **deployment variables are not currently transferred** under that process; record and recreate them in the target workspace. Masked/secured variables **should not be treated as plaintext-exportable data**.

Inventories record only:
- Key/name, scope, and secured flag.
- Environments using the variable.
- Purpose, owner, expiry/rotation.
- Secret manager reference.
- Re-provisioning and testing procedure.

Never write secret values into backup manifests, logs, or training materials.

### 11.3. Runner Validation

- Does the runner exist and show online?
- Correct workspace/repository scope and labels?
- Supported host/OS/runtime version?
- Sufficient network/DNS/firewall access?
- Docker daemon/services and resource capacity healthy?
- Is the runner inside the right trust zone?
- Do test jobs land on the intended runner without accidentally exposing production runners to untrusted PRs?

If runner registrations/tokens must be regenerated, use current registration flows and authorized owners. Never copy old runner credentials into docs or backup stores.

### 11.4. End-to-End Pipeline Checks

1. Run a read-only validation step on a test branch.
2. Check dependency resolution and cache-miss behavior.
3. Run unit/integration tests using dummy data.
4. Confirm build artifacts match the commit SHA.
5. Check deployment environments/permissions.
6. Run deployment to staging/test targets.
7. Verify health endpoints, logs, and rollback.
8. Verify production only with approved read-only/health checks.

## 12. Webhooks, OAuth, Jira, and External Integrations

Every integration requires **two-sided verification**: Bitbucket config and the receiving endpoint/application.

### 12.1. Webhooks

Reconcile:
- Workspace/repository scope.
- Hook ID, endpoint alias, event types.
- Active/disabled status.
- Secret reference and signature/origin verification method.
- TLS certificates, DNS, allowlists, retries/timeouts.
- Owner and consumer system.
- Event delivery IDs and idempotency behavior.

Test using PR/push events on a test repo. Confirm:
- Events reach the right endpoint.
- Receivers authenticate the origin.
- Duplicate events do not trigger duplicate actions.
- Endpoint failures retry/back off as designed.
- Payloads/logs never leak tokens or secrets.

### 12.2. OAuth/Jira/Other Apps

Check:
- OAuth consumer name, owner, client ID, callback URL, scopes.
- Secret reference and rotation method.
- Whether users granted App authorization where 3LO is needed.
- Jira workspace/site/project mappings, issue keys, workflow automation.
- API tokens/access tokens with owners, scopes, expiries, statuses.
- Whether restores/migrations require re-authorizing or issuing new credentials.

Never assume restoring a repository recreates tokens, grants, OAuth secrets, or Jira automation.

## 13. Packages, Downloads, and Artifact Releases

### 13.1. Packages Registry

For each package:
- Registry type: container, npm, Maven, NuGet, PyPI.
- Workspace namespace and linked repository.
- Package name, Private/Internal visibility, roles.
- Version/tag list, digests/checksums, publish timestamps.
- Source commit SHA and pipeline ID.
- Immutable tag rules for containers if used.
- Registry retention/quota and replication/export options.

### 13.2. Artifact Validation

For containers:
- Pull exact image digests, not tags alone.
- Match digests against release manifests.
- Scan/verify signatures if policy requires.
- Run staging smoke tests.

For packages:
- Download exact versions.
- Verify checksums and metadata.
- Install dependencies in test builds.
- Verify no unauthorized secrets/files reside inside packages.

For Downloads:
- Inventory filenames, sizes, versions, checksums, and owners.
- Test download links and access permissions.
- Never treat Downloads as Git history.

## 14. Comparing Data via Checksums and Manifests

### 14.1. When Are Checksums Useful?

Checksums help validate:
- Backup archives.
- Git LFS objects.
- Binary Downloads.
- Release artifacts/container layers where digests exist.
- Snapshot JSON/CSV exports.
- File manifests emitted from a fixed-commit checkout.

Checksums **do not** prove data has all expected objects; an archive missing 3 files still yields a valid checksum. Combine **manifests + checksums + expected inventories**.

### 14.2. Generating SHA-256 for Backup Files

On Windows PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\payments-api-backup.tar
~~~

On Linux/macOS:

~~~bash
sha256sum payments-api-backup.tar
~~~

Record:
- Relative filename/path.
- Byte size.
- SHA-256.
- Creation time UTC.
- Snapshot ID.
- Source repo/commit.
- Tool/version.
- Operator/job ID.

Do not record paths containing personal usernames or sensitive details if inventories have broad read access.

### 14.3. File Manifest from Git Checkout

After checking out the exact commit SHA:

~~~bash
git -C payments-api-restore-test rev-parse HEAD
git -C payments-api-restore-test ls-tree -r --full-tree HEAD
~~~

Build manifests containing paths, modes, blob object IDs, sizes, and checksums of materialized binaries (especially LFS). When comparing:
- Normalize path separators.
- Do not ignore symlinks/executable bits.
- Determine whether build-generated files belong in the baseline.
- Distinguish line-ending conversions from content edits.
- Strip secrets/private data before storing broadly readable manifests.

### 14.4. Comparing Release Artifacts

Example record:

~~~json
{
  "repository": "payments-api",
  "commit": "abc123-placeholder",
  "pipeline_id": "pipeline-test-1042",
  "package": "crg.apkg.io/acme-eng/payments-api",
  "tag": "2.4.0",
  "digest": "sha256:example-digest",
  "artifact_checksum": "sha256:example-file-checksum",
  "verified_at": "2026-12-15T00:00:00Z"
}
~~~

This is an illustrative operations schema, not a Bitbucket response. Real digests/checksums must be read from registries/build systems and verified independently.

## 15. Measuring Performance and Stability During Recovery

A system with complete data that takes too long to restore or collapses under load still fails recovery requirements.

### 15.1. Metrics to Collect

| Metric | Meaning |
| --- | --- |
| Backup duration | Time to complete snapshots/mirrors. |
| Restore duration | Time to load data into target. |
| RPO achieved | Latest recoverable data point relative to incident. |
| RTO achieved | Elapsed time from DR activation until essential functions work. |
| Git clone/fetch time | How fast users can retrieve source. |
| LFS fetch throughput | Whether heavy binary downloads meet needs. |
| API export throughput | Records/minute, pagination, retries, errors. |
| Pipeline queue/start time | Whether runner/capacity meets demand. |
| CI duration | Whether post-restore builds/tests run unusually slow. |
| Error rate | 401/403/404/429/5xx, LFS failures, timeouts. |
| Artifact pull time | Whether consumers pull exact release versions cleanly. |

### 15.2. RPO and RTO

- **RPO**: acceptable data loss measured in time.
- **RTO**: target duration to restore essential services.

Internal example (illustrative only, not Atlassian commitments):

| Asset | RPO | RTO | How Measured |
| --- | --- | --- | --- |
| Main source repos | 4 hours | 8 hours | Latest commit SHA in mirror/restore |
| Branch/merge policies | Per approved change | Before opening merges | Rule diff and negative PR tests |
| LFS release assets | 24 hours | 12 hours | OID/checksum + checkout |
| Production deployment config | Per change | 12 hours | Secret refs and staging deploy test |
| PR audit evidence | Per retention policy | Per compliance requirement | API snapshot/export availability |
| Dev runners | Rebuildable | 48 hours | Runner registration + test job |

**Real measurement:** log simulated incident start, latest snapshot time, restore completion time, and first passing business test time. Never equate single-script execution time with RTO if permissions and CI checks still remain.

## 16. Consistency When Data Changes Mid-Backup

An active workspace can shift between export calls:
- Repos receive new commits after mirroring.
- PRs move OPEN → MERGED while API pagination runs.
- Users are added/removed from groups.
- Deployment variables rotate.
- Webhook events update.
- Package tags shift digests.

### 16.1. Snapshot Strategies

**Option A — Controlled change freeze**
1. Announce freeze window.
2. Pause write actions affecting the baseline.
3. Record commit/ref watermarks.
4. Capture Git and metadata.
5. Record completion timestamp.
6. Lift freeze post-verification.

**Option B — Online snapshot with reconciliation**
1. Record start timestamp.
2. Read multiple passes or inspect audit/events across the capture window.
3. Record before/after watermarks.
4. Identify objects modified during the capture window.
5. Run incremental capture/reconciliation for deltas.
6. Document consistency boundaries per source.

Never assume REST API collections form point-in-time transactional snapshots across endpoints. Without point-in-time guarantees, run a reconciliation step.

### 16.2. Reconciling Events Between Source and Destination

Suppose a PR merges mid-export:
- Page 1 is read before merge.
- PR changes state.
- Later page is read after merge.
- Snapshot holds mixed timestamps across pages.

Mitigation:
- Store snapshot timestamps and PR IDs/states.
- Re-fetch records changed within the window.
- Reconcile merge commit SHAs.
- Never double-count one PR across two states as two separate PRs.
- Keep audit evidence where exact historical views cannot be reconstructed.

## 17. Testing Repository Transfers and Workspace Migrations

### 17.1. Repository Ownership Transfer

Atlassian docs state repository transfers:
- Move a repository to a new owner/workspace once the destination accepts.
- Preserve commit history, issue tracker, and wiki per documented scope.
- Update the server repository URL.
- **Drop old access groups** without auto-inheriting destination default access groups; permissions must be reconfigured.

Post-transfer, verify:
1. Repo appears in the destination workspace/project.
2. Repo slug/URL and clone remotes updated.
3. Commit refs, tags, and default branch match.
4. User/group access re-granted cleanly; no unintended legacy groups remain.
5. Project-level branch restrictions, merge strategies, reviewers, and access keys reconciled.
6. LFS limitations: repos with LFS files cannot transfer directly per docs.
7. PRs/issues/wikis/attachments and preserved metadata reconciled per feature rather than assumed from commit history.

### 17.2. Workspace-to-Workspace Migration

Atlassian's migration guide lists steps after creating the destination workspace:
- Recreate projects.
- Transfer repos and accept transfers.
- Create groups/users and grant access.
- Recreate deployment variables.
- Configure project settings: access keys, branch restrictions, branching models, merge strategies, default reviewers.
- Configure workspace privacy/forking/access controls, SSH keys, runners, and workspace variables.
- Update remote URLs since workspace IDs may differ.

### 17.3. Migration Acceptance Checklist

| Check | Evidence |
| --- | --- |
| Project structure | Project keys/UUID mappings and repo memberships |
| Repo transfer | Owner accepted, destination URL |
| Git history | Refs, commit SHAs, fsck |
| Access groups | Positive/negative permission tests |
| Deployment variables | Secret references, recreate logs, health checks |
| Branch restrictions | Config diffs and push/merge negative tests |
| Default reviewers/merge strategy | UI/API snapshots and PR tests |
| Runners/SSH keys | Re-register/reissue and test jobs |
| LFS | OIDs/sizes/checksums and checkouts |
| Packages | Version/digest pull tests |
| Webhooks/OAuth | Endpoint/event/authorization tests |
| Local remotes | `git remote -v` updated |
| Audit | Change ticket, actors, timestamps, signoff |

Sources: [Migrate a Bitbucket Cloud workspace to another workspace](https://support.atlassian.com/bitbucket-cloud/kb/how-to-migrate-a-bitbucket-cloud-workspace-to-another-workspace/); [Transfer repository ownership](https://support.atlassian.com/bitbucket-cloud/docs/transfer-repository-ownership/).

## 18. Atlassian Cloud Snapshots and Team Backup Responsibility

Per Atlassian guidance updated **09/11/2026**:
- Atlassian takes **hourly snapshot backups** of repositories stored in AWS.
- Support can recover **core repository content within a 7-day window** from data loss, per published policy.
- Atlassian instructs customers to back up individual repos via **`git clone --mirror`**.

This **does not mean Atlassian gives customers a complete export of all workspace data**. Do not assume core repository snapshots include:
- All PR discussion/approval metadata.
- Workspace/project/repository permissions.
- Branch restrictions/merge checks.
- Pipeline/deployment variables and plaintext secrets.
- Webhooks/OAuth consumer secrets.
- Runner hosts/configs and cloud IAM.
- Packages/Downloads/wikis/attachments outside documented snapshot scope.
- Non-Bitbucket systems like Jira, registries, or cloud databases.

Upon corruption or data loss:
1. Preserve current state; stop actions that might overwrite data.
2. Identify affected repository, timestamp, and error scope.
3. Within the support window, open an Atlassian Support ticket early; do not wait past 7 days.
4. Check independent snapshots/mirrors and internal RPO.
5. Restore only into confirmed targets with approvals and rollback plans.
6. Verify integrity/completeness before reopening write permissions.

Source: [Atlassian — Backup Bitbucket Cloud Git repositories](https://support.atlassian.com/bitbucket-cloud/kb/backup-git-repositories/).

## 19. End-to-End Recovery Test Matrix

Use approved test repositories/workspaces, dummy data, and runners lacking production permissions.

| ID | Test | Expected Result | Evidence |
| --- | --- | --- | --- |
| **T01** | Count projects/repos vs. baseline | Counts and UUID mappings match or exceptions explained | Inventory diff |
| **T02** | REST pagination through all `next` | No skipped pages, no duplicate IDs | Page count, record count |
| **T03** | Git mirror refs | In-scope branches/tags/commit SHAs match | show-ref manifest |
| **T04** | `git fsck --full --strict` | No unexplained object errors | Saved log |
| **T05** | Check out critical commit | Working tree matches commit, build smoke test passes | Commit SHA, test output |
| **T06** | Git LFS fetch/check | OIDs and materialized binaries match | LFS list/checksums |
| **T07** | PR state/metadata sample | In-scope PR IDs/states/comments reconciled | PR export diff |
| **T08** | Read user clone | Succeeds on right repo | Test actor, timestamp |
| **T09** | Read user push | Rejected | CLI/API status |
| **T10** | Write user feature push | Succeeds per policy | Commit/ref |
| **T11** | Push to protected `main` | Blocked by branch rule | Denial evidence |
| **T12** | PR missing approval/build | Cannot merge if enforcement configured | PR test record |
| **T13** | Webhook event | Receiver verifies and processes cleanly | Delivery ID, consumer log |
| **T14** | Pipeline test | Right runner, variables, and artifact | Run ID, artifact checksum |
| **T15** | Staging deployment | Health check passes without production secrets | Deployment ID |
| **T16** | Unprovisioned production variable | Fails safely; no false-green deploy | Pipeline failure evidence |
| **T17** | Package pull | Exact version/digest/checksum | Registry metadata |
| **T18** | Repo transfer access groups | Old groups dropped; new permissions accurate | ACL diff |
| **T19** | Workspace migration settings | Branch/merge/runner/variables recreated | Config diff |
| **T20** | RPO/RTO measurement | Meets target or gap has assigned owner | Timeline |
| **T21** | Backup archive checksum | Post-copy SHA-256 unchanged | Checksum manifest |
| **T22** | Negative out-of-scope access | Cannot read/write unauthorized resources | Denial evidence |

**Never use production for T09/T11/T12/T16.** Denial test cases belong on test repositories; never force-push or intentionally corrupt real data.

## 20. Recovery Drill Procedure

### 20.1. Preparation

1. Select owner-approved test workspace/repository.
2. Create baseline with snapshot ID, timestamp, and inventory.
3. Capture Git mirror and LFS backup in an approved vault.
4. Save paginated API exports.
5. Save configuration manifests, secret references, and runbooks.
6. Define RPO/RTO and acceptance criteria.
7. Issue read-only test credentials isolated from production.
8. Assign observers and incident/change tickets.

### 20.2. Executing the Restore

1. Create target test workspace/repository.
2. Restore Git refs and verify object integrity.
3. Restore LFS objects and verify binary contents.
4. Recreate projects, access groups, and repository permissions.
5. Recreate branch restrictions/merge checks.
6. Provision pipeline variables from secret manager; never paste secrets into docs.
7. Re-register test runners and integrations.
8. Restore packages/artifacts per verified digests.
9. Run matrix T01–T22 within relevant scope.
10. Log duration per step and all discrepancies.

### 20.3. Evaluation and Closure

- Calculate percentage of records/refs/objects restored vs. baseline.
- Log integrity errors, missing data, and permission gaps.
- Distinguish **critical failures** from **minor metadata gaps**.
- Assess actual RPO/RTO.
- Assign owners and deadlines to every gap.
- Security/Platform/Repository owners sign off acceptance.
- Reopen writes/merges/deployments only per go/no-go decision.
- Schedule the next drill and update runbooks.

## 21. Discrepancy Classification and Acceptance Decisions

| Severity | Examples | Decision |
| --- | --- | --- |
| **Critical** | Lost release commit, production LFS model, production branch rule, overly broad credential/permission | **No-go**; remediate and retest |
| **High** | Missing deployment variable, required runner, release webhook, or package digest | No-go for dependent flows; unaffected flows may open with approval |
| **Medium** | Some old PR comments missing yet alternative archived evidence exists | Owner/compliance review; log exception |
| **Low** | Rebuildable caches/build artifacts | Acceptable if rebuild succeeds and RTO met |
| **Unknown** | Unverified LFS/PR/secret/permission scope | Do not auto-pass; run follow-up survey |

### 21.1. Minimum Acceptance Criteria

A recovery test receives **PASS** only when:
- Scope is defined and baselined.
- All in-scope critical assets reconcile cleanly.
- Zero unexplained integrity errors.
- Missing data/permissions/settings are documented explicitly.
- Positive and negative access tests pass.
- Branch/merge/CI/deployment controls verified.
- RPO/RTO measured and met, or exceptions approved by owners.
- Evidence is auditable and secret-free.
- Signed off by owners and authorized approvers.

**Never hide a missing P0 asset behind an aggregate percentage.** Even if 99.9% of objects exist, missing a production release tag or branch protection can still fail recovery.

## 22. Common Troubleshooting

| Symptom | Possible Cause | Inspection |
| --- | --- | --- |
| Mirror clone missing branch | Different snapshot timestamp or ref unadvertised/out of scope | Compare ls-remote, show-ref, baseline refs |
| `git fsck` reports object error | Incomplete/corrupt backup or repo issue | Repeat on another copy, compare snapshots, open Support case |
| `git fsck` reports dangling objects | Objects unreachable from refs | Assess per policy; do not assume corruption automatically |
| Commit SHA right yet checkout lacks binaries | Git LFS objects unbacked up | `git lfs ls-files --all`, fetch/check, and checksums |
| LFS transfer fails | Bitbucket Cloud blocks transferring repos with LFS | Use clone/fetch/push LFS workaround per docs |
| API export stops at 100 records | Did not follow `next` pagination | Loop until `next` is absent |
| API counts differ from UI | Different permissions/filters/states/pagination or snapshot drift | Normalize scope, timestamp, query, and account |
| API 403 | Credential lacks scope/permissions | Inspect actor and endpoint scopes |
| API 429 | Rate limiting | Backoff/jitter, checkpoints, reduce concurrency |
| PR counts match yet comments missing | Exported PR collection only without activity/comments | Query sub-endpoints and note limits |
| New repo has code yet devs cannot clone | Access groups dropped/permissions missing | Re-grant groups/roles and run negative/positive tests |
| Pipeline YAML intact yet deploy fails | Missing vars, runner, environment, or IAM | Recreate config/secret refs and test staging |
| Cannot copy secret from UI | Secured variables do not export plaintext | Reissue from secret manager |
| Webhook exists yet events do not arrive | Wrong endpoint, secret, TLS, allowlist, or event config | Test delivery and inspect receiver |
| Artifact pulls wrong digest | Mutable tag or unreplicated package | Pull by digest and match release manifest |
| RTO exceeds target | Slow export/restore, large LFS, unprepared runners/perms | Measure per step, optimize, drill again |
| Tests pass yet production fails | Test environment unrepresentative or external dependencies differ | Compare environments/identities/networks and acceptance scope |
| Backup script captured partial repos | Unhandled API pagination or missing permissions | Inspect page logs, scopes, and inventory reconciliation |

## 23. Practice Exercise: Recovering Payments API

### 23.1. Context

Workspace **acme-eng** holds repository **payments-api**:
- Main branch **main** and release tags **v2.3.0**, **v2.4.0**.
- Uses Git LFS for large model files.
- PRs require reviews and passing builds.
- Bitbucket Pipelines uses deployment environments **staging** and **production**.
- Self-hosted Linux Docker runner executes integration tests.
- Webhooks send PR events to Jira and dashboards.
- Docker package **crg.apkg.io/acme-eng/payments-api** holds released versions.

The Platform team receives a backup snapshot and Git mirror and must prove safe recovery into a test workspace.

### 23.2. Tasks

1. Record baseline: workspace/repo UUIDs, default branch, refs, tags, PR counts, variables, runners, hooks, package digests.
2. Classify in/out/unknown scope and criticality.
3. Verify mirror via `show-ref`, `rev-parse`, `fsck --full --strict`.
4. Check out release commit `v2.4.0` and run smoke build/tests.
5. List Git LFS OIDs, `fetch --all`, and verify real binaries by checksum.
6. Export projects/repos/PRs/webhooks via REST API following all `next` links.
7. Reconcile counts/IDs; catch duplicates, missing records, and permission errors.
8. Create test target repo; restore refs/LFS.
9. Grant Read/Write/Admin to test identities per matrix.
10. Create branch restrictions and merge checks; test denial cases.
11. Recreate pipeline variables using test secrets, never production secrets.
12. Re-register test runner and verify labels/scope/network.
13. Create test webhook receiver; verify events/idempotency.
14. Pull package versions by digest and run smoke tests.
15. Measure backup/restore/first-passing-test durations to compute RPO/RTO.
16. Produce pass/fail/exception report and go/no-go recommendation.
17. Clean up test credentials per procedure; retain secret-free evidence.

### 23.3. Passing Criteria

| Criterion | Outcome |
| --- | --- |
| Git refs | In-scope refs/commit IDs match baseline |
| Git integrity | Zero unexplained object errors |
| LFS | OIDs, sizes, binary checksums, and checkouts match |
| API completeness | Zero missed pages/records in scope |
| PR evidence | Counts/states/metadata reconciled; gaps noted clearly |
| Permissions | Read/Write/Admin accurate; negative tests blocked |
| Branch/merge | Protected branches and checks active |
| Pipelines | Builds/tests pass using recreated configs/runners |
| Secrets | Zero values leaked; sourced from test secret store |
| Webhooks | Events reach exact endpoint; duplicates handled |
| Packages | Digests/versions accurate and pullable |
| RPO/RTO | Measured and within target, or exceptions approved |
| Acceptance | Evidence, owners, signoff, and go/no-go decision recorded |

## 24. Recovery Testing and Completeness Verification Checklist

**Baseline**
- [ ] Snapshot ID, UTC timestamp, workspace/repo UUIDs, and scope clear.
- [ ] Project/repo lists reconciled.
- [ ] Git refs, commit SHAs, tags, and default branches recorded.
- [ ] PR counts by state, review evidence, and timeframes defined.
- [ ] Permissions, branch rules, and merge checks snapshotted.
- [ ] Pipelines, variables, deployments, runners, and integrations inventoried.
- [ ] Packages, Downloads, LFS, and external dependencies have owners.

**Git/LFS**
- [ ] Git mirror created and verified via `show-ref`/`fsck`.
- [ ] Source/destination refs reconciled.
- [ ] Critical commits checked out and smoke tests pass.
- [ ] LFS objects fetched and verified separately.
- [ ] Pointer files never mistaken for restored binaries.
- [ ] Backup archives carry checksums and integrity evidence.

**API and Metadata**
- [ ] REST API export holds sufficient read permissions.
- [ ] Followed `next` through complete pagination.
- [ ] Zero skipped error pages or duplicate IDs.
- [ ] Counts reconciled against baseline/UI/owner reports.
- [ ] PR comments/activities and metadata limits explicitly recorded.
- [ ] Snapshot window and mid-capture mutations reconciled.

**Permissions and CI/CD**
- [ ] Read/Write/Admin users tested.
- [ ] Protected branch push/merge tests blocked accurately.
- [ ] Merge checks verified per plan/enforcement.
- [ ] Deployment variables re-provisioned from secret manager.
- [ ] Runner labels/scopes/hosts verified.
- [ ] Pipeline tests pass; production untouched outside approvals.
- [ ] Webhook/OAuth/Jira integrations tested end-to-end.
- [ ] Package digests/versions verified.

**Acceptance**
- [ ] RPO/RTO measured, not guessed.
- [ ] All critical assets pass.
- [ ] Unknown/missing data assigned owners and decisions.
- [ ] Zero secrets in logs/evidence.
- [ ] Positive/negative tests and restore drill completed.
- [ ] Signoff, rollback/cutover plan, and next drill date recorded.

## 25. Atlassian References

1. [Backup Bitbucket Cloud Git repositories](https://support.atlassian.com/bitbucket-cloud/kb/backup-git-repositories/) — Git mirrors, hourly snapshots, and 7-day core repository recovery support window; updated 09/11/2026.
2. [The Bitbucket Cloud REST API — Pagination](https://developer.atlassian.com/cloud/bitbucket/rest/intro/#pagination) — `next`, `values`, optional `size` responses, and traversing full collections.
3. [Current limitations for Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/current-limitations-for-git-lfs-with-bitbucket/) — LFS repositories cannot transfer directly, plus clone/fetch/push workaround.
4. [Use Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/) — pointer/object storage and Git LFS usage.
5. [Migrate a Bitbucket Cloud workspace to another workspace](https://support.atlassian.com/bitbucket-cloud/kb/how-to-migrate-a-bitbucket-cloud-workspace-to-another-workspace/) — projects, repo transfers, deployment variables, permissions, settings, and runners needing recreation.
6. [Transfer repository ownership](https://support.atlassian.com/bitbucket-cloud/docs/transfer-repository-ownership/) — data carried on transfer, URL changes, and dropped access groups.
7. [Bitbucket Cloud REST API — Pullrequests](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/) — PR list, details, and activity resources.
8. [Bitbucket Cloud REST API — Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/) — repository metadata and related operations.
9. [Bitbucket Cloud REST API — Branch restrictions](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-branch-restrictions/) — inspecting branch restrictions.
10. [Bitbucket Cloud REST API — Pipelines](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pipelines/) — pipeline configuration, variables, and execution resources.
11. [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/) — workspace/repository/deployment variables and secured secrets.
12. [Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/) — deployment environments, permissions, and environment variables.
13. [Bitbucket Cloud REST API — Webhooks](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-webhooks/) — webhook configuration/events.
14. [Bitbucket Cloud — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/) — merge policies and reviewer configuration.
15. [Bitbucket Cloud — Packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/) — package versions, registries, and access.

## 26. Key Takeaways

**Recovery testing must prove data completeness and proper permissioned operation, not merely that a backup script succeeded.** Establish baselines with timestamps/UUIDs, check Git refs and object integrity, verify LFS binaries separately, exhaust API pagination, reconcile PR/review metadata, and recreate branch restrictions, permissions, Pipelines, deployment variables, runners, webhooks, and package digests. Combine **manifests + checksums + functional tests** to verify both content and usability; count matches alone are insufficient. Measure RPO/RTO, explicitly document non-exportable/non-restorable data limits, and grant acceptance only once critical assets pass positive/negative tests. **A restore only truly passes when the team can resume cloning, reviewing, building, and releasing safely per approved policies, backed by auditable evidence.**
