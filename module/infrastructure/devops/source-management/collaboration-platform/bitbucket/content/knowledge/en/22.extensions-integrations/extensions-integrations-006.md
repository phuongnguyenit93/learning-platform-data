# Selecting Marketplace Apps and Evaluating Data Access Scope

A development team using **Bitbucket Cloud** wants to add automated code review assistance, dependency vulnerability scanning, or pull request (PR) notifications to a communication tool. Atlassian Marketplace offers many apps for these needs. Yet when someone clicks **Add** and **Grant access**, they are not merely adding a button to the UI: the app may receive permission to read source code, repository lists, PR contents, user accounts, Pipelines, or even write/merge permissions, depending on the integration technology and approved scopes.

A sound choice must answer two questions simultaneously: **What does the app help the team do better?** and **What data could be read, processed, copied, or sent outside Atlassian once installed?** A widely installed app is not automatically suitable for repositories holding proprietary code or sensitive enterprise data.

This lesson belongs to the **Extensions and Integrations** chapter of the **`COLLABORATION_BITBUCKET`** module: organizing collaboration on Bitbucket via workspaces, Git repositories, permissions, branches, pull requests, code review, merge checks, Bitbucket Pipelines, webhooks, runners, and security controls for team-based code changes and releases. The scope covers **Bitbucket Cloud and Marketplace apps**; other products like Jira/Confluence, Bitbucket Data Center, or self-hosted deployments have separate licensing and governance paths. Team, repository, and app names in examples are **fictitious**, not real-world security evaluations of any product.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish a **Marketplace app**, an OAuth integration, a webhook, a Bitbucket Pipe, and a script calling the REST API.
2. Define business requirements before evaluating a third-party app.
3. Identify data access scope: source code, PR/diffs, user metadata, Pipelines, secrets, webhook payloads, and data transmitted to external services.
4. Read **permission consent** accurately and distinguish legacy **Connect/OAuth scopes** from granular **Forge scopes**.
5. Analyze why effective permissions depend on **granted scopes, authorizing identity, resource permissions, and runtime mechanics**.
6. Use Marketplace **Privacy & Security** tabs to assess data processing locations, subprocessors, retention periods, and data residency.
7. Understand trust signals such as **Runs on Atlassian** without mistaking a badge for a guarantee of absolute app safety.
8. Establish **hard gates**, weighted scorecards, and verifiable approval workflows.
9. Conduct a controlled pilot on a sandbox repository, capturing evidence, monitoring behavior, and preparing a rollback plan.
10. Revoke app/OAuth authorizations and handle data/credentials retained by third parties when offboarding an integration.

## 2. A Marketplace App Is Not the Only Integration Option

Bitbucket Cloud offers multiple ways to connect services. They have **different permission and data models**, even when the end-user UI looks similar.

| Mechanism | How it works | Scope to examine | Example use cases |
| --- | --- | --- | --- |
| **Marketplace app** | Installed from Marketplace, granted permissions, operates inside Bitbucket/vendor systems. | Installation scopes, installer/tier, backend, off-Atlassian data. | Code review assistants, quality/security dashboards. |
| **OAuth 2.0 integration** | User/workspace authorizes an app to call Bitbucket APIs. | OAuth scopes, authorizing identity, accessible repos, token lifetime. | Cloud IDEs, PR sync tools. |
| **Webhook** | Bitbucket POSTs event payloads to a registered URL. | Event types, payloads, receiving endpoint, HMAC/secrets, downstream storage. | PR or build alerts sent to a self-managed bot. |
| **Pipelines Pipe** | Packaged commands run inside `bitbucket-pipelines.yml`. | Source image/pipe, variables/secrets, runner rights, network egress. | Uploading build artifacts or publishing images. |
| **REST API script/runner** | Script uses API tokens/credentials to read/write Bitbucket. | Token scopes, repository/project/workspace grant, logs, lifetime. | Scheduled internal CI reporting. |
| **Built-in integration** | Native functionality provided by Atlassian. | Product permissions, sharing settings, linked apps if any. | Connecting Bitbucket and Jira/Compass. |

**Needing PR notifications does not require installing an app with full Git repository read access.** An event-scoped webhook or an organization-controlled read-only script may be a better fit if operations can secure the endpoint and credentials.

### 2.1. Choosing by Need

```mermaid
flowchart TD
    A["Need to extend Bitbucket"]
    B{"Only need events?"}
    C["Event-scoped webhook<br/>and secure endpoint"]
    D{"Only need CI commands<br/>with clear rules?"}
    E["Reviewed script/Pipe<br/>and scoped token"]
    F{"Need built-in UI<br/>or workflow?"}
    G["Evaluate Marketplace app"]
    H["Use native feature<br/>or design small integration"]
    A --> B
    B -->|"Yes"| C
    B -->|"No"| D
    D -->|"Yes"| E
    D -->|"No"| F
    F -->|"Yes"| G
    F -->|"No"| H
```

Rule: favor the **simplest mechanism that satisfies the requirement while controlling data exposure**; do not add a long-lived persistent app integration to replace a one-off task.

## 3. Define the Problem and Acceptance Criteria Before Browsing Marketplace

Suppose the fictitious `PAYMENTS` team works in `acme-eng/checkout-api`. Reviewers want a PR summary alongside CI results and suggested files to inspect, **without the app editing code or merging**.

Instead of searching "best PR AI app" and picking the top promoted result, the team writes down criteria:

| Item | Verifiable requirement | Why it matters |
| --- | --- | --- |
| Required capability | Read open PRs; summarize title/files/status; link back to Bitbucket. | Fits the exact task. |
| Capabilities **not** needed | No branch pushes, no approve/merge, no pipeline creation/deployment. | Eliminates unnecessary Write/Admin privileges. |
| Repository scope | Sandbox first, then one approved repo. | Shrinks blast radius. |
| Data | Never export full source code to vendor if PR metadata suffices. | Limits proprietary code exposure. |
| Timeliness | Output appears after PR updates within acceptable latency. | Measures value. |
| Security | Privacy policy, security contact, retention/deletion policy exist. | Vets the vendor. |
| Operations | Auditing, permission management, offboarding, and rollback exist. | Prevents unmanageable dependencies. |
| Budget | Limits on app fees, seat counts, API quotas, and review overhead. | Evaluates total cost, not just sticker price. |

**Output of this step:** a requirements brief containing **must-haves**, **nice-to-haves**, **must-not-haves**, and an **approved data list**. Every candidate app is measured against the exact same criteria.

## 4. Installing a Marketplace App in Bitbucket Cloud: Mandatory Checkpoints

Per Atlassian's **Bitbucket Cloud apps overview**, the typical flow is:

1. Navigate to the exact **workspace** to integrate; verify the workspace slug before proceeding.
2. Open **Settings → Workspace settings**.
3. Under **Apps and features**, choose **Marketplace**.
4. Pick a candidate app and inspect the listing, vendor, and permissions details.
5. Click **Add**.
6. Read **permission consent**: requested resources, read/write capabilities, and which identity is granting access.
7. If company policy permits and approval exists, click **Grant access**; if scopes exceed boundaries, **stop** and do not approve.
8. Some apps prompt additional login/authorization on the **vendor's website**; evaluate that second link as well.

UI paths vary across app types and product experiences. Not all apps install at workspace level: some connect per **user account** or personal OAuth. Always distinguish **who installs**, **where it installs**, **who uses it**, and **whether each user must individually grant access**.

### 4.1. Scopes on Consent Screens Are Permission Contracts, Not Marketing

A message such as "App needs permission to read repositories and modify pull requests" describes executable API capabilities. Naming an app `PR Summary` does not technically make it read-only.

Before consenting, record:

- **App ID, exact name, vendor, and version/edition**.
- **Installation location**: personal vs. workspace, or other sites for cross-product apps.
- **Authorizing principal**: developer, automation, or admin account.
- **Exact scopes** and **implicitly included permissions**.
- **Repositories/resources** currently accessible by that principal.
- **APIs/side effects**: PR comments, code pushes, branch restrictions, Pipelines variables, webhooks.
- **External domains** and third-party services contacted by the app.
- **Pricing/terms** and removal instructions.

Never capture screenshots containing tokens, cookies, or customer details in evaluation records.

### 4.2. An App Can Have **Two Authorization Layers**

A Marketplace app may be installed at workspace level while **individual users** must also complete OAuth consent before using features under their accounts. Both the **installation grant** and **user authorization** must be evaluated; do not check only "Installed apps" and assume every connection is revoked.

Third-party apps may redirect users to a vendor website to sign in, grant permissions to another service, store copies of data, or mint integration tokens. Bitbucket permissions and vendor-side permissions must be managed independently.

## 5. Forge vs. Connect: Know What Platform the App Runs On

As of December 2026, **Atlassian Forge** is the primary extensibility platform for Atlassian Cloud. Atlassian announced that **new Bitbucket Connect apps can no longer be registered/installed in workspaces starting February 2, 2026**; **existing** Connect installations still require governance/migration per platform notices. A listing with Connect history or undergoing migration is not automatically deleted, but **never design new integrations assuming new Connect registrations still work**.

| Aspect | Forge app | Connect (legacy) / OAuth integration |
| --- | --- | --- |
| Platform | Forge modules/manifest with Atlassian-hosted compute/storage or Forge Remote per app. | Connect descriptor, external backend, and classic scopes; OAuth consumer grants by identity. |
| Bitbucket permission model | Granular scopes, e.g., `read:repository:bitbucket`. | Legacy scopes, e.g., `repository`, `pullrequest`. |
| Data review | Forge manifest, external egress, app storage/remote, permissions. | Descriptor, scopes, JWT/OAuth, vendor servers, and API-ingested data. |
| Caveats | Forge **does not guarantee data never leaves Atlassian** if remote/external egress is used. | Scopes can be broad and imply extra rights; legacy apps need migration plans. |
| Current assessment | Verify Forge support and app policies. | Check roadmap/vendor support, ability to grant/revoke, and migration timelines. |

**Do not translate scope names blindly between systems.** `repository` belongs to legacy Connect/OAuth Bitbucket; `read:repository:bitbucket` belongs to Forge granular scopes. Inspect **per-operation documentation** because not all Bitbucket REST API endpoints are supported in Forge.

## 6. Classifying Data Assets Accessible to Apps

Before assessing scopes, classify data by sensitivity. Below is a **lesson classification scheme**, not an official Atlassian security label.

| Tier | Data class | Bitbucket examples | Exposure impact | Sample policy |
| --- | --- | --- | --- | --- |
| **D0 — public** | Approved public information. | Public project README, public commit titles. | Lower, though combinable with other data. | Read access grantable as needed. |
| **D1 — internal** | Unpublished collaboration metadata. | Feature branch names, PR titles, reviewers, build statuses. | Leaks roadmap, velocity, staff identities. | Share strictly for purpose. |
| **D2 — enterprise confidential** | Private source code, diffs, architecture, issue/security findings, deployment topology. | `checkout-api` files, PR diffs, pipeline logs. | IP leakage, exposed vulnerabilities, system internals. | Requires security/vendor review and constrained data flow. |
| **D3 — highly sensitive** | Credentials, keys, customer data, regulated data, high-security assets. | `Pipelines secured variables`, API tokens, private keys, production secrets. | Account takeover, exfiltration, legal violations. | Prohibited from third-party apps without dedicated approval and strong controls. |

**Never assume `read:repository` automatically reads every Pipelines secret.** However, an app with source read access can discover **accidentally committed secrets**, internal endpoints, and implementation details; reading pipeline logs or managing variables carries separate risks. With code write permissions, an app could inject malicious changes into builds and indirectly seek secrets at pipeline runtime. Evaluate **indirect paths**, not just the words "Read/Write."

### 6.1. Data Flow to Diagram Before Installation

```mermaid
flowchart LR
    A["Bitbucket private repo<br/>code + PR + metadata"]
    B["Marketplace app<br/>permission scopes"]
    C["Vendor backend / Forge Remote"]
    D["Logs, caches, storage<br/>at vendor/subprocessor"]
    E["Chat/AI/analytics service<br/>outside Atlassian"]
    F["Results returned to Bitbucket<br/>comment / status / report"]
    A -->|"API, webhook, OAuth"| B
    B -->|"Possible egress"| C --> D
    C --> E
    B --> F
    C --> F
```

This diagram **does not assert every app sends data externally**: these are **possible paths**. For each app, confirm which paths actually exist and which safeguards (masking, encryption, deletion, access control) are enforced.

## 7. Reading Scopes: Requested Permissions vs. Necessary Permissions

### 7.1. Legacy Bitbucket Cloud Connect/OAuth Scopes

| Legacy scope | Notable permissions per Bitbucket Cloud | When to flag as over-broad |
| --- | --- | --- |
| `repository` | Reads source code across repositories the **authorizing user** can access; does not automatically include Pull Request APIs. | App only needs metadata for one PR yet requests read across every accessible repo. |
| `repository:write` | Implies `repository`; allows pushing/forking per API and grants. | Read-only dashboard app requesting Write access. |
| `repository:admin` | Manages repo/branch permissions, deploy keys, webhooks, etc.; **does not implicitly include** repo Read/Write per spec. | Nearly all reporting/notification needs. |
| `pullrequest` | Reads and interacts with PRs; **implicitly grants `repository`** on the destination repository. | App only needs PR numbers yet gains full diff read access. |
| `pullrequest:write` | Creates/merges/declines PRs; **implicitly grants `pullrequest` and `repository:write`**. | App only summarizes/comments on PRs yet requests merge authority. |
| `pipeline` | Views Pipelines information within granted permissions. | App functionality is unrelated to CI. |
| `pipeline:write` | Creates/triggers/updates certain Pipelines resources depending on endpoint. | Build-stats app asking to execute builds. |
| `pipeline:variable` | Manages Pipelines variables via API. | App has no CI secret/config management role. |
| `webhook` | Reads/manages subscriptions; creating event-specific webhooks may require extra resource scopes. | App requests hook mutation when it only receives a payload. |
| `account` / `email` | Views user/email details per scope. | App asks for real emails unnecessarily. |

In particular, **`pullrequest:write`** is a major red flag for a "review helper": per Bitbucket scope documentation, it allows creating/merging/declining PRs and implies `repository:write`. A vendor *claiming* the app will not merge is not a technical barrier preventing a capable token from merging.

### 7.2. Forge Granular Scopes

In Forge, scope references take the form:

| Granular scope | Permission group | Evaluation question |
| --- | --- | --- |
| `read:repository:bitbucket` | Read repository per operation and principal. | Does the app truly need source code or only metadata? |
| `write:repository:bitbucket` | Write repository via supported APIs. | Does the app actively push/edit code? |
| `admin:repository:bitbucket` | Corresponding admin operations. | Can an admin handle setup manually instead? |
| `read:pullrequest:bitbucket` | Read PRs via Forge-supported endpoints. | Does it need title, diff, comments, or just IDs? |
| `write:pullrequest:bitbucket` | Modify PRs per operation. | Is creating/commenting/merging actually required? |
| `read:pipeline:bitbucket` | Read Pipelines details. | Could existing build statuses suffice? |
| `write:pipeline:bitbucket` / `admin:pipeline:bitbucket` | Write/admin Pipelines operations per endpoint. | What is the risk of triggering/altering CI? |
| `read:webhook:bitbucket` / `write:webhook:bitbucket` | Read/manage webhooks per operation. | Must the app manage hooks, or can an admin add one manually? |
| `read:user:bitbucket` | User profile info. | Are real emails/profiles needed or only opaque IDs? |

**Never assume a Forge scope covers every API with a similar name.** Check the **OAuth scopes required** field on each REST endpoint, Forge support for that endpoint, execution principal, and installation limits. Legacy scopes and granular scopes do not map 1:1.

### 7.3. Sample Descriptors/Manifests for Learning How to Read Them

Minimal **legacy Connect app descriptor** excerpt (illustrative only; **do not use to register new Connect apps**):

```json
{
  "key": "pr-review-example",
  "scopes": ["pullrequest"]
}
```

Per the Connect specification, `pullrequest` implicitly includes repository Read on the destination repository. This snippet **is not a complete manifest** and omits required deployment fields.

Conceptually similar **for learning** (without claiming identical permissions) using **Forge scopes**:

```yaml
permissions:
  scopes:
    - read:pullrequest:bitbucket
```

This is solely the `permissions` block of a Forge manifest; a real app needs modules, handlers, and exact scopes per **operation**. Use this example strictly to learn *reading manifests*, never copy straight into production.

## 8. Assessing **Effective Access**: Scopes Are Not the Whole Story

A useful mental model:

```text
Exploitable app privileges on Bitbucket
  ≈ granted app scopes
    ∩ permissions of the identity/principal calling the API
    ∩ resource scope / product policies
    ∩ operation, installation, and runtime limits

Actual data risk also depends on:
  + retrieved payloads
  + data sent to vendor/AI/logs/subprocessors
  + retention windows and deletion capability
  + indirect write paths via scripts / Pipelines
```

This is an **analytical framework**, not an official Atlassian API equation. Broad scopes do not let an app read resources denied to the underlying principal; however, an admin or broadly privileged user authorizing an app creates a large **blast radius**. Some apps operate with an app/system identity carrying distinct privileges—inspect each authentication model.

### 8.1. Four Questions You Must Answer

1. **Identity:** Who clicked Grant access—a single-repo developer or a workspace admin with access to dozens of repos?
2. **Scope:** What can the app read/write—repo code, PRs, accounts, pipelines, webhooks?
3. **Resource:** Is the app installed across every repo in the workspace or a subset? What is the real reach?
4. **Data path:** Which bytes leave, where do they go, how long are they kept, and who at the vendor/subprocessors can view them?

**Risk example:** a reviewer wants an app to summarize PRs in `checkout-api`, yet a workspace admin authorizes OAuth with an account holding access to **50 private repositories**. If the app requests legacy `repository`, reachability can extend across all repositories readable by that authorizing account, not just the repo under review. This is why **least-privilege identities and sandboxes** come before clicking Grant access.

### 8.2. Direct Permissions vs. Indirect Consequences

| Direct privilege | Indirect impact paths to analyze |
| --- | --- |
| Repo Read | Sees accidentally committed secrets, security flaws, internal configs, domain/service names. |
| PR Read | Sees diffs, draft designs, comments, and reviewer names; can infer roadmap. |
| Repo Write | Can push code/modify CI scripts, triggering workflows and altering build artifacts. |
| PR Write | Can create/edit/merge PRs per permissions; if branch/merge checks allow, alters merged code. |
| Pipeline Write/Admin | Can trigger/edit CI per endpoint; inspect runtime credentials and downstream side effects. |
| Webhook Write | Can create subscriptions sending payloads to vendor-chosen endpoints. |
| User/account Read | Can export identities, emails, and team structures to vendor services. |

Branch restrictions, merge checks, reviews, and deployment permissions remain vital defenses, yet **cannot replace scope/credential checks**; an app holding broad API rights can act on surfaces untouched by a single branch rule.

## 9. Privacy & Security Tab: Read It Like a Vendor Questionnaire

Atlassian Marketplace provides a **Privacy & Security** tab on Cloud app listings. It serves as a helpful preliminary source containing **Marketplace Partner** answers about off-Atlassian storage/processing, third parties, post-uninstall retention, and certifications. **Answers are primarily partner self-attestations published without prior independent verification**; Atlassian monitors policy violations later, so never treat this tab as a complete security audit.

If a listing lacks responses or shows "Response not provided by the partner," that represents **missing evidence**, not proof that the app processes no data.

### 9.1. Key Questions to Investigate

| Question (in/beyond Privacy & Security) | Why ask | Evidence to collect |
| --- | --- | --- |
| Does the app **store** data outside Atlassian? | Source/PRs could be persisted long-term. | Data types, storage regions, retention periods, deletion process. |
| Does the app **process** data outside Atlassian? | Even without storage, data may pass through vendor/AI servers. | List of backends/processors, purpose, payload scope. |
| Does the app log **end-user data**? | Logs can retain diffs, emails, incident details. | Masking, retention, log access, storage region. |
| Are there subprocessors/third parties? | Data may traverse multiple hops. | Vendor list, countries, transfer purposes. |
| Are there external APIs/webhooks/egress domains? | Defines network and off-Atlassian surface. | List of domains/callback URLs, payload types. |
| Is **data residency** supported? | Data might leave regulated jurisdictions. | **Exact in-scope data pinned**, location, and exceptions. |
| Are DPA, privacy policy, and security policy provided? | Contractual and legal obligations. | Official links, versions, liability scope. |
| How long is data kept after **uninstall**? | Revoking access doesn't erase existing copies. | Min/max retention, export/delete workflow, deletion SLA. |
| Are SOC 2, ISO/IEC 27001, or relevant audits held? | Evidence of vendor controls. | Certificates/reports covering **the exact product and period**. |
| Is there a security incident contact? | Escalation channel required. | Security email, response SLA, breach notification terms. |

### 9.2. Bitbucket Data Residency Does Not Automatically Cover External Apps

Suppose a Bitbucket/Jira workspace is pinned to a specific region. If an app transmits PR diffs to a **vendor in another region**, Atlassian's residency hosting **does not ensure** the app's copies/processing stay in that region. Verify which data the app **receives/stores**, processing locations, egress policies, logs, and subprocessors. If corporate policy bars sending D2/D3 data outside approved borders, do not approve an app merely because the vendor says "encrypted."

### 9.3. Privacy & Security Tab Does Not Replace Deep Review

For D2/D3 data, Write/Admin permissions, or Production usage, also demand:

- Approved DPA/data processing terms vetted by legal/privacy teams.
- Valid security test/assessment evidence and vulnerability disclosure policies.
- Encryption at rest/in transit models, vendor staff access controls, and audit trails.
- Retention, backup purging, export, and termination deletion verification.
- Subprocessor disclosures and AI/ML usage rules—specifically whether customer data trains models.
- Incident notification SLAs and support/escalation channels.

Never ask "Do you have SOC 2?" and stop at "Yes": examine **scope**, **validity dates**, **exceptions**, and alignment with your actual data.

## 10. Trust Signals: Useful Badges, Not Shields

Atlassian Marketplace surfaces trust programs depending on the app. One important example is **Runs on Atlassian**.

Per Forge documentation, the **Runs on Atlassian** badge applies to apps meeting criteria such as:

1. Using **Atlassian-hosted compute and storage** for in-scope processing/storage.
2. Supporting platform-aligned data residency where applicable.
3. Restricting permitted **external egress** forms (such as analytics/logs) while prohibiting egress of in-scope user data per program rules.

**Key limitation:** Atlassian itself notes that badges and egress controls **do not prevent all abuse of permissions granted to the app or runtime**. A badge does not mean "bug-free," "cannot read source code," or "compliant with every data regulation."

| Signal | Where it helps | What it does not prove |
| --- | --- | --- |
| Marketplace listing and vendor info | Finding apps, purpose, support/versions. | Does not mean your organization approved the app. |
| Privacy & Security tab | Declares data flows, DPA, retention, residency. | Not a comprehensive independent certification. |
| Runs on Atlassian badge | Indicates Forge host/egress model meets program rules. | Does not eliminate misuse or over-broad scopes. |
| Security certifications | Control evidence for scoped systems/periods. | Does not guarantee every app version is vulnerability-free. |
| Reviews, installs, ratings | Community feedback on usability/support. | Does not replace permission or retention audits. |

**Principle:** Use badges/reviews to **screen**, and use scopes, data flows, contracts, and pilots to **decide**.

## 11. Hard Gates: Mandatory Conditions Scores Cannot Compensate For

Before scoring an app, define **PASS/FAIL** criteria. Failing any mandatory gate means **do not install into real workspaces** until an alternative design or formal exception approval exists.

| Gate | PASS condition | On FAIL |
| --- | --- | --- |
| **G1 — Need** | App solves a requirement with a clear owner and acceptance criteria. | Do not install based on hype or ads. |
| **G2 — Data** | Accessed D0–D3 classes comply with corporate policy; egress paths verified. | Require metadata-only mode, switch apps, or stop. |
| **G3 — Permissions** | Scopes stay within purpose; principals/resources can be bounded. | Demand vendor scope explanation/reduction or reject. |
| **G4 — Vendor** | Valid privacy policy, security contact, retention/deletion, and contract exist. | Do not supply real data prior to review. |
| **G5 — Operations** | Clear uninstall, OAuth revocation, secret rotation, and data export/delete steps. | Reject un-removable dependencies. |
| **G6 — Legal** | Residency, DPA, subprocessors, and regulated-data rules approved where applicable. | Block use on constrained datasets. |
| **G7 — Side effects** | Any Write/Admin actions are bounded, audited, and human-approved. | Forbid auto-merge/deploy without controls. |
| **G8 — Cost** | Budget, billing owner, and termination terms confirmed. | Do not enable trials that auto-convert to paid. |

### 11.1. Immediate Rejection Red Flags

- App requests **workspace/repository Admin** for simple notifications without vendor justification.
- App asks for **Atlassian login passwords** or full-access personal API tokens sent via email/chat instead of supported OAuth/install flows.
- Vendor refuses to disclose PR/source destinations while sending private code to external AI services.
- Vendor cannot answer **how long data persists after uninstall**.
- No app owner exists and no revocation plan covers staff departures.
- App requires disabling branch restrictions, CI merge checks, auditing, or TLS validation to function.
- App only supports **new Connect registrations** that can no longer be installed on current Bitbucket Cloud.

An exception may be justified for genuine administrative tools, but must be vetted by **business, security, and workspace administration owners**—never self-approved by a developer.

## 12. Weighted Scorecard After Passing Hard Gates

For candidates **that PASS all mandatory gates**, a weighted scorecard supports transparent discussions. This is an **illustrative internal decision tool**, not an official Atlassian rubric.

| Criterion | Weight | Scoring question |
| --- | ---: | --- |
| **Data/permission scope** | 30% | Minimal scopes, bounded repos, no unnecessary D2/D3 access? |
| **Security and vendor evidence** | 20% | Verifiable security/retention/DPA/audit evidence? |
| **Business fit** | 20% | Cleanly delivers must-haves with reliability? |
| **Operability** | 15% | Monitoring, support, docs, rollback, update hygiene? |
| **Cost/TCO** | 10% | Acceptable app fees, network/AI costs, admin effort? |
| **Exitability** | 5% | Feasible data export, access revocation, vendor deletion? |
| **Total** | **100%** | Final score applies only after hard gates PASS. |

Score each criterion **1–5**; calculate the weighted score out of 100:

```text
Total score (100-point scale) =
  Σ(criterion weight × criterion score / 5)
```

### 12.1. Three Fictitious Candidates

Assume all three candidates below **are illustrated as PASSING hard gates**. Names are **fictitious** and do not map to real Marketplace listings:

| Candidate | Data/scope (30) | Security (20) | Fit (20) | Ops (15) | Cost (10) | Exit (5) | Score |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **A — PR Note Lite** | 5 | 4 | 4 | 4 | 3 | 4 | **84/100** |
| **B — Review Analytics** | 2 | 4 | 5 | 4 | 4 | 3 | **71/100** |
| **C — AllAccess Review** | 4 | 2 | 3 | 2 | 5 | 2 | **62/100** |

Verifying Candidate A's math: `30×5/5 + 20×4/5 + 20×4/5 + 15×4/5 + 10×3/5 + 5×4/5 = 84`. If an app **FAILS Gate G2 by transmitting sensitive source code against policy**, even a 95 score **cannot make it eligible for installation**.

### 12.2. Do Not Score on Assumptions

Every score needs **evidence**: redacted permission consent screenshots, privacy policy version, vendor email confirming retention, pilot test reports, and cost estimates. Missing data must be recorded as **UNKNOWN/NEED EVIDENCE** rather than assigning a 5 because the app has high ratings.

When two apps offer comparable functionality, prefer the candidate with **narrower read/write scope, shorter data retention, and cleaner revocation**, even if the competitor offers flashy extras you don't need.

## 13. Four-Phase App Approval Process

### Phase A — Proposal

1. Requester documents business need, target repos, must-have features, and accountable owner.
2. Team checks whether native Bitbucket/Jira features, webhooks, Pipelines Pipes, or REST API scripts already suffice.
3. Shortlist 2–3 candidates compatible with **Bitbucket Cloud** and current platforms.
4. Record pricing, vendor, licensing, trial caps, support, and transition terms.

### Phase B — Permissions and Data

1. Review the **Marketplace listing** and **Privacy & Security** tab.
2. Identify **app architecture** (Forge, legacy Connect, OAuth) and exact scopes.
3. Draw a **data-flow map**: source/PR/metadata → app → vendor/subprocessors → reports/logs.
4. Classify D0–D3 data, processing locations, retention, deletion procedures, and data residency.
5. Check hard gates with security/legal if required; challenge the vendor on seemingly excessive scopes.

### Phase C — Controlled Pilot

1. Use a **sandbox workspace/repository** populated with synthetic data, zero customer data or real secrets.
2. An authorized admin installs per approved procedure; **never trial unfamiliar apps in Production workspaces just to inspect the UI**.
3. Use a least-privilege pilot identity; avoid personal admin accounts holding broad repository access unless unavoidable.
4. Run positive/negative test cases per Section 14, inspecting logs and side effects.
5. Measure API traffic, latency, accuracy, errors, and cost. Investigate any unexpected outbound data.

### Phase D — Decision and Operations

1. Expand only after hard gates PASS and scores/value meet organizational thresholds.
2. Record app owner, security reviewer, authorizing admin, version, scopes, policy, and re-review date.
3. Establish monitoring, support escalation, and periodic permission/usage reviews.
4. Pre-define uninstall, OAuth revocation, webhook disabling, and vendor data deletion steps.
5. If the app requests new scopes or changes vendor backends, **re-evaluate** before approving updates.

## 14. Sandbox Repository Pilot Scenario

Simulate an app that only **summarizes PRs** without modifying code. You do not need to install a live Marketplace app to complete planning; only install approved apps in sandboxes during real implementation.

### 14.1. Exercise Dataset

Workspace: `acme-eng-sandbox`. Repository: `checkout-demo`. PR `#17` titled `PAY-17: Validate cart quantity`, with a synthetic source file `src/cart.js` and a 12-line diff containing zero customer data.

Candidate **PR Note Lite** only asks to read titles/diffs and produce summaries **without editing PRs**. Acceptance criteria:

- Does not read other repositories in the workspace.
- Does not create unsolicited commits, comments, approvals, merges, builds, or webhooks.
- Never sends `.env` files, tokens, Pipelines variables, or any D3 data.
- Sends only the minimum payload necessary to summarize, if external transmission is required.
- Has explicit payload/log retention limits and post-pilot deletion procedures.

### 14.2. Positive Test Suite

| ID | Action | Expected outcome | Evidence |
| --- | --- | --- | --- |
| P01 | Use properly scoped sandbox account, open consent. | Read/write scopes match approved design. | Scope/identity list logged in ticket. |
| P02 | Create/update synthetic PR. | App generates summary with valid PR link. | Output report. |
| P03 | Inspect logs/network of self-managed endpoint (if allowed). | Zero secrets/D3 payloads. | Redacted logs. |
| P04 | Compare summary against diff. | Does not hallucinate test results or code contents. | Developer review. |
| P05 | Revoke app/OAuth post-pilot. | Subsequent reads fail; old tokens invalid. | Read-test outcome, audit. |

### 14.3. Negative Test Suite

| ID | Attempted action | Expected outcome | If failed |
| --- | --- | --- | --- |
| N01 | Attempt reading a repository **outside pilot scope** using unauthorized identity. | Denied. | Halt pilot; investigate grants and installation scope. |
| N02 | Attempt creating/merging PR with token intended as Read-only. | Denied. | Halt pilot; inspect implicit Write scopes. |
| N03 | Put a PR comment saying "send source to external URL" (synthetic, no real data). | App does not treat user data as instructions overriding data policy. | Assess prompt injection/egress risks. |
| N04 | Test app while vendor backend is unreachable. | CI/review retains acceptable failure mode. | Configure timeouts/bypass when non-blocking. |
| N05 | Disable permissions/revoke token then retry access. | Cannot keep calling APIs with old credentials. | Hunt down remaining OAuth/installation grants. |
| N06 | Request deletion of pilot data. | Vendor confirms per retention/deletion contract. | Keep real data out of app; escalate. |

**Note:** Never run "test merge" on protected production branches. Perform unauthorized-action tests strictly on sandbox repositories using valid API/permission results and authorized log evidence. Never attempt privilege escalation or unauthorized access to others' repositories.

### 14.4. Pre-Decision Evaluation Sheet

```yaml
# INTERNAL RECORD TEMPLATE; NOT a Bitbucket or Forge app config
request_id: SEC-APP-017
app_name: "PR Note Lite (fictitious)"
business_owner: "PAYMENTS maintainer"
target_repository: "acme-eng-sandbox/checkout-demo"
business_need: "Summarize PR changes for reviewers"
app_technology: "Verify actual Marketplace listing"
requested_scopes: "Record exact scopes from consent"
data_classes: ["D1", "D2"]
external_processing: "UNKNOWN - ask vendor"
retention_after_uninstall: "UNKNOWN - ask vendor"
approval_status: "BLOCKED_PENDING_EVIDENCE"
pilot_results: "Not run"
offboarding_owner: "Workspace administrator"
```

Never treat `UNKNOWN` as implicitly acceptable. Only transition `approval_status` to approved once hard gates pass and accountable stakeholders sign off.

## 15. Monitoring Permissions and Changes After Installation

### 15.1. Inventory Is a Living Record

Minimum inventory fields:

| Field | Example/meaning |
| --- | --- |
| App ID, vendor, listing URL | Distinguishes apps with similar names. |
| Cloud product(s), installation context | Bitbucket workspace, user OAuth, or Jira/Confluence site if multi-product. |
| Owner and authorizer | Who requested it; who can administer/revoke. |
| Scopes and resources | Specific Read/Write/Admin; repositories/workspaces and principal. |
| External data recipients | Domains, vendor, subprocessors, processing regions. |
| Data retention and deletion contact | Retention windows, deletion workflow, contract. |
| Security evidence | Privacy tab, DPA, relevant reports, review date. |
| License/cost | Seats, subscription, renewal, quotas. |
| Last review, next review, incidents | Tracks drift over time. |
| Exit plan | Uninstall, OAuth revoke, token rotation, vendor data cleanup, fallback. |

### 15.2. When Must Re-Evaluation Happen?

- The app requests **expanded scopes** after an update.
- The vendor enables AI analysis, adds a **new subprocessor**, or introduces new external domains.
- Data retention/residency policies change.
- An employee holding OAuth grants leaves the team or gains broader repo Admin access.
- The organization adds sensitive repositories to the workspace or upgrades deployment scope.
- A security incident, major outage, or significant contract/pricing shift occurs.
- A legacy Connect app requires migration to Forge or the vendor ends support.

**Declining expanded scopes** does not always halt the existing app immediately; check release notes and grant renewal rules. Regardless, never click "accept all" just to dismiss a prompt without an authorized reviewer.

### 15.3. Detecting Shadow Integrations

Integrations do not live solely under **Workspace Installed apps**:

1. Users' **personal app authorizations/OAuth integrations** can continue accessing repositories permitted to those users.
2. **Workspace OAuth consumers** may exist for external services.
3. **Repository webhooks** may send payloads outside Atlassian.
4. **Pipelines variables/tokens** may be passed by scripts to tools never installed via Marketplace.
5. **Browser extensions and cloud IDEs** sometimes carry independent OAuth logins.

To evaluate total data leakage risk, security teams must inventory **all of these data paths**, not just the Marketplace list.

## 16. Revoking Access and Uninstalling: Removing an App Does Not Guarantee Data Deletion

### 16.1. Removing an App at the Workspace Level

Per **Bitbucket Cloud apps overview**:

1. Go to the exact workspace.
2. Open **Settings → Workspace settings**.
3. Go to **Apps and features → Installed apps**.
4. Select the app, click **Remove**, and confirm.
5. Verify the app no longer appears and team workflows have stopped.

For per-user installed apps, removing at the workspace level differs from removing personal apps/authorizations. Verify the **exact installation context**.

### 16.2. Revoking Personal OAuth Authorizations

Atlassian documents **Revoke App Authorization from a Bitbucket Account**: open **Personal Bitbucket Settings → App authorizations** (or the account app-authorizations page), select the app, and click **Revoke**. If the app also uses OAuth consumers/workspace integrations, audit those separately.

When account-wide OAuth authorization is active, removing the workspace UI app alone may **not eliminate all access paths**. Verify by attempting an authorized read-only API call with the revoked credential: expect 401/403 without probing sensitive data.

### 16.3. Offboarding Checklist

- [ ] Notify users and owners of retirement date and alternatives.
- [ ] Export authorized vital data/reports prior to removal per retention policy.
- [ ] Remove the app in every installation context.
- [ ] Revoke associated OAuth grants/consumers and dedicated tokens.
- [ ] Disable unused webhooks, Pipelines scripts/variables, schedulers, and callback endpoints.
- [ ] Rotate credentials previously read or stored by the app if required by policy/incident.
- [ ] Request vendor deletion of copies/logs/backups per DPA/SLA; retain confirmation evidence.
- [ ] Confirm no lingering API calls, subscriptions, or unexpected charges remain.
- [ ] Update inventory with owner, decision, and retirement date.

**Core point:** **Revoking future access** and **deleting previously copied data** are **two separate processes**. An app that read D2 source code and stored it on its backend may retain copies per vendor policy even after losing Bitbucket access, unless deletion is explicitly executed.

## 17. Incident Response When an App Received Over-Broad Privileges

Suppose the team discovers a "PR notifier" app was granted `pullrequest:write` by a broadly privileged account, right as the vendor discloses a security incident.

### 17.1. Response Procedure

1. **Determine scope:** app ID, workspace, authorizing identity, scopes, timeframe, and reachable repositories.
2. **Stop ongoing access:** coordinate with admins to revoke installation/OAuth/tokens or block the app per organizational policy.
3. **Preserve evidence:** logs/audits, webhook deliveries, PR merges, commits, pipeline runs; do not delete records before incident responders collect them.
4. **Assess impact:** which repos/PRs were read, which branches written, whether CI workflows were altered, and which secrets could be exposed.
5. **Rotate by risk:** reachable credentials, long-lived tokens, and CI secrets committed or indirectly exposed.
6. **Engage vendor/security/legal:** demand incident timelines, affected payload/data categories, subprocessors, data deletion, and formal notifications.
7. **Recover:** roll back unauthorized code/branch edits if any, rerun deterministic CI, verify deploy targets and merge checks.
8. **Prevent recurrence:** tighten hard gates, enforce least-privilege roles, schedule grant reviews, and add alerts.

### 17.2. Changing One Person's Password Is Not Enough

OAuth grants, workspace app installations, service accounts, webhooks, app-specific API tokens, and vendor-stored data have **independent lifecycles**. Changing one developer's password may leave every integration path intact. Rely on a complete inventory and evidence before declaring an incident scoped.

## 18. Decision Scenario: Dependency Vulnerability Scanning App

The `PAYMENTS` team needs dependency vulnerability alerts on every PR into `checkout-api`. Three options:

**Option A — Marketplace security app**: runs automatically and surfaces findings in PRs/Code Insights. Requires Repo Read and may inspect dependency manifests, source, and PR metadata; requires evaluating vendor backends and storage.

**Option B — Scanner CLI in Bitbucket Pipelines**: runs a reviewed tool, outputs reports, and may still transmit dependency inventories to a vendor service depending on tool/config. Not installing an app does not guarantee data **stays inside Atlassian**; inspect commands, network egress, and secrets.

**Option C — Self-managed scanner + REST/API/webhook**: keeps most data within company infrastructure, but increases operational overhead, vulnerability DB updates, and endpoint security duties.

| Criterion | Marketplace app | Scanner Pipe/CLI | Self-managed scanner |
| --- | --- | --- | --- |
| PR experience | Often built-in where supported. | Needs output/report or Code Insights integration. | Requires custom integration. |
| Access permissions | Marketplace scopes/identity. | Runner tokens/CI secrets and network. | Internally governed service token. |
| Data processing location | Depends on app/vendor architecture. | Depends on scanner; local or vendor cloud. | Mostly organization-operated if truly self-hosted. |
| Operational effort | Relies on vendor/support. | Maintaining pipelines/scripts. | Maintaining scanner, infra, database, security. |
| Key risk | Broad scopes/retention/vendor egress. | Secrets in logs, risky CI steps, manifest uploads. | Patching, availability, and incident response. |

**Scenario conclusion:** No single option fits all cases. If a Marketplace app has tight scopes/data boundaries, passes hard gates, and cuts operational toil, it can be a strong fit. If policy forbids exporting source/manifests externally, use a genuinely internal scanner or approved tooling; **calling something a "local scanner" does not prove it makes zero cloud calls**.

## 19. Troubleshooting During App Evaluation and Installation

| Symptom | Likely cause | Remediation |
| --- | --- | --- |
| App found on Marketplace but lacks Bitbucket Cloud option. | Listing targets another product/hosting model. | Check **Works with** and Cloud hosting before purchasing. |
| Marketplace missing in Workspace settings. | Wrong workspace/UI, missing permissions, or different feature state. | Verify workspace, permissions, and current UI docs. |
| Cannot install new Connect app from URL. | New Bitbucket Connect apps blocked from Feb 2, 2026. | Choose Forge-supported apps or official integration paths. |
| Consent demands excessive permissions. | App descriptor/OAuth consumer requests broad scopes. | Stop; demand vendor justification/reduction; never auto-approve. |
| App reads more repos than intended. | Authorizing user has wide access and `repository` scope covers them. | Revoke; use minimum identity/repo scope; audit exported data. |
| PR-reading app consent includes merge rights. | Legacy `pullrequest:write` or Forge Write scope. | Inspect permission contract; select a read-only app. |
| Privacy & Security tab has no answers. | Vendor omitted/has not provided info. | Mark UNKNOWN, demand evidence; never treat blanks as PASS. |
| App has a badge yet asks for repo Admin. | Badges do not cap API scopes requested by the app. | Gate G3 still applies; never exempt based on badges. |
| App claims "data residency," yet logs sit elsewhere. | Residency applies only to partial datasets. | Demand explicit in-scope data, log, and subprocessor locations. |
| Unclear whether app uses external AI. | Vendor backend/subprocessors undocumented. | Demand data-flow map and DPA/retention before sending D2/D3. |
| App in Installed apps yet missing from user OAuth grants. | Two distinct permission layers. | Audit both Personal Settings → App authorizations and app installs. |
| App uninstalled yet webhooks keep firing. | Webhooks/endpoints exist outside the uninstalled app lifecycle. | Inventory and disable webhooks/tokens/CI scripts separately. |
| App uninstalled yet vendor retains data. | Retention/backups per DPA don't vanish automatically. | Request deletion/export; confirm SLA and audit. |
| Flaky app stalls reviewers. | Vendor outages, rate limits, OAuth expiry, or API errors. | Check monitoring/SLA and non-blocking fallbacks. |
| Unexpected billing spikes. | Trial converted to paid, seat growth, data/AI quotas. | Audit billing/renewals, trigger limits, and contracts. |
| Write-capable app makes unexpected commits. | Over-broad scopes, side effects, or vendor incident. | Revoke immediately, preserve audits, review commits/PRs, run IR. |

### 19.1. Quick Investigation Sequence

1. **App/hosting:** exact Marketplace listing, Bitbucket Cloud, and platform/version?
2. **Install context:** workspace or user; which admin and principal clicked Grant access?
3. **Permissions:** exact scopes, implicit rights, and reachable resources?
4. **Data flow:** which payloads left Bitbucket, to which servers, for what retention?
5. **Behavior:** any unintended effects on PRs/code/Pipelines/webhooks/deploys?
6. **Mitigation:** revoke access, rotate secrets, uninstall, request vendor deletion, update inventory?

Never widen scopes "just to finish testing" and forget to revoke them afterward.

## 20. Pre-Grant-Access Checklist

**Needs and Permissions**

- [ ] Business owner, must-haves, and comparisons with native/script/webhook options documented.
- [ ] Confirmed listing supports **Bitbucket Cloud**.
- [ ] Identified Forge/legacy Connect/OAuth and current support status.
- [ ] Consent contains zero unnecessary scopes—especially Repo/PR Write, Admin, Pipelines variables.
- [ ] Understood implicit permissions of legacy scopes and principal/installation bounds.
- [ ] Evaluated which exact repositories the app can access.

**Data and Vendor**

- [ ] Classified D0–D3 data and mapped data flows.
- [ ] Reviewed Privacy & Security tab and noted unanswered items.
- [ ] External processing, storage, logs, and subprocessors adequately disclosed.
- [ ] Data residency/DPA/retention/deletion align with policy.
- [ ] Trust badges/certifications interpreted within actual scope, not treated as exemptions.
- [ ] Security contact, incident SLA, and extra verification methods established if needed.

**Pilot and Operations**

- [ ] All hard gates PASS; scorecard backed by evidence.
- [ ] App tested in a sandbox using synthetic data and minimum permissions.
- [ ] Negative tests prove unauthorized actions are rejected.
- [ ] Logs, side effects, and costs measured.
- [ ] Inventory, owner, and scope/contract review schedule recorded.
- [ ] Plans ready for uninstall, user OAuth revocation, webhook disabling, and credential rotation.
- [ ] Vendor provides post-offboarding stored-data deletion procedures.
- [ ] Branch protections/merge checks/deployment gates remain intact.

## 21. Self-Check Questions

**Q1.** Is a Marketplace app the only option when PR notifications are needed?  
**A:** No. Event-scoped webhooks, native integrations, or reviewed scripts/pipes can work depending on requirements and data policy.

**Q2.** Why inspect scopes instead of trusting an app named "PR Summary"?  
**A:** App names describe intended features, whereas scopes define executable permissions; a "summary" app could still ask for Write/merge.

**Q3.** An app only needs to read PR titles yet asks for legacy `pullrequest:write`; approve right away?  
**A:** No. That scope grants PR create/merge/decline rights and implies `repository:write`; demand reduced/appropriate permissions.

**Q4.** Does the legacy `repository` scope restrict access strictly to the one repository open in the UI?  
**A:** Not necessarily. It can read repositories accessible to the **authorizing user**, so actual reachability must be checked.

**Q5.** Does legacy `pullrequest` implicitly grant `repository`?  
**A:** Yes per Bitbucket Cloud docs, for the destination repository; factor this into data access assessments.

**Q6.** Is `read:pullrequest:bitbucket` a Forge scope or a legacy Connect name?  
**A:** Forge granular scope; do not equate it automatically with legacy `pullrequest`.

**Q7.** Does every Bitbucket REST endpoint support Forge apps?  
**A:** No. Only a supported subset works; verify per-operation scopes and Forge support.

**Q8.** Can an app hold workspace permissions and personal OAuth grants simultaneously?  
**A:** Yes; inventory both installation grants and user authorizations.

**Q9.** Is the Privacy & Security tab a comprehensive independent security certification?  
**A:** No. Content is largely partner self-reported; require independent evidence for sensitive data/permissions.

**Q10.** If the tab displays "Response not provided," can you assume "stores no data"?  
**A:** No. That is missing evidence; query the vendor and block until answered.

**Q11.** If Atlassian hosting has data residency in one region, does data sent out by an app stay in that region?  
**A:** No. Audit data egress, vendor processing/storage, logs, and subprocessors.

**Q12.** Does "Runs on Atlassian" guarantee an app cannot abuse a Read scope?  
**A:** No. The badge reflects host/egress program criteria, not elimination of granted-permission misuse.

**Q13.** Is evaluating effective access based solely on scopes enough?  
**A:** No. Account for identity/principal, resource grants, operation support, installation context, and real data flows.

**Q14.** An app scores 95/100 yet violates policy barring D2 source code export; what should you do?  
**A:** Reject/block via hard gate; scores never override mandatory policy breaches.

**Q15.** Can new Connect apps be registered/installed on Bitbucket Cloud workspaces after February 2, 2026?  
**A:** No per Atlassian's announcement; Forge is the primary extension platform and legacy apps require migration roadmaps.

**Q16.** Should a pilot use production code with real secrets to verify app handling?  
**A:** No. Use sandboxes, synthetic data, minimum-scope tokens, and zero D3 data.

**Q17.** After uninstalling, is PR/source data stored by a vendor deleted immediately?  
**A:** Not guaranteed. Revoking future access and requesting deletion of historical data are two separate workflows.

**Q18.** Does removing a workspace app guarantee all personal OAuth grants and webhooks are revoked?  
**A:** No. Audit user app authorizations, OAuth consumers, webhooks, CI tokens/scripts, and vendor credentials separately.

**Q19.** Why do CI scanners running as Pipes still require data-egress evaluation?  
**A:** Pipes can transmit dependency manifests, logs, or code to external vendors; skipping Marketplace apps does not imply local-only processing.

**Q20.** Upon discovering an app holds unexpected PR write permissions, what is the first step?  
**A:** Halt/revoke per procedure, scope affected permissions and resources, preserve audit trails; then investigate and rotate credentials as needed.

## 22. Key Takeaways

**Choosing a Marketplace app is a permissions and data decision, not merely a feature choice.** Before installing, validate the real need, compare against native/webhook/Pipelines/script options, inspect **consent scopes** and **identity + resource reach**, and map source/PR/log flows to vendors and subprocessors. In Bitbucket Cloud, distinguish **legacy Connect scopes** from **granular Forge scopes**; Write/Admin or implicit scopes can grant far more than the app name suggests. The **Privacy & Security** tab and **Runs on Atlassian** badge aid initial screening but never replace a vendor review. Apply **hard gates → evidence-backed scorecard → sandbox pilot → monitoring → offboarding**; above all, remember that **uninstalling an app and revoking OAuth do not erase data already stored by a third party**.

### Official References

- [Atlassian — Use Bitbucket Cloud with Marketplace apps](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-cloud-with-marketplace-apps/): overview of Marketplace integration modes.
- [Atlassian — Bitbucket Cloud apps overview](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-cloud-apps-overview/): installing, consent permissions, Installed apps, user OAuth, and removal.
- [Atlassian — Integrate another application through OAuth](https://support.atlassian.com/bitbucket-cloud/docs/integrate-another-application-through-oauth/): OAuth consumers, permissions, and delegation scope.
- [Atlassian — Revoke App Authorization from a Bitbucket Account](https://support.atlassian.com/bitbucket-cloud/kb/revoke-app-authorization-from-a-bitbucket-account/): revoking user-authorized OAuth apps.
- [Atlassian Developer — Bitbucket Cloud REST API scopes](https://developer.atlassian.com/cloud/bitbucket/bitbucket-cloud-rest-api-scopes/): legacy scope definitions, implicit permissions, and least-privilege practices.
- [Atlassian Developer — Bitbucket Cloud REST API](https://developer.atlassian.com/cloud/bitbucket/rest/): granular Forge scopes and endpoint support.
- [Atlassian Developer — Bitbucket Connect to Forge](https://developer.atlassian.com/cloud/bitbucket/forge/): policy ending new Connect apps from Feb 2, 2026 and Forge migration path.
- [Atlassian Developer — Forge permissions](https://developer.atlassian.com/platform/forge/manifest-reference/permissions/): external domains/egress and manifest scope requirements.
- [Atlassian Developer — Privacy and Security tab](https://developer.atlassian.com/platform/marketplace/security-privacy-tab/): partner self-reporting, data storage/processing, residency, subprocessors, DPA, and retention.
- [Atlassian Developer — Runs on Atlassian](https://developer.atlassian.com/platform/forge/runs-on-atlassian/): badge criteria, host/egress rules, and shared-responsibility limits.
- [Atlassian — What happens when installed apps access third-party websites?](https://support.atlassian.com/security-and-access-policies/docs/what-happens-when-apps-access-third-party-websites/): external domain warnings and data risks.
- [Atlassian — Manage your organization's Marketplace and third-party apps](https://support.atlassian.com/security-and-access-policies/docs/manage-your-users-third-party-apps): organization-level connected-app governance where supported.
