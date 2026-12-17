# Reviewing Tokens, Access Keys, Webhooks, and Integrated Apps

## 1. Lesson Objectives and Governance Context

A **Bitbucket Cloud** workspace typically has far more access paths than developer accounts alone: CI/CD uses tokens to clone/push code, a build host holds an SSH access key to read repositories, webhooks push pull request (PR) events to external services, and OAuth or Marketplace apps read source code and post comments. After a few months, an integration owner may leave, a pipeline may switch runners, or an old service may shut down while its token or webhook lingers. Effective access can then be **much broader than the member list visible on the repository permissions page**.

Within the **Cloud Governance** chapter, this lesson walks through an operational cycle of **inventory → permission and data assessment → keep/narrow/rotate/revoke decision → verification → evidence recording**. It belongs to the **COLLABORATION_BITBUCKET** module: mastering collaboration across workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security controls for team code changes and releases.

After this lesson, you will be able to:

1. Distinguish **user Atlassian API tokens**, **repository/project/workspace access tokens**, **SSH personal/access keys**, **OAuth consumers/apps**, and **webhook secrets**.
2. Know that **app passwords were retired on 09/06/2026**; audit and replace legacy integrations with current mechanisms.
3. Accurately inventory **owning entity, repo/project/workspace scope, API permissions, expiration, last used, and accountable owner** without collecting raw token/private key values.
4. Distinguish **read-only repository/project SSH access keys** from **workspace SSH access keys that can read and write**; never treat every SSH key as “read-only”.
5. Audit webhooks across **destination URL, events, HMAC secret, maintainer, retries, and transmitted data**.
6. Audit **OAuth consumers, consent, Marketplace/Forge/Connect/3LO apps**, and external AI/MCP/tooling access paths.
7. Understand the **rotate access token** mechanism and the grace window during which old tokens may remain valid; verify revocation on live consumers.
8. Use audit logs alongside CI/PR/receiver logs for investigations while recognizing plan and coverage limitations across log sources.
9. Design workflows for **offboarding, incident response, least privilege, periodic reviews**, and evidence reporting.
10. Complete a **metadata-only inventory lab**, build a risk register, and prepare owner-assigned remediation plans.

> **Scope:** Bitbucket **Cloud**, not directly applicable to Bitbucket Data Center/Server. Workspace, repository, bot, webhook, and email names are all fictional. The lab is **read-only** by default; never create, rotate, or revoke tokens, alter webhooks, or uninstall apps in a company environment without change approval. Never copy JWTs, API tokens, access tokens, webhook secrets, or SSH private keys into study materials.

## 2. Asset Diagram: What Access Exists Beyond Human Users?

### 2.1. A Repository Has Multiple Ingress and Egress Paths

~~~mermaid
flowchart TD
    DEV["Employee / Bitbucket user"] --> API["Atlassian API token / personal SSH"]
    BOT["CI bot / external service"] --> AT["Repository / Project / Workspace access token"]
    HOST["Build host / runner"] --> SSH["SSH access keys / service keys"]
    APP["OAuth / Marketplace / MCP / AI app"] --> OAUTH["Consent, consumer, scopes, app policies"]
    BB["Bitbucket Cloud workspace + repositories"] --> WH["Outbound webhook with payload + HMAC"]
    API --> BB
    AT --> BB
    SSH --> BB
    OAUTH --> BB
    WH --> EXT["Third-party endpoint"]
    BB --> PIPE["Bitbucket Pipelines / deployment variables"]
    PIPE --> CLOUD["Cloud roles, registry, deployment service"]
    EXT --> CALL["May call back into REST API if holding its own token"]
    CALL --> BB
~~~

**Two directions to inventory**:

- **Inbound authentication/authorization:** Accounts, API tokens, access tokens, personal/workspace SSH keys, and OAuth apps used to **call into Bitbucket**.
- **Outbound delivery/data sharing:** Webhooks, notifications, Marketplace/AI connectors, or Pipelines sending **data from Bitbucket to external systems**, potentially paired with target-side secrets/credentials.

A webhook **is not itself a REST API credential**: it pushes payloads to an endpoint, while the webhook secret **verifies payload signatures**. If the receiver also stores an access token to comment/merge PRs, evaluate **two separate credentials and two data-flow directions**.

### 2.2. Asset Comparison Table

| Asset | Bound To | What It Can Do | Primary Management Location |
| --- | --- | --- | --- |
| **Atlassian API token** | An Atlassian user account, with scopes and optional workspace restriction. | REST API/Git per scopes **and** user permissions. | Atlassian account security/tokens page; extra visibility depending on org. |
| **Repository access token** | A single Bitbucket repository. | Scoped Git/API actions within **one repo**. | Repository settings → Security → Access tokens. |
| **Project access token** | A single Bitbucket project (Premium). | Scoped actions across the project and its repos. | Project settings → Security → Access tokens. |
| **Workspace access token** | A workspace (Premium). | Scoped actions across the workspace and its repos/projects. | Workspace settings → Security → Access tokens. |
| **Personal SSH key** | A user account. | Git SSH auth per user permissions; can push if authorized. | Personal Bitbucket settings → SSH keys. |
| **Repository SSH access key** | A repository. | **Read-only clone/fetch/pull** of the attached repo. | Repository settings → Access keys. |
| **Project SSH access key** | A project. | **Read-only** across repos in the project. | Project settings → Access keys. |
| **Workspace SSH access key** | Shared across a workspace. | **Read and write** on workspace repos per Atlassian documentation. | Workspace settings → SSH keys. |
| **Webhook + signing secret** | Repository/workspace configuration. | Sends event payloads to target URL; HMAC proves origin if verified by receiver. | Webhooks UI and receiver's secret manager. |
| **OAuth consumer / app** | Workspace consumer and user/app consent. | API actions per grants, scopes, permissions, and policies. | Workspace settings → OAuth consumers; connected apps/Atlassian admin by type. |
| **Pipelines variables / OIDC** | Pipeline step, deployment/repo/workspace. | Supplies external secrets or short-lived cloud tokens. | Pipelines settings, deployments, cloud IAM. |

**Important:** Never lump **access tokens** (secret strings for REST/Git) and **access keys** (SSH public/private key pairs) together just because both contain “access”. Even less should you confuse a webhook signing secret with an OAuth client secret or OIDC ID token.

### 2.3. Separation of Responsibilities

| Role | Primary Accountability |
| --- | --- |
| **Workspace admin** | Expiry policies, workspace tokens/keys, app settings, overall governance. |
| **Project/repository admin** | Tokens/SSH keys/webhooks within their scope, repo permissions, dependent integrations. |
| **IAM/security owner** | Secret storage rules, risk assessments, incident response, log audits. |
| **CI/platform owner** | Runners, Pipelines variables, scripts, deploy keys, rotation, availability. |
| **App/vendor owner** | OAuth grants, data sent to vendors, retention, contracts, offboarding. |
| **Auditor/reviewer** | Reconcile evidence, check permission levels, track remediation without demanding secret values. |

A token lacking a **clear individual/team owner** must be treated as an **operational risk**, even if read-only: nobody knows which dependency breaks upon revocation, or who owns containment if leaked.

Sources: [Atlassian — Access tokens](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/), [API tokens](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens), [Repository/project/workspace SSH access key differences](https://support.atlassian.com/bitbucket-cloud/kb/difference-between-repository-project-and-workspace-access-keys/).

## 3. Building an Inventory Without Collecting Secret Values

### 3.1. An Inventory Holds Metadata, Not Token Secrets

**Recommended record fields**:

| Field | Fictional Example | Purpose |
| --- | --- | --- |
| `asset_id` | `bb-ci-token-027` | Identifier in the risk register, never the secret value. |
| `type` | `repository_access_token` | Selects the right permission rules and revocation procedure. |
| `workspace/project/repo` | `training-team/checkout-api` | Actual scope. |
| `display_name / fingerprint` | `ci-release-2026` or public SSH fingerprint | Never store private keys or token strings. |
| `owner` | `platform-ci` | Accountable party deciding keep vs. revoke. |
| `purpose` | `publish release status` | Explains business justification for access. |
| `integration/service` | `release-bot` | Identifies consumers to update during rotation. |
| `scope/permissions` | `repository:read`, `pullrequest:write` | Reconciles least privilege by **credential type**. |
| `created/expiry/last accessed` | Metadata if provided by UI/API. | Spots stale/expiring items; never treat last-used as absolute proof. |
| `secret location` | `approved secret manager path ID` | Stores only the **governance reference**, never the secret. |
| `data destinations` | `https://hooks.example.invalid/bb` | Audits webhook/app egress. |
| `risk score & decision` | `High / rotate` | Tracks remediation. |
| `approval / due date / evidence` | `CHG-1234`, date, internal UI link | Traces approver and verification. |

If the UI does not show **last accessed** for a credential category, record `UNKNOWN` and inspect relevant logs or owner evidence. Never guess “probably unused because it's old”.

### 3.2. Sample Initial Findings Table

| ID | Type | Scope | Rights / Impact | Status | Recommendation |
| --- | --- | --- | --- | --- | --- |
| `T-01` | Repository access token | `checkout-api` | Repo read for CI | Has owner, expiring soon | Schedule rotation and test clone. |
| `T-02` | Workspace access token | Full workspace | Write PR/code | Unowned | **High**: investigate before revoking. |
| `K-01` | Repository SSH key | `checkout-contracts` | Read-only clone | Old build server decommissioned | Verify usage, plan removal. |
| `K-02` | Workspace SSH key | Full workspace | Git read/write | Shared machine | **Critical candidate**: evaluate and replace with narrower key. |
| `W-01` | Webhook | Payments repo | Sends PR payload externally | URL maintainer unclear | **High**: find receiver and data contract. |
| `A-01` | OAuth consumer/app | Multiple repos | Read+Write | Vendor unreviewed | Review contract/scopes, revisit grant. |

This is **fictional data for study**, not findings from your workspace. Final decisions depend on **actual scopes, data sensitivity, logs, owners, and recovery paths**.

### 3.3. Sources to Reconcile

1. **Workspace settings:** Access tokens, SSH keys, OAuth consumers, apps, audit settings, membership/groups.
2. **Project settings:** Project-level access tokens and SSH access keys, inherited repo permissions.
3. **Repository settings:** Access tokens, Access keys, Webhooks, Pipelines variables, permissions, branch restrictions.
4. **Personal accounts of relevant users:** API tokens, personal SSH keys, authorized apps/consent — inventoried only via the owner or authorized admin channels.
5. **Pipelines/runners/cloud systems:** Jobs consuming credentials, deployment variables, secret manager owners, runner hosts, and cloud roles.
6. **External receivers/Marketplace vendors:** Endpoints, webhook handlers, account owners, OAuth app scopes, data retention, uninstall plans.
7. **Audit logs / change tickets / CI runs:** Last used dates, creators/modifiers, active flows.

**There is no single “Settings” page listing every credential type across all layers and accounts.** Coordination with workspace/project/repo owners and users is essential. Specifically, **access tokens do not appear as users in repository permission listing APIs** even though they execute API actions per scope; maintain a separate token inventory.

### 3.4. Recording Source of Truth and Freshness

Record `observed_at`, `observer`, `source_url`, and `evidence_scope` per row. A screenshot of Access tokens from last week does not prove a token still exists today; before sensitive changes, **re-verify immediately beforehand**.

For workspaces with hundreds of repositories, you can automate metadata retrieval using **official Atlassian-supported endpoints and minimal inventory scopes**, never running a “scan every repo” bot with a workspace write/admin token just to build a spreadsheet. Items lacking a listing endpoint must be inventoried manually rather than inventing endpoints/permissions.

## 4. Atlassian API Tokens and Legacy App Passwords

### 4.1. Timeline Milestones Using Accurate Dates

Per Atlassian:

| Milestone | Meaning |
| --- | --- |
| **09/09/2025** | New app passwords can no longer be created in Bitbucket Cloud. |
| **09/06/2026** | All legacy app passwords disabled. |
| **Current (12/2026)** | Use **scoped Atlassian API tokens** in place of app passwords for corresponding integrations. |

Since this lesson is dated **December 2026**, never instruct learners to “create a new app password” for Git or REST integrations. If a legacy app hasn't migrated, it is likely failing authentication rather than operating on a valid app password. Inspect logs, migrate the credential scheme, and **revoke/remove legacy secret references** per policy.

Sources: [Atlassian — Revoke an app password](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/) and [API tokens](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens).

### 4.2. API Tokens Are Bound to **Users**, Not Repositories

An Atlassian API token:

- Is a credential **bound to a personal Atlassian account** with scopes.
- Can be scoped to a single **Bitbucket workspace** upon creation where supported, yet still reflects the user's effective permissions.
- Is intended for **a single purpose**, never shared across teams/apps.
- Cannot sign in to the Bitbucket UI; does not bypass account 2SV/SSO.
- Cannot have its value viewed again or scopes edited after creation; create a new token if permissions change or the secret is lost.
- Atlassian REST docs state **API tokens have an expiration**, up to **one year**, when created via current flows.
- For **Bitbucket REST API Basic authentication**, the username is the creator's **Atlassian email** and the password is the **API token**; never use the Bitbucket username or token label as username.

**Do not treat an API token as permissions independent of the user:** When a user loses repo permissions or is offboarded, integrations relying on that user must be reviewed and migrated to appropriate **service identities/resource-scoped access tokens**; never leave a former employee's personal credential running as a long-term bot token.

### 4.3. Example Verification Log Without Exposing the Token

Safe review log:

~~~text
Type: Atlassian API token
Owner account: cicd-operator@example.invalid
Workspace restriction: training-team (if configured)
Required scopes: exact list from API endpoint docs
Actual scopes: reviewed in account UI by owner
Expiry: YYYY-MM-DD
Last observed use: build #... / tool logs (no secret)
Secret storage: approved secret manager reference only
Rotation decision: keep / narrow / replace / revoke
~~~

Never paste API tokens onto command lines captured by shell history or print `Authorization` headers in CI logs. When testing REST via `curl`, use approved secret injection; in this lab, comparing **scopes and endpoints** on paper suffices.

### 4.4. Effective Capabilities May Exceed Scope Names

Cross-reference **API token scopes** against exact endpoints and token categories. A token able to view repositories may also read source code, PR metadata, or sensitive details depending on APIs granted. Never assume “read” means public data; read access on a private repo still risks source code leakage.

Risk areas to inspect:

- `read:repository:bitbucket` or equivalent rights: does it need **the entire repo**, or just one file?
- PR comments/tasks: scope docs may define distinct side effects per token category.
- SSH key administration, webhook/runner/pipeline variable permissions if granted write scopes.
- Workspace-wide visibility or search APIs: could it expose repositories outside the intended boundary?

**Never grant admin/write/delete scopes to fix 401/403 errors before finding the root cause.** Errors often stem from expired credentials, lost user permissions, wrong account email, bad URL/path, or unsupported plan features.

## 5. Repository, Project, and Workspace Access Tokens

### 5.1. Three Access Token Tiers — Three Blast Radii

| Tier | Scope | Appropriate Use Case | Risk |
| --- | --- | --- | --- |
| **Repository access token** | One specific repository. | PR bot or CI cloning/pushing within a single repo. | Smaller blast radius if properly scoped. |
| **Project access token** | One project and its repositories. **Premium**. | Automation genuinely serving a group of repos. | One leaked secret compromises multiple repos. |
| **Workspace access token** | One workspace and all underlying projects/repos. **Premium**. | Centrally managed integration reviewed by Security. | Largest blast radius within the workspace. |

**Access tokens differ from API tokens:** Resource access tokens belong to a **repo/project/workspace**, not an employee. When calling REST or commenting on PRs with an access token, Atlassian can display the token as a **distinct actor** in UI/audit logs; Git commit author records still follow Git metadata and separate signing processes.

**Platform boundaries:** Resource access tokens cannot log in to the web UI, administer workspace-level actions, or access resources **outside their creation boundary**. Repository user/permission APIs also **do not** provide a complete inventory of access token actors.

### 5.2. Metadata to Audit at Each Tier

1. **Display name** and purpose: e.g., `jira-sync-pr-comment`, not an unowned `test-token-42`.
2. **Owner/application**: repo/project/workspace admin and service maintainer.
3. **Scopes** matching exact endpoints/actions; never grant `repository:write` to a read-only bot.
4. **Expiry date** and whether the organization enforces a maximum expiry.
5. **Created / last accessed** when shown in UI; never treat “last accessed” as absolute proof of disuse due to logging gaps.
6. **Secret manager reference**, consuming CI/scheduled jobs, and systems requiring updates on rotation.
7. **Branch/PR boundaries** enforced via branch restrictions/merge checks; write tokens must not bypass policy.
8. **Accessible data**: private source, PR discussions, pipelines metadata.
9. **Revoke/rotate and verification plan**: owner, maintenance window, rollback.

Per Atlassian documentation, there is a **limit of 25 access tokens** per workspace/project/repository tier. Quantity limits **do not replace least privilege**; never create one broad workspace token instead of 20 narrow repo tokens merely to simplify your inventory.

### 5.3. UI Paths to Inventory Resource Tokens

| Type | Typical Navigation Path |
| --- | --- |
| Repository token | **Repository settings → Security → Access tokens**. |
| Project token | **Project settings → Security → Access tokens**. |
| Workspace token | **Workspace settings → Security → Access tokens**. |

Only users with corresponding admin permissions see full controls. **Never claim you can view a token secret again**: secret values are shown only upon creation/rotation and cannot be retrieved later; the UI displays administrative metadata.

### 5.4. Expiry Policies and Lifetimes

Workspace admins can configure **Access token expiry date range** under **Workspace settings → Security → Access tokens**; Atlassian docs describe a default of **365 days** and recommend capping at one year. Policy may permit `No expiry` if configured, though that does not make non-expiring credentials safe.

**How to evaluate:** Production deployment tokens need not rotate on the exact same cadence as read-only tokens. Yet every token requires an owner, TTL/rotation schedule, monitoring, and revocability based on data sensitivity, privileges, and operational disruption risk.

### 5.5. Rotating Access Tokens — How It Differs from Creating New Ones

Atlassian supports **Rotate** on Access tokens pages at repository/project/workspace levels. This generates a **new secret value and new expiration**, preserving the token's name and scopes. You must then **update all consumers**; if you need to narrow scopes, you may need to **create a replacement token with tighter scopes** and revoke the old one per plan.

**Old token validity window per Rotate documentation:**

| Old Token Status Before Rotate | Old Token Behavior |
| --- | --- |
| Already expired | Remains invalid. |
| Expiring within ≤30 minutes | Remains valid until its existing expiration time. |
| Remaining validity >30 minutes | Old token's remaining lifetime is shortened to a maximum of **30 minutes**. |

**Do not misunderstand:** Clicking Rotate **does not always invalidate the old secret instantaneously**. The overlap window exists so jobs can be updated; during a **critical secret-leak incident**, prioritize **immediate Revoke/deny per incident process** rather than relying on rotation with a grace period without risk review.

### 5.6. Verified Rotation Runbook

1. **Verify owners and dependencies:** List jobs, hosts, environments, secret-manager paths, and rollback owner.
2. **Assess risk & obtain change approval:** Can write access affect production? Can jobs be paused?
3. **Generate new secret:** Rotate or create a replacement token adhering to scope/expiry policies via authorized UI.
4. **Update secret store** for consumers; never paste into Git/tickets/chat.
5. **Test valid flows:** clone/read PR/build status on sandbox/current SHA per exact scopes.
6. **Verify old token invalidation:** After the grace period or explicit revoke, old credentials must be rejected — test only in authorized environments.
7. **Check logs:** Zero unexpected 401/403s, no tokens printed in CI output, jobs executing under the expected actor.
8. **Update inventory:** Rotation date, new expiry, owner, scopes, updated consumers, evidence.

**Important:** Downstream layers may cache secrets or maintain separate sessions/tokens. Revoking a Bitbucket access token **does not automatically purge** copies stored on build hosts, vault backups, or artifacts; handle those via data/incident workflows.

Sources: [Atlassian — Access tokens](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/), [Rotate a repository access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-repository/), [Require access token expiry](https://support.atlassian.com/bitbucket-cloud/docs/require-access-token-expiry/).

## 6. Personal SSH Keys, Repository/Project Access Keys, and Workspace SSH Keys

### 6.1. Three Easily Confused Roles

| SSH Key | Used By | Rights / Management |
| --- | --- | --- |
| **Personal SSH key** | Employees running `git clone`, `git push` per account rights. | Can **read/write** per user permissions/branch restrictions; not read-only by default. |
| **Repository access key** | CI/build host cloning/fetching a single repo. | **Read-only**; the same public key may be added to multiple repos, requiring blast-radius review. |
| **Project access key** | Build server reading repos within a project. | **Read-only** across the project; cannot push. |
| **Workspace SSH key** | Shared automation across a workspace (team workspace). | Per Atlassian KB, grants **read/write across all repos** in the workspace. |

**High-risk warning:** Never assume “SSH access keys are always read-only”. **Repository and project** keys are read-only, whereas **workspace-level SSH keys** carry broad **write** capability. For jobs only running `git fetch`, choose repository/project read-only keys rather than workspace SSH keys.

### 6.2. Evaluating an SSH Key Without Touching the Private Key

Details to inspect:

- **Public key fingerprint**, key type/algorithm, label (if shown).
- Scope (**personal/repository/project/workspace**) and affected repos.
- Host/runner/VM storing the **private key**, its owner, and secure storage location.
- Purpose: clone, mirror, tag/push, dependency fetch, signed commits (distinct from SSH transport auth).
- **Expiry** if supported by key type/UI; review date and usage evidence if available.
- Whether the host remains managed, with disk encryption, SSH agent, passphrase/KMS/hardware token, and access controls.
- Could anyone read copies of the private key on old VMs, Docker images, or backups?
- If an account/runner was offboarded, was the key revoked at every scope?

To check a public key's fingerprint **on an authorized host**:

~~~bash
# Reads only the public key; never pass a private key.
ssh-keygen -lf "$HOME/.ssh/id_ed25519_ci_readonly.pub"
~~~

This uses POSIX/Git Bash syntax and a **fictional** path. On Windows PowerShell, use the corresponding path. Never `cat` private keys or paste keys into tickets to compare fingerprints; fingerprint/public key metadata is sufficient.

### 6.3. Verifying Clone and Push Permissions Safely

- For a **read-only repository/project access key**, a successful clone/pull is the positive test; **you do not need to attempt pushing to a protected repo** to prove it lacks write access.
- For a **workspace SSH key**, inspect UI configuration and docs first; never place this key on an unmanaged host.
- An SSH public key is not a **commit signature**; `git push` authenticated over SSH can still deliver unsigned commits. GPG/SSH commit signing and branch restrictions are separate layers.
- Git commit author fields reflect `user.name`/`user.email`, not proof of who held the push key; audit push/CI identities separately.

### 6.4. Revoking Keys at the Right Scope

If a build server's private key is compromised:

1. Identify **every place the public key was registered** (potentially multiple repositories/projects/workspaces/personal accounts).
2. Isolate the host and halt jobs using the key per the incident owner.
3. Remove the public key from all corresponding locations based on plan/urgency.
4. Generate a fresh key pair on a managed host and register the **new public key** with minimal scope.
5. Verify read-only clone/fetch behavior and audit abnormal activity.
6. Scrub **private key copies** from hosts/backups/caches per policy; UI removal alone does not erase external copies.

**Do not confuse SSH key expiration/revocation with token rotation:** Rotating SSH keys means generating a new key pair and registering the new public key, not clicking Rotate on HTTP access tokens.

Sources: [Atlassian — Set up repository access keys](https://support.atlassian.com/bitbucket-cloud/docs/set-up-repository-access-keys-on-linux/), [Project access keys](https://support.atlassian.com/bitbucket-cloud/docs/set-up-project-access-keys-on-linux/), [Workspace/repository/project access keys differences](https://support.atlassian.com/bitbucket-cloud/kb/difference-between-repository-project-and-workspace-access-keys/).

## 7. Webhooks: Auditing Destination URLs, Events, and HMAC Signatures

### 7.1. A Webhook Is More Than a “Notification”

Suppose repository `checkout-api` has a webhook configured:

~~~text
Event: pullrequest:created / pullrequest:updated
Destination: https://hooks.example.invalid/bitbucket/pr
Receiver owner: quality-gate-team
Transport: HTTPS
Signing secret: stored on sender and receiver (actual value hidden)
Payload: PR metadata, source/destination, actors, links
Receiver downstream action: create Jira issue or AI review comment
~~~

A webhook needs no Bitbucket access token to **push** payloads to an external endpoint, yet it can:

- Transmit **repo names, PR metadata, authors, commit hashes, and file links** outside the organization.
- Trigger a **bot holding its own token** to call back into the API and post comments, PR tasks, or build statuses.
- Deliver to an endpoint whose domain expired or belongs to a terminated vendor.
- Cause **notification/AI/Pipelines loops** if receiver updates on a PR trigger fresh webhook events.
- Accept forged payloads if the receiver **skips HMAC verification**.
- Exfiltrate sensitive details inside events/linked data unreviewed by policy.

Therefore, inspect **sender config + receiver + downstream credentials + data flow**, not merely whether the webhook says Active.

### 7.2. UI and Fields to Inventory

In a repository with admin permissions, go to **Repository settings → Webhooks**. Depending on the integration, workspace-level hooks or apps may live elsewhere; consult owners rather than assuming repository Webhooks are exhaustive.

| Field | Audit Questions |
| --- | --- |
| **Description/name** | Does it identify the service/owner rather than a vague `temp-hook`? |
| **URL** | Uses HTTPS and an org/vendor-approved hostname/domain? Does the URL embed tokens, passwords, or query secrets? |
| **Events** | Subscribed only to required push/PR/build events? Or broadly to everything? |
| **Active state** | Enabled or disabled? Why? |
| **Secret configured** | Is a strong signing secret configured and verified by the receiver? Where is the secret managed? |
| **Receiver** | Who operates it? Data retention, logs, timeouts, failure handling, status endpoint? |
| **Last delivery/status** | Is delivery/error history available and meaningful for the audit date? |
| **Consumer actions** | Does the receiver merely log/notify, or also comment, modify PRs, merge, deploy? Using which credential? |
| **Data governance** | Does payload flow to unapproved third parties or regions? Any PII/secrets involved? |
| **Change control** | Are URL/secret/event changes backed by approved tickets? Who can disable/revoke? |

If a URL embeds real credentials in fragments or query parameters, treat it as a **potential secret exposure** and notify the incident owner; never paste the raw URL into risk registers or shared screenshots.

### 7.3. `X-Hub-Signature` Signatures

Per Bitbucket Cloud docs, when a webhook has a secret configured, the sender computes an **HMAC** over the **raw HTTP request body** and sends it in the `X-Hub-Signature` header. Currently Atlassian specifies **SHA-256** with an algorithm prefix (e.g., `sha256=...`). The receiver should:

1. Store the webhook's **dedicated secret** in a secret manager.
2. Read the body **as raw bytes** before JSON parsing or line-ending normalization.
3. Inspect the header and allow only **policy-approved algorithms**; never blindly trust the header to downgrade to weak algorithms.
4. Compute the HMAC using the secret over raw bytes.
5. Perform a **constant-time** comparison against the received signature.
6. **Reject** requests with missing/mismatched signatures before triggering work or reading API tokens.
7. Enforce event/repository allowlists, body-size limits, and idempotency.

**Illustrative Node.js verification — verification snippet only, not a full webhook server:**

~~~javascript
const { createHmac, timingSafeEqual } = require("node:crypto");

function verifyBitbucketDelivery(rawBody, signatureHeader, secret) {
  if (!Buffer.isBuffer(rawBody) || !secret) return false;
  if (typeof signatureHeader !== "string") return false;
  if (!/^sha256=[a-fA-F0-9]{64}$/.test(signatureHeader)) return false;

  const expected = createHmac("sha256", secret)
    .update(rawBody)
    .digest();
  const received = Buffer.from(signatureHeader.slice(7), "hex");

  return received.length === expected.length &&
    timingSafeEqual(received, expected);
}
~~~

**Example limitations:** This function does not enforce TLS, event type checks, payload schemas, nonce/timestamp/replay protection, repo scoping, URL/IP allowlisting, or request size caps; add separate middleware/gateway controls. Never feed `JSON.stringify(req.body)` post-parse into HMAC verification if formatting differs from raw bytes. The example hardcodes SHA-256 per the **currently published algorithm**; if the provider changes it, update the verifier and policy rather than disabling HMAC “to make it work”.

### 7.4. HMAC Authenticates Origin, Not Every Risk

| Control | What It Achieves | What It Cannot Do Alone |
| --- | --- | --- |
| **HTTPS/TLS** | Encrypts in transit and authenticates endpoint via PKI. | Does not guarantee the target endpoint handles/stores data safely. |
| **HMAC secret** | Lets receiver verify body was signed by a secret holder. | Does not stop replay of a valid payload unless receiver deduplicates. |
| **Webhook event filters** | Reduces transmitted data and event volume. | Does not protect the receiver's downstream REST token. |
| **Repository allowlist** | Blocks forged payloads naming out-of-scope repos. | Does not stop an authorized user from triggering malicious events. |
| **Idempotency** | Prevents duplicate jobs/comments/PR updates. | Does not replace authentication or business policy. |
| **Receiver DLP/redaction** | Reduces data exfiltration to downstream services/AI. | Cannot recall payloads already sent to leaky endpoints. |

### 7.5. Auditing Secrets and URLs When a Vendor Changes

When a webhook receiver changes domains or operators:

1. Verify **domain ownership, TLS certificates**, data contracts, and the new operator.
2. Confirm the legacy service stopped processing/forwarding and check if stored data must be deleted.
3. Generate/rotate the signing secret via an approved change, updating **sender and receiver** in coordination.
4. Test valid and invalid HMACs **in a lab**, never sending live production events containing real data to public test endpoints.
5. Plan cutover timing and missed-event recovery; if disabled briefly, build reconciliation **via read-only API** where permitted.
6. Record old/new endpoint metadata, owner, test results, and legacy receiver decommission time.

**Never equate an HTTP 2xx webhook response with “safe”:** The receiver may simply acknowledge receipt while downstream tasks fail or leak data elsewhere.

Sources: [Atlassian — Manage webhooks](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks), [Bitbucket Cloud REST API — Webhooks](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/).

## 8. OAuth Consumers, Marketplace Apps, and Third-Party Integrations

### 8.1. An OAuth Consumer Is Not Just Another Admin User

**OAuth 2.0** lets authorized applications access Bitbucket APIs per grants/scopes. Bitbucket Cloud manages **OAuth consumers** under **Workspace settings → Apps and features → OAuth consumers** (menu labels may vary by UI). Inspect fields such as **name, description, callback URL, scopes**, and where the client secret is stored.

An OAuth consumer can linger even when **no one uses it**, or an app may retain user grants/refresh tokens depending on flow. Inventory all of:

- **Consumer registration**: client ID/name, scopes, redirect/callback URLs, app owner.
- **User/admin authorization**: Who consented, which resources the app accesses, whether org policies restrict it.
- **Access/refresh token lifecycle**: Token expiry, rotation/revocation, service stores.
- **App installation/grant**: Marketplace/Forge/Connect/3LO apps may carry separate installation permissions and data stores.
- **Third-party data handling**: Vendor/subprocessors, retention/training terms, region, support access, billing, export/deletion methods.

**Do not assume all “apps” are removed from one menu.** OAuth consumers, Marketplace connected apps, user-authorized apps, Atlassian MCP, and app credentials may appear across distinct admin/consent pages.

### 8.2. App Categories and Controls to Evaluate

| Type | Context | Special Controls |
| --- | --- | --- |
| **Custom OAuth 2.0 consumer** | CRM, release bot, custom API client. | Exact callback URI, app scopes, secret owner, token storage/expiry, consent. |
| **Marketplace/Forge/Connect app** | Code quality, automation, notifications. | Installation/grants, vendor permissions, data processing, uninstall/revoke. |
| **Atlassian MCP / AI coding connector** | AI client reading PRs/code/Jira. | Connector permissions, data sent to models, tool write abilities, external providers. |
| **Webhook receiver** | Service receiving Bitbucket events automatically. | HMAC, event selection, endpoints, downstream credentials. |
| **CI third-party action / Bitbucket Pipe** | Container/code running in Pipelines. | Image digest, maintainer, permissions, injected secrets, code supply chain. |
| **Personal OAuth consent** | Developer authorizing IDE/plugin access. | App scopes, repos user can access, offboarding and consent revocation. |

**Identically named scopes do not guarantee identical behavior** across API tokens, resource tokens, and OAuth/Connect apps. Cross-check **token category + API endpoint + actual HTTP method (GET/POST/PATCH/DELETE)**. PR read access is not public access; reading private code can be highly sensitive.

### 8.3. Ten-Question App Assessment Checklist

1. **Business purpose:** What does the app do, is it still used, is there an internal alternative?
2. **Accountability:** Who owns it, who approves install/renewal/removal?
3. **Scopes:** Does it hold `repository:write`, PR approve/merge, pipeline variables, workspace settings, or admin?
4. **Repo/data selection:** Can the app read the **entire workspace** when it only needs one repo? Does data contain PII, log secrets, or private source?
5. **Credential location:** Where are client secrets/refresh tokens stored, who can read them, is access audited?
6. **OAuth callback:** Is the URL HTTPS, on an approved vendor domain, not pointing to dev boxes or former employees?
7. **Vendor security:** DPA, SOC reports/attestations where needed, incident SLA, data residency, subprocessors/retention, AI training terms.
8. **Runtime access:** Does the app have runner/CI access, or can it create webhooks or push PRs?
9. **Evidence:** Are usage logs, installation lists, token activity, change tickets, and owner sign-offs available?
10. **Exit plan:** Disconnect/revoke/uninstall, delete synced data, notify stakeholders, and verify the system stops calling back.

### 8.4. Comparing “Installed App” vs. “Actively Usable App”

An app may display as installed yet have **revoked user access**, or retain a user OAuth grant after the service shut down. Never rely on a single UI flag; instead:

- Check **installation/authorization status** at the exact site/org/workspace.
- Ask the integration owner and inspect **usage metadata** within authorized bounds.
- Inspect token/app scopes; never make write API calls just to “test”.
- Check which webhooks, Pipelines variables, receivers, or project access tokens depend on the app.
- Sequence removal **in the right order**: migrate consumers → revoke grants → uninstall → verify no lingering data/credentials/deliveries.

Per Atlassian Administration, **Connected apps** for certain Marketplace/Forge/3LO apps can be removed by org/site admins via **Uninstall**; user/system grants can be revoked by app type. Check the exact **product/site**, since not every Bitbucket OAuth consumer shows up in the same connected-apps list.

### 8.5. OAuth Scopes and Consent Do Not Replace Branch Policy

If an OAuth bot can create PRs or push, you still require:

- Protected branches and merge checks.
- Independent human reviewers (especially for bot-generated or AI-generated changes).
- Restricted service account roles, clear actor attribution, and auditing.
- Controls preventing the bot from self-approving and merging its own PRs.
- Build status verification on the **current commit SHA**; a bot comment saying `PASSED` is not test evidence.

**Never grant Admin so a bot “stops failing”:** 401/403 errors may stem from user permissions, OAuth scopes, expired/withdrawn consent, or org app policies; diagnose layer by layer.

Sources: [Atlassian — Use OAuth on Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-oauth-on-bitbucket-cloud), [Manage organization's Marketplace and third-party apps](https://support.atlassian.com/security-and-access-policies/docs/manage-your-users-third-party-apps), [Bitbucket Cloud REST API scopes](https://developer.atlassian.com/cloud/bitbucket/bitbucket-cloud-rest-api-scopes/).

## 9. Pipelines Variables, OIDC, Runners, and External Secrets

### 9.1. Inventory More Than Bitbucket Login Credentials

Bitbucket Pipelines can store or inject into jobs:

| Source | Example | Risk If Omitted from Inventory |
| --- | --- | --- |
| **Workspace variables** | Shared API token/service credential across repos. | Overly broad sharing; unvetted PR scripts might access unneeded secrets. |
| **Repository variables** | Registry read token, external webhook auth. | Secrets linger after service retirement or owner handoff. |
| **Deployment variables** | Staging/prod cloud credentials. | Unapproved PRs/branches reach steps holding production rights. |
| **Bitbucket Packages native credentials** | `BITBUCKET_PACKAGES_USERNAME`, `BITBUCKET_PACKAGES_TOKEN`. | Confusing native tokens with user tokens or misjudging cross-repo scope. |
| **OIDC identity tokens** | `BITBUCKET_STEP_OIDC_TOKEN` for `oidc: true` steps. | Overly permissive cloud trust policies; logs leaking JWT/session credentials. |
| **Runner registration/SSH keys** | Build hosts connecting to Bitbucket / cloning repos. | Old hosts retaining private keys or sensitive network access. |
| **External secrets managers** | AWS Secrets Manager / Vault / Key Vault. | Overlooking cloud-side roles/trust/secret expiry when checking only Bitbucket variables. |

**Secured variables** hide values in certain UI views/logs, yet **do not stop step scripts from using the secret**. Log masking cannot guarantee hiding every transformed variant of a token. Thus scopes/triggers, repo trust, CI code review, runner isolation, and cloud IAM remain mandatory.

### 9.2. Using OIDC Where Appropriate

For deployments to clouds supporting federation, prefer **OIDC + short-lived cloud credentials** over long-lived cloud API keys. A Bitbucket step with `oidc: true` issues a token verified by the cloud against issuer/audience/subject to assume a scoped session role.

**Do not confuse:** Bitbucket step OIDC **is not a drop-in replacement for every repository access token or SSH access key**; it primarily proves workload identity to **external resource servers**. Git clones/repo APIs still require Bitbucket-supported auth. Moreover, an overly broad OIDC role or untrusted PR script can still cause harm within the session window.

### 9.3. Runners Retain Credential Traces

Audit self-hosted runners:

- Which hosts are Online/Offline? Who manages and patches them?
- Are private SSH keys or tokens left on disk, inside Docker layers, or in host environments?
- Can runners labeled `env.prod`/`network.internal` accept untrusted PRs?
- Do multiple repositories share a workspace runner sharing filesystems, caches, or networks?
- Could stale credentials linger in cached images, logs, backups, `~/.m2/settings.xml`, or Docker configs?
- Are agent software/OS patched, logs access-controlled, kill switches ready, and isolation enforced?

**Labels are not access controls:** `runs-on` only selects a runner matching labels; it is neither a deployment permission nor a secret ACL. In particular, Linux Shell/Windows/macOS Shell steps execute directly on the host, demanding stronger trust boundaries than runner names alone imply.

### 9.4. Prevent Tokens from Leaking Through Side Channels

~~~text
NEVER:
  Run printenv / env to debug all variables in logs.
  Paste Authorization headers or tokens into PR comments/Jira tickets.
  Commit .env files, private SSH keys, cloud credentials, or unredacted settings.xml.
  Bake tokens into Dockerfile ARG/ENV or image layers.
  Upload token files into Pipelines artifacts/caches.
  Send Slack/webhook alerts containing URLs with embedded credentials.
  Let bots self-review and auto-merge with uncontrolled writer tokens.
~~~

Upon suspected exposure, **revoke/rotate at the source, hunt down copies, and audit actions taken** rather than merely deleting log lines. For static credentials, manage host logouts/restores; for short-lived credentials, check active provider sessions.

Sources: [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/), [Atlassian — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/), [Atlassian — Integrate Pipelines with OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/).

## 10. Assessing Effective Permissions and Blast Radius

### 10.1. Effective Permissions = Intersection of Multiple Layers

To determine what an integration can actually do, evaluate:

~~~text
Identity and resource bound to the credential
  + Token scopes or SSH key privilege
  + Repository / project / workspace access level
  + Branch restrictions / PR merge checks / deployment permissions
  + OAuth grants / admin app policies
  + Runner / network / cloud roles if applicable
  + Specific endpoint / tool / API operation
  = Set of actions possible in that context
~~~

This is a **risk analysis model**, not a formal single-API equation. No single table holds every condition. A workspace SSH key has write rights without passing through the same rules as an OAuth app; evaluate each type against its documentation.

### 10.2. Comparing Required vs. Actual Permissions

| Need | Permissions to Verify | Should Not Grant by Default |
| --- | --- | --- |
| CI cloning one repo for tests | Read-only repository SSH key or read repo token. | Workspace SSH write / workspace token write. |
| Bot reading PRs for internal reports | Exact repo/PR read endpoints needed. | Repo delete/admin, pipeline variables, auto-merge. |
| Bot posting PR comments | Comment endpoint scope/token, auditing, idempotency. | Source write/push or approvals if unneeded. |
| Cross-repo package consumer | Package read via valid account/service identity. | Publisher's writer token. |
| Release bot pushing Git tags | Controlled repo write in approved release flow. | Workspace-wide write/admin if single repo suffices. |
| Outbound PR event webhook | PR events only, HTTPS, HMAC, approved receiver. | All events/source sent to unvetted vendor. |
| AI summarizing internal code | Minimum read scope + data owner/provider approval. | Arbitrary filesystem/network tools or cloud deploy tokens. |
| Production deployment | Dedicated OIDC/cloud role, deployment permission, approval. | Workspace-wide static credentials across all PR steps. |

**Read-only does not mean “harmless”**: A read-only token on a private repository can still exfiltrate source code, data schemas, or system diagrams. Evaluate **confidentiality** and **integrity** separately.

### 10.3. Containing Blast Radius

| Control Pattern | Benefit |
| --- | --- |
| **One repo/token per task** | Shrinks impact if one consumer is compromised. |
| **Separate bot identities from staff** | Simplifies auditing, rotation, offboarding; avoids personal account dependencies. |
| **Separate read-only and writer credentials** | Prevents read-only scripts from holding modification power. |
| **Separate staging/prod deployments** | Prevents PR/test steps from abusing production. |
| **Per-integration webhook secrets** | Compromising one receiver cannot forge payloads for other hooks. |
| **IP/network egress controls** | Limits unintended data exfiltration, provided real cloud/provider IPs are tracked. |
| **Short expiry + rotation** | Narrows abuse windows; verify old tokens become invalid. |
| **Auditing + deny controls** | Detects and stops unplanned modifications. |

### 10.4. Detecting “Orphaned” Assets

An integration is flagged **Orphaned** when its owner departs, a repo is renamed/moved, a vendor contract ends, a runner is retired, a secret manager path is unowned, a webhook URL expires, or an OAuth consumer's purpose is unknown.

**Never bulk-revoke immediately** without mapping dependencies: an old token might still power production releases. The proper path is **assess risk → isolate/narrow rights → switch consumers → revoke with verification**, unless an active emergency demands immediate containment to limit damage.

Sources: [Atlassian — Repository-level access token permissions](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-token-permissions/), [OAuth scopes](https://developer.atlassian.com/cloud/bitbucket/bitbucket-cloud-rest-api-scopes/), [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/).

## 11. Audit Logs and Evidence: Which Events Are Recorded?

### 11.1. Distinguishing Two Audit Sources

Per Atlassian, Bitbucket Cloud offers the **workspace general audit log** under **Workspace settings → Security → Audit log**, and expanded **organization-level audit/Insights** via eligible Atlassian Guard/Enterprise plans when workspaces are linked to an Atlassian organization.

| Source | Audience / Role | Purpose | Limitations to Understand |
| --- | --- | --- | --- |
| **Workspace general audit log** | Authorized workspace admin. | Workspace/repo admin actions, permission changes, keys/webhooks when logged. | Excludes **all** Git commits, API reads, PR actions; retention/event types limited. |
| **Organization audit / Atlassian Guard** | Organization/site admin per subscription/role. | Tracks app/managed-user events, account token/app actions when supported. | Depends on Guard/Enterprise, workspace link, retention period, claimed users. |
| **Git and PR history** | Repo UI/Git REST. | Commit SHA/author/pusher details as supported, PR approvals/merges, branch refs. | Does not prove which tokens remain in secret managers. |
| **Pipelines runs/logs** | Repo CI UI. | Who/what ran, source SHA, stages/deployments, tool results. | Logs may hide human identity behind service tokens; avoid secret leaks. |
| **Webhook delivery/receiver logs** | Bitbucket hook config & receiver. | Events, delivery statuses, HMAC failures, retries. | Bitbucket cannot observe downstream receiver processing/retention. |
| **External app/cloud audit** | Vendor/IAM/secret manager. | Token usage, app API calls, cloud deployments/secrets. | Outside Bitbucket; requires separate contracts and investigation permissions. |

Atlassian notes **workspace audit typically retains activity for roughly 30 days by default**, while Guard organization audit offers different retention (e.g., up to one year per policy/plan). **Never assume both audit systems share identical retention or event catalogs.** Verify live UI and plan entitlements on the audit date, and export evidence if longer retention is required.

### 11.2. Events to Watch

Depending on rollout, Bitbucket audit events documented by Atlassian can include:

- **Workspace/project/repository membership, permissions, and group changes**.
- **Repository/project access key added/removed**.
- **Personal SSH key added/removed** and account security changes.
- **Webhook added/removed**; URL/event edits may require cross-checking change tickets if audit coverage is partial.
- **Branch restrictions, merge settings, default reviewers**.
- **User access granted/revoked to application**, app-related events where logged.
- **Repository transferred/deleted**; transfers can affect access tokens and related secrets.

**Never assume 100% of documented events exist in every workspace.** Atlassian notes incremental rollouts and confirms logs **exclude detailed Git history**. If an event is absent, check permissions, plan, retention, and alternate evidence before concluding “no change occurred”.

### 11.3. Interpreting Access Token “Last Accessed”

Bitbucket REST authentication docs note the Access tokens UI can show **name, created date, last accessed date, and scopes**. That signal helps, yet ask:

1. Does the auditor have permission to view the target access token resource?
2. Which timezone does the UI timestamp use?
3. Could infrequent jobs (quarterly releases, disaster recovery) look falsely “unused”?
4. Do apps hold separate caches or sessions?
5. Does “Last used” cover **Git SSH, REST, app flows, and all token categories**? Never assume so automatically.

If missing or inconclusive, mark **UNKNOWN — requires owner/receiver evidence**. Never delete a production token solely because a UI field is blank.

### 11.4. Sample Investigation of an Anomalous Action

~~~text
Observed event: PR comment posted by "release-sync-access-token"
Repository: training-team/checkout-api
PR ID / source SHA: 57 / <full SHA>
Timestamp: 2026-12-15T09:30:00Z (example)
Resource token record: T-02
Token scope: pull request comment/write per exact token category
Expected use: only release note update after approved merge
Actual use: comment posted during unapproved PR
Corroboration: PR activity, bot service log, token last accessed
Owner: platform-ci
Decision: investigate / restrict / revoke after containment
Evidence: change ticket + authorized audit links, no token value
~~~

A Bitbucket actor named after an access token represents a **resource token**, not a logged-in employee. Identifying which human or job triggered it requires **CI/job/secret-store/receiver correlation**; never claim Bitbucket audit alone always proves “Employee A pressed the button”.

Sources: [Atlassian — Bitbucket Cloud audit log events](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-audit-log-events/), [View audit log activities](https://support.atlassian.com/security-and-access-policies/docs/view-audit-log-activities/), [Bitbucket REST — Authentication](https://developer.atlassian.com/cloud/bitbucket/rest/).

## 12. Building a Review Cadence and Risk Scoring Model

### 12.1. Choosing Cadence by Impact

No single mandatory schedule applies to all companies. Example internal policy:

| Category | Suggested **Risk-Based** Cadence | Out-of-Cycle Triggers |
| --- | --- | --- |
| Workspace write tokens/SSH keys, prod apps | **Monthly**. | Owner leaves, suspected leak, vendor change, post-incident. |
| Repo/project writer tokens, PR bots, deployment hooks | **Quarterly** (or more often for sensitive data). | Expiring tokens, pipeline changes, repo moves. |
| Read-only keys/tokens on private repos | **Quarterly**. | Build host retired, repo gains sensitive data. |
| OAuth/Marketplace apps with customer data | **Quarterly** and at contract renewal. | Scope changes, vendor/subprocessor/region shifts, breach notices. |
| Webhooks/notification receivers | **Quarterly**. | URL changes, HMAC failures, domain expiry, ownership handoff. |
| Personal API/SSH keys | Per **offboarding, lifecycle, and security policy**. | Lost device, role change, credential compromise. |

These frequencies are **illustrative governance recommendations**, not fixed requirements imposed by Atlassian across all workspaces. Integrations that cannot be revoked quickly or hold broad rights warrant frequent reviews and clear owners.

### 12.2. Qualitative Risk Matrix

Two evaluation dimensions:

**Likelihood of abuse:** Long-lived credentials, missing owners, shared hosts, secrets appearing in logs, unapproved apps, or untrusted webhook URLs.

**Impact:** Reading private source, writing protected branches, altering CI variables, deleting repos, deploying production, leaking PII, or cross-workspace blast radius.

| Condition | Low Impact | Medium Impact | High Impact |
| --- | --- | --- | --- |
| **Low likelihood** | Low | Low/Medium | Medium |
| **Medium likelihood** | Low/Medium | Medium | High |
| **High likelihood** | Medium | High | Critical |

**This is a learning model**, not a formal CVSS/SOC2 scoring rubric. In production, mappings, owners, and thresholds must follow company policy and account for legal/data impact.

### 12.3. Decision Guidelines

| Decision | Conditions and Actions |
| --- | --- |
| **KEEP** | Has owner, valid purpose, minimal scopes, sound expiry/rotation, sufficient logging. |
| **NARROW** | Privileges exceed need; create replacement with smaller scopes/roles, migrate consumers, revoke old. |
| **ROTATE** | Token/key due for rotation or policy refresh; keep privileges but replace secret. |
| **REPLACE** | Wrong credential type, e.g., personal API token used as long-term bot; migrate to resource token/automation identity. |
| **REVOKE** | No longer needed, owner confirms retirement, or active incident demands immediate stop. |
| **INVESTIGATE/BLOCK** | Unclear owner/data flow/permissions; requires security review before continuing or altering. |

One asset may require **multiple actions**: e.g., NARROW OAuth scopes first, then ROTATE secrets and enforce expiry; or REPLACE a workspace key with a repository read-only key and REVOKE the old key.

### 12.4. Useful Governance Metrics

| Metric | Interpretation |
| --- | --- |
| % credentials with owner + purpose | Proportion of assets with accountable maintainers and justification. |
| % tokens with policy-compliant expiry | Tracks expiration coverage alongside business continuity plans. |
| Count of unnecessary workspace/project write tokens | Reflects potential blast radius. |
| Count of unreviewed workspace SSH keys | High-priority risk due to broad write capability. |
| Count of webhooks lacking verified HMAC validation | Unmitigated webhook receiver spoofing risk. |
| Count of OAuth apps lacking vendor/data owner review | Data exfiltration/integration policy exposure. |
| Median time to revoke after offboarding | Timeliness of access termination. |
| % rotations testing both new valid & old invalid | Measures real cutover verification, not just clicking Rotate. |
| Count of exceptions and upcoming expirations | Prevents “temporary” exceptions from becoming permanent. |

Never game metrics by deleting arbitrary tokens for prettier KPIs: good governance means **reducing excess privilege while keeping services running safely**, backed by change evidence.

## 13. Offboarding and Integration Ownership Transfer Workflows

### 13.1. When an Employee Leaves the Team

An employee may own **personal SSH keys, Atlassian API tokens**, OAuth consent, local Git credentials, cloud keys, and third-party sessions. Disabling Bitbucket account access is necessary yet **does not replace credential and integration dependency audits**, particularly if bots rely on their personal tokens.

Suggested runbook:

1. **Receive offboarding notice** per HR/IT workflow, confirming access cutoff time.
2. **List account resources** via authorized owners/admins: personal SSH keys, API tokens, OAuth grants, repo/project/workspace admin rights.
3. **Locate CI/bots using personal tokens** via secret manager references, job configs, and log metadata without extracting raw values.
4. **Provision replacements** using dedicated service identities or resource-scoped access tokens within required boundaries.
5. **Migrate consumers with tests**, confirming clones/PR notifications/deploys follow policy.
6. **Revoke** legacy tokens/keys/consent and deactivate account access at the approved cutoff.
7. **Verify old credentials fail** via approved tests/logs, then audit access histories.
8. **Update owners**, inventory, vendor contacts, docs, and change tickets.

If account compromise is suspected, **isolate immediately** rather than waiting for a tidy handover. When lacking rights to inspect another user's personal tokens, escalate to IT/identity admins; never ask employees to send you their secret tokens.

### 13.2. When Transferring a Repository / Project / Workspace

Repository transfers/renames can affect:

- Resource access tokens getting revoked or invalidated by transfer actions, as REST docs note for repo tokens moved across workspaces.
- SSH access key scopes, workspace SSH keys, group/repo permissions.
- Webhook URLs, receiver allowlists, and repository identity trust inside payloads.
- OAuth app scopes, linked workspaces/orgs, and callbacks.
- Pipelines variables, cloud OIDC issuer/audience/subject claims, secret manager references.
- PR statuses, branch restrictions, build/release jobs, and artifact storage.

**Never equate “Git remote URL updated” with “all integrations still work”.** Before cross-workspace moves, build a **dependency map**, prepare new credentials, and check cloud trust policies. Never reuse an old workspace token for a transferred repo outside its authorized boundary.

### 13.3. When Terminating a Vendor Contract

1. List all **OAuth installations, webhook endpoints, API/access tokens, and data sent** to the vendor.
2. Set a sync-cutoff date and export/back up eligible data per contract.
3. Uninstall/disable apps/grants per connector type, revoke tokens, delete webhooks, or rotate URLs.
4. Verify **vendor data retention/deletion commitments** and request confirmation where required.
5. Re-test remaining internal workflows to catch hidden dependencies.
6. Document final state and ownership of data retained under legal hold/compliance.

**Uninstalling an app does not erase copies of data** already processed outside Bitbucket. Vendor and subprocessor retention/erasure terms must be verified separately.

## 14. Responding to Compromised Tokens, Keys, or Webhook Secrets

### 14.1. Warning Signs

- CI logs exposing plaintext `Authorization: Bearer ...`, Basic credentials, or transformed secret variants.
- Commits containing `.env`, SSH private keys, access tokens, or webhook secrets.
- An access token actor unexpectedly pushing, commenting, or merging outside valid job windows.
- Workspace SSH keys appearing on hosts unmanaged by IT.
- Webhooks sending payloads to unfamiliar URLs/domains or compromised receivers.
- OAuth apps requesting expanded scopes, accessing unrelated data, or reporting vendor breaches.
- Unowned, non-expiring tokens with unknown consumers holding repo/write rights.

**Never paste real tokens into tickets/Slack asking “is this a valid token?”.** Use secret scanning/security channels and minimal metadata; preserve forensic evidence separately.

### 14.2. Eight-Step Incident Workflow

1. **Activate incident response:** Assign severity, owner, and restricted channel; log discovery source, timestamp, credential type, scope.
2. **Contain:** Halt compromised pipelines/apps/webhook receivers, restrict bots/hosts/networks as needed, stop running scripts with the secret.
3. **Revoke at source:** Revoke tokens, SSH public key registrations, OAuth grants, or rotate webhook secrets per asset type. For critical incidents, **do not rely solely on access-token rotation with a grace period** if the old token stays active.
4. **Rotate and recover:** Issue scoped replacements, update secret stores/consumers, verify authorized functionality.
5. **Assess blast radius:** Audit API/Git pushes/PRs/comments/variables/deploys, IPs/actors, source SHAs, external logs, artifacts, backups, and vendor deliveries.
6. **Clean up copies:** Purge secrets from logs/artifacts and Git history per policy; notify downstream owners/providers; remember UI deletion doesn't invalidate leaked tokens.
7. **Remediate root cause:** Enforce least privilege, expiry/rotation, branch restrictions, webhook HMACs, app data policies, CI/runner isolation.
8. **Post-mortem:** Timeline, affected privileges, evidence, required customer/regulatory notices, follow-up owners, deadlines.

**Never confuse cleanup with containment:** Removing a commit containing a token does not invalidate the token. If the old token works, prioritize **revocation/denial** at the provider. Similarly, changing a webhook URL does not revoke separate access tokens held by the old receiver.

### 14.3. Choosing Actions by Incident Type

| Credential / Asset | Primary Containment / Revocation | Additional Checks |
| --- | --- | --- |
| **Atlassian API token** | Revoke in account token management; issue new scoped token. | Apps/scripts/user rights, logs, workspace restrictions, account access. |
| **Repo/project/workspace access token** | Revoke or rotate based on urgency; to shrink scopes, create replacement token. | Consumers, 30-minute rotation overlap, repo transfers. |
| **SSH personal/access key** | Remove public key registration everywhere granted; generate new key pair. | Hosts holding private key, workspace-level write rights, Git push events. |
| **Webhook signing secret** | Rotate secret in sync on sender/receiver or disable hook immediately. | HMAC errors, replay/duplicates, receiver credentials, leaked payloads. |
| **OAuth consumer/app** | Revoke grants/uninstall/disconnect per type; rotate client secret if applicable. | Refresh tokens/sessions, vendor data stores, app-created webhooks. |
| **Pipelines/cloud credential** | Revoke external secrets/roles/sessions at provider; stop jobs/runners. | Artifacts/caches/logs, cloud audits, deployment permissions. |

### 14.4. Avoiding “Secondary Outages” During Remediation

Revoking blindly without inventory can break production releases, while **delaying revocation of leaked credentials** compounds damage. The incident commander/security owner must balance **containment priority** against **replacement readiness**. Critical services should maintain **approved, audited, TTL-bound break-glass procedures**, never permanent workspace admin tokens pasted into shared docs.

## 15. Case Study: A Workspace with 4 Forgotten Access Paths

### 15.1. Fictional Scenario

Team `training-team` maintains repository `checkout-api`:

~~~text
T-OLD: Personal Atlassian API token belonging to a developer who transferred departments.
K-BUILD: Workspace SSH access key sitting on an old VM runner.
W-AI: PR update webhook pointing to https://review-vendor.example.invalid/hook.
A-APP: OAuth app "PR Helper Legacy" with read + comment permissions across multiple repos.
Repo holds private source, PR discussions, and CI metadata.
The new owner doesn't know whether all 4 are still active.
~~~

**There is insufficient evidence to conclude** T-OLD was abused, W-AI leaked data, or A-APP is malicious. These are **risk indicators to investigate**, not proven incidents.

### 15.2. Asset-by-Asset Analysis

| Asset | Verification Questions | Conditional Decision |
| --- | --- | --- |
| **T-OLD** | Which scopes? Which apps/CI still use it? Does account retain access? Expiry/last accessed? | Migrate to resource-scoped service credential; revoke personal token per offboarding. |
| **K-BUILD** | Does workspace key have write? Does old VM still hold private key? Which repos affected? | Prefer replacing workspace key with repository read-only key for clone-only jobs; investigate before re-enabling network/host. |
| **W-AI** | Is HMAC enabled? Receiver owner/vendor approved? Does payload expose PII/secrets? | Review data owner/contract and deliveries; disable or replace receiver/secret if unapproved. |
| **A-APP** | Consent/scopes, callback, vendor retention, write rights? | Narrow/remove grants, migrate to current app, or uninstall with business owner sign-off. |

### 15.3. Two Mistakes to Avoid

**Mistake 1:** “Everything named access key is read-only.” Here, a **workspace SSH key can write**, carrying higher risk than a read-only repo deploy key.

**Mistake 2:** “Just click rotate on the token and we're done.” The old token may remain valid during the **grace window**, the VM still holds the SSH private key, the webhook still ships PR metadata, and the OAuth app retains grants. Fixing one credential leaves three exposure paths wide open.

### 15.4. Team Coordination Workflow

1. Security lead opens the incident/risk register and confirms owners for all assets.
2. Repo owner audits branch restrictions/merge checks, PR history, and CI consumers.
3. Platform lead inventories access tokens, SSH keys, and runner hosts; plans verified replacements.
4. Data owner/vendor manager reviews webhook/app data flows and retention.
5. IT/identity admin reviews user offboarding, API tokens/consents, and external access.
6. Team executes changes via change approval without pasting secrets in tickets.
7. Auditor verifies **proper credential revocation**, not just “Rotate was clicked”.
8. Report residual risks, exceptions, owners, and next review date.

### 15.5. Expected Output Summary

~~~text
Asset count: 4
Owners verified: 4/4
Scopes and affected repos mapped: 4/4
Secret values copied into inventory: 0
Webhooks with HMAC verified: ... / ...
Public SSH fingerprints recorded: ... / ...
Unauthorized workspace-write credentials remaining: ...
Old-token invalidation evidence: ...
Replaced integrations smoke tests: ...
PR latest-SHA and build checks: ...
Residual risk / exception approvals: ...
~~~

`4/4` represents the **inventory target in this fictional case**, not measured live results. Where data is missing, record `UNKNOWN`/`NOT RUN` instead of guessing `PASS`.

## 16. Hands-on Exercise: Inventorying and Assessing a Lab Repository

### 16.1. Objectives and Safety Rules

Suppose the team has read-only configuration access to:

~~~text
Workspace: training-team
Project: checkout-platform
Repository: checkout-api-governance-lab
Owner: platform-learning
Purpose: learn credential, webhook, and app inventorying
Data: fictional code and payloads, zero real PII or secrets
Expected changes: NONE — review only
~~~

**Admin permissions are not required** to complete this exercise. If token/key/hook menus are inaccessible, populate only visible metadata and mark `NOT RUN — insufficient permissions`. **Never create** access tokens, SSH keys, OAuth consumers, or webhooks on live repositories just to fill tables, and never ask others to send you tokens or private keys.

**Strictly prohibited in the lab:** Revoking active production credentials, disabling customer webhooks, changing live event URLs, sending private source to external endpoints, printing `Authorization` headers, or pushing test commits to protected branches.

### 16.2. Part A — Mapping the Access Surface

1. Identify workspace, project, repository, accountable owner, and code/data sensitivity.
2. List **inbound paths**: user API tokens (via owner only), resource access tokens, SSH keys, OAuth apps.
3. List **outbound paths**: webhooks, Marketplace/AI apps, CI notifications, external registries, cloud deploys.
4. Distinguish what is visible in repo/project/workspace UI vs. personal/org/vendor settings.
5. Sketch a diagram similar to Section 2 using **asset IDs only**, zero secrets.

**Mandatory check:** How do a repository access key and workspace SSH key differ in privileges? What distinct roles do a webhook secret and a resource access token serve?

### 16.3. Part B — Token Inventory by Tier

In authorized UI menus:

| Asset ID | Type | Scope | Rights | Owner | Expiry | Last Used Evidence | Action |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `T-LAB-1` | Repo access token | Lab repo | Read | platform-learning | assumed 30 days | UI metadata/unknown | KEEP/ROTATE |
| `T-LAB-2` | Workspace token | Workspace | Write | unknown | unknown | unknown | INVESTIGATE |
| `T-LAB-3` | Atlassian API token | User | Read API | developer-owner | per account | owner review | REPLACE if bot |

These rows are **illustrative targets**, containing zero real tokens. For each token:

1. Check source owner and scopes per token type.
2. Compare rights against use case: clone, comment, push, deploy, API read.
3. Record **expiry/last accessed if visible**; otherwise mark UNKNOWN.
4. For repository/project/workspace access tokens, locate UI **Rotate/Revoke** controls **without clicking**.
5. Explain why rotation leaves old credentials valid up to 30 minutes and why incidents require different handling.
6. For app passwords, note **disabled as of 09/06/2026**; never instruct creating app passwords.

**Comprehension check:** A team app only reads `checkout-api`, yet uses a workspace token with Write across all repos. Recommend a **read-only repository access token** and migration path rather than saying “we already had a workspace token so we kept using it”.

### 16.4. Part C — SSH Key Inventory Using Public Metadata

1. Open **Repository settings → Access keys** (if authorized).
2. Record each key's label/public-key fingerprint and assumed owner/host.
3. Check project/workspace/personal keys via their respective owners; never read private keys.
4. Build a **Read-only? / Write possible?** table:

| Key Type | Expected | Reason |
| --- | --- | --- |
| Repository SSH access key | **Read-only.** | Only clones/pulls the attached repo. |
| Project SSH access key | **Read-only.** | Only clones/pulls repos in the project. |
| Workspace SSH key | **Read/Write.** | Can push to workspace repos per permissions/Cloud docs. |
| Personal SSH key | Per user permissions. | Authenticates a human user; rights depend on repo/policy. |

5. If an authorized **public key** is available for fingerprint verification, verify via `ssh-keygen -lf PATH_TO_PUBLIC_KEY.pub` on a managed host. Never run commands reading private keys.
6. Propose a remediation for a pull-only CI VM: switch from a workspace write key to a read-only repository/project key.

### 16.5. Part D — Safe Webhook and HMAC Review

Create a fictional record:

~~~text
Webhook ID: W-LAB-1
Source event: pullrequest:updated
Destination: https://hooks.example.invalid/bitbucket/pr
Data category: synthetic PR metadata
Receiver owner: quality-gate-team
HMAC secret: configured? YES/NO/UNKNOWN (never record value)
Receiver validates X-Hub-Signature: PASS/FAIL/NOT RUN
Idempotency: repo + PR ID + source SHA + action type
Expected downstream API action: read or approved PR comment only
Decision: KEEP / NARROW EVENTS / REPLACE / DISABLE (approval required)
~~~

1. Inspect URL/owner/event types in UI if authorized; never copy secrets.
2. Assess payload contents and whether data reaches vendors/AI/notification channels.
3. **On paper**, explain why the receiver must verify `X-Hub-Signature` against the raw body before processing.
4. If an authorized sandbox receiver exists, use a **fictional secret** and fictional raw body to test **valid / invalid signatures**; never send production webhooks.
5. Discuss **duplicate events** and changing source SHAs to prevent duplicate comments.

An `HTTP 200` webhook response **is insufficient proof** that HMAC verification or data policies are implemented. Passing requires inspecting **lab** receiver code/test logs.

### 16.6. Part E — Auditing OAuth/Marketplace Apps and Outbound Data

Given fictional app `PR Summary Helper`:

~~~text
Purpose: summarize pull request changes.
Desired scope: read a single lab repo / selected diff.
Actual scope: OAuth app can see multiple repositories.
Destination: approved provider? UNKNOWN.
Data retention: UNKNOWN.
Write actions: post comments? YES.
Owner: product-quality team.
~~~

Learners perform:

1. Propose **least privilege** and repo/data scoping instead of workspace-wide access.
2. Distinguish **OAuth consumer registration**, **user grant**, **installed app**, and **vendor data storage**.
3. Identify areas requiring data-owner/security review: private source/PII, AI training/retention, callback URIs, external MCP endpoints.
4. If **analysis-only** is required, propose a **read-only gateway/tool allowlist** blocking actual comments/merges rather than trusting scope names alone.
5. Draft an **uninstall/revoke + data deletion plan** without executing on live apps.

### 16.7. Part F — Risk Classification, Change Planning, and Evidence

Evaluate each asset:

| Asset | Likelihood | Impact | Risk | Decision | Approver |
| --- | --- | --- | --- | --- | --- |
| `T-LAB-1` | Low | Low | Low | KEEP, review expiry | Repo owner |
| `T-LAB-2` | Medium | High | High | NARROW/REPLACE, then REVOKE | Workspace/security owner |
| `K-VM-1` | High if old host unmanaged | High | Critical candidate | Incident/investigate, replace | Security/platform lead |
| `W-LAB-1` | Unknown | Medium | INVESTIGATE | Verify HMAC and vendor | Data owner |
| `A-LAB-1` | Medium | High | High | Narrow app data/scopes | App/security owner |

Do not assign “High” risk to real systems without evidence; this table is a **simulated exercise**. For `UNKNOWN`, assign an owner and deadline to verify rather than defaulting to Low.

### 16.8. Part G — Simulating Rotation and Offboarding

**On paper or in an authorized lab**:

1. Draw the dependency graph: token → secret store → build server/Pipelines → Bitbucket API → external notifications.
2. Pick a **token with right scopes nearing expiry**: outline Rotate, consumer update, new-secret verification, and waiting for old-token invalidation.
3. Pick a **token with overly broad scopes**: outline creating a scoped replacement and revoking the old one; Rotate **does not shrink scopes**.
4. Pick a **suspected compromised SSH private key**: outline removing the public key across all scopes, generating a new key pair, testing clone, and auditing.
5. Pick a **departing user**: cross-check API tokens, personal SSH keys, OAuth consent, and dependent bot jobs.
6. Define how releases continue safely if a credential must be revoked urgently.

Never run negative tests by revoking real credentials or asking users for tokens to “verify”. Document **expected outcomes** marked `EXPECTED ONLY`.

### 16.9. Lab Report Template

~~~text
Workspace / project / repository: ...
Assessment date/time and reviewer: ...
Business/data owners: ...
Sensitive data classification: public / internal / restricted
Number of inventory records by type: ...
Atlassian API tokens reviewed with owner: ... / NOT RUN
Legacy app password references found: ... / UNKNOWN
Repo/project/workspace access tokens: ...
Access token scopes/expiry/last-accessed: ... / UNKNOWN
Repo/project/personal/workspace SSH keys: ...
Workspace write-capable SSH keys reviewed: ... / NOT RUN
Webhook URLs/events/HMAC receiver validation: ...
OAuth consumers/authorized apps/Marketplace data review: ...
Pipelines/runner/cloud secret dependencies mapped: ...
Audit sources checked and retention limits: ...
Critical/High/Medium/Low findings: ...
Decisions KEEP/NARROW/ROTATE/REPLACE/REVOKE/INVESTIGATE: ...
Change approval tickets and responsible owners: ...
New credential positive test: PASS / FAIL / EXPECTED ONLY / NOT RUN
Old credential invalid test: PASS / FAIL / EXPECTED ONLY / NOT RUN
Data sent outside approved scope: YES / NO / UNKNOWN
Secrets recorded in report: 0
Outstanding exceptions/expiry and next review date: ...
Final outcome: inventory complete / remediation pending / blocked
~~~

### 16.10. Completion Criteria

| Criterion | Achieved When |
| --- | --- |
| **Correct classification** | Does not confuse user API tokens, resource access tokens, SSH access keys, OAuth, and webhook secrets. |
| **Accurate blast radius** | Recognizes workspace SSH keys have write capability while repo/project keys are read-only. |
| **Accurate lifecycle** | Knows Rotate differs from Revoke and understands the 30-minute overlap window. |
| **Effective rights** | Reconciles scopes, repo/project/workspace boundaries, actors, and CI/branch constraints. |
| **Data governance** | Audits webhook/AI/Marketplace destinations and vendor retention. |
| **Audit** | Cites log sources and acknowledges event/retention limits. |
| **Zero secret exposure** | Inventory contains only names, scopes, fingerprints/metadata, and owners. |
| **Change control** | Includes decisions, approvals, rollbacks, owners, and verification tests. |
| **Honesty** | Marks `UNKNOWN`/`NOT RUN`/`EXPECTED ONLY` wherever unexecuted. |

## 17. Troubleshooting and Common Misconceptions

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| CI Basic auth fails after 09/06/2026 | Using **retired legacy app password**. | Migrate to scoped Atlassian API token or suitable resource access token. |
| REST API with API token returns 401 | Using Bitbucket username instead of **Atlassian email**, missing scope, or expired token. | Verify auth scheme, expiry, and endpoint scopes; never print token. |
| Token exists in UI yet bot gets 403 | Mismatched scope, resource boundary, or repo permissions. | Check token category and exact API method; avoid granting Admin casually. |
| Repository access token cannot read other repos | Token is strictly scoped to one repository. | Provision appropriate access or separate controlled service identities. |
| Project/Workspace access tokens missing | Requires **Premium**, admin role, or feature availability. | Check entitlement and administrative scope. |
| Rotated token yet old token still calls API | Rotate includes a **grace period** up to ~30 minutes. | Check timestamp, explicitly revoke/deny during compromises, retest after cutoff. |
| Trying to shrink scopes via Rotate | Rotate keeps existing scopes, refreshing only secret/expiry. | Create replacement token with narrower scopes, migrate consumers, revoke old. |
| Token revoked yet its PR comments remain | Revocation blocks future calls, never deletes past content. | Audit and clean up PRs via policy if invalid; never assume revocation wipes history. |
| Repo access key clones but cannot push | Repository SSH access keys are **read-only**. | Works as designed; use writer identity only if workflow genuinely needs and approves it. |
| Workspace SSH key can still push | Workspace-level keys carry write capability. | Do not treat as read-only deploy key; review/restrict/replace key. |
| SSH key missing from repository Users list | Access keys are not human users with permissions. | Maintain a separate SSH/access key inventory. |
| Private key leaked; removed from only one repo | Public key may be registered across **multiple repos/projects/workspaces**. | Locate all registrations, revoke everywhere, rotate on host. |
| Webhook returns 200 yet forged events process | Receiver skips HMAC verification or uses weak allowlists. | Implement raw-body HMAC, event/repo validation, idempotency. |
| Webhook HMAC always fails | Sender/receiver secret mismatch or body parsing/serialization alters bytes. | Check raw body and header format; never disable verification. |
| Webhook causes duplicate PR bot comments | Multiple deliveries/retries/duplicate subscriptions. | Deduplicate by repo+PR+SHA+action and bound retries. |
| Webhook URL points to unknown domain | Vendor closed, domain changed hands, or unreviewed data flow. | Pause/investigate by severity, verify ownership and transmitted data. |
| OAuth app with Read scope still affects PR | Token category/endpoint has side effects or app uses separate credentials. | Check method/tool lists, enforce server-side read-only checks, run negative tests. |
| Marketplace app uninstalled yet webhooks/tokens persist | Integration created **multiple independent credentials/receivers**. | Inventory and revoke each asset type; check vendor data. |
| No audit event despite confirmed change | Audit retention/plan/event rollout/permissions gap. | Check General vs. Guard, Git/CI/receiver logs, and change tickets. |
| Last accessed looks stale yet periodic job needs token | Infrequent runs or timestamp doesn't track all paths. | Confirm with owner/schedule before revoking. |
| Repo transferred workspaces and CI clones break | Repo token scopes/SSH keys/webhooks/OIDC trust/remote URL affected. | Audit all dependencies post-transfer, not only Git remote URLs. |
| Token masked in logs yet suspicious job reads data | Masking hides output without stopping process from using secret. | Inspect scopes, scripts, egress, runners, and live audits. |
| AI app demands Workspace Admin just to summarize PRs | Overly broad permissions or provider lacks granular scopes. | Evaluate read-only gateway/connector alternatives; reject if violating policy. |
| Token revoked yet copy remains on VM | API revocation does not delete host files/backups. | Enforce secret hygiene, purge copies cleanly, audit compromised hosts. |

### 17.1. Diagnostic Sequence When an Integration Breaks

1. **Identity:** Is the bot using a user API token, resource access token, SSH key, OAuth, or webhook?
2. **Lifecycle:** Did the credential expire or get revoked/rotated, or was the owning user offboarded?
3. **Scope:** Which repo/project/workspace/branch and which endpoint/API action?
4. **Transport:** HTTPS Basic/Bearer/OAuth, SSH remote, TLS/certificates, or webhook HMAC?
5. **Source data:** Did repo transfer, PR source SHA, event type, or receiver URL change?
6. **Logs:** Which Bitbucket audit, Git/PR, Pipelines, vendor/cloud, or receiver logs prove the hypothesis?
7. **Change:** Fix via smaller credential, corrected config, or app/vendor update?
8. **Security:** Never “fix” by disabling SSL verification, HMAC checks, branch restrictions, or granting permanent admin.

### 17.2. Distinguishing 401 / 403 / 404

- **401 Unauthorized:** Credential rejected, wrong auth scheme, expired, or invalid token.
- **403 Forbidden:** Actor authenticated yet lacks permissions/scopes/policy clearance, or resource/path blocked.
- **404 Not Found:** Path/resource does not exist, wrong workspace slug/repo ID, or system **conceals existence** due to missing read permissions.

These are **general diagnostic patterns**, not absolute rules for every endpoint. Inspect actual error codes/response metadata rather than hastily minting broad-privilege tokens upon seeing 404.

## 18. Operational Checklist for Bitbucket Cloud Governance

- [ ] Inventory covers **user API tokens, resource access tokens, personal/SSH access keys, webhooks, OAuth/apps, and Pipelines secrets**.
- [ ] Each asset lists **owner, purpose, repo/project/workspace, effective scopes, expiry, evidence, and review date**.
- [ ] No raw **values** of tokens, private keys, webhook secrets, or OAuth client secrets appear in tables or screenshots.
- [ ] Zero workflows still rely on **Bitbucket app passwords retired on 09/06/2026**.
- [ ] For API tokens, user owners, workspace restrictions, and offboarding plans are documented.
- [ ] For access tokens, the narrowest tier is chosen with enforced expiry and scheduled rotation.
- [ ] Operators understand **old-token overlap windows** on Rotate and test old-token invalidation where appropriate.
- [ ] Never confuse **read-only repository/project SSH keys** with **write-capable workspace SSH keys**.
- [ ] Every SSH private key tracks host/owner, public fingerprint, registration points, and revocation plan.
- [ ] Webhooks enforce **valid HTTPS URLs, minimal events, verified receiver HMAC validation**, and idempotency.
- [ ] Webhook payloads/data transfers are approved by data owners; no unauthorized private code/PII egress.
- [ ] OAuth consumers/callbacks, user grants, and Marketplace/AI connectors audited independently.
- [ ] Third-party apps have vendor/security owners, API-verified scopes, retention/region/contract reviews, and exit plans.
- [ ] Pipelines variables, deployments, runner/CI logs, Docker layers, and cloud roles reconciled.
- [ ] Never use workspace write/admin tokens for single-repo read tasks or notifications.
- [ ] Protected branches, merge checks, and deployment permissions preserved; no bot self-approvals.
- [ ] **General audit/Guard** aligned with features/plans, accounting for retention and coverage limits.
- [ ] All rotate/revoke/narrow/disable actions have change approvals, rollbacks, and positive/negative checks.
- [ ] Offboarding covers personal tokens/SSH keys, OAuth grants, bot consumers, and service identity migration.
- [ ] Credential compromises follow an **incident runbook** with immediate revocation and off-platform impact assessment.
- [ ] Exceptions carry clear owners and expirations, never “in use so exempt”.
- [ ] Workflow tested on a **lab repo** without real secrets, marking `NOT RUN` wherever permissions were absent.

## 19. Key Takeaways

- Bitbucket Cloud governance does not stop at **user/group permissions**; tokens, SSH keys, webhooks, OAuth apps, CI, and vendors all establish **distinct access paths or data flows**.
- **Atlassian API tokens** bind to users; **repository/project/workspace access tokens** bind to resources with corresponding scopes. Legacy Bitbucket app passwords were disabled starting **09/06/2026**.
- **Repository/project SSH access keys are read-only**, whereas **workspace SSH keys can read/write across multiple repos**. This is a critical distinction in risk assessments.
- **Webhooks are outbound data channels**; signing secrets/HMAC verify delivery origin but do not replace TLS, payload minimization, event allowlists, idempotency, or vendor data policies.
- **OAuth consumers, Marketplace, MCP, and AI apps** must be assessed for scopes, actual tool side effects, consent, callbacks, vendor handling, retention, data residency, and removal paths.
- **Access token Rotate** refreshes secret values/expiry without narrowing scopes; old tokens may remain valid for up to **30 minutes** during transition. During leaks, evaluate immediate revocation/denial based on severity.
- **Audit logs do not capture every event**. Correlate Workspace General, org Guard, Git/PR, Pipelines, webhook receivers, and vendor/cloud audits while respecting retention/rollout limits.
- **Never store secrets in inventories**: capture only metadata, fingerprints, permissions, owners, expirations, evidence sources, decisions, and change tickets.
- **Least privilege + rotation + offboarding + incident response** must be verified by live state, not merely screenshots of created tokens or clicked Revoke buttons.
- A safe lab means **inventorying, comparing permissions, assessing data flows, and proposing owner-assigned changes**, never altering production without authorization.

## Official References

- [Atlassian — API tokens](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens)
- [Atlassian — API token permissions](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/)
- [Atlassian — App password retirement and revocation](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/)
- [Atlassian — Access tokens](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/)
- [Atlassian — Repository access tokens](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-tokens/)
- [Atlassian — Project access tokens](https://support.atlassian.com/bitbucket-cloud/docs/project-access-tokens/)
- [Atlassian — Workspace access tokens](https://support.atlassian.com/bitbucket-cloud/docs/workspace-access-tokens/)
- [Atlassian — Create a repository access token](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-access-token/)
- [Atlassian — Rotate a repository access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-repository/)
- [Atlassian — Rotate a project access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-project/)
- [Atlassian — Rotate a workspace access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-workspace/)
- [Atlassian — Require access token expiry](https://support.atlassian.com/bitbucket-cloud/docs/require-access-token-expiry/)
- [Atlassian — Repository access token permissions](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-token-permissions/)
- [Atlassian — Set up repository SSH access keys](https://support.atlassian.com/bitbucket-cloud/docs/set-up-repository-access-keys-on-linux/)
- [Atlassian — Set up project SSH access keys](https://support.atlassian.com/bitbucket-cloud/docs/set-up-project-access-keys-on-linux/)
- [Atlassian — Difference between repository, project, and workspace access keys](https://support.atlassian.com/bitbucket-cloud/kb/difference-between-repository-project-and-workspace-access-keys/)
- [Atlassian — Personal SSH keys](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-linux/)
- [Atlassian — Manage webhooks and validate X-Hub-Signature](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks)
- [Atlassian — Use OAuth on Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-oauth-on-bitbucket-cloud)
- [Atlassian — Manage Marketplace and third-party apps](https://support.atlassian.com/security-and-access-policies/docs/manage-your-users-third-party-apps)
- [Atlassian — Bitbucket Cloud audit log events](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-audit-log-events/)
- [Atlassian — View organization audit log activities](https://support.atlassian.com/security-and-access-policies/docs/view-audit-log-activities/)
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Atlassian — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/)
- [Atlassian — OIDC for Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/)
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Atlassian Developer — Bitbucket Cloud REST API authentication and resources](https://developer.atlassian.com/cloud/bitbucket/rest/)
- [Atlassian Developer — Bitbucket API scopes](https://developer.atlassian.com/cloud/bitbucket/bitbucket-cloud-rest-api-scopes/)
