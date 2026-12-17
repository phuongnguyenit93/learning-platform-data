# Tracing Packages to Pipelines and Assessing Impact Before Deletion in Bitbucket Cloud

When a team releases a library or container image from Bitbucket Cloud, seeing a package named `orders-api` with tag `v2.4.1` only answers **"what package is stored?"** To decide whether the package is trustworthy or safe to delete, the team also needs to know **which repository owns it**, **which pipeline published it**, **which commit/PR produced it**, **which exact artifact was consumed**, **which systems still depend on it**, and **whether a rollback path still exists**.

This lesson belongs to the **Packages and Releases** chapter of the **COLLABORATION_BITBUCKET** module. This skill connects workspaces, Git repositories, permissions, branches, pull requests, code reviews, and merge checks with Bitbucket Pipelines, runners, webhooks, and release operations. The focus is **tracing package version provenance and assessing impact prior to deletion**, not executing production package deletions.

> **Scope:** **Bitbucket Cloud Packages / package registry**. Atlassian supports types including container (OCI/Docker), Maven, npm, NuGet, and PyPI; version behavior, tags, and deletion UIs can vary across types. Workspace names, repositories, build numbers, versions, and hashes below are hypothetical. Never run publish/delete operations on real resources without authorization and approval.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **package**, **package version**, **container image/tag/digest**, **Git tag**, **Pipelines artifact**, and **Deployment**.
2. Locate packages on **Packages** pages at the workspace, project, or repository level and identify the linked repository.
3. Trace from a **package version** to its **publishing pipeline** when using Bitbucket's **native Pipelines authentication**.
4. Extract **commit SHA, branch/tag, build number, logs, build status, pull request, and review info** from the pipeline.
5. Cross-check versions/tags against **digests or checksums** to verify the exact binary/image, not just the label.
6. Distinguish **Read / Write / Admin** permissions, **Internal** package read access, and **immutable container tags** protection.
7. Build an **impact matrix** comparing deletion of a single version/tag against deleting an entire package.
8. Check downstream dependents: CI, other repositories, deployments, clusters, runtime environments, registry caches, and rollback plans.
9. Understand why deletion can be **permanent for a version/tag name** yet **not immediately reclaim storage**.
10. Draft a KEEP / DEPRECATE / DELETE proposal backed by evidence and remediation steps without executing unapproved destructive actions.

## 2. What Is the Package Registry and Where Does It Live?

Bitbucket Cloud Packages provides a **workspace-level registry** where each package is **linked to a specific repository** to inherit permission policies. Users can view Packages lists from:

- **Workspace → Packages**: workspace packages visible to the current account.
- **Project → Packages**: packages belonging to repositories associated with the project.
- **Repository → Packages**: packages linked directly to the currently open repository.

From the list, select the **package name**, then select a **version** (or **container tag**) to inspect details. UI layouts and fields can differ by registry type.

### Distinguishing Resources

| Object | Hypothetical Example | Purpose | Consequence of Accidental Deletion |
| --- | --- | --- | --- |
| **Git repository** | `acme-dev/orders-api` | Source code, PRs, Git history, and Pipelines config. | Does not equate to deleting the package; deleting the repo has separate impacts on linked packages. |
| **Git tag** | `v2.4.1` | Reference to a commit in Git. | Deleting a Git tag does not delete the image/package version in the registry. |
| **Pipeline run** | Build `#418`, commit `a1b2c3d` | Build/test/publish execution. | Rerunning does not automatically restore a deleted version. |
| **Pipeline artifact** | `dist/app.tgz` | File passed between steps or downloaded from a build. | Has its own retention limit; not a package registry version. |
| **Package** | npm `@acme/order-client` | Common package name holding multiple versions. | Deleting the **entire package** removes every version. |
| **Package version** | `@acme/order-client@2.4.1` | Specific version installable by other systems. | Future installs of that exact version will fail. |
| **Container image** | `crg.apkg.io/acme-dev/orders-api` | Image repository holding multiple tags/manifests. | Deleting the image removes all tags attached to it. |
| **Container tag** | `v2.4.1` or `prod` | Label pointing to a manifest/digest. | Pulling by that tag breaks after deletion; tags can shift unless protected. |
| **Image digest** | `sha256:...` | Exact manifest content inside the registry. | Requires knowing the reference and retention window; do not confuse with tags. |
| **Deployment** | Production #510 | Action shipping an artifact to an environment. | Does not itself serve as artifact storage for rollbacks. |

**Key takeaway:** "I still have Git tag `v2.4.1`" **does not prove** the registry still holds the matching package version or image. "I still have the Docker image in a node's cache" also **does not prove** anyone else can pull the image from the registry.

## 3. Source-to-Runtime Traceability Model

A complete software supply chain looks like:

```mermaid
flowchart TD
    A["Jira issue / change request"] --> B["Commit SHA + PR"]
    B --> C["Review + merge checks + testing"]
    C --> D["Bitbucket Pipelines run"]
    D --> E["Publish via native Pipelines authentication"]
    E --> F["Bitbucket Packages: package version/tag"]
    F --> G["Package details: publishing pipeline link"]
    D --> H["Build logs + test/scan results"]
    F --> I["Version, digest/checksum, metadata"]
    I --> J["Consumers: CI, apps, runtimes, deployments"]
    J --> K["Production/Staging and rollback dependencies"]
    G --> L["DELETE or KEEP proposal"]
    H --> L
    K --> L
```

The **package version → pipeline** link is a conditional Bitbucket feature, not an automatic guarantee for **every** package uploaded from every source. If pushed from a developer laptop, a custom script using an Atlassian API token, or an external system outside **native Bitbucket Pipelines authentication**, the "Published by pipeline" link may **not appear**; in that case rely on team-maintained provenance records.

### Four Layers of Evidence

1. **Identity:** workspace, package type/name, linked repository, version/tag/digest.
2. **Origin:** publisher and Pipelines run; commit SHA, source ref, PR, build number.
3. **Validation:** tests, scans, build status, image/package digest, reviewers, and approvals.
4. **Usage:** consumer dependencies, deployments, release notes, live runtime, and rollback plan.

Only with adequate evidence across these layers can **safe deletion** be assessed.

## 4. How to Locate and Verify a Specific Package

**Hypothetical scenario:** An operator asks to delete `orders-api:v2.3.0` to save storage. Never search by package name alone and delete immediately; the same name can exist in multiple workspaces or repositories.

### UI Inspection Process

1. Confirm the **workspace** (`acme-dev`) and **linked repository** (`orders-api`) from the request.
2. Open **Packages** at the workspace or repository level.
3. Filter/select the exact **package type**, e.g., **Container**; never confuse it with an identically named npm package.
4. Select the **package name** and open **versions/tags**.
5. Confirm the **exact version/tag**, publish date, size, visibility, and available metadata.
6. Click the version/tag to open its **detail page**; record the link, digest/version identifier, and **publishing pipeline link** if shown.
7. Record the **repository UUID** if your organization needs an immutable identifier rather than relying solely on slugs.
8. **Do not click Delete yet**, even if you hold Write/Admin permissions.

### Identity Recording Table

| Field | Hypothetical Value | Evidence Source |
| --- | --- | --- |
| Workspace | `acme-dev` | URL and workspace Packages. |
| Linked repository | `orders-api` | Package details. |
| Package type | Container | Registry type. |
| Image/package name | `orders-api` | Package list/details. |
| Tag under review | `v2.3.0` | Image tags list. |
| Digest | `sha256:8aa...` | Verified image/registry tooling details; never fabricate. |
| Publish time | `2026-10-15T09:20:00Z` | Verified metadata/logs. |
| Publishing pipeline | Build `#418` (if present) | Link on version/tag page. |
| Runtime consumers | Unverified | Deployment/infra/config inventory. |

**Note:** URLs and digests above are illustrative. Never copy hypothetical values into real audit records.

## 5. Tracing from a Package Version to Its Bitbucket Pipeline

Atlassian confirms: **when a package is published via Bitbucket Pipelines using native Pipelines authentication**, the package version page can display the **publishing pipeline**. This is a built-in traceability feature that saves operators from guessing from tag names.

### Step-by-Step Walkthrough

1. Open **Packages → package → version/tag**.
2. Look for the **pipeline link / publishing pipeline** on the detail page if available.
3. Follow that link to **Pipelines → pipeline result view**.
4. Record **build number**, **pipeline UUID** if available, timestamp, actor/trigger, and branch or tag.
5. Cross-check the pipeline's **commit SHA** with the Git commit, PR, and associated reviews.
6. Open the **publish step** to confirm the upload script/logs succeeded, the target registry, and the version/tag name.
7. Open **test/build/scan** steps of **that same run/commit**, distinguishing Passed from Skipped/Failed.
8. Inspect the **artifact digest/checksum** from the registry and match it against deployment records.
9. If linked to a PR/issue, open the PR to inspect approvals, discussions, merge checks, and issue keys.
10. Save permalinks to the package version, pipeline run, commit/PR, and release/deployment record in the assessment ticket.

### What If No Publishing Pipeline Link Appears?

This **does not prove the package was forged or does not belong to Bitbucket**. Possible reasons:

- Pushed from a developer machine, another CI system, or an external script.
- The pipeline used a different credential rather than **native Pipelines authentication**.
- The viewer lacks visibility permissions, or the UI/package type does not expose the expected metadata.
- Publishing failed to complete or metadata has not surfaced yet; some registries have a brief UI indexing delay after push.

**How to handle:** Record "**pipeline provenance unverified**"; trace via registry push logs, build logs, release manifests, artifact checksums, and owners. Never assume a commit SHA solely from the version string `v2.3.0`.

## 6. Native Pipelines Authentication and Its Limits

Bitbucket Cloud Pipelines injects two variables for the package registry:

- `BITBUCKET_PACKAGES_USERNAME`
- `BITBUCKET_PACKAGES_TOKEN`

Per Atlassian, these credentials **have permissions only for packages linked to the same repository running the pipeline**. They simplify publishing/consuming within the pipeline and allow Bitbucket to record **package-version provenance** from the integrated publish flow.

### Do Not Confuse with Other Token Types

| Auth Method | Purpose | Traceability Note |
| --- | --- | --- |
| **Native Pipelines package credentials** | Publish/consume same-repo packages. | Atlassian can show a link to the publishing pipeline on the version. |
| **Atlassian API token** | Used by package managers locally/in automation per scopes. | Does not show a publishing pipeline link by default. |
| **OAuth/API token for REST** | Call authorized REST endpoints. | Does not substitute for package manager registry logins. |
| **Docker credentials or cached logins** | Pull/push OCI images per permissions. | Insufficient alone to prove an image came from a specific pipeline. |
| **Git SSH keys** | Authenticate Git operations. | Do not grant package registry permissions. |

For Atlassian API tokens targeting the registry, docs require scopes such as `read:package:bitbucket` to read/consume, adding `write:package:bitbucket` when publishing. Users must also hold an **appropriate repository role**.

**Security:** Never print either package credential variable, never store them in artifacts/logs, and never post them in PRs or Slack. Use the Bitbucket-injected variables inside Pipelines and never hardcode passwords in YAML.

## 7. Example: Publishing a Traceable Container Image

**Illustrative** example for sandbox repo `acme-dev/orders-api`, assuming the container package is pre-created and linked to the right repo, publish permissions exist, and a valid `Dockerfile` and Pipelines Docker service are configured. Image/tag names and scripts require team review.

```yaml
image: atlassian/default-image:4

pipelines:
  tags:
    'v*':
      - step:
          name: Build and publish OCI image
          services:
            - docker
          script:
            - test -n "$BITBUCKET_PACKAGES_USERNAME"
            - test -n "$BITBUCKET_PACKAGES_TOKEN"
            - echo "$BITBUCKET_PACKAGES_TOKEN" | docker login crg.apkg.io --username "$BITBUCKET_PACKAGES_USERNAME" --password-stdin
            - IMAGE="crg.apkg.io/${BITBUCKET_WORKSPACE}/orders-api:${BITBUCKET_TAG}"
            - docker build --label "org.opencontainers.image.revision=$BITBUCKET_COMMIT" --tag "$IMAGE" .
            - docker push "$IMAGE"
            - echo "Image published; verify actual digest in registry and logs"
```

**Explanation:**

1. `'v*'` is a **Git tag selector**; only matching pushed tags trigger this pipeline.
2. The image reference belongs to the **workspace** on `crg.apkg.io` and the repo-linked package.
3. `--password-stdin` keeps tokens out of Docker CLI arguments/logs; this lowers leak risk but does not replace runner and credential security.
4. The build adds OCI label `org.opencontainers.image.revision` holding the commit SHA to aid traceability.
5. Only after `docker push` succeeds can you inspect the package tag in the registry. Still open **Package version/tag details** to confirm the pipeline link and digest.
6. Container tags are **mutable by default**; subsequent pushes can overwrite the same tag with a different digest unless protection is configured.
7. A tag-triggered pipeline **does not automatically prove** the commit passed code review or is approved for production deployment.

For reproducible packages, real workflows also require **dependency locking, pinned base images, vulnerability scanning, SBOMs, artifact signing/attestation, tests, and approved releases**. The sample commands do not generate those controls automatically. Never run without authorization and a test environment.

### When Authentication or Provenance Behaves Unexpectedly

- If `docker login` fails: verify tokens apply to the **linked repository**; never log credentials.
- If `docker push` returns permission denied: check scopes, Write role, and whether the package was pre-created/linked.
- If the image appears without a pipeline link: verify native credentials were actually used, then check logs and package version details.
- If the Pipeline is green yet the image is missing: inspect registry, workspace slug, tag, publish step logs, and UI indexing delay.
- If the tag already exists: check immutable rules; never overwrite a release tag as a "quick fix."

## 8. Tags, Versions, Digests, and Checksums: Which Identifies the Exact Artifact?

A name like `v2.4.1` can exist simultaneously across multiple systems:

```text
Git tag:                 refs/tags/v2.4.1
npm version:             @acme/order-client@2.4.1
OCI container tag:       crg.apkg.io/acme-dev/orders-api:v2.4.1
OCI manifest digest:     sha256:<digest>
Pipeline build number:   #418
Commit SHA:              a1b2c3d...
```

These values carry **different meanings**. They relate to one another only when the team maintains verified publishing and provenance tracking.

### Evaluating Trust Levels

| Indicator | What Does It Prove? | What Is Still Missing? |
| --- | --- | --- |
| **Git tag** | A Git reference pointing to the tagged commit. | Does not prove a package was published or built from that commit. |
| **Package version** | The registry holds an entry with that version name at check time. | Does not prove origin, integrity, or active consumers. |
| **Container tag** | The tag name currently points to a manifest. | Tag can point to a different digest if mutable. |
| **Manifest digest / package checksum** | Identifies hashed bytes under that algorithm. | Does not confirm who published it, whether it was reviewed, or if it is secure. |
| **Publishing pipeline link** | Automation origin recorded by Bitbucket via native auth. | Still need to check tests, commit, push logs, digest, and permissions. |
| **Signature / attestation** | Can attest origin or build properties when verified. | Depends on signer, trust policy, and verifier validation. |
| **Deployment record** | A deployment process logged a version/commit. | Does not prove the live runtime is currently pulling/running that artifact. |

**Key example:** If `prod` is a mutable tag, an earlier deployment using `prod` may run digest A while the next pull fetches digest B. When evaluating deletion impact or rollbacks, **compare digests** rather than assuming `prod` always refers to the same image.

## 9. Immutable Container Tags and Deletion Capabilities

Atlassian provides **immutable tags** for the **Bitbucket Packages container registry**. Workspace admins can choose **protect no tags**, **protect all**, or **protect a rule-matched subset**. Rules apply only to the container registry and do not protect Maven, npm, NuGet, or PyPI by default.

When a tag matches an immutable policy:

- After the first push, the tag **cannot be overwritten** with a different digest.
- Tag deletion is **blocked for non-workspace-admins**.
- Workspace admins can still act within their authority; this is **not** a guarantee that a tag persists forever.
- Rules can affect **multiple images across the same workspace**; rule edits require evaluating existing workflows.

### Primary Uses

| Tag Type | Risk If Mutable | Control |
| --- | --- | --- |
| `v2.4.1` | Overwriting a verified release. | Enforce immutability per release policy. |
| `production` | Someone pushes a new tag and future pulls run a new digest. | Consider immutability or deploy by approved digest/manifest. |
| `latest` | Can always shift to new content by convention. | Never use as immutable artifact proof; pin digests for production. |
| `rc-*` | Shifting candidates hinder reproducible testing. | Separate policy between release candidates and final releases. |

**Key point:** Immutable tags curb **unauthorized overwrites/deletions**, yet you still must inspect linked packages, registry permissions, build provenance, and deployment retention. Never rely solely on immutability to skip reviews.

## 10. Deletion Permissions: Single Version vs. Entire Package

Per Atlassian documentation, package registries inherit permissions from linked repositories.

| Role | Typical Package Permissions | Boundaries to Remember |
| --- | --- | --- |
| **Read** | Read/install/pull accessible packages. | Insufficient to publish or delete. |
| **Write** | Publish package versions; can **delete versions** or container **tags**. | Does not grant permission to delete an entire package. |
| **Admin** | Create repo-linked packages, manage settings, and **delete entire packages**. | Deleting an entire package impacts all versions/tags. |
| **Workspace admin** | Manages workspace-level immutable container tag rules. | May hold special authority over immutable tag deletion; never skip change approval. |

Maven documentation further distinguishes **specific versions**, **base versions**, and the **entire package**. For Maven snapshots, deleting a base version can delete **multiple related snapshot builds**. Never assume identical UI deletion semantics across all registry types.

### Scope of Deletion Actions

| UI Action | Affected Entity | Primary Consequence |
| --- | --- | --- |
| **Delete version** (npm/PyPI/NuGet/Maven equivalent) | One selected version. | That version can no longer be installed from the registry. |
| **Delete Maven base version** | Base release/snapshot and child versions. | Can delete multiple builds within the snapshot group. |
| **Delete container tag** | One image tag. | Cannot pull **by that tag**; underlying data/layers may still be referenced by other tags. |
| **Delete container image** | The image and **all its tags**. | Any consumer pulling by any tag of that image breaks. |
| **Delete package** (other registries) | The package and **all versions**. | Far broader blast radius than single-version deletion. |
| **Delete Git tag** | Reference in the Git repository. | Does not delete artifacts/packages from the registry. |

There is no guaranteed universal "undo" for registry deletions. Per Atlassian, deleting an npm/PyPI/Maven package version **permanently deletes it from Bitbucket Cloud**, making it uninstallable. For containers, deleting a tag/image likewise breaks pulls referencing it. **Never treat a successful `docker pull` from cache as proof the registry can recover deleted items.**

## 11. Why Check Impact Before Deleting?

A package can be depended upon by multiple branches, applications, services, and systems external to Bitbucket:

```mermaid
flowchart LR
    P["Package/tag considered for deletion"] --> A["Current CI builds"]
    P --> B["Lockfiles on older support branches"]
    P --> C["Production/Staging runtimes"]
    P --> D["Rollback / disaster recovery"]
    P --> E["Internal SDK users"]
    P --> F["Scheduled jobs / IaC / scripts"]
    P --> G["External artifact stores and caches"]
```

If a package version is deleted:

- **Fresh installs** in CI or developer machines fail when lockfiles pin that exact version.
- **Builds from older commits** stop being reproducible even when Git history remains intact.
- **Scale-ups/restarts/rollouts** in production may try pulling a tag that no longer exists.
- **Rollbacks** to an older release can fail because the registry removed the matching package.
- **Currently running** workloads may continue temporarily via cached images/dependencies; this **does not guarantee future restarts** will succeed.
- Consumers in other repositories granted **Internal** access or Read tokens may rely on the package without the owning team immediately noticing.

### Impact Analysis by Ecosystem

| Type | Typical Consumers | Where to Check |
| --- | --- | --- |
| **npm** | Frontends, Node.js services, CLI packages. | `package.json`, lockfiles, registry configs, workflows, and active support branches. |
| **PyPI** | Python apps/jobs, notebooks, ML pipelines. | `requirements*.txt`, `pyproject.toml`, lockfiles, and image builds. |
| **Maven** | Java/Kotlin services, plugins, builds. | `pom.xml`, Gradle build scripts, settings, and snapshot policies. |
| **NuGet** | .NET apps, tools, shared libraries. | `.csproj`, `packages.lock.json`, `NuGet.Config`, and pipelines. |
| **Container** | Kubernetes/VM/compose, CI job images. | Deployment specs, Helm values, Terraform, image digests, and release manifests. |

**Never check only the default branch.** Maintenance release branches, hotfix branches, recovery workflows, and separate projects can still pin older versions.

## 12. Pre-Deletion Impact Assessment Process

This is a **read-only / evidence-gathering** process executed before any Delete operation.

### Step 1 — Identify the Exact Target

Record workspace, package type/name, linked repository, exact version/tag/digest, and requester. Open the detail page and copy the URL **from the UI**. Never guess from similar names or `latest`.

### Step 2 — Trace Origin

Open the publishing pipeline link if visible. Record build number, commit SHA, timestamp, initiator, steps, and test/scan results. If missing, gather provenance from build logs and release metadata; mark missing fields **unverified**.

### Step 3 — Check Where the Package Is Used

Cross-check deployment history, environments, and runtime digests; search for references across lockfiles, IaC, manifests, CI templates, scheduled jobs, release scripts, and **repositories with read access**. For Internal packages, include consumers outside the linked repository.

### Step 4 — Analyze Recovery Paths

Identify **last known good**, older releases still eligible for rollback, retention policies, and official artifact backups. Ask: "If systems must redeploy this version after deletion, is there a verified and authorized artifact source available?"

### Step 5 — Evaluate Alternatives

If a version has a security flaw, is a tested replacement version available alongside a migration/rollback plan? If an image simply carries an old tag, will deleting the tag orphan the only digest a consumer needs? Can we **deprecate and migrate consumers** first instead of deleting immediately?

### Step 6 — Determine Permissions, Approvals, and Timing

Only designated operators with appropriate Write/Admin permissions may execute per policy; for immutable tags, verify workspace admin involvement and change control. Pick a maintenance window if CI/runtime disruption is possible.

### Step 7 — Decision

Record one of:

- **KEEP:** active consumers or critical rollback dependencies remain; insufficient evidence.
- **DEPRECATE / MIGRATE:** usage can be phased out; notify and update consumers first.
- **DELETE CANDIDATE:** proven zero needed dependencies, with approvals and verified recovery/retention evidence.

### Step 8 — Post-Change Verification (Once Approved)

Once an authorized operator **executes an approved deletion via proper workflow**, verify registry behavior, CI dependency installs, sandbox pulls/deployments, alerts, and change ticket logs. Never delete something just to "see what breaks."

## 13. Decision Matrix: KEEP / DEPRECATE / DELETE

| Scenario | Assessment | Recommended Pre-Approval Decision |
| --- | --- | --- |
| Package version is currently running in Production. | High risk; pulls/rollbacks could fail. | **KEEP**. |
| Package no longer on default branch yet still on maintenance branch. | Live dependency remains. | **KEEP**, plan migration. |
| Container tag `v1.0` points to the digest used by standard release rollbacks. | Loses recovery path. | **KEEP** until a verified replacement exists. |
| Version used solely in a closed sandbox, zero consumers, backed up and approved. | Lower risk, still requires confirmation. | **DELETE CANDIDATE**. |
| `latest` tag pointed to multiple digests over time. | Cannot infer artifact from tag name alone. | **INVESTIGATE**, pin digests/consumers first. |
| Immutable container tag protects a production release. | Deletion blocked by policy; release protection risk. | **KEEP**; changes require workspace admin and approval. |
| Package belongs to a retired repo yet workspace has Internal consumers. | Hidden cross-team consumers exist. | **DEPRECATE + inventory**; do not delete yet. |
| Package discovered to contain malware or leaked secrets. | High-priority security risk. | **ESCALATE incident**, quarantine/revoke per runbook; never casually delete and destroy evidence. |

For urgent security risks, organizational policy may require **halting distribution immediately** outside normal schedules. Preserving forensic evidence, rotating secrets, and coordinating with security/release managers are part of the decision—not skipping impact assessment.

## 14. Container Registry Specifics: Tags, Layers, and Storage

The container registry maps **tags to manifests**, and manifests to **blobs/layers**. Multiple images/tags can share layers. Therefore:

1. **Delete tag** removes the ability to pull by that deleted tag name.
2. A **manifest/digest** may still be referenced by another tag; never assume deleting one tag erases all blobs immediately.
3. Bitbucket runs **garbage collection** to reclaim unreferenced data; used storage **does not drop instantaneously**.
4. Atlassian notes the container registry **does not fully support every OCI API**, including direct `DELETE` API calls and tags APIs; use supported UI workflows for administration.
5. Deleting an **entire image** differs from deleting **one tag** and requires Admin rights.

### Illustrating Tag/Digest Relationships

```text
orders-api:v2.4.0  ──→ manifest digest A ──→ layers X,Y,Z
orders-api:stable  ──→ manifest digest A ──→ layers X,Y,Z
orders-api:v2.5.0  ──→ manifest digest B ──→ layers X,Y,W
```

If `v2.4.0` is deleted, `stable` can still point to digest A and layers X/Y/Z remain referenced. However, a script pulling **specifically by name** `orders-api:v2.4.0` will no longer succeed.

Never judge a deletion incomplete just because dashboard GB hasn't dropped right away; garbage collection and shared layers introduce lag. Nor should you delete a tag holding the only rollback manifest just to save an unmeasured amount of storage.

## 15. Impact of Deleting Repositories and Workspaces

This is a **different operation from deleting a package**, yet crucial during project cleanup:

- **Deleting a repository**: all packages **linked to that repository** become inaccessible. Atlassian notes package data may remain in the system for **up to 30 days**, during which **storage charges may continue** and image names cannot be reused.
- **Deleting a workspace**: packages in the workspace become inaccessible and may remain in the system for **up to 30 days**; documentation states no storage charges apply during this period.

**Up to 30 days is not a data recovery guarantee.** Never base backup plans on expecting to recover deleted packages, and never delete a repository expecting instant registry reclamation. Before deleting a repository/workspace, **inventory packages first** and align with admins on billing, retention, and consumers.

## 16. Evidence Checklist and Deletion Request Ticket

### Proposal-Only Ticket Template

```text
Change ticket:
Requested by:
Business owner:
Workspace:
Linked repository (+ UUID if needed):
Registry type:
Package name:
Version / base-version / tag:
Digest / checksum (if applicable):
Package details URL:
Publishing pipeline URL:
Pipeline build number / pipeline UUID:
Commit SHA / Git tag / PR:
Test / scan / approvals:
Current consumers:
  - CI / lockfiles:
  - Staging / Production:
  - Runtime digest / deployment:
  - Maintenance / rollback:
  - External or Internal access:
Alternative version and migration plan:
Backup / recovery provenance:
Delete scope proposed:
Required permissions and approvers:
Risk rating:
Decision: KEEP / DEPRECATE / DELETE CANDIDATE
Verification plan:
Rollback / incident plan:
Date of review:
```

If any field is missing, record **"unverified"**. Never guess approver names, commits, pipeline links, or digests.

### Provenance Verification Log Template

| Evidence | Source | Result / Link |
| --- | --- | --- |
| Exact package/version/tag | Packages details | ... |
| Linked repository | Package details + repo UI | ... |
| Publishing pipeline | Version details if native auth | ... |
| Build/commit/ref | Pipeline result | ... |
| Test and security checks | Pipeline steps / Code Insights | ... |
| Artifact digest/checksum | Verified registry/manifest | ... |
| Current deployment | Deployments dashboard + runtime | ... |
| Other consumers | Repo owners, dependency manifests, inventory | ... |
| Permissions and approval | Repository/workspace settings + change ticket | ... |

## 17. Troubleshooting Unclear Traceability or Deletion Issues

| Symptom | Possible Cause | Action to Take |
| --- | --- | --- |
| Package missing from repository Packages | Linked to another repo, missing permissions, or publish failed. | Open the right workspace/project; verify linked repo and permissions. |
| Version exists without pipeline link | Published outside native Pipelines auth or metadata unavailable. | Check publish logs and self-recorded provenance; mark unverified. |
| Pipeline succeeded yet tag/image missing | Script skipped publishing, wrong registry/workspace, or display lag. | Inspect step logs, package name, registry, and digest. |
| Container tag `v2.4.1` has different digest than yesterday | Tag was mutable and overwritten. | Compare digests, pipeline push events, and immutable policies. |
| Write user cannot delete entire package | Whole package requires Admin. | Request action from authorized role; never escalate casually. |
| Write user cannot delete immutable tag | Workspace rule protects the tag. | Check immutable policy and workspace admin; never bypass. |
| Storage stays high after deleting tag | Shared layers or GC still pending. | Review policy and wait for documented GC; never blindly delete other tags. |
| Old CI fails to install deleted version | Version no longer exists in registry. | Cross-check lockfiles/versions, notify owner, restore from verified backup if runbook allows. |
| Live deployment keeps running after image tag deletion | Image cached locally on nodes. | Assess impact on restarts/scaling/new pulls; never conclude deletion is safe. |
| Internal package used by team lacking repo access | Internal grants read access to workspace members. | Update cross-team/workspace dependency inventory. |
| Repository deleted yet storage charges persist | Up to 30-day retention under repo deletion policy. | Review inventory/billing and Atlassian guidance. |
| Old pipeline logs missing | Retention/permissions expired or pipeline data missing. | Check release manifests, checksums, SBOMs, external CI evidence; never fabricate provenance. |

## 18. Scenario Practice

**Sandbox context:** Workspace `acme-dev`, linked repository `orders-api`, container registry holds hypothetical image tags:

| Tag | Digest | Publishing Pipeline | Current Consumer |
| --- | --- | --- | --- |
| `v2.4.0` | `sha256:aaa...` | Build #401, commit `c111111` | Production rollback target |
| `v2.4.1` | `sha256:bbb...` | Build #418, commit `c222222` | Current Production |
| `stable` | `sha256:bbb...` | May be pointed by another pipeline | Release-branch deploy script |
| `v2.5.0-rc1` | `sha256:ccc...` | Build #432, commit `c333333` | QA Sandbox |

The organization wants to delete `v2.4.0` and `v2.5.0-rc1` to reduce storage.

### Part A — Tracing

1. For `v2.4.0`, open version/tag details and record pipeline link #401, commit, PR, and test steps (if real).
2. Use history/manifests to verify whether it remains a Production **rollback target**.
3. For `v2.5.0-rc1`, check all sandbox/CI/QA consumers, release schedule, and Internal access.
4. For `stable`, identify **which digest** it points to at check time rather than recording only the tag name.
5. Identify the requester's role: Read, Write, repo Admin, or workspace Admin.

### Part B — Decisions

- **`v2.4.0`:** should be **KEEP** until Production has another verified rollback target. Being older is insufficient reason to delete.
- **`v2.5.0-rc1`:** can become a **DELETE CANDIDATE** if QA/CI confirm it is unused, backed up/retained, and approved; insufficient facts to delete immediately.
- **`stable`:** never delete or alter before checking deploy script dependencies and immutable policies.

### Part C — Handling Variations

1. If `v2.4.0` was deleted yet Production nodes keep running, can you report "no impact"? Why or why not?
2. If `stable` is an immutable tag, who can change the rule and delete it per documentation?
3. If a Maven package version has multiple snapshot builds, how does deleting the **base version** affect them?
4. If image tag deletion didn't drop storage right away, should you go ahead and delete the entire image?
5. If a version was published from a laptop without a pipeline link, what alternative evidence is needed?
6. If pipeline #418 was Successful yet skipped its scan step, is there enough basis to call the package safe?
7. If Read users can consume an Internal package without seeing its linked repo, how does that affect your inventory?

**Hints:** (1) cached layers don't guarantee future pulls succeed; (2) workspace admins manage rules and hold special deletion rights for immutable tags, still requiring approval; (3) deleting a base version can remove all snapshot builds under it; (4) no, check GC and shared layers; (5) registry logs, release manifests, commits, digests; (6) no; (7) must survey consumers outside the owning repo.

## 19. Pre-Deletion Approval Checklist

- [ ] Verified exact workspace, package type/name, and linked repository.
- [ ] Selected the **exact version/base version/tag/image**, avoiding the wrong Delete scope.
- [ ] Captured package version URL and pipeline link if shown by native authentication.
- [ ] Cross-checked build number, commit SHA, Git tag, PR, and test/scan results.
- [ ] Verified actual digest/checksum and whether the tag is mutable.
- [ ] Inventoried consumers across CI, lockfiles, IaC, deployments, and runtimes.
- [ ] Checked maintenance/hotfix branches and Internal package consumers.
- [ ] Preserved rollback paths, last-known-good, and verified recovery artifacts.
- [ ] Checked immutable tag policy and Write/Admin/workspace Admin permissions.
- [ ] Obtained owner approval and set a change window/verification plan.
- [ ] Considered **DEPRECATE/MIGRATE** before immediate DELETE.
- [ ] Understood version deletion is permanent and future pulls/installs will fail.
- [ ] Understood container tag deletion **does not immediately free storage**.
- [ ] Distinguished package deletion from repository/workspace deletion and 30-day retention.
- [ ] Kept tokens/sensitive logs private and avoided unsupported deletion commands.
- [ ] Change ticket states KEEP / DEPRECATE / DELETE CANDIDATE with evidence.

## 20. Official Atlassian Documentation

- [Atlassian — Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/): package registry, repository permissions, Internal access, native Pipelines credentials, and provenance links.
- [Atlassian — Working with the container registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-container-registry/): tags/images, package UI, deletion permissions, API limits, and garbage collection.
- [Atlassian — Set up and use immutable tags](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-immutable-tags-in-the-container-registry/): protecting tags from overwrites/deletion and workspace admin roles.
- [Atlassian — Working with the npm registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-npm-registry/): viewing versions and differences between deleting npm versions vs. packages.
- [Atlassian — Working with the PyPI registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-pypi-registry/): viewing/deleting Python packages and versions.
- [Atlassian — Working with the Apache Maven registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/): Maven releases, snapshot/base versions, and deletion impacts.
- [Atlassian — Working with the NuGet registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-nuget-registry/): publishing/consuming and NuGet version actions.
- [Atlassian — View your pipeline](https://support.atlassian.com/bitbucket-cloud/docs/view-your-pipeline/): pipeline results, commits, step logs, and statuses.
- [Atlassian — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/): deployment history and linking versions to environments.

## Summary

To **trace a package to its pipeline**, start at **Packages → package → version/tag**, verify the linked repository, and follow the **publishing pipeline link** when published via native Bitbucket Pipelines authentication. From there, cross-check **build number, commit SHA, PR/review, tests/scans, and digest/checksum**. Before deleting, always investigate **active consumers, Production/Staging environments, maintenance branches, and rollback paths**, distinguishing deletion of **one version/tag** from deletion of an **entire package/image**. Deletion can break subsequent installs/pulls and does not immediately free storage; therefore propose **DELETE** only with verified evidence, proper permissions, approvals, and a verification plan. A green pipeline or an old tag name **is never enough** to conclude a package is safe to delete.
