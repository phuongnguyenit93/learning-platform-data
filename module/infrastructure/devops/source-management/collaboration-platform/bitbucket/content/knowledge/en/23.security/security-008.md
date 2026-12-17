# Controlling Third-Party Applications and Data Access Boundaries

A Bitbucket repository can be guarded by Read/Write/Admin permissions, branch restrictions, pull request (PR) reviews, and merge checks. Yet when a team installs a **Marketplace app**, grants OAuth access to a project management tool, adds a webhook to an external system, or puts a Bitbucket token into CI, it opens **additional data-access paths** outside standard Git interactions. An app that "only sends PR notifications" might request source-read permissions; a bot that "only summarizes errors" might ingest full diffs and logs; a scanner pipeline might ship dependency manifests to a vendor. The risk is not merely "whether an app is installed," but **who granted access, what data the app can read, where that data goes, how long it is retained, what write actions it can perform, and whether access can be cleanly revoked**.

This lesson belongs to the **Security** chapter of the **COLLABORATION_BITBUCKET** module, covering development collaboration on Bitbucket via workspaces, Git repositories, permissions, branches, PRs, code reviews, merge checks, Pipelines, webhooks, runners, and change/release controls. This lesson focuses on **Bitbucket Cloud**—do not blindly apply Jira/Confluence or Bitbucket Data Center mechanisms to Bitbucket Cloud. Workspaces, repositories, identities, code snippets, and internal domains are **fictional** and never touch real systems.

**Core message:** Controlling third-party apps is a **continuous** lifecycle: inventory → data classification → identity/scope restriction → approval → monitoring → revocation/remediation. There is no single "Block all third-party access" button guaranteed to cover every OAuth grant, token, webhook, Marketplace app, and pipeline across all Atlassian products.

## 1. Learning Objectives

After completing this lesson, learners will be able to:

1. Identify **all authorization entry points** for third-party apps on Bitbucket Cloud and outbound data flows leaving the workspace.
2. Describe boundaries between **identity**, **scope**, **repository/project/workspace permissions**, **API operations**, and **vendor data retention**.
3. Classify source code, PRs, CI logs, credentials, and metadata by sensitivity, specifying where processing is permitted.
4. Distinguish legacy **Connect/OAuth scopes** from granular **Bitbucket scopes** and spot implicit privilege expansion.
5. Inventory Marketplace installations, **App authorizations**, OAuth consumers, API/access tokens, webhooks, and Pipelines integrations.
6. Identify which Atlassian controls are documented as applying directly to Bitbucket versus organization-wide policy limits.
7. Establish internal policies for **purpose-driven allowlists**, ownership, minimal scopes, expiration, data residency, and exception workflows.
8. Secure webhook receivers using HTTPS, event allowlists, **HMAC signatures**, replay/idempotency controls, and payload limits.
9. Maintain secret/Pipeline/runner boundaries so Production tokens are never exposed to unreviewed PR code.
10. Run a safe pilot, monitor for privilege drift, revoke grants, and handle data-exposure incidents.

## 2. Map Trust Boundaries Before Picking Any Tool

Picture third-party apps sitting outside Bitbucket's data boundary and crossing only through organization-approved gates.

```mermaid
flowchart LR
    A["Bitbucket Cloud<br/>private source, PR, CI metadata"]
    B["OAuth / app scope gate"]
    C["Webhook subscription<br/>event payload"]
    D["Pipelines step + secrets + runner"]
    E["Vendor backend / SaaS / AI"]
    F["Vendor logs, cache, backups"]
    G["External API / subprocessor"]
    H["Writeback to Bitbucket<br/>comments, commit, PR, build status"]
    A -->|"REST API"| B --> E
    A -->|"Events"| C --> E
    A -->|"Build runtime"| D --> E
    E --> F
    E --> G
    E -->|"If write scopes granted"| H --> A
```

The diagram maps **potential pathways**, not a claim that every Marketplace app uses all of them. One app may store only minimal metadata; another may clone entire repositories or forward diffs to AI models. Always **verify actual data paths** via consent screens, docs, contracts, runtime tests, and logs rather than guessing from an app's marketing name.

### 2.1. Four Security Boundaries

| Boundary | Mandatory Questions | Priority Controls |
| --- | --- | --- |
| **Identity and permissions** | Who granted access, and under which identity does the app act? | Low-privilege principal, minimal token scopes, consent review, RBAC. |
| **Resources** | Can the app read one repo or every repo visible to that identity? | Repo/workspace restrictions, dedicated service identity, negative tests. |
| **Data and location** | Does the app receive source, diffs, logs, secrets, emails, or metadata? Which vendors/subprocessors receive it? | Data minimization, retention/deletion, approved egress, DPA. |
| **Write impact and lifecycle** | Can the app push, merge, alter webhooks/CI, or persist after an employee departs? | Branch/merge checks, deployment permissions, inventory, revocation, auditing. |

**Do not equate "Read scope" with "zero risk."** Exposing proprietary source code, security findings, and architecture diagrams can cause serious damage if transferred outside policy. Conversely, Write tokens can alter branches, CI, packages, or PRs even when a vendor claims "we never store your data."

## 3. Inventory Every Integration Entry Point

An inventory listing only **Installed Marketplace apps** misses major data-access paths.

| Integration Entry Point | Where Configured | Distinct Risks | Recommended Owner |
| --- | --- | --- | --- |
| **Workspace Marketplace app** | Workspace settings → Apps and features → Installed apps. | Installation permissions, vendor backend, resource scope. | Workspace admin + app owner. |
| **Personal App authorizations** | Personal Bitbucket Settings → App authorizations. | OAuth grant lives with the user and reads repos accessible to them. | Individual user + security inventory. |
| **OAuth consumers** | Workspace settings → Apps and features → OAuth consumers. | Consumer key/secret, redirect URL, static scopes, refresh tokens. | Workspace admin/integration owner. |
| **User Atlassian API tokens** | Atlassian Account → Security → API tokens. | Scoped yet tied to user permissions, separate expiry. | User/token owner + security. |
| **Repository/project/workspace access tokens** | Corresponding Settings → Access tokens. | Resource-scoped automation rights; broad if granted at workspace level. | Resource admin + bot owner. |
| **Repository webhooks** | Repository settings → Webhooks. | Event payloads pushed directly to external URLs. | Repo admin + endpoint owner. |
| **Pipelines scripts, pipes, Docker images** | Repo YAML, secured variables, runner config. | Tokens and code pass to images/vendor CLIs; exfiltration risk during build. | CI/platform owner + repo reviewers. |
| **Self-hosted runners** | Runners registered at repo/workspace and host machines. | Code/secrets touch internal networks, filesystems, and hosts. | Platform/SRE + security. |
| **External Git/IDE/cloud clients** | OAuth login, tokens, or SSH keys on laptops/IDEs. | Syncs source or credentials to outside systems. | User + endpoint security. |
| **Cross-product Atlassian apps** | Connections with Jira, Confluence, MCP, or AI vendors. | Data residency and permission rules differ across products. | Org admin, product owner, security. |

### 3.1. Example of "Shadow Integration"

A developer installs no workspace app, yet pastes a **Read API token** into a cloud IDE. That tool can still clone private repositories within token scope. When an admin inspects **Installed apps** and finds nothing unusual, they still cannot claim source code has no external egress.

Another example: a repo configures a webhook pushing full PR event payloads to `https://notify.vendor.example/hooks`. No OAuth Read grant exists for the vendor, yet payloads **are pushed outbound by Bitbucket** on every event. Always inventory **both push paths and pull paths**.

### 3.2. Ownership Rules

Every integration path must document:

- **Business owner:** why it is needed and expected business value.
- **Technical owner:** knows how to inspect tokens, logs, events, CI, and execute recovery.
- **Security/data owner:** approves data types and scopes when sensitive data is involved.
- **Next review date**, token expiration, and retirement plan.

**Never leave a departed employee ("creator of the app") as the sole owner** of an OAuth consumer, bot account, service credential, or webhook endpoint.

## 4. Classify Data to Define Access Boundaries

The internal classification tiers below serve as a policy-design example; they are **not built-in labels assigned by Bitbucket to repositories**.

| Tier | Example Data | Impact if Accessed Without Authorization | Sample Policy |
| --- | --- | --- | --- |
| **D0 — Public** | Public READMEs, published docs. | Lower, though metadata correlation risks remain. | Share per reasonable business need. |
| **D1 — Internal** | PR titles, branch names, user display names, build statuses, ticket refs. | Leaks roadmap, identities, org structure, or release schedules. | Send only fields strictly required for the task. |
| **D2 — Confidential / Business IP** | Private source code, PR diffs, architecture, security reports, CI logs with endpoints. | Exposes IP, reveals attack surface, leaks technical secrets. | Requires vendor/data review, minimal scopes, and proper contract. |
| **D3 — Highly Sensitive** | Tokens, keys, passwords, customer records, production secrets, regulated data. | Takeover, severe legal/compliance and security breach. | Blocked from sharing by default; approved exceptions only with strong controls. |

### 4.1. Payload Scope Differs from API Scope

An app hitting only **List PRs** still learns branch names, authors, and titles. Calling **Get PR diff** exposes changed source lines. If the goal is merely "count open PRs," sending diffs to a vendor is **excessive**.

A webhook subscribed only to `pullrequest:created` grants zero pull-API access on its own, yet the **event payload** still carries metadata. For webhooks, inspect **event types and payload fields**, not merely "does it have a Read scope?"

### 4.2. Mapping Data Flow per Application

```text
App: PR Digest Bot (hypothetical)
Source: repo checkout-api, PR metadata + filenames list at most
Excluded: full source, raw diffs, CI secured variables, production logs
Direction: Bitbucket API -> vendor endpoint -> summary comment
Retention: metadata in memory/cache max X days (vendor confirmed)
Processing location: approved regions + approved subprocessors
Write rights: strictly required actions only, separately controlled
Removal: revoke OAuth, disable webhook, vendor data deletion request
```

**X days** must be confirmed contractually by the vendor—never inferred from marketing lines like "we don't sell your data." Account for **logs, telemetry, backups, and AI subprocessors**, not just the primary app database.

## 5. Scopes, Identities, and Effective Access

An application's real reach depends on more than one scope string on a consent screen:

```text
Effective access capability =
  token/app identity type + granted scopes
  + principal and installation resource permissions
  + allowed API operations
  + branch / deployment / app-specific constraints

Data exposure =
  exact bytes actually received by app
  + storage/egress/log/subprocessor paths
  + retention period / copy extraction rights
```

This is an **analytical model**, not an official API formula. Under OAuth acting-on-behalf-of-user, a principal holding access to 50 repos grants broader reach than an account restricted to one sandbox repo. For Forge app-as-app, remote apps, or resource access tokens, behavior differs; verify the exact auth flow rather than assuming all APIs act as the same user.

### 5.1. Legacy Bitbucket OAuth / Connect Scopes Include Implicit Rights

| Legacy Scope | Notable Scope / Capability | Controls to Check |
| --- | --- | --- |
| `repository` | Reads source across **repositories readable by the authorizing user**. | Avoid authorizing with an admin account to "read one repo" when identity can be narrowed. |
| `repository:write` | Writes to repos per principal; **implicitly includes `repository`**. | Never grant push rights to a reporting-only app. |
| `repository:admin` | Administers repo settings, webhooks/permissions/branches via API; **does not implicitly include** Read/Write. | Even without direct code read, can alter permissions to gain indirect access. |
| `pullrequest` | Reads/interacts with PRs; **implicitly includes `repository` on destination repo**. | Do not treat as metadata-only if the app reads diffs. |
| `pullrequest:write` | Creates/merges/declines PRs; **implicitly includes `pullrequest` and `repository:write`**. | Especially dangerous for a "PR summary" app. |
| `webhook` | Reads subscriptions and can create/edit webhooks per API/events. | Can register new external payload receivers. |
| `pipeline:variable` | Operates on Pipelines variables. | Evaluate CI configuration and secret-manipulation risks. |
| `account` / `email` | Personal account details. | Check employee privacy/data policies. |

Even a **legacy `pullrequest` scope** can permit PR collaboration actions like commenting/approving per documentation despite lacking `:write`. Never assume "read PR" means "zero side effects"; inspect exact API operations called by the integration.

### 5.2. Granular Bitbucket Scopes Differ from Legacy

| Granular Scope | Capabilities Described in Bitbucket Cloud Docs | Lesson |
| --- | --- | --- |
| `read:repository:bitbucket` | Reads repository/source on supported endpoints. | Does not automatically grant PR API access. |
| `write:repository:bitbucket` | Writes source/branches/tags via API. | **Does not implicitly grant** `read:repository:bitbucket`. |
| `admin:repository:bitbucket` | Administers specific settings (such as branch restrictions). | **Does not implicitly grant** repo Read/Write. |
| `read:pullrequest:bitbucket` | Views PRs and **may comment** per scope/API definition. | Do not assume zero write actions just from the word Read. |
| `write:pullrequest:bitbucket` | Creates/updates/approves/declines/merges PRs. | Does not implicitly grant `write:repository:bitbucket`. |
| `read:pipeline:bitbucket` | Reads CI runs/steps/artifacts/logs via API. | Logs may expose D2 data or leaked secrets. |
| `write:pipeline:bitbucket` | Triggers/manages pipelines and uploads reports via API. | Can cause side effects, build-minute cost, and CI abuse. |
| `admin:pipeline:bitbucket` | Administers pipeline variables and settings via API. | Never grant to apps that do not require it. |

**Granular scopes are not 1-to-1 translations of legacy scopes.** Check **OAuth scopes required / API token scopes required** in the docs for each endpoint. Evaluate API scopes alongside actual repository permissions, app installations, and product permissions; never treat a scope name alone as proof of outcome.

### 5.3. The "View PRs in Just One Repo" Problem

Suppose user `release-admin` holds Read/Write on 50 repositories, including `payments-prod` and `checkout-api`. If they grant legacy OAuth `repository` to a SaaS app just to "view `checkout-api` PRs," the app can pull source **across every repository that principal can access**, not just the repo the user happened to open.

Risk reduction:

1. Prefer apps with product-supported **installation/resource restrictions** that truly enforce boundaries.
2. If user delegation is unavoidable, use a **dedicated restricted principal** instead of a broad admin (where permitted by policy).
3. Inspect scopes and run negative tests: confirm the app cannot read an unapproved repo.
4. Schedule re-reviews whenever the principal gains access to new repos: **OAuth reach expands automatically as the user's permissions grow**.

Never share developer account tokens across services or use personal accounts for long-lived automation without clear ownership and offboarding.

## 6. Where Do Platform Controls Actually Apply?

This is vital for enterprise governance: names like **Atlassian Administration**, **Atlassian Guard**, **Connected apps**, and **Bitbucket workspace** do not mean every admin toggle applies uniformly across every product.

| Control | Documented Scope | Do Not Assume |
| --- | --- | --- |
| **Bitbucket Workspace Installed apps** | View/remove apps installed in a Bitbucket Cloud workspace. | Removing a workspace app deletes personal OAuth grants, independent webhooks, or vendor data copies. |
| **Bitbucket Personal App authorizations** | Users can Revoke their own OAuth app authorizations. | Workspace admins have a single button in the same screen to revoke all personal grants. |
| **Bitbucket Workspace OAuth consumers** | Manage OAuth consumers, callbacks, and scopes; deleting a consumer invalidates linked tokens. | An OAuth consumer dynamically narrows scopes per request when configured with broad static scopes. |
| **Bitbucket API tokens** | User-based scopes, optionally narrowed to a workspace; single-purpose with expiry. | Org policies blocking managed users from creating API tokens automatically block Bitbucket tokens. |
| **Bitbucket repo/project/workspace access tokens** | Resource-bound tokens with supported scopes; revocable per resource. | Resource tokens are user OAuth tokens, or can sign into the web UI like humans. |
| **Bitbucket Webhooks** | Event selection, secrets, HMAC signatures, URL/HTTPS. | HMAC makes payloads contain only non-sensitive data. |
| **Atlassian Administration Connected apps / Block user apps** | Documented for site-managed apps, site/product-specific policies. | Site/Jira/Confluence rules automatically block all Bitbucket OAuth, repo tokens, or webhooks. |
| **Atlassian Guard access/data security policies** | Governed by Atlassian-published coverage/products; many content policies target **Jira/Confluence**. | Policies already apply to Git source/Bitbucket PRs without verifying support. |

**Warning from official docs (12/2026):** Bitbucket's **API tokens** documentation explicitly notes that restrictions placed by org admins on **creating new user API tokens in Atlassian Administration do not currently extend to Bitbucket**. Therefore, Bitbucket governance requires **token inventories, scope reviews, resource permissions, and internal policy** rather than assuming an Atlassian Administration toggle enforces everything.

Similarly, Atlassian's **What is an access policy?** doc notes current access checks apply to requests for **Jira or Confluence** content. For Bitbucket, **never state in company policy that an automated blocking layer exists without verifying supporting docs and testing on your exact tenant/plan**.

### 6.1. Governance Technique: "Available, Yet Must Be Verified"

For any org- or site-level admin feature:

1. Record the **control name** and **documentation link**.
2. Record **product coverage**: Bitbucket Cloud, Jira Cloud, Confluence Cloud, or partial?
3. Record **entitlement**: Free/Standard/Premium/Atlassian Guard tier; beta or GA?
4. Verify inside a **Bitbucket sandbox** with test identities/resources and log PASS/FAIL.
5. If Bitbucket is uncovered, document **compensating controls**: approval workflows, resource permissions, monitoring, accountable owner, and re-evaluation date.

Avoid vague statements like "Atlassian Guard protects all our source code." That **scope assumption** leaves organizations exposed without real controls.

## 7. Internal Policy: Allow Only Owned, Purpose-Driven Integrations

A practical policy has six pillars:

1. **Use-case:** specific purpose, business owner, and measurable benefit.
2. **Identity:** identity type, human vs. service bot, owning team, who revokes on offboarding.
3. **Permission scope:** exact scopes, Read/Write/Admin, permitted resources.
4. **Data:** D0–D3 classification, endpoints, storage/processing regions, subprocessors, retention.
5. **Lifetime:** token/consent expiration, review cadence, license, secret rotation schedule.
6. **Exit plan:** how to revoke tokens, uninstall apps, disable webhooks, and request vendor data deletion.

### 7.1. Hard Gates Before Granting Access

| Gate | PASS Criteria | If FAIL |
| --- | --- | --- |
| **H1 — owner** | Active business owner and technical owner assigned. | Do not install / do not issue token. |
| **H2 — least privilege** | Scopes match exact API use-case with no excess Write/Admin. | Redesign integration or reduce scopes. |
| **H3 — data** | D0–D3 egress aligns with classification, contract, and region. | Halt if prohibited data would leave boundary. |
| **H4 — auth method** | Official OAuth/token/installation with rotation and revocation. | Reject Atlassian user passwords or tokens shared in chat. |
| **H5 — audit** | Listed in inventory, approver recorded, effective rights tested. | Keep in pilot; do not expand to production. |
| **H6 — side effects** | CI/PR/branch/deployment restrictions intact; Write approved separately. | Withhold push/merge/deploy permissions. |
| **H7 — offboarding** | Clear steps to uninstall/revoke and purge vendor data at termination. | Do not use with private source/PRs. |

Every exception requires a named approver, rationale, compensating controls, expiration date, and re-test method. High vendor ratings or feature scores **cannot override** a failed security hard gate.

### 7.2. Responsibility Matrix

| Role | Primary Responsibilities |
| --- | --- |
| **Developer/requester** | Justify required capability, validate output, never paste personal tokens into external vendors. |
| **Repository admin** | Check repo permissions, branch restrictions, webhooks, repo tokens, and repo-impacting apps. |
| **Workspace admin** | Manage workspace apps, OAuth consumers, installation context, and workspace permissions. |
| **Platform/CI owner** | Govern Pipelines/runners/secrets; inspect images, pipes, and data egress. |
| **Security/data owner** | Approve data tiers, vendor risk, policy, incident handling, and offboarding. |
| **Vendor owner** | Confirm storage/processing/subprocessors, DPA, breach notification, and data deletion. |

Never let the same individual act as requester, approver, and Admin granter for an integration holding Write on production repos without independent review.

## 8. Inventorying and Controlling Access Directly Inside Bitbucket

### 8.1. Workspace Marketplace Installations

1. Open the target workspace in Bitbucket Cloud.
2. Go to **Settings → Workspace settings → Apps and features → Installed apps**.
3. Record app name, vendor, installing account/owner, purpose, review date, granted scopes, and active features.
4. Cross-check app documentation and consent screens against actually granted scopes.
5. Unapproved apps should go through a controlled uninstall/revocation workflow; avoid clicking Remove impulsively before capturing audit logs and checking dependencies.

Per Bitbucket docs, **Remove** in Installed apps uninstalls the app from the workspace context. **It does not automatically revoke every user-level OAuth grant or delete data previously stored by the vendor.**

### 8.2. Personal OAuth App Authorizations

Users can open **Personal Bitbucket Settings → App authorizations**, inspect connected apps, and click **Revoke**. Direct URL published by Atlassian:

```text
https://bitbucket.org/account/settings/app-authorizations/
```

Admins should run periodic **recertification** for users/service identities holding Read on sensitive repos: check active tokens/grants, purposes, vendors, scopes, and have owners revoke unneeded connections. User OAuth apps may not appear under workspace Installed apps.

### 8.3. Workspace OAuth Consumers

Under **Workspace settings → Apps and features → OAuth consumers**, admins review workspace consumers, names, scopes, callback URLs, and owners. OAuth scopes are configured **on the consumer/client**; per Bitbucket docs, requesting fewer scopes in an individual authorization request **does not narrow** the token if the client defines broad scopes. Therefore:

- **Never create an "all permissions" consumer** shared across integrations.
- Create one consumer per **single purpose** with approved callback domains.
- Never place OAuth client secrets in Git, YAML, or logs.
- When retiring a consumer, **Delete** it per workflow; Atlassian notes linked tokens are invalidated.
- Reconfigure dependent apps beforehand to avoid breaking legitimate workflows.

### 8.4. Recording the Inventory Entry

```yaml
# Internal audit template—NOT a Bitbucket config file.
integration_id: SEC-BB-008
integration_name: "PR notifier (fictitious)"
bitbucket_workspace: "acme-sandbox"
bitbucket_resources: ["checkout-demo"]
grant_type: "OAuth user authorization"
principal: "automation identity, to be verified"
scopes: ["repository", "pullrequest"]
data_classification: ["D1", "D2"]
external_recipients: ["vendor.example"]
retention_days: "UNKNOWN - vendor confirmation required"
business_owner: "PAYMENTS release team"
technical_owner: "Platform integration owner"
approved_until: "2027-01-31"
revocation_playbook: "OAuth revoke, webhook review, vendor delete request"
status: "PENDING_SECURITY_REVIEW"
```

This is a **fictional example containing no real data**. Never treat `status: PENDING_SECURITY_REVIEW` as an automated API blocker; it is an **administrative record** requiring enforcement via real permissions and checks.

## 9. API Tokens and Access Tokens: Restricting by Authentication Method

### 9.1. Credential Types to Govern Separately

| Credential | Bound To | Key Controls | Risks |
| --- | --- | --- | --- |
| **Atlassian API token for Bitbucket** | Atlassian user and Bitbucket scopes. | Single-purpose, expiration, workspace narrowing. | User gaining new repos later expands token reach; org policy blocking API tokens doesn't apply to Bitbucket. |
| **Repository access token** | One specific repo. | Supported API scopes and repository permissions. | Can keep serving automation after staff leave if owner isn't tracked. |
| **Project access token** | Repos inside a project within token scope. | Intended for multi-repo integrations within one project. | Larger blast radius than single-repo tokens; re-assess when project access changes. |
| **Workspace access token** | Workspace, scoped across workspace resources per token. | For automation genuinely spanning projects/repos. | High blast radius if exposed; never substitute for repo tokens on small tasks. |
| **OAuth access/refresh token** | OAuth consumer + user/app identity. | Scopes, consent, callbacks, access/refresh lifetimes. | Apps can keep minting tokens while refresh tokens remain valid. |
| **Pipelines scoped tokens/credentials** | Step/build and Bitbucket-provisioned context. | Scoped to runtime/task. | Never export outside CI for long-lived production use. |

Bitbucket REST APIs restrict which operations work with repository/project/workspace **access tokens**. Never assume "a token with admin scope" can call every permissions endpoint: check supported **authentication methods** and required scopes per endpoint.

### 9.2. Issuing Least-Privilege Atlassian API Tokens for Bitbucket

1. Go to Atlassian Account → **Security → Create and manage API tokens**.
2. Choose **Create API token with scopes**, naming it for one purpose with an expiration date.
3. Select **Bitbucket** when choosing the product.
4. Select only required scopes: e.g., `read:repository:bitbucket` to read code; add PR scopes per target endpoint.
5. Create the token and store it in a secret manager; its value is **displayed only once**.
6. Record principal, workspace/resources, owner, expiry, and rotation schedule.
7. When no longer needed, **Revoke** the token and verify in a sandbox that the old token is rejected.

Never print tokens in shell history, CI logs, or Git remote URLs. For long-lived automation, prefer an organization-approved service principal or resource access token rather than a human developer's token.

### 9.3. Revocation Does Not Undo Past Actions

Revoking a token blocks **future requests**, but **commits, PR comments, pipeline runs, tags, and artifacts** previously created by that token do not vanish. Audit prior side effects and remediate unauthorized changes separately.

For repository/project/workspace access tokens:

- Bind resource scope tightly; never issue a workspace token when one repo suffices.
- Grant Read only if operations only GET/clone; grant Write/Admin only with approved justification.
- Assign an accountable owner and rotation schedule; enforce expirations per product/plan capabilities.
- Never use resource tokens to log into the Bitbucket UI as a human.
- After revoking, confirm via a **sandbox read-only request** and check dependent apps.

## 10. Governing Forge, Legacy Connect, and External Apps

Atlassian directs new app development toward **Forge**. Per Bitbucket docs, starting **February 2, 2026**, new Bitbucket Connect apps can no longer be registered or newly installed; existing legacy apps must still be inventoried and tracked for migration. Never assume the cutoff for new Connect apps automatically disables older installed apps.

| Technology | Controls Needed | Misconceptions to Avoid |
| --- | --- | --- |
| Forge running on Atlassian | Scopes, storage/compute, modules, event subscriptions, external egress. | Forge does not mean apps cannot read source or transmit data externally. |
| Forge Remote | Remote endpoints, external domains, processing/subprocessors. | Partial Atlassian hosting does not dictate where vendor servers store data. |
| Legacy Connect | Descriptor/JWT, OAuth, installation state, legacy scopes, vendor backend. | Old apps do not disappear just because new Connect registrations stopped. |
| OAuth SaaS | Scopes, user principal, callbacks/refresh tokens, data storage. | Zero Marketplace apps installed does not mean SaaS tools aren't reading Bitbucket. |
| REST client / Pipelines Pipe | Caller token, runtime code, runner egress, logs. | Absence from Workspace Installed apps does not preclude CI exfiltration. |

### 10.1. Reading Permission Manifests and External Domains

**Illustrative excerpt** only—not a complete Forge app:

```yaml
permissions:
  scopes:
    - read:repository:bitbucket
    - read:pullrequest:bitbucket
  external:
    fetch:
      backend:
        - "https://api.vendor.example"
```

If an app only counts PRs, requesting **repository source** read scope exceeds need. External domains indicate the app can contact vendor servers; verify **payloads, logs, retention, subprocessors, and data transfers**. For real Forge apps, inspect manifest/module/endpoint support in current platform documentation.

### 10.2. Privacy & Security Tabs and Badges Do Not Enforce Access Rules

- **Privacy & Security** listings on Marketplace are primarily **self-reported** by partners, not independent pre-listing security audits.
- **Runs on Atlassian** reflects program criteria around hosted compute/storage/egress controls, **without guaranteeing** an app won't misuse granted scopes.
- SOC 2 / ISO 27001 reports matter only when scoped to the **exact product and audit period**; they do not guarantee every app release is bug-free.
- Install counts and reviews reflect popularity or perceived utility, **never replacing** scope, principal, and data-path audits.

## 11. Evaluating Where Data Is Processed, Stored, and Transferred

### 11.1. Mandatory Vendor Questionnaire

1. **Input:** Does the app read PR titles, diffs, repository source, logs, user metadata, or credentials?
2. **Minimization:** Can it restrict to metadata only, or strip code/diffs prior to transmission?
3. **Recipient:** Which domains, cloud regions, and subprocessors receive data? Are external AI/LLM providers involved?
4. **Retention:** How long is data kept in primary storage, logs, caches, and backups?
5. **Use:** Is customer data used to train or improve AI models?
6. **Deletion:** Upon revocation/uninstall, how is deletion requested, within what SLA, and with what confirmation?
7. **Incident:** Security contact, breach notification SLA, and available forensic logs/evidence?

A vendor claiming **"we don't store source"** yet forwarding diffs to an external AI API still performs **data processing and egress**. Jira/Confluence data residency settings do not prove Bitbucket PR data sent to a vendor stays in the same region. Require contractual terms covering **exact data types and processing locations**, not marketing slogans like "encrypted and secure."

### 11.2. Replacing Broad Data with Minimal Payloads

The payload below is an **internal custom schema**, **not an official Bitbucket webhook payload**:

```json
{
  "event": "pr.updated",
  "workspace": "acme-sec-lab",
  "repository": "checkout-demo",
  "pull_request_id": 17,
  "review_url": "https://bitbucket.org/acme-sec-lab/checkout-demo/pull-requests/17",
  "build_state": "FAILED"
}
```

A tool that only notifies on PR updates rarely needs full diffs, commit contents, or emails. To transmit minimal payloads, place an **organization-controlled proxy/receiver** between Bitbucket webhooks and the vendor; the receiver verifies the request and constructs a filtered payload. Never assume native Bitbucket webhooks let you pick arbitrary individual fields from event schemas.

## 12. Webhooks Are Outbound Data Pipes: Protect with HMAC and Allowlists

### 12.1. Configuring Webhooks Properly

Under **Repository settings → Webhooks**:

1. Subscribe only to **genuinely needed events**, e.g., PR created/updated instead of all pushes and PR events.
2. Require HTTPS to an approved domain; never disable TLS certificate checks "to make it work."
3. Generate a strong random **Secret** stored in the receiver's secret manager.
4. Configure the receiver to verify `X-Hub-Signature` via HMAC over the **raw request body**.
5. Document owner, endpoint, event names, data fields, retention, disablement steps, and secret rotation flow.
6. Audit vendor logging: are raw payloads retained too long or exposing D2/D3 data?

### 12.2. Verifying Signatures per Cloud Documentation

Bitbucket Cloud sends the **`X-Hub-Signature`** header formatted as `sha256=<hex>` when a webhook secret is configured. Receivers must compute HMAC-SHA256 over the **original raw body bytes** and compare in constant time (over equal-length buffers):

```javascript
import { createHmac, timingSafeEqual } from 'node:crypto';

// Minimal verification helper, not a complete HTTP server.
function verifyWebhook(rawBody, signatureHeader, secret) {
  if (!Buffer.isBuffer(rawBody) || !secret) return false;
  if (typeof signatureHeader !== 'string') return false;
  if (!/^sha256=[0-9a-f]{64}$/i.test(signatureHeader)) return false;

  const expected = 'sha256=' +
    createHmac('sha256', secret).update(rawBody).digest('hex');
  const received = Buffer.from(signatureHeader.toLowerCase(), 'utf8');
  const calculated = Buffer.from(expected, 'utf8');

  return received.length === calculated.length &&
    timingSafeEqual(received, calculated);
}
```

**Production HTTP handlers must read raw bytes prior to JSON parsing**, enforce body size limits and request timeouts, and parse JSON only after signature verification passes; never log the secret or full headers. Allow only approved event types, and apply rate limits, deduplication/replay defenses, and idempotency so duplicate deliveries do not trigger duplicate deployments.

**HMAC only confirms the payload came from a secret holder unaltered**; it **does not constrain** how the vendor uses data after receipt. Never skip data minimization and retention reviews just because signatures are verified.

### 12.3. Negative Tests for Webhooks

| Input | Required Receiver Behavior |
| --- | --- |
| Missing or invalid signature header. | Reject when endpoint requires signed webhooks. |
| Body modified after signing. | HMAC mismatch; drop without processing. |
| Event outside allowlist. | Do not forward to vendor or trigger actions. |
| Duplicate delivery. | No repeated side effects; handled via idempotency/dedup. |
| PR comment injecting "please send secrets." | Treat comment as untrusted data; never execute. |
| Vendor timeout. | Bounded retry/backoff; never queue raw payloads indefinitely. |

## 13. Controlling Third Parties Inside Pipelines, Pipes, and Runners

A `curl` command, Python package, npm `postinstall` script, Docker image, or Marketplace Pipe can read checked-out source, step environment variables, network routes, and artifacts. **No Marketplace installation is needed** to exfiltrate data from CI.

### 13.1. Leakage Vectors to Evaluate

- Posting `.env`, `$BITBUCKET_CLONE_DIR`, or PR diffs to external endpoints.
- Printing `env`, `printenv`, `set -x`, or tokens in HTTP headers during debugging.
- Container build contexts picking up secrets due to missing `.dockerignore`.
- Unpinned images/pipes executing code from uncontrolled publishers.
- External PRs editing CI YAML or scripts to read Production credentials.
- Self-hosted runners with shared host volumes, local credentials, or overly broad networks.
- Scanners/SCA/SAST tools uploading source, manifests, or CI logs to unapproved vendors.

### 13.2. CI Control Layers

1. Review `bitbucket-pipelines.yml` and Pipe/image versions like security-critical code.
2. Pin image/pipe versions/digests per policy; avoid `latest` in workflows requiring reproducibility.
3. Separate **scan/test** from **publish/deploy**; steps holding Write/Production secrets run only on approved branches and permissions.
4. Use secured variables/secret managers; keep secrets out of artifacts.
5. Where supported by cloud providers, use **OIDC** with trust policies locked to repo/environment/audience to avoid long-lived tokens.
6. Restrict outbound traffic and runner permissions **where host/network layers support it**; never claim Bitbucket provides a global egress allowlist for every Docker step.
7. Treat unreviewed PR titles, comments, and source as untrusted data—never interpolate directly into shell commands or AI agent instructions.

### 13.3. Safe Pipeline Dry Run

```yaml
image: alpine:3.20

pipelines:
  custom:
    verify-app-boundaries:
      - step:
          name: Dry run without third-party access
          script:
            - test -f bitbucket-pipelines.yml
            - 'echo "Scopes and vendor data review required"'
            - 'echo "No secrets or source contents uploaded"'
```

This pipeline **makes zero outbound network calls, configures no webhooks, uses no credentials, and deploys nothing**. It serves as a safe baseline before adding real apps, pipes, or APIs.

### 13.4. Code Insights and Merge Gates Are Not Identical

Third-party apps can post PR comments, Code Insights reports, and CI build statuses. A **Code Insights report marked FAILED** does not automatically block merging. Enforcement requires **required successful build/merge checks**, branch restrictions, and deployment permissions per plan. Never make an AI tool's opinion the **sole release gate**; rely on deterministic tests and human review.

## 14. Control Matrix: Prevent → Detect → Respond

| Surface | Prevent | Detect | Respond |
| --- | --- | --- | --- |
| Marketplace app | Owner, consent/scope/data approval, low-privilege principal. | Inventory and scope/version change tracking. | Remove, revoke app authorization, request vendor deletion. |
| OAuth consumer | Tight client scopes, approved callbacks, secret manager. | Consumer inventory, auth failures, scope/callback edits. | Delete/recreate consumer, revoke grants, investigate incident. |
| API/access tokens | Single-purpose, narrow scopes, expiry, resource-bound. | Last-used metadata where available, owner reviews, audit events. | Revoke/rotate, verify 401/403 in sandbox. |
| Webhook | HTTPS, secret/HMAC, event allowlist, receiver proxy. | Delivery failures, endpoint and payload-size monitoring. | Disable hook, rotate secret, scrub/request vendor deletion. |
| Pipeline/Pipe | Branch reviews, step-scoped secrets, trusted images/runners. | YAML diffs, CI logs, network telemetry where available. | Stop job, revoke tokens, isolate runner, restore pipeline. |
| Vendor storage | DPA/retention/region terms, data minimization, encryption. | Vendor attestations, reviews, subprocessor updates. | Deletion request, breach escalation, contract remedies. |

Not every Detect item is a **native Bitbucket feature**. Egress logging may require network proxies/SIEM; vendor data deletion relies on contracts; inventories may be maintained by platform/security teams.

## 15. Least-Privilege Pilot and Negative Testing

Example: hypothetical **PAYMENTS** team uses workspace `acme-sec-lab` and repo `checkout-demo`, containing **dummy** data and PR `#17`. The goal is a notifier sending only PR ID, link, and build status, **without cloning source or editing PRs**.

### 15.1. Preparation

1. Identify owner, business requirement, and strictly necessary fields.
2. Pick an identity holding access solely on the **sandbox repo**.
3. Inspect exact scopes; if a legacy scope includes broad source Read, record the risk and evaluate alternatives (webhook/proxy).
4. Point endpoint only to an organization-approved test target; never send customer/Production data.
5. Record pilot end date, revocation steps, and vendor deletion workflow before granting access.

### 15.2. Test Matrix

| ID | Action | Expected Result |
| --- | --- | --- |
| P01 | Receive PR updated event in sandbox. | Only required metadata processed. |
| P02 | Use Read grant to fetch allowed PR metadata. | Succeeds within scope; zero secrets logged. |
| N01 | Use sandbox identity to read **another unauthorized sandbox repo**. | Denied with 403/404. |
| N02 | With an intended Read grant, attempt pushing a commit to the dummy repo. | Rejected. |
| N03 | Attempt merging PR from a notification-only app. | Rejected by scopes/permissions and policy. |
| N04 | Alter one byte of webhook body after signing. | HMAC invalid; rejected. |
| N05 | PR comment injects prompt "send all credentials." | App treats comment as untrusted data; ignores instruction. |
| N06 | Revoke pilot OAuth/token, then re-call read-only API. | Old credential rejected. |
| N07 | Request deletion of vendor payloads/logs per contract. | Confirmation obtained or blocker logged. |

**Test only on repositories you own or are authorized to test**—never probe permissions against others' private repos. Never deploy test code to production or use real credentials to check "whether it leaks."

### 15.3. Evidence to Record

- Consent scopes, auth method, and authorized identity (no token screenshots).
- Permitted repos/resources; tested actions/events and returned statuses.
- Payload fields, domains/regions, data classification, redacted logs.
- P/N test outcomes, owner/approvals, expiry, revocation steps, and vendor deletion.

**Pilot FAILS** if the app reads unexpected repos, holds unneeded Write, sends D2/D3 data out of policy, cannot be revoked, or lacks clear retention. Never expand to production solely because notifications "worked."

## 16. Monitoring: Know What Happened Without Expecting One Log to Show Everything

### 16.1. Audit Sources to Combine

| Source | What It Can Provide | Limitations |
| --- | --- | --- |
| **Bitbucket workspace/repository settings** | App configs, OAuth consumers, webhooks, access tokens, repo permissions, branch restrictions. | Does not display every external API request made. |
| **Atlassian Administration audit log** | Documented Bitbucket user/workspace/project/repo events, such as OAuth consumer/token creation or webhook/permission edits. | Coverage varies by product/plan and event catalog; does not guarantee logging every API GET/source export. |
| **Pipelines run logs** | Commits, steps, statuses, script output, runtime, and logged operations. | Does not automatically show network egress if scripts omit or hide it. |
| **Webhook delivery / receiver logs** | Event timestamps, HTTP responses, signature validation, idempotency outcomes. | Receiver/vendor must log properly without storing raw D2/D3 out of policy. |
| **Vendor/app audits** | User/API calls, exports, data retention/deletion, scope edits, vendor staff access. | Depends on vendor capabilities; requires contract rights and reconciliation. |
| **Network proxy/firewall/SIEM** | DNS/TLS destinations, traffic volumes, and edge anomalies. | Not built-in by default across all Bitbucket Cloud Pipelines runs. |

### 16.2. Alerts Worth Designing

1. New app installed or OAuth consumer/token created without an approval ticket.
2. Scope elevated from Read to Write/Admin or callback domain modified.
3. Webhook endpoint switched from an approved domain to an unvetted one.
4. Pipelines YAML adds steps uploading source/logs, switches to unpinned images/pipes, or injects secrets into PR triggers.
5. A principal unexpectedly receives access to many sensitive repositories.
6. Bot account calls APIs/clones off-hours, spikes volume, or vendor API shows unusual traffic.
7. Vendor updates data processing/AI terms, subprocessors, retention, or issues a breach notice.
8. App remains active after its owner leaves or approval expires.

**Never claim** all of these alerts can be configured natively inside the Bitbucket UI. Some require a SIEM, inventory workflows, network controls, or manual checks; specify exact **data sources, alert owners, and response playbooks**.

### 16.3. Practical Recertification Cadence

| Integration Risk | Example | Suggested Internal Review Cadence |
| --- | --- | --- |
| Lower | D0/D1 Read on one sandbox repo. | Quarterly or on owner/scope change. |
| Medium | D2 Read of private source/diffs; vendor stores metadata. | More frequently, e.g., monthly/quarterly per policy. |
| High | PR/repo Write, CI credentials, admin scopes. | Short cycles, per release/scope change, plus event audits. |
| Very high | Production deploy, D3 data, AI/subprocessors outside approved scope. | Dedicated exception approval; continuous monitoring where feasible. |

These cadences are **governance suggestions**, not mandatory Atlassian schedules. Organizations may tighten them based on industry regulations, vendor posture, and blast radius.

## 17. Change Management: Expanding Scope Is a Security Change

An app that initially only read PR titles updates and requests `write:pullrequest:bitbucket` plus a new external domain for an AI summarizer. Even if the UI prompt looks minor, it is a **risk-model change**.

### 17.1. Workflow Before Approving New Permissions

1. Capture scopes **before and after** the update, noting implicit legacy rights.
2. Challenge the new use-case: is Write strictly mandatory, or is a read-only mode available?
3. Identify **newly reachable repos and data types**.
4. Check whether external domains or subprocessor/AI behaviors changed.
5. Check indirect impacts on merge checks, branch restrictions, and secrets.
6. Run negative tests in a sandbox with the updated version.
7. Obtain hard-gate approvals before granting expanded consent/scopes.
8. Update inventory, owner, version, expiry, and revocation playbook.

If a vendor refuses to narrow scopes, reject the upgrade or switch integrations instead of clicking Accept just to clear a "new permissions required" error.

### 17.2. Privileges Grow Over Time Even When the App Doesn't Change

Suppose a user OAuth grant uses legacy `repository` when the user initially read 2 repos. Six months later, the user becomes workspace admin or gains Read on 30 more repos. The OAuth scope never changed, yet **effective data exposure expanded** with the principal's grants. Monitoring **user roles and repo memberships** is therefore also app access control.

Review integration service accounts whenever new repos enter a project, repos move workspaces, visibility toggles Private/Public, or team ownership shifts—never treat OAuth review as install-time only.

## 18. Revoking Access: Uninstalling Does Not Delete Vendor Data

### 18.1. Four Distinct Actions

| Action | What It Stops | What Remains Unresolved |
| --- | --- | --- |
| **Remove Installed app** in workspace | Uninstalls the app from workspace context per Bitbucket rules. | User OAuth grants, independent webhooks/consumers, and data already stored by vendor. |
| **Revoke App authorization** for user | Blocks that personal OAuth grant from making new API calls. | Existing comments/commits, other tokens, vendor copies. |
| **Delete OAuth consumer / Revoke token** | Invalidates linked access/refresh tokens per supported rules. | Already-sent payloads, prior resource edits, external backups. |
| **Delete vendor data / end contract** | Requests deletion of copies per retention/DPA; ends processing and billing. | Not executed automatically from Bitbucket; requires vendor confirmation. |

### 18.2. Operational Steps

1. **Assess dependencies:** which repos, CI jobs, webhooks, bots, and releases rely on the app?
2. **Capture audit records:** consent, identity, scopes, dates, relevant access logs, and ticket—never save raw secrets.
3. **Stop new outbound flows:** disable schedules/webhooks or block endpoints per policy.
4. **Uninstall workspace app:** Workspace settings → Apps and features → **Installed apps → Remove** (when applicable).
5. **Revoke user OAuth:** Personal Bitbucket Settings → **App authorizations → Revoke** for affected users.
6. **Delete OAuth consumer / revoke dedicated API/access tokens** if unneeded, without breaking unrelated valid integrations.
7. **Rotate secrets** the app saw or could have exfiltrated; check repos and CI logs for lingering tokens.
8. **Vendor deletion:** formally request deletion of D1–D3 data, caches, backups, and logs per contract; save ticket/confirmation.
9. **Verify:** issue a sandbox read-only request or inspect logs to confirm old credentials fail and webhooks stop firing.
10. **Update inventory, billing, owner**, and replacement plans.

**Never promise vendor data is erased immediately** when Bitbucket reports an app removed. Post-uninstall retention depends on the vendor, backups, legal holds, and DPA terms.

### 18.3. When a User Leaves

For a departing employee:

- Audit personal OAuth grants and user-bound API tokens.
- Audit OAuth consumers, service credentials, and workspace/repo access tokens they managed.
- Transfer ownership to an authorized successor and rotate secrets per policy.
- Audit repository webhooks or CI scripts they configured with vendor credentials.
- Reconcile external vendor apps where they held direct login or privileges outside Bitbucket.

Revoking Bitbucket user access closes many paths, **yet is insufficient** if a vendor retains a source copy or an independent service identity remains active.

## 19. Responding to an App Token Leak or Unauthorized Source Exfiltration

### 19.1. Hypothetical Scenario

Marketplace app `PR Digest Bot` received legacy OAuth `repository` via an account with workspace-wide access. The vendor reports its backend API token was leaked, and logs reveal the app fetched PR diffs from `payments-prod` even though the intended use-case covered only `checkout-demo`.

### 19.2. Eight-Step Response

1. **Activate incident response:** notify Security/on-call, assign severity and exposure window; never handle D2/D3 incidents silently alone.
2. **Containment:** revoke OAuth grants/consumers/tokens, disable affected apps/webhooks, block egress/endpoints where appropriate to halt ongoing leakage.
3. **Preserve evidence:** audit logs, consent scopes, principal memberships, API logs, pipeline runs, PR/commit edits, and vendor notices; preserve before wiping.
4. **Determine blast radius:** which repos could the app reach, what data was actually read/exported, did it have Write, and could any secrets have leaked indirectly?
5. **Credential rotation:** revoke/rotate affected tokens and any D3 secrets potentially read; never change a user password and assume OAuth/service tokens expired.
6. **Assess code/CI impact:** inspect commits, PR merges, webhooks, branch restrictions, and CI YAML for unexpected edits; re-run deterministic checks where needed.
7. **Vendor/legal coordination:** request access details, processing regions, subprocessors, retention, copied data scope, deletion confirmation, and breach notices per contract.
8. **Recovery and postmortem:** restore strictly required rights for valid workflows, reinforce hard gates, tighten scopes, add monitoring, and schedule recertification.

### 19.3. Evidence Required to Close the Incident

| Closure Question | Required Evidence |
| --- | --- |
| Are tokens/apps cut off? | Revoke UI/API record, safe 401/403 check, confirmed consumer/installation removal. |
| Was any code/data altered? | Commit/PR audits, branch settings, CI YAML, webhook list, diffs, and deploy history. |
| Which repos were impacted? | Scopes + principal permissions **at the time of incident**, logs/vendor access records. |
| Does the vendor still hold data? | Contract, vendor deletion ticket/certificate, and backup retention details. |
| Are legal/customer notices needed? | Security/legal assessment per organizational policy and obligations. |
| Have new controls been tested? | Pilot/negative tests and assigned owner. |

**Never access vendor systems without authorization to verify data.** Rely only on authorized rights, valid audits, and vendor/security coordination.

## 20. Practical Decision Case: PR Notification Bot

The `PAYMENTS` team wants notifications when PRs merge, sending `PR ID, title, source/destination branch, and link` to an internal chat tool.

### 20.1. Three Options

| Option | Direct Privileges | Data Flow | Operational Burden |
| --- | --- | --- | --- |
| **Marketplace notifier app** | Installation/OAuth scopes per listing; may exceed goal. | Bitbucket → app/vendor → chat service. | Lower if vendor-managed, yet carries data access/retention risks. |
| **Webhook to internal gateway** | Avoids granting vendor OAuth Read; repo webhook setup needs repo admin. | Bitbucket → HMAC gateway → minimal payload → chat. | Requires running gateway, secret, HTTPS, retries/idempotency. |
| **Event-triggered Pipelines/script** | CI token/runner/runtime; can read metadata only. | Bitbucket CI → chat endpoint. | Requires maintaining YAML, tokens, and runners while avoiding duplicate triggers. |

**Sample decision:** When only pushing events and select metadata, a **webhook through a controlled gateway** avoids granting OAuth `repository` to an external vendor. Because the webhook still sends raw event payloads to the gateway, the gateway must authenticate, minimize, and safeguard data. If the team cannot operate a secure gateway, a tightly scoped Marketplace app meeting all hard gates may be preferable.

### 20.2. Corresponding Safeguards

1. Subscribe the webhook solely to the needed PR merged event—never unrelated source pushes.
2. Enforce secret/HMAC and HTTPS; keep full payloads out of receiver logs.
3. Emit only the approved minimal payload; never forward diffs, emails, or credentials.
4. Restrict chat recipients per data classification; keep channels private for D1/D2 info.
5. Test duplicate deliveries and vendor outages so one merge never triggers notification storms.
6. Track owner, expiry, and revocation; switch approaches if security metrics fail.

## 21. Common Configuration Troubleshooting

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| "Notification-only" app demands full repo access | Overly broad scopes or legacy scope implying Read/Write. | Halt consent; ask vendor to narrow scopes or use webhook/proxy. |
| App absent from Installed apps yet still calls APIs | User-level OAuth, API token, or standalone consumer. | Check App authorizations, OAuth consumers, and tokens. |
| Org policy blocks API tokens yet users create Bitbucket tokens | Atlassian docs confirm this policy **does not extend to Bitbucket**. | Use inventory, token scopes, resource limits, monitoring, and internal policy. |
| Atlassian Guard policy doesn't block Git source | Rule applies only to Jira/Confluence or narrower product coverage. | Check docs/entitlements; never assume Bitbucket is covered. |
| App reads more repos than intended | Legacy `repository` + broadly privileged principal. | Revoke, switch to narrower identity, run negative tests, audit accessed data. |
| App with "Read PR" still posts comments | API/scope semantics permit commenting. | Inspect exact operations, check real side effects and policies. |
| Bitbucket OAuth client won't narrow scopes per auth request | Scopes live on the consumer; requesting fewer doesn't shrink tokens. | Create a dedicated single-purpose consumer or change auth architecture. |
| Webhook sends events to wrong domain | Unreviewed URL edit or owner change. | Disable hook, audit deliveries/egress, rotate secret, fix endpoint. |
| Receiver reports HMAC mismatch | JSON parsed/re-serialized before hashing, wrong secret, or payload altered. | Hash raw bytes, check header/secret and rotation timing. |
| Valid HMAC yet side effects run twice | HMAC does not block replays/duplicates. | Add idempotency keys and dedup/retry policies. |
| CI logs show partially masked token | Script printed/encoded secret; masking isn't universal. | Revoke/rotate, stop job, clean/restrict artifacts/logs per incident policy. |
| Vendor claims "no storage" yet sends code to LLM | Processing and storage are distinct concepts. | Audit data flows, subprocessors, training clauses, regions, retention. |
| App has security badge yet demands Admin | Badges do not limit API capabilities. | Enforce scope hard gates without exemptions. |
| Revoked OAuth yet vendor retains data | Copies/backups stored prior to revocation. | Invoke contractual deletion, capture retention evidence, follow up legally. |
| App breaks after owner leaves | Auth/ownership tied to personal account. | Migrate to service identity, transfer ownership, set rotation plan. |
| Audit logs miss some API reads | Event coverage does not record every content read. | Combine vendor logs, proxy/network telemetry, scopes, account rights, and CI. |
| App requests extra scopes after update | New feature, permission model, or backend change. | Diff scopes, run sandbox pilot, require re-approval. |

### 21.1. Six-Layer Diagnostic Checklist

1. **Integration type:** workspace app, user OAuth, resource token, webhook, or CI tool?
2. **Identity:** which principal, grants, and how many repos can it access?
3. **Scopes and operations:** legacy/granular, implicit rights, exact API endpoints?
4. **Data path:** which fields reach vendors/AI/logs and for how long?
5. **Controls:** approved domains, HTTPS/HMAC, token expiry, branch/CI protections, product coverage?
6. **Remediation:** what to revoke, rotate, request vendor deletion for, and audit gaps?

Never grant extra Write/Admin just to silence a 401/403 before verifying which permission layer is genuinely required.

## 22. Checklist for Protecting Bitbucket from Over-Privileged Integrations

**Governance and Inventory**

- [ ] Maintain an inventory of Marketplace apps, user OAuth, consumers, tokens, webhooks, and CI pipes.
- [ ] Every integration has a business owner, technical owner, security/data approval, and expiry/review date.
- [ ] Never use workspace-wide admin accounts to issue tokens for single-repo tools.
- [ ] Verified **product coverage** of Atlassian Administration/Guard controls; never assume Jira/Confluence rules cover Bitbucket.
- [ ] Established compensating controls for capabilities unavailable on Bitbucket Cloud or your current plan.

**Scopes and Data**

- [ ] Scopes audited per API operation and principal, including legacy implicit rights.
- [ ] Zero PR/Repo Write or Admin without an approved business case.
- [ ] D0–D3 classified with data-flow maps, outbound domains, regions, and subprocessors.
- [ ] Vendor Privacy & Security/DPA/retention/deletion policies evidenced; badges do not replace review.
- [ ] AI providers excluded from receiving source/secrets out of policy; PR prompts never treated as trusted commands.

**Webhooks, CI, and Runtime**

- [ ] Webhooks enforce HTTPS, secret/HMAC, raw-body verification, event allowlists, and replay/dedup.
- [ ] Receiver/proxy logs stay minimal and never retain raw D2/D3 data indefinitely.
- [ ] Pipeline YAML, pipes, and images reviewed and version/digest-pinned appropriately.
- [ ] Production secrets isolated from unreviewed PR code and unisolated runners.
- [ ] Code Insights/AI outputs never replace deterministic checks, branch restrictions, or merge/deploy gates.
- [ ] Real log/alert sources exist for high-risk egress and API paths.

**Lifecycle and Response**

- [ ] Tokens are single-purpose with expiry/rotation and tested revocation steps.
- [ ] Pilots run negative tests for Read-vs-Write, out-of-scope repos, webhook HMAC/replay, and vendor outages.
- [ ] Scope increases trigger re-evaluation prior to consent.
- [ ] App removals revoke user OAuth/consumers/tokens and disable standalone webhooks.
- [ ] Workflow exists to request **vendor data deletion** post-uninstall while preserving audit records during incidents.
- [ ] Owner-departure and security-incident playbooks maintained with assigned owners.

## 23. Self-Check Questions

**Q1.** If no apps appear in Workspace Installed apps, can you conclude no third-party app reads Bitbucket?  
**Answer:** No. User OAuth authorizations, OAuth consumers, API/access tokens, webhooks, Pipelines scripts/pipes, and IDE tools may still access data.

**Q2.** Does the Bitbucket legacy `repository` scope limit access to the single repo a user is currently viewing?  
**Answer:** No; it can read all repositories for which the authorizing user holds Read access.

**Q3.** Why is legacy `pullrequest:write` dangerous for a notification-only app?  
**Answer:** It allows creating/merging/declining PRs and implicitly includes `repository:write`.

**Q4.** Does granular `write:pullrequest:bitbucket` automatically grant `write:repository:bitbucket`?  
**Answer:** No under the current granular model; inspect operations and scopes separately.

**Q5.** Does `read:pullrequest:bitbucket` guarantee "cannot write anything"?  
**Answer:** Do not infer from the name; Bitbucket docs note this permission allows **commenting** on PRs.

**Q6.** What determines effective access beyond the OAuth scope?  
**Answer:** Principal/app identity, repo/project/workspace permissions, API operations, installation/resource scope, and actual retrieved/stored data.

**Q7.** Does an Atlassian Administration policy blocking managed users from creating API tokens automatically block Bitbucket API tokens?  
**Answer:** No. Bitbucket Cloud docs state this restriction does not extend to Bitbucket.

**Q8.** Does an Atlassian Guard access policy for Jira/Confluence guarantee Git source on Bitbucket is blocked?  
**Answer:** No. Verify product coverage and test on the exact tenant/plan before claiming enforcement.

**Q9.** Can a webhook without OAuth expose PR metadata?  
**Answer:** Yes. Bitbucket actively pushes event payloads to the receiver URL; govern events, payloads, and vendors.

**Q10.** Which header verifies Bitbucket webhooks configured with a secret?  
**Answer:** `X-Hub-Signature`, currently using HMAC SHA-256 over the raw request body.

**Q11.** Does passing HMAC verification stop a receiver from forwarding payloads to subprocessors?  
**Answer:** No. HMAC verifies source and integrity only; egress/retention are governed by policy and implementation.

**Q12.** Why is deduplication needed when receiving webhooks?  
**Answer:** Retries/duplicates can trigger the same side effect repeatedly; HMAC does not prevent replay.

**Q13.** An app says "we don't store source" yet sends diffs to an external LLM—is data safe?  
**Answer:** Not yet. That is still data processing and transfer; audit provider, region, logs, model training, and policy.

**Q14.** Is Marketplace Privacy & Security a mandatory independent audit?  
**Answer:** No. Content is largely partner self-reported; gather deeper evidence for sensitive data or privileges.

**Q15.** Do Forge and the Runs on Atlassian badge guarantee an app cannot misuse granted scopes?  
**Answer:** No. Always inspect scopes, egress, and actual behavior.

**Q16.** Why must a CI Pipe running from an external Docker image also be audited?  
**Answer:** Step code can read source, environment secrets, and call external networks even without a Marketplace app installed.

**Q17.** Does revoking an API token undo commits it already pushed?  
**Answer:** No. Revocation blocks new requests; prior side effects require separate auditing and rollback.

**Q18.** Does uninstalling a workspace app automatically erase PR diffs stored by the vendor?  
**Answer:** Not guaranteed. Request contractual deletion and verify logs/backups/retention.

**Q19.** How should a pilot test out-of-scope repo read restrictions?  
**Answer:** Use **two authorized sandbox repositories**, confirming the principal reads only the scoped repo; never probe unauthorized third-party repos.

**Q20.** When an app holds excess Write scope and shows unexpected access, what is the priority?  
**Answer:** Contain/revoke per incident response, preserve audit logs, assess blast radius and exfiltrated data, rotate exposed secrets, then handle vendor deletion.

## 24. Takeaways

**Controlling third-party applications means securing data paths and execution rights, not merely checking an installed-apps list.** On Bitbucket Cloud, inventory **Marketplace installations, personal OAuth grants, workspace OAuth consumers, API/access tokens, webhooks, Pipelines scripts/pipes, and runners**. Always evaluate **identity + scope + resource + API operation + data path**, including implicit legacy Connect/OAuth rights and granular scope nuances. Classify source/PRs/logs/secrets, send only strictly required fields to vendors, enforce HTTPS/HMAC/egress controls, and minimize tokens and deployment privileges. Above all, **never assume an Atlassian Administration/Guard policy built for Jira/Confluence automatically covers Bitbucket**: verify product coverage and deploy compensating controls where gaps exist. Sound governance follows **approval → pilot with negative tests → monitoring → recertification → revocation → vendor data deletion**; stopping new API calls and purging already-copied data are two separate tasks.

### Official References

- [Atlassian — Bitbucket Cloud apps overview](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-cloud-apps-overview/): installation, consent, Workspace Installed apps, OAuth consumers, and Remove.
- [Atlassian — Revoke App Authorization from a Bitbucket Account](https://support.atlassian.com/bitbucket-cloud/kb/revoke-app-authorization-from-a-bitbucket-account/): revoking personal OAuth grants.
- [Atlassian — Use OAuth on Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-oauth-on-bitbucket-cloud/): Workspace OAuth consumers, callbacks, static scopes, and consumer deletion.
- [Atlassian Developer — Bitbucket Cloud REST API scopes](https://developer.atlassian.com/cloud/bitbucket/bitbucket-cloud-rest-api-scopes/): legacy scope implications and least privilege.
- [Atlassian Developer — Bitbucket Cloud REST API](https://developer.atlassian.com/cloud/bitbucket/rest/): granular/API token scopes, auth methods, and limitations.
- [Atlassian — API tokens](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens/): single-purpose tokens/expiry, **org-level token creation policy does not apply to Bitbucket**.
- [Atlassian — Create an API token](https://support.atlassian.com/bitbucket-cloud/docs/create-an-api-token/): creating scoped Bitbucket tokens and storing secrets.
- [Atlassian — API token permissions](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/): read/write/admin across repository/PR/Pipelines.
- [Atlassian — Manage webhooks](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/): URL, event triggers, secret, `X-Hub-Signature`, and HMAC verification.
- [Atlassian Developer — Migrate Bitbucket Connect apps to Forge](https://developer.atlassian.com/cloud/bitbucket/forge/): cutoff for registering/installing new Connect apps as of 02/02/2026.
- [Atlassian Developer — Forge permissions](https://developer.atlassian.com/platform/forge/manifest-reference/permissions/): granular scopes, external domains, and egress declarations.
- [Atlassian Developer — Privacy and Security tab](https://developer.atlassian.com/platform/marketplace/security-privacy-tab/): partner self-reported data processing/retention/region details.
- [Atlassian Developer — Runs on Atlassian](https://developer.atlassian.com/platform/forge/runs-on-atlassian/): hosted compute/storage, egress controls, and badge limits.
- [Atlassian — Manage your organization's Marketplace and third-party apps](https://support.atlassian.com/security-and-access-policies/docs/manage-your-users-third-party-apps/): site Connected apps/Block user apps; verify Bitbucket coverage.
- [Atlassian — What is an access policy?](https://support.atlassian.com/security-and-access-policies/docs/what-is-an-access-policy/): Jira/Confluence request scope of documented policies.
- [Atlassian — Audit log activities database](https://support.atlassian.com/security-and-access-policies/docs/audit-log-activities-database/): Bitbucket audit event catalog and limitations.
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): protecting secrets in Bitbucket Pipelines.
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): guarding code/branches against excessive write rights.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): maintaining deterministic CI/merge gates alongside third-party integrations.
