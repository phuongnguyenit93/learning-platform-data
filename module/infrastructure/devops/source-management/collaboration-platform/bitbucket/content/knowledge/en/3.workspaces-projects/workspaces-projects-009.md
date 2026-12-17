# Naming Conventions, Ownership, and Administrative Handover on Bitbucket

## Learning Objectives

After this lesson, learners can:

1. Establish consistent naming conventions for **workspaces, projects, repositories, permission groups, branches, and tags** on Bitbucket.
2. Distinguish **business owner**, **technical owner**, and **accounts with administrative privileges** on the platform.
3. Design a responsibility matrix, least-privilege access, and backup coverage when a maintainer or administrator is absent.
4. Execute an **administrative handover** process covering inventory, responsibility transfer, access verification, credential replacement, and revoking old permissions.
5. Identify impacts of renaming, transferring owning teams, or changing permissions on pull requests, Bitbucket Pipelines, webhooks, runners, and release workflows.

This lesson belongs to the **Workspaces and projects** chapter of the **COLLABORATION_BITBUCKET** module. It focuses on organizing collaborative development on Bitbucket across workspaces, Git repositories, and access permissions so subsequent steps—such as branch management, pull requests, code reviews, merge checks, Pipelines, and source code security—have clear accountability.

> **Scope:** Examples target **Bitbucket Cloud**. Bitbucket Data Center, service plans, and Atlassian configurations may use different role names, permission scopes, and user management mechanisms. Names and configurations in this lesson are **governance recommendations**, not defaults or rules automatically enforced by Bitbucket.

## 1. Why Are Conventions and Ownership Needed From the Start?

Suppose an organization has five engineering teams, each creating repositories however they like:

- `NewRepo`, `service-final`, `app2`, and `backend-copy` convey neither the system nor the function.
- A repo's owner is a personal account of someone who left the company.
- It is unclear who can edit branch restrictions, approve PRs, or manage deployment keys.
- A pipeline or webhook still uses a token created by a former employee, yet no one knows its permission scope or expiration.

The consequence is not merely difficulty finding code. Even a small change can stall because nobody knows who should review, who has access to fix CI/CD failures, or who is accountable during a production incident.

**Naming conventions** make resources identifiable. **Ownership** defines who is accountable for the resource. **Administrative handover** ensures accountability and operational continuity when staff, teams, or product scopes change. All three elements must be designed together.

### 1.1. Levels of Entities Requiring Governance

```mermaid
flowchart TB
    O["Organization / Identity Management Unit<br/>(if applicable)"] --> W["Workspace: acme-engineering"]
    W --> P1["Project: COMMERCE<br/>Commerce Platform"]
    W --> P2["Project: PLATFORM<br/>Platform Services"]
    P1 --> R1["Repository: checkout-api"]
    P1 --> R2["Repository: catalog-api"]
    P2 --> R3["Repository: shared-ci-templates"]
    P2 --> R4["Repository: infra-modules"]
    R1 --> G["Branch • PR • Pipeline • Webhook"]
```

In Bitbucket Cloud:

| Level | Core governance question | Example |
| --- | --- | --- |
| **Atlassian organization/identity** | Who manages accounts, login policies, and employee lifecycle if the organization uses this setup? | Enterprise identity management team. |
| **Workspace** | Which team/organization gathers repositories and manages members and access permissions? | `acme-engineering`. |
| **Project** | Which product line or capability do the repositories belong to? | `COMMERCE` – Commerce Platform. |
| **Repository** | Which service/component's code and change history are stored here? | `checkout-api`. |
| **Branch/PR** | What change is under development, who reviews it, and under what policy is it merged? | `feature/COM-142-tax-rule`. |
| **Integrations** | Which systems can read code, run CI/CD, or act via tokens/webhooks/runners? | Bitbucket Pipelines, testing services. |

Atlassian organization admin privileges, workspace admin privileges, repository permissions, and integration service privileges **should not be treated as identical**. Verify the actual features and roles in your deployed environment.

## 2. Designing Naming Conventions

An effective convention must be **readable, predictable, consistent, and durable** across personnel or technology changes. Names should describe a component's long-term responsibility rather than being tied to an individual or a short-term campaign.

### 2.1. General Rules

Recommended set of principles:

1. Use short, meaningful terms common across the organization; standardize naming language across the entire workspace.
2. For **slugs** used in URLs and Git commands, prefer lowercase letters, digits, and hyphens `-` where supported by the UI.
3. Avoid spaces, special characters, or Vietnamese diacritics in slugs unless necessary; **display names** can be more human-friendly.
4. Do not name resources after personal account owners, temporary states (`new`, `latest`, `final-v2`), hostnames, or passwords.
5. Avoid overly generic names (`backend`, `repo1`) or overly specific volatile deployment details (`java8-service-prod-final`).
6. Maintain a team-agreed glossary of abbreviations: `api`, `web`, `infra`, `docs`, `sdk`. Do not use two different abbreviations for the same concept.
7. Check field limits, uniqueness, and valid characters in the Bitbucket UI **before creating**, as slugs, project keys, and Git branches have different rules.

### 2.2. Workspace Conventions

A workspace is a major collaboration and resource management boundary. Its name should reflect a **long-term unit or scope**.

| Situation | Suggested name | Why |
| --- | --- | --- |
| Primary engineering department workspace | `acme-engineering` | Stable even as members change. |
| Managed sandbox workspace | `acme-dev-sandbox` | Distinguishes testing zone from primary production operations. |
| Workspace for a specific individual | `anhs-team-final` | **Not recommended**: hard to hand over and misrepresents ownership. |
| Workspace with unclear purpose | `workspace-02` | **Not recommended**: lacks usage context. |

Do not create a new workspace for every microservice or environment just to make names look neat. Decisions to split workspaces should be based on **access boundaries, governance policies, resource lifecycles, and isolation needs**, after weighing operational overhead.

**Display name and slug:** Some display name fields may differ from the identifier used in URLs. Document both in governance records. Do not assume changing a display name automatically preserves or updates all URLs and integrations as desired.

### 2.3. Project and Project Key Conventions

A project groups repositories related to a product, business domain, or shared platform. Projects should be broad enough to be meaningful for governance yet narrow enough to know which team is accountable.

| Project display name | Illustrative project key | Repository group |
| --- | --- | --- |
| Commerce Platform | `COMMERCE` | `checkout-api`, `catalog-api`, `order-events` |
| Identity Services | `IDENTITY` | `auth-api`, `identity-web` |
| Platform Engineering | `PLATFORM` | `infra-modules`, `ci-templates` |

The project key is a **separate identifier** from the display name and must follow constraints of the Bitbucket UI/version in use. If using issue tracker codes such as `COM-142`, confirm which issue system that code belongs to; **Bitbucket project keys and Jira project keys do not have to match**.

Do not use projects as a substitute for access-control policies when the platform/plan does not support desired permissions at that level. Governance documentation must state clearly whether permissions are enforced at the **workspace, project, or repository** level.

### 2.4. Repository Conventions

Simple naming pattern:

```text
<domain>-<component>[-<kind>]
```

Where:

- `domain`: domain or product if disambiguation is needed, e.g., `order`, `payment`, `identity`.
- `component`: specific service or library, e.g., `checkout`, `events`, `client`.
- `kind`: component type when useful, e.g., `api`, `web`, `infra`, `sdk`, `docs`.

Intentional examples:

| Repository | What it holds | Suggested owner |
| --- | --- | --- |
| `checkout-api` | API for checkout/order processing | Checkout Team. |
| `catalog-web` | Web application displaying the catalog | Catalog Team. |
| `payment-events` | Schemas and payment event processing components | Payments Team. |
| `infra-modules` | Shared IaC modules | Platform Team. |
| `ci-templates` | Shared pipeline templates | Platform/DevEx Team. |

**Avoid redundant information.** If a repo already lives in the Commerce project and everyone knows the context, `checkout-api` is usually clearer than `company-commerce-team-checkout-api-service`. However, if teams frequently search across or move repos between projects, a domain prefix helps avoid name collisions and lost context.

**A repository name does not prove ownership.** Even if the name contains `platform`, you must still document which team operates it, what data it affects, the approval workflow, and incident escalation contacts.

### 2.5. Branch, Tag, and Permission Group Conventions

These conventions connect code management work with PRs and CI/CD:

| Object | Suggested pattern | Example | Notes |
| --- | --- | --- | --- |
| Feature branch | `feature/<issue>-<slug>` | `feature/COM-142-cart-validation` | Each change should have a clear goal. |
| Bug fix branch | `fix/<issue>-<slug>` | `fix/COM-155-duplicate-order` | Distinguishes bug fixes from features. |
| Hotfix branch | `hotfix/<issue>-<slug>` | `hotfix/COM-201-payment-timeout` | Tied to emergency handling workflow. |
| Main branch | `main` | `main` | Another name may be used if already established; avoid renaming arbitrarily. |
| Release tag | `v<major>.<minor>.<patch>` | `v2.3.1` | Suitable when the product follows Semantic Versioning. |
| Maintainer group | `bb-<team>-maintainers` | `bb-checkout-maintainers` | Identifies the group permitted to manage the repo per policy. |
| Reviewer group | `bb-<team>-reviewers` | `bb-checkout-reviewers` | View/approval permissions must be verified in the platform. |

The strings in this table are internal conventions and **do not grant permissions by themselves**. A branch named `hotfix/*` is not automatically exempt from merge checks either. When configuring branch restrictions, pipeline triggers, and naming rules, ensure patterns match actual branch names.

If the team includes issue IDs in branch names, pick one standard and align it with the work-tracking system. Avoid embedding customer data, secrets, or personal data in branch names or PR titles because they commonly appear in logs and activity histories.

## 3. Separating Ownership From Technical Platform Permissions

An organization may have repository `checkout-api` **business-owned by the Checkout team**, while the **workspace administrator** sits in the Platform team. These two roles are not interchangeable.

| Proposed governance role | Responsibilities | Must it be a separate Bitbucket role? |
| --- | --- | --- |
| **Business owner / service owner** | Defines goals, risk tolerance, security requirements, and approvers for major changes. | No; it is an organizational accountability. |
| **Technical owner / maintainer** | Responsible for architecture, code quality, reviews, testing, and technical incident handling. | Not necessarily; can map to repository permissions and groups. |
| **Workspace administrator** | Manages workspace settings, members, and permissions within allowed scope. | Has corresponding administrative permissions in Bitbucket, depending on version/plan. |
| **Repository administrator** | Manages settings and permissions on a repository when granted. | Technical permission; scope and naming must be verified. |
| **Security / identity administrator** | Manages identities, authentication policies, access revocation, and incident reviews. | May sit in Atlassian organization/IdP or another system. |
| **CI/CD owner** | Accountable for pipelines, runners, deployment secrets, and environment access. | Operational accountability spanning multiple systems. |
| **Backup owner** | Steps in when the primary owner is absent or leaves the team. | Assigned by the organization; must hold appropriate permissions when needed. |

**System permissions answer "who can execute the action?"; ownership answers "who is accountable for ensuring the action is done properly?".** An individual with admin permissions is not necessarily authorized to make business decisions.

### 3.1. Illustrative RACI Responsibility Matrix

RACI: **R – Responsible** (executes), **A – Accountable** (final accountability), **C – Consulted** (provides input), **I – Informed** (kept updated).

| Activity | Service owner | Tech lead | Workspace admin | Security/Identity | CI/CD owner |
| --- | --- | --- | --- | --- | --- |
| Approve creating a repository for a new service | A | R | C | C | I |
| Create repo, apply conventions, and configure initial permissions | C | A | R | C | I |
| Select review policies and merge checks | A | R | C | C | C |
| Manage CI/CD connections and deployment permissions | C | C | I | C | A/R |
| Periodic member permission review | A | C | R | C | I |
| Revoke access when staff leave the team | I | C | R | A | R (for related tokens/runners) |
| Approve ownership handover | A | R | R | C | C |

This is an **example assignment**, not fixed Bitbucket permissions. For rows with multiple executors, the team should specify the coordinating unit and deliverable; every decision must have **one clear A role/person** in the live matrix. RACI can be adapted for smaller organizations as long as no critical activity lacks accountability.

### 3.2. Least-Privilege Access by Group

Rather than granting direct permissions per person across many repos, prefer managing **groups** if the workspace and identity management model support them:

```text
Workspace: acme-engineering
Project: COMMERCE
Repository: checkout-api

Internal responsibility groups:
  bb-workspace-admins       -> administer workspace when authorized
  bb-checkout-maintainers   -> manage settings/merges per policy
  bb-checkout-contributors  -> create branches and contribute code
  bb-checkout-reviewers     -> review PRs within permitted scope
  bb-security-auditors      -> read-only access if policy permits
```

Do not infer permissions solely from a group name: `bb-checkout-reviewers` is called "reviewers," yet **read, write, approval, and merge rights** must still be verified in Bitbucket settings. Exact permission tiers vary by Bitbucket Cloud/Data Center and service plan.

Operational principles:

- Grant **read** only to those who need to inspect code, **write** to those who genuinely need to contribute, and **admin** to those accountable for configuration.
- Minimize direct per-user grants where possible; moving users between groups simplifies control during handovers.
- Avoid concentrating admin rights in a single person. Maintain an approved backup person or recovery procedure, without sharing personal accounts.
- Restrict direct pushes to primary branches with branch restrictions and apply merge checks/reviews commensurate with risk.
- Audit **effective permissions** rather than just role names: a user can receive permissions from multiple levels or multiple groups.
- When using an Atlassian organization and enterprise identity system (SSO/SCIM or equivalent), clarify **where groups and permissions are managed** to avoid editing the wrong layer.

> **Risk example:** A reviewer is authorized to approve PRs per workflow, yet inadvertently also holds permission to bypass branch checks at another tier. Having enough approvals ceases to provide effective protection if bypass paths are ungoverned. Inspect both restriction settings and lists of users with special exemptions.

## 4. Every Repository Must Have an Ownership Record

An ownership record can be maintained in an internal catalog or project documentation. The record must be **discoverable by responsible parties**, updated alongside changes, and free of secrets.

### 4.1. Fields to Maintain

| Field | Purpose | Example |
| --- | --- | --- |
| Workspace + project + repository | Uniquely identifies the resource within the organization | `acme-engineering / COMMERCE / checkout-api` |
| Repository URL | Access the right repo and avoid slug confusion | Bitbucket URL copied from UI |
| Business/service owner | Person accountable for the product or service | Checkout Team, Product Owner role |
| Technical owner | Team holding technical accountability | Checkout Engineering |
| Primary maintainer and backup | Primary/alternate points of contact | Managed contact role or group |
| Workspace/repo admin | Who has permission to administer and manage groups? | `bb-workspace-admins`, `bb-checkout-maintainers` |
| Data classification | Sensitivity level of code, logs, and integrations | Internal |
| Primary branch and merge policy | Process for bringing code into the release line | `main`, requires PR + tests |
| CI/CD and environments | Related jobs, runners, secrets, deployment permissions | Test and staging pipelines |
| Integrations | Webhooks, tokens, external apps | Webhook to CI service |
| Support channel and runbook | How to reach out when pipelines fail or repo access is lost | Internal support channel |
| Last reviewed date | Evidence that the record is actively maintained | Date from review cycle |

Example of a minimal technical record in YAML **solely to illustrate an ownership document** (not a Bitbucket config file and containing no credentials):

```yaml
repository:
  workspace: acme-engineering
  project_key: COMMERCE
  slug: checkout-api
  default_branch: main

ownership:
  service_owner: checkout-product
  technical_owner: checkout-engineering
  primary_maintainer: checkout-maintainers
  backup_team: platform-engineering

governance:
  visibility: private
  change_process: pull-request
  ci_owner: checkout-engineering
  escalation: internal-checkout-oncall
  last_reviewed: "2026-12-01"
```

The date is illustrative only; use an actual review date in practice. Avoid using a single personal email as the sole contact; provide a support channel or backup team able to take over.

### 4.2. Definition of Done When Creating a New Repository

When initializing a repo, do not stop at clicking "Create repository." Minimum governance deliverables include:

1. Workspace/project/repo identified per convention, with proper privacy level chosen.
2. Technical owner team and service owner confirm accountability.
3. Primary and backup maintainers plus contact/escalation mechanism established.
4. Group-based access permissions verified; at least one authorized person holds valid admin capability if the primary owner is absent.
5. Main branch, PR rules, and branch restrictions/merge checks designed according to available features.
6. README explains repository purpose, how to run tests locally, how to contribute, or where to find the runbook.
7. Pipelines/integrations/secrets (if any) have an owner and documentation on purpose and permission scope.
8. Ownership record registered in the team's lookup catalog with a review schedule.

A small documentation repo does not require full CI/CD, but if any pipeline, runner, or webhook exists, its manager must be documented.

## 5. Administrative Handover: Verifiable Transfer of Accountability

Common scenarios:

- A tech lead transfers to another team or leaves the company.
- The Platform team takes over a repository previously managed by a product team.
- A workspace is restructured or a product graduates from an experimental group to an operations team.
- The owner of an old token/runner no longer has sufficient permissions, yet the pipeline must keep running.
- Emergency takeover is required when the primary administrator loses access.

A **successful handover** is more than adding the new person's name to a group. The recipient must **know which resources they own, be able to carry out their responsibilities, and have a recovery path when incidents occur**.

### 5.1. Phase A — Inventory and Confirm Scope

The outgoing owner and incoming recipient jointly compile a list within authorized scope:

| Item | Mandatory questions |
| --- | --- |
| Workspace and project | Which workspace, which project? Which repos are in scope? |
| People/access permissions | Who currently has admin, write, review, merge, or bypass rights? Which groups/levels grant them? |
| Branches/releases | What is the main branch? What branch restrictions, merge checks, tags, or release schedules exist? |
| CI/CD | Which pipelines are running? Who can edit configs, secrets, and deployment permissions? |
| Webhooks and integrations | Which endpoints and external systems receive events? Who owns the endpoints and credentials? |
| Runners | Are there self-hosted runners? Who maintains the host, security patches, and network access? |
| Secrets/service accounts | Do tokens, SSH/deploy keys, and secured variables have owners, scopes, and rotation plans? |
| Other dependencies | Are Jenkins, Jira, registries, Terraform, databases, or deployment environments linked? |
| Operations | Where are runbooks, alerts, on-call channels, incident approvers, and rollback mechanisms? |

Define the **handover target** clearly: transferring business ownership, technical admin rights, deployment rights, or all of them? Transferring ownership without managing related tokens leaves effective control with the previous owner.

### 5.2. Phase B — Confirm Recipients and Configure Permissions

1. The service owner or delegated lead approves the handover scope and recipient list.
2. Identify the new **primary owner** and **backup owner**, contact channels, and effective date.
3. An authorized administrator grants permissions via the proper mechanism: workspace/group membership, repo permissions, or identity management system.
4. The recipient signs in with **their own account**, verifying they can read the repository, view configurations under their responsibility, and perform granted administrative actions.
5. If admin management is split between Bitbucket workspace and Atlassian organization, coordinate with the right admin team at each tier.
6. Never transfer access by sharing passwords, login sessions, or the outgoing person's personal SSH keys.

**Critical order:** Grant and verify permissions for the recipient **before** revoking the outgoing person's permissions. Revoking the last admin before verifying replacement access can force a support recovery request.

### 5.3. Phase C — Hand Over DevOps Integrations

An ownership record only holds value if operational components continue running:

**Bitbucket Pipelines**

- Inspect `bitbucket-pipelines.yml` and confirm which branches/events trigger critical pipelines.
- Identify who owns secured variables at workspace/repository/deployment scope per actual configuration.
- Verify staging/production deployment permissions, approvers, and rollback paths.
- Run test executions in permitted environments; never use production for ad-hoc testing.

**Webhooks**

- List endpoint URLs, subscribed event types, receiving system owners, and request verification methods.
- Verify the receiving system is running and the incoming owner has permission to configure/inspect logs when events fail.
- If a webhook uses a secret tied to the former owner, coordinate safe replacement and re-test.

**Runners**

- Confirm the server/infrastructure team maintaining the runner, update procedures, and monitoring.
- Check that the runner remains registered and can execute an appropriate test job.
- Review network access, service accounts, secrets, and pipeline scopes permitted to use the runner.

**Tokens, Keys, and Service Accounts**

- Inventory by **identifier, purpose, owner, permission scope, and expiration**; never copy secret values into handover records.
- Prefer integration-specific authentication mechanisms or organization-managed service accounts where supported by product/policy.
- Replace and revoke tokens/keys tied to former personal accounts using a tested transition procedure.
- If secret exposure is suspected, follow incident response procedures rather than merely transferring ownership on paper.

### 5.4. Phase D — Independent Verification

The recipient personally performs or witnesses representative checks (in a test repo/environment or authorized branch):

| Verification test | Expected evidence |
| --- | --- |
| Sign in and view private repo | Recipient accesses it using their own account. |
| View/update delegated configurations | Can operate within the new role's boundaries without the former owner's account. |
| Create test branch and PR | Can participate in the code review flow per policy. |
| Verify merge checks | Unmet PRs are blocked or warn accurately per actual config/plan. |
| CI pipeline runs successfully | Result links to the commit and logs are viewable by the recipient. |
| Test related webhooks/runners | Evidence that events are received or test jobs execute properly without exposing secrets. |
| Test escalation/recovery path | Recipient knows whom to contact if access is lost or pipelines break. |

**Do not perform destructive actions to "prove you are an admin."** Use read operations, reversible edits, or test environments, and document anything untestable in the handover record.

### 5.5. Phase E — Revoke Old Permissions and Close Handover

Once the recipient verifies successfully:

1. Update the ownership record, runbooks, on-call channels, approvers, and support contacts.
2. Revoke unneeded group/repository/workspace permissions of the outgoing person on the agreed effective date.
3. Replace credentials/integrations tied to the former owner and re-check CI/CD impact.
4. Verify no "orphaned" webhooks, runners, tokens, or deployment permissions remain.
5. Record the date, scope, test evidence, approver, and open items in the internal change management system.
6. Re-confirm at least one backup person holds takeover privileges when the primary administrator is absent.

```mermaid
flowchart TD
    A["Define scope<br/>and new owner"] --> B["Inventory repos, permissions,<br/>pipelines, webhooks, runners"]
    B --> C["Approve<br/>handover"]
    C --> D["Grant permissions to<br/>recipient"]
    D --> E["Recipient independently verifies<br/>repos and integrations"]
    E --> F{"Verification passed?"}
    F -- "No" --> G["Fix permissions/integrations<br/>and retry"]
    G --> E
    F -- "Yes" --> H["Rotate secrets,<br/>revoke old permissions"]
    H --> I["Update ownership,<br/>records, and review schedule"]
```

**Handover closure criteria:** Primary and backup owners exist, permissions are valid, critical CI/CD operates or has an accepted mitigation plan, old permissions are revoked, records are discoverable, and remaining risks are assigned to owners.

## 6. What Risks Come With Renaming or Restructuring Workspaces/Projects/Repositories?

Naming conventions should be agreed upon early because renaming/moving resources can impact:

- **Git remote URLs:** developer machines, external CI, or deployment scripts may still reference old URLs.
- **Webhooks and API integrations:** repository filters, workspace slugs, paths, or IDs may be stored in external configurations.
- **Pipelines and runners:** triggers, environment variables, deployment permissions, or runner configs may depend on repo/workspace.
- **Access permissions:** repositories changing governance boundaries may require reconfiguring groups and branch restrictions.
- **Documentation:** READMEs, wikis, dashboards, runbooks, PR/issue links, and release trackers may reference old names.

Do not assume Bitbucket redirects all old URLs or automatically transfers all permissions/integrations after a rename. Behavior depends on the action type and product version.

### Controlled Renaming Workflow

1. **Identify the reason:** typo in old name, product change, or just a change of owner? If only the owner changes, **usually no slug change is needed**.
2. **Inventory dependencies:** remote URLs, CI/CD apps, webhooks, runners, scanners, documentation, deployment configs, and API clients.
3. **Evaluate permissions:** who can rename or move projects/workspaces? How does it affect privacy and effective permissions?
4. **Select timing and recovery plan:** notify the team and avoid sensitive release windows.
5. **Execute supported operations:** use official Bitbucket capabilities and valid permissions; do not assume repos can be moved between any workspaces in one click.
6. **Update clients and integrations:** for example, when the remote URL has changed and been verified:

   ```bash
   git remote -v
   git remote set-url origin git@bitbucket.org:acme-engineering/checkout-api.git
   git ls-remote origin
   ```

   Commands are illustrative only. Replace the URL with the actual new address from the UI and ensure the repository has been moved/renamed properly.
7. **Test before closing:** fresh clone, fetch, push on an allowed test branch, PR, pipeline, webhook, and dependent paths.
8. **Record the change:** update the ownership catalog, documentation, and decision history.

**Never use `git push --force` to solve wrong-URL or lost-permission errors.** Force push does not fix remote/permission settings and can overwrite branch history.

## 7. Real-World Scenario: Handing Over a Repository When a Tech Lead Changes Teams

### Context

The Checkout team owns repo `checkout-api` in project `COMMERCE` under workspace `acme-engineering`. The outgoing tech lead holds repository admin rights; a staging deployment pipeline uses credentials managed by that lead. The new tech lead starts in one week. The team plans to continue releasing during the transition.

**Goal:** Zero disruption to review/merge permissions and staging pipelines; ensure the incoming lead can perform administrative tasks without relying on the former lead's account.

### Handover Plan

| Timing | Action | Coordinator | Evidence |
| --- | --- | --- | --- |
| Pre-handover | Inventory repo, permission groups, `main` rules, pipelines, webhooks, and related secrets. | Outgoing tech lead + Platform | Resource and risk inventory. |
| Pre-handover | Confirm recipient, backup, and service owner approval. | Service owner | Handover decision. |
| During handover | Authorized workspace/repo admin grants appropriate permissions to recipient. | Workspace admin | Access verified by recipient. |
| During handover | Recipient executes a test PR, views CI status, and checks config permissions within granted scope. | Incoming tech lead | PR and test results. |
| During handover | CI/CD owner migrates secrets/integrations off personal credentials where possible; re-tests staging. | CI/CD owner | Successful pipeline run. |
| Post-verification | Revoke unneeded permissions of outgoing lead; update contacts and runbooks. | Workspace admin + Security | Permission change log and ownership record. |
| Closure | Recipient and service owner confirm handover and list open items. | Service owner | Approved handover record. |

### What If an Error Is Found During Handover?

For example: the incoming lead can view the repo but **cannot access deployment settings**. Do not declare the handover complete. First identify which permission is missing, which layer manages it, and who is authorized to grant it; then re-test with the recipient's account.

If a deployment token depends on the old account, schedule replacement with a team-managed mechanism and run staging verification. Never copy the old token into a file or chat as a "temporary workaround." If secret exposure is discovered, switch to security incident handling per organizational policy.

**Lesson learned:** A repository does not need renaming merely because the tech lead changes. What must change are the ownership record, permissions, operational accountability, and related credentials.

## 8. Common Mistakes and How to Prevent Them

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Naming repositories after people, "new", "final" | Hard to find and fragile when owners change | Name by business domain and component responsibility. |
| Confusing display name, slug, and project key | Broken URLs, scripts, and integrations during renames | Document each identifier clearly and verify in Bitbucket. |
| Only one person holds admin rights | Loss of operational capability when that person is away | Maintain an approved backup admin and recovery mechanism. |
| Assigning ownership to an individual without an accountable team | No escalation path or successor | Record service owner, technical owner, and backup team. |
| Granting admin broadly "to avoid getting blocked" | Increases risk of accidental edits or privilege misuse | Apply least privilege; audit effective permissions. |
| Sharing admin accounts | Cannot trace who performed actions | Provision individual accounts and groups; scope service accounts by purpose. |
| Handover consisting only of docs and a password list | Old permissions/integrations linger or get lost | Verify with the new account, rotate secrets, revoke old permissions. |
| Changing workspace/repository slug without checking CI/CD | Fetch/push, webhooks, and deploys can stop working | Inventory, update dependencies, and run end-to-end tests. |
| Believing "approved PR" means all merge checks are enforced | Controls bypassed due to varying configs/plans | Check current policies and test actual merge-blocking behavior. |

## 9. Practice Exercise: Designing Governance and Simulating a Handover

**Context:** A hypothetical organization has two teams, **Commerce** and **Platform**, both using Bitbucket Cloud. Commerce owns `checkout-api` and `catalog-web`; Platform maintains `ci-templates` and `infra-modules`. A Commerce maintainer is transferring teams. You need to prepare the records and handover plan.

### Part A — Designing Naming Conventions

1. Propose one workspace, two projects, and four repositories following the rules in Section 2.
2. Name at least three permission groups for developers, maintainers, and security reviewers.
3. Provide branch naming patterns for feature/fix branches and an example release tag; explain why personal names or secrets must never appear in branch names.
4. Write a short set of rules (5–8 sentences) for newcomers to follow when creating repositories.

### Part B — Designing Ownership

1. Fill in an ownership record for `checkout-api` including service owner, technical owner, primary/backup, main branch, CI/CD manager, and escalation channel.
2. Build a desired permission table: **read, write, administer, review/merge, deploy** across groups. Clearly indicate which permissions are set in Bitbucket and which belong to external CI/CD or identity management systems.
3. Define rules for `main`: PR, review, CI results, and emergency handling; note that check enforcement depends on configuration/service plan.

### Part C — Simulating a Handover

1. Create an inventory checklist for repos, permissions, pipelines, webhooks, runners, and secrets.
2. Identify who approves the handover and who serves as backup recipient.
3. Present at least three checks **the recipient must independently verify** before revoking old permissions.
4. Draft handover closure criteria and a list of unresolved risks (if any).

**If you have an authorized practice workspace:** You may create a private demo repository and test permissions with valid accounts without self-granting admin on shared resources. **If studying theoretically:** Submit diagrams and simulated governance tables; no real tokens, webhooks, or runners need to be created.

### Evaluation Criteria

| Criterion | Meets requirements when |
| --- | --- |
| Naming conventions | Names reflect purpose, are consistent, do not depend on individuals, and distinguish display name/slug/key. |
| Ownership | Service owner, technical owner, primary, and backup are clearly identified. |
| Permissions | Demonstrates least privilege and accurately identifies where each permission type is configured. |
| Handoff | Includes inventory, approval, granting access first, testing, revoking old access, and retaining evidence. |
| DevOps | Addresses impacts on PRs, merge checks, pipelines, webhooks, runners, secrets, and releases. |
| Security | Does not share personal credentials or use destructive actions to prove permissions. |

## 10. Self-Check Questions

**1. Why shouldn't repositories be named after the person responsible for them?**  
Because people change roles, whereas repositories need durable, meaningful identifiers. Ownership should be an updatable record, not hardcoded into the slug.

**2. Is a project key always identical to a Jira project key?**  
No. The two systems have separate fields and constraints; only share conventions when the organization has verified and decided to do so.

**3. Does having admin permissions mean someone is the service owner?**  
No. Admin is a technical permission. The service owner holds ultimate accountability for service scope and business decisions per organizational structure.

**4. Why must the recipient's permissions be granted before revoking the outgoing owner's permissions?**  
To avoid losing access and administrative capability when old permissions are removed, while enabling verification of new access before finalizing.

**5. Is changing the owner's name in documentation enough?**  
Not enough. You must review effective permissions, accounts, tokens/secrets, pipelines, webhooks, runners, runbooks, and the recipient's operational readiness.

**6. Does a repo slug need to be renamed when a tech lead changes teams?**  
Usually no. If the repository's function and organizational scope remain unchanged, updating ownership and appropriate permissions suffices; renaming the slug introduces extra risk to integrations.

**7. What is a more effective way to verify a handover than sharing passwords?**  
The recipient signs in with their own account, verifies permitted read/configuration capabilities, tests PR and pipeline workflows on appropriate branches/environments, and then revokes the outgoing person's permissions.

## Summary

An easily operable Bitbucket structure requires **clear names**, **accountable ownership**, and a **verifiable handover process**. Workspaces define collaboration boundaries, projects group resources, and repositories store code, while ownership records show who manages quality and DevOps operations. Access permissions must follow least privilege; during handover, inventory everything, grant access, verify using the recipient's account, rotate secrets, and revoke old permissions. These practices keep teams reviewing, integrating, and releasing reliably even as personnel or organizational structures change.
