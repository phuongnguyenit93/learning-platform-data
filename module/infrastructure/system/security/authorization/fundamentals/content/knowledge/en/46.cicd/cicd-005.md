# Branch Protection: Protecting Branches Containing Code and Authorization Policies

An application can enforce RBAC, ABAC, and tenant checks strictly at runtime yet still suffer an incident if a person or bot can push a change directly to the deployment branch that drops `resource.tenantId == verifiedTenantId`. A few-line commit can turn a `DENY` rule into `ALLOW`, alter a workflow to skip tests, or release an unapproved modified policy.

**Branch protection** is a set of rules on a source control platform that governs **who may write/merge into important branches, which changes require review, which checks must pass, and who may use exceptions**. It is a control layer in the software supply chain and permission-change workflow; **it is not a replacement for authorization at the API, service, or database**.

This lesson belongs to the **CI/CD** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. Learners connect repository protection with the **subject–action–resource–context** model, least privilege, RBAC/ABAC, object-level and tenant permissions, policy management, auditing, and testing access vulnerabilities.

## 1. Learning Objectives

After this lesson, you should be able to:

1. Explain why branches containing **policies, authorization code, database guards, and CI workflows** are assets with direct security impact.
2. Distinguish protecting **pushes/merges to a branch** from approving **production deployments** and enforcing **user permissions at runtime**.
3. Propose PR rules, required checks, CODEOWNERS, independent reviews, and risk-based exception policies.
4. Identify attack paths involving accounts/bots, spoofed status checks, modified workflows, untrusted fork PRs, merge races, and tags/releases.
5. Design pipelines testing authorization invariants: default deny, right tenant, owner, membership, action, and no side effects on DENY.
6. Read audit logs and design tests proving branch protection rules truly **cannot be bypassed** by unauthorized identities.

## 2. What Assets Does Branch Protection Safeguard?

In a multi-tenant system, critical code and configurations can include:

| Object in Git | Impact if Mis-Edited | Reviewers Who Should Participate |
|---|---|---|
| RBAC/ABAC or Rego/Cedar policies | Alters the set of subjects/actions/resources ALLOWED | Policy owners, security |
| Middleware/PEP in controllers and services | Drops checks or alters identity source | Service owners and security |
| Repository queries, SQL, RLS | Missing tenant/owner scope, creating IDOR/BOLA | Data access owners and security |
| Role/permission definitions | Opens admin or group permissions | Domain owners and security |
| CI workflows, test scripts | Removes or spoofs control gates | CI admins and security |
| IaC/IAM, trust policies | Opens workload, CI bot, or deployer permissions | Infrastructure owners and security |
| Deployment manifests, policy bundles | Pushes unapproved artifacts to production | Release owners and security |
| CODEOWNERS/ruleset configs | Alters who is authorized to approve | Independent repository admins |
| Dependency lockfiles/build logic | Modifies code executed during build, test, publish | Build pipeline owners and security |

Actual paths depend on the repository. Never assume only the `policies/` directory is sensitive: changing `if (decision !== "ALLOW")` in a service or modifying a CI workflow with deploy rights can equally bypass controls.

A **protected branch** is the resource of a change-management policy; a runtime **resource** is a document, report, tenant, or API action. Both policies rely on least privilege but act at different stages.

## 3. Why Do Runtime Checks Still Need Branch Protection?

Consider an illustrative rule:

~~~typescript
function canUpdateDocument(input: {
  actorId: string;
  actorRole: string;
  membershipStatus: string;
  verifiedTenantId: string;
  document: {
    ownerId: string;
    tenantId: string;
    status: string;
  };
}): boolean {
  return input.membershipStatus === "active" &&
         ["editor", "admin"].includes(input.actorRole) &&
         input.document.tenantId === input.verifiedTenantId &&
         input.document.ownerId === input.actorId &&
         input.document.status === "draft";
}
~~~

The rule matches the sample policy: only active editors/admins can update their own drafts within the verified tenant.

A seemingly small edit:

~~~diff
  return input.membershipStatus === "active" &&
         ["editor", "admin"].includes(input.actorRole) &&
-        input.document.tenantId === input.verifiedTenantId &&
-        input.document.ownerId === input.actorId &&
         input.document.status === "draft";
~~~

After the change, editors can edit others' drafts—even across tenants if data-access layers also lack guards. **Branch protection does not automatically detect every bug**, but it establishes a gate so changes are reviewed and tested before hitting release branches.

Four layers must work together:

1. **Branch protection:** only approved, tested changes enter critical branches.
2. **Artifact/deployment protection:** artifacts are built and released only from controlled sources, with environment approvals as required.
3. **Runtime PEP/PDP:** every request is decided against real subject–action–resource–context.
4. **Repository/database guards:** queries/updates preserve tenant, owner, status, and version checks to prevent bypasses and TOCTOU.

Missing one layer makes it harder for the remaining layers to catch or contain an incident.

## 4. Permission Structure: Subject, Action, Resource, Context

Branch protection itself is an authorization problem:

| Dimension | Examples in Git Hosting |
|---|---|
| **Subject** | Developer, maintainer, service bot, CI app, admin, release manager |
| **Action** | Push, merge PR, force-push, delete branch, edit ruleset, approve, bypass |
| **Resource** | `main`, `release/*`, release tags, or sensitive directories in a PR |
| **Context** | Valid reviews, passing checks, commit/head SHA, target branch, actor, policy exemption |

Good authorization does not stop at `role=maintainer`. It also examines whether that person can **bypass**, whether required checks remain pending, which commit was reviewed, and whether the rule truly applies to the target branch.

Conceptual policy example:

~~~text
MERGE into main ONLY WHEN:
  actor is permitted to merge
  AND change goes through a pull/merge request
  AND required checks succeed on the appropriate commit
  AND approval count/rules are satisfied
  AND sensitive changes have appropriate CODEOWNER approval
  AND no active change-requested review remains
  AND no uncontrolled bypass is used

FORCE_PUSH / DELETE main: DENY for normal workflows
~~~

This representation is a **security contract**, not configuration syntax for a specific platform. GitHub, GitLab, and other Git hosts have distinct interfaces and semantics; use features actually supported by your plan, organization, and repository.

## 5. Minimum Protection Layers for Primary Branches

Branches such as `main` or `release/*` typically need these rules:

| Control | Purpose | Risk if Missing |
|---|---|---|
| Require PR/MR before merging | Preserves change history and review process | Direct push introduces bad rules into branch |
| Required successful checks | Ensures lint, compile, test, and security gates pass | Buggy policies or missed tests still merge |
| Approval count and independent review | Another person verifies impact | Author self-edits and self-merges unchallenged |
| Path-based CODEOWNERS/approvals | Subject-matter experts review authz/IAM edits | Feature reviewers miss tenant guards |
| Dismiss/reset stale reviews or equivalent | New commits cannot unconditionally reuse old approvals | Rules changed after approval |
| Restrict who can push/merge | Only authorized principals act | Bots or out-of-scope collaborators merge |
| Block force-push/deletion | Preserves history and protects release refs | History rewritten or audit trail erased |
| Manage bypass/admins | Exception powers restricted and audited | Admins or automation bypass all gates |
| Control tags/releases | Release from trusted refs/commits | Unprotected tags point to unreviewed code |
| Separate deploy approval | Distinguishes merge from production execution | Merge automatically releases new permissions |

Consider signed commits, linear history, conversation resolution, or merge queues as needed. **No single toggle guarantees safety**: e.g., signed commits verify a type of commit origin, not whether the content correctly enforces tenant/owner permissions.

### Which Branches Must Be Protected?

Not just `main`: if pipelines can deploy from `release/2026.11`, `v*` tags, or `hotfix/*` branches, those refs need equivalent controls. If deployment accepts any branch from an unchecked webhook, protecting `main` still leaves a detour open.

Explicitly define **the production artifact source of truth**: which target branch, merge commit, tag, digest, and workflow can actually create a release.

## 6. Pull Request Review: Right People, Right Content, Right Commit

Review is more than collecting green checkmarks. A PR opening permissions should explain:

- **Business context:** who needs the new permission and why.
- **Scope:** affected subject, action, resource, tenant, and context.
- **ALLOW/DENY changes:** which cases shift from DENY to ALLOW or vice versa.
- **Evidence:** new positive tests, negative tests, and integration tests.
- **Side effects:** whether SQL queries, caches, workers, exports, logging, or audits must also change.
- **Release plan:** versioning, canary, rollback, revocation, and anomaly monitoring.

If a PR author can edit `CODEOWNERS` to replace the security team with themselves, path-based review can be disabled in poorly controlled setups. Therefore, **CODEOWNERS, workflows, and rulesets themselves are sensitive assets**, requiring restricted editors and dedicated approval flows.

### Illustrative CODEOWNERS Example

The syntax below resembles a CODEOWNERS file on platforms supporting this format; team names are examples and must be replaced with real owners and verified for platform support:

~~~text
# Authorization policies
/policies/                     @example-org/security-team
/src/security/                 @example-org/security-team
/src/repositories/             @example-org/backend-owners

# Supply chain and infrastructure permissions
/.github/workflows/            @example-org/platform-security
/infra/iam/                    @example-org/platform-security
/CODEOWNERS                    @example-org/repository-admins
~~~

**CODEOWNERS alone does not enforce approvals.** You must enable the platform's required code-owner review/approval setting and test real PR behavior. File format, placement, pattern precedence, and multi-owner handling must be verified against the Git host in use.

Less obvious paths like `migrations/`, `scripts/build/`, `Dockerfile`, deployment manifests, and configs capable of altering security gates may also require owners.

## 7. Required CI Checks: Green Tests in Name Only Are Not Enough

Branch protection must tie merging to **trustworthy check results**:

1. Required checks actually execute on the appropriate commit or merge candidate.
2. Checks are not skipped due to `paths-ignore`, branch filters, conditional steps, or naming mismatches.
3. Checks report status from a trusted workflow/app, not merely matching a self-declared string name.
4. PRs cannot modify tests/workflows to turn themselves green without independent review.
5. Testing includes strong negative cases, not solely ALLOW tests.
6. Builds control dependencies, artifact sources, and runner permissions.
7. Merge queues or equivalents ensure the final commit still passes post-integration.

If a required job does not appear because a workflow was skipped, the system may block the merge or behave according to provider settings; never rely on an unverified assumption. Organizations should maintain a required gate that **always runs** on PRs targeting critical branches, avoiding conditional branches that make the gate vanish.

### Illustrative Pipeline for Authorization Code

The following configuration is **illustrative** in GitHub Actions format. It assumes the project has npm scripts and `policies/`, `tests/` directories; adapt for real repositories. `FULL_REVIEWED_COMMIT_SHA` is intentionally a **non-runnable** placeholder until replaced by a full trusted SHA, reminding us of the action-pinning rule.

~~~yaml
name: authorization-security-gate

on:
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  authz-tests:
    name: authz-security-gate
    runs-on: ubuntu-latest
    steps:
      - name: Checkout trusted action revision
        uses: actions/checkout@FULL_REVIEWED_COMMIT_SHA

      - name: Validate authorization policy
        run: |
          opa check --strict policies/
          opa test policies/ tests/ -v

      - name: Test application authorization
        run: |
          npm ci
          npm run test:authorization
~~~

Items required before production use:

- Verify `opa` and Node versions are installed; the `test:authorization` script must exist.
- Pin actions by full immutable SHA (or an approved dependency governance strategy), and protect container/toolchain sources and lockfiles.
- This job only reads source and runs tests; it **does not** need production secrets or repository write permissions.
- Do not let workflows from untrusted PRs post required check statuses using an overly broad identity.
- If using the platform's merge candidate/merge queue checks, configure compatible triggers so required jobs actually execute on that merge path.
- Bind required checks to the specific trusted workflow/app where supported by the platform.
- Never treat a sample workflow as an active gate: **configure branch protection/rulesets in the Git host** and test by attempting to merge a PR with intentionally failing tests.

You do not need to cram every check into one giant script. However, required checks need a clear overall conclusion: a skipped test step must never cause the security gate to falsely report PASS.

## 8. Authorization Invariants to Run in Required Checks

A policy test suite should prove both valid ALLOWs and valid DENYs. For the document management example:

| Scenario | Expected |
|---|---|
| Alice is an active editor in tenant A, editing her own draft | ALLOW |
| Alice with same role editing Bob's draft in A | DENY |
| Tenant A admin attempts to read tenant B document | DENY |
| Alice is owner but tenant A membership is revoked | DENY |
| Reader role attempts to update own document | DENY |
| Archived/locked document cannot be updated | DENY |
| Action without rule `document.delete` | Default DENY |
| Missing required owner, tenant, or membership | DENY / safe evaluation error |
| Client sends fake `ownerId=Alice`, `role=admin` | Server does not trust spoofed attributes |
| PDP errors or times out | PEP blocks action, never falls back to ALLOW |
| ACL/owner changes after ALLOW | Database guard rejects unauthorized write |
| List/search/export includes out-of-scope objects | Does not return/count/export unauthorized objects |

### Deployment-Branch-Independent Policy Test Example

Suppose a pure policy function `evaluateDocumentUpdate` accepts server-verified input. The TypeScript code illustrates positive/negative testing; test framework APIs and fixtures must be adapted to the project:

~~~typescript
import { describe, it, expect } from "vitest";
import { evaluateDocumentUpdate } from "../src/security/policy";

const base = {
  actor: { id: "alice", role: "editor", authenticated: true },
  membership: {
    userId: "alice",
    tenantId: "tenant-A",
    status: "active"
  },
  requestedTenantId: "tenant-A",
  resource: {
    id: "doc-1",
    tenantId: "tenant-A",
    ownerId: "alice",
    status: "draft"
  }
};

describe("document.update authorization invariants", () => {
  it("allows editor to update own draft", () => {
    expect(evaluateDocumentUpdate(base)).toBe("ALLOW");
  });

  it("denies updating another user's draft in same tenant", () => {
    const input = {
      ...base,
      resource: { ...base.resource, ownerId: "bob" }
    };
    expect(evaluateDocumentUpdate(input)).toBe("DENY");
  });

  it("denies updating resource of another tenant", () => {
    const input = {
      ...base,
      resource: { ...base.resource, tenantId: "tenant-B" }
    };
    expect(evaluateDocumentUpdate(input)).toBe("DENY");
  });

  it("denies when membership is revoked", () => {
    const input = {
      ...base,
      membership: { ...base.membership, status: "suspended" }
    };
    expect(evaluateDocumentUpdate(input)).toBe("DENY");
  });

  it("denies when actor is not editor/admin", () => {
    const input = {
      ...base,
      actor: { ...base.actor, role: "reader" }
    };
    expect(evaluateDocumentUpdate(input)).toBe("DENY");
  });
});
~~~

**This is a policy unit test; it does not prove PEP/server constructs inputs correctly.** Required checks also need API integration tests, tenant-scoped repository tests, worker tests, and cache tests. If product policy allows delegated editors or admins to edit unowned documents, update oracles and fixtures per approved policy; never blindly preserve an expected DENY.

### Testing Deny-by-Default Rules

A minimal pipeline should check invariants such as:

~~~text
P1: resource.tenantId != verifiedTenantId => DENY
P2: membership.status != active => DENY
P3: actor lacks permission for action => DENY
P4: resource.ownerId != actor.id => DENY for owner-only actions
P5: missing required data or PDP error => not ALLOW
P6: PEP DENY => zero business mutations or success events
~~~

These properties are sample policies; for other business domains, substitute the reviewed contract. Property-based, fuzzing, or mutation testing can verify that removing a guard causes tests to fail.

## 9. Policy Diff: Testing DENY → ALLOW Transitions

Testing only the new code can miss **unintended permission expansions**. When a PR modifies policies, compare before and after versions across a representative fixture set.

| Case | Policy Before | Policy After | Review Action |
|---|---|---|---|
| Editor updates own draft | ALLOW | ALLOW | Unchanged |
| Editor updates Bob's document | DENY | DENY | Preserves owner boundary |
| Admin A reads document B | DENY | DENY | Preserves tenant boundary |
| Suspended user reads document | DENY | ALLOW | **Block, investigate** |
| Auditor views report under newly granted scope | DENY | ALLOW | Valid if approved |
| User missing step-up approval for delete | DENY | ALLOW | **High-risk**, strict review needed |

A DENY → ALLOW change **is not automatically a bug**: the product may legitimately grant new permissions. However, it must have business justification, independent review, and added negative tests. ALLOW → DENY transitions can break functionality and require impact analysis plus appropriate migrations/role transitions.

When fixtures omit enough tenants, resource types, owners, groups, and states, policy diffs can miss cases. Combine **invariant testing** with security-focused review rather than treating zero diff as absolute proof.

## 10. Controlling Workflow Edit Permissions: "Who Guards the Gatekeeper?"

Some of the most dangerous branch protection bypasses live not in authorization code, but in CI/CD files:

- Editing a workflow to always run `exit 0` instead of tests.
- Deleting negative jobs while keeping the old check name.
- Changing `on:` so the workflow skips target branches or PR types.
- Adding skip conditions for certain actors, branches, or paths.
- Switching deployed artifacts to a commit/ref outside the protected branch.
- Adding repository write permissions or tokens capable of editing branches/rulesets.
- Installing unvetted dependencies or actions capable of hijacking runners and secrets.
- Creating a separate workflow with the same check name as a required status to force a green check if status sources are unbound.

Therefore:

1. Apply CODEOWNER/special reviews to workflows, build scripts, IaC, secret configs, and rulesets.
2. Restrict who can edit **required checks configurations** and bypass lists.
3. Where the platform allows, bind required checks to trusted app sources rather than just text names.
4. Control CI app tokens and permissions; separate code/policy/deploy update rights.
5. Periodically test opening a PR that modifies the security workflow itself and confirm it **cannot disarm the gate**.
6. Keep audits of who modified branch protection configs, who approved, when, and why.

**Do not grant repository admin credentials to PR runners merely because "tests need to check out code."** Most lint/unit test jobs only require read permissions.

## 11. PRs from Forks or Untrusted Branches

An unreviewed PR can contain arbitrary code, npm scripts, Makefiles, test fixtures, or actions. **Running tests means executing PR code**, so the runner must be treated as an untrusted execution environment.

Risks:

- PR scripts read secrets/credentials and exfiltrate them.
- PRs modify dependencies or build steps to capture token permissions.
- Write-enabled workflows triggered by untrusted PR content.
- Reused containers/runners retaining sensitive state across jobs.
- A privileged workflow checking out the submitter's branch and executing that code.

Controls:

- PR test jobs receive least privilege and no access to production secrets.
- Isolate runners, network zones, and test data; prefer temporary, restricted credentials.
- Never check out and execute unreviewed code in a **privileged context**.
- Use platform triggers/events aligned with proper trust boundaries. On GitHub, workflow events carry different permission levels; never use a privileged event to execute untrusted PR code simply for convenience.
- Pin dependencies/actions, verify provenance, and avoid dynamically downloading unverified scripts in CI.
- For integration tests needing infrastructure, provision ephemeral resources without real data and block tests from modifying policies or production accounts.

**Branch protection controls merging; it does not sandbox PR code.** These two layers must work together.

## 12. Stale Approvals and Merge-Time TOCTOU

A form of **time-of-check/time-of-use** occurs when the reviewed content differs from the content ultimately merged:

~~~text
T0: Reviewer approves commit A after checking tenant guard.
T1: Author pushes commit B modifying rule and removing owner check.
T2: Config fails to reset approvals or require review of new commits.
T3: Branch merges because old approval remains valid.
T4: Production receives a policy the reviewer never saw.
~~~

Protections required:

- Bind approvals to the latest PR/commit state as supported by the platform.
- Dismiss stale approvals or require re-review on new pushes where supported.
- Re-run required checks on the actual commit/merge candidate.
- Block merge when target branch changes render old test results incompatible, per chosen integration strategy.
- Use merge queues if supported and configure workflows to run on queue events.
- Ensure deployments pull **artifacts from verified SHAs**, not branch names that can advance post-approval.

Not every Git host handles reviews identically when new commits are pushed. **Test on a real repository**: open a PR, get approval, then push a commit altering a policy and see if it can still merge.

## 13. Push, Merge, Bypass, Admin, and Bot Permissions

A common mistake is restricting regular developers while leaving a full-privilege service account able to push or alter rulesets from any pipeline.

| Principal | Should Be Allowed | Should Be Blocked or Strictly Controlled |
|---|---|---|
| Developer | Create branches, open PRs, run tests | Direct push to main, self-bypass |
| Maintainer | Review/merge per checks | Skip security checks or alter rulesets unreviewed |
| Security reviewer | Review sensitive policies | Auto-receiving deploy permissions for all environments |
| CI test bot | Read source, report check results | Edit protected branches, read prod secrets |
| Release automation | Create releases from verified artifacts | Deploy arbitrary unvetted SHAs/refs |
| Repository admin | Manage rulesets per process | Unjustified/unaudited bypasses |
| Emergency operator | Approved break-glass workflow | Permanent unaudited bypass privileges |

**Least privilege and separation of duties** must apply to machine accounts as well. Bots must not be assumed "more trustworthy than humans" just because they run automatically.

One case to evaluate is dependency-update or codegen bots. Bots may open PRs automatically, but merging into protected branches still requires passing checks and appropriate reviews—especially when files touch IAM, policies, or workflows.

### Break-Glass

Occasionally emergency fixes are needed. However, **break-glass does not mean disabling branch protection and forgetting to re-enable it**. An emergency mechanism should include:

1. Verified, authorized actor identity.
2. Clear incident trigger criteria with ticket/incident ID.
3. Narrow, time-bound, monitored bypass permissions.
4. Even when relaxing certain gates, retain minimal controls commensurate with risk.
5. Change logs/evidence and emergency approval per process.
6. Retrospective review, additional tests, and revocation of exception rights afterward.

Auto-expiring bypass features vary by platform; if unavailable, enforce reliable operational processes to revoke exceptions.

## 14. Merge Protection and Deployment Protection Are Distinct

A PR passing required checks and merging only proves source entering the branch passed specified gates. **Production deployment** may additionally require:

- Deploying only from allowed branches/refs and fixed commit SHAs.
- Ensuring built artifacts are unchanged across environments; checking digests/signatures if applicable.
- Production environment approvals, separate from PR approvals for high-risk changes.
- Deployment identities scoped only to necessary environments/tenants.
- Validated, versioned, audited policy bundles; canary and rollback capability.
- Absence of production secrets/credentials in jobs processing untrusted PRs.
- Compatibility testing for migrations/queries modifying owners, ACLs, or roles.
- Visibility into which code/policy version is currently running on each service.

~~~mermaid
flowchart LR
    A[Developer creates PR] --> B[Code review + CODEOWNERS]
    B --> C[Required CI: policy + security tests]
    C --> D[Merge into protected branch]
    D --> E[Build artifact from approved SHA]
    E --> F[Verify artifact + release approval]
    F --> G[Canary / production deploy]
    G --> H[Runtime PEP/PDP and audit]
    C -->|FAIL| X[Block merge]
    F -->|FAIL| Y[Block deploy]
~~~

If a system auto-deploys every commit on `main`, branch protection rigor must match the risk of automatic deployment; never skip deployment protection if task separation or rollout management is needed.

**Permission to edit CI workflows and permission to issue deploy credentials are just as critical as permission to merge code.**

## 15. Audit and Evidence of a Policy Change

A change affecting authorization should answer:

- Who created the PR, who reviewed/approved, and did anyone edit contents after the final review?
- Which files affected policies, PEPs, repositories, RLS, IAM, or pipelines?
- Which required checks ran, on which commit SHA, and from which trusted source?
- Was a bypass, admin override, or emergency change used?
- Which artifact/version was built and deployed to which environment?
- Post-deploy, did DENY/ALLOW ratios, evaluation errors, and cross-tenant attempts shift unexpectedly?

An **illustrative** event:

~~~json
{
  "eventType": "authorization.policy_released",
  "changeRequestId": "SEC-321",
  "pullRequestId": "PR-184",
  "targetBranch": "main",
  "sourceCommit": "a7c93d4",
  "reviewedBy": ["security-reviewer", "service-owner"],
  "requiredChecks": {
    "authorization-security-gate": "passed",
    "integration-tests": "passed"
  },
  "bypassUsed": false,
  "policyVersion": "document-policy-v12",
  "deploymentId": "deploy-52",
  "result": "activated"
}
~~~

This is not a standard schema for any single platform. The `sourceCommit` field is only a shortened example; real systems should keep the full commit SHA, artifact digest, and verifiable event source. Reviewer/check status/bypass data must come from trusted Git host and CI APIs/events, not a JSON file written by the PR author.

Audits may live in the Git host, CI/CD, artifact registry, deployment controller, and policy service. **Do not dump all sensitive data into logs**: retain minimal reference IDs, actions, versions, and outcomes; restrict who can read them.

## 16. Evaluating Branch Protection via Negative Tests

You cannot claim "branch protection is enabled" merely by seeing a checkbox ticked. Test in an authorized repository/sandbox without disrupting production:

| # | Scenario | Expected Outcome |
|---|---|---|
| 1 | Developer pushes directly to `main` | Rejected |
| 2 | Developer force-pushes to `main` | Rejected |
| 3 | Developer attempts to delete protected branch | Rejected |
| 4 | PR lacks approval | Cannot merge |
| 5 | PR modifies `policies/document.rego` without security CODEOWNER | Cannot merge |
| 6 | PR modifies security CI workflow without appropriate owner | Cannot merge |
| 7 | PR has approval but security tests FAIL | Cannot merge |
| 8 | Required check does not run due to filter or skip | Not treated as gate PASS |
| 9 | PR approved, then commit pushed dropping tenant check | Old approval does not permit merge |
| 10 | PR has green check on old SHA, new commit untested | Cannot merge until valid candidate passes |
| 11 | Actor attempts to create spoofed status check matching required check name | Does not replace permitted trusted source |
| 12 | Read-only CI bot attempts to push to main | Rejected |
| 13 | Bot opens PR modifying IAM and self-merges | Cannot bypass reviews/required checks |
| 14 | Fork PR contains script printing secrets | Test runner holds no production secrets |
| 15 | PR workflow attempts to use write token/deploy identity | Lacks unnecessary permissions |
| 16 | Admin edits ruleset to enable bypass | Actor controlled and audited |
| 17 | Emergency bypass triggered | Scoped, incident evidence recorded, revoked post-incident |
| 18 | Deploy directly from feature branch | Rejected if not an approved ref |
| 19 | Release tag moved to unverified commit | Does not become valid production artifact |
| 20 | Merge queue integrates multiple PRs | Required checks run on appropriate candidate |
| 21 | Commit alters `ownerId` guard in service | Negative authorization test FAILS |
| 22 | Commit drops `tenant_id` in SQL | Cross-tenant integration test FAILS |
| 23 | Commit edits policy to ALLOW suspended user | Policy/invariant test FAILS |
| 24 | Commit bypasses enforcement on cache hit | Integration test detects it |
| 25 | Commit removes audit for high-risk action | Security gate or review detects it |
| 26 | Policy change merged and released with version | Traceable to SHA, reviewers, checks, artifact, and runtime version |

Tests 1–20 require **authorized permissions and a test environment**; never test force-pushes or deletions on real branches if disruptive. Use a test repository configured like production or inspect via non-destructive APIs and scenarios. Tests 21–25 are software tests in CI using synthetic fixtures.

## 17. A Practical Workflow to Establish Branch Protection

### Step 1 — Map Branches and Release Paths

Document `main`, `release/*`, tags, hotfix branches, dev/staging/prod environments, which workflows can deploy, and which identities can produce artifacts. If production deploys from tags, protecting tags and tag creation/movement is part of the plan.

### Step 2 — Classify Sensitive Changes

Flag paths containing authorization policies, middleware, repository queries, IAM, RBAC, workflows, deploy configs, and CODEOWNERS. Add them to review ownership and security checklists; do not rely solely on filenames since a change could relocate logic to another directory.

### Step 3 — Configure Merge Gates

Select PR-only, required reviews, code-owner reviews, required checks, stale approval handling, and restrictions on push, force-push, deletion, and bypass. Base settings on **Git host capabilities** and test your organization's exact semantics.

### Step 4 — Protect CI Integrity

Use minimal CI identities, keep secrets away from untrusted PRs, pin actions/dependencies, use trusted status sources, configure accurate branch/event filters, and isolate runners. Protect workflow files themselves so a PR cannot disarm the gate.

### Step 5 — Build a Verifiable Authorization Test Suite

Cover at least two tenants, two users with the same role and different owners, revoked roles, new actions, deleted objects, SQL guards, and side effects on DENY. Include ALLOW tests as well so tests do not stay green when everything is DENIED.

### Step 6 — Separate Deployment Gates

Protect the production environment: allowed refs, approvals, artifact digest/provenance, deployment identities, and auditing. For policy releases, use versioned canary/rollback.

### Step 7 — Drill Bypasses and Failures

Test PRs missing approval, FAILing tests, new commits after approval, bot pushes, and edited workflows. Verify branch protection does not just restrict developers while failing against unintended admin/bot paths.

### Step 8 — Monitor Changes

Track ruleset edits, bypass/admin rights, CODEOWNERS changes, CI tokens, check-source drift, permission changes, and release versions. Periodically confirm owners/teams still exist and required checks are genuinely running.

## 18. Common Misconceptions

| Misconception | Reality |
|---|---|
| "Protected branch means production is safe" | Must also protect artifacts, deployments, and runtime authorization |
| "One approval is enough" | Need the right reviewer, right commit, risk evaluation, and CODEOWNER |
| "CODEOWNERS automatically blocks merges" | Must enable and verify the platform's required code-owner review |
| "Green unit tests mean the policy is safe" | Need DENY tests, integration, tenant/object, and mutation cases |
| "CI status `success` is trustworthy" | Need trusted status sources and untampered workflows |
| "Admins can bypass so logs aren't needed" | Bypass is a privileged action requiring control and audit |
| "A CI-only bot can get full write" | Compromised bot can edit policies/workflows or deploy wrongly |
| "Signed commits prove code correctness" | Signatures do not prove RBAC/ABAC logic is right |
| "Protecting `main` is enough" | Must cover release branches, tags, hotfixes, and other deploy paths |
| "Approval on commit A applies to B" | B needs testing and review under the latest rules |
| "Fork PRs won't merge so running tests with secrets is fine" | Untrusted PR code can read secrets during test execution |
| "Disable all branch protection in emergencies" | Use designed, scoped, audited break-glass procedures |
| "Policy file is safe so SQL needs no protection" | Queries missing tenant/owner still cause BOLA/IDOR |
| "Git rulesets replace runtime RBAC/ABAC" | Code-merge rights and document-access rights are separate problems |

## 19. Checklist Before Declaring a Branch Protected

- [ ] Identified every branch/ref/tag that can lead to production deployment.
- [ ] Critical branches require PR/MR and block unauthorized direct pushes.
- [ ] Force-push/deletion disallowed in routine workflows.
- [ ] Required checks genuinely execute on target commits/merge candidates.
- [ ] Security gate checks policies, service PEPs, repository scopes, and DENY cases.
- [ ] Independent review; authz/IAM/workflow edits require appropriate CODEOWNERS.
- [ ] New commits after approval do not inherit stale, invalid approvals.
- [ ] Admin, bypass, bot, and CI token permissions are constrained and audited.
- [ ] Workflows/check sources protected; fork PRs receive no secrets/write privileges.
- [ ] Merge queues and branch updates do not leave test results stale.
- [ ] Production artifacts are built from approved, verified sources/commits.
- [ ] Production environment has appropriate deploy permissions, approvals, and audits.
- [ ] Policy releases are versioned with regression tests, rollout controls, and rollback plans.
- [ ] Tested bypass scenarios, spoofed/skipped checks, wrong-owner PRs, and negative tests.
- [ ] Designated owner regularly reviews rulesets/CODEOWNERS and credentials.

### Self-Check Questions

1. Under the subject–action–resource–context model, **which actions** and **which resources** does branch protection guard?
2. Why is blocking direct pushes insufficient if workflows can be edited to drop required tests?
3. How do CODEOWNERS and required code-owner review differ?
4. Why should approval for commit A not carry over automatically to commit B that altered an authorization rule?
5. Is a passing CI check sufficient proof of safety if a PR can register its own check with the same name?
6. Why should fork PRs be tested with minimal credentials rather than production secrets?
7. If CI validates Rego but repository SQL lacks tenant scoping, what bug can still occur?
8. How can you detect an intentional DENY → ALLOW policy change that still requires extra review?
9. Why does a protected branch not replace deployment approval or runtime PEP/PDP?
10. Which special bot/admin privileges must be audited like security policy changes?
11. How should an urgent hotfix be handled instead of turning off all branch protection?
12. What evidence is needed to trace a policy running in production back to its PR, reviewers, required checks, and artifact?

**Key takeaway:** Branch protection is the **authorization layer for source code and policy changes**, not a license for data access. Protect push/merge permissions, reviewers, CI checks, workflows, bots, and deployment paths; verify RBAC/ABAC, tenant, and ownership invariants on the exact released commit; and maintain **runtime PEP/PDP and repository guards** so a code change or supply-chain incident never becomes an access vulnerability.
