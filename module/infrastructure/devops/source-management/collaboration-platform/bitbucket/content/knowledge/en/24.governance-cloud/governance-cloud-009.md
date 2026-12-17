# Workspace Handover and Recovery Configuration Inventory

A **Bitbucket Cloud** workspace is much more than Git repositories. When a new team takes over operations, changes operating units, moves a workspace to another Atlassian organization, or recovers after an incident, source code is only **one part** of what must be preserved. Other critical pieces include: administrators, groups/access permissions, project settings, branch restrictions, merge checks, pull requests, Bitbucket Pipelines, deployment environments, runners, webhooks, OAuth integrations, access tokens, SSH keys, Packages, and activity history.

Simply running `git clone` for each repository and declaring “Bitbucket is backed up” leaves you able to restore commits yet **lacking reviewer approvals, ignorant of prior branch configurations, missing deployment variables, and unable to release**. Conversely, handing over only an admin list and setting screenshots without verifying source access can lock the organization out of administration when the departing owner leaves.

This lesson belongs to the **Cloud Governance** chapter of the **`COLLABORATION_BITBUCKET`** module. Its objective is organizing controlled workspace handovers, classifying assets, building a **recovery configuration inventory (recovery inventory)**, defining recovery sequencing, and practicing safe drills. It ties together workspaces, Git repositories, permissions, branches, PRs, code reviews, merge checks, Pipelines, webhooks, runners, and security controls across team collaboration, code changes, and releases.

> **Scope:** Applies to **Bitbucket Cloud**; do not treat this guide as a database backup procedure for Bitbucket Data Center. Features, URLs, quotas, API permissions, states, and administrative models vary by workspace type and plan. All workspace, repository, host, email, RPO/RTO, and secret names in examples are **illustrative**. This lesson executes no live backups, permission changes, or real API calls; state-changing operations must occur only after approval on the intended target environment.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **operational handover**, **data backup**, **workspace migration/transfer**, and **disaster recovery**.
2. Map Bitbucket Cloud assets across **workspace → project → repository → CI/CD/integrations**.
3. Build an inventory capturing **owner, config location, scope, criticality, capture method, rebuild steps, secret source, and verification evidence**.
4. Explain why `git clone --mirror` protects Git history yet **is not a full backup** of PRs, settings, Pipelines, or Packages.
5. Assess how Git LFS, Downloads, wikis, attachments, and artifacts differ from Git objects.
6. Identify the right authorization plane for **org-provisioned workspaces** vs. **legacy workspaces linked** to an Atlassian organization.
7. Document branch restrictions, merge checks, reviewer defaults, webhooks, Pipelines, runners, and deployment permissions.
8. Protect secrets: **record only variable names, purposes, and secret references**, never copying token values or private keys into handover docs.
9. Define RPO/RTO targets, recovery order, read-only test steps, and recovery drills on a test workspace.
10. Sign off handovers with outgoing/incoming owners, verify permissions, and plan for configurations lacking automated exports.

## 2. Four Distinct Yet Related Activities

| Activity | Question | Required Output | What It Does NOT Guarantee |
| --- | --- | --- | --- |
| **Workspace handover** | Who owns and knows how to run the system? | Owners, RACI, assets, permissions, runbooks, review schedule, handover sign-off. | Does not create data backups on its own. |
| **Backup / snapshot** | If data is lost, what copies exist? | Git mirrors and collected, verified, protected data/metadata. | Does not auto-rebuild all permissions, cloud configs, or secrets. |
| **Migration / transfer** | How do we move from workspace A to B? | Plan to change owners/URLs, re-grant permissions, reconfigure integrations, and test. | Not equivalent to outage recovery; transferring repos behaves differently from recreating. |
| **Disaster recovery (DR)** | If Bitbucket or admin access is lost, can we return? | Plan to rebuild in a valid target, recovery sequence, RTO/RPO, evidence. | Cannot promise restoring objects never recorded or unsupported by the product. |

**Principle:** “We have backups” means something only when **restoration has been tested** and proven sufficient for safe development, code review, CI, and releases.

### 2.1. Example Misconceptions

- “We ran `git clone --mirror` on every repo, so PR comments are saved.” — **False**: PRs are application metadata; Git mirrors do not contain full PR discussions/approvals.
- “We transferred repo ownership, so repo groups/permissions stayed intact.” — **Never assume this**: transfer docs note repositories lose previous access groups and do not automatically inherit destination default groups.
- “We linked the Bitbucket workspace to our Atlassian organization, so member permissions migrated.” — **False** for legacy workspaces: linking **is not conversion**.
- “Pipelines YAML is in Git, so production deploys will run again.” — **Insufficient**: you also need variables, deployment environments, secrets, runners, IAM, and permissions.
- “Atlassian keeps snapshots, so the organization needs no inventory.” — **False**: Atlassian's core Git recovery scope does not replace maintaining configurations, policies, and external assets.

## 3. Handover Scope: Leave No Layer Behind

~~~mermaid
flowchart TD
    O["Atlassian organization / identity"]
    W["Bitbucket Cloud workspace"]
    P["Projects + repository inventory"]
    G["Git refs / LFS / Downloads / wiki"]
    M["PR history / review / merge policy"]
    C["Pipelines / deployments / runners"]
    X["Webhooks / OAuth / Jira / Packages"]
    S["Secrets + IAM / owner / external systems"]
    O --> W
    W --> P
    P --> G
    P --> M
    P --> C
    W --> X
    C --> S
    X --> S
~~~

A handover must cover both **inside Bitbucket** and **external dependencies** such as developer Git clones, webhook DNS, secret managers, container registries, cloud IAM, deployment targets, and automation schedules.

### 3.1. Assets That Can Be Lost in Different Ways

| Asset Category | Underlying Data | Loss Impact | Protection Method |
| --- | --- | --- | --- |
| **Git repository** | Commits, branches, tags, Git refs. | Loss of source/version history. | Periodic mirror clones, verify refs, test restore. |
| **Git LFS** | Binary objects referenced by Git pointers. | Mirror holds pointers without real binaries. | Back up LFS objects separately, verify checkouts. |
| **PR / code review** | Titles, descriptions, comments, tasks, approvals, merge details. | Loss of review decisions and audit trails. | API/export metadata within available scope, retention/compliance. |
| **Workspace / project / repo settings** | Permissions, privacy, branching models, restrictions, reviewers. | Restored repos lack quality gates or have wrong permissions. | Inventory + API/UI snapshots, IaC where supported. |
| **Pipelines / deployments** | YAML, variables, environments, schedules, runners, caches. | Builds/releases fail or execute with wrong permissions. | Store configs, secret references, runbooks, test restores. |
| **Integrations** | Webhooks, OAuth consumers, Jira links, external automation. | Integrations break or emit data to wrong endpoints. | Registry endpoints, owners, credential refs, post-restore checks. |
| **Packages / releases** | Container images, package versions, digests/checksums. | Unable to deploy approved artifacts. | Package inventory, export/replication to approved stores. |
| **Governance / billing / audit** | Org links, admin roles, plans, security controls, logs. | Loss of governance, licenses, or compliance evidence. | Ownership, policy records, audit exports as supported. |

**Never force every asset category into a single backup tool.** Some data lives in Git, some only via API/UI, secrets cannot be read back, and external systems hold their own dependencies.

## 4. Identify Workspace Type Before Handover

Bitbucket Cloud currently has two notable workspace administration models:

1. **Workspace created in Atlassian Administration:** app access, user invitations, and certain admin role assignments are managed by **Atlassian Administration**; project/repository content permissions remain managed in Bitbucket.
2. **Linked legacy Bitbucket workspace:** user groups, memberships, admin roles, and legacy configs continue using the Bitbucket model post-link. **Linking does not convert the user-management model.**

Therefore, the inventory must capture:
- Atlassian organization **name/ID** and owner.
- Bitbucket workspace **slug/UUID**, workspace type, link status, and verification timestamp.
- Who holds **Organization admin**, **Workspace/app admin**, **User access admin**, **Project admin**, and **Repository admin**.
- Where **users are invited/removed** and where **Git content permissions are granted**.
- Backup admins; recovery path if a departing admin loses account access or SSO breaks.

### 4.1. Never Hand Over Through a Single Personal Account

Avoid:
- One employee holding workspace admin, all deploy keys, and access tokens without a backup owner.
- Their private SSH key sitting on a runner or laptop with no rotation plan.
- Personally created OAuth consumers whose callback/secret nobody else knows.
- Production pipelines working only because credentials sit in their home directory.

Do right:
1. Designate **primary owner**, **backup owner**, and **approver**.
2. Grant incoming owners **least-privilege** roles.
3. Verify incoming owners **sign in independently** and perform scoped admin actions.
4. Transfer asset ownership, tokens, and secrets through audited systems.
5. **Revoke outgoing privileges only after verifying handover**, never deleting before confirming continuity.
6. Close the handover record with evidence, not verbal confirmation.

Sources: [What is a workspace?](https://support.atlassian.com/bitbucket-cloud/docs/what-is-a-workspace/); [Atlassian admin roles](https://support.atlassian.com/user-management/docs/what-are-the-different-types-of-admin-roles/).

## 5. Designing a Recovery Configuration Inventory

A strong inventory answers **seven questions** per asset:

1. **What is it?** — workspace/project/repository/CI token/webhook...
2. **Where is it?** — URL/UUID/slug and environment.
3. **Who owns it?** — technical owner, business owner, admin, escalation.
4. **How critical is it?** — criticality, confidentiality, dependencies, RPO/RTO.
5. **Where is it captured?** — Git mirror, API snapshot, UI evidence, IaC, secret manager.
6. **How is it rebuilt?** — ordered steps, prerequisites, manual inputs required.
7. **Is it verified?** — timestamp, tester, evidence link, pass/fail.

### 5.1. Standardized Data Fields

| Field | Example | Notes |
| --- | --- | --- |
| `asset_id` | `bb-repo-payments-api` | Stable ID in internal inventory. |
| `asset_type` | `repository`, `runner`, `webhook` | Standard classification. |
| `workspace_uuid` / `repo_uuid` | Bitbucket-assigned UUID | Never rely solely on display names. |
| `path_or_url` | `acme-eng/payments-api` | Current URL; migrations may alter it. |
| `owner` / `backup_owner` | Platform / Payments lead | Contacts and approvers. |
| `confidentiality` | internal / restricted | Controls who can read the inventory itself. |
| `criticality` | P0 / P1 / P2 | Prioritizes recovery order by impact. |
| `source_of_truth` | Git/IaC/Bitbucket UI/secret manager | Prevents conflicting copies. |
| `capture_method` | Git mirror, REST GET, manual screenshot | Documents automation capability. |
| `backup_location` | Approved encrypted backup vault | Never store tokens here. |
| `secret_ref` | `vault/prod/bb/webhook/payment` | **Not the secret value**. |
| `rebuild_steps` | Runbook ID/document path | Includes owner and order. |
| `last_verified_at` | Date of last restore drill | Never mark “pass” if unrun. |
| `dependencies` | IAM, DNS, registries, cloud runners | External dependencies outside Bitbucket. |

### 5.2. Three Levels of Evidence

- **Observability:** knowing what the setting is at snapshot time.
- **Reproducibility:** having sufficient instructions or IaC to recreate equivalents.
- **Recoverability:** having tested restoration and verified exact behavior.

For instance, a branch restriction screenshot provides only **observability**; JSON snapshots + runbooks support **reproducibility**; seeing an unapproved PR blocked post-restore proves **control recoverability**.

## 6. Safe YAML Inventory Template

The snippet below is an **operations team template**, **not** an official Bitbucket export schema, and contains zero real secrets.

~~~yaml
schema_version: 1
workspace:
  slug: acme-eng
  uuid: "{WORKSPACE_UUID_FROM_BITBUCKET}"
  administration_model: legacy-linked
  atlassian_organization: "Acme"
  owner: platform-team
  backup_owner: security-team
  reviewed_at: "2026-12-15"

assets:
  - id: bb-repo-payments-api
    type: repository
    project_key: PAY
    repo_slug: payments-api
    repo_uuid: "{REPOSITORY_UUID_FROM_BITBUCKET}"
    visibility: private
    importance: P0
    source_of_truth: bitbucket-git
    capture:
      git: mirror-clone
      lfs: separate-verified-object-backup
      config: rest-plus-manual-record
    backup_reference: "approved-backup-index/payments-api"
    runbook: "DR-BB-REPO-01"
    owner: payments-team
    last_restore_test: null

  - id: bb-deploy-payments-production
    type: deployment-environment
    repository: payments-api
    importance: P0
    source_of_truth: bitbucket-and-cloud-iam
    variables:
      - key: DEPLOY_ROLE
        secured: false
      - key: DEPLOY_WEBHOOK_SECRET
        secured: true
        secret_ref: "secrets-manager/payments/prod/webhook"
    runbook: "DR-BB-DEPLOY-02"
    owner: platform-release-team
    last_restore_test: null

  - id: bb-webhook-payments-pr
    type: repository-webhook
    repository: payments-api
    events:
      - "pullrequest:created"
      - "pullrequest:updated"
    destination_alias: "internal-pr-observer"
    endpoint_reference: "integration-inventory/pr-observer"
    secret_ref: "secrets-manager/payments/bitbucket/webhook"
    runbook: "DR-BB-HOOK-03"
    owner: engineering-productivity
~~~

**Explanation:**
- `null` in `last_restore_test` means **no evidence yet**; never auto-mark PASS.
- `secret_ref` points only to the secret manager location accessible by authorized identities.
- `destination_alias` can be safer than exposing internal hostnames in widely readable docs.
- If an inventory lists private repositories and network topology, classify it **restricted** and lock down read permissions.

## 7. Prioritizing Recovery with RPO and RTO

**RPO — Recovery Point Objective:** Maximum acceptable data loss measured in time.  
**RTO — Recovery Time Objective:** Maximum target time to restore the service to required operating capacity.

**Illustrative** examples requiring owner sign-off:

| Asset | Priority | Target RPO | Target RTO | Recovery Acceptance Criterion |
| --- | --- | --- | --- | --- |
| Repo `payments-api` and release source | P0 | 4 hours | 8 hours | Clone, checkout refs, tests/builds pass. |
| `main` branch restrictions/merge checks | P0 | Per policy change | Before opening merge access | Non-compliant PRs are blocked. |
| Production deployment/credentials | P0 | Current config | 12 hours | Capable of releasing **after approval** via right role. |
| Jira PR webhook | P1 | 24 hours | 24 hours | Events received and processed without duplicates. |
| PR discussion/audit evidence | P1 | Per retention/compliance | Per compliance obligations | Copied metadata range is queryable. |
| Dev-only runners and caches | P2 | Reproducible | 48 hours | Clean runners, CI runs on right labels. |

**Never copy these RPO/RTO values as Atlassian's actual SLA.** They are internal targets guiding snapshot frequency, budgets, and workflows. Meeting a 4-hour RPO requires taking verified snapshots at least that frequently.

### 7.1. Pre/Post Dependencies During Restore

~~~mermaid
flowchart TD
    I["Identity / org app access"] --> W["Workspace + admin owners"]
    W --> P["Projects + repo permissions"]
    P --> G["Git refs / LFS"]
    P --> C["Branch restrictions / merge checks"]
    G --> B["Build / test / packages"]
    C --> B
    S["Secrets manager + IAM"] --> D["Deployments + runners"]
    B --> D
    H["Webhooks / integrations"] --> V["End-to-end validation"]
    D --> V
~~~

**Never widen merge/push permissions “just to recover faster”.** Git/CI/production controls must be re-established **before** letting users resume protected branch operations or releases.

## 8. Git Backup: What Mirror Clones Capture and What They Miss

### 8.1. Backing Up Git Refs

Atlassian recommends `git clone --mirror` to back up Git repositories. A mirror captures commit history and remote-advertised refs without a normal working tree.

**Illustrative** commands, executed only with authorization into a managed backup store:

~~~bash
# Illustrative commands; substitute real workspace/repo and destination.
git clone --mirror \
  git@bitbucket.org:acme-eng/payments-api.git \
  payments-api.git

# Verify Git integrity in the backup copy.
git -C payments-api.git show-ref
git -C payments-api.git fsck --full
~~~

To update an existing mirror:

~~~bash
# Run only inside the bare mirror repo under the right owner/path.
git -C payments-api.git remote update --prune
git -C payments-api.git fsck --full
~~~

**Security requirements:**
- Backup credentials should hold only **Read** access on backed-up repos.
- Backup repositories contain private source and must be encrypted, access-restricted, retention-governed, and isolated from untrusted runners.
- Record commit SHAs, ref counts, checksums, or snapshot IDs for verification.
- Run on a schedule and alert on backup failures.
- **Never run `git push --mirror` onto a populated repository** without change approval: mirror pushes can **add, overwrite, or delete refs** at the destination.

Source: [Atlassian — Backup Bitbucket Cloud Git repositories](https://support.atlassian.com/bitbucket-cloud/kb/backup-git-repositories/).

### 8.2. Normal Clone vs. Mirror

| Method | Benefit | Limitations |
| --- | --- | --- |
| `git clone` | Provides working tree for dev/checkout. | Should not be treated as a full ref/metadata backup. |
| `git clone --mirror` | Captures Git refs/history well for Git snapshots. | Does not back up PR state, workspace configs, webhooks, Pipelines variables, or LFS binaries. |
| Repository transfer | Changes owner/workspace inside Bitbucket Cloud UI. | Not a backup; drops access groups and requires checking destination settings. |
| REST API snapshot | Captures API-exposed metadata/configs. | Does not replace Git backups or secret managers; many items need separate handling. |

### 8.3. Git LFS Requires Separate Backup and Restore

Git LFS repositories store **pointer files** inside Git history while placing large binaries in LFS storage. `git clone --mirror` does not guarantee all LFS binaries are captured.

Workflow:
1. Identify LFS-enabled repos via `.gitattributes` and project inventories.
2. Install a compatible Git LFS version on the backup host.
3. Fetch all required LFS objects via supported Git LFS commands **independently** of the Git mirror.
4. Ensure the backup store holds both object binaries and metadata mappings.
5. During **restore drills**, check out specific commits and run `git lfs pull`/matching commands to verify actual files, not pointers.
6. Verify file sizes/checksums, credential access, and LFS quotas.

Example on a test clone **with a valid LFS remote**:

~~~bash
git lfs ls-files
git lfs fetch --all origin
git lfs fsck
~~~

These commands **can consume heavy disk and bandwidth**; run only where backup hosts are authorized for all objects, and verify Git LFS version behavior on bare vs. non-bare repos prior to automating. Never assume completion if remotes or quotas throttle transfers.

Source: [Use Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/).

### 8.4. Items Outside a Git Mirror

- Pull request titles, descriptions, comments, tasks, and approvals.
- Users/groups/permissions or access tokens.
- Branch restrictions, merge checks, default reviewers.
- Pipelines run histories, deployment environments, variables.
- Webhooks, OAuth consumers, Jira links, runner registrations.
- Repository Downloads, Packages registry, certain attachments.
- Wikis stored in separate Git repositories where workspace types support them — must be backed up separately.
- Objects stored in other Atlassian or third-party products such as Jira issues, Confluence pages, cloud registries.

## 9. PRs, Code Reviews, and Audit Evidence

When restoring a workspace, **Git commits may survive while review context disappears** unless captured separately.

### 9.1. PR Fields to Capture

| Field | Significance |
| --- | --- |
| PR ID, repository UUID | Links to the exact repo and PR. |
| Title/description/state | Intent and OPEN/MERGED/DECLINED status. |
| Source/destination branch, commit SHAs | Change scope. |
| Author, reviewers, approvals/tasks | Proof of review accountability. |
| Comments, inline discussions | Review decisions and questions. |
| Merge commit/strategy/merged by/time | Traces exact merged content into target branch. |
| Build statuses/commit checks | CI linkage, though not full test proof alone. |
| Jira issue links | Product and workflow context. |

### 9.2. Limitations to State Clearly

- APIs can list PRs and certain activities/comments per permissions and pagination, yet **cannot guarantee restoring identical IDs, timestamps, approval histories, or UI threads** inside a different workspace.
- If compliance demands retaining review evidence, select an approved export/retention tool and verify retrievable scope.
- File attachments may follow separate paths/permissions/retention rules.
- Jira links do not mean Jira issues are backed up inside Bitbucket.
- Never fabricate **review approvals** in a new workspace to mimic historical records; label clearly what is **historical export** vs. **new review**.

### 9.3. Metadata Export Guidelines

Bitbucket Cloud REST API exposes **pull requests** and **pull request activities/comments** endpoints. Subject to permissions, GET requests can extract lists for controlled storage. When exporting:
- Iterate through all **pagination** until `next` is null.
- Fetch all PR states, not merely the default OPEN state.
- Record timestamps, workspace/repository UUIDs, and snapshot time.
- Never assume UI and API return identical metadata across all PR types.
- Never copy personal data or confidential contents into broad-access backup stores.
- Preserve links to live sources while systems remain online, paired with recovery snapshots.

Source: [Atlassian — Bitbucket Cloud REST API: Pullrequests](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/).

## 10. Access Permissions: Inventory Humans, Groups, and Tokens

### 10.1. Permissions to Include in the Inventory

- Organization admins and Bitbucket app access admins per workspace type.
- Workspace admins / default groups, project-level permissions.
- Repository Read/Write/Admin and direct user grants.
- Reviewer defaults, merge restriction exceptions.
- Workspace, project, and repository access tokens.
- Personal Atlassian API tokens used by automations with clear owners.
- SSH public keys, repository access keys, project access keys, and deploy keys.
- OAuth consumers/grants, bot/service identities, and app integrations.
- CI/CD credentials: deployment IAM roles, OIDC trust policies, runner registrations.
- Inactive user accounts or contractors with expirations.

**Document PUBLIC KEY fingerprints and authorized owners**, yet **never copy SSH private keys** into inventories. Access tokens must be re-issued, rotated, or referenced via a secret manager — never exported in plaintext to incoming owners.

### 10.2. Least-Privilege Review

| Role | Need | Expected Permissions |
| --- | --- | --- |
| Developer | Clone, push features, open PRs | Repo/project Write; not admin by default |
| Reviewer | View and approve PRs | Read/Write per workflow |
| Repository maintainer | Branch/merge policies | Scoped Repo Admin |
| Platform operator | Workspace/project CI | Workspace/app admin or runner owner as appropriate |
| Security reviewer | Audits and policy reviews | Read-only evidence, policy-edit rights via approval |
| Release bot | Publish packages/deploy | Token/role scoped strictly to needed environments |
| Backup service | Back up Git and API metadata | Scoped read-only repository/API permissions |
| Contractor | Single repo short-term | Narrow Read/Write with expiration date |

**Never grant a Workspace Admin token solely so a backup script can GET the repository list.** REST endpoints carry granular OAuth/API token scopes; check per-operation docs and test with minimal privileges.

## 11. Branch Restrictions, Merge Checks, and Reviewer Defaults

Git mirrors preserve refs yet **do not store Bitbucket UI Git policies**. These are very easily forgotten after transfers or repo rebuilds.

### 11.1. What to Capture?

- Default branch and **branching model** (production/development branches, prefixes).
- Project/repository branch restrictions by **pattern/name**.
- Who can push to protected branches; who is blocked from force-pushing/deleting.
- Who can merge PRs, plus overrides/exceptions.
- Merge checks: approval counts, resolved tasks, build statuses, default reviewer approvals, plan-based enforcement.
- Allowed merge strategies, auto-merge/merge queues if used.
- Project/repository default reviewers per feature set.
- Signed-commit policies, public/private visibility, forking policies, and access controls.

### 11.2. Sample Control Verification Record

| Configuration | Sample State | Post-Restore Verification |
| --- | --- | --- |
| Branch `main` | Direct pushes blocked except release automation | Test push from non-exempt Write user is denied. |
| Force-push | Prohibited on `main` | Negative test without harming production repos. |
| Merge approvals | Minimum 2 reviewers | Test PR missing approvals blocked if enforcement configured. |
| Build checks | Passing build required | Test PR with failed build is blocked. |
| Merge strategies | Approved strategies only | Merge dialog shows expected options. |
| Default reviewers | Code Owners group | New test PR auto-populates expected reviewers. |

**Never promise merge checks are enforced on every plan:** verify against the Bitbucket plan and enforcement toggle. A rule visible in the UI isn't enough; test behavior.

### 11.3. Reading Branch Restrictions via REST

Bitbucket Cloud REST provides:

~~~text
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/branch-restrictions
~~~

The API requires repository admin scope depending on credential type, **not necessarily repo Read alone**. Capture JSON snapshots and also inspect project-level settings since project rules can apply.

Sources: [Bitbucket Cloud REST — Branch restrictions](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-branch-restrictions/), [Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/).

## 12. Pipelines, Deployment Environments, and Runners

### 12.1. YAML in Git Is Only Step One

`bitbucket-pipelines.yml` defines much of CI, yet live pipelines also depend on:

- Pipelines enabled/disabled status and repository settings.
- Workspace/repository/deployment variables and `secured` flags.
- Deployment environments, permissions, branch rules, and approvals.
- Runner registrations, repo/workspace scopes, labels, platforms/OSes, and hosts.
- Cached dependencies and build artifacts (subject to retention).
- Pipeline schedules/custom triggers and shared pipelines if used.
- External cloud IAM roles and OIDC issuer/audience/subject conditions.
- Registry credentials, signing keys, release artifacts, and webhook endpoints.
- Plan build minutes/concurrency/runner capacity.

### 12.2. CI/CD Recovery Inventory

| Group | Configuration to Record | Risk If Omitted |
| --- | --- | --- |
| Pipelines | YAML commit SHA, default/branch/PR/custom workflows, enabled status | CI won't run or runs on wrong branches. |
| Variables | Names, workspace/repo/deployment scopes, secured flags, secret refs | Builds lack env vars; deploys lose credentials. |
| Deployments | Environment names/UUIDs, permissions, approvals, branch policies | Could deploy to wrong environment or fail to deploy. |
| Runners | Runner UUID, type, labels, host owner, network zone, version | Jobs queue indefinitely or run on untrusted hosts. |
| Schedules | Cron/timezone/branch, owner | Scheduled automations stop running. |
| Artifacts | Storage, retention, registries, build provenance, digests | Unable to fetch approved artifacts. |
| Cloud IAM | Role ARN, OIDC trust policy, boundaries, resource allowlists | New tokens fail to deploy or hold excessive rights. |

### 12.3. Secured Variables Cannot Be Backed Up Like Normal Data

Per Atlassian, **secured variables are masked**, and UI secured variable values **cannot be edited directly — they must be replaced or deleted**. Never attempt to dump plaintext values from APIs, logs, or runners into an inventory.

Record instead:
- **Variable name** and **scope** (workspace/repository/deployment).
- `secured=true/false`.
- Purpose, owner, expiry/rotation cadence, dependencies.
- **Secret manager reference**, never the value.
- People/roles authorized to **re-provision** secrets during recovery.
- How to verify new secrets via **read-only health checks** without printing secrets to logs.

**Warning from Atlassian's Cloud-to-Cloud workspace migration guide:** **Deployment variables do not transfer** with repositories under the documented workflow; they must be inventoried and recreated at the destination. For secured secrets, safely re-populate from an approved secret manager or rotate/issue new values rather than **trying to read them back from the UI**.

Sources: [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/); [Migrate a Bitbucket Cloud workspace to another workspace](https://support.atlassian.com/bitbucket-cloud/kb/how-to-migrate-a-bitbucket-cloud-workspace-to-another-workspace/).

### 12.4. Runners Do Not Automatically “Follow” a Migrated Repo

A self-hosted runner entails:
- Host/VM/container resources and dedicated networking.
- Registration token, workspace/repository scope, labels, runtime type.
- OS/Docker daemon privileges and IAM/network reachability.
- Logs, caches, packages, service dependencies.

When moving workspaces, **re-verify runner registrations and labels**; you may need to register fresh runners in the new scope and reconfigure secrets, firewalls, and IAM. Never copy old registration tokens to another host or route untrusted PRs onto production runners to “clear a queue”.

## 13. Webhooks, OAuth, Jira, and External Integrations

These integrations span both the **Bitbucket side** and the **target system side**.

### 13.1. Webhook Inventory

Record:
- Scope: workspace vs. repository.
- Event types (e.g., `repo:push`, `pullrequest:created`, `pullrequest:updated`).
- Endpoint alias/URL, owner, TLS, and webhook authentication policy.
- Secret reference and rotation date.
- Active/disabled status, timeout/retry policies.
- Consumer app, queue, idempotency, endpoint health check.
- Whether the target system enforces source allowlists, DNS/certs, and rate limits.

Illustrative GET endpoint:

~~~text
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/hooks
~~~

Requires **webhook read scope** per credential. Responses may expose sensitive metadata such as endpoint URLs or secret status; redact and restrict snapshot viewers.

### 13.2. OAuth Consumers and App Authorizations

- Which workspace owns the OAuth consumer?
- App owner, callback URL, scopes, client ID.
- Which secret manager stores the client secret?
- Are user grants/App authorizations critical to workflows?
- If the consumer is deleted or revoked, which apps lose access?
- Do dev/staging/prod environments use separate consumers?

Never assume recreating an OAuth consumer with the same name restores **all user grants and client IDs/secrets**. Many credentials and authorizations must be re-issued and re-consented by users.

### 13.3. Jira/Confluence and Downstream Webhooks

- Which workspace/repos connect to Jira Cloud/Data Center?
- Which Jira site/project holds linked issue keys, PR links, and automation rules?
- Which PR merge events trigger workflow transitions?
- Who manages the API tokens and OAuth apps?
- Does the Jira side maintain separate audits/backups?

**Never confuse** Jira issue data inside Jira with Git data inside Bitbucket. Restoring a Bitbucket repo does not restore Jira workflows, automation rules, or webhook consumer states.

Sources: [Bitbucket REST — Webhooks](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-webhooks/); [Bitbucket REST — Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/).

## 14. Packages, Releases, Downloads, Wikis, and Other Objects

### 14.1. Packages / Release Inventory

Record per package:
- Registry ecosystem: container, npm, Maven, NuGet, PyPI.
- Workspace namespace, package name, linked repository.
- Private/Internal visibility and read/publish roles.
- Versions/tags referenced by production/staging.
- Digest/checksum, pipeline ID, Git commit SHA.
- Immutable container tag policies, retention, and owner.
- Plan to **replicate/export/re-pull artifacts** into an approved store where clients/registries support it.
- Permissions/repository identity needed to re-publish during disaster recovery.

**Never assume a Git repository contains every container image binary or package version.** Verify independent release artifact retention so disaster recovery doesn't require uncontrolled rebuilds.

### 14.2. Repository Downloads and Wikis

- **Downloads:** List release-critical files, checksums, retention, and download sources; excluded from standard Git mirrors.
- **Wiki:** When workspace/repo types support built-in wikis, check whether they live in a separate Git repo and back them up accordingly. For **workspaces newly created in Atlassian Administration**, Atlassian notes built-in issues/wikis are not supported the same way as legacy workspaces; never assume every repo has a wiki.
- **Attachments:** Files attached to PR comments or issues/wikis may need separate storage; cannot be inferred from Git refs.
- **Snippets / forks:** Identify business-critical snippets and forks; lists/ownership often lie outside a single repo.
- **Audit / Pipelines artifacts:** Subject to product/plan retention limits; never treat them as long-term compliance archives.

Sources: [Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/); [What is a workspace?](https://support.atlassian.com/bitbucket-cloud/docs/what-is-a-workspace/).

## 15. API Inventory: Collecting with Least Privilege

Bitbucket Cloud REST API 2.0 exposes many **GET endpoints** useful for building inventories. However, **there is no single endpoint exporting an entire workspace into one file for lossless re-import**.

### 15.1. Useful Endpoint Groups

| Object | Typical GET Endpoint | Key Notes |
| --- | --- | --- |
| Workspace metadata | `/2.0/workspaces/{workspace}` | UUID, slug, visibility, metadata. |
| Projects | `/2.0/workspaces/{workspace}/projects` | Paginate, record project keys/UUIDs and settings. |
| Repositories | `/2.0/repositories/{workspace}` | Capture repo UUIDs, slugs, projects, privacy. |
| Branch restrictions | `/2.0/repositories/{workspace}/{repo}/branch-restrictions` | Requires admin scope per credential; record rules/patterns. |
| Pull requests | `/2.0/repositories/{workspace}/{repo}/pullrequests` | Filter states, fetch comments/activities separately. |
| Webhooks | `/2.0/repositories/{workspace}/{repo}/hooks` | Reads hook metadata; redact hosts/secrets as needed. |
| Repository Pipelines variables | `/2.0/repositories/{workspace}/{repo}/pipelines_config/variables` | Record key/secured flag; **not a secret backup**. |
| Pipelines / deployments | Pipelines and Deployments API groups | Record environments, runs, schedules, runner dependencies. |

**Scopes differ per endpoint.** For instance, branch restrictions REST endpoints use OAuth scope `repository:admin` or API token `admin:repository:bitbucket`, while webhook listing uses different scopes. Avoid creating one omnipotent admin token when export jobs can be separated.

### 15.2. Read-Only Snapshot Example Without Modifying Bitbucket

~~~bash
# TEMPLATE FOR TEST ENVIRONMENT; do not run verbatim with placeholders.
# BB_READ_TOKEN sourced from a credential store with appropriate read access.
# Shell tracing must be off; never print tokens to logs.
curl --fail --show-error --silent \
  --request GET \
  --url "https://api.bitbucket.org/2.0/workspaces/acme-eng" \
  --header "Authorization: Bearer $BB_READ_TOKEN" \
  --header "Accept: application/json"

curl --fail --show-error --silent \
  --request GET \
  --url "https://api.bitbucket.org/2.0/workspaces/acme-eng/projects" \
  --header "Authorization: Bearer $BB_READ_TOKEN" \
  --header "Accept: application/json"
~~~

These are **two illustrative requests**, not a production backup script. Header tokens may appear in process lists in certain CLI setups, so production automation needs secure credential handling and redacted logs.

### 15.3. Never Skip Pagination

Many endpoints return:

~~~json
{
  "pagelen": 20,
  "values": [
    {"type": "repository", "slug": "payments-api"},
    {"type": "repository", "slug": "billing-web"}
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/acme-eng?page=2"
}
~~~

Structure example only, not a complete response.

Rules:
1. Fetch the first page, storing metadata, counts, and timestamp.
2. Follow the exact `next` URL **within the authorized API host**; never guess page numbers.
3. Loop until `next` disappears, respecting quotas/rate limits.
4. Handle 401/403/429/5xx errors with bounded backoff retries where appropriate.
5. Distinguish `404` for nonexistent resources from `404` hiding unauthorized resources.
6. Reconcile counts against UI/owners and report gaps in the inventory.

**Never dump API responses or webhook metadata containing secrets to stdout or public CI artifacts.** JSON snapshots require classification and ACLs.

## 16. Two Paths to Recreate: Backup Restore vs. Workspace Migration

### 16.1. Workspace Exists, Git Refs/Repositories Lost

- Assess the incident, scope of lost data, and recovery authorization.
- Check Atlassian Support policy status before acting.
- Retrieve the latest verified mirror snapshot; compare refs and RPO.
- Verify integrity against a test repository first.
- Only with approval, push refs into the **designated destination**, avoiding overwriting active data.
- If using LFS, restore objects and verify checkouts.
- Re-verify branch protections, PR/CI settings, and data owners; preserve evidence.

**Atlassian documentation updated 09/11/2026** states Atlassian maintains **hourly** repository snapshots and Support can recover **core repository content within a 7-day window from data loss** per published backup policy. This **is not a guarantee to auto-restore all workspace settings, PR metadata, or secrets**; contact Support per situation and never treat it as your sole internal backup system.

Source: [Backup Bitbucket Cloud Git repositories](https://support.atlassian.com/bitbucket-cloud/kb/backup-git-repositories/).

### 16.2. Moving Workspace A to Workspace B

Per Cloud-to-Cloud migration docs:
1. Build an inventory; verify organization and legacy/new user-management type.
2. Create the **target workspace**, noting its workspace ID and owner.
3. **Recreate projects** in the target workspace.
4. Execute repository transfers per permissions; the target owner must **accept transfer**.
5. Assign repositories to target projects.
6. Re-grant required users/groups/repository permissions.
7. Recreate project settings: access keys, branch restrictions, branching models, merge strategies, default reviewers.
8. Configure workspace settings, privacy, forking, SSH keys, access controls, runners, and variables.
9. **Recreate deployment variables**; never assume they migrate automatically.
10. Update Git remotes, CI URLs, webhook callbacks, Jira links, and external tools if the workspace ID changed.
11. Verify Git refs, PR references, Pipelines, and releases via an acceptance test.
12. Do not delete the old workspace until verification and rollback readiness complete.

Repository ownership transfer docs warn **repositories lose old access groups and do not inherit the new owner's default groups**. This poses the biggest security and operational risk if someone assumes “transferring keeps all ACLs”.

**Transfer differs from mirror restore:** Bitbucket's internal repo transfer carries supported metadata; `git clone --mirror` into a fresh repo **does not recreate full PR history in the UI**. Never claim the two methods are equivalent.

Sources: [Migrate a Bitbucket Cloud workspace to another workspace](https://support.atlassian.com/bitbucket-cloud/kb/how-to-migrate-a-bitbucket-cloud-workspace-to-another-workspace/); [Transfer repository ownership](https://support.atlassian.com/bitbucket-cloud/docs/transfer-repository-ownership/).

### 16.3. When Workspace Admin Access Is Lost

Do not start by creating a brand-new workspace. First:
- Identify the user-management model.
- Contact an Organization admin/User access admin or legacy Workspace admin.
- Check managed accounts, SSO, app access, and workspace roles.
- Check whether backup admins exist.
- Check Bitbucket Premium IP allowlists/2SV access controls.
- Follow account recovery runbooks and contact Atlassian Support if needed.
- Never disable SSO, 2SV, or branch protections workspace-wide just to unblock one account.

## 17. Controlled Recovery Sequence

Use a **P0 → P1 → P2** sequence:

~~~mermaid
flowchart TD
    A["Contain incident, approval, RPO/RTO"]
    B["Restore identity/owners and workspace"]
    C["Projects + content permissions"]
    D["Git refs + LFS + settings"]
    E["Branch restrictions + merge checks"]
    F["Pipelines + secret refs + runners"]
    G["Webhooks / Jira / Packages"]
    H["End-to-end tests + signoff"]
    A --> B --> C --> D --> E --> F --> G --> H
~~~

### 17.1. Step 0: Activate Plan and Freeze Changes

- Incident commander confirms scope and priorities.
- Pause scheduled writes/deployments where risk of writing to wrong targets exists.
- Capture live state and logs prior to making changes.
- Record backup snapshot version, coordinator, and potentially affected assets.
- Decide between **restore in place** vs. **restore to isolated test/new workspace**.

### 17.2. Step 1: Identity, Owners, Workspace/Project

- Confirm Organization admins and backup workspace/admins.
- Verify workspace ID, org-link model, and app user management.
- Recreate minimal project structures/permissions.
- Confirm repo privacy and authorized users/services.

### 17.3. Step 2: Git Data and Source Policies

- Reconcile Git refs, commit SHAs, and LFS objects.
- Confirm default branches and branching models.
- Recreate branch restrictions, merge checks, and reviewer defaults before opening merges.
- Verify an invalid test PR **is blocked** if policy requires enforcement.

### 17.4. Step 3: CI/CD, Secrets, and Integrations

- Verify `bitbucket-pipelines.yml` matches expected commits.
- Recreate deployment environments/variables from **approved secret stores**; rotate credentials as needed.
- Register runners in proper trust zones, OSes, labels, and networks.
- Enable pipelines within scope without triggering unintended production deploys.
- Recreate webhooks/OAuth/Jira integrations with owners and fresh tokens.
- Verify Packages/release image digests are intact.

### 17.5. Step 4: Acceptance Testing

- Run clone/PR/CI/release health checks with authorized accounts.
- Run negative permission tests, not merely happy paths.
- Diff old vs. new inventories, logging deltas and exceptions.
- Obtain sign-offs from code owner, platform owner, security, and release owner.
- Reopen approved merge/deploy access; monitor closely over the next few PR/release cycles.

## 18. RACI and Handover Documentation

RACI defines accountability; live operations still require **actual roles** in Atlassian/Bitbucket.

| Activity | Outgoing Owner | Incoming Platform / Workspace Admin | Security / IAM | Repo / Release Owner |
| --- | --- | --- | --- | --- |
| Inventory repos/projects and owners | R | **A/R** | C | C |
| Grant org/app/workspace admin roles | C | R | **A/R** | I |
| Git mirrors and backup validation | C | **A/R** | C | R |
| Branch/merge/review policies | C | R | C | **A/R** |
| Re-issue secrets and tokens | I | R | **A/R** | C |
| Re-register runners/CI pipelines | C | **A/R** | C | R |
| Webhook/OAuth/Jira integrations | R | **A/R** | C | C |
| Release artifacts/Packages | C | R | C | **A/R** |
| DR drills and final sign-off | R | **A/R** | C | **R** |

### 18.1. What the Handover Record Must Include

- Exact workspace/project/repo scope.
- Snapshot timestamps and trusted recovery points.
- Outgoing owner, incoming owner, backup owner, and escalation channel.
- Items **completed**, **missing data**, **unexportable**, and **untested for restore**.
- List of credentials needing **re-issue/rotation**, with zero plaintext attached.
- Positive/negative test results and evidence links.
- Residual risks, deadlines, and accountable owners.
- Rules for revoking outgoing privileges and post-handover review date.

**Never write “100% backed up”** while any data category remains unknown or untested for restore.

## 19. Testing Recoverability: Safe and Measurable Drills

### 19.1. Non-Destructive Production Drills

Prefer:
- A dedicated **approved test workspace/repository**.
- **Fictional** Git data and secrets; never copy production credentials.
- Restoring mirror backups into a new test repo without overwriting source repos.
- Rebuilding branch restrictions and merge checks matching production templates.
- Using runners isolated from production networks/credentials.
- Standing up a test webhook receiver and verifying event delivery.
- Testing permissions with test identities rather than using admin accounts to “simulate” regular users.

### 19.2. Recovery Test Matrix

| Case | Test Scenario | Expected Outcome |
| --- | --- | --- |
| **T1** | Restore Git mirror to test repo | Branches/tags/commit SHAs match snapshot. |
| **T2** | Check out commit with LFS pointer | Real binary downloaded/verified, not just pointer. |
| **T3** | New test repo lacks branch rules | Caught before opening merges; rules recreated. |
| **T4** | Repo Read user clones | Succeeds per permissions. |
| **T5** | User without Repo Read clones private repo | Denied. |
| **T6** | Repo Write pushes to restricted `main` | Blocked per policy. |
| **T7** | PR missing approvals/CI | Merge blocked **if enforcement configured and supported by plan**. |
| **T8** | Repo transferred to test workspace | Access groups not assumed intact; verified and re-granted properly. |
| **T9** | Deployment variable not yet re-provisioned | CI fails safely without faking successful deployment. |
| **T10** | Re-provision variable via secret manager | CI health check passes without printing secrets. |
| **T11** | Wrong runner label or runner offline | Job queueing caught and labels/scopes fixed without borrowing prod runners. |
| **T12** | Webhook PR event | Test receiver receives event with proper idempotency. |
| **T13** | OAuth consumer lacks re-granted consent | Integration fails visibly with reauthorization instructions. |
| **T14** | Release image reference | Exact digest/version available in approved registry. |
| **T15** | Outgoing workspace admin stripped of rights | Backup admin retains full control. |
| **T16** | Read paginated snapshot metadata | Zero projects/repos/PRs missed due to pagination. |
| **T17** | Restore audit/review metadata | Exact exportable scope understood; no false claim of full UI history. |
| **T18** | Drill within target time | Actual RTO/RPO measured; gaps assigned owners. |

### 19.3. Evidence to Retain

- Snapshot IDs, timestamps, and checksums.
- Before/after Git ref lists and verified LFS object counts.
- Before/after configuration diffs.
- Redacted pipeline run IDs, CI statuses, and webhook delivery IDs.
- Test matrix results signed by owners.
- Documented exceptions: missing data, insufficient permissions, unsupported APIs, manual restore steps.
- Next scheduled drill date.

**Never test by deleting real repos, deleting real workspaces, or running `git push --mirror` into production.**

## 20. Hands-on Scenario: Taking Over the Payments Workspace

### 20.1. Context

Company Acme has:
- Atlassian organization `Acme`.
- Linked legacy Bitbucket workspace `acme-eng`.
- Project `PAY` with two repos: `payments-api` and `payments-shared`.
- Protected branch `main`, mandatory PR reviews, and CI.
- Pipelines using an internal Linux Docker runner for integration tests and OIDC for production deploys.
- PR webhooks to Jira and analytics integrations.
- Container package `payments-api` used in releases.
- Outgoing lead administrator transferring to another division.

The new Platform team has a **two-week handover**, yet may modify production only after change approval.

### 20.2. Learner Tasks

1. Identify the workspace as legacy-linked and confirm where member administration resides.
2. List organization admins, workspace admins, project/repo admins, and backup owners.
3. Build an asset inventory for both repos: UUIDs, project key, private/public, Git refs, and LFS if used.
4. Define a periodic Git mirror schedule, `fsck` checks, and encrypted backup storage.
5. List PR metadata to export and note limitations against exact restoration.
6. Capture branch restrictions, merge checks, and reviewer defaults.
7. Document user/group permissions, service identities, and tokens/SSH keys requiring re-issuance on handover.
8. List Pipeline steps, deployment environments, runner labels/hosts, and schedules.
9. For secured variables: record **name, scope, secret_ref**, never the value.
10. Create webhook records listing event types, endpoint aliases, and auth secret references.
11. Create OAuth consumer/Jira integration records with owners.
12. Verify live container image versions by digest and pullability.
13. Conduct a DR test inside a test workspace/repo without touching production.
14. Restore Git refs/LFS, then rebuild repo permissions/branch checks from snapshots.
15. Test PR reviews, CI checks, webhooks, and credential health checks.
16. Build a RACI, set target RPO/RTO, and log remaining gaps.
17. Once the outgoing admin transitions, revoke old admin/tokens cleanly post-signoff.
18. Submit a report containing test results, owners, and next review schedule.

### 20.3. Grading Rubric

| Criterion | Passing Standard |
| --- | --- |
| **Scope** | Covers workspace/project/repo/CI/integrations/external dependencies. |
| **Inventory** | Includes owners, UUIDs/URLs, sources, backup methods, restore steps, and evidence. |
| **Git backup** | Uses mirrors and verifies refs; recognizes PR/settings/LFS limits. |
| **Security** | Zero tokens/private keys in unauthorized inventories, logs, or backups. |
| **Policy fidelity** | Branch restrictions/merge checks rebuilt and negative-tested. |
| **CI/CD** | Clear recovery instructions for deployment variables, runners, and OIDC IAM roles. |
| **Migration awareness** | Understands transfers drop access groups and deployment variables do not auto-transfer. |
| **RPO/RTO** | Targets defined, measured results logged, gaps owned. |
| **Operations** | Includes backup admins, offboarding, and recovery runbooks. |
| **Sign-off** | Includes sign-offs, test evidence, and transparent exceptions. |

## 21. Troubleshooting Common Failures

| Issue | Possible Cause | Resolution |
| --- | --- | --- |
| Mirror clone succeeded yet PR comments missing | PRs do not live in Git history | Export PR metadata separately into retention-governed storage. |
| Git restored yet LFS binaries missing | Only Git pointers backed up | Back up/restore LFS objects; verify checkouts. |
| Repo transferred owner yet teams locked out | Transfers drop access groups and don't inherit defaults | Re-grant repo/project groups via right owner and test. |
| `bitbucket-pipelines.yml` exists yet deploys fail | Missing deployment variables, runners, secrets/IAM | Rebuild environments, vars, runners, IAM per inventory. |
| Cannot copy secret from UI | Secured variables cannot be exported in plaintext | Re-issue/rotate from secret manager; don't try scraping logs. |
| Pipeline queues endlessly | Runner offline or mismatched labels/scopes | Check runner inventory, registrations, capacity. |
| Webhooks still target old workspace/repo | URLs/consumers bound to old workspace ID | Update endpoint/config on both ends; test delivery. |
| OAuth app breaks post-transfer | Clients/grants/tokens invalidated | Re-register/re-authorize via owner; avoid reusing old secrets. |
| Jira issues missing after Git restore | Jira lives outside Git data | Restore Jira under its own plan; verify connection. |
| Branch rules appear in snapshot yet PR merges unchecked | Wrong scope/enforcement/plan or rule unapplied | Run negative test; verify Premium requirements. |
| Repo clone returns 403 post-workspace move | Project/repo permission, account access, or wrong token | Check ACL layers and credentials step by step. |
| Incoming workspace admin cannot invite users | Org-provisioned workspace; app access lives in Atlassian Admin | Route request to org/user access admin. |
| Git mirror exists yet full PR UI cannot be recreated | Backups lack server-side PR history | State limits honestly; never claim full clone fidelity. |
| Older release package versions lost | Git source differs from registry artifacts | Enforce image/package retention/replication and verify digests. |
| Backup script captures only first 100 repos | Ignored `next` pagination | Paginate completely and reconcile inventory counts. |
| Critical audit events missing | Retention/feature/plan differences or late export | Verify log sources and retention; plan archiving per policy. |
| Admin handoff locked everyone out of workspace | Missing backup owner or broken IAM flow | Use emergency access runbook; don't broadly disable security controls. |

## 22. Workspace Handover Checklist

**Scope and Accountability**
- [ ] Workspace ID/UUID, org link status, and user-management model verified.
- [ ] Primary/backup owners, escalation paths, and RACI established.
- [ ] Complete project/repository list gathered with pagination handled.
- [ ] External systems (Jira, cloud IAM, registries, webhook receivers) have owners.
- [ ] Unknown or unexportable items tracked with owners and follow-up tasks.

**Git and Metadata**
- [ ] Scheduled Git mirror backups running with ref verification.
- [ ] LFS-enabled repos have separate binary backup/restore workflows.
- [ ] Critical Downloads, wikis, snippets, and Packages inventoried.
- [ ] PR review/audit history has an export/retention plan with explicit limitations.
- [ ] Backup store encrypted, ACL-protected, retention-governed, immutable, and integrity-checked.

**Permissions and Policies**
- [ ] Organization/workspace/project/repo admins and backup admins recorded.
- [ ] Users/groups and Read/Write/Admin snapshotted appropriately for workspace model.
- [ ] Branch restrictions, merge checks, default reviewers, and merge strategies recorded.
- [ ] Repo permissions and merge controls verified post-restore.
- [ ] Tokens/keys list owners and secret references; zero plaintext attached.

**Pipelines, Integrations, and Releases**
- [ ] Pipelines YAML, enabled state, schedules, and runners documented.
- [ ] Variables record scope/key/secured flag and re-provisioning source.
- [ ] Deployment environments/permissions/OIDC trusts inventoried.
- [ ] Webhook events/endpoints/secret refs and OAuth/Jira integrations have owners.
- [ ] Container/package versions and digests recorded alongside commits/pipelines.
- [ ] CI tests and deployment health checks target only approved environments.

**Recovery and Sign-Off**
- [ ] Owner-approved RPO/RTO targets established rather than inferred from vendor SLAs.
- [ ] Ordered restore runbook exists, running read-only checks before mutations.
- [ ] Drilled in a test workspace/repository with PASS/FAIL results recorded.
- [ ] Negative tests executed for permissions and branch merge checks.
- [ ] Unexportable/unrestorable limits documented transparently.
- [ ] Sign-off, cutover/rollback plan, and periodic review date established.
- [ ] Outgoing admin rights/credentials revoked only after verifying successful takeover.

## 23. Official Atlassian References

1. [Bitbucket Cloud — Backup Git repositories](https://support.atlassian.com/bitbucket-cloud/kb/backup-git-repositories/) — mirror clones, Atlassian-operated snapshots, and support scope for core repository content recovery; updated 09/11/2026.
2. [Migrate a Bitbucket Cloud workspace to another workspace](https://support.atlassian.com/bitbucket-cloud/kb/how-to-migrate-a-bitbucket-cloud-workspace-to-another-workspace/) — creating projects, transferring repos, groups/permissions, deployment variables, workspace settings, and URLs.
3. [Transfer repository ownership](https://support.atlassian.com/bitbucket-cloud/docs/transfer-repository-ownership/) — destination acceptance required, repo URL changes, access groups not automatically preserved.
4. [Bitbucket Cloud REST API — Workspaces](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-workspaces/) — workspace metadata and project lists.
5. [Bitbucket Cloud REST API — Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/) — repo listings, settings, and webhooks.
6. [Bitbucket Cloud REST API — Branch restrictions](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-branch-restrictions/) — listing/configuring branch protections and scopes.
7. [Bitbucket Cloud REST API — Pullrequests](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/) — PR records and activity APIs.
8. [Bitbucket Cloud REST API — Pipelines](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pipelines/) — pipelines configs, variables, runs, and APIs.
9. [Bitbucket Cloud REST API — Webhooks](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-webhooks/) — webhook events and integration inventories.
10. [Bitbucket Cloud — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/) — secured variables, scopes, and secret management limits.
11. [Bitbucket Cloud — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/) — branch/merge controls, default reviewers, and settings.
12. [Bitbucket Cloud — Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/) — objects outside Git and storage workflows.
13. [Bitbucket Cloud — What is a workspace?](https://support.atlassian.com/bitbucket-cloud/docs/what-is-a-workspace/) — org-provisioned vs. legacy-linked user administration.
14. [Bitbucket Cloud — Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/) — registry packages, versions, and access controls.
15. [Bitbucket Cloud audit log events](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-audit-log-events/) — audit events and scope.
16. [Atlassian Organization admin roles](https://support.atlassian.com/user-management/docs/what-are-the-different-types-of-admin-roles/) — org/app/user access roles during handovers.
17. [Bitbucket Cloud — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — quality gate enforcement and plan differences.

## 24. Key Takeaways

**Workspace handover must transfer both operational capability and recoverability, not merely Git URLs or admin logins.** Build an inventory spanning workspace → project → repository → PR/CI/CD/integrations, capturing owners, criticality, configuration sources, secret references, backup methods, runbooks, and last restore tests. `git clone --mirror` backs up **Git history/refs**, yet does not capture **LFS binaries, PR reviews, branch rules, secured variables, webhooks, Packages, or runner registrations**. When moving workspaces, verify **access groups**, recreate project/workspace settings and **deployment variables**, and never assume everything follows the repo automatically. Finally, manage permissions according to the Atlassian organization/Bitbucket workspace model, keep secrets out of handover records, drill restorations in isolated environments, and sign off using **positive/negative tests** alongside measured RPO/RTO. A solid handover lets the incoming team know **who is accountable, what they can do, how to recover, and what evidence proves the system is genuinely safe after an incident**.
