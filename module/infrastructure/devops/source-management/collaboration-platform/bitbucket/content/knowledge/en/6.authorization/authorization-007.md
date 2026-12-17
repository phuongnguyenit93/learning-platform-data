# Granting Least-Privilege Permissions to Bots, CI, and Integrations

When a development team uses Bitbucket, not all Git activity is performed directly by humans. The **CI** system needs to fetch code and run tests; a **bot** may update statuses or open pull requests (PRs); a **runner** executes build/deploy steps; a **webhook** forwards events to another service; a release tool may need to write tags or deploy versions. Using a single workspace admin account and sharing its credentials across all these components means compromising just one job can impact numerous repositories.

This lesson belongs to the **Authorization** chapter of the **`COLLABORATION_BITBUCKET`** module. The objective is applying the **least privilege** principle when organizing collaboration across workspaces, Git repositories, branches, PRs, code reviews, merge checks, Bitbucket Pipelines, webhooks, and runners—while preserving the ability to manage code changes and team releases.

> **Product Scope:** Examples focus on **Bitbucket Cloud**. Permission names, token scopes, settings locations, and deployment restriction capabilities may differ by service plan or change across versions. Bitbucket Data Center has different token, permission, and runner mechanisms; do not apply Cloud instructions verbatim. When granting actual permissions, cross-check the active UI and Atlassian documentation.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **bots**, **CI jobs**, **runners**, **webhook receivers**, and **integration services** by task and access surface.
2. Choose appropriate credentials: read-only SSH access keys, repository/project/workspace access tokens, user-scoped API tokens, OAuth, or webhook secrets.
3. Build a permission matrix across **identity – resource – operation – environment – duration** instead of granting admin by habit.
4. Configure pipelines so test jobs do not receive deployment secrets and production environments allow only authorized operations.
5. Execute testing workflows for both allowed and denied permissions, rotate credentials, and handle leak incidents.

## 2. What Is Least Privilege?

**Least privilege** means an identity can perform only the exact actions needed, on only the needed resources, for only the needed duration. For automation, asking “can the bot log in?” is insufficient; also ask “what can the bot do once logged in?”

Five dimensions to define before granting permissions:

| Dimension | Question | Safe Example |
| --- | --- | --- |
| **Identity** | Who or which job is acting? | `ci-read-payments-api` dedicated to test jobs. |
| **Resource** | Which repository, project, workspace, or environment is accessed? | Only `payments-api`, not the entire `acme-engineering` workspace. |
| **Operation** | Read-only, push branches, create PRs, write build status, deploy, or administer? | Test job only clones/fetches and reads required dependencies. |
| **Context/Environment** | Running on a pull request, `main` branch, staging, or production? | Production secrets provided only to controlled production deployment steps. |
| **Duration** | How long does access last; who revokes and rotates it? | Token has an expiration date, owner, and rotation schedule. |

**Example:** A job that only runs `npm test` on `payments-api` needs to read source code. It does not need permission to push, create tags, merge PRs, edit branch restrictions, read production variables, or administer the workspace.

### 2.1. Categories of Automated Identities

| Component | Typical Tasks | Boundaries to Protect |
| --- | --- | --- |
| **Bot** | Open PRs to update dependencies, add labels, comment, or update reports. | Do not grant merge/policy-editing rights if the job only creates proposals. |
| **CI job** | Check out code, build, test, scan dependencies, produce artifacts. | Do not supply deployment credentials to jobs running untrusted code. |
| **Runner** | Machine/container executing steps in Pipelines. | OS, network, storage, and runner credentials differ from a step's Git permissions. |
| **Webhook receiver** | Receive push/PR/build events to send notifications or trigger processing. | Verify event origin; no Git write permission needed merely to receive webhooks. |
| **Deployment integration** | Promote verified artifacts to staging/production. | Separate artifact creation rights from deployment and infrastructure modification rights. |

Each component can have **multiple permission layers**: permissions within Bitbucket, permissions in the execution environment, and permissions on external services. Restricting one layer does not automatically restrict the others.

## 3. Choosing the Right Credential in Bitbucket Cloud

### 3.1. Common Options

| Mechanism | Scope/Characteristics | When to Use | What to Avoid |
| --- | --- | --- | --- |
| **Repository SSH access key** | **Read-only** SSH key for the repository where added. | Build machine only needs `git clone`/`fetch` on one repository. | Do not treat this access key as having push rights or grant it broadly by habit. |
| **Project SSH access key** | **Read-only** SSH key for repositories in the project; broader than repo key. | Tool needs to read multiple repositories in the same project. | Do not use for a single repo when a repo key suffices. |
| **Repository access token** | Token bound to **one repository**, with permissions/scopes chosen at creation. | Bot or tool using API/Git on a single repo. | Granting write/admin scopes for read-only jobs; reusing one token across multiple tasks. |
| **Project / workspace access token** | Token bound to a project or workspace, broader scope; availability depends on plan and policy. | Service genuinely needing operations across multiple repos within an approved boundary. | Using a workspace token for a job working on only one repository. |
| **Account API token** | Token tied to **one Atlassian/Bitbucket account**, with selected scopes and optional workspace limits. | Integrations needing to act in a user context and approved by the organization. | Using an employee's personal token as a long-term shared credential. |
| **Application OAuth** | Authorization via app/user flow, depending on model and granted permissions. | Multi-user integrations requiring controlled grant/revocation mechanisms. | Requesting overly broad scopes or hardcoding tokens in source code. |
| **Webhook secret** | Secret used to verify webhook message signatures. | Webhook receiver needing to verify events genuinely came from Bitbucket. | Confusing webhook secrets with tokens that allow API calls or Git pushes. |

Atlassian distinguishes **resource-bound access tokens** from **user-bound API tokens**. Access tokens are scoped to a repository, project, or workspace and do not grant access outside that resource; tokens can expire and be revoked, but their value cannot be viewed or edited after creation. Certain token types or project/workspace-level management features depend on your Bitbucket Cloud plan. Do not assume the exact same list of scopes applies to every token type.

> **Terminology distinction:** A *Repository/project access key* is a **read-only SSH key** for Git; a *repository/project/workspace access token* is a credential with selectable scopes. Similar names do not imply equivalent capabilities.

### 3.2. Match Scopes Strictly to APIs and Tasks

Do not check every permission just to make an API endpoint return success. First examine which **APIs** or **Git operations** the task uses. For example, with **account API tokens** in Bitbucket Cloud, Atlassian docs list `read:repository:bitbucket` for cloning and adding `write:repository:bitbucket` when pushing is required. This is an example scope for **this specific API token type**; scopes for repository-bound access tokens may be presented differently.

Decide permissions by operation:

- **View commits or clone:** require read access on the specific repository.
- **Push automated update branches:** add write access only when genuinely needed; protect `main` with branch restrictions and open PRs for review.
- **Call PR/comment/build status APIs:** grant only the scopes matching the endpoints called; many APIs have distinct permissions—look them up before creating tokens.
- **Create release tags:** verify write permissions and tag/branch restrictions; separate from test jobs.
- **Deploy to production:** Git permissions do not grant cloud/Kubernetes permissions; use a dedicated deployment identity and restrict target resources.
- **Edit repository settings / member permissions:** administrative task; exclude from CI tokens unless specifically required and approved.

If an API requires an extra scope, record the endpoint, justification, approver, and impact if the token leaks. Consider splitting jobs instead of widening a shared token's permissions.

## 4. Sample Permission Matrix for the Payments Product

Suppose workspace `acme-engineering` contains project `PAY` with repositories `payments-api`, `payments-web`, and `payments-infra`.

| Automated Identity | Job | Target Resource and Minimum Permission | Unneeded Permissions |
| --- | --- | --- | --- |
| `ci-test-api` | Check out `payments-api`, run unit/integration tests. | Read one repository; can use a repository SSH access key. | Write, merge, admin, production secrets. |
| `dependabot-pay` *(illustrative bot name)* | Update dependencies and open PRs to `payments-api`. | Repository read/write and exact PR-creation API permissions needed. | Workspace admin, direct push to `main`, deploy rights. |
| `build-reporter` | Read build results and post status to PRs. | API scopes strictly sufficient to read/write build status per endpoint docs. | Code modification or repository access if only posting statuses. |
| `release-tag-job` | Create approved release tags. | Write permission required for tag operations on repo, within a controlled pipeline. | Workspace admin or unrelated environments. |
| `deploy-staging` | Deploy artifacts to staging. | Staging deploy system rights, staging environment credentials. | Production credentials. |
| `deploy-production` | Deploy approved artifacts to production. | Dedicated production credentials, scoped to target service only. | Rights to edit other infra or delete out-of-scope resources. |
| `pr-webhook-receiver` | Receive PR merged events, send notifications. | Webhook verification secret and notification rights at destination. | Git push tokens or Bitbucket admin tokens. |

Names and assignments above are illustrative policy examples. Bitbucket may use different identities and token mechanisms depending on integration. **Not every row requires a separate Bitbucket user account** when the platform provides resource-bound access keys/tokens. What matters is isolating credentials and scopes so one job cannot easily leverage another job's permissions.

## 5. Granting Permissions Safely to Bots

A dependency-update bot produces code changes, so in risk terms it resembles a PR author. Thus, even if the bot is trusted, its changes still require CI and review.

### 5.1. Bot Setup Procedure

1. **Document the task:** bot opens PRs updating dependencies on `payments-api`, without merging or deploying.
2. **Identify APIs and Git operations:** bot needs to clone, push a dedicated branch, and create a PR via API.
3. **Choose the identity:** prefer a repository access token if it fits the workflow and offers required scopes; if an app needs OAuth or a user-bound API token, follow organizational authentication policy.
4. **Select minimal scopes:** only the repository and operations the bot actually uses; never grant `admin` to bypass permission errors during testing.
5. **Protect branches:** bot creates `automation/deps-<id>` and opens a PR to `main`; configure branch restrictions/merge checks so the bot cannot bypass review.
6. **Store credentials securely:** appropriate secret store or secured variables, restricted to authorized jobs.
7. **Test:** bot must be able to create branches and PRs, while **unable** to modify repository settings or merge into protected branches against policy.
8. **Record owner, expiration, and revocation:** document who manages the token, which system uses it, and revocation conditions.

The branch naming in step 5 is an example team convention; ensure PR creation and merging comply with real policies.

### 5.2. Common Bot Implementation Mistakes

- Using an **administrator's personal token** for every bot: hard to revoke when staff change; overly broad scope and excess permissions.
- Using **one token across build, release, and deploy**: leakage in a test job creates a path to production.
- Allowing bots to **push directly to `main`**: bypasses review of automated changes.
- Embedding secrets in Git URLs or commands that appear in logs: risks exposure via shell history, logs, traces, or remote configs.
- Granting workspace tokens “for convenience”: expands potential blast radius from a single compromised repo or integration.

## 6. Separating Permissions Across Bitbucket Pipelines Stages

A pipeline often contains steps with different trust levels. For instance, a test step running on PR code may execute scripts altered by the PR author. Therefore, never expose production deployment secrets directly to this step, even if variables are marked **secured**.

### 6.1. Three Levels of Pipelines Variables to Distinguish

| Configuration Type | Typical Usage Scope | Authorization Note |
| --- | --- | --- |
| **Workspace variables** | Values shared across multiple repositories in the workspace. | Do not store workspace-wide production secrets just for ease of setup; scope may exceed need. |
| **Repository variables** | Variables used for builds of one repository. | Use only for repository-scoped details; managed by authorized roles. |
| **Deployment variables** | Environment-specific variables like `staging` or `production`. | Appropriate for isolating environment credentials; combine with deploy permission and branch controls. |

Bitbucket Pipelines supports marking sensitive variables as **secured** to restrict display and mask values in logs. This is a helpful safeguard, **not an absolute security boundary**: code with access to the variable could intentionally exfiltrate the value. Thus, who can edit pipelines and trigger jobs holding secrets must be controlled.

### 6.2. Example Pipeline Separating Test and Deploy

```yaml
# Illustrative example; replace scripts with real project commands.
image: node:20

pipelines:
  pull-requests:
    '**':
      - step:
          name: Test PR without deployment credentials
          script:
            - npm ci
            - npm test

  branches:
    main:
      - step:
          name: Build
          script:
            - npm ci
            - npm run build
      - step:
          name: Deploy staging
          deployment: staging
          trigger: manual
          script:
            - ./scripts/deploy-staging.sh
      - step:
          name: Deploy production
          deployment: production
          trigger: manual
          script:
            - ./scripts/deploy-production.sh
```

In this example, the PR step only runs tests. Deploy steps use **deployment variables** for their respective environments, configured in Repository settings → Pipelines → Deployments and active only when properly configured by the organization. `trigger: manual` adds a manual trigger step but **does not create a secure approval mechanism by itself**; inspect pipeline run rights, branch limits, deployment permissions, and enforcement capabilities per Bitbucket Cloud plan. Some **custom deployment permissions** require the Premium plan.

Never put tokens, private keys, or passwords directly in `bitbucket-pipelines.yml`. When values are needed, use secrets scoped to the exact repository or environment and restrict system permissions where the job consumes them. Public values like environment names or artifact paths do not need to be treated as secrets.

### 6.3. Runner Boundaries

Self-hosted runners often have access to internal networks, the Docker daemon, local disks, or cloud metadata depending on deployment. Bitbucket permissions are only one part of the security model. Administrators must:

- Run runners under a least-privileged OS account; restrict Docker socket access, elevated privileges, and mounted filesystems.
- Avoid using runners holding production credentials for untrusted PR jobs without adequate isolation.
- Segregate runners or environments by sensitivity level when needed; avoid persisting long-lived secrets on shared build machines.
- Restrict outbound network traffic and external infra access; allow only endpoints the job truly requires.
- Keep runner/images updated, monitor logs, scrub temporary data, and disable unused runners.
- Manage runner registration credentials separately from Git tokens and deployment credentials.

A runner may hold sufficient rights to clone a repository without needing production deployment rights. Never assume code running in a step is trustworthy merely because it executes on an operations team's runner.

## 7. Webhooks: Verifying Events Before Triggering Actions

Webhooks deliver events like push, PR created, PR merged, or build status to a receiving service. **Receiving webhooks does not require a bot to have repository write permission.** What the receiver needs first is a mechanism to verify messages genuinely originate from the trusted sender.

Bitbucket Cloud supports **webhook secrets** and HMAC signatures in the `X-Hub-Signature` header. Per current documentation, the common format is `sha256=<hex-digest>`. The receiving service should:

1. Use HTTPS and store the webhook secret in the receiver's secret manager.
2. Read the **raw request body** to compute HMAC; do not re-format JSON before computing the signature.
3. Read the `X-Hub-Signature` header, validate the algorithm, and compare HMAC digests using a timing-safe comparison.
4. Process only **allowlisted events**, checking expected repository/workspace fields in the payload.
5. Enforce idempotency, rate limiting, and secret-free logging.
6. For webhooks capable of triggering releases, apply **additional authorization controls** before deploying; a signature only authenticates the message, not release authorization.

Example signature verification function in Node.js (suitable for integration into a handler receiving raw body):

```javascript
import { createHmac, timingSafeEqual } from 'node:crypto';

export function verifyBitbucketWebhook(rawBody, signatureHeader, webhookSecret) {
  if (!Buffer.isBuffer(rawBody) ||
      typeof signatureHeader !== 'string' ||
      typeof webhookSecret !== 'string') return false;

  // Accept only sha256; handle other algorithm versions per policy.
  if (!/^sha256=[a-f0-9]{64}$/i.test(signatureHeader)) return false;

  const expected = 'sha256=' +
    createHmac('sha256', webhookSecret).update(rawBody).digest('hex');
  const received = Buffer.from(signatureHeader.toLowerCase(), 'utf8');
  const calculated = Buffer.from(expected, 'utf8');

  return received.length === calculated.length &&
    timingSafeEqual(received, calculated);
}
```

In production systems, middleware must preserve the **raw body** prior to JSON parsing and validate the signature **before** processing the event. Add constraints for event type, repository ID, retry/deduplication, and downstream service authorization. Checking only the sender IP address or trusting the `repository` field in the payload **is insufficient** to verify origin.

## 8. Implementing Least-Privilege Policy Step by Step

```mermaid
flowchart TD
    A["Inventory bots, CI jobs, runners, and integrations"] --> B["Document purpose, resources, operations"]
    B --> C["Select smallest-scope credential"]
    C --> D["Select scopes and expiration"]
    D --> E["Store secret in appropriate environment scope"]
    E --> F["Test allowed actions"]
    F --> G["Test actions that must be denied"]
    G --> H["Record owner, review, and rotation"]
    H --> I["Monitor, revoke when no longer used"]
```

### 8.1. Sample Access Grant Record

Before issuing a token, record at minimum:

```yaml
# This is an illustrative policy form, NOT a Bitbucket YAML config.
identity: ci-test-api
owner: payments-platform
purpose: "Clone payments-api to run unit tests"
resource: "repository: acme-engineering/payments-api"
actions:
  - read-repository
credential_type: repository-ssh-access-key
environment: ci-test
expires_or_review_at: "Per organization rotation policy"
revocation_owner: payments-platform
negative_checks:
  - "Cannot push"
  - "Cannot edit repository settings"
```

This YAML is purely descriptive and serves as approval evidence; never store private keys or token values in records. Systems lacking automatic expiration must have manual review and revocation schedules.

### 8.2. Testing Both Allowed and Denied Paths

Good permission testing must verify **both directions**:

- **Positive test:** `ci-test-api` can clone `payments-api` and read permitted commits.
- **Negative test:** the same credential **cannot** push to branches, **cannot** access out-of-scope repositories, and **cannot** edit settings.
- **Deployment test:** staging job accesses only staging resources; production secrets do not appear in runtime/logs/artifacts of test jobs.
- **Webhook test:** properly signed messages are processed; messages with invalid signatures, missing signatures, wrong events, or wrong repositories are rejected.
- **Revocation test:** after revoking the token/key, new connections lose access; verify the replacement integration still works.

Negative permission tests should run in a test environment or via **non-mutating** requests whenever possible, avoiding unintended commits, PRs, or deployments.

## 9. Credential Lifecycle Management

Even a “read-only” token can leak private source code. Thus, least-privilege policy must go hand in hand with lifecycle management.

| Stage | Required Actions |
| --- | --- |
| **Create** | Have owner, purpose, scope, resource, expiration date, and approval evidence. |
| **Store** | Appropriate secret store/secured variables; never put into Git, PRs, issues, chat, screenshots, or logs. |
| **Use** | Supply to the right job and environment; avoid printing secrets, passing via CLI args/logs, or saving in artifacts. |
| **Monitor** | Know which systems use the credential; audit available access/activity logs and detect unexpected usage. |
| **Rotate** | Create new credential with equal or narrower scope, update consumers, test, then revoke old credential. |
| **Revoke** | Delete token/key when job stops running, member changes teams, integration is removed, or exposure is suspected. |

**Note:** A replacement token must have its permissions reviewed from scratch. Copying all scopes from an old token without review can perpetuate authorization mistakes for years.

### 9.1. When a Secret Exposure Is Detected

1. Record where and when the exposure occurred; notify security owners/maintainers per incident workflow.
2. **Revoke or disable the exposed credential** as soon as possible and issue a narrowly scoped replacement.
3. Audit usage logs and impact across repositories, Pipelines, deployments, or external services.
4. Scrub exposed data from logs, artifacts, issues, PRs, and Git history via appropriate procedures; **merely deleting the line containing the secret in a new commit is insufficient**.
5. Re-test automation with the new credential; document root cause and improve secret storage/provisioning.

If the credential had deployment permissions, audit the target systems as well rather than stopping at replacing the token in Bitbucket.

## 10. Hands-On Scenario: Dependency Update Bot

The Payments team wants to automate dependency update proposals for `payments-api`, run tests, and submit PRs for human reviewers to decide. A secure design:

1. Administrators define the bot's task strictly as **reading code, creating update branches, and opening PRs**; no merging, no deploying.
2. The bot uses a repository-dedicated credential with scopes strictly sufficient for Git and PR-creation APIs.
3. `main` is protected by branch restrictions; PRs require reviewers and appropriately configured merge checks.
4. The pipeline runs lint/test on PRs in a step without production secrets.
5. Only once the PR is merged per workflow does the `main` pipeline proceed to build/release steps.
6. The production deploy step uses environment-specific credentials with deployment permissions and policy-controlled triggers.
7. PR-merged notification webhooks are verified with HMAC; the receiver only sends notifications and holds no Git write token.
8. Every credential has an owner, review date, rotation method, and revocation procedure.

If the bot is compromised, an attacker can propose malicious code in branches the bot can write to; reviewers, merge checks, and pipeline controls reduce the chance that code automatically reaches production. Had the bot been given workspace admin or production secrets upfront, those guardrails could fail.

## 11. Common Errors and How to Resolve Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| CI clone fails yet developers clone fine. | Job uses a different SSH key/token or lacks repository read access. | Check the CI's actual identity, access key, and repository permissions. |
| Bot reads code yet cannot create PR. | Missing PR-creation API scope or branch write access; wrong repository. | Look up endpoint scopes and add strictly needed rights; keep branch restrictions. |
| Bot only runs tests yet has workspace admin. | Permissions granted for convenience. | Revoke broad rights; replace with read-only repo SSH access key or repo-scoped token. |
| PR pipeline sees production secrets. | Secret placed at overly broad scope or job lacks isolation. | Move credentials to deployment environment; control who edits/runs pipelines and restrict runners. |
| Runner accesses resources outside project. | Runner/instance profile has overly broad cloud or network rights. | Narrow OS permissions, cloud IAM, and network policies. |
| Forged webhook triggers workflow. | Receiver lacks HMAC verification and event/repo checks. | Enable secret, verify signature on raw body, allowlist, and idempotency. |
| Expired token halts automation. | No owner/rotation schedule. | Track expiration, replace tokens systematically, and verify before revoking old ones. |
| Token revoked yet another job keeps running with it. | Credential shared across multiple places. | Locate and separate consumers; issue dedicated tokens per app/task. |

## 12. Checklist Before Deploying a Bot or CI into Operation

**Scope and Permissions**

- [ ] Task description, owner, and list of target repositories/environments exist.
- [ ] Appropriate access key/token/OAuth selected with only necessary scopes granted.
- [ ] No workspace admin account used for routine jobs lacking administrative needs.
- [ ] Checked branch restrictions, PR rights, and merge checks for code-writing bots.
- [ ] Tested both allowed actions and actions that must be denied.

**Secrets, Pipelines, and Runners**

- [ ] Credentials live in secret store/secured variables, not in Git or logs.
- [ ] PR tests hold no production credentials; deploy environments are properly separated.
- [ ] Runners are restricted in OS privileges, network, and services outside Bitbucket.
- [ ] Deployment permissions, triggers, and environment protections verified per active plan.
- [ ] Webhook receiver verifies HMAC, event, and repository before processing.

**Long-Term Operations**

- [ ] Expiration or review schedule and revocation owner established for credentials.
- [ ] Documented zero-downtime token/key rotation procedure.
- [ ] Ability to map which automation uses each credential.
- [ ] Incident response procedure ready if secrets leak or tokens are misused.
- [ ] When decommissioning an integration, revoked keys/tokens, webhooks, and external permissions.

## 13. References

The following official documents help verify permission names, features, and limits for your active Bitbucket Cloud version:

- [Atlassian — Access tokens](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/): distinguishing repository, project, and workspace tokens.
- [Atlassian — API tokens](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens/): user-bound tokens and scopes.
- [Atlassian — Set up Repository Access keys on Linux](https://support.atlassian.com/bitbucket-cloud/docs/set-up-repository-access-keys-on-linux/): read-only SSH keys for a repository.
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): workspace/repository/deployment variables and secured variables.
- [Atlassian — Set custom deployment permissions](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/): conditions and limits for deployment permissions.
- [Atlassian — Manage webhooks](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/): webhook secrets and HMAC verification.

## 14. Key Takeaways

Granting least-privilege access to bots and CI begins with **defining tasks and scope**, then choosing credentials. Read-only clone tasks should use read-only mechanisms like repository SSH access keys; PR-creating bots need write rights and sufficient API scopes while still passing reviews/merge checks; deployments need environment-isolated credentials; webhook receivers need signature verification rather than defaulting to Git tokens. Restricting secrets per job and environment, hardening runners, testing both allowed and denied paths, and managing token lifecycles enable teams to collaborate and release on Bitbucket with a smaller risk surface.
