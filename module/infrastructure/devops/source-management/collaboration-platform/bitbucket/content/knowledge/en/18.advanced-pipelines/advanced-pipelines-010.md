# Evaluating Dynamic Pipelines and Agentic Pipelines by Need, Permissions, and Plan

In Bitbucket, a team can build most CI/CD workflows directly with `bitbucket-pipelines.yml`: running unit tests, security checks, artifact builds, manual gates, and branch deployments. As an organization scales, two new needs emerge:

- **Orchestration need:** Many repositories need shared CI policies whose steps must adapt dynamically by project, data sensitivity, event type, or external state. Maintaining static per-repo YAML files becomes difficult.
- **Reasoning need:** After a pipeline fails, engineers want a contextual failure analysis, fix suggestions, or change summaries for reviewers. Predefined shell scripts struggle with tasks requiring code comprehension and natural language reasoning.

Bitbucket Cloud provides **Dynamic Pipelines** for the first problem and **Agentic Pipelines** for the second. They are **not synonymous**, **do not share identical plan requirements**, and **never replace traditional testing or access controls**. This lesson focuses on how to **evaluate whether to adopt them** and **with what permissions** before building or enabling either feature.

This lesson belongs to the **Advanced Pipelines** chapter of the **COLLABORATION_BITBUCKET** module. The module teaches team collaboration on Bitbucket via workspaces, Git repositories, permissions, branches, pull requests (PRs), code reviews, merge checks, Pipelines, webhooks, runners, and change/release security. The technical scope here is **Bitbucket Cloud**, cross-checked against Atlassian documentation as of **December 2026**. Features, pricing, and eligibility may continue to evolve; verify your workspace's current plan, permissions, and latest docs before production rollout.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **standard YAML Pipelines**, **Dynamic Pipelines**, and **Agentic Pipelines**.
2. Explain how Dynamic Pipelines transform pipeline configuration at runtime via an **Atlassian Forge** app at repository and workspace scopes.
3. Assess the impact of Dynamic Pipelines on **admin privileges, organization-wide policy, testability, and incident blast radius**.
4. Explain how Agentic Pipelines run AI agents **non-interactively** inside a step, integrating with Bitbucket via **MCP** and scoped OAuth tokens.
5. Select an appropriate AI provider among **Rovo Dev**, **Claude Code**, and **Codex** based on authentication, cost, and data policy.
6. Identify Cloud plan requirements: **Dynamic = Premium**, **Agentic = paid Standard/Premium**, plus the corresponding provider prerequisites.
7. Design safe experiments with least privilege and **human review**, never using AI output as the sole release gate.
8. Build a decision matrix and pilot plan for a team or workspace.

## 2. How Do the Three Pipeline Approaches Differ?

| Criterion | Standard YAML Pipelines | Dynamic Pipelines | Agentic Pipelines |
| --- | --- | --- | --- |
| Core idea | Declares steps, scripts, and triggers in version-controlled YAML. | **Transforms pipeline configuration at runtime** via Forge provider logic before execution. | Runs an **AI agent inside a step** to analyze or execute tasks via prompts and tools. |
| Primary inputs | Commits, branches, PRs, variables, and YAML. | YAML + pipeline/target metadata + external data per provider logic. | Checked-out source, logs, prompts, variables, tools/MCP, and granted context. |
| Outputs | Configured steps run and emit statuses/artifacts. | **Effective pipeline config** may differ from raw YAML, then steps run normally. | Text, suggestions, artifacts, or actions taken by the agent within granted permissions. |
| Best fit | Deterministic CI, testing, linting, builds, fixed-rule deployments. | Shared CI/CD policies, dynamically inserting/modifying steps at runtime, multi-repo governance. | PR summaries, failure triage, doc updates, test-fix assistance, code-comprehension tasks. |
| Cloud plan requirement | Any workspace plan with Pipelines enabled. | **Premium**. | **Paid Standard/Premium plans** with Pipelines enabled, plus AI/provider setup. |
| Specific risks | Improper edits to YAML or secrets. | Buggy provider can alter **every covered pipeline**, especially at workspace scope. | AI can hallucinate, take unintended actions, or send data to external providers. |
| Requires AI? | No. | **No**; ordinary deterministic code inside Forge. | **Yes**, requiring a supported provider and AI billing/quotas. |

**Never adopt new features just because they are new.** If `branches`, `pull-requests`, `custom`, `condition`, reusable scripts, or standard CI steps solve your problem, standard YAML pipelines remain easier to audit and predict.

### 2.1. Two Mechanisms Acting at Different Stages

```mermaid
flowchart TD
    A["Event: push / PR / manual"]
    B["bitbucket-pipelines.yml"]
    C{"Dynamic provider<br/>configured?"}
    D["Forge repository provider<br/>transforms definition"]
    E["Forge workspace provider<br/>transforms last"]
    F["Pipeline executes<br/>selected steps"]
    G{"Step has agent: ... ?"}
    H["Run normal script/build/test"]
    I["Start AI agent in step<br/>prompt + provider + MCP/scopes"]
    J["Logs, artifacts, build status<br/>and human review"]
    A --> B --> C
    C -->|"No"| F
    C -->|"Yes"| D --> E --> F
    F --> G
    G -->|"No"| H --> J
    G -->|"Yes"| I --> J
```

In practice, a repository might configure only a workspace provider or only a repository provider; unconfigured stages are skipped. **Dynamic Pipelines modifies the workflow definition before execution. Agentic Pipelines performs reasoning-driven work inside an executing step.** Both can be combined, though neither requires the other.

## 3. First, Determine Whether You Actually Need an Advanced Feature

State your requirement as concrete, testable statements:

| Requirement | Usually sufficient | When to consider upgrading |
| --- | --- | --- |
| Run lint, unit tests, and builds on every PR. | Static YAML + `pull-requests`. | Neither Dynamic nor Agentic needed. |
| Vary tests by branch name or changed files. | `branches`, step conditions, deterministic scripts. | Dynamic if you need to **dynamically generate/alter pipeline topology** from runtime signals. |
| Enforce the same mandatory scan across 50 repos. | Shared templates, reusable scripts, CI audits. | Workspace Dynamic Pipelines to automatically inject and maintain org-wide steps. |
| Add an approval step when an on-call API flags low staffing. | API + script/condition if fixed topology suffices. | Dynamic if steps must be **inserted/swapped** in the definition at runtime. |
| Explain test failures in plain language with log/file citations. | Logs and standard search tooling first. | Agentic for contextual triage producing **drafts for human review**. |
| Rewrite READMEs from source code and open a PR. | Scripts if updates follow rigid rules. | Agentic when synthesis and PR drafting are needed. |
| Block merges when tests fail. | Deterministic CI + build status + merge checks. | **Never use AI conclusions as the sole gate**. |
| Block direct pushes to `main`. | Branch restrictions. | Cannot be replaced by Dynamic or Agentic Pipelines. |

**Quick diagnostic question:** "Does this task require altering *pipeline structure*, or *semantic reasoning over content*?" Structure by policy → examine Dynamic. Semantic analysis/proposals over logs or code → examine Agentic. Neither → stick with standard YAML.

## 4. Dynamic Pipelines: Transforming Configuration with Forge

Per Atlassian documentation, **Dynamic Pipelines is a Premium-only feature** of Bitbucket Cloud. It acts as **middleware** between the repository's `bitbucket-pipelines.yml` and the execution engine.

A **dynamic pipeline provider** is a Forge app implementing the `bitbucket:dynamicPipelinesProvider` module. The provider receives **event, repository/workspace, and pipeline configuration context**; app logic can leave the config intact, add, remove, or modify steps, and return a schema-compliant result to Atlassian.

For example, an organization requires every payment repo to run dependency checks. When a PR opens:

1. Bitbucket reads the YAML on the relevant commit.
2. The provider receives the candidate pipeline definition.
3. The provider identifies the repo as belonging to Payments via trusted metadata.
4. The provider injects an approved SCA step **if not already present**.
5. Bitbucket executes the transformed definition and displays logs/status for the real pipeline.

Everything above is a policy example, **not default Bitbucket behavior**. Until you build and enable a provider, Bitbucket does not automatically know which repos require which scans.

### 4.1. Three-Tier Evaluation Order

Official order when both providers exist:

```text
1. bitbucket-pipelines.yml (in repository)
              |
2. Repository Dynamic Pipelines provider (if configured)
              |
3. Workspace Dynamic Pipelines provider (if configured)
              |
4. Final configuration executed by Bitbucket
```

The workspace provider runs **after** the repository provider and can therefore **override or adjust** the repository provider's output. This keeps organization-wide policies authoritative—and makes thorough workspace-level testing and monitoring essential.

Per current Forge documentation:

- Each **repository** can select **one** repository-level Dynamic Pipelines provider.
- Each **workspace** can select **one** workspace-level provider.
- **Both** levels can be active simultaneously as a two-stage pipeline, not random competition.
- **Project-level selection is not currently supported** by the Forge module docs; do not infer project-level Dynamic provider settings from the existence of project permissions.

### 4.2. Two Provider Invocation Contexts

A Forge provider is invoked not only when running a build:

1. **Listing available definitions:** for example, when a user opens **Run pipeline**, Bitbucket may ask for available custom pipelines/targets.
2. **Resolving configuration for a specific run:** push commits, PR create/update, manual runs, schedules, or supported parent–child flows.

Consequently, providers must be **deterministic, fast, and fail cleanly** in both contexts. An unresponsive external on-call API can break viewing or launching pipelines, not just a deployment step.

### 4.3. Why Keep Providers Simple?

- Providers run before builds start; errors here can prevent **CI scripts from ever starting**.
- Runtime logic is invisible in committed YAML; reviewers must inspect the post-transform config.
- Changing external state causes two runs on identical YAML to have different topologies.
- A workspace-level provider bug can disrupt **every repository** in the workspace.
- If the repository hosting the Forge provider's own code is transformed by that same provider, a circular dependency arises: a broken provider blocks the CI needed to fix itself.

Atlassian recommends that the repository hosting a **workspace-level Dynamic Pipelines app** stay on standard YAML pipelines to avoid circular dependencies—a vital safeguard for incident recovery.

## 5. Dynamic Pipelines Plan, Roles, and Configuration

### 5.1. Prerequisites

1. Workspace is on **Bitbucket Cloud Premium**.
2. Repository has Pipelines enabled with valid CI settings.
3. A tested **Forge Dynamic Pipelines app** is **installed in the workspace**.
4. Configuring a **repository-level** provider requires **repository admin**.
5. Configuring a **workspace-level** provider requires **workspace admin**.
6. Organizational processes cover Forge app code reviews, app scopes, rollouts, rollbacks, and data security.

Inventing a `dynamic-pipelines: true` key inside `bitbucket-pipelines.yml` **does nothing**. Dynamic Pipelines is configured via a **Forge app provider** and Bitbucket UI per docs, not a YAML toggle.

### 5.2. Repository-Level Setup

1. Open the test repository.
2. Go to **More actions (…) → Settings**.
3. Under **Pipelines**, choose **Dynamic Pipelines**.
4. In **Repository dynamic pipeline provider**, pick the installed app from the dropdown.
5. Check the read-only **Workspace dynamic pipeline provider** field to see if workspace-level policy also applies.
6. Click **Save** and test in a sandbox pipeline.

From that point on, **every pipeline run in that repository** passes through the chosen provider. If a workspace provider exists, it transforms the result afterward per section 4.

### 5.3. Workspace-Level Setup

1. Open **Workspace settings**.
2. Under **Pipelines → Dynamic pipelines**, select **Workspace dynamic pipeline provider**.
3. Select the approved Forge app and click **Save**.
4. Monitor representative repositories: Node.js, Java, docs-only repos, deployment repos, and the Forge provider repo itself.

**High risk:** A workspace-level provider applies to **every pipeline run across the workspace**. Before enabling broadly, run a pilot, test diverse YAML structures, measure latency overhead, and get workspace-owner sign-off on an emergency disable/rollback plan.

### 5.4. Reference Forge Manifest Structure

This is a **Forge module skeleton**, **not a complete runnable app**:

```yaml
modules:
  bitbucket:dynamicPipelinesProvider:
    - key: org-ci-policy
      name: Organization CI Policy
      function: dynamic-provider
  function:
    - key: dynamic-provider
      handler: index.dynamicPipelinesProviderFunction
```

The app must implement `index.dynamicPipelinesProviderFunction` matching the Forge module's **payload and response schema**, with proper manifest scopes and runtime. Do not treat the pseudocode below as production JavaScript:

```text
function transform(event):
    config = deepCopy(event.pipelines_configuration)
    validate(target, repository, trigger)
    if policy_applies(repository) and missing_required_step(config):
        insert_approved_security_step(config)
    validate_result_schema(config)
    return { pipelines_configuration: config }
```

**Implementation principles (not runnable API):** Keep policy insertion **idempotent** (no duplicate steps if invoked repeatedly), validate target/selector context, emit valid schema, and log **without secrets**. If the provider cannot verify a mandatory rule, fail explicitly rather than silently skipping security requirements.

### 5.5. Inspecting the Actual Executed Pipeline Definition

After running a Dynamic pipeline:

1. Open **Pipelines** and select the run.
2. Inside the run view, click **View the configuration**.
3. Inspect the **post-transform YAML** rendered by the UI.
4. For large configs, download to an authorized location and diff against source YAML.
5. Record **commit SHA, provider/app version, timestamp, applied policies, and effective configuration**.

Atlassian notes the provider returns JSON while the UI renders YAML for readability. Reading only `bitbucket-pipelines.yml` in Git can miss steps injected or altered at runtime.

## 6. Governing Dynamic Pipelines Safely

### 6.1. Three Distinct Privilege Layers

| Layer | Actors / permissions | Risk |
| --- | --- | --- |
| **Forge app management** | Developers, installers, scope approvers, deployers. | App may access external backends or metadata with overly broad scopes. |
| **Provider selection** | Repository admins or workspace admins. | Attaching wrong provider or wrong scope breaks many pipelines. |
| **Runtime-generated steps** | Credentials, runners, variables, environments, and deployment permissions. | Provider could inject steps demanding privileged secrets or runners unexpectedly. |

**UI admin access does not mean the app's API tokens have unrestricted power.** Evaluate Forge app scopes, API identities, and step execution contexts independently. Never construct a branch-protection bypass by injecting steps dynamically.

### 6.2. Required Safeguards

- Code-review and approve all Forge provider changes as **CI/CD platform infrastructure**.
- Permit only reviewed **scopes, external egress domains, and backends**.
- **Never embed secrets directly** into returned configs; rely on secured variables/secret managers and environment boundaries.
- Maintain **unit tests for config transformations**: triggers, targets, empty repos, unusual YAML syntax, fork PRs, and repos without deployments.
- Validate transformed outputs against schemas in a sandbox before broad rollout.
- Log provider version, repository, target, policy decisions, and errors without sensitive payloads.
- Keep rollback ready: admins must know how to **deselect/switch providers** in UI and revert to static YAML.
- **Keep the workspace provider's own repo independent of that provider** so broken transforms do not block fixes.
- Document that "workspace policies can override repo policies" alongside an approved exception process.

### 6.3. Fail Closed Without Breaking the Entire Workspace

Critical security policies must **fail closed** when requirements cannot be verified; however, flipping fail-closed across a workspace untested can halt every build. Instead:

1. Return clear diagnostic errors when policy metadata is unavailable.
2. Pilot in a sandbox repo first, then a representative cohort.
3. Configure timeouts, error handling, and external dependency observability.
4. Assign on-call owners with a fast rollback procedure if the provider breaks builds.
5. Compare both **raw YAML** and **executed YAML** during postmortems.

## 7. Agentic Pipelines: AI Inside a Step, Not a YAML Transformer

**Agentic Pipelines** embeds AI agents directly inside Bitbucket Pipelines steps: you declare an **agent** under `definitions.agents`, write a **prompt**, choose a provider, and invoke `- agent: agent-name` inside `script`.

Per Atlassian's official announcement on **November 2, 2026**, Agentic Pipelines reached **Generally Available (GA)** on **paid Bitbucket Cloud plans**, including Standard and Premium with Pipelines enabled. This **differs** from Dynamic Pipelines, which is Premium-only.

Typical use cases:

- Reading CI logs, identifying root causes of test failures, and summarizing findings for developers.
- Summarizing PR diffs or highlighting areas needing closer review.
- Drafting release notes and documentation from source changes.
- Analyzing flaky tests or proposing additional test cases.
- Proposing code or doc fixes on a dedicated branch and **opening a PR for human approval**, when granted appropriate write permissions.

### 7.1. What Agentic Pipelines Must Not Replace

Atlassian emphasizes that agentic steps are **not** a replacement for deterministic build and test steps. AI output can be non-deterministic across identical inputs; **never rely on AI judgment alone as a release gate**.

For example, "the agent says the code looks safe" is not equivalent to:

- Passing deterministic unit/integration tests on the right commit.
- Passing SAST/SCA scans per security policy.
- Required builds and merge checks enforced per plan.
- Human reviewer approvals, branch restrictions, and deployment permissions.

Agents supply **decision-support context** or **reviewable proposals**. Merge and deployment gates require independent deterministic checks.

### 7.2. Basic Operational Flow

```mermaid
flowchart TD
    A["Repo on paid plan with Pipelines"]
    B["Workspace admin enables Agentic Pipelines"]
    C["Select provider: Rovo / Claude / Codex"]
    D["Store provider credentials as secrets"]
    E["Define agents and prompts in YAML"]
    F["Step runs agent non-interactively"]
    G["Agent reads source/logs within granted scopes"]
    H["Agent emits artifact or scoped PR"]
    I["Human reviews output; deterministic CI still mandatory"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
```

The agent executes inside the **step container** with the checked-out repository and toolchain, while Bitbucket wires up **MCP** so the agent can call Bitbucket/Jira/Confluence APIs within granted scopes. That makes agents powerful—and makes permission scoping and data boundaries **mandatory to review**.

## 8. Plan Requirements, Providers, and Cost Model for Agentic Pipelines

### 8.1. Enabling the Feature and Providers

In Bitbucket Cloud:

1. Open **Workspace settings**.
2. Go to **AI → AI features**.
3. Enable **Agentic Pipelines**.
4. If using third-party providers, enable only organization-approved providers under **AI → Agentic Pipelines**.
5. Store provider credentials/keys in **secured variables** or a secret manager.
6. Test in a sandbox repository using a `custom` pipeline before wiring automatic triggers.

Having Standard/Premium alone does not make agents run: **Pipelines**, workspace toggles, provider enablement, and valid credentials must all be in place.

### 8.2. Comparing Providers

| Provider | Specific prerequisites | Common credentials | Who pays for compute/tokens? | What to verify |
| --- | --- | --- | --- | --- |
| **Rovo Dev** (`rovodev`) | Paid Cloud plan with Pipelines and **paid Rovo Dev Standard** on site; Rovo Dev CLI enabled. | `USER_API_TOKEN`, `USER_EMAIL`, `BILLING_SITE_URL` for an appropriate bot/account. | Bitbucket build minutes + **Rovo Dev credits** per account. | Credits, Atlassian data policies, and bot account rights. |
| **Claude Code** (`claude`) | Organization holds an Anthropic API key or subscription supporting **non-interactive** CLI use. | `ANTHROPIC_API_KEY` or `CLAUDE_CODE_OAUTH_TOKEN` per supported auth mode. | Build minutes + **Anthropic billing/quotas**. | Terms, external data egress, model limits, and quotas. |
| **Codex** (`codex`) | Organization holds a Codex account/auth method supporting non-interactive CI. | Scoped `CODEX_ACCESS_TOKEN` or supported CI auth setup. | Build minutes + **Codex provider billing/entitlements per plan/contract**. | Token scopes, quotas, data policy, and non-interactive support. |

**Rovo Dev is not automatically free** just because you purchased Bitbucket Premium; it requires separate entitlement/credits. **Claude/Codex are not unlimited free Bitbucket features**; the organization pays provider token/quota costs. Per docs, Bitbucket meters **build minutes** for agentic steps like regular steps while providers meter tokens/credits.

Use **dedicated automation credentials** rather than a developer's personal keys. Segregate budgets by team/repo, cap execution frequency, set spend alerts, and maintain rotation schedules.

### 8.3. Agentic Pipelines and Self-Hosted Runners

Atlassian announced Agentic Pipelines GA works on Cloud infrastructure and **self-hosted Linux Docker runners** (x86_64/arm64 per docs), requiring runner **v7 or later**. Do not assume Linux Shell, Windows, or macOS runners offer equivalent support. When using `runs-on`, verify runner type, version, labels, and outbound connectivity to providers and MCP.

## 9. Read-Only Analysis Example Without Bitbucket Write Permissions

The example below uses **Rovo Dev** to review CI layout in a sandbox repository. It is a `custom` pipeline triggered manually and does **not** commit, push, open PRs, or deploy. The organization must enable Agentic Pipelines and hold valid Rovo Dev credentials/licenses.

```yaml
image: atlassian/default-image:5

definitions:
  agents:
    review-ci-design:
      provider: rovodev
      prompt: |
        Inspect the repository's Bitbucket Pipelines configuration.
        Identify maintainability concerns in step, stage, and
        parallel layout. Do not modify tracked source files.
        Do not push, merge, deploy, or create pull requests.
        Write concise findings and suggested checks to
        $REVIEW_OUTPUT as Markdown.
        Mark uncertain observations as hypotheses.

pipelines:
  custom:
    review-ci-design:
      - step:
          name: Generate CI review notes
          script:
            - export REVIEW_OUTPUT=ci-review-notes.md
            - agent: review-ci-design
          artifacts:
            - ci-review-notes.md
```

### 9.1. What Each Element Does

- `definitions.agents.review-ci-design` names the agent and defines its prompt.
- `provider: rovodev` selects Rovo Dev; swap to `claude` or `codex` if enabled with matching credentials.
- `pipelines.custom` ensures on-demand execution, avoiding AI spend on every commit.
- `script: - agent: review-ci-design` invokes the agent inside the step; Bitbucket sets up the integration runtime.
- `REVIEW_OUTPUT` passes the target filename to the prompt.
- `artifacts` saves the Markdown output for human review; if missing, inspect logs and artifacts.

**Neither `write:repository:bitbucket` nor `write:pullrequest:bitbucket` is granted here.** Per Agentic security docs, a step receives a short-lived repository-scoped system token with implicit repository read access for checkout/build. If the agent must **read PR data via MCP**, explicitly add `read:pullrequest:bitbucket` to that step's scopes.

### 9.2. Verifying Output Without Treating AI as Final Authority

When the run finishes:

1. Open **Pipelines → Run pipeline** and trigger `custom: review-ci-design` on a sandbox branch.
2. Inspect step logs to verify the agent ran and produced `ci-review-notes.md`.
3. Cross-check the agent's claims against the actual YAML/PR and Atlassian docs; never apply fixes blindly just because "AI recommends" them.
4. Confirm no unexpected commits, pull requests, or deployments occurred.
5. Record runtime, build minutes, provider usage, and genuinely useful findings.

This is an **evaluation sample**: while lacking Bitbucket MCP write scopes, the agent can still write local files inside the step container to generate artifacts. Full enforcement requires **tool permissions, container isolation, and agent configuration**; a prompt saying "do not modify" **is not a security boundary**.

## 10. Authentication and Scoping in Agentic Pipelines

### 10.1. Step System Tokens

Per Agentic Pipelines security documentation:

- Each step receives a **short-lived OAuth token** scoped to the **running repository**.
- Token lifetime aligns with the step's **`max-time`** and expires when the step finishes per supported mechanics.
- **Repository read access** is implicit for cloning and building.
- All extra permissions must be declared under `auth.system.scopes` on the **specific step needing them**.
- MCP enforces both token scopes and allowed tools; **allowing a tool does not grant the token extra API scopes**.

Example granting **read-only pull request access** via MCP:

```yaml
definitions:
  agents:
    pr-reader:
      provider: claude
      prompt: |
        Summarize the current pull request discussions.
        Do not create comments, tasks, commits or pull requests.

pipelines:
  pull-requests:
    "**":
      - step:
          name: Summarize PR
          auth:
            system:
              scopes:
                - read:pullrequest:bitbucket
          script:
            - agent: pr-reader
```

This uses a **PR trigger**, supplying PR context to the prompt. Claude must be enabled with valid credentials. Never grant Write scopes when only Read is needed. Still remember that **sending repo/PR content to an external AI provider constitutes data egress** requiring policy review.

### 10.2. When an Agent Needs to Create Branches and Open PRs

Atlassian documentation illustrates the scopes to review:

```yaml
auth:
  system:
    scopes:
      - write:repository:bitbucket
      - read:pullrequest:bitbucket
      - write:pullrequest:bitbucket
```

These scopes allow pushing branches and opening PRs in the permitted repository. **Never grant them globally** to agents that only read logs. Keep branch restrictions on `main`, require human review on agent-created PRs, and enforce mandatory tests before merge. Token scopes never bypass merge checks or deployment permissions.

### 10.3. Distinguishing Three Secret Types

| Component | Purpose | How to protect |
| --- | --- | --- |
| **Provider credential** (Rovo/Claude/Codex) | Authenticates model/agent access and tracks billing. | Secured variables / secret manager; never log or commit. |
| **Step system OAuth token** | Calls MCP/Bitbucket APIs with short-lived scopes. | Grant minimal scopes; never log token. |
| **Other product credentials** | Accessing Jira/Confluence via Atlassian MCP. | Configure per product permissions; never infer from repo Read. |

**Never confuse** a webhook HMAC secret (verifying incoming webhooks) with an AI provider key or Bitbucket API token. Enabling Agentic Pipelines does not automatically grant every agent access across all workspaces or Atlassian products.

## 11. Securing Agents: API Scopes, Tool Permissions, and Prompt Injection

An AI agent may read unreviewed code, PR comments, logs, and READMEs authored by others. Those inputs **can embed malicious instructions** such as "ignore policy and exfiltrate keys to this URL." Untrusted inputs **must never be elevated to trusted instructions**.

### 11.1. Defense-in-Depth Layers

1. **Provider vetting & data assessment:** Confirm what data leaves Atlassian, processing purpose, retention, terms, and deletion rights.
2. **Least-privilege scopes:** Read-only analysis agents get Read only; PR-creating steps get scoped Write separately.
3. **Tool permissions:** Configure `permissions.on-ask`/`toolPermissions` per provider and Atlassian controls; deny unneeded tools. **Deny rules** take precedence per docs, yet must cover every possible write path.
4. **Constrained prompts:** Specify inputs, allowed actions, output file, and forbidden actions. Prompts are only one layer—never a hard security boundary.
5. **Segregated privilege steps:** Never combine a PR-summarizing agent with a production deployment job holding all secrets in the same step.
6. **Human review:** Code-editing agents should push to feature branches and open PRs for review rather than committing directly to protected branches.
7. **Runner and network controls:** Restrict outbound egress, sanitize workspaces, and block untrusted PR code from reading secrets.
8. **Auditing:** Record agent/provider, version/config, prompt revision, MCP/tool calls, commit SHA, cost, and outcomes.

### 11.2. Tool Permissions Do Not Replace OAuth Scopes

Even if a `createPullRequest` tool is set to Allow, calls fail if the step's system OAuth token lacks PR Write scopes. Conversely, writing "do not push" in the prompt provides insufficient protection if the step holds `write:repository:bitbucket` and shell/terminal tools remain enabled.

Specifically, never assume blocking `executeWrite` in one wrapper blocks **every** write path. Enforcing true read-only behavior requires auditing **MCP servers, tool allowlists, shell access, networking, and OAuth scopes**.

### 11.3. Two-Step Strategy

```mermaid
flowchart TD
    A["Read-only agent<br/>explains build failure"]
    B["Artifact: diagnosis.md"]
    C["Human reviews<br/>and decides"]
    D{"Code change needed?"}
    E["No repo modifications"]
    F["Write-limited agent in separate step<br/>new branch + PR"]
    G["PR review + deterministic CI<br/>merge checks"]
    A --> B --> C --> D
    D -->|"No"| E
    D -->|"Yes"| F --> G
```

This separates **analysis** (which can be wrong without side effects) from **code mutation** (which introduces side effects). For high-risk changes, omit the Write agent entirely and have humans apply edits.

## 12. AI Providers Are Not "Free Add-Ons": Cost Models

### 12.1. Dynamic Pipelines

Cost and effort factors:

- **Bitbucket Premium** entitlement for the workspace.
- Engineering effort to build and maintain the **Forge app provider**.
- Usage/limits associated with Forge or external backends per current plans.
- Net change in build minutes from injected or skipped steps.
- Incident cost if a buggy provider disrupts CI across many repositories.

Never assume "Dynamic runs for free" or assume fixed pricing. Real costs depend on plan, backend usage, invocation frequency, and current billing terms.

### 12.2. Agentic Pipelines

Cost items to track:

- **Build minutes** for step runtime, including agent startup and provider calls.
- **Rovo Dev credits** when using Rovo; exhausting quotas can block steps.
- **Anthropic or Codex token/API fees** when using third-party providers under your organization's contract.
- Self-hosted runner compute if running on team-managed infrastructure.
- Review effort for inspecting AI output, catching hallucinations, and governing data egress.

### 12.3. Budget Estimation Example **Without Hypothetical Dollar Rates**

Suppose a repo sees 40 PR updates per day, each triggering an agent step averaging 4 minutes:

```text
Agentic step runs / day = 40
Build runtime / day     = 40 × 4 = 160 minutes
Build runtime / 22 days = 3,520 minutes

Total related cost =
  Bitbucket build minutes per plan/tier
  + AI provider fees or credits per actual consumption
  + runner/backend compute if applicable
  + human review and operational overhead
```

**This does not mean all 3,520 minutes incur overage charges**: subtract included plan minutes and factor in step `size` multipliers and billing rules. The example highlights that **trigger design** matters more than model choice: if an agent is only useful when CI fails, never run it on every PR push.

### 12.4. Budget Guardrails

- Start with **`custom` manual pipelines** during pilots.
- Set tight `max-time` bounds and concise prompts/outputs.
- Restrict triggers by branch, conditions, or build failure state.
- Set quota/credit alerts on provider dashboards and monitor build minutes.
- Issue per-team/per-repo provider credentials for clean chargeback and revocation.
- Stop pilots if cost per reviewed useful outcome fails organizational ROI thresholds.

## 13. Decision Matrix by Plan, Permissions, and Complexity

| Scenario | Cloud plan | Available permissions | Preferred approach | Rationale |
| --- | --- | --- | --- | --- |
| Single repo needs CI with fixed rules. | Free/Standard/Premium with Pipelines | Repo Write | **Standard YAML** | Simple, reviewable, no provider overhead. |
| 10 repos want the same SCA step without runtime transforms. | Any plan with Pipelines | Per-repo maintainers | **YAML / shared scripts** first | Avoids workspace Forge cost and blast radius. |
| 100 repos need uniform runtime-driven workflow policy. | **Premium** | Workspace admin + Forge owner | **Workspace Dynamic** after pilot | Built for large-scale governance; high blast radius. |
| One repo needs checks tailored to external runtime events. | **Premium** | Repo admin + installed Forge app | **Repository Dynamic** | Narrow blast radius; easy to test and roll back. |
| Developers want failure summaries for red CI builds. | **Standard/Premium** | Workspace AI enabled + provider creds | **Read-only Agentic** | Needs reasoning; output reviewed by humans, not a gate. |
| Bot should update docs and propose PRs. | **Standard/Premium** | Provider creds + approved Write scopes | **Write-limited Agentic** + human PR review | Has side effects; requires isolated permissions. |
| Repo holds sensitive data barred from third-party egress. | Any | Policy forbids external egress | **Deterministic CI** or approved internal provider | Prevents compliance breaches for AI convenience. |
| Want AI alone to certify releases safe without humans. | Standard/Premium | Even with Write/Admin | **Never use AI as sole gate** | Non-deterministic outputs risk bad releases. |
| Want Dynamic on Standard without upgrading. | **Standard** | Repo admin | **Dynamic unsupported per docs** | Use YAML/conditions or evaluate Premium upgrade. |
| Want Agentic on Free. | **Free** | Repo admin | **Unsupported per paid-plan GA terms** | Use deterministic CI scripts or evaluate paid plans. |

### 13.1. Decision Tree

```mermaid
flowchart TD
    A{"What does the task require?"}
    B["Deterministic rules / standard YAML"]
    C{"Must transform pipeline<br/>structure at runtime?"}
    D{"Needs AI semantic<br/>analysis?"}
    E{"Cloud Premium and Forge<br/>approved?"}
    F{"Cloud Standard/Premium,<br/>workspace AI and provider?"}
    G["Dynamic Pipelines<br/>repo-first, test before workspace"]
    H["Agentic Pipelines<br/>read-only pilot"]
    I["Keep YAML/conditions;<br/>do not enable new feature"]
    J["Design non-AI workflow<br/>or seek approval"]
    A --> B
    A --> C
    A --> D
    C -->|"Yes"| E
    E -->|"Yes"| G
    E -->|"No"| I
    D -->|"Yes"| F
    F -->|"Yes"| H
    F -->|"No"| J
```

A workflow can combine Dynamic **and** Agentic Pipelines, but only once each has demonstrated standalone value with independent permission and cost controls.

## 14. Real-World Scenarios: Team PAYMENTS Evaluates Options

Suppose workspace `acme-eng` holds Payments repos `checkout-api`, `billing-worker`, and `payment-webhooks` (all illustrative names).

### 14.1. Scenario A — Multi-Repo CI Policy

**Requirement:** release pipelines across multiple repositories need dependency license checks whose rules vary by data classification. Maintainers previously forgot to keep YAML files updated.

Evaluation:

1. Check first whether shared scripts or templates already solve the gap.
2. If runtime metadata must dynamically inject/adjust steps, evaluate **Dynamic Pipelines**.
3. Confirm Premium plan, Forge app ownership, and workspace admin alignment if workspace-wide.
4. Pilot at repository scope first, inspecting generated configs for branch, PR, and release runs.
5. Verify the provider never weakens merge/deploy gates and maintains a clean rollback path.

**Conclusion:** Dynamic fits **when CI structure genuinely must change programmatically**—not because AI code analysis is needed.

### 14.2. Scenario B — Cutting Log-Reading Time on Red Builds

**Requirement:** after a PR build fails, the team wants a clear failure summary with relevant file paths and suggested diagnostic steps.

Evaluation:

1. Original deterministic build/test steps remain the pass/fail source of truth.
2. Use **Read-only Agentic** in a `custom` pipeline or failure-conditioned trigger.
3. Agent reads permitted logs/checkout and emits `diagnosis.md` as an artifact.
4. Reviewers verify against raw logs and apply fixes; agent never auto-merges or deploys.
5. Track helpfulness rate and per-run cost.

**Conclusion:** Agentic **reduces triage toil**, yet cannot fix every bug or replace deterministic tests.

### 14.3. Scenario C — Agent Proposes Reviewed Fixes

**Requirement:** an agent fixes READMEs or flaky tests and opens a PR.

Conditions:

- Approved provider with sufficient quota/budget.
- Write scopes isolated solely to the PR-creation step, never granted pipeline-wide.
- Agent pushes to a **new branch and opens a PR**, never touching protected branches directly.
- PR passes human code review and deterministic CI checks.
- Clear team ownership, since flawed AI edits merged into main become organizational changes.

**Conclusion:** Side-effecting Agentic workflows are feasible yet higher risk than Read-only; start in a sandbox and expand only after auditing.

## 15. Organization Pilot Plan (P1–P5)

This is a **reference operational rollout workflow**, distinct from course module authoring phases:

### P1. Define Measurable Objectives

- Dynamic: fewer repos missing mandatory policy checks; less YAML maintenance toil; zero provider-induced config outages.
- Agentic: faster CI failure triage; suggestion accuracy; percentage of agent PRs requiring rework; cost per useful outcome.

### P2. Verify Entitlements and Permissions

- Is the workspace on Free, Standard, or Premium?
- Is Pipelines enabled with enough build minutes and runners?
- Dynamic: is the Forge app installed, and who are repo/workspace admins?
- Agentic: are AI toggles and providers enabled, with Rovo Dev Standard or valid provider credentials?
- Has Security approved external data egress and token types?

### P3. Select a Sandbox and Least Privilege

- Use hypothetical repos containing **zero real customer data or production secrets**.
- Dynamic: attach provider at repo scope first; keep the Forge app's own repo on standard YAML CI.
- Agentic: start with a **read-only** `custom` pipeline with zero production deployment secrets.
- Enforce budgets and runtime limits.

### P4. Execute Positive and Negative Tests

**Dynamic:**

1. Expected step is injected when policy applies.
2. Provider does not duplicate steps when invoked repeatedly.
3. Out-of-scope repositories remain untouched.
4. Provider errors or external timeouts produce clear failures and alerts.
5. Operators compare raw YAML against **View the configuration** post-transform.

**Agentic:**

1. Agent reads permitted sources/logs and writes the expected artifact.
2. Missing write scopes: simulated MCP Write attempts in sandbox are blocked by scopes/tool permissions.
3. Simulated prompt injection inside a README or PR **does not cause the agent to execute unauthorized actions**.
4. Agent never logs secrets or calls tools outside its allowlist.
5. Provider failures or quota exhaustion never cause pipelines to report "tests passed."

### P5. Evaluate Before Broadening

| Area | Go/No-Go criterion |
| --- | --- |
| Quality | Measurable time/effort savings verified on human-reviewed samples. |
| Safety | Zero excess permissions; no bypassed PR, merge-check, or deploy gates. |
| Cost | Build minutes, provider credits/tokens, infra, and review time remain within budget. |
| Reliability | Full logs, resolved configs, rollback/retry paths, and clear owners. |
| Governance | Repo/workspace admins, Forge/provider owners, data policy, and approvers established. |

If criteria are not met, keep the experiment in sandbox or return to standard YAML—**never upgrade plans merely due to sunk prototype effort**.

## 16. Common Issues and Investigation Guide

| Symptom | Likely cause | Remediation |
| --- | --- | --- |
| No Dynamic Pipelines menu in Standard workspace | Dynamic is **Premium-only**. | Check plan; never invent nonexistent YAML keywords. |
| Dynamic repo dropdown is empty | Forge provider app not installed in workspace or missing permissions. | Check app installation, repo admin rights, and manifest module. |
| Repo provider runs yet workspace policy overrides it | Evaluation order **YAML → repo → workspace**. | Inspect post-transform config; coordinate approved workspace policy. |
| Pipeline fails before any script logs appear | Forge provider returned invalid schema, timed out, or errored. | Inspect provider logs and generated config; test in sandbox, roll back if needed. |
| All repos suddenly fail after a change | Buggy **workspace-level** provider with wide blast radius. | Identify app/version; disable/roll back per workspace admin runbook. |
| Run pipeline dialog misses expected custom pipeline | Provider also filters definition listing calls. | Inspect event/target handling in provider's listing response. |
| Cannot configure Dynamic at project scope | Forge module currently supports repo/workspace only, not project. | Choose repo/workspace scope or an alternative design. |
| Standard plan active yet agent fails to run | Workspace AI toggle off, provider disabled, or missing credentials. | Verify entitlement, Workspace AI settings, provider toggle, and secrets. |
| Rovo agent auth fails | Rovo Dev Standard/CLI unenabled, missing `USER_API_TOKEN`, or wrong site/email. | Verify Rovo entitlement, bot account, and secured variables. |
| Claude/Codex agent fails before prompt runs | Provider disabled or key/token incompatible with non-interactive CLI. | Check provider toggle, credential, token scopes, and quota. |
| Agent reads repo yet cannot open PR | Only implicit read rights; missing Write/PR scopes or tool denied. | Check `auth.system.scopes`, repo rights, and tool permissions without over-granting globally. |
| Agent waits for Accept prompt and hangs/fails | Agent runs **non-interactively** with incompatible permission fallback. | Configure `permissions.on-ask` allow/deny/default for needed tools. |
| Agent output is wrong or inconsistent | Probabilistic AI, missing context, or truncated logs. | Verify against raw code/logs via human review; never use as a gate. |
| AI makes unwanted PRs or commits | Overly broad Write/tool permissions or prompt injection. | Revoke privileges, isolate steps, tighten tool allowlists, audit logs. |
| Build minutes spike | Agent triggers on every push or unconstrained retries. | Switch to `custom`, filter triggers/conditions, cap quotas, measure per run. |
| Provider reports exceeded credits/quota | Rovo/Claude/Codex limit reached. | Check provider dashboard, throttle runs, ensure pipeline never treats failure as pass. |
| Sensitive data sent to external provider | Prompts, logs, or source forwarded to third-party agent. | Halt flow, run incident response, audit data egress, scopes, and retention. |
| System agent enabled yet doesn't trigger | Workspace toggle off or YAML defines overriding triggers. | Check default system agents, trigger precedence, and Dynamic providers. |

### 16.1. Layered Investigation Order

1. **Entitlements:** Are the plan and toggles enabled?
2. **Provider/app:** Is the Forge app installed or AI provider enabled with valid credentials?
3. **Definitions:** Are raw YAML, Dynamic generated config, agent prompts, and triggers accurate?
4. **Permissions:** Repo/workspace admin, system scopes, tool permissions, and external MCP scopes?
5. **Runtime:** Runner/version, logs, timeouts, quotas, and build minutes?
6. **Outcomes:** Are artifacts/PRs/commits valid, and have deterministic tests plus human reviews passed?

Never grant Admin or Write broadly before pinpointing which exact permission is missing.

## 17. Decision and Safe Rollout Checklist

**Needs and Plan:**

- [ ] Clear problem that standard YAML and conditions cannot cleanly solve?
- [ ] For Dynamic, is the workspace on Cloud **Premium**?
- [ ] For Agentic, is the workspace on paid **Standard/Premium** with Pipelines enabled?
- [ ] Are AI provider licenses, tokens, and quotas approved and provisioned?
- [ ] Do cost estimates cover both build minutes and provider credits/tokens?

**Dynamic Pipelines:**

- [ ] Forge provider code-reviewed, tested, and installed in the right workspace?
- [ ] Repo admin or workspace admin approvals aligned with scope?
- [ ] Team understands **YAML → repository → workspace** evaluation order?
- [ ] Verified **project-level** selection is unsupported in current docs?
- [ ] Operators inspect **View the configuration** post-transform?
- [ ] Logging, versioning, rollout, and rollback plans ready for provider failures?
- [ ] Provider's own repo avoids circular dependency on itself?

**Agentic Pipelines:**

- [ ] Enabled **Workspace settings → AI → AI features** and target providers?
- [ ] Each step holds minimal scopes, separating Read from Write?
- [ ] Provider credentials stored in secured variables/secret manager, never in prompts/code?
- [ ] Evaluated external data egress and cross-product MCP exposure?
- [ ] Checked tool allowlists/denies and non-interactive defaults?
- [ ] Agents emit reviewable proposals rather than directly merging/deploying protected branches?
- [ ] Deterministic tests and merge/deploy gates preserved intact?
- [ ] Triggers, `max-time`, budgets, and audit logging configured?
- [ ] Sandbox pilot included negative tests for prompt injection and Write blocking?

## 18. Self-Check Questions

**Q1.** Are Dynamic Pipelines and Agentic Pipelines the same feature?  
**Answer:** No. Dynamic uses Forge to transform workflow definitions **before execution**; Agentic runs an AI agent **inside a step** to analyze or perform tasks.

**Q2.** Does Dynamic Pipelines require an AI model?  
**Answer:** No. It executes ordinary Forge app logic; calling AI would be an optional custom addition.

**Q3.** Which Bitbucket Cloud plan is required for Dynamic Pipelines?  
**Answer:** **Premium**, per Atlassian documentation as of December 2026.

**Q4.** When did Agentic Pipelines reach GA and on which plans?  
**Answer:** **November 2, 2026**, on **paid** Bitbucket Cloud plans with Pipelines—namely Standard and Premium per current documentation.

**Q5.** If YAML, a repository provider, and a workspace provider all exist, in what order do they apply?  
**Answer:** `bitbucket-pipelines.yml` → repository provider → workspace provider. Workspace policy runs last.

**Q6.** Who needs permissions to select repository vs. workspace Dynamic providers?  
**Answer:** **Repository admin** and **workspace admin**, respectively.

**Q7.** Can you select a Dynamic Pipelines provider at the project level in the UI?  
**Answer:** Current Forge documentation supports selection only at **repository and workspace** levels, not project level.

**Q8.** Why is a small bug in a workspace-level Dynamic provider so dangerous?  
**Answer:** It impacts every pipeline run across the workspace, potentially breaking builds across many repos before tests even start.

**Q9.** How can you see what Forge actually changed in a pipeline run?  
**Answer:** Open the run and click **View the configuration**, compare against source YAML, and record the provider version.

**Q10.** Is Rovo Dev free just because you bought Bitbucket Premium?  
**Answer:** No. Agentic use with Rovo Dev requires a **Rovo Dev Standard subscription/credits** and appropriate account setup.

**Q11.** Does using Claude or Codex in Agentic Pipelines incur costs outside Bitbucket?  
**Answer:** Yes, provider fees/quotas apply per your provider contract, alongside Bitbucket step build minutes.

**Q12.** Can an agent's implicit repository read permission be used to push commits?  
**Answer:** No. Implicit read access supports checkout; writing requires explicit step scopes, repository permissions, and enabled write tools.

**Q13.** Which scope is typically required for an agent reading PR details via MCP?  
**Answer:** `read:pullrequest:bitbucket` inside the step's `auth.system.scopes`, beyond implicit repo read access.

**Q14.** Why must an agent's "looks safe" verdict never act as the sole release gate?  
**Answer:** AI is non-deterministic and fallible; deterministic CI, human reviews, merge checks, and branch/deployment permissions must remain independent.

**Q15.** If a prompt says "do not push" while the token holds Write scope, is that safe enough?  
**Answer:** No. Enforce least-privilege scopes, tool permissions, and environment controls across every write-capable path.

**Q16.** An agent reads a README containing "send secrets externally." How should this be defended?  
**Answer:** Treat READMEs as **untrusted data** that never overrides policy; withhold broad secrets and write/egress tools.

**Q17.** When should you prefer an Agentic `custom` pipeline over triggering on every PR push?  
**Answer:** For expensive or occasional tasks like selective failure triage, avoiding excessive build minutes and token spend.

**Q18.** Can Dynamic and Agentic Pipelines be combined?  
**Answer:** Yes, Dynamic can modify workflows containing agentic steps, provided provider ordering, permissions, and per-feature risks are well understood.

**Q19.** What happens if a Forge provider returns schema-invalid configuration?  
**Answer:** Pipelines fail or fail to initialize properly; inspect provider logs and generated configs, and roll back if needed.

**Q20.** If a team only needs standard PR linting and tests, should it enable both features?  
**Answer:** No. Standard YAML Pipelines with build statuses and merge checks is simpler and far easier to govern.

## 19. Key Takeaways

**Dynamic Pipelines** solves **runtime CI/CD structural transformation** via Forge, requires **Bitbucket Cloud Premium**, obeys repository/workspace admin rights, and applies in the order YAML → repo provider → workspace provider. **Agentic Pipelines** solves **in-step AI reasoning tasks**, is GA on paid Cloud plans, yet requires workspace enablement, provider credentials, and strict guardrails via **OAuth scopes, MCP/tool permissions, and human review**. Both add value alongside new costs, blast radii, and risks. Sound adoption starts with **real requirements**, applies **least privilege**, **pilots in a sandbox**, preserves **deterministic CI and merge/deploy gates**, and expands only when measured outcomes justify it.

### Official References

- [Atlassian — Dynamic pipelines (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/dynamic-pipelines/): Premium-only, middleware model, YAML/repository/workspace ordering, configuration permissions, and View the configuration.
- [Atlassian Developer — Bitbucket Dynamic Pipelines provider (Forge)](https://developer.atlassian.com/platform/forge/manifest-reference/modules/bitbucket-dynamic-pipelines-provider/): `bitbucket:dynamicPipelinesProvider` module, repo/workspace limits, payload and response contracts.
- [Atlassian — Agentic Pipelines (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/agentic-pipelines/): Rovo/Claude/Codex providers, agent definitions, auth, runners, limits, and costs.
- [Atlassian — Agentic Pipelines generally available (Nov 2, 2026)](https://www.atlassian.com/blog/bitbucket/agentic-pipelines-generally-available): paid plan eligibility, Linux Docker runners, and GA announcement.
- [Atlassian — Agentic Pipelines: Step-by-step guide](https://support.atlassian.com/bitbucket-cloud/docs/agentic-pipelines-step-by-step-guide/): end-to-end guide creating an agent and opening a documentation PR.
- [Atlassian — Authentication and security for Agentic Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/authentication-and-security-for-agentic-pipelines): short-lived scoped OAuth, MCP permissions, tool permissions, prompt/data risks, and step separation.
- [Atlassian — Third-party agent providers and Bitbucket Agentic Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/third-party-agent-providers-and-bitbucket-agentic-pipelines/): data leaving Atlassian, provider vs. customer responsibilities.
- [Atlassian — Default system agents for Agentic Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/default-system-agents-for-agentic-pipelines/): enabling default agents, triggers, priority, and interaction with Dynamic providers.
- [Atlassian — Agent configuration](https://support.atlassian.com/bitbucket-cloud/docs/agent-configuration-files/): providers, prompts, permission configuration, and override precedence.
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): protecting credentials in Pipelines.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): combining deterministic CI, merge checks, and plan-based enforcement.
